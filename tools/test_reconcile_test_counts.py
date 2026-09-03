#!/usr/bin/env python3
"""Tests for reconcile_test_counts.py -- and the REFUSALS are what is being tested.

Any script can add up a column. What matters about this one is that it declines a transcript
that is not entitled to move a published number. The 2026-09-01 sweep is the case that
motivated it: 577 tests, zero failures, and NOT a certification, because two suites had died
by timeout tallying nothing. A tool that reported 577 from that file would have been right
about the arithmetic and wrong about the question.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reconcile_test_counts import parse_transcript, refusals        # noqa: E402

GREEN = """
   1  SD_RT_mount_tests                         48     0   30s
   2  SD_RT_raw_sector_tests                    14     0   10s
  --   -----------------------------------     ----  ----  ----
       TOTAL                                     62     0  40s
"""

ZERO_TALLY = GREEN.replace("SD_RT_raw_sector_tests                    14     0",
                           "SD_RT_raw_sector_tests                     0     0")
HAS_FAIL = GREEN.replace("SD_RT_mount_tests                         48     0",
                         "SD_RT_mount_tests                         45     3")
ANSI_WRAPPED = "\x1b[0;36m" + GREEN + "\x1b[0m"
NOT_A_SWEEP = "Downloading...\nEND_SESSION\n"

CASES = [
    ("a green table is eligible",            GREEN,        0, 2),
    ("ANSI colour codes are stripped",       ANSI_WRAPPED, 0, 2),
    ("a suite that tallied 0 is refused",    ZERO_TALLY,   1, 2),
    ("a suite with failures is refused",     HAS_FAIL,     1, 2),
    ("a non-sweep file is refused",          NOT_A_SWEEP,  1, 0),
]


def main():
    bad = 0
    for label, text, want_refusals, want_suites in CASES:
        tally = parse_transcript(text)
        r = refusals(tally)
        ok = (len(tally) == want_suites) and ((len(r) > 0) == (want_refusals > 0))
        print("  %-38s %s  (%d suite(s), %d refusal(s))"
              % (label, "ok  " if ok else "FAIL", len(tally), len(r)))
        if not ok:
            bad += 1

    # The real artifact, not a fixture: the sweep that looked green and was not.
    here = os.path.dirname(os.path.abspath(__file__))
    real = os.path.join(here, "logs", "regression_260901.log")
    if os.path.exists(real):
        r = refusals(parse_transcript(open(real, errors="replace").read()))
        ok = len(r) == 2 and all("tallied 0" in x for x in r)
        print("  %-38s %s  (%d refusal(s): the two timed-out suites)"
              % ("the REAL 2026-09-01 red sweep", "ok  " if ok else "FAIL", len(r)))
        if not ok:
            bad += 1
    else:
        print("  %-38s skip (artifact absent)" % "the REAL 2026-09-01 red sweep")

    print("%d case(s), %d failure(s)" % (len(CASES) + 1, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
