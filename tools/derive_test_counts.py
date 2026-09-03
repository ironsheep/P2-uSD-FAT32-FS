#!/usr/bin/env python3
"""derive_test_counts.py -- count the regression suite's tests from SOURCE, not from a document.

WHY THIS EXISTS. `check_doc_counts.sh` verified that the five documented copies of the
test total AGREED WITH EACH OTHER, and took the suite README's Grand Total row as "the
project's authority". A count that is uniformly wrong in all five places therefore passed
cleanly -- which is exactly the failure mode a five-copy count has. On 2026-09-01 the
bench measured the drift on silicon for the first time: six suites had grown without their
row moving, +26 tests, and this script's predecessor reported green on the same tree.

WHAT IT COUNTS. `utils.startTest(...)` call sites, resolved THROUGH THE CALL GRAPH inside
each suite file. The call graph is not optional: `SD_RT_mount_tests` has 44 startTest sites
in runTests() and one more inside `corruptCase()`, which runTests() calls FOUR times. The
naive site count is 45; the truth is 48, and 48 is what the card tallied.

EXACT vs LOWER BOUND, and why the distinction is printed rather than smoothed over. A
startTest reached inside a `repeat` runs an unknown number of times, so its contribution
cannot be derived statically. Those suites are reported with `>=`. Everything else is
exact. Measured against the 2026-09-01 bench sweep, every suite WITHOUT a loop matched the
card exactly (6 of 6 among the drifted ones, including mount's 48); `write_integrity`
derives 4 and tallies 13, which is the bound doing its job rather than failing.

WHAT IT DOES NOT KNOW. Conditional compilation: a `startTest` inside an `#ifdef` arm is
counted whether or not that arm is built. No suite currently does this in a way that
changes the total, and a future one that does needs this note revisited rather than the
number trusted.

Usage:  tools/derive_test_counts.py [DIR]      (default: src/regression-tests)
Tests:  tools/test_derive_test_counts.py
"""

import glob
import os
import re
import sys

SUITE_GLOB = "SD_RT_*_tests.spin2"


def _indent(s):
    return len(s) - len(s.lstrip(" "))


def _code_only(line):
    """Return the executable part of a Spin2 line: string literals blanked, comment cut.

    Blanking the strings FIRST is what makes the comment cut correct (an apostrophe inside
    a message is not a comment) and is also load-bearing on its own: a debug() message that
    merely mentions `startTest(` would otherwise be counted as a call site.
    """
    out = []
    in_quote = False
    for ch in line:
        if ch == '"':
            in_quote = not in_quote
            out.append(ch)
        elif in_quote:
            out.append(" ")
        elif ch == "'":
            break
        else:
            out.append(ch)
    return "".join(out)


def analyse_source(text):
    """Return (count, is_lower_bound) for one suite's source text."""
    lines = text.split("\n")

    bounds = []
    for n, line in enumerate(lines):
        m = re.match(r"^(PUB|PRI)\s+(\w+)", line)
        if m:
            bounds.append([m.group(2), n, None])
    for i, entry in enumerate(bounds):
        entry[2] = bounds[i + 1][1] if i + 1 < len(bounds) else len(lines)
    if not bounds:
        return 0, False

    names = {b[0] for b in bounds}
    direct, calls, loopy = {}, {}, {}

    for name, start, end in bounds:
        hits, callees, in_loop = 0, {}, False
        stack = []
        for n in range(start + 1, end):
            line = _code_only(lines[n])
            if not line.strip():
                continue
            while stack and stack[-1] >= _indent(line):
                stack.pop()
            is_repeat = re.match(r"^\s*repeat(\s|$)", line) is not None

            found = len(re.findall(r"(?<![A-Za-z0-9_.])startTest\s*\(", line))
            found += len(re.findall(r"\.startTest\s*\(", line))
            if found:
                hits += found
                if stack:
                    in_loop = True
            for callee in names:
                k = len(re.findall(r"(?<![A-Za-z0-9_.])" + callee + r"\s*\(", line))
                if k:
                    callees[callee] = callees.get(callee, 0) + k
                    if stack:
                        in_loop = True

            if is_repeat:
                stack.append(_indent(line))

        direct[name], calls[name], loopy[name] = hits, callees, in_loop

    entry_name = "go" if "go" in names else bounds[0][0]
    active = set()

    def walk(name, depth=0):
        # A cycle or runaway depth makes the count underivable, not zero: report the
        # partial and mark it a bound rather than pretending to a total.
        if name in active or depth > 32:
            return 0, True
        active.add(name)
        total, bound = direct.get(name, 0), loopy.get(name, False)
        for callee, times in calls.get(name, {}).items():
            sub, sub_bound = walk(callee, depth + 1)
            total += times * sub
            bound = bound or sub_bound
        active.discard(name)
        return total, bound

    return walk(entry_name)


def analyse_dir(directory):
    """Return a list of (basename, count, is_lower_bound), sorted by name."""
    out = []
    for path in sorted(glob.glob(os.path.join(directory, SUITE_GLOB))):
        with open(path) as fh:
            count, bound = analyse_source(fh.read())
        out.append((os.path.basename(path), count, bound))
    return out


def main():
    args = sys.argv[1:]
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    directory = args[0] if args else os.path.join(root, "src", "regression-tests")
    rows = analyse_dir(directory)
    if not rows:
        sys.stderr.write("no suites matched %s in %s -- refusing to report a total\n"
                         % (SUITE_GLOB, directory))
        return 2
    grand, bounded = 0, False
    for name, count, bound in rows:
        grand += count
        bounded = bounded or bound
        print("%s\t%d\t%s" % (name, count, "bound" if bound else "exact"))
    print("TOTAL\t%d\t%s" % (grand, "bound" if bounded else "exact"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
