#!/usr/bin/env python3
"""Tests for capture_inventory.py, against fabricated transcripts.

The recorder captures are written by test_rec_extract's model of the recorder cog, from
cap_synth transactions, with the REC READING / REC HEALTH / REC ANSWER lines the audit vehicle
prints. The one-shot captures are cap_synth transactions run through its transcript emitter.
Every capture is built before the inventory reads it, so each status is a known answer.

What is asserted: a good capture is VALID; an INVALID names the first failing check, once for
each check (a bad digest or a lost row, a failed gate or health reading, a wrong command order,
a known-answer mismatch); a row with no capture is MISSING and is not dropped; a vehicle NOT RUN
and a table N/A are NOT RUN BY DESIGN, except a failed setup; the exit code is 0 only for a
complete valid set; the real scenario table expands to the run table's capture counts.

The wire-item rows (_wire): every id of the table's sections 6.5 to 6.9 has a rule and a reading;
a row of those arms is expected only when a transcript holds its group or the run names it; for
FI, FI_LATE, each RO pass, FP, W0, W1, W2, W2b, the read-back and the read-order one-shot a good
capture is VALID and each of its own failures (a missing frame, a missing line, a wrong count, a
window frozen by the wrong party) is INVALID at the check that finds it; a capture printed with
win=NOT_REACHED is graded WINDOW NOT REACHED, counts in the summary, JSON and exit code, and is
INVALID if it dumped anything.

Run:  python3 tools/test_capture_inventory.py
"""

import io
import json
import os
import re
import shutil
import sys
import tempfile
import types
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cap_measure  # noqa: E402
import cap_synth as synth  # noqa: E402
import capture_inventory as ci  # noqa: E402
import rec_extract as rec  # noqa: E402
import test_rec_extract as tre  # noqa: E402

PASSED = []
FAILED = []
STAMP = "[2026-01-01T00:00:00.000] "
V2 = cap_measure.STAMPS["v2"]

MINI_TABLE = """# mini

**Repeat count:** 2 for every row.

## 1. The run

| Arm | Command | Captures | Predicted run |
|---|---|---|---|
| A, 320 MHz shipping | x | 6 | x |

## 6. The scenarios

### 6.1 Arms A and B

| id | Row | Calls (hook) | Known answer | Expected wire order after the guard | Active bus, predicted | Windows |
|---|---|---|---|---|---|---|
| R1 | R1, S1 | `readSectorRaw(1_000_000)` | status 0; bytes = reference; `crc16` | R1 body; S1 | ~0.6 ms, fits | FULL |
| W1 | W1, S1 | `writeSectorRaw(1_000_008)` | status 0; read-back = reference; `crc16` | W1 body; S1 | 1.1-3.9 ms, does not fit | HEAD, FULL |

## 7. Coverage

| Row | Status | Where |
|---|---|---|
| I8 | N/A | the init's set-block-length CMD16 (its step 7.5) is sent only to an SDSC card, and the recorder's runs seat none (the command-CRC probe's own CMD16, sent to every card, is I13); the grader takes the row N/A from this table and does not read the card |
| R1 | RUN | arms A, B |
"""

TINY_TABLE = MINI_TABLE.replace(
    "| W1 | W1, S1 | `writeSectorRaw(1_000_008)` | status 0; read-back = reference; `crc16` | W1 body; S1 "
    "| 1.1-3.9 ms, does not fit | HEAD, FULL |\n", "").replace("| 6 |", "| 2 |")


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
    else:
        FAILED.append((name, detail))


# ---------------------------------------------------------------------------
# Recorder fixtures
# ---------------------------------------------------------------------------
READ = synth.synth_read(tre.small_cfg())
WRITE = synth.synth_write(tre.small_cfg(command=synth.CMD24_WRITE_SINGLE))
GUARD = synth.synth_read(tre.small_cfg(command=13)).samples[:5500]


def recorder_capture(call, seq, cid, win, rep, clk=320, arm="DEFAULT", hp=None, frozen_by=None,
                     stack=1, match=1, status=0, expect=0, drop_row=None, reference=None,
                     ring_blocks=1024, wrapped=0, freeze_us=1000, count=0, quiet=2_000, dt_us=0,
                     call_us=900, speed="default", aux=0):
    """The lines the vehicle prints for one capture: the guard's segment, then the call's. A
    wrapped capture is dumped whole, and a ring smaller than the two segments loses the guard's."""
    model = tre.RecorderModel(ring_blocks=ring_blocks, quiet=quiet)
    model.burst(GUARD, gap=5_000)
    model.burst(call.samples, gap=2_000)
    ring_dump = model.size if wrapped else model.written_prefix()
    # the half-period a CRC-checking card's label shows at each clock: 7 at 320, 6 at 300, 5 at 250
    hp = hp if hp else {320: 7, 300: 6}.get(clk, 5)
    frozen_by = frozen_by or ("caller" if win in ("FULL", "FULLB") else "watcher")
    label = ("seq=%d id=%s row=%s arm=%s clk=%d_000_000 hp=%d hp_init=400 speed=%s rep=%d "
             "win=%s dt_us=%d" % (seq, cid, cid, arm, clk, hp, speed, rep, win, dt_us))
    victim = None
    if drop_row:
        victim = (model.segments[1]["abs_start"] + 300) // 16
    lines = model.labelled(label, drop_ring_row=victim, ring_len=ring_dump)
    crc = synth.crc16_ccitt_zero(reference if reference else call.reference)
    extra = [
        STAMP + "Cog1  REC READING seq=%d segs=2 stage=10 done=1 frozen_by=%s freeze_us=%d "
        "call_us=%d segs_in_call=1 guard_joined=1 wrapped=%d ring_dump=%d w_target=-1\n"
        % (seq, frozen_by, freeze_us, call_us, wrapped, ring_dump),
        STAMP + "Cog1  REC HEALTH seq=%d guard_changed=0 table_changed=0 cog7_stack=%d guard_on=1\n"
        % (seq, stack),
        STAMP + "Cog1  REC ANSWER seq=%d id=%s status=%d expect=%d match=%d count=%d errs=0 "
        "crc16=$%04X crc16_2=$0000 crc16_3=$0000 aux=%d\n" % (
            seq, cid, status, expect, match, count, crc, aux),
    ]
    return [lines[0]] + extra + lines[2:]


def write_log(tmp, name, lines):
    path = os.path.join(tmp, name)
    with open(path, "w") as handle:
        handle.writelines(lines)
    return path


def setup_line(arm="DEFAULT", clk=320):
    return [STAMP + "Cog1  REC SETUP arm=%s clk=%d_000_000 card_sectors=1 crc_checking=1 cmd23=1 "
            "warnings=$0000_0000 spi_hz=22_857_143 hp=7 scratch=1_000_000\n" % (arm, clk)]


def find(rows, arm, sid, win, clk, rep):
    for r in rows:
        if (r.arm, r.sid, r.win, r.clk, r.rep) == (arm, sid, win, clk, rep):
            return r
    return None


# ---------------------------------------------------------------------------
# One-shot fixtures
# ---------------------------------------------------------------------------
GATES_OK = "G1:PASS,G2:NA,G3:NA,G4:NA,G5:PASS,G6:NOTTESTED,G7:NA,G8:NA,G9:NA,G10:NA,G11:NA,G12:NA"


def oneshot_lines(kind, arm_tokens, clk=320, gates=GATES_OK, payload=V2, corrupt=False,
                  hs_line=None, truncate_after_response=False, header_extra=None):
    extra = {"gates": gates, "fixstamp": "0", "guard": "intact"}
    extra.update(header_extra or {})
    cfg = tre.small_cfg(sysclk=clk * 1_000_000, payload=payload, arm=arm_tokens, header_extra=extra)
    if kind == "write":
        cfg.command = synth.CMD24_WRITE_SINGLE
        cap = synth.synth_write(cfg)
        if truncate_after_response:
            resp = [p for p in cap.ledger["phases"] if p["name"] == "data-response"][0]
            cap.samples = cap.samples[:resp["last_rise"] + 3 * cfg.hp]
            cap.header["samples"] = str(len(cap.samples))
    else:
        cap = synth.synth_read(cfg)
    lines = [line + "\n" for line in synth.build_transcript(cap, prefix=STAMP + "Cog0  ")]
    if corrupt:
        for i, line in enumerate(lines):
            if "[[CAP-D]] 000003" in line:
                parts = line.rstrip("\n").split(" ")
                parts[-1] = "0000" if parts[-1] != "0000" else "FFFF"
                lines[i] = " ".join(parts) + "\n"
    if hs_line:
        lines.insert(0, STAMP + "Cog0    high-speed arm: %s\n" % hs_line)
    return lines


def run_inventory(table_text, tmp, files, **kw):
    table_path = write_log(tmp, "table.md", [table_text])
    table = ci.parse_scenarios(table_path)
    return ci.inventory(table, files, **kw)


def _run(tmp):
    # --- the table and the shape tokens ------------------------------------------
    check("a cell's commands come out in wire order: S1 after R1 body",
          [t.cmd for t in ci.shape_tokens("R1 body; S1 (:19054)")] == [17, 13])
    check("cmd(N, arg) and REG(N, n) name their command, APP is CMD55",
          [t.cmd for t in ci.shape_tokens("cmd(23, arg 2); cmd(18); APP; REG(51, 8)")]
          == [23, 18, 55, 51])
    check("'no CMD13' drops the clause and 'none' names no command",
          [t.cmd for t in ci.shape_tokens("cmd(23, 3); cmd(18); CMD12 mid-stream; **no CMD13**")]
          == [23, 18, 12] and ci.shape_tokens("none: waitms") == [])
    check("a command that continues the CS-low envelope is not a transaction of its own",
          ci.project(ci.shape_tokens("cmd(55) (CS stays low); cmd(41); cmd(58)")) == [55, 58]
          and ci.project(ci.shape_tokens("cmd(23, 3); cmd(18); CMD12 mid-stream")) == [23, 18]
          and ci.project(ci.shape_tokens("APP; REG(51, 8)")) == [55, 51])
    check("a conditional command drops when the card does not check CRC",
          ci.project(ci.shape_tokens("cmd(59, 0) if CRC checking is on; cmd(0)"), 0) == [0]
          and ci.project(ci.shape_tokens("cmd(59, 0) if CRC checking is on; cmd(0)"), 1) == [59, 0])
    check("poll repeats of CMD55 and CMD0 collapse and other repeats do not",
          ci.collapse([55, 55, 0, 0, 17, 17]) == [55, 0, 17, 17])
    check("on a card that takes CMD23 a CMD18 is expected behind its own CMD23 transaction",
          ci.project(ci.shape_tokens("cmd(18); CMD12 in the same envelope; S1"), None, 1) == [23, 18, 13]
          and ci.project(ci.shape_tokens("cmd(18); CMD12 in the same envelope; S1"), None, 0) == [18, 13]
          and ci.project(ci.shape_tokens("cmd(18); CMD12 in the same envelope; S1")) == [18, 13])
    check("a cell that names cmd(23) itself gets no second CMD23",
          ci.project(ci.shape_tokens("cmd(23, 3); cmd(18); CMD12 mid-stream"), None, 1) == [23, 18])
    check("CMD23 is never added ahead of a command other than CMD18",
          ci.project(ci.shape_tokens("cmd(25); S1"), None, 1) == [25, 13]
          and ci.project(ci.shape_tokens("cmd(17); S1"), None, 1) == [17, 13])

    # A watcher window's commands are the target segment's onward, not the whole ring's: at
    # 250 MHz the ring also holds the tail of an earlier segment (a CMD12 quiesce).
    class _Txn(object):
        def __init__(self, command):
            self.command = command

    class _Seg(object):
        def __init__(self, index, commands, decoded=True):
            self.index = index
            self.decoded = (type("R", (), {"transactions": [_Txn(c) for c in commands]})()
                            if decoded else None)

    ring = [_Seg(3, [12]), _Seg(4, [0, 8, 55]), _Seg(5, [None, 58]), _Seg(6, [], decoded=False)]
    check("commands_of reads the whole ring for a FULL or caller window (w_target -1)",
          ci.commands_of(ring) == [12, 0, 8, 55, 58] and ci.commands_of(ring, -1) == [12, 0, 8, 55, 58])
    check("commands_of for a watcher window starts at the target segment",
          ci.commands_of(ring, 4) == [0, 8, 55, 58] and ci.commands_of(ring, 5) == [58])
    check("a CMD12 tail before the NEXT1 target no longer breaks the init prefix check",
          ci.is_prefix(ci.collapse(ci.commands_of(ring, 4)), [0, 8, 55, 58])
          and not ci.is_prefix(ci.collapse(ci.commands_of(ring)), [0, 8, 55, 58]))

    class _Span(object):
        def __init__(self, start_ct, last_ct):
            self.start_ct = start_ct
            self.last_ct = last_ct

    lbl = {"clk": "320_000_000"}
    caller = {"frozen_by": "caller"}
    short_seg = [_Span(0, 5_685 * 320)]                 # a final init segment of 5,685 us at 320 MHz
    long_seg = [_Span(0, 6_603 * 320)]
    wrap_seg = [_Span(0xFFFF_FF00, (0xFFFF_FF00 + 5_685 * 320) & 0xFFFFFFFF)]
    check("a long window whose segment closed before its position is NOT RUN BY DESIGN, with the span",
          (ci.window_outlives_segment("L6200", lbl, short_seg, caller) or "").startswith(
              "window L6200: the segment it watches lasted 5685 us"))
    check("the same window over a segment that outlived its position stays a failed watcher",
          ci.window_outlives_segment("L6200", lbl, long_seg, caller) is None)
    edge_seg = [_Span(0, 6_203 * 320)]                  # 3 us past the position: the watcher's latency
    check("a segment that closed within the watcher's latency past the position is NOT RUN BY "
          "DESIGN, saying so",
          "within the watcher's %d us latency" % ci.WATCHER_LATENCY_US in (
              ci.window_outlives_segment("L6200", lbl, edge_seg, caller) or ""))
    check("a segment that closed at the end of that latency or later is a failed watcher",
          ci.window_outlives_segment("L6200", lbl, [_Span(0, (6_200 + ci.WATCHER_LATENCY_US) * 320)],
                                     caller) is None)
    check("the span is taken modulo 2^32, across a CT wrap",
          ci.window_outlives_segment("L6200", lbl, wrap_seg, caller) is not None)
    check("a HEAD/MID window or a watcher freeze is never excused",
          ci.window_outlives_segment("HEAD", lbl, short_seg, caller) is None
          and ci.window_outlives_segment("L6200", lbl, short_seg, {"frozen_by": "watcher"}) is None
          and ci.window_outlives_segment("L6200", lbl, [], caller) is None)

    # A row the table says fits, whose call outlasted the ring on a slower card.
    _meta = type("M", (), {"ring_bytes": 245_760, "sample_sysclks": 2})()
    _fits = type("D", (), {"sid": "W2-1", "fits": True})()
    _parts = type("D", (), {"sid": "W2", "fits": False})()
    _init = type("D", (), {"sid": "INIT", "fits": True})()
    lbl_int = {"clk": 320_000_000}
    wrapped_long = {"wrapped": 1, "freeze_us": 2_176, "call_us": 2_176}
    check("a fitting row whose call outlasted the ring is excused, with both spans",
          (ci.fit_outlived_ring(_fits, "FULL", wrapped_long, _meta, lbl_int) or "").startswith(
              "the call ran 2176 us to its freeze and the ring holds 1536 us at 320 MHz"))
    check("a fitting row that did not wrap, or froze within the ring's span, is not excused",
          ci.fit_outlived_ring(_fits, "FULL", dict(wrapped_long, wrapped=0), _meta, lbl_int) is None
          and ci.fit_outlived_ring(_fits, "FULL", dict(wrapped_long, freeze_us=1_500), _meta,
                                   lbl_int) is None)
    check("a freeze exactly at the ring's span is not excused; one microsecond past it is",
          ci.fit_outlived_ring(_fits, "FULL", dict(wrapped_long, freeze_us=1_536), _meta,
                               lbl_int) is None
          and ci.fit_outlived_ring(_fits, "FULL", dict(wrapped_long, freeze_us=1_537), _meta,
                                   lbl_int) is not None)
    check("FULLB is a caller window like FULL",
          ci.fit_outlived_ring(_fits, "FULLB", wrapped_long, _meta, lbl_int) is not None)
    check("a row that is not declared to fit, a watcher window, Q1, INIT and I15 are never excused",
          ci.fit_outlived_ring(_parts, "FULL", wrapped_long, _meta, lbl_int) is None
          and ci.fit_outlived_ring(_fits, "L1400", wrapped_long, _meta, lbl_int) is None
          and all(ci.fit_outlived_ring(type("D", (), {"sid": s, "fits": True})(), "FULL",
                                       wrapped_long, _meta, lbl_int) is None
                  for s in ("Q1", "INIT", "I15")))
    check("the recorder meta's clock is used before the label's",
          ci.fit_outlived_ring(_fits, "FULL", dict(wrapped_long, freeze_us=1_900),
                               type("M", (), {"ring_bytes": 245_760, "sample_sysclks": 2,
                                              "clkfreq": 250_000_000})(), lbl_int) is None)

    real = ci.DEFAULT_TABLE
    if os.path.exists(real):
        table = ci.parse_scenarios(real)
        rows = ci.expected_rows(table, oneshot=False)
        by_arm = {}
        for r in rows:
            if r.kind == "rec":
                by_arm[r.arm] = by_arm.get(r.arm, 0) + 1
        check("the real table expands to the run table's capture counts, A 48 B 48 C 28 D 28",
              (by_arm.get("A"), by_arm.get("B"), by_arm.get("C"), by_arm.get("D"))
              == (48, 48, 28, 28), str(by_arm))
        check("and C plus its extra paths to 28 (every extra row is disabled)",
              by_arm.get("C", 0) + by_arm.get("C+", 0) == 28, str(by_arm))
        check("the eight disabled or removed rows are retired, not expected",
              sorted(i for i, _ in table.retired)
              == ["RV1", "RV3", "RV4", "RV5", "RV6", "RV7-R", "RV7-W", "RV9"], str(table.retired))
        check("the run table and the rows agree", not ci.check_counts(table, rows),
              str(ci.check_counts(table, rows)))
        check("arm D's SP2 has FULL and FULLB, and its R1, W1 are arm A's definitions",
              find(rows, "D", "SP2", "FULLB", 320, 2) is not None
              and find(rows, "D", "W1", "HEAD", 320, 1) is not None)
        check("I8 is a NOT RUN BY DESIGN row from the table",
              any(r.kind == "na" and r.sid == "I8" and r.status == ci.NOT_RUN for r in rows))
        check("a hook table row's escaped pipe stays in its cell",
              any(d.sid == "S2" and "TF_READ | TF_STICKY" in d.calls
                  for d in table.arms[("6.3", False)]))

    # --- recorder rows ----------------------------------------------------------
    files = []
    files.append(write_log(tmp, "a.log", setup_line() + recorder_capture(READ, 1, "R1", "FULL", 1)
                           + recorder_capture(WRITE, 2, "W1", "HEAD", 1)))
    files.append(write_log(tmp, "b.log", setup_line()
                           + recorder_capture(READ, 3, "R1", "FULL", 2, drop_row=True)
                           + recorder_capture(WRITE, 4, "W1", "HEAD", 2, frozen_by="caller")))
    files.append(write_log(tmp, "c.log", setup_line("DEFAULT", 250)
                           + recorder_capture(READ, 1, "R1", "FULL", 1, clk=250, stack=0)
                           + recorder_capture(WRITE, 2, "R1", "FULL", 2, clk=250)
                           + recorder_capture(WRITE, 3, "W1", "HEAD", 1, clk=250, match=0)
                           + recorder_capture(WRITE, 4, "W1", "FULL", 1, clk=250, hp=6)))
    files.append(write_log(tmp, "d.log", setup_line("DEFAULT", 250) + [
        STAMP + "Cog1  * Test #7: W1 rep 2 HEAD: writeSectorRaw()\n",
        STAMP + "Cog1     -> NOT RUN: the card lacks this\n",
        STAMP + "Cog1  * Test #8: W1 rep 2 FULL: writeSectorRaw()\n",
        STAMP + "Cog1     -> NOT RUN: SETUP failed: the card did not initialise\n"]))
    rows, unmatched, problems = run_inventory(MINI_TABLE, tmp, files, oneshot=False)
    st = lambda *k: find(rows, *k)

    check("a good read capture is VALID", st("A", "R1", "FULL", 320, 1).status == ci.VALID,
          st("A", "R1", "FULL", 320, 1).reason)
    check("a good HEAD window of a write that does not fit is VALID",
          st("A", "W1", "HEAD", 320, 1).status == ci.VALID, st("A", "W1", "HEAD", 320, 1).reason)
    r = st("A", "R1", "FULL", 320, 2)
    check("a lost ring row is INVALID at the integrity check, naming the lost rows",
          r.status == ci.INVALID and r.reason.startswith("integrity:") and "lost rows" in r.reason,
          r.reason)
    r = st("A", "W1", "HEAD", 320, 2)
    check("a watcher window that degraded to FULL is INVALID at the health check",
          r.status == ci.INVALID and r.reason.startswith("health:") and "degraded" in r.reason,
          r.reason)
    r = st("B", "R1", "FULL", 250, 1)
    check("a failed health reading (cog 7 stack) is INVALID at the health check",
          r.status == ci.INVALID and r.reason.startswith("health:") and "cog7_stack=0" in r.reason,
          r.reason)
    r = st("B", "R1", "FULL", 250, 2)
    check("a write decoded where a read was expected is INVALID at the order check",
          r.status == ci.INVALID and r.reason.startswith("order:") and "[13, 24, 13]" in r.reason,
          r.reason)
    r = st("B", "W1", "HEAD", 250, 1)
    check("a read-back mismatch is INVALID at the answer check",
          r.status == ci.INVALID and r.reason.startswith("answer:") and "match=0" in r.reason,
          r.reason)
    r = st("B", "W1", "FULL", 250, 1)
    check("a half-period that is not the driver's for the clock is INVALID",
          r.status == ci.INVALID and "hp=6" in r.reason and "is 5" in r.reason, r.reason)
    r = st("A", "W1", "FULL", 320, 1)
    check("a row the table expects with no capture is MISSING, not dropped",
          r is not None and r.status == ci.MISSING, str(r and r.status))
    r = st("B", "W1", "HEAD", 250, 2)
    check("a capture the vehicle scored NOT RUN is NOT RUN BY DESIGN with its reason",
          r.status == ci.NOT_RUN and "lacks this" in r.reason, r.status + r.reason)
    r = st("B", "W1", "FULL", 250, 2)
    check("a NOT RUN from a failed setup is INVALID, a run that could not start proved nothing",
          r.status == ci.INVALID and "SETUP failed" in r.reason, r.status + r.reason)
    r = st("table", "I8", "-", None, None)
    check("a catalog row the table marks N/A is NOT RUN BY DESIGN, with the table's reason",
          r.status == ci.NOT_RUN and "SDSC" in r.reason, r.status + r.reason)

    redo = ci.recapture_list(rows)
    keys = {(g["arm"], g["scenario"], g["clock_mhz"]) for g in redo}
    check("the re-capture list is arm x scenario x clock and holds every row not VALID",
          ("B", "R1", 250) in keys and ("A", "W1", 320) in keys and ("A", "R1", 320) in keys
          and ("A", "R1", 250) not in keys, str(sorted(keys)))
    check("the re-capture list leaves out VALID and NOT RUN rows",
          not any(g["scenario"] == "I8" for g in redo))

    # --- the same row in two transcripts: a later good capture heals an earlier bad one ---
    healed = [write_log(tmp, "e1.log", setup_line() + recorder_capture(
        READ, 1, "R1", "FULL", 1, stack=0)),
        write_log(tmp, "e2.log", setup_line() + recorder_capture(READ, 1, "R1", "FULL", 1))]
    rows2, _, _ = run_inventory(TINY_TABLE, tmp, healed, oneshot=False)
    r = find(rows2, "A", "R1", "FULL", 320, 1)
    check("a re-capture in a later transcript makes the row VALID",
          r.status == ci.VALID and "2 attempts" in r.reason, r.status + r.reason)

    # --- unmatched captures are listed, never graded ---------------------------------
    odd = write_log(tmp, "f.log", setup_line() + recorder_capture(READ, 1, "R1", "FULL", 3))
    rows3, unmatched3, _ = run_inventory(TINY_TABLE, tmp, [odd], oneshot=False)
    check("a capture no row expects is listed as unmatched and changes no row",
          len(unmatched3) == 1 and "rep=3" in unmatched3[0]["what"]
          and find(rows3, "A", "R1", "FULL", 320, 3) is None)

    # --- the exit code and --json through main() ---------------------------------------
    table_path = os.path.join(tmp, "table.md")
    with open(table_path, "w") as handle:
        handle.write(TINY_TABLE)
    complete = [write_log(tmp, "g.log", setup_line() + recorder_capture(READ, 1, "R1", "FULL", 1)
                          + recorder_capture(READ, 2, "R1", "FULL", 2)),
                write_log(tmp, "h.log", setup_line("DEFAULT", 250)
                          + recorder_capture(READ, 1, "R1", "FULL", 1, clk=250)
                          + recorder_capture(READ, 2, "R1", "FULL", 2, clk=250))]
    text = io.StringIO()
    with redirect_stdout(text):
        code = ci.main(complete + ["--scenarios", table_path, "--recorder-only"])
    check("the exit code is 0 when every row is VALID or NOT RUN BY DESIGN", code == 0,
          text.getvalue()[-300:])
    check("the summary line counts each status",
          "5 expected: 4 VALID, 0 INVALID, 0 MISSING, 1 NOT RUN BY DESIGN" in text.getvalue(),
          text.getvalue()[-200:])
    text = io.StringIO()
    with redirect_stdout(text):
        code = ci.main(complete[:1] + ["--scenarios", table_path, "--recorder-only", "--json"])
    parsed = json.loads(text.getvalue())
    check("the exit code is 1 with a MISSING row, and --json carries the rows and the re-capture list",
          code == 1 and parsed["summary"]["missing"] == 2 and parsed["summary"]["valid"] == 2
          and parsed["recapture"][0]["scenario"] == "R1" and not parsed["summary"]["ok"],
          text.getvalue()[:300])
    check("a transcript directory is read in name order",
          [os.path.basename(f) for f in ci.gather_files([tmp])] == sorted(
              f for f in os.listdir(tmp) if f.endswith(".log")))
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        code = ci.main(["/no/such.log"])
    check("a missing input is a usage error, exit 2", code == 2)

    # --- one-shot rows -------------------------------------------------------------
    read_tok = "EXPORT_CAP+NEIGHBOUR_56+PROBE_STAMPED"
    write_tok = "EXPORT_CAP+NEIGHBOUR_56+WRITE_CAPTURE+PATTERN_LBA"
    shots = [
        write_log(tmp, "o1.log", oneshot_lines("read", read_tok)),
        write_log(tmp, "o2.log", oneshot_lines("read", read_tok, corrupt=True)),
        write_log(tmp, "o3.log", oneshot_lines(
            "read", read_tok + "+SD_TEST_CLK_250", clk=250,
            gates=GATES_OK.replace("G1:PASS", "G1:FAIL"))),
        write_log(tmp, "o5.log", oneshot_lines("write", write_tok,
                                               truncate_after_response=True)),
        write_log(tmp, "o6.log", oneshot_lines("write", write_tok, payload=None,
                                               truncate_after_response=True)),
        write_log(tmp, "o7.log", oneshot_lines("read", read_tok, hs_line="DECLINED, error = 0")),
        write_log(tmp, "o8.log", oneshot_lines("read", read_tok,
                                               hs_line="ACTIVE, spi kHz = 40000")),
        # The clock token a capture printed before the SD_TEST_CLK_ family is still read
        write_log(tmp, "o9.log", oneshot_lines("read", read_tok + "+SYSCLK_250", clk=250,
                                               gates=GATES_OK.replace("G5:PASS", "G5:NOTTESTED"))),
    ]
    rows4, unmatched4, _ = run_inventory(TINY_TABLE, tmp, shots, recorder=False)
    one = lambda name, clk, rep: next(r for r in rows4 if (r.sid, r.clk, r.rep) == (name, clk, rep))
    r = one("read seam", 320, 1)
    check("a good read-seam one-shot is VALID", r.status == ci.VALID, r.reason)
    r = one("read seam", 320, 2)
    check("a one-shot whose line CRC is wrong is INVALID at the digest",
          r.status == ci.INVALID and r.reason.startswith("digest:") and "CRC-16" in r.reason,
          r.reason)
    r = one("read seam", 250, 1)
    check("a one-shot with a gate FAIL is INVALID at the health check",
          r.status == ci.INVALID and "gate G1 FAIL" in r.reason, r.reason)
    r = one("read seam", 250, 2)
    check("a one-shot whose required gate was not PASS is INVALID",
          r.status == ci.INVALID and "gate G5 is NOTTESTED" in r.reason, r.reason)
    r = one("write seam", 320, 1)
    check("a good write-seam one-shot is VALID", r.status == ci.VALID, r.reason)
    r = one("write seam", 320, 2)
    check("a write whose payload is not the position stamp is INVALID at the answer",
          r.status == ci.INVALID and r.reason.startswith("answer:") and "position stamp" in r.reason,
          r.reason)
    r = one("write seam", 250, 1)
    check("a one-shot arm with no capture is MISSING", r.status == ci.MISSING, r.reason)
    r = one("read seam, high speed", 320, 1)
    check("the high-speed arm is VALID when the arm printed ACTIVE", r.status == ci.VALID, r.reason)
    r = one("read seam, high speed", 320, 2)
    check("and INVALID with 'high speed not active' when it printed DECLINED",
          r.status == ci.INVALID and "high speed not active" in r.reason, r.reason)
    check("a read capture with the high-speed line is not counted as the default read seam",
          one("read seam", 320, 1).source == "o1.log" and one("read seam", 320, 2).source == "o2.log")

    # a decode with the wrong commands: a write fed to the read-seam arm
    wrong = write_log(tmp, "o10.log", oneshot_lines("write", read_tok))
    rows5, _, _ = run_inventory(TINY_TABLE, tmp, [wrong], recorder=False)
    r = next(r for r in rows5 if (r.sid, r.clk, r.rep) == ("read seam", 320, 1))
    check("a one-shot with the wrong command order is INVALID at the order check",
          r.status == ci.INVALID and r.reason.startswith("order:") and "[24, 13]" in r.reason,
          r.reason)
    check("a one-shot arm list holds the init clocks at both clocks, and no stalled-write arm",
          {(s.name, c) for s in ci.ONE_SHOT_ARMS for c in s.clocks}
          >= {("init clocks", 320), ("init clocks", 250)}
          and not any("WRITE_STALL" in s.tokens for s in ci.ONE_SHOT_ARMS))

    # --- real one-shot logs ----------------------------------------------------------
    logs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
    real_logs = [os.path.join(logs, f) for f in sorted(os.listdir(logs))
                 if f.startswith("SD_bus_capture_261117-002")] if os.path.isdir(logs) else []
    if os.path.exists(ci.DEFAULT_TABLE) and len(real_logs) >= 16:
        rr, un, pr = ci.inventory(ci.parse_scenarios(ci.DEFAULT_TABLE), real_logs,
                                  recorder=False)
        got = {}
        for r in rr:
            got.setdefault(r.sid, set()).add(r.status)
        check("crossing-141 logs: write seam, write end and init clocks are VALID at both clocks",
              all(got.get(n) == {ci.VALID} for n in ("write seam", "write end", "init clocks")),
              str(got))
        check("crossing-141 logs: read seam and high-speed read are MISSING",
              all(got.get(n) == {ci.MISSING} for n in
                  ("read seam", "read seam, high speed")), str(got))
        check("crossing-141 logs: the four reads without PATTERN_LBA are listed as unmatched",
              len(un) == 4 and all("EXPORT_CAP+NEIGHBOUR_56" in u["what"] for u in un), str(un))


# ---------------------------------------------------------------------------
# The wire-item rows
# ---------------------------------------------------------------------------
def cmd_samples(command, arg=0, **kw):
    """One command's envelope, cut after its CS rise: the command alone, with no CMD13 after it."""
    if command == 24:
        cap = synth.synth_write(tre.small_cfg(command=command, arg=arg, **kw))
    else:
        cap = synth.synth_read(tre.small_cfg(command=command, arg=arg, **kw))
    return cap.samples[:cap.ledger["cs_rise"] + 12]


def idle_polls(n, hp=7, byte_gap=1500):
    """One CS-low envelope that clocks n bytes of $FF each way and holds no command: the init's
    CMD12 wait as the ring holds it. A byte takes 16*hp + byte_gap samples."""
    b = synth._Builder(tre.small_cfg(hp=hp, byte_gap=byte_gap))
    b.wf.set(64, "CS", 0)
    rises, _ = b.clock_run("polls", "smartpin", 64 + 120, b"\xFF" * n, b"\xFF" * n, gap=byte_gap)
    end = rises[-1] + 2 * hp + 90
    b.wf.set(end, "CS", 1)
    return b.wf.render(end + 64)


def read_samples(arg=0x100):
    """One read as the driver sends it: the CMD17 and its post-read CMD13."""
    return synth.synth_read(tre.small_cfg(command=17, arg=arg)).samples


def rline(text):
    return STAMP + "Cog1  " + text + "\n"


def wire_capture(bursts, seq, cid, arm, win, clk=320, rep=1, frozen_by="watcher", w_target=-1,
                 guard_joined=0, records=(), stack=1, hp=7, ring_blocks=2048, wrapped=0,
                 ring_dump=None, freeze_us=1000):
    """A wire-item capture as the vehicle prints it: the label, READING and HEALTH, the arm's own
    lines, then the ring. Each burst is one segment of the ring. wrapped is the reading's flag; a
    wrapped ring is dumped whole (ring_dump defaults to the ring's size then), and a burst longer
    than the ring leaves its head overwritten."""
    model = tre.RecorderModel(ring_blocks=ring_blocks)
    for samples in bursts:
        model.burst(samples, gap=2_000)
    if ring_dump is None:
        ring_dump = model.size if wrapped else model.written_prefix()
    label = ("seq=%d id=%s row=%s arm=%s clk=%d_000_000 hp=%d hp_init=400 speed=default rep=%d "
             "win=%s dt_us=0" % (seq, cid, cid, arm, clk, hp, rep, win))
    lines = model.labelled(label, ring_len=ring_dump)
    extra = [rline("REC READING seq=%d segs=%d stage=10 done=1 frozen_by=%s freeze_us=%d "
                   "call_us=900 segs_in_call=1 guard_joined=%d wrapped=%d ring_dump=%d w_target=%d"
                   % (seq, model.closed, frozen_by, freeze_us, guard_joined, wrapped, ring_dump,
                      w_target)),
             rline("REC HEALTH seq=%d guard_changed=0 table_changed=0 cog7_stack=%d guard_on=1"
                   % (seq, stack))]
    return [lines[0]] + extra + [rline(r) for r in records] + lines[2:]


def not_reached_capture(seq, cid, arm="WIRE34", rep=1, ring_dump=0, dump=False):
    label = "seq=%d id=%s row=%s arm=%s clk=320_000_000 hp=7 hp_init=400 speed=default rep=%d " \
            "win=NOT_REACHED dt_us=0" % (seq, cid, cid, arm, rep)
    lines = [rline("REC CAPTURE " + label),
             rline("REC READING seq=%d segs=0 stage=10 done=1 frozen_by=caller freeze_us=0 "
                   "call_us=0 segs_in_call=0 guard_joined=0 wrapped=0 ring_dump=%d w_target=-1"
                   % (seq, ring_dump))]
    if dump:
        model = tre.RecorderModel()
        model.burst(cmd_samples(24), gap=2_000)
        lines += model.labelled(label)[2:]
    return lines


def ro_records(seq, reads, fails=0, first=0, second=0, call_us=250, slow_read=None):
    out = ["REC RO seq=%d reads=%d fails=%d first_fail=%d second_fail=%d" % (
        seq, len(reads) if isinstance(reads, list) else reads, fails, first, second),
        "REC RO seq=%d partition=2_048 reserved=32 data=16_000" % seq]
    count = len(reads) if isinstance(reads, list) else reads
    for idx in range(1, count + 1):
        us = 1500 if idx == slow_read else call_us
        status = -3 if idx in (first, second) else 0
        out.append("REC RO seq=%d read=%d sector=%d status=%d call_us=%d head=0000 sig=AA55"
                   % (seq, idx, idx, status, us))
    return out


def fi_records(seq):
    return ["REC INIT seq=%d cmd12_r1=FF cmd0_tries=2 cmd0_r1s=FFFF_013F cmd0_last=01 cmd12_us=2_900 "
            "probe=0000_0000" % seq]


def fil_records(seq, polls, armed=64, ran=1):
    hexed = "".join("%02X" % b for b in polls)
    return fi_records(seq) + [
        "REC INIT WAIT seq=%d armed=%d ran=%d read=%d late=0" % (seq, armed, ran, len(polls)),
        "REC INIT LOG seq=%d n=%d bytes=%s" % (seq, len(polls), hexed)]


RB_POS = (6656, 5120, 5632, 1024, 1536, 7168, 7680, 8192)


def readback_lines(cls="pattern", status=0, positions=RB_POS, cid=True, bytes_lines=True):
    out = ["REC READBACK sector=62_333_920 status=%d crc16=ABCD class=%s seq=1" % (status, cls)]
    if cls == "pattern":
        out += ["REC READBACK if-position=%d nonce=%08X" % (p, 0x6393_91D8 + i)
                for i, p in enumerate(positions)]
    if bytes_lines:
        out += ["REC READBACK bytes 0-7: 01 02 03 04 05 06 07 08",
                "REC READBACK bytes 8-15: 01 02 03 04 05 06 07 08"]
    if cid:
        out += ["REC CID bytes 0-7: 03 53 44 53 4C 31 36 38",
                "REC CID bytes 8-15: 01 02 03 04 05 06 07 08"]
    return [rline(t) for t in out]


def _wire(tmp):
    if not os.path.exists(ci.DEFAULT_TABLE):
        return
    table = ci.parse_scenarios(ci.DEFAULT_TABLE)
    log_no = [0]

    def graded(arm_setup, captures, extra_before=(), **kw):
        """Rows after one transcript: the setup line, any lines ahead of the captures, the captures."""
        log_no[0] += 1
        lines = list(arm_setup) + list(extra_before)
        for cap in captures:
            lines += cap
        path = write_log(tmp, "wire%d.log" % log_no[0], lines)
        rows, unmatched, _ = ci.inventory(table, [path], oneshot=False, **kw)
        return rows, unmatched

    def row_of(rows, arm, sid, win, clk=320):
        return find(rows, arm, sid, win, clk, 1)

    # --- the table defines every wire row, and each has a rule and a reading --------------------
    ids = {}
    for _, vlabel, clk, section in ci.WIRE_ARMS:
        for d in table.arms[(section, False)]:
            ids[d.sid] = (vlabel, clk, d.windows, d.reading)
    check("the table defines FI, FIL, the six RO passes, FP, W0, W1, W2 and W2b",
          set(ids) == {"FI", "FIL", "RO-A1a", "RO-A1b", "RO-A2", "RO-C", "RO-D", "RO-A2H", "FP",
                       "W0", "W1", "W2", "W2b"}, str(sorted(ids)))
    check("every wire row has a grading rule and every rule has a row",
          set(ids) == set(ci.WIRE_RULES))
    check("each wire row's windows are the ones its vehicle prints",
          {k: v[2] for k, v in ids.items()} == {
              "FI": ["NEXT1"], "FIL": ["FLUSH"], "RO-A1a": ["FULL"], "RO-A1b": ["FULL"],
              "RO-A2": ["FULL"], "RO-C": ["FULL"], "RO-D": ["FULL"], "RO-A2H": ["HEAD"],
              "FP": ["DIAG"], "W0": ["TIME"], "W1": ["FULL"], "W2": ["TIME"], "W2b": ["FULL"]},
          str({k: v[2] for k, v in ids.items()}))
    check("each wire row carries a reading that cites the design's section or its hypotheses",
          all(("§" in v[3] or re.search(r"\bH[0-9-]", v[3])) for v in ids.values()),
          str([k for k, v in ids.items() if not v[3]]))
    lines_ids = {d.sid for d in table.arms[(ci.LINES_SECTION, False)]}
    check("the table defines the read-back (RB) and the read-order one-shot (OS)",
          lines_ids == {"RB", "OS"}, str(lines_ids))
    check("the read-order one-shot is an arm of the one-shot list, expected only when present",
          any(s.name == ci.OS_NAME and s.optional and s.commands is None for s in ci.ONE_SHOT_ARMS))

    # --- a transcript with no wire-item capture expects none of their rows ----------------------
    plain = write_log(tmp, "wire_plain.log", setup_line() + recorder_capture(READ, 1, "R1", "FULL", 1))
    rows0, _, _ = ci.inventory(table, [plain])
    check("with no wire-item capture in the transcripts no wire-item row is expected",
          not any(r.arm in ("FI", "RO", "FP", "W34", "READBACK") or r.sid == ci.OS_NAME
                  for r in rows0))
    rows1, _, _ = ci.inventory(table, [plain], expect_groups=["FI", "W1"])
    check("--expect-arms names a group to expect with no capture: its rows are MISSING",
          row_of(rows1, "FI", "FI", "NEXT1", 200).status == ci.MISSING
          and row_of(rows1, "W34", "W1", "FULL").status == ci.MISSING
          and row_of(rows1, "FP", "FP", "DIAG") is None)
    rows2, _, _ = ci.inventory(table, [plain], expect_groups=["all"])
    check("--expect-arms all expects every wire-item row: 13 recorder rows, RB and OS's two",
          len([r for r in rows2 if r.arm in ("FI", "RO", "FP", "W34")]) == 13
          and any(r.kind == "lines" for r in rows2)
          and len([r for r in rows2 if r.sid == ci.OS_NAME]) == 2)
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        code = ci.main([plain, "--expect-arms", "NOPE"])
    check("an unknown group to --expect-arms is a usage error, exit 2", code == 2)

    # --- FI -------------------------------------------------------------------------------------
    fi_setup = setup_line("FI", 200)
    good = wire_capture([cmd_samples(12), cmd_samples(0)], 1, "FI", "FI", "NEXT1", clk=200,
                        records=fi_records(1))
    rows, un = graded(fi_setup, [good])
    r = row_of(rows, "FI", "FI", "NEXT1", 200)
    check("FI: the CMD12 frame then CMD0's is VALID, with its replies in the reason, and its hp is not checked",
          r.status == ci.VALID and "CMD0 tries 2" in r.reason and not un, r.reason)
    rows, _ = graded(fi_setup, [wire_capture([cmd_samples(0)], 1, "FI", "FI", "NEXT1", clk=200,
                                             records=fi_records(1))])
    r = row_of(rows, "FI", "FI", "NEXT1", 200)
    check("FI: a ring without the CMD12 frame is INVALID, incomplete",
          r.status == ci.INVALID and r.reason.startswith("order:") and "incomplete" in r.reason,
          r.reason)
    rows, _ = graded(fi_setup, [wire_capture([cmd_samples(12)], 1, "FI", "FI", "NEXT1", clk=200,
                                             records=fi_records(1))])
    r = row_of(rows, "FI", "FI", "NEXT1", 200)
    check("FI: a ring that holds the CMD12 frame and no CMD0 is INVALID",
          r.status == ci.INVALID and "CMD0's frame is missing" in r.reason, r.reason)
    rows, _ = graded(fi_setup, [wire_capture([cmd_samples(12), cmd_samples(0)], 1, "FI", "FI",
                                             "NEXT1", clk=200)])
    r = row_of(rows, "FI", "FI", "NEXT1", 200)
    check("FI: no REC INIT line is INVALID at the answer",
          r.status == ci.INVALID and r.reason.startswith("answer:") and "REC INIT" in r.reason,
          r.reason)
    rows, _ = graded(fi_setup, [wire_capture([cmd_samples(12), cmd_samples(0)], 1, "FI", "FI",
                                             "NEXT1", clk=200, frozen_by="caller",
                                             records=fi_records(1))])
    r = row_of(rows, "FI", "FI", "NEXT1", 200)
    check("FI: a window the suite cog froze is INVALID at the health check",
          r.status == ci.INVALID and r.reason.startswith("health:"), r.reason)

    # --- FI_LATE ---------------------------------------------------------------------------------
    flush = lambda polls, **kw: wire_capture([cmd_samples(12)], 1, "FIL", "FI", "FLUSH", clk=200,
                                             w_target=0, records=fil_records(1, polls, **kw))
    rows, _ = graded(fi_setup, [flush([0xFF] * 19 + [0x00])])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: a reply at poll 20 with the frame present is VALID, says the late-R1 risk is "
          "real, and is flagged a finding",
          r.status == ci.VALID and r.finding and "a reply at poll 20 ($00)" in r.reason
          and "risk is real" in r.reason, r.reason)
    found_valid = ci.findings_list(rows)
    check("FI_LATE: the VALID late-reply row is listed as a finding and is not on the re-capture list",
          [(f["scenario"], f["status"]) for f in found_valid] == [("FIL", ci.VALID)]
          and not any(g["scenario"] == "FIL" for g in ci.recapture_list(rows)),
          str(found_valid))
    text_valid = ci.render(rows, [], [], ci.recapture_list(rows), found_valid)
    check("FI_LATE: the report lists the VALID late-reply row under 'Findings (not re-captures)'",
          "Findings (not re-captures):" in text_valid
          and "poll 20" in text_valid.split("Findings")[1], text_valid[-400:])
    valid_log = write_log(tmp, "fil_late_valid.log", fi_setup + flush([0xFF] * 19 + [0x00]))
    out_valid = io.StringIO()
    with redirect_stdout(out_valid):
        code_valid = ci.main([valid_log, "--expect-arms", "FIL"])
    check("FI_LATE: a log whose only FIL capture is VALID with a late reply exits 1 and prints the "
          "finding",
          code_valid == 1 and "Findings (not re-captures):" in out_valid.getvalue()
          and "re-capture (arm x scenario x clock):" not in out_valid.getvalue(),
          out_valid.getvalue()[-400:])
    ok_log = write_log(tmp, "fil_ok.log", fi_setup + flush([0xFF] * 64))
    out_ok = io.StringIO()
    with redirect_stdout(out_ok):
        code_ok = ci.main([ok_log, "--expect-arms", "FIL"])
    check("FI_LATE: a log whose only FIL capture shows no late reply exits 0 and lists no finding",
          code_ok == 0 and "Findings" not in out_ok.getvalue(), out_ok.getvalue()[-400:])
    rows, _ = graded(fi_setup, [flush([0xFF] * 64)])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: 64 polls of $FF is VALID and names no late reply",
          r.status == ci.VALID and "no reply in the 64 bytes the wait read (armed for 64)" in r.reason
          and "poll 18" not in r.reason, r.reason)
    rows, _ = graded(fi_setup, [flush([0xFF] * 10)])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: a wait that ended before byte 18 never says 'no reply at poll 18'",
          r.status == ci.VALID and "no reply in the 10 bytes the wait read (armed for 64)" in r.reason
          and "poll 18" not in r.reason, r.reason)
    rows, _ = graded(fi_setup, [flush([0xFF] * 4 + [0x01] + [0xFF] * 3)])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: an early reply is named by its byte, not as a missing late one",
          r.status == ci.VALID and "a reply at byte 5 ($01), before byte 18" in r.reason
          and "no reply" not in r.reason, r.reason)
    rows, _ = graded(fi_setup, [flush([0xFF] * 5 + [0x01])])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: a reply inside the usual 17 bytes is VALID and not late",
          r.status == ci.VALID and "risk is real" not in r.reason, r.reason)
    rows, _ = graded(fi_setup, [flush([0xFF] * 10, armed=12)])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: a wait armed for another bound than 64 or 48 is INVALID",
          r.status == ci.INVALID and "armed for 12" in r.reason, r.reason)
    rows, _ = graded(fi_setup, [flush([0xFF] * 10, ran=0)])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: an armed wait that did not run is INVALID",
          r.status == ci.INVALID and "did not run" in r.reason, r.reason)
    rows, _ = graded(fi_setup, [wire_capture([cmd_samples(12), cmd_samples(0)], 1, "FIL", "FI",
                                             "FLUSH", clk=200, w_target=0,
                                             records=fil_records(1, [0xFF] * 10))])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: a flush segment that holds more than the CMD12 is INVALID at the order check",
          r.status == ci.INVALID and r.reason.startswith("order:") and "[12, 0]" in r.reason,
          r.reason)

    # --- RO --------------------------------------------------------------------------------------
    ro_setup = setup_line("RO", 320)
    reads3 = [read_samples(1), read_samples(2), read_samples(3)]
    ro = lambda cid, bursts, recs, **kw: wire_capture(bursts, kw.pop("seq", 1), cid, "RO",
                                                      kw.pop("win", "FULL"), frozen_by=kw.pop(
                                                          "frozen_by", "caller"), records=recs, **kw)
    rows, _ = graded(ro_setup, [ro("RO-A1a", [GUARD] + reads3, ro_records(1, 3), guard_joined=1)])
    r = row_of(rows, "RO", "RO-A1a", "FULL")
    check("RO-A1a: the guard and three reads is VALID, with the pass's counts in the reason",
          r.status == ci.VALID and "reads 3, fails 0" in r.reason, r.reason)
    rows, _ = graded(ro_setup, [ro("RO-A1a", [GUARD] + reads3[:2], ro_records(1, 3), guard_joined=1)])
    r = row_of(rows, "RO", "RO-A1a", "FULL")
    check("RO-A1a: a ring short of the CMD17 frames its last three reads need is INVALID",
          r.status == ci.INVALID and "2 decoded CMD17" in r.reason and "need 3" in r.reason, r.reason)
    rows, _ = graded(ro_setup, [ro("RO-A1a", [GUARD] + reads3, ro_records(1, 2), guard_joined=1)])
    r = row_of(rows, "RO", "RO-A1a", "FULL")
    check("RO-A1a: a pass that made two reads, not three, is INVALID at the answer",
          r.status == ci.INVALID and r.reason.startswith("answer:") and "not its 3" in r.reason,
          r.reason)
    rows, _ = graded(ro_setup, [ro("RO-A1a", [GUARD] + reads3, ro_records(1, 3), guard_joined=0)])
    r = row_of(rows, "RO", "RO-A1a", "FULL")
    check("RO-A1a: a call that did not begin in the guard's segment is INVALID",
          r.status == ci.INVALID and r.reason.startswith("health:"), r.reason)
    rows, _ = graded(ro_setup, [ro("RO-C", reads3, ro_records(1, 3, fails=2, first=2, second=3),
                                   guard_joined=0)])
    r = row_of(rows, "RO", "RO-C", "FULL")
    check("RO-C: no guard CMD13 is expected, and a pass ends at its second failing read",
          r.status == ci.VALID, r.reason)
    rows, _ = graded(ro_setup, [ro("RO-A1b", [GUARD] + reads3 + reads3, ro_records(1, 6),
                                   guard_joined=1)])
    check("RO-A1b: six reads is VALID",
          row_of(rows, "RO", "RO-A1b", "FULL").status == ci.VALID,
          row_of(rows, "RO", "RO-A1b", "FULL").reason)
    a2 = lambda recs, extra=(), bursts=None: ro("RO-A2", bursts or [GUARD] + reads3, list(recs) + list(
        extra), guard_joined=1)
    a2recs = ro_records(1, 4, fails=2, first=3, second=4)
    rows, _ = graded(ro_setup, [a2(a2recs, ["RO FIRST-FAIL index=3"])])
    r = row_of(rows, "RO", "RO-A2", "FULL")
    check("RO-A2: a pass to its second failing read with RO FIRST-FAIL agreeing is VALID",
          r.status == ci.VALID and "first failing read 3, second 4" in r.reason, r.reason)
    rows, _ = graded(ro_setup, [a2(a2recs, ["RO FIRST-FAIL index=none"])])
    r = row_of(rows, "RO", "RO-A2", "FULL")
    check("RO-A2: a RO FIRST-FAIL line that disagrees with the pass is INVALID",
          r.status == ci.INVALID and "RO FIRST-FAIL says none" in r.reason, r.reason)
    rows, _ = graded(ro_setup, [a2(a2recs)])
    r = row_of(rows, "RO", "RO-A2", "FULL")
    check("RO-A2: no RO FIRST-FAIL line is INVALID",
          r.status == ci.INVALID and "no 'RO FIRST-FAIL" in r.reason, r.reason)
    slow = ro_records(1, 4, fails=2, first=3, second=4, slow_read=4)
    rows, _ = graded(ro_setup, [a2(slow, ["RO FIRST-FAIL index=3"], bursts=[GUARD, reads3[0]])])
    r = row_of(rows, "RO", "RO-A2", "FULL")
    check("RO-A2: a failing read slower than 1.0 ms is held in its last ring, so its CMD17 may be out",
          r.status == ci.VALID, r.reason)
    check("RO-A2H is MISSING when A2's second failing read was slow and no A2H capture came",
          row_of(rows, "RO", "RO-A2H", "HEAD").status == ci.MISSING)
    rows, _ = graded(ro_setup, [a2(a2recs, ["RO FIRST-FAIL index=3"])])
    r = row_of(rows, "RO", "RO-A2H", "HEAD")
    check("RO-A2H is NOT RUN BY DESIGN when A2's second failing read was not slow",
          r.status == ci.NOT_RUN and "did not run longer" in r.reason, r.status + r.reason)
    a2h_not_run = [STAMP + "Cog1  * Test #9: RO-A2H rep 1 HEAD: readSectorRaw()\n",
                   STAMP + "Cog1     -> NOT RUN: A2's second failing read was not slow\n"]
    rows, _ = graded(ro_setup, [a2(a2recs, ["RO FIRST-FAIL index=3"]), a2h_not_run])
    r = row_of(rows, "RO", "RO-A2H", "HEAD")
    check("RO-A2H: the vehicle's NOT RUN is NOT RUN BY DESIGN when A2's second failing read was not slow",
          r.status == ci.NOT_RUN and "vehicle marked it NOT RUN" in r.reason, r.status + r.reason)
    rows, _ = graded(ro_setup, [a2(slow, ["RO FIRST-FAIL index=3"], bursts=[GUARD, reads3[0]]),
                                a2h_not_run])
    r = row_of(rows, "RO", "RO-A2H", "HEAD")
    check("RO-A2H: the vehicle's NOT RUN is INVALID when A2's second failing read was slow",
          r.status == ci.INVALID and "vehicle marked A2H NOT RUN" in r.reason, r.status + r.reason)
    h = ro("RO-A2H", [cmd_samples(17)], ro_records(2, 4, fails=2, first=3, second=4, slow_read=4),
           win="HEAD", frozen_by="watcher", seq=2, guard_joined=1)
    rows, _ = graded(ro_setup, [a2(slow, ["RO FIRST-FAIL index=3"], bursts=[GUARD, reads3[0]]), h])
    r = row_of(rows, "RO", "RO-A2H", "HEAD")
    check("RO-A2H: the front of the slow read, frozen by the watcher, is VALID",
          r.status == ci.VALID, r.reason)
    full = [ro(cid, [GUARD] + reads3, ro_records(i + 1, 3), guard_joined=1, seq=i + 1)
            for i, cid in enumerate(("RO-A1a",))]
    full += [ro("RO-A1b", [GUARD] + reads3 + reads3, ro_records(2, 6), guard_joined=1, seq=2),
             a2(a2recs, ["RO FIRST-FAIL index=3"]),
             ro("RO-C", reads3, ro_records(4, 3, fails=2, first=2, second=3), guard_joined=0, seq=4),
             ro("RO-D", [GUARD] + reads3, ro_records(5, 3, fails=2, first=2, second=3),
                guard_joined=1, seq=5)]
    full[2] = ro("RO-A2", [GUARD] + reads3, ro_records(3, 4, fails=2, first=3, second=4) +
                 ["RO FIRST-FAIL index=3"], guard_joined=1, seq=3)
    rows, un = graded(ro_setup, full)
    ro_rows = [r for r in rows if r.arm == "RO"]
    check("a whole RO session is five VALID passes and a NOT RUN A2H, and nothing is unmatched",
          sorted(r.status for r in ro_rows) == sorted([ci.VALID] * 5 + [ci.NOT_RUN]) and not un,
          str([(r.sid, r.status) for r in ro_rows]))
    check("and no other wire-item group is expected",
          not any(r.arm in ("FI", "FP", "W34") for r in rows))

    # --- FP --------------------------------------------------------------------------------------
    fp_setup = setup_line("FP", 320)
    fp_rec = lambda stamped=1, sector=8195: [
        "REC FP seq=1 format_ok=0 stamped=%d probe1_sector=%d stamp_us=412 probes_proven=0"
        % (stamped, sector)]
    fp = lambda bursts, **kw: wire_capture(bursts, 1, "FP", "FP", "DIAG", **kw)
    rows, _ = graded(fp_setup, [fp([cmd_samples(24, 3), cmd_samples(24, 8195)], records=fp_rec())])
    r = row_of(rows, "FP", "FP", "DIAG")
    check("FP: a CMD24 whose argument is the probe sector is VALID, and the format result is noted",
          r.status == ci.VALID and "format_ok 0" in r.reason, r.reason)
    rows, _ = graded(fp_setup, [fp([cmd_samples(24, 8195 * 512)], records=fp_rec())])
    check("FP: the byte argument of a byte-addressed card is VALID",
          row_of(rows, "FP", "FP", "DIAG").status == ci.VALID)
    rows, _ = graded(fp_setup, [fp([cmd_samples(24, 3)], records=fp_rec())])
    r = row_of(rows, "FP", "FP", "DIAG")
    check("FP: no CMD24 with the probe's argument is INVALID at the order check",
          r.status == ci.INVALID and r.reason.startswith("order:") and "8195" in r.reason, r.reason)
    rows, _ = graded(fp_setup, [fp([cmd_samples(24, 8195)], records=fp_rec(stamped=0))])
    r = row_of(rows, "FP", "FP", "DIAG")
    check("FP: a REC FP line that was never stamped is INVALID at the answer",
          r.status == ci.INVALID and r.reason.startswith("answer:") and "stamped=0" in r.reason,
          r.reason)
    rows, _ = graded(fp_setup, [fp([cmd_samples(24, 8195)], records=fp_rec(), hp=0)])
    check("FP: its label's hp is not checked against the clock (the call set it)",
          row_of(rows, "FP", "FP", "DIAG").status == ci.VALID)

    # --- FP at 300 MHz: rows of their own, the group FP300 ----------------------------------------
    fp300_setup = setup_line("FP", 300)
    # The format probe runs on the dummy-CRC Cloudisk case, whose label shows hp 7 at every clock
    # (a CRC-checking card would show 6 at 300 MHz); wire_capture's hp=7 is that label, and the
    # FP rule does not check hp against the clock either way.
    fp3 = lambda bursts, **kw: wire_capture(bursts, 1, "FP", "FP", "DIAG", clk=300, hp=7, **kw)
    cap300 = fp3([cmd_samples(24, 3), cmd_samples(24, 8195)], records=fp_rec())
    rows, un = graded(fp300_setup, [cap300])
    r = row_of(rows, "FP300", "FP", "DIAG", 300)
    check("FP300: a 300 MHz FP capture with no --expect-arms grades VALID in its own row, and is "
          "neither unmatched nor a clock mismatch",
          r is not None and r.status == ci.VALID and not un
          and row_of(rows, "FP", "FP", "DIAG", 320) is None, "%s %s" % (r and r.reason, un))
    rows, un = graded(fp300_setup, [cap300], expect_groups=["FP300"])
    check("FP300: --expect-arms FP300 grades exactly that one row, VALID",
          [(x.arm, x.clk, x.status) for x in rows] == [("FP300", 300, ci.VALID)] and not un,
          str([(x.arm, x.clk, x.status) for x in rows]))
    rows, un = graded(fp300_setup, [cap300], expect_groups=["FP"])
    r = row_of(rows, "FP", "FP", "DIAG", 320)
    check("FP: --expect-arms FP does not take a 300 MHz capture: the 320 MHz row is MISSING and "
          "the capture is listed, not graded",
          r is not None and r.status == ci.MISSING and len(rows) == 1
          and any(u.get("group") == "FP300" for u in un), str(un))
    rows, un = graded(fp_setup, [fp([cmd_samples(24, 8195)], records=fp_rec())],
                      expect_groups=["FP300"])
    check("FP300: a 320 MHz capture leaves the 300 MHz row MISSING and the 320 MHz row ungraded",
          [(x.arm, x.status) for x in rows] == [("FP300", ci.MISSING)]
          and any(u.get("group") == "FP" for u in un), str(un))
    rows, un = graded(fp_setup, [fp([cmd_samples(24, 8195)], records=fp_rec())])
    check("FP: a 320 MHz capture is unchanged: one VALID row, no FP300 row",
          [(x.arm, x.clk, x.status) for x in rows if x.arm.startswith("FP")] ==
          [("FP", 320, ci.VALID)] and not un)
    rows2, _, _ = ci.inventory(table, [plain], expect_groups=["all"])
    check("--expect-arms all does not take FP300", not any(x.arm == "FP300" for x in rows2))
    check("FP300 and HS are named groups", {"FP300", "HS"} <= set(ci.NAMED_GROUPS)
          and ci.parse_expect_arms("fp300, hs") == (["FP300", "HS"], []))

    # --- arm D alone: the group HS --------------------------------------------------------------
    hs_log = write_log(tmp, "hs_alone.log", setup_line("HS", 320) +
                       recorder_capture(READ, 1, "R1", "FULL", 1, arm="HS"))
    rows, _, _ = ci.inventory(table, [hs_log], expect_groups=["HS"])
    r1 = find(rows, "D", "R1", "FULL", 320, 1)
    check("HS: --expect-arms HS grades arm D's rows alone: every row is arm D, the captured one "
          "has a status of its own and the rest are MISSING",
          rows and all(x.arm == "D" for x in rows) and r1 is not None and r1.status != ci.MISSING
          and sum(1 for x in rows if x.status == ci.MISSING) == len(rows) - 1,
          str([(x.arm, x.sid, x.status) for x in rows if x.arm != "D"]))
    rows_b, _, _ = ci.inventory(table, [hs_log], expect_groups=["base"])
    check("HS: base still holds arm D beside the other recorder arms",
          any(x.arm == "D" for x in rows_b) and any(x.arm == "A" for x in rows_b))
    rows_h, _, _ = ci.inventory(table, [hs_log], expect_groups=["HS", "base"])
    check("HS: naming HS and base together does not repeat arm D's rows",
          len(rows_h) == len(rows_b))
    check("HS: an inventory with HS rows is not reported as a group without rows",
          ci.groups_without_rows(["HS"], rows) == [] and ci.groups_without_rows(["HS"], [
              x for x in rows if x.arm != "D"]) == ["HS"])

    # --- --expect-arms through inventory() and main(): the unions and the named groups -------------
    def cli_json(log, *opts):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = ci.main([log, "--json", "--recorder-only"] + list(opts))
        return code, (json.loads(out.getvalue()) if out.getvalue().strip() else None)

    fp300_log = write_log(tmp, "fp300_cli.log", fp300_setup + cap300)
    rows_u, _, _ = ci.inventory(table, [fp300_log], oneshot=False,
                                expect_groups=["all", "FP300"])
    check("--expect-arms all,FP300: the FP300 row is graded beside every row of all, and is VALID",
          any(x.arm == "FP300" and x.status == ci.VALID for x in rows_u)
          and any(x.arm == "FP" for x in rows_u) and any(x.arm == "A" for x in rows_u),
          str(sorted({x.arm for x in rows_u})))
    rows_u2, _, _ = ci.inventory(table, [fp300_log], oneshot=False, expect_groups=["FP300", "all"])
    check("--expect-arms FP300,all grades the same rows as all,FP300",
          [x.key() for x in rows_u2] == [x.key() for x in rows_u])
    code, parsed = cli_json(fp300_log, "--expect-arms", "all,FP300")
    check("main: --expect-arms all,FP300 does not exit 2 and reports the FP300 row VALID",
          code == 1 and parsed is not None and any(
              x["arm"] == "FP300" and x["status"] == ci.VALID for x in parsed["rows"]), str(code))
    code, parsed = cli_json(fp300_log, "--expect-arms", "FP300")
    check("main: --expect-arms FP300 exits 0 with that one row",
          code == 0 and [x["arm"] for x in parsed["rows"]] == ["FP300"], str(code))
    code, parsed = cli_json(fp300_log, "--expect-arms", "all")
    check("main: --expect-arms all leaves FP300 out of the grade",
          parsed is not None and not any(x["arm"] == "FP300" for x in parsed["rows"]), str(code))
    code, parsed = cli_json(hs_log, "--expect-arms", "HS")
    check("main: --expect-arms HS grades arm D's rows alone",
          code == 1 and parsed["rows"] and all(x["arm"] == "D" for x in parsed["rows"]), str(code))

    # --- a "REC FP NOT RUN" line goes to the row of the clock it names ------------------------------
    nr_text = "the recorder or the watcher did not start, so the card is not formatted unrecorded"
    rows, un = graded(setup_line("FP", 300), [], extra_before=[rline(
        "REC FP NOT RUN clk=300_000_000: " + nr_text)])
    r = row_of(rows, "FP300", "FP", "DIAG", 300)
    check("a 300 MHz 'REC FP NOT RUN' marks the FP300 row MISSING with the vehicle's words, and "
          "the 320 MHz row is not expected",
          r is not None and r.status == ci.MISSING and nr_text in r.reason
          and "clk=" not in r.reason and row_of(rows, "FP", "FP", "DIAG") is None, str(rows and r))
    rows, un = graded(setup_line("FP", 320), [], extra_before=[rline(
        "REC FP NOT RUN clk=320_000_000: " + nr_text)])
    r = row_of(rows, "FP", "FP", "DIAG")
    check("a 320 MHz 'REC FP NOT RUN' marks the FP row alone",
          r is not None and r.status == ci.MISSING and nr_text in r.reason
          and row_of(rows, "FP300", "FP", "DIAG", 300) is None, str(r))
    rows, un = graded(setup_line("FP", 320), [], extra_before=[rline("REC FP NOT RUN: " + nr_text)])
    r = row_of(rows, "FP", "FP", "DIAG")
    check("an older 'REC FP NOT RUN' line with no clock marks the FP row alone, as it did",
          r is not None and r.status == ci.MISSING and nr_text in r.reason
          and row_of(rows, "FP300", "FP", "DIAG", 300) is None, str(r))
    rows, un = graded(setup_line("FP", 300), [], extra_before=[rline(
        "REC FP NOT RUN clk=301_000_000: " + nr_text)], expect_groups=["FP"])
    check("a 'REC FP NOT RUN' at a clock no row has is listed unmatched naming the clock, and "
          "marks no row",
          any("301 MHz" in u["what"] for u in un) and row_of(rows, "FP", "FP", "DIAG").status ==
          ci.MISSING and nr_text not in row_of(rows, "FP", "FP", "DIAG").reason, str(un))

    # --- a format-probe capture at a clock that matches no row names the clock -----------------------
    cap301 = wire_capture([cmd_samples(24, 8195)], 1, "FP", "FP", "DIAG", clk=301, hp=7,
                          records=fp_rec())
    rows, un = graded(setup_line("FP", 301), [cap301], expect_groups=["FP"])
    check("an FP capture at 301 MHz is listed unmatched with its clock named, and leaves only the "
          "320 MHz row MISSING",
          [(x.arm, x.status) for x in rows] == [("FP", ci.MISSING)]
          and any("301 MHz" in u["why"] for u in un), str(un))

    # --- the re-capture list names the build of a missing FP300 row ----------------------------------
    rows, _ = graded(setup_line("FP", 300), [], expect_groups=["FP300"])
    redo = ci.recapture_list(rows)
    check("a MISSING FP300 row's re-capture hint includes -D SD_TEST_CLK_300, and an FP row's "
          "carries none",
          len(redo) == 1 and "-D SD_TEST_CLK_300" in redo[0].get("build", "")
          and "build" not in ci.recapture_list(graded(setup_line("FP", 320), [],
                                                      expect_groups=["FP"])[0])[0], str(redo))

    # --- the suite's recording build -------------------------------------------------------------
    w_setup = setup_line("WIRE34", 320)
    w = lambda cid, win, bursts, **kw: wire_capture(bursts, 1, cid, "WIRE34", win, **kw)
    rows, un = graded(w_setup, [w("W0", "TIME", [cmd_samples(24, 9), cmd_samples(24, 9)])])
    check("W0: a CMD24 frame in the ring, frozen by the watcher, is VALID",
          row_of(rows, "W34", "W0", "TIME").status == ci.VALID and not un,
          row_of(rows, "W34", "W0", "TIME").reason)
    rows, _ = graded(w_setup, [w("W0", "TIME", [cmd_samples(24, 9)], frozen_by="caller")])
    r = row_of(rows, "W34", "W0", "TIME")
    check("W0: a window the suite cog froze (it had not come) is VALID and says the ring holds the whole call",
          r.status == ci.VALID and "whole call" in r.reason, r.reason)
    rows, _ = graded(w_setup, [w("W0", "TIME", [cmd_samples(17, 9)])])
    r = row_of(rows, "W34", "W0", "TIME")
    check("W0: a ring with no CMD24 frame is INVALID, incomplete",
          r.status == ci.INVALID and "no CMD24" in r.reason, r.reason)
    rows, _ = graded(w_setup, [w("W1", "FULL", [read_samples(7), read_samples(7)], frozen_by="caller")])
    check("W1: two CMD17 frames with one argument is VALID",
          row_of(rows, "W34", "W1", "FULL").status == ci.VALID,
          row_of(rows, "W34", "W1", "FULL").reason)
    rows, _ = graded(w_setup, [w("W1", "FULL", [read_samples(7), read_samples(8)], frozen_by="caller")])
    r = row_of(rows, "W34", "W1", "FULL")
    check("W1: two reads of different sectors are INVALID, incomplete",
          r.status == ci.INVALID and "one argument" in r.reason, r.reason)
    rows, _ = graded(w_setup, [w("W1", "FULL", [read_samples(7)], frozen_by="caller")])
    check("W1: one read is INVALID",
          row_of(rows, "W34", "W1", "FULL").status == ci.INVALID)
    rows, _ = graded(w_setup, [w("W1", "FULL", [read_samples(7), read_samples(7)])])
    r = row_of(rows, "W34", "W1", "FULL")
    check("W1: a watcher freeze of a window the suite cog owns is INVALID at the health check",
          r.status == ci.INVALID and r.reason.startswith("health:"), r.reason)
    soft = [rline("[wire34] seq=1 read after -1, no-answer 0, CMD12 stops 1")]
    w2 = lambda bursts, **kw: w("W2", "TIME", bursts, **kw)
    rows, _ = graded(w_setup, [w2([cmd_samples(12), read_samples(7)])], extra_before=soft)
    r = row_of(rows, "W34", "W2", "TIME")
    check("W2: the CMD12 frame, a CMD17 after it and the software line is VALID, with the line's values",
          r.status == ci.VALID and "read after -1, no-answer 0, CMD12 stops 1" in r.reason, r.reason)
    rows, _ = graded(w_setup, [w2([cmd_samples(12), read_samples(7)])])
    r = row_of(rows, "W34", "W2", "TIME")
    check("W2: no software line is INVALID at the answer",
          r.status == ci.INVALID and r.reason.startswith("answer:") and "[wire34]" in r.reason,
          r.reason)
    rows, _ = graded(w_setup, [w2([read_samples(7)])], extra_before=soft)
    r = row_of(rows, "W34", "W2", "TIME")
    check("W2: only the read after held is VALID and says it is partial, with W2b next",
          r.status == ci.VALID and "partial" in r.reason and "W2b" in r.reason, r.reason)
    rows, _ = graded(w_setup, [w2([cmd_samples(12)])], extra_before=soft)
    r = row_of(rows, "W34", "W2", "TIME")
    check("W2: the CMD12 frame with no CMD17 after it is INVALID",
          r.status == ci.INVALID and "no CMD17 follows" in r.reason, r.reason)
    rows, _ = graded(w_setup, [w2([cmd_samples(13)])], extra_before=soft)
    check("W2: neither the CMD12 frame nor a CMD17 is INVALID",
          row_of(rows, "W34", "W2", "TIME").status == ci.INVALID)
    rows, _ = graded(w_setup, [w("W2b", "FULL", [cmd_samples(12)], frozen_by="caller")])
    check("W2b: the CMD12 frame, frozen by the suite cog, is VALID",
          row_of(rows, "W34", "W2b", "FULL").status == ci.VALID,
          row_of(rows, "W34", "W2b", "FULL").reason)
    rows, _ = graded(w_setup, [w("W2b", "FULL", [read_samples(7)], frozen_by="caller")])
    check("W2b: a ring without the CMD12 frame is INVALID",
          row_of(rows, "W34", "W2b", "FULL").status == ci.INVALID)
    check("only the run's own window is expected: W2b's run expects none of W0, W1 or W2",
          {r.sid for r in rows if r.arm == "W34"} == {"W2b"})
    check("the CMD12 frame is $4C 00 00 00 00 and its CRC-7",
          ci.CMD12_FRAME == bytes([0x4C, 0, 0, 0, 0, (synth.crc7_command(bytes([0x4C, 0, 0, 0, 0])) << 1) | 1]))

    # --- window not reached ----------------------------------------------------------------------
    rows, un = graded(w_setup, [not_reached_capture(1, "W2")])
    r = row_of(rows, "W34", "W2", "TIME")
    check("a NOT_REACHED capture grades its row WINDOW NOT REACHED, with no reading, and matches without a window",
          r.status == ci.NOT_REACHED and "not a reproduction attempt" in r.reason and not un,
          r.status + r.reason)
    check("the grade's name is 'WINDOW NOT REACHED' and the other windows of the group are not expected",
          ci.NOT_REACHED == "WINDOW NOT REACHED"
          and {x.sid for x in rows if x.arm == "W34"} == {"W2"})
    rows, _ = graded(w_setup, [not_reached_capture(1, "W1")])
    check("W1 can be not reached too: the grade is the capture's, not a window's",
          row_of(rows, "W34", "W1", "FULL").status == ci.NOT_REACHED)
    rows, _ = graded(w_setup, [not_reached_capture(1, "W2", ring_dump=4096)])
    r = row_of(rows, "W34", "W2", "TIME")
    check("a NOT_REACHED capture whose reading dumped bytes is INVALID",
          r.status == ci.INVALID and "ring_dump=4096" in r.reason, r.reason)
    rows, _ = graded(w_setup, [not_reached_capture(1, "W2", dump=True)])
    r = row_of(rows, "W34", "W2", "TIME")
    check("a NOT_REACHED capture followed by a ring dump is INVALID at the integrity check",
          r.status == ci.INVALID and r.reason.startswith("integrity:"), r.reason)
    rows, un = graded(w_setup, [not_reached_capture(1, "W9")])
    check("a NOT_REACHED capture of an id no row has is listed as unmatched",
          len(un) == 1 and "id=W9" in un[0]["what"])
    rows, _ = graded(w_setup, [not_reached_capture(1, "W2"),
                               w("W2", "TIME", [cmd_samples(12), read_samples(7)])],
                     extra_before=soft)
    r = row_of(rows, "W34", "W2", "TIME")
    check("a later valid capture heals a NOT_REACHED one in the same row",
          r.status == ci.VALID and "2 attempts" in r.reason, r.status + r.reason)
    rows, _ = graded(w_setup, [not_reached_capture(1, "W2")])
    redo = ci.recapture_list(rows)
    check("a WINDOW NOT REACHED row is on the re-capture list",
          any(g["scenario"] == "W2" for g in redo))
    nr = write_log(tmp, "wire_nr.log", w_setup + not_reached_capture(1, "W2"))
    text = io.StringIO()
    with redirect_stdout(text):
        code = ci.main([nr, "--recorder-only", "--json"])
    parsed = json.loads(text.getvalue())
    check("the exit code is 1 with a WINDOW NOT REACHED row, and --json counts it",
          code == 1 and parsed["summary"]["window_not_reached"] == 1 and not parsed["summary"]["ok"]
          and any(x["status"] == ci.NOT_REACHED for x in parsed["rows"]), text.getvalue()[:200])
    text = io.StringIO()
    with redirect_stdout(text):
        ci.main([nr, "--recorder-only"])
    check("the summary line adds the WINDOW NOT REACHED count only when there is one",
          text.getvalue().rstrip().endswith("1 WINDOW NOT REACHED"), text.getvalue()[-120:])

    # --- the read-back ---------------------------------------------------------------------------
    rb_setup = setup_line("READBACK", 320)
    rows, un = graded(rb_setup, [readback_lines()])
    r = next(x for x in rows if x.kind == "lines")
    check("RB: a pattern block with its eight position nonces and the CID is VALID, with the nonces",
          r.status == ci.VALID and "class pattern" in r.reason and "7680=6393" in r.reason and not un,
          r.reason)
    rows, _ = graded(rb_setup, [readback_lines("all-00")])
    check("RB: an all-zero block with no position lines is VALID",
          next(x for x in rows if x.kind == "lines").status == ci.VALID)
    rows, _ = graded(rb_setup, [readback_lines(positions=RB_POS[:5])])
    r = next(x for x in rows if x.kind == "lines")
    check("RB: a pattern block short of its eight positions is INVALID",
          r.status == ci.INVALID and "eight positions" in r.reason, r.reason)
    rows, _ = graded(rb_setup, [readback_lines(status=-3, cls="other")])
    r = next(x for x in rows if x.kind == "lines")
    check("RB: a read that returned -3 is INVALID",
          r.status == ci.INVALID and "status -3" in r.reason, r.reason)
    rows, _ = graded(rb_setup, [readback_lines(cid=False)])
    check("RB: no CID lines is INVALID",
          next(x for x in rows if x.kind == "lines").status == ci.INVALID)
    rows, _ = graded(rb_setup, [readback_lines("bogus")])
    check("RB: a class that is none of the four is INVALID",
          next(x for x in rows if x.kind == "lines").status == ci.INVALID)
    rows, _ = graded(rb_setup, [[rline("READBACK not located: status -2 (utils.SCRATCH_E_*)")]])
    r = next(x for x in rows if x.kind == "lines")
    check("RB: a sector that was not located is INVALID, with its status",
          r.status == ci.INVALID and "not located (status -2)" in r.reason, r.reason)

    # --- the read-order one-shot -----------------------------------------------------------------
    def os_log(name, kind="read", tokens="", k=2, extra=None):
        fields = None if k is None else {"k": str(k)}
        if extra:
            fields = dict(fields or {}, **extra)
        return write_log(tmp, name, oneshot_lines(
            kind, "NEIGHBOUR_56+OS_READ_ORDER" + tokens, header_extra=fields))

    def os_rows_of(files, **kw):
        rows, un, _ = ci.inventory(table, files, recorder=False, **kw)
        return sorted((x for x in rows if x.sid == ci.OS_NAME), key=lambda x: x.rep), un

    none_tok = "+OS_FAIL_NONE"
    three_tok = "+OS_FAIL_TENS_0+OS_FAIL_UNITS_3+EXPORT_CAP"
    rows_os, un = os_rows_of([os_log("wire_os1.log", tokens=none_tok)])
    check("OS: a k=2 capture opening on CMD17 is VALID in the first row",
          len(rows_os) == 2 and rows_os[0].status == ci.VALID and not un,
          str([(x.rep, x.status, x.reason) for x in rows_os]))
    check("OS: a build that says OS_FAIL_NONE makes the second row NOT RUN BY DESIGN",
          rows_os[1].status == ci.NOT_RUN and "OS_FAIL_NONE" in rows_os[1].reason,
          rows_os[1].reason)
    log_ff = write_log(tmp, "wire_ff.log", [rline("RO FIRST-FAIL index=3")])
    rows_os, _ = os_rows_of([os_log("wire_os1b.log", tokens=none_tok), log_ff])
    check("OS: another log's RO FIRST-FAIL line is not evidence; the build's own tokens are",
          rows_os[1].status == ci.NOT_RUN)
    rows_os, _ = os_rows_of([os_log("wire_os2.log", tokens=three_tok)])
    check("OS: a build naming failing index 3 owes the second row, MISSING until k=3 arrives",
          rows_os[1].status == ci.MISSING and "owed" in rows_os[1].reason and "k=3" in rows_os[1].reason,
          rows_os[1].reason)
    rows_os, un = os_rows_of([os_log("wire_os3.log", tokens=three_tok),
                              os_log("wire_os4.log", tokens=three_tok, k=3)])
    check("OS: the rows are told apart by k=, and both VALID; EXPORT_CAP and the symbols in arm= still match",
          [x.status for x in rows_os] == [ci.VALID, ci.VALID] and not un,
          str([(x.status, x.reason) for x in rows_os]) + str(un))
    rows_os, _ = os_rows_of([os_log("wire_os5.log", tokens=three_tok, k=3),
                             os_log("wire_os6.log", tokens=three_tok)])
    check("OS: the order of the captures does not matter, k= does",
          [x.status for x in rows_os] == [ci.VALID, ci.VALID])
    rows_os, _ = os_rows_of([os_log("wire_os7.log", tokens=three_tok, k=5)])
    check("OS: a second capture whose k is not the build's failing index is INVALID",
          rows_os[1].status == ci.INVALID and "not the failing index 3" in rows_os[1].reason,
          rows_os[1].reason)
    rows_os, un = os_rows_of([os_log("wire_os8.log", tokens=none_tok, k=None)])
    check("OS: a capture with no k= is unmatched and leaves both rows MISSING",
          len(un) == 1 and "no k=" in un[0]["why"]
          and [x.status for x in rows_os] == [ci.MISSING, ci.NOT_RUN], str(un) + str(
              [(x.status, x.reason) for x in rows_os]))
    rows_os, _ = os_rows_of([os_log("wire_os9.log", tokens=none_tok), os_log("wire_os10.log", tokens=none_tok)])
    check("OS: a second capture of k=2 is a further attempt of the row, not an unmatched capture",
          rows_os[0].status == ci.VALID and "2 attempts: 2 VALID, 0 INVALID" in rows_os[0].reason,
          rows_os[0].reason)
    # the header's outcome: kstatus= (read k's signed status) and first_fail= (first failing read, or none)
    rows_os, _ = os_rows_of([os_log("wire_os11.log", tokens=three_tok),
                             os_log("wire_os12.log", tokens=three_tok, k=3,
                                    extra={"kstatus": "0", "first_fail": "none"})])
    check("OS: a failing-index capture whose read k succeeded is INVALID, not reproduced",
          rows_os[1].status == ci.INVALID and "not reproduced: read k=3 succeeded" in rows_os[1].reason
          and rows_os[0].status == ci.VALID, str([(x.status, x.reason) for x in rows_os]))
    rows_os, _ = os_rows_of([os_log("wire_os13.log", tokens=three_tok, k=3,
                                    extra={"kstatus": "0", "first_fail": "1"})])
    check("OS: a read k that succeeded after an earlier failure names that read in its reason",
          rows_os[1].status == ci.INVALID and "read k=3 succeeded" in rows_os[1].reason
          and "first failing read: 1" in rows_os[1].reason, rows_os[1].reason)
    rows_os, _ = os_rows_of([os_log("wire_os14.log", tokens=three_tok, k=3,
                                    extra={"kstatus": "-3", "first_fail": "3"})])
    check("OS: a failing-index capture whose read k failed, first at k, stays VALID with no earlier-read note",
          rows_os[1].status == ci.VALID and "first failing read" not in rows_os[1].reason,
          rows_os[1].reason)
    rows_os, _ = os_rows_of([os_log("wire_os15.log", tokens=three_tok, k=3,
                                    extra={"kstatus": "-3", "first_fail": "1"})])
    check("OS: a failing-index capture whose first failure was an earlier read is VALID and names that read",
          rows_os[1].status == ci.VALID and "first failing read: 1, before k=3" in rows_os[1].reason,
          rows_os[1].reason)
    rows_os, _ = os_rows_of([os_log("wire_os16.log", tokens=none_tok,
                                    extra={"kstatus": "-3", "first_fail": "2"})])
    check("OS: under OS_FAIL_NONE a k=2 capture whose read 2 failed stays VALID and says it is the failing read",
          rows_os[0].status == ci.VALID and "read 2 failed (status -3)" in rows_os[0].reason
          and "failing read" in rows_os[0].reason, rows_os[0].reason)
    rows_os, _ = os_rows_of([os_log("wire_os17.log", tokens=none_tok,
                                    extra={"kstatus": "0", "first_fail": "none"})])
    check("OS: under OS_FAIL_NONE a k=2 capture whose read 2 succeeded is VALID with no failure note",
          rows_os[0].status == ci.VALID and "read 2 failed" not in rows_os[0].reason,
          rows_os[0].reason)
    rows_os, _ = os_rows_of([os_log("wire_os19.log", tokens=three_tok,
                                    extra={"kstatus": "-3", "first_fail": "1"})])
    check("OS: in a failing-index build a k=2 capture whose read 2 failed is VALID and says it is not a good read",
          rows_os[0].status == ci.VALID and "not a good read" in rows_os[0].reason
          and "first failing read: 1, before k=2" in rows_os[0].reason, rows_os[0].reason)
    rows_os, _ = os_rows_of([os_log("wire_os18.log", tokens=three_tok, k=3)])
    check("OS: a capture without kstatus= is graded as before",
          rows_os[1].status == ci.VALID and "not reproduced" not in rows_os[1].reason,
          rows_os[1].reason)
    log_osw = os_log("wire_osw.log", "write", none_tok)
    rows_os, _ = os_rows_of([log_osw])
    check("OS: a capture that opens on a write is INVALID at the order check",
          rows_os[0].status == ci.INVALID and rows_os[0].reason.startswith("order:")
          and "[24, 13]" in rows_os[0].reason, rows_os[0].reason)
    badtok = write_log(tmp, "wire_osbad.log", oneshot_lines(
        "read", "NEIGHBOUR_56+OS_READ_ORDER+SURPRISE", header_extra={"k": "2"}))
    rows_os, un = os_rows_of([badtok])
    check("OS: an arm= with a token the build does not have is unmatched, and its group is MISSING",
          len(un) == 1 and rows_os[0].status == ci.MISSING, str(un))
    check("with no OS capture in any transcript the OS rows are not expected",
          not any(x.sid == ci.OS_NAME for x in ci.inventory(table, [plain], oneshot=True)[0]))
    redo = ci.recapture_list(ci.inventory(table, [log_osw], recorder=False)[0])
    check("the OS re-capture line is built without EXPORT_CAP, as its run line is",
          any(g.get("build", "").startswith("-D NEIGHBOUR_56 -D OS_READ_ORDER") for g in redo),
          str(redo))

    # --- the library default, and the arms' own corners ------------------------------------------
    check("expected_rows() takes no wire-item or read-order row unless asked (the library default)",
          not any(r.arm in ("FI", "RO", "FP", "W34", "READBACK") or r.sid == ci.OS_NAME
                  for r in ci.expected_rows(table))
          and any(r.sid == ci.OS_NAME for r in ci.expected_rows(table, wire=True)))
    rb_log = write_log(tmp, "wire_rb_only.log", rb_setup + readback_lines())
    rows_rb, un_rb, _ = ci.inventory(table, [rb_log], recorder=False)
    check("RB under --oneshot-only does not claim the table has no RB row",
          not un_rb and not any(x.kind == "lines" for x in rows_rb), str(un_rb))

    class _B(object):
        def __init__(self, mosi):
            self.mosi = mosi

    class _T(object):
        def __init__(self, command, mosi):
            self.command = command
            self.bytes = [_B(b) for b in mosi]

    frame = list(ci.CMD12_FRAME)
    inside = _T(17, [0xFF, 0x51, 0, 0, 0, 0, 0x55] + frame + [0xFF])
    check("a CMD12 frame sent inside a CMD17 envelope is found though its transaction is a CMD17",
          ci.cmd12_frame([_T(13, [0xFF]), inside]) == (1, None))
    check("a CMD12 frame whose CRC byte is wrong is reported as 'frame CRC bad', not as missing",
          ci.cmd12_frame([_T(12, frame[:5] + [0x7F, 0xFF])])[0] == -1
          and "frame CRC bad" in ci.cmd12_frame([_T(12, frame[:5] + [0x7F, 0xFF])])[1])
    check("no CMD12 bytes at all is (-1, None)", ci.cmd12_frame([_T(17, [0xFF, 0xFF])]) == (-1, None))
    for cid, arm, win, extra in (("FI", "FI", "NEXT1", {}), ("W2b", "WIRE34", "FULL", {})):
        cap = wire_capture([cmd_samples(12, command_crc=0x7F)] + ([cmd_samples(0)] if cid == "FI" else []),
                           1, cid, arm, win, clk=200 if cid == "FI" else 320,
                           frozen_by="watcher" if cid == "FI" else "caller",
                           records=fi_records(1) if cid == "FI" else ())
        rows, _ = graded(setup_line(arm, 200 if cid == "FI" else 320), [cap])
        r = [x for x in rows if x.sid == cid][0]
        check("%s: a CMD12 frame with a bad CRC is INVALID as 'frame CRC bad', not incomplete" % cid,
              r.status == ci.INVALID and "frame CRC bad" in r.reason and "incomplete" not in r.reason,
              r.reason)

    # --- failing cases of each rule that no earlier case reaches ---------------------------------
    rows, _ = graded(ro_setup, [ro("RO-D", [GUARD] + reads3, ro_records(1, 3, fails=2, first=2,
                                                                         second=3), guard_joined=0)])
    r = row_of(rows, "RO", "RO-D", "FULL")
    check("RO-D: no guard CMD13 is INVALID at the health check",
          r.status == ci.INVALID and r.reason.startswith("health:") and "guard" in r.reason, r.reason)
    h_args = dict(win="HEAD", seq=2)
    rows, _ = graded(ro_setup, [ro("RO-A2H", [cmd_samples(17)], ro_records(2, 4, fails=2, first=3,
                                                                          second=4, slow_read=4),
                                   frozen_by="caller", guard_joined=1, **h_args)])
    r = row_of(rows, "RO", "RO-A2H", "HEAD")
    check("RO-A2H: a window the caller froze is INVALID at the health check",
          r.status == ci.INVALID and r.reason.startswith("health:") and "frozen by caller" in r.reason,
          r.reason)
    rows, _ = graded(ro_setup, [ro("RO-A2H", [cmd_samples(17)], ro_records(2, 4, fails=2, first=3,
                                                                          second=4, slow_read=4),
                                   frozen_by="watcher", guard_joined=0, **h_args)])
    r = row_of(rows, "RO", "RO-A2H", "HEAD")
    check("RO-A2H: no guard CMD13 is INVALID (its pass sends one)",
          r.status == ci.INVALID and "guard" in r.reason, r.reason)
    rows, _ = graded(ro_setup, [ro("RO-A2", [GUARD] + reads3, ro_records(1, 3) + [
        "RO FIRST-FAIL index=none"], guard_joined=1)])
    r = row_of(rows, "RO", "RO-A2", "FULL")
    check("RO-A2: a pass of 3 reads with no two failures is INVALID, it runs to 48",
          r.status == ci.INVALID and "not 48" in r.reason, r.reason)
    short = ro_records(1, 3)[:-1]
    rows, _ = graded(ro_setup, [ro("RO-A1a", [GUARD] + reads3, short, guard_joined=1)])
    r = row_of(rows, "RO", "RO-A1a", "FULL")
    check("RO: a summary that says 3 reads over 2 read lines is INVALID",
          r.status == ci.INVALID and "printed 2 read lines" in r.reason, r.reason)
    zero = [t.replace("partition=2_048", "partition=0") for t in ro_records(1, 3)]
    rows, _ = graded(ro_setup, [ro("RO-A1a", [GUARD] + reads3, zero, guard_joined=1)])
    r = row_of(rows, "RO", "RO-A1a", "FULL")
    check("RO: a pass whose partition geometry is zero is INVALID",
          r.status == ci.INVALID and "geometry" in r.reason, r.reason)
    rows, _ = graded(ro_setup, [ro("RO-A1a", [GUARD] + reads3, [], guard_joined=1)])
    r = row_of(rows, "RO", "RO-A1a", "FULL")
    check("RO: a capture with no REC RO lines is INVALID at the answer",
          r.status == ci.INVALID and "no REC RO summary" in r.reason, r.reason)
    rows, _ = graded(ro_setup, [a2(slow, ["RO FIRST-FAIL index=3"], bursts=[GUARD])])
    r = row_of(rows, "RO", "RO-A2", "FULL")
    check("RO: a ring with no decoded CMD17 at all is INVALID even when the last read was too slow to hold",
          r.status == ci.INVALID and "0 decoded CMD17" in r.reason, r.reason)

    rows, _ = graded(fi_setup, [wire_capture([cmd_samples(13)], 1, "FIL", "FI", "FLUSH", clk=200,
                                             w_target=0, records=fil_records(1, [0xFF] * 10))])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: a flush segment with no CMD12 frame and another command in it is INVALID, "
          "the wrong segment or a real fault",
          r.status == ci.INVALID and r.reason.startswith("order:") and "commands [13]" in r.reason
          and "wrong segment" in r.reason, r.reason)
    recs = fil_records(1, [0xFF] * 10)
    for what, keep in (("no REC INIT WAIT line", [recs[0], recs[2]]),
                       ("no REC INIT LOG line", [recs[0], recs[1]])):
        rows, _ = graded(fi_setup, [wire_capture([cmd_samples(12)], 1, "FIL", "FI", "FLUSH", clk=200,
                                                 w_target=0, records=keep)])
        r = row_of(rows, "FI", "FIL", "FLUSH", 200)
        check("FI_LATE: %s is INVALID at the answer" % what,
              r.status == ci.INVALID and r.reason.startswith("answer:") and "INIT" in r.reason, r.reason)
    bad_n = [recs[0], recs[1], recs[2].replace("n=10", "n=9")]
    rows, _ = graded(fi_setup, [wire_capture([cmd_samples(12)], 1, "FIL", "FI", "FLUSH", clk=200,
                                             w_target=0, records=bad_n)])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: a byte log whose n is not the bytes read is INVALID",
          r.status == ci.INVALID and "byte log" in r.reason, r.reason)

    # The wait that ran its full length cannot leave the frame in the window: not INVALID, and
    # the reading is the byte log. A frame missing after an early end is a real fault.
    # The ring below holds the init's wait as clocked polls and no command; the grade reads the
    # driver's byte log for the reply and the ring's own byte time for whether it could hold the frame.
    # The ring below is a flush segment longer than the ring itself: its head is overwritten, and
    # the reading says the ring wrapped. `held` is how many poll bytes the surviving ring holds.
    FIL_BYTE_SAMPLES = 16 * 7 + 1500            # idle_polls' byte time at hp 7 and its byte_gap
    FIL_QUIET_LOSS = 1000                       # the samples the model's quiet tail takes from a full ring

    def fil_blocks(held):
        return -(-(held * FIL_BYTE_SAMPLES + FIL_QUIET_LOSS) // 64)

    def fil_absent(polls, held, armed=64, records=None, wrapped=1, burst=None, blocks=None):
        blocks = fil_blocks(held) if blocks is None else blocks
        rows, _ = graded(fi_setup, [wire_capture(
            [idle_polls(burst if burst is not None else held + 25)], 1, "FIL", "FI", "FLUSH",
            clk=200, w_target=0, ring_blocks=blocks, wrapped=wrapped, ring_dump=blocks * 64,
            records=fil_records(1, polls, armed=armed) if records is None else records)])
        return row_of(rows, "FI", "FIL", "FLUSH", 200)

    for polls, armed, held in (([0xFF] * 64, 64, 49), ([0xFF] * 48, 48, 34)):
        r = fil_absent(polls, held, armed)
        check("FI_LATE: a %d-byte wait whose polls and frame outsize the overwritten ring's activity, "
              "with no reply in the byte log, is NOT RUN BY DESIGN naming the byte log" % armed,
              r.status == ci.NOT_RUN and "REC INIT LOG" in r.reason
              and "more than the window holds" in r.reason and "no non-$FF byte" in r.reason
              and "head was overwritten" in r.reason and "48-poll" not in r.reason, r.reason)
    r = fil_absent([0xFF] * 10, 30, armed=64)
    check("FI_LATE: a wait that read little, with a ring that could have held the frame, is INVALID",
          r.status == ci.INVALID and r.reason.startswith("order:")
          and "could have held it" in r.reason, r.reason)

    # The threshold is (frame + polls + the byte after) byte times against the surviving activity.
    # The ring below holds 27,416 samples; 10 polls need 17 byte times = 27,404 (fits) and a ring one
    # block smaller holds 27,352 (does not).
    need10 = (6 + 10 + 1) * FIL_BYTE_SAMPLES    # the frame's six bytes, the ten polls, the byte after
    r = fil_absent([0xFF] * 10, 0, blocks=(need10 + FIL_QUIET_LOSS) // 64 + 1)
    check("FI_LATE: when polls, the frame and the byte after just fit the ring's activity, the "
          "absent frame is INVALID, the window could have held it",
          r.status == ci.INVALID and "could have held it" in r.reason
          and "%d samples" % need10 in r.reason, r.reason)
    r = fil_absent([0xFF] * 10, 0, blocks=(need10 + FIL_QUIET_LOSS) // 64 - 1)
    check("FI_LATE: when polls and the byte after fit but the frame does not, the absent frame is "
          "NOT RUN BY DESIGN: the frame's six bytes are what the threshold counts",
          r.status == ci.NOT_RUN and "%d samples" % need10 in r.reason, r.reason)
    check("the frame is six bytes and the byte after the last poll is one",
          ci.FIL_FRAME_BYTES == 6 and ci.FIL_AFTER_BYTES == 1)

    # The absence is excused only by the ring's own evidence.
    r = fil_absent([0xFF] * 64, 49, wrapped=0)
    check("FI_LATE: a frame absent from a ring whose reading says it did not wrap is INVALID, the "
          "ring did not overwrite it", r.status == ci.INVALID and r.reason.startswith("order:")
          and "did not overwrite it" in r.reason and "wrapped=0" in r.reason, r.reason)
    r = fil_absent([0xFF] * 64, 49, burst=10, blocks=fil_blocks(80))
    check("FI_LATE: a reading that says wrapped over a flush segment whose head is intact is INVALID",
          r.status == ci.INVALID and "did not overwrite it" in r.reason
          and "keeps its head" in r.reason, r.reason)
    rows, _ = graded(fi_setup, [wire_capture([], 1, "FIL", "FI", "FLUSH", clk=200, w_target=0,
                                             wrapped=1, ring_dump=2048 * 64,
                                             records=fil_records(1, [0xFF] * 64))])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: a ring with no segment at all is INVALID, never NOT RUN BY DESIGN",
          r.status != ci.NOT_RUN and r.status != ci.VALID, r.status + r.reason)
    r = fil_absent([0xFF] * 64, 1)
    check("FI_LATE: with no measurable byte time a proven overwritten head and a full-length wait "
          "stand as NOT RUN BY DESIGN", r.status == ci.NOT_RUN and "its full 64 bytes" in r.reason
          and "no byte time could be measured" in r.reason, r.status + r.reason)
    r = fil_absent([0xFF] * 10, 1)
    check("FI_LATE: and with no measurable byte time a wait that ended early is INVALID",
          r.status == ci.INVALID, r.status + r.reason)
    r = fil_absent([0xFF] * 64, 1, wrapped=0)
    check("FI_LATE: with no measurable byte time and no overwrite the full wait no longer excuses "
          "the absence", r.status == ci.INVALID and "did not overwrite it" in r.reason,
          r.status + r.reason)

    r = fil_absent([0xFF] * 19 + [0x00] * 45, 49)
    check("FI_LATE: no frame and a reply after byte 17 in the byte log is INVALID, never NOT RUN, "
          "saying the reply, its byte, that the window cannot hold the frame, and that it is "
          "the reading and not a re-capture",
          r.status == ci.INVALID and r.reason.startswith("order:") and "byte #20 = $00" in r.reason
          and "the window cannot hold the frame" in r.reason and "bit 7 clear" in r.reason
          and "not a re-capture" in r.reason and "repeat" not in r.reason, r.reason)
    r = fil_absent([0xFF] * 19 + [0x00], 49, wrapped=0)
    check("FI_LATE: a late reply over a ring that was not overwritten is still INVALID, and does not "
          "claim the window could not hold the frame",
          r.status == ci.INVALID and "cannot hold" not in r.reason
          and "byte #20" in r.reason, r.reason)
    r = fil_absent([0xFF] * 17 + [0x00], 49)
    check("FI_LATE: a reply at byte 18 is the first late one", r.status == ci.INVALID
          and "byte #18" in r.reason and "late-reply reading" in r.reason, r.reason)
    r = fil_absent([0xFF] * 16 + [0x00] + [0xFF] * 47, 49)
    check("FI_LATE: a reply at byte 17 is early: INVALID, a real fault, not a late reply",
          r.status == ci.INVALID and "early reply" in r.reason and "late-reply" not in r.reason
          and "byte #17" in r.reason, r.reason)
    r = fil_absent([0xFF] * 3 + [0x00] + [0xFF] * 20 + [0x00], 49)
    check("FI_LATE: a log with an early reply and a later one is reported as early",
          r.status == ci.INVALID and "early reply" in r.reason and "byte #4" in r.reason
          and "late-reply" not in r.reason, r.reason)
    r = fil_absent([0xFF] * 3 + [0x00], 49)
    check("FI_LATE: an early reply with the frame absent is INVALID, a real fault",
          r.status == ci.INVALID and r.reason.startswith("order:") and "early reply" in r.reason
          and "48-poll" not in r.reason, r.reason)
    no_segs = types.SimpleNamespace(reading={"wrapped": 1}, segs=[], w_target=0)
    problem = ci.fil_overwrite_problem(no_segs)
    check("FI_LATE: a ring with no segments proves no overwrite", problem is not None
          and "no flush segment" in problem, str(problem))

    # Two attempts at the FIL row: a real fault is not pooled away by a capture that proved nothing.
    def fil_cap(seq, polls, held=49):
        blocks = fil_blocks(held)
        return [l.replace("seq=1", "seq=%d" % seq) for l in wire_capture(
            [idle_polls(held + 25)], 1, "FIL", "FI", "FLUSH", clk=200, w_target=0,
            ring_blocks=blocks, wrapped=1, ring_dump=blocks * 64,
            records=fil_records(1, polls))]
    not_run_cap = fil_cap(1, [0xFF] * 64)
    fault_cap = fil_cap(2, [0xFF] * 3 + [0x00])
    for what, caps in (("NOT RUN first", [not_run_cap, fault_cap]),
                       ("INVALID first", [fault_cap, not_run_cap])):
        rows, _ = graded(fi_setup, caps)
        r = row_of(rows, "FI", "FIL", "FLUSH", 200)
        check("FI_LATE: with a NOT RUN and an INVALID attempt (%s) the row is INVALID, with both "
              "attempts counted" % what,
              r.status == ci.INVALID and "early reply" in r.reason
              and "1 INVALID" in r.reason and "1 NOT RUN BY DESIGN" in r.reason, r.status + r.reason)
    good_cap = [l.replace("seq=1", "seq=3") for l in wire_capture(
        [cmd_samples(12)], 1, "FIL", "FI", "FLUSH", clk=200, w_target=0,
        records=fil_records(1, [0xFF] * 64))]
    rows, _ = graded(fi_setup, [fault_cap, not_run_cap, good_cap])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: an early reply with the frame absent outranks a VALID attempt: the row is INVALID, "
          "not a finding, and counts all three attempts",
          r.status == ci.INVALID and "early reply" in r.reason and "byte #4" in r.reason
          and not r.finding and "3 attempts" in r.reason, r.status + r.reason)
    late_cap = fil_cap(4, [0xFF] * 19 + [0x00] * 45)
    rows, _ = graded(fi_setup, [good_cap, late_cap])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: a late reply outranks a VALID attempt: the row is INVALID, a finding, and names "
          "the reply byte", r.status == ci.INVALID and r.finding and "byte #20 = $00" in r.reason
          and "2 attempts" in r.reason, r.status + r.reason)
    redo_fil = ci.recapture_list(rows)
    found_fil = ci.findings_list(rows)
    check("FI_LATE: a late-reply row is not on the re-capture list but is listed as a finding",
          not any(g["scenario"] == "FIL" for g in redo_fil)
          and [f["scenario"] for f in found_fil] == ["FIL"] and "byte #20" in found_fil[0]["reason"],
          str(found_fil))
    text_fil = ci.render(rows, [], [], redo_fil, found_fil)
    check("FI_LATE: the report has a 'Findings (not re-captures)' heading holding the FIL row",
          "Findings (not re-captures):" in text_fil and "byte #20" in text_fil.split("Findings")[1],
          text_fil[-400:])
    late_log = write_log(tmp, "fil_late.log", fi_setup + late_cap)
    out_fil = io.StringIO()
    with redirect_stdout(out_fil):
        code_fil = ci.main([late_log, "--expect-arms", "FIL"])
    check("FI_LATE: a late-reply FIL log exits 1 and prints the finding, with no re-capture entry for it",
          code_fil == 1 and "Findings (not re-captures):" in out_fil.getvalue()
          and "re-capture (arm x scenario x clock):" not in out_fil.getvalue(), out_fil.getvalue()[-400:])
    rows, _ = graded(fi_setup, [fault_cap, late_cap])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: with an early-fault attempt and a late-reply attempt the reason lists each and the "
          "row is not a finding (the fault is re-captured)",
          r.status == ci.INVALID and not r.finding and "byte #4" in r.reason
          and "byte #20" in r.reason and "attempt 1" in r.reason and "attempt 2" in r.reason,
          r.status + r.reason)
    Out = ci.Outcome
    row_gen = types.SimpleNamespace(sid="FIL", status=None, reason="", source=None)
    ci.settle_row(row_gen, [Out(ci.INVALID, "answer: other", "a"), Out(ci.VALID, "fine", "b")])
    check("FI_LATE: an INVALID of any other cause does not outrank a VALID attempt for FIL",
          row_gen.status == ci.VALID and not getattr(row_gen, "finding", False), row_gen.status)
    row_fv = types.SimpleNamespace(sid="FIL", status=None, reason="", source=None)
    ci.settle_row(row_fv, [Out(ci.VALID, "plain", "a"), Out(ci.VALID, "late seen", "b", True)])
    check("FI_LATE: a VALID attempt flagged a finding keeps the FIL row VALID and flags the row, "
          "beside a plain VALID one",
          row_fv.status == ci.VALID and row_fv.finding and row_fv.source == "b"
          and "late seen" in row_fv.reason and "2 attempts" in row_fv.reason, row_fv.reason)
    row_two = types.SimpleNamespace(sid="W2", status=None, reason="", source=None)
    ci.settle_row(row_two, [Out(ci.INVALID, "first bad", "a"), Out(ci.INVALID, "second bad", "b")])
    check("a row with several INVALID attempts lists each reason, not only the first",
          "first bad" in row_two.reason and "second bad" in row_two.reason
          and row_two.reason.count("bad") >= 3, row_two.reason)
    row_fil = types.SimpleNamespace(sid="FIL", status=None, reason="", source=None)
    row_w = types.SimpleNamespace(sid="W2", status=None, reason="", source=None)
    ci.settle_row(row_w, [Out(ci.INVALID, "bad", "a"), Out(ci.NOT_RUN, "not run", "b")])
    check("outside the FIL row a NOT RUN attempt still outranks an INVALID one (the rule is FIL's alone)",
          row_w.status == ci.NOT_RUN, row_w.status)
    ci.settle_row(row_fil, [Out(ci.INVALID, "bad", "a"), Out(ci.NOT_RUN, "not run", "b")])
    check("the FIL row ranks an INVALID attempt above a NOT RUN one", row_fil.status == ci.INVALID,
          row_fil.status)
    recs = fil_records(1, [0xFF] * 64)
    for what, keep, line in (("no REC INIT WAIT line", [recs[0], recs[2]], "REC INIT WAIT"),
                             ("no REC INIT LOG line", [recs[0], recs[1]], "REC INIT LOG"),
                             ("a REC INIT LOG that is not the bytes read",
                              [recs[0], recs[1], recs[2].replace("n=64", "n=63")], "REC INIT LOG")):
        r = fil_absent(None, 49, records=keep)
        check("FI_LATE: frame absent with %s is INVALID naming the line" % what,
              r.status == ci.INVALID and line in r.reason and "None" not in r.reason, r.reason)
    r = fil_absent(None, 49, records=[recs[0], recs[1].replace("read=64", "read=x"), recs[2]])
    check("FI_LATE: frame absent with a malformed REC INIT WAIT line is INVALID, naming it",
          r.status == ci.INVALID and "REC INIT WAIT line is malformed" in r.reason
          and "None" not in r.reason, r.reason)
    rows, _ = graded(fi_setup, [wire_capture([cmd_samples(12)], 1, "FIL", "FI", "FLUSH", clk=200,
                                             w_target=0, records=fil_records(1, [0xFF] * 64))])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: a full wait whose ring does hold the frame stays VALID",
          r.status == ci.VALID, r.reason)
    rows, _ = graded(fi_setup, [wire_capture([cmd_samples(12)], 1, "FIL", "FI", "FLUSH", clk=200,
                                             w_target=0,
                                             records=fil_records(1, [0xFF] * 3 + [0x00]))])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: an early reply with the frame in the ring is VALID",
          r.status == ci.VALID, r.reason)
    rows, _ = graded(fi_setup, [wire_capture([cmd_samples(12)], 1, "FIL", "FI", "FLUSH", clk=200,
                                             w_target=0,
                                             records=fil_records(1, [0xFF] * 2 + [0xFE] * 12))])
    r = row_of(rows, "FI", "FIL", "FLUSH", 200)
    check("FI_LATE: the non-$FF bytes a note lists are capped at 8, then 'and N more'",
          r.status == ci.VALID and "#3=$FE" in r.reason and "#10=$FE" in r.reason
          and "#11=$FE" not in r.reason and "and 4 more" in r.reason, r.reason)

    # --expect-arms grades exactly the groups named
    fi_log = write_log(tmp, "fi_only.log", fi_setup + wire_capture(
        [cmd_samples(12), cmd_samples(0)], 1, "FI", "FI", "NEXT1", clk=200, records=fi_records(1)))
    rows_s, _, _ = ci.inventory(table, [fi_log], expect_groups=["FI"])
    check("--expect-arms FI expects exactly the FI group: its one row, VALID, and no base-table row",
          len(rows_s) == 1 and rows_s[0].sid == "FI" and rows_s[0].status == ci.VALID,
          str([(x.arm, x.sid, x.status) for x in rows_s][:6]))
    with redirect_stdout(io.StringIO()):
        code = ci.main([fi_log, "--expect-arms", "FI"])
    check("an FI-only log graded with --expect-arms FI exits 0", code == 0, str(code))
    with redirect_stdout(io.StringIO()):
        code = ci.main([fi_log, "--expect-arms", "FI,FIL"])
    check("--expect-arms FI,FIL on that log exits 1: the FIL row has no capture", code == 1, str(code))
    rows_d, _, _ = ci.inventory(table, [fi_log])
    check("with no --expect-arms the base table is still expected, MISSING when it has no capture",
          any(x.kind == "rec" and x.arm == "A" and x.status == ci.MISSING for x in rows_d)
          and any(x.kind == "na" for x in rows_d))
    both_log = write_log(tmp, "fi_and_fil.log", fi_setup + wire_capture(
        [cmd_samples(12), cmd_samples(0)], 1, "FI", "FI", "NEXT1", clk=200, records=fi_records(1))
        + late_cap)
    rows_ng, un_ng, _ = ci.inventory(table, [both_log], expect_groups=["FI"])
    check("--expect-arms FI on a log that also holds FIL grades FI alone and lists the FIL capture "
          "as not graded (group not named)",
          [x.sid for x in rows_ng] == ["FI"] and rows_ng[0].status == ci.VALID
          and [u["group"] for u in un_ng if "group" in u] == ["FIL"]
          and all(u["why"] == "not graded (group not named)" for u in un_ng if "group" in u),
          str(un_ng))
    out_ng = io.StringIO()
    with redirect_stdout(out_ng):
        code_ng = ci.main([both_log, "--expect-arms", "FI"])
    check("the not-graded capture is printed under its own heading and does not change the exit (0)",
          code_ng == 0 and "not graded (group not named):" in out_ng.getvalue()
          and "FIL" in out_ng.getvalue().split("not graded (group not named):")[1],
          "%s %s" % (code_ng, out_ng.getvalue()[-400:]))
    rows_ng2, un_ng2, _ = ci.inventory(table, [both_log], expect_groups=["FI", "FIL"])
    check("naming FIL as well grades it and lists nothing as not graded",
          any(x.sid == "FIL" for x in rows_ng2) and not any("group" in u for u in un_ng2))
    rows_b, _, _ = ci.inventory(table, [fi_log], expect_groups=["base"])
    check("--expect-arms base expects the base table and no wire-item group",
          any(x.arm == "A" for x in rows_b) and not any(x.arm == "FI" for x in rows_b))
    rows_a, _, _ = ci.inventory(table, [fi_log], expect_groups=["FI", "base"])
    check("--expect-arms FI,base expects both",
          any(x.arm == "A" for x in rows_a) and any(x.arm == "FI" for x in rows_a))
    rows_all, _, _ = ci.inventory(table, [fi_log], expect_groups=["all"])
    check("--expect-arms all expects the base table too",
          any(x.arm == "A" for x in rows_all) and any(x.arm == "W34" for x in rows_all))
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        code_base = ci.main([fi_log, "--expect-arms", "base"])
    check("--expect-arms base is accepted as a group name", code_base in (0, 1))
    err = io.StringIO()
    with redirect_stdout(io.StringIO()), redirect_stderr(err):
        code_zero = ci.main([fi_log, "--expect-arms", "FI", "--oneshot-only"])
    check("--expect-arms FI --oneshot-only expects no row: a usage error, exit 2, with a message",
          code_zero == 2 and "expects no row" in err.getvalue(), "%s %s" % (code_zero, err.getvalue()))
    err = io.StringIO()
    with redirect_stdout(io.StringIO()), redirect_stderr(err):
        code_gap = ci.main([fi_log, "--expect-arms", "FI,OS", "--recorder-only"])
    check("--expect-arms FI,OS --recorder-only: OS has no row under the other option, so the "
          "group is named on stderr and the exit is 2", code_gap == 2 and "OS" in err.getvalue()
          and "no row" in err.getvalue(), "%s %s" % (code_gap, err.getvalue()))
    err = io.StringIO()
    with redirect_stdout(io.StringIO()), redirect_stderr(err):
        code_fine = ci.main([fi_log, "--expect-arms", "FI", "--recorder-only"])
    check("--expect-arms FI --recorder-only still exits 0 and says nothing on stderr",
          code_fine == 0 and not err.getvalue(), "%s %s" % (code_fine, err.getvalue()))
    check("a named group with no row is listed, 'all' and a group with rows are not",
          ci.groups_without_rows(["FI", "OS", "all"], rows_s) == ["OS"]
          and ci.groups_without_rows(["FI"], rows_s) == [])
    err = io.StringIO()
    with redirect_stdout(io.StringIO()), redirect_stderr(err):
        code_empty = ci.main([fi_log, "--expect-arms", " , "])
    check("--expect-arms naming no group is a usage error, exit 2",
          code_empty == 2 and "names no group" in err.getvalue(), "%s %s" % (code_empty, err.getvalue()))
    check("group names are matched without regard to case and blanks around the commas are ignored",
          ci.parse_expect_arms(" fi , FIL ") == (["FI", "FIL"], [])
          and ci.parse_expect_arms("W2B,Base,ALL") == (["W2b", "base", "all"], [])
          and ci.parse_expect_arms("fi,nope") == (["FI"], ["nope"]))
    with redirect_stdout(io.StringIO()):
        code_a = ci.main([fi_log, "--expect-arms", " fi , FIL "])
        code_b = ci.main([fi_log, "--expect-arms", "FI,FIL"])
    check("' fi , FIL ' grades as FI,FIL does (exit 1: the FIL row has no capture)",
          code_a == code_b == 1, "%s %s" % (code_a, code_b))

    # The guard CMD13 before a call is expected only when the ring could hold it.
    class _Meta(object):
        ring_bytes = 245_760
        sample_sysclks = 2
    got = lambda clk, freeze, wrapped=1, win="FULL", sid="W2-1": ci.guard_in_doubt(
        sid, win, {"wrapped": wrapped, "freeze_us": freeze}, _Meta, {"clk": clk * 1_000_000})
    check("W2-1 at 320 MHz: a 1,565 us call outlasts the 1,536 us ring, so the guard is in doubt",
          got(320, 1_565) is not None and "in doubt" in got(320, 1_565))
    check("W2-1 within the 100 us margin of the ring (1,440 us) is in doubt", got(320, 1_440) is not None)
    check("W2-1 just below the margin (1,435 us) keeps its guard", got(320, 1_435) is None)
    check("W2-1 well below the ring (1,000 us) keeps its guard", got(320, 1_000) is None)
    check("the same 1,570 us call at 250 MHz (ring 1,966 us) keeps its guard", got(250, 1_570) is None)
    check("a ring that never wrapped holds the guard, whatever the call's length",
          got(320, 5_000, wrapped=0) is None)
    check("a watcher window never has its guard in doubt", got(320, 5_000, win="HEAD") is None)
    for other in ("W2", "SP1", "W1", "R1", "R2"):
        check("%s keeps its guard requirement on a wrapped window longer than the ring" % other,
              got(320, 5_000, sid=other) is None)
    class _MetaClk(_Meta):
        clkfreq = 350_000_000
    check("the clock is the recorder meta's when it has one, the label's otherwise",
          ci.guard_in_doubt("W2-1", "FULL", {"wrapped": 1, "freeze_us": 1_400}, _MetaClk,
                            {"clk": 250_000_000}) is not None
          and ci.guard_in_doubt("W2-1", "FULL", {"wrapped": 1, "freeze_us": 1_400}, _Meta,
                                {"clk": 250_000_000}) is None)

    # End to end: a W2-1 capture whose wrapped ring lost the guard's frame is graded through
    # check_recorder. The call_us of the reading is in the band, so [25, 13] is accepted and the
    # reason says which one held; a grader that never computes the doubt refuses it.
    w21_call = synth.synth_write(tre.small_cfg(command=25))
    w21_edges = [i for i in range(1, len(w21_call.samples))
                 if (w21_call.samples[i] ^ w21_call.samples[i - 1]) & tre.CS_SCK]
    # The call's quiet tail is sized so the ring holds exactly the call's samples and its margin:
    # the guard's segment before it is wholly overwritten.
    w21_tail = 128 + (-(128 + w21_edges[-1] + 128)) % 64
    w21_blocks = (w21_edges[-1] + w21_tail + 128) // 64

    def w21_row(**kw):
        rows, _ = graded(setup_line(), [recorder_capture(
            w21_call, 1, "W2-1", "FULL", 1, ring_blocks=w21_blocks, wrapped=1, count=1,
            quiet=w21_tail * tre.SPS, **kw)])
        return next(x for x in rows if x.sid == "W2-1" and x.win == "FULL" and x.rep == 1
                    and x.clk == 320)
    r = w21_row()
    check("W2-1: a wrapped capture whose ring lost the guard CMD13 is VALID, saying the guard was "
          "overwritten", r.status == ci.VALID and "the guard CMD13 was overwritten" in r.reason
          and "in doubt" in r.reason, r.status + r.reason)
    r = w21_row(freeze_us=5)                    # this small ring holds 108 us: 5 is below the band
    check("W2-1: the same capture with a freeze time below the band demands the guard "
          "and is INVALID", r.status == ci.INVALID and r.reason.startswith("order:")
          and "[13, 25, 13]" in r.reason, r.status + r.reason)
    sdef = next(d for defs in table.arms.values() for d in defs if d.sid == "W2-1")
    with_guard = ci.order_problem(table, sdef, "FULL", [25, 13], None)
    without = ci.order_problem(table, sdef, "FULL", [25, 13], None, drop_guard=True)
    check("W2-1 expects [13, 25, 13] with the guard, and [25, 13] once the guard is dropped",
          with_guard is not None and "[13, 25, 13]" in with_guard and without is None,
          "%s / %s" % (with_guard, without))
    check("W2-1 with the guard dropped still demands the call's own commands",
          ci.order_problem(table, sdef, "FULL", [13], None, drop_guard=True) is not None)
    band = got(320, 1_565)
    p, note = ci.order_with_guard(table, sdef, "FULL", [13, 25, 13], None, band)
    check("W2-1 in the band accepts [13, 25, 13] and says the guard held",
          p is None and "guard CMD13 held" in note, "%s / %s" % (p, note))
    p, note = ci.order_with_guard(table, sdef, "FULL", [25, 13], None, band)
    check("W2-1 in the band accepts [25, 13] and says the guard was overwritten",
          p is None and "overwritten" in note, "%s / %s" % (p, note))
    p, note = ci.order_with_guard(table, sdef, "FULL", [13], None, band)
    check("W2-1 in the band still refuses commands that are neither", p is not None and note is None)
    p, note = ci.order_with_guard(table, sdef, "FULL", [25, 13], None, got(320, 1_000))
    check("W2-1 well below the ring demands the guard: [25, 13] is refused",
          p is not None and "[13, 25, 13]" in p and note is None, "%s / %s" % (p, note))
    p, note = ci.order_with_guard(table, sdef, "FULL", [13, 25, 13], None, got(320, 1_000))
    check("W2-1 well below the ring with the guard holds", p is None and note is None)
    for other in ("W2", "SP1"):
        osd = next((d for defs in table.arms.values() for d in defs if d.sid == other), None)
        if osd is None:
            continue
        want = ci.collapse(([] if other in ci.NO_GUARD else [13]) + ci.project(osd.tokens, None))
        p, note = ci.order_with_guard(table, osd, "FULL", want, None, got(320, 5_000, sid=other))
        check("%s with its guard, on a wrapped long window, is graded as before: no note, no drop"
              % other, p is None and note is None, "%s / %s / %s" % (want, p, note))

    # End to end: a W2-1 capture whose wrapped ring lost the call's start and holds only the
    # closing CMD13, the shape a card with a long write busy leaves at 320 MHz.
    tail_call = type("TailCall", (), {"samples": GUARD, "reference": w21_call.reference})()

    def tail_row(blocks, freeze_us=5_000, **kw):
        rows, _ = graded(setup_line(), [recorder_capture(
            tail_call, 1, "W2-1", "FULL", 1, ring_blocks=blocks, wrapped=1, count=1,
            freeze_us=freeze_us, **kw)])
        return next(x for x in rows if x.sid == "W2-1" and x.win == "FULL" and x.rep == 1
                    and x.clk == 320)
    r = tail_row(120)
    check("W2-1: a ring that holds only the closing CMD13 of a call longer than the ring is NOT "
          "RUN BY DESIGN, naming both spans and what it held",
          r.status == ci.NOT_RUN and "ran 5000 us to its freeze" in r.reason
          and "held [13], a tail of the expected [13, 25, 13]" in r.reason, r.status + r.reason)
    r = tail_row(120, status=-5)
    check("W2-1: the same capture with a wrong status is INVALID at the answer, not excused",
          r.status == ci.INVALID and r.reason.startswith("answer:"), r.status + r.reason)
    r = tail_row(60)
    check("W2-1: a wrapped ring that holds no command at all is not a tail, and is INVALID",
          r.status == ci.INVALID and r.reason.startswith("order:"), r.status + r.reason)
    r = tail_row(120, freeze_us=20)
    check("W2-1: the same ring with a freeze inside its span is not excused",
          r.status == ci.INVALID and r.reason.startswith("order:"), r.status + r.reason)

    # A fitting row's capture judged as a tail, and the CMD23 path's expected lists.
    check("W2-1 as a tail: [13] holds, [25] does not, and [13] alone is refused as a whole",
          ci.order_problem(table, sdef, "FULL", [13], None, as_tail=True) is None
          and ci.order_problem(table, sdef, "FULL", [25], None, as_tail=True) is not None
          and ci.order_problem(table, sdef, "FULL", [], None, as_tail=True) is not None
          and ci.order_problem(table, sdef, "FULL", [13], None) is not None)
    r2d = next((d for defs in table.arms.values() for d in defs if d.sid == "R2"), None)
    s2d = next((d for defs in table.arms.values() for d in defs if d.sid == "S2"), None)
    if r2d is not None:
        check("R2 expects [13, 18, 13] on the CMD12 path and [13, 23, 18, 13] on the CMD23 path",
              ci.expected_commands(r2d, 1, 0) == [13, 18, 13]
              and ci.expected_commands(r2d, 1, None) == [13, 18, 13]
              and ci.expected_commands(r2d, 1, 1) == [13, 23, 18, 13],
              "%s / %s" % (ci.expected_commands(r2d, 1, 0), ci.expected_commands(r2d, 1, 1)))
        check("R2's CMD23-path capture is refused on the CMD12 path and accepted on the CMD23 path",
              ci.order_problem(table, r2d, "FULL", [13, 23, 18, 13], 1, cmd23=0) is not None
              and ci.order_problem(table, r2d, "FULL", [13, 23, 18, 13], 1, cmd23=1) is None
              and ci.order_problem(table, r2d, "FULL", [13, 18, 13], 1, cmd23=1) is not None)
    if s2d is not None:
        check("S2, stopped short on the CMD23 path, expects no closing CMD13 (the driver sends none)",
              ci.expected_commands(s2d, 1, 1) == [13, 23, 18]
              and ci.expected_commands(s2d, 1, 0) == [13, 18, 13],
              "%s / %s" % (ci.expected_commands(s2d, 1, 1), ci.expected_commands(s2d, 1, 0)))
        check("S2's FULL tail on the CMD23 path: [18] holds, [18, 13] does not",
              ci.order_problem(table, s2d, "FULL", [18], 1, cmd23=1) is None
              and ci.order_problem(table, s2d, "FULL", [18, 13], 1, cmd23=1) is not None)

    # A HEAD or MID window whose call returned before the window came (window_outlived_call).
    def early(win="HEAD", frozen_by="caller", dt_us=1200, call_us=900, wrapped=0):
        return ci.window_outlived_call(win, {"dt_us": dt_us},
                                       {"frozen_by": frozen_by, "call_us": call_us,
                                        "wrapped": wrapped})
    e = early()
    check("early window: a caller-frozen HEAD whose call ran 900 us against 1200 us is excused, "
          "the ring holding the call whole", e is not None and e[1] is True
          and "ran 900 us and returned before the window's 1200 us" in e[0], str(e))
    e = early(call_us=1_240)
    check("early window: a call that ends within the watcher's latency past the window is excused",
          e is not None and "within the watcher's %d us latency" % ci.WATCHER_LATENCY_US in e[0],
          str(e))
    check("early window: a call that ran past the window plus the latency is not excused",
          early(call_us=1_200 + ci.WATCHER_LATENCY_US) is None)
    check("early window: a watcher freeze, a FULL window, an L window and a zero dt are not asked",
          early(frozen_by="watcher") is None and early(win="FULL") is None
          and early(win="L6200") is None and early(dt_us=0) is None)
    e = early(win="MID", dt_us=2400, call_us=1970, wrapped=1)
    check("early window: a MID whose call returned first but wrapped the ring holds its tail",
          e is not None and e[1] is False, str(e))

    def head_row(**kw):
        rows, _ = graded(setup_line(), [recorder_capture(
            w21_call, 1, "W2", "HEAD", 1, frozen_by="caller", dt_us=1200, count=2, **kw)])
        return next(x for x in rows if x.arm == "A" and x.sid == "W2" and x.win == "HEAD"
                    and x.rep == 1)
    r = head_row(call_us=900)
    check("W2 HEAD frozen by the caller after a 900 us call is NOT RUN BY DESIGN and holds the "
          "whole call", r.status == ci.NOT_RUN
          and "holds the whole call, [13, 25, 13], as expected" in r.reason, r.status + r.reason)
    r = head_row(call_us=900, status=-5)
    check("W2 HEAD on a short call with a wrong status is INVALID at the answer",
          r.status == ci.INVALID and r.reason.startswith("answer:"), r.status + r.reason)
    r = head_row(call_us=1_300)
    check("W2 HEAD frozen by the caller after a call longer than the window is a failed watcher",
          r.status == ci.INVALID and "degraded to FULL" in r.reason, r.status + r.reason)

    # A card that declines high speed (LogScan.hs_decline, hs_decline_def).
    sp1d = next(d for d in table.arms[("6.4", False)] if d.sid == "SP1")
    sp2d = next(d for d in table.arms[("6.4", False)] if d.sid == "SP2")
    check("decline: SP1 is graded on ACMD51 and the CMD6 query, no switch",
          ci.expected_commands(ci.hs_decline_def(table, sp1d), 1, 1) == [13, 55, 51, 6],
          str(ci.expected_commands(ci.hs_decline_def(table, sp1d), 1, 1)))
    check("decline: SP2 sends no CMD6 with high speed off, so it is the default arm's [13], on "
          "this arm's windows", ci.expected_commands(ci.hs_decline_def(table, sp2d), 1, 1) == [13]
          and ci.hs_decline_def(table, sp2d).windows == sp2d.windows)
    ans = {"status": 0, "expect": 0, "aux": 0}
    check("decline: SP1's answer is high speed off; high speed on is the failure",
          ci.answer_problem(sp1d, ans, [], hs_decline=True) is None
          and ci.answer_problem(sp1d, dict(ans, aux=1), [], hs_decline=True) is not None
          and ci.answer_problem(sp1d, ans, []) is not None)

    sp3d = next(d for d in table.arms[("6.4", False)] if d.sid == "SP3")
    check("decline: SP3 is the default arm's [13] too", ci.expected_commands(
        ci.hs_decline_def(table, sp3d), 1, 1) == [13])
    lab = {"clk": 320_000_000, "hp": 400, "speed": "default"}
    check("decline: SP1's label is held to the default half-period on a card that declined, and "
          "not otherwise", ci.hp_problem(sp1d, lab, True) is not None
          and ci.hp_problem(sp1d, dict(lab, hp=7), True) is None and ci.hp_problem(sp1d, lab) is None)

    # attemptHighSpeed() on the wire: CMD55, ACMD51, then CMD6 with the card's 64-byte answer,
    # whose byte 13 says whether high speed is offered ($01: no, $03: yes).
    def sp1_call(byte13, arg=ci.CMD6_QUERY_ARG):
        answer = bytearray(512)
        answer[13] = byte13
        samples = cmd_samples(55) + cmd_samples(51) + cmd_samples(6, arg=arg, payload=bytes(answer))
        return type("Sp1Call", (), {"samples": samples, "reference": w21_call.reference})()
    ok_att = "REC HS-ATTEMPT seq=%d at=SP1 ret=0 error=0 spi_hz=22_857_143 hp=7 active=0"
    off = "REC HS active=0 spi_hz=22_857_143: HIGH SPEED IS NOT ACTIVE"

    def hs_log(captures, lines=None, byte13=0x01, arg=ci.CMD6_QUERY_ARG):
        """A high-speed arm's log: its attempt and arm lines, SP1's FULL capture (seq 1) holding
        the CMD6 answer, then the given captures (seq 2 on)."""
        lines = [ok_att % 1, off] if lines is None else lines
        caps = [recorder_capture(sp1_call(byte13, arg), 1, "SP1", "FULL", 1, arm="HS")]
        caps += [cap(seq) for seq, cap in enumerate(captures, start=2)]
        rows, unmatched = graded(setup_line(arm="HS") + [rline(x) for x in lines], caps)
        log = os.path.join(tmp, "wire%d.log" % log_no[0])
        return rows, unmatched, ci.LogScan(log)

    def hs_cap(sid, win, call, **kw):
        return lambda seq: recorder_capture(call, seq, sid, win, 1, arm="HS", **kw)

    def d_row(rows, sid, win):
        return next(x for x in rows if x.arm == "D" and x.sid == sid and x.win == win
                    and x.rep == 1)
    rows, _, scan = hs_log([])
    check("decline: clean attempt lines and a ring whose CMD6 answer offers no high speed are a "
          "decline, carried in the setup fields every grader reads",
          scan.hs_decline is True and scan.setup.get("hs_decline") is True, scan.hs_decline_refused)
    r = d_row(rows, "SP1", "FULL")
    check("decline: SP1 FULL holding the guard, CMD55, ACMD51 and the CMD6 check is VALID",
          r.status == ci.VALID, r.status + r.reason)
    _, _, scan = hs_log([], byte13=0x03)
    check("decline: a CMD6 answer that offers high speed refuses the decline",
          scan.hs_decline is False and "offers high speed" in (scan.hs_decline_refused or ""),
          str(scan.hs_decline_refused))
    _, _, scan = hs_log([], arg=0x80FFFFF1)
    check("decline: a CMD6 switch in any ring refuses the decline",
          scan.hs_decline is False and "CMD6 switch" in (scan.hs_decline_refused or ""),
          str(scan.hs_decline_refused))
    for name, lines in (
            ("an attempt with ERROR() not 0", [ok_att % 1, (ok_att % 2).replace("error=0",
                                                                                 "error=-7"), off]),
            ("an attempt that left high speed on", [(ok_att % 1).replace("active=0", "active=1"),
                                                    off]),
            ("an attempt that returned non-zero", [(ok_att % 1).replace("ret=0", "ret=-1"), off]),
            ("an attempt line that does not parse", [ok_att % 1, "REC HS-ATTEMPT seq=2 garbled",
                                                     off]),
            ("no arm line", [ok_att % 1]),
            ("an arm line saying active=1", [ok_att % 1, off,
                                             "REC HS active=1 spi_hz=40_000_000 hp=4"]),
            ("no attempt line", [off])):
        _, _, scan = hs_log([], lines=lines)
        check("decline: %s is not a decline, whatever the wire shows" % name,
              scan.hs_decline is False)
    rows, _ = graded(setup_line(arm="HS") + [rline(ok_att % 1), rline(off)],
                     [recorder_capture(w21_call, 1, "W2", "FULL", 1, arm="HS", count=2)])
    r = d_row(rows, "W2", "FULL")
    check("decline: clean lines with no ring holding the CMD6 answer are not a decline, and the "
          "reason says so", r.status == ci.INVALID and "not graded as a decline" in r.reason
          and "no ring holds the CMD6 check" in r.reason, r.status + r.reason)

    rows, _, _ = hs_log([hs_cap("W2", "FULL", w21_call, count=2)])
    check("decline: a data capture labelled speed=default is graded, not refused for its speed",
          d_row(rows, "W2", "FULL").status == ci.VALID, d_row(rows, "W2", "FULL").reason)
    rows, _, _ = hs_log([hs_cap("W2", "FULL", w21_call, count=2, speed="high")])
    r = d_row(rows, "W2", "FULL")
    check("decline: a data capture labelled speed=high on a card that declined is INVALID",
          r.status == ci.INVALID and "declined high speed" in r.reason, r.status + r.reason)

    _, unmatched, _ = hs_log([hs_cap("SP1-E", "ENSURE", sp1_call(0x01), frozen_by="caller")])
    ens = [u for u in unmatched if "checked" in u]
    check("decline: an ENSURE window holding the decline is VALID, listed, not left unmatched",
          len(ens) == 1 and ens[0]["checked"] == ci.VALID
          and not [u for u in unmatched if "checked" not in u], str(unmatched))
    _, unmatched, _ = hs_log([hs_cap("SP1-E", "ENSURE", w21_call, frozen_by="caller")])
    ens = [u for u in unmatched if "checked" in u]
    check("decline: an ENSURE window holding some other call is INVALID at its order",
          len(ens) == 1 and ens[0]["checked"] == ci.INVALID and "order:" in ens[0]["why"],
          str(ens))
    log = os.path.join(tmp, "wire%d.log" % log_no[0])
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        code = ci.main([log, "--recorder-only", "--json"])
    summary = json.loads(out.getvalue())["summary"]
    check("decline: a failed ENSURE window fails the exit and is counted in the summary",
          code == 1 and summary["ensure_invalid"] == 1, "%s %s" % (code, summary))

    def ensure_tail(freeze_us):
        _, unmatched, _ = hs_log([hs_cap("SP1-E", "ENSURE", tail_call, frozen_by="caller",
                                         ring_blocks=60, wrapped=1, freeze_us=freeze_us)])
        return next(u for u in unmatched if "checked" in u)
    u = ensure_tail(5_000)
    check("decline: an ENSURE attempt that outran the ring and holds no command frame is NOT RUN "
          "BY DESIGN, naming both spans", u["checked"] == ci.NOT_RUN
          and "ran 5000 us to its freeze" in u["why"] and "no command frame" in u["why"], str(u))
    u = ensure_tail(20)
    check("decline: the same empty ring with a freeze inside its span is INVALID",
          u["checked"] == ci.INVALID and "order:" in u["why"], str(u))
    rows, _ = graded(setup_line(arm="HS") + [rline(ok_att % 1), rline(off)], [
        recorder_capture(sp1_call(0x01), 1, "SP1", "FULL", 1, arm="HS"),
        recorder_capture(tail_call, 2, "SP1", "FULL", 2, arm="HS", ring_blocks=60, wrapped=1,
                         freeze_us=5_000)])
    r = find(rows, "D", "SP1", "FULL", 320, 2)
    check("decline: the scored SP1 FULL row takes the same empty-tail rule as ENSURE",
          r.status == ci.NOT_RUN and "no command frame" in r.reason, r.status + r.reason)

    # The early window's tail needs the call to have outrun the ring.
    def wrapped_head(freeze_us):
        rows, _ = graded(setup_line(), [recorder_capture(
            w21_call, 1, "W2", "HEAD", 1, frozen_by="caller", dt_us=1200, call_us=900, count=2,
            ring_blocks=3840, wrapped=1, freeze_us=freeze_us)])
        return next(x for x in rows if x.arm == "A" and x.sid == "W2" and x.win == "HEAD"
                    and x.rep == 1)
    r = wrapped_head(900)
    check("early window: a wrapped ring from a call shorter than the ring is INVALID, not a tail",
          r.status == ci.INVALID and "short of the ring" in r.reason, r.status + r.reason)
    r = wrapped_head(1_500)
    check("early window: a wrapped ring from a call that reached the ring's span is judged as a "
          "tail", r.status == ci.NOT_RUN and "a tail of the expected" in r.reason,
          r.status + r.reason)

    rows, _ = graded(fp_setup, [fp([cmd_samples(24, 8195)], records=[])])
    r = row_of(rows, "FP", "FP", "DIAG")
    check("FP: no REC FP line is INVALID at the answer",
          r.status == ci.INVALID and r.reason.startswith("answer:") and "no REC FP line" in r.reason,
          r.reason)
    rows, _ = graded(fp_setup, [fp([cmd_samples(24, 8195), cmd_samples(24, 3)], records=fp_rec())])
    r = row_of(rows, "FP", "FP", "DIAG")
    check("FP: the format's last write in the ring must be probe 1's, not an earlier one",
          r.status == ci.INVALID and r.reason.startswith("order:") and "last CMD24" in r.reason,
          r.reason)
    rows, _ = graded(w_setup, [w2([cmd_samples(12), read_samples(7)])],
                     extra_before=[rline("[wire34] seq=9 read after -1, no-answer 0, CMD12 stops 1")])
    r = row_of(rows, "W34", "W2", "TIME")
    check("W2: a software line of another seq is not this capture's, and is INVALID",
          r.status == ci.INVALID and "seq=1" in r.reason, r.reason)

    # --- a partial W2 owes W2b -------------------------------------------------------------------
    rows, _ = graded(w_setup, [w2([read_samples(7)])], extra_before=soft)
    r2b = row_of(rows, "W34", "W2b", "FULL")
    check("a partial W2 makes W2b an owed row: MISSING, with the reason",
          row_of(rows, "W34", "W2", "TIME").status == ci.VALID and r2b is not None
          and r2b.status == ci.MISSING and "owed" in r2b.reason, str(r2b and r2b.reason))
    rows, _ = graded(w_setup, [w2([cmd_samples(12), read_samples(7)])], extra_before=soft)
    check("a whole W2 owes no W2b", row_of(rows, "W34", "W2b", "FULL") is None)
    rows, _ = graded(w_setup, [w2([read_samples(7)])], extra_before=soft, expect_groups=["W2"])
    r2b = row_of(rows, "W34", "W2b", "FULL")
    check("--expect-arms W2 with a partial W2 capture expects W2b as part of it: an owed MISSING row, "
          "and no W0 or W1 row", r2b is not None and r2b.status == ci.MISSING and "owed" in r2b.reason
          and {r.sid for r in rows} == {"W2", "W2b"}, str([(r.sid, r.status) for r in rows]))
    rows, _ = graded(w_setup, [w2([cmd_samples(12), read_samples(7)])], extra_before=soft,
                     expect_groups=["W2"])
    check("--expect-arms W2 with a whole W2 capture expects no W2b",
          {r.sid for r in rows} == {"W2"}, str([(r.sid, r.status) for r in rows]))
    rows, _ = graded(w_setup, [w2([read_samples(7)])], extra_before=soft, expect_groups=["all"])
    r2b = row_of(rows, "W34", "W2b", "FULL")
    check("--expect-arms all with a partial W2 capture expects W2b, saying it is owed",
          r2b is not None and r2b.status == ci.MISSING and "owed" in r2b.reason,
          str(r2b and r2b.reason))

    # --- pooling never hides an INVALID, and an unrecorded window is outranked by one ------------
    w0_bad = w("W0", "TIME", [cmd_samples(17, 9)])
    w0_ok = w("W0", "TIME", [cmd_samples(24, 9)])
    rows, un = graded(w_setup, [w0_bad, [l.replace("seq=1", "seq=2") for l in w0_ok]])
    r = row_of(rows, "W34", "W0", "TIME")
    check("a row with a VALID and an INVALID attempt says '2 attempts: 1 VALID, 1 INVALID (first INVALID: ...)'",
          r.status == ci.VALID and "2 attempts: 1 VALID, 1 INVALID (first INVALID: order:" in r.reason
          and not un, r.reason)
    rows, _ = graded(w_setup, [w0_bad, not_reached_capture(2, "W0")])
    r = row_of(rows, "W34", "W0", "TIME")
    check("an INVALID attempt outranks a WINDOW NOT REACHED one, and its reason is shown",
          r.status == ci.INVALID and r.reason.startswith("order:")
          and "1 WINDOW NOT REACHED" in r.reason, r.status + r.reason)
    shot = [write_log(tmp, "extra_%d.log" % i, oneshot_lines("read", "EXPORT_CAP+NEIGHBOUR_56+PROBE_STAMPED"))
            for i in range(3)]
    rows_x, un_x, _ = ci.inventory(table, shot, recorder=False)
    rs = [x for x in rows_x if x.sid == "read seam" and x.clk == 320]
    check("a capture past a one-shot row's repeats is a further attempt of it, not an unmatched capture",
          not [u for u in un_x if "more captures" in u["why"]]
          and "2 attempts" in rs[-1].reason and rs[-1].status == ci.VALID, rs[-1].reason)

    # --- an unmatched capture or a refused window still shows the group ran -----------------------
    title = [rline("* Test #2: FI rep 1 NEXT1: initCardOnly(), the program's first init")]
    rows, un = graded(fi_setup, [wire_capture([cmd_samples(12), cmd_samples(0)], 1, "FI", "FI",
                                              "NEXT1", clk=250, records=fi_records(1))],
                      extra_before=title)
    check("an FI capture at a clock no row has is unmatched, and the FI rows are MISSING",
          len(un) == 1 and row_of(rows, "FI", "FI", "NEXT1", 200).status == ci.MISSING
          and row_of(rows, "FI", "FIL", "FLUSH", 200) is None, str(un))
    rows, un = graded(w_setup, [w("W7", "TIME", [cmd_samples(24, 9)])])
    check("a WIRE34 capture whose id no row has marks the suite's groups as run: their rows are MISSING",
          len(un) == 1 and {x.sid for x in rows if x.arm == "W34"} == {"W0", "W1", "W2", "W2b"}
          and all(x.status == ci.MISSING for x in rows if x.arm == "W34"), str(un))
    rows, un = graded(ro_setup, [ro("RO-A1a", [GUARD] + reads3, ro_records(1, 3), guard_joined=1)])
    check("a partial RO session leaves the passes it lacks MISSING (and A2H NOT RUN BY DESIGN)",
          [x.status for x in rows if x.arm == "RO"].count(ci.MISSING) == 4
          and row_of(rows, "RO", "RO-A2H", "HEAD").status == ci.NOT_RUN)
    rows, _ = graded(ro_setup, [], expect_groups=["RO"])
    check("--expect-arms RO on a log with no RO capture lists every pass MISSING",
          [x.status for x in rows if x.arm == "RO"].count(ci.MISSING) == 5)
    rows, un = graded(w_setup, [[rline("REC CAPTURE seq=1 id=W2 row=W2 arm=WIRE34 clk=320_000_000 "
                                       "hp=7 hp_init=400 speed=default rep=1 win=REFUSED dt_us=0")]])
    r = row_of(rows, "W34", "W2", "TIME")
    check("a REFUSED capture grades its row WINDOW REFUSED, with no reading",
          r.status == ci.REFUSED and "nothing was recorded" in r.reason and not un,
          r.status + r.reason)
    redo = ci.recapture_list(rows)
    check("a WINDOW REFUSED row is on the re-capture list", any(g["scenario"] == "W2" for g in redo))
    rf = write_log(tmp, "wire_rf.log", w_setup + [rline(
        "REC CAPTURE seq=1 id=W2 row=W2 arm=WIRE34 clk=320_000_000 hp=7 hp_init=400 speed=default "
        "rep=1 win=REFUSED dt_us=0")])
    text = io.StringIO()
    with redirect_stdout(text):
        code = ci.main([rf, "--recorder-only", "--json"])
    parsed = json.loads(text.getvalue())
    check("the exit code is 1 with a WINDOW REFUSED row, and --json counts it",
          code == 1 and parsed["summary"]["window_refused"] == 1 and not parsed["summary"]["ok"],
          text.getvalue()[:200])
    text = io.StringIO()
    with redirect_stdout(text):
        ci.main([rf, "--recorder-only"])
    check("the summary line names a WINDOW REFUSED count when there is one",
          text.getvalue().rstrip().endswith("1 WINDOW REFUSED"), text.getvalue()[-100:])
    rows, un = graded(w_setup, [[rline("REC CAPTURE seq=1 id=W9 row=W9 arm=WIRE34 clk=320_000_000 hp=7 "
                                       "hp_init=400 speed=default rep=1 win=REFUSED dt_us=0")]])
    check("a REFUSED capture of an id no row has is unmatched and still marks the suite's groups",
          len(un) == 1 and any(x.arm == "W34" and x.status == ci.MISSING for x in rows), str(un))

    # --- groups are keyed by (arm, id), and a run with no label still shows its group ------------
    rows, un = graded(setup_line(), [recorder_capture(WRITE, 1, "W2", "BOGUS", 1)])
    check("an unmatched ordinary W2 (arm DEFAULT) does not mark the suite's WIRE34 group as run",
          len(un) == 1 and not any(x.arm == "W34" for x in rows), str(un))
    check("groups_for keys by arm and id: the suite's id on another arm marks nothing",
          ci.groups_for("DEFAULT", "W2") == set() and ci.groups_for("WIRE34", "W2") == {"W2"}
          and ci.groups_for("WIRE34", "W9") == {"W0", "W1", "W2", "W2b"}
          and ci.groups_for("FI", "FIL") == {"FIL"})
    rows, _ = graded(setup_line("RO", 320), [])
    check("a REC SETUP line of the RO arm with no capture marks RO as run: the passes are MISSING, A2H NOT RUN",
          [x.status for x in rows if x.arm == "RO"].count(ci.MISSING) == 5
          and row_of(rows, "RO", "RO-A2H", "HEAD").status == ci.NOT_RUN)
    rows, _ = graded(setup_line("FI", 200), [])
    check("a REC SETUP line of the FI arm with no test title marks FI and FIL",
          {x.sid for x in rows if x.arm == "FI"} == {"FI", "FIL"})
    rows, _ = graded(setup_line("FI", 200), [], extra_before=[
        rline("* Test #2: FIL rep 1 FLUSH: initCardOnly(), the first init")])
    check("and with the test title of FI_LATE it marks FI_LATE alone",
          {x.sid for x in rows if x.arm == "FI"} == {"FIL"})
    rows, _ = graded(setup_line("WIRE34", 320), [])
    check("a REC SETUP line of an arm the vehicle never prints it for marks nothing",
          not any(x.arm == "W34" for x in rows))
    rows, _ = graded(setup_line("FP", 320), [], extra_before=[rline(
        "REC FP NOT RUN: the recorder or the watcher did not start, so the card is not formatted unrecorded")])
    r = row_of(rows, "FP", "FP", "DIAG")
    check("a 'REC FP NOT RUN' line marks FP as run: its row is MISSING, with the vehicle's words as the reason",
          r is not None and r.status == ci.MISSING and "REC FP NOT RUN" in r.reason
          and "not formatted unrecorded" in r.reason, str(r and r.reason))

    # --- W2's software line is looked for only between the previous label and this one ----------
    other = wire_capture([cmd_samples(24, 9)], 2, "W0", "WIRE34", "TIME")
    rows, _ = graded(w_setup, [soft, other, w2([cmd_samples(12), read_samples(7)])])
    r = row_of(rows, "W34", "W2", "TIME")
    check("W2: a software line behind another capture's label is not this capture's, and is INVALID",
          r.status == ci.INVALID and "no [wire34] line between" in r.reason, r.reason)
    rows, _ = graded(w_setup, [w2([cmd_samples(12), read_samples(7)]), soft])
    r = row_of(rows, "W34", "W2", "TIME")
    check("W2: a software line printed after the label is not read",
          r.status == ci.INVALID and "no [wire34] line" in r.reason, r.reason)
    rows, _ = graded(w_setup, [[rline("[wire34] seq=9 read after 0, no-answer 0, CMD12 stops 0")] + soft
                               + [rline("unrelated")], w2([cmd_samples(12), read_samples(7)])])
    check("W2: the nearest [wire34] line before the label is the one used",
          row_of(rows, "W34", "W2", "TIME").status == ci.VALID)
    rows, _ = graded(w_setup, [soft + [rline("[wire34] seq=9 read after 0, no-answer 0, CMD12 stops 0")],
                               w2([cmd_samples(12), read_samples(7)])])
    r = row_of(rows, "W34", "W2", "TIME")
    check("W2: when the nearest [wire34] line carries another seq it is INVALID, whatever precedes it",
          r.status == ci.INVALID and "carries seq=9" in r.reason, r.reason)

    # --- an unrecorded window on an ordinary multi-window scenario is not graded ----------------
    rows, un = graded(setup_line(), [not_reached_capture(1, "W1", arm="DEFAULT")])
    check("a NOT_REACHED capture of an ordinary scenario with several windows is unmatched, naming the ambiguity",
          len(un) == 1 and "ambiguous" in un[0]["why"] and "HEAD, FULL" in un[0]["why"]
          and not any(x.status == ci.NOT_REACHED for x in rows), str(un))

    # --- the report keeps its columns, and --recorder-only keeps its one-shot behaviour ----------
    rows, _ = graded(w_setup, [not_reached_capture(1, "W2")])
    text = ci.render(rows, [], [], [])
    row_line = next((l for l in text.splitlines() if l.startswith("NOT REACHED")), "")
    check("the text report shows NOT REACHED in the 17-column status field and keeps its columns",
          row_line.startswith("NOT REACHED       W34") and "WINDOW NOT REACHED" not in row_line
          and any(x.status == ci.NOT_REACHED for x in rows), row_line)
    check("the JSON keeps the full status name", ci.NOT_REACHED == "WINDOW NOT REACHED"
          and ci.REFUSED == "WINDOW REFUSED" and ci.DISPLAY_STATUS[ci.REFUSED] == "WIN REFUSED")
    one = [write_log(tmp, "ro_shot_%d.log" % i, oneshot_lines("read", "EXPORT_CAP+NEIGHBOUR_56+PROBE_STAMPED"))
           for i in range(2)]
    _, un_ro, _ = ci.inventory(table, one, oneshot=False)
    check("with no one-shot rows expected every one-shot capture is listed unmatched, as before",
          len(un_ro) == 2 and all("0 repeats" in u["why"] for u in un_ro), str(un_ro))


def main():
    tmp = tempfile.mkdtemp(prefix="capinv-")
    try:
        _run(tmp)
        _wire(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for name in PASSED:
        print("  PASS  %s" % name)
    for name, why in FAILED:
        print("  FAIL  %s -- %s" % (name, why))
    print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
