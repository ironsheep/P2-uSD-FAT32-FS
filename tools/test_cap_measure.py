#!/usr/bin/env python3
"""Tests for cap_measure.py -- against captures whose answers were computed first.

⛔ THIS IS THE FILE THAT SEPARATES MEASURING FROM FITTING.

Every interval here is checked against a number the SYNTHESIZER computed before
the measurement code ever saw a sample. That is the only way a measurement can
be shown correct rather than merely self-consistent: a value that agrees with a
capture it was written against agrees with nothing.

Three things are tested, in this order of importance:

1. The pre-registration exists, is complete, and every UNKNOWN carries a reason.
   A blank expectation reads as an oversight; an UNKNOWN reads as a first
   reading, which is what it is.
2. Each measurement reproduces the fixture's own arithmetic, exactly.
3. Each deliberate fault the fixture can carry is DETECTED -- the negative limb.
   A measurement shown only healthy input has not been verified, and an inverted
   test passes every positive limb there is.

Run:  python3 tools/test_cap_measure.py
"""

import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cap_decode as decode  # noqa: E402
import cap_measure as measure  # noqa: E402
import cap_synth as synth  # noqa: E402

PASSED = []
FAILED = []
TMP = None


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
    else:
        FAILED.append((name, detail))


def take(name, cfg, kind="read"):
    """Synthesize, write, decode and measure. Returns (results-by-id, capture)."""
    cap = (synth.synth_read if kind == "read" else synth.synth_write)(cfg)
    path = os.path.join(TMP, name + ".cap")
    synth.write_cap(path, cap)
    results, _ = measure.measure(decode.decode_file(path), cap.reference)
    return dict((r.id, r) for r in results), cap


def main():
    global TMP
    TMP = tempfile.mkdtemp(prefix="capmeas-")
    try:
        _run()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)

    for name in PASSED:
        print("  PASS  %s" % name)
    for name, why in FAILED:
        print("  FAIL  %s -- %s" % (name, why))
    print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
    return 1 if FAILED else 0


def _run():
    # =====================================================================
    # 1. THE PRE-REGISTRATION ITSELF
    # =====================================================================
    rows = measure.PREREGISTRATION
    active = [r for r in rows if not r.excluded]
    excluded = [r for r in rows if r.excluded]
    check("the inventory is complete: 26 measured rows",
          len(active) == 26, "found %d" % len(active))
    check("the two rows moved to a driver-side counter are present and marked "
          "EXCLUDED, not silently dropped",
          [r.id for r in excluded] == ["W10", "W11"],
          str([r.id for r in excluded]))
    check("there is one measurement function per active row",
          len(measure.MEASUREMENTS) == 26)
    ids = set(r.id for r in active)
    fn_ids = set(fn.__name__[2:] for fn in measure.MEASUREMENTS)
    check("every measurement function names a registered row",
          fn_ids == ids, str(fn_ids ^ ids))
    check("the READ inventory is R1 through R15",
          [r.id for r in active if r.inventory == "READ"]
          == ["R%d" % n for n in range(1, 16)])
    check("the WRITE inventory is W1-W9 plus W12 and W13",
          [r.id for r in active if r.inventory == "WRITE"]
          == ["W%d" % n for n in [1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 13]])

    blank = [r.id for r in rows
             if not r.measures.strip() or not r.source.strip()
             or not r.departure.strip()]
    check("no row is missing what it measures, its source, or what a departure "
          "would mean", not blank, "blank on %s" % blank)
    reasonless = [r.id for r in rows
                  if isinstance(r.expect, measure.Unknown)
                  and len(r.expect.reason.strip()) < 10]
    check("every UNKNOWN carries a reason rather than a blank",
          not reasonless, "reasonless on %s" % reasonless)
    unknowns = [r.id for r in active if isinstance(r.expect, measure.Unknown)]
    check("the table admits how much is genuinely unknown",
          len(unknowns) >= 10, "only %d UNKNOWN rows" % len(unknowns))

    # The verdict machinery, exercised directly. A row whose expectation is a
    # spec floor must fail below it; one that is UNKNOWN must never fail.
    check("a value below a registered floor is a DEPARTURE",
          measure._judge("R14", 4).verdict == measure.DEPARTURE)
    check("a value at a registered floor is as registered",
          measure._judge("R14", 8).verdict == measure.AS_REGISTERED)
    check("a value against an UNKNOWN is a first reading, never a failure",
          measure._judge("R15", 12345).verdict == measure.FIRST_READING)
    check("a value outside a hard sanity constraint is called out separately",
          measure._judge("R15", 0).verdict == measure.SANITY_VIOLATION)
    check("a value outside a registered band is a DEPARTURE",
          measure._judge("R6", 5).verdict == measure.DEPARTURE)

    # =====================================================================
    # 2. THE HEALTHY READ -- every interval against the fixture's arithmetic
    # =====================================================================
    cfg = synth.Config()
    got, cap = take("read", cfg)
    expect = cap.expect
    for ident, key in (("R1", "R1"), ("R2", "R2"), ("R3", "R3"), ("R5", "R5"),
                       ("R6", "R6"), ("R10", "R10"), ("R11", "R11"),
                       ("R12", "R12"), ("R13", "R13"), ("R15", "R15")):
        check("read %s reproduces the fixture's own arithmetic" % ident,
              got[ident].value == expect[key],
              "measured %r, fixture computed %r"
              % (got[ident].value, expect[key]))
    check("read R4 reports the idle gap the fixture placed",
          got["R4"].detail["median_idle_samples"] == expect["R4"],
          str(got["R4"].detail))
    check("read R9 finds no index error on a healthy capture",
          got["R9"].value == 0 and got["R9"].detail["payload_bit_slip"] == 0)
    check("read R14 counts the sixteen CRC clocks after the block",
          got["R14"].value == expect["R14_clocks"], str(got["R14"].value))

    departures = [r for r in got.values()
                  if r.verdict in (measure.DEPARTURE, measure.SANITY_VIOLATION)]
    check("a healthy read produces no departure and no sanity violation",
          not departures, str([(r.id, r.value) for r in departures]))

    # The two rows that cannot be measured must say so, and must not produce a
    # number that would be read as one.
    check("R7 reports NOT MEASURABLE -- a digital capture has no amplitude axis",
          got["R7"].verdict == measure.NOT_MEASURABLE and got["R7"].value is None)
    check("R8 reports NOT MEASURABLE -- the enable leaves no wire signature",
          got["R8"].verdict == measure.NOT_MEASURABLE and got["R8"].value is None)
    check("R7 still reports the wire-visible bound it CAN see",
          got["R7"].detail.get("static_window_upper_bound_samples") is not None)

    # =====================================================================
    # 3. THE HEALTHY WRITE
    # =====================================================================
    wcfg = synth.Config(command=synth.CMD24_WRITE_SINGLE)
    got, cap = take("write", wcfg, "write")
    expect = cap.expect
    for ident in ("W1", "W2", "W3", "W5", "W6", "W8"):
        check("write %s reproduces the fixture's own arithmetic" % ident,
              got[ident].value == expect[ident],
              "measured %r, fixture computed %r" % (got[ident].value,
                                                    expect[ident]))
    check("write W4 finds MOSI held low across the whole pre-burst window",
          got["W4"].value is True, str(got["W4"].detail))
    check("write W9 reads the accepted data-response token",
          got["W9"].value == expect["W9_token"])
    check("write W12 counts every clock after the status token",
          got["W12"].value == expect["W12_clocks_after_response"],
          str(got["W12"].detail))
    check("write W13 reports the reselect interval alongside the CS hold",
          got["W13"].detail["cs_rise_to_next_cs_fall"] == expect["W13"],
          str(got["W13"].detail))
    check("write W5 belongs to bit 0 on a healthy capture",
          got["W5"].detail["bit_index"] == 0, str(got["W5"].detail))
    check("write W5's payload limb confirms the block arrived whole",
          got["W5"].detail["payload_bit_slip"] == 0)

    departures = [r for r in got.values()
                  if r.verdict in (measure.DEPARTURE, measure.SANITY_VIOLATION)]
    check("a healthy write produces no departure and no sanity violation",
          not departures, str([(r.id, r.value) for r in departures]))

    # W1 is REPORTED UNDER ITS OWN NAME. An earlier analysis computed this
    # interval with direction-generic code and printed it under the label R1, so
    # a write transcript read as a read one. The row must exist and be a W row.
    check("W1 is a WRITE row and is not reported as R1",
          measure.PREREG_BY_ID["W1"].inventory == "WRITE"
          and got["W1"].id == "W1")
    check("no read-only row reports a value from a write capture",
          all(got[r].verdict == measure.NO_DATA
              for r in ("R9", "R10", "R11", "R14")),
          str([(r, got[r].verdict) for r in ("R9", "R10", "R11", "R14")]))

    # =====================================================================
    # 4. THE MEASUREMENTS TRACK THE PARAMETER, NOT A CONSTANT
    # =====================================================================
    slow, _ = take("hp4", synth.Config(hp=4))
    check("the phase cells follow the half period",
          slow["R10"].value == 4 + 3 and slow["R3"].value == 4 + 3,
          "R10=%s R3=%s" % (slow["R10"].value, slow["R3"].value))
    later, _ = take("launch5", synth.Config(launch=5, burst_launch=5))
    check("the phase cells follow the card's launch delay",
          later["R10"].value == 7 + 5 and later["R3"].value == 7 + 5,
          "R10=%s R3=%s" % (later["R10"].value, later["R3"].value))

    # A launch equal to the half period puts the card's transition ON the
    # sampling clock. That is a genuine marginal condition at this resolution,
    # and the decoder counts it rather than reporting a confident bit.
    edge_case = synth.synth_read(synth.Config(launch=7, burst_launch=7))
    path = os.path.join(TMP, "onedge.cap")
    synth.write_cap(path, edge_case)
    decoded = decode.decode_file(path)
    marginal = sum(b.marginal for t in decoded.transactions for b in t.bytes)
    check("a data edge landing ON the sampling clock is counted as marginal, "
          "not reported as a confident bit",
          marginal > 0, "marginal count %d" % marginal)
    wide, _ = take("gap", synth.Config(byte_gap=3000))
    check("the inter-byte ratio follows the gap",
          abs(wide["R4"].value - (3000 + 112) / 112.0) < 1e-6,
          str(wide["R4"].value))
    entry, _ = take("entry", synth.Config(t_entry=250, t_exit=500))
    check("the entry and exit gaps follow their knobs",
          entry["R6"].value == 250 and entry["R12"].value == 500,
          "R6=%s R12=%s" % (entry["R6"].value, entry["R12"].value))

    # =====================================================================
    # 5. THE NEGATIVE LIMBS -- each deliberate fault must be DETECTED
    # =====================================================================
    got, _ = take("slip", synth.Config(slip_bits=1))
    check("a deliberate one-bit slip is caught by R9",
          got["R9"].verdict == measure.DEPARTURE
          and got["R9"].detail["payload_bit_slip"] == 1,
          "%s %s" % (got["R9"].verdict, got["R9"].detail))
    got, _ = take("slip8", synth.Config(slip_bits=8))
    check("a deliberate whole-byte slip is caught by R9 as eight bits",
          got["R9"].detail["payload_bit_slip"] == 8, str(got["R9"].detail))

    got, _ = take("late", synth.Config(command=synth.CMD24_WRITE_SINGLE,
                                       first_bit_late=3), "write")
    check("a streamer that starts after the first clock is caught by W5",
          got["W5"].verdict == measure.DEPARTURE and got["W5"].value == -3,
          "%s %s" % (got["W5"].verdict, got["W5"].value))
    check("W5 says out loud that its edge limb was silent about bit 0",
          "SILENT" in got["W5"].detail.get("edge_limb_note", ""),
          str(got["W5"].detail.get("edge_limb_note")))
    check("W5's payload limb sees the block did not arrive intact",
          got["W5"].detail["payload_matches_reference"] is False)
    check("a late streamer is a DISPLACEMENT, not a rotation, and W5 says which",
          got["W5"].detail["payload_bit_slip"] is None
          and "displaces" in got["W5"].detail.get("payload_bit_slip_note", ""),
          str(got["W5"].detail.get("payload_bit_slip_note")))

    # ⛔ THE FALSE-POSITIVE GUARD FOR W5, and it is not optional. When the
    # block's leading bits happen to match the level the pre-burst hold already
    # established, there is NO transition on bit 0 to time. A W5 that judged the
    # value anyway would report a perfectly healthy transfer as the driver's
    # most serious defect, purely because of the block's first byte.
    quiet_head = bytes([0x01]) + synth.position_stamped_sector()[1:]
    got, _ = take("quiethead", synth.Config(command=synth.CMD24_WRITE_SINGLE,
                                            payload=quiet_head), "write")
    check("W5's edge limb is silent when the block opens on the held level",
          got["W5"].detail["bit_index"] != 0, str(got["W5"].detail))
    check("a healthy write whose block opens on the held level is NOT a "
          "departure -- the payload limb settles it",
          got["W5"].verdict == measure.AS_REGISTERED
          and got["W5"].detail["payload_matches_reference"] is True,
          "%s %s" % (got["W5"].verdict, got["W5"].detail))

    # The same silence with no reference is INCONCLUSIVE, not a pass and not a
    # failure: neither limb answered, and saying so is the whole discipline.
    cap = synth.synth_write(synth.Config(command=synth.CMD24_WRITE_SINGLE,
                                         payload=quiet_head))
    path = os.path.join(TMP, "quiethead_noref.cap")
    synth.write_cap(path, cap)
    results, _ = measure.measure(decode.decode_file(path), None)
    w5 = dict((r.id, r) for r in results)["W5"]
    check("a silent edge limb with no reference reports INCONCLUSIVE, never a "
          "confident verdict",
          w5.verdict == measure.INCONCLUSIVE, "%s" % w5.verdict)

    # A rotated block whose leading bits also happen to be silent must STILL be
    # caught, because the payload limb can speak.
    got, _ = take("wslip", synth.Config(command=synth.CMD24_WRITE_SINGLE,
                                        slip_bits=1), "write")
    check("a rotated write block is caught even when the edge limb is silent",
          got["W5"].verdict == measure.DEPARTURE
          and got["W5"].detail["payload_bit_slip"] == 1,
          "%s %s" % (got["W5"].verdict, got["W5"].detail))

    got, _ = take("rebuild", synth.Config(rebuild_clocks=2))
    check("stray clocks in the smart-pin rebuild window are caught by R13",
          got["R13"].verdict == measure.DEPARTURE and got["R13"].value == 2,
          "%s %s" % (got["R13"].verdict, got["R13"].value))
    check("R13 locates the strays after the burst, against a framing-proof anchor",
          got["R13"].detail["strays_after_the_burst"] == 2,
          str(got["R13"].detail))
    rebuild_cap = synth.synth_read(synth.Config(rebuild_clocks=2))
    path = os.path.join(TMP, "rebuild_decode.cap")
    synth.write_cap(path, rebuild_cap)
    decoded = decode.decode_file(path)
    check("stray clocks also break the card's byte frame, and the decoder says so",
          any("multiple of 8" in f.reason for t in decoded.transactions
              for f in t.failures),
          str([str(f) for t in decoded.transactions for f in t.failures]))

    got, _ = take("reject", synth.Config(command=synth.CMD24_WRITE_SINGLE,
                                         data_response=0x0B), "write")
    check("a CRC rejection token is caught by W9 and named",
          got["W9"].verdict == measure.DEPARTURE and got["W9"].value == 0x0B
          and "CRC" in got["W9"].detail["meaning"],
          str(got["W9"].detail))

    got, _ = take("notrail", synth.Config(command=synth.CMD24_WRITE_SINGLE,
                                          omit_trailing_clocks=True), "write")
    check("a host that drops CS with no trailing clocks is caught by W12",
          got["W12"].verdict == measure.DEPARTURE and got["W12"].value == 0,
          "%s %s" % (got["W12"].verdict, got["W12"].value))

    got, _ = take("slowpoll", synth.Config(byte_gap=100))
    check("an inter-byte ratio far below the prior is a DEPARTURE, not a pass",
          got["R4"].verdict == measure.DEPARTURE, str(got["R4"].value))

    # =====================================================================
    # 6. AN ABSENT REFERENCE MUST READ AS UNKNOWN, NEVER AS ZERO
    # =====================================================================
    cap = synth.synth_read(synth.Config(slip_bits=1))
    path = os.path.join(TMP, "noref.cap")
    synth.write_cap(path, cap)
    results, ctx = measure.measure(decode.decode_file(path), None)
    by_id = dict((r.id, r) for r in results)
    check("with no reference block, R9's payload limb is UNKNOWN and says so",
          by_id["R9"].detail["payload_bit_slip"] is None
          and "UNKNOWN" in by_id["R9"].detail["payload_bit_slip_note"])
    check("with no reference block, R9 does not silently report zero slip",
          by_id["R9"].value == 0
          and by_id["R9"].detail["payload_bit_slip"] is None,
          "a real slip was present and only the framing limb could see it")

    # =====================================================================
    # 7. THE REGISTERED RELATIONS
    # =====================================================================
    results, _ = measure.measure(
        decode.decode_file(os.path.join(TMP, "read.cap")),
        synth.position_stamped_sector())
    relations = measure.check_relations(results)
    pair = [r for r in relations if r["pair"] == "R3 vs R10"][0]
    check("cells 2 and 3 are checked against each other, and agree on a "
          "healthy capture",
          pair["verdict"] == measure.AS_REGISTERED, str(pair))

    # Break the relation on purpose: a card whose smart-pin and streamer regimes
    # launch differently is exactly the case the relation exists to catch.
    cap = synth.synth_read(synth.Config(launch=3, burst_launch=6))
    path = os.path.join(TMP, "cellsplit.cap")
    synth.write_cap(path, cap)
    results, _ = measure.measure(decode.decode_file(path), cap.reference)
    relations = measure.check_relations(results)
    pair = [r for r in relations if r["pair"] == "R3 vs R10"][0]
    check("a genuine difference between the two regimes breaks the relation",
          pair["verdict"] == measure.DEPARTURE and pair["delta"] == 3, str(pair))


if __name__ == "__main__":
    sys.exit(main())
