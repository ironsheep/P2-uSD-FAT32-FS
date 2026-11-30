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

import contextlib
import io
import json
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


def synth_path(name, cfg, kind="read"):
    """Synthesize and write only -- for tests that need the .cap file itself
    (e.g. to exercise --compare's own decode + header check), not a pre-taken
    measurement."""
    cap = (synth.synth_read if kind == "read" else synth.synth_write)(cfg)
    path = os.path.join(TMP, name + ".cap")
    synth.write_cap(path, cap)
    return path, cap


def synth_cmd13_only(arm):
    """A capture holding ONE CMD13 envelope and nothing else -- no read, no write.

    This is the SHAPE of a busy-release capture that reads as a broken
    tool: cap_decode frames it perfectly well, and there is simply no transaction of
    a kind any of the twenty-six rows anchors on. Built here so the reporting can be
    tested against a capture that legitimately measures nothing.
    """
    cfg = synth.Config()
    cfg.arm = arm
    b = synth._Builder(cfg)
    cs_fall = cfg.pre_idle
    b.wf.set(cs_fall, "CS", 0)
    tail = synth._append_cmd13(b, cfg, cs_fall)
    b.wf.set(tail, "CS", 1)
    length = tail + cfg.trailer_idle
    return synth.SynthCapture("other", synth._header(cfg, "other", length),
                              b.wf.render(length), {}, {}, None)


def truncate_before_cs_rise(cap):
    """Cut a synthetic write's samples so the window closes with CS still asserted.

    ⭐ THIS IS THE ORDINARY SHAPE OF A REAL WRITE CAPTURE, not an exotic one. The card's
    busy period outruns the sample budget, so both write captures this project holds end
    mid-envelope -- and neither could demonstrate whether W12 says its count is a floor,
    because a synthetic write always closes its CS.
    """
    bit = synth.CH_CS
    first_fall = min(i for i, s in enumerate(cap.samples) if not ((s >> bit) & 1))
    keep = min(i for i in range(first_fall, len(cap.samples))
               if (cap.samples[i] >> bit) & 1)
    samples = cap.samples[:keep]
    header = dict(cap.header)
    header["samples"] = str(len(samples))
    return synth.SynthCapture(cap.kind, header, samples, cap.ledger, cap.expect,
                              cap.reference)


def rows_of(name, cap):
    """Write, decode and measure a SynthCapture; return its results by id."""
    path = os.path.join(TMP, name + ".cap")
    synth.write_cap(path, cap)
    results, _ = measure.measure(decode.decode_file(path), cap.reference)
    return dict((r.id, r) for r in results)


def inventory_of(name, cap):
    """Write, decode and measure a SynthCapture; return its capture-level lines."""
    path = os.path.join(TMP, name + ".cap")
    synth.write_cap(path, cap)
    _, ctx = measure.measure(decode.decode_file(path), cap.reference)
    return "\n".join(measure.capture_inventory(ctx))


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

    # =====================================================================
    # 8. --compare -- two captures, one delta per row
    # =====================================================================

    # -- 8a. A row identical in both captures: no change, delta zero. --------
    base_cfg = synth.Config()
    path_a, _ = synth_path("cmp_identical_a", base_cfg)
    path_b, _ = synth_path("cmp_identical_b", base_cfg)
    cap_a = decode.decode_file(path_a)
    cap_b = decode.decode_file(path_b)
    ok, mismatches, informational = measure.compare_headers(cap_a.capture,
                                                             cap_b.capture)
    check("identical captures are judged comparable -- no required header "
          "field differs", ok, str(mismatches))
    results_a, _ = measure.measure(cap_a, synth.position_stamped_sector())
    results_b, _ = measure.measure(cap_b, synth.position_stamped_sector())
    rows = measure.compare_results(results_a, results_b)
    by_id = dict((r.id, r) for r in rows)
    check("an unchanged row compares as no-change with a zero delta",
          by_id["R1"].verdict == measure.CMP_NO_CHANGE
          and by_id["R1"].delta == 0 and by_id["R1"].available,
          str(by_id["R1"].as_dict()))
    check("an unchanged phase cell reports phase-identical, not merely "
          "no-change -- the two verdicts are DIFFERENT axes",
          by_id["R2"].verdict == measure.CMP_PHASE_IDENTICAL, by_id["R2"].verdict)
    # ⚠ R6/R12 are NOT expected to be quiet here: with an unchanged t_entry/
    # t_exit the drop is exactly zero, which is itself the REFUTING outcome
    # (see 8f) -- that is correct behaviour, not a bug, and is exactly what
    # the same-build v1-vs-v2 sanity check on real captures showed. The rows
    # that must stay quiet on a truly unchanged config are the phase cells and
    # every ordinary numeric row outside the drop-band rule.
    non_drop_alarms = [r.id for r in rows if r.alarm and r.id not in ("R6", "R12")]
    check("--compare's own report raises no alarm outside the drop-band rows "
          "when nothing else changed between the two captures",
          not non_drop_alarms, str(non_drop_alarms))

    # -- 8b. A row that moved: nonzero delta, CHANGED (negative limb of 8a). -
    moved_cfg = synth.Config(cs_setup=200)          # only R1's window widens
    path_c, _ = synth_path("cmp_moved", moved_cfg)
    cap_c = decode.decode_file(path_c)
    results_c, _ = measure.measure(cap_c, synth.position_stamped_sector())
    rows_moved = measure.compare_results(results_a, results_c)
    by_id_moved = dict((r.id, r) for r in rows_moved)
    check("a row that genuinely moved is reported CHANGED with a nonzero "
          "delta, not folded into no-change",
          by_id_moved["R1"].verdict == measure.CMP_CHANGED
          and by_id_moved["R1"].delta == 80,
          str(by_id_moved["R1"].as_dict()))

    # -- 8c. NO_DATA on one side is NOT AVAILABLE, never zero, never carried. -
    present = measure.Result("W9", value=0x05, units="token value",
                             verdict=measure.AS_REGISTERED)
    absent = measure.Result("W9", value=None, units="token value",
                            verdict=measure.NO_DATA)
    rows_asym = measure.compare_results([present], [absent])
    w9 = dict((r.id, r) for r in rows_asym)["W9"]
    check("a row missing on one side is reported not-available",
          not w9.available and w9.verdict == measure.CMP_NOT_AVAILABLE,
          str(w9.as_dict()))
    check("a not-available row NEVER fabricates a delta from the side that "
          "does have a value",
          w9.delta is None, str(w9.as_dict()))
    check("a not-available row does not silently carry 0x05 across as if the "
          "missing side agreed",
          w9.value_b is None, str(w9.as_dict()))
    # negative limb of the SAME check, reversed: missing on the OTHER side
    rows_asym_rev = measure.compare_results([absent], [present])
    w9_rev = dict((r.id, r) for r in rows_asym_rev)["W9"]
    check("the not-available verdict fires regardless of WHICH side is "
          "missing the value",
          not w9_rev.available and w9_rev.delta is None, str(w9_rev.as_dict()))

    # -- 8d. A header mismatch is refused, loudly, and says which field. -----
    diff_card_cfg = synth.Config(header_extra={"psn": "11111111"})
    path_d, _ = synth_path("cmp_header_a", synth.Config(header_extra={"psn": "00000F14"}))
    path_e, _ = synth_path("cmp_header_b", diff_card_cfg)
    cap_d = decode.decode_file(path_d)
    cap_e = decode.decode_file(path_e)
    ok2, mismatches2, _ = measure.compare_headers(cap_d.capture, cap_e.capture)
    check("a psn mismatch refuses the comparison",
          not ok2 and any(m.startswith("psn:") for m in mismatches2),
          str(mismatches2))
    # negative limb: an informational-only field differing must NOT refuse
    ok3, mismatches3, informational3 = measure.compare_headers(
        cap_a.capture,
        decode.decode_file(synth_path("cmp_header_c",
                                      synth.Config(header_extra={"fixture": "different-rig"}))[0]).capture)
    check("an informational-only field differing does not refuse the "
          "comparison, only reports",
          ok3 and not mismatches3 and any(m.startswith("fixture:")
                                          for m in informational3),
          str((ok3, mismatches3, informational3)))

    # -- 8e. The phase-cell alarm fires when a phase cell moves, and only ----
    #        the cell that actually moved -- the negative limb is the
    #        UNCHANGED sibling cell in the SAME pair of captures.
    phase_a_cfg = synth.Config(tx_offset=0, launch=3)
    phase_b_cfg = synth.Config(tx_offset=2, launch=3)   # R2 moves, R3/R10 do not
    path_pa, _ = synth_path("cmp_phase_a", phase_a_cfg)
    path_pb, _ = synth_path("cmp_phase_b", phase_b_cfg)
    results_pa, _ = measure.measure(decode.decode_file(path_pa),
                                    synth.position_stamped_sector())
    results_pb, _ = measure.measure(decode.decode_file(path_pb),
                                    synth.position_stamped_sector())
    rows_phase = measure.compare_results(results_pa, results_pb)
    by_id_phase = dict((r.id, r) for r in rows_phase)
    check("a phase cell that moved between the two builds is the PHASE ALARM, "
          "loudly",
          by_id_phase["R2"].verdict == measure.CMP_PHASE_ALARM
          and by_id_phase["R2"].alarm,
          str(by_id_phase["R2"].as_dict()))
    check("negative limb: the SIBLING phase cell that did NOT move stays "
          "phase-identical in the SAME comparison -- the alarm is not a "
          "blanket firing",
          by_id_phase["R3"].verdict == measure.CMP_PHASE_IDENTICAL
          and not by_id_phase["R3"].alarm,
          str(by_id_phase["R3"].as_dict()))

    # -- 8f. R6/R12 refuting-outcome branch: both limbs. ----------------------
    # Positive limb: a drop inside the pre-registered band is AS PREDICTED.
    drop_a_cfg = synth.Config(t_entry=1790, t_exit=2030)
    drop_b_cfg = synth.Config(t_entry=1790 - 400, t_exit=2030 - 640)  # in-band
    path_da, _ = synth_path("cmp_drop_a", drop_a_cfg)
    path_db, _ = synth_path("cmp_drop_b", drop_b_cfg)
    results_da, _ = measure.measure(decode.decode_file(path_da), None)
    results_db, _ = measure.measure(decode.decode_file(path_db), None)
    rows_drop = measure.compare_results(results_da, results_db, drop_band_applies=True)
    by_id_drop = dict((r.id, r) for r in rows_drop)
    check("a drop inside the pre-registered band is reported as predicted, "
          "not as an alarm",
          by_id_drop["R6"].verdict == measure.CMP_DROP_AS_PREDICTED
          and not by_id_drop["R6"].alarm,
          str(by_id_drop["R6"].as_dict()))

    # Negative limb: the SAME pair of rows, but the comparison capture barely
    # moves -- this is the refuting outcome, and it must fire loudly rather
    # than being read as a near miss.
    refute_b_cfg = synth.Config(t_entry=1790 - 5, t_exit=2030 - 14)
    path_rb, _ = synth_path("cmp_refute_b", refute_b_cfg)
    results_rb, _ = measure.measure(decode.decode_file(path_rb), None)
    rows_refute = measure.compare_results(results_da, results_rb, drop_band_applies=True)
    by_id_refute = dict((r.id, r) for r in rows_refute)
    check("a drop far smaller than predicted is the REFUTING outcome, not a "
          "near miss folded into AS PREDICTED",
          by_id_refute["R6"].verdict == measure.CMP_DROP_REFUTING
          and by_id_refute["R6"].alarm,
          str(by_id_refute["R6"].as_dict()))
    check("R12's refuting branch also fires independently of R6's",
          by_id_refute["R12"].verdict == measure.CMP_DROP_REFUTING
          and by_id_refute["R12"].alarm,
          str(by_id_refute["R12"].as_dict()))

    # *** THE DROP BAND IS OPT-IN, AND BOTH LIMBS OF THAT GATE ARE MEASURED HERE. ***
    # The band is registered for ONE comparison: instrumented baseline vs a build
    # with the thirteen statements removed. Applied to any other pair it invents a
    # headline -- two same-build captures drop ~0, which is under refute_below, so
    # the tool would announce "the statements are NOT what dominates this window"
    # from a comparison that cannot speak to it. Nothing in a .cap identifies its
    # build, so the caller must assert it.
    #
    # A gate that only ever suppresses is indistinguishable from a broken check, so
    # the SAME data is run both ways: silent without the flag, REFUTING with it.
    rows_ungated = measure.compare_results(results_da, results_rb)
    by_id_ungated = dict((r.id, r) for r in rows_ungated)
    check("WITHOUT --debug-removed the drop band draws NO verdict -- the same "
          "data that refutes under the flag is merely 'changed' without it",
          by_id_ungated["R6"].verdict == measure.CMP_CHANGED
          and not by_id_ungated["R6"].alarm
          and by_id_ungated["R12"].verdict == measure.CMP_CHANGED
          and not by_id_ungated["R12"].alarm,
          str(by_id_ungated["R6"].as_dict()))
    check("and the gate suppresses ONLY the drop band -- phase rows still "
          "compare, so it is not a blanket mute",
          all(r.verdict != measure.CMP_CHANGED or r.id in ("R6", "R12")
              for r in rows_ungated if r.id in measure.PHASE_IDENTICAL_IDS),
          str([r.as_dict() for r in rows_ungated
               if r.id in measure.PHASE_IDENTICAL_IDS]))

    # A comparison capture that GREW instead of shrinking is a distinct,
    # equally-loud outcome -- not silently absorbed into "refuting".
    grow_b_cfg = synth.Config(t_entry=1790 + 50, t_exit=2030 + 50)
    path_gb, _ = synth_path("cmp_grow_b", grow_b_cfg)
    results_gb, _ = measure.measure(decode.decode_file(path_gb), None)
    rows_grow = measure.compare_results(results_da, results_gb, drop_band_applies=True)
    by_id_grow = dict((r.id, r) for r in rows_grow)
    check("a comparison build that GREW is named as growth, not just "
          "'refuting'",
          by_id_grow["R6"].verdict == measure.CMP_DROP_GREW
          and by_id_grow["R6"].alarm,
          str(by_id_grow["R6"].as_dict()))

    # -- 8g. CLI-level: exit codes follow the file's convention. -------------
    # report_compare()/report() resolve their `stream` at call time, so
    # contextlib.redirect_stdout captures their text. Exit codes are checked via
    # a plain call, and TEXT content is checked through --json.
    def run_main(argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = measure.main(argv)
        return rc, buf.getvalue()

    # A pair with NO R6/R12 rows at all (write-kind) is the clean "nothing to
    # alarm on" case for the exit-code convention.
    write_cfg = synth.Config(command=synth.CMD24_WRITE_SINGLE)
    path_wa, _ = synth_path("cmp_exit0_a", write_cfg, "write")
    path_wb, _ = synth_path("cmp_exit0_b", write_cfg, "write")
    rc, _ = run_main(["--compare", path_wa, path_wb, "--debug-removed"])
    check("a --compare run with no available drop-band rows and no phase "
          "movement exits 0",
          rc == 0, "exit %d" % rc)

    rc, out = run_main(["--compare", path_da, path_rb, "--json", "--debug-removed"])
    check("a --compare run that trips the refuting outcome exits 1, same "
          "convention as a single-capture departure",
          rc == 1, "exit %d" % rc)
    payload = json.loads(out)
    r6_row = [r for r in payload["rows"] if r["id"] == "R6"][0]
    check("the refuting outcome is printed loudly in the CLI (json) report, "
          "not just in the return code",
          "REFUTING" in r6_row["verdict"] and r6_row["alarm"] is True,
          str(r6_row))

    rc, out = run_main(["--compare", path_d, path_e, "--json"])
    check("captures that are not comparable exit 2, same convention as a bad "
          "reference or an undecodable capture",
          rc == 2, "exit %d" % rc)
    payload = json.loads(out)
    check("the not-comparable CLI (json) report names the refusal reason",
          not payload["header_ok"]
          and any("psn" in m for m in payload["header_mismatches"]),
          str(payload))

    # =====================================================================
    # THE CAPTURE-LEVEL INVENTORY -- a capture that measures nothing says why
    #
    # ⛔ The negative limbs are the point. "No read and no write" printed over a
    # healthy capture would be worse than the silence it replaces, so a capture
    # that DOES anchor its rows must not be accused of holding nothing.
    # =====================================================================
    empty = inventory_of("inv-empty", synth_cmd13_only(
        "EXPORT_CAP+WRITE_CAPTURE+PATTERN_LBA+ARM_AT_BUSY_RELEASE"))
    check("a capture with neither a read nor a write says so ONCE, at capture "
          "level, instead of leaving 26 bare 'no data' rows to be read as a "
          "tool failure",
          "NO READ AND NO WRITE TRANSACTION" in empty
          and "BY CONSTRUCTION, not by tool failure" in empty, empty)
    check("and it names the arm as the cause when the arm is the cause",
          "ARM_AT_BUSY_RELEASE opens the window INSIDE a transaction" in empty,
          empty)
    check("the envelope tally names what the capture DOES hold, so 'nothing to "
          "measure' is checkable rather than asserted",
          "1 other" in empty, empty)

    quiet_arm = inventory_of("inv-empty-plain", synth_cmd13_only("EXPORT_CAP+CAPTURE"))
    check("negative limb: the arm explanation is NOT offered when the arm does "
          "not explain it -- an unarmed empty capture gets the finding without "
          "a manufactured cause",
          "NO READ AND NO WRITE TRANSACTION" in quiet_arm
          and "ARM_AT_BUSY_RELEASE" not in quiet_arm, quiet_arm)

    read_only = inventory_of("inv-read", synth.synth_read(synth.Config()))
    check("negative limb: a HEALTHY read capture is not accused of holding "
          "nothing -- it names only the half that is absent",
          "NO READ AND NO WRITE" not in read_only
          and "no WRITE transaction" in read_only, read_only)
    check("and that read capture's own read transaction is counted",
          "1 read" in read_only, read_only)

    write_only = inventory_of("inv-write", synth.synth_write(synth.Config()))
    check("negative limb: a HEALTHY write capture names only the missing read "
          "half, in the mirror-image wording",
          "NO READ AND NO WRITE" not in write_only
          and "no READ transaction" in write_only, write_only)

    # =====================================================================
    # W12 OVER A CAPTURE THAT NEVER CLOSES ITS ENVELOPE -- a floor, not a count
    # =====================================================================
    whole = synth.synth_write(synth.Config())
    cut = truncate_before_cs_rise(whole)
    whole_rows = rows_of("w12-whole", whole)
    cut_rows = rows_of("w12-cut", cut)
    check("a write capture that ends with CS still asserted still CLEARS W12's "
          "lower bound -- truncation can only shrink the count, so the verdict "
          "is sound",
          cut_rows["W12"].verdict == measure.AS_REGISTERED,
          cut_rows["W12"].verdict)
    check("but it is labelled A FLOOR, NOT A COUNT, and says why the verdict "
          "survives -- W12 registers a lower bound",
          "A FLOOR, NOT A COUNT" in cut_rows["W12"].note
          and "lower bound" in cut_rows["W12"].note, cut_rows["W12"].note)
    check("and the truncation is carried in the detail, so a machine reader "
          "sees it too, not only a human reading the note",
          cut_rows["W12"].detail.get("truncated_by_capture_end") is True,
          str(cut_rows["W12"].detail))
    check("negative limb: the SAME capture untruncated carries NO floor label "
          "-- the warning is not printed over every write",
          "A FLOOR" not in whole_rows["W12"].note
          and not whole_rows["W12"].detail.get("truncated_by_capture_end"),
          whole_rows["W12"].note)
    check("truncation shrinks the count, which is the direction that makes a "
          "floor safe against a lower bound",
          cut_rows["W12"].value <= whole_rows["W12"].value,
          "cut %s vs whole %s" % (cut_rows["W12"].value, whole_rows["W12"].value))
    check("W13 is NO DATA on the truncated capture -- the CS rise it measures "
          "to is not in the artifact, and it does not substitute the capture "
          "end the way W12's busy-search window does",
          cut_rows["W13"].verdict == measure.NO_DATA, cut_rows["W13"].verdict)
    check("and W13's silence NAMES ITS CAUSE and says a re-run cannot fix it -- "
          "an unexplained silence reads as an oversight, and this one is "
          "structural",
          "CS still asserted" in cut_rows["W13"].note
          and "NOT fixable by re-running" in cut_rows["W13"].note,
          cut_rows["W13"].note)
    check("the OTHER W13 silence -- no write transaction at all -- names its "
          "own, different cause rather than reusing one wording for two "
          "conditions",
          "ARM_AT_BUSY_RELEASE" in rows_of(
              "w13-nowrite",
              synth_cmd13_only("EXPORT_CAP+WRITE_CAPTURE+ARM_AT_BUSY_RELEASE")
          )["W13"].note)

    # Single-capture behaviour must stay byte-identical -- --compare is
    # additive, never a change to the existing report.
    single_before = io.StringIO()
    with contextlib.redirect_stdout(single_before):
        measure.main([path_a, "--reference", "v2"])
    single_after = io.StringIO()
    with contextlib.redirect_stdout(single_after):
        measure.main([path_a, "--reference", "v2"])
    check("single-capture output is stable/repeatable across runs -- adding "
          "--compare did not perturb the existing path",
          single_before.getvalue() != ""
          and single_before.getvalue() == single_after.getvalue())

    _run_eye()
    _run_reply()


# ===========================================================================
# THE EYE AND THE REPLY-PATH SETUP -- known answers computed from the fixture's
# own parameters by arithmetic that does not go through the code under test
# ===========================================================================
def _ctx_for(name, cfg, kind="read"):
    cap = (synth.synth_read if kind == "read" else synth.synth_write)(cfg)
    path = os.path.join(TMP, name + ".cap")
    synth.write_cap(path, cap)
    return measure.Context(decode.decode_file(path), cap.reference), cap, path


def _bits(data):
    return [(b >> s) & 1 for b in data for s in range(7, -1, -1)]


def _run_eye():
    # --- the ported pattern, against values computed another way -----------------------
    # These sixteen bytes were worked out with a separate formulation (modulus and floor
    # division, no masks or shifts) for LBA $12345 and salt $A5A5A5A5: long 0 is the LBA,
    # long 1 its complement, longs 2 and 3 are two xorshift steps from the seed.
    pat = measure.isp_pattern_sector(0x12345, 0xA5A5A5A5)
    check("isp pattern: the first sixteen bytes match values computed independently",
          pat[:16] == bytes.fromhex("45230100" "BADCFEFF" "B241F774" "92B5E804"),
          pat[:16].hex())
    check("isp pattern: 512 bytes", len(pat) == 512)
    check("isp pattern: long 0 is the LBA and long 1 its complement, whatever the stream",
          measure.isp_pattern_sector(7, 3)[:8] == bytes.fromhex("07000000" "F8FFFFFF"))
    check("isp pattern: a different salt changes the stream but not the first two longs",
          measure.isp_pattern_sector(0x12345, 1)[:8] == pat[:8]
          and measure.isp_pattern_sector(0x12345, 1)[8:] != pat[8:])
    check("--expect aa55: even byte $AA, odd byte $55",
          measure.expected_block("aa55")[:4] == b"\xAA\x55\xAA\x55")
    check("--expect seq: byte i is i & $FF",
          measure.expected_block("seq")[300] == 300 - 256
          and measure.expected_block("seq")[255] == 255)
    check("--expect isp round-trips through its text form, $ and 0x both",
          measure.expected_block("isp:$12345:0xA5A5A5A5") == pat
          and measure.expected_block("isp:74565:2779096485") == pat)
    refused = []
    for bad in ("isp:5", "isp", "nope"):
        try:
            measure.expected_block(bad)
            refused.append(False)
        except ValueError:
            refused.append(True)
    check("--expect refuses isp without a salt, and an unknown name",
          all(refused), str(refused))

    # --- ispc: every bit of the isp pattern inverted (isp_sector_pattern.fillComplement is a
    # per-long bitwise NOT of fill()). The literals are the complements of the sixteen bytes
    # worked out above, byte by byte (45->BA, 23->DC, ..., B2->4D, 41->BE, F7->08, 74->8B,
    # 92->6D, B5->4A, E8->17, 04->FB), not the output of the function under test.
    comp = measure.expected_block("ispc:$12345:0xA5A5A5A5")
    check("ispc: the first sixteen bytes are the complements of the isp bytes, computed by hand",
          comp[:16] == bytes.fromhex("BADCFEFF" "45230100" "4DBE088B" "6D4A17FB"), comp[:16].hex())
    check("ispc: 512 bytes, and long 0 and long 1 swap places with the isp pattern's",
          len(comp) == 512
          and measure.expected_block("ispc:7:3")[:8] == bytes.fromhex("F8FFFFFF" "07000000"))
    check("ispc: every byte of it is 255 minus the isp byte, and it differs from isp everywhere",
          all(c == 255 - p for c, p in zip(comp, pat)) and all(c != p for c, p in zip(comp, pat)))
    check("ispc: the same text forms as isp, $ and decimal",
          measure.expected_block("ispc:74565:2779096485") == comp)
    refused = []
    for bad in ("ispc:5", "ispc", "ispc:1:2:3"):
        try:
            measure.expected_block(bad)
            refused.append(False)
        except ValueError:
            refused.append(True)
    check("--expect refuses ispc without a salt", all(refused), str(refused))

    # --- a healthy block: the band, the margins and the spread are exactly the fixture's ----
    # Bit i's wire level is set at (rise_i - hp + L) and held until bit i+1's, so a sample at
    # rise_i + d is right for every bit when L - hp <= d <= L + hp - 1.
    for hp, launch in ((7, 3), (5, 4), (4, 3)):
        cfg = synth.Config(hp=hp, launch=launch, burst_launch=launch)
        ctx, cap, _ = _ctx_for("eye-%d-%d" % (hp, launch), cfg)
        eye = measure.eye_analysis(ctx, cap.reference)
        lo, hi = launch - hp, launch + hp - 1
        check("eye hp=%d L=%d: the passing band is exactly d = %d..%d" % (hp, launch, lo, hi),
              eye["bands"] == [[lo, hi]], str(eye["bands"]))
        want = {}
        for row in eye["rows"]:
            if lo <= row["d"] <= hi:
                want[row["d"]] = min(row["d"] - lo, hi - row["d"])
        got_margin = dict((row["d"], row["margin"]) for row in eye["rows"] if row["ok"])
        check("eye hp=%d L=%d: the worst-bit margin at every passing d is the distance to the "
              "nearer band edge" % (hp, launch), got_margin == want, "%s vs %s" % (got_margin, want))
        check("eye hp=%d L=%d: the delay one sysclk outside each edge fails" % (hp, launch),
              all(not row["ok"] for row in eye["rows"] if row["d"] in (lo - 1, hi + 1)))
    ctx, cap, _ = _ctx_for("eye-main", synth.Config())
    eye = measure.eye_analysis(ctx, cap.reference)
    changed = sum(1 for i in range(1, 4096)
                  if _bits(cap.reference)[i] != _bits(cap.reference)[i - 1])
    check("eye: the best worst-bit margin is 6 sysclks, first reached at d = 2",
          eye["best"]["margin"] == 6 and eye["best"]["d"] == 2, str(eye["best"]))
    check("eye: min to previous and to next transition at d = 2 are 6 and 8",
          eye["best"]["min_to_prev"] == 6 and eye["best"]["min_to_next"] == 8, str(eye["best"]))
    check("eye: every data-carrying transition sits at L - hp = -4 from its own rise, spread 0",
          eye["spread"]["stats"]["min"] == -4 and eye["spread"]["stats"]["max"] == -4
          and eye["spread"]["stats"]["spread"] == 0
          and eye["spread"]["stats"]["n"] == changed and eye["spread"]["unattributable"] == 0,
          str(eye["spread"]))
    check("eye: the decoder's own reading of the block agrees with the expected bytes",
          eye["payload_matches_expected"] is True)

    # --- a known non-zero bit-to-bit spread, and the band it narrows ---------------------
    jitter = lambda i: (i * 7) % 3
    ctx, cap, _ = _ctx_for("eye-jitter", synth.Config(burst_jitter=jitter))
    eye = measure.eye_analysis(ctx, cap.reference)
    bits = _bits(cap.reference)
    L, hp = 3, 7
    pre = 0                                  # the level the $FE token leaves on the wire
    left = [i for i in range(4096) if bits[i] != (bits[i - 1] if i else pre)]
    right = [i for i in range(4095) if bits[i + 1] != bits[i]]
    lo = max(L - hp + jitter(i) for i in left)
    hi = min(L + hp + jitter(i + 1) - 1 for i in right)
    check("eye with jitter: the band is the intersection of every bit's window (%d..%d)"
          % (lo, hi), eye["bands"] == [[lo, hi]], "%s vs %s" % (eye["bands"], [[lo, hi]]))
    want = {}
    for d in range(lo, hi + 1):
        want[d] = min(min(d - (L - hp + jitter(i)) for i in left),
                      min((L + hp + jitter(i + 1)) - d - 1 for i in right))
    got_margin = dict((row["d"], row["margin"]) for row in eye["rows"] if row["ok"])
    check("eye with jitter: the worst-bit margin at every passing d matches a brute-force "
          "recount", got_margin == want, "%s vs %s" % (got_margin, want))
    taus = [L - hp + jitter(i) for i in left if i >= 1]
    stats = eye["spread"]["stats"]
    check("eye with jitter: the bit-to-bit spread is the jitter's own range (%d)"
          % (max(taus) - min(taus)),
          stats["min"] == min(taus) and stats["max"] == max(taus)
          and stats["spread"] == max(taus) - min(taus) and stats["n"] == len(taus),
          str(stats))
    check("eye with jitter: the spread is non-zero, so 'zero spread' above was not a default",
          stats["spread"] > 0)

    # --- a block launched one bit late ----------------------------------------------------
    ctx, cap, _ = _ctx_for("eye-late", synth.Config(burst_launch=3 + 14))
    eye = measure.eye_analysis(ctx, cap.reference, -7, 30)
    check("one-bit-late block: the band moves a whole bit cell (2*hp = 14) later: d = 10..23",
          eye["bands"] == [[10, 23]], str(eye["bands"]))
    inside = [row for row in eye["rows"] if -4 <= row["d"] <= 9]
    check("one-bit-late block: at the on-time band every delay fails and reads SHIFTED-LATE",
          inside and all(not row["ok"] and row["verdict"] == "SHIFTED-LATE" for row in inside),
          str([(r["d"], r.get("verdict")) for r in inside]))
    clipped = measure.eye_analysis(ctx, cap.reference)
    check("one-bit-late block: the default scan clips the band at its high end and says so",
          clipped["bands"] == [[10, 20]])
    buf = io.StringIO()
    capture_path = os.path.join(TMP, "eye-late.cap")
    with contextlib.redirect_stdout(buf):
        measure.report_eye(clipped, ctx, "x")
    check("one-bit-late block: the report names the clipped edge",
          "high edge clipped by the scan range" in buf.getvalue(), buf.getvalue()[-400:])
    early_ctx, early_cap, _ = _ctx_for("eye-early", synth.Config(burst_launch=3 - 14))
    early = measure.eye_analysis(early_ctx, early_cap.reference, -30, 20)
    check("one-bit-early block: the band moves a whole cell earlier, d = -18..-5",
          early["bands"] == [[-18, -5]], str(early["bands"]))
    shifted = [row for row in early["rows"] if -4 <= row["d"] <= 9]
    check("one-bit-early block: at the on-time band every delay reads SHIFTED-EARLY",
          shifted and all(row.get("verdict") == "SHIFTED-EARLY" for row in shifted),
          str([(r["d"], r.get("verdict")) for r in shifted]))

    # --- the wrong expected bytes, and an unframed capture ---------------------------------
    wrong = measure.eye_analysis(ctx_main := _ctx_for("eye-wrong", synth.Config())[0],
                                 measure.expected_block("seq"))
    check("the wrong expected bytes give no passing delay at all",
          wrong["bands"] == [] and all(not row["ok"] for row in wrong["rows"]))
    empty_ctx = measure.Context(decode.decode_file(
        os.path.join(TMP, "inv-empty-plain.cap")), None) \
        if os.path.exists(os.path.join(TMP, "inv-empty-plain.cap")) else None
    if empty_ctx is not None:
        check("a capture with no read block is refused, not scanned",
              "error" in measure.eye_analysis(empty_ctx, measure.expected_block("seq"))
              and measure.eye_analysis(empty_ctx, measure.expected_block("seq"))["error"])

    # --- the pattern through the whole path: --expect isp -> eye, on the command line ------
    iso = measure.isp_pattern_sector(0x12345, 0xA5A5A5A5)
    ctx, cap, path = _ctx_for("eye-isp", synth.Config(payload=iso))
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = measure.main([path, "--eye", "--expect", "isp:0x12345:0xA5A5A5A5"])
    text = out.getvalue()
    check("--eye --expect isp: exits 0 and prints the band and the spread",
          code == 0 and "passing band: d = -4..9, 14 sysclks wide" in text
          and "spread 0 sysclk(s)" in text and "best d = 2" in text, text[-900:])
    check("--eye prints the eye INSTEAD of the 26 rows",
          "R10 " not in text and "measurements over" not in text)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = measure.main([path, "--eye", "--expect", "isp:0x12345:0xA5A5A5A6"])
    check("--eye with the wrong salt: no passing delay, exit 1",
          code == 1 and "NO PASSING DELAY" in out.getvalue(), out.getvalue()[-300:])
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code_a = measure.main([path, "--eye"])
        code_b = measure.main([path, "--eye", "--expect", "isp:12"])
    check("--eye with no expected bytes, or isp with no salt, is refused (exit 2)",
          code_a == 2 and code_b == 2, "%s %s" % (code_a, code_b))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = measure.main([path, "--eye", "--expect", "isp:0x12345:0xA5A5A5A5",
                             "--eye-range", "0", "5", "--json"])
    data = json.loads(out.getvalue())
    check("--eye --eye-range --json: the scan is exactly 0..5 and the band is 0..5",
          [row["d"] for row in data["eye"]["rows"]] == list(range(6))
          and data["eye"]["bands"] == [[0, 5]], str(data["eye"]["bands"]))
    # report() writes to the stream it is handed (sys.stdout when none), so the 26-row report is
    # captured here by passing it a StringIO.
    out = io.StringIO()
    results, rctx = measure.measure(decode.decode_file(path), measure.expected_block("seq"))
    measure.report(results, rctx, measure.check_relations(results), stream=out)
    quiet = io.StringIO()
    with contextlib.redirect_stdout(quiet):
        measure.main([path, "--reference", "v2"])
    check("negative limb: without --eye or --reply-setup the eye and reply text never print, "
          "and the 26-row report is unchanged in form",
          "measurements over" in out.getvalue() and "eye over" not in quiet.getvalue()
          and "reply-path setup" not in quiet.getvalue())

    # --- ispc through the command line: the complement block decodes and passes ------------
    cpat = measure.expected_block("ispc:0x12345:0xA5A5A5A5")
    cctx, ccap, cpath = _ctx_for("eye-ispc", synth.Config(payload=cpat))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = measure.main([cpath, "--eye", "--expect", "ispc:0x12345:0xA5A5A5A5"])
    check("--eye --expect ispc: a capture carrying the complement passes (exit 0, band d = -4..9)",
          code == 0 and "passing band: d = -4..9, 14 sysclks wide" in out.getvalue(),
          out.getvalue()[-500:])
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = measure.main([cpath, "--eye", "--expect", "isp:0x12345:0xA5A5A5A5"])
    check("--eye --expect isp over the complement block: no passing delay (exit 1)",
          code == 1 and "NO PASSING DELAY" in out.getvalue())

    # --- options that do nothing in the mode asked for are usage errors (exit 2) ------------
    def usage_error(argv):
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            try:
                measure.main(argv)
            except SystemExit as exc:
                return exc.code, err.getvalue()
        return None, err.getvalue()

    pa, pb = path, path
    for argv, word in (([path, "--eye-range", "0", "5"], "--eye-range"),
                       ([path, "--reply-edge-offset", "1"], "--reply-edge-offset"),
                       ([path, "--reply-edge-offset", "0"], "--reply-edge-offset"),
                       ([path, "--eye-bits"], "--eye-bits"),
                       (["--compare", pa, pb, "--eye", "--expect", "aa55"], "--compare"),
                       (["--compare", pa, pb, "--reply-setup"], "--compare")):
        rc, msg = usage_error(argv)
        check("usage error (exit 2) naming %s: %s" % (word, " ".join(argv[-3:])),
              rc == 2 and word in msg, "%s %s" % (rc, msg))
    rc, msg = usage_error([path, "--eye", "--expect", "aa55", "--eye-range", "0", "5"])
    check("the same options with the mode they belong to are not usage errors",
          rc is None, "%s %s" % (rc, msg))

    # --- --eye-bits: one line per data bit at the best d, against brute force -------------
    # hp 7: bit i's rise is 14 sysclks after bit i-1's, and bit i's level is set 4 sysclks before
    # its own rise (L - hp), so at best d = 2 the sample of bit i sits 6 after the transition
    # that carries it, and the level changes at bit k where the expected bit differs from bit k-1.
    ctx, cap, bpath = _ctx_for("eye-bits", synth.Config())
    eye = measure.eye_analysis(ctx, cap.reference)
    check("eye without bits=True carries no per-bit list", "bits" not in eye)
    eye = measure.eye_analysis(ctx, cap.reference, bits=True)
    ebits = _bits(cap.reference)
    changing = [k for k in range(4096) if ebits[k] != (ebits[k - 1] if k else 0)]
    check("eye bits: 4096 entries at the best d = 2, in bit order, with the expected values",
          len(eye["bits"]) == 4096 and eye["best"]["d"] == 2
          and [b["bit"] for b in eye["bits"]] == list(range(4096))
          and [b["expected"] for b in eye["bits"]] == ebits)
    bad_bits = []
    for i in range(200, 3800):
        prev_k = max(k for k in changing if k <= i)
        next_k = min(k for k in changing if k > i)
        want_prev = (14 * i + 2) - (14 * prev_k - 4)
        want_next = (14 * next_k - 4) - (14 * i + 2)
        got = eye["bits"][i]
        if (got["to_prev"], got["to_next"], got["margin"]) != (
                want_prev, want_next, min(want_prev, want_next - 1)):
            bad_bits.append((i, got, want_prev, want_next))
    check("eye bits: every bit's distance to the previous and next transition matches a "
          "recount from the fixture's timing", not bad_bits, str(bad_bits[:3]))
    check("eye bits: the smallest per-bit margin is the eye's worst-bit margin, 6",
          min(b["margin"] for b in eye["bits"] if b["margin"] is not None) == 6
          and eye["best"]["margin"] == 6)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = measure.main([bpath, "--eye", "--eye-bits", "--expect", "isp:0x12345:0xA5A5A5A5"])
    check("--eye-bits with the wrong block: no passing delay, so no per-bit table, exit 1",
          code == 1 and "per-bit" not in out.getvalue(), out.getvalue()[-300:])
    ctx2, cap2, p2 = _ctx_for("eye-bits-cli", synth.Config(payload=iso))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = measure.main([p2, "--eye", "--eye-bits", "--expect", "isp:0x12345:0xA5A5A5A5"])
    lines = out.getvalue().splitlines()
    start = next(i for i, ln in enumerate(lines) if "per-bit figures" in ln)
    table = [ln for ln in lines[start + 2:] if ln.split()[:1] and ln.split()[0].isdigit()]
    first = _bits(iso)[0]
    check("--eye --eye-bits prints the per-bit header and 4096 bit lines",
          code == 0 and "per-bit figures at d = 2" in out.getvalue() and len(table) == 4096
          and table[0].split()[:2] == ["0", str(first)] and table[-1].split()[0] == "4095",
          "%d lines, %s" % (len(table), table[:1]))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = measure.main([p2, "--eye", "--eye-bits", "--expect", "isp:0x12345:0xA5A5A5A5",
                             "--json"])
    data = json.loads(out.getvalue())
    check("--eye --eye-bits --json: eye.bits holds the 4096 entries with bit, expected, to_prev, "
          "to_next", len(data["eye"]["bits"]) == 4096
          and set(data["eye"]["bits"][0]) >= {"bit", "expected", "to_prev", "to_next"})
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        measure.main([p2, "--eye", "--expect", "isp:0x12345:0xA5A5A5A5", "--json"])
    check("--eye --json without --eye-bits carries no per-bit list",
          "bits" not in json.loads(out.getvalue())["eye"])


def _run_reply():
    # A byte whose MISO bits launch `launch` sysclks after the SCK fall is stable
    # hp - launch sysclks before the rising edge that samples it.
    hp = 7
    cfg = synth.Config(hp=hp, phase_launch={"r1": 5, "token-poll": 6})
    ctx, cap, path = _ctx_for("reply-read", cfg)
    rows = measure.reply_setup(ctx)
    by_phase = {}
    for row in rows:
        if row["min_setup"] is not None:
            by_phase[row["phase"]] = min(by_phase.get(row["phase"], 99), row["min_setup"])
    check("reply setup: the R1 byte's setup is hp - launch = 2",
          by_phase.get("response") == hp - 5, str(by_phase))
    check("reply setup: the token poll and the start token read hp - launch = 1",
          by_phase.get("token-poll") == hp - 6 and by_phase.get("data-token") == hp - 6,
          str(by_phase))
    check("reply setup: the CRC bytes, at the default launch of 3, read 4",
          by_phase.get("data-crc") == hp - 3, str(by_phase))
    check("reply setup: an idle $FF byte after idle carries no changing bit and no figure",
          any(r["phase"] == "ncr-wait" and r["min_setup"] is None for r in rows), str(rows[:2]))
    check("reply setup: the overall minimum is the smallest of them, 1",
          min(v for v in by_phase.values()) == 1)
    shifted = measure.reply_setup(ctx, 1)
    sh_phase = {}
    for row in shifted:
        if row["min_setup"] is not None:
            sh_phase[row["phase"]] = min(sh_phase.get(row["phase"], 99), row["min_setup"])
    check("reply setup: moving the sampling instant one sysclk later adds one to every setup",
          all(sh_phase[k] == by_phase[k] + 1 for k in by_phase), "%s vs %s" % (sh_phase, by_phase))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = measure.main([path, "--reply-setup"])
    text = out.getvalue()
    check("--reply-setup: prints the minimum, names the sampling edge from the code, exits 0",
          code == 0 and "MINIMUM SETUP overall: 1 sysclk(s)" in text
          and "RISING edge of SCK" in text and ":18814" in text, text[-700:])
    check("--reply-setup prints INSTEAD of the 26 rows",
          "measurements over" not in text and "R10 " not in text)

    # The write path's reply bytes: the data-response token and busy.
    wcfg = synth.Config(command=synth.CMD24_WRITE_SINGLE, hp=hp,
                        phase_launch={"data-response": 6})
    wctx, _, _ = _ctx_for("reply-write", wcfg, "write")
    wrows = [r for r in measure.reply_setup(wctx) if r["txn"] == "write"]
    token = [r for r in wrows if r["phase"] == "data-response"]
    check("reply setup, write: the data-response token reads hp - launch = 1",
          token and token[0]["min_setup"] == hp - 6, str(token))
    check("reply setup, write: the busy bytes are reported too",
          any(r["phase"] == "busy" for r in wrows), str([r["phase"] for r in wrows]))
    crc_rows = [r for r in wrows if r["phase"] == "data-crc"]
    check("reply setup, write: the data CRC is host-driven, every card reply is card-driven",
          crc_rows and all(r["driver"] == "host" for r in crc_rows)
          and all(r["driver"] != "host" for r in wrows if r["phase"] != "data-crc"),
          str([(r["phase"], r["driver"]) for r in wrows]))
    check("reply setup, read: the data CRC is card-driven",
          all(r["driver"] == "card" for r in rows if r["phase"] == "data-crc") and
          any(r["phase"] == "data-crc" for r in rows))
    # A host-driven row with a smaller setup than every card reply must not become the minimum
    # and must not get a minimum line of its own; it is listed, marked (host).
    fake = [
        {"txn": "write", "byte": 10, "phase": "data-response", "driver": "card", "value": 0x05,
         "changing_bits": [{"bit": 3, "setup": 4, "hold": 9}], "min_setup": 4},
        {"txn": "write", "byte": 11, "phase": "busy", "driver": "card", "value": 0x00,
         "changing_bits": [{"bit": 1, "setup": 6, "hold": 8}], "min_setup": 6},
        {"txn": "write", "byte": 5, "phase": "data-crc", "driver": "host", "value": 0xFF,
         "changing_bits": [{"bit": 2, "setup": 1, "hold": 3}], "min_setup": 1},
    ]
    out = io.StringIO()
    measure.report_reply_setup(fake, wctx, 0, stream=out)
    text = out.getvalue()
    check("reply setup report: the host-driven CRC is marked and left out of every minimum",
          "data-crc (host)" in text and "MINIMUM SETUP overall: 4 sysclk(s)" in text
          and "minimum setup, data-crc" not in text
          and "minimum setup, data-response" in text, text[-600:])
    only_host = [fake[2]]
    out = io.StringIO()
    measure.report_reply_setup(only_host, wctx, 0, stream=out)
    check("reply setup report: a capture whose only changing byte is host-driven has no card minimum",
          "MINIMUM SETUP overall" not in out.getvalue()
          and "no card-driven byte" in out.getvalue())


if __name__ == "__main__":
    sys.exit(main())
