#!/usr/bin/env python3
"""reconcile_test_counts.py -- turn a GREEN sweep transcript into the corrected README rows.

WHY THIS EXISTS. The documented test total has been wrong for weeks and could not simply be
corrected, because the punch item that owns it says the number moves ONCE, at closeout, from
a fully green certification transcript -- and two suites were red. Meanwhile three different
figures were in circulation: the README's Grand Total (635), the sum of its own per-suite
rows (658), and the count derived from source (682, a lower bound). Correcting the visible
rows by hand while any suite was unverified would have produced a NEW wrong total with more
confidence behind it, which is exactly what the item warns against.

So this does the arithmetic from the artifact instead of from anyone's memory, and it
REFUSES on a transcript that is not entitled to move the number:

  * any suite with a non-zero FAIL count
  * any suite that tallied 0 tests -- a timeout tallies nothing, and "0 of 0" is not a pass
  * a transcript whose per-suite table cannot be found at all

⛔ THE REFUSAL IS THE POINT, NOT A COURTESY. The 2026-09-01 sweep looked like 577 tests and
0 failures, and it was NOT a certification: `multicog` and `stress` had died by timeout
tallying nothing, so 19 documented tests were unverified. A tool that reported 577 from that
file would have been correct about the arithmetic and wrong about the question.

WHAT IT PRINTS. Three columns per suite -- documented row, sweep tally, source-derived -- and
the corrected Markdown rows. It EDITS NOTHING; a human applies the rows, and the third column
is there so a disagreement between the card and the source is visible rather than averaged
away. A suite whose derived figure is a lower bound (a `startTest` reached inside a `repeat`)
is marked, because there the card is the authority and the derivation is only a floor.

Usage:  tools/reconcile_test_counts.py <regression-transcript.log>
Tests:  tools/test_reconcile_test_counts.py
"""

import os
import re
import sys

ANSI = re.compile(r"\x1b\[[0-9;]*m")
ROW = re.compile(r"^\s*\d+\s+(SD_RT_\w+?)\s+(\d+)\s+(\d+)\s+\d+s\s*$")


def parse_transcript(text):
    """Return {suite_basename: (passed, failed)} from a sweep's per-suite table."""
    out = {}
    for line in ANSI.sub("", text).split("\n"):
        m = ROW.match(line)
        if m:
            out[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    return out


def refusals(tally):
    """Reasons this transcript may not move the documented number. Empty list = eligible."""
    bad = []
    if not tally:
        bad.append("no per-suite table found -- this is not a sweep transcript")
    for suite, (passed, failed) in sorted(tally.items()):
        if failed:
            bad.append("%s failed %d test(s)" % (suite, failed))
        elif passed == 0:
            bad.append("%s tallied 0 tests -- a timeout tallies nothing, and 0 of 0 is not a pass"
                       % suite)
    return bad


def main():
    if len(sys.argv) != 2:
        sys.stderr.write(__doc__.split("Usage:")[1].strip() + "\n")
        return 2
    path = sys.argv[1]
    if not os.path.exists(path):
        sys.stderr.write("no such transcript: %s\n" % path)
        return 2
    tally = parse_transcript(open(path, errors="replace").read())

    print("Suites tallied by the sweep: %d" % len(tally))
    bad = refusals(tally)
    if bad:
        print("")
        print("REFUSING to emit corrected rows. This transcript is not a certification:")
        for b in bad:
            print("  - %s" % b)
        print("")
        print("The number moves once, from a fully green sweep. Re-run and come back.")
        return 1

    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    from derive_test_counts import analyse_dir           # noqa: E402
    derived = {}
    for name, count, bound in analyse_dir(os.path.join(os.path.dirname(here),
                                                       "src", "regression-tests")):
        derived[name[:-6]] = (count, bound)

    total = 0
    print("")
    print("%-34s %8s %8s %10s" % ("suite", "sweep", "derived", "note"))
    for suite in sorted(tally):
        passed, _ = tally[suite]
        total += passed
        d, bound = derived.get(suite, (None, False))
        note = ""
        if d is None:
            note = "not on disk"
        elif bound and passed >= d:
            note = "derived is a floor"
        elif d != passed:
            note = "DISAGREES by %+d" % (d - passed)
        print("%-34s %8d %8s %10s" % (suite, passed, "-" if d is None else d, note))
    print("%-34s %8d" % ("TOTAL (this sweep)", total))
    print("")
    print("Suites on disk but NOT in this sweep (format_tests is opt-in and expected here):")
    for name in sorted(set(derived) - set(tally)):
        print("  %s (derived %d)" % (name, derived[name][0]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
