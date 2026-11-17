#!/usr/bin/env python3
"""Tests for bus_audit.py, against captures whose every gap was placed before the tool ran.

The synthetic captures come from cap_synth (transactions) and, for the ACMD41 case, from its
waveform builder driven directly. A gap is placed in samples, and one sample is one sysclk, so
the number the tool must report is known. The pairs are built at two clocks the way the audit
runs them: a driver gap keeps its sysclk count, a card gap keeps its microseconds.

What is asserted:
  * a known driver gap is classified DRIVER and a known card gap CARD, exactly, and a gap seen
    at one clock only is UNCLASSIFIED with that reason;
  * the partition of CS-low time closes (the residual is zero) and the driver share is the
    placed driver time over T;
  * a payload with one idle sample FAILS the no-idle check at the byte and bit it was placed;
  * a partial byte, and a partial byte between CMD55's R1 and ACMD41's start bit, FAIL tier 1;
    the same transaction without it PASSES; CS-high clocks that are not whole bytes FAIL;
  * a gap whose repeats spread past the hub-jitter tolerance is UNEXPLAINED, and a steady one
    is not;
  * the roles of a multi-block read and write (block numbers, CRC-16 per block, the $FD stop
    and its busy) come out of the wire shape;
  * only VALID captures are analysed, and the rest are listed with the first failed check;
  * the report states its inputs and tolerances, never says fix, and its JSON parses;
  * the real crossing-141 write and init captures run end to end.

Run:  python3 tools/test_bus_audit.py
"""

import io
import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bus_audit as ba  # noqa: E402
import cap_decode  # noqa: E402
import cap_synth as synth  # noqa: E402
import capture_inventory as ci  # noqa: E402
import test_capture_inventory as tci  # noqa: E402
import test_rec_extract as tre  # noqa: E402

PASSED = []
FAILED = []

WRITE_KIND = "CMD24 single-block write (W1)"


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
    else:
        FAILED.append((name, detail))


# ---------------------------------------------------------------------------
# Synthetic captures
# ---------------------------------------------------------------------------
def decode_synth(cap):
    return cap_decode.decode(cap_decode.Capture("synthetic", cap.header, cap.samples))


def write_cfg(clk, **kw):
    """A CMD24 transaction at 320 or 250 MHz with the half-period the driver uses there."""
    base = dict(sysclk=clk * 1_000_000, hp=7 if clk == 320 else 5, byte_gap=1500, t_exit=2000,
                t_entry=int(100 * clk), reselect=400, command=synth.CMD24_WRITE_SINGLE)
    base.update(kw)
    return synth.Config(**base)


def write_cap(clk, **kw):
    cap = synth.synth_write(write_cfg(clk, **kw))
    return cap, ba.cap_from_result(decode_synth(cap), ident="w%d" % clk, cls="synthetic write",
                                   clk=clk)


def kind_pair(an, kind=WRITE_KIND, cls="synthetic write", speed="default"):
    return an.pairs[(cls, kind, speed)]


# ---------------------------------------------------------------------------
# An envelope with CMD55 then ACMD41, built with the waveform builder
# ---------------------------------------------------------------------------
def command_frame(cmd, arg=0):
    body = bytes([0x40 | cmd, (arg >> 24) & 0xFF, (arg >> 16) & 0xFF, (arg >> 8) & 0xFF,
                  arg & 0xFF])
    return body + bytes([(synth.crc7_command(body) << 1) | 1])


def pulse_clocks(b, first_rise, count, hp):
    """`count` SCK pulses with no byte framing: the stray clocks a partial byte is made of."""
    for i in range(count):
        r = first_rise + i * 2 * hp
        b.wf.set(r, "SCK", 1)
        b.wf.set(r + hp, "SCK", 0)
        b.sck_rises.append(r)
    return first_rise + count * 2 * hp


def synth_acmd41(partial=0, csh_clocks=0, clk=320):
    """CMD55, R1, one idle byte, ACMD41, R1, with `partial` stray clocks between R1 and the idle
    byte, and `csh_clocks` clocks before the CS fall."""
    cfg = tre.small_cfg(hp=7, sysclk=clk * 1_000_000, byte_gap=300, cs_setup=200, cs_hold=60,
                        pre_idle=300, layout=synth.LAYOUT_BASE56)
    hp = cfg.hp
    b = synth._Builder(cfg)
    if csh_clocks:
        pulse_clocks(b, 100, csh_clocks, hp)
    cs_fall = 100 + csh_clocks * 2 * hp + 100
    b.wf.set(cs_fall, "CS", 0)
    state = {"rise": cs_fall + cfg.cs_setup}

    def run(name, mosi, miso):
        b.clock_run(name, "smartpin", state["rise"], mosi, miso, gap=cfg.byte_gap)
        state["rise"] = b.phases[-1]["last_rise"] + 2 * hp + cfg.byte_gap

    run("prime", b"\xFF", b"\xFF")
    run("cmd55", command_frame(55), b"\xFF" * 6)
    run("r1", b"\xFF", b"\x01")
    if partial:
        state["rise"] = pulse_clocks(b, state["rise"], partial, hp) + cfg.byte_gap
    run("filler", b"\xFF", b"\xFF")
    run("acmd41", command_frame(41, 0x40000000), b"\xFF" * 6)
    run("r1b", b"\xFF", b"\x00")
    cs_rise = b.phases[-1]["last_rise"] + cfg.cs_hold
    b.wf.set(cs_rise, "CS", 1)
    samples = b.wf.render(cs_rise + 200)
    header = synth._header(cfg, "read", len(samples))
    capture = cap_decode.Capture("acmd41", header, samples)
    return ba.cap_from_result(cap_decode.decode(capture), ident="acmd41", cls="synthetic init",
                              clk=clk)


def only_check(cap_analysis, name_part):
    return [c for i in cap_analysis.instances for c in i.checks if name_part in c["check"]]


# ---------------------------------------------------------------------------
# Fake bytes, for the multi-block shapes
# ---------------------------------------------------------------------------
class FakeByte(object):
    def __init__(self, mosi=0xFF, miso=0xFF):
        self.mosi, self.miso = mosi, miso


class FakeTxn(object):
    def __init__(self, bytes_):
        self.bytes = bytes_


def block(seed):
    return bytes((i * 3 + seed) & 0xFF for i in range(512))


def crc_bytes(data):
    c = synth.crc16_ccitt_zero(data)
    return bytes([c >> 8, c & 0xFF])


def multi_read(bad_crc_block=None):
    out = [FakeByte(0xFF, 0xFF)]
    out += [FakeByte(m, 0xFF) for m in command_frame(18, 1000)]
    out += [FakeByte(0xFF, 0xFF), FakeByte(0xFF, 0x00)]
    for n in (1, 2):
        data = block(n)
        out += [FakeByte(0xFF, 0xFF)] * 3 + [FakeByte(0xFF, 0xFE)]
        out += [FakeByte(0xFF, d) for d in data]
        crc = crc_bytes(data if n != bad_crc_block else block(99))
        out += [FakeByte(0xFF, c) for c in crc]
    out += [FakeByte(0xFF, 0xFF)] * 2
    return FakeTxn(out)


def multi_write():
    out = [FakeByte(0xFF, 0xFF)]
    out += [FakeByte(m, 0xFF) for m in command_frame(25, 2000)]
    out += [FakeByte(0xFF, 0xFF), FakeByte(0xFF, 0x00)]
    for n in (1, 2):
        data = block(n)
        out += [FakeByte(0xFF, 0xFF), FakeByte(0xFC, 0xFF)]
        out += [FakeByte(d, 0xFF) for d in data]
        out += [FakeByte(c, 0xFF) for c in crc_bytes(data)]
        out += [FakeByte(0xFF, 0xFF), FakeByte(0xFF, 0xE5)]
        out += [FakeByte(0xFF, 0x00)] * 4 + [FakeByte(0xFF, 0xFF)]
    out += [FakeByte(0xFD, 0xFF), FakeByte(0xFF, 0xFF)]
    out += [FakeByte(0xFF, 0x00)] * 3 + [FakeByte(0xFF, 0xFF)]
    return FakeTxn(out)


def count_roles(sh, base):
    return sum(1 for r in sh.roles if ba.base_of(r) == base)


# ---------------------------------------------------------------------------
def _run(tmp):
    # --- the owner arithmetic ---------------------------------------------------
    def st(v):
        return {"n": 2, "median": v, "min": v, "max": v, "spread": 0}

    owner, _ = ba.classify(st(1500), st(1500), 320, 250)
    check("classify: 1,500 sysclks at both clocks is DRIVER", owner == ba.DRIVER, owner)
    owner, _ = ba.classify(st(1508), st(1500), 320, 250)
    check("classify: a difference of exactly the hub-jitter tolerance is still DRIVER",
          owner == ba.DRIVER, owner)
    owner, d = ba.classify(st(32000), st(25000), 320, 250)
    check("classify: 100 us at both clocks is CARD", owner == ba.CARD and d["delta_us"] == 0, owner)
    owner, d = ba.classify(st(36000), st(32500), 320, 250)
    check("classify: 20,000 sysclks plus 50 us is MIXED, fitted back to those two terms",
          owner == ba.MIXED and abs(d["fit_driver_sysclks"] - 20000) < 1
          and abs(d["fit_card_us"] - 50) < 0.01, "%s %s" % (owner, d))
    owner, d = ba.classify(st(17000), st(13500), 320, 250)
    check("classify: 1,000 sysclks plus 50 us is within the card tolerance of constant in "
          "microseconds, so CARD", owner == ba.CARD, "%s %s" % (owner, d))
    owner, d = ba.classify(st(1500), st(1515), 320, 250, 14, 10)
    check("classify: a 1,500/1,515 pair is DRIVER (limit 3% = 45.45 sysclks)",
          owner == ba.DRIVER and abs(d["driver_tolerance_sysclks"] - 45.45) < 0.01, "%s %s" % (owner, d))
    owner, d = ba.classify(st(1498), st(1480), 320, 250, 14, 10)
    check("classify: 1,498/1,480, 18 sysclks apart, is DRIVER", owner == ba.DRIVER, owner)
    owner, d = ba.classify(st(1500), st(1600), 320, 250, 14, 10)
    check("classify: a 1,500/1,600 pair is not DRIVER, and says how far apart it is",
          owner != ba.DRIVER and "-100 sysclks" in d["reason"], "%s %s" % (owner, d))
    owner, d = ba.classify(st(40), st(60), 320, 250, 14, 10)
    check("classify: on a short gap the 8 + 2 x hp_max floor (22) governs, not the 3%",
          owner == ba.DRIVER and d["driver_tolerance_sysclks"] == 22, "%s %s" % (owner, d))
    owner, d = ba.classify(st(3044), st(3291), 320, 250, 14, 10)
    check("classify: 3,044/3,291 (an alignment delay scaling with the SPI period) is MIXED or "
          "UNCLASSIFIED, never DRIVER", owner in (ba.MIXED, ba.UNCLASSIFIED), owner)
    owner, d = ba.classify(st(32000), st(25000), 320, 250, 14, 10)
    check("classify: a card pair (constant microseconds) is CARD with periods given",
          owner == ba.CARD, owner)
    owner, d = ba.classify(st(30), st(30), 320, 250)
    check("classify: a gap too short to tell apart is UNCLASSIFIED, saying so",
          owner == ba.UNCLASSIFIED and "too short" in d["reason"], "%s %s" % (owner, d))
    owner, _ = ba.classify(st(4), st(0), 320, 250)
    check("classify: both within the tolerance of zero is NONE", owner == ba.NONE, owner)
    owner, d = ba.classify(st(900), None, 320, 250)
    check("classify: a gap at one clock only is UNCLASSIFIED, with that reason",
          owner == ba.UNCLASSIFIED and "one clock only" in d["reason"], "%s %s" % (owner, d))

    # --- a known driver gap and a known card gap, at two clocks ------------------
    caps = []
    ledgers = {}
    for clk in (320, 250):
        for rep in (1, 2):
            cap, c = write_cap(clk)
            c.ident = "w%d.%d" % (clk, rep)
            caps.append(c)
            ledgers[clk] = cap
    an = ba.analyse(caps)
    pair = kind_pair(an)
    g = pair.gaps
    check("a driver gap placed at 1,500 sysclks is DRIVER, read back exactly at both clocks",
          g["cmd byte 0 → cmd byte 1"]["owner"] == ba.DRIVER
          and g["cmd byte 0 → cmd byte 1"]["per_clock"][320]["median"] == 1500
          and g["cmd byte 0 → cmd byte 1"]["per_clock"][250]["median"] == 1500,
          str(g["cmd byte 0 → cmd byte 1"]))
    check("the payload-to-CRC driver gap placed at 2,000 sysclks is DRIVER",
          g["payload → CRC"]["owner"] == ba.DRIVER
          and g["payload → CRC"]["per_clock"][320]["median"] == 2000)
    card = g["write start → payload"]
    check("a card gap placed at 100 us (32,000 sysclks at 320, 25,000 at 250) is CARD",
          card["owner"] == ba.CARD and card["per_clock"][320]["median"] == 32000
          and card["per_clock"][250]["median"] == 25000, str(card))
    check("the CS-high gap between the write and the CMD13, placed at 400 sysclks, is DRIVER",
          an.pairs[("synthetic write", "between: %s → CMD13 status (S1)" % WRITE_KIND,
                    "default")].gaps["CS high"]["owner"] == ba.DRIVER)
    check("steady repeats leave nothing UNEXPLAINED", not ba.unexplained_rows(an),
          str(ba.unexplained_rows(an)))
    check("the payload streams (largest inter-byte gap 0), owner NONE",
          g["payload inter-byte (largest)"]["owner"] == ba.NONE
          and g["payload inter-byte (largest)"]["per_clock"][320]["median"] == 0)
    check("a clean write passes tier 1 and the no-idle check",
          ba.tier1_failures(an) == 0 and ba.burst_failures(an) == 0 and len(an.bursts) == 4,
          "%s %s %d" % (ba.tier1_failures(an), ba.burst_failures(an), len(an.bursts)))
    rows = dict((r["clock_mhz"], r) for r in ba.throughput_rows(an)
                if r["kind"] == WRITE_KIND)
    r320 = rows[320]
    check("the partition of CS-low time closes: the residual is zero at both clocks",
          abs(rows[320]["residual"]) < 1 and abs(rows[250]["residual"]) < 1,
          "%s %s" % (rows[320]["residual"], rows[250]["residual"]))
    check("the card-owned time includes the 100 us card gap and the driver share is a real "
          "percentage", r320["card"] >= 32000 and r320["attributed"]
          and 0 < r320["driver_share_pct"] < 100, str(r320))
    check("the wire time is clocks x period: every clocked byte at 14 sysclks a clock at 320",
          r320["wire"] % (8 * 14) == 0 and r320["wire"] > 4096 * 14, str(r320["wire"]))

    only320 = ba.analyse([c for c in caps if c.clk == 320])
    owner = kind_pair(only320).gaps["cmd byte 0 → cmd byte 1"]
    check("the same gap at one clock only is UNCLASSIFIED, never given an owner",
          owner["owner"] == ba.UNCLASSIFIED and "one clock only" in owner["detail"]["reason"],
          str(owner["detail"]))
    check("throughput says the driver share is not determined with one clock",
          all(not r["attributed"] for r in ba.throughput_rows(only320)))

    # --- one idle sample inside a payload ---------------------------------------
    cap, _ = write_cap(320)
    burst = [p for p in cap.ledger["phases"] if p["name"] == "burst"][0]
    p = burst["rises"][100 * 8 + 3] + 1
    holed = bytearray(cap.samples[:p]) + bytearray(cap.samples[p - 1:p]) + \
        bytearray(cap.samples[p:])
    cap2 = synth.SynthCapture("write", dict(cap.header), bytes(holed), cap.ledger, cap.expect,
                              cap.reference)
    an2 = ba.analyse([ba.cap_from_result(decode_synth(cap2), ident="hole", cls="synthetic write",
                                         clk=320)])
    bad = [b for b in an2.bursts if b["status"] == ba.FAIL]
    check("a payload with one idle sample FAILS the no-idle check, at byte 100 bit 4",
          len(bad) == 1 and bad[0]["first"]["byte"] == 100 and bad[0]["first"]["bit"] == 4
          and bad[0]["first"]["excess_samples"] == 1 and bad[0]["idle_events"] == 1,
          str(an2.bursts))
    check("and the idle is listed as UNEXPLAINED with its location",
          any("byte 100, bit 4" in " ".join(r["reasons"]) for r in ba.unexplained_rows(an2)))
    check("the exit status reports the failure",
          ba.burst_failures(an2) == 1)

    # --- bytes whole from the CS fall; O2 --------------------------------------------
    clean = ba.analyse([synth_acmd41()])
    o2 = only_check(clean, "O2")
    check("CMD55 then ACMD41 with a whole filler byte between passes the O2 check, naming the "
          "byte count", len(o2) == 1 and o2[0]["status"] == ba.PASS
          and "1 byte(s) between R1 and the ACMD41 start byte" in o2[0]["where"], str(o2))
    check("and bytes-whole and both CRC-7s pass", ba.tier1_failures(clean) == 0
          and only_check(clean, "CRC-7")[0]["where"] == "2 frame(s)", str(only_check(clean, "")))
    check("the kind is named CMD55+ACMD41", any(k[1].startswith("CMD55+ACMD41") for k in clean.pairs),
          str([k[1] for k in clean.pairs]))
    part = ba.analyse([synth_acmd41(partial=4)])
    o2 = only_check(part, "O2")
    whole = only_check(part, "bytes whole")
    check("a 4-clock partial byte after CMD55's R1 FAILS the O2 check, at the clock it ends",
          len(o2) == 1 and o2[0]["status"] == ba.FAIL and "4 clock(s) into a byte" in o2[0]["where"],
          str(o2))
    check("and FAILS tier 1's bytes-whole check, with its location",
          len(whole) == 1 and whole[0]["status"] == ba.FAIL and "byte" in whole[0]["where"],
          str(whole))
    check("a partial byte counts in the tier-1 failure total", ba.tier1_failures(part) >= 2,
          str(ba.tier1_failures(part)))
    seven = ba.analyse([synth_acmd41(csh_clocks=12)])
    bad = [i for i in seven.cs_high if i["status"] == ba.FAIL]
    check("12 clocks with CS high (not a whole number of bytes) FAIL tier 1",
          len(bad) == 1 and bad[0]["clocks"] == 12, str(seven.cs_high))
    ok = ba.analyse([synth_acmd41(csh_clocks=16)])
    check("16 clocks with CS high are two whole bytes and PASS",
          all(i["status"] == ba.PASS for i in ok.cs_high) and len(ok.cs_high) == 1,
          str(ok.cs_high))

    # --- a bad CRC is tier 1 ------------------------------------------------------------
    cap, _ = write_cap(320, payload_crc=0x1234)
    anc = ba.analyse([ba.cap_from_result(decode_synth(cap), ident="crc", cls="synthetic write",
                                         clk=320)])
    crcs = only_check(anc, "CRC-16")
    check("a wrong data CRC-16 on the wire FAILS tier 1", crcs and crcs[0]["status"] == ba.FAIL
          and "$1234" in crcs[0]["where"], str(crcs))
    cap, _ = write_cap(320, command_crc=0x55)
    anc = ba.analyse([ba.cap_from_result(decode_synth(cap), ident="crc7", cls="synthetic write",
                                         clk=320)])
    check("a wrong CRC-7 on a command frame FAILS tier 1",
          any(c["status"] == ba.FAIL for c in only_check(anc, "CRC-7")),
          str(only_check(anc, "CRC-7")))

    # --- jitter over the hub-jitter tolerance is UNEXPLAINED -----------------------------
    jit = []
    for clk in (320, 250):
        for rep, gap in enumerate((1500, 1506, 1512)):
            _, c = write_cap(clk, byte_gap=gap)
            c.ident = "j%d.%d" % (clk, rep)
            jit.append(c)
    anj = ba.analyse(jit)
    jg = kind_pair(anj).gaps["cmd byte 0 → cmd byte 1"]
    check("a gap spreading 12 sysclks over three repeats is UNEXPLAINED at both clocks, though "
          "its medians still read DRIVER", jg["owner"] == ba.DRIVER and len(jg["unexplained"]) == 2
          and "spread 12 sysclks across 3 repeats" in jg["unexplained"][0], str(jg))
    check("a spread of exactly 8 is within the tolerance",
          not ba.explain_spread({"n": 3, "median": 1500, "spread": 8}, 320, ba.DRIVER, "x")
          and ba.explain_spread({"n": 3, "median": 1500, "spread": 9}, 320, ba.DRIVER, "x"))
    check("a card gap may vary by the card tolerance, not by the sysclk one",
          not ba.explain_spread({"n": 3, "median": 32000, "spread": 800}, 320, ba.CARD, "x")
          and ba.explain_spread({"n": 3, "median": 32000, "spread": 8000}, 320, ba.CARD, "x"))

    # --- the shape of multi-block transfers ---------------------------------------------
    sh = ba.shape_envelope(multi_read())
    check("a two-block CMD18 read: two tokens, 1,024 payload bytes, four CRC bytes, blocks 1 and 2",
          count_roles(sh, "token") == 2 and count_roles(sh, "payload") == 1024
          and count_roles(sh, "crc") == 4 and sh.nblocks == 2
          and [bl["blk"] for bl in sh.blocks] == [1, 2] and all(bl["crc_ok"] for bl in sh.blocks),
          str((sh.nblocks, [bl["crc_ok"] for bl in sh.blocks])))
    check("and the poll bytes before each token carry their block number",
          sh.blk[sh.roles.index("tpoll")] == 1
          and sh.blk[len(sh.roles) - 1 - sh.roles[::-1].index("tpoll")] == 2)
    check("the bytes after the last block are trailing clocks, not token polls",
          sh.roles[-1] == "trail" and sh.roles[-2] == "trail")
    check("a block whose CRC-16 is wrong is marked, by block",
          [bl["crc_ok"] for bl in ba.shape_envelope(multi_read(bad_crc_block=2)).blocks]
          == [True, False])
    sh = ba.shape_envelope(multi_write())
    check("a two-block CMD25 write: two start tokens, two responses, the $FD stop and its busy",
          count_roles(sh, "stok") == 2 and count_roles(sh, "dresp") == 2
          and count_roles(sh, "stop") == 1 and count_roles(sh, "busy") == 4 + 4 + 3
          and count_roles(sh, "brel") == 3 and sh.nblocks == 2
          and all(bl["crc_ok"] for bl in sh.blocks), str(sh.roles[:20]))
    check("the frame's first command is read from the wire: CMD25, CRC-7 good",
          sh.frames[0]["cmd"] == 25 and sh.frames[0]["crc7_ok"])

    # --- only VALID captures are analysed ------------------------------------------------
    files = [tci.write_log(tmp, "t1.log", tci.setup_line() + tci.recorder_capture(
        tci.READ, 1, "R1", "FULL", 1) + tci.recorder_capture(tci.WRITE, 2, "W1", "HEAD", 1)
        + tci.recorder_capture(tci.READ, 3, "R1", "FULL", 2, drop_row=True)),
        tci.write_log(tmp, "t2.log", tci.oneshot_lines(
            "write", "EXPORT_CAP+NEIGHBOUR_56+WRITE_CAPTURE+PATTERN_LBA",
            truncate_after_response=True)),
        tci.write_log(tmp, "t3.log", tci.oneshot_lines(
            "write", "EXPORT_CAP+NEIGHBOUR_56+WRITE_CAPTURE+PATTERN_LBA",
            truncate_after_response=True, corrupt=True))]
    table_path = tci.write_log(tmp, "table.md", [tci.MINI_TABLE])
    table = ci.parse_scenarios(table_path)
    loaded, skipped, unmatched = ba.load_captures(files, table)
    kinds = sorted((c.kind, c.sid) for c in loaded)
    check("the loader keeps the VALID recorder and one-shot captures",
          kinds == [("oneshot", "write seam"), ("rec", "R1"), ("rec", "W1")], str(kinds))
    check("and lists the INVALID ones with the first failed check, once each",
          len(skipped) == 2 and any("integrity" in s["reason"] and "R1/FULL rep 2" in s["capture"]
                                    for s in skipped)
          and any("digest" in s["reason"] for s in skipped), str(skipped))
    anl = ba.analyse(loaded)
    anl.skipped, anl.unmatched = skipped, unmatched
    anl.not_analysed = ba.missing_rows(table, loaded)
    seen = set(i.kind for i in anl.instances if not i.kind.startswith("between"))
    check("the recorder segments are analysed: the guard CMD13, the read, the write",
          {"CMD13 status (S1)", "CMD17 single-block read (R1)", WRITE_KIND} <= seen, str(seen))
    guard = synth.synth_read(tre.small_cfg(command=13))
    call = synth.synth_read(tre.small_cfg())
    joined = guard.samples + guard.samples[-1:] * 300 + call.samples
    header = dict(call.header)
    header["samples"] = str(len(joined))
    one = cap_decode.decode(cap_decode.Capture("joined", header, joined))
    ang = ba.analyse([ba.cap_from_result(one, ident="g", cls="synthetic rec", clk=320,
                                         kind="rec", guard=True)])
    check("the gap from the guard CMD13 to the call is marked an API boundary and is not ranked",
          any(k[1].startswith("between (API boundary") for k in ang.pairs)
          and not any("API boundary" in r["kind"] for r in ba.hot_rank(ang)),
          str(sorted(k[1] for k in ang.pairs)))
    text = ba.render(anl, ["t1.log", "t2.log", "t3.log"], ba.BURST_TOL_SAMPLES)
    check("the report lists the captures it skipped, with their reason",
          "Not analysed, graded not VALID" in text and "integrity" in text and "digest" in text)
    check("the report lists the expected rows that have no VALID capture",
          "Expected rows with no VALID capture" in text)

    # --- the report -----------------------------------------------------------------------
    full = ba.analyse(caps)
    text = ba.render(full, ["a.log", "b.log"], ba.BURST_TOL_SAMPLES)
    check("the report states its inputs", "**Inputs:** a.log, b.log." in text)
    check("the report states every tolerance",
          all(s in text for s in ("Hub-slot jitter | 8 sysclks", "Card gap, microseconds",
                                  "Run split", "Idle inside a payload", "CS-high burst grouping")))
    check("the report states the throughput definitions",
          all(s in text for s in ("**wire** = clocks x period", "**card-owned**",
                                  "**driver-owned**", "**overlap**", "**driver share**",
                                  "**Per sector:**")))
    check("the report says it describes rather than recommends",
          "describes what the captures show" in text and "names no change" in text)
    check("the report never says fix", not re.search(r"\bfix(es|ed|ing)?\b", text, re.I)
          and "should" not in text.lower(), "")
    check("the four tiers and the unexplained list are all there",
          all(s in text for s in ("## 3. Tier 1", "## 6. Tier 2", "## 7. Tier 3", "## 8. Tier 4",
                                  "## 9. Unexplained gaps", "## 4. No idle inside a bulk payload")))
    doc = ba.as_json(full, ["a.log"], ba.BURST_TOL_SAMPLES)
    again = json.loads(json.dumps(doc, default=str))
    check("the JSON round-trips and carries the tolerances, timelines and throughput",
          again["tolerances"]["hub_jitter_sysclks"] == 8 and again["timelines"]
          and again["throughput"] and again["summary"]["tier1_failures"] == 0)

    # --- the command line -------------------------------------------------------------------
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        code = ba.main(["/no/such.log"])
    check("a missing input is a usage error, exit 2", code == 2)
    empty = tci.write_log(tmp, "empty.log", ["nothing here\n"])
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        code = ba.main([empty, "--scenarios", table_path])
    check("a transcript with no VALID capture is exit 2", code == 2)
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        code = ba.main([files[1], "--scenarios", table_path, "--json"])
    check("a transcript with a VALID capture gives JSON and exit 0 or 1 by the tier-1 result",
          code in (0, 1) and json.loads(out.getvalue())["captures"], out.getvalue()[:200])

    # --- the real crossing-141 captures ---------------------------------------------------------
    logs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
    real = [os.path.join(logs, f) for f in sorted(os.listdir(logs))
            if f.startswith("SD_bus_capture_261117-002")] if os.path.isdir(logs) else []
    if os.path.exists(ci.DEFAULT_TABLE) and len(real) >= 16:
        rtable = ci.parse_scenarios(ci.DEFAULT_TABLE)
        rcaps, rskip, runm = ba.load_captures(real, rtable)
        ran = ba.analyse(rcaps)
        check("crossing-141 logs: 12 VALID captures are analysed, the 4 unpatterned reads are "
              "listed as matching no arm", len(rcaps) == 12 and len(runm) == 4 and not rskip,
              "%d %d %d" % (len(rcaps), len(runm), len(rskip)))
        wp = ran.pairs[("one-shot write seam", WRITE_KIND, "default")]
        check("crossing-141 write seam: payload-to-CRC is DRIVER, 9,562 sysclks at 320 and "
              "9,565 at 250 (the ledger's figures)",
              wp.gaps["payload → CRC"]["owner"] == ba.DRIVER
              and wp.gaps["payload → CRC"]["per_clock"][320]["median"] == 9562
              and wp.gaps["payload → CRC"]["per_clock"][250]["median"] == 9565,
              str(wp.gaps["payload → CRC"]))
        check("crossing-141 write seam: the four payload bursts stream with no idle, and the "
              "tier-1 checks hold", ba.burst_failures(ran) == 0 and len(ran.bursts) == 4
              and ba.tier1_failures(ran) == 0, str(ba.tier1_failures(ran)))
        check("crossing-141 write seam: the busy poll cadence reads about 1,500 sysclks",
              1400 < wp.gaps["busy wait poll cadence"]["per_clock"][320]["median"] < 1600)
        ip = ran.pairs[("one-shot init clocks", "CMD12 stop (I3/S2)", "identify")]
        check("crossing-141 init clocks: the CMD12 at 400 kHz is read at identify speed, its R1 "
              "wait span is CARD", ip.gaps["R1 wait span"]["owner"] == ba.CARD, str(ip.gaps))
        check("crossing-141 init clocks: the 80 dummy clocks are one 79-clock run (the window "
              "opens on the first rise) and two single bytes, all PASS",
              sorted(i["clocks"] for i in ran.cs_high if "002804" in i["capture"])
              == [8, 8, 79]
              and all(i["status"] == ba.PASS for i in ran.cs_high))
        rtext = ba.render(ran, ["real"], ba.BURST_TOL_SAMPLES)
        check("crossing-141: the report prints, never says fix, and ends with the measurements",
              "payload → CRC" in rtext and not re.search(r"\bfix(es|ed|ing)?\b", rtext, re.I)
              and "## 10." in rtext)
        out = io.StringIO()
        with redirect_stdout(out):
            code = ba.main(real + ["--json", "--no-measure"])
        check("crossing-141: the command line runs end to end, exit 0, JSON parses",
              code == 0 and json.loads(out.getvalue())["summary"]["tier1_failures"] == 0, code)


def main():
    tmp = tempfile.mkdtemp(prefix="busaudit-")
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
