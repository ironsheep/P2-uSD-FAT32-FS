#!/usr/bin/env python3
"""Self-test for the decoder shakeout's discriminator.

*** A GATE THAT CANNOT FAIL PROVES NOTHING, and this project has shipped one before. ***
The shakeout's whole authority rests on stamp_offset(): it is the check that separates a
DECODER defect from a DRIVER finding, so its NEGATIVE limbs matter at least as much as its
positive one. These tests exercise the failures deliberately.
"""

import sys
import cap_shakeout as sh

PASSED = []


def check(name, ok, detail=""):
    PASSED.append(ok)
    print("  %-4s %s%s" % ("PASS" if ok else "FAIL", name,
                           ("  -- " + detail) if detail else ""))


def main():
    stamp = sh.STAMP

    verdict, detail = sh.stamp_offset(stamp)
    check("the exact stamp is EXACT", verdict == "EXACT", detail)

    # *** THE FAULT THIS CAMPAIGN EXISTS TO DETECT. *** A whole-sector index slip must be
    # named AND sized, not merely flagged -- that is why the fixture is byte[i] := i and not
    # an alternating pattern, which is identical to its own one-bit rotation.
    for k in (1, 7, 128, 255):
        rotated = stamp[k:] + stamp[:k]
        verdict, detail = sh.stamp_offset(rotated)
        check("a slip of %d byte(s) is detected and sized" % k,
              verdict == "SLIPPED" and ("by %d byte" % k) in detail, detail)

    # *** THE FIXTURE'S BLIND SPOT, ASSERTED RATHER THAN DISCOVERED LATER. ***
    # byte[i] := i & $FF has PERIOD 256, so rotating a 512-byte sector by 256 reproduces it
    # exactly. A 256-byte slip -- precisely half a sector -- is INVISIBLE to this fixture, and
    # 511 aliases onto 255 for the same reason.
    #
    # This is the $AA critique one level up. The campaign adopted the position stamp to escape
    # "an alternating pattern is identical to its own one-bit rotation", and the stamp carries
    # the same flaw at a different period. The fixture stays false-negative-only, so nothing
    # already measured is wrong -- but a clean result does NOT exclude a 256-byte slip, and any
    # report built on it must say so.
    #
    # Recorded as a test so the limitation is a KNOWN, ASSERTED property rather than something
    # a future session rediscovers from a confusing result.
    verdict, _ = sh.stamp_offset(stamp[256:] + stamp[:256])
    check("KNOWN BLIND SPOT: a 256-byte slip reads as EXACT", verdict == "EXACT",
          "period of byte[i] := i & $FF is 256; half-sector slips are invisible")
    verdict, detail = sh.stamp_offset(stamp[511:] + stamp[:511])
    check("KNOWN BLIND SPOT: a 511-byte slip aliases onto 255",
          verdict == "SLIPPED" and "by 255 byte" in detail, detail)

    # A single corrupted byte is not a rotation and must not be reported as one.
    broken = bytearray(stamp)
    broken[100] ^= 0xFF
    verdict, detail = sh.stamp_offset(bytes(broken))
    check("a one-byte corruption is MISMATCH, not SLIPPED",
          verdict == "MISMATCH" and "1 of 512" in detail, detail)

    # All-zeros is the shape a dead or unread buffer takes; it must not pass.
    verdict, _ = sh.stamp_offset(bytes(512))
    check("an all-zero payload does not pass", verdict == "MISMATCH")

    # An alternating pattern is exactly what the fixture replaced. It must not read as EXACT.
    verdict, _ = sh.stamp_offset(bytes([0xAA] * 512))
    check("an $AA payload does not pass", verdict == "MISMATCH")

    ok = all(PASSED)
    print("\n%d passed, %d failed" % (sum(PASSED), len(PASSED) - sum(PASSED)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
