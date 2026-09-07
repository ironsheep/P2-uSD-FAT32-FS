#!/usr/bin/env python3
"""Tests for cap_attribute -- the entry/internal split, on facts known by construction."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cap_attribute  # noqa: E402
import cap_decode  # noqa: E402

PASS = FAIL = 0


def check(label, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("  PASS  %s" % label)
    else:
        FAIL += 1
        print("  FAIL  %s   %s" % (label, detail))


class FakeByte(object):
    def __init__(self, gap):
        self.gap_before = gap


class FakeTxn(object):
    def __init__(self, gaps, phases):
        self.bytes = [FakeByte(g) for g in gaps]
        self.phases = phases


def main():
    print("cap_attribute")

    # *** THE WHOLE POINT OF THE MODULE, ON NUMBERS CHOSEN SO THE ANSWER IS OBVIOUS. ***
    # A phase of four bytes: the gap ENTERING it is card latency, the three gaps
    # INSIDE it are driver loop cost. Mixing them up is the misattribution the task
    # warns "misdirects every optimisation that follows".
    phase = cap_decode.Phase("token-poll", "both", 1, 4)
    txn = FakeTxn([0, 900, 10, 20, 30], [phase])
    costs = cap_attribute.attribute(txn, hp=7)
    check("the gap entering a phase is attributed to the CARD",
          costs[0].entry_gap == 900, str(costs[0].as_dict()))
    check("gaps inside a phase are attributed to the DRIVER",
          costs[0].internal_gap == 60, str(costs[0].as_dict()))
    check("driver cost per byte divides by the GAPS, not the bytes",
          abs(costs[0].per_internal_byte - 20.0) < 1e-9,
          "%r for 60 over 3 gaps" % costs[0].per_internal_byte)

    # A phase starting at byte 0 has nothing before it, so it has no entry gap to
    # attribute -- and inventing one would put the capture's own opening idle time
    # on the card's account.
    txn0 = FakeTxn([700, 5], [cap_decode.Phase("command", "host", 0, 1)])
    c0 = cap_attribute.attribute(txn0, hp=7)
    check("a phase at byte 0 has NO entry gap to charge anyone",
          c0[0].entry_gap == 0 and c0[0].internal_gap == 5, str(c0[0].as_dict()))

    # A single-byte phase has no internal gaps at all; reporting a per-byte figure
    # for it would be a division by zero dressed as a measurement.
    one = FakeTxn([0, 400], [cap_decode.Phase("data-token", "card", 1, 1)])
    c1 = cap_attribute.attribute(one, hp=7)
    check("a single-byte phase reports 0 driver cost per byte, not a divide error",
          c1[0].per_internal_byte == 0.0 and c1[0].entry_gap == 400,
          str(c1[0].as_dict()))

    # dominant() must pick by DRIVER cost. A phase with a huge card entry gap and no
    # internal gaps is not something an optimisation can touch, and nominating it
    # would send the reader at the card instead of at the loop.
    big_card = cap_decode.Phase("busy-ish", "card", 1, 1)
    real_cost = cap_decode.Phase("poll", "both", 2, 4)
    txn2 = FakeTxn([0, 99999, 10, 50, 50], [big_card, real_cost])
    check("dominant() picks the biggest DRIVER cost, not the biggest gap",
          cap_attribute.dominant(cap_attribute.attribute(txn2, hp=7)).name == "poll")

    # --- against a real capture, because a fixture cannot show framing works ----
    # How many checks the real-capture limb contributes. Named so the summary can report
    # what was lost rather than just reporting a smaller number that still says "0 failed".
    REAL_CHECKS = 3
    real = "TEMP-NO-COMMIT/SD_bus_capture_260901-192245.0.cap"
    if os.path.exists(real):
        d = cap_decode.decode_file(real)
        txns = [t for t in d.transactions if t.kind == "read"]
        if txns:
            costs = cap_attribute.attribute(txns[0], d.capture.hp)
            names = [c.name for c in costs]
            check("a real read frames into the phases the attribution needs",
                  "token-poll" in names and "payload" in names, str(names))
            payload = [c for c in costs if c.name == "payload"][0]
            # The streamer burst is one hardware transfer. If it showed internal gaps
            # the burst would not be a burst, and the 5.5 % headline would have a
            # completely different cause.
            check("the streamer payload burst carries ZERO driver cost",
                  payload.internal_gap == 0, "%d samples" % payload.internal_gap)
            check("the dominant driver cost on a read is the token poll",
                  cap_attribute.dominant(costs).name == "token-poll")
            skipped = 0
        else:
            skipped = REAL_CHECKS
            print("  NOT EXERCISED  real capture decoded but framed no read transaction")
    else:
        skipped = REAL_CHECKS
        print("  NOT EXERCISED  real-capture checks -- %s is not present" % real)

    # *** THE SUMMARY MUST STATE THE SCOPE IT ACTUALLY COVERED. ***
    # This block used to print "N passed, 0 failed" and exit 0 whether or not the real
    # capture was there, and the only difference was a SKIP line further up that a reader
    # scanning the last line never sees. Measured 2026-09-07: 9 passed with the archive, 6
    # passed without it, "0 failed" and rc=0 both times -- three checks disappeared and the
    # verdict did not change. That is the defect this project keeps finding: a gate whose
    # exit code means less than its name promises.
    #
    # The archive is untracked on purpose (see the .cap retention ruling), so a fresh clone
    # legitimately has none and MISSING IS NOT A FAILURE -- rc stays 0. What changes is that
    # the verdict now says which claim it is entitled to make, so nobody reads a
    # fixture-only run as proof that real framing works.
    if skipped:
        print("\n%d passed, %d failed, %d NOT EXERCISED"
              % (PASS, FAIL, skipped))
        print("  ^ fixtures only. Real-capture framing is UNPROVEN by this run.")
    else:
        print("\n%d passed, %d failed  (real capture included)" % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
