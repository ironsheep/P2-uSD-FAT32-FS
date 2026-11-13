#!/usr/bin/env python3
"""Measure the bit rate MISO carries against SCK, from the raw windows a wire-view probe prints.

WHAT THIS READS
---------------
The write-after-resend probe prints raw recorder windows under a heading that starts with
`** ` and holds `sample 0 = CS fall` (for example `** cap F newest, sample 0 = CS fall -4:`),
followed by
dbgMemDump rows `$xxxx_xxxx: $hh $hh ...`, 16 samples a row. Each sample is one recorder
byte masked to $93: bit 0 MOSI, bit 1 MISO, bit 4 CS, bit 7 SCK. One sample is two sysclks.
A window ends at the first line that is not a row. A row whose offset does not follow the
previous one is a HOLE: the window is reported cut there, and only the samples before the
hole are measured. Other `** ` headings are skipped: the erase probe's `wire raw MISO` rows
pack one MISO bit per sample and are not in this layout.

A raw window is cut at the probe's RAW_WIN_SAMPLES (4096). The driver idles for hundreds of
samples between bytes it clocks one at a time, so a window may end a few bytes in; the
probe's own byte lines (MISO at S1-1, S1, S1+1, from the whole ring) reach further.

WHAT IT MEASURES, PER WINDOW AND PER CS-LOW SPAN
-----------------------------------------------
- SCK: the rising edges, the period between them, the high and low widths, and every pulse
  one sample wide or less (a pulse the recorder sees at its resolution limit). The recorder
  cannot see a pulse narrower than one sample (two sysclks); a clean reading here does not
  rule one out.
- MISO, at S1 (the first sample with SCK high, the sample point the probe's own decode
  uses): the bit stream, one bit per rising edge, and the runs in it. A card that shifts
  one bit per SCK period puts its transitions at any edge. A card that shifts one bit per
  TWO periods puts every transition at the same parity of edge index and makes every run
  even: that is the PAIRED reading.
- MISO transitions in time: for each, the samples since the last SCK fall. A card in SPI
  mode 0 drives its next bit after a falling edge, so this delay should cluster; a
  transition at another phase is listed.
- Bytes: the span's bits framed in eights from its first rising edge, as the probe frames
  them, and the same bits read every other edge (both phases), so a paired stream shows
  what it would read at half the rate.

THE READING (pre-registered for S46, before the crossing-119 logs exist)
------------------------------------------------------------------------
The question is whether the card sends at half rate, or whether something adds clock edges.
- SCK regular (no pulse one sample wide, one period value within one sample), and MISO
  PAIRED over the response: the card changed its output once per two SCK periods the
  recorder saw. The recorder sees no added edges at its pin, so the doubling is in what
  the card did with the clock it got.
- SCK regular, and MISO NOT paired where the driver read a paired byte: the card sent at
  the full rate and our receiver doubled it. The cause is on our side of the pin.
- SCK irregular (more rising edges than the frame's bytes need, or narrow pulses): edges
  were added on the line. The pulse positions are listed.
The tool prints the measurements and a classification per span. The classification is a
reading of this window only, and the decision is made against the probe's own lines.

Run:  python3 tools/wire_rate.py transcript.log
      python3 tools/wire_rate.py transcript.log --json
      python3 tools/wire_rate.py --self-test
"""

import argparse
import json
import re
import sys
from collections import Counter

BIT_MOSI, BIT_MISO, BIT_CS, BIT_SCK = 0, 1, 4, 7
ROW_SAMPLES = 16

HEAD_RE = re.compile(r"Cog\d+\s+\*\* (.+?):?\s*$")
ROW_RE = re.compile(r"Cog\d+\s+\$([0-9A-Fa-f]{4})_([0-9A-Fa-f]{4}):((?:\s+\$[0-9A-Fa-f]{2})+)\s*$")


def bit(sample, index):
    """Return one lane of a sample as 0 or 1."""
    return (sample >> index) & 1


def parse_windows(lines):
    """Return the windows in a transcript, each {title, samples, hole_at, first_line}."""
    windows = []
    current = None
    expect = 0
    for lineNo, line in enumerate(lines, 1):
        head = HEAD_RE.search(line)
        if head and "sample 0 = CS fall" not in head.group(1):
            current = None
            continue
        if head:
            current = {"title": head.group(1), "samples": [], "hole_at": None, "first_line": lineNo}
            windows.append(current)
            expect = 0
            continue
        row = ROW_RE.search(line)
        if row and current is not None:
            if current["hole_at"] is not None:
                continue
            offset = int(row.group(1) + row.group(2), 16)
            if offset != expect:
                current["hole_at"] = expect
                continue
            values = [int(tok[1:], 16) for tok in row.group(3).split()]
            current["samples"].extend(values)
            expect = offset + len(values)
            continue
        current = None
    return windows


def cs_spans(samples):
    """Return [first, last] sample index pairs of each run with CS low."""
    spans = []
    start = None
    for idx, sample in enumerate(samples):
        low = bit(sample, BIT_CS) == 0
        if low and start is None:
            start = idx
        elif not low and start is not None:
            spans.append((start, idx - 1))
            start = None
    if start is not None:
        spans.append((start, len(samples) - 1))
    return spans


def widths(samples, first, last):
    """Return the SCK pulse list [(level, start, width)] in a span, edges at both ends cut."""
    pulses = []
    level = bit(samples[first], BIT_SCK)
    start = first
    for idx in range(first + 1, last + 1):
        now = bit(samples[idx], BIT_SCK)
        if now != level:
            pulses.append((level, start, idx - start))
            level, start = now, idx
    pulses.append((level, start, last + 1 - start))
    return pulses[1:-1] if len(pulses) > 2 else []


def to_bytes(bits):
    """Frame a bit list MSB first in eights; a short tail is dropped."""
    out = []
    for base in range(0, len(bits) - 7, 8):
        value = 0
        for b in bits[base:base + 8]:
            value = (value << 1) | b
        out.append(value)
    return out


def measure_span(samples, first, last):
    """Measure one CS-low span; return a dict of the readings."""
    rises = [idx for idx in range(first + 1, last + 1)
             if bit(samples[idx], BIT_SCK) == 1 and bit(samples[idx - 1], BIT_SCK) == 0]
    # A `tok` window starts at a byte's edge sample S1, so its sample 0 is a rising edge with
    # no sample before it in the window.
    if first == 0 and bit(samples[0], BIT_SCK) == 1:
        rises.insert(0, 0)
    falls = [idx for idx in range(first + 1, last + 1)
             if bit(samples[idx], BIT_SCK) == 0 and bit(samples[idx - 1], BIT_SCK) == 1]
    periods = Counter(b - a for a, b in zip(rises, rises[1:]))
    pulses = widths(samples, first, last)
    highs = Counter(w for lvl, _, w in pulses if lvl == 1)
    lows = Counter(w for lvl, _, w in pulses if lvl == 0)
    narrow = [(("high" if lvl else "low"), start, w) for lvl, start, w in pulses if w <= 1]
    miso = [bit(samples[r], BIT_MISO) for r in rises]
    mosi = [bit(samples[r - 1], BIT_MOSI) for r in rises]

    trans_edges = [i for i in range(1, len(miso)) if miso[i] != miso[i - 1]]
    parity = Counter(i % 2 for i in trans_edges)
    runs = []
    if miso:
        count = 1
        for i in range(1, len(miso)):
            if miso[i] == miso[i - 1]:
                count += 1
            else:
                runs.append(count)
                count = 1
        runs.append(count)
    inner_runs = runs[1:-1]
    paired = (len(trans_edges) >= 4 and len(parity) == 1
              and all(r % 2 == 0 for r in inner_runs))

    phase = Counter()
    for idx in range(first + 1, last + 1):
        if bit(samples[idx], BIT_MISO) != bit(samples[idx - 1], BIT_MISO):
            prior = [f for f in falls if f <= idx]
            phase[(idx - prior[-1]) if prior else None] += 1

    # The driver clocks a byte (or a streamer burst) and may then idle, so a period far longer
    # than the bit period is a gap between bursts, not a stretched edge. The bit period is the
    # commonest period; a period within one sample of it is a bit; one of more than twice it is
    # a gap; anything else is irregular. Each burst's rising edges should come in eights.
    bit_period = periods.most_common(1)[0][0] if periods else 0
    odd_periods = {p: c for p, c in periods.items()
                   if abs(p - bit_period) > 1 and p <= 2 * bit_period}
    bursts = []
    count = 1 if rises else 0
    for a, b in zip(rises, rises[1:]):
        if b - a > 2 * bit_period:
            bursts.append(count)
            count = 1
        else:
            count += 1
    if count:
        bursts.append(count)
    ragged = [n for n in bursts if n % 8 != 0]
    regular = not narrow and not odd_periods and not ragged
    if not rises:
        verdict = "no SCK edges"
    elif not regular:
        verdict = "SCK IRREGULAR: edges added or stretched on the line (see narrow pulses / periods)"
    elif len(trans_edges) < 4:
        verdict = "SCK regular; MISO too quiet to judge its rate"
    elif paired:
        verdict = "SCK regular; MISO PAIRED: the card changed its output once per two periods"
    else:
        verdict = "SCK regular; MISO at the full rate"

    return {
        "first": first, "last": last, "rises": len(rises),
        "periods": dict(sorted(periods.items())), "bit_period": bit_period,
        "odd_periods": odd_periods, "burst_rises": dict(sorted(Counter(bursts).items())),
        "ragged_bursts": ragged, "high_widths": dict(sorted(highs.items())),
        "low_widths": dict(sorted(lows.items())), "narrow_pulses": narrow,
        "miso_transitions": len(trans_edges),
        "transition_parity": {"even": parity.get(0, 0), "odd": parity.get(1, 0)},
        "inner_runs": dict(sorted(Counter(inner_runs).items())),
        "miso_phase_after_fall": {str(k): v for k, v in sorted(phase.items(), key=lambda kv: (kv[0] is None, kv[0]))},
        "miso_bytes": to_bytes(miso), "mosi_bytes": to_bytes(mosi),
        "miso_half_even": to_bytes(miso[0::2]), "miso_half_odd": to_bytes(miso[1::2]),
        "paired": paired, "sck_regular": regular, "verdict": verdict,
    }


def hexes(values, limit=24):
    """Format a byte list as `$hh` tokens, cut at limit."""
    text = " ".join("$%02X" % v for v in values[:limit])
    return text + (" ..." if len(values) > limit else "")


def report(windows, out):
    """Print each window's spans and readings."""
    for win in windows:
        n = len(win["samples"])
        hole = "" if win["hole_at"] is None else ", HOLE at offset $%X (measured up to it)" % win["hole_at"]
        print("== %s  (line %d, %d samples%s)" % (win["title"], win["first_line"], n, hole), file=out)
        spans = cs_spans(win["samples"])
        if not spans:
            print("   no CS-low span", file=out)
        for first, last in spans:
            m = measure_span(win["samples"], first, last)
            win.setdefault("spans", []).append(m)
            print("   span %d..%d: rises=%d bit period=%d samples, rises per burst=%s high=%s low<=2T=%s" % (
                first, last, m["rises"], m["bit_period"], m["burst_rises"], m["high_widths"],
                {w: c for w, c in m["low_widths"].items() if w <= 2 * m["bit_period"]}), file=out)
            if m["odd_periods"] or m["ragged_bursts"]:
                print("   IRREGULAR: periods off the bit period %s, bursts not in eights %s" % (
                    m["odd_periods"], m["ragged_bursts"]), file=out)
            if m["narrow_pulses"]:
                print("   narrow SCK pulses (<= 1 sample): %s" % m["narrow_pulses"][:12], file=out)
            print("   MISO transitions=%d parity=%s inner runs=%s phase-after-fall=%s" % (
                m["miso_transitions"], m["transition_parity"], m["inner_runs"],
                m["miso_phase_after_fall"]), file=out)
            print("   MOSI@S1-1 %s" % hexes(m["mosi_bytes"]), file=out)
            print("   MISO@S1   %s" % hexes(m["miso_bytes"]), file=out)
            print("   MISO half-rate, even edges %s" % hexes(m["miso_half_even"]), file=out)
            print("   MISO half-rate, odd edges  %s" % hexes(m["miso_half_odd"]), file=out)
            print("   -> %s" % m["verdict"], file=out)


def synth_window(miso_bits, period=7, high=3, repeat=1, glitch_at=None, pre_samples=4):
    """Build samples for one CS-low frame: SCK of the given period, MISO changing after falls.

    Each MISO bit is held for `repeat` periods (2 = the paired stream). A glitch inserts a
    one-sample SCK high pulse in the low phase of that period index.
    """
    samples = [0x13] * pre_samples
    stream = [b for b in miso_bits for _ in range(repeat)]
    level = stream[0]
    for k, value in enumerate(stream):
        low = period - high
        for s in range(low):
            if s == 1:
                level = value
            sck = 1 if (glitch_at == k and s == low // 2) else 0
            samples.append((sck << BIT_SCK) | (level << BIT_MISO) | 1)
        for s in range(high):
            samples.append((1 << BIT_SCK) | (level << BIT_MISO) | 1)
    samples += [0x13] * 4
    return samples


def self_test():
    """Check the classifier on full-rate, paired and glitched synthetic frames."""
    pattern = [1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0, 1, 1, 1]
    cases = [
        ("full rate", synth_window(pattern), "full rate", False),
        ("paired", synth_window(pattern, repeat=2), "PAIRED", True),
        ("glitched", synth_window(pattern, glitch_at=10), "IRREGULAR", False),
    ]
    failed = 0
    for name, samples, want, want_paired in cases:
        spans = cs_spans(samples)
        m = measure_span(samples, spans[0][0], spans[0][1])
        ok = want in m["verdict"] and m["paired"] == want_paired
        if name == "full rate":
            ok = ok and m["miso_bytes"] == to_bytes(pattern)
        if name == "paired":
            ok = ok and (m["miso_half_even"] == to_bytes(pattern) or m["miso_half_odd"] == to_bytes(pattern))
        print("%s %s: %s" % ("PASS" if ok else "FAIL", name, m["verdict"]))
        failed += 0 if ok else 1
    rows = []
    samples = synth_window(pattern)
    for base in range(0, len(samples), ROW_SAMPLES):
        chunk = samples[base:base + ROW_SAMPLES]
        rows.append("[t] Cog1   $%04X_%04X: %s" % (base >> 16, base & 0xFFFF,
                                                   " ".join("$%02X" % v for v in chunk)))
    lines = ["[t] Cog1  ** cap T newest, sample 0 = CS fall -4:"] + rows + ["[t] Cog1    [cap T] end"]
    wins = parse_windows(lines)
    ok = len(wins) == 1 and wins[0]["samples"] == samples and wins[0]["hole_at"] is None
    holed = parse_windows(lines[:3] + lines[4:])
    ok = ok and holed[0]["hole_at"] == 2 * ROW_SAMPLES
    print("%s transcript parse and hole detection" % ("PASS" if ok else "FAIL"))
    failed += 0 if ok else 1
    print("self-test: %s" % ("all passed" if failed == 0 else "%d FAILED" % failed))
    return 0 if failed == 0 else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("log", nargs="?")
    parser.add_argument("--json", action="store_true", help="print the readings as JSON")
    parser.add_argument("--self-test", action="store_true", help="run the built-in checks")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.log:
        parser.error("a transcript is required")
    with open(args.log, encoding="utf-8", errors="replace") as fh:
        windows = parse_windows(fh.read().splitlines())
    if not windows:
        print("no raw windows (`** ` headings followed by rows) in %s" % args.log)
        return 1
    if args.json:
        for win in windows:
            win["spans"] = [measure_span(win["samples"], a, b) for a, b in cs_spans(win["samples"])]
            del win["samples"]
        json.dump(windows, sys.stdout, indent=1)
        print()
        return 0
    report(windows, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
