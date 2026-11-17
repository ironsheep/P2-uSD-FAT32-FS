#!/usr/bin/env python3
"""Tests for rec_extract.py, against a ring written the way the recorder writes it.

The fixtures come from a model of isp_bus_monitor's BUS_RECORDER cog: each burst opens a
segment at the next 64-byte boundary, the streamer runs on through REC_QUIET_CLKS of silence
after the last edge, the segment closes with {startPtr, startCT, lastPtr, lastCT} in the table,
and the next one starts REC_MARGIN past the last edge -- over the idle tail. The bursts are
cap_synth transactions, so every byte a segment must decode to was placed before the tool ran.

What is asserted: segments come back in order with the samples they were written with; the
ones the ring has since overwritten are discarded or trimmed at the front, never returned
whole; gaps and start times come back to the sysclk; a lost transcript row is reported and the
segment it touches is not decoded; a dump without the REC1 magic is refused.

Run:  python3 tools/test_rec_extract.py
"""

import io
import json
import os
import shutil
import struct
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cap_decode  # noqa: E402
import cap_synth as synth  # noqa: E402
import rec_extract as rec  # noqa: E402

PASSED = []
FAILED = []

LAYOUT = synth.LAYOUT_BASE56
CS_SCK = (1 << LAYOUT.bits["CS"]) | (1 << LAYOUT.bits["SCK"])
MODE_BASE56 = 0xE006_0000 | 0x0080_0000 | (7 << 20)
SPS = 2                                         # sysclks per sample


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
    else:
        FAILED.append((name, detail))


def small_cfg(**kw):
    """A cap_synth transaction short enough that a few fit a small ring. hp is in samples;
    the card and host launch inside the half period so every bit is sampled where it sits."""
    base = dict(layout=LAYOUT, hp=2, launch=1, burst_launch=1, byte_gap=40, cs_setup=30,
                cs_hold=20, reselect=100, t_entry=40, t_exit=60, pre_idle=16,
                trailer_idle=16, busy_bytes=2)
    base.update(kw)
    return synth.Config(**base)


class RecorderModel(object):
    """The ring, the table and the control block, written as the recorder cog writes them."""

    def __init__(self, ring_blocks=1024, seg_max=16, quiet=2_000, margin=128):
        self.ring_base = 0x4_0000
        self.size = ring_blocks * 64
        self.ring = bytearray(b"\xEE" * self.size)      # stale bytes from before the run
        self.seg_max = seg_max
        self.quiet = quiet
        self.margin = margin
        self.table = bytearray(seg_max * 16)
        self.closed = 0
        self.next_off = 0
        self.abs_next = 0
        self.ct = 0x7FFF_F000                           # crosses the 2^32 wrap on purpose
        self.t0 = self.ct
        self.stop_ptr = 0
        self.stop_ct = 0
        self.frontier = 0
        self.segments = []                              # what each segment holds, by index

    def _write(self, off, data):
        for i, value in enumerate(data):
            self.ring[(off + i) % self.size] = value

    def burst(self, samples, gap, freeze_at=None):
        """One active stretch. `gap` sysclks of idle before it; freeze_at cuts it short."""
        self.ct = (self.ct + gap) & 0xFFFF_FFFF
        start_off = self.next_off
        start_abs = self.abs_next
        start_ct = self.ct
        edges = [i for i in range(1, len(samples))
                 if (samples[i] ^ samples[i - 1]) & CS_SCK]
        last_edge = edges[-1] if edges else 0
        if freeze_at is not None:
            written = bytes(samples[:freeze_at])
            last = stop = freeze_at
            expect = written
        else:
            stop = last_edge + self.quiet // SPS
            idle = samples[-1:] * max(0, stop - len(samples))
            written = bytes(samples[:stop]) + idle
            last = last_edge
            extended = bytes(samples) + samples[-1:] * (self.margin + 64)
            expect = extended[:last_edge + self.margin]
        self._write(start_off, written)
        last_ct = (start_ct + last * SPS) & 0xFFFF_FFFF
        stop_ct = (start_ct + stop * SPS) & 0xFFFF_FFFF
        entry = struct.pack("<4I", self.ring_base + start_off, start_ct,
                            self.ring_base + (start_off + last) % self.size, last_ct)
        slot = (self.closed % self.seg_max) * 16
        self.table[slot:slot + 16] = entry
        self.segments.append({"index": self.closed, "abs_start": start_abs,
                              "abs_end": start_abs + len(expect), "expect": expect,
                              "start_ct": start_ct, "last_ct": last_ct})
        self.closed += 1
        self.stop_ptr = self.ring_base + (start_off + stop) % self.size
        self.stop_ct = stop_ct
        self.frontier = start_abs + stop
        self.ct = stop_ct
        nxt = -(-(start_off + last + self.margin) // 64) * 64
        self.next_off = nxt % self.size
        self.abs_next = start_abs + (nxt - start_off)

    def meta_bytes(self, hub_bytes, frozen=True, suite_done=1, magic=rec.REC_MAGIC):
        note_base = self.ring_base - self.seg_max * 16 - 64 - 64
        notes = [0] * rec.NOTE_LONGS
        notes[rec.NOTE_MAGIC] = magic
        notes[rec.NOTE_SELF] = note_base
        notes[rec.NOTE_CTL] = note_base + 64
        notes[rec.NOTE_SEGS] = note_base + 128
        notes[rec.NOTE_SEG_MAX] = self.seg_max
        notes[rec.NOTE_RING] = self.ring_base
        notes[rec.NOTE_RING_BYTES] = self.size
        notes[rec.NOTE_HUB_BYTES] = hub_bytes
        notes[rec.NOTE_ANCHOR_DAT] = 0x1888 + 0x431
        notes[rec.NOTE_ANCHOR_STK] = 0xC2A0
        notes[rec.NOTE_CLKFREQ] = 350_000_000
        notes[rec.NOTE_SUITE_DONE] = suite_done
        notes[rec.NOTE_FROZEN] = 0xFFFF_FFFF if frozen else 0
        notes[rec.NOTE_QUIET] = self.quiet
        notes[rec.NOTE_MARGIN] = self.margin
        notes[rec.NOTE_XFRQ] = 0x4000_0000
        ctl = [0] * rec.CTL_LONGS
        ctl[rec.CTL_TRIGGER] = 1
        ctl[rec.CTL_DONE] = 1
        ctl[rec.CTL_STAGE] = 10
        ctl[rec.CTL_T0] = self.t0
        ctl[rec.CTL_T1] = (self.ct + 1000) & 0xFFFF_FFFF
        ctl[rec.CTL_MODE] = MODE_BASE56
        ctl[rec.CTL_FREEZE] = 1
        ctl[rec.CTL_SEGS] = self.closed
        ctl[rec.CTL_STOPPTR] = self.stop_ptr
        ctl[rec.CTL_STOPCT] = self.stop_ct
        return (struct.pack("<%dI" % rec.NOTE_LONGS, *notes)
                + struct.pack("<%dI" % rec.CTL_LONGS, *ctl) + bytes(self.table))

    def written_prefix(self):
        """Bytes from the ring base to the newest segment's last edge plus the margin, rounded
        up to a 16-byte row: what the audit vehicle dumps when the ring has not wrapped."""
        newest = self.segments[-1]
        return -(-newest["abs_end"] // 16) * 16

    def labelled(self, label, ring_len=None, drop_ring_row=None):
        """One capture as the audit vehicle prints it: the label line, then META and RING
        headings that declare their lengths, and no HUB block."""
        prefix = "[2026-01-01T00:00:00.000] "
        meta = self.meta_bytes(0)[:rec.NOTE_LONGS * 4 + rec.CTL_LONGS * 4 + self.closed * 16]
        ring_len = self.written_prefix() if ring_len is None else ring_len
        lines = [prefix + "Cog1  REC CAPTURE " + label]
        lines.append(prefix + "Cog1  REC ANSWER seq=1 status=0 expect=0 match=1")
        lines += rec.render_dump("REC META #$%04X_%04X" % (len(meta) >> 16, len(meta) & 0xFFFF),
                                 meta, cog=1)
        ring_lines = rec.render_dump("REC RING #$%04X_%04X" % (ring_len >> 16, ring_len & 0xFFFF),
                                     bytes(self.ring[:ring_len]), cog=1)
        if drop_ring_row is not None:
            del ring_lines[1 + drop_ring_row]
        lines += ring_lines
        return [line + "\n" for line in lines]

    def transcript(self, hub=b"\x5A" * 100, drop_ring_row=None, magic=rec.REC_MAGIC):
        lines = ["[2026-01-01T00:00:00.000] Cog0  * SUITE STACK: t=30s depth=90 of 948"]
        lines += rec.render_dump(rec.HEAD_META, self.meta_bytes(len(hub), magic=magic))
        ring_lines = rec.render_dump(rec.HEAD_RING, bytes(self.ring))
        if drop_ring_row is not None:
            del ring_lines[1 + drop_ring_row]
        # Another cog's output landing in the middle of a block must not join it.
        ring_lines.insert(5, "[2026-01-01T00:00:00.000] Cog1   $0000_0040: $00, $00")
        lines += ring_lines
        lines += rec.render_dump(rec.HEAD_HUB, hub)
        lines.append("[2026-01-01T00:00:00.000] Cog0  END_SESSION")
        return [line + "\n" for line in lines]


def run(model, **kw):
    dumps = rec.parse_dumps(model.transcript(**kw))
    meta, ring, segs, frontier = rec.build(dumps)
    rec.decode_segments(meta, segs, rec.layout_for(meta))
    return dumps, meta, segs, frontier


def commands(seg):
    return [t.command for t in seg.decoded.transactions] if seg.decoded else None


def _run(tmp):
    read = synth.synth_read(small_cfg())
    write = synth.synth_write(small_cfg(command=synth.CMD24_WRITE_SINGLE))

    # --- three segments, no wrap ---------------------------------------------
    model = RecorderModel()
    model.burst(read.samples, gap=5_000)
    model.burst(write.samples, gap=70_000)
    model.burst(read.samples, gap=1_234)
    dumps, meta, segs, frontier = run(model)
    kept = [s for s in segs if s.samples is not None]
    check("every segment written is returned, in order",
          [s.index for s in kept] == [0, 1, 2], str([(s.index, s.status) for s in segs]))
    check("each segment's samples are exactly what was written, margin included",
          all(s.samples == model.segments[s.index]["expect"] for s in kept),
          str([(len(s.samples), len(model.segments[s.index]["expect"])) for s in kept]))
    check("the frontier is where the streamer last stopped", frontier == model.frontier,
          "%s vs %s" % (frontier, model.frontier))
    check("the gap before a segment is its last-edge-to-start time, to the sysclk",
          kept[1].gap_before == 70_000 + model.quiet and kept[2].gap_before == 1_234 + model.quiet,
          str([s.gap_before for s in kept]))
    check("a segment's start time is measured from the trigger across the CT wrap",
          kept[0].since_trigger == 5_000, str(kept[0].since_trigger))
    check("a read segment decodes to CMD17 then CMD13", commands(kept[0]) == [17, 13],
          str(commands(kept[0])))
    check("a write segment decodes to CMD24 then CMD13", commands(kept[1]) == [24, 13],
          str(commands(kept[1])))
    txn = kept[1].decoded.write_transactions()[0] if kept[1].decoded else None
    check("the written block comes back off MOSI with a good CRC and an accepted response",
          txn is not None and txn.payload == write.reference
          and txn.phase("data-crc").detail["crc_ok"]
          and txn.phase("data-response").detail["accepted"],
          str(txn and [f.reason for f in txn.failures]))
    rtxn = kept[2].decoded.read_transactions()[0] if kept[2].decoded else None
    check("the read block comes back off MISO", rtxn is not None and rtxn.payload == read.reference)
    check("the base-56 channel map is taken from the mode word",
          rec.layout_for(meta) is synth.LAYOUT_BASE56)
    check("a decimated segment is decoded with the decimation noted",
          any("one sample is 2 sysclks" in n for n in kept[0].decoded.notes),
          str(kept[0].decoded.notes))
    check("another cog's row inside a block is not taken into it",
          not dumps[rec.HEAD_RING].holes() and not dumps[rec.HEAD_RING].disorder)

    # --- CS held low past the quiet period: the CS rise is a segment of its own ------
    cs_bit = LAYOUT.bits["CS"]
    last_rise = max(i for i in range(1, len(read.samples))
                    if (read.samples[i] >> cs_bit) & 1 and not (read.samples[i - 1] >> cs_bit) & 1)
    open_samples = read.samples[:last_rise]             # ends with CS low: an open envelope
    idle = bytes([read.samples[-1]]) * 200              # CS high, nothing moving, no SCK edge
    model = RecorderModel()
    model.burst(open_samples, gap=5_000)
    model.burst(idle, gap=17_000)
    dumps, meta, segs, frontier = run(model)
    s0, s1 = segs[0], segs[1]
    check("the segment before a CS-only tail ends with CS still low",
          s0.decoded is not None and s0.decoded.transactions[-1].envelope.cs_rise is None)
    check("a CS-only segment after an open envelope decodes as that envelope's close",
          s1.decode_error is None and s1.decoded is not None and s1.decoded.cs_close_tail
          and not s1.decoded.transactions, str(s1.decode_error))
    check("the CS-low hold is the previous last edge to the CS rise, in sysclks",
          s1.decoded is not None and s1.decoded.cs_hold_sysclks == 17_000 + model.quiet
          == s1.gap_before, str(s1.decoded and s1.decoded.cs_hold_sysclks))
    text = io.StringIO()
    rec.report(meta, segs, dumps, stream=text)
    check("the report names the close and its hold",
          "closing the previous segment's open envelope" in text.getvalue(), text.getvalue()[-300:])

    model = RecorderModel()
    model.burst(read.samples, gap=5_000)                # envelope closed: nothing left open
    model.burst(idle, gap=17_000)
    dumps, meta, segs, frontier = run(model)
    check("a zero-SCK segment after a CLOSED envelope is still refused",
          segs[1].decoded is None and "never rises" in (segs[1].decode_error or ""),
          str(segs[1].decode_error))

    model = RecorderModel()
    model.burst(idle, gap=5_000)                        # no segment before it at all
    dumps, meta, segs, frontier = run(model)
    check("a zero-SCK segment with no segment before it is refused",
          segs[0].decoded is None and "never rises" in (segs[0].decode_error or ""))

    moving = bytearray(idle)
    moving[50] ^= 1 << LAYOUT.bits["MOSI"]
    model = RecorderModel()
    model.burst(open_samples, gap=5_000)
    model.burst(bytes(moving), gap=17_000)
    dumps, meta, segs, frontier = run(model)
    check("a zero-SCK segment with MOSI activity after an open envelope is still refused",
          segs[1].decoded is None and segs[1].decode_error is not None)

    # --- the ring wraps: old segments are overwritten -------------------------
    model = RecorderModel(ring_blocks=1024, seg_max=64)
    for k in range(9):
        model.burst(read.samples if k % 2 == 0 else write.samples, gap=3_000 + k)
    dumps, meta, segs, frontier = run(model)
    floor = model.frontier + model.margin - model.size
    whole = [m for m in model.segments if m["abs_start"] >= floor]
    gone = [m for m in model.segments if m["abs_end"] <= model.frontier - model.size]
    by_index = {s.index: s for s in segs}
    check("the fixture wraps the ring at least once", len(gone) >= 2, str(len(gone)))
    check("every segment newer than the overwrite floor comes back whole",
          all(by_index[m["index"]].samples == m["expect"] for m in whole),
          str([(m["index"], by_index[m["index"]].status) for m in whole]))
    check("no segment the ring has overwritten is returned",
          all(by_index[m["index"]].samples is None for m in gone),
          str([(m["index"], by_index[m["index"]].status) for m in gone]))
    partial = [s for s in segs if s.samples is not None
               and s.samples != model.segments[s.index]["expect"]]
    check("a segment cut by the overwrite floor keeps only its tail, and says so",
          all(model.segments[s.index]["expect"].endswith(s.samples) and s.notes for s in partial),
          str([(s.index, s.notes) for s in partial]))
    check("no stale ring byte from before the run is returned",
          all(b"\xEE" not in s.samples for s in segs if s.samples is not None))

    # --- the table wraps: only the newest REC_SEG_MAX entries are indexed ------
    tiny = small_cfg(command=13)
    model = RecorderModel(ring_blocks=1024, seg_max=4)
    for k in range(7):
        model.burst(synth.synth_read(tiny).samples[:2_000], gap=10_000)
    dumps, meta, segs, frontier = run(model)
    check("a table that wrapped indexes only its last REC_SEG_MAX segments",
          [s.index for s in segs] == [3, 4, 5, 6], str([s.index for s in segs]))
    check("and returns them intact",
          all(s.samples == model.segments[s.index]["expect"] for s in segs))

    # --- one segment longer than the ring: its wraps come from the CT span -----
    model = RecorderModel(ring_blocks=128)
    model.burst(read.samples, gap=2_000)
    model.burst(read.samples, gap=2_000)
    dumps, meta, segs, frontier = run(model)
    newest = segs[-1]
    want = model.segments[-1]["expect"]
    check("a segment longer than the ring returns only the tail the ring still holds",
          newest.samples is not None and len(newest.samples) < len(want)
          and want.endswith(newest.samples)
          # last edge + margin, less the floor (frontier + margin - size), where the frontier
          # is the last edge plus the quiet tail: the ring less the tail.
          and len(newest.samples) == model.size - model.quiet // SPS,
          "%s of %d" % (len(newest.samples or b""), len(want)))
    check("and the older segment it overran is discarded", segs[0].samples is None,
          segs[0].status)

    # --- frozen while a segment was open -------------------------------------
    model = RecorderModel()
    model.burst(read.samples, gap=4_000)
    model.burst(write.samples, gap=4_000, freeze_at=6_000)
    dumps, meta, segs, frontier = run(model)
    check("the segment the freeze closed ends exactly where the streamer stopped",
          segs[-1].samples == bytes(write.samples[:6_000]),
          "%d vs 6000" % len(segs[-1].samples or b""))

    # --- a lost row is a hole, never a guess ---------------------------------
    model = RecorderModel()
    model.burst(read.samples, gap=5_000)
    model.burst(write.samples, gap=5_000)
    victim = (model.segments[1]["abs_start"] + 500) // 16
    dumps, meta, segs, frontier = run(model, drop_ring_row=victim)
    check("a lost ring row is reported as a hole at its offset",
          dumps[rec.HEAD_RING].holes() == [(victim * 16, 16)], str(dumps[rec.HEAD_RING].holes()))
    check("the segment it touches is not decoded, and the other one is",
          segs[1].samples is None and segs[1].status == "ring rows lost"
          and segs[0].samples == model.segments[0]["expect"],
          str([(s.index, s.status) for s in segs]))

    # --- refusals -------------------------------------------------------------
    model = RecorderModel()
    model.burst(read.samples, gap=5_000)
    try:
        rec.build(rec.parse_dumps(model.transcript(magic=0x1234_5678)))
        FAILED.append(("a META block without the REC1 magic is REFUSED", "accepted"))
    except rec.RecError as exc:
        check("a META block without the REC1 magic is REFUSED", "magic" in str(exc), str(exc))
    try:
        rec.build(rec.parse_dumps(["Cog0  * nothing here\n"]))
        FAILED.append(("a transcript with no REC META is REFUSED", "accepted"))
    except rec.RecError as exc:
        check("a transcript with no REC META is REFUSED", "REC META" in str(exc), str(exc))

    # --- the command line, end to end ------------------------------------------
    model = RecorderModel()
    model.burst(read.samples, gap=5_000)
    model.burst(write.samples, gap=9_000)
    path = os.path.join(tmp, "run.log")
    with open(path, "w") as handle:
        handle.writelines(model.transcript(hub=bytes(range(256)) * 2))
    out_dir = os.path.join(tmp, "out")
    text = io.StringIO()
    with redirect_stdout(text):
        code = rec.main([path, "-o", out_dir])
    check("the command line exits 0 on a clean dump", code == 0, text.getvalue()[-400:])
    check("its report names both segments' commands",
          "CMD17" in text.getvalue() and "CMD24" in text.getvalue(), text.getvalue()[-400:])
    cap_path = os.path.join(out_dir, "run.rec.0001.cap")
    try:
        result = cap_decode.decode_file(cap_path)
        check("a segment .cap it writes opens in cap_decode.py and decodes",
              [t.command for t in result.transactions] == [24, 13])
    except (OSError, cap_decode.DecodeError) as exc:
        FAILED.append(("a segment .cap it writes opens in cap_decode.py and decodes", str(exc)))
    with open(os.path.join(out_dir, "run.hub.bin"), "rb") as handle:
        check("the hub block is written out as bytes", handle.read() == bytes(range(256)) * 2)

    # --- several labelled captures in one transcript --------------------------
    first = RecorderModel()
    first.burst(read.samples, gap=6_000)
    second = RecorderModel()
    second.burst(write.samples, gap=6_000)
    second.burst(read.samples, gap=3_000)
    label_a = ("seq=1 id=R1 row=R1 arm=DEFAULT clk=320_000_000 hp=7 speed=default rep=1 "
               "win=FULL dt_us=0")
    label_b = ("seq=2 id=W1 row=W1 arm=DEFAULT clk=320_000_000 hp=4 speed=high rep=2 "
               "win=HEAD dt_us=1_200")
    lines = (["[2026-01-01T00:00:00.000] Cog0  * SUITE STACK: t=5s depth=90 of 948\n"]
             + first.labelled(label_a)
             + ["[2026-01-01T00:00:00.000] Cog0  * SUITE STACK: t=10s depth=90 of 948\n"]
             + second.labelled(label_b))
    captures = rec.split_captures(lines)
    check("a transcript with two label lines splits into two captures",
          [c[0] and c[0].get("id") for c in captures] == ["R1", "W1"], str([c[0] for c in captures]))
    check("label numbers lose their digit grouping and text stays text",
          captures[0][0]["clk"] == 320_000_000 and captures[1][0]["dt_us"] == 1200
          and captures[1][0]["speed"] == "high" and captures[0][0]["rep"] == 1,
          str(captures[0][0]))
    decoded = []
    for label, chunk in captures:
        dumps = rec.parse_dumps(chunk)
        meta, ring, segs, frontier = rec.build(dumps, label.get("hp"))
        rec.decode_segments(meta, segs, rec.layout_for(meta))
        decoded.append((label, dumps, meta, segs))
    check("each capture decodes from its own blocks only",
          [commands(s) for s in decoded[0][3]] == [[17, 13]]
          and [commands(s) for s in decoded[1][3]] == [[24, 13], [17, 13]],
          str([[commands(s) for s in d[3]] for d in decoded]))
    check("each capture's samples are exactly what its segments wrote",
          all(s.samples == m.segments[s.index]["expect"]
              for (_, _, _, segs), m in zip(decoded, (first, second)) for s in segs))
    check("a ring dumped only as far as its segments wrote has no holes",
          not decoded[0][1][rec.HEAD_RING].holes() and not decoded[1][1][rec.HEAD_RING].holes()
          and decoded[0][1][rec.HEAD_RING].declared == first.written_prefix(),
          str(decoded[0][1][rec.HEAD_RING].holes()))
    check("a META dumped only through the closed segments' entries has no holes",
          not decoded[1][1][rec.HEAD_META].holes() and decoded[1][2].segs_closed == 2,
          str(decoded[1][1][rec.HEAD_META].holes()))
    check("the label's hp is written into each segment's .cap header",
          rec.segment_header(decoded[1][2], decoded[1][3][0], LAYOUT)["hp"] == "4"
          and rec.segment_header(decoded[0][2], decoded[0][3][0], LAYOUT)["hp"] == "7")
    check("without a label hp is the driver's for 25 MHz: 7 at 320 MHz, 5 at 250, 7 at 350",
          rec.driver_hp(320_000_000) == 7 and rec.driver_hp(250_000_000) == 5
          and rec.driver_hp(350_000_000) == 7 and rec.driver_hp(100_000_000) == 4)
    check("a transcript with no label is one capture, as before",
          len(rec.split_captures(model.transcript())) == 1
          and rec.split_captures(model.transcript())[0][0] is None)

    # --- a row lost inside the declared length is a hole; past it nothing is ---
    lost = RecorderModel()
    lost.burst(read.samples, gap=5_000)
    lost.burst(write.samples, gap=5_000)
    victim = (lost.segments[1]["abs_start"] + 300) // 16
    chunk = rec.split_captures(lost.labelled(label_a, drop_ring_row=victim))[0][1]
    dumps = rec.parse_dumps(chunk)
    meta, ring, segs, frontier = rec.build(dumps, 7)
    check("a row lost inside the declared ring length is reported as the one hole",
          dumps[rec.HEAD_RING].holes() == [(victim * 16, 16)], str(dumps[rec.HEAD_RING].holes()))
    check("the segment it touches is not decoded and the other one is",
          segs[1].status == "ring rows lost" and segs[0].samples == lost.segments[0]["expect"],
          str([(s.index, s.status) for s in segs]))
    short = rec.split_captures(lost.labelled(label_a, ring_len=lost.segments[1]["abs_start"]))[0][1]
    dumps = rec.parse_dumps(short)
    meta, ring, segs, frontier = rec.build(dumps, 7)
    check("a segment past the declared length is named as not dumped, never as a hole",
          not dumps[rec.HEAD_RING].holes() and segs[1].status == "beyond the dumped range"
          and segs[0].samples == lost.segments[0]["expect"],
          str([(s.index, s.status) for s in segs]) + str(dumps[rec.HEAD_RING].holes()))

    # --- the command line on a labelled transcript ------------------------------
    path = os.path.join(tmp, "audit.log")
    with open(path, "w") as handle:
        handle.writelines(lines)
    out_dir = os.path.join(tmp, "audit")
    text = io.StringIO()
    with redirect_stdout(text):
        code = rec.main([path, "-o", out_dir])
    check("the command line exits 0 on two clean labelled captures", code == 0,
          text.getvalue()[-400:])
    check("its report heads each capture with its label",
          text.getvalue().count("=== capture") == 2 and "id=W1" in text.getvalue(),
          text.getvalue()[:400])
    check("each capture's files are named by its sequence, id, repeat and window",
          os.path.exists(os.path.join(out_dir, "audit.2.W1.r2.HEAD.rec.0000.cap"))
          and os.path.exists(os.path.join(out_dir, "audit.1.R1.r1.FULL.rec.json")),
          str(sorted(os.listdir(out_dir))[:8]))
    text = io.StringIO()
    with redirect_stdout(text):
        code = rec.main([path, "--json"])
    try:
        parsed = json.loads(text.getvalue())
        check("--json on a labelled transcript lists every capture with its label",
              code == 0 and [c["label"]["id"] for c in parsed["captures"]] == ["R1", "W1"])
    except ValueError as exc:
        FAILED.append(("--json on a labelled transcript lists every capture with its label",
                       str(exc)))


def main():
    tmp = tempfile.mkdtemp(prefix="recext-")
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
