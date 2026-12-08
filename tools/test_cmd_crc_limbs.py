#!/usr/bin/env python3
"""Prove the structural checks in test_cmd_crc.py can actually go RED.

WHY THIS EXISTS. A structural check written by pinning an exact line of driver
source fails when the driver legitimately moves, and repairing it means loosening
what it pins. A loosened check that is never made to fail is indistinguishable
from a check that CANNOT fail -- and a discriminator whose negative limb was never
measured can turn out to be inverted.

So each repair below is paired with a mutation of the driver source that the
check exists to catch. The mutation is applied in memory only; nothing on disk
is touched. A check that stays green under its own mutation is decorative and
is reported as such.

⛔ THE CONTROL IS NOT OPTIONAL. An unmutated run must be green first. If it is
not, every "RED" below could be the pre-existing failure rather than the
mutation, and the whole run says nothing.

Run:  python3 tools/test_cmd_crc_limbs.py
"""

import contextlib
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_cmd_crc as T  # noqa: E402

REAL = T.driver_source()

# (label, the check name this must turn red, mutation)
#
# Each mutation is a plausible REGRESSION, not arbitrary damage: a new
# indirection layer that hides a frame builder, a stray copy of the CRC byte, a
# second grant of a capability bit, and the loss or misplacement of the
# withdrawal that keeps that bit honest.
MUTATIONS = [
    ("readR3R7 indirection goes unseen again",
     "initCard's CMD8 and CMD58 are seen at readR3R7()",
     lambda s: s.replace("resp := readR3R7(CMD8, CMD8_CHECK_PATTERN)",
                         "resp := readR3R7(op_cmd8_runtime, CMD8_CHECK_PATTERN)")),

    ("crc_byte leaks to a second consumer",
     "crc_byte exists only as the one frame builder's parameter",
     lambda s: s.replace("    sp_transfer_8(crc_byte)",
                         "    sp_transfer_8(crc_byte)\n    last_crc_byte := crc_byte", 1)),

    ("the frame builder sends a literal, not its routed byte",
     "frame builder shifts out a routed CRC: sp_transfer_8",
     lambda s: s.replace("    sp_transfer_8(crc_byte)",
                         "    sp_transfer_8($95)", 1)),

    ("a second general frame builder appears",
     "there is exactly ONE general frame builder",
     lambda s: s + "\nPRI cmdWithCRC(op, parm, crc_byte) : response\n"
                   "  response := sp_transfer_8(crc_byte)\n"),

    ("a new site computes a command CRC",
     "exactly the known call sites compute a command CRC",
     lambda s: s.replace("  response := cmdWithCRC(op, parm, calcCommandCRC(op, parm))",
                         "  response := cmdWithCRC(op, parm, calcCommandCRC(op, parm))\n"
                         "  stray_crc := calcCommandCRC(op, parm)", 1)),

    ("the bit is granted from a second site",
     "the capability bit is granted in exactly one place",
     lambda s: s.replace("        cmd_crc_probe := CRCP_NO_ENFORCE",
                         "        cmd_crc_probe := CRCP_NO_ENFORCE\n"
                         "        card_warning_flags |= CC_CRC_SUPPORTED", 1)),

    ("an unaccounted mention of the bit appears",
     "the capability bit is granted in exactly one place",
     lambda s: s.replace("        cmd_crc_probe := CRCP_NO_ENFORCE",
                         "        stray_flags := CC_CRC_SUPPORTED\n"
                         "        cmd_crc_probe := CRCP_NO_ENFORCE", 1)),

    ("the withdrawal arm is deleted",
     "the capability bit is withdrawn when the restore step refuses it",
     lambda s: s.replace("        card_warning_flags &= !CC_CRC_SUPPORTED\n", "", 1)),

    ("the withdrawal is moved off the NO_RESTORE arm",
     "the capability bit is withdrawn when the restore step refuses it",
     lambda s: s.replace("        card_warning_flags &= !CC_CRC_SUPPORTED\n", "", 1)
                .replace("        cmd_crc_probe := CRCP_ODD_REJECT",
                         "        cmd_crc_probe := CRCP_ODD_REJECT\n"
                         "        card_warning_flags &= !CC_CRC_SUPPORTED", 1)),

    ("a constant CRC byte holds another frame's value",
     "CMD13_CRC is the decoder's byte for CMD13 with argument 0",
     lambda s: s.replace("CMD13_CRC      = $0D", "CMD13_CRC      = $87", 1)),

    ("a frame sends the other command's constant",
     "each constant CRC byte is sent only as the last transfer of its own "
     "command's frame: $40 | op (bare or through frameStart(op)), sp_transfer_32(0), "
     "then the constant",
     lambda s: s.replace("sp_transfer_8(CMD13_CRC)", "sp_transfer_8(CMD12_CRC)", 1)),

    ("the frame sender sends another command byte",
     "frameStart(op) sends the command byte $40 | op as its last transfer",
     lambda s: s.replace("echoed := sp_transfer_8($40 | op)", "echoed := sp_transfer_8($40 | op | 1)", 1)),
]


def run(source):
    """Run the whole suite against `source`, returning (passed, failed names)."""
    T.PASSED, T.FAILED = [], []
    T.driver_source = lambda: source
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            T.main()
        except Exception as exc:            # a crash is not a red check
            return None, "CRASHED: %r" % exc
    return list(T.PASSED), [name for name, _ in T.FAILED]


def main():
    base_pass, base_fail = run(REAL)
    print("CONTROL (unmutated): %d passed, %d failed" % (len(base_pass), len(base_fail)))
    if base_fail:
        print("  ⛔ CONTROL IS NOT GREEN -- nothing below is interpretable: %s" % base_fail)
        return 1

    bad = 0
    for label, expect, mutate in MUTATIONS:
        mutated = mutate(REAL)
        if mutated == REAL:
            print("  INERT  %-44s -- mutation did not change the source" % label)
            bad += 1
            continue
        passed, failed = run(mutated)
        if passed is None:
            print("  CRASH  %-44s -- %s" % (label, failed))
            bad += 1
            continue
        if expect in failed:
            print("  RED    %-44s -> %s" % (label, expect))
        else:
            print("  GREEN  %-44s -- CHECK IS DECORATIVE. failed=%s" % (label, failed))
            bad += 1

    print("\n%d of %d negative limbs went red as intended."
          % (len(MUTATIONS) - bad, len(MUTATIONS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
