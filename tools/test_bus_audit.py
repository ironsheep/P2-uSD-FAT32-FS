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
  * a CS-high run that opens a segment is NOT CHECKED inside the blind spot and FAILs outside it,
    and a final rise that is a pin release is not counted as a clock;
  * a deliberately wrong CRC is EXPECTED only on the wire's own evidence, and a cut envelope is a
    fragment that feeds no statistic;
  * the stalled read of the W41 family is judged across the segment boundary. The checks that need
    only the envelope run first and FAIL naming the part (one CMD17 frame, R1 $00, one token, MOSI
    $FF, no idle, at most 4,096 clocks after the token), with or without a next segment. With no
    next segment and at most 4,096 clocks the read is NOT CHECKED. With a next segment the count
    must be exactly 4,096, and the next segment decides: undecoded or with no known gap is NOT
    CHECKED; opened by an SCK edge (CS low at its first sample) it is a FAIL when it shows clocks
    before its CS rise and NOT CHECKED when it shows none; opened by the CS rise (CS high at its
    first sample) it is EXPECTED when the CS-low hold from the last clock is within 1% of the
    driver's whole bounded wait less the burst's duration and a FAIL when it is not. Each of the
    three verdicts is its own kind, outside the hot-path ranking; a read after the judged stall is
    the recovery and never a candidate; the first stall-shaped envelope being a CMD18 is a FAIL;
    nothing changes outside the family. The recovery read after the stall gets a reading (the
    stalled block's CRC-16 against its envelope's MISO from the first byte to the R1, located
    before, during or after the command frame) that is no verdict. A
    separate group characterises section 11 on a recovery read with two stray bytes ahead of its
    R1;
  * the stop command in a CMD18 envelope, a cut SD-status read, per-scenario statistics, the card
    tolerance on card-wait spans and the per-instance JSON;
  * only VALID captures are analysed, and the rest are listed with the first failed check;
  * the report states its inputs and tolerances, never says fix, and its JSON parses;
  * the card's bit grid (wire_analysis, section 11): an R1 on the grid at NCR 1 and 8 and late at 9
    and 20, a CMD12 reply $C1 $7F read as a $05 two bits in, the $3F rise told from an R1, a read
    block 1 and 3 bits off ($D52A for $AA55) placed by its CRC-16 (blocks whose CRC ends in a 0 bit
    pass one bit early too and are one alignment; a CMD18 of 3 blocks of each kind), a $FE token
    off the grid, error tokens, the CMD13 R2 on the card's grid, and a write's data response
    ($05 two bits in, a $0B read as $85, and the $03 the driver reads), each built from a bit
    string and one from a waveform;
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


def synth_acmd41(partial=0, csh_clocks=0, clk=320, csh_start=100, release=None):
    """CMD55, R1, one idle byte, ACMD41, R1, with `partial` stray clocks between R1 and the idle
    byte, and `csh_clocks` clocks before the CS fall, the first rise at sample `csh_start`.
    `release` = (samples after the last clock, whether MISO changes with it) adds one more SCK
    rise to the CS-high run."""
    cfg = tre.small_cfg(hp=7, sysclk=clk * 1_000_000, byte_gap=300, cs_setup=200, cs_hold=60,
                        pre_idle=300, layout=synth.LAYOUT_BASE56)
    hp = cfg.hp
    b = synth._Builder(cfg)
    csh_end = csh_start
    if csh_clocks:
        csh_end = pulse_clocks(b, csh_start, csh_clocks, hp)
    if release:
        r = csh_end - 2 * hp + release[0]
        b.wf.set(r, "SCK", 1)
        b.wf.set(r + hp, "SCK", 0)
        if release[1]:
            b.wf.set(r, "MISO", 0)
            b.wf.set(r + hp, "MISO", 1)
        csh_end = r + hp
    cs_fall = csh_end + 100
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


def multi_read(bad_crc_block=None, stop=False):
    out = [FakeByte(0xFF, 0xFF)]
    out += [FakeByte(m, 0xFF) for m in command_frame(18, 1000)]
    out += [FakeByte(0xFF, 0xFF), FakeByte(0xFF, 0x00)]
    for n in (1, 2):
        data = block(n)
        out += [FakeByte(0xFF, 0xFF)] * 3 + [FakeByte(0xFF, 0xFE)]
        out += [FakeByte(0xFF, d) for d in data]
        crc = crc_bytes(data if n != bad_crc_block else block(99))
        out += [FakeByte(0xFF, c) for c in crc]
    if stop:
        # the stop command after the last block: two idle bytes, the frame, the stuff byte, R1,
        # then the 16-byte pad the driver clocks
        out += [FakeByte(0xFF, 0xFF)] * 2
        out += [FakeByte(m, 0xFF) for m in command_frame(12)]
        out += [FakeByte(0xFF, 0xFF), FakeByte(0xFF, 0x00)] + [FakeByte(0xFF, 0xFF)] * 16
        return FakeTxn(out)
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
# Bit streams: what the card puts on MISO after a command frame, as a string of 0 and 1
# ---------------------------------------------------------------------------
def bs(*parts):
    """A bit string from parts: an int is a byte (8 bits), a str is taken as bits as written."""
    return "".join(format(p, "08b") if isinstance(p, int) else p for p in parts)


def bit_bytes(bits):
    """The bit string as the decoder's bytes (MISO lane), padded to whole bytes with 1s."""
    bits += "1" * (-len(bits) % 8)
    return [FakeByte(0xFF, int(bits[i:i + 8], 2)) for i in range(0, len(bits), 8)]


def cmd_txn(cmd, arg, after, frame_miso=0xFF, pad_bytes=4):
    """One envelope: a pre-select byte, the command frame (MISO `frame_miso` through it), then the
    bit string `after` on MISO, then idle."""
    out = [FakeByte(0xFF, 0xFF)] + [FakeByte(m, frame_miso) for m in command_frame(cmd, arg)]
    return FakeTxn(out + bit_bytes(after + "1" * (8 * pad_bytes)))


FRAME_END = 7                   # the envelope byte index of the first byte after the frame
SECTOR = bytes([0xAA, 0x55]) + block(7)[:510]


def sector_bits(data=SECTOR):
    return bs(*data) + bs(*crc_bytes(data))


def read_txn(after_r1, pad_bytes=4):
    """A CMD17 envelope: R1 $00 at once, then `after_r1` (its ones, token and what follows) built
    by the caller from sector_bits()."""
    return cmd_txn(17, 4000, bs(0x00) + after_r1, pad_bytes=pad_bytes)


def write_txn(resp_bits, data=SECTOR):
    """A CMD24 envelope: R1 after one idle byte, the $FE token, the block and its CRC-16 on MOSI,
    then `resp_bits` on MISO."""
    out = [FakeByte(0xFF, 0xFF)] + [FakeByte(m, 0xFF) for m in command_frame(24, 2000)]
    out += [FakeByte(0xFF, 0xFF), FakeByte(0xFF, 0x00), FakeByte(0xFF, 0xFF), FakeByte(0xFE, 0xFF)]
    out += [FakeByte(d, 0xFF) for d in data] + [FakeByte(c, 0xFF) for c in crc_bytes(data)]
    return FakeTxn(out + bit_bytes(resp_bits + "1" * 32))


def synth_wire(cmd, miso_after, frame_miso=0xFF, clk=320):
    """The same envelope as a real waveform, through the real decoder: a prime byte, the frame, then
    `miso_after` (bytes) clocked as poll bytes."""
    cfg = tre.small_cfg(hp=7, sysclk=clk * 1_000_000, byte_gap=300, cs_setup=200, cs_hold=60,
                        pre_idle=300, layout=synth.LAYOUT_BASE56)
    b = synth._Builder(cfg)
    cs_fall = 100
    b.wf.set(cs_fall, "CS", 0)
    state = {"rise": cs_fall + cfg.cs_setup}

    def run(name, mosi, miso):
        b.clock_run(name, "smartpin", state["rise"], mosi, miso, gap=cfg.byte_gap)
        state["rise"] = b.phases[-1]["last_rise"] + 2 * cfg.hp + cfg.byte_gap

    run("prime", b"\xFF", b"\xFF")
    run("frame", command_frame(cmd), bytes([frame_miso]) * 6)
    run("poll", b"\xFF" * len(miso_after), bytes(miso_after))
    cs_rise = b.phases[-1]["last_rise"] + cfg.cs_hold
    b.wf.set(cs_rise, "CS", 1)
    samples = b.wf.render(cs_rise + 200)
    capture = cap_decode.Capture("wire", synth._header(cfg, "read", len(samples)), samples)
    return ba.cap_from_result(cap_decode.decode(capture), ident="wire", cls="synthetic wire",
                              clk=clk)


STALL_HOLD_SYSCLKS = 400_000 * 320      # the CS-low hold between the last clock and the CS rise
STALL_BURST_SYSCLKS = 4096 * 14         # the burst's duration: 4,096 clocks of 14 samples each


def synth_stall(burst_clocks=4096, after_clocks=0, after_gap=0, sid="W41", clk=320, recovery=None,
                cls="synthetic read", follow="high", cmd=17, r1=0x00, token=0xFE, mosi_patch=None,
                miso_patch=None, idle_at=None, idle=0, closed=False, late_mosi=False, lead=False,
                hold=STALL_HOLD_SYSCLKS, cmd13_first=False, pre_miso=b"\xFF",
                frame_miso=b"\xFF" * 6):
    """A read whose burst the driver abandoned, as the recorder holds it: segment 0 is prime,
    frame, R1, token polls, the token byte, `burst_clocks` streamer clocks of payload with no CRC
    after them, then `after_clocks` stray clocks `after_gap` samples past the last one, then
    silence with CS still low. `mosi_patch` and `miso_patch` ({payload byte: bytes}) change the
    payload lanes, `idle_at` and `idle` put `idle` idle samples before that payload byte, and
    `closed` ends segment 0 with the CS rise instead of the silence, `late_mosi` drops MOSI low
    after the last clock, and `lead` puts a whole CMD13 envelope ahead of the stalled one.

    `follow` is what comes next: "high" a segment that starts with CS high (opened by the CS rise)
    and holds nothing, "tail" one that starts with CS low (opened by an SCK edge) and holds only
    the CS rise, "clocks" one that starts with CS low, clocks 14 times and then rises ("open": and
    never rises), "recovery" a segment that starts with the CS rise and holds a second selection
    (a CS-high gap, the frame, then `recovery`, a list of MISO bytes), "undecoded" a segment the
    ring held but the decoder refused, and None no second segment. `hold` is the gap in sysclks
    the recorder reports before the following segment (None: unknown). `cmd13_first` puts a whole
    CMD13 envelope ahead of the recovery's CMD17 in the "recovery" segment, and `pre_miso` and
    `frame_miso` are the MISO bytes the card puts on the recovery's bytes ahead of its command
    frame and on the frame's own six bytes."""
    cfg = tre.small_cfg(hp=7, sysclk=clk * 1_000_000, byte_gap=300, cs_setup=200, cs_hold=60,
                        pre_idle=300, layout=synth.LAYOUT_BASE56)
    hp = cfg.hp
    b = synth._Builder(cfg)
    cs_fall = 100
    b.wf.set(cs_fall, "CS", 0)
    state = {"rise": cs_fall + cfg.cs_setup}

    def run(bld, name, mosi, miso, regime="smartpin", **kw):
        bld.clock_run(name, regime, state["rise"], mosi, miso, **kw)
        state["rise"] = bld.phases[-1]["last_rise"] + 2 * hp + (cfg.byte_gap
                                                                if regime == "smartpin" else 0)

    if lead:
        run(b, "prime0", b"\xFF", b"\xFF", gap=cfg.byte_gap)
        run(b, "frame0", command_frame(13, 0), b"\xFF" * 6, gap=cfg.byte_gap)
        run(b, "reply0", b"\xFF" * 3, b"\x00\x00\xFF", gap=cfg.byte_gap)
        b.wf.set(b.phases[-1]["last_rise"] + cfg.cs_hold, "CS", 1)
        b.wf.set(b.phases[-1]["last_rise"] + cfg.cs_hold + 300, "CS", 0)
        state["rise"] = b.phases[-1]["last_rise"] + cfg.cs_hold + 300 + cfg.cs_setup
    run(b, "prime", b"\xFF", b"\xFF", gap=cfg.byte_gap)
    run(b, "frame", command_frame(cmd, 4000), b"\xFF" * 6, gap=cfg.byte_gap)
    run(b, "poll", b"\xFF" * 5, bytes([0xFF, r1, 0xFF, 0xFF, token]), gap=cfg.byte_gap)
    state["rise"] = b.phases[-1]["last_rise"] + 2 * hp + 400
    data = bytearray(block(7) + crc_bytes(block(7)))
    for at, patch in (miso_patch or {}).items():
        data[at:at + len(patch)] = patch
    whole, part = divmod(burst_clocks, 8)
    mosi = bytearray(b"\xFF" * whole)
    for at, patch in (mosi_patch or {}).items():
        mosi[at:at + len(patch)] = patch
    drive = bool(mosi_patch)
    if whole:
        cut = idle_at if idle_at is not None and 0 < idle_at < whole else whole
        run(b, "burst", bytes(mosi[:cut]) if drive else None, bytes(data[:cut]),
            regime="streamer", drive_mosi=drive)
        if cut < whole:
            state["rise"] += idle
            run(b, "burst2", bytes(mosi[cut:whole]) if drive else None, bytes(data[cut:whole]),
                regime="streamer", drive_mosi=drive)
    last = b.phases[-1]["last_rise"]
    if part:
        last = pulse_clocks(b, last + 2 * hp, part, hp) - 2 * hp
    if after_clocks:
        last = pulse_clocks(b, last + 2 * hp + after_gap, after_clocks, hp) - 2 * hp
    if late_mosi:
        b.wf.set(last + 50, "MOSI", 0)
    if closed:
        b.wf.set(last + cfg.cs_hold, "CS", 1)
        end = last + cfg.cs_hold + 200
    else:
        end = last + 600

    def capture_of(bld, end_at, name):
        samples = bld.wf.render(end_at)
        return cap_decode.Capture(name, synth._header(cfg, "read", len(samples)), samples)

    cap = ba.cap_from_result(cap_decode.decode(capture_of(b, end, "stall")), ident="stall",
                             cls=cls, clk=clk, sid=sid)
    if follow is None:
        return cap
    if follow == "undecoded":
        cap.undecoded[1] = "the zero-SCK segment is not a CS rise alone"
        return cap
    bb = synth._Builder(cfg)
    if follow in ("tail", "clocks", "open"):
        bb.wf.levels["CS"] = 0
        if follow in ("clocks", "open"):
            pulse_clocks(bb, 10, 14, hp)
            if follow == "clocks":
                bb.wf.set(10 + 14 * 2 * hp + 20, "CS", 1)
            end2 = 10 + 14 * 2 * hp + 120
        else:
            bb.wf.set(40, "CS", 1)
            end2 = 200
    elif follow == "high":
        end2 = 200
    else:
        bb.wf.set(400, "CS", 0)
        state["rise"] = 400 + cfg.cs_setup
        if cmd13_first:
            run(bb, "prime1", b"\xFF", b"\xFF", gap=cfg.byte_gap)
            run(bb, "frame1", command_frame(13, 0), b"\xFF" * 6, gap=cfg.byte_gap)
            run(bb, "reply1", b"\xFF" * 3, b"\x00\x00\xFF", gap=cfg.byte_gap)
            rise13 = bb.phases[-1]["last_rise"] + cfg.cs_hold
            bb.wf.set(rise13, "CS", 1)
            bb.wf.set(rise13 + 300, "CS", 0)
            state["rise"] = rise13 + 300 + cfg.cs_setup
        run(bb, "prime2", b"\xFF" * len(pre_miso), pre_miso, gap=cfg.byte_gap)
        run(bb, "frame2", command_frame(17, 4000), frame_miso, gap=cfg.byte_gap)
        run(bb, "recovery", b"\xFF" * len(recovery), bytes(recovery), gap=cfg.byte_gap)
        end2 = bb.phases[-1]["last_rise"] + cfg.cs_hold
        bb.wf.set(end2, "CS", 1)
        end2 += 200
    second = cap_decode.decode(capture_of(bb, end2, "after"), follows_open_envelope=True)
    cap.segments.append((second, hold, 1))
    return cap


def synth_two_stalls(**kw):
    """Two stalled reads in one capture: segments 0 and 2 stall, 1 and 3 close them."""
    first = synth_stall(**kw)
    other = synth_stall(**kw)
    cap = first
    cap.segments.append((other.segments[0][0], STALL_HOLD_SYSCLKS, 2))
    cap.segments.append((other.segments[1][0], STALL_HOLD_SYSCLKS, 3))
    return cap


def payload_with_high_crc():
    """A first payload byte that gives the stalled block a CRC-16 whose two bytes both have bit 7
    set, so a driver that reads a CRC byte as its R1 reads neither."""
    for k in range(256):
        data = bytes([k]) + block(7)[1:]
        crc = crc_bytes(data)
        if crc[0] & 0x80 and crc[1] & 0x80:
            return k, crc
    raise AssertionError("no such first byte")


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

    owner, d = ba.classify(st(1500), st(1500), 320, 300, 14, 14)
    check("classify: 320 and 300 MHz (6% apart) are too close to attribute a driver-looking gap, "
          "UNCLASSIFIED with that reason",
          owner == ba.UNCLASSIFIED and "clocks too close to separate" in d["reason"],
          "%s %s" % (owner, d))
    owner, d = ba.classify(st(32000), st(30000), 320, 300)
    check("classify: nor a card-looking gap at 320 and 300 MHz",
          owner == ba.UNCLASSIFIED and "clocks too close to separate" in d["reason"],
          "%s %s" % (owner, d))
    owner, _ = ba.classify(st(4), st(0), 320, 300)
    check("classify: no gap at close clocks is still NONE", owner == ba.NONE, owner)
    owner, _ = ba.classify(st(1500), st(1500), 320, 272)
    check("classify: clocks 15% apart (320 and 272 MHz) are far enough, DRIVER",
          owner == ba.DRIVER, owner)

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

    # --- a CS-high run that opens a segment loses clocks to the recorder's blind spot ---------
    first = ba.analyse([synth_acmd41(csh_clocks=14, csh_start=10)])
    check("a 14-clock CS-high run opening the segment (first rise inside the blind spot) is NOT "
          "CHECKED, naming the blind spot, and is no FAIL",
          [i["status"] for i in first.cs_high] == [ba.NOT_CHECKED]
          and "blind spot" in first.cs_high[0]["what"] and ba.tier1_failures(first) == 0,
          str(first.cs_high))
    late = ba.analyse([synth_acmd41(csh_clocks=14, csh_start=60)])
    check("the same 14 clocks starting past the blind spot are strictly judged: FAIL",
          [i["status"] for i in late.cs_high] == [ba.FAIL], str(late.cs_high))
    many = ba.analyse([synth_acmd41(csh_clocks=12, csh_start=10)])
    check("a run short by more clocks than 29 sysclks can hold (4 at 14 sysclks a clock) is "
          "still a FAIL, even at the segment's start",
          [i["status"] for i in many.cs_high] == [ba.FAIL], str(many.cs_high))
    whole = ba.analyse([synth_acmd41(csh_clocks=16, csh_start=10)])
    check("a whole run at the segment's start still PASSes",
          [i["status"] for i in whole.cs_high] == [ba.PASS], str(whole.cs_high))

    # --- SCK floating high when its pin is released is not a clock ------------------------------
    rel = ba.analyse([synth_acmd41(csh_clocks=16, release=(900, True))])
    check("a 17th rise far off the burst's pitch, with MISO changing at it, is a pin release: the "
          "16 clocks PASS and the report says so",
          [i["status"] for i in rel.cs_high] == [ba.PASS] and rel.cs_high[0]["clocks"] == 16
          and "pin release" in rel.cs_high[0]["what"] and ba.tier1_failures(rel) == 0,
          str(rel.cs_high))
    stray = ba.analyse([synth_acmd41(csh_clocks=16, release=(900, False))])
    check("the same off-pitch rise with no other pin changing is not excused: FAIL",
          [i["status"] for i in stray.cs_high] == [ba.FAIL] and stray.cs_high[0]["clocks"] == 17,
          str(stray.cs_high))
    near = ba.analyse([synth_acmd41(csh_clocks=16, release=(14, True))])
    check("a 17th rise on the burst's pitch is a clock whatever else changes: FAIL",
          [i["status"] for i in near.cs_high] == [ba.FAIL], str(near.cs_high))

    # --- a deliberate bad CRC is EXPECTED only where the wire proves it was meant ----------------
    def cmd16(crc_xor, r1, command=16):
        good7 = command_frame(command, 0x0F14)[5]
        cap = synth.synth_read(write_cfg(320, command=command, arg=0x0F14, r1=r1,
                                         command_crc=good7 ^ crc_xor))
        return ba.analyse([ba.cap_from_result(decode_synth(cap), ident="c16", cls="synthetic read",
                                              clk=320)])
    probe = cmd16(0x02, 0x08)
    c7 = only_check(probe, "CRC-7")[:1]
    check("a CMD16 whose CRC-7 is the correct one with bit 1 inverted, answered R1 $08, is "
          "EXPECTED and no FAIL", len(c7) == 1 and c7[0]["status"] == ba.EXPECTED
          and ba.tier1_failures(probe) == 0 and ba.tier1_expected(probe) == 1, str(c7))
    check("and it is its own kind, not pooled with the ordinary frames of that command",
          probe.instances[0].kind.endswith("(deliberate bad CRC-7)"),
          probe.instances[0].kind)
    check("the same frame with an R1 that has no CRC-error bit is a FAIL",
          only_check(cmd16(0x02, 0x00), "CRC-7")[0]["status"] == ba.FAIL)
    check("a different wrong bit with the CRC-error R1 is a FAIL",
          only_check(cmd16(0x04, 0x08), "CRC-7")[0]["status"] == ba.FAIL)
    check("the one-bit error on another command is a FAIL",
          only_check(cmd16(0x02, 0x08, command=17), "CRC-7")[0]["status"] == ba.FAIL)

    clean = synth.synth_write(write_cfg(320))
    want16 = ba.shape_envelope(decode_synth(clean).transactions[0])
    want16 = want16.blocks[0]["crc_expected"]

    def forced_write(sid, crc=None, response=synth.DATA_CRC_ERROR):
        cap = synth.synth_write(write_cfg(320, payload_crc=want16 ^ 0xFFFF if crc is None else crc,
                                          data_response=response))
        return ba.analyse([ba.cap_from_result(decode_synth(cap), ident="rv", cls="synthetic write",
                                              clk=320, sid=sid)])
    # No scenario sends a wrong data CRC (the host never breaks the spec), so an inverted CRC-16
    # is a FAIL wherever it appears, whatever the card answers, including the scenario id that
    # once forced one.
    for sid in ("W1", "RV4"):
        check("a write block sent with the inverted CRC-16 and rejected as a CRC error, in %s, "
              "is a FAIL" % sid,
              only_check(forced_write(sid), "CRC-16")[0]["status"] == ba.FAIL
              and ba.tier1_failures(forced_write(sid)) > 0)
    check("the inverted CRC with an accepting data response is a FAIL",
          only_check(forced_write("W1", response=synth.DATA_ACCEPTED), "CRC-16")[0]["status"]
          == ba.FAIL)
    check("a CRC that is wrong another way is a FAIL",
          only_check(forced_write("W1", crc=0x1234), "CRC-16")[0]["status"] == ba.FAIL)
    check("a wrong data CRC gives the transaction no kind of its own",
          "CRC-16" not in forced_write("W1").instances[0].kind, forced_write("W1").instances[0].kind)

    # --- an envelope whose start was cut is a fragment, not a command --------------------------
    phantom = synth.synth_write(write_cfg(320, command=63, command_crc=0xFF))
    res = decode_synth(phantom)
    env0 = res.transactions[0].envelope
    env0.complete, env0.start_cut = False, True
    res.capture.valid_from = 100
    cutan = ba.analyse([ba.cap_from_result(res, ident="cut", cls="synthetic write", clk=320)])
    check("an envelope whose start the recorder overwrote and whose first 'command' has a bad "
          "CRC-7 is a fragment: no command kind, CRC-7 NOT CHECKED, no FAIL",
          len(cutan.fragments) == 1 and cutan.fragments[0].kind.startswith("fragment")
          and [c["status"] for c in only_check(cutan, "CRC-7")][:1] == [ba.NOT_CHECKED]
          and ba.tier1_failures(cutan) == 0, str([i.kind for i in cutan.instances]))
    check("and a fragment feeds no gap statistic",
          not any(k[1].startswith("fragment") or k[1].startswith("CMD63") for k in cutan.pairs)
          and not any("fragment" in p.kind for p in cutan.pairs.values()), str(list(cutan.pairs)))
    res = decode_synth(phantom)
    uncut = ba.analyse([ba.cap_from_result(res, ident="uncut", cls="synthetic write", clk=320)])
    check("the same frame in an envelope that is not cut is a command with a bad CRC-7: FAIL",
          [c["status"] for c in only_check(uncut, "CRC-7")][:1] == [ba.FAIL]
          and not uncut.fragments,
          str(only_check(uncut, "CRC-7")))
    res = decode_synth(synth.synth_write(write_cfg(320)))
    res.transactions[0].envelope.complete = False
    res.transactions[0].envelope.start_cut = True
    res.capture.valid_from = 100
    ok_cut = ba.analyse([ba.cap_from_result(res, ident="okcut", cls="synthetic write", clk=320)])
    check("a cut envelope whose first command has a valid CRC-7 is still a command",
          not ok_cut.fragments and WRITE_KIND in [i.kind for i in ok_cut.instances],
          str([i.kind for i in ok_cut.instances]))
    cut_shape = ba.shape_envelope(FakeTxn([FakeByte(0xFF, 0xFF)] + [
        FakeByte(m, 0xFF) for m in bytes([0x7F, 0, 0, 0, 0, 0xFF])] + [FakeByte(0xFF, 0xFF)] * 4),
        cut=True)
    check("shape_envelope: a frame-looking start with a bad CRC-7 is no frame when the start is "
          "cut, and is one when it is not",
          not cut_shape.frames and cut_shape.roles[1] == "unk" and ba.shape_envelope(FakeTxn(
              [FakeByte(0xFF, 0xFF)] + [FakeByte(m, 0xFF) for m in bytes([0x7F, 0, 0, 0, 0, 0xFF])]
              + [FakeByte(0xFF, 0xFF)] * 4)).frames[0]["cmd"] == 63)

    # --- statistics are per scenario, and a register read is a register read when cut ------------
    pool = []
    for sid in ("R1", "S1"):
        for clk in (320, 250):
            _, c = write_cap(clk)
            c.kind, c.sid, c.ident = "rec", sid, "%s.%d" % (sid, clk)
            pool.append(c)
    anp = ba.analyse(pool)
    classes = sorted(set(k[0] for k in anp.pairs if not k[1].startswith("between")))
    check("transactions of one kind in different scenarios are not pooled: a pair per scenario, "
          "each with its own instances",
          classes == ["synthetic write R1", "synthetic write S1"]
          and all(len(p.groups[320]) == 1 for k, p in anp.pairs.items()
                  if k[1] == WRITE_KIND), str(classes))

    slow = []
    for clk, hp in ((320, 80), (250, 64)):
        _, c = write_cap(clk, hp=hp, pre_idle=4000, trailer_idle=4000)
        c.ident = "slow%d" % clk
        slow.append(c)
    ans = ba.analyse(slow)
    check("a clock that is neither the 400 kHz identification clock nor a hot-path one is labelled "
          "by its frequency, the same at both system clocks (2000 kHz at hp 80 and hp 64)",
          sorted(set(k[2] for k in ans.pairs)) == ["2000 kHz"], str(sorted(ans.pairs)))

    def status_txn(token_bytes):
        out = [FakeByte(0xFF, 0xFF)] + [FakeByte(m, 0xFF) for m in command_frame(13)]
        out += [FakeByte(0xFF, 0xFF), FakeByte(0xFF, 0x00)] + token_bytes
        return FakeTxn(out)
    cut_reg = status_txn([FakeByte(0xFF, 0xFF)] * 3 + [FakeByte(0xFF, 0xFE)]
                         + [FakeByte(0xFF, 0x5A)] * 10)
    sh = ba.shape_envelope(cut_reg)
    check("an SD-status read whose payload the window cut is still named a register read",
          ba.kind_label(sh) == "ACMD13 SD status (G1)" and sh.register and sh.truncated
          and count_roles(sh, "token") == 1 and count_roles(sh, "data") == 10, str(sh.roles))
    plain = ba.shape_envelope(status_txn([FakeByte(0xFF, 0x00)] + [FakeByte(0xFF, 0xFF)] * 6))
    check("a plain status check (a second status byte, no token) stays CMD13",
          ba.kind_label(plain) == "CMD13 status (S1)" and not plain.register,
          ba.kind_label(plain))

    # --- one command with two jobs is two kinds, named from its argument on the wire -----
    def frame_txn(cmd, arg):
        out = [FakeByte(0xFF, 0xFF)] + [FakeByte(m, 0xFF) for m in command_frame(cmd, arg)]
        return FakeTxn(out + [FakeByte(0xFF, 0xFF), FakeByte(0xFF, 0x00), FakeByte(0xFF, 0xFF)])
    names = [ba.kind_label(ba.shape_envelope(frame_txn(c, a)))
             for c, a in ((59, 1), (59, 0), (6, 0x80FFFFF1), (6, 0x00FFFFF1))]
    check("CMD59 on and off, and CMD6 switch and check, are four different kinds",
          names == ["CMD59 CRC (I16/LC1) [on]", "CMD59 CRC (I16/LC1) [off]",
                    "CMD6 (SP1-3) [switch]", "CMD6 (SP1-3) [check]"], str(names))

    # --- the stop command in a CMD18 envelope -----------------------------------------------------
    sh = ba.shape_envelope(multi_read(stop=True))
    labels = [ba.stage_label(sh, k) for k in range(len(sh.roles))]
    check("the CMD12 after a CMD18's last block is a frame of its own, not token polls",
          [f["cmd"] for f in sh.frames] == [18, 12] and sh.frames[1]["crc7_ok"]
          and "blk3 token wait" not in labels and ba.kind_label(sh) ==
          "CMD18 multi-block read (R2)", str((labels[-30:], [f["cmd"] for f in sh.frames])))
    gaps = []
    for k in range(1, len(labels)):
        if labels[k] != labels[k - 1] and "CMD12" in labels[k] + labels[k - 1] or \
                labels[k - 1] == "blk2 CRC" and labels[k] != "blk2 CRC":
            gaps.append("%s -> %s" % (labels[k - 1], labels[k]))
    check("its gaps are named: last block CRC to the stop frame, the frame's bytes, the R1 wait, "
          "and the tail",
          "blk2 CRC -> CMD12 pre-select" in gaps and "CMD12 pre-select -> CMD12 cmd byte 0" in gaps
          and "CMD12 cmd byte 4 -> CMD12 cmd byte 5" in gaps
          and "CMD12 cmd byte 5 -> CMD12 R1 wait" in gaps
          and "CMD12 R1 wait -> CMD12 tail" in gaps, str(gaps))
    check("the stop frame's R1 and its tail are not a 'trailing' or a token",
          "trailing" not in labels and "blk3 etok" not in labels and sh.roles[-1] == "trail",
          str(labels[-20:]))
    # --- a block the capture cuts off keeps 512 payload bytes, and its CRC is a CRC --------
    mw = multi_write().bytes
    # the data holds $FC and $FE bytes, so block 2's token is found from block 1's: token, 512
    # data, 2 CRC, 2 response, 4 busy, release, 1 idle (write); token, 512, 2 CRC, 3 polls (read)
    tok2 = [k for k, x in enumerate(mw) if x.mosi == 0xFC][0] + 523
    for extra, want_crc in ((513, 1), (512, 0), (100, 0)):
        shc = ba.shape_envelope(FakeTxn(mw[:tok2 + 1 + extra]), cut=True)
        labels = [ba.stage_label(shc, k) for k in range(tok2 + 1, tok2 + 1 + extra)]
        check("a write cut %d bytes after block 2's token: %d payload bytes, %d CRC byte(s), "
              "truncated" % (extra, min(extra, 512), want_crc),
              labels.count("blk2 payload") == min(extra, 512)
              and labels.count("blk2 CRC") == want_crc and shc.truncated,
              str(sorted(set(labels))))
    mr = multi_read().bytes
    rtok2 = [k for k, x in enumerate(mr) if x.miso == 0xFE][0] + 518
    shr = ba.shape_envelope(FakeTxn(mr[:rtok2 + 1 + 513]), cut=True)
    labels = [ba.stage_label(shr, k) for k in range(rtok2 + 1, rtok2 + 514)]
    check("a read cut one byte into block 2's CRC: 512 payload bytes and 1 CRC byte",
          labels.count("blk2 payload") == 512 and labels.count("blk2 CRC") == 1,
          str(sorted(set(labels))))
    sh2 = ba.shape_envelope(multi_read(stop=False))
    check("a two-block read with no stop frame in the envelope is shaped as before",
          [f["cmd"] for f in sh2.frames] == [18] and sh2.stop_first is None
          and sh2.roles[-1] == "trail")

    # --- the stalled read block of the W41 family is EXPECTED, and only on the exact shape -------
    def stall_report(**kw):
        an = ba.analyse([synth_stall(**kw)])
        return an, only_check(an, "stalled read block")

    def stall_row(an, status, text, name):
        rows = only_check(an, "stalled read block")
        check(name, len(rows) == 1 and rows[0]["status"] == status and text in rows[0]["where"],
              str(rows))

    def stall_fail(name, text, **kw):
        an, rows = stall_report(**kw)
        stall_row(an, ba.FAIL, text, name)
        check(name + ": counted as a tier-1 FAIL, never EXPECTED",
              ba.tier1_failures(an) > 0 and ba.tier1_expected(an) == 0,
              str((ba.tier1_failures(an), ba.tier1_expected(an))))
        return an

    stall_ok, stall_rows = stall_report()
    stall_row(stall_ok, ba.EXPECTED, "no CRC byte follows the payload",
              "W41: one CMD17, R1 $00, one token, 4,096 clocks after it, MOSI $FF, no idle, quiet "
              "to the segment's end and a following segment opened by the CS rise: EXPECTED")
    check("W41: the default fixture's following segment starts with CS high (the CS rise's own)",
          "opened by the CS rise (CS high at its first sample)" in stall_rows[0]["where"],
          stall_rows[0]["where"])
    check("W41: the EXPECTED stall is no FAIL, and its row does not name itself a stall",
          ba.tier1_failures(stall_ok) == 0 and ba.tier1_expected(stall_ok) == 1
          and "(deliberate stall)" not in stall_rows[0]["check"], str(stall_rows))
    check("W41: the EXPECTED stall says how long after the segment's last clock the CS rose",
          "400000 us after" in stall_rows[0]["where"], stall_rows[0]["where"])
    check("W41: the stalled read is its own kind, not pooled with the ordinary CMD17 reads",
          stall_ok.instances[0].kind == "CMD17 single-block read (R1) (deliberate stall)",
          stall_ok.instances[0].kind)
    for how in ("high", "recovery"):
        an_f, _ = stall_report(follow=how, recovery=[0xFF, 0x00, 0xFF])
        stall_row(an_f, ba.EXPECTED, "opened by the CS rise",
                  "W41: a following segment that opens CS high (%s) is the CS rise's own" % how)
    for sid in ("W41d", "W41h"):
        an_sid, rows_sid = stall_report(sid=sid)
        check("%s: the same shape is EXPECTED" % sid,
              len(rows_sid) == 1 and rows_sid[0]["status"] == ba.EXPECTED
              and ba.tier1_failures(an_sid) == 0, str(rows_sid))
    lead_an, _ = stall_report(lead=True)
    check("W41: the stalled read feeds no hot-path ranking",
          [p.kind for p in lead_an.pairs.values() if "stall" in p.kind] ==
          ["CMD17 single-block read (R1) (deliberate stall)"]
          and all(not p.hot for p in lead_an.pairs.values() if "stall" in p.kind)
          and not [r for r in ba.hot_rank(lead_an) + ba.hidden_rank(lead_an)
                   if "stall" in r["kind"]],
          str([(p.kind, p.hot) for p in lead_an.pairs.values()]))
    check("W41: a read that is not the stall still feeds the ranking",
          any(p.hot for p in lead_an.pairs.values() if "stall" not in p.kind),
          str([(p.kind, p.hot) for p in lead_an.pairs.values()]))
    # a stalled envelope the capture holds whole has a gap before it; that gap is not a hot-path
    # gap either (the gap is built only when the second envelope is closed)
    gap_an, _ = stall_report(lead=True, closed=True, follow=None)
    gap_pairs = [p for p in gap_an.pairs.values()
                 if p.kind.startswith("between") and "stall" in p.kind]
    check("W41: the gap before a stalled read is its own pair and has no hot-path place",
          len(gap_pairs) == 1 and not gap_pairs[0].hot
          and gap_pairs[0].kind.endswith("(stall, failed)"),
          str([(p.kind, p.hot) for p in gap_an.pairs.values()]))

    # the same envelope is judged across the segment boundary, and any other shape fails closed
    an_hold = stall_fail("W41: a CS-low hold of half the hook's wait", "the CS-low hold from the "
                         "last clock to the CS rise is", hold=STALL_HOLD_SYSCLKS // 2)
    check("W41: a failed stall is its own kind too, and has no hot-path place",
          an_hold.instances[0].kind == "CMD17 single-block read (R1) (stall, failed)"
          and not an_hold.instances[0].hot
          and "(deliberate stall)" not in only_check(an_hold, "stalled read block")[0]["check"],
          an_hold.instances[0].kind)
    stall_fail("W41: a CS-low hold of twice the hook's wait", "the CS-low hold from the last "
               "clock to the CS rise is", hold=STALL_HOLD_SYSCLKS * 2)
    # the expected hold is the whole bounded wait less the burst's own duration (4,096 clocks of
    # 14 samples each, one sample a sysclk), within 1%
    want = STALL_HOLD_SYSCLKS - STALL_BURST_SYSCLKS
    check("the stall's hold tolerance is 1% and the expected hold is the wait less the burst",
          ba.STALL_HOLD_TOLERANCE == 0.01 and ba.expected_hold(STALL_BURST_SYSCLKS) == want)
    stall_fail("W41: a hold just over the tolerance above", "hold from the last clock",
               hold=int(want * (1 + ba.STALL_HOLD_TOLERANCE)) + 1000)
    stall_fail("W41: a hold just under the tolerance below", "hold from the last clock",
               hold=int(want * (1 - ba.STALL_HOLD_TOLERANCE)) - 1000)
    # a hold the whole wait would accept at its edge but the wait less the burst does not
    stall_fail("W41: a hold inside the whole wait's band but past the burst-corrected edge",
               "hold from the last clock",
               hold=int(STALL_HOLD_SYSCLKS * (1 + ba.STALL_HOLD_TOLERANCE)) - 1000)
    for edge, hold in (("above", int(want * (1 + ba.STALL_HOLD_TOLERANCE)) - 1000),
                       ("below", int(want * (1 - ba.STALL_HOLD_TOLERANCE)) + 1000),
                       ("at the wait less the burst", want)):
        an_edge, _ = stall_report(hold=hold)
        stall_row(an_edge, ba.EXPECTED, "opened by the CS rise",
                  "W41: a hold just inside the tolerance %s is EXPECTED" % edge)
    an_nogap, _ = stall_report(hold=None)
    stall_row(an_nogap, ba.NOT_CHECKED, "the gap before the following segment is not known",
              "W41: a following segment with no known gap is NOT CHECKED")
    an_sck, _ = stall_report(follow="tail")
    stall_row(an_sck, ba.NOT_CHECKED, "the following segment was opened by an SCK edge: "
              "clocks can be hidden in the recorder's opening blind spot",
              "W41: a following segment that starts with CS low and shows no SCK rise before its "
              "CS rise is NOT CHECKED")
    check("W41: a stall whose following segment starts with CS low and shows no clock is its own "
          "kind, not hot, and no FAIL or EXPECTED",
          an_sck.instances[0].kind == "CMD17 single-block read (R1) (stall, not checked)"
          and not an_sck.instances[0].hot and an_sck.instances[0].stall
          and ba.tier1_failures(an_sck) == 0 and ba.tier1_expected(an_sck) == 0,
          an_sck.instances[0].kind)
    # a following segment that starts with CS low and shows clocks has clocked after the burst with
    # CS low: a seen fault, counted, never NOT CHECKED
    for how, text in (("clocks", "14 clock(s) after the burst with CS low, before the CS rise"),
                      ("open", "14 clock(s) after the burst with CS low, and no CS rise in the "
                       "following segment")):
        an_clk = stall_fail("W41: a following segment that starts with CS low and clocks 14 times "
                            "(%s) is a FAIL" % how, text, follow=how)
        check("W41: a stall whose following segment clocks with CS low (%s) is its own failed "
              "kind and not hot" % how,
              an_clk.instances[0].kind == "CMD17 single-block read (R1) (stall, failed)"
              and not an_clk.instances[0].hot and an_clk.instances[0].stall,
              an_clk.instances[0].kind)
    an_none, _ = stall_report(follow=None)
    stall_row(an_none, ba.NOT_CHECKED, "no segment follows",
              "W41: no following segment in the capture is NOT CHECKED, never EXPECTED")
    check("W41: NOT CHECKED is neither a FAIL nor an EXPECTED",
          ba.tier1_failures(an_none) == 0 and ba.tier1_expected(an_none) == 0)
    check("W41: a NOT CHECKED stall with no following segment is its own kind and not hot",
          an_none.instances[0].kind == "CMD17 single-block read (R1) (stall, not checked)"
          and not an_none.instances[0].hot
          and all(not p.hot for p in an_none.pairs.values() if "stall" in p.kind),
          an_none.instances[0].kind)
    an_und, _ = stall_report(follow="undecoded")
    stall_row(an_und, ba.NOT_CHECKED, "not decoded (the zero-SCK segment",
              "W41: a following segment the decoder refused is NOT CHECKED, with its reason")
    stall_fail("W41: the CS rise inside the same segment as the burst (every other part whole)",
               "aborted mid-block with CS raised in the same segment; the hook's stall holds CS "
               "low for its wait", closed=True, follow=None)
    stall_fail("W41: R1 $05", "R1 is $05", r1=0x05)
    stall_fail("W41: MOSI not $FF on a payload byte", "MOSI is $5A, not $FF, on payload byte 200",
               mosi_patch={200: b"\x5A"})
    stall_fail("W41: idle inside the burst", "idle inside the burst", idle_at=100, idle=20)
    stall_fail("W41: an edge on MOSI after the last clock, before the segment's end",
               "after the last clock", late_mosi=True)
    stall_fail("W41: a burst of 4,095 clocks", "4095 clock(s) after the start token",
               burst_clocks=4095)
    stall_fail("W41: a burst of 4,097 clocks", "4097 clock(s) after the start token",
               burst_clocks=4097)
    stall_fail("W41: one clock after the 4,096", "4097 clock(s) after the start token",
               after_clocks=1, after_gap=200)
    stall_fail("W41: a whole byte of clocks after the 4,096", "4104 clock(s) after the start token",
               after_clocks=8, after_gap=200)
    stall_fail("W41: a second command frame in the envelope", "2 command frames",
               mosi_patch={100: command_frame(13, 0)}, miso_patch={106: b"\x00\xFF\xFF"})
    stall_fail("W41: a second start token in the envelope", "2 start tokens",
               mosi_patch={100: command_frame(17, 5)}, miso_patch={106: b"\x00\xFF\xFE"})
    stall_fail("W41: the same shape on a CMD18 is a FAIL that says the first stall-shaped envelope "
               "was not a CMD17", "the first stall-shaped envelope of the capture is not a CMD17",
               cmd=18)
    stall_fail("W41: a token off the host grid", "stall not judged: token off the host grid",
               token=0x7F)
    stall_fail("W41: no token at all", "no start token in the envelope",
               token=0xFF, miso_patch={0: b"\xFF" * 512})
    stall_fail("W41: no R1 in the envelope", "the R1 is not in the envelope", r1=0xFF, token=0xFF,
               miso_patch={0: b"\xFF" * 512})
    done_an, _ = stall_report(burst_clocks=8 * 514)
    check("W41: a read whose block is whole (CRC held) and is open at its segment's end has no "
          "stall row, and its CRC-16 passes",
          not only_check(done_an, "stalled read block")
          and [c["status"] for c in only_check(done_an, "CRC-16")] == [ba.PASS]
          and done_an.instances[0].kind == "CMD17 single-block read (R1)",
          str([(c["check"], c["status"]) for i in done_an.instances for c in i.checks]))
    an_cut, _ = stall_report(burst_clocks=0, follow=None)
    stall_row(an_cut, ba.NOT_CHECKED, "no segment follows",
              "W41: a read cut inside its block by the window's end is NOT CHECKED")
    an_cut2, _ = stall_report(token=0xFF, burst_clocks=0, follow=None)
    stall_row(an_cut2, ba.NOT_CHECKED, "no segment follows",
              "W41: a read cut while polling for its token by the window's end is NOT CHECKED")
    # every check that needs only the envelope runs before the following segment is consulted, so
    # a capture that ends with the envelope open (no segment follows) still FAILs on each of them
    stall_fail("W41: no following segment, R1 $05", "R1 is $05", r1=0x05, follow=None)
    stall_fail("W41: no following segment, a second command frame", "2 command frames",
               mosi_patch={100: command_frame(13, 0)}, miso_patch={106: b"\x00\xFF\xFF"},
               follow=None)
    stall_fail("W41: no following segment, a second start token", "2 start tokens",
               mosi_patch={100: command_frame(17, 5)}, miso_patch={106: b"\x00\xFF\xFE"},
               follow=None)
    stall_fail("W41: no following segment, MOSI not $FF on a payload byte",
               "MOSI is $5A, not $FF, on payload byte 200", mosi_patch={200: b"\x5A"}, follow=None)
    stall_fail("W41: no following segment, idle inside the burst", "idle inside the burst",
               idle_at=100, idle=20, follow=None)
    stall_fail("W41: no following segment, 4,097 clocks", "4097 clock(s) after the start token",
               burst_clocks=4097, follow=None)
    stall_fail("W41: no following segment, the same shape on a CMD18", "the command is CMD18",
               cmd=18, follow=None)
    stall_fail("W41: no following segment, a token off the host grid",
               "stall not judged: token off the host grid", token=0x7F, follow=None)
    stall_fail("W41: no following segment, an edge on MOSI after the last clock",
               "after the last clock", late_mosi=True, follow=None)
    for clocks in (4088, 4095):
        an_short, _ = stall_report(burst_clocks=clocks, follow=None)
        stall_row(an_short, ba.NOT_CHECKED, "no segment follows",
                  "W41: no following segment and %d clocks, every visible part whole, is NOT "
                  "CHECKED" % clocks)
    # the clock count alone: contiguous, no idle, quiet after, a following segment that would
    # otherwise give EXPECTED
    stall_fail("W41: a contiguous burst of 4,088 clocks (511 bytes)",
               "4088 clock(s) after the start token", burst_clocks=4088)
    stall_fail("W41: a contiguous burst of 4,104 clocks (513 bytes)",
               "4104 clock(s) after the start token", burst_clocks=4104)
    an_cut3, _ = stall_report(r1=0xFF, token=0xFF, burst_clocks=0, follow=None)
    stall_row(an_cut3, ba.NOT_CHECKED, "no segment follows",
              "W41: a read cut while polling for its R1 by the window's end is NOT CHECKED")
    two = ba.analyse([synth_two_stalls()])
    two_rows = only_check(two, "stalled read block")
    check("W41: a read after the judged stall in one capture is the recovery, not a second "
          "candidate: one stall row, EXPECTED, and the later read has none",
          [r["status"] for r in two_rows] == [ba.EXPECTED]
          and len([i for i in two.instances if i.cmd == 17]) == 2
          and not [c for c in [i for i in two.instances if i.cmd == 17][1].checks
                   if c["check"] == "stalled read block"]
          and "stall" not in [i for i in two.instances if i.cmd == 17][1].kind, str(two_rows))
    whole_read = ba.analyse([ba.cap_from_result(decode_synth(synth.synth_read(write_cfg(
        320, command=17, arg=0x0F14))), ident="whole", cls="synthetic read", clk=320, sid="W41")])
    check("W41: a whole CMD17 that is not stalled has no stall row, and keeps the ordinary kind",
          not only_check(whole_read, "stalled read block") and ba.tier1_failures(whole_read) == 0
          and whole_read.instances[0].kind == "CMD17 single-block read (R1)",
          str([(c["check"], c["status"]) for i in whole_read.instances for c in i.checks]))
    for sid in ("W1", ""):
        plain, plain_rows = stall_report(sid=sid)
        check("outside the W41 family (scenario %r) the same shape has no stall row and the "
              "ordinary kind" % sid,
              not plain_rows and ba.tier1_expected(plain) == 0
              and plain.instances[0].kind == "CMD17 single-block read (R1)",
              str((plain_rows, plain.instances[0].kind)))
        saved = ba.STALL_SCENARIOS
        ba.STALL_SCENARIOS = ()
        try:
            off = ba.analyse([synth_stall(sid=sid)])
        finally:
            ba.STALL_SCENARIOS = saved
        rows_of = lambda a: [(i.kind, c["check"], c["status"], c["where"])
                             for i in a.instances for c in i.checks]
        check("outside the W41 family (scenario %r) every check is the one the audit gives with "
              "the stall grading switched off" % sid, rows_of(plain) == rows_of(off),
              str((rows_of(plain), rows_of(off))))
    short_plain = ba.analyse([synth_stall(burst_clocks=4095, sid="W1", closed=True, follow=None)])
    check("outside the family a 4,095-clock burst fails on bytes whole alone",
          [c["status"] for c in only_check(short_plain, "bytes whole")] == [ba.FAIL]
          and not only_check(short_plain, "stalled read block")
          and ba.tier1_failures(short_plain) > 0,
          str([(c["check"], c["status"]) for i in short_plain.instances for c in i.checks]))

    # --- section 11 on a recovery read that opens with two stray bytes ahead of its R1 -----------
    # These characterise what the late-reply search reports today; they are not tests of the stall
    # rule. Two stray bytes ($A5 $7D, standing in for pending data) are on MISO where the driver
    # polls for its R1. The driver's R1 is the first byte with bit 7 clear, $7D; the card's real R1
    # $00 follows. The reading of the stalled block's own CRC-16 is tested below.
    rec = ba.analyse([synth_stall(follow="recovery",
                                  recovery=[0xA5, 0x7D, 0x00, 0xFF, 0xFF, 0xFF])])
    rec_txn = [i for i in rec.instances if i.cmd == 17][-1]
    check("section 11: the recovery envelope gets no stall row, and the stalled read before it "
          "is the one EXPECTED stall",
          not [c for c in rec_txn.checks if "stalled" in c["check"]]
          and [r["status"] for r in only_check(rec, "stalled read block")] == [ba.EXPECTED],
          str(only_check(rec, "stalled read block")))
    reps = [r for r in rec_txn.grid["replies"] if r["cmd"] == 17]
    check("section 11, two stray bytes ahead of the R1: ONE reply, at the first 0 after the frame, "
          "not at the real R1",
          len(reps) == 1 and reps[0]["kind"] == "r1" and reps[0]["byte_index"] == FRAME_END
          and reps[0]["bit_offset"] == 1 and not reps[0]["on_grid"], str(reps))
    check("section 11: the reported R1 is the stray bits' $4A and the driver's R1 is $7D; both are "
          "named in the flags",
          reps[0]["r1"] == 0x4A and reps[0]["driver_r1"] == 0x7D
          and not reps[0]["r1_matches_driver"]
          and any("off-grid" in fl for fl in reps[0]["flags"])
          and any("driver's R1 byte is $7D, the card's is $4A" in fl for fl in reps[0]["flags"]),
          str(reps))
    check("section 11: the real R1 two bytes later is not reported as a reply, and the stray bytes "
          "are not named a CRC",
          reps[0]["ncr"] == 0 and not any("CRC" in fl for fl in reps[0]["flags"])
          and not any(r["byte_index"] == FRAME_END + 2 for r in reps), str(reps))

    # the hook's wait is the driver's constant, read from the driver's source text
    drv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src",
                            "micro_sd_fat32_fs.spin2")
    with open(drv_path, encoding="utf-8", errors="replace") as drv_file:
        drv_src = drv_file.read()
    drv_limit = re.search(r"^\s*XFI_POLL_LIMIT\s*=\s*([0-9_]+)", drv_src, re.M)
    # the wait is a fixed count of a three-instruction loop: POLLXFI (2 sysclks), a not-taken
    # conditional JMP (2) and a taken DJNZ (4), read from the loop's instruction lines
    loop_re = re.compile(r"^[ \t]*MOV[ \t]+xfi_wait,[ \t]*##XFI_POLL_LIMIT[^\n]*\n"
                         r"[ \t]*(\.\w+)[ \t]+POLLXFI[ \t]+wc\b[^\n]*\n"
                         r"[ \t]*if_c[ \t]+JMP[ \t]+#\.\w+[^\n]*\n"
                         r"[ \t]*DJNZ[ \t]+xfi_wait,[ \t]*#\1(?!\w)", re.M)
    loops = loop_re.findall(drv_src)
    sites = re.findall(r"^[ \t]*MOV[ \t]+xfi_wait,[ \t]*##XFI_POLL_LIMIT", drv_src, re.M)
    pass_sysclks = 2 + 2 + 4
    check("every driver poll site is the POLLXFI / not-taken if_c JMP / DJNZ loop",
          len(sites) >= 1 and len(loops) == len(sites), "%d sites, %d loops" % (len(sites),
                                                                              len(loops)))
    check("the stall's hold constant is the driver's XFI_POLL_LIMIT passes of 8 sysclks",
          drv_limit is not None and int(drv_limit.group(1).replace("_", "")) == ba.XFI_POLL_LIMIT
          and ba.XFI_POLL_PASS_SYSCLKS == pass_sysclks
          and ba.STALL_HOLD_SYSCLKS == ba.XFI_POLL_LIMIT * pass_sysclks, str(drv_limit))

    # --- the reading of the recovery read after the stall (a reading, not a verdict) -------------
    stall_crc = synth.crc16_ccitt_zero(block(7))
    stall_bits = format(stall_crc, "016b")

    def recovery_of(**kw):
        an = ba.analyse([synth_stall(follow="recovery", **kw)])
        return an, an.recoveries[0]

    rec_an, rec_row = recovery_of(recovery=[stall_crc >> 8, stall_crc & 0xFF, 0x00, 0xFF, 0xFF,
                                            0xFF])
    rd = rec_row["reading"]
    check("recovery reading: the stalled block's CRC-16 is computed over its 512 MISO bytes",
          rec_row["stall_crc"] == stall_crc and rec_row["stall_verdict"] == ba.EXPECTED
          and rec_row["scenario"] == "W41", str(rec_row))
    check("recovery reading: a CRC across the stray byte and the driver's R1 ($D9 $3D) is found "
          "byte-aligned, the driver reads $3D, and the card's $00 follows the CRC",
          rd["found"] and rd["byte_aligned"] and rd["bit_offset"] == 0 and rd["start_bit"] == 0
          and rd["stray_bytes"] == [0xD9] and rd["stray_bits"] == "11011001"
          and rd["driver_r1"] == 0x3D and rd["driver_r1_byte"] == 1 and rd["r1_after_crc"] == 0x00,
          str(rd))
    a5_an, a5_row = recovery_of(recovery=[0xA5, 0x7D, 0x00, 0xFF, 0xFF, 0xFF])
    check("recovery reading: the characterisation recovery's stray bytes ($A5 $7D) are not the "
          "stalled block's CRC-16, so the CRC is not present",
          a5_row["reading"]["found"] is False and a5_row["reading"]["driver_r1"] == 0x7D,
          str(a5_row["reading"]))
    high_k, high_crc = payload_with_high_crc()
    hi_an, hi_row = recovery_of(miso_patch={0: bytes([high_k])},
                                recovery=list(high_crc) + [0x00, 0xFF, 0xFF, 0xFF])
    hd = hi_row["reading"]
    check("recovery reading: the CRC bytes both ahead of an R1 $00 are found byte-aligned",
          hi_row["stall_crc"] == int.from_bytes(high_crc, "big") and hd["found"]
          and hd["byte_aligned"] and hd["stray_bytes"] == list(high_crc)
          and hd["driver_r1"] == 0x00 and hd["driver_r1_byte"] == 2 and hd["r1_after_crc"] == 0x00,
          str(hd))
    off_bits = "1" + stall_bits + "0" * 8 + "1" * 24
    off_an, off_row = recovery_of(recovery=[int(off_bits[i:i + 8].ljust(8, "1"), 2)
                                            for i in range(0, len(off_bits), 8)])
    od = off_row["reading"]
    check("recovery reading: the CRC at a 1-bit offset is found at offset 1, not byte-aligned, "
          "and its stray bits show it",
          od["found"] and not od["byte_aligned"] and od["bit_offset"] == 1 and od["start_bit"] == 1
          and od["r1_after_crc"] == 0x00 and od["stray_bits"].startswith("1" + stall_bits[:7]),
          str(od))
    none_an, none_row = recovery_of(recovery=[0x00, 0xFF, 0xFF, 0xFF])
    nd = none_row["reading"]
    check("recovery reading: no stray bytes, R1 $00 at once: the CRC is not present",
          nd["found"] is False and nd["stray_bytes"] == [] and nd["driver_r1"] == 0x00
          and nd["r1_after_crc"] is None, str(nd))
    late_an, late_row = recovery_of(recovery=[0x00, stall_crc >> 8, stall_crc & 0xFF, 0xFF])
    check("recovery reading: a CRC-16 that comes only after the R1 is not ahead of it: not present",
          late_row["reading"]["found"] is False and late_row["reading"]["driver_r1"] == 0x00
          and late_row["reading"]["stray_bytes"] == [], str(late_row["reading"]))
    cut_an, cut_row = recovery_of(burst_clocks=4088, recovery=[0xA5, 0x7D, 0x00, 0xFF])
    check("recovery reading: a stalled payload cut at 511 bytes cannot give a CRC",
          cut_row["stall_crc"] is None and "only 511 of 512" in cut_row["stall_crc_why"]
          and cut_row["reading"]["found"] is None and cut_row["reading"]["driver_r1"] == 0x7D,
          str(cut_row))
    # the CRC-16 in the envelope's first two MISO bytes: the prime byte and the frame's first byte,
    # so the match straddles the command frame's start and is during it
    dur_an, dur_row = recovery_of(pre_miso=b"\xFF",
                                  frame_miso=bytes([stall_crc >> 8, stall_crc & 0xFF]) + b"\xFF" * 4,
                                  recovery=[0x00, 0xFF, 0xFF, 0xFF])
    dd = dur_row["reading"]
    check("recovery reading: the CRC-16 in the frame's own MISO bytes is found, located during "
          "the command frame, byte 1 of the envelope",
          dd["found"] and dd["where"] == "during the command frame" and dd["byte_index"] == 1
          and dd["byte_aligned"] and dd["start_bit"] == -48, str(dd))
    # the CRC-16 in two bytes ahead of the command frame
    pre_an, pre_row = recovery_of(pre_miso=bytes([stall_crc >> 8, stall_crc & 0xFF]),
                                  recovery=[0x00, 0xFF, 0xFF, 0xFF])
    pd = pre_row["reading"]
    check("recovery reading: the CRC-16 in bytes ahead of the command frame is found, located "
          "before it, byte 0 of the envelope",
          pd["found"] and pd["where"] == "before the command frame" and pd["byte_index"] == 0
          and pd["byte_aligned"] and pd["driver_r1"] == 0x00, str(pd))
    check("recovery reading: a CRC found after the command frame is located after it",
          rd["where"] == "after the command frame" and rd["byte_index"] == rd["start_bit"] // 8 + 7,
          str(rd))
    check("recovery reading: a CRC-16 absent everywhere records the bits it searched",
          nd["searched_bits"] == (nd["driver_r1_byte"] + 7 + 1) * 8 and nd["searched_to_byte"] == 7,
          str(nd))
    # the counts are those of the one EXPECTED stall and nothing else, whatever the recovery holds
    counts = [(ba.tier1_failures(a), ba.tier1_expected(a))
              for a in (rec_an, hi_an, off_an, none_an, dur_an, pre_an)]
    check("recovery reading: it neither raises nor suppresses a FAIL (every count is 0 FAIL and the "
          "one EXPECTED stall)", counts == [(0, 1)] * 6, str(counts))
    # the reading is of the FIRST CMD17 after the stall: a later one changes nothing
    later = synth_stall(follow="recovery", recovery=[0x00, 0xFF, 0xFF, 0xFF])
    first_rec = synth_stall(follow="recovery", recovery=[0xD9, 0x3D, 0x00, 0xFF, 0xFF, 0xFF])
    first_rec.segments.append((later.segments[0][0], STALL_HOLD_SYSCLKS, 2))
    first_rec.segments.append((later.segments[1][0], STALL_HOLD_SYSCLKS, 3))
    two_rec = ba.analyse([first_rec]).recoveries
    check("recovery reading: it is the first CMD17 after the stall, and a later read leaves it",
          len(two_rec) == 1 and two_rec[0]["reading"]["driver_r1"] == 0x3D
          and two_rec[0]["reading"]["found"] is True, str(two_rec))
    s13_an, s13_row = recovery_of(cmd13_first=True,
                                  recovery=[stall_crc >> 8, stall_crc & 0xFF, 0x00, 0xFF, 0xFF])
    check("recovery reading: a CMD13 between the stall and the recovery is not the recovery read",
          s13_row["reading"] is not None and s13_row["reading"]["arg"] == 4000
          and s13_row["reading"]["found"] is True
          and [i.cmd for i in s13_an.instances if isinstance(i.cmd, int)] == [17, 13, 17],
          str(s13_row))
    nofollow = ba.analyse([synth_stall(follow=None)])
    check("recovery reading: a stall with no CMD17 after it has a row and no reading",
          len(nofollow.recoveries) == 1 and nofollow.recoveries[0]["reading"] is None
          and nofollow.recoveries[0]["stall_verdict"] == ba.NOT_CHECKED,
          str(nofollow.recoveries))
    check("recovery reading: a capture of the family with no stall has no reading row",
          not ba.analyse([ba.cap_from_result(decode_synth(synth.synth_read(write_cfg(
              320, command=17, arg=0x0F14))), ident="whole", cls="synthetic read", clk=320,
              sid="W41")]).recoveries and not ba.analyse([synth_stall(sid="W1")]).recoveries)
    rtext = ba.render(rec_an, ["a.log"], ba.BURST_TOL_SAMPLES)
    rdoc = ba.as_json(rec_an, ["a.log"], ba.BURST_TOL_SAMPLES)
    check("recovery reading: the report has the recovery section with the CRC-16, the stray "
          "bytes, the driver's R1 and the R1 after the CRC, and says it is a reading",
          "**Recovery read after the stall** (a reading, not a tier-1 verdict)" in rtext
          and "$%04X" % stall_crc in rtext and "$D9" in rtext and "11011001" in rtext
          and "found after the command frame, byte-aligned at envelope byte 7 (0 bits from the "
              "frame's end)" in rtext
          and "| $3D | $00 |" in rtext, rtext[rtext.find("**Recovery read"):][:1200])
    check("recovery reading: the JSON carries the reading, and only when a stall is judged",
          rdoc["recovery_after_stall"][0]["reading"]["found"] is True
          and "recovery_after_stall" not in ba.as_json(
              ba.analyse([synth_stall(sid="W1")]), ["a.log"], ba.BURST_TOL_SAMPLES),
          str(rdoc.get("recovery_after_stall")))
    cutxt = ba.render(cut_an, ["a.log"], ba.BURST_TOL_SAMPLES)
    check("recovery reading: a cut stalled payload is reported as a CRC that cannot be computed",
          "cannot be computed (only 511 of 512 payload bytes are in the capture)" in cutxt,
          cutxt[cutxt.find("**Recovery read"):][:900])
    nostall_text = ba.render(ba.analyse([ba.cap_from_result(decode_synth(synth.synth_read(
        write_cfg(320, command=17, arg=0x0F14))), ident="whole", cls="synthetic read", clk=320,
        sid="W41")]), ["a.log"], ba.BURST_TOL_SAMPLES)
    check("recovery reading: a capture of the family with no judged stall has no recovery section",
          "Recovery read after the stall" not in nostall_text
          and "test hook stalls one CMD17" in nostall_text, "")
    nonetext = ba.render(none_an, ["a.log"], ba.BURST_TOL_SAMPLES)
    check("recovery reading: no stray bytes is reported as not present, with the span searched",
          "| none | none | not present (searched 64 MISO bits of the envelope at every bit offset, "
          "from its first byte to the driver's R1 at envelope byte 7) |" in nonetext,
          nonetext[nonetext.find("**Recovery read"):][:900])

    # --- a card-wait span is judged against the card tolerance whatever owner it has --------------
    span_stats = {"n": 3, "median": 32000, "spread": 800}
    check("a card-wait span seen at one clock (UNCLASSIFIED) varying within the card tolerance "
          "is not UNEXPLAINED",
          not ba.explain_spread(span_stats, 320, ba.UNCLASSIFIED, "token wait span", "span"))
    check("the same spread on a driver gap of that size is UNEXPLAINED",
          ba.explain_spread(span_stats, 320, ba.UNCLASSIFIED, "x", "gap"))
    check("a span varying past the card tolerance is still not UNEXPLAINED: its length is the "
          "card's choice, reported with its range",
          not ba.explain_spread({"n": 3, "median": 32000, "spread": 8000}, 320, ba.UNCLASSIFIED,
                                "x span", "span")
          and not ba.explain_spread({"n": 3, "median": 32000, "spread": 8000}, 320, ba.CARD,
                                    "x span", "span"))

    # --- jitter over the spread limit, inside one build, is UNEXPLAINED ------------------
    # The synthetic SCK period is 14 sysclks, so a byte gap may spread 8 + 14 = 22.
    def jitter_caps(values_by_build):
        caps = []
        for clk in (320, 250):
            for build, values in values_by_build:
                for rep, gap in enumerate(values):
                    _, c = write_cap(clk, byte_gap=gap)
                    c.ident = "j%d.%s.%d" % (clk, build, rep)
                    c.layout = build
                    caps.append(c)
        return caps
    jg = kind_pair(ba.analyse(jitter_caps([("b1", (1500, 1510, 1524))]))).gaps[
        "cmd byte 0 → cmd byte 1"]
    check("a gap spreading 24 sysclks over three repeats of one build is UNEXPLAINED at both "
          "clocks (limit 8 + one 14-sysclk period), though its medians still read DRIVER",
          jg["owner"] == ba.DRIVER and len(jg["unexplained"]) == 2
          and "spread 24 sysclks across 3 repeats of one build" in jg["unexplained"][0]
          and "(limit 22)" in jg["unexplained"][0], str(jg["unexplained"]))
    jg = kind_pair(ba.analyse(jitter_caps([("b1", (1500, 1510, 1518))]))).gaps[
        "cmd byte 0 → cmd byte 1"]
    check("a spread of 18 is within the limit at both clocks (8 + 14 at 320, 8 + 10 at 250)",
          not jg["unexplained"], str(jg["unexplained"]))
    jg = kind_pair(ba.analyse(jitter_caps([("b1", (1500, 1512, 1522))]))).gaps[
        "cmd byte 0 → cmd byte 1"]
    check("a spread of 22 is within the limit at 320 and past it at 250, where the period is 10",
          len(jg["unexplained"]) == 1 and "at 250 MHz (limit 18)" in jg["unexplained"][0],
          str(jg["unexplained"]))
    jg = kind_pair(ba.analyse(jitter_caps([("b1", (1500, 1500)), ("b2", (1540, 1540))]))).gaps[
        "cmd byte 0 → cmd byte 1"]
    check("two builds 40 sysclks apart, each steady, are not UNEXPLAINED: the difference is "
          "reported as build medians, and the instances carry their build",
          not jg["unexplained"] and jg["per_clock"][320]["builds"] == 2
          and jg["per_clock"][320]["build_median_range"] == 40
          and jg["per_clock"][320]["within_build_spread"] == 0
          and set(i["build"] for i in jg["instances"][320]) == {"b1", "b2"}, str(jg["per_clock"]))
    jg = kind_pair(ba.analyse(jitter_caps([("b1", (1500, 1530)), ("b2", (1540, 1540))]))).gaps[
        "cmd byte 0 → cmd byte 1"]
    check("but one of those builds spreading 30 on its own is UNEXPLAINED",
          len(jg["unexplained"]) == 2, str(jg["unexplained"]))
    check("with no period known the limit is the jitter alone: 8 passes, 9 is UNEXPLAINED",
          not ba.explain_spread({"n": 3, "median": 1500, "spread": 8}, 320, ba.DRIVER, "x")
          and ba.explain_spread({"n": 3, "median": 1500, "spread": 9}, 320, ba.DRIVER, "x"))
    check("a CS-high gap has no SCK edge and gets the jitter alone, whatever the period",
          ba.explain_spread({"n": 3, "median": 30000, "spread": 9}, 320, ba.DRIVER, "CS high",
                            "gap", 14)
          and not ba.explain_spread({"n": 3, "median": 1500, "spread": 22}, 320, ba.DRIVER,
                                    "x", "gap", 14))

    # --- the build is read from the transcript's start-up lines --------------------------
    tmpd = tempfile.mkdtemp()
    try:
        logp = os.path.join(tmpd, "t.log")
        with io.open(logp, "w", encoding="utf-8") as fh:
            fh.write(u"[t] Cog0  INIT $0000_0000 $0000_0000 load\n"
                     u"[t] Cog0  INIT $0000_0FA8 $0001_3DFC jump\n"
                     u"[t] Cog1  INIT $0000_0FA8 $0000_1934 jump\n"
                     u"[t] Cog1  REC S0 dataEnd=$0000_3DC1 varAt=$0001_3DE8 extent=x\n"
                     u"[t] Cog2  INIT $0000_0FA8 $0009_9999 jump\n")
        lay = ba.layout_of(logp)
        check("layout_of names the build by each cog's first INIT jump and the recorder's REC S0",
              lay == "cog0=0000_0FA8/0001_3DFC cog1=0000_0FA8/0000_1934 cog2=0000_0FA8/0009_9999 "
                     "dataEnd=$0000_3DC1 varAt=$0001_3DE8", lay)
        with io.open(logp, "w", encoding="utf-8") as fh:
            fh.write(u"no layout here\n")
        check("a transcript that prints no layout has build '' (pooled with the unknown)",
              ba.layout_of(logp) == "" and ba.layout_of(os.path.join(tmpd, "absent")) == "")
    finally:
        shutil.rmtree(tmpd)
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
    def between_pair(kind, values):
        p = ba.Pair("synthetic rec", kind, "default")
        for v in values:
            inst = ba.Instance()
            inst.clk, inst.layout = 320, "b1"
            inst.add("CS high", "gap", v)
            p.groups.setdefault(320, []).append(inst)
        p.build()
        return p.gaps["CS high"]
    bnd = between_pair(ba.API_BOUNDARY + " CMD13 status (S1) guard → CMD17", (30000, 30400))
    inner = between_pair("between: CMD17 → CMD13 status (S1)", (3400, 3800))
    check("an API-boundary gap whose repeats differ by 400 sysclks is reported with its range, not "
          "UNEXPLAINED (it holds the caller's time); the same spread between two driver "
          "transactions is UNEXPLAINED",
          not bnd["unexplained"] and bnd["per_clock"][320]["spread"] == 400
          and "caller" in bnd["detail"].get("reason", "") and inner["unexplained"],
          str((bnd["unexplained"], bnd["detail"], inner["unexplained"])))
    check("the capture's guard status check is its own kind, not pooled with the call's own",
          any(k[1].endswith(" guard") for k in ang.pairs)
          and any(k[1].startswith("between (API boundary") and " guard " in k[1]
                  for k in ang.pairs), str(sorted(k[1] for k in ang.pairs)))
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

    wcaps = []
    for clk in (320, 250):
        for rep in (1, 2):
            cap, c = write_cap(clk)
            c.kind, c.sid, c.win, c.rep, c.ident = "rec", "W1", "HEAD" if rep == 1 else "FULL", \
                rep, "w%d.%d" % (clk, rep)
            wcaps.append(c)
    wdoc = json.loads(json.dumps(ba.as_json(ba.analyse(wcaps), ["a.log"], ba.BURST_TOL_SAMPLES),
                                 default=str))
    wgap = [g for t in wdoc["timelines"] for g in t["gaps"]
            if g["gap"] == "cmd byte 0 → cmd byte 1"]
    inst = wgap[0]["instances"]["320"] if wgap else []
    check("the JSON carries every instance of a gap: capture, scenario, window, repeat and the "
          "value in sysclks",
          len(inst) == 2 and sorted(i["capture"] for i in inst) == ["w320.1", "w320.2"]
          and sorted(i["window"] for i in inst) == ["FULL", "HEAD"]
          and all(i["scenario"] == "W1" and i["sysclks"] == 1500 and "repeat" in i for i in inst),
          str(inst))
    check("the JSON carries the EXPECTED count and the fragments",
          wdoc["summary"]["tier1_expected"] == 0 and "fragments" in wdoc
          and wdoc["tier1"] and "expected" in wdoc["tier1"][0])
    wtext = ba.render(ba.analyse(wcaps), ["a.log"], ba.BURST_TOL_SAMPLES)
    check("the report has the EXPECTED column and says what makes a bad CRC expected",
          "| EXPECTED |" in wtext and "Tier-1 checks EXPECTED" in wtext
          and "the init command-CRC probe" in wtext and "a data CRC-16 included, is a FAIL" in wtext)
    check("a report with no W41-family capture carries no word of the stalled read",
          "stalled read" not in wtext and "W41" not in wtext, "")
    stext = ba.render(ba.analyse([synth_stall()]), ["a.log"], ba.BURST_TOL_SAMPLES)
    check("the report of a W41-family capture says what makes the stalled read EXPECTED, what is "
          "NOT CHECKED and that every other shape is a FAIL, and counts it in the summary",
          "W41, W41d, W41h scenarios the test hook stalls one CMD17" in stext
          and "open at its segment's end or cut inside its block is judged as that stall" in stext
          and "the clock count must be exactly 4096" in stext
          and "one opened by an SCK edge (CS low at its first sample) is a FAIL when it shows SCK "
          "rises before its CS rise and NOT CHECKED when it shows none (clocks can be hidden in "
          "the recorder's opening blind spot)" in stext
          and "opened by the CS rise (CS high at its first sample) is EXPECTED when the CS-low "
          "hold from the last clock to the CS rise is within 1% of the hook's wait of "
          "128000000 sysclks less the burst's own duration, and a FAIL when it is not" in stext
          and "is not a CMD17 is a FAIL" in stext
          and "no following segment (the window cut it) is NOT CHECKED" in stext
          and "cannot show the wire quiet during the hold" in stext
          and "A FAIL naming the part is any of" in stext
          and "feeds no hot-path ranking" in stext
          and "is the recovery read, never a stall candidate" in stext
          and "Of those, stalled reads" in stext and "judged together with the segment that "
          "follows it): **1**" in stext, stext[stext.find("## 2. Summary"):][:900])

    # --- the card's bit grid: replies, tokens and data blocks -------------------------------------
    def reply(txn):
        return ba.wire_grid(txn)["replies"][0]

    for ncr in (1, 8):
        r = reply(cmd_txn(0, 0, "1" * (8 * ncr) + bs(0x01)))
        check("an R1 $01 on the grid at NCR %d: byte %d, bit offset 0, on the grid, not late, "
              "matching the driver's R1, no flag" % (ncr, FRAME_END + ncr),
              r["kind"] == "r1" and r["byte_index"] == FRAME_END + ncr and r["bit_offset"] == 0
              and r["ncr"] == ncr and r["on_grid"] and not r["late"] and r["r1"] == 0x01
              and r["r1_matches_driver"] and r["flags"] == [], str(r))
    r = reply(cmd_txn(0, 0, "1" * 72 + bs(0x01)))
    check("an R1 at NCR 9 is late (the limit is 64 bits after the frame) and still on the grid",
          r["ncr"] == 9 and r["late"] and r["on_grid"] and "late" in " ".join(r["flags"]), str(r))
    # the bound is in bits: the start bit within 64 bits of the frame's last bit is not late
    r = reply(cmd_txn(0, 0, "1" * 64 + bs(0x01)))
    check("a start bit exactly 64 bits after the frame (NCR 8, on the grid) is not late",
          r["bits_after_frame"] == 64 and not r["late"], str(r))
    r = reply(cmd_txn(0, 0, "1" * 65 + bs(0x01)))
    check("a start bit 65 bits after the frame is late though it sits in NCR byte 8: the bound is "
          "bits, not the byte it lands in",
          r["bits_after_frame"] == 65 and r["ncr"] == 8 and r["late"] and not r["on_grid"]
          and any("late: the R1 starts 65 bit(s)" in fl for fl in r["flags"]), str(r))
    r = reply(cmd_txn(0, 0, "1" * 160 + bs(0x01)))
    check("a late R1 at byte 20 after the frame: NCR 20, late, on the grid, byte %d" % (
        FRAME_END + 20),
          r["kind"] == "r1" and r["ncr"] == 20 and r["byte_index"] == FRAME_END + 20
          and r["late"] and r["on_grid"] and r["bit_offset"] == 0
          and any("160 bit(s) after the frame" in fl for fl in r["flags"]), str(r))

    # $C1 $7F: the bits 11000001 01111111 are an R1 $05 then $FF, the $05 starting 2 bits into the
    # first byte (an idle card's answer to a CMD12, seen 2 bits late by a driver that skips $C1)
    txn = cmd_txn(12, 0, bs(0xC1, 0x7F, 0xFF))
    r = reply(txn)
    sh = ba.shape_envelope(txn)
    check("$C1 $7F after a CMD12 reads as an R1 $05 then $FF, 2 bits late against the byte grid "
          "(byte %d, bit offset 2, NCR 0); the CMD12 went to an idle card, so it is not marked "
          "possibly data" % FRAME_END,
          r["kind"] == "r1" and r["r1"] == 0x05 and r["next_byte"] == 0xFF
          and r["byte_index"] == FRAME_END and r["bit_offset"] == 2 and r["ncr"] == 0
          and not r["on_grid"] and "possibly_data" not in r
          and any("2 bit(s) late against the byte grid" in fl for fl in r["flags"])
          and not any("possibly data" in fl for fl in r["flags"]), str(r))
    # a CMD12 is possibly data only when the capture shows the card streaming before it
    out = [FakeByte(0xFF, 0xFF), FakeByte(0xFF, 0xFE), FakeByte(0xFF, 0x5A)]
    out += [FakeByte(m, 0xFF) for m in command_frame(12)] + bit_bytes(bs(0x00) + "1" * 40)
    rp = ba.wire_grid(FakeTxn(out))["replies"][0]
    check("a CMD12 that follows data bits (0 bits in the 16 before its frame) is marked possibly "
          "data, and one that follows only idle 1s is not",
          rp["possibly_data"] and any("possibly data (0 bits in the 16 bits" in fl
                                      for fl in rp["flags"])
          and "possibly_data" not in reply(cmd_txn(12, 0, bs(0x00) + "1" * 40)), str(rp))
    check("and the driver's byte grid took $7F as the R1, which the report flags; the role "
          "analysis itself is unchanged ($C1 an NCR byte, $7F the R1)",
          r["driver_r1"] == 0x7F and not r["r1_matches_driver"]
          and any("off-grid" in fl for fl in r["flags"])
          and any("$7F" in fl and "$05" in fl for fl in r["flags"])
          and sh.frames[0]["r1"] == 0x7F and sh.roles[FRAME_END] == "ncr", str(r["flags"]))
    # the same R1 at every offset 0..7: the offset is where the start bit sits
    ok = True
    for off in range(8):
        got = reply(cmd_txn(12, 0, "1" * (off + 8) + bs(0x05) + "1" * 8))
        ok = ok and got["bit_offset"] == off and got["r1"] == 0x05 and \
            got["byte_index"] == FRAME_END + 1 and got["on_grid"] == (off == 0)
    check("an R1 $05 starting at each of the 8 bit offsets reports that offset, in byte %d" % (
        FRAME_END + 1), ok)

    # the rise: the line is low as the frame ends, then goes high with no start bit
    for low, byte in ((1, 0x7F), (2, 0x3F), (3, 0x1F)):
        r = reply(cmd_txn(0, 0, bs(byte) + "1" * 40, frame_miso=0x00))
        check("a CMD0 poll byte $%02X after a frame with MISO low is a rise, %d low bit(s), no start "
              "bit, flagged ambiguous with the legal R1 $%02X" % (byte, low, byte),
              r["kind"] == "rise" and r["low_bits"] == low and r["first_byte"] == byte
              and "r1" not in r and "after" not in r and r["ambiguous"]
              and r["alt_r1"] == byte
              and any("rise" in fl and "no start bit" in fl for fl in r["flags"]), str(r))
    r = reply(cmd_txn(0, 0, bs(0x3F) + "1" * 40))
    check("the same $3F after a frame with MISO high is an R1 starting on the grid (it is told "
          "apart by the line's level at the frame's end, not by the byte)",
          r["kind"] == "r1" and r["r1"] == 0x3F and r["on_grid"] and r["bit_offset"] == 0, str(r))
    r = reply(cmd_txn(0, 0, bs(0x3F) + "1" * 8 + bs(0x01), frame_miso=0x00))
    check("a rise followed by an R1 later in the exchange keeps both: kind rise, and the R1 $01 "
          "found after it, NCR 2",
          r["kind"] == "rise" and r["after"]["r1"] == 0x01 and r["after"]["ncr"] == 2
          and r["after"]["on_grid"], str(r))
    r = reply(cmd_txn(0, 0, "0" * 16 + "1" * 8 + bs(0x01), frame_miso=0x00))
    check("a line held low for 16 bits after CMD0 is held-low, not a rise",
          r["kind"] == "held-low" and r["low_bits"] == 16, str(r))
    r = reply(cmd_txn(0, 0, "1" * 200))
    check("no 1 to 0 edge after the frame is a reply of kind none, flagged",
          r["kind"] == "none" and r["flags"], str(r))

    # The same rule for every command: a line low at the frame's end has no start-bit edge
    r = reply(cmd_txn(17, 4000, bs(0x00) + "1" * 40, frame_miso=0x00))
    check("a CMD17 with MISO low through the frame and an R1 $00 reads $00 on the grid, with no "
          "edge (not a $7F off the grid)",
          r["kind"] == "r1" and r["r1"] == 0x00 and r["on_grid"] and r["bit_offset"] == 0
          and r["edge_less"] and r["driver_r1"] == 0x00 and r["r1_matches_driver"]
          and any("no 1 to 0 edge" in fl for fl in r["flags"]), str(r))
    r = reply(cmd_txn(12, 0, bs(0x00) + "1" * 40, frame_miso=0x00))
    check("a CMD12 with MISO low and an R1 $00 reads $00 on the grid and is flagged as possibly "
          "a busy tail (CMD12 can leave the card busy); a CMD17's is not",
          r["kind"] == "r1" and r["r1"] == 0 and r["could_be_busy"]
          and any("could be a busy tail" in fl for fl in r["flags"])
          and "could_be_busy" not in reply(cmd_txn(17, 4000, bs(0x00) + "1" * 40,
                                                   frame_miso=0x00)))
    # a low run then a 1 then a later 0 in the same byte is not a rise
    for byte, low in ((0x40, 1), (0x20, 2), (0x10, 3)):
        r = reply(cmd_txn(0, 0, bs(byte) + "1" * 40, frame_miso=0x00))
        check("a CMD0 poll byte $%02X after a frame with MISO low (a %d-bit low run, a 1, then "
              "more 0s) is a low-run, ambiguous, and not a rise" % (byte, low),
              r["kind"] == "low-run" and r["ambiguous"] and r["low_bits"] == low
              and r["alt_r1"] == byte and "after" not in r
              and any("neither a rise nor an R1" in fl for fl in r["flags"]), str(r))
    r = reply(cmd_txn(0, 0, bs(0x3F) + "1" * 80 + bs(0x01), frame_miso=0x00))
    check("after a rise an R1 is looked for only within the NCR window: a 0 more than 64 bits "
          "out is card data, not an R1", r["kind"] == "rise" and "after" not in r, str(r))
    r = reply(cmd_txn(0, 0, "", pad_bytes=0))
    items = [dict(r, item="reply", flags=r["flags"])]
    gs = ba.grid_summary(items)
    check("a capture cut right after the frame (no bit of reply) is 'not captured', not 'no "
          "reply', and does not count in replies_none",
          r["kind"] == "not-captured" and r["window_bits"] == 0
          and any("not captured" in fl for fl in r["flags"])
          and gs["replies_none"] == 0 and gs["replies_not_captured"] == 1, str(r))
    # "cut by the next frame" is told from "the capture ends at the frame"
    two = [FakeByte(0xFF, 0xFF)] + [FakeByte(m, 0xFF) for m in command_frame(55)]
    two += bit_bytes(bs(0x01) + "1" * 16)
    two += [FakeByte(m, 0xFF) for m in command_frame(41, 0x40000000)] + bit_bytes(bs(0x00) + "1" * 16)
    sh2 = ba.shape_envelope(FakeTxn(two))
    bits2 = ba._lane_bits(two, "miso")
    fs0 = (sh2.frames[0]["first"] + 6) * 8
    cut = ba._scan_reply(bits2, two, sh2, 0, fs0, fs0)
    end = ba._scan_reply(bits2, two, sh2, 1, (sh2.frames[1]["first"] + 6) * 8,
                         (sh2.frames[1]["first"] + 6) * 8)
    short = ba._scan_reply([1] * len(bits2), two, sh2, 0, fs0, fs0 + 16)
    longer = ba._scan_reply([1] * (len(bits2) + 200), two, sh2, 0, fs0, fs0 + 100)
    check("a reply window of 0 bits before a next frame is 'cut-by-next-frame', and at the last "
          "frame 'not-captured'; a no-start-bit window shorter than the NCR limit that a next "
          "frame ends is cut by it, and a longer one is a plain 'none'",
          cut["kind"] == "cut-by-next-frame" and "cut by the next frame" in cut["flags"][0]
          and end["kind"] == "not-captured" and short["kind"] == "cut-by-next-frame"
          and longer["kind"] == "none" and len(sh2.frames) == 2
          and ba.grid_summary([dict(cut, item="reply")])["replies_cut_by_next_frame"] == 1
          and ba.grid_summary([dict(cut, item="reply")])["replies_not_captured"] == 0,
          str((cut, end, short, longer)))
    # an error token needs the full 8 idle bits after it
    tk = ba.wire_grid(read_txn("1" * 16 + "00000001" + "1" * 3, pad_bytes=0))["tokens"][0]
    check("a 0000 xxxx byte with fewer than 8 bits after it cannot be checked for idle, so it is "
          "not read as an error token", tk["kind"] != "error", str(tk))
    # the decoder's marginal count on every kind of reply, and on the bytes an R1's value spans
    for what, after, kw in (("rise", bs(0x3F) + "1" * 40, {"frame_miso": 0x00}),
                            ("held-low", "0" * 16 + "1" * 40, {"frame_miso": 0x00}),
                            ("none", "1" * 100, {})):
        txn = cmd_txn(0, 0, after, **kw)
        txn.bytes[FRAME_END].marginal = 1
        r = reply(txn)
        check("a %s reply in a marginal byte carries the count and is flagged edge marginal" % what,
              r["kind"] == what and r["marginal"] == 1
              and any("edge marginal" in fl for fl in r["flags"]), str(r))
    txn = cmd_txn(0, 0, "1" * 13 + bs(0x01))              # an R1 starting at bit 5 of byte 8
    txn.bytes[FRAME_END + 2].marginal = 3                 # a byte its value bits run into
    r = reply(txn)
    check("an R1 whose value bits run into a marginal byte is flagged edge marginal",
          r["bit_offset"] == 5 and r["marginal"] == 3
          and any("edge marginal" in fl for fl in r["flags"]), str(r))
    r = reply(cmd_txn(12, 0, "0" * 40, frame_miso=0x00))
    check("an init CMD12 with MISO flat low is held-low, as CMD0 is",
          r["kind"] == "held-low" and r["low_bits"] >= 40, str(r))
    r = reply(cmd_txn(8, 0x1AA, "0" * 12 + "1" * 40, frame_miso=0x00))
    check("a line held low 12 bits after any command (CMD8 here) is held-low, not an R1",
          r["kind"] == "held-low" and r["low_bits"] == 12, str(r))
    stop = ba.wire_grid(multi_read(stop=True))["replies"]
    check("a CMD12 inside a CMD18 envelope has its reply marked possibly data; the CMD18's is not",
          len(stop) == 2 and stop[1]["cmd"] == 12 and stop[1]["possibly_data"]
          and any("possibly data" in fl for fl in stop[1]["flags"])
          and "possibly_data" not in stop[0], str(stop))
    # a low run of 4..7 bits is a rise or an R1 $0F..$01 on a low line: both readings, flagged
    for low in range(1, 8):
        r = reply(cmd_txn(0, 0, "0" * low + "1" * 40, frame_miso=0x00))
        first = int("0" * low + "1" * (8 - low), 2)
        check("a CMD0 low run of %d bit(s) then ones is a rise, ambiguous with an R1 $%02X on "
              "the grid" % (low, first),
              r["kind"] == "rise" and r["low_bits"] == low and r["first_byte"] == first
              and r["ambiguous"] and r["alt_r1"] == first and any(
                  "ambiguous: a rise, or an R1 $%02X" % first in fl for fl in r["flags"]),
              str(r))

    # A positive shift or offset is LATE. A block whose first sampled bit comes one bit before the
    # card's first data bit ($D52A for $AA55, the driver's grid one bit early) is +1: the card's
    # block is 1 bit late against the driver's first data bit.
    def block_stream(early, data=SECTOR, ones=16):
        return "1" * ones + "11111110" + "1" * early + sector_bits(data) + "1" * 64
    for early, drv in ((1, 0xD52A), (3, ((0x7 << 13) | (0xAA55 >> 3)) & 0xFFFF), (0, 0xAA55)):
        res = ba.wire_grid(read_txn(block_stream(early)))
        tk, bk = res["tokens"][0], res["blocks"][0]
        check("a read whose block starts %d bit(s) after the token's end: the token is $FE on the "
              "grid and confirmed, the card's block is $AA55, the driver's bytes read $%04X, the "
              "shift is +%d (late), one of 15 shifts passes, %d testable" % (
                  early, drv, early, 15),
              tk["kind"] == "start" and tk["confirmed"] and tk["on_grid"] and tk["value"] == 0xFE
              and bk["crc_aligned"] and bk["shift_bits"] == early and bk["card_first"] == 0xAA55
              and bk["driver_first"] == drv and bk["reference"] == "driver"
              and bk["shifts_passing"] == [early] and bk["shifts_testable"] == 15
              and not bk["ambiguous"]
              and bk["token_to_data_bits"] == early and bool(bk["flags"]) == (early != 0)
              and (early == 0 or "%d bit(s) late against" % early in bk["flags"][0]),
              str((tk, bk)))
    # every shift is tried and every pass reported: an all-zero block passes at -1 and 0
    zero = bytes(512)
    bk = ba.wire_grid(read_txn(block_stream(0, zero)))["blocks"][0]
    check("an all-zero block passes its CRC-16 at shifts -1 and 0 (the -1 window takes the token's "
          "last 0): the -1 is dropped as starting before the token's end, leaving one alignment, "
          "shift 0",
          bk["shifts_passing"] == [-1, 0] and bk["shifts_before_token"] == [-1]
          and not bk["ambiguous"] and bk["shift_bits"] == 0 and len(bk["candidates"]) == 1
          and not bk["flags"], str(bk))
    # windows that differ only by zero bits at both ends are one alignment, not several
    bk = ba.wire_grid(read_txn("1" * 16 + "11111110" + sector_bits(zero) + "0" * 5 + "1" * 64))[
        "blocks"][0]
    check("an all-zero block followed by 5 zero bits passes at shifts 0 to 5: one folded "
          "alignment, flagged as equivalent shifts +0..+5, with no single shift, the range given "
          "and the block counted as folded",
          bk["shifts_passing"] == [-1, 0, 1, 2, 3, 4, 5] and bk["shift_bits"] is None
          and bk["shift_range"] == [0, 1, 2, 3, 4, 5] and bk["folded"] and not bk["ambiguous"]
          and bk["candidates"][0]["equivalent"] == [1, 2, 3, 4, 5]
          and any("equivalent alignments: shifts +0..+5 (zero bits around the block make them "
                  "one codeword; the true start cannot be fixed by CRC)" in fl
                  for fl in bk["flags"])
          and ba.grid_summary([dict(bk, item="block")])["blocks_folded"] == 1, str(bk))
    # a late block after a 0 gap bit, whose CRC ends in 0: folded, never shown as shift 0
    def last_bit_zero(n):
        return [d for d in (block(s) for s in range(60)) if crc_bytes(d)[1] & 1 == 0][:n]
    late_data = last_bit_zero(1)[0]
    bk = ba.wire_grid(read_txn("1" * 16 + "11111110" + "0" + sector_bits(late_data) + "1" * 64))[
        "blocks"][0]
    check("a block that starts one bit late after a 0 gap bit, with a CRC ending in 0, passes at "
          "shifts 0 and +1: reported folded with the range, flagged, and not as shift 0",
          bk["shift_range"] == [0, 1] and bk["shift_bits"] is None and bk["folded"]
          and any("equivalent alignments: shifts +0..+1" in fl for fl in bk["flags"]), str(bk))
    # a CMD18: a folded block 1 followed by a clean block 2 (the next token is found after block
    # 1's last bit, not inside its trailing zeros)
    data2 = block(5)
    stream = ("1" * 16 + "11111110" + "0" + sector_bits(late_data) + "1" * 15
              + "11111110" + sector_bits(data2) + "1" * 64)
    out = [FakeByte(0xFF, 0xFF)] + [FakeByte(m, 0xFF) for m in command_frame(18, 4000)]
    res = ba.wire_grid(FakeTxn(out + bit_bytes(bs(0x00) + stream + "1" * 32)))
    check("a CMD18 whose block 1 is folded and block 2 is clean: 2 confirmed on-grid tokens, "
          "block 1 folded over shifts 0..+1, block 2 at shift 0 reading its own first bytes, and "
          "no spurious token between them",
          len(res["tokens"]) == 2 and all(t["kind"] == "start" and t["confirmed"] and t["on_grid"]
                                          for t in res["tokens"])
          and res["blocks"][0]["folded"] and res["blocks"][0]["shift_range"] == [0, 1]
          and res["blocks"][1]["shift_bits"] == 0 and not res["blocks"][1]["folded"]
          and res["blocks"][1]["card_first"] == (data2[0] << 8) | data2[1], str(res))
    # two genuinely different alignments (shifts the zero-bit rule does not join) are ambiguous
    odd = [1, 0] * 2200
    cands, dropped = ba._resolve_shifts(odd, 0, 0, [0, 3])
    check("shifts 0 and 3 that pass over bits that are not zeros at both ends are two "
          "alignments; a shift before the token's end is dropped, not counted",
          [c["shift_bits"] for c in cands] == [0, 3] and dropped == []
          and ba._resolve_shifts(odd, 0, 0, [-1, 0])[1] == [-1]
          and len(ba._resolve_shifts(odd, 0, 0, [-1, 0])[0]) == 1)
    # a CMD18 of 3 blocks: every block's CRC ends in 0 (it also passes one bit early) or in 1
    def crc_last_bit(data):
        return crc_bytes(data)[1] & 1
    zeros = [bytes(block(s)) for s in range(40) if crc_last_bit(block(s)) == 0][:3]
    ones = [bytes(block(s)) for s in range(40) if crc_last_bit(block(s)) == 1][:3]
    for name, three in (("0", zeros), ("1", ones), ("0,1,0", [zeros[0], ones[0], zeros[1]])):
        stream = "1" * 16
        for data in three:
            stream += "11111110" + sector_bits(data) + "1" * 16
        out = [FakeByte(0xFF, 0xFF)] + [FakeByte(m, 0xFF) for m in command_frame(18, 4000)]
        txn = FakeTxn(out + bit_bytes(bs(0x00) + stream + "1" * 64))
        res = ba.wire_grid(txn)
        last_zero = [crc_last_bit(d) == 0 for d in three]
        check("a CMD18 of 3 blocks whose CRCs end in bits %s: 3 confirmed on-grid $FE tokens, "
              "3 blocks each at shift 0 and not ambiguous, raw passes include -1 exactly where "
              "the CRC ends in 0, and no spurious token follows" % name,
              len(res["tokens"]) == 3 and all(t["kind"] == "start" and t["confirmed"]
                                              and t["on_grid"] for t in res["tokens"])
              and len(res["blocks"]) == 3
              and all(bk["shift_bits"] == 0 and not bk["ambiguous"] and not bk["flags"]
                      for bk in res["blocks"])
              and [(-1 in bk["shifts_passing"]) for bk in res["blocks"]] == last_zero
              and [bk["card_first"] for bk in res["blocks"]] ==
              [(d[0] << 8) | d[1] for d in three], str(res["tokens"]))
    # the bits that make a shift untestable are counted and never turned into "no alignment"
    short = "1" * 16 + "11111110" + sector_bits()
    bk = ba.wire_grid(read_txn(short, pad_bytes=0))["blocks"][0]
    check("a block that ends with its CRC passes at its shift and reports the shifts it could "
          "test (%d of 15)" % bk["shifts_testable"],
          bk["crc_aligned"] and bk["shift_bits"] == 0 and 0 < bk["shifts_testable"] < 15
          and not any("no CRC-16 alignment" in fl for fl in bk["flags"]), str(bk))
    badshort = bs(*SECTOR) + bs(*crc_bytes(bytes(b ^ 1 for b in SECTOR)))
    bk = ba.wire_grid(read_txn("1" * 16 + "11111110" + badshort, pad_bytes=0))["blocks"][0]
    check("a block that fails at every shift it could test says so with the count, and names the "
          "shifts the capture could not reach",
          not bk["crc_aligned"] and 0 < bk["shifts_testable"] < 15
          and any("no CRC-16 alignment among the %d of 15 shifts that could be tested" %
                  bk["shifts_testable"] in fl and "lie outside the capture" in fl
                  for fl in bk["flags"]), str(bk))
    # the token's actual bits: a data error token, and a start token only once its block holds
    for errbyte in (0x01, 0x02, 0x08):
        res = ba.wire_grid(read_txn("1" * 16 + format(errbyte, "08b") + "1" * 4300))
        tk = res["tokens"][0]
        check("an error token $%02X after the R1 whose would-be block was checked and fails is "
              "reported as an error token (value read from the bits, error bit set, idle after "
              "it), flagged ambiguous with the start reading, and no block" % errbyte,
              tk["kind"] == "error" and tk["value"] == errbyte and not tk["confirmed"]
              and tk["ambiguous"] and not res["blocks"]
              and any("data error token" in fl for fl in tk["flags"]), str(tk))
        res = ba.wire_grid(read_txn("1" * 16 + format(errbyte, "08b") + "1" * 64))
        tk = res["tokens"][0]
        check("the same $%02X with the capture ending inside the would-be block is never chosen "
              "as an error token: a start token that cannot be confirmed, ambiguous with it" %
              errbyte, tk["kind"] == "start" and not tk["confirmed"] and tk["ambiguous"]
              and any("also a data error token" in fl for fl in tk["flags"]), str(tk))
    for notok in (0x00, 0x10):
        tk = ba.wire_grid(read_txn("1" * 16 + format(notok, "08b") + "1" * 4300))["tokens"][0]
        check("a first 0 that begins $%02X is not a data error token (it needs 0000 and an "
              "error bit)" % notok, tk["kind"] != "error", str(tk))
    tk = ba.wire_grid(read_txn("1" * 16 + "00000011" + "10101010" + "1" * 4300))["tokens"][0]
    check("a 0000 xxxx byte that is not followed by idle 1s is not read as an error token",
          tk["kind"] != "error", str(tk))
    res = ba.wire_grid(read_txn("1" * 16 + "11111110" + "1" * 200))
    tk = res["tokens"][0]
    check("a clean $FE on the grid whose block the capture cut off is a start token the driver "
          "read, not an error token: kind start, unconfirmed and unconfirmable, no flag",
          tk["kind"] == "start" and not tk["confirmed"] and not tk["confirmable"]
          and tk["value"] == 0xFE and tk["on_grid"] and tk["flags"] == []
          and "basis" in tk and res["blocks"], str(tk))
    res = ba.wire_grid(read_txn("1" * 16 + "11111110" + "0000" + "1" * 200))
    tk = res["tokens"][0]
    check("a $FE on the grid followed by 0000 and idle, the block cut off, is still a start token "
          "(the driver's own byte is $FE), never an error token",
          tk["kind"] == "start" and tk["driver_token"] == 0xFE, str(tk))
    res = ba.wire_grid(read_txn("1" * 16 + "11111110" + "0000" + "1" * 4300))
    tk = res["tokens"][0]
    check("with the block checkable and failing, a driver $FE on the grid still decides: an "
          "unconfirmed start token, flagged, not an error token",
          tk["kind"] == "start" and not tk["confirmed"] and tk["confirmable"]
          and any("unconfirmed" in fl for fl in tk["flags"]), str(tk))
    sh = ba.shape_envelope(read_txn(block_stream(1)))
    check("and the host-grid CRC-16 check of that early block is the one that fails (the role "
          "analysis is unchanged by the bit grid)",
          sh.blocks and not sh.blocks[0]["crc_ok"])
    bad = bytearray(SECTOR)
    bad[300] ^= 0x10
    sbits = bs(*SECTOR) + bs(*crc_bytes(bytes(bad)))
    bk = ba.wire_grid(read_txn("1" * 16 + "11111110" + sbits + "1" * 64))["blocks"][0]
    check("a block whose CRC-16 holds at no shift is reported with no alignment, not guessed",
          not bk["crc_aligned"] and bk["shift_bits"] is None and bk["card_first"] is None
          and any("no CRC-16 alignment" in fl for fl in bk["flags"]), str(bk))
    bk = ba.wire_grid(read_txn("1" * 16 + "11111110" + sector_bits()[:3000]))["blocks"][0]
    check("a block the capture ends inside is reported as not checked",
          not bk["crc_aligned"] and any("not checked" in fl for fl in bk["flags"]), str(bk))
    # a token whose start is 3 bits into a byte: the driver sees no $FE, the card's grid does
    res = ba.wire_grid(read_txn("1" * 10 + "0" + sector_bits() + "1" * 64))
    tk, bk = res["tokens"][0], res["blocks"][0]
    check("a $FE token starting 3 bits into byte %d is found off-grid, and its block is placed from "
          "the token's end: reference token, shift 0, card $AA55" % (FRAME_END + 1),
          tk["kind"] == "start" and tk["bit_offset"] == 3 and tk["byte_index"] == FRAME_END + 1
          and not tk["on_grid"] and tk["driver_token"] is not None and tk["driver_token"] != 0xFE
          and bk["reference"] == "token" and bk["shift_bits"] == 0 and bk["card_first"] == 0xAA55
          and bk["driver_first"] is None, str((tk, bk)))
    mr = ba.wire_grid(read_txn("1" * 8 + "11111110"))["tokens"]
    check("a read with no block after the token still reports the token", mr and mr[0]["on_grid"])

    # the post-read CMD13: R2 on the card's grid against the driver's bytes
    txn = cmd_txn(13, 0, "1" * 5 + "0" * 16 + "1" * 16)
    r = reply(txn)
    check("an R2 $0000 starting 5 bits into a byte reads $0000 on the card's grid while the "
          "driver's bytes ($F8 then $00 $07) give R1 $00 and R2 $0007",
          r["kind"] == "r1" and r["bit_offset"] == 5 and r["r2"] == 0x0000
          and r["driver_r2"] == 0x0007 and any("R2 on the card's grid is $0000" in fl
                                               for fl in r["flags"]), str(r))
    r = reply(cmd_txn(13, 0, bs(0x00, 0x00)))
    check("an R2 on the grid has no flag", r["r2"] == 0 and r["driver_r2"] == 0
          and r["flags"] == [], str(r))
    txn = cmd_txn(13, 0, bs(0x00, 0xFF, 0xFE) + "1" * 40)
    check("a CMD13 that carries an SD-status register has R1 only, no R2",
          "r2" not in reply(txn), str(reply(txn)))

    # a write's data response token
    def response(resp_bits):
        return ba.wire_grid(write_txn(resp_bits))["responses"][0]
    r = response("00000101" + "0" * 32)
    check("a data response $05 on the grid: accepted, on the grid, the driver's byte matches, no "
          "flag", r["kind"] == "token" and r["value"] == 0x05 and r["on_grid"]
          and r["status"] == "accepted" and r["driver_token"] == 0x05 and r["flags"] == [], str(r))
    r = response("11" + "00000101" + "1" * 8)
    vals = sorted((x["value"], x["bit_offset"]) for x in r["readings"])
    check("a $05 two bits in, followed by idle 1s, reads $C1 on the driver's grid; the card's "
          "grid has two valid readings, an accepted $05 at offset 2 and a CRC error $0B at "
          "offset 3, so it is ambiguous and neither is taken as fact",
          r["kind"] == "ambiguous" and r["ambiguous"] and vals == [(0x05, 2), (0x0B, 3)]
          and "value" not in r and r["driver_token"] == 0xC1
          and any("ambiguous: 2 valid readings" in fl and "none is on the driver's byte" in fl
                  for fl in r["flags"]), str(r))
    # an idle 1 serves as an x bit: a rejected write must not read as accepted
    r = response("11111111" + "00001011" + "0" * 24)
    check("a CRC-error token $0B after an idle byte, which the driver reads as $0B on the grid, "
          "has two readings ($0B on the grid, and an accepted $85 one bit earlier) of different "
          "status: the item has no single status, and a rejected write is not reported accepted",
          r["kind"] == "ambiguous" and r["ambiguous"] and r["status_conflict"]
          and "value" not in r and "status" not in r and r["driver_token"] == 0x0B
          and sorted(x["value"] for x in r["readings"]) == [0x0B, 0x85]
          and any("no single status" in fl for fl in r["flags"]), str(r))
    r = response("10000101" + "1" * 24)
    check("a $0B one bit late reads $85 on the grid, a valid accepted token the driver takes; the "
          "$0B reading is kept beside it and the item is ambiguous with no single status",
          r["driver_token"] == 0x85 and r["kind"] == "ambiguous" and r["status_conflict"]
          and sorted((x["value"], x["status"]) for x in r["readings"])
          == [(0x0B, "CRC error"), (0x85, "accepted")] and "status" not in r, str(r))
    r = response("1" * 11 + "00001011" + "0" * 24)
    check("the same $0B 3 bits into a byte (with 3 idle bits before it) is still reported with "
          "its accepted lookalike, and is never reported as an accepted token alone",
          r["ambiguous"] and any(x["value"] == 0x0B and x["bit_offset"] == 3
                                 for x in r["readings"])
          and any(x["value"] == 0x85 for x in r["readings"]) and r["kind"] == "ambiguous"
          and r["flags"], str(r))
    r = response("111" + "00000101" + "0" * 24)
    check("a $05 starting 3 bits in, with the card busy after it, leaves the driver no byte "
          "shaped like a token; the card's grid still reads $05 at offset 3",
          r["kind"] == "token" and r["value"] == 0x05 and r["bit_offset"] == 3
          and r["driver_token"] is None
          and any("no byte shaped like a token" in fl for fl in r["flags"]), str(r))
    r = response("00000011" + "01" + "111111")
    check("a data response the driver reads as $03 (status 001, not a status) has one valid "
          "reading on the card's grid, $0D (write error) 2 bits late; it is not ambiguous, and "
          "the driver's byte is reported beside it",
          r["driver_token"] == 0x03 and r["kind"] == "token" and not r["ambiguous"]
          and r["value"] == 0x0D and r["bit_offset"] == 2 and r["status"] == "write error"
          and r["driver_status"].startswith("not a status")
          and any("driver's byte reads $03" in fl for fl in r["flags"]), str(r))
    r = response("00000011" + "01" + "00101" + "1")
    check("the same $03 with more bits after it has three valid readings, a write error $0D at "
          "offset 2, an ACCEPTED $A5 at offset 7 and a CRC error $4B at offset 0 of the next "
          "byte: the ambiguity is reported and none is taken as fact",
          r["driver_token"] == 0x03 and r["kind"] == "ambiguous" and r["ambiguous"]
          and sorted((x["value"], x["bit_offset"]) for x in r["readings"])
          == [(0x0D, 2), (0x4B, 0), (0xA5, 7)] and "value" not in r
          and any("ambiguous: 3 valid readings" in fl and "$A5 (accepted)" in fl
                  and "$0D (write error)" in fl for fl in r["flags"]), str(r))

    # Which accepted tokens can an 8-bit window read as $03 (the host's byte) when it takes some of
    # the token's bits and the rest are its neighbours', whatever those are? A $05 (xxx = 000)
    # cannot: the design's "a $03 that is a $05 off by n bits" is not met by contiguous bits.
    # Tokens with other x bits can, because the x bits are don't-care.
    def can_read_03(token):
        t8 = format(token, "08b")
        for pre in range(128):
            for post in range(128):
                s = format(pre, "07b") + t8 + format(post, "07b")
                if any(s[k:k + 8] == "00000011" for k in range(0, 15)):
                    return True
        return False
    accepted = [(x << 5) | 0x05 for x in range(8)]
    reads03 = [t for t in accepted if can_read_03(t)]
    check("a $05 cannot be windowed to $03; the accepted tokens xxx00101 that can are %s" %
          ", ".join("$%02X" % t for t in reads03),
          0x05 not in reads03 and set(reads03) >= {0x65, 0x85, 0xA5, 0xC5, 0xE5},
          str(reads03))
    check("no 8-bit window that takes any bit of a $05 token, whatever the 8 bits before and the 8 "
          "after it are, reads $03 (the $05-only form of the same claim)", not any(
              int((bs(pre) + bs(0x05) + bs(post))[k:k + 8], 2) == 0x03
              for pre in range(256) for post in range(256) for k in range(1, 16)))
    r = response("1" * 40)
    check("a write with no data response token on the card's grid is reported as none, flagged",
          r["kind"] == "none" and r["flags"], str(r))

    # through the real decoder: a waveform of the $C1 $7F exchange, analysed end to end
    wire = ba.analyse([synth_wire(12, b"\xC1\x7F\xFF\xFF")])
    inst = wire.instances[0]
    r = inst.grid["replies"][0]
    check("the $C1 $7F waveform, decoded from edges, gives the R1 $05 at bit offset 2 and the "
          "driver's $7F",
          r["cmd"] == 12 and r["r1"] == 0x05 and r["bit_offset"] == 2 and r["driver_r1"] == 0x7F,
          str(r))
    check("and it leaves tier 1 untouched: no failure, no new check",
          ba.tier1_failures(wire) == 0 and all(c["check"] in (
              "bytes whole from the CS fall", "CRC-7 of every command frame") for c in inst.checks),
          str(inst.checks))
    gtext = ba.render(wire, ["w.log"], ba.BURST_TOL_SAMPLES)
    check("the report has section 11 and names the off-grid reply, and still never says fix",
          "## 11. The card's bit grid" in gtext and "byte 7 bit 2 (NCR 0)" in gtext
          and "R1 $05" in gtext and "R1 $7F" in gtext
          and not re.search(r"\bfix(es|ed|ing)?\b", gtext, re.I) and "should" not in gtext.lower(),
          gtext[gtext.find("## 11"):][:900])
    gdoc = json.loads(json.dumps(ba.as_json(wire, ["w.log"], ba.BURST_TOL_SAMPLES), default=str))
    check("the JSON carries bit_grid with the limits, the counts and every item",
          gdoc["bit_grid"]["limits"] == {"ncr_max_bytes": 8, "shift_search_bits": 7}
          and gdoc["bit_grid"]["summary"]["replies_off_grid"] == 1
          and gdoc["bit_grid"]["items"][0]["bit_offset"] == 2
          and gdoc["bit_grid"]["items"][0]["capture"] == "wire", str(gdoc["bit_grid"]["summary"]))
    clean = ba.analyse([synth_wire(0, b"\xFF\x01\xFF\xFF")])
    check("the same exchange with the R1 on the grid has nothing flagged",
          ba.grid_summary(ba.grid_items(clean))["flagged"] == 0
          and "No item is flagged." in ba.render(clean, ["w.log"], ba.BURST_TOL_SAMPLES),
          str(ba.grid_items(clean)))
    # a clean synthesized write and read: every item on the grid
    wr = ba.analyse([write_cap(320)[1]])
    gs = ba.grid_summary(ba.grid_items(wr))
    check("a clean synthesized write has its replies and its data response on the grid, "
          "nothing flagged", gs["replies"] >= 2 and gs["responses"] == 1 and gs["flagged"] == 0,
          str(gs))
    rd = ba.analyse([ba.cap_from_result(decode_synth(synth.synth_read(write_cfg(
        320, command=synth.CMD17_READ_SINGLE if hasattr(synth, "CMD17_READ_SINGLE") else 17))),
        ident="rd", cls="synthetic read", clk=320)])
    gs = ba.grid_summary(ba.grid_items(rd))
    check("a clean synthesized read has its token and block on the grid, shift 0, and its "
          "post-read CMD13 tagged as following CMD17",
          gs["tokens"] == 1 and gs["blocks"] == 1 and gs["blocks_shifted"] == 0
          and gs["blocks_unaligned"] == 0 and gs["flagged"] == 0
          and any(i.cmd == 13 and i.grid["replies"][0].get("post_read_of") == 17
                  for i in rd.instances), str((gs, [i.kind for i in rd.instances])))
    check("a CMD13 after a write is not tagged as a post-read status",
          not any("post_read_of" in rep for i in wr.instances if i.grid
                  for rep in i.grid["replies"]))

    # the decoder's marginal count: a start edge in a byte with a data edge on a sampling rise
    txn = cmd_txn(0, 0, "1" * 8 + bs(0x01))
    txn.bytes[FRAME_END + 1].marginal = 2
    r = reply(txn)
    check("an R1 start in a byte whose marginal count is 2 is flagged edge marginal, and the count "
          "is carried; the same R1 with count 0 is not",
          r["marginal"] == 2 and any("edge marginal" in fl for fl in r["flags"])
          and reply(cmd_txn(0, 0, "1" * 8 + bs(0x01)))["marginal"] == 0, str(r))
    txn = read_txn("1" * 16 + "11111110" + sector_bits() + "1" * 64)
    txn.bytes[FRAME_END + 3].marginal = 1
    tk = ba.wire_grid(txn)["tokens"][0]
    check("a token edge in a marginal byte is flagged edge marginal",
          tk["marginal"] == 1 and any("edge marginal" in fl for fl in tk["flags"]), str(tk))
    txn = write_txn("00000101" + "0" * 32)
    txn.bytes[-9].marginal = 1                      # the byte holding the response token's start
    ba_resp = ba.wire_grid(txn)["responses"][0]
    check("a data response token start in a marginal byte is flagged edge marginal",
          ba_resp["marginal"] == 1 and any("edge marginal" in fl for fl in ba_resp["flags"]),
          str(ba_resp))

    # CMD8 and CMD58: the 5-byte reply on the card's grid against the driver's bytes
    for cmd, name in ((8, "R7"), (58, "R3")):
        body = bs(0x01, 0x00, 0x00, 0x01, 0xAA)
        r = reply(cmd_txn(cmd, 0x1AA, "1" * 8 + body))
        check("a CMD%d reply on the grid reads the same 5 bytes as the driver: no flag" % cmd,
              r["reply"] == 0x01000001AA and r["driver_reply"] == 0x01000001AA
              and r["flags"] == [], str(r))
        r = reply(cmd_txn(cmd, 0x1AA, "1" * 11 + body))
        check("a CMD%d %s starting 3 bits in is flagged: the card's grid reads $01000001AA, the "
              "driver's bytes do not" % (cmd, name),
              r["bit_offset"] == 3 and r["reply"] == 0x01000001AA
              and r["driver_reply"] != r["reply"]
              and any(fl.startswith("%s on the card's grid is $01000001AA" % name)
                      for fl in r["flags"]), str(r))
    # a CMD13 that follows CMD55 (a continuation) with no register after it has its R2 tail
    out = [FakeByte(0xFF, 0xFF)] + [FakeByte(m, 0xFF) for m in command_frame(55)]
    out += bit_bytes(bs(0x01) + "1" * 16)
    out += [FakeByte(m, 0xFF) for m in command_frame(13)]
    out += bit_bytes("1" * 3 + bs(0x00, 0x00) + "1" * 40)
    rr = ba.wire_grid(FakeTxn(out))["replies"]
    check("a continuation CMD13 with no register after it carries its R2 on the card's grid "
          "($0000, 3 bits in) beside the driver's bytes, as the role analysis gives it a tail byte",
          len(rr) == 2 and rr[1]["cmd"] == 13 and rr[1]["continuation"]
          and rr[1]["r2"] == 0x0000 and rr[1]["bit_offset"] == 3
          and any("R2 on the card's grid" in fl for fl in rr[1]["flags"]), str(rr[1]))

    # --- the wire-item arms ------------------------------------------------------------------
    if os.path.exists(ci.DEFAULT_TABLE):
        wtable = ci.parse_scenarios(ci.DEFAULT_TABLE)
        wnames = ("FI ", "RO ", "FP ", "W34 ", "one-shot OS read order")   # a missing row's prefix
        ordinary = [tci.write_log(tmp, "w_plain.log", tci.setup_line() + tci.recorder_capture(
            tci.READ, 1, "R1", "FULL", 1))]
        wl, wsk, wun = ba.load_captures(ordinary, wtable)
        miss = ba.missing_rows(wtable, wl)
        check("a run with no wire-item capture lists no wire-item or read-order row as missing",
              not any(m.startswith(wnames) for m in miss) and len(wl) == 1, str(miss[:5]))
        soft = tci.rline("[wire34] seq=1 read after -1, no-answer 0, CMD12 stops 1")
        w2log = tci.write_log(tmp, "w_w2.log", tci.setup_line("WIRE34", 320) + [soft]
                              + tci.wire_capture([tci.cmd_samples(12), tci.read_samples(7)], 1, "W2",
                                                 "WIRE34", "TIME"))
        wl, wsk, wun = ba.load_captures([w2log], wtable)
        check("a wire capture whose answer is a line printed ahead of its label is loaded (the lines reach the rule)",
              len(wl) == 1 and wl[0].sid == "W2" and not wsk and not wun, str(wsk) + str(wun))
        check("the wire rule's own guard flag is the capture's: W2 has none",
              wl[0].guard is False)
        reads3 = [tci.read_samples(1), tci.read_samples(2), tci.read_samples(3)]
        rolog = tci.write_log(tmp, "w_ro.log", tci.setup_line("RO", 320) + tci.wire_capture(
            [tci.GUARD] + reads3, 1, "RO-A1a", "RO", "FULL", frozen_by="caller", guard_joined=1,
            records=tci.ro_records(1, 3)))
        wl, wsk, wun = ba.load_captures([rolog], wtable)
        check("an RO pass with a guard is loaded with guard True",
              len(wl) == 1 and wl[0].guard is True, str(wsk) + str(wun))
        miss = ba.missing_rows(wtable, wl)
        check("a partial RO session lists the other four passes as missing (not A2H), and nothing of the other arms",
              sorted(m.split()[1] for m in miss if m.startswith("RO ")) == [
                  "RO-A1b/FULL", "RO-A2/FULL", "RO-C/FULL", "RO-D/FULL"] and not any(
                  m.startswith(("FI ", "FP ", "W34 ", "one-shot OS read order")) for m in miss),
              str([m for m in miss if "RO-" in m or "OS" in m]))
        a2log = tci.write_log(tmp, "w_a2.log", tci.setup_line("RO", 320) + tci.wire_capture(
            [tci.GUARD, reads3[0]], 1, "RO-A2", "RO", "FULL", frozen_by="caller", guard_joined=1,
            records=tci.ro_records(1, 4, fails=2, first=3, second=4, slow_read=4)
            + ["RO FIRST-FAIL index=3"]))
        wl, wsk, wun = ba.load_captures([a2log], wtable)
        miss = ba.missing_rows(wtable, wl)
        check("after a slow A2 the A2H pass is a missing row, as in the inventory",
              len(wl) == 1 and wl[0].ro_slow and any("RO-A2H/HEAD" in m for m in miss),
              str(wsk) + str(miss))
        w2p = tci.write_log(tmp, "w_w2p.log", tci.setup_line("WIRE34", 320) + [soft]
                            + tci.wire_capture([tci.read_samples(7)], 1, "W2", "WIRE34", "TIME"))
        wl, wsk, wun = ba.load_captures([w2p], wtable)
        miss = ba.missing_rows(wtable, wl)
        check("a partial W2 owes W2b, and the audit lists it",
              len(wl) == 1 and any(m.startswith("W34 W2b/FULL") for m in miss), str(wsk) + str(miss))
        os3 = tci.write_log(tmp, "w_os3.log", tci.oneshot_lines(
            "read", "NEIGHBOUR_56+OS_READ_ORDER+OS_FAIL_TENS_0+OS_FAIL_UNITS_3",
            header_extra={"k": "2"}))
        wl, wsk, wun = ba.load_captures([os3], wtable)
        miss = ba.missing_rows(wtable, wl)
        check("an OS capture whose build names index 3 owes the second capture, and the audit lists it",
              len(wl) == 1 and any("OS read order rep 2" in m for m in miss)
              and not any("OS read order rep 1" in m for m in miss), str(wsk) + str(miss))
        osn = tci.write_log(tmp, "w_osn.log", tci.oneshot_lines(
            "read", "NEIGHBOUR_56+OS_READ_ORDER+OS_FAIL_NONE", header_extra={"k": "2"}))
        wl, wsk, wun = ba.load_captures([osn], wtable)
        check("an OS capture whose build says OS_FAIL_NONE owes nothing",
              not any("OS read order" in m for m in ba.missing_rows(wtable, wl)))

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
        check("crossing-141: the report prints, never says fix, and has the measurements section",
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
