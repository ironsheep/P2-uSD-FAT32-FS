#!/usr/bin/env python3
"""Self-test for the decoder shakeout's discriminator.

*** A GATE THAT CANNOT FAIL PROVES NOTHING, and this project has shipped one before. ***
The shakeout's whole authority rests on stamp_offset(): it is the check that separates a
DECODER defect from a DRIVER finding, so its NEGATIVE limbs matter at least as much as its
positive one. These tests exercise the failures deliberately.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # isolated mode (-I) leaves the script's directory off the path
import cap_shakeout as sh

PASSED = []


def check(name, ok, detail=""):
    PASSED.append(ok)
    print("  %-4s %s%s" % ("PASS" if ok else "FAIL", name,
                           ("  -- " + detail) if detail else ""))


def main():
    stamp = sh.STAMP_V2

    verdict, detail, _v = sh.stamp_offset(stamp)
    check("the exact stamp is EXACT", verdict == "EXACT", detail)

    # *** THE FAULT THIS CAMPAIGN EXISTS TO DETECT. *** A whole-sector index slip must be
    # named AND sized, not merely flagged -- that is why the fixture is byte[i] := i and not
    # an alternating pattern, which is identical to its own one-bit rotation.
    for k in (1, 7, 128, 255):
        rotated = stamp[k:] + stamp[:k]
        verdict, detail, _v = sh.stamp_offset(rotated)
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
    # *** THE BLIND SPOT IS CLOSED, AND THIS IS WHERE THAT IS PROVEN. ***
    # A 256-byte slip was invisible under the legacy fixture; these two
    # cases are the proof that it is now caught.
    verdict, detail, _v = sh.stamp_offset(stamp[256:] + stamp[:256])
    check("a 256-byte slip -- the old blind spot -- is now detected and sized",
          verdict == "SLIPPED" and "by 256 byte" in detail, detail)
    verdict, detail, _v = sh.stamp_offset(stamp[511:] + stamp[:511])
    check("a 511-byte slip is sized correctly, not aliased onto 255",
          verdict == "SLIPPED" and "by 511 byte" in detail, detail)

    # Exhaustive, because "no rotation aliases" is a claim about all 511 of them.
    aliases = [k for k in range(1, sh.SECTOR)
               if sh.stamp_offset(stamp[k:] + stamp[:k])[0] != "SLIPPED"]
    check("NO rotation of 1..511 escapes detection", not aliases,
          "aliasing offsets: %s" % aliases)

    # The legacy fixture still reads, and still says what it cannot see.
    v1 = sh.STAMP_V1
    verdict, detail, _v = sh.stamp_offset(v1)
    check("a legacy v1 capture still verifies, with its blind spot named",
          verdict == "EXACT" and "BLIND" in detail, detail)

    # A single corrupted byte is not a rotation and must not be reported as one.
    broken = bytearray(stamp)
    broken[100] ^= 0xFF
    verdict, detail, _v = sh.stamp_offset(bytes(broken))
    check("a one-byte corruption is MISMATCH, not SLIPPED",
          verdict == "MISMATCH" and "1 of 512" in detail, detail)

    # All-zeros is the shape a dead or unread buffer takes; it must not pass.
    verdict, _d, _v = sh.stamp_offset(bytes(512))
    check("an all-zero payload does not pass", verdict == "MISMATCH")

    # An alternating pattern is exactly what the fixture replaced. It must not read as EXACT.
    verdict, _d, _v = sh.stamp_offset(bytes([0xAA] * 512))
    check("an $AA payload does not pass", verdict == "MISMATCH")

    # *** THE VINTAGE GAP THE BENCH FOUND, ASSERTED BOTH WAYS. ***
    # A v2 payload must report vintage "v2" and a v1 payload "v1", because the cross-check
    # refuses on a mismatch and that refusal is only as good as the label it rests on.
    check("a v2 payload reports vintage v2", sh.stamp_offset(sh.STAMP_V2)[2] == "v2")
    check("a v1 payload reports vintage v1", sh.stamp_offset(sh.STAMP_V1)[2] == "v1")
    check("an unrecognisable payload reports no vintage",
          sh.stamp_offset(bytes(512))[2] is None)

    ok = all(PASSED)
    print("\n%d passed, %d failed" % (sum(PASSED), len(PASSED) - sum(PASSED)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
