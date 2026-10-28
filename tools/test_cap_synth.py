#!/usr/bin/env python3
"""Tests for cap_synth.py -- the fixture generator every other test depends on.

If this module is wrong, every downstream test passes for the wrong reason, so
these tests do not check that a capture "looks plausible". They check that the
generator put each edge at the index it claims, that the deliberate faults it
offers actually change the wire, and that its checksums are the named standards
rather than something of ours that happens to be self-consistent.

THE FIXTURE IS A GENERATOR, NOT A FILE -- and this is the generator, so the
comparisons here are against arithmetic done independently in the test.

Run:  python3 tools/test_cap_synth.py
"""

import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cap_extract  # noqa: E402
import cap_synth as synth  # noqa: E402

PASSED = []
FAILED = []


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
    else:
        FAILED.append((name, detail))


def edges(samples, bit):
    out = []
    prev = (samples[0] >> bit) & 1
    for i in range(1, len(samples)):
        cur = (samples[i] >> bit) & 1
        if cur != prev:
            out.append((i, cur))
            prev = cur
    return out


def main():
    # --- the two checksums are the named standards -------------------------
    check("CRC-16/CCITT init 0 matches its published check value",
          synth.crc16_ccitt_zero(b"123456789") == 0x31C3,
          "got %04X, want 31C3" % synth.crc16_ccitt_zero(b"123456789"))

    # Five of these six are the driver's own stored constants and the sixth is
    # published in every SD reference. None of them originates here, which is
    # the point: a CRC that only agrees with itself proves nothing.
    vectors = [(bytes([0x40, 0, 0, 0, 0]), 0x95, "CMD0"),
               (bytes([0x48, 0, 0, 0x01, 0xAA]), 0x87, "CMD8"),
               (bytes([0x49, 0, 0, 0, 0]), 0xAF, "CMD9"),
               (bytes([0x4A, 0, 0, 0, 0]), 0x1B, "CMD10"),
               (bytes([0x4C, 0, 0, 0, 0]), 0x61, "CMD12"),
               (bytes([0x77, 0, 0, 0, 0]), 0x65, "CMD55")]
    for frame, want, label in vectors:
        got = (synth.crc7_command(frame) << 1) | 1
        check("CRC-7 reproduces the %s frame byte" % label, got == want,
              "got %02X, want %02X" % (got, want))

    # --- the channel map, and the bit origin that has cost time before ------
    cap = synth.synth_read()
    stray = 0
    for byte in cap.samples:
        stray |= byte & ~synth.CH_MASK & 0xFF
    check("undriven channels are never set", stray == 0,
          "saw bits %02X outside the mask" % stray)
    check("the bit origin is the capture base, not the lowest pad",
          (synth.CH_MISO, synth.CH_MOSI, synth.CH_CS, synth.CH_SCK) == (2, 3, 4, 5),
          "map is %s" % ((synth.CH_MISO, synth.CH_MOSI, synth.CH_CS, synth.CH_SCK),))
    check("the header states the map rather than implying it",
          cap.header["chanmap"] == "b2=MISO,b3=MOSI,b4=CS,b5=SCK",
          cap.header["chanmap"])
    check("the header's base and chanbase agree on a healthy capture",
          cap.header["base"] == cap.header["chanbase"])

    # --- every scheduled edge is rendered where it was scheduled ------------
    for kind, capture in (("read", cap),
                          ("write", synth.synth_write(
                              synth.Config(command=synth.CMD24_WRITE_SINGLE)))):
        rendered = [i for i, level in edges(capture.samples, synth.CH_SCK) if level]
        check("%s: rendered SCK rises match the ledger exactly" % kind,
              rendered == capture.ledger["sck_rises"],
              "rendered %d, ledger %d" % (len(rendered),
                                          len(capture.ledger["sck_rises"])))
        cs = edges(capture.samples, synth.CH_CS)
        falls = [i for i, level in cs if not level]
        rises = [i for i, level in cs if level]
        check("%s: CS falls and rises land on the ledger" % kind,
              falls[0] == capture.ledger["cs_fall"]
              and capture.ledger["cs_rise"] in rises,
              "falls %s rises %s ledger %s/%s"
              % (falls[:2], rises[:2], capture.ledger["cs_fall"],
                 capture.ledger["cs_rise"]))
        burst = [p for p in capture.ledger["phases"] if p["name"] == "burst"][0]
        check("%s: the burst is 4096 clocks on a uniform grid" % kind,
              len(burst["rises"]) == 4096
              and set(burst["rises"][i] - burst["rises"][i - 1]
                      for i in range(1, 4096)) == {2 * synth.Config().hp})

    # --- the knobs actually move the wire ----------------------------------
    base = synth.synth_read(synth.Config(launch=3))
    moved = synth.synth_read(synth.Config(launch=5, burst_launch=5))
    check("changing the card launch moves the ledger's expectation by that much",
          moved.expect["R10"] - base.expect["R10"] == 2,
          "%s vs %s" % (base.expect["R10"], moved.expect["R10"]))
    faster = synth.synth_read(synth.Config(hp=4))
    check("changing the half period changes the clock grid",
          faster.ledger["sck_rises"][1] - faster.ledger["sck_rises"][0] == 8,
          "grid step %d" % (faster.ledger["sck_rises"][1]
                            - faster.ledger["sck_rises"][0]))
    wider = synth.synth_read(synth.Config(byte_gap=3000))
    check("changing the inter-byte gap changes the expectation",
          wider.expect["R4"] == 3000, str(wider.expect["R4"]))

    # --- the deliberate faults, which are what the negative limbs need ------
    slipped = synth.synth_read(synth.Config(slip_bits=1))
    check("a one-bit slip changes the wire", slipped.samples != cap.samples)
    check("a one-bit slip leaves the reference untouched",
          slipped.reference == cap.reference)
    late = synth.synth_write(synth.Config(command=synth.CMD24_WRITE_SINGLE,
                                          first_bit_late=3))
    check("a late first bit is recorded in the expectation as a negative margin",
          late.expect["W5"] == -3, str(late.expect["W5"]))
    stub = synth.synth_write(synth.Config(command=synth.CMD24_WRITE_SINGLE,
                                          omit_trailing_clocks=True))
    check("the missing-trailing-clocks fixture expects zero clocks after the token",
          stub.expect["W12_clocks_after_response"] == 0)

    # --- the rotation the slip fixture rests on ----------------------------
    stamp = synth.position_stamped_sector()
    check("the position stamp is 512 bytes", len(stamp) == 512)
    identical = [n for n in range(1, 33)
                 if synth.rotate_bits(stamp, n) == stamp]
    check("the position stamp differs from every small rotation of itself",
          not identical, "identical at rotations %s" % identical)
    check("rotating by the full block length is the identity",
          synth.rotate_bits(stamp, 512 * 8) == stamp)
    check("rotation is reversible",
          synth.rotate_bits(synth.rotate_bits(stamp, 5), 512 * 8 - 5) == stamp)
    alternating = bytes([0xAA] * 512)
    check("an alternating pattern IS its own two-bit rotation, which is why "
          "the fixture does not use one",
          synth.rotate_bits(alternating, 2) == alternating)

    # --- the whole host path, end to end, with no bench --------------------
    tmp = tempfile.mkdtemp(prefix="capsynth-")
    try:
        transcript = os.path.join(tmp, "run.log")
        with open(transcript, "w") as handle:
            handle.write("\n".join(synth.build_transcript(
                cap, prefix="[2026-08-28T14:21:35.084] Cog0    ")) + "\n")
        written, failures = cap_extract.extract(transcript, tmp, tmp, verbose=False)
        check("the synthesized transcript survives the real extractor",
              len(written) == 1 and not failures,
              "wrote %d, failures %s" % (len(written), failures))
        if written:
            with open(written[0], "rb") as handle:
                body = handle.read().split(b"\n\n", 1)[1]
            check("the extracted payload is byte-identical to the samples",
                  body == cap.samples,
                  "%d bytes out, %d in" % (len(body), len(cap.samples)))

        path = os.path.join(tmp, "direct.cap")
        synth.write_cap(path, cap)
        with open(path, "rb") as handle:
            head, body = handle.read().split(b"\n\n", 1)
        check("write_cap records the verified digest inside the file",
              ("verified_crc32=%08X" % cap_extract.crc32_iso_hdlc(cap.samples))
              in head.decode("ascii"))
        check("write_cap writes the samples unaltered", body == cap.samples)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # --- the base-56 layout, beside the landed-pad one ----------------------
    lay = synth.LAYOUT_BASE56
    check("the default layout is still landed-pad at base 48",
          synth.Config().layout is synth.LAYOUT_LANDED_PAD
          and synth.LAYOUT_LANDED_PAD.base == 48)
    for kind, capture in (("read", synth.synth_read(synth.Config(layout=lay))),
                          ("write", synth.synth_write(synth.Config(
                              command=synth.CMD24_WRITE_SINGLE, layout=lay)))):
        check("base-56 %s: the header states chanmap and base 56" % kind,
              capture.header["chanmap"] == "b0=MOSI,b1=MISO,b4=CS,b7=SCK"
              and capture.header["base"] == capture.header["chanbase"] == "56",
              capture.header["chanmap"])
        stray = 0
        for byte in capture.samples:
            stray |= byte & ~lay.mask & 0xFF
        check("base-56 %s: lanes 2, 3, 5 and 6 are never set" % kind, stray == 0,
              "saw %02X" % stray)
        rendered = [i for i, level in edges(capture.samples, 7) if level]
        check("base-56 %s: SCK rises render on b7 at the ledger's indices" % kind,
              rendered == capture.ledger["sck_rises"])
        falls = [i for i, level in edges(capture.samples, 4) if not level]
        check("base-56 %s: CS falls on b4 at the ledger's index" % kind,
              falls[0] == capture.ledger["cs_fall"])
    r48 = synth.synth_read()
    r56 = synth.synth_read(synth.Config(layout=lay))
    permuted = bytes(
        sum(((b >> synth.LAYOUT_LANDED_PAD.bits[s]) & 1) << lay.bits[s] for s in lay.bits)
        for b in r48.samples)
    check("the two layouts carry the identical waveform, lane for lane",
          permuted == r56.samples and r48.ledger["sck_rises"] == r56.ledger["sck_rises"])

    # --- a knob that cannot be honoured must raise, never silently shift ----
    try:
        synth.Config(no_such_knob=1)
        check("an unknown knob is refused", False, "Config accepted it")
    except TypeError:
        check("an unknown knob is refused", True)

    for name in PASSED:
        print("  PASS  %s" % name)
    for name, why in FAILED:
        print("  FAIL  %s -- %s" % (name, why))
    print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
