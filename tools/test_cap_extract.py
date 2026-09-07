#!/usr/bin/env python3
"""Tests for cap_extract.py -- and the negative limbs are the point.

A verifier that has only ever been shown valid input has not been tested. Every
way a transcript can be wrong is exercised here, and each must FAIL, naming the
right sequence number where a sequence applies.

THE FIXTURE IS A GENERATOR, NOT A FILE. The synthetic capture is defined by a
known rule, so the test computes both limbs and compares. Nothing needs tracking
in the repo, and this runs forever without depending on any archive.

Run:  python3 tools/test_cap_extract.py
"""

import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cap_extract as cap  # noqa: E402

BYTES_PER_LINE = 96
PASSED = []
FAILED = []


def synthetic_samples(count):
    """The known rule. An LCG rather than a counter: a counter's low byte is
    periodic at 256, which would hide a lost or duplicated line whose length
    happened to be a multiple of the period -- exactly the class of defect this
    fixture exists to catch."""
    out = bytearray()
    state = 0x1234_5678
    for _ in range(count):
        state = (state * 1_103_515_245 + 12_345) & 0xFFFF_FFFF
        out.append((state >> 16) & 0xFF)
    return bytes(out)


def build_transcript(payload, capver=cap.CAP_GRAMMAR_VERSION, prefix="",
                     header_extra=None, capseq=0):
    """Produce exactly what the P2 is specified to emit."""
    import base64

    lines = [prefix + "[[CAP-BEGIN]]"]
    header = {
        "capver": str(capver),
        "capseq": str(capseq),
        "chanmap": "b0=MISO,b1=MOSI,b2=CS,b3=SCK",
        "sysclk": "350000000",
        "base": "48",
        "samples": str(len(payload)),
    }
    if header_extra:
        header.update(header_extra)
    lines.append(
        prefix + "[[CAP-H]] " + " ".join("%s=%s" % kv for kv in sorted(header.items()))
    )

    seq = 0
    for off in range(0, len(payload), BYTES_PER_LINE):
        chunk = payload[off:off + BYTES_PER_LINE]
        b64 = base64.b64encode(chunk).decode("ascii")
        crc = cap.crc16_ccitt_false(seq.to_bytes(4, "big") + chunk)
        lines.append(prefix + "[[CAP-D]] %06X %s %04X" % (seq, b64, crc))
        seq += 1

    lines.append(
        prefix
        + "[[CAP-END]] lines=%d bytes=%d crc32=%08X"
        % (seq, len(payload), cap.crc32_iso_hdlc(payload))
    )
    return lines


def run(name, lines, expect_written, expect_fail_seq="ignore", payload=None):
    """expect_written: how many .cap files must appear.
    expect_fail_seq: None = no failures; an int = a failure naming that
    sequence; 'any' = a failure, sequence unchecked; 'ignore' = do not check."""
    tmp = tempfile.mkdtemp(prefix="capext-")
    try:
        transcript = os.path.join(tmp, "run.log")
        with open(transcript, "w") as handle:
            handle.write("\n".join(lines) + "\n")

        written, failures = cap.extract(transcript, tmp, os.path.dirname(tmp),
                                        verbose=False)

        problems = []
        if len(written) != expect_written:
            problems.append("expected %d .cap, got %d" % (expect_written, len(written)))

        if expect_fail_seq is None:
            if failures:
                problems.append("expected no failure, got: %s" % failures)
        elif expect_fail_seq == "any":
            if not failures:
                problems.append("expected a failure, got none")
        elif isinstance(expect_fail_seq, int):
            if not failures:
                problems.append("expected a failure at seq %06X, got none"
                                % expect_fail_seq)
            elif ("%06X" % expect_fail_seq) not in failures[0]:
                problems.append(
                    "failure did not name seq %06X: %s"
                    % (expect_fail_seq, failures[0])
                )

        if payload is not None and written:
            with open(written[0], "rb") as handle:
                blob = handle.read()
            body = blob.split(b"\n\n", 1)[1]
            if body != payload:
                problems.append("round-trip payload differs from the source rule")
            head = blob.split(b"\n\n", 1)[0].decode("ascii")
            if "verified_crc32=%08X" % cap.crc32_iso_hdlc(payload) not in head:
                problems.append("verified digest not recorded inside the .cap")

        if problems:
            FAILED.append((name, "; ".join(problems)))
        else:
            PASSED.append(name)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    # 480 bytes = exactly 5 lines; 500 exercises a short final line.
    payload = synthetic_samples(500)

    # --- the positive limb -------------------------------------------------
    run("round-trip, byte-identical, digest recorded",
        build_transcript(payload), 1, None, payload)

    run("harness prefix does not defeat the parser",
        build_transcript(payload, prefix="[2026-08-28T14:21:35.084] Cog0    "),
        1, None, payload)

    lines_a = build_transcript(payload, capseq=0)
    lines_b = build_transcript(synthetic_samples(288), capseq=1)
    run("two captures in one transcript both written",
        lines_a + lines_b, 2, None)

    # --- the negative limbs, which are the actual task ---------------------
    lines = build_transcript(payload)
    body = lines[4]                                   # data line seq 000002
    lines[4] = body[:-5] + "%04X" % ((int(body[-4:], 16) ^ 0xFFFF) & 0xFFFF)
    run("corrupted CRC on a line fails, naming that line", lines, 0, 2)

    lines = build_transcript(payload)
    parts = lines[3].split()
    mangled = bytearray(parts[2].encode())
    mangled[0] = ord("A") if mangled[0] != ord("A") else ord("B")
    parts[2] = mangled.decode()
    lines[3] = " ".join(parts)
    run("corrupted payload byte fails, naming that line", lines, 0, 1)

    lines = build_transcript(payload)
    del lines[4]
    run("a DELETED line fails as a sequence break", lines, 0, 3)

    lines = build_transcript(payload)
    lines[3], lines[4] = lines[4], lines[3]
    run("a REORDERED pair fails", lines, 0, 2)

    lines = build_transcript(payload)[:-1]
    run("truncated transcript writes NOTHING", lines, 0, None)

    lines = build_transcript(payload)
    good = lines[-1]
    lines[-1] = good.replace(good[-8:], "%08X" % ((int(good[-8:], 16) ^ 0xFFFF) & 0xFFFFFFFF))
    run("bad CRC-32 with every line valid still fails", lines, 0, "any")

    lines = build_transcript(payload)
    lines[-1] = "[[CAP-END]] lines=%d bytes=%d crc32=%08X" % (
        99, len(payload), cap.crc32_iso_hdlc(payload))
    run("trailer line-count disagreement fails", lines, 0, "any")

    run("unknown capver is REFUSED, not guessed",
        build_transcript(payload, capver=99), 0, "any")

    lines = build_transcript(payload)
    lines = [ln for ln in lines if "[[CAP-H]]" not in ln]
    run("missing header is refused", lines, 0, "any")

    complete = build_transcript(payload, capseq=0)
    partial = build_transcript(synthetic_samples(288), capseq=1)[:-1]
    # --- the producer's runtime alphabet warning -------------------------
    # *** BOTH LIMBS, AND THE CONTROL IS THE ONE THAT MATTERS. *** The warning
    # is injected into a transcript that is otherwise PERFECT: every CRC-16
    # matches, the sequence is unbroken, and the CRC-32 trailer agrees. So the
    # control below proves the extraction genuinely succeeds without the marker,
    # which is what makes the refusal attributable to the marker and nothing
    # else. Without that pairing this would pass just as happily on a checker
    # that refused every transcript it was shown.
    lines = build_transcript(payload)
    run("a clean transcript with no [[CAP-B64BAD]] still extracts (control)",
        lines, 1, None, payload)

    lines = build_transcript(payload)
    lines.insert(4, "[[CAP-B64BAD]] seq=000002 fp=1234ABCD want=DEADBEEF ascii=FAIL")
    run("the producer disowning its alphabet is REFUSED, naming its seq",
        lines, 0, 2)

    # The marker must survive the harness timestamp prefix for the same reason
    # every other line does -- the bench captures through a prefixing terminal,
    # and a warning that only works on unprefixed logs does not work on the runs
    # that actually happen.
    lines = build_transcript(payload, prefix="[2026-09-07T14:21:35.084] Cog0    ")
    lines.insert(4, "[2026-09-07T14:21:35.084] Cog0    "
                    "[[CAP-B64BAD]] seq=000002 fp=1234ABCD want=DEADBEEF ascii=FAIL")
    run("the warning is honoured through a harness prefix too", lines, 0, 2)

    run("a truncated SECOND block does not cost the first",
        complete + partial, 1, None)

    # --- the algorithms are the named standards, not ours ------------------
    if cap.crc32_iso_hdlc(b"123456789") == 0xCBF43926:
        PASSED.append("CRC-32/ISO-HDLC matches the standard check vector")
    else:
        FAILED.append(("CRC-32/ISO-HDLC check vector",
                       "got %08X, want CBF43926" % cap.crc32_iso_hdlc(b"123456789")))
    if cap.crc16_ccitt_false(b"123456789") == 0x29B1:
        PASSED.append("CRC-16/CCITT-FALSE matches the standard check vector")
    else:
        FAILED.append(("CRC-16/CCITT-FALSE check vector",
                       "got %04X, want 29B1" % cap.crc16_ccitt_false(b"123456789")))

    for name in PASSED:
        print("  PASS  %s" % name)
    for name, why in FAILED:
        print("  FAIL  %s -- %s" % (name, why))
    print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
