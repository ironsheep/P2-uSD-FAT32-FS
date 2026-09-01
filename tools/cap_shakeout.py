#!/usr/bin/env python3
"""Decoder shakeout: drive the decoder over REAL captures and judge what it reconstructs.

Task #131. The decoder was certified against SYNTHETIC content -- a generator, not a stored
file. Synthetic content exercises the GRAMMAR; real captures exercise the ASSUMPTIONS. This is
the gate between those two, and it runs before the measurement campaigns so that a decoder
which cannot frame a known-good transaction stops the work here instead of contaminating every
reading built on it.

THE DISCRIMINATION RULE, STATED BEFORE THE FIRST DISAGREEMENT.

The driver knows what it INTENDED to send. The wire shows what arrived. Where they disagree,
the disagreement is NOT automatically an instrument bug:

  - A DECODER defect is one that also fails against content known by construction.
  - The position-stamped sector is exactly that content: writePositionStamp() fills
    byte[i] := i & $FF, so the payload NAMES ITS OWN INDEX. A decoder that misframes it
    produces a visible, measurable offset rather than a plausible-looking sector.
  - Anything that decodes the stamp correctly and STILL disagrees with the driver is a
    DRIVER finding until shown otherwise.

The stamp is also false-negative-only for the fault this campaign exists to detect: a probe
that fails to spot an index slip reports clean, never shifted.
"""

import sys
import cap_decode as decode

SECTOR = 512

# *** TWO STAMPS, BECAUSE CHANGING THE FIXTURE DOES NOT CHANGE THE CAPTURES ALREADY TAKEN. ***
# STAMP_V2 is slip-complete: no rotation of 1..511 reproduces it, verified exhaustively.
# STAMP_V1 (idx & $FF) has PERIOD 256, so a half-sector slip is invisible under it -- the $AA
# critique one level up. Captures taken before 2026-09-01 carry V1 and are still readable here,
# but a V1 result carries that blind spot and the report says so rather than implying otherwise.
STAMP_V2 = bytes((i + (i >> 8)) & 0xFF for i in range(SECTOR))
STAMP_V1 = bytes(i & 0xFF for i in range(SECTOR))


def stamp_offset(payload):
    """Return (verdict, detail) for a payload against a known-by-construction stamp.

    Tries the slip-complete V2 fixture first, then the legacy V1, so captures taken before
    2026-09-01 still verify -- with their blind spot named in the detail rather than hidden.
    """
    for stamp, label, caveat in ((STAMP_V2, "v2", ""),
                                 (STAMP_V1, "v1", " [v1 fixture: BLIND to a 256-byte slip]")):
        if payload == stamp:
            return "EXACT", "matches the %s stamp for all %d bytes%s" % (label, SECTOR, caveat), label
        for k in range(1, SECTOR):
            if payload == stamp[k:] + stamp[:k]:
                return "SLIPPED", "payload is the %s stamp rotated by %d byte(s)" % (label, k), label
    diffs = sum(1 for a, b in zip(payload, STAMP_V2) if a != b)
    return ("MISMATCH",
            "%d of %d bytes differ from v2, not a pure rotation of either" % (diffs, SECTOR),
            None)


def check(results, name, ok, detail=""):
    results.append((ok, name, detail))
    print("  %-4s %s%s" % ("PASS" if ok else "FAIL", name,
                           ("  -- " + detail) if detail else ""))


def shake(path, expect_kind, expect_index, expect_arg, results):
    print("\n== %s  (expecting %s, CMD%d, arg=%d)"
          % (path.split("/")[-1], expect_kind, expect_index, expect_arg))
    result = decode.decode_file(path)
    txn = None
    for candidate in result.transactions:
        if candidate.payload:
            txn = candidate
            break
    if txn is None:
        check(results, "a transaction carrying a 512-byte payload was framed", False,
              "no payload-bearing envelope in this capture")
        return None

    check(results, "no parse failures on the payload-bearing envelope",
          not txn.failures, "; ".join(str(f) for f in txn.failures))
    check(results, "transaction kind matches the arm", txn.kind == expect_kind,
          "decoded %s" % txn.kind)

    cmd = txn.phase("command")
    if cmd is None:
        check(results, "command phase framed", False)
    else:
        d = cmd.detail
        check(results, "command index is CMD%d" % expect_index,
              d.get("index") == expect_index, "decoded index=%s" % d.get("index"))
        check(results, "command argument is the probe sector",
              d.get("arg") == expect_arg, "decoded arg=%s" % d.get("arg"))
        check(results, "command CRC-7 validates", bool(d.get("crc7_ok")),
              "seen=%s expected=%s" % (d.get("crc7_seen"), d.get("crc7_expected")))

    rsp = txn.phase("response")
    check(results, "R1 response is 0", rsp is not None and rsp.detail.get("r1") == 0,
          "r1=%s" % (rsp.detail.get("r1") if rsp else None))

    tok = txn.phase("data-token") or txn.phase("start-token")
    check(results, "a data/start token was framed", tok is not None,
          ("token=%s" % tok.detail.get("token")) if tok else "absent")

    verdict, detail, vintage = stamp_offset(bytes(txn.payload))
    check(results, "payload reconstructs the position stamp exactly",
          verdict == "EXACT", "%s -- %s" % (verdict, detail))

    crc = txn.phase("data-crc")
    check(results, "data CRC validates over the block",
          crc is not None and bool(crc.detail.get("crc_ok")),
          "seen=%s expected=%s" % (crc.detail.get("crc_seen") if crc else None,
                                   crc.detail.get("crc_expected") if crc else None))
    return (crc.detail.get("crc_seen") if crc else None), vintage


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        print("usage: cap_shakeout.py <read.cap> <write.cap> [probe_sector]")
        return 2
    sector = int(argv[3]) if len(argv) > 3 else 100000
    print("DISCRIMINATION RULE: a decoder defect also fails against content known by")
    print("construction. The position stamp IS that content. Decodes the stamp and still")
    print("disagrees with the driver => DRIVER finding until shown otherwise.")

    results = []
    read_crc, read_vintage = shake(argv[1], "read", 17, sector, results)
    write_crc, write_vintage = shake(argv[2], "write", 24, sector, results)

    print("\n== cross-check: two captures, opposite directions")
    # *** VINTAGE FIRST, AND REFUSE RATHER THAN FAIL. ***
    #
    # The cross-check asks whether the same BLOCK survived a round trip. That question is only
    # meaningful if both captures carry the same FIXTURE. Compare a v2 read against a v1 write
    # and the CRCs differ BY CONSTRUCTION -- different content, not a transport fault -- and a
    # tool that reports FAIL there manufactures a driver finding out of its own bookkeeping.
    #
    # The bench hit exactly this on 2026-09-01 and declined to report it, which is the judgement
    # the gate exists for. It should not have needed the judgement: the rule said "stamp EXACT +
    # disagreement elsewhere -> DRIVER finding" and silently assumed matched vintages.
    #
    # REFUSED is not PASS and not FAIL. It says the comparison was not performed and why.
    if read_vintage != write_vintage:
        print("  REFUSED  cross-check not performed -- fixture vintages differ "
              "(read=%s, write=%s)" % (read_vintage, write_vintage))
        print("           Different fixtures hold different content, so a CRC difference here")
        print("           would be arithmetic, not evidence. Re-capture the older arm.")
    else:
        check(results, "read and write report the SAME data CRC over the block",
              read_crc is not None and read_crc == write_crc,
              "read=%s write=%s (both %s)" % (read_crc, write_crc, read_vintage))

    failed = [r for r in results if not r[0]]
    print("\n%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    if failed:
        print("\nGATE NOT PASSED. Classify each failure before proceeding:")
        print("  stamp EXACT + disagreement elsewhere -> DRIVER finding")
        print("  stamp SLIPPED or MISMATCH            -> DECODER finding, stop here")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
