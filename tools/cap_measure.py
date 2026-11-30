#!/usr/bin/env python3
"""The twenty-six edge measurements, taken over a decoded .cap bus capture.

WHAT THIS COVERS
----------------
Fifteen edges from the READ inventory (R1-R15) and eleven from the WRITE
inventory (W1-W9, W12, W13). W10 and W11 -- the busy onset and the programming
time -- are deliberately absent: programming time is a duration between two
edges milliseconds apart, and capturing millions of idle samples to find them is
the wrong instrument. They are measured by a cycle counter on the driver side.
Their rows appear in the table below marked EXCLUDED, because an inventory that
silently drops two rows reads as an inventory of twenty-four.

⛔ EVERY MEASUREMENT CARRIES ITS PRE-REGISTRATION, IN THIS FILE, ABOVE THE CODE
------------------------------------------------------------------------------
The table is defined before the first measurement function, and nothing below it
may change it. That ordering is the whole point. Twenty-six measurements written
against captures already in hand is fitting, not measuring, and a fitted number
is indistinguishable from a measured one once it is in a report.

So each row states, in advance: what is measured ON THE WIRE, what value or
range is expected, where that expectation comes from, and what a departure would
mean. Where a value is genuinely unknown the expectation is an explicit UNKNOWN
carrying its reason -- never a blank, because a blank reads as an oversight and
an UNKNOWN reads as a first reading, which is what it is. Ten of these edges
have never had measuring code of any kind; five have; eleven are on the write
side, where none has.

⛔ WHAT A DISAGREEMENT WITH THE DRIVER MEANS
-------------------------------------------
The driver knows what it INTENDED to send. The wire shows what ARRIVED. A
difference between them is the finding this instrument exists to produce, and
is not automatically an instrument bug. A decoder or measurement DEFECT is one
that ALSO fails against content known by construction -- which is why the
synthesizer exists and why the fixtures are run first.

⛔ ONE CONSTANT THAT MUST NOT BE BUILT ON
----------------------------------------
An SCK-rise-per-sector figure of 4736 appears in older material and is WRONG.
Two independent mechanisms read 4576 on the same sector, and the token-poll
length is card-dependent in any case, so no rise count is an invariant. Nothing
here carries a hard-coded rise count: where a clock total is needed it is
derived from the capture in front of it.

THE VERDICTS, AND WHY THERE ARE SIX OF THEM
-------------------------------------------
`as registered` and `DEPARTURE` are the two obvious ones. The other four exist
because collapsing them into those two is how a report starts lying:

- `first reading (was UNKNOWN)` -- a value was taken against an expectation that
  did not exist. That is neither a pass nor a failure; it is the reading.
- `INCONCLUSIVE` -- the limb that could have answered was silent. Reporting a
  confident verdict from a silent limb is worse than reporting nothing.
- `not measurable` -- the instrument structurally cannot see this.
- `no data in this capture` -- this capture does not carry the phase.

WHAT IS MEASURED, AND WHAT CANNOT BE
------------------------------------
Everything here is an interval between two edges ON THE WIRE, in samples, which
at this instrument's full rate are sysclks. Three inventory rows name events
that are internal to the P2 and leave no wire signature at all -- a `DIRH`, a
`pinclear`, a streamer's own sampling instant. Those are reported as NOT
MEASURABLE with the reason and with the surrogate that IS visible, never as a
number that quietly means something else.

Run:  python3 tools/cap_measure.py capture.cap
      python3 tools/cap_measure.py capture.cap --reference sector.bin
      python3 tools/cap_measure.py --preregistration        # the table alone
      python3 tools/cap_measure.py --compare A.cap B.cap [--reference v2]
                                                            # baseline vs comparison
      python3 tools/cap_measure.py capture.cap --eye --expect isp:LBA:SALT
      python3 tools/cap_measure.py capture.cap --eye --expect ispc:LBA:SALT [--eye-bits]
      python3 tools/cap_measure.py capture.cap --eye --expect aa55 [--eye-range LO HI]
      python3 tools/cap_measure.py capture.cap --reply-setup [--reply-edge-offset N]
                                                            # the eye over a known block, and
                                                            # the reply-path setup; each is
                                                            # printed INSTEAD of the 26 rows
"""

import argparse
import bisect
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cap_decode  # noqa: E402

SECTOR_SIZE = 512


# ---------------------------------------------------------------------------
# Expectation kinds
# ---------------------------------------------------------------------------
class Expect(object):
    kind = "expect"

    def holds(self, value):
        raise NotImplementedError

    def __str__(self):
        raise NotImplementedError


class Exactly(Expect):
    kind = "exact"

    def __init__(self, value, tol=0):
        self.value = value
        self.tol = tol

    def holds(self, value):
        if isinstance(self.value, bool):
            return bool(value) == self.value
        return abs(value - self.value) <= self.tol

    def __str__(self):
        if isinstance(self.value, bool):
            return "exactly %s" % ("true" if self.value else "false")
        return "exactly %s" % self.value if not self.tol \
            else "%s +/- %s" % (self.value, self.tol)


class Between(Expect):
    kind = "range"

    def __init__(self, lo, hi):
        self.lo, self.hi = lo, hi

    def holds(self, value):
        return self.lo <= value <= self.hi

    def __str__(self):
        return "between %s and %s" % (self.lo, self.hi)


class AtLeast(Expect):
    kind = "floor"

    def __init__(self, lo):
        self.lo = lo

    def holds(self, value):
        return value >= self.lo

    def __str__(self):
        return "at least %s" % self.lo


class Unknown(Expect):
    kind = "unknown"

    def __init__(self, reason):
        self.reason = reason

    def holds(self, value):
        return None                 # neither pass nor fail: this is a first reading

    def __str__(self):
        return "UNKNOWN -- %s" % self.reason


class PreReg(object):
    """One row of the pre-registration, fixed before any capture is opened."""

    def __init__(self, ident, inventory, title, measures, expect, units,
                 source, departure, sanity=None, excluded=False):
        self.id = ident
        self.inventory = inventory      # "READ" or "WRITE"
        self.title = title              # the inventory's own wording
        self.measures = measures        # what is measured ON THE WIRE
        self.expect = expect
        self.units = units
        self.source = source            # where the expectation comes from
        self.departure = departure      # what a departure would mean
        self.sanity = sanity            # a hard constraint even when magnitude is unknown
        self.excluded = excluded

    def as_dict(self):
        return {"id": self.id, "inventory": self.inventory, "title": self.title,
                "measures": self.measures, "expect": str(self.expect),
                "expect_kind": self.expect.kind, "units": self.units,
                "source": self.source, "departure": self.departure,
                "sanity": str(self.sanity) if self.sanity else None,
                "excluded": self.excluded}


# ===========================================================================
# ⛔ THE PRE-REGISTRATION. Stated here, above every measurement function.
# ===========================================================================
NOT_WIRE_VISIBLE = ("the named event is internal to the P2 and leaves no "
                    "signature on any of the four wires")

PREREGISTRATION = [
    # ---------------------------- READ ------------------------------------
    PreReg("R1", "READ", "CS-fall to first SCK rise",
           "samples from the CS fall to the first SCK rise inside that envelope. "
           "Note this driver clocks a priming byte immediately after asserting "
           "CS, so the first rise belongs to that byte and not to the command.",
           Unknown("never measured; the interval is Spin2 statement cost, and "
                   "the only prior for that is 200-600 sysclks for five "
                   "statements"),
           "samples",
           "no prior reading exists for this edge",
           "a value near zero would mean CS and the clock are effectively "
           "simultaneous, which changes where the card starts its byte frame",
           sanity=AtLeast(1)),

    PreReg("R2", "READ", "SCK rise to MOSI transition, command frame",
           "median samples from each SCK rise to the MOSI transition that "
           "follows it, across the six command bytes. This is phase cell 1: "
           "MOSI driven by the P_SYNC_TX smart pin.",
           Unknown("phase cell 1 has never been measured"),
           "samples",
           "cell 1 of the four phase cells; no reading exists",
           "a value outside one bit cell would mean MOSI is not launching on "
           "the clock edge the design assumes",
           sanity=Between(0, 64)),

    PreReg("R3", "READ", "SCK rise to MISO transition, response",
           "median samples from each SCK rise to the MISO transition that "
           "follows it, over card-driven bytes OUTSIDE the streamer burst. "
           "This is phase cell 2: MISO sampled by the P_SYNC_RX smart pin. The "
           "R1 byte alone is reported separately, since it is thin on edges.",
           Unknown("phase cell 2 has never been measured"),
           "samples",
           "cell 2 of the four phase cells; no reading exists",
           "the registered relation is that cells 2 and 3 differ by no more "
           "than one sysclk -- same wire, two regimes. A larger difference "
           "would refute 'no difference between streamer and smart pin other "
           "than timing'",
           sanity=Between(0, 64)),

    PreReg("R4", "READ", "inter-byte gap in the poll loop",
           "median idle samples between one byte's last SCK rise and the next "
           "byte's first, less one clock period. Reported also as idle SCK "
           "cycle equivalents and as the ratio of elapsed time to payload time.",
           Between(8.65, 34.6),
           "ratio (elapsed / payload)",
           "a prior reading of 17.3x the byte at 5.5% bus efficiency, taken at "
           "200 MHz on the post-burst stretch; the band here is that prior "
           "halved and doubled, because the definition of the interval may not "
           "match exactly and the rate is different",
           "whether the ratio holds at a higher sysclk is an open question this "
           "measurement exists to answer; the token poll is expected to be "
           "WORSE than the post-burst stretch, since it runs more interpreted "
           "statements per iteration"),

    PreReg("R5", "READ", "MISO $FF-to-$FE to first burst clock",
           "samples from the MISO fall that distinguishes the $FE start token "
           "from idle $FF -- it is the token's last bit -- to the first SCK "
           "rise of the streamer burst.",
           Unknown("never measured"),
           "samples",
           "no prior reading exists for this edge",
           "this is total latency from the wire event to the burst; it bounds "
           "R6 from above and any large excess is interpreter cost",
           sanity=AtLeast(1)),

    PreReg("R6", "READ", "last poll clock to first burst clock",
           "idle samples between the start-token byte's last SCK rise and the "
           "burst's first, less one clock period.",
           Between(200, 600),
           "samples",
           "the prior prices five interpreted Spin2 statements at 200-600 "
           "sysclks, and five statements sit in this window",
           "a reading under 50 would mean the interpreter is far faster than "
           "assumed, and the prior must be revised DOWN with it rather than "
           "left standing"),

    PreReg("R7", "READ", "MISO float window at the teardown",
           "NOT MEASURABLE. A digital capture records a level, never an "
           "impedance, so a floating pin and a driven one are indistinguishable "
           "here. What is reported instead is the wire-visible upper bound: the "
           "span between the last MISO transition before the burst and the "
           "first inside it.",
           Unknown("a level question; only an analogue pass can settle it"),
           "samples (upper bound only)",
           "the instrument has no amplitude axis",
           "nothing measured here can confirm or deny a float; the bound is "
           "reported so the window's size is on the record"),

    PreReg("R8", "READ", "SCK enable to first burst clock",
           "NOT MEASURABLE. " + NOT_WIRE_VISIBLE + " -- the enable is a cog "
           "instruction. It becomes measurable the moment the vehicle toggles a "
           "seam marker on one of the four spare capture channels.",
           Unknown("no wire signature"),
           "samples",
           "structural limit of a four-wire capture",
           "reporting a surrogate as if it were this interval would be the "
           "error; the row stays unmeasured until a marker channel exists"),

    PreReg("R9", "READ", "burst index, in whole bits",
           "two independent readings. First, the framing residue: the clock "
           "count from CS to the burst's first rise, modulo 8 -- the card frames "
           "bytes on 8-clock boundaries from CS, so a non-zero residue IS an "
           "index error. Second, the whole-bit rotation between the payload "
           "decoded off the wire and a supplied reference.",
           Exactly(0),
           "bits",
           "the read path is believed to have no index slip; this is the check "
           "of that belief rather than a restatement of it",
           "any non-zero value is a real index error, and the two readings "
           "corroborate each other: they can only agree by both being right"),

    PreReg("R10", "READ", "SCK rise to MISO transition, burst",
           "median samples from each SCK rise to the MISO transition that "
           "follows it, across the 4096 burst clocks. Phase cell 3: MISO read "
           "by the streamer. Spread is reported, because the prior's most "
           "striking property is that it had none.",
           Exactly(10, tol=0),
           "samples",
           "the only loop delay this project has measured: 10.000 sysclks, one "
           "bin, 2340 edges, zero spread, on one card at hp=7",
           "this figure is CARD-SPECIFIC and rate-specific. A different card is "
           "expected to differ and that is a result, not a fault. On the same "
           "card at the same rate, a departure means something in the rig or "
           "the driver moved, and no other reading in the run is trustworthy "
           "until it is explained"),

    PreReg("R11", "READ", "burst exit skew",
           "setup margin of the LAST MISO transition inside the burst: samples "
           "from that transition to the SCK rise that samples it. Positive "
           "means the card had the bit up before the final clock.",
           AtLeast(1),
           "samples",
           "the read path is safe by construction -- the streamer finishes "
           "after the clock -- but that derivation has never been verified",
           "a value at or below zero would mean the final bit is sampled before "
           "it is presented, and the derivation is wrong"),

    PreReg("R12", "READ", "last burst clock to first CRC clock",
           "idle samples between the burst's last SCK rise and the first CRC "
           "byte's first rise, less one clock period.",
           Between(320, 960),
           "samples",
           "DERIVED, NOT MEASURED: the prior prices five interpreted statements "
           "at 200-600 sysclks and eight statements sit in this window, so the "
           "band is that prior scaled by 8/5",
           "the derivation is the weak part of this row. A reading outside the "
           "band impeaches the scaling before it impeaches the driver"),

    PreReg("R13", "READ", "stray clocks -- the smart-pin rebuild under a live clock",
           "count of SCK rises inside the envelope that do not belong to a "
           "whole eight-clock byte run. Deliberately NOT scoped to the rebuild "
           "window: stray clocks shift the card's own byte frame, so scoping "
           "the count to a window whose bounds are themselves derived from that "
           "framing makes the measurement blind to exactly the fault it is "
           "looking for. Whether the strays land in the rebuild window is "
           "reported as a detail.",
           Exactly(0),
           "clocks",
           "the rebuild is expected to happen with the clock parked; nothing "
           "waits for it, which is why the row exists",
           "any clock that is not part of a byte means something is clocking "
           "the card outside a transfer -- and the card, which frames on eight "
           "clocks from CS, will have counted it"),

    PreReg("R14", "READ", "clocks after the data block",
           "clock count from the end of the last data block to the CS rise. The "
           "16 CRC clocks are expected to satisfy the requirement on their own. "
           "The CS-rise interval in samples is reported alongside.",
           AtLeast(8),
           "clocks",
           "the SD specification requires eight clock cycles after the end bit "
           "of the last data block, before the clock is shut down",
           "fewer than eight would be a specification violation on the read "
           "path, on the wire"),

    PreReg("R15", "READ", "reselect interval",
           "samples from the CS rise to the next CS fall.",
           Unknown("never measured; it is the variable a known wedge turns on"),
           "samples",
           "no prior reading exists",
           "this interval is what a reselect-during-programming defect turns "
           "on, so a first reading of it is the point",
           sanity=AtLeast(1)),

    # ---------------------------- WRITE -----------------------------------
    PreReg("W1", "WRITE", "CS-fall to first SCK rise, write command",
           "samples from the CS fall to the first SCK rise inside the write "
           "envelope. Identical in definition to R1 and DELIBERATELY REPORTED "
           "UNDER ITS OWN NAME: an earlier analysis computed this with "
           "direction-generic code and printed it under the label R1, so a "
           "write transcript read as a read one.",
           Unknown("never measured on the write path"),
           "samples",
           "no prior reading exists",
           "the registered relation is W1 = R1, since the same Spin2 sequence "
           "asserts CS on both paths. A difference would mean they are not the "
           "same sequence after all",
           sanity=AtLeast(1)),

    PreReg("W2", "WRITE", "SCK rise to MISO, R1 on the write path",
           "median samples from each SCK rise to the in-cell MISO transition "
           "after it, over the card-driven single bytes of the write path -- the "
           "R1 byte and the data-response token; plus the number of idle bytes "
           "the card took before answering. The R1 byte is reported separately "
           "because it is frequently $00, which carries no transition at all.",
           Unknown("never measured; and the specification's SPI timing values "
                   "section is removed from the Simplified Specification, so "
                   "there is no published bound to register against either"),
           "samples; bytes",
           "no prior reading, and no spec figure available in the tracked copy "
           "of the specification",
           "this is phase cell 2 again, on the write path; it should match R3",
           sanity=Between(0, 64)),

    PreReg("W3", "WRITE", "SCK rise to MOSI, $FE start token",
           "median samples from each SCK rise to the MOSI transition after it, "
           "across the start-token byte. Phase cell 1 measured immediately "
           "before the handover to the streamer.",
           Unknown("phase cell 1 has never been measured"),
           "samples",
           "cell 1; no reading exists",
           "the registered relation is W3 = R2, same cell, same wire. Their "
           "difference is the cleanest available test of that claim",
           sanity=Between(0, 64)),

    PreReg("W4", "WRITE", "pre-burst hold, MOSI low",
           "the hold window -- from the last pre-burst clock's falling edge to "
           "ONE FULL BIT CELL before the burst's first clock -- and whether MOSI "
           "stays LOW across all of it. The window stops short of the burst on "
           "purpose: the streamer drives bit 0 about half a cell early, and that "
           "launch is correct. The `pinclear` "
           "instant itself is NOT wire-visible -- and worse, the $FE token ends "
           "in a zero bit, so the instruction that pulls MOSI low leaves no edge "
           "at all. The window is therefore anchored on the last clock.",
           Exactly(True),
           "MOSI low for the whole window (duration in samples reported)",
           "the driver drives MOSI low across the teardown; whether it stays "
           "low has never been looked at",
           "any MOSI activity in this window is a handover glitch, which is one "
           "of three named ways the streamer and smart-pin regimes could differ "
           "by more than timing"),

    PreReg("W5", "WRITE", "first burst clock against the first driven bit",
           "samples from the FIRST MOSI transition inside the burst to the clock "
           "that should have sampled BIT 0 -- not to whichever clock happens to "
           "sample that transition, because those differ exactly when the fault "
           "is present. Positive means MOSI was up before the clock. NEGATIVE OR "
           "ZERO means the card clocked in a bit we had not yet driven. The bit "
           "index the transition belongs to is reported alongside. Paired with "
           "the payload rotation against a reference, which "
           "is the definitive limb -- edge timing is SILENT when the first bit "
           "happens to match the level already held.",
           AtLeast(1),
           "samples",
           "the shipped instruction order is believed to have no exposure, "
           "because the clock is started last. The alternate order under test "
           "is predicted to put the first clock edge at tick hp while the "
           "streamer starts around tick hp+3, which would slip one bit",
           "this is the single most consequential edge pair in the driver, and "
           "it has never been observed. A departure decides whether the "
           "alternate ordering can ever ship. HOW IT IS JUDGED: when the first "
           "transition is bit 0's, the edge limb decides. When it is not, the "
           "edge limb is structurally silent about bit 0, so the payload limb "
           "decides -- and with no reference the row reports INCONCLUSIVE "
           "rather than a verdict neither limb earned"),

    PreReg("W6", "WRITE", "SCK rise to MOSI transition, burst",
           "median samples from each SCK rise to the MOSI transition after it, "
           "across the 4096 burst clocks. Phase cell 4: MOSI driven by the "
           "streamer.",
           Unknown("cell 4 has never been measured directly; it has only ever "
                   "been inferred from which phase pads pass and which fail"),
           "samples",
           "the inference is a sawtooth: the losing pad moves with the clock "
           "rate, and the model that fits five rungs is pad congruent to -6 "
           "modulo the half period",
           "this row turns an inference into an observation. The registered "
           "relation is that the phase advances one sysclk per unit of the "
           "phase pad, which is what makes the sawtooth model testable",
           sanity=Between(0, 64)),

    PreReg("W7", "WRITE", "burst exit skew, write",
           "setup margin of the LAST MOSI transition inside the burst.",
           Unknown("the sign is genuinely unknown and IS the question: unlike "
                   "the read path, the write path has no construction argument "
                   "that makes it safe, because the streamer is started before "
                   "the clock"),
           "samples",
           "no derivation and no reading",
           "a value at or below zero means the last bit is clocked before it is "
           "driven"),

    PreReg("W8", "WRITE", "burst end to CRC bytes",
           "idle samples between the burst's last SCK rise and the first CRC "
           "byte's first rise, less one clock period. The MOSI smart pin is "
           "rebuilt in this window.",
           Unknown("never measured; the statement count in this window has not "
                   "been counted the way the read path's was"),
           "samples",
           "no prior reading",
           "this is the write-side twin of R12 and should be of the same order; "
           "a large difference points at the rebuild",
           sanity=AtLeast(1)),

    PreReg("W9", "WRITE", "CRC to data-response token",
           "the data-response token the card returned, masked to its five "
           "significant bits, and the idle samples from the last CRC clock to "
           "the token byte's first clock.",
           Exactly(0x05),
           "token value; samples",
           "0x05 is accepted, 0x0B is a CRC rejection, 0x0D is a write error; "
           "a healthy write returns 0x05",
           "a rejection token is the card refusing the block, and it names "
           "which of the two reasons applies -- something no status code "
           "outside the transaction can distinguish"),

    PreReg("W10", "WRITE", "response to busy onset", "EXCLUDED",
           Unknown("moved to a driver-side cycle counter"),
           "-",
           "a duration between two edges milliseconds apart",
           "capturing 1.75 million idle samples to find two edges is the wrong "
           "instrument; a cycle counter reads it directly",
           excluded=True),

    PreReg("W11", "WRITE", "busy release, programming time", "EXCLUDED",
           Unknown("moved to a driver-side cycle counter"),
           "-",
           "a duration between two edges milliseconds apart",
           "same reason as W10; and a whole write's busy period does not fit in "
           "hub RAM at full capture rate in any case",
           excluded=True),

    PreReg("W12", "WRITE", "trailing clocks",
           "clock count from the end of the data-response token to the CS rise, "
           "and separately from the busy release to the CS rise.",
           AtLeast(8),
           "clocks",
           "the SD specification requires eight clock cycles after the CRC "
           "status token before the clock is shut down",
           "THIS DRIVER HAS NEVER BEEN VERIFIED TO PROVIDE THEM. A departure "
           "here is a real finding about shipped code, and specifically must "
           "not be dismissed as an instrument artefact"),

    PreReg("W13", "WRITE", "trailing to CS rise, and the reselect",
           "samples from the last SCK rise to the CS rise, and from the CS rise "
           "to the next CS fall.",
           Unknown("never measured"),
           "samples",
           "no prior reading",
           "reselecting a card that is still programming is a known failure "
           "mode, and this interval is the one it turns on. Holding CS asserted "
           "has already been shown NOT to prevent it, so this row is looking at "
           "what the card is doing, not re-testing that",
           sanity=AtLeast(1)),
]

PREREG_BY_ID = dict((row.id, row) for row in PREREGISTRATION)

# Registered relations: claims BETWEEN measurements, which no single row can
# express. Checked after all rows are taken.
RELATIONS = [
    ("R3", "R10", 1,
     "phase cells 2 and 3 are the same wire in two regimes; the design claims "
     "no difference between streamer and smart pin other than timing"),
    ("W3", "R2", 1,
     "phase cell 1 measured on the write path and on the read path is the same "
     "cell; a difference means the regimes are not equivalent"),
    ("W1", "R1", 40,
     "the same Spin2 sequence asserts CS on both paths"),
]


# ---------------------------------------------------------------------------
# Verdicts
# ---------------------------------------------------------------------------
AS_REGISTERED = "as registered"
DEPARTURE = "DEPARTURE"
FIRST_READING = "first reading (was UNKNOWN)"
SANITY_VIOLATION = "SANITY VIOLATION"
NOT_MEASURABLE = "not measurable"
INCONCLUSIVE = "INCONCLUSIVE -- the limb that could answer was silent"
NO_DATA = "no data in this capture"


class Result(object):
    def __init__(self, ident, value=None, units=None, verdict=NO_DATA,
                 detail=None, note=""):
        self.id = ident
        self.value = value
        self.units = units
        self.verdict = verdict
        self.detail = detail or {}
        self.note = note

    def as_dict(self):
        return {"id": self.id, "value": self.value, "units": self.units,
                "verdict": self.verdict, "detail": self.detail,
                "note": self.note}


def _judge(ident, value, detail=None, note="", units=None):
    """Apply the row's registered expectation. Nothing else decides a verdict."""
    row = PREREG_BY_ID[ident]
    units = units or row.units
    if value is None:
        return Result(ident, None, units, NO_DATA, detail, note)
    if row.sanity is not None and not row.sanity.holds(value):
        return Result(ident, value, units, SANITY_VIOLATION, detail,
                      note or ("outside the hard constraint %s" % row.sanity))
    held = row.expect.holds(value)
    if held is None:
        return Result(ident, value, units, FIRST_READING, detail, note)
    return Result(ident, value, units, AS_REGISTERED if held else DEPARTURE,
                  detail, note)


# ---------------------------------------------------------------------------
# Small statistics, reported in full so "zero spread" stays checkable
# ---------------------------------------------------------------------------
class Stats(object):
    def __init__(self, values):
        self.values = sorted(values)
        self.n = len(self.values)

    @property
    def median(self):
        if not self.n:
            return None
        mid = self.n // 2
        if self.n % 2:
            return self.values[mid]
        return (self.values[mid - 1] + self.values[mid]) / 2.0

    @property
    def mode(self):
        if not self.n:
            return None
        counts = {}
        for value in self.values:
            counts[value] = counts.get(value, 0) + 1
        return max(counts.items(), key=lambda kv: (kv[1], -kv[0]))[0]

    def as_dict(self):
        if not self.n:
            return {"n": 0}
        return {"n": self.n, "min": self.values[0], "max": self.values[-1],
                "median": self.median, "mode": self.mode,
                "spread": self.values[-1] - self.values[0]}


# ---------------------------------------------------------------------------
# Wire helpers
# ---------------------------------------------------------------------------
def _edges_in(samples, bit, lo, hi):
    """Transitions of one channel in [lo, hi), as (index, new_level)."""
    out = []
    if lo < 1:
        lo = 1
    prev = (samples[lo - 1] >> bit) & 1
    for i in range(lo, min(hi, len(samples))):
        cur = (samples[i] >> bit) & 1
        if cur != prev:
            out.append((i, cur))
            prev = cur
    return out


def _rise_to_transition(rises, points, max_interval=None):
    """For each transition, the gap back to the SCK rise that precedes it.

    ⛔ `max_interval` is not an optimisation, it is a correctness filter. In the
    byte-at-a-time regime a byte's FIRST bit is launched during the idle gap
    before the byte, so its distance back to the previous clock is the gap and
    not the phase. Folding those in would report the interpreter's cost as a
    bit-cell phase. Pass one clock period and only in-cell launches survive.
    """
    out = []
    for point in points:
        pos = bisect.bisect_right(rises, point) - 1
        if pos < 0:
            continue
        gap = point - rises[pos]
        if max_interval is not None and gap >= max_interval:
            continue
        out.append(gap)
    return out


def _setup_margins(rises, points):
    """For each transition, the gap forward to the clock that samples it."""
    out = []
    for point in points:
        pos = bisect.bisect_left(rises, point)
        if pos < len(rises):
            out.append((rises[pos] - point, pos))
    return out


def _bit_string(data):
    return "".join("1" if (byte >> shift) & 1 else "0"
                   for byte in data for shift in range(7, -1, -1))


# The position-stamped fixtures, known by construction, so a reference never has to be a file.
# v1 (idx & $FF) has PERIOD 256 and is BLIND to a half-sector slip; v2 is slip-complete -- no
# rotation of 1..511 reproduces it.
STAMPS = {
    "v1": bytes(i & 0xFF for i in range(SECTOR_SIZE)),
    "v2": bytes((i + (i >> 8)) & 0xFF for i in range(SECTOR_SIZE)),
}


def whole_bit_rotation(wire, reference):
    """How many whole bits `wire` is rotated left relative to `reference`.

    Returns None when no rotation explains the difference, which is a real
    answer and a different one from zero: it means the content differs by
    something that is not an index slip at all.
    """
    if len(wire) != len(reference):
        return None
    if wire == reference:
        return 0
    ref_bits = _bit_string(reference)
    found = (ref_bits + ref_bits).find(_bit_string(wire))
    if found < 0 or found >= len(ref_bits):
        return None
    return found


class Context(object):
    """Everything a measurement is allowed to look at."""

    def __init__(self, result, reference=None):
        self.decode = result
        self.capture = result.capture
        self.samples = result.capture.samples
        self.chan = result.capture.chan
        self.hp = result.capture.hp or 0
        self.reference = reference
        self.arm = result.capture.header.get("arm", "")
        self.read = next(iter(result.read_transactions()), None)
        self.write = next(iter(result.write_transactions()), None)

    def next_cs_fall(self, txn):
        for other in self.decode.transactions:
            if other.envelope.cs_fall > (txn.envelope.cs_rise or -1):
                return other.envelope.cs_fall
        return None


# ---------------------------------------------------------------------------
# The READ inventory
# ---------------------------------------------------------------------------
def m_R1(ctx):
    txn = ctx.read
    if txn is None or not txn.bytes:
        return Result("R1", verdict=NO_DATA)
    value = txn.bytes[0].first_rise - txn.envelope.cs_fall
    return _judge("R1", value,
                  {"cs_fall": txn.envelope.cs_fall,
                   "first_rise": txn.bytes[0].first_rise,
                   "ns": ctx.capture.ns(value)})


def _cell_over(ctx, txn, items, channel_bit):
    """Phase cell over an arbitrary set of bytes: in-cell launches only."""
    if not items:
        return None, None
    rises = sorted(r for b in items for r in b.rises)
    points = []
    for item in items:
        points.extend(i for i, _ in _edges_in(ctx.samples, channel_bit,
                                              item.first_rise - 2 * ctx.hp,
                                              item.last_rise + 2 * ctx.hp))
    points = sorted(set(points))
    cell = 2 * ctx.hp if ctx.hp else None
    return Stats(_rise_to_transition(rises, points, cell)), points


def _cell_from_phase(ctx, txn, phase_name, channel_bit):
    phase = txn.phase(phase_name)
    if phase is None:
        return None, None
    return _cell_over(ctx, txn, txn.bytes[phase.first:phase.last + 1], channel_bit)


def m_R2(ctx):
    txn = ctx.read
    if txn is None:
        return Result("R2", verdict=NO_DATA)
    stats, _ = _cell_from_phase(ctx, txn, "command", ctx.chan.mosi)
    if stats is None or not stats.n:
        return Result("R2", verdict=NO_DATA,
                      note="no MOSI transitions inside the command frame")
    return _judge("R2", stats.median, stats.as_dict())


def _non_burst_card_bytes(ctx, txn):
    """Card-driven bytes that are NOT part of the streamer burst."""
    payload = txn.phase("payload")
    lo = payload.first if payload else None
    hi = payload.last if payload else None
    out = []
    for item in txn.bytes:
        if lo is not None and lo <= item.ordinal <= hi:
            continue
        out.append(item)
    return out


def m_R3(ctx):
    txn = ctx.read
    if txn is None:
        return Result("R3", verdict=NO_DATA)
    items = _non_burst_card_bytes(ctx, txn)
    if not items:
        return Result("R3", verdict=NO_DATA)
    stats, _ = _cell_over(ctx, txn, items, ctx.chan.miso)
    if stats is None or not stats.n:
        return Result("R3", verdict=NO_DATA,
                      note="the card drove no MISO transitions outside the burst")
    detail = stats.as_dict()
    r1_stats, _ = _cell_from_phase(ctx, txn, "response", ctx.chan.miso)
    detail["r1_byte_only"] = r1_stats.as_dict() if r1_stats else {"n": 0}
    return _judge("R3", stats.median, detail)


def m_R4(ctx):
    txn = ctx.read
    if txn is None or ctx.hp <= 0:
        return Result("R4", verdict=NO_DATA)
    gaps = [b.gap_before for b in txn.bytes[1:] if b.gap_before > 0]
    if not gaps:
        return Result("R4", verdict=NO_DATA,
                      note="every byte in this envelope was clocked back to back")
    stats = Stats(gaps)
    byte_time = 8 * 2 * ctx.hp
    idle = stats.median
    ratio = (idle + byte_time) / float(byte_time)
    detail = stats.as_dict()
    detail.update({"byte_time_samples": byte_time,
                   "idle_sck_cycle_equivalents": idle / float(2 * ctx.hp),
                   "median_idle_samples": idle,
                   "bus_efficiency_percent": 100.0 / ratio})
    return _judge("R4", ratio, detail, units="ratio (elapsed / payload)")


def m_R5(ctx):
    txn = ctx.read
    if txn is None or txn.phase("data-token") is None or txn.phase("payload") is None:
        return Result("R5", verdict=NO_DATA)
    token = txn.phase("data-token")
    item = txn.bytes[token.first]
    falls = [i for i, level in _edges_in(ctx.samples, ctx.chan.miso,
                                         item.first_rise - 2 * ctx.hp,
                                         item.last_rise + 1) if level == 0]
    if not falls:
        return Result("R5", verdict=NO_DATA,
                      note="the token byte carried no MISO fall to anchor on")
    burst_first = txn.bytes[txn.phase("payload").first].first_rise
    value = burst_first - falls[-1]
    return _judge("R5", value, {"token_miso_fall": falls[-1],
                                "burst_first_rise": burst_first,
                                "ns": ctx.capture.ns(value)})


def _gap_before_phase(ctx, txn, name):
    phase = txn.phase(name)
    if phase is None:
        return None
    return txn.bytes[phase.first].gap_before


def m_R6(ctx):
    txn = ctx.read
    if txn is None:
        return Result("R6", verdict=NO_DATA)
    value = _gap_before_phase(ctx, txn, "payload")
    if value is None:
        return Result("R6", verdict=NO_DATA)
    return _judge("R6", value, {"ns": ctx.capture.ns(value)})


def m_R7(ctx):
    txn = ctx.read
    if txn is None or txn.phase("payload") is None:
        return Result("R7", verdict=NO_DATA)
    payload = txn.phase("payload")
    burst_first = txn.bytes[payload.first].first_rise
    before = _edges_in(ctx.samples, ctx.chan.miso,
                       txn.envelope.cs_fall, burst_first)
    after = _edges_in(ctx.samples, ctx.chan.miso, burst_first,
                      txn.bytes[payload.last].last_rise)
    bound = None
    if before and after:
        bound = after[0][0] - before[-1][0]
    return Result("R7", None, PREREG_BY_ID["R7"].units, NOT_MEASURABLE,
                  {"static_window_upper_bound_samples": bound,
                   "last_miso_edge_before_burst": before[-1][0] if before else None,
                   "first_miso_edge_in_burst": after[0][0] if after else None},
                  "a digital capture records a level, never an impedance")


def m_R8(ctx):
    return Result("R8", None, PREREG_BY_ID["R8"].units, NOT_MEASURABLE,
                  {"marker_channels_present": False},
                  "no seam marker channel is declared in this capture's chanmap")


def m_R9(ctx):
    txn = ctx.read
    if txn is None or txn.phase("payload") is None:
        return Result("R9", verdict=NO_DATA)
    payload = txn.phase("payload")
    ordinal = payload.first
    # Byte ordinals are counted from CS in units of eight clocks, so a payload
    # that starts on a byte ordinal is already on the card's own frame. The
    # residue that could be non-zero is the envelope's leftover clock count.
    residue = txn.leftover_clocks
    detail = {"envelope_clock_residue": residue,
              "payload_first_byte_ordinal": ordinal,
              "payload_first_rise": txn.bytes[ordinal].first_rise}
    slip = None
    if ctx.reference is not None and txn.payload is not None:
        slip = whole_bit_rotation(txn.payload, ctx.reference)
        detail["payload_bit_slip"] = slip
        detail["payload_matches_reference"] = (txn.payload == ctx.reference)
        if slip is None:
            detail["payload_bit_slip_note"] = (
                "the wire payload is not any whole-bit rotation of the "
                "reference -- this is a content difference, not an index slip")
    else:
        detail["payload_bit_slip"] = None
        detail["payload_bit_slip_note"] = (
            "UNKNOWN: no reference block was supplied, so the definitive limb "
            "of this measurement was not taken")
    value = residue if slip in (None, 0) else slip
    if slip is not None and slip != 0:
        value = slip
    return _judge("R9", value, detail)


def m_R10(ctx):
    txn = ctx.read
    if txn is None or txn.phase("payload") is None:
        return Result("R10", verdict=NO_DATA)
    payload = txn.phase("payload")
    rises = [r for b in txn.bytes[payload.first:payload.last + 1] for r in b.rises]
    points = [i for i, _ in _edges_in(ctx.samples, ctx.chan.miso,
                                      rises[0] - 2 * ctx.hp, rises[-1] + 2 * ctx.hp)]
    stats = Stats(_rise_to_transition(rises, points))
    if not stats.n:
        return Result("R10", verdict=NO_DATA)
    return _judge("R10", stats.mode, stats.as_dict())


def _exit_skew(ctx, txn, phase_name, channel_bit, which="last"):
    phase = txn.phase(phase_name)
    if phase is None:
        return None
    rises = [r for b in txn.bytes[phase.first:phase.last + 1] for r in b.rises]
    points = [i for i, _ in _edges_in(ctx.samples, channel_bit,
                                      rises[0] - 2 * ctx.hp, rises[-1] + 1)]
    if not points:
        return None
    margins = _setup_margins(rises, points)
    if not margins:
        return None
    margin, index = margins[-1 if which == "last" else 0]
    return {"margin": margin, "bit_index": index,
            "transition": points[-1 if which == "last" else 0],
            "clock": rises[index], "transitions_seen": len(points)}


def m_R11(ctx):
    txn = ctx.read
    if txn is None:
        return Result("R11", verdict=NO_DATA)
    found = _exit_skew(ctx, txn, "payload", ctx.chan.miso, "last")
    if found is None:
        return Result("R11", verdict=NO_DATA)
    return _judge("R11", found["margin"], found)


def m_R12(ctx):
    txn = ctx.read
    if txn is None:
        return Result("R12", verdict=NO_DATA)
    value = _gap_before_phase(ctx, txn, "data-crc")
    if value is None:
        return Result("R12", verdict=NO_DATA)
    return _judge("R12", value, {"ns": ctx.capture.ns(value)})


def _stray_clocks(ctx, txn):
    """SCK rises that are not part of a whole eight-clock byte run.

    A run is a maximal group of rises spaced at the clock period. Anything whose
    run length is not a multiple of eight is a stray, and the card counted it:
    it frames bytes on eight clocks from CS and has no way to know a clock was
    not meant for it.
    """
    if ctx.hp <= 0:
        return None
    # ⛔ Taken from the ENVELOPE's rises, not from the byte grouping. Bytes are
    # groups of eight and any clock that does not complete a group is dropped
    # from them -- so reading strays out of the byte list would shorten the LAST
    # honest byte run by however many strays there were, and report that
    # shortfall as an extra fault. Seen, on a fixture carrying exactly two.
    all_rises, _ = cap_decode.signal_edges(ctx.samples, ctx.chan.sck)
    rises = [r for r in all_rises if txn.envelope.contains(r)]
    if not rises:
        return None
    period = 2 * ctx.hp
    runs = [[rises[0]]]
    for rise in rises[1:]:
        if rise - runs[-1][-1] <= period:
            runs[-1].append(rise)
        else:
            runs.append([rise])
    strays = [r for run in runs if len(run) % 8 for r in run]
    return strays, runs


def m_R13(ctx):
    txn = ctx.read
    if txn is None:
        return Result("R13", verdict=NO_DATA)
    found = _stray_clocks(ctx, txn)
    if found is None:
        return Result("R13", verdict=NO_DATA)
    strays, runs = found
    detail = {"clock_runs": len(runs),
              "run_lengths": sorted(set(len(r) for r in runs)),
              "stray_samples": strays[:16],
              "envelope_clock_residue": txn.leftover_clocks}
    # Where the strays sit is located against the LONGEST run, which is the
    # streamer burst. That anchor survives a framing error; a phase boundary
    # does not, because a stray is what moved the boundary.
    if runs:
        burst = max(runs, key=len)
        detail["strays_after_the_burst"] = sum(1 for s in strays if s > burst[-1])
        detail["strays_before_the_burst"] = sum(1 for s in strays if s < burst[0])
    return _judge("R13", len(strays), detail)


def m_R14(ctx):
    txn = ctx.read
    if txn is None or txn.phase("payload") is None:
        return Result("R14", verdict=NO_DATA)
    payload = txn.phase("payload")
    after = [b for b in txn.bytes if b.ordinal > payload.last]
    clocks = 8 * len(after)
    detail = {"clocks_after_block": clocks,
              "bytes_after_block": len(after)}
    if txn.envelope.cs_rise is not None and after:
        detail["last_clock_to_cs_rise"] = txn.envelope.cs_rise - after[-1].last_rise
    return _judge("R14", clocks, detail)


def m_R15(ctx):
    txn = ctx.read
    if txn is None or txn.envelope.cs_rise is None:
        return Result("R15", verdict=NO_DATA)
    nxt = ctx.next_cs_fall(txn)
    if nxt is None:
        return Result("R15", verdict=NO_DATA,
                      note="the capture ends before the card is reselected")
    value = nxt - txn.envelope.cs_rise
    return _judge("R15", value, {"cs_rise": txn.envelope.cs_rise,
                                 "next_cs_fall": nxt,
                                 "ns": ctx.capture.ns(value)})


# ---------------------------------------------------------------------------
# The WRITE inventory
# ---------------------------------------------------------------------------
def m_W1(ctx):
    txn = ctx.write
    if txn is None or not txn.bytes:
        return Result("W1", verdict=NO_DATA)
    value = txn.bytes[0].first_rise - txn.envelope.cs_fall
    return _judge("W1", value, {"cs_fall": txn.envelope.cs_fall,
                                "first_rise": txn.bytes[0].first_rise,
                                "ns": ctx.capture.ns(value)})


def m_W2(ctx):
    txn = ctx.write
    if txn is None:
        return Result("W2", verdict=NO_DATA)
    # The R1 byte on this path is very often $00, which carries NO in-cell MISO
    # transition at all -- every bit is the same level. Measuring cell 2 from
    # that byte alone would return "no data" on a perfectly healthy capture, so
    # the cell is taken over both card-driven single bytes and the R1 byte's own
    # contribution is reported separately.
    items = []
    for name in ("response", "data-response"):
        phase = txn.phase(name)
        if phase is not None:
            items.extend(txn.bytes[phase.first:phase.last + 1])
    stats, _ = _cell_over(ctx, txn, items, ctx.chan.miso)
    response = txn.phase("response")
    detail = stats.as_dict() if stats else {"n": 0}
    r1_stats, _ = _cell_from_phase(ctx, txn, "response", ctx.chan.miso)
    detail["r1_byte_only"] = r1_stats.as_dict() if r1_stats else {"n": 0}
    if response is not None:
        detail["ncr_bytes"] = response.detail.get("ncr_bytes")
        detail["r1"] = response.detail.get("r1")
    if stats is None or not stats.n:
        return Result("W2", None, PREREG_BY_ID["W2"].units, NO_DATA, detail,
                      "the response byte carried no MISO transition")
    return _judge("W2", stats.median, detail)


def m_W3(ctx):
    txn = ctx.write
    if txn is None:
        return Result("W3", verdict=NO_DATA)
    stats, _ = _cell_from_phase(ctx, txn, "start-token", ctx.chan.mosi)
    if stats is None or not stats.n:
        return Result("W3", verdict=NO_DATA)
    return _judge("W3", stats.median, stats.as_dict())


def m_W4(ctx):
    txn = ctx.write
    if txn is None or txn.phase("payload") is None:
        return Result("W4", verdict=NO_DATA)
    payload = txn.phase("payload")
    first = txn.bytes[payload.first]
    prior = [b for b in txn.bytes if b.ordinal < payload.first]
    if not prior:
        return Result("W4", verdict=NO_DATA)
    # ⛔ The window STOPS one full bit cell before the burst's first clock. The
    # streamer legitimately drives bit 0 about half a cell ahead of that clock,
    # and a window running right up to it would report that correct launch as a
    # hold violation -- which it did, on a fixture known healthy by
    # construction, until this bound was put in. Anything driving MOSI more than
    # a whole bit cell early is what this row is looking for.
    lo = prior[-1].last_rise + ctx.hp
    hi = first.first_rise - 2 * ctx.hp
    if hi <= lo:
        return Result("W4", verdict=NO_DATA,
                      note="the pre-burst window is shorter than one bit cell")
    window = ctx.samples[lo:hi]
    bit = 1 << ctx.chan.mosi
    high = sum(1 for byte in window if byte & bit)
    edges = _edges_in(ctx.samples, ctx.chan.mosi, lo + 1, hi)
    all_low = (high == 0)
    return _judge("W4", all_low,
                  {"window_samples": hi - lo, "samples_mosi_high": high,
                   "mosi_transitions_in_window": len(edges),
                   "window": [lo, hi], "ns": ctx.capture.ns(hi - lo)},
                  units="MOSI low for the whole window")


def m_W5(ctx):
    txn = ctx.write
    if txn is None or txn.phase("payload") is None:
        return Result("W5", verdict=NO_DATA)
    found = _exit_skew(ctx, txn, "payload", ctx.chan.mosi, "first")
    if found is None:
        return Result("W5", verdict=NO_DATA,
                      note="the burst carried no MOSI transition at all")
    # ⛔ Measured against BIT 0's OWN CLOCK, not against whichever clock happens
    # to sample the first transition. Those differ exactly when the fault is
    # present: a late streamer leaves bit 0 undriven, so the first transition
    # belongs to bit 1 and its own setup margin looks perfectly healthy. Against
    # bit 0's clock the value goes negative, which is the fault stated plainly.
    payload = txn.phase("payload")
    bit0_clock = txn.bytes[payload.first].first_rise
    detail = dict(found)
    detail["bit0_clock"] = bit0_clock
    detail["margin_against_its_own_clock"] = found["margin"]
    detail["arm"] = ctx.arm
    if found["bit_index"] != 0:
        detail["edge_limb_note"] = (
            "the first MOSI transition belongs to bit %d, not bit 0: bits "
            "before it matched the level already held, so edge timing is "
            "SILENT about them. The payload limb below is the one that speaks."
            % found["bit_index"])
    intact = None
    if ctx.reference is not None and txn.payload is not None:
        slip = whole_bit_rotation(txn.payload, ctx.reference)
        intact = (txn.payload == ctx.reference)
        detail["payload_bit_slip"] = slip
        detail["payload_matches_reference"] = intact
        if slip is None:
            detail["payload_bit_slip_note"] = (
                "the wire payload is not any whole-bit rotation of the "
                "reference. A streamer that starts late does not rotate the "
                "block, it displaces it -- the held level is clocked in at the "
                "head and the tail bit never reaches the card")
    else:
        detail["payload_bit_slip"] = None
        detail["payload_bit_slip_note"] = (
            "UNKNOWN: no reference block was supplied, so the definitive limb "
            "of this measurement was not taken")

    value = bit0_clock - found["transition"]
    if found["bit_index"] == 0:
        # The edge limb saw bit 0 itself, so it is authoritative and the
        # registered expectation decides.
        return _judge("W5", value, detail)

    # ⛔ THE EDGE LIMB IS SILENT, so it must not deliver a confident verdict.
    # When the block's leading bits happen to match the level the pre-burst hold
    # already established, there is no transition to time and the value below
    # measures a later bit's launch against bit 0's clock. Judging that as a
    # departure would report a HEALTHY transfer as the driver's most serious
    # defect, purely because of what the block's first byte contained. The
    # payload limb is the one that can speak; where it was not taken, the honest
    # answer is that neither limb answered.
    if intact is None:
        return Result("W5", value, PREREG_BY_ID["W5"].units, INCONCLUSIVE, detail,
                      "no transition on bit 0 and no reference block: neither "
                      "limb of this measurement could answer")
    if intact:
        # *** REPORT THE LIMB THAT DECIDED, NOT THE ONE THAT WAS SILENT. ***
        # `value` is the edge limb's number and the edge limb just said it cannot speak: with
        # bit 0 undriven it measures a LATER bit's launch against bit 0's clock, so it comes
        # out negative on a transfer that is provably intact. Printing -206 in the headline
        # beside "as registered" invites a reader to treat the silent limb's arithmetic as the
        # finding. The
        # deciding fact is the payload slip, so that is what the headline carries; the edge
        # number stays in the detail where its caveat travels with it.
        detail["edge_limb_value_samples"] = value
        return Result("W5", detail.get("payload_bit_slip"),
                      "bits of payload slip (payload limb; edge limb silent)", AS_REGISTERED,
                      detail,
                      "the edge limb was silent on bit 0, but the block arrived "
                      "exactly as intended, so nothing slipped")
    return Result("W5", value, PREREG_BY_ID["W5"].units, DEPARTURE, detail,
                  "the edge limb was silent on bit 0; this verdict rests on the "
                  "payload limb, which shows the block did not arrive intact")


def m_W6(ctx):
    txn = ctx.write
    if txn is None or txn.phase("payload") is None:
        return Result("W6", verdict=NO_DATA)
    payload = txn.phase("payload")
    rises = [r for b in txn.bytes[payload.first:payload.last + 1] for r in b.rises]
    points = [i for i, _ in _edges_in(ctx.samples, ctx.chan.mosi,
                                      rises[0] - 2 * ctx.hp, rises[-1] + 2 * ctx.hp)]
    stats = Stats(_rise_to_transition(rises, points))
    if not stats.n:
        return Result("W6", verdict=NO_DATA)
    return _judge("W6", stats.mode, stats.as_dict())


def m_W7(ctx):
    txn = ctx.write
    if txn is None:
        return Result("W7", verdict=NO_DATA)
    found = _exit_skew(ctx, txn, "payload", ctx.chan.mosi, "last")
    if found is None:
        return Result("W7", verdict=NO_DATA)
    return _judge("W7", found["margin"], found)


def m_W8(ctx):
    txn = ctx.write
    if txn is None:
        return Result("W8", verdict=NO_DATA)
    value = _gap_before_phase(ctx, txn, "data-crc")
    if value is None:
        return Result("W8", verdict=NO_DATA)
    return _judge("W8", value, {"ns": ctx.capture.ns(value)})


def m_W9(ctx):
    txn = ctx.write
    if txn is None or txn.phase("data-response") is None:
        return Result("W9", verdict=NO_DATA)
    phase = txn.phase("data-response")
    detail = dict(phase.detail)
    detail["latency_samples"] = txn.bytes[phase.first].gap_before
    detail["ns"] = ctx.capture.ns(txn.bytes[phase.first].gap_before)
    return _judge("W9", phase.detail["status"], detail, units="token value")


def m_W12(ctx):
    txn = ctx.write
    if txn is None or txn.phase("data-response") is None:
        return Result("W12", verdict=NO_DATA)
    phase = txn.phase("data-response")
    after = [b for b in txn.bytes if b.ordinal > phase.last]
    clocks = 8 * len(after)
    detail = {"clocks_after_response_token": clocks,
              "bytes_after_response_token": len(after)}

    # The busy release is a MISO rise inside the busy stretch. It is reported
    # because the specification's clock requirement and the driver's own exit
    # are anchored on different events, and conflating them would hide a gap.
    busy = txn.phase("busy")
    if busy is not None and after:
        lo = txn.bytes[busy.first].first_rise
        hi = txn.envelope.cs_rise or len(ctx.samples)
        rises = [i for i, level in _edges_in(ctx.samples, ctx.chan.miso, lo, hi)
                 if level == 1]
        if rises:
            release = rises[0]
            detail["busy_release_sample"] = release
            detail["clocks_after_busy_release"] = sum(
                1 for b in txn.bytes for r in b.rises if r > release)

    # *** A COUNT THE CAPTURE CUT OFF IS A FLOOR, AND MUST NOT BE PRINTED AS A VALUE. ***
    #
    # W12 counts clocks from the data-response token to the CS rise. When the capture
    # ends with CS still asserted -- which is the normal shape of a write capture, since
    # the busy period outruns the sample depth -- that CS rise is not in the artifact and
    # the count stops at the capture boundary instead.
    #
    # The verdict is still sound, but ONLY because W12 registers a LOWER bound: a
    # truncated count can only be smaller than the true one, so clearing `at least 8`
    # with a floor clears it for real. Against an at-most bound the same number would
    # prove nothing. Say which of the two this is, in the row, rather than leaving a
    # reader to work it out -- a measurement record once published "they are: 504"
    # from exactly this row and the true figure is "at least 504".
    if txn.envelope.cs_rise is None:
        detail["truncated_by_capture_end"] = True
        return _judge("W12", clocks, detail,
                      note="A FLOOR, NOT A COUNT -- the capture ended with CS still "
                           "asserted, so the CS rise this interval runs to is not in "
                           "the artifact. The true count is at least this. The verdict "
                           "holds only because W12 registers a lower bound")
    return _judge("W12", clocks, detail)


def m_W13(ctx):
    """*** W13'S INTERVAL STRADDLES THE BUSY PERIOD FROM BOTH SIDES. ***

    This row is silent on every capture of the existing arms, and it says why -- silence
    without a reason would read as an oversight rather than as the structural result it is.
    The two silences have different causes and both are dead ends for a re-run:

      * a WRITE-armed capture runs out of sample depth before the CS rise, because the card's
        busy period outruns the budget. Every write capture we hold decodes `CS 0..(open)`.
      * a BUSY-RELEASE-armed capture opens AFTER that CS rise, so it holds a poll fragment and
        a CMD13 and no write transaction at all.

    That is the same trap that moved W10 and W11 to a driver-side counter. Saying so in the row
    is what stops the next reader asking the bench for a run that cannot produce it.
    """
    txn = ctx.write
    if txn is None:
        return Result("W13", verdict=NO_DATA,
                      note="no write transaction in this capture; if the arm is "
                           "ARM_AT_BUSY_RELEASE the window opened AFTER the write's CS rise, "
                           "which is the edge this row measures to")
    if txn.envelope.cs_rise is None:
        return Result("W13", verdict=NO_DATA,
                      note="the capture ends with CS still asserted, so the CS rise this row "
                           "measures to is not in the artifact. NOT fixable by re-running the "
                           "same arm -- the busy period outruns the sample depth, the same "
                           "reason W10 and W11 became driver-side counters")
    if not txn.bytes:
        return Result("W13", verdict=NO_DATA,
                      note="the write envelope carries no clocked bytes")
    trailing_to_cs = txn.envelope.cs_rise - txn.bytes[-1].last_rise
    detail = {"last_clock_to_cs_rise": trailing_to_cs,
              "ns": ctx.capture.ns(trailing_to_cs)}
    nxt = ctx.next_cs_fall(txn)
    if nxt is not None:
        detail["cs_rise_to_next_cs_fall"] = nxt - txn.envelope.cs_rise
    return _judge("W13", trailing_to_cs, detail)


MEASUREMENTS = [
    m_R1, m_R2, m_R3, m_R4, m_R5, m_R6, m_R7, m_R8, m_R9, m_R10,
    m_R11, m_R12, m_R13, m_R14, m_R15,
    m_W1, m_W2, m_W3, m_W4, m_W5, m_W6, m_W7, m_W8, m_W9, m_W12, m_W13,
]

assert len(MEASUREMENTS) == 26, "the inventory is 26 rows: R1-R15 and W1-W9, W12, W13"


def measure(decode_result, reference=None):
    """Take every measurement this capture supports. Order is the inventory's."""
    ctx = Context(decode_result, reference)
    return [fn(ctx) for fn in MEASUREMENTS], ctx


def check_relations(results):
    """The claims that live BETWEEN measurements, which no row can hold alone."""
    by_id = dict((r.id, r) for r in results)
    out = []
    for left, right, tol, why in RELATIONS:
        a, b = by_id.get(left), by_id.get(right)
        if a is None or b is None or a.value is None or b.value is None:
            out.append({"pair": "%s vs %s" % (left, right), "verdict": NO_DATA,
                        "why": why})
            continue
        if isinstance(a.value, bool) or isinstance(b.value, bool):
            continue
        delta = abs(a.value - b.value)
        out.append({"pair": "%s vs %s" % (left, right), "delta": delta,
                    "tolerance": tol, "why": why,
                    "verdict": AS_REGISTERED if delta <= tol else DEPARTURE})
    return out


# ---------------------------------------------------------------------------
# Two-capture comparison ("--compare")
#
# WHY THIS EXISTS: a run captures the SAME transaction on TWO driver
# builds and the finding is the DELTA, not either report read alone. This
# section encodes a pre-registration, VERBATIM and written BEFORE any such run
# happened. It is layered ON TOP OF the
# 26-row PREREGISTRATION above, never folded into it: editing a registered
# PreReg entry after its data has been seen is the one thing the discipline
# exists to prevent, and this comparison's own expectations did not
# exist when the 26 single-capture rows were written.
# ---------------------------------------------------------------------------

# Header fields that make two captures THE SAME TRANSACTION on the wire. A
# mismatch on any of these means the delta between the two runs would be
# confounded by something other than the driver build under test, so the
# comparison is REFUSED outright rather than footnoted:
#   sysclk, hp, spihz -- change every sample-to-time conversion and every
#     phase-cell expectation; a delta measured at two different clock rates is
#     not a delta at all.
#   psn               -- a different physical card is different silicon with
#     different timing; this is the exact confound the run sheet names as
#     having already happened once ("one cross-check confounded by comparing
#     two captures that carried different fixtures").
#   sector            -- a different LBA can land on a different alignment.
#   arm               -- stands in for "transaction kind": PROBE_STAMPED
#     (read) and WRITE_CAPTURE (write) are different protocol shapes end to
#     end, not a parameter of one shape, so it belongs with the others.
REQUIRED_HEADER_FIELDS = ("sysclk", "hp", "spihz", "psn", "sector", "arm")

# Fields worth SURFACING when they differ -- they describe provenance and
# environment rather than the transaction on the wire -- but a mismatch here
# does not block the comparison. `host_tree` is listed first on purpose: of
# every field in the captures this tool has actually seen, it is the one that
# distinguishes a "clean vehicle" build from an "instrumented vehicle" build,
# which is exactly the axis this comparison exists to report on.
INFORMATIONAL_HEADER_FIELDS = ("host_tree", "host_tree_clean", "driver",
                               "gates", "fixture", "extracted_utc", "stage",
                               "guard", "capseq", "capver",
                               # The source-vs-mirror observer gate's own numbers
                               # (SD-CAP-FORMAT.md). Beside "gates" for the same reason: they
                               # describe the INSTRUMENT that took the capture, not the
                               # transaction being compared, so a difference is surfaced but
                               # never blocks.
                               "srcmir", "srcmirmodel")

# ⛔ Phase cells the run sheet pre-registers as IDENTICAL between the two
# builds: the diagnostic statements execute BEFORE the burst, and alignment is
# a WAITX measured from the SCK start, so the whole burst is predicted to
# shift together and RELATIVE phase should not move. A non-zero delta on any
# of these is the loudest line this report can print -- it puts the driver's
# shipped phase pad values in question.
PHASE_IDENTICAL_IDS = ("R2", "R3", "R10", "W3", "W6")

# R6 and R12: the statement-cost rows. Each entry states the predicted DROP
# (baseline minus comparison, i.e. samples removed by the clean build) as a
# band, and the threshold under which the drop is not a near-miss but the
# REFUTING outcome -- meaning the diagnostic statements are not what dominates
# that window and the 3x-over-band reading has a different cause entirely.
# ⛔ THE DROP BAND IS OPT-IN, AND THAT IS NOT TIMIDITY -- IT IS THE ONLY HONEST
# DEFAULT. This band is registered for ONE specific comparison: an instrumented
# baseline against a build with the thirteen diagnostic statements removed.
# Applied to any OTHER pair it manufactures a headline. Two same-build captures
# have a drop of ~0, which is under refute_below, so the tool would announce
# "the statements are NOT what dominates this window" -- a major finding -- from
# a comparison that cannot speak to it at all.
#
# Nothing in a .cap can auto-detect which comparison this is: the header records
# no compiled feature set (SD-CAP-FORMAT.md reserves that field and says why it
# is hard). So the CALLER must assert it, with --debug-removed. Without that
# flag R6 and R12 are compared as ordinary numeric rows and no verdict is drawn.
#
# This project has already shipped one instrument that fitted a shape to data
# that could not carry it and nominated a pad that had failed. Same class.
COMPARE_DROP_PREREG = {
    "R6": {"drop_lo": 200, "drop_hi": 600, "refute_below": 100,
           "why": "five diagnostic statements sit in R6's window "
                  "(readSector S3, micro_sd_fat32_fs.spin2:10070-10076)"},
    "R12": {"drop_lo": 320, "drop_hi": 960, "refute_below": 100,
            "why": "eight diagnostic statements sit in R12's window "
                   "(readSector S5, micro_sd_fat32_fs.spin2:10127-10136)"},
}

CMP_NOT_AVAILABLE = "not available -- missing or unmeasurable on one side"
CMP_NO_CHANGE = "no change"
CMP_CHANGED = "changed"
CMP_PHASE_IDENTICAL = "phase identical, as predicted"
CMP_PHASE_ALARM = "⛔ PHASE ALARM -- moved, was pre-registered IDENTICAL"
CMP_DROP_AS_PREDICTED = "drop as predicted"
CMP_DROP_REFUTING = "⛔⛔ REFUTING -- drop far smaller than predicted"
CMP_DROP_SMALL = "drop smaller than predicted band (not the refuting outcome)"
CMP_DROP_LARGE = "drop larger than predicted band"
CMP_DROP_GREW = "⛔⛔ REFUTING -- comparison GREW instead of dropping"


class CompareResult(object):
    """One row's comparison: both readings, the delta if one is meaningful,
    and the comparison verdict -- which is a DIFFERENT axis from either
    single-capture verdict (AS_REGISTERED/DEPARTURE/etc, held separately as
    verdict_a/verdict_b)."""

    def __init__(self, ident, units, value_a, value_b, verdict_a, verdict_b,
                 kind, available, delta=None, note="", alarm=False):
        self.id = ident
        self.units = units
        self.value_a = value_a
        self.value_b = value_b
        self.verdict_a = verdict_a
        self.verdict_b = verdict_b
        self.kind = kind
        self.available = available
        self.delta = delta
        self.note = note
        self.alarm = alarm
        self.verdict = CMP_NOT_AVAILABLE if not available else None

    def as_dict(self):
        return {"id": self.id, "units": self.units,
                "baseline_value": self.value_a,
                "comparison_value": self.value_b,
                "baseline_verdict": self.verdict_a,
                "comparison_verdict": self.verdict_b,
                "kind": self.kind, "available": self.available,
                "delta": self.delta, "note": self.note, "alarm": self.alarm,
                "verdict": self.verdict}


def _value_kind(value, units):
    """Classify a Result's value so the delta is honest rather than forced.

    bool first (bool IS an int in Python, and a subtraction of two booleans is
    nonsense, not a delta); rows whose units name a token are categorical even
    though the underlying value is an int (W9's 0x05/0x0B/0x0D is a code, not
    a magnitude); everything else numeric falls through to arithmetic.
    """
    if isinstance(value, bool):
        return "bool"
    if units and "token" in units.lower():
        return "categorical"
    if isinstance(value, (int, float)):
        return "numeric"
    return "categorical"


def compare_headers(cap_a, cap_b):
    """Required fields must match exactly or the comparison is refused.

    Returns (ok, mismatches, informational). `mismatches` covers
    REQUIRED_HEADER_FIELDS -- any entry means REFUSE. `informational` covers
    INFORMATIONAL_HEADER_FIELDS -- reported, never blocking.
    """
    mismatches = []
    for field in REQUIRED_HEADER_FIELDS:
        va, vb = cap_a.header.get(field), cap_b.header.get(field)
        if va != vb:
            mismatches.append("%s: baseline=%r comparison=%r" % (field, va, vb))
    informational = []
    for field in INFORMATIONAL_HEADER_FIELDS:
        va, vb = cap_a.header.get(field), cap_b.header.get(field)
        if va != vb:
            informational.append("%s: baseline=%r comparison=%r" % (field, va, vb))
    return (len(mismatches) == 0, mismatches, informational)


def compare_results(results_a, results_b, drop_band_applies=False):
    """Pair every measured row by id and classify baseline vs comparison.

    ⛔ A row that is NO_DATA / NOT_MEASURABLE / EXCLUDED (value is None) on
    EITHER side is reported as not available for comparison -- never as a
    zero delta and never by carrying the other side's number across.
    """
    by_a = dict((r.id, r) for r in results_a)
    by_b = dict((r.id, r) for r in results_b)
    out = []
    order = [row.id for row in PREREGISTRATION if not row.excluded]
    for ident in order:
        a, b = by_a.get(ident), by_b.get(ident)
        units = (a.units if a and a.units else None) \
            or (b.units if b and b.units else None) or PREREG_BY_ID[ident].units

        if a is None or b is None or a.value is None or b.value is None:
            out.append(CompareResult(
                ident, units, a.value if a else None, b.value if b else None,
                a.verdict if a else NO_DATA, b.verdict if b else NO_DATA,
                kind="n/a", available=False,
                note="one side has no measurable value for this row"))
            continue

        kind = _value_kind(a.value, units)
        if kind == "numeric":
            delta = b.value - a.value          # comparison - baseline
            verdict = CMP_NO_CHANGE if delta == 0 else CMP_CHANGED
        else:
            delta = None
            verdict = CMP_NO_CHANGE if a.value == b.value else CMP_CHANGED
        note = ""
        alarm = False

        if ident in PHASE_IDENTICAL_IDS:
            if kind != "numeric":
                verdict = INCONCLUSIVE
                note = ("phase cell is not numeric in this capture; identity "
                        "cannot be judged")
            elif delta == 0:
                verdict = CMP_PHASE_IDENTICAL
            else:
                verdict = CMP_PHASE_ALARM
                alarm = True
                note = ("pre-registered IDENTICAL (run sheet 2b) -- this "
                        "delta puts the shipped phase pad values in question")

        elif drop_band_applies and ident in COMPARE_DROP_PREREG and kind == "numeric":
            band = COMPARE_DROP_PREREG[ident]
            drop = a.value - b.value            # baseline - comparison
            if drop < 0:
                verdict = CMP_DROP_GREW
                alarm = True
                note = ("comparison grew by %s samples instead of dropping "
                        "-- %s is NOT what dominates this window"
                        % (-drop, band["why"]))
            elif drop < band["refute_below"]:
                verdict = CMP_DROP_REFUTING
                alarm = True
                note = ("drop of %s samples is under the %s-sample refute "
                        "threshold (run sheet 2a) -- %s is NOT what dominates "
                        "this window" % (drop, band["refute_below"], band["why"]))
            elif drop < band["drop_lo"]:
                verdict = CMP_DROP_SMALL
                note = ("drop of %s is under the predicted band %s-%s"
                        % (drop, band["drop_lo"], band["drop_hi"]))
            elif drop <= band["drop_hi"]:
                verdict = CMP_DROP_AS_PREDICTED
            else:
                verdict = CMP_DROP_LARGE
                note = ("drop of %s exceeds the predicted band %s-%s"
                        % (drop, band["drop_lo"], band["drop_hi"]))

        result = CompareResult(ident, units, a.value, b.value, a.verdict,
                               b.verdict, kind, True, delta, note, alarm)
        result.verdict = verdict
        out.append(result)
    return out


def report_compare(cap_a, cap_b, header_ok, mismatches, informational, rows,
                   stream=None):
    stream = stream or sys.stdout
    print("comparison -- baseline vs comparison", file=stream)
    print("  baseline:   %s" % cap_a.path, file=stream)
    print("  comparison: %s" % cap_b.path, file=stream)
    print("", file=stream)

    if not header_ok:
        print("  ⛔ REFUSED -- these captures are not comparable:", file=stream)
        for m in mismatches:
            print("      %s" % m, file=stream)
        print("", file=stream)
        return

    print("  required header fields match: %s" % ", ".join(REQUIRED_HEADER_FIELDS),
          file=stream)
    if informational:
        print("  other header differences (informational, not blocking):",
              file=stream)
        for m in informational:
            print("      %s" % m, file=stream)
    else:
        print("  no other header differences noted", file=stream)
    print("", file=stream)
    print("  delta = comparison - baseline, numeric rows only", file=stream)
    print("", file=stream)

    alarms = [r for r in rows if r.alarm]
    if alarms:
        print("  " + "⛔" * 3 + " %d row(s) departed from the comparison "
              "pre-registration " % len(alarms) + "⛔" * 3, file=stream)
        for r in alarms:
            print("    %-4s  %s" % (r.id, r.verdict), file=stream)
            if r.note:
                print("          %s" % r.note, file=stream)
        print("", file=stream)

    for r in rows:
        va = "--" if r.value_a is None else r.value_a
        vb = "--" if r.value_b is None else r.value_b
        delta = "--" if r.delta is None else r.delta
        print("  %-4s baseline=%-14s comparison=%-14s delta=%-10s %s"
              % (r.id, va, vb, delta, r.verdict), file=stream)
        if r.note and r not in alarms:
            print("       %s" % r.note, file=stream)
        print("", file=stream)

    tally = {}
    for r in rows:
        tally[r.verdict] = tally.get(r.verdict, 0) + 1
    print("  " + ", ".join("%d %s" % (n, v) for v, n in sorted(tally.items())),
          file=stream)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def print_preregistration(stream=None):
    stream = stream or sys.stdout
    print("THE PRE-REGISTRATION -- stated before any capture is opened\n",
          file=stream)
    for row in PREREGISTRATION:
        mark = "  EXCLUDED  " if row.excluded else "  "
        print("%s%-4s %-8s %s" % (mark, row.id, row.inventory, row.title),
              file=stream)
        print("        measures: %s" % row.measures, file=stream)
        print("        expect:   %s   [%s]" % (row.expect, row.units), file=stream)
        if row.sanity is not None:
            print("        sanity:   %s" % row.sanity, file=stream)
        print("        source:   %s" % row.source, file=stream)
        print("        departure: %s" % row.departure, file=stream)
        print("", file=stream)
    print("REGISTERED RELATIONS", file=stream)
    for left, right, tol, why in RELATIONS:
        print("  %s = %s  (+/- %s)  -- %s" % (left, right, tol, why), file=stream)


def capture_inventory(ctx):
    """*** A CAPTURE THAT ANCHORS NOTHING MUST SAY SO ONCE, NOT 'no data' TWENTY-SIX TIMES. ***

    Every row in this inventory anchors on a FRAMED read or write transaction. A capture
    holding neither returns NO_DATA on all twenty-six, which is correct behaviour and
    reads exactly like a broken tool.

    It can be taken for a broken tool: cap_measure saying "no data" on all 26 rows "while
    cap_decode reads the file fine" -- and both statements are true. cap_decode's job is
    to frame what is there; this tool's job is to measure a read or a write, and a capture
    armed at busy release (so it opens inside a transaction) contains one unframeable
    fragment and one CMD13. There is nothing to measure. The silence, not the
    measurement layer, would be the defect.
    """
    lines = []
    transactions = ctx.decode.transactions
    kinds = {}
    for item in transactions:
        kinds[item.kind] = kinds.get(item.kind, 0) + 1
    partial = sum(1 for item in transactions if not item.envelope.complete)
    lines.append("  capture holds %d CS envelope(s): %s%s"
                 % (len(transactions),
                    ", ".join("%d %s" % (count, kind)
                              for kind, count in sorted(kinds.items())) or "none",
                    "" if not partial else "; %d opened before sample 0" % partial))
    if ctx.read is None and ctx.write is None:
        lines.append("  NO READ AND NO WRITE TRANSACTION IN THIS CAPTURE -- every row "
                     "below is 'no data in this capture' BY CONSTRUCTION, not by tool "
                     "failure. Every measurement anchors on a framed read or write.")
        if "ARM_AT_BUSY_RELEASE" in (ctx.arm or ""):
            lines.append("  THE ARM EXPLAINS IT: ARM_AT_BUSY_RELEASE opens the window "
                         "INSIDE a transaction, so the opening envelope is a fragment by "
                         "construction and carries no command frame to be framed from.")
    elif ctx.read is None:
        lines.append("  no READ transaction -- the fifteen R rows are 'no data' by "
                     "construction")
    elif ctx.write is None:
        lines.append("  no WRITE transaction -- the eleven W rows are 'no data' by "
                     "construction")
    return lines


def report(results, ctx, relations, stream=None, verbose=False):
    stream = stream or sys.stdout
    cap = ctx.capture
    print("measurements over %s" % cap.path, file=stream)
    print("  sysclk %s, hp %s, arm %s" % (cap.sysclk or "?", cap.hp or "?",
                                          ctx.arm or "(none stated)"), file=stream)
    for line in capture_inventory(ctx):
        print(line, file=stream)
    if ctx.reference is None:
        print("  NO REFERENCE BLOCK SUPPLIED -- the payload limb of R9 and W5 "
              "is UNKNOWN, not zero", file=stream)
    print("", file=stream)
    tally = {}
    for result in results:
        row = PREREG_BY_ID[result.id]
        tally[result.verdict] = tally.get(result.verdict, 0) + 1
        value = "--" if result.value is None else result.value
        if isinstance(value, float):
            value = "%.3f" % value
        print("  %-4s %-14s %-22s %s" % (result.id, str(value), result.units,
                                         result.verdict), file=stream)
        print("       registered: %s" % row.expect, file=stream)
        if result.note:
            print("       note:       %s" % result.note, file=stream)
        if verbose and result.detail:
            for key in sorted(result.detail):
                print("       %-24s %s" % (key, result.detail[key]), file=stream)
        if result.verdict == DEPARTURE:
            print("       DEPARTURE MEANS: %s" % row.departure, file=stream)
        print("", file=stream)

    print("  relations", file=stream)
    for item in relations:
        print("    %-14s %s%s" % (item["pair"], item["verdict"],
                                  "" if "delta" not in item
                                  else "  (delta %s, tolerance %s)"
                                  % (item["delta"], item["tolerance"])),
              file=stream)
    print("", file=stream)
    print("  " + ", ".join("%d %s" % (count, verdict)
                           for verdict, count in sorted(tally.items())),
          file=stream)


# ---------------------------------------------------------------------------
# The eye over a block whose bytes are known, and the reply-path setup figure
#
# Neither belongs to the 26-row pre-registration above and neither is judged
# against an expectation: they are first readings, printed only when asked for
# (--eye, --reply-setup), so every existing invocation prints what it always did.
#
# WHAT IS ASSUMED, AND CANNOT BE CONFIRMED FROM THE CODE OR THE CAPTURE
#   1. A host sample "d sysclks after the SCK edge" reads samples[rise + d] of the
#      capture, where `rise` is the capture's first SCK-high sample. That holds only
#      if the capture's own input path delays SCK and MISO equally. Any common
#      delay between the two cancels; a difference between them does not.
#   2. d is in CAPTURE sysclks after the captured SCK rise. Its relation to the
#      driver's streamer delay (hp + offset, a WAITX before XINIT) is not built
#      in: the driver's delay is counted from the SCK start inside the cog, and the
#      pad round trip between that instant and the captured edge is a constant this
#      tool cannot derive. Calibrate it by running a capture taken at a known driver
#      delay: the driver delay minus a d inside the passing band is that constant.
#   3. A sample is correct when the captured level at that sample equals the expected
#      bit. The real flop's setup and hold are not modelled; a margin of 0 means the
#      sample sits in the boundary slot beside a transition, not that it is safe.
# ---------------------------------------------------------------------------
MASK32 = 0xFFFFFFFF
LATE_EARLY_FRACTION = 0.98        # the TX sweep's 500-of-510 bytes, as a fraction


def isp_pattern_sector(lba, salt):
    """The 512 bytes isp_sector_pattern.fill() writes for `lba` under `salt`.

    A port, line for line: seed ((lba * $9E3779B1) ^ salt) | 1; each of the 128 longs is
    one step of a 32-bit xorshift (<<13, >>17 logical, <<5); the longs are stored
    little-endian; then long 0 is overwritten with the LBA and long 1 with its bitwise
    complement.
    """
    lba &= MASK32
    state = (((lba * 0x9E3779B1) & MASK32) ^ (salt & MASK32)) | 1
    longs = []
    for _ in range(SECTOR_SIZE // 4):
        state ^= (state << 13) & MASK32
        state ^= state >> 17
        state ^= (state << 5) & MASK32
        longs.append(state)
    longs[0] = lba
    longs[1] = (~lba) & MASK32
    return b"".join(value.to_bytes(4, "little") for value in longs)


def _int_arg(text):
    text = text.strip()
    if text.startswith("$"):
        return int(text[1:].replace("_", ""), 16)
    return int(text.replace("_", ""), 0)


def expected_block(spec):
    """The 512 expected bytes named by --expect: isp:LBA:SALT, ispc:LBA:SALT, aa55, or seq.

    ispc is the isp pattern with every bit inverted, as isp_sector_pattern.fillComplement()
    makes it: fill(), then each of the 128 longs replaced by its bitwise NOT. Inverting every
    byte is the same thing, since the NOT is per bit and the long's byte order is irrelevant to it.

    The salt is REQUIRED for isp and ispc. The program draws it per run, so a default here
    would be a value built in without any capture or code saying so.
    """
    if spec == "aa55":
        return bytes(0xAA if i % 2 == 0 else 0x55 for i in range(SECTOR_SIZE))
    if spec == "seq":
        return bytes(i & 0xFF for i in range(SECTOR_SIZE))
    if spec.startswith("isp:"):
        parts = spec.split(":")
        if len(parts) != 3:
            raise ValueError("--expect isp needs both an LBA and a salt: isp:LBA:SALT")
        return isp_pattern_sector(_int_arg(parts[1]), _int_arg(parts[2]))
    if spec.startswith("ispc:"):
        parts = spec.split(":")
        if len(parts) != 3:
            raise ValueError("--expect ispc needs both an LBA and a salt: ispc:LBA:SALT")
        return bytes(b ^ 0xFF for b in isp_pattern_sector(_int_arg(parts[1]), _int_arg(parts[2])))
    raise ValueError("--expect %r is not one of isp:LBA:SALT, ispc:LBA:SALT, aa55, seq" % spec)


def _bits_msb_first(data):
    return [(byte >> shift) & 1 for byte in data for shift in range(7, -1, -1)]


def _miso_transition_index(ctx):
    """Every MISO transition in the capture, as the index of the first sample at the new level."""
    rises, falls = cap_decode.signal_edges(ctx.samples, ctx.chan.miso)
    return sorted(rises + falls)


def _classify_shift(sampled, expected):
    """CORRECT / SHIFTED-LATE / SHIFTED-EARLY / OTHER, the TX sweep's four verdicts, per bit.

    LATE: the bit read at position i is the expected bit i-1 (the block arrives a bit late
    relative to where the host samples), exactly the sense of SD_tx_phase_shmoo's classifier.
    A pattern with a two-bit period reads the same shifted either way, and is named as such.
    """
    n = len(expected)
    if sampled == expected:
        return "CORRECT"
    inner = n - 2
    late = sum(1 for i in range(1, n - 1) if sampled[i] == expected[i - 1])
    early = sum(1 for i in range(1, n - 1) if sampled[i] == expected[i + 1])
    is_late = late >= LATE_EARLY_FRACTION * inner
    is_early = early >= LATE_EARLY_FRACTION * inner
    if is_late and is_early:
        return "SHIFTED (late or early: the pattern repeats every two bits)"
    if is_late:
        return "SHIFTED-LATE"
    if is_early:
        return "SHIFTED-EARLY"
    return "OTHER"


def eye_analysis(ctx, expected, d_lo=None, d_hi=None, bits=False):
    """Would each of the block's bits sample correctly at each candidate delay?

    For a delay d, bit i is sampled at samples[rise_i + d], rise_i being the SCK rise of the
    block's bit i. The sample is correct when that level equals the expected bit.

    For a passing d every bit also has a margin, in the sense of the characterization's
    section 8: how many one-sysclk moves of d toward the nearer transition still read the
    right level. With t_prev the last MISO transition at or before the sample and t_next the
    first one after it (each the index of the first sample at the new level):
        to_prev = s - t_prev          (0: the sample is the first slot of this level)
        to_next = t_next - s          (1: the sample is the last slot of this level)
        margin  = min(to_prev, to_next - 1)
    The worst-bit margin at d is the minimum of that over all 4096 bits.

    With bits=True the result also holds "bits", one entry per data bit at the best d (empty
    when no delay passes): its index, expected value, to_prev and to_next as defined above
    (None when no transition lies on that side) and its own margin.

    Returns a dict, or {"error": reason}.
    """
    txn = ctx.read
    if txn is None or txn.phase("payload") is None:
        return {"error": "no read transaction with a framed 512-byte payload in this capture"}
    payload = txn.phase("payload")
    items = txn.bytes[payload.first:payload.last + 1]
    rises = [r for item in items for r in item.rises]
    if len(rises) != SECTOR_SIZE * 8 or len(expected) != SECTOR_SIZE:
        return {"error": "the payload has %d clocks and the expected block %d bytes; the eye "
                         "needs 4096 clocks and 512 bytes" % (len(rises), len(expected))}
    exp_bits = _bits_msb_first(expected)
    samples = ctx.samples
    miso = ctx.chan.miso
    hp = ctx.hp
    trans = _miso_transition_index(ctx)

    support_lo = -min(rises)
    support_hi = len(samples) - 1 - max(rises)
    if d_lo is None:
        d_lo = -hp
    if d_hi is None:
        d_hi = 3 * hp - 1
    d_lo, d_hi = max(d_lo, support_lo), min(d_hi, support_hi)
    if d_lo > d_hi:
        return {"error": "the requested delay range lies outside what the capture supports "
                         "(%d..%d)" % (support_lo, support_hi)}

    rows = []
    for d in range(d_lo, d_hi + 1):
        sampled = [(samples[r + d] >> miso) & 1 for r in rises]
        bad = sum(1 for a, b in zip(sampled, exp_bits) if a != b)
        row = {"d": d, "ok": bad == 0, "bad_bits": bad}
        if bad == 0:
            min_prev = min_next = None
            margin = None
            for r in rises:
                s = r + d
                pos = bisect.bisect_right(trans, s)
                if pos > 0:
                    to_prev = s - trans[pos - 1]
                    min_prev = to_prev if min_prev is None else min(min_prev, to_prev)
                    margin = to_prev if margin is None else min(margin, to_prev)
                if pos < len(trans):
                    to_next = trans[pos] - s
                    min_next = to_next if min_next is None else min(min_next, to_next)
                    margin = to_next - 1 if margin is None else min(margin, to_next - 1)
            row.update({"min_to_prev": min_prev, "min_to_next": min_next, "margin": margin})
        else:
            row["verdict"] = _classify_shift(sampled, exp_bits)
        rows.append(row)

    bands = []
    for row in rows:
        if row["ok"]:
            if bands and bands[-1][1] == row["d"] - 1:
                bands[-1][1] = row["d"]
            else:
                bands.append([row["d"], row["d"]])
    result = {"error": None, "d_lo": d_lo, "d_hi": d_hi, "support": [support_lo, support_hi],
              "rows": rows, "bands": bands,
              "payload_matches_expected": txn.payload == expected, "spread": None}
    if bits:
        result["bits"] = []
    passing = [row for row in rows if row["ok"]]
    if not passing:
        return result
    # The lowest d on the plateau of the largest worst-bit margin.
    best_margin = max((row["margin"] for row in passing if row["margin"] is not None),
                      default=None)
    best = next(row for row in passing if row["margin"] == best_margin)
    result["best"] = best

    # The bit-to-bit spread of the transitions that carry the data. Which transition belongs
    # to which bit is decided at the best d: with every bit sampling right there, exactly one
    # transition must lie between the sample of bit i-1 and the sample of bit i wherever the
    # expected bits differ, and none where they agree. Intervals that break that (a glitch,
    # or a missing edge) are counted, not folded in.
    d = best["d"]
    if bits:
        for i, r in enumerate(rises):
            s = r + d
            pos = bisect.bisect_right(trans, s)
            to_prev = s - trans[pos - 1] if pos > 0 else None
            to_next = trans[pos] - s if pos < len(trans) else None
            parts = ([to_prev] if to_prev is not None else []) + \
                    ([to_next - 1] if to_next is not None else [])
            result["bits"].append({"bit": i, "expected": exp_bits[i], "d": d,
                                   "to_prev": to_prev, "to_next": to_next,
                                   "margin": min(parts) if parts else None})
    taus, odd = [], 0
    for i in range(1, len(rises)):
        if exp_bits[i] == exp_bits[i - 1]:
            continue
        lo = bisect.bisect_right(trans, rises[i - 1] + d)
        hi = bisect.bisect_right(trans, rises[i] + d)
        if hi - lo == 1:
            taus.append(trans[lo] - rises[i])
        else:
            odd += 1
    stats = Stats(taus)
    result["spread"] = {"attributed_at_d": d, "transitions": stats.n,
                        "unattributable": odd, "stats": stats.as_dict()}
    return result


def report_eye(result, ctx, expected_label, stream=None):
    stream = stream or sys.stdout
    cap = ctx.capture
    print("eye over %s" % cap.path, file=stream)
    print("  sysclk %s, hp %s, arm %s" % (cap.sysclk or "?", cap.hp or "?",
                                          ctx.arm or "(none stated)"), file=stream)
    print("  expected bytes: %s" % expected_label, file=stream)
    if result.get("error"):
        print("  REFUSED: %s" % result["error"], file=stream)
        return
    ns1 = cap.ns(1)
    print("  sample for bit i at delay d = samples[SCK rise of bit i + d]; d in capture sysclks "
          "after the captured rise%s" % ("" if ns1 is None else " (1 sysclk = %.3f ns)" % ns1),
          file=stream)
    print("  scan d = %d..%d (the capture supports %d..%d); 4096 bits per d"
          % (result["d_lo"], result["d_hi"], result["support"][0], result["support"][1]),
          file=stream)
    print("  the block as the decoder read it matches the expected bytes: %s"
          % ("yes" if result["payload_matches_expected"] else "NO"), file=stream)
    print("", file=stream)
    print("  %4s  %-6s %-13s %-13s %-13s %s" % ("d", "result", "worst margin",
                                                 "min to prev", "min to next", "failing bits"),
          file=stream)
    for row in result["rows"]:
        if row["ok"]:
            print("  %4d  %-6s %-13s %-13s %-13s" % (
                row["d"], "PASS", row["margin"], row["min_to_prev"], row["min_to_next"]),
                file=stream)
        else:
            print("  %4d  %-6s %-13s %-13s %-13s %d  %s" % (
                row["d"], "fail", "--", "--", "--", row["bad_bits"], row["verdict"]),
                file=stream)
    print("", file=stream)
    if not result["bands"]:
        print("  NO PASSING DELAY in d = %d..%d" % (result["d_lo"], result["d_hi"]), file=stream)
        return
    for lo, hi in result["bands"]:
        width = hi - lo + 1
        clip = []
        if lo == result["d_lo"]:
            clip.append("low edge clipped by the scan range")
        if hi == result["d_hi"]:
            clip.append("high edge clipped by the scan range")
        ns = cap.ns(width)
        print("  passing band: d = %d..%d, %d sysclks wide%s%s" % (
            lo, hi, width, "" if ns is None else " (%.2f ns)" % ns,
            "" if not clip else "  [" + "; ".join(clip) + "]"), file=stream)
    best = result["best"]
    print("  best d = %d, worst-bit margin there = %s sysclk(s)%s" % (
        best["d"], best["margin"],
        "" if ns1 is None or best["margin"] is None
        else " (%.3f ns)" % cap.ns(best["margin"])), file=stream)
    spread = result["spread"]
    stats = spread["stats"]
    print("  transition times, bit to bit (transition minus the SCK rise of the bit it "
          "carries, attributed at d = %d):" % spread["attributed_at_d"], file=stream)
    if not stats["n"]:
        print("    no data-carrying transition could be attributed", file=stream)
    else:
        ns_note = lambda v: "" if ns1 is None else " (%.3f ns)" % cap.ns(v)
        print("    over %d transitions: min %d, max %d, spread %d sysclk(s)%s"
              % (stats["n"], stats["min"], stats["max"], stats["spread"],
                 ns_note(stats["spread"])), file=stream)
        if spread["unattributable"]:
            print("    %d expected-change interval(s) did not hold exactly one transition "
                  "and are left out" % spread["unattributable"], file=stream)
    if "bits" in result:
        print("", file=stream)
        print("  per-bit figures at d = %d: bit, expected value, sysclks from the sample back to "
              "the previous MISO transition and forward to the next (-- when none)"
              % best["d"], file=stream)
        print("  %4s  %-8s %-8s %-8s %s" % ("bit", "expected", "to prev", "to next", "margin"),
              file=stream)
        for b in result["bits"]:
            print("  %4d  %-8d %-8s %-8s %s" % (
                b["bit"], b["expected"],
                "--" if b["to_prev"] is None else b["to_prev"],
                "--" if b["to_next"] is None else b["to_next"],
                "--" if b["margin"] is None else b["margin"]), file=stream)


def reply_setup(ctx, offset=0):
    """Setup time of every card-driven byte the smart-pin primitives read.

    Those bytes are sampled by a P_SYNC_RX smart pin whose B input is the SCK pin, not
    inverted, with X[5] = 1: src/micro_sd_fat32_fs.spin2:18814 (the mode word), :19146,
    :19286, :19404 and :19496 (the X value each primitive loads before every receive). SCK
    idles low, so the sampling edge is its RISING edge, and X[5] = 1 means "A sampled
    coincident with the B edge being registered". There is no delay knob.

    For each clock in such a byte whose sampled level differs from the previous clock's,
    setup = (rise + offset) - (the last MISO transition at or before it). `offset` stands
    for the unknown number of sysclks between the captured rise and the instant the smart
    pin registers it, and is 0 unless the caller says otherwise: the code does not fix it.
    The hold figure is the time from the sampling instant to the next MISO transition.

    Each row names its "driver", the decoder's direction for the phase: a write's data CRC is
    sent by the host, so it is not a card reply and the reports leave it out of every minimum.
    """
    out = []
    trans = _miso_transition_index(ctx)
    samples, miso = ctx.samples, ctx.chan.miso
    for kind, txn in (("read", ctx.read), ("write", ctx.write)):
        if txn is None:
            continue
        labels = {}
        drivers = {}
        command, response = txn.phase("command"), txn.phase("response")
        if command is not None and response is not None:
            for index in range(command.last + 1, response.first):
                labels[index] = "ncr-wait"
        for name in ("response", "token-poll", "data-token", "data-error-token", "misframed-token", "data-crc",
                     "data-response", "busy", "trailing"):
            phase = txn.phase(name)
            if phase is not None:
                for index in range(phase.first, phase.last + 1):
                    labels[index] = name
                    drivers[index] = phase.direction
        all_rises = sorted(r for item in txn.bytes for r in item.rises)
        for index in sorted(labels):
            item = txn.bytes[index]
            changing = []
            for k, rise in enumerate(item.rises):
                pos = bisect.bisect_left(all_rises, rise)
                if pos == 0:
                    continue
                s, prior = rise + offset, all_rises[pos - 1] + offset
                if not (0 <= prior and s < len(samples)):
                    continue
                if ((samples[s] >> miso) & 1) == ((samples[prior] >> miso) & 1):
                    continue
                at = bisect.bisect_right(trans, s)
                if at == 0:
                    continue
                hold = trans[at] - s if at < len(trans) else None
                changing.append({"bit": k, "setup": s - trans[at - 1], "hold": hold})
            out.append({"txn": kind, "byte": index, "phase": labels[index],
                        "driver": drivers.get(index, "card"),
                        "value": item.miso, "changing_bits": changing,
                        "min_setup": min((c["setup"] for c in changing), default=None)})
    return out


def report_reply_setup(rows, ctx, offset, stream=None):
    stream = stream or sys.stdout
    cap = ctx.capture
    ns1 = cap.ns(1)
    print("reply-path setup over %s" % cap.path, file=stream)
    print("  sampling point, from the code: a P_SYNC_RX smart pin, B input = the SCK pin, not "
          "inverted (micro_sd_fat32_fs.spin2:18814), X[5] = 1 loaded before every byte "
          "(:19146, :19286, :19404, :19496) -> sampled coincident with the RISING edge of SCK; "
          "no delay knob. transfer() at :24280 is the bit-bang fallback for other widths and is "
          "not on this path.", file=stream)
    print("  setup = (captured SCK rise %+d) - last MISO transition before it; the %+d is the "
          "assumed registration offset and is not fixed by the code" % (offset, offset),
          file=stream)
    print("", file=stream)
    print("  %-5s %4s  %-16s %-5s %-9s %s" % ("txn", "byte", "phase", "value", "min setup",
                                              "changing bits: bit=setup/hold"), file=stream)
    for row in rows:
        bits = " ".join("%d=%d/%s" % (c["bit"], c["setup"],
                                       "-" if c["hold"] is None else c["hold"])
                        for c in row["changing_bits"])
        print("  %-5s %4d  %-16s $%02X   %-9s %s" % (
            row["txn"], row["byte"],
            row["phase"] + (" (host)" if row["driver"] == "host" else ""), row["value"],
            "--" if row["min_setup"] is None else row["min_setup"],
            bits or "(no changing bit)"), file=stream)
    if any(row["driver"] == "host" for row in rows):
        print("  (host): the host drives these bytes; they are not card replies and are left out "
              "of every minimum below", file=stream)
    print("", file=stream)
    seen = [row for row in rows if row["min_setup"] is not None and row["driver"] != "host"]
    if not seen:
        print("  no card-driven byte in this capture carried a changing bit", file=stream)
        return
    by_phase = {}
    for row in seen:
        by_phase[row["phase"]] = min(by_phase.get(row["phase"], row["min_setup"]),
                                     row["min_setup"])
    for name in sorted(by_phase):
        print("  minimum setup, %-16s %d sysclk(s)" % (name, by_phase[name]), file=stream)
    low = min(seen, key=lambda row: row["min_setup"])
    ns = cap.ns(low["min_setup"])
    print("  MINIMUM SETUP overall: %d sysclk(s)%s, on byte %d (%s, $%02X)"
          % (low["min_setup"], "" if ns is None else " = %.3f ns" % ns, low["byte"],
             low["phase"], low["value"]), file=stream)


def _load_reference(name):
    """*** THE FIXTURE IS KNOWN BY CONSTRUCTION, SO NAMING IT BEATS SUPPLYING A FILE. ***

    W5's and R9's payload limb compares the wire against what the sector SHOULD hold.
    Supply the wrong vintage and the comparison manufactures a slip out of a fixture
    change -- which is exactly the mistake the shakeout's cross-check guards against,
    one tool over. A file argument invites it; a named stamp cannot be mistyped into a
    plausible-but-wrong 512 bytes.
    """
    if name in STAMPS:
        return STAMPS[name]
    with open(name, "rb") as handle:
        return handle.read()


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Take the twenty-six edge measurements over a .cap capture. "
                    "Every one carries its pre-registration.")
    parser.add_argument("capture", nargs="?", help="a verified .cap file")
    parser.add_argument("--debug-removed", action="store_true",
                        help="assert that BASELINE is an instrumented build and "
                             "COMPARISON has the thirteen diagnostic statements "
                             "removed. ONLY with this does the R6/R12 drop band "
                             "apply -- without it those rows are compared as "
                             "ordinary numbers and no verdict is drawn. Nothing "
                             "in a .cap identifies its build, so this cannot be "
                             "detected and must be asserted.")
    parser.add_argument("--compare", nargs=2, metavar=("BASELINE", "COMPARISON"),
                        help="run the 26 measurements over two captures and "
                             "report per-row baseline value, comparison "
                             "value, delta, and verdict")
    parser.add_argument("--reference", help="the 512-byte block the transfer "
                                            "should have carried, for the "
                                            "payload limb of R9 and W5")
    parser.add_argument("--expect", metavar="SPEC",
                        help="rebuild the expected 512 bytes instead of reading a file: "
                             "isp:LBA:SALT (isp_sector_pattern.fill, decimal, 0x.. or $..), "
                             "ispc:LBA:SALT (the same with every bit inverted, "
                             "isp_sector_pattern.fillComplement), "
                             "aa55 (even byte $AA), or seq (byte i = i & $FF). Used as the "
                             "reference; not with --reference")
    parser.add_argument("--eye", action="store_true",
                        help="print the offline eye of the CMD17 data block against the "
                             "expected bytes (--reference or --expect) INSTEAD of the 26 rows")
    parser.add_argument("--eye-range", nargs=2, type=int, metavar=("LO", "HI"),
                        help="scan delays LO..HI sysclks after the captured SCK rise "
                             "(default -hp .. 3*hp-1, clipped to what the capture supports)")
    parser.add_argument("--reply-setup", action="store_true",
                        help="print the setup time of the smart-pin-read reply bytes "
                             "(R1, tokens, data response, busy) INSTEAD of the 26 rows")
    parser.add_argument("--eye-bits", action="store_true",
                        help="with --eye: also print, at the best delay, one line per data bit "
                             "(index, expected value, sysclks to the previous and next MISO "
                             "transition); --json carries the same list as eye.bits")
    parser.add_argument("--reply-edge-offset", type=int, default=None, metavar="N",
                        help="with --reply-setup: sysclks from the captured SCK rise to the "
                             "instant the smart pin samples (default 0; the code does not fix it)")
    parser.add_argument("--preregistration", action="store_true",
                        help="print the pre-registration table and exit")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--verbose", action="store_true",
                        help="print every detail field")
    args = parser.parse_args(argv)

    # An option that does nothing in the mode asked for is an error, never silently dropped.
    if args.eye_range is not None and not args.eye:
        parser.error("--eye-range only applies to --eye")
    if args.eye_bits and not args.eye:
        parser.error("--eye-bits only applies to --eye")
    if args.reply_edge_offset is not None and not args.reply_setup:
        parser.error("--reply-edge-offset only applies to --reply-setup")
    if args.compare and (args.eye or args.reply_setup):
        parser.error("--compare runs the 26 rows over two captures; it does not combine with "
                     "--eye or --reply-setup")
    reply_offset = args.reply_edge_offset or 0

    if args.preregistration:
        print_preregistration()
        return 0

    if args.expect and args.reference:
        parser.error("--expect and --reference both name the expected block; give one")
    if args.expect:
        try:
            args.reference_bytes = expected_block(args.expect)
        except ValueError as exc:
            print("  REFUSED: %s" % exc, file=sys.stderr)
            return 2
    else:
        args.reference_bytes = None

    if args.compare:
        if args.capture:
            parser.error("--compare takes its own two captures; do not also "
                         "pass a positional capture")
        reference = args.reference_bytes
        if args.reference:
            reference = _load_reference(args.reference)
            if len(reference) != SECTOR_SIZE:
                print("  REFUSED: reference block is %d bytes, expected %d"
                      % (len(reference), SECTOR_SIZE), file=sys.stderr)
                return 2

        baseline_path, comparison_path = args.compare
        try:
            cap_a = cap_decode.decode_file(baseline_path)
            cap_b = cap_decode.decode_file(comparison_path)
        except cap_decode.DecodeError as exc:
            print("  REFUSED: %s" % exc, file=sys.stderr)
            return 2

        header_ok, mismatches, informational = compare_headers(
            cap_a.capture, cap_b.capture)
        rows = []
        if header_ok:
            results_a, _ = measure(cap_a, reference)
            results_b, _ = measure(cap_b, reference)
            rows = compare_results(results_a, results_b, args.debug_removed)

        if args.json:
            print(json.dumps({
                "baseline": baseline_path,
                "comparison": comparison_path,
                "header_ok": header_ok,
                "header_mismatches": mismatches,
                "header_informational": informational,
                "rows": [r.as_dict() for r in rows],
            }, indent=2, default=str))
        else:
            report_compare(cap_a.capture, cap_b.capture, header_ok, mismatches,
                           informational, rows)

        if not header_ok:
            # ⛔ Not comparable at all -- same REFUSED convention as a bad
            # reference or an undecodable capture, above.
            return 2
        return 1 if any(r.alarm for r in rows) else 0

    if not args.capture:
        parser.error("a capture is required unless --preregistration or "
                     "--compare is given")

    reference = args.reference_bytes
    if args.reference:
        reference = _load_reference(args.reference)
        if len(reference) != SECTOR_SIZE:
            print("  REFUSED: reference block is %d bytes, expected %d"
                  % (len(reference), SECTOR_SIZE), file=sys.stderr)
            return 2

    try:
        decoded = cap_decode.decode_file(args.capture)
    except cap_decode.DecodeError as exc:
        print("  REFUSED: %s" % exc, file=sys.stderr)
        return 2

    if args.eye or args.reply_setup:
        ctx = Context(decoded, reference)
        code = 0
        payload = {"capture": args.capture}
        if args.eye:
            if reference is None:
                print("  REFUSED: --eye needs the expected bytes: --reference or --expect",
                      file=sys.stderr)
                return 2
            lo, hi = args.eye_range if args.eye_range else (None, None)
            eye = eye_analysis(ctx, reference, lo, hi, bits=args.eye_bits)
            payload["eye"] = eye
            if not args.json:
                report_eye(eye, ctx, args.expect or args.reference)
            if eye.get("error"):
                code = 2
            elif not eye["bands"]:
                code = 1
        if args.reply_setup:
            rows = reply_setup(ctx, reply_offset)
            payload["reply_setup"] = rows
            if not args.json:
                if args.eye:
                    print("")
                report_reply_setup(rows, ctx, reply_offset)
        if args.json:
            print(json.dumps(payload, indent=2, default=str))
        return code

    results, ctx = measure(decoded, reference)
    relations = check_relations(results)

    if args.json:
        print(json.dumps({
            "capture": args.capture,
            "preregistration": [row.as_dict() for row in PREREGISTRATION],
            "results": [r.as_dict() for r in results],
            "relations": relations,
        }, indent=2, default=str))
    else:
        report(results, ctx, relations, verbose=args.verbose)

    departures = [r for r in results
                  if r.verdict in (DEPARTURE, SANITY_VIOLATION)]
    return 1 if departures else 0


if __name__ == "__main__":
    sys.exit(main())
