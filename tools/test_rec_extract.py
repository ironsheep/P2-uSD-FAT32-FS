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
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cap_decode  # noqa: E402
import cap_synth as synth  # noqa: E402
import rec_extract as rec  # noqa: E402

PASSED = []
FAILED = []

LAYOUT = synth.LAYOUT_BASE56


def cs_sck_mask(layout):
    """The sample bits whose changes the recorder counts as bus activity on `layout`: CS's
    and SCK's."""
    return (1 << layout.bits["CS"]) | (1 << layout.bits["SCK"])


CS_SCK = cs_sck_mask(LAYOUT)                    # the mask on the layout small_cfg() uses by default
MODE_BASE56 = 0xE006_0000 | 0x0080_0000 | (7 << 20)
SPS = 2                                         # sysclks per sample


def mode_at(base):
    """The recorder's mode word with the window at pin group `base`: D[22:20] is base / 8."""
    return 0xE006_0000 | 0x0080_0000 | ((base >> 3) << 20)


def lane_word(miso, mosi, cs, sck, width_code=0, tag=0xA5):
    """A lane-map word assembled from its fields, independently of cap_synth: MISO's lane in
    bits 4:0, MOSI's in 9:5, CS's in 14:10, SCK's in 19:15, the width code in 23:20, the tag
    in 31:24."""
    return (tag << 24) | (width_code << 20) | (sck << 15) | (cs << 10) | (mosi << 5) | miso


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

    def __init__(self, ring_blocks=1024, seg_max=16, quiet=2_000, margin=128,
                 layout=LAYOUT, mode=None, lane_word=0, ctl_longs=None):
        self.cs_sck = cs_sck_mask(layout)
        self.mode = mode_at(layout.base) if mode is None else mode
        self.lane_word = lane_word                      # control long 14; 0 as no program wrote it
        self.ctl_longs = rec.CTL_LONGS if ctl_longs is None else ctl_longs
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
        self.write_end = 0                              # the furthest position any segment's streamer wrote up to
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
                 if (samples[i] ^ samples[i - 1]) & self.cs_sck]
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
        self.write_end = max(self.write_end, self.frontier)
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
        notes[rec.NOTE_SEGS] = note_base + 64 + self.ctl_longs * 4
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
        ctl[rec.CTL_MODE] = self.mode
        ctl[rec.CTL_FREEZE] = 1
        ctl[rec.CTL_SEGS] = self.closed
        ctl[rec.CTL_STOPPTR] = self.stop_ptr
        ctl[rec.CTL_STOPCT] = self.stop_ct
        ctl[rec.CTL_LAYOUT] = self.lane_word
        return (struct.pack("<%dI" % rec.NOTE_LONGS, *notes)
                + struct.pack("<%dI" % self.ctl_longs, *ctl[:self.ctl_longs])
                + bytes(self.table))

    def written_prefix(self):
        """Bytes from the ring base to the newest segment's last edge plus the margin, rounded
        up to a 16-byte row: what the audit vehicle dumps when the ring has not wrapped."""
        newest = self.segments[-1]
        return -(-newest["abs_end"] // 16) * 16

    def labelled(self, label, ring_len=None, drop_ring_row=None):
        """One capture as the audit vehicle prints it: the label line, then META and RING
        headings that declare their lengths, and no HUB block."""
        prefix = "[2026-01-01T00:00:00.000] "
        meta = self.meta_bytes(0)[:rec.NOTE_LONGS * 4 + self.ctl_longs * 4 + self.closed * 16]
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

    # --- an older segment's idle tail is the furthest write -------------------
    # The first segment closes on silence, and its streamer runs on through the quiet period:
    # the ring is sized so that this idle tail wraps over the ring's start, where the segment's
    # own first bytes were. The newest segment is frozen 200 samples in, long before it has
    # written as much as that tail, so the streamer's last stop is not the furthest write.
    sizing = RecorderModel()
    sizing.burst(read.samples, gap=5_000)
    model = RecorderModel(ring_blocks=-(-sizing.segments[0]["abs_end"] // 64) + 4)
    model.burst(read.samples, gap=5_000)
    tail_end = model.frontier                           # where the first segment's streamer stopped
    model.burst(write.samples, gap=4_000, freeze_at=200)
    dumps, meta, segs, frontier = run(model)
    lost = tail_end - model.size                        # bytes of the ring's start the tail overwrote
    want = model.segments[0]["expect"]
    got = segs[0].samples
    check("the fixture's older idle tail wraps the ring and outruns the newest segment",
          lost > 0 and model.write_end == tail_end > model.frontier == frontier,
          "%d %d %d" % (lost, model.write_end, model.frontier))
    check("the bytes an older segment's idle tail overwrote are not presented",
          got is not None and segs[0].valid_from >= model.write_end - model.size,
          "valid from %s, the tail reached %d" % (segs[0].valid_from, lost))
    check("what is presented of that segment is its end, exactly as the bus carried it",
          got is not None and len(got) < len(want) and want.endswith(got),
          "%s of %d" % (len(got or b""), len(want)))
    check("the segment says how many of its first bytes were overwritten",
          segs[0].notes == ["first %d bytes overwritten by later segments" % segs[0].valid_from],
          str(segs[0].notes))
    check("the bound withholds at most two margins and a block more than the tail overwrote",
          got is not None and 0 <= segs[0].valid_from - lost <= 2 * model.margin + 64,
          "%s withheld, %d overwritten" % (segs[0].valid_from, lost))
    check("the newest segment, written after that tail, comes back whole",
          segs[1].samples == bytes(write.samples[:200]), segs[1].status)
    check("the .cap header carries the count of overwritten bytes for the decoder",
          got is not None and rec.segment_header(meta, segs[0], LAYOUT)["rec_valid_from_sample"]
          == str(segs[0].valid_from))

    # The same recording when the newest segment has written more than an idle tail: the
    # streamer's last stop is the furthest write again, and the older tail takes nothing.
    model = RecorderModel(ring_blocks=1024)
    model.burst(read.samples, gap=5_000)
    model.burst(write.samples, gap=4_000, freeze_at=6_000)
    dumps, meta, segs, frontier = run(model)
    check("a newest segment longer than the idle tail leaves the last stop as the furthest write",
          rec.furthest_writes(meta, [s for s in segs if s.status == "ok"], frontier)
          == [frontier, frontier] and segs[0].samples == model.segments[0]["expect"],
          str([(s.index, s.status) for s in segs]))

    # --- a ring no longer than the idle tail keeps the newest segment alone ----
    short_burst = synth.synth_read(small_cfg(command=13)).samples[:400]
    model = RecorderModel(ring_blocks=15)               # 960 bytes; the tail is 1_000
    model.burst(short_burst, gap=5_000)
    model.burst(short_burst, gap=5_000)
    model.burst(short_burst, gap=5_000, freeze_at=200)
    dumps, meta, segs, frontier = run(model)
    check("the fixture's ring is no longer than the idle tail",
          meta.ring_bytes <= rec.idle_tail(meta), "%d %d" % (meta.ring_bytes, rec.idle_tail(meta)))
    check("in a ring no longer than the idle tail every older segment is reported overwritten",
          [s.status for s in segs[:2]] == ["overwritten", "overwritten"]
          and segs[0].samples is None and segs[1].samples is None,
          str([(s.index, s.status) for s in segs]))
    check("and the newest segment, frozen while active, is returned whole",
          segs[2].samples == bytes(short_burst[:200]), segs[2].status)
    model = RecorderModel(ring_blocks=15)
    model.burst(short_burst, gap=5_000)
    model.burst(short_burst, gap=5_000)
    dumps, meta, segs, frontier = run(model)
    check("in such a ring a newest segment that closed on silence is overwritten by its own tail",
          all(s.samples is None and s.status == "overwritten" for s in segs),
          str([(s.index, s.status) for s in segs]))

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

    _lane_map_cases(tmp)


def _record(layout, **model_kw):
    """A read and a write rendered on `layout`, recorded, and put through the tool with the
    layout the tool itself chooses. Returns (model, meta, segs, chosen, read, write)."""
    read = synth.synth_read(small_cfg(layout=layout))
    write = synth.synth_write(small_cfg(command=synth.CMD24_WRITE_SINGLE, layout=layout))
    model = RecorderModel(layout=layout, **model_kw)
    model.burst(read.samples, gap=5_000)
    model.burst(write.samples, gap=70_000)
    meta, ring, segs, frontier = rec.build(rec.parse_dumps(model.transcript()))
    chosen = rec.layout_for(meta)
    rec.decode_segments(meta, segs, chosen)
    return model, meta, segs, chosen, read, write


def _wire(segs):
    """Every decoded byte of every transaction of every segment, or why there is none."""
    out = []
    for seg in segs:
        if seg.decoded is None:
            out.append(seg.decode_error or seg.status)
            continue
        out.append([(t.command, [(b.mosi, b.miso) for b in t.bytes])
                    for t in seg.decoded.transactions])
    return out


def _decodes(recorded):
    """Did the recording come back as the read and the write that were put on the bus?"""
    model, meta, segs, chosen, read, write = recorded
    if [commands(s) for s in segs] != [[17, 13], [24, 13]]:
        return False
    if any(s.samples != model.segments[s.index]["expect"] for s in segs):
        return False
    rtxn = segs[0].decoded.read_transactions()[0]
    wtxn = segs[1].decoded.write_transactions()[0]
    return (rtxn.payload == read.reference and wtxn.payload == write.reference
            and wtxn.phase("data-crc").detail["crc_ok"]
            and not rtxn.failures and not wtxn.failures)


def _headers(recorded):
    model, meta, segs, chosen, read, write = recorded
    return [rec.segment_header(meta, s, chosen) for s in segs]


def _lane_map_cases(tmp):
    """The lane map is the word in control long 14 when there is one, and the lookup by
    base when there is none."""
    edge_word = lane_word(miso=1, mosi=0, cs=4, sck=7)
    landed_word = lane_word(miso=2, mosi=3, cs=4, sck=5)
    edge_lanes = {"MOSI": 0, "MISO": 1, "CS": 4, "SCK": 7}
    check("the Edge socket's word is $A503_9001 and the landed pads' is $A502_9062",
          edge_word == 0xA503_9001 and landed_word == 0xA502_9062,
          "%08X %08X" % (edge_word, landed_word))
    check("the fixtures' mode word at base 56 is the one the recorder writes",
          mode_at(56) == MODE_BASE56)

    # --- the Edge socket's word against the lookup by base 56 ---------------------
    by_base = _record(synth.LAYOUT_BASE56)
    by_word = _record(synth.LAYOUT_BASE56, lane_word=edge_word)
    check("a zero word at base 56 takes the lookup: the named base-56 layout itself",
          by_base[3] is synth.LAYOUT_BASE56 and _decodes(by_base))
    check("the Edge socket's word gives base 56 with MOSI 0, MISO 1, CS 4, SCK 7",
          by_word[3] is not synth.LAYOUT_BASE56 and by_word[3].base == 56
          and by_word[3].bits == edge_lanes and by_word[3].mask == 0x93,
          str((by_word[3].base, by_word[3].bits)))
    check("the Edge socket's word decodes to the same bytes as the lookup by base 56",
          _decodes(by_word) and _wire(by_word[2]) == _wire(by_base[2]))
    check("and writes the same .cap header for every segment",
          _headers(by_word) == _headers(by_base))

    # --- the landed pads' word against the lookup by base 48 ----------------------
    by_base = _record(synth.LAYOUT_LANDED_PAD)
    by_word = _record(synth.LAYOUT_LANDED_PAD, lane_word=landed_word)
    check("a zero word at base 48 takes the lookup: the named landed-pad layout itself",
          by_base[3] is synth.LAYOUT_LANDED_PAD and _decodes(by_base))
    check("the landed pads' word decodes to the same bytes as the lookup by base 48",
          by_word[3].base == 48 and by_word[3].bits == synth.CHAN_BITS
          and _decodes(by_word) and _wire(by_word[2]) == _wire(by_base[2])
          and _headers(by_word) == _headers(by_base))

    # --- the external header: bus P18..P21, lanes 0, 1, 4, 7 of the group at P16 ---
    header = synth.Layout("external-header", 16, edge_lanes)
    by_word = _record(header, lane_word=edge_word)
    check("the external header's word at base 16 decodes",
          by_word[3].base == 16 and by_word[3].bits == edge_lanes and _decodes(by_word),
          str(_wire(by_word[2]))[:200])
    check("its .cap header states base 16 and the lanes",
          all(h["chanbase"] == h["base"] == "16"
              and h["chanmap"] == "b0=MOSI,b1=MISO,b4=CS,b7=SCK" for h in _headers(by_word)))
    try:
        _record(header)
        FAILED.append(("without a word, base 16 is REFUSED as before", "accepted"))
    except rec.RecError as exc:
        check("without a word, base 16 is REFUSED as before",
              "no channel map is known" in str(exc) and "P16" in str(exc), str(exc))

    # --- a neighbour group at base 48, which the lookup takes for the landed pads --
    neighbour = synth.Layout("neighbour-48", 48, edge_lanes)
    by_word = _record(neighbour, lane_word=edge_word)
    by_base = _record(neighbour)
    check("a neighbour group at base 48 decodes by its word",
          by_word[3].base == 48 and by_word[3].bits == edge_lanes and _decodes(by_word))
    check("and is mis-read without one, because the lookup knows base 48 as landed pads",
          by_base[3] is synth.LAYOUT_LANDED_PAD and not _decodes(by_base))

    # --- permuted maps: the word decides, not the base and not the mask -----------
    same_mask = synth.Layout("permuted-56", 56, {"SCK": 0, "CS": 1, "MISO": 4, "MOSI": 7})
    word = lane_word(miso=4, mosi=7, cs=1, sck=0)
    by_word = _record(same_mask, lane_word=word)
    by_base = _record(same_mask)
    check("a map on the Edge socket's four lanes in another order decodes by its word",
          by_word[3].mask == synth.LAYOUT_BASE56.mask and by_word[3].bits == same_mask.bits
          and _decodes(by_word), str((by_word[3].bits, _wire(by_word[2])))[:200])
    check("and is mis-read by the base-56 lookup, whose mask is the same",
          by_base[3] is synth.LAYOUT_BASE56 and not _decodes(by_base))
    for name, base, lanes in (
            ("MOSI on bit 5 and SCK on bit 0", 24, {"MISO": 6, "MOSI": 5, "CS": 3, "SCK": 0}),
            ("the signals on bits 7, 0, 3 and 1", 0, {"MISO": 7, "MOSI": 0, "CS": 3, "SCK": 1})):
        word = lane_word(miso=lanes["MISO"], mosi=lanes["MOSI"], cs=lanes["CS"],
                         sck=lanes["SCK"])
        by_word = _record(synth.Layout("permuted", base, lanes), lane_word=word)
        check("a permuted map decodes: %s, at base %d" % (name, base),
              by_word[3].base == base and by_word[3].bits == lanes and _decodes(by_word),
              str((by_word[3].bits, _wire(by_word[2])))[:200])

    # --- a word that is not a whole, valid map is refused -------------------------
    read = synth.synth_read(small_cfg())
    refusals = (
        ("a lane outside 0..7", lane_word(miso=9, mosi=0, cs=4, sck=7),
         "MISO is on lane 9, outside the sample's lanes 0..7"),
        ("SCK on lane 31", lane_word(miso=1, mosi=0, cs=4, sck=31),
         "SCK is on lane 31, outside the sample's lanes 0..7"),
        ("two signals on one lane", lane_word(miso=1, mosi=1, cs=4, sck=7),
         "MISO and MOSI are both on lane 1"),
        ("CS and SCK on one lane", lane_word(miso=1, mosi=0, cs=7, sck=7),
         "CS and SCK are both on lane 7"),
        ("a width code of 1", lane_word(miso=1, mosi=0, cs=4, sck=7, width_code=1),
         "the width code in bits 23:20 is 1"),
        ("another tag", lane_word(miso=1, mosi=0, cs=4, sck=7, tag=0x5A),
         "bits 31:24 are $5A, not the lane-map tag $A5"),
        ("lanes with no tag", 0x0003_9001,
         "bits 31:24 are $00, not the lane-map tag $A5"),
    )
    for name, word, message in refusals:
        model = RecorderModel(lane_word=word)
        model.burst(read.samples, gap=5_000)
        meta = rec.build(rec.parse_dumps(model.transcript()))[0]
        label = "a lane-map word with %s is REFUSED" % name
        try:
            rec.layout_for(meta)
            FAILED.append((label, "accepted"))
        except rec.RecError as exc:
            check(label, message in str(exc) and "$%08X" % word in str(exc), str(exc))
    for base in (20, 64, -8):
        label = "a lane-map word at base %d is REFUSED" % base
        try:
            rec.layout_from_word(edge_word, base)
            FAILED.append((label, "accepted"))
        except rec.RecError as exc:
            check(label, "is not a multiple of 8 in 0..56" in str(exc), str(exc))
    check("every group of 8 from P0 to P56 is a base a word can be read at",
          [rec.layout_from_word(edge_word, b).base for b in range(0, 64, 8)]
          == list(range(0, 64, 8)))

    model = RecorderModel(lane_word=lane_word(miso=1, mosi=1, cs=4, sck=7))
    model.burst(read.samples, gap=5_000)
    path = os.path.join(tmp, "badword.log")
    with open(path, "w") as handle:
        handle.writelines(model.transcript())
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = rec.main([path])
    check("the command line refuses a transcript whose word is invalid, with exit 2",
          code == 2 and "REFUSED" in err.getvalue() and "both on lane 1" in err.getvalue()
          and "CMD17" not in out.getvalue(), "%s %s" % (code, err.getvalue()))

    # --- a control block that ends before long 14 has no word ---------------------
    by_base = _record(synth.LAYOUT_BASE56)
    short = _record(synth.LAYOUT_BASE56, ctl_longs=14)
    check("the short fixture has the table's first long where long 14 would be",
          short[1].ctl_longs == 14 and short[1].ctl[rec.CTL_LAYOUT] == short[0].ring_base
          and by_base[1].ctl_longs == rec.CTL_LONGS)
    check("a control block that ends before long 14 takes the lookup, not the table's bytes",
          short[1].lane_word() == 0 and short[3] is synth.LAYOUT_BASE56 and _decodes(short))
    check("and decodes to the same bytes and .cap headers as a 16-long block with a zero word",
          _wire(short[2]) == _wire(by_base[2]) and _headers(short) == _headers(by_base))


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
