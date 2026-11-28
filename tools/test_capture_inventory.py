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

Run:  python3 tools/test_capture_inventory.py
"""

import io
import json
import os
import shutil
import sys
import tempfile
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
| I8 | N/A | SDSC only |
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
                     stack=1, match=1, status=0, expect=0, drop_row=None, reference=None):
    """The lines the vehicle prints for one capture: the guard's segment, then the call's."""
    model = tre.RecorderModel()
    model.burst(GUARD, gap=5_000)
    model.burst(call.samples, gap=2_000)
    hp = hp if hp else (7 if clk == 320 else 5)
    frozen_by = frozen_by or ("caller" if win in ("FULL", "FULLB") else "watcher")
    label = ("seq=%d id=%s row=%s arm=%s clk=%d_000_000 hp=%d hp_init=400 speed=default rep=%d "
             "win=%s dt_us=0" % (seq, cid, cid, arm, clk, hp, rep, win))
    victim = None
    if drop_row:
        victim = (model.segments[1]["abs_start"] + 300) // 16
    lines = model.labelled(label, drop_ring_row=victim)
    crc = synth.crc16_ccitt_zero(reference if reference else call.reference)
    extra = [
        STAMP + "Cog1  REC READING seq=%d segs=2 stage=10 done=1 frozen_by=%s freeze_us=1000 "
        "call_us=900 segs_in_call=1 guard_joined=1 wrapped=0 ring_dump=%d w_target=-1\n"
        % (seq, frozen_by, model.written_prefix()),
        STAMP + "Cog1  REC HEALTH seq=%d guard_changed=0 table_changed=0 cog7_stack=%d guard_on=1\n"
        % (seq, stack),
        STAMP + "Cog1  REC ANSWER seq=%d id=%s status=%d expect=%d match=%d count=0 errs=0 "
        "crc16=$%04X crc16_2=$0000 crc16_3=$0000 aux=0\n" % (seq, cid, status, expect, match, crc),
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
                  hs_line=None, truncate_after_response=False):
    cfg = tre.small_cfg(sysclk=clk * 1_000_000, payload=payload,
                        arm=arm_tokens, header_extra={"gates": gates, "fixstamp": "0",
                                                      "guard": "intact"})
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
    check("the span is taken modulo 2^32, across a CT wrap",
          ci.window_outlives_segment("L6200", lbl, wrap_seg, caller) is not None)
    check("a HEAD/MID window or a watcher freeze is never excused",
          ci.window_outlives_segment("HEAD", lbl, short_seg, caller) is None
          and ci.window_outlives_segment("L6200", lbl, short_seg, {"frozen_by": "watcher"}) is None
          and ci.window_outlives_segment("L6200", lbl, [], caller) is None)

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


def main():
    tmp = tempfile.mkdtemp(prefix="capinv-")
    try:
        _run(tmp)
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
