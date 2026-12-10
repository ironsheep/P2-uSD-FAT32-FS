#!/usr/bin/env python3
"""The analysis pass of the bus-transaction audit: gaps, owners, throughput, tiers.

WHAT IT READS
-------------
Transcript logs (or directories of them) from the audit's capture runs. It hands every capture
to capture_inventory's own checks and analyses ONLY the ones graded VALID. A capture that is not
VALID is listed with the first failed check and is not analysed. Two kinds are read:
  * recorder captures (SD_bus_transaction_audit): every segment of the ring, decoded;
  * one-shot captures (SD_bus_capture, one [[CAP-BEGIN]] block each).

WHAT IT MEASURES, PER TRANSACTION (one CS-low envelope, one instance)
---------------------------------------------------------------------
Every byte of the envelope is given a role from the wire alone (pre-select, command byte 0..5,
R1 poll, R1, response tail, token poll, data token, payload, CRC, write start, data-response
poll, data response, busy, busy release, trailing, and the same again for a command that
continues the envelope, such as ACMD41 after CMD55). Each pair of neighbouring bytes then gives
one gap, named by the stages it joins. The gap is the idle between the last SCK rise of one
byte and the first of the next, less one SCK period, so a streamer burst reads 0. The SCK
period is read off the wire (the modal rise-to-rise interval), never taken from a header: a
header written by a tool that rounds the half-period down would put every gap wrong by the
difference.

Besides byte-to-byte gaps there are: the CS fall to the first SCK rise, the last SCK rise to the
CS rise (less one SCK period), the card-wait spans (first poll byte to the byte that ends the
wait), and the CS-high gap between two transactions of one segment.

OWNER, BY TWO-CLOCK ARITHMETIC
------------------------------
The same gap is taken from captures at two system clocks. A gap that is a fixed number of
instructions is constant in sysclks; a gap the card spends is constant in microseconds. See
classify() for the tests and the stated tolerances. A gap seen at one clock only is never given
an owner.
The cross-clock DRIVER test is |a - b| <= max(8 + 2 x hp_max, 3% of the larger) sysclks, where
8 is the hub-slot spread between repeats at one clock and 2 x hp_max (14 sysclks at half-period
7) is the byte-boundary alignment a driver gap picks up at each clock, since the smart pin starts
the next byte on its own period boundary. A card gap moves 22% in sysclks between 320 and 250
MHz, a driver gap at most 3%, so the two tests do not overlap on a measurable gap.

THROUGHPUT, DEFINED
-------------------
For one transaction with CS-low time T (CS fall to CS rise):
  wire time       clocks x SCK period (every clocked byte, 8 clocks each);
  card-owned      the card-wait spans (wire and polling gaps alike) plus the gaps owned by the
                  card; a wait the card holds the bus in is the card's time whoever polls it;
  driver-owned    the gaps owned by the driver that are NOT inside a card-wait span;
  overlap         the driver-owned gaps inside a card-wait span (the poll cadence): driver work
                  done while the card is busy anyway. It is a part of card-owned time and is
                  counted there only;
  unattributed    the gaps whose owner is MIXED or UNCLASSIFIED;
  driver share    driver-owned / T, as a percentage.
Wire (outside the waits) + card + driver + unattributed = T exactly; the residual is carried in
the JSON. A transaction whose CS fall or CS rise lies outside the capture window has no T and is
left out of the throughput figures.
Per sector: a single-block read or write is one transaction's T; the cycle also carries the CMD13
that follows it, from the data command's CS fall to the CMD13's CS rise. In a multi-block
transfer the per-block figure is T / blocks, and the block period is the time between the ends
of the CRC of consecutive blocks.

TIERS (the audit's acceptance rule, as a classification of what the wire shows)
-------------------------------------------------------------------------------
  tier 1  correctness on any path: bytes whole from the CS fall, no SCK while CS is high outside
          whole-byte bursts, CRC-7 and CRC-16 right, the clocks the specification requires after
          a block, and the bytes between CMD55's R1 and ACMD41's start bit whole;
  tier 2  hot-path driver-owned gaps, ranked by cost x frequency;
  tier 3  driver work inside card time;
  tier 4  cold-path driver gaps, recorded.
Hot paths: CMD17, CMD18, CMD24, CMD25, the CMD13 after each, the busy poll, the per-block gaps.

What the tier-1 judgement does with the recorder's limits and the driver's own faults:
  * a CS-high run that opens a segment can lose clocks to the recorder's blind spot (the first
    sample lands up to SEGMENT_BLIND_SPOT_SYSCLKS after the segment's opening edge): such a run is
    NOT CHECKED, not a FAIL; runs elsewhere are judged strictly;
  * a last rise in a CS-high burst that is off the burst's pitch while other pins change with it
    is the SCK pin floating when the pins are released, and is not a clock;
  * the init command-CRC probe's CRC-7, which the driver corrupts on purpose, is EXPECTED, never a
    FAIL, and only when the wire proves it (crc7_deliberate); any other wrong CRC, a data CRC-16
    included, is a FAIL;
  * in the W41, W41d and W41h scenarios the first CMD17 or CMD18 envelope that is open at its
    segment's end or cut inside its block is judged as the test hook's stall (stall_verdict). Every
    check that needs only the envelope runs first: one CMD17 frame, R1 $00, one start token on the
    host's grid, MOSI $FF over the visible payload, no idle inside the visible burst, and not more
    than 4,096 clocks after the token. A failure there is a FAIL naming the part. An envelope that
    passes and has no following segment (the window cut it) with at most 4,096 clocks is NOT
    CHECKED. With a following segment the clock count must be exactly 4,096, and the verdict then
    also needs that segment: undecoded, or with no known gap, is NOT CHECKED; opened by an SCK edge
    (CS low at its first sample) it is a FAIL when it shows SCK rises before its CS rise (clocks
    after the burst with CS low) and NOT CHECKED when it shows none (clocks can hide in the
    recorder's opening blind spot); opened by the CS rise (CS high at its first sample) it is
    EXPECTED only when the CS-low hold from the last clock to the CS rise is within
    STALL_HOLD_TOLERANCE of the driver's whole bounded wait less the burst's own duration, and a
    hold outside it is a FAIL. The recorder closes a segment on a quiet period and cannot show the
    wire quiet during the hold beyond that rule, so the hold is a measured length, not a proof
    of silence. The first stall-shaped envelope of a capture that is not a CMD17 is a FAIL. A
    read that follows a judged stall in the capture is the recovery: it is never a
    stall candidate and gets the ordinary judgement, and report section 3 reads what the card put
    on MISO in its envelope, from the first byte to its R1, against the stalled block's CRC-16 and
    says where it found it (a reading, not a verdict);
  * an envelope whose start the recorder overwrote is a fragment unless its first command frame
    has a valid CRC-7; a fragment names no command, is listed, and feeds no gap statistic;
  * statistics are kept per scenario (a recorder capture's class carries its scenario id), and the
    JSON lists every instance behind a gap (capture, scenario, window, repeat, build, value).

THE CARD'S BIT GRID (report section 11, JSON "bit_grid"; not a tier)
--------------------------------------------------------------------
Every other check reads whole bytes on the host's grid. wire_analysis() reads the MISO bits of
each envelope with no byte boundary and reports, against the host's grid:
  * each command's reply: the start bit (first 1 to 0 edge after the frame), its byte index, bit
    offset (0 = on the grid), NCR (0 to 8 bytes in SPI mode; more is "late"), the R1 on the
    card's grid beside the byte the driver took, and for CMD13 the R2 on the card's grid;
  * for every command, a line that is low at the frame's end has no start-bit edge: exactly 8 low
    bits are an R1 $00 (flagged as a possible busy tail after commands that can leave the card
    busy), a shorter run up to 1s at the end of the byte is a rise (not an R1), a shorter run
    followed by a later 0 in the byte is a low-run (ambiguous), a longer one is held low;
  * a read's token (a $FE start token, confirmed only when its block's CRC-16 holds, or a data
    error token) and its data phase, placed by the whole-bit shift (within 7 bits of the driver's
    first data bit) at which the block's CRC-16 holds, with the card's first two bytes beside the
    driver's. Shifts that start before the token's last bit are dropped, and windows that differ
    only by zero bits at both ends are one alignment, not several;
  * a write's data response, found as xxx0sss1 on the card's grid beside the driver's byte; every
    valid reading is kept, and readings of different status are never reduced to one.
These are facts, flagged in the report; they add no tier-1 check and change no exit status.

REPEATS, AND WHAT COUNTS AS ONE
-------------------------------
A repeat is the same call in the same BUILD: the same program layout. Spin2 timing follows the hub
addresses of the code and data it touches, so two builds of one vehicle that differ only in a
test's own code can put the same driver gap tens of sysclks apart, the same each time either runs.
A build is named by the layout its transcript prints at start-up (layout_of): every cog's INIT
addresses and, on the recorder, its REC S0 data end and VAR address. The spread across repeats
that can make a gap UNEXPLAINED is taken inside one build. Between builds the medians are
reported as the gap's layout sensitivity, which is a fact about placement, never a spread.
Within one build a driver gap may spread by the hub-slot jitter plus one SCK period, because each
byte starts on the smart pin's own period boundary, so a code path whose length moves by the
jitter can cross one boundary. This is the same alignment the cross-clock test allows at each
clock. The CS-high gap between transactions has no SCK edge and gets the jitter alone.
A card-wait span (first poll byte to the byte that ends the wait) is a length the card chooses:
it is reported with its range, and is never UNEXPLAINED for varying. The poll cadence inside it is
a driver gap and is judged as one.

This tool describes. It names no change and ranks nothing as worth doing.

Run:  python3 tools/bus_audit.py tools/logs/SD_bus_transaction_audit_*.log tools/logs/SD_bus_capture_*.log
      python3 tools/bus_audit.py DIR [DIR ...] --json
Exit: 0 report produced, 1 a tier-1 check or a no-idle burst check FAILED, 2 bad usage or no
VALID capture.
"""

import argparse
import bisect
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cap_decode  # noqa: E402
import cap_extract  # noqa: E402
import cap_measure  # noqa: E402
import cap_synth  # noqa: E402
import capture_inventory as ci  # noqa: E402
import rec_extract  # noqa: E402

# ---------------------------------------------------------------------------
# Tolerances. Every one is printed in the report header.
# ---------------------------------------------------------------------------
# Hub-slot jitter: the audit plan's figure, and the largest difference two clean repeats of one
# gap showed (a 7-sysclk quantum, the half-period-7 grid phase). Across repeats of one build a gap
# with an SCK edge at either end may also cross one SCK period boundary (see REPEATS above), so its
# spread limit is this plus one period; a gap with no SCK edge (GRID_FREE_GAPS) gets this alone.
HUB_JITTER_SYSCLKS = 8
GRID_FREE_GAPS = ("CS high",)
# The CS-high gap from the guard CMD13 to a scenario's first transaction spans the caller's code
# between two API calls. Plan D3 rules the caller's time out as bus time: it is reported, never
# judged for spread.
API_BOUNDARY = "between (API boundary, not bus time):"
# The cross-clock DRIVER test has its own tolerance. The 8 above is the spread between repeats at
# one clock. Between two clocks a driver gap also moves by up to one SCK period at each byte
# boundary, because the smart pin starts the next byte on its own period boundary (half-period 7
# at 320 MHz, 5 at 250), so: DRIVER when |a - b| <= max(8 + 2 x hp_max, 3% of the larger), 22
# sysclks or 3% at hp_max 7. A card gap moves 22% in sysclks between 320 and 250 MHz and a
# driver gap at most 3%, so with the card test below the two cannot overlap on a gap long
# enough to measure; a gap passing both stays UNCLASSIFIED.
DRIVER_REL_TOL = 0.03
# The two-clock arithmetic was written for clocks about 22% apart (320 and 250 MHz). Its two tests
# separate a card gap from a driver gap only by how far the clock moved: a card gap changes by that
# fraction in sysclks and a driver gap by that fraction in microseconds, and each test tolerates
# DRIVER_REL_TOL or CARD_REL_TOL (3% and 10%) of the larger value. Two clocks closer than this
# fraction of the higher one (300 against 320 MHz is 6%) leave a gap of either owner inside both
# tolerances, or push one owner through the other's test, so classify() declines to attribute.
MIN_CLOCK_SEPARATION = 0.15
# A card gap is constant in microseconds. A driver gap of any length reads 1.28 times longer in
# microseconds at 250 MHz than at 320 MHz, so the two hypotheses differ by 28% of the value at
# every length. The card side is allowed 10%: more than ten times the 0.9% the card's own token
# latency varied between runs, and well under the 28% a driver gap shows.
CARD_REL_TOL = 0.10
# Below this the relative test cannot be resolved (about 16 sysclks at 320 MHz); a gap that
# short at both clocks passes the driver test as well and is reported ambiguous.
CARD_ABS_TOL_US = 0.05
# A rise-to-rise interval longer than this many SCK periods ends a run of clocks. A run must end
# on an 8-clock boundary counted from the CS fall.
SPLIT_FACTOR = 1.5
# Inside a bulk payload every rise-to-rise interval must equal the SCK period exactly: the
# period is an even number of sysclks and the SCK is generated by the smart pin, so a one-sample
# difference is an idle sample, not quantisation.
BURST_TOL_SAMPLES = 0
# Clocks issued with CS high are grouped into one burst while neighbouring rises are within this
# many microseconds (the interpreter's byte-to-byte gap is about 5 us).
BURST_GAP_US = 12.0
# A CS-high burst whose rises are this far apart is the bit-banged power-up flush (20 us per
# clock). It is recorded and not tested for whole bytes.
BITBANG_PITCH_US = 15.0
# The recorder's first sample of a segment lands 16 to 29 sysclks after the segment's opening edge
# (the audit plan's blind-spot figure). SCK rises inside that span are not in the capture, so a run
# of CS-high clocks that opens a segment can lose its first clocks. The bound is the larger figure.
SEGMENT_BLIND_SPOT_SYSCLKS = 29
# The card identification clock, and the step a slower clock's label is rounded to (the labels of
# one frequency at two system clocks must agree for the pair to be classified).
IDENTIFY_KHZ = 400
IDENTIFY_KHZ_TOL = 40
SLOW_KHZ_STEP = 100
# A final rise in a CS-high burst counts as a pin release (SCK floating high when its pin is
# cleared) rather than a clock when its interval from the previous rise differs from the burst's
# pitch by more than the hub-jitter tolerance and another pin changes state within this many
# samples of it.
RELEASE_NEIGHBOUR_SAMPLES = 1

# The one deliberate wire fault the driver produces: the init command-CRC probe. A tier-1 CRC
# failure is classified EXPECTED only when the wire proves the fault was meant (see
# crc7_deliberate); the constants name the evidence. No scenario sends a wrong data CRC.
CRC7_ONE_BIT_ERROR = 0x02          # the driver's probe flips this bit of the command CRC-7
CRC_PROBE_COMMAND = 16             # the command the probe sends
R1_COM_CRC_ERROR = 0x08            # R1 bit 3: the card saw a bad command CRC

# The other deliberate fault: a CMD17 whose streamer burst the test hook starves. The hook delivers
# STALL_CLOCKS SCK clocks after the start token (512 payload bytes, no CRC byte), then the read
# waits with CS low and no clock before it deselects, so the recorder closes the segment on that
# quiet with the envelope still open and the CS rise opens the next segment. The scenarios that
# carry it (the recording builds of the error-injection suite) are named by the capture's scenario
# id. The read is EXPECTED only when stall_verdict finds the whole shape; a stall-shaped envelope
# is the first CMD17 or CMD18 of a capture of those scenarios with no complete data block that is
# open at its segment's end or cut inside its block. Its row is STALL_CHECK, and the instance
# takes the kind suffix of its verdict (EXPECTED, FAIL or NOT CHECKED), so no stall-shaped read
# is pooled with an ordinary one and none feeds the hot-path ranking.
STALL_SCENARIOS = ("W41", "W41d", "W41h")
STALL_CLOCKS = 8 * 512
STALL_CHECK = "stalled read block"
STALL_KIND_SUFFIX = {"EXPECTED": " (deliberate stall)", "FAIL": " (stall, failed)",
                     "NOT CHECKED": " (stall, not checked)"}
# The driver's bound on the streamer wait: XFI_POLL_LIMIT (16,000,000, in
# src/micro_sd_fat32_fs.spin2) passes of a POLLXFI loop of 8 sysclks each, a fixed count and not a
# timer. The loop starts at XINIT, before the burst's clocks finish, so the CS-low hold from the
# last clock to the CS rise is the whole wait (STALL_HOLD_SYSCLKS) less the burst's own duration
# plus the pin teardown after the wait. expected_hold() is that figure with the burst measured from
# the capture's clock rises; the teardown (a few dozen instructions) is not added, and falls well
# inside STALL_HOLD_TOLERANCE, a fraction of the expected hold. The recorder places the two ends
# of the hold to within a few samples.
XFI_POLL_LIMIT = 16_000_000
XFI_POLL_PASS_SYSCLKS = 8
STALL_HOLD_SYSCLKS = XFI_POLL_LIMIT * XFI_POLL_PASS_SYSCLKS
STALL_HOLD_TOLERANCE = 0.01


def expected_hold(burst_sysclks):
    """The CS-low hold, in sysclks, from the last clock of a stalled burst to the CS rise: the
    driver's whole bounded wait less the time the burst's clocks already took."""
    return STALL_HOLD_SYSCLKS - burst_sysclks

HOT_COMMANDS = (17, 18, 24, 25, 13)
REG_LEN = {9: 16, 10: 16, 51: 8, 13: 64, 6: 64}
DATA_COMMANDS = (17, 18, 24, 25)

KIND_NAMES = {
    0: "CMD0 go idle (I4)", 8: "CMD8 interface condition (I5)", 12: "CMD12 stop (I3/S2)",
    13: "CMD13 status (S1)", 17: "CMD17 single-block read (R1)",
    18: "CMD18 multi-block read (R2)", 23: "CMD23 block count",
    24: "CMD24 single-block write (W1)", 25: "CMD25 multi-block write (W2)",
    55: "CMD55 app prefix (I6/APP)", 58: "CMD58 read OCR (I7)", 59: "CMD59 CRC (I16/LC1)",
    9: "CMD9 CSD (G1)", 10: "CMD10 CID (G1)", 51: "ACMD51 SCR (G1)", 6: "CMD6 (SP1-3)",
}

PASS, FAIL, NOT_CHECKED, NA = "PASS", "FAIL", "NOT CHECKED", "N/A"
EXPECTED = "EXPECTED"      # a deliberate fault the wire proves was meant (never counted as a FAIL)
DRIVER, CARD, MIXED, UNCLASSIFIED, NONE = "DRIVER", "CARD", "MIXED", "UNCLASSIFIED", "NONE"

# role (after any 'n:' continuation prefix) -> stage
STAGE_OF = {
    "pre": "pre-select", "ncr": "R1 wait", "r1": "R1 wait", "tail": "response tail",
    "tpoll": "token wait", "token": "token wait", "etok": "token wait", "payload": "payload",
    "data": "register data", "crc": "CRC", "wpre": "write start", "stok": "write start",
    "dpoll": "data-response wait", "dresp": "data-response wait", "busy": "busy wait",
    "brel": "busy wait", "spre": "stop prefix", "stop": "stop token", "trail": "trailing",
    "unk": "unframed",
}
WAIT_STAGES = ("R1 wait", "token wait", "data-response wait", "busy wait")
TERMINATORS = {"R1 wait": "r1", "token wait": "token", "data-response wait": "dresp",
               "busy wait": "brel"}
BLOCK_STAGES = ("token wait", "payload", "CRC", "write start", "data-response wait",
                "busy wait")
CRC_STAGE_REG = "register data"


def median(values):
    ordered = sorted(values)
    n = len(ordered)
    if not n:
        return None
    if n % 2:
        return ordered[n // 2]
    return (ordered[n // 2 - 1] + ordered[n // 2]) / 2.0


def modal(values):
    counts = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    if not counts:
        return None
    return max(counts.items(), key=lambda kv: (kv[1], -kv[0]))[0]


def stats_of(values):
    if not values:
        return None
    return {"n": len(values), "median": median(values), "min": min(values),
            "max": max(values), "spread": max(values) - min(values)}


def num(v):
    if v is None:
        return "-"
    if isinstance(v, float) and v != int(v):
        return "%.1f" % v
    return "{:,}".format(int(v))


def us_of(sysclks, mhz):
    return None if sysclks is None or not mhz else sysclks / float(mhz)


def usf(v):
    return "-" if v is None else "%.2f" % v


# ---------------------------------------------------------------------------
# The SCK period, read off the wire
# ---------------------------------------------------------------------------
def rises_between(rises, lo, hi):
    a = bisect.bisect_left(rises, lo)
    b = len(rises) if hi is None else bisect.bisect_left(rises, hi)
    return rises[a:b]


def period_from_rises(rises):
    """The modal rise-to-rise interval, in samples: seven of every eight intervals in a byte are
    one SCK period, whatever the gaps between bytes."""
    return modal([b - a for a, b in zip(rises, rises[1:]) if b > a])


def wire_period(capture):
    """The SCK period of a loaded capture in samples, from the CS-low rises, or None."""
    rises, _ = cap_decode.signal_edges(capture.samples, capture.chan.sck)
    deltas = []
    for env in cap_decode.cs_envelopes(capture):
        inside = rises_between(rises, env.cs_fall, env.cs_rise)
        deltas += [b - a for a, b in zip(inside, inside[1:]) if b > a]
    return modal(deltas)


# ---------------------------------------------------------------------------
# Giving every byte of an envelope a role
# ---------------------------------------------------------------------------
class Shape(object):
    def __init__(self, n):
        self.roles = ["unk"] * n
        self.blk = [0] * n
        self.frames = []
        self.blocks = []
        self.nblocks = 0
        self.truncated = False
        self.multi = False          # a multi-block command: its blocks are numbered even when
        #                             the window cut the envelope after the first
        self.register = False       # a register data token was seen (its payload may be cut)
        self.stop_first = None      # first byte of the CMD12 sent in a CMD18 envelope


def _put(sh, k, role, blk=0):
    sh.roles[k] = role
    sh.blk[k] = blk


def _looks_like_cmd(b, k):
    return len(b) - k >= 6 and (b[k].mosi & 0xC0) == 0x40 and (b[k + 5].mosi & 1) == 1


def _crc7_ok(frame):
    return frame[5] == ((cap_synth.crc7_command(frame[:5]) << 1) | 1)


def crc7_deliberate(frame):
    """True when a command frame's bad CRC-7 is the driver's probe: the command is the probe's, the
    wire byte is the correct one with exactly the probe's bit inverted, and the card's R1 carries
    the CRC-error bit. All three are on the wire; none is taken from the scenario."""
    r1 = frame["r1"]
    return (not frame["crc7_ok"] and frame["cmd"] == CRC_PROBE_COMMAND
            and frame["crc7_seen"] ^ frame["crc7_expected"] == CRC7_ONE_BIT_ERROR
            and r1 is not None and bool(r1 & R1_COM_CRC_ERROR))


def _find_valid_frame(b, lo, hi):
    for k in range(lo, hi - 5):
        if _looks_like_cmd(b, k) and _crc7_ok(bytes(x.mosi for x in b[k:k + 6])):
            return k
    return None


def _register_follows(b, i):
    """True when the first byte after the R1 that the card does not leave idle is a data token.
    A CMD13 that carries a register (the SD status) polls for the token; a plain status check
    sends its second status byte instead. The payload after the token may be cut by the window."""
    n = len(b)
    j = i
    while j < n and b[j].miso == 0xFF:
        j += 1
    return j < n and b[j].miso == 0xFE


def _stop_frame_at(b, i, n):
    """Index of a CMD12 frame with a valid CRC-7 that follows the bytes from i with MOSI idle,
    or None. A CMD18 envelope carries it after the last block."""
    m = i
    while m < n and b[m].mosi == 0xFF:
        m += 1
    if m + 6 <= n and _looks_like_cmd(b, m) and (b[m].mosi & 0x3F) == 12 and \
            _crc7_ok(bytes(x.mosi for x in b[m:m + 6])):
        return m
    return None


def _record_block(sh, kind, blk, b, first, last, crc_first, lane, pre):
    payload = bytes(getattr(b[k], lane) for k in range(first, last + 1))
    seen = (getattr(b[crc_first], lane) << 8) | getattr(b[crc_first + 1], lane)
    want = cap_synth.crc16_ccitt_zero(payload)
    sh.blocks.append({"kind": kind, "blk": blk, "first": first, "last": last,
                      "crc_first": crc_first, "crc_seen": seen, "crc_expected": want,
                      "crc_ok": seen == want})


def _put_cut_block(sh, tok, end, pre, blk):
    """A block whose end the capture cut off, token at `tok`, bytes up to `end`: at most 512
    payload bytes, then the CRC bytes that made it into the window. Labelling every byte after
    the token as payload would turn the payload-to-CRC gap into an 'inter-byte' gap."""
    pay_end = min(end, tok + 513)
    for k in range(tok + 1, pay_end):
        _put(sh, k, pre + "payload", blk)
    for k in range(pay_end, min(end, tok + 515)):
        _put(sh, k, pre + "crc", blk)
    sh.truncated = True


def _scan_read(sh, b, i, n, cmd, pre):
    blocks = 0
    while True:
        if cmd == 18:
            # the stop command follows the last block in the same envelope: it ends this scan, and
            # the envelope loop names its bytes as a continuation frame
            m = _stop_frame_at(b, i, n)
            if m is not None and not any(b[x].miso == 0xFE for x in range(i, m)):
                if blocks:
                    return i
                for k in range(i, m):
                    _put(sh, k, pre + "tpoll", 1)
                return m
        j = i
        while j < n and b[j].miso == 0xFF:
            j += 1
        if j >= n:
            for k in range(i, n):
                _put(sh, k, "trail" if blocks else pre + "tpoll", 0 if blocks else blocks + 1)
            return n
        for k in range(i, j):
            _put(sh, k, pre + "tpoll", blocks + 1)
        if b[j].miso != 0xFE:
            _put(sh, j, pre + "etok", blocks + 1)
            return j + 1
        blocks += 1
        sh.nblocks = max(sh.nblocks, blocks)
        _put(sh, j, pre + "token", blocks)
        if j + 1 + 514 <= n:
            for k in range(j + 1, j + 513):
                _put(sh, k, pre + "payload", blocks)
            _put(sh, j + 513, pre + "crc", blocks)
            _put(sh, j + 514, pre + "crc", blocks)
            _record_block(sh, "read", blocks, b, j + 1, j + 512, j + 513, "miso", pre)
            i = j + 515
            if cmd == 17:
                return i
            continue
        stop = _find_valid_frame(b, j + 1, n)
        end = stop if stop is not None else n
        _put_cut_block(sh, j, end, pre, blocks)
        return end


def _scan_busy_tail(sh, b, k, n, pre, blk):
    """Busy bytes (MISO low) then the release byte, from index k. Returns the next index."""
    z = k
    while z < n and b[z].miso == 0x00:
        _put(sh, z, pre + "busy", blk)
        z += 1
    if z < n and z > k:
        _put(sh, z, pre + "brel", blk)
        z += 1
    return z


def _scan_write(sh, b, i, n, cmd, pre):
    blocks = 0
    while True:
        j = i
        while j < n and b[j].mosi == 0xFF:
            j += 1
        if j >= n:
            for k in range(i, n):
                _put(sh, k, "trail" if blocks else pre + "wpre", 0 if blocks else 1)
            return n
        tok = b[j].mosi
        if tok == 0xFD:
            for k in range(i, j):
                _put(sh, k, pre + "wpre", 0)
            _put(sh, j, pre + "stop", 0)
            s = j + 1
            while s < n and b[s].miso != 0 and s - (j + 1) < 2:
                _put(sh, s, pre + "spre", 0)
                s += 1
            return _scan_busy_tail(sh, b, s, n, pre, 0)
        if tok not in (0xFE, 0xFC):
            for k in range(i, n):
                _put(sh, k, "unk")
            return n
        blocks += 1
        sh.nblocks = max(sh.nblocks, blocks)
        for k in range(i, j):
            _put(sh, k, pre + "wpre", blocks)
        _put(sh, j, pre + "stok", blocks)
        if j + 1 + 514 > n:
            _put_cut_block(sh, j, n, pre, blocks)
            return n
        for k in range(j + 1, j + 513):
            _put(sh, k, pre + "payload", blocks)
        _put(sh, j + 513, pre + "crc", blocks)
        _put(sh, j + 514, pre + "crc", blocks)
        _record_block(sh, "write", blocks, b, j + 1, j + 512, j + 513, "mosi", pre)
        k = j + 515
        d = k
        while d < n and (b[d].miso & 0x11) != 0x01:
            d += 1
        for x in range(k, d):
            _put(sh, x, pre + "dpoll", blocks)
        if d >= n:
            return n
        _put(sh, d, pre + "dresp", blocks)
        sh.blocks[-1]["response"] = b[d].miso
        i = _scan_busy_tail(sh, b, d + 1, n, pre, blocks)
        if cmd == 24:
            return i


def _scan_reg(sh, b, i, n, cmd, pre):
    want = REG_LEN[cmd]
    j = i
    while j < n and b[j].miso == 0xFF:
        j += 1
    for k in range(i, min(j, n)):
        _put(sh, k, pre + "tpoll", 1)
    if j >= n or b[j].miso != 0xFE:
        if j < n:
            _put(sh, j, pre + "etok", 1)
            return j + 1
        return n
    _put(sh, j, pre + "token", 1)
    sh.register = True
    if j + 1 + want + 2 > n:
        for k in range(j + 1, n):
            _put(sh, k, pre + "data", 1)
        sh.truncated = True
        return n
    for k in range(j + 1, j + 1 + want):
        _put(sh, k, pre + "data", 1)
    _put(sh, j + 1 + want, pre + "crc", 1)
    _put(sh, j + 2 + want, pre + "crc", 1)
    _record_block(sh, "register", 1, b, j + 1, j + want, j + 1 + want, "miso", pre)
    return j + 3 + want


def _scan_frame(sh, b, s, pre):
    n = len(b)
    frame = bytes(x.mosi for x in b[s:s + 6])
    cmd = frame[0] & 0x3F
    rec = {"cmd": cmd, "first": s, "continuation": bool(pre), "crc7_ok": _crc7_ok(frame),
           "crc7_seen": frame[5], "crc7_expected": (cap_synth.crc7_command(frame[:5]) << 1) | 1,
           "arg": int.from_bytes(frame[1:5], "big"), "r1": None, "r1_byte": None}
    sh.frames.append(rec)
    for k in range(6):
        _put(sh, s + k, "%scmd%d" % (pre, k))
    i = s + 6
    while i < n and (b[i].miso & 0x80):
        _put(sh, i, pre + "ncr")
        i += 1
    if i >= n:
        return n
    _put(sh, i, pre + "r1")
    rec["r1"], rec["r1_byte"] = b[i].miso, i
    i += 1
    extra = 4 if cmd in (8, 58) else 0
    if cmd == 13 and not _register_follows(b, i):
        extra = 1
    for _ in range(extra):
        if i < n:
            _put(sh, i, pre + "tail")
            i += 1
    if cmd in (17, 18):
        return _scan_read(sh, b, i, n, cmd, pre)
    if cmd in (24, 25):
        return _scan_write(sh, b, i, n, cmd, pre)
    if cmd in REG_LEN and (cmd != 13 or _register_follows(b, i)):
        return _scan_reg(sh, b, i, n, cmd, pre)
    return _scan_busy_tail(sh, b, i, n, pre, 0)


def shape_envelope(txn, cut=False):
    """Roles for every byte of a transaction's envelope, found from the wire alone. `cut` says the
    envelope's start was overwritten (its first bytes are wherever the surviving ring begins), so
    a first command frame is accepted only when its CRC-7 is valid; anything else is a fragment."""
    b = txn.bytes
    n = len(b)
    sh = Shape(n)
    i = 0
    while i < n and b[i].mosi == 0xFF:
        _put(sh, i, "pre")
        i += 1
    pre = ""
    count = 0
    while i < n:
        if not _looks_like_cmd(b, i) or (
                cut and count == 0 and not _crc7_ok(bytes(x.mosi for x in b[i:i + 6]))):
            for k in range(i, n):
                _put(sh, k, "unk")
            break
        i = _scan_frame(sh, b, i, pre)
        count += 1
        pre = "n:"
        k = i
        while k < n and b[k].mosi == 0xFF:
            k += 1
        if k < n and _looks_like_cmd(b, k):
            if sh.stop_first is None and sh.frames[-1]["cmd"] == 18 and \
                    (b[k].mosi & 0x3F) == 12 and _crc7_ok(bytes(x.mosi for x in b[k:k + 6])):
                sh.stop_first = i
            for x in range(i, k):
                _put(sh, x, "n:pre")
            i = k
            continue
        for x in range(i, k):
            _put(sh, x, "trail")
        for x in range(k, n):
            _put(sh, x, "unk")
        break
    sh.multi = bool(sh.frames) and sh.frames[0]["cmd"] in (18, 25)
    return sh


# ---------------------------------------------------------------------------
# The card's bit grid: what the host's byte grid hides
# ---------------------------------------------------------------------------
# The roles above are found on the HOST's byte grid (eight SCK rises a byte, counted from the CS
# fall). The card does not know that grid: it shifts its bits out one a clock, and a reply, a
# token or a block may begin at any bit. wire_analysis() reads the same MISO bits with no byte
# boundary at all and says where each thing starts against the host's grid. Nothing here changes
# a role, a gap or a tier-1 verdict; it only adds fields.
#
# Facts used (SD Physical Layer Simplified Specification 9.10, DOCs/Specs/Part1PhysicalLayer.txt):
#   * R1 is one byte and its MSB is always 0 (7.3.2.1), so its start bit is a 0 that follows a 1;
#   * R2, the answer to SEND_STATUS (CMD13), is two bytes, the first being R1 (7.3.2.3);
#   * a start-block token is $FE, 1111 1110 (7.3.3.2);
#   * a data error token is 0000 xxxx, the low four bits the R2 error bits (7.3.3.3);
#   * a data response token is xxx0sss1, sss 010 accepted, 101 CRC error, 110 write error (7.3.3.1);
#   * the response timeout NCR is 0 to 8 bytes in SPI mode: the driver's own NCR_MAX_BYTES = 8
#     (src/micro_sd_fat32_fs.spin2:797), which cites the Physical Layer's SPI timing table; the
#     Simplified Specification names NCR and leaves the count out.
#
# One sign convention for every offset and shift: LATE is positive. A reply 2 bits "late" against
# the byte grid starts 2 bits after a byte boundary; a block "late" by n bits against the driver's
# first data bit starts n bits after it (the driver's grid is n bits early). A reply is "late" in
# the NCR sense when its start bit comes more than LATE_BITS after the frame's last bit.
NCR_MAX_BYTES = 8
LATE_BITS = 8 * NCR_MAX_BYTES   # NCR 0..8 bytes: the start bit within 64 bits of the frame's end
TOKEN_START_BLOCK = 0xFE
RESPONSE_STATUS = {0b010: "accepted", 0b101: "CRC error", 0b110: "write error"}
ERROR_TOKEN_BITS = ("error", "CC error", "card ECC failed", "out of range")     # bit 0 up
SHIFT_SEARCH_BITS = 7           # a data block is looked for within this many whole bits of the driver's
SHIFTS_TOTAL = 2 * SHIFT_SEARCH_BITS + 1
BLOCK_BITS = 512 * 8
CRC_BITS = 16
R2_COMMAND = 13
WIDE_REPLY_BYTES = {13: 2, 8: 5, 58: 5}     # CMD13 R2, CMD8 R7, CMD58 R3: bytes from the R1 start
REPLY_NAMES = {13: "R2", 8: "R7", 58: "R3"}
R1B_COMMANDS = (12, 28, 29, 38)             # commands whose R1 may be followed by busy (line low)


def _lane_bits(byte_list, lane):
    out = []
    for x in byte_list:
        v = getattr(x, lane)
        out.extend((v >> k) & 1 for k in range(7, -1, -1))
    return out


def _bits_value(bits, start, count):
    v = 0
    for x in bits[start:start + count]:
        v = (v << 1) | x
    return v


def _pack_bits(bits, start, nbytes):
    return bytes(_bits_value(bits, start + 8 * i, 8) for i in range(nbytes))


def _first_falling_edge(bits, lo, hi):
    """Index of the first 0 in bits[lo:hi] whose predecessor is 1: a start bit."""
    for i in range(max(lo, 1), hi):
        if bits[i] == 0 and bits[i - 1] == 1:
            return i
    return None


def _first_zero(bits, lo, hi):
    for i in range(lo, hi):
        if bits[i] == 0:
            return i
    return None


def _shift_order():
    order = [0]
    for k in range(1, SHIFT_SEARCH_BITS + 1):
        order += [k, -k]
    return order


def _marginal(b, *bit_positions):
    """The decoder's marginal count (data edges that landed on a sampling rise) summed over the
    distinct bytes holding the given bits; a byte with no such count (a fake byte) adds 0."""
    seen = set()
    total = 0
    for p in bit_positions:
        k = p // 8
        if 0 <= k < len(b) and k not in seen:
            seen.add(k)
            total += getattr(b[k], "marginal", 0)
    return total


def _marginal_span(b, lo_bit, hi_bit):
    """The marginal count summed over every byte holding a bit in [lo_bit, hi_bit)."""
    return _marginal(b, *range(max(lo_bit, 0), hi_bit, 8), hi_bit - 1)


def _marginal_flag(n):
    return ("edge marginal (%d data edge(s) in the byte(s) holding it landed on a sampling rise)"
            % n)


def _reply_start_fields(bits, b, f, st, fs, wide_reply):
    """The fields of an R1 whose start bit is bit `st` of the envelope's MISO stream, the frame
    having ended at bit `fs`."""
    n_bits = len(bits)
    grid_first = f["first"] + 6
    out = {"start_bit": st, "byte_index": st // 8, "bit_offset": st % 8,
           "ncr": st // 8 - grid_first, "on_grid": st % 8 == 0,
           "complete": st + 8 <= n_bits, "bits_after_frame": st - fs,
           "marginal": _marginal_span(b, st - 1, st + 8)}
    out["late"] = st - fs > LATE_BITS
    if out["complete"]:
        out["r1"] = _bits_value(bits, st, 8)
        out["r1_matches_driver"] = f["r1"] == out["r1"]
        out["next_byte"] = _bits_value(bits, st + 8, 8) if st + 16 <= n_bits else None
    else:
        out["r1"], out["r1_matches_driver"], out["next_byte"] = None, None, None
    flags = []
    if not out["on_grid"]:
        flags.append("off-grid: the R1 is %d bit(s) late against the byte grid (it starts at bit %d "
                     "of byte %d)" % (st % 8, st % 8, st // 8))
    if out["late"]:
        flags.append("late: the R1 starts %d bit(s) after the frame, past the NCR limit of %d bits "
                     "(%d bytes)" % (st - fs, LATE_BITS, NCR_MAX_BYTES))
    if out["marginal"]:
        flags.append(_marginal_flag(out["marginal"]))
    if not out["complete"]:
        flags.append("R1 cut by the capture")
    elif f["r1"] != out["r1"]:
        flags.append("the driver's R1 byte is %s, the card's is $%02X" % (
            "absent" if f["r1"] is None else "$%02X" % f["r1"], out["r1"]))
    wide = WIDE_REPLY_BYTES.get(f["cmd"]) if wide_reply else None
    if wide and out["complete"] and st + 8 * wide <= n_bits:
        out["reply_bits"] = 8 * wide
        out["reply"] = _bits_value(bits, st, 8 * wide)
        k = f["r1_byte"]
        drv = None
        if k is not None and k + wide <= len(b):
            drv = 0
            for x in b[k:k + wide]:
                drv = (drv << 8) | x.miso
        out["driver_reply"] = drv
        if f["cmd"] == R2_COMMAND:
            out["r2"], out["driver_r2"] = out["reply"], drv
        if drv is not None and drv != out["reply"]:
            flags.append("%s on the card's grid is $%0*X, the driver's bytes read $%0*X" % (
                REPLY_NAMES[f["cmd"]], 2 * wide, out["reply"], 2 * wide, drv))
    out["flags"] = flags
    return out


def _streaming_before(bits, sh, fi, f):
    """Why a stop command's reply may be card data, or None: the capture shows the card was
    streaming. That is a CMD12 sent after read data in the same envelope (a CMD18's blocks), or
    any 0 bit in the 16 bits just before the frame (an idle card leaves 1s)."""
    if fi > 0 and sh.frames[0]["cmd"] in (17, 18) and sh.nblocks > 0:
        return "the stop follows read data in this envelope"
    start = f["first"] * 8
    if any(x == 0 for x in bits[max(0, start - 16):start]):
        return "0 bits in the 16 bits before the stop frame"
    return None


def _scan_reply(bits, b, sh, fi, fs, fe):
    """The first reply after command frame `fi`, which ended at bit fs, looked for in bits[fs:fe].
    A CMD12 is marked possibly-data only when the capture shows the card streaming before it
    (see _streaming_before): the stuff byte and streamed bytes can hold 0 bits, so a start bit
    found there may not be the R1's. A stop sent to an idle card is not marked."""
    f = sh.frames[fi]
    rep = _scan_reply_core(bits, b, sh, f, fs, fe)
    why = _streaming_before(bits, sh, fi, f) if f["cmd"] == 12 else None
    if why:
        rep["possibly_data"] = True
        rep["flags"].append("possibly data (%s): the stuff byte and streamed bytes can hold 0 "
                            "bits, so the start bit found here may not be the R1's" % why)
    return rep


def _scan_reply_core(bits, b, sh, f, fs, fe):
    n_bits = len(bits)
    rep = {"cmd": f["cmd"], "frame_byte": f["first"], "continuation": f["continuation"],
           "window_bits": fe - fs, "driver_r1": f["r1"], "driver_r1_byte": f["r1_byte"],
           "kind": "none", "flags": []}
    low_at_end = bits[fs - 1] == 0
    rep["line_low_at_frame_end"] = low_at_end
    # CMD13's reply is a two-byte R2 unless an SD-status register follows (ACMD13: R1 only), judged
    # as _scan_frame judges it, from the byte after the driver's R1
    wide = not (f["cmd"] == R2_COMMAND and f["r1_byte"] is not None
                and _register_follows(b, f["r1_byte"] + 1))
    has_next = f is not sh.frames[-1]
    if fs >= fe:
        if has_next:
            rep["kind"] = "cut-by-next-frame"
            rep["flags"].append("cut by the next frame: the next command frame starts where this "
                                "one ends, so the reply is not in the capture")
        else:
            rep["kind"] = "not-captured"
            rep["flags"].append("not captured: the capture ends at the command frame, so the "
                                "reply is not in it")
        return rep
    rep["marginal"] = _marginal_span(b, fs - 1, min(fe, fs + LATE_BITS + 8))
    if low_at_end and bits[fs] == 0:
        # The line was already low when the frame ended and stays low: no 1 -> 0 edge opens this
        # reply. A run of exactly 8 low bits is an R1 $00 whose start bit has no edge. A shorter
        # run followed by 1s to the end of the byte is a rise (the first byte of the exchange is
        # 0^low 1^(8 - low)); one followed by a later 0 in the same byte is not a rise and not
        # an R1 that can be told from data; a longer one is the line held low.
        j = fs
        while j < fe and bits[j] == 0:
            j += 1
        low = j - fs
        first = _bits_value(bits, fs, 8) if fs + 8 <= n_bits else None
        if low == 8 and j < fe:
            rep["kind"] = "r1"
            rep.update(_reply_start_fields(bits, b, f, fs, fs, wide))
            rep["edge_less"] = True
            rep["flags"].append("the line was low at the frame's end: this R1's start bit has no 1 "
                                "to 0 edge, so it is read from the first low bit ($00)")
            if f["cmd"] in R1B_COMMANDS:
                rep["could_be_busy"] = True
                rep["flags"].append("could be a busy tail: CMD%d can leave the card busy, and "
                                    "busy holds the line low" % f["cmd"])
            return rep
        rep["low_bits"] = low
        rep["first_byte"] = first
        rest_high = j < fe and low < 8 and fs + 8 <= n_bits and all(bits[j:fs + 8])
        if j < fe and low < 8 and not rest_high:
            rep["kind"] = "low-run"
            rep["ambiguous"] = True
            rep["alt_r1"] = first
            rep["flags"].append("ambiguous: the line was low at the frame's end for %d bit(s) and "
                                "a 0 follows later in the byte ($%02X): neither a rise nor an R1 "
                                "that can be told from card data" % (
                                    low, first if first is not None else 0))
            if rep["marginal"]:
                rep["flags"].append(_marginal_flag(rep["marginal"]))
            return rep
        rep["kind"] = "rise" if low < 8 and j < fe else "held-low"
        if rep["kind"] == "rise":
            rep["rise_bit"] = j
            rep["flags"].append("rise: the line was low at the frame's end and rose after %d "
                                "low bit(s) with no start bit" % low)
            # $7F, $3F, $1F and $0F..$01 are all legal R1 bytes on the wire, so no length of low
            # run makes this certain
            rep["ambiguous"] = True
            rep["alt_r1"] = first
            rep["flags"].append("ambiguous: a rise, or an R1 $%02X starting on the grid with "
                                "the line already low" % first)
        else:
            rep["flags"].append("held low through %d bit(s) after the frame" % low)
        # an R1 after the rise is looked for only where an R1 may start (the NCR window), never
        # further out, where the bits can be card data
        later = _first_falling_edge(bits, j, min(fe, fs + LATE_BITS + 1)) if j < fe else None
        if later is not None:
            rep["after"] = _reply_start_fields(bits, b, f, later, fs, wide)
        if rep["marginal"]:
            rep["flags"].append(_marginal_flag(rep["marginal"]))
        return rep
    st = _first_falling_edge(bits, fs, fe)
    if st is None:
        if has_next and fe - fs <= LATE_BITS:
            rep["kind"] = "cut-by-next-frame"
            rep["flags"].append("cut by the next frame: no reply start bit in the %d bit(s) before "
                                "the next command frame, a window shorter than the NCR limit" %
                                (fe - fs))
        else:
            rep["flags"].append("no reply start bit in the %d bit(s) after the frame" % (fe - fs))
        if rep["marginal"]:
            rep["flags"].append(_marginal_flag(rep["marginal"]))
        return rep
    rep["kind"] = "r1"
    rep.update(_reply_start_fields(bits, b, f, st, fs, wide))
    return rep


def _read_blocks(bits, b, sh, f, fe, pos, out):
    """Tokens and data phases of a read command, from bit `pos` (the end of its R1)."""
    n_bits = len(bits)
    fe_byte = fe // 8
    blk = 0
    while True:
        z = _first_zero(bits, pos, fe)
        if z is None:
            if blk == 0:
                out["tokens"].append({"cmd": f["cmd"], "block": 1, "kind": "none",
                                      "flags": ["no token in the %d bit(s) after the R1" %
                                                (fe - pos)]})
            return
        blk += 1
        # Two readings of what the first 0 after the R1 begins: a start token ($FE: seven 1s then
        # this 0) whose block follows, or a data error token (0000 xxxx) that starts at this 0.
        # The start reading is confirmed only when the block after it passes its CRC-16.
        start_cand = z - pos >= 7
        start = z - 7 if start_cand else z
        tok = {"cmd": f["cmd"], "block": blk, "start_bit": start, "byte_index": start // 8,
               "bit_offset": start % 8, "on_grid": start % 8 == 0, "flags": [],
               "value": _bits_value(bits, start, 8) if start + 8 <= n_bits else None,
               "marginal": _marginal(b, z - 1, z), "confirmed": False}
        cands = [k for k in range(f["first"], min(fe_byte, len(sh.roles)))
                 if base_of(sh.roles[k]) in ("token", "etok") and sh.blk[k] == blk]
        tok["driver_token_byte"] = cands[0] if cands else None
        tok["driver_token"] = b[cands[0]].miso if cands else None
        blk_item, nxt, stop = (None, None, True)
        if start_cand:
            blk_item, nxt, stop = _place_block(bits, b, sh, f, fe_byte, blk, z + 1)
        # A data error token is 0000 xxxx with at least one error bit set (7.3.3.3), and the card
        # goes idle after it, so the 8 bits after it are 1s. It is chosen only when the start
        # reading was put to the test and failed (the block could be checked), or no start
        # reading exists; never when the driver's own byte there is $FE; never on a block the
        # capture cut off, where the start reading can neither be confirmed nor refuted.
        err_value = _bits_value(bits, z, 8) if z + 8 <= n_bits else None
        error_ok = (err_value is not None and err_value >> 4 == 0 and err_value & 0x0F != 0
                    and z + 16 <= n_bits and all(bits[z + 8:z + 16]))
        checkable = start_cand and blk_item["shifts_testable"] > 0
        if start_cand and blk_item["crc_aligned"]:
            tok["kind"], tok["confirmed"] = "start", True
        elif error_ok and tok["driver_token"] != TOKEN_START_BLOCK and (checkable or not
                                                                         start_cand):
            tok.update(kind="error", start_bit=z, byte_index=z // 8, bit_offset=z % 8,
                       on_grid=z % 8 == 0, value=err_value)
            names = [n for i, n in enumerate(ERROR_TOKEN_BITS) if (err_value >> i) & 1]
            tok["flags"].append("data error token $%02X (%s)" % (err_value, ", ".join(names)))
            if start_cand:
                tok["ambiguous"] = True
                tok["flags"].append("ambiguous: also a $FE start token whose block fails its "
                                    "CRC-16 at every testable shift")
                blk_item = None
        elif start_cand:
            tok["kind"] = "start"
            tok["confirmable"] = checkable
            if checkable:
                tok["flags"].append("start token unconfirmed: the block after it does not pass "
                                    "its CRC-16 at any testable shift")
            elif tok["driver_token"] == TOKEN_START_BLOCK and tok["on_grid"]:
                # the driver read $FE on the grid and the capture ends inside the block: the token
                # stands on the driver's byte, and the block cannot be checked either way
                tok["basis"] = "the driver's $FE on the byte grid; the block is not in the capture"
            else:
                tok["flags"].append("start token unconfirmed: the capture ends inside the block")
                if error_ok:
                    tok["ambiguous"] = True
                    tok["flags"].append("ambiguous: also a data error token $%02X" % err_value)
        else:
            tok["kind"] = "other"
            tok["flags"].append("not a start-block token: the first 0 after the R1 follows fewer "
                                "than 7 ones, and it does not begin 0000")
        if not tok["on_grid"]:
            tok["flags"].append("off-grid: the token is %d bit(s) late against the byte grid "
                                "(it starts at bit %d of byte %d)" % (
                                    tok["bit_offset"], tok["bit_offset"], tok["byte_index"]))
        if tok["marginal"]:
            tok["flags"].append(_marginal_flag(tok["marginal"]))
        out["tokens"].append(tok)
        if blk_item is not None:
            out["blocks"].append(blk_item)
        if blk_item is None or stop or f["cmd"] != 18 or not tok["confirmed"]:
            return
        pos = nxt


def _resolve_shifts(bits, ref, ds, passing):
    """Reduce the shifts at which a block's CRC-16 holds to the alignments that really differ.

    Two facts about a zero-initialised CRC-16 codeword S (data then CRC, a multiple of the
    generator, whose constant term is 1 so that dividing out a power of x keeps it a multiple):
      * a window that starts before the token's last bit would put a token bit in the data, so
        it cannot be the block (the data follows the token directly): such shifts are dropped;
      * windows a < b both pass when the k = b - a bits before window b are 0 and the last k bits
        of window b are 0, because window a is then window b with k zeros in front and its k
        trailing zeros dropped. Those are one alignment, not two: a block that ends in a 0 CRC bit
        passes one bit to the left too, the extra bit being the token's own last 0.
    Returns (alignments, dropped): each alignment is {"shift_bits": the earliest shift that
    holds, "equivalent": the others that are the same alignment}, and `dropped` the passing shifts
    that start before the token's end. More than one alignment is a real ambiguity."""
    length = BLOCK_BITS + CRC_BITS
    keep = [s for s in passing if ref + s >= ds]
    dropped = [s for s in passing if ref + s < ds]
    groups = []
    for s in keep:
        if groups:
            a = groups[-1][-1]
            if not any(bits[ref + a:ref + s]) and not any(bits[ref + a + length:ref + s + length]):
                groups[-1].append(s)
                continue
        groups.append([s])
    return [{"shift_bits": g[0], "equivalent": g[1:]} for g in groups], dropped


def _place_block(bits, b, sh, f, fe_byte, blk, ds):
    """The data phase after a start token whose last bit is bit ds - 1: every shift within
    SHIFT_SEARCH_BITS of the driver's first data bit (or of ds when the driver found no token) is
    tried against the block's CRC-16, and every shift that holds is reported. Returns (item, the
    bit after the block, stop)."""
    n_bits = len(bits)
    host = [bl for bl in sh.blocks if bl["kind"] == "read" and bl["blk"] == blk
            and f["first"] < bl["first"] <= fe_byte]
    ref = host[0]["first"] * 8 if host else ds
    item = {"cmd": f["cmd"], "block": blk, "reference": "driver" if host else "token",
            "token_end_bit": ds - 1, "flags": [], "shifts_total": SHIFTS_TOTAL}
    passing, testable = [], 0
    for s in _shift_order():
        lo = ref + s
        if lo < 0 or lo + BLOCK_BITS + CRC_BITS > n_bits:
            continue
        testable += 1
        if cap_synth.crc16_ccitt_zero(_pack_bits(bits, lo, BLOCK_BITS // 8)) == \
                _bits_value(bits, lo + BLOCK_BITS, CRC_BITS):
            passing.append(s)
    passing.sort()
    drv = None
    if host:
        k = host[0]["first"]
        if k + 1 < len(b):
            drv = (b[k].miso << 8) | b[k + 1].miso
    cands, before_token = _resolve_shifts(bits, ref, ds, passing)
    item.update(driver_first=drv, shifts_testable=testable, shifts_passing=passing,
                shifts_before_token=before_token, crc_aligned=bool(cands),
                ambiguous=len(cands) > 1, shift_bits=None, card_first=None, folded=False,
                shift_range=None)
    if cands:
        item["candidates"] = [dict(c, card_first=_bits_value(bits, ref + c["shift_bits"], 16))
                              for c in cands]
        item["folded"] = any(c["equivalent"] for c in cands)
        if len(cands) == 1 and cands[0]["equivalent"]:
            # zero bits around the block make several windows one codeword: the CRC cannot say
            # where the block starts among them, so no single shift is given
            rng = [cands[0]["shift_bits"]] + cands[0]["equivalent"]
            item["shift_range"] = rng
            item["flags"].append(
                "equivalent alignments: shifts %+d..%+d (zero bits around the block make them one "
                "codeword; the true start cannot be fixed by CRC)" % (rng[0], rng[-1]))
        elif len(cands) == 1:
            s = cands[0]["shift_bits"]
            lo = ref + s
            item.update(shift_bits=s, start_bit=lo, bit_offset=lo % 8,
                        card_first=_bits_value(bits, lo, 16), token_to_data_bits=lo - ds)
            if s:
                item["flags"].append(
                    "the card's block starts %d bit(s) %s against the driver's first data bit "
                    "(card $%04X, driver %s)" % (abs(s), "late" if s > 0 else "early",
                                                 item["card_first"],
                                                 "-" if drv is None else "$%04X" % drv))
            if lo - ds:
                item["flags"].append("%d bit(s) between the token's last bit and the card's "
                                     "first data bit" % (lo - ds))
        else:
            item["flags"].append("ambiguous: the block's CRC-16 holds at %d different "
                                 "alignments (shifts %s; %d of %d shifts tested), so its grid is "
                                 "not fixed" % (
                                     len(cands), ", ".join("%+d" % c["shift_bits"]
                                                           for c in cands), testable,
                                     SHIFTS_TOTAL))
        # (shifts_testable is carried as a field; a unique pass is not flagged for the shifts the
        # capture could not reach, since a second pass there would be a coincidence of 1 in 65,536
        # unless the block is degenerate, which the equivalence test above catches in range)
        # continue from the END of the latest equivalent alignment, so the next token search never
        # starts inside the trailing zeros of a folded block
        last = max([cands[0]["shift_bits"]] + cands[0]["equivalent"])
        return item, ref + last + BLOCK_BITS + CRC_BITS, False
    if passing:
        item["flags"].append("the block's CRC-16 holds only at shift(s) %s, which start before "
                             "the token's last bit and so cannot be its data; no CRC-16 alignment "
                             "after the token" % ", ".join("%+d" % s for s in passing))
        nxt = ref + BLOCK_BITS + CRC_BITS
        return item, nxt, True
    if testable == 0:
        item["flags"].append("not checked: the capture ends inside the block, so no shift could "
                             "be tested")
        return item, ref + BLOCK_BITS + CRC_BITS, True
    item["flags"].append("no CRC-16 alignment among the %d of %d shifts that could be tested%s" % (
        testable, SHIFTS_TOTAL, "" if testable == SHIFTS_TOTAL else
        " (the other %d lie outside the capture)" % (SHIFTS_TOTAL - testable)))
    nxt = ref + BLOCK_BITS + CRC_BITS
    return item, nxt, nxt > n_bits


def _write_responses(bits, b, sh, f, fe, out):
    """The data response token of each block a write command sent."""
    n_bits = len(bits)
    fe_byte = fe // 8
    for bl in sh.blocks:
        if bl["kind"] != "write" or not (f["first"] < bl["first"] <= fe_byte):
            continue
        d = [k for k in range(bl["crc_first"] + 2, min(fe_byte, len(sh.roles)))
             if base_of(sh.roles[k]) == "dresp" and sh.blk[k] == bl["blk"]]
        lo = (bl["crc_first"] + 2) * 8
        hi = min(n_bits, (d[0] + 2) * 8) if d else min(n_bits, lo + 64)
        item = {"cmd": f["cmd"], "block": bl["blk"], "kind": "none", "flags": [],
                "driver_token": b[d[0]].miso if d else None,
                "driver_token_byte": d[0] if d else None}
        t = item["driver_token"]
        if t is not None:
            item["driver_format_ok"] = (t & 0x11) == 0x01
            item["driver_status"] = RESPONSE_STATUS.get(
                (t >> 1) & 7, "not a status (%d)" % ((t >> 1) & 7))
        # EVERY window shaped xxx0sss1 with a valid status is a reading: the three x bits are
        # don't-care, so an idle 1 can serve as one and a token can be read a few bits early.
        readings = []
        for q in range(lo + 3, hi - 4):
            if bits[q] == 0 and bits[q + 4] == 1 and ((bits[q + 1] << 2) | (bits[q + 2] << 1)
                                                      | bits[q + 3]) in RESPONSE_STATUS:
                start = q - 3
                v = _bits_value(bits, start, 8)
                readings.append({"start_bit": start, "byte_index": start // 8,
                                 "bit_offset": start % 8, "on_grid": start % 8 == 0,
                                 "value": v, "status": RESPONSE_STATUS[(v >> 1) & 7],
                                 "marginal": _marginal(b, start - 1, start)})
        item["readings"] = readings
        item["ambiguous"] = len(readings) > 1
        driver_valid = t is not None and (t & 0x11) == 0x01 and ((t >> 1) & 7) in RESPONSE_STATUS
        # When the driver's own byte is a valid token its on-grid reading is preferred, but only
        # while no rival reading carries a different status: a CRC-error $0B read one bit late is
        # an accepted $85 on the grid, and preferring the driver's byte would hide the rejection.
        prefer = [r for r in readings if d and r["start_bit"] == d[0] * 8] if driver_valid else []
        if prefer and any(r["status"] != prefer[0]["status"] for r in readings):
            prefer = []
            item["status_conflict"] = True
        chosen = prefer[0] if prefer else (readings[0] if len(readings) == 1 else None)
        if chosen is not None:
            item.update(kind="token", **chosen)
        elif readings:
            item["kind"] = "ambiguous"
        if item["ambiguous"]:
            item["flags"].append("ambiguous: %d valid readings of the data response: %s%s" % (
                len(readings), "; ".join("$%02X (%s) at byte %d bit %d" % (
                    r["value"], r["status"], r["byte_index"], r["bit_offset"]) for r in readings),
                "; the driver's own byte is preferred (every reading has its status)" if prefer
                else "; the readings differ in status, so the item has no single status"
                if item.get("status_conflict") else
                "; none is on the driver's byte, so none is taken as fact"))
        if not readings:
            item["flags"].append("no valid data response token (xxx0sss1, sss 010/101/110) in the "
                                 "%d bit(s) after the CRC" % (hi - lo))
        elif chosen is not None:
            if not item["on_grid"]:
                item["flags"].append("off-grid: the token is %d bit(s) late against the byte grid "
                                     "(it starts at bit %d of byte %d)" % (
                                         item["bit_offset"], item["bit_offset"],
                                         item["byte_index"]))
            if t is None:
                item["flags"].append("the driver's byte grid holds no byte shaped like a token")
            elif t != item["value"]:
                item["flags"].append("the driver's byte reads $%02X, the card's grid reads $%02X "
                                     "(%s)" % (t, item["value"], item["status"]))
            if item["marginal"]:
                item["flags"].append(_marginal_flag(item["marginal"]))
        elif t is not None and not driver_valid:
            item["flags"].append("the driver's byte reads $%02X, which is not a valid token" % t)
        out["responses"].append(item)


def wire_analysis(b, sh):
    """Where each reply, token and data block starts on the CARD's bit grid, against the host's
    byte grid, from the MISO bits of one envelope (`b` its bytes, `sh` its shape).

    replies    per command frame: the first 1 -> 0 edge after the frame is the R1's start bit; its
               envelope byte index, bit offset (0 = on the host's grid), NCR (bytes between the
               frame and the byte holding the start bit), value, and the driver's own R1 byte.
               When the line is low at the frame's end (any command) the first 1 -> 0 edge is not
               a start bit: 8 low bits are an R1 $00 with no edge, fewer a `rise` (4 to 7 are also
               flagged ambiguous with an R1 on the grid), more `held-low`. CMD13 carries the R2,
               CMD8 and CMD58 the R7 and R3, on the card's grid beside the driver's bytes. A CMD12
               is marked possibly-data. `late` is more than LATE_BITS after the frame's last bit.
    tokens     a read's first 0 after the R1: a start token ($FE, seven 1s then the 0), confirmed
               only when its block passes its CRC-16, or a data error token (0000 xxxx), read from
               the token's actual bits; where it starts against the byte grid.
    blocks     a read's data phase on the card's grid: every shift within SHIFT_SEARCH_BITS of the
               driver's first data bit at which the block's CRC-16 holds (several is ambiguous),
               how many of the 15 shifts could be tested, the card's first two bytes and the
               driver's. A positive shift is late.
    responses  a write's data response, EVERY valid xxx0sss1 reading on the card's grid beside the
               byte the driver took; the driver's own on-grid byte is preferred when it is a valid
               token, and several readings are ambiguous, never one taken as fact.
    Every start-bit item carries the decoder's marginal count and flags "edge marginal".
    """
    bits = _lane_bits(b, "miso")
    out = {"replies": [], "tokens": [], "blocks": [], "responses": []}
    n_bits = len(bits)
    for fi, f in enumerate(sh.frames):
        fs = (f["first"] + 6) * 8
        if fs < 8 or fs > n_bits:
            continue
        fe = sh.frames[fi + 1]["first"] * 8 if fi + 1 < len(sh.frames) else n_bits
        rep = _scan_reply(bits, b, sh, fi, fs, fe)
        out["replies"].append(rep)
        top = rep if rep["kind"] == "r1" else rep.get("after")
        if top is not None and top.get("complete") and f["cmd"] in (17, 18):
            _read_blocks(bits, b, sh, f, fe, top["start_bit"] + 8, out)
        elif f["cmd"] in (24, 25):
            _write_responses(bits, b, sh, f, fe, out)
    return out


def wire_grid(txn):
    """The shape and the bit-grid analysis of one transaction's bytes (what the tests call)."""
    sh = shape_envelope(txn)
    return wire_analysis(txn.bytes, sh)


def base_of(role):
    return role[2:] if role.startswith("n:") else role


def stage_label(sh, k):
    role = sh.roles[k]
    base = base_of(role)
    if base.startswith("cmd"):
        stage = "cmd byte %s" % base[3:]
    else:
        stage = STAGE_OF.get(base, base)
    if sh.stop_first is not None and k >= sh.stop_first:
        # the CMD12 a CMD18 envelope carries after its last block, and what follows it
        if role.startswith("n:"):
            stage = "CMD12 " + stage
        elif base == "trail":
            stage = "CMD12 tail"
    elif role.startswith("n:"):
        stage = "next " + stage
    if (sh.nblocks > 1 or sh.multi) and sh.blk[k] and (
            base in ("tpoll", "token", "etok", "payload", "crc", "wpre", "stok", "dpoll",
                     "dresp", "busy", "brel")):
        stage = "blk%d %s" % (sh.blk[k], stage)
    return stage


def plain_stage(label):
    parts = label.split(" ")
    if parts and parts[0].startswith("blk") and parts[0][3:].isdigit():
        parts = parts[1:]
    if parts and parts[0] in ("next", "CMD12"):
        parts = parts[1:]
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Observations of one transaction
# ---------------------------------------------------------------------------
class Obs(object):
    __slots__ = ("name", "kind", "values", "order")

    def __init__(self, name, kind, order):
        self.name = name
        self.kind = kind            # gap | cadence | span | lead | tail | burstmax
        self.values = []
        self.order = order

    def scalar(self):
        return max(self.values) if self.kind == "burstmax" else median(self.values)


class Instance(object):
    """One CS-low envelope (or one CS-high gap) as measured."""

    def __init__(self):
        self.source = ""
        self.cls = ""
        self.kind = ""
        self.cmd = None
        self.hot = False
        self.clk = 0
        self.speed = "default"
        self.hp_sys = None
        self.sps = 1
        self.nbytes = 0
        self.blocks = 0
        self.cs_low = None
        self.wire = None
        self.wait_wire = 0
        self.obs = {}
        self.checks = []
        self.bursts = []
        self.cycle = None
        self.covers = 1
        self.block_periods = []
        self.boundary = False
        self.notes = []
        self.index = 0
        self.tier_cls = ""          # the capture class without the scenario, for the tier-1 table
        self.fragment = False       # no command could be named: kept out of the gap statistics
        self.fragment_reason = ""
        self.end_cut = False        # the envelope runs past the end of the capture window
        self.ident = ""             # which capture, scenario, window, repeat and segment
        self.scen = ""
        self.win = ""
        self.rep = 0
        self.seg = 0
        self.layout = ""            # the build of the capture it came from
        self.grid = None            # wire_analysis(): replies, tokens, blocks, responses
        self.stall = False          # judged as the test hook's stalled read (EXPECTED or FAIL)

    def add(self, name, kind, value):
        o = self.obs.get(name)
        if o is None:
            o = self.obs[name] = Obs(name, kind, len(self.obs))
        o.values.append(value)

    def scalars(self):
        return dict((n, o.scalar()) for n, o in self.obs.items())

    def check(self, name, status, where=""):
        self.checks.append({"check": name, "status": status, "where": where})


def kind_label(sh):
    if not sh.frames:
        return "fragment (window opened mid-transaction)"
    first = sh.frames[0]["cmd"]
    conts = [f["cmd"] for f in sh.frames[1:]]
    if first == 55 and 41 in conts:
        return "CMD55+ACMD41 (I6)"
    name = KIND_NAMES.get(first, "CMD%d" % first)
    if first == 13 and (sh.register or any(bl["kind"] == "register" for bl in sh.blocks)):
        name = "ACMD13 SD status (G1)"
    # Two transactions with one command but different jobs are different kinds, so their gaps
    # are never pooled: CMD59 turns CRC checking on or off (argument bit 0), and CMD6 checks or
    # switches a function (argument bit 31). The argument comes from the wire.
    arg = sh.frames[0].get("arg")
    if first == 59 and arg is not None:
        name += " [on]" if arg & 1 else " [off]"
    elif first == 6 and arg is not None:
        name += " [switch]" if arg & 0x80000000 else " [check]"
    if first == 18 and sh.stop_first is not None:
        conts = conts[1:]           # the stop command is part of the multi-block read
    if conts:
        name += " + " + "+".join("CMD%d" % c for c in conts)
    return name


def alignment_problems(rises, period, check_end):
    """Where a run of clocks ends off an 8-clock boundary counted from the first rise."""
    probs = []
    for i in range(1, len(rises)):
        if rises[i] - rises[i - 1] > SPLIT_FACTOR * period and i % 8:
            probs.append({"clock": i, "byte": i // 8, "bit": i % 8, "sample": rises[i],
                          "what": "a run of clocks ends %d clock(s) into a byte" % (i % 8)})
    if check_end and len(rises) % 8:
        probs.append({"clock": len(rises), "byte": len(rises) // 8, "bit": len(rises) % 8,
                      "sample": rises[-1] if rises else 0,
                      "what": "the envelope ends %d clock(s) into a byte" % (len(rises) % 8)})
    return probs


def check_burst(txn, blk, period, tol):
    """No idle between the rises of a payload: every interval equals the SCK period."""
    rises = [r for k in range(blk["first"], blk["last"] + 1) for r in txn.bytes[k].rises]
    bad = []
    for idx in range(1, len(rises)):
        d = rises[idx] - rises[idx - 1]
        if abs(d - period) > tol:
            bad.append((idx, d))
    out = {"blk": blk["blk"], "clocks": len(rises), "period_samples": period,
           "status": PASS if not bad else FAIL, "idle_events": len(bad)}
    if bad:
        idx, d = bad[0]
        out["first"] = {"clock": idx, "byte": idx // 8, "bit": idx % 8,
                        "sample": rises[idx], "excess_samples": d - period}
    return out


def new_stalls():
    """The per-capture state of the stall judgement: the one judged stall (its verdict and the
    CRC-16 of its payload) and the reading of the recovery read that follows it."""
    return {"stall": None, "recovery": None}


def stall_candidate(inst, sh, env, stalls):
    """A CMD17 or CMD18 envelope with no complete data block that is open at the end of its
    segment or cut inside its block: the shapes the test hook's stall can produce. Only the first
    such envelope of a capture is one; a read after a judged stall is the recovery read."""
    return (stalls["stall"] is None and inst.cmd in (17, 18) and not sh.blocks
            and (env.cs_rise is None or sh.truncated))


def last_edge(result):
    """The sample of the last edge on SCK, MOSI or CS in a decoded segment (0 when none)."""
    cap = result.capture
    last = 0
    for bit in (cap.chan.sck, cap.chan.mosi, cap.chan.cs):
        rises, falls = cap_decode.signal_edges(cap.samples, bit)
        last = max([last] + list(rises) + list(falls))
    return last


def quiet_after(result, last_rise, period):
    """True when SCK, MOSI and CS have no edge from one SCK period after `last_rise` to the end of
    the segment."""
    return last_edge(result) <= last_rise + period


def following_close(ctx, burst_sysclks):
    """(status, what the wire shows) for the segment that follows a stalled read, whose last clock
    quiet_after has found to be its last edge to within one SCK period. Only a following segment
    opened by the CS rise itself (CS high at its first sample) can support EXPECTED, and only when
    the CS-low hold from the last clock to that rise is within STALL_HOLD_TOLERANCE of
    expected_hold(burst_sysclks). A segment opened by an SCK edge (CS low at its first sample)
    that shows SCK rises before its CS rise (or with no CS rise in it) has clocked with CS low
    after the burst and is a FAIL; one with no visible SCK rise can hide up to two clocks in the
    recorder's opening blind spot and is NOT CHECKED. CS high at the first sample still cannot
    exclude an SCK edge inside the blind spot right at the CS rise; that is implausible, because
    the driver raises CS after the clock is idle and the next clock follows a whole CS-high byte
    later. The follow is ("held", DecodeResult, gap_before_sysclks) or ("undecoded", reason)."""
    follow = ctx.follow
    if follow[0] == "undecoded":
        return NOT_CHECKED, "the following segment was not decoded (%s)" % follow[1]
    nxt, gap = follow[1], follow[2]
    cap = nxt.capture
    if not cap.samples:
        return NOT_CHECKED, "the following segment holds no samples"
    if not (cap.samples[0] >> cap.chan.cs) & 1:
        sck_rises = cap_decode.signal_edges(cap.samples, cap.chan.sck)[0]
        cs_rises = cap_decode.signal_edges(cap.samples, cap.chan.cs)[0]
        before = [r for r in sck_rises if not cs_rises or r < cs_rises[0]]
        if before:
            return FAIL, ("%d clock(s) after the burst with CS low, %s" % (
                len(before), "before the CS rise" if cs_rises else
                "and no CS rise in the following segment"))
        return NOT_CHECKED, ("the following segment was opened by an SCK edge: clocks can be "
                             "hidden in the recorder's opening blind spot")
    if gap is None:
        return NOT_CHECKED, ("the gap before the following segment is not known, so the CS-low "
                             "hold cannot be measured")
    # the gap runs from the stalled segment's last edge, which quiet_after has put within one SCK
    # period of the last clock, to the CS rise that opened this segment
    hold = gap
    want = expected_hold(burst_sysclks)
    low = want * (1 - STALL_HOLD_TOLERANCE)
    high = want * (1 + STALL_HOLD_TOLERANCE)
    if not low <= hold <= high:
        return FAIL, ("the CS-low hold from the last clock to the CS rise is %d sysclks, the "
                      "expected %d sysclks (the hook's wait of %d less the %d sysclk burst) "
                      "within %g%%" % (hold, want, STALL_HOLD_SYSCLKS, burst_sysclks,
                                       100 * STALL_HOLD_TOLERANCE))
    where = ("the following segment was opened by the CS rise (CS high at its first sample), "
             "%d sysclks" % hold)
    if ctx.clk:
        where += " (%.0f us after this segment's last clock)" % (hold / float(ctx.clk))
    return PASS, where


def stall_verdict(ctx, txn, sh, rises, period, env):
    """(status, what the wire shows) for the stall-shaped envelope of a W41-family capture. Every
    check that needs only the envelope runs first and is a FAIL naming the part: the CS rise not in
    the segment, one CMD17 frame, R1 $00, one start token on the host's grid, no more than
    STALL_CLOCKS clocks after the token, MOSI $FF on every visible payload byte, no idle between
    the visible clocks, and quiet from the last clock to the segment's end. An envelope that passed
    all of those and has no segment after it (the window cut it) is NOT_CHECKED, as is one cut
    before its R1 or its token. With a following segment the clock count must be exactly
    STALL_CLOCKS, and following_close then decides: NOT_CHECKED when it cannot tell, FAIL when the
    following segment clocks with CS low or the hold is out of tolerance, and otherwise EXPECTED.
    The first stall-shaped envelope of a capture that is not a CMD17 is a FAIL of its own, ahead of
    the rest, because it takes the capture's one stall place and a CMD17 stall after it would be
    read as the recovery. `rises` are the envelope's SCK rises, in samples."""
    b = txn.bytes
    follow = ctx.follow
    cut_why = ("the capture ends with this envelope still open and no segment follows it, so a "
               "deliberate stall cannot be told from a read the window cut")
    if sh.frames and sh.frames[0]["cmd"] != 17:
        return FAIL, ("the command is CMD%d, the stall is a CMD17: the first stall-shaped envelope "
                      "of the capture is not a CMD17, so a CMD17 stall after it is read as the "
                      "recovery read and not judged as a stall" % sh.frames[0]["cmd"])
    if env.cs_rise is not None:
        return FAIL, ("aborted mid-block with CS raised in the same segment; the hook's stall "
                      "holds CS low for its wait")
    tokens = [k for k in range(len(b)) if base_of(sh.roles[k]) == "token"]
    if len(tokens) > 1:
        return FAIL, "%d start tokens in the envelope, one expected" % len(tokens)
    if len(sh.frames) != 1:
        return FAIL, "%d command frames in the envelope, one expected" % len(sh.frames)
    frame = sh.frames[0]
    if frame["cmd"] != 17:
        return FAIL, "the command is CMD%d, the stall is a CMD17" % frame["cmd"]
    if frame["r1"] is None and follow is None:
        return NOT_CHECKED, cut_why
    if frame["r1"] != 0:
        return FAIL, ("the R1 is %s, $00 expected" % (
            "not in the envelope" if frame["r1"] is None else "$%02X" % frame["r1"]))
    if not tokens:
        if any(base_of(r) == "etok" for r in sh.roles):
            return FAIL, ("stall not judged: token off the host grid (the first byte after the R1 "
                          "that is not $FF is not $FE)")
        if follow is None:
            return NOT_CHECKED, cut_why
        return FAIL, "no start token in the envelope"
    tok = tokens[0]
    after = [r for r in rises if r > b[tok].last_rise]
    if len(after) > STALL_CLOCKS or (follow is not None and len(after) != STALL_CLOCKS):
        return FAIL, "%d clock(s) after the start token, %d expected" % (len(after), STALL_CLOCKS)
    payload = b[tok + 1:]
    for k, x in enumerate(payload):
        if x.mosi != 0xFF:
            return FAIL, "MOSI is $%02X, not $FF, on payload byte %d" % (x.mosi, k)
    burst = check_burst(txn, {"blk": 1, "first": tok + 1, "last": len(b) - 1}, period,
                        ctx.burst_tol)
    if burst["status"] != PASS:
        first = burst["first"]
        return FAIL, "idle inside the burst: clock %d (byte %d, bit %d), %+d sample(s)" % (
            first["clock"], first["byte"], first["bit"], first["excess_samples"])
    last_clock = after[-1] if after else b[tok].last_rise
    if not quiet_after(ctx.result, last_clock, period):
        return FAIL, ("an edge on SCK, MOSI or CS after the last clock, before the segment's "
                      "end")
    if follow is None:
        return NOT_CHECKED, cut_why
    burst_sysclks = (after[-1] - after[0] + period) * ctx.result.capture.sample_sysclks
    status, why = following_close(ctx, burst_sysclks)
    if status != PASS:
        return status, why
    return EXPECTED, ("CMD17 R1 $00, one start token, %d clocks after it with MOSI $FF and no idle "
                      "inside, no edge after the last clock to the end of the segment, and %s: no "
                      "CRC byte follows the payload" % (len(after), why))


def stall_payload_crc(txn, sh):
    """(CRC-16 of the 512 MISO bytes after the start token, why not) for a stalled read. The CRC
    is CCITT (polynomial 0x1021, initial value 0) over the bytes as recorded; it is None when the
    envelope holds no single start token or fewer than 512 whole bytes after it."""
    b = txn.bytes
    tokens = [k for k in range(len(b)) if base_of(sh.roles[k]) == "token"]
    if len(tokens) != 1:
        return None, "%d start tokens in the stalled envelope" % len(tokens)
    first = tokens[0] + 1
    seen = len(b) - first
    if seen < BLOCK_BITS // 8:
        return None, "only %d of %d payload bytes are in the capture" % (seen, BLOCK_BITS // 8)
    return cap_synth.crc16_ccitt_zero(bytes(x.miso for x in b[first:first + BLOCK_BITS // 8])), ""


def recovery_reading(stalled, txn, sh):
    """What the card put on MISO in the recovery read's envelope up to the byte the driver takes as
    its R1 (the first byte after the command frame with bit 7 clear), against the stalled block's
    CRC-16. A reading, not a verdict. The 16 CRC bits are searched at every bit offset from the
    envelope's first MISO byte (the bytes ahead of the command frame, the frame's own six bytes,
    and the bytes after it), through the R1 byte and the two bytes after it (the driver takes a CRC
    byte as its R1 when that byte has bit 7 clear); a match counts as ahead of the R1 when it
    starts no later than the R1 byte's last bit. The first match is reported with its place
    against the command frame (before, during, after), its byte index and bit offset in the
    envelope (0 = byte-aligned), its bit distance from the frame's end, and the eight bits that
    follow it, the R1 the card sends after a CRC that was pending. A search that finds nothing
    records the span it covered."""
    b = txn.bytes
    f = sh.frames[0]
    first = f["first"]
    lo = first + 6
    r1i = f["r1_byte"]
    stray = b[lo:r1i] if r1i is not None else b[lo:]
    out = {"arg": f["arg"], "driver_r1": f["r1"],
           "driver_r1_byte": None if r1i is None else r1i - lo,
           "stray_bytes": [x.miso for x in stray],
           "stray_bits": "".join(format(x.miso, "08b") for x in stray),
           "crc": stalled["crc"], "crc_why": stalled["crc_why"], "found": None,
           "byte_aligned": None, "bit_offset": None, "start_bit": None, "r1_after_crc": None,
           "where": None, "byte_index": None, "searched_to_byte": r1i, "searched_bits": None}
    if stalled["crc"] is None:
        return out
    end = len(b) if r1i is None else min(len(b), r1i + 3)
    window = "".join(format(x.miso, "08b") for x in b[:end])
    pattern = format(stalled["crc"], "016b")
    limit = len(window) if r1i is None else (r1i + 1) * 8
    out["searched_bits"] = min(len(window), limit)
    start = window.find(pattern)
    if start < 0 or start >= limit:
        out["found"] = False
        return out
    out["found"] = True
    out["start_bit"] = start - lo * 8
    out["byte_aligned"] = start % 8 == 0
    out["bit_offset"] = start % 8
    out["byte_index"] = start // 8
    if start + 16 <= first * 8:
        out["where"] = "before the command frame"
    elif start < lo * 8:
        out["where"] = "during the command frame"
    else:
        out["where"] = "after the command frame"
    rest = "".join(format(x.miso, "08b") for x in b)[start + 16:start + 24]
    out["r1_after_crc"] = int(rest, 2) if len(rest) == 8 else None
    return out


def analyse_envelope(ctx, txn, index, prev_txn):
    """The Instance for one envelope. ctx supplies the capture meta and the whole rise list."""
    env = txn.envelope
    cap = ctx.result.capture
    sps = cap.sample_sysclks
    rises = rises_between(ctx.rises, env.cs_fall, env.cs_rise)
    period = period_from_rises(rises) or ctx.period
    inst = Instance()
    inst.source, inst.cls, inst.clk = ctx.source, ctx.cls, ctx.clk
    inst.tier_cls = ctx.cap.cls
    inst.sps, inst.index = sps, index
    inst.nbytes = len(txn.bytes)
    cut = env.start_cut and cap.valid_from > 0
    sh = shape_envelope(txn, cut=cut)
    inst.end_cut = env.cs_rise is None
    if not sh.frames:
        inst.fragment = True
        inst.fragment_reason = ("the window opened inside this transaction and its first command "
                                "is not in the capture" if cut else
                                "no command frame with a recognisable start")
    inst.kind = kind_label(sh)
    inst.grid = wire_analysis(txn.bytes, sh) if sh.frames else None
    inst.cmd = sh.frames[0]["cmd"] if sh.frames else None
    inst.hot = inst.cmd in HOT_COMMANDS
    inst.blocks = sh.nblocks
    inst.hp_sys = None if not period else period * sps / 2.0
    if inst.hp_sys:
        nominal = rec_extract.driver_hp(ctx.clk * 1_000_000)
        if inst.hp_sys >= 3 * nominal:
            # a slow clock: the 400 kHz identification clock, or another one (the speed probe
            # steps through several), which is kept apart by its frequency
            khz = ctx.clk * 1000.0 / (2 * inst.hp_sys)
            inst.speed = ("identify" if abs(khz - IDENTIFY_KHZ) <= IDENTIFY_KHZ_TOL
                          else "%d kHz" % (SLOW_KHZ_STEP * round(khz / SLOW_KHZ_STEP)))
        else:
            inst.speed = "high" if inst.hp_sys < nominal else "default"
    b = txn.bytes
    if not b or not period:
        inst.notes.append("no complete byte")
        inst.check("bytes whole from the CS fall", NOT_CHECKED, "no complete byte")
        return inst, sh

    # --- timeline ---------------------------------------------------------------
    started_in_window = env.complete
    if started_in_window:
        inst.add("CS fall → first SCK", "lead", (b[0].first_rise - env.cs_fall) * sps)
    labels = [stage_label(sh, k) for k in range(len(b))]
    for k in range(1, len(b)):
        gap = (b[k].first_rise - b[k - 1].last_rise - period) * sps
        a, c = labels[k - 1], labels[k]
        if a == c:
            pa = plain_stage(a)
            if pa in WAIT_STAGES:
                inst.add("%s poll cadence" % a, "cadence", gap)
            elif pa == "payload":
                inst.add("%s inter-byte (largest)" % a, "burstmax", gap)
            else:
                inst.add("%s inter-byte" % a, "gap", gap)
        else:
            inst.add("%s → %s" % (a, c), "gap", gap)
    if env.cs_rise is not None:
        inst.add("last SCK → CS rise (less one SCK period)", "tail",
                 (env.cs_rise - b[-1].last_rise - period) * sps)

    # --- card-wait spans ----------------------------------------------------------
    k = 0
    while k < len(b):
        pa = plain_stage(labels[k])
        if pa not in WAIT_STAGES:
            k += 1
            continue
        e = k
        while e + 1 < len(b) and labels[e + 1] == labels[k]:
            e += 1
        last_role = base_of(sh.roles[e])
        if last_role == TERMINATORS[pa] or (pa == "token wait" and last_role == "etok"):
            span = (b[e].first_rise - b[k].first_rise) * sps
            inst.add("%s span" % labels[k], "span", span)
            inst.wait_wire += (e - k) * 8 * period * sps
        elif env.cs_rise is not None:
            span = (b[e].last_rise + period - b[k].first_rise) * sps
            inst.add("%s span (ended by the CS rise)" % labels[k], "span", span)
            inst.wait_wire += (e - k + 1) * 8 * period * sps
        k = e + 1

    inst.wire = len(b) * 8 * period * sps
    if env.complete and env.cs_rise is not None:
        inst.cs_low = (env.cs_rise - env.cs_fall) * sps

    # --- block periods (end of CRC to end of CRC) --------------------------------
    ends = [b[bl["crc_first"] + 1].last_rise for bl in sh.blocks if bl["kind"] != "register"]
    inst.block_periods = [(y - x) * sps for x, y in zip(ends, ends[1:])]

    # --- tier 1 -------------------------------------------------------------------
    checkable = env.complete or (sh.frames and sh.frames[0]["crc7_ok"])
    if checkable:
        probs = alignment_problems(rises, period, env.cs_rise is not None)
        if probs:
            p = probs[0]
            inst.check("bytes whole from the CS fall", FAIL,
                       "%s: clock %d (byte %d, bit %d), sample %d" % (
                           p["what"], p["clock"], p["byte"], p["bit"], p["sample"]))
        else:
            inst.check("bytes whole from the CS fall", PASS,
                       "%d clocks, %d bytes" % (len(rises), len(rises) // 8))
    else:
        probs = []
        inst.check("bytes whole from the CS fall", NOT_CHECKED,
                   "the window opened inside this transaction; its CS fall is not in the capture")
    if sh.frames:
        bad = [f for f in sh.frames if not f["crc7_ok"]]
        wrong = [f for f in bad if not crc7_deliberate(f)]
        if wrong:
            inst.check("CRC-7 of every command frame", FAIL,
                       "CMD%d frame at byte %d" % (wrong[0]["cmd"], wrong[0]["first"]))
        elif bad:
            f = bad[0]
            inst.check("CRC-7 of every command frame", EXPECTED,
                       "CMD%d frame at byte %d: CRC-7 $%02X is the correct $%02X with bit 1 "
                       "inverted, and the card answered R1 $%02X (CRC error)" % (
                           f["cmd"], f["first"], f["crc7_seen"], f["crc7_expected"], f["r1"]))
        else:
            inst.check("CRC-7 of every command frame", PASS, "%d frame(s)" % len(sh.frames))
    elif cut:
        inst.check("CRC-7 of every command frame", NOT_CHECKED,
                   "the envelope's start is cut: no command frame can be named")
    bad = [bl for bl in sh.blocks if not bl["crc_ok"]]
    if bad:
        shown = bad[0]
        inst.check("CRC-16 of every data block", FAIL, "%s block %d: wire $%04X, computed $%04X" % (
            shown["kind"], shown["blk"], shown["crc_seen"], shown["crc_expected"]))
    elif sh.blocks:
        inst.check("CRC-16 of every data block", PASS, "%d block(s)" % len(sh.blocks))
    # a transaction that carries a deliberate fault takes a different driver path from the
    # ordinary one, so it is not pooled with it
    if any(crc7_deliberate(f) for f in sh.frames):
        inst.kind += " (deliberate bad CRC-7)"
    # a read the test hook stalled, in the scenarios that stall one on purpose: judged together with
    # the segment that follows it, and kept out of the ordinary kind and the hot-path ranking. The
    # first CMD17 after it is the recovery read: it keeps the ordinary judgement and gets the
    # reading of what precedes its R1
    if ctx.cap.sid in STALL_SCENARIOS:
        if stall_candidate(inst, sh, env, ctx.stalls):
            verdict, why = stall_verdict(ctx, txn, sh, rises, period, env)
            inst.check(STALL_CHECK, verdict, why)
            inst.kind += STALL_KIND_SUFFIX[verdict]
            inst.stall = True
            inst.hot = False
            crc, crc_why = stall_payload_crc(txn, sh)
            ctx.stalls["stall"] = {"verdict": verdict, "crc": crc, "crc_why": crc_why}
        elif ctx.stalls["stall"] is not None and ctx.stalls["recovery"] is None \
                and inst.cmd == 17:
            ctx.stalls["recovery"] = recovery_reading(ctx.stalls["stall"], txn, sh)
    # required clocks after a block (read: after the payload; write: after the response)
    if inst.cmd in (17, 18) and sh.blocks:
        after = len(b) - 1 - sh.blocks[-1]["last"]
        inst.check("at least 8 clocks after the last data block", PASS if after >= 1 else FAIL,
                   "%d clocks after the payload" % (8 * after))
    if inst.cmd in (24, 25):
        resp = [k for k in range(len(b)) if base_of(sh.roles[k]) == "dresp"]
        if resp and env.cs_rise is not None:
            after = len(b) - 1 - resp[-1]
            inst.check("at least 8 clocks after the data response",
                       PASS if after >= 1 else FAIL,
                       "%d clocks after the response token" % (8 * after))
        elif resp:
            inst.check("at least 8 clocks after the data response", NOT_CHECKED,
                       "the capture ended before the CS rise")
    # the bytes between CMD55's R1 and ACMD41's start bit
    if inst.cmd == 55:
        acmd = [f for f in sh.frames[1:] if f["cmd"] == 41]
        r1 = sh.frames[0]["r1_byte"]
        if r1 is not None and checkable:
            lo = b[r1].last_rise
            hi = b[acmd[0]["first"]].first_rise if acmd else (rises[-1] if rises else lo)
            bad = [p for p in alignment_problems(rises, period, env.cs_rise is not None)
                   if lo <= p["sample"] <= hi + 1]
            gap_bytes = (acmd[0]["first"] - r1 - 1) if acmd else None
            if bad:
                p = bad[0]
                inst.check("O2: every byte between CMD55's R1 and ACMD41's start bit is whole",
                           FAIL, "%s: clock %d (byte %d, bit %d), sample %d" % (
                               p["what"], p["clock"], p["byte"], p["bit"], p["sample"]))
            elif acmd:
                inst.check("O2: every byte between CMD55's R1 and ACMD41's start bit is whole",
                           PASS, "%d byte(s) between R1 and the ACMD41 start byte" % gap_bytes)
            else:
                inst.check("O2: every byte between CMD55's R1 and ACMD41's start bit is whole",
                           NA, "no ACMD41 in this envelope")

    # --- the no-idle check on every bulk payload -----------------------------------
    for bl in sh.blocks:
        if bl["kind"] in ("read", "write"):
            res = check_burst(txn, bl, period, ctx.burst_tol)
            res["source"] = ctx.source
            res["kind"] = inst.kind
            res["clk"] = ctx.clk
            res["direction"] = bl["kind"]
            inst.bursts.append(res)
    if "unframed" in " ".join(set(labels)):
        inst.notes.append("bytes the wire shape does not name")
    return inst, sh


# ---------------------------------------------------------------------------
# One decoded result: its envelopes, the gaps between them, the CS-high clocks
# ---------------------------------------------------------------------------
class ResultCtx(object):
    def __init__(self, result, cap, burst_tol, follow=None, stalls=None):
        self.result = result
        self.cap = cap
        self.follow = follow        # the next segment: ("held", result, gap), ("undecoded", why)
        self.stalls = stalls if stalls is not None else new_stalls()  # per capture
        self.source = cap.ident
        # Pair statistics are kept per scenario: a recorder capture's class carries its scenario id,
        # so transactions of one kind reached by different paths are never pooled.
        self.cls = "%s %s" % (cap.cls, cap.sid) if cap.kind == "rec" and cap.sid else cap.cls
        self.clk = cap.clk
        self.burst_tol = burst_tol
        c = result.capture
        self.rises, _ = cap_decode.signal_edges(c.samples, c.chan.sck)
        self.period = self._period(result)

    def _period(self, result):
        deltas = []
        for txn in result.transactions:
            ins = rises_between(self.rises, txn.envelope.cs_fall, txn.envelope.cs_rise)
            deltas += [b - a for a, b in zip(ins, ins[1:]) if b > a]
        p = modal(deltas)
        if p:
            return p
        hp = result.capture.hp_samples
        return int(round(2 * hp)) if hp else None


def cs_high_bursts(ctx):
    """The SCK rises outside every CS-low envelope, grouped into bursts and judged."""
    result = ctx.result
    cap = result.capture
    sps = cap.sample_sysclks
    envs = sorted((t.envelope for t in result.transactions), key=lambda e: e.cs_fall)
    falls = [e.cs_fall for e in envs]
    outside = []
    for r in ctx.rises:
        pos = bisect.bisect_right(falls, r) - 1
        if pos < 0 or not envs[pos].contains(r):
            outside.append(r)
    to_samples = lambda us: us * 1e-6 * (ctx.clk * 1_000_000) / sps
    groups = []
    for r in outside:
        if groups and r - groups[-1][-1] <= to_samples(BURST_GAP_US):
            groups[-1].append(r)
        else:
            groups.append([r])
    out = []
    nsamples = len(cap.samples)
    for g in groups:
        pitch = median([b - a for a, b in zip(g, g[1:])]) if len(g) > 1 else None
        release = None
        if pin_release(cap, g, pitch):
            release = g[-1]
            g = g[:-1]
            pitch = median([b - a for a, b in zip(g, g[1:])]) if len(g) > 1 else None
        pitch_us = None if pitch is None else pitch * sps / float(ctx.clk)
        item = {"source": ctx.source, "clk": ctx.clk, "first_sample": g[0], "clocks": len(g),
                "bytes": len(g) / 8.0, "pitch_us": pitch_us}
        if release is not None:
            item["pin_release_sample"] = release
        lost = (-len(g)) % 8
        if len(g) == 1 or (pitch_us is not None and pitch_us >= BITBANG_PITCH_US):
            item.update(status=NA, what="bit-banged clocks (the power-up flush); not byte-framed")
        elif len(g) % 8 == 0:
            item.update(status=PASS, what="%d whole byte(s)" % (len(g) // 8))
        elif len(g) % 8 == 7 and ctx.period and g[0] <= ctx.period + 2:
            item.update(status=PASS, what="%d clocks: the window opened on the burst's first "
                        "rise, so one clock of a whole %d-byte run is outside the capture" % (
                            len(g), (len(g) + 1) // 8))
        elif ctx.period and g[0] * sps <= SEGMENT_BLIND_SPOT_SYSCLKS and \
                lost <= -(-SEGMENT_BLIND_SPOT_SYSCLKS // (ctx.period * sps)):
            item.update(status=NOT_CHECKED, what="%d clocks: the run opens the segment, and the "
                        "first %d clock(s) of a whole run fall in the recorder's %d-sysclk blind "
                        "spot at a segment's start" % (len(g), lost, SEGMENT_BLIND_SPOT_SYSCLKS))
        elif ctx.period and nsamples - g[-1] <= 2 * ctx.period:
            item.update(status=NOT_CHECKED, what="%d clocks: the window ended inside the burst"
                        % len(g))
        else:
            item.update(status=FAIL, what="%d clocks is not a whole number of bytes" % len(g))
        if release is not None:
            item["what"] += "; a final rise at sample %d is a pin release, not a clock" % release
        out.append(item)
    return out


def pin_release(cap, group, pitch):
    """True when the last rise of a CS-high burst is the SCK pin floating high rather than a
    clock: its interval from the previous rise is off the burst's pitch by more than the hub-jitter
    tolerance, and another pin changes state in the same or a neighbouring sample (the pins are
    released together). A rise that is off pitch with no other pin changing is not excused."""
    if pitch is None or len(group) < 3:
        return False
    sps = cap.sample_sysclks
    last = group[-1]
    if abs((last - group[-2]) - pitch) * sps <= HUB_JITTER_SYSCLKS:
        return False
    keep = ~(1 << cap.chan.sck)
    samples = cap.samples
    for x in range(last - RELEASE_NEIGHBOUR_SAMPLES, last + RELEASE_NEIGHBOUR_SAMPLES + 1):
        if 0 < x < len(samples) and (samples[x] ^ samples[x - 1]) & keep:
            return True
    return False


def analyse_result(cap, result, gap_before, seg_index, burst_tol, first_segment, follow=None,
                   stalls=None):
    ctx = ResultCtx(result, cap, burst_tol, follow, stalls)
    insts = []
    prev = None
    txns = result.transactions
    shapes = []
    for i, txn in enumerate(txns):
        inst, sh = analyse_envelope(ctx, txn, i, prev)
        shapes.append(sh)
        insts.append(inst)
        prev = txn
    guard = cap.guard and first_segment
    if guard and insts and txns[0].envelope.complete and not insts[0].fragment and \
            insts[0].cmd == 13:
        # the capture's own guard status check (readCardStatusRaw) is a different call path from the
        # status check the audited call makes, so it is not pooled with it
        insts[0].kind += " guard"
    # sequence: the CMD13 cycle after a data command, and the CS-high gaps between envelopes
    betweens = []
    for i in range(len(insts) - 1):
        a, c = insts[i], insts[i + 1]
        ea, ec = txns[i].envelope, txns[i + 1].envelope
        if a.cmd in (17, 18) and c.cmd == 13 and c.grid:
            for rep in c.grid["replies"]:
                if rep["cmd"] == 13 and not rep["continuation"]:
                    rep["post_read_of"] = a.cmd
        if ea.cs_rise is None or not ec.complete:
            continue
        sps = result.capture.sample_sysclks
        if a.cmd in DATA_COMMANDS and c.cmd == 13 and ea.complete and ec.cs_rise is not None:
            a.cycle = (ec.cs_rise - ea.cs_fall) * sps
            c.covers = max(1, a.blocks)
        bt = Instance()
        bt.source, bt.cls, bt.clk, bt.sps = ctx.source, ctx.cls, ctx.clk, sps
        bt.tier_cls = cap.cls
        bt.fragment = a.fragment or c.fragment
        bt.kind = "between: %s → %s" % (a.kind, c.kind)
        bt.cmd = ("between", a.cmd, c.cmd)
        bt.hot = (a.cmd in HOT_COMMANDS or c.cmd in HOT_COMMANDS) and not (a.stall or c.stall)
        bt.speed = c.speed
        bt.boundary = bool(guard and i == 0 and a.cmd == 13)
        if bt.boundary:
            bt.kind = "%s %s → %s" % (API_BOUNDARY, a.kind, c.kind)
            bt.hot = False
        bt.add("CS high", "gap", (ec.cs_fall - ea.cs_rise) * sps)
        betweens.append(bt)
    bursts = cs_high_bursts(ctx)
    return insts, betweens, bursts, ctx


# ---------------------------------------------------------------------------
# Captures: loading only what the inventory graded VALID
# ---------------------------------------------------------------------------
class Cap(object):
    """One VALID capture: its decoded segments and what it is."""

    def __init__(self, ident, kind, cls, clk, source, sid="", win="", rep=0, speed="",
                 guard=False, layout=""):
        self.ident = ident
        self.layout = layout        # the build, as layout_of() names it; "" when not known
        self.kind = kind            # rec | oneshot
        self.cls = cls
        self.clk = clk
        self.source = source
        self.sid = sid
        self.win = win
        self.rep = rep
        self.speed = speed
        self.guard = guard
        self.segments = []          # (DecodeResult, gap_before_sysclks, segment index)
        self.undecoded = {}         # segment index -> why a segment of the ring has no decode
        self.premeasure = None
        # what the inventory's grading said, which decides the rows a run still owes
        self.reason = ""            # the VALID reason (a partial W2 says so)
        self.ro_slow = False        # RO-A2: its second failing read ran longer than 1.0 ms
        self.os_k = None            # a read-order one-shot's k=
        self.os_fail = None         # and what its build names (OS_FAIL_NONE or the index)

    def meta(self):
        return {"ident": self.ident, "kind": self.kind, "class": self.cls, "clock_mhz": self.clk,
                "scenario": self.sid, "window": self.win, "repeat": self.rep,
                "source": self.source, "build": self.layout, "segments": len(self.segments)}


LAYOUT_SCAN_LINES = 400
_COG_INIT = re.compile(r"Cog(\d)\s+INIT \$([0-9A-Fa-f_]+) \$([0-9A-Fa-f_]+) jump")
_REC_S0 = re.compile(r"REC S0 dataEnd=(\S+) varAt=(\S+)")


def layout_of(path):
    """The build a transcript ran, named by the layout it prints at start-up: each cog's INIT
    addresses (the first per cog) and the recorder's REC S0 data end and VAR address. Two builds
    with one layout time alike; a different layout is a different build. "" when none is printed
    in the first LAYOUT_SCAN_LINES lines, and then the capture is pooled with the others whose
    build is not known."""
    cogs, rec = {}, ""
    try:
        with io.open(path, encoding="utf-8", errors="replace") as fh:
            for n, line in enumerate(fh):
                if n >= LAYOUT_SCAN_LINES:
                    break
                m = _COG_INIT.search(line)
                if m and m.group(1) not in cogs:
                    cogs[m.group(1)] = "%s/%s" % (m.group(2), m.group(3))
                m = _REC_S0.search(line)
                if m and not rec:
                    rec = " dataEnd=%s varAt=%s" % (m.group(1), m.group(2))
    except (IOError, OSError):
        return ""
    if not cogs:
        return ""
    return " ".join("cog%s=%s" % (c, cogs[c]) for c in sorted(cogs)) + rec


def cap_from_result(result, ident="synthetic", cls="synthetic", clk=None, kind="oneshot",
                    guard=False, **kw):
    """A Cap around an already decoded result (the tests build their captures this way)."""
    clk = clk or result.capture.sysclk // 1_000_000
    cap = Cap(ident, kind, cls, clk, ident, guard=guard, **kw)
    cap.segments.append((result, None, 0))
    return cap


def oneshot_result(block):
    """Decode a one-shot block with the half-period read off the wire. The header's hp can be
    wrong (it is a rounded quotient); the wire's period is what the bytes were clocked at."""
    header = dict(block["header"])
    payload = cap_extract.verify_block(block)
    if header.get("payload") == cap_extract.CAP_PAYLOAD_EVENTS:
        payload = cap_decode.Capture.expand_events(payload, int(header["samples"]))
    capture = cap_decode.Capture(block.get("name", "capture"), header, payload)
    period = wire_period(capture)
    if period:
        capture.hp = int(round(period * capture.sample_sysclks / 2.0))
        capture.hp_samples = period / 2.0
    return cap_decode.decode(capture)


def load_captures(files, table, measure=True):
    """([Cap], skipped, unmatched): the VALID captures, and why each other one was not used."""
    rows = ci.expected_rows(table, include_extra=True, oneshot=False, wire=True) if table else []
    row_by_key = dict((r.key(), r) for r in rows if r.kind == "rec")
    caps, skipped, unmatched = [], [], []
    for path in files:
        scan = ci.LogScan(path)
        name = scan.name
        build = layout_of(path)
        for label, chunk in scan.recorder:
            mhz = label["clk"] // 1_000_000 if isinstance(label.get("clk"), int) else None
            key = (label.get("arm"), mhz, label.get("id"), label.get("win"), label.get("rep"))
            what = "%s %s/%s rep %s @%s MHz" % (name, label.get("id"), label.get("win"),
                                                label.get("rep"), mhz)
            row = row_by_key.get(key)
            if row is None:
                unmatched.append({"capture": what, "why": "no expected row has this label"})
                continue
            status, reason = ci.check_recorder(table, row, label, chunk, scan.setup, scan.lines)
            if status != ci.VALID:
                skipped.append({"capture": what, "status": status, "reason": reason})
                continue
            dumps = rec_extract.parse_dumps(chunk)
            meta, ring, segs, _ = rec_extract.build(dumps, label.get("hp"))
            rec_extract.decode_segments(meta, segs, rec_extract.layout_for(meta))
            cap = Cap("%s#%s" % (name, label.get("seq")), "rec", "recorder " + str(label["arm"]),
                      mhz, name, sid=label.get("id"), win=label.get("win"),
                      rep=label.get("rep"), speed=label.get("speed", ""),
                      guard=(row.rule.guard if row.rule is not None
                             else label.get("id") not in ci.NO_GUARD), layout=build)
            for seg in segs:
                if seg.decoded is not None:
                    gap = None if seg.gap_before is None else seg.gap_before
                    cap.segments.append((seg.decoded, gap, seg.index))
                else:
                    cap.undecoded[seg.index] = seg.decode_error or seg.status
            cap.reason = reason
            cap.ro_slow = label.get("id") == "RO-A2" and ci.a2_second_read_slow(chunk, label)
            caps.append(cap)
        blocks = [(blk, False) for blk in scan.blocks] + [(blk, True) for blk in scan.truncated]
        for n, (block, truncated) in enumerate(blocks):
            spec, mhz = ci.oneshot_arm_for(block["header"], scan.hs_state)
            sysclk = block["header"].get("sysclk", "0")
            what = "%s one-shot #%d arm=%s @%s MHz" % (
                name, n, block["header"].get("arm"),
                int(sysclk) // 1_000_000 if sysclk.isdigit() else sysclk)
            if spec is None:
                unmatched.append({"capture": what, "why": mhz})
                continue
            status, reason = ci.check_oneshot(spec, block, scan.hs_state, truncated)
            if status != ci.VALID:
                skipped.append({"capture": what, "status": status, "reason": reason})
                continue
            result = oneshot_result(block)
            cap = Cap("%s#%d" % (name, n), "oneshot", "one-shot " + spec.name, mhz, name,
                      sid=spec.name, speed="high" if spec.hs else "default", layout=build)
            cap.segments.append((result, None, 0))
            if measure:
                cap.premeasure = premeasure(result)
            if spec.name == ci.OS_NAME:
                cap.os_k = ci.to_int(block["header"].get("k"))
                cap.os_fail = ci.os_fail_index(block["header"].get("arm"))
            caps.append(cap)
    return caps, skipped, unmatched


def missing_rows(table, caps):
    """The expected rows (scenario table and one-shot arm list) that have no VALID capture."""
    have = set()
    shots = {}
    rec_pool = {}
    os_have, os_evidence, ro_slow = set(), [], False
    for c in caps:
        if c.kind == "rec":
            key = (c.cls.split(" ", 1)[1], c.clk, c.sid, c.win, c.rep)
            have.add(key)
            rec_pool.setdefault(key, []).append(ci.Outcome(ci.VALID, c.reason, c.source))
            ro_slow = ro_slow or c.ro_slow
        elif c.sid == ci.OS_NAME:
            if c.os_fail is not None:
                os_evidence.append(c.os_fail)
            if c.os_k is not None:
                os_have.add((c.clk, 1 if c.os_k == 2 else 2))
        else:
            shots[(c.sid, c.clk)] = shots.get((c.sid, c.clk), 0) + 1
    rows = ci.expected_rows(table, wire=True)
    for r in rows:
        if r.kind == "oneshot" and r.spec.optional and (r.clk, r.rep) in os_have:
            r.status = ci.VALID
    # The wire-item rows are settled by the inventory's own rules: a group is expected when a
    # VALID capture of it is held, A2H only after a slow A2, W2b when a W2 was partial, and OS's
    # second capture when the build's header names an index.
    kept = ci.settle_wire_rows(rows, rec_pool, ro_slow, os_evidence, ())
    out = []
    seen = {}
    for r in kept:
        if r.status == ci.NOT_RUN:
            continue
        if r.kind == "rec" and r.key() not in have:
            out.append("%s %s/%s rep %s @%s MHz" % (r.arm, r.sid, r.win, r.rep, r.clk))
        elif r.kind == "oneshot" and r.spec.optional:
            if r.status != ci.VALID:
                out.append("one-shot %s rep %s @%s MHz" % (r.sid, r.rep, r.clk))
        elif r.kind == "oneshot":
            k = (r.sid, r.clk)
            seen[k] = seen.get(k, 0) + 1
            if seen[k] > shots.get(k, 0):
                out.append("one-shot %s rep %s @%s MHz" % (r.sid, r.rep, r.clk))
    return out


def premeasure(result):
    """The pre-registered edge measurements of cap_measure, on a decode carrying the wire's
    half-period. A row that cannot be taken says so."""
    try:
        results, _ = cap_measure.measure(result)
    except Exception as exc:  # a measurement that fails is reported, not hidden
        return {"error": "%s: %s" % (type(exc).__name__, exc)}
    return [{"id": r.id, "value": r.value, "units": r.units, "verdict": r.verdict}
            for r in results if r.value is not None]


# ---------------------------------------------------------------------------
# Owners, by two-clock arithmetic
# ---------------------------------------------------------------------------
def classify(hi, lo, clk_hi, clk_lo, period_hi=None, period_lo=None):
    """Owner of one gap seen at two clocks. hi and lo are the gap's stats at the higher and the
    lower clock (sysclks), clk_* in MHz, period_* the SCK period in sysclks at each (used only to
    state the gap in SCK periods). Returns (owner, detail).

      NONE         both medians within the hub-jitter tolerance of zero: no gap;
      UNCLASSIFIED the two clocks are closer than MIN_CLOCK_SEPARATION of the higher one (a
                   gap that is not NONE): "clocks too close to separate";
      DRIVER       the medians differ by no more than max(8 + 2 x hp_max, 3% of the larger)
                   sysclks, hp_max the larger wire half-period (constant in sysclks, allowing
                   one SCK period of byte-boundary alignment at each clock);
      CARD         the same gap in microseconds differs by no more than
                   max(CARD_ABS_TOL_US, CARD_REL_TOL x the larger);
      UNCLASSIFIED both tests pass (the gap is too short to tell the two apart), or neither
                   passes and the two-term fit below is not significant;
      MIXED        neither passes, and gap = D sysclks + C microseconds fits both medians with
                   D above the hub-jitter tolerance and C's share of the lower-clock gap at
                   least the card tolerance (an exact two-point fit: a description, not a
                   proof).
    """
    if hi is None or lo is None:
        seen = clk_hi if hi is not None else clk_lo
        return UNCLASSIFIED, {"reason": "seen at one clock only (%s MHz)" % seen}
    m1, m2 = hi["median"], lo["median"]
    u1, u2 = m1 / float(clk_hi), m2 / float(clk_lo)
    detail = {"sysclks": {clk_hi: m1, clk_lo: m2}, "us": {clk_hi: u1, clk_lo: u2},
              "delta_sysclks": m1 - m2, "delta_us": u1 - u2}
    if period_hi and period_lo:
        detail["sck_periods"] = {clk_hi: m1 / float(period_hi), clk_lo: m2 / float(period_lo)}
    if abs(m1) <= HUB_JITTER_SYSCLKS and abs(m2) <= HUB_JITTER_SYSCLKS:
        return NONE, detail
    separation = (clk_hi - clk_lo) / float(clk_hi)
    if separation < MIN_CLOCK_SEPARATION:
        detail["reason"] = ("clocks too close to separate: %d and %d MHz are %.1f%% apart, under "
                            "the %.0f%% the two-clock attribution needs" % (
                                clk_hi, clk_lo, 100 * separation, 100 * MIN_CLOCK_SEPARATION))
        return UNCLASSIFIED, detail
    hp_max = max(period_hi or 0, period_lo or 0) / 2.0
    tol_sys = max(HUB_JITTER_SYSCLKS + 2 * hp_max, DRIVER_REL_TOL * max(abs(m1), abs(m2)))
    detail["driver_tolerance_sysclks"] = tol_sys
    d_ok = abs(m1 - m2) <= tol_sys
    tol_us = max(CARD_ABS_TOL_US, CARD_REL_TOL * max(abs(u1), abs(u2)))
    c_ok = abs(u1 - u2) <= tol_us
    detail["card_tolerance_us"] = tol_us
    if d_ok and c_ok:
        detail["reason"] = "both the sysclk test and the microsecond test pass; the gap is too " \
                           "short to separate them"
        return UNCLASSIFIED, detail
    if d_ok:
        return DRIVER, detail
    if c_ok:
        return CARD, detail
    c_term = (m1 - m2) / float(clk_hi - clk_lo)
    d_term = m1 - c_term * clk_hi
    detail["fit_driver_sysclks"], detail["fit_card_us"] = d_term, c_term
    if d_term > HUB_JITTER_SYSCLKS and c_term * clk_lo >= CARD_REL_TOL * abs(m2) and \
            c_term > CARD_ABS_TOL_US:
        return MIXED, detail
    rel_sys = abs(m1 - m2) / max(abs(m1), abs(m2))
    rel_us = abs(u1 - u2) / max(abs(u1), abs(u2))
    detail["reason"] = (
        "differs by %+.0f sysclks and %+.2f us between %d and %d MHz (limits %d sysclks, %.2f "
        "us); %.1f%% of the gap in sysclks, %.1f%% in us, so it is nearer constant in %s" % (
            m1 - m2, u1 - u2, clk_hi, clk_lo, round(tol_sys), tol_us, 100 * rel_sys,
            100 * rel_us, "sysclks" if rel_sys < rel_us else "microseconds"))
    return UNCLASSIFIED, detail


def spread_limit(name, period=None):
    """The spread across repeats of one build a driver gap may show, in sysclks: the hub-slot
    jitter, plus one SCK period when the gap has an SCK edge at either end (see REPEATS)."""
    if name in GRID_FREE_GAPS or not period:
        return HUB_JITTER_SYSCLKS
    return HUB_JITTER_SYSCLKS + period


def explain_spread(stats, clk, owner, name, kind=None, period=None):
    """Reasons a gap is UNEXPLAINED: a spread across repeats of ONE build over spread_limit() (a
    card gap may vary by the card tolerance instead), or bytes the shape did not name. `stats` is
    the widest build's statistics, never a pool of builds. A card-wait span (`kind` "span": the
    time from the first poll byte to the byte that ends the wait) is a length the card chooses: it
    is reported with its range and is never UNEXPLAINED for varying. `period` is the SCK period in
    sysclks at this clock."""
    reasons = []
    if "unframed" in name:
        reasons.append("it joins bytes the wire shape does not name")
    if stats is not None and stats["n"] > 1 and kind != "span":
        if owner == CARD:
            us = stats["spread"] / float(clk)
            if us > CARD_REL_TOL * max(1e-9, abs(stats["median"]) / float(clk)) + CARD_ABS_TOL_US:
                reasons.append("card gap varies by %.2f us across %d repeats of one build at %d "
                               "MHz" % (us, stats["n"], clk))
        else:
            limit = spread_limit(name, period)
            if stats["spread"] > limit:
                reasons.append("spread %s sysclks across %d repeats of one build at %d MHz "
                               "(limit %s)" % (num(stats["spread"]), stats["n"], clk, num(limit)))
    return reasons


def by_build(pairs):
    """[(build, stats)] for (build, value) pairs, one entry per build, in build order."""
    groups = {}
    for build, value in pairs:
        groups.setdefault(build, []).append(value)
    return [(b, stats_of(groups[b])) for b in sorted(groups)]


def widest_build(builds):
    """The statistics of the build whose repeats spread most (n > 1), or None."""
    multi = [st for _, st in builds if st and st["n"] > 1]
    return max(multi, key=lambda st: st["spread"]) if multi else None


class Pair(object):
    """Every instance of one kind in one class of capture at one speed, by clock."""

    def __init__(self, cls, kind, speed):
        self.cls, self.kind, self.speed = cls, kind, speed
        self.groups = {}            # clk -> [Instance]
        self.gaps = {}              # name -> dict
        self.hot = False

    def clocks(self):
        return sorted(self.groups, reverse=True)

    def period_sys(self, clk):
        """The SCK period in sysclks at one clock (median over its instances)."""
        return median([2 * i.hp_sys for i in self.groups[clk] if i.hp_sys])

    def build(self):
        clks = self.clocks()
        order = {}
        kinds = {}
        for clk in clks:
            for inst in self.groups[clk]:
                for name, o in inst.obs.items():
                    order.setdefault(name, []).append(o.order)
                    kinds[name] = o.kind
        for name in sorted(order, key=lambda n: sum(order[n]) / float(len(order[n]))):
            per = {}
            builds_at = {}
            for clk in clks:
                vals = [inst.obs[name].scalar() for inst in self.groups[clk] if name in inst.obs]
                evs = [len(inst.obs[name].values) for inst in self.groups[clk]
                       if name in inst.obs]
                builds = by_build([(inst.layout, inst.obs[name].scalar())
                                   for inst in self.groups[clk] if name in inst.obs])
                builds_at[clk] = builds
                st = stats_of(vals)
                if st:
                    st["events"] = median(evs)
                    st["builds"] = len(builds)
                    meds = [b["median"] for _, b in builds]
                    # how far apart the builds' medians sit: layout sensitivity, not spread
                    st["build_median_range"] = max(meds) - min(meds) if len(meds) > 1 else 0
                    wide = widest_build(builds)
                    st["within_build_spread"] = wide["spread"] if wide else None
                per[clk] = st
            hi, lo = clks[0], clks[-1]
            if len(clks) > 1:
                owner, detail = classify(per[hi], per[lo], hi, lo,
                                         self.period_sys(hi), self.period_sys(lo))
            else:
                owner, detail = UNCLASSIFIED, {"reason": "seen at one clock only (%s MHz)" % hi}
            unexplained = []
            if self.kind.startswith(API_BOUNDARY):
                # the caller's own code runs between two API calls: not bus time (plan D3), so it
                # is reported with its range and never judged for spread
                why = "API boundary: includes the caller's time, reported and not judged"
                detail["reason"] = (detail["reason"] + "; " + why) if detail.get("reason") else why
            else:
                for clk in clks:
                    unexplained += explain_spread(widest_build(builds_at[clk]), clk, owner, name,
                                                  kinds[name], self.period_sys(clk))
            where = dict(
                (clk, [{"capture": inst.ident, "scenario": inst.scen, "window": inst.win,
                        "repeat": inst.rep, "segment": inst.seg, "transaction": inst.index,
                        "build": inst.layout, "sysclks": inst.obs[name].scalar()}
                       for inst in self.groups[clk] if name in inst.obs]) for clk in clks)
            self.gaps[name] = {"kind": kinds[name], "per_clock": per, "owner": owner,
                               "detail": detail, "unexplained": unexplained,
                               "instances": where}

    def owner(self, name):
        g = self.gaps.get(name)
        return g["owner"] if g else UNCLASSIFIED


def partition(inst, pair):
    """Split one instance's CS-low time by owner. Returns a dict in sysclks, or None."""
    if inst.cs_low is None or inst.wire is None:
        return None
    wire_useful = inst.wire - inst.wait_wire
    card = float(inst.wait_wire)
    driver = overlap = unattr = 0.0
    for name, o in inst.obs.items():
        if o.kind == "span" or o.kind == "burstmax":
            continue
        total = sum(o.values)
        owner = pair.owner(name)
        if o.kind == "cadence":
            card += total
            if owner == DRIVER:
                overlap += total
        elif owner in (DRIVER, NONE):
            driver += total
        elif owner == CARD:
            card += total
        else:
            unattr += total
    resid = inst.cs_low - (wire_useful + card + driver + unattr)
    return {"cs_low": inst.cs_low, "wire": inst.wire, "wire_useful": wire_useful,
            "card": card, "driver": driver, "overlap": overlap, "unattributed": unattr,
            "residual": resid,
            "driver_share_pct": 100.0 * driver / inst.cs_low if inst.cs_low else None}


# ---------------------------------------------------------------------------
# The analysis
# ---------------------------------------------------------------------------
class Analysis(object):
    def __init__(self):
        self.caps = []
        self.pairs = {}
        self.cs_high = []
        self.bursts = []
        self.instances = []
        self.fragments = []         # instances kept out of the gap statistics
        self.recoveries = []        # per capture with a judged stall: the recovery read's reading
        self.skipped = []
        self.unmatched = []
        self.not_analysed = []
        self.premeasure = []


def analyse(caps, burst_tol=BURST_TOL_SAMPLES):
    an = Analysis()
    an.caps = caps
    for cap in caps:
        first = True
        held = dict((idx, (res, gap)) for res, gap, idx in cap.segments)
        stalls = new_stalls()
        for result, gap_before, seg_index in cap.segments:
            nxt = seg_index + 1
            if nxt in held:
                follow = ("held",) + held[nxt]
            elif nxt in cap.undecoded:
                follow = ("undecoded", cap.undecoded[nxt])
            else:
                follow = None
            insts, betweens, bursts, ctx = analyse_result(cap, result, gap_before, seg_index,
                                                          burst_tol, first, follow, stalls)
            first = False
            for inst in insts + betweens:
                inst.ident, inst.scen, inst.win, inst.rep, inst.seg, inst.layout = (
                    cap.ident, cap.sid, cap.win, cap.rep, seg_index, cap.layout)
                if inst.fragment:
                    # listed, and checked where it can be, but no gap of it is a statistic
                    if not inst.kind.startswith("between"):
                        an.instances.append(inst)
                        an.fragments.append(inst)
                    continue
                key = (inst.cls, inst.kind, inst.speed)
                pair = an.pairs.get(key)
                if pair is None:
                    pair = an.pairs[key] = Pair(*key)
                pair.groups.setdefault(inst.clk, []).append(inst)
                pair.hot = pair.hot or inst.hot
                an.instances.append(inst)
                for b in inst.bursts:
                    an.bursts.append(b)
            for item in bursts:
                item["capture"] = cap.ident
                an.cs_high.append(item)
        if stalls["stall"] is not None:
            an.recoveries.append({
                "capture": cap.ident, "scenario": cap.sid, "window": cap.win, "repeat": cap.rep,
                "stall_verdict": stalls["stall"]["verdict"], "stall_crc": stalls["stall"]["crc"],
                "stall_crc_why": stalls["stall"]["crc_why"], "reading": stalls["recovery"]})
        if cap.premeasure is not None:
            an.premeasure.append({"capture": cap.ident, "class": cap.cls, "clock_mhz": cap.clk,
                                  "rows": cap.premeasure})
    for pair in an.pairs.values():
        pair.build()
    for pair in an.pairs.values():
        for clk, group in pair.groups.items():
            for inst in group:
                inst.part = partition(inst, pair)
    return an


# ---------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------
def tier1_rows(an):
    """[(kind, clock, check, pass, fail, not_checked, na, first failure)] over all instances."""
    agg = {}
    for inst in an.instances:
        for c in inst.checks:
            key = (inst.tier_cls or inst.cls, inst.kind, inst.clk, c["check"])
            row = agg.setdefault(key, {PASS: 0, FAIL: 0, EXPECTED: 0, NOT_CHECKED: 0, NA: 0,
                                       "where": []})
            row[c["status"]] += 1
            if c["status"] in (FAIL, NOT_CHECKED, EXPECTED) and len(row["where"]) < 3:
                row["where"].append("%s: %s" % (inst.source, c["where"]))
    return agg


def tier1_failures(an):
    n = sum(1 for inst in an.instances for c in inst.checks if c["status"] == FAIL)
    n += sum(1 for item in an.cs_high if item["status"] == FAIL)
    return n


def tier1_expected(an):
    return sum(1 for inst in an.instances for c in inst.checks if c["status"] == EXPECTED)


def recovery_text(rec):
    """The reading of one capture's recovery read as table cells: (stalled block's CRC-16, bytes
    between the frame and the R1, bits there, CRC ahead of the R1, R1 the driver reads, R1 after
    the CRC)."""
    crc = "$%04X" % rec["stall_crc"] if rec["stall_crc"] is not None else (
        "cannot be computed (%s)" % rec["stall_crc_why"])
    rd = rec["reading"]
    if rd is None:
        return crc, "-", "-", "no CMD17 frame follows the stall in the capture", "-", "-"
    strays = " ".join("$%02X" % x for x in rd["stray_bytes"]) or "none"
    bits = rd["stray_bits"] or "none"
    r1 = "not in the envelope" if rd["driver_r1"] is None else "$%02X" % rd["driver_r1"]
    if rd["found"] is None:
        ahead, after = "cannot be computed", "-"
    elif not rd["found"]:
        to = ("the end of the envelope" if rd["searched_to_byte"] is None
              else "the driver's R1 at envelope byte %d" % rd["searched_to_byte"])
        ahead, after = ("not present (searched %d MISO bits of the envelope at every bit offset, "
                        "from its first byte to %s)" % (rd["searched_bits"], to)), "-"
    else:
        ahead = "found %s, %s at envelope byte %d (%d bits from the frame's end)" % (
            rd["where"], "byte-aligned" if rd["byte_aligned"] else
            "at bit offset %d" % rd["bit_offset"], rd["byte_index"], rd["start_bit"])
        after = "not in the envelope" if rd["r1_after_crc"] is None else (
            "$%02X" % rd["r1_after_crc"])
    return crc, strays, bits, ahead, r1, after


def recovery_section(an, w):
    """The reading of the recovery read after each judged stall (a reading, not a tier-1 verdict:
    it neither raises nor suppresses a FAIL)."""
    if not an.recoveries:
        return
    w("**Recovery read after the stall** (a reading, not a tier-1 verdict). For the first CMD17 "
      "after the judged stall: the CRC-16 of the stalled block's 512 MISO bytes as recorded, the "
      "MISO bytes and bits between the recovery's command frame and the byte the driver takes as "
      "its R1 (the first with bit 7 clear), whether that CRC-16 appears anywhere in the "
      "recovery envelope's MISO from its first byte to that R1, at any bit offset, and where "
      "(before, during or after the command frame; byte-aligned or at a bit offset), the R1 the "
      "driver reads, and the eight bits after the CRC if it is there.")
    w("")
    w("| Capture | Scenario | Window | Stall judged | Stalled block's CRC-16 | Bytes before the "
      "R1 | Bits before the R1 | CRC-16 ahead of the R1 | Driver's R1 | R1 after the CRC |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for rec in an.recoveries:
        w("| %s | %s | %s | %s | %s |" % (rec["capture"], rec["scenario"], rec["window"],
                                          rec["stall_verdict"],
                                          " | ".join(recovery_text(rec))))
    w("")


def stall_in_play(an):
    """True when a capture of a scenario that stalls a read on purpose is in the analysis."""
    return any(c.sid in STALL_SCENARIOS for c in an.caps)


def burst_failures(an):
    return sum(1 for b in an.bursts if b["status"] == FAIL)


GRID_ITEM_NAMES = (("replies", "reply"), ("tokens", "token"), ("blocks", "block"),
                   ("responses", "response"))


def grid_items(an):
    """Every reply, token, data block and data response the bit-grid analysis found, each with the
    capture, scenario, window, repeat and transaction it came from, and its flags (the flags of a
    reply that comes after a rise are carried up with a 'then' prefix)."""
    items = []
    for inst in an.instances:
        if not inst.grid:
            continue
        for key, name in GRID_ITEM_NAMES:
            for it in inst.grid[key]:
                row = dict(it)
                row["flags"] = list(it.get("flags", [])) + [
                    "then: " + fl for fl in it.get("after", {}).get("flags", [])]
                row.update(item=name, capture=inst.ident, scenario=inst.scen, window=inst.win,
                           repeat=inst.rep, segment=inst.seg, transaction=inst.index,
                           clock_mhz=inst.clk, transaction_kind=inst.kind)
                items.append(row)
    return items


def grid_summary(items):
    """Counts over grid_items(). A flag is a fact about the wire, not a tier-1 verdict: nothing
    here changes the tier-1 counts or the exit status."""
    def n(item, pred=lambda r: True):
        return sum(1 for r in items if r["item"] == item and pred(r))
    return {
        "items": len(items), "flagged": sum(1 for r in items if r["flags"]),
        "replies": n("reply"),
        "replies_r1": n("reply", lambda r: r["kind"] == "r1"),
        "replies_off_grid": n("reply", lambda r: r["kind"] == "r1" and not r["on_grid"]),
        "replies_late": n("reply", lambda r: r["kind"] == "r1" and r["late"]),
        "replies_rise": n("reply", lambda r: r["kind"] == "rise"),
        "replies_held_low": n("reply", lambda r: r["kind"] == "held-low"),
        "replies_none": n("reply", lambda r: r["kind"] == "none"),
        "replies_not_captured": n("reply", lambda r: r["kind"] == "not-captured"),
        "replies_cut_by_next_frame": n("reply", lambda r: r["kind"] == "cut-by-next-frame"),
        "replies_low_run": n("reply", lambda r: r["kind"] == "low-run"),
        "replies_possibly_data": n("reply", lambda r: r.get("possibly_data", False)),
        "replies_ambiguous": n("reply", lambda r: r.get("ambiguous", False)),
        "tokens": n("token"), "tokens_off_grid": n("token", lambda r: "on_grid" in r
                                                   and not r["on_grid"]),
        "tokens_error": n("token", lambda r: r["kind"] == "error"),
        "tokens_unconfirmed": n("token", lambda r: r["kind"] == "start"
                                and not r["confirmed"]),
        "blocks": n("block"),
        "blocks_shifted": n("block", lambda r: r.get("shift_bits") not in (None, 0)),
        "blocks_unaligned": n("block", lambda r: not r.get("crc_aligned")),
        "blocks_ambiguous": n("block", lambda r: r.get("ambiguous", False)),
        "blocks_folded": n("block", lambda r: r.get("folded", False)),
        "responses": n("response"),
        "responses_off_grid": n("response", lambda r: r["kind"] == "token"
                                and not r["on_grid"]),
        "responses_ambiguous": n("response", lambda r: r.get("ambiguous", False)),
    }


def grid_cells(r):
    """(where, the card's grid, the driver's bytes) for one grid item, as text."""
    def hx(v, w=2):
        return "-" if v is None else "$%0*X" % (w, v)
    it = r["item"]
    if it == "reply":
        if r["kind"] == "r1":
            card = "R1 %s" % hx(r["r1"])
            if "r2" in r:
                card += ", R2 %s" % hx(r["r2"], 4)
            return ("byte %d bit %d (NCR %d)" % (r["byte_index"], r["bit_offset"], r["ncr"]), card,
                    "R1 %s" % hx(r["driver_r1"]))
        if r["kind"] == "not-captured":
            return ("the capture ends at the frame", "-", "-")
        if r["kind"] == "cut-by-next-frame":
            return ("cut by the next frame (%d bit(s))" % r["window_bits"], "-", "-")
        if r["kind"] in ("rise", "held-low", "low-run"):
            return ("frame end, %d low bit(s)" % r["low_bits"], "%s %s" % (
                r["kind"], hx(r.get("first_byte"))), "R1 %s" % hx(r["driver_r1"]))
        return ("no start bit in %d bit(s)" % r["window_bits"], "-", "R1 %s" % hx(r["driver_r1"]))
    if it == "token":
        if r["kind"] == "none":
            return ("-", "-", "-")
        return ("byte %d bit %d" % (r["byte_index"], r["bit_offset"]), "%s %s" % (
            r["kind"], hx(r["value"])), hx(r["driver_token"]))
    if it == "block":
        if r.get("shift_range"):
            where = "equivalent shifts %+d..%+d" % (r["shift_range"][0], r["shift_range"][-1])
        elif r.get("ambiguous"):
            where = "ambiguous: shifts %s" % ", ".join("%+d" % c["shift_bits"]
                                                       for c in r["candidates"])
        elif r.get("shift_bits") is None:
            where = "no CRC-16 alignment (%d of %d shifts tested)" % (
                r["shifts_testable"], r["shifts_total"])
        else:
            where = "%+d bit(s) from the driver's start (%d of %d shifts tested)" % (
                r["shift_bits"], r["shifts_testable"], r["shifts_total"])
        return (where, hx(r.get("card_first"), 4), hx(r["driver_first"], 4))
    if r["kind"] == "none":
        return ("no token on the card's grid", "-", hx(r["driver_token"]))
    if r["kind"] == "ambiguous":
        return ("%d readings" % len(r["readings"]), ", ".join(
            "%s at byte %d bit %d" % (hx(x["value"]), x["byte_index"], x["bit_offset"])
            for x in r["readings"]), hx(r["driver_token"]))
    return ("byte %d bit %d" % (r["byte_index"], r["bit_offset"]),
            "%s (%s)" % (hx(r["value"]), r["status"]), hx(r["driver_token"]))


def hot_rank(an):
    """Tier 2: hot-path driver-owned gaps outside card waits, ranked by cost x frequency."""
    rows = []
    for pair in an.pairs.values():
        if not pair.hot:
            continue
        for clk in pair.clocks():
            group = pair.groups[clk]
            cs_low = median([i.cs_low for i in group if i.cs_low is not None])
            card = median([i.part["card"] for i in group if getattr(i, "part", None)])
            sectors = median([max(1, i.blocks) if i.cmd in DATA_COMMANDS else i.covers
                              for i in group])
            for name, g in pair.gaps.items():
                if g["owner"] != DRIVER or g["kind"] in ("cadence", "span", "burstmax"):
                    continue
                st = g["per_clock"][clk]
                if not st:
                    continue
                per_txn = st["median"] * st["events"]
                us = per_txn / float(clk)
                rows.append({"class": pair.cls, "kind": pair.kind, "speed": pair.speed,
                             "clock_mhz": clk, "gap": name, "median_sysclks": st["median"],
                             "events_per_txn": st["events"], "us_per_txn": us,
                             "us_per_sector": us / max(1, sectors),
                             "pct_of_cs_low": (100.0 * per_txn / cs_low) if cs_low else None,
                             "card_us_in_txn": (card / float(clk)) if card is not None else None})
    rows.sort(key=lambda r: -r["us_per_sector"])
    return rows


def hidden_rank(an):
    """Tier 3: driver-owned poll cadence inside a card-wait span."""
    rows = []
    for pair in an.pairs.values():
        if not pair.hot:
            continue
        for clk in pair.clocks():
            for name, g in pair.gaps.items():
                if g["kind"] != "cadence":
                    continue
                st = g["per_clock"][clk]
                if not st:
                    continue
                stage = name[:-len(" poll cadence")]
                span = pair.gaps.get(stage + " span") or pair.gaps.get(
                    stage + " span (ended by the CS rise)")
                span_st = span["per_clock"][clk] if span else None
                rows.append({"class": pair.cls, "kind": pair.kind, "speed": pair.speed,
                             "clock_mhz": clk, "gap": name, "owner": g["owner"],
                             "median_sysclks": st["median"],
                             "us": st["median"] / float(clk), "polls_per_txn": st["events"],
                             "hidden_us_per_txn": st["median"] * st["events"] / float(clk),
                             "wait_span_us": (span_st["median"] / float(clk)) if span_st else None})
    rows.sort(key=lambda r: -r["hidden_us_per_txn"])
    return rows


def cold_rows(an):
    """Tier 4: driver-owned gaps in kinds that are not hot, outside card waits."""
    rows = []
    for pair in an.pairs.values():
        if pair.hot:
            continue
        for clk in pair.clocks():
            for name, g in pair.gaps.items():
                if g["owner"] != DRIVER or g["kind"] in ("cadence", "span", "burstmax"):
                    continue
                st = g["per_clock"][clk]
                if st:
                    rows.append({"class": pair.cls, "kind": pair.kind, "speed": pair.speed,
                                 "clock_mhz": clk, "gap": name, "median_sysclks": st["median"],
                                 "us": st["median"] * st["events"] / float(clk),
                                 "n": st["n"]})
    rows.sort(key=lambda r: (r["class"], r["kind"], -r["us"]))
    return rows


def unexplained_rows(an):
    rows = []
    for pair in an.pairs.values():
        for name, g in pair.gaps.items():
            if g["unexplained"]:
                rows.append({"class": pair.cls, "kind": pair.kind, "speed": pair.speed,
                             "gap": name, "owner": g["owner"], "reasons": g["unexplained"]})
    for b in an.bursts:
        if b["status"] == FAIL:
            rows.append({"class": "bulk payload", "kind": b["kind"], "speed": "-",
                         "gap": "idle inside a payload burst", "owner": "-",
                         "reasons": ["%s: clock %d (byte %d, bit %d), %d sample(s) over the "
                                     "period" % (b["source"], b["first"]["clock"],
                                                 b["first"]["byte"], b["first"]["bit"],
                                                 b["first"]["excess_samples"])]})
    rows.sort(key=lambda r: (r["class"], r["kind"], r["gap"]))
    return rows


def throughput_rows(an):
    rows = []
    for key in sorted(an.pairs):
        pair = an.pairs[key]
        if pair.kind.startswith("between"):
            continue
        attributed = len(pair.clocks()) > 1
        for clk in pair.clocks():
            parts = [i.part for i in pair.groups[clk] if getattr(i, "part", None)]
            if not parts:
                continue
            row = {"class": pair.cls, "kind": pair.kind, "speed": pair.speed, "clock_mhz": clk,
                   "n": len(parts), "attributed": attributed}
            for f in ("cs_low", "wire", "wire_useful", "card", "driver", "overlap",
                      "unattributed", "residual", "driver_share_pct"):
                row[f] = median([p[f] for p in parts if p[f] is not None])
            group = pair.groups[clk]
            single = [i.cs_low for i in group if i.cs_low is not None and i.blocks <= 1
                      and i.cmd in DATA_COMMANDS]
            row["per_sector_us"] = (median(single) / float(clk)) if single else None
            multi = [i.cs_low / float(i.blocks) for i in group
                     if i.cs_low is not None and i.blocks > 1]
            row["per_block_us"] = (median(multi) / float(clk)) if multi else None
            periods = [p for i in group for p in i.block_periods]
            row["block_period_us"] = (median(periods) / float(clk)) if periods else None
            cyc = [i.cycle / float(max(1, i.blocks)) for i in group if i.cycle is not None]
            row["cycle_per_sector_us"] = (median(cyc) / float(clk)) if cyc else None
            rows.append(row)
    return rows


def render(an, inputs, burst_tol):
    L = []
    w = L.append
    w("# Bus-transaction audit: analysis")
    w("")
    w("This report describes what the captures show. It names no change and ranks nothing as worth "
      "doing.")
    w("")
    w("## 1. Inputs, tolerances and definitions")
    w("")
    w("**Inputs:** %s." % (", ".join(inputs) if inputs else "none"))
    w("")
    w("**Captures analysed (VALID by `capture_inventory`):** %d (%d recorder, %d one-shot), "
      "%d transactions measured." % (
          len(an.caps), sum(1 for c in an.caps if c.kind == "rec"),
          sum(1 for c in an.caps if c.kind == "oneshot"),
          sum(1 for i in an.instances if not i.kind.startswith("between"))))
    w("")
    if an.skipped:
        w("**Not analysed, graded not VALID:**")
        for s in an.skipped:
            w("- %s: %s: %s" % (s["capture"], s["status"], s["reason"]))
        w("")
    if an.unmatched:
        w("**Not analysed, matching no expected row or arm:**")
        for s in an.unmatched:
            w("- %s: %s" % (s["capture"], s["why"]))
        w("")
    if an.not_analysed:
        w("**Expected rows with no VALID capture (%d):** %s%s." % (
            len(an.not_analysed), "; ".join(an.not_analysed[:12]),
            "; ..." if len(an.not_analysed) > 12 else ""))
        w("")
    w("**Tolerances** (every figure is a constant of this tool):")
    w("")
    w("| Tolerance | Value | Why |")
    w("|---|---|---|")
    w("| Hub-slot jitter | %d sysclks | The plan's figure; a clean repeat differed by one 7-sysclk "
      "quantum at most. Used for: NONE (both medians within it of zero), and the spread across "
      "repeats of one build before a CS-high gap is UNEXPLAINED. |" % HUB_JITTER_SYSCLKS)
    w("| Driver gap, across repeats of one build | %d sysclks + one SCK period | A repeat is the "
      "same build (the same layout, read from the transcript's start-up lines); between builds "
      "the medians are layout sensitivity and are reported, never judged as spread. Each byte "
      "starts on the smart pin's period boundary, so a path moving by the jitter can cross one "
      "boundary: the same alignment the cross-clock test allows. A card-wait span is the card's "
      "choice and is reported with its range, not judged. |" % HUB_JITTER_SYSCLKS)
    w("| Driver gap, across the two clocks | max(%d + 2 x hp_max, %d%% of the larger) sysclks "
      "(22 sysclks or 3%% at hp_max 7) | The 8 above is the spread between repeats at one clock. "
      "Between clocks a driver gap also moves by up to one SCK period at each byte boundary, "
      "because the smart pin starts the next byte on its own period boundary (half-period 7 at "
      "320 MHz, 5 at 250). A card gap moves 22%% in sysclks between the clocks and a driver gap "
      "at most 3%%, so the two tests do not overlap on a gap long enough to measure; a gap "
      "passing both is UNCLASSIFIED. |" % (HUB_JITTER_SYSCLKS, int(DRIVER_REL_TOL * 100)))
    w("| Card gap, microseconds | max(%.2f us, %d%% of the larger) | A driver gap of any length is "
      "28%% longer in microseconds at 250 MHz than at 320, and a card gap is 0%% longer; the card "
      "token latency varied 0.9%% between runs. 10%% leaves ten times the observed card variation "
      "and sits well under the driver's 28%%. The floor is the resolution below which the "
      "relative test cannot separate them (about 16 sysclks at 320 MHz). |" % (
          CARD_ABS_TOL_US, int(CARD_REL_TOL * 100)))
    w("| Run split | %.1f SCK periods | A rise-to-rise interval longer than this ends a run of "
      "clocks; a run must end on an 8-clock boundary counted from the CS fall. |" % SPLIT_FACTOR)
    w("| Idle inside a payload | %d sample(s) | The SCK period is an even number of sysclks and "
      "is made by the smart pin, so any interval other than the period is an idle or a short "
      "clock, not quantisation. |" % burst_tol)
    w("| CS-high burst grouping | %.0f us | Neighbouring rises within this are one burst (the "
      "byte-to-byte gap is about 5 us). A burst with rises %.0f us or more apart is the "
      "bit-banged flush and is recorded, not byte-tested. |" % (BURST_GAP_US, BITBANG_PITCH_US))
    w("")
    w("**Definitions.** Gap: idle between the last SCK rise of one byte and the first of the next, "
      "less one SCK period (a streamer burst reads 0). The SCK period is the modal rise-to-rise "
      "interval of the envelope, read off the wire. CS fall to first SCK is measured from the "
      "CS fall to the first rise, and only where the CS fall is inside the capture window. Last "
      "SCK to CS rise is measured less one SCK period, so the last clock's own period counts as "
      "wire time.")
    w("")
    w("Per transaction, with T the CS-low time: **wire** = clocks x period; **card-owned** = the "
      "card-wait spans (R1 wait, token wait, data-response wait, busy wait: wire and polling gaps "
      "together) plus the gaps classed CARD; **driver-owned** = the gaps classed DRIVER (or NONE) "
      "outside a card-wait span; **overlap** = the driver-owned poll cadence inside a card-wait "
      "span, which is a part of card-owned time and counted there only; **unattributed** = the "
      "gaps classed MIXED or UNCLASSIFIED; **driver share** = driver-owned / T. Wire outside the "
      "waits + card + driver + unattributed = T; the residual is printed. A transaction whose CS "
      "fall or rise is outside the window has no T and is left out. **Per sector:** a "
      "single-block read or write is one T; the *cycle* adds the CMD13 that follows, from the "
      "data command's CS fall to that CMD13's CS rise. In a multi-block transfer, per block = "
      "T / blocks, and the block period runs from the end of one block's CRC to the next's.")
    w("")
    w("**Owner.** DRIVER: constant in sysclks across 320 and 250 MHz. CARD: constant in "
      "microseconds. MIXED: a positive sysclk term and a positive microsecond term fit the two "
      "medians exactly. UNCLASSIFIED: seen at one clock only, or at two clocks too close to "
      "separate, or too short to separate, or no positive fit; the reason is given. A gap is **UNEXPLAINED** when its spread across "
      "repeats exceeds the hub-jitter tolerance (a card gap, and any card-wait span: the card "
      "tolerance) or it joins bytes the wire shape does not name. Statistics are kept per "
      "scenario, so one kind of transaction reached by different paths is never pooled. Every "
      "window of a scenario is a separate run of its call, with its own guard; n is a count of "
      "transactions measured, and the JSON lists each one (capture, scenario, window, repeat, "
      "value). Fragments (no command could be named) are listed and kept out of the gap "
      "statistics.")
    w("")

    # ---- summary
    t1 = tier1_failures(an)
    bf = burst_failures(an)
    un = unexplained_rows(an)
    w("## 2. Summary")
    w("")
    w("- Tier-1 checks FAILED: **%d**." % t1)
    w("- Tier-1 checks EXPECTED (a deliberate fault the wire proves was meant): **%d**." %
      tier1_expected(an))
    if stall_in_play(an):
        w("- Of those, stalled reads (the W41 family's deliberate CMD17 stall, judged together "
          "with the segment that follows it): **%d**." % sum(
              1 for inst in an.instances for c in inst.checks
              if c["check"] == STALL_CHECK and c["status"] == EXPECTED))
    w("- Transactions listed as fragments and kept out of the gap statistics: **%d**." %
      len(an.fragments))
    w("- Payload bursts with idle inside: **%d** of %d." % (bf, len(an.bursts)))
    w("- UNEXPLAINED gaps: **%d**." % len(un))
    gi = grid_items(an)
    w("- Bit-grid items flagged (a reply, token or block off the host's byte grid, a rise, a late "
      "reply; section 11, not a tier-1 verdict): **%d** of %d." % (
          sum(1 for r in gi if r["flags"]), len(gi)))
    w("- Kinds of transaction: %d; of those on a hot path: %d." % (
        len(set(p.kind for p in an.pairs.values() if not p.kind.startswith("between"))),
        len(set(p.kind for p in an.pairs.values()
                if p.hot and not p.kind.startswith("between")))))
    w("")

    # ---- tier 1
    w("## 3. Tier 1: correctness checks, every path")
    w("")
    w("Spec reference: SD Physical Layer 9.10 section 7.2 (byte alignment counted from the CS "
      "assertion) and the sections for the command CRC-7 and the data CRC-16.")
    w("")
    agg = tier1_rows(an)
    w("A CRC that is wrong on the wire is EXPECTED, and not a FAIL, only where the wire itself "
      "shows the fault was meant: a CMD%d whose CRC-7 is the correct one with bit 1 inverted and "
      "whose R1 carries the CRC-error bit (the init command-CRC probe). Any other wrong CRC, a "
      "data CRC-16 included, is a FAIL." % CRC_PROBE_COMMAND)
    w("")
    if stall_in_play(an):
        w("In the %s scenarios the test hook stalls one CMD17 on purpose: the driver clocks every "
          "data bit, waits with CS low and no clock, then deselects, so the recorder closes the "
          "segment on that quiet and the CS rise opens the next one. The first CMD17 or CMD18 of "
          "a capture that is open at its segment's end or cut inside its block is judged as that "
          "stall. A FAIL naming the part is any of: the CS rise in the same segment, not one "
          "CMD17 frame, an R1 other than $00, not one start token on the host's grid, more than "
          "%d clocks after the token, MOSI not $FF on a visible payload byte, idle inside the "
          "visible burst, an edge after the last clock before the segment's end. A read that "
          "passes those and has no following segment (the window cut it) is NOT CHECKED. With a "
          "following segment the clock count must be exactly %d; that segment then decides: "
          "undecoded or with no known gap is NOT CHECKED; one opened by an SCK edge (CS low at "
          "its first sample) is a FAIL when it shows SCK rises before its CS rise and NOT CHECKED "
          "when it shows none (clocks can be hidden in the recorder's opening blind spot); one "
          "opened by the CS rise (CS high at its first sample) is EXPECTED when the CS-low hold "
          "from the last clock to the CS rise is within %g%% of the hook's wait of %d sysclks "
          "less the burst's own duration, and a FAIL when it is not. The first stall-shaped "
          "envelope of a capture that is not a CMD17 is a FAIL. "
          "The recorder closes a segment on a quiet period and cannot "
          "show the wire quiet during the hold beyond that rule, so the hold is a measured "
          "length, not a proof of silence. A stalled read is its own kind of transaction "
          "(EXPECTED, failed, or not checked) and feeds no hot-path ranking. A CMD17 after the "
          "judged stall "
          "is the recovery read, never a stall candidate, and is judged like any read." % (
              ", ".join(STALL_SCENARIOS), STALL_CLOCKS, STALL_CLOCKS,
              100 * STALL_HOLD_TOLERANCE, STALL_HOLD_SYSCLKS))
        w("")
        recovery_section(an, w)
    w("| Class | Transaction | MHz | Check | PASS | FAIL | EXPECTED | NOT CHECKED | N/A | Where |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for key in sorted(agg):
        r = agg[key]
        w("| %s | %s | %s | %s | %d | %d | %d | %d | %d | %s |" % (
            key[0], key[1], key[2], key[3], r[PASS], r[FAIL], r[EXPECTED], r[NOT_CHECKED], r[NA],
            "; ".join(r["where"]) if r["where"] else ""))
    w("")
    if an.fragments:
        w("**Fragments** (kept out of the gap statistics; the checks that can run on them are in "
          "the table above):")
        w("")
        w("| Capture | Scenario | Window | MHz | Bytes | Why |")
        w("|---|---|---|---|---|---|")
        for f in an.fragments:
            w("| %s | %s | %s | %s | %d | %s |" % (f.ident, f.scen, f.win, f.clk, f.nbytes,
                                                 f.fragment_reason))
        w("")
    w("**Clocks with CS high** (whole bytes expected; the flush is bit-banged and not byte-framed):")
    w("")
    w("| Capture | MHz | First sample | Clocks | Result | Note |")
    w("|---|---|---|---|---|---|")
    for item in an.cs_high:
        w("| %s | %s | %d | %d | %s | %s |" % (item["capture"], item["clk"], item["first_sample"],
                                              item["clocks"], item["status"], item["what"]))
    w("")

    # ---- bursts
    w("## 4. No idle inside a bulk payload")
    w("")
    w("| Capture | Transaction | MHz | Block | Clocks | Result | Where |")
    w("|---|---|---|---|---|---|---|")
    for b in an.bursts:
        where = ""
        if b["status"] == FAIL:
            f = b["first"]
            where = ("first idle before clock %d (byte %d, bit %d, sample %d), %d sample(s) over "
                     "the period; %d event(s)" % (f["clock"], f["byte"], f["bit"], f["sample"],
                                                  f["excess_samples"], b["idle_events"]))
        w("| %s | %s | %s | %s | %d | %s | %s |" % (b["source"], b["kind"], b["clk"], b["blk"],
                                                  b["clocks"], b["status"], where))
    w("")

    # ---- timelines
    w("## 5. Phase timelines and owners")
    w("")
    tp = dict(((r["class"], r["kind"], r["speed"], r["clock_mhz"]), r)
              for r in throughput_rows(an))
    for key in sorted(an.pairs):
        pair = an.pairs[key]
        clks = pair.clocks()
        n_inst = ", ".join("%d MHz n=%d" % (c, len(pair.groups[c])) for c in clks)
        w("### %s: %s, %s speed" % (pair.cls, pair.kind, pair.speed))
        w("")
        w("Instances: %s. Hot path: %s." % (n_inst, "yes" if pair.hot else "no"))
        w("")
        head = "| Gap |" + "".join(" %d MHz: median sysclks (us) [min..max] n |" % c for c in clks)
        w(head + " Owner | Note |")
        w("|---|" + "---|" * len(clks) + "---|---|")
        for name, g in pair.gaps.items():
            cells = []
            for c in clks:
                st = g["per_clock"][c]
                if st is None:
                    cells.append(" - |")
                else:
                    cells.append(" %s (%s) [%s..%s] n=%d |" % (
                        num(st["median"]), usf(st["median"] / float(c)), num(st["min"]),
                        num(st["max"]), st["n"]))
            note = g["detail"].get("reason", "")
            if g["owner"] == MIXED:
                note = "fit: %.0f sysclks + %.2f us" % (g["detail"]["fit_driver_sysclks"],
                                                        g["detail"]["fit_card_us"])
            if g["owner"] in (MIXED, UNCLASSIFIED) and g["detail"].get("sck_periods"):
                note += ("; " if note else "") + "in SCK periods: " + ", ".join(
                    "%.2f at %d MHz" % (v, c) for c, v in sorted(g["detail"]["sck_periods"].items(),
                                                                reverse=True))
            layout = ["%s across %d builds at %d MHz" % (
                num(g["per_clock"][c]["build_median_range"]), g["per_clock"][c]["builds"], c)
                for c in clks if g["per_clock"][c] and g["per_clock"][c].get("builds", 1) > 1
                and g["per_clock"][c]["build_median_range"]]
            if layout:
                note += ("; " if note else "") + "build medians differ by " + ", ".join(layout)
            if g["unexplained"]:
                note = ("UNEXPLAINED: " + "; ".join(g["unexplained"]) +
                        ("; " + note if note else ""))
            w("| %s |%s %s | %s |" % (name, "".join(cells), g["owner"], note))
        w("")
        rows = [tp[(pair.cls, pair.kind, pair.speed, c)] for c in clks
                if (pair.cls, pair.kind, pair.speed, c) in tp]
        if rows:
            w("Throughput (median over %s complete transactions; sysclks, us in brackets):" %
              "/".join(str(r["n"]) for r in rows))
            w("")
            w("| Measure |" + "".join(" %d MHz |" % r["clock_mhz"] for r in rows))
            w("|---|" + "---|" * len(rows))

            def line(label, field, scale=True):
                cells = ""
                for r in rows:
                    v = r[field]
                    cells += " %s |" % ("-" if v is None else
                                        "%s (%s)" % (num(v), usf(v / float(r["clock_mhz"]))))
                w("| %s |%s" % (label, cells))
            line("CS-low time T", "cs_low")
            line("wire time (clocks x period), all", "wire")
            line("card-owned", "card")
            line("driver-owned", "driver")
            line("  of card-owned, overlap (driver work inside a card wait)", "overlap")
            line("unattributed (MIXED / UNCLASSIFIED)", "unattributed")
            cells = ""
            for r in rows:
                v = r["driver_share_pct"]
                cells += " %s |" % ("n/a (one clock)" if not r["attributed"]
                                    else ("-" if v is None else "%.1f%%" % v))
            w("| driver share of T |%s" % cells)
            line("residual (T less the parts)", "residual")
            for label, field in (("single-block sector time (us)", "per_sector_us"),
                                 ("sector cycle with the CMD13 that follows (us)",
                                  "cycle_per_sector_us"),
                                 ("per block within multi-block (us)", "per_block_us"),
                                 ("block period, CRC end to CRC end (us)", "block_period_us")):
                if any(r[field] is not None for r in rows):
                    w("| %s |%s" % (label, "".join(
                        " %s |" % usf(r[field]) if r[field] is not None else " - |"
                        for r in rows)))
            w("")
        elif not pair.kind.startswith("between"):
            w("Throughput is not computed for this group: no transaction in it has both its CS "
              "fall and its CS rise inside the capture window.")
            w("")

    # ---- tier 2/3/4
    w("## 6. Tier 2: hot-path driver-owned gaps, by cost x frequency")
    w("")
    w("Cost = the gap's median; frequency = how many times it occurs in one transaction. Per "
      "sector divides a multi-block transaction by its blocks, and a CMD13 by the blocks of the "
      "data command it follows. Gaps inside a card wait are tier 3.")
    w("")
    w("| Class | Transaction | Speed | MHz | Gap | Median sysclks | Per txn | us per txn | us per "
      "sector | % of T | Card us in txn |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in hot_rank(an):
        w("| %s | %s | %s | %d | %s | %s | x%s | %s | %s | %s | %s |" % (
            r["class"], r["kind"], r["speed"], r["clock_mhz"], r["gap"],
            num(r["median_sysclks"]), num(r["events_per_txn"]), usf(r["us_per_txn"]),
            usf(r["us_per_sector"]),
            "-" if r["pct_of_cs_low"] is None else "%.1f%%" % r["pct_of_cs_low"],
            usf(r["card_us_in_txn"])))
    w("")
    unc = []
    for pair in an.pairs.values():
        if pair.hot and not pair.kind.startswith("between (API"):
            for name, g in pair.gaps.items():
                if g["owner"] in (UNCLASSIFIED, MIXED) and g["kind"] not in ("span", "burstmax"):
                    nums = ", ".join("%s sysclks (%s us) at %d MHz" % (
                        num(v), usf(g["detail"]["us"][c]), c)
                        for c, v in sorted(g["detail"].get("sysclks", {}).items(),
                                           reverse=True))
                    unc.append("%s / %s / %s: %s: %s%s%s" % (
                        pair.cls, pair.kind, pair.speed, name, g["owner"],
                        (" [" + nums + "]") if nums else "",
                        (" (" + g["detail"].get("reason", "") + ")") if g["detail"].get(
                            "reason") else ""))
    if unc:
        w("Hot-path gaps with no owner (not ranked):")
        w("")
        for u in sorted(unc):
            w("- " + u)
        w("")
    w("## 7. Tier 3: driver work inside card time")
    w("")
    w("Every poll gap on a hot path, with its owner. Only a gap classed DRIVER is driver work "
      "proper; the others are listed so that a poll gap that missed the sysclk tolerance by a "
      "few sysclks is still visible.")
    w("")
    w("| Class | Transaction | Speed | MHz | Poll gap | Owner | Median sysclks | us | Polls per "
      "txn | Hidden us per txn | Card wait span us |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in hidden_rank(an):
        w("| %s | %s | %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
            r["class"], r["kind"], r["speed"], r["clock_mhz"], r["gap"], r["owner"],
            num(r["median_sysclks"]), usf(r["us"]), num(r["polls_per_txn"]),
            usf(r["hidden_us_per_txn"]), usf(r["wait_span_us"])))
    w("")
    w("## 8. Tier 4: cold-path driver-owned gaps, recorded")
    w("")
    w("| Class | Transaction | Speed | MHz | Gap | Median sysclks | us per txn | n |")
    w("|---|---|---|---|---|---|---|---|")
    for r in cold_rows(an):
        w("| %s | %s | %s | %d | %s | %s | %s | %d |" % (
            r["class"], r["kind"], r["speed"], r["clock_mhz"], r["gap"], num(r["median_sysclks"]),
            usf(r["us"]), r["n"]))
    w("")
    w("## 9. Unexplained gaps")
    w("")
    if not un:
        w("None.")
    for r in un:
        w("- %s / %s / %s: **%s** (%s): %s" % (r["class"], r["kind"], r["speed"], r["gap"],
                                               r["owner"], "; ".join(r["reasons"])))
    w("")
    if an.premeasure:
        w("## 10. The pre-registered edge measurements on one-shot captures")
        w("")
        w("From `cap_measure`, on a decode that carries the wire's own half-period. Rows with no "
          "value are omitted.")
        w("")
        for item in an.premeasure:
            rows = item["rows"]
            w("**%s** (%s MHz):" % (item["capture"], item["clock_mhz"]))
            if isinstance(rows, dict):
                w("- measurement error: %s" % rows["error"])
            elif not rows:
                w("- no row has a value on this capture (it holds no single-block read or write)")
            else:
                w("- " + "; ".join("%s=%s %s" % (r["id"], r["value"], r["verdict"])
                                   for r in rows))
            w("")
    w("## 11. The card's bit grid: replies, tokens and data blocks")
    w("")
    w("The host reads whole bytes counted from the CS fall; the card shifts bits out one a clock "
      "and may start a reply, a token or a block at any bit. This section reads the MISO bits "
      "with no byte boundary and reports where each thing starts against the host's grid. A "
      "reply starts at the first 1 to 0 edge after the command frame (an R1's MSB is 0). NCR is "
      "the whole bytes between the frame and the byte holding that start bit; the SPI limit is "
      "%d. For every command, a line that is low at the frame's end has no start-bit edge: 8 "
      "low bits are an R1 $00, a shorter run that rises within the byte is a rise and not an R1, "
      "a longer run is held low. A read's token is $FE (seven 1s then a 0), confirmed only when "
      "its block's CRC-16 holds, or a data error token; its block is placed by the shift, "
      "within %d bit(s) of the driver's first data bit, at which the block's CRC-16 holds "
      "(windows that start before the token's end are dropped, and windows that differ only by "
      "zero bits at both ends are one alignment). A write's data response is found as "
      "xxx0sss1 on the card's grid, every valid reading kept. "
      "These are facts about the wire. They are not tier-1 checks, and they change neither the "
      "tier-1 counts nor the exit status." % (NCR_MAX_BYTES, SHIFT_SEARCH_BITS))
    w("")
    gs = grid_summary(gi)
    w("| Item | Count | Flagged |")
    w("|---|---|---|")
    for key, name in GRID_ITEM_NAMES:
        item = name
        w("| %s | %d | %d |" % (key, sum(1 for r in gi if r["item"] == item),
                                sum(1 for r in gi if r["item"] == item and r["flags"])))
    w("")
    w("Replies: %d R1 (%d off-grid, %d late), %d rise (%d ambiguous), %d held low, %d with no "
      "start bit. Tokens off-grid: %d, error tokens: %d, start tokens unconfirmed: %d. Blocks "
      "shifted from the driver's: %d, ambiguous: %d, with no CRC alignment: %d. Data responses "
      "off-grid: %d, ambiguous: %d. Positive offsets and shifts are late." % (
          gs["replies_r1"], gs["replies_off_grid"], gs["replies_late"], gs["replies_rise"],
          gs["replies_ambiguous"], gs["replies_held_low"], gs["replies_none"],
          gs["tokens_off_grid"], gs["tokens_error"], gs["tokens_unconfirmed"],
          gs["blocks_shifted"], gs["blocks_ambiguous"], gs["blocks_unaligned"],
          gs["responses_off_grid"], gs["responses_ambiguous"]))
    w("")
    flagged = [r for r in gi if r["flags"]]
    if flagged:
        w("| Capture | Scenario | Window | Rep | MHz | Transaction | Item | Cmd | Where | Card's "
          "grid | Driver's bytes | Flags |")
        w("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in flagged:
            where, card, drv = grid_cells(r)
            w("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                r["capture"], r["scenario"], r["window"], r["repeat"], r["clock_mhz"],
                r["transaction_kind"], r["item"], r["cmd"], where, card, drv,
                "; ".join(r["flags"])))
        w("")
    else:
        w("No item is flagged.")
        w("")
    return "\n".join(L)


def as_json(an, inputs, burst_tol):
    gaps = []
    for key in sorted(an.pairs):
        pair = an.pairs[key]
        entry = {"class": pair.cls, "kind": pair.kind, "speed": pair.speed, "hot": pair.hot,
                 "instances": dict((str(c), len(pair.groups[c])) for c in pair.clocks()),
                 "gaps": []}
        for name, g in pair.gaps.items():
            entry["gaps"].append({
                "gap": name, "type": g["kind"], "owner": g["owner"],
                "per_clock": dict((str(c), g["per_clock"][c]) for c in pair.clocks()),
                "detail": json_safe(g["detail"]), "unexplained": g["unexplained"],
                "instances": dict((str(c), v) for c, v in g["instances"].items())})
        gaps.append(entry)
    doc = {
        "inputs": inputs,
        "tolerances": {"hub_jitter_sysclks": HUB_JITTER_SYSCLKS,
                       "driver_rel_tol": DRIVER_REL_TOL,
                       "card_rel_tol": CARD_REL_TOL, "card_abs_tol_us": CARD_ABS_TOL_US,
                       "split_factor": SPLIT_FACTOR, "burst_tol_samples": burst_tol,
                       "burst_gap_us": BURST_GAP_US, "bitbang_pitch_us": BITBANG_PITCH_US},
        "captures": [c.meta() for c in an.caps],
        "skipped": an.skipped, "unmatched": an.unmatched, "not_analysed": an.not_analysed,
        "fragments": [{"capture": f.ident, "scenario": f.scen, "window": f.win, "repeat": f.rep,
                       "segment": f.seg, "transaction": f.index, "clock_mhz": f.clk,
                       "bytes": f.nbytes, "why": f.fragment_reason} for f in an.fragments],
        "summary": {"tier1_failures": tier1_failures(an),
                    "tier1_expected": tier1_expected(an),
                    "fragments": len(an.fragments),
                    "burst_failures": burst_failures(an),
                    "unexplained": len(unexplained_rows(an))},
        "timelines": gaps,
        "throughput": throughput_rows(an),
        "tier1": [{"class": k[0], "kind": k[1], "clock_mhz": k[2], "check": k[3],
                   "pass": v[PASS], "fail": v[FAIL], "expected": v[EXPECTED],
                   "not_checked": v[NOT_CHECKED],
                   "n_a": v[NA], "where": v["where"]} for k, v in sorted(tier1_rows(an).items())],
        "cs_high": an.cs_high, "bursts": an.bursts,
        "tier2": hot_rank(an), "tier3": hidden_rank(an), "tier4": cold_rows(an),
        "unexplained": unexplained_rows(an), "premeasure": an.premeasure,
        "bit_grid": {"limits": {"ncr_max_bytes": NCR_MAX_BYTES,
                                "shift_search_bits": SHIFT_SEARCH_BITS},
                     "summary": grid_summary(grid_items(an)), "items": grid_items(an)},
    }
    if an.recoveries:
        doc["recovery_after_stall"] = an.recoveries
    return doc


def json_safe(obj):
    if isinstance(obj, dict):
        return dict((str(k), json_safe(v)) for k, v in obj.items())
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    return obj


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Analyse VALID bus captures: gaps, owners, throughput, tiers.")
    parser.add_argument("inputs", nargs="+", help="transcript logs, or directories of *.log")
    parser.add_argument("--scenarios", default=ci.DEFAULT_TABLE, help="the scenario table")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--no-measure", action="store_true",
                        help="skip the cap_measure rows on one-shot captures")
    parser.add_argument("--burst-tol-samples", type=int, default=BURST_TOL_SAMPLES,
                        help="allowed difference between a payload interval and the SCK period")
    args = parser.parse_args(argv)
    try:
        table = ci.parse_scenarios(args.scenarios)
    except (ci.TableError, OSError) as exc:
        print("bus_audit: cannot read the scenario table: %s" % exc, file=sys.stderr)
        return 2
    files = ci.gather_files(args.inputs)
    missing = [f for f in files if not os.path.isfile(f)]
    if missing or not files:
        print("bus_audit: no such transcript: %s" % (missing or args.inputs), file=sys.stderr)
        return 2
    caps, skipped, unmatched = load_captures(files, table, measure=not args.no_measure)
    if not caps:
        print("bus_audit: none of the %d transcript(s) holds a VALID capture" % len(files),
              file=sys.stderr)
        for s in skipped + unmatched:
            print("  %s: %s" % (s["capture"], s.get("reason", s.get("why"))), file=sys.stderr)
        return 2
    an = analyse(caps, args.burst_tol_samples)
    an.skipped, an.unmatched = skipped, unmatched
    an.not_analysed = missing_rows(table, caps)
    if args.json:
        print(json.dumps(as_json(an, args.inputs, args.burst_tol_samples), indent=2,
                         default=str))
    else:
        print(render(an, args.inputs, args.burst_tol_samples))
    return 1 if (tier1_failures(an) or burst_failures(an)) else 0


if __name__ == "__main__":
    sys.exit(main())
