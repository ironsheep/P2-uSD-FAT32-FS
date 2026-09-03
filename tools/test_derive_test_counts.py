#!/usr/bin/env python3
"""Tests for derive_test_counts.py -- and the call graph is what is being tested.

A counter that has only ever been shown a flat list of `startTest` calls has not been
tested. The defect this tool exists to catch was invisible to exactly that naive count:
`SD_RT_mount_tests` has 44 sites in one method plus one inside a helper the method calls
FOUR times, and 45 -- the naive answer -- happened to equal the documented number. Every
fixture below is a shape that separates 45 from 48.

The lower-bound flag is asserted as carefully as the count. A tool that reported a bound as
a total would reintroduce the whole class of drift it was written to end.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from derive_test_counts import analyse_source          # noqa: E402


_SIMPLE = '''
PUB go()
  runTests()

PRI runTests()
  utils.startTest(@"a")
  utils.startTest(@"b")
'''

_HELPER = '''
PUB go()
  runTests()

PRI runTests()
  utils.startTest(@"a")
  helper(1)
  helper(2)
  helper(3)

PRI helper(x)
  utils.startTest(@"in helper")
'''

_LOOPED = '''
PUB go()
  runTests()

PRI runTests()
  utils.startTest(@"a")
  repeat idx from 0 to 4
    utils.startTest(@"in loop")
'''

_COMMENTED = '''
PUB go()
  runTests()

PRI runTests()
  utils.startTest(@"real")
  \' utils.startTest(@"commented out")
  debug("startTest( in a string is not a call")
'''

_SEQUENTIAL_LOOPS = '''
PUB go()
  runTests()

PRI runTests()
  repeat idx from 0 to 2
    doNothing()
  utils.startTest(@"after the loop, not inside it")
'''



CASES = [
    ("two plain calls",             _SIMPLE,            2, False),
    ("helper called three times",   _HELPER,            4, False),
    ("call inside a repeat",        _LOOPED,            2, True),
    ("comment and string ignored",  _COMMENTED,         1, False),
    ("loop closed before the call", _SEQUENTIAL_LOOPS,  1, False),
]


def main():
    bad = 0
    for label, src, want_n, want_bound in CASES:
        got_n, got_bound = analyse_source(src)
        ok = (got_n == want_n and got_bound == want_bound)
        print("  %-30s %s  (got %d%s, want %d%s)"
              % (label, "ok  " if ok else "FAIL",
                 got_n, " >=" if got_bound else "",
                 want_n, " >=" if want_bound else ""))
        if not ok:
            bad += 1
    print("%d case(s), %d failure(s)" % (len(CASES), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
