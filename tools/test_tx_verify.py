#!/usr/bin/env python3
"""Certify tools/tx_verify.py against synthetic transcripts -- every limb, both directions.

    python3 tools/test_tx_verify.py

*** A CLASSIFIER SHOWN ONLY HEALTHY INPUT HAS NOT BEEN TESTED, AND A CLASSIFIER SHOWN ONLY
BROKEN INPUT IS WORSE -- it can pass every negative limb by condemning everything. So the
FIRST test here is the control: a perfect transcript must verify clean. Every negative limb
below is built by mutating that same transcript in exactly one way, so whatever it reports
is attributable to that mutation and to nothing else.

The limbs are the symptom classes actually observed in tools/logs/, not invented ones:
truncation (9 runs), a duplicated record with its successor missing (1 run, in a transcript
that otherwise COMPLETED and whose every checksum passed), and a single alphabet entry
destroyed (1 run). If this tool cannot see those three, it cannot testify about the soak.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tx_verify as tv                                  # noqa: E402

PASSED, FAILED = [], []


def check(name, ok, detail=""):
    (PASSED if ok else FAILED).append(name)
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("   -- " + detail) if detail and not ok else ""))


def b64(data):
    import base64
    return base64.b64encode(data).decode("ascii")


def record(seq, payload=None, crc=None, b64_text=None, hex_text=None):
    payload = tv.expected_payload(seq) if payload is None else payload
    crc = tv.crc16_ccitt_false(tv.bound(seq, payload)) if crc is None else crc
    return "[[TX-D]] %06X %s %s %04X" % (
        seq,
        b64(payload) if b64_text is None else b64_text,
        payload.hex().upper() if hex_text is None else hex_text,
        crc)


def transcript(n=40, prefix="", trailer=True):
    out = [prefix + "[[TX-BEGIN]] transport soak", prefix + "[[TX-H]] records=%d" % n]
    out += [prefix + record(s) for s in range(n)]
    if trailer:
        out.append(prefix + "[[TX-END]] records=%d ms=12 arm=plain" % n)
    return out


def run(name, lines, expect_rc, expect_class=None):
    tmp = tempfile.mkdtemp(prefix="txv-")
    path = os.path.join(tmp, "run.log")
    with open(path, "w") as handle:
        handle.write("\n".join(lines) + "\n")
    import io as _io
    import contextlib
    buf = _io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tv.verify(path)
    text = buf.getvalue()
    ok = (rc == expect_rc)
    if ok and expect_class:
        ok = expect_class in text
    check(name, ok, "rc=%d, wanted %d, class %r %s" % (
        rc, expect_rc, expect_class, "present" if expect_class and expect_class in text else "ABSENT"))


def source_parity():
    """The payload rule now lives in TWO implementations. Prove they agree, from source.

    *** THIS IS THE FAILURE cert_cap_export.py ALREADY EXISTS TO PREVENT: *** a model that
    retypes the producer's constants instead of parsing them diverges the first time one
    side is edited, and then certifies a program that is no longer the one running. So the
    constants are READ OUT of the .spin2 and the rule is checked against the exact
    expression the emitter uses.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    spin = os.path.join(os.path.dirname(here), "diagnostic-tests", "SD_transport_soak.spin2")
    with open(spin, "r", errors="replace") as handle:
        text = handle.read()

    import re as _re
    m = _re.search(r"^\s*TX_PAYLOAD_BYTES\s*=\s*(\d+)", text, _re.M)
    check("TX_PAYLOAD_BYTES parsed from source matches this tool",
          m is not None and int(m.group(1)) == tv.PAYLOAD_BYTES,
          "source says %s, tool says %d" % (m.group(1) if m else "?", tv.PAYLOAD_BYTES))

    # The emitter's rule, verbatim: txPayload[idx] := (seqNo + idx) & $FF
    check("the payload rule in source is the rule this tool recomputes",
          _re.search(r"txPayload\[idx\]\s*:=\s*\(seqNo \+ idx\)\s*&\s*\$FF", text) is not None,
          "the emitter's payload expression changed; tx_verify.expected_payload must follow")

    m = _re.search(r"^\s*CRC16_VECTOR\s*=\s*\$([0-9A-Fa-f_]+)", text, _re.M)
    want = int(m.group(1).replace("_", ""), 16) if m else None
    check("CRC-16 check vector agrees with this tool's implementation",
          want is not None and tv.crc16_ccitt_false(b"123456789") == want,
          "source says %s, tool computes %04X" % (m.group(1) if m else "?",
                                                  tv.crc16_ccitt_false(b"123456789")))


def real_bench_log():
    """The regression limb, and it is the reason this section exists.

    *** ON 2026-09-07 THIS TOOL REPORTED A CLEAN PASS ON A RUN THAT PROVED BOTH ITS LIMBS. ***
    Crossing 32 run 1: the P2 emitted all 2_390 records, hex correct on every one, base64
    wrong on exactly 542 and every one of those bearing the substitution, first damage at
    seq 1_000 = TX_NEG_AT exactly. tx_verify reported neither base64-corrupt nor hex-corrupt,
    and the bench stopped the crossing on that.

    Two defects did it. The record pattern demanded a base64 field made only of base64
    characters, so a DAMAGED record matched nothing, was never counted, and its sequence was
    reported MISSING -- base64-corrupt unreachable by construction, missing-seq manufactured.
    And the trailer pattern demanded three fields, so a trailer cut mid-string made a complete
    run read as TRUNCATED.

    Synthetic fixtures did not catch either, because I built them with the same assumptions I
    built the parser with. The real transcript is kept and checked here so that cannot recur:
    it is the only input in this suite whose expectations came from OUTSIDE my own head --
    the bench measured them independently, byte by byte, and disagreed with me.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    log = os.path.join(os.path.dirname(here), "diagnostic-tests", "fixtures",
                       "crossing32-run1-TX_NEG_ALPHA.log")
    if not os.path.exists(log):
        check("the crossing-32 run-1 fixture is present", False, "missing: %s" % log)
        return

    import io as _io
    import contextlib
    buf = _io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tv.verify(log)
    out = buf.getvalue()

    # *** THE CHECKS READ THE FINDINGS BLOCK, NOT THE WHOLE OUTPUT. *** A plain substring test
    # over everything printed also matches the explanatory footer, which names every class this
    # tool can report -- so "duplicate-seq is absent" failed against prose that merely explains
    # what duplicate-seq would mean. A detector must not be steerable by the text it inspects,
    # and that rule applies to a test reading its own subject's output.
    block = out.split("FINDINGS, by class:", 1)[1] if "FINDINGS, by class:" in out else ""
    block = block.split("Read the CLASS", 1)[0]

    check("the real bench log is a FINDING, not a pass", rc == 1)
    check("base64-corrupt is REPORTED (it was unreachable by construction)",
          "base64-corrupt" in block)
    check("base64-corrupt count is 542, as the bench measured independently",
          "base64-corrupt" in block and "542" in block)
    check("hex-corrupt stays SILENT -- the asymmetry IS the discriminator",
          "hex-corrupt" not in block)
    check("no phantom missing-seq is manufactured", "missing-seq" not in block)
    check("no phantom duplicate-seq", "duplicate-seq" not in block)
    check("all 2_390 records are counted", "records seen: 2390" in out)
    check("a cut trailer reads as trailer-incomplete, NOT truncated",
          "trailer-incomplete" in block and "\n    truncated" not in block)


def main():
    print("Transport-soak verifier certification\n")
    source_parity()
    print()
    real_bench_log()
    print()

    # --- the control, and it comes first -------------------------------------
    run("a perfect transcript VERIFIES CLEAN (control)", transcript(), 0)
    run("harness timestamp prefix does not defeat the parser",
        transcript(prefix="[2026-09-07T14:21:35.084] Cog0    "), 0)

    # --- the three observed symptom classes ----------------------------------
    lines = transcript(trailer=False)
    run("truncation (no [[TX-END]]) is a FINDING", lines, 1, "truncated")

    lines = transcript()
    lines.insert(12, lines[12])                       # emit seq 10 twice
    run("a duplicated record is caught", lines, 1, "duplicate-seq")

    lines = [l for l in transcript() if " 00000A " not in l]
    run("a dropped record is caught", lines, 1, "missing-seq")

    # A STALE record: seq field says 20, content is seq 19's payload. Every checksum
    # over the CONTENT would agree; only the seq-derived rule sees it.
    lines = transcript()
    stale = tv.expected_payload(19)
    lines[2 + 20] = record(20, payload=stale,
                           crc=tv.crc16_ccitt_false(tv.bound(20, tv.expected_payload(20))))
    run("a STALE record is caught and names the seq it belongs to", lines, 1, "stale-record")

    # --- the discriminator, which is the whole point of two encodings --------
    lines = transcript()
    good = tv.expected_payload(15)
    bad = bytearray(b64(good), "ascii")
    bad[3] = ord("A") if bad[3] != ord("A") else ord("B")     # one base64 char altered
    lines[2 + 15] = record(15, b64_text=bad.decode("ascii"))
    run("base64 damaged, hex intact -> base64-corrupt (alphabet)", lines, 1, "base64-corrupt")

    lines = transcript()
    h = bytearray(tv.expected_payload(16).hex().upper(), "ascii")
    h[5] = ord("0") if h[5] != ord("0") else ord("1")          # one hex char altered
    lines[2 + 16] = record(16, hex_text=h.decode("ascii"))
    run("hex damaged, base64 intact -> hex-corrupt (hex table)", lines, 1, "hex-corrupt")

    other = tv.expected_payload(200)
    lines = transcript()
    lines[2 + 17] = record(17, payload=other, crc=tv.crc16_ccitt_false(tv.bound(17, tv.expected_payload(17))))
    run("BOTH encodings wrong together -> not blamed on the alphabet", lines, 1, "stale-record")

    lines = transcript()
    lines[2 + 18] = record(18, crc=0x1234)
    run("CRC wrong while both encodings are right -> crc-mismatch", lines, 1, "crc-mismatch")

    # --- the discovery-failure limb -----------------------------------------
    run("a transcript with NO records is a FINDING, never a pass",
        ["[[TX-BEGIN]] transport soak", "nothing here"], 1)

    print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
