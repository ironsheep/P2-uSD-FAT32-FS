#!/usr/bin/env python3
"""Tests for log_decode.py, against records and transcripts built here the way the logger's
cog and the instrument's printer produce them.

What is asserted: the CRC7 against the spec's own worked frames, and a single flipped bit in
each reads BAD; every end kind and every flag prints; transcripts carry PNut-Term timestamps,
the instrument's `CogN` prefix and unrelated lines between the blocks; the changed list merges
contiguous writes, follows an erase sequence and its breaks, widens a short CMD25 after ACMD23
into a POSSIBLY range and reads byte addresses; the header says INCOMPLETE on overflow, on a
LOST record and on a lost row; an empty capture says NO CLOCK SEEN; the CRC16 fold matches a
hand-computed example; and the flash-safety rule for a drive-pattern table (P60 never changes
while P61 is low) accepts a generated frame pattern and rejects each way of breaking it.

Run:  python3 tools/test_log_decode.py
"""

import io
import json
import os
import struct
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import log_decode as ld  # noqa: E402
import rec_extract  # noqa: E402

PASSED = []
FAILED = []

CLK = 320_000_000
COG = 3
STAMP = "[2026-12-05T10:00:00.000] "


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
    else:
        FAILED.append((name, detail))


# --------------------------------------------------------------------------------------
# Building records and transcripts
# --------------------------------------------------------------------------------------

def good_crc_byte(n, arg):
    return (ld.crc7(ld.frame_bits(n, arg)) << 1) | 1


def cmd(op, arg=0, blocks=0, fold=0, end=ld.END_NONE, flags=ld.FLAG_FRAMED, ct=0, crc_byte=None):
    """A CMD record's 16 bytes. The CRC byte is the right one unless crc_byte is given."""
    if crc_byte is None:
        crc_byte = good_crc_byte(op & 0x3F, arg)
    l1 = (ld.T_CMD << 28) | (end << 24) | (crc_byte << 16) | (flags << 8) | op
    return struct.pack("<4I", ct, l1, arg, (fold << 16) | blocks)


def other(rtype, l2=0, l3=0, ct=0, end=0, low=0):
    return struct.pack("<4I", ct, (rtype << 28) | (end << 24) | low, l2, l3)


def lost(where, n, nbytes, raw, op=0, crc=0, flags=ld.FLAG_FRAMED, ct=0):
    """A LOST record as the firmware documents it: long 1 = type 3, END_LOST 6, the CRC byte
    received, the flags and the op; long 2 the last four raw bytes with the oldest in [31:24];
    long 3 where in [23:16], n in [15:8] and the frame's bytes received in [7:0]."""
    l1 = (3 << 28) | (6 << 24) | (crc << 16) | (flags << 8) | op
    l2 = (raw[0] << 24) | (raw[1] << 16) | (raw[2] << 8) | raw[3]
    return struct.pack("<4I", ct, l1, l2, (where << 16) | (n << 8) | nbytes)


def time_rec(epoch, ct):
    """A TIME record: long 0 the CT of the record that follows it, long 2 the epoch."""
    return struct.pack("<4I", ct, 4 << 28, epoch, 0)


LAYOUT_WORD = (0xB2 << 24) | (1 << 16) | 16


def meta_block(magic=ld.LOG_MAGIC, layout=LAYOUT_WORD, keep=0xFFFF_FFFF):
    """The LOG META bytes in the firmware's order: 16 notes (magic, own address, record address,
    depth, protocol, rx, clock pad, rx miso, mosi, cs, sck, miso, keep, clkfreq, record bytes,
    unused), then 18 control longs of which the last is the layout word."""
    notes = [magic, 0x1000, 0x1088, 65536, 1, 56, 55, 0xFFFF_FFFF, 59, 60, 61, 58, keep, CLK, 16, 0]
    ctl = [0] * 17 + [layout]
    return struct.pack("<34I", *(notes + ctl))


def write1(sector, ct=0, crc16=0x1111):
    return cmd(24, sector, 1, crc16, ld.END_SINGLE_DONE, ct=ct)


def write_run(sector, blocks, fold=0x2222, ct=0):
    return cmd(25, sector, blocks, fold, ld.END_STOP_TRAN, ct=ct)


def reading_line(records, overflow=0, runts=0, losts=0):
    return ("LOG READING seq=1 records=%d overflow=%d runts=%d losts=%d stage=10 done=1 "
            "frozen_by=caller epoch=0" % (records, overflow, runts, losts))


def transcript(recs, overflow=0, runts=0, losts=0, label=True, reading=True, drop_row=None,
               cog=COG, meta=True, magic=ld.LOG_MAGIC, noise=True, layout=LAYOUT_WORD,
               keep=0xFFFF_FFFF):
    """The transcript lines a program prints for a capture of `recs` (a list of 16-byte
    records): label, reading, META and RECORDS blocks, each line after the debugger's
    timestamp and `CogN  ` prefix, with unrelated lines between. The label is the form the
    firmware's format gives: decimals of four digits or more grouped by underscores, a trailing
    space, then the caller's words."""
    lines = []
    if noise:
        lines.append(STAMP + "Cog0  starting test")
    if label:
        lines.append(STAMP + "Cog%d  LOG CAPTURE seq=1 clk=%s proto=SD rx=56 data=59 clkpad=55 "
                     "cs=60 rxmiso=-1 depth=65_536 raw writes" % (cog, "{:,}".format(CLK).replace(",", "_")))
    if reading:
        lines.append(STAMP + "Cog%d  " % cog + reading_line(len(recs), overflow, runts, losts))
    if meta:
        lines.extend(rec_extract.render_dump("LOG META #$0000_0088",
                                             meta_block(magic, layout, keep), cog, STAMP))
        if noise:
            lines.append(STAMP + "Cog0  mid-dump chatter")
    if recs:
        data = b"".join(recs)
        block = rec_extract.render_dump("LOG RECORDS #$%04X_%04X" % (len(data) >> 16,
                                                                    len(data) & 0xFFFF),
                                        data, cog, STAMP)
        if drop_row is not None:
            del block[1 + drop_row]
        lines.extend(block)
    if noise:
        lines.append(STAMP + "Cog0  done")
    return lines


def run_tool(lines, *args):
    """(exit code, stdout, stderr) of log_decode.main on a transcript written to a file."""
    fd, path = tempfile.mkstemp(suffix=".log", prefix="logdec-")
    os.close(fd)
    try:
        with open(path, "w") as handle:
            handle.write("\n".join(lines) + "\n")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = ld.main([path] + list(args))
        return code, out.getvalue(), err.getvalue()
    finally:
        os.remove(path)


def section(out, name):
    """The lines of one section (CHANGED / SUSPECT / NOT CHANGED) of the list."""
    lines = out.splitlines()
    heads = [i for i, ln in enumerate(lines)
             if ln.startswith(("CHANGED", "SUSPECT", "NOT CHANGED"))]
    for k, i in enumerate(heads):
        if lines[i].startswith(name):
            end = heads[k + 1] if k + 1 < len(heads) else len(lines)
            return [ln for ln in lines[i:end] if ln.strip()]
    return []


def has_line(lines, *needles):
    return any(all(n in ln for n in needles) for ln in lines)


# --------------------------------------------------------------------------------------
# CRC7
# --------------------------------------------------------------------------------------

SPEC_FRAMES = (
    # (name, 40 protected bits as the spec prints them, the spec's CRC7), spec lines 9866-9868
    ("CMD0", "01" + "000000" + "0" * 32, "1001010"),
    ("CMD17", "01" + "010001" + "0" * 32, "0101010"),
    ("response of CMD17", "00" + "010001" + "00000000000000000000100100000000", "0110011"),
)


def test_crc7():
    check("CMD0 frame $40 00 00 00 00 gives CRC7 $4A and byte $95 (spec line 27487)",
          ld.crc7(ld.frame_bits(0, 0)) == 0x4A and good_crc_byte(0, 0) == 0x95)
    for name, bits, expect in SPEC_FRAMES:
        value = int(bits, 2)
        check("spec CRC7 example %s reads %s" % (name, expect),
              len(bits) == 40 and ld.crc7(value) == int(expect, 2),
              "got %07d" % int(bin(ld.crc7(value))[2:]))
        flips = [i for i in range(40) if ld.crc7(value ^ (1 << i)) == int(expect, 2)]
        check("spec example %s: one flipped bit anywhere in the 40 changes the CRC7" % name,
              not flips, "undetected at bits %s" % flips)
    # a record whose CRC byte is right reads ok; the argument, the index or the CRC byte
    # flipped by one bit reads BAD
    good = ld.Record(0, cmd(17, 0x1234))
    check("a CMD17 record with its true CRC byte reads ok", good.crc7_ok())
    flipped_arg = ld.Record(0, cmd(17, 0x1234 ^ 0x40, crc_byte=good_crc_byte(17, 0x1234)))
    flipped_crc = ld.Record(0, cmd(17, 0x1234, crc_byte=good_crc_byte(17, 0x1234) ^ 0x10))
    flipped_idx = ld.Record(0, cmd(18, 0x1234, crc_byte=good_crc_byte(17, 0x1234)))
    no_end = ld.Record(0, cmd(17, 0x1234, crc_byte=good_crc_byte(17, 0x1234) & 0xFE))
    check("a flipped argument bit, CRC bit, index bit and a clear end bit each read BAD",
          not (flipped_arg.crc7_ok() or flipped_crc.crc7_ok() or flipped_idx.crc7_ok()
               or no_end.crc7_ok()))
    code, out, _ = run_tool(transcript([cmd(24, 7, 1, 1, ld.END_SINGLE_DONE,
                                            crc_byte=good_crc_byte(24, 7 ^ 1))]))
    check("a record whose argument changed after the CRC prints crc7=BAD", "crc7=BAD" in out)


# --------------------------------------------------------------------------------------
# Record lines: end kinds, flags, other types, times
# --------------------------------------------------------------------------------------

def test_lines():
    # one record per end kind, through the whole tool
    kinds = [cmd(25, 100 + k, 1, 0x10 + k, k, ct=k) for k in range(7)]
    code, out, _ = run_tool(transcript(kinds), "--no-merge")
    lines = [ln for ln in out.splitlines() if ln.startswith("#")]
    check("one line per record", len(lines) == 7, str(len(lines)))
    expected = ["", "end=CS_RISE", "end=$FD", "end=NEXT_CMD", "end=SINGLE_DONE", "end=FREEZE",
                "end=LOST"]
    for k, token in enumerate(expected):
        line = lines[k]
        ok = (token in line) if token else ("end=" not in line)
        check("end kind %s prints %r" % (ld.END_NAMES[k], token or "no end"), ok, line)
    check("a CMD25 line has the design's form",
          has_line(lines[2:3], "#2 t=+", "CMD25 WRITE_MULTIPLE_BLOCK arg=$0000_0066",
                   "sector 102", "x1", "end=$FD", "fold=$0012", "crc7=ok"), lines[2])
    # one record per flag
    for bit, word in ld.FLAG_WORDS:
        code, out, _ = run_tool(transcript([cmd(24, 9, 1, 1, ld.END_SINGLE_DONE,
                                                flags=ld.FLAG_FRAMED | bit)]))
        check("flag %s prints" % word, word in out.splitlines()[next(
            i for i, ln in enumerate(out.splitlines()) if ln.startswith("#0"))])
    code, out, _ = run_tool(transcript([cmd(24, 9, 1, 1, ld.END_SINGLE_DONE)]))
    check("a plain framed record prints no flag word",
          not any(w in out.splitlines()[next(i for i, ln in enumerate(out.splitlines())
                                             if ln.startswith("#0"))] for _, w in ld.FLAG_WORDS))
    # other record types
    recs = [other(ld.T_NOTE, 7, ct=10),
            lost(ld.LOST_AT_OP, 0, 2, (0xFF, 0xFF, 0x00, 0xFF), ct=20),
            cmd(64 + 23, 32, ct=30),
            cmd(13, 0, ct=40)]
    code, out, _ = run_tool(transcript(recs, losts=1))
    check("a NOTE record prints its tag", "NOTE tag=7" in out)
    check("a LOST record prints where, n, the bytes received and the raw bytes oldest first",
          "LOST at=OP n=0 bytes=2 raw=$FF,$FF,$00,$FF" in out, out)
    check("a LOST record's END_LOST end is not printed as a CMD end", "end=" not in
          [ln for ln in out.splitlines() if "LOST at=" in ln][0])
    # the other LOST places and the fields of long 1, each from the documented layout
    code, out_lost, _ = run_tool(transcript([
        lost(ld.LOST_AT_ARG, 3, 4, (0x12, 0x34, 0x56, 0x78), op=17, flags=ld.FLAG_FRAMED | ld.FLAG_REALIGNED),
        lost(ld.LOST_AT_CRC, 0, 6, (0x00, 0x00, 0x10, 0x94), op=64 + 23, crc=0x94),
        lost(ld.LOST_AT_IDLE, 0, 0, (0xFF, 0xFF, 0xFF, 0x3A), flags=0)], losts=3))
    lost_lines = [ln for ln in out_lost.splitlines() if "LOST at=" in ln]
    check("LOST at ARG with n 3, 4 bytes, op 17 and the realigned flag",
          has_line(lost_lines, "LOST at=ARG n=3 bytes=4 raw=$12,$34,$56,$78 op=17 realigned"),
          str(lost_lines))
    check("LOST at CRC with an ACMD op and the CRC byte as received",
          has_line(lost_lines, "LOST at=CRC n=0 bytes=6 raw=$00,$00,$10,$94 op=87 crc=$94"),
          str(lost_lines))
    check("LOST at IDLE, a byte that was not idle, 0 bytes of a frame",
          has_line(lost_lines, "LOST at=IDLE n=0 bytes=0 raw=$FF,$FF,$FF,$3A"), str(lost_lines))
    check("an ACMD record is named ACMD and a CMD13 is SEND_STATUS",
          "ACMD23 SET_WR_BLK_ERASE_COUNT" in out and "CMD13 SEND_STATUS arg=$0000_0000" in out)
    # time: relative to the first record, from CT and clk; a TIME record carries the epoch
    recs = [cmd(13, ct=1000), cmd(13, ct=1000 + 3_200_000)]
    code, out, _ = run_tool(transcript(recs))
    check("the first record is t=+0 and the next is 10 ms later at 320 MHz",
          "t=+0.000000ms" in out and "t=+10.000000ms" in out, out)
    # the TIME record is written just before the first record of the new epoch and carries that
    # record's CT in long 0 and the epoch in long 2
    wrap = [cmd(13, ct=0xFFFF_FF00), time_rec(1, 0x10), cmd(13, ct=0x10), cmd(13, ct=0x20)]
    lines = transcript(wrap)
    lines = [ln.replace("clk=320_000_000", "clk=1000") for ln in lines]
    code, out, _ = run_tool(lines)
    shown = [ln for ln in out.splitlines() if ln.startswith("#")]
    check("a TIME record's epoch carries t across the CT wrap (272 clk at clk=1000)",
          has_line(shown[2:3], "t=+272.000000ms") and has_line(shown[1:2], "TIME epoch=1"), out)
    check("the TIME record is stamped with the time of the record that follows it",
          shown[1].split()[1] == shown[2].split()[1], str(shown))
    check("a record after the TIME record keeps the new epoch (288 clk)",
          has_line(shown[3:4], "t=+288.000000ms"), str(shown))
    # the transcript forms: no timestamp, other cog numbers, no noise
    code, out, _ = run_tool(transcript([write1(5)], cog=7, noise=False))
    check("the capture reads on another cog number with no unrelated lines",
          "sector 5" in out and code == 0, out)
    plain = [ln.replace(STAMP, "") for ln in transcript([write1(5)])]
    code, out, _ = run_tool(plain)
    check("the capture reads with no timestamps at all", "sector 5" in out and code == 0)
    code, out, _ = run_tool([ln.replace("clk=320_000_000", "") for ln in
                             transcript([write1(5), write1(6, ct=64)])])
    check("a label with no clk falls back to sysclks", "t=+64clk" in out, out)


# --------------------------------------------------------------------------------------
# The changed list
# --------------------------------------------------------------------------------------

def test_lists():
    # contiguous CMD24s merge; a gap does not
    code, out, _ = run_tool(transcript([write1(100), write1(101), write1(102), write1(200)]))
    changed = section(out, "CHANGED")
    check("contiguous CMD24s merge into one range",
          has_line(changed, "WRITE", "sectors 100..102", "(3)", "CMD24 #0,#1,#2"), str(changed))
    check("a non-contiguous CMD24 is its own entry",
          has_line(changed, "WRITE", "sector  200", "(1)", "CMD24 #3", "crc16=$1111"),
          str(changed))
    code, out, _ = run_tool(transcript([write1(100), write1(101)]), "--no-merge")
    check("--no-merge keeps one entry per command",
          len([ln for ln in section(out, "CHANGED") if "WRITE" in ln]) == 2)
    # a CMD25 then CMD12
    code, out, _ = run_tool(transcript([write_run(32768, 8, 0x1A2B), cmd(12, 0, ct=5)]))
    changed = section(out, "CHANGED")
    check("a CMD25 x8 then CMD12 lists one WRITE of 8 sectors with its fold",
          has_line(changed, "WRITE", "sectors 32768..32775", "(8)", "CMD25 #0", "fold=$1A2B")
          and len([ln for ln in changed if "WRITE" in ln]) == 1, str(changed))
    check("CMD12 adds no entry and no SUSPECT", section(out, "SUSPECT")[1:] == ["  (none)"], out)
    # the erase triple, with a CMD13 between
    erase = [cmd(32, 65536, ct=1), cmd(13, ct=2), cmd(33, 65663, ct=3), cmd(38, 0, ct=4)]
    code, out, _ = run_tool(transcript(erase))
    changed = section(out, "CHANGED")
    check("CMD32, CMD13, CMD33, CMD38 lists ERASE 65536..65663 (128)",
          has_line(changed, "ERASE", "sectors 65536..65663", "(128)", "CMD32/33/38 #0,#2,#3"),
          str(changed))
    check("the erase triple raises no SUSPECT", section(out, "SUSPECT")[1:] == ["  (none)"])
    triple = [cmd(32, 65536, ct=1), cmd(33, 65663, ct=2), cmd(38, 0, ct=3)]
    code, out, _ = run_tool(transcript(triple))
    check("an unbroken triple prints its record numbers as a range",
          has_line(section(out, "CHANGED"), "CMD32/33/38 #0-#2"), str(section(out, "CHANGED")))
    broken = [cmd(32, 65536, ct=1), cmd(17, 5, ct=2), cmd(33, 65663, ct=3), cmd(38, 0, ct=4)]
    code, out, _ = run_tool(transcript(broken))
    check("the triple broken by a CMD17 is SUSPECT out of sequence and not CHANGED",
          has_line(section(out, "SUSPECT"), "ERASE", "out of sequence")
          and not has_line(section(out, "CHANGED"), "ERASE"), out)
    # ACMD23 then a short CMD25
    short = [cmd(55, 0, ct=1), cmd(64 + 23, 32, ct=2), cmd(55, 0, ct=3),
             write_run(40000, 8, 0x0A0A, ct=4)]
    code, out, _ = run_tool(transcript(short))
    changed = section(out, "CHANGED")
    check("ACMD23 32 then a CMD25 that stopped at 8 lists WRITE 8 and POSSIBLY 24",
          has_line(changed, "WRITE", "sectors 40000..40007", "(8)")
          and has_line(changed, "POSSIBLY", "sectors 40008..40031", "(24)", "ACMD23 #1 named 32",
                       "CMD25 #3 stopped at 8"), str(changed))
    full = [cmd(64 + 23, 8, ct=1), write_run(40000, 8, ct=2)]
    code, out, _ = run_tool(transcript(full))
    check("a CMD25 that sent all the named blocks lists no POSSIBLY",
          not has_line(section(out, "CHANGED"), "POSSIBLY"))
    twice = [cmd(64 + 23, 32, ct=1), write_run(100, 8, ct=2), write_run(500, 8, ct=3)]
    code, out, _ = run_tool(transcript(twice))
    check("an ACMD23 widens only the CMD25 right after it",
          len([ln for ln in section(out, "CHANGED") if "POSSIBLY" in ln]) == 1)
    # --byte-addressed
    code, out, _ = run_tool(transcript([write1(512 * 77), write_run(512 * 100, 2)]),
                            "--byte-addressed")
    check("--byte-addressed divides the argument by 512",
          has_line(section(out, "CHANGED"), "sector  77", "(1)")
          and has_line(section(out, "CHANGED"), "sectors 100..101"), out)
    code, out, _ = run_tool(transcript([write1(512 * 77 + 3)]), "--byte-addressed")
    check("a byte address that is not a multiple of 512 is SUSPECT",
          has_line(section(out, "SUSPECT"), "byte address not a multiple of 512"), out)
    code, out, _ = run_tool(transcript([write1(32768)]))
    check("without the flag the argument is the sector", "sector  32768" in out)
    # partial block, bad CRC, no data token, flags that make a record suspect
    part = cmd(25, 0x8000_0200, 2, 0x3333, ld.END_CS_RISE, flags=ld.FLAG_FRAMED | ld.FLAG_PARTIAL)
    code, out, _ = run_tool(transcript([part]))
    check("a CMD25 cut in its third block lists 2 WRITE and the third SUSPECT",
          has_line(section(out, "CHANGED"), "sectors 2147484160..2147484161", "(2)")
          and has_line(section(out, "SUSPECT"), "sector  2147484162", "partial block"), out)
    code, out, _ = run_tool(transcript([cmd(24, 12345, 1, 9, ld.END_SINGLE_DONE,
                                            crc_byte=good_crc_byte(24, 12344))]))
    check("a CMD24 with a bad CRC7 is SUSPECT and not CHANGED",
          has_line(section(out, "SUSPECT"), "WRITE", "sector  12345", "crc7=BAD")
          and not has_line(section(out, "CHANGED"), "WRITE"), out)
    for bit, word in ((ld.FLAG_ALIGN_RISK, "align?"), (ld.FLAG_BLOCKLEN, "blocklen?")):
        code, out, _ = run_tool(transcript([cmd(24, 9, 1, 1, ld.END_SINGLE_DONE,
                                                flags=ld.FLAG_FRAMED | bit)]))
        check("a record flagged %s is SUSPECT" % word,
              has_line(section(out, "SUSPECT"), "WRITE", word)
              and not has_line(section(out, "CHANGED"), "WRITE"), out)
    code, out, _ = run_tool(transcript([cmd(24, 9, 1, 1, ld.END_SINGLE_DONE, flags=0)]))
    check("a record that was not framed is SUSPECT",
          has_line(section(out, "SUSPECT"), "WRITE", "unframed"), out)
    code, out, _ = run_tool(transcript([cmd(25, 9, 2, 1, ld.END_LOST)]))
    check("a record that ended LOST is SUSPECT",
          has_line(section(out, "SUSPECT"), "WRITE", "ended LOST"), out)
    code, out, _ = run_tool(transcript([cmd(24, 500, 0, 0, ld.END_NEXT_CMD)]))
    check("a CMD24 with no complete block is NOT CHANGED",
          has_line(section(out, "NOT CHANGED"), "CMD24 #0 sector 500",
                   "no data token followed (end=NEXT_CMD)")
          and not has_line(section(out, "CHANGED"), "WRITE"), out)
    code, out, _ = run_tool(transcript([cmd(27, 0, 1, 5, ld.END_SINGLE_DONE),
                                        cmd(42, 0, 1, 5, ld.END_SINGLE_DONE)]))
    check("CMD27 and CMD42 are listed by name, not as sectors",
          has_line(section(out, "CHANGED"), "PROGRAM_CSD", "CMD27 #0")
          and has_line(section(out, "CHANGED"), "LOCK_UNLOCK", "CMD42 #1")
          and not has_line(section(out, "CHANGED"), "sector"), out)
    code, out, _ = run_tool(transcript([cmd(17, 5, ct=1), cmd(18, 5, ct=2), cmd(13, ct=3)]))
    check("reads and status commands are lines but never in the list",
          section(out, "CHANGED")[1:] == ["  (none)"] and "CMD17 READ_SINGLE_BLOCK" in out)
    code, out, _ = run_tool(transcript([write1(100), write1(101), write1(102)]), "--changed-only")
    check("--changed-only prints the list and no record lines",
          "CHANGED (complete" in out and "#0 t=" not in out and "CMD24 WRITE_BLOCK" not in out,
          out)
    code, out, _ = run_tool(transcript([write1(100), write_run(300, 4, 0xBEEF)]), "--json")
    data = json.loads(out)["captures"][0]
    check("--json carries records and the list",
          len(data["records"]) == 2 and data["changed"][1]["count"] == 4
          and data["records"][1]["crc7_ok"] is True and data["complete"] is True, out)


# --------------------------------------------------------------------------------------
# Completeness, empty logs, damaged transcripts
# --------------------------------------------------------------------------------------

def test_completeness():
    recs = [write1(100), write1(300)]
    code, out, _ = run_tool(transcript(recs, overflow=0))
    check("overflow 0 reads complete and exits 0",
          "CHANGED (complete: overflow=0 losts=0)" in out and code == 0, out)
    code, out, _ = run_tool(transcript(recs, overflow=1))
    check("overflow 1 reads INCOMPLETE and exits 1",
          "CHANGED (INCOMPLETE: overflow=1 losts=0)" in out and code == 1, out)
    with_lost = [write1(100), lost(ld.LOST_AT_IDLE, 0, 0, (0xFF, 0xFF, 0xFF, 0x3A), flags=0, ct=5)]
    code, out, _ = run_tool(transcript(with_lost, losts=0))
    check("a LOST record in the stream flips the header to INCOMPLETE",
          "INCOMPLETE" in out and "losts=1" in out and code == 1, out)
    code, out, _ = run_tool(transcript(recs, losts=2))
    check("the reading's LOST count flips the header to INCOMPLETE",
          "INCOMPLETE: overflow=0 losts=2" in out, out)
    check("a LOST record is listed under SUSPECT",
          has_line(section(run_tool(transcript(with_lost))[1], "SUSPECT"), "LOST", "at=IDLE"))
    # LOG_KEEP: bit g keeps opcodes 8g..8g+7; a drop of a group the list reads is incomplete
    code, out, _ = run_tool(transcript(recs, keep=0xFFFF_FFFF & ~(1 << 3)))
    check("a keep mask that drops CMD24/25's group 3 reads INCOMPLETE and names the group",
          "INCOMPLETE" in out and "keep-dropped-groups=3" in out and code == 1, out)
    code, out, _ = run_tool(transcript(recs, keep=0xFFFF & ~(1 << 10) & ~(1 << 4)))
    check("a keep mask that drops ACMD23's group 10 and CMD32..39's group 4 names both",
          "keep-dropped-groups=4,10" in out, out)
    code, out, _ = run_tool(transcript(recs, keep=0xFFFF & ~(1 << 0) & ~(1 << 1)))
    check("a keep mask that drops only groups the list does not read stays complete",
          "CHANGED (complete" in out and code == 0, out)
    code, out, _ = run_tool(transcript(recs, keep=0x0000_FFFF))
    check("the unused bits 16..31 of the keep mask are not groups", "complete" in out
          and "keep-dropped" not in out, out)
    code, out, _ = run_tool(transcript(recs, reading=False))
    check("a capture with no reading line cannot claim complete",
          "INCOMPLETE: overflow=?" in out, out)
    code, out, _ = run_tool(transcript(recs, drop_row=1))
    check("a lost transcript row names the missing records and is INCOMPLETE",
          "MISSING" in out and "INCOMPLETE" in out and "missing=" in out and code == 1, out)
    # empty log
    code, out, _ = run_tool(transcript([], runts=0))
    check("0 records and 0 runts says NO CLOCK SEEN and exits 1",
          "NO CLOCK SEEN: check the receiver and the clock pad" in out and code == 1, out)
    code, out, _ = run_tool(transcript([], runts=4))
    check("0 records with runts does not say NO CLOCK SEEN",
          "NO CLOCK SEEN" not in out, out)
    code, out, _ = run_tool(transcript(recs))
    check("a capture with records does not say NO CLOCK SEEN", "NO CLOCK SEEN" not in out)
    # refusals
    code, out, err = run_tool(transcript(recs, magic=0x1234_5678))
    check("a META block without the LOG1 magic is refused with exit 2",
          code == 2 and "magic" in err, err)
    code, out, err = run_tool(transcript(recs, layout=(0xB1 << 24) | (1 << 16) | 16))
    check("a control block whose layout tag is not $B2 is refused with exit 2",
          code == 2 and "tag" in err and "$B1" in err, err)
    code, out, err = run_tool(transcript(recs, layout=(0xB2 << 24) | (2 << 16) | 16))
    check("a layout word naming another protocol is refused",
          code == 2 and "protocol" in err, err)
    code, out, err = run_tool(transcript(recs, layout=(0xB2 << 24) | (1 << 16) | 32))
    check("a layout word with another record size is refused",
          code == 2 and "record" in err, err)
    full = transcript(recs)
    head = next(i for i, ln in enumerate(full) if "LOG RECORDS" in ln)
    code, out, err = run_tool(full[:head])
    check("a reading that counts records with no RECORDS block is refused",
          code == 2 and "no '** LOG RECORDS:' block" in err, err)
    code, out, err = run_tool(["nothing here"])
    check("a transcript with no log at all is an empty capture and exits 1",
          code == 1 and "NO CLOCK SEEN" in out)
    # two captures in one transcript
    two = transcript([write1(100)]) + transcript([write1(200)])
    code, out, _ = run_tool(two)
    check("two captures in one transcript are decoded each on its own",
          out.count("=== capture") == 2 and "sector  100" in out and "sector  200" in out, out)


# --------------------------------------------------------------------------------------
# The fold
# --------------------------------------------------------------------------------------

def test_fold():
    # by hand: f1 = 0x1234; f2 = rol(0x1234) ^ 0xABCD = 0x2468 ^ 0xABCD = 0x8FA5;
    # f3 = rol(0x8FA5) ^ 0x0F0F = 0x1F4B ^ 0x0F0F = 0x1044
    crcs = [0x1234, 0xABCD, 0x0F0F]
    check("the fold of three CRC16s is the hand-computed $1044", ld.fold_crc16s(crcs) == 0x1044,
          "$%04X" % ld.fold_crc16s(crcs))
    check("the fold of one CRC16 is that CRC16", ld.fold_crc16s([0xBEEF]) == 0xBEEF)
    check("the fold of none is 0", ld.fold_crc16s([]) == 0)
    check("the fold depends on block order", ld.fold_crc16s(crcs) != ld.fold_crc16s(crcs[::-1]))
    code, out, _ = run_tool(transcript([write_run(1000, 3, 0x1044)]))
    check("a CMD25 record's fold prints as the fold of its CRC16s",
          "fold=$1044" in out and "crc7=ok" in out, out)


# --------------------------------------------------------------------------------------
# The flash-safety rule for the apparatus's drive-pattern table
# --------------------------------------------------------------------------------------

def frame_pattern(data, idle_high=True):
    """Steps (name, p61, p60, p59) that clock `data` out MOSI: SCK idles high, CS falls and
    rises while SCK is high, and each bit is SCK low, set MOSI, SCK high."""
    steps = [("idle", 1, 1, 1), ("cs_fall", 1, 0, 1)]
    mosi = 1
    for byte in data:
        for i in range(7, -1, -1):
            steps.append(("sck_low", 0, 0, mosi))
            mosi = (byte >> i) & 1
            steps.append(("set_mosi", 0, 0, mosi))
            steps.append(("sck_high", 1, 0, mosi))
    steps.append(("cs_rise", 1, 1, mosi))
    return steps


def flash_rule_violations(steps):
    """The steps (by index) that change P60 while P61 is low, before or after the step; steps
    named `flash_status_read...` are the program's one deliberate clocking of the flash and
    are exempt. The first step must have P61 high."""
    bad = []
    if steps and steps[0][1] != 1:
        bad.append(0)
    for i in range(1, len(steps)):
        prev, cur = steps[i - 1], steps[i]
        if cur[0].startswith("flash_status_read"):
            continue
        if prev[2] != cur[2] and (prev[1] == 0 or cur[1] == 0):
            bad.append(i)
    return bad


def test_flash_rule():
    pattern = frame_pattern(bytes([0x40, 0, 0, 0, 0, 0x95]))
    check("a generated frame pattern keeps P60 still while P61 is low",
          flash_rule_violations(pattern) == [], str(flash_rule_violations(pattern)))
    check("the generated pattern has 6 bytes x 8 bits of clocks",
          sum(1 for s in pattern if s[0] == "sck_high") == 48)
    bad = list(pattern)
    bad.insert(5, ("oops", 0, 1, 0))
    check("a P60 change with P61 low is found", flash_rule_violations(bad) != [])
    low_fall = [("idle", 1, 1, 1), ("sck_low", 0, 1, 1), ("cs_fall", 0, 0, 1)]
    check("CS falling after SCK went low is found", flash_rule_violations(low_fall) == [2])
    both = [("idle", 1, 1, 1), ("both", 0, 0, 1)]
    check("P60 and P61 changing in one step is found", flash_rule_violations(both) == [1])
    check("a pattern that starts with P61 low is found",
          flash_rule_violations([("idle", 0, 1, 1)]) == [0])
    exempt = [("idle", 1, 1, 1), ("flash_status_read_low", 0, 1, 1),
              ("flash_status_read_clk", 0, 0, 1)]
    check("the named status-read steps are exempt", flash_rule_violations(exempt) == [])


APPARATUS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src",
                         "regression-tests", "apparatus")


def test_committed_pattern():
    """The committed drive table is what gen_logger_pattern builds, passes its own flash-rule
    check, and a table with one P60 step flipped under a low P61 fails it; the probe's expected
    records are the generator's, and its LOST record is the firmware's documented layout."""
    import gen_logger_pattern as glp

    table = os.path.join(APPARATUS, "RT_apparatus_logger.pattern")
    glp.BLOCK_SEQ[0] = 0
    steps, segs, expect = glp.build()
    with open(table, "rb") as handle:
        committed = handle.read()
    check("the committed pattern is the generator's table byte for byte",
          committed == glp.pack(steps, segs))
    out = io.StringIO()
    with redirect_stdout(out):
        code = glp.check(table)
    check("gen_logger_pattern's check passes the committed table", code == 0, out.getvalue())
    fd, mutant = tempfile.mkstemp(suffix=".pattern", prefix="logpat-")
    os.close(fd)
    try:
        with redirect_stdout(io.StringIO()):
            glp.main(["mutate", table, mutant])
            bad = glp.check(mutant)
    finally:
        os.remove(mutant)
    check("the check fails a table with P60 moved while P61 is low", bad == 1)
    with open(os.path.join(APPARATUS, "RT_apparatus_logger.spin2"), "r") as handle:
        probe = handle.read()
    text = glp.dat_text(expect)
    rows = [ln for ln in text.splitlines() if ln.lstrip().startswith(("LONG", "expRecs"))
            or "LONG" in ln.split("'")[0]]
    longs = [ln.split("'")[0].split("LONG")[1].strip() for ln in rows if "LONG" in ln]
    check("every expected record the generator makes is in the probe's DAT",
          all(any(l in pl.split("'")[0] for pl in probe.splitlines()) for l in longs)
          and len(longs) == 14, str(longs))
    # the LOST record, from the firmware's documented layout and not from the generator
    want = struct.unpack("<4I", lost(ld.LOST_AT_OP, 0, 2, (0xFF, 0xFF, 0x00, 0xFF)))
    check("segment 10's expected LOST record is long 1 $3600_0100, long 2 $FFFF_00FF, long 3 $0001_0002",
          expect[10] == [(want[1], want[2], want[3])]
          and want[1:] == (0x3600_0100, 0xFFFF_00FF, 0x0001_0002), str(expect[10]))


def main():
    for group in (test_crc7, test_lines, test_lists, test_completeness, test_fold,
                  test_flash_rule, test_committed_pattern):
        try:
            group()
        except Exception as exc:                # a crash in a group is a failure, not a pass
            import traceback
            FAILED.append((group.__name__, "raised %r\n%s" % (exc, traceback.format_exc())))
    for name in PASSED:
        print("  PASS  %s" % name)
    for name, why in FAILED:
        print("  FAIL  %s -- %s" % (name, why))
    print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
