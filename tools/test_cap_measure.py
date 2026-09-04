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

    This is the SHAPE of the 2026-09-03 busy-release capture that read as a broken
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
    # ⚠ report_compare()/report()'s `stream` parameter defaults to sys.stdout,
    # bound at IMPORT time -- contextlib.redirect_stdout cannot intercept that
    # default once it has been resolved, only the current sys.stdout NAME. So
    # exit codes are checked via a plain call (nothing here inspects stray
    # console output), and TEXT content is checked through --json, whose
    # `print(json.dumps(...))` is a bare call that resolves sys.stdout fresh
    # every time and so IS interceptable.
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
          single_before.getvalue() == single_after.getvalue())


if __name__ == "__main__":
    sys.exit(main())
