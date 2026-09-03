#!/usr/bin/env python3
"""Tests for find_singleton_diamonds.py -- and the SHAPES are what is being tested.

The list this replaces was wrong in two directions at once: it missed a file created after
it was written, and it kept a file whose second declaration had been designed away. So the
fixtures below are the two failure modes plus the ones that separate "reaches the driver"
from "reaches it twice" -- a deep single route is NOT a diamond however many objects it
passes through, and a cycle must terminate rather than count routes forever.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from find_singleton_diamonds import build_graph, diamonds        # noqa: E402

DRIVER = 'micro_sd_fat32_fs.spin2'


def tree(**files):
    """Build a graph from {relative path: source text}."""
    files.setdefault(DRIVER, "CON\n")
    paths = list(files)
    return build_graph(paths, lambda p: files[p])


CASES = []


def case(name):
    def deco(fn):
        CASES.append((name, fn))
        return fn
    return deco


@case("two direct declarations is a diamond")
def _():
    g = tree(**{"top.spin2": 'OBJ\n  a : "micro_sd_fat32_fs"\n  b : "micro_sd_fat32_fs"\n'})
    _, d = diamonds(g)
    return [r for r, _, _ in d] == ["top.spin2"]


@case("direct plus via a utility is a diamond")
def _():
    g = tree(**{
        "top.spin2": 'OBJ\n  sd : "micro_sd_fat32_fs"\n  u : "util"\n',
        "util.spin2": 'OBJ\n  sd : "micro_sd_fat32_fs"\n',
    })
    _, d = diamonds(g)
    return [r for r, _, _ in d] == ["top.spin2"]


@case("a DEEP single route is NOT a diamond")
def _():
    g = tree(**{
        "top.spin2": 'OBJ\n  a : "mid1"\n',
        "mid1.spin2": 'OBJ\n  b : "mid2"\n',
        "mid2.spin2": 'OBJ\n  sd : "micro_sd_fat32_fs"\n',
    })
    _, d = diamonds(g)
    return d == []


@case("a conditional second declaration still counts")
def _():
    g = tree(**{
        "top.spin2": 'OBJ\n  sd : "micro_sd_fat32_fs"\n#ifdef X\n  sd2 : "micro_sd_fat32_fs"\n#endif\n',
    })
    _, d = diamonds(g)
    return len(d) == 1 and d[0][1] == 1 and d[0][2] == 1


@case("a declaration outside an OBJ block is not a declaration")
def _():
    g = tree(**{
        "top.spin2": 'OBJ\n  sd : "micro_sd_fat32_fs"\n\nDAT\n  x : "micro_sd_fat32_fs"\n',
    })
    _, d = diamonds(g)
    return d == []


@case("a file declared by another is not a root")
def _():
    g = tree(**{
        "top.spin2": 'OBJ\n  a : "child"\n  b : "micro_sd_fat32_fs"\n',
        "child.spin2": 'OBJ\n  sd : "micro_sd_fat32_fs"\n',
    })
    roots, d = diamonds(g)
    return "child.spin2" not in roots and [r for r, _, _ in d] == ["top.spin2"]


@case("a cycle terminates instead of counting routes forever")
def _():
    g = tree(**{
        "top.spin2": 'OBJ\n  a : "loop1"\n  b : "micro_sd_fat32_fs"\n',
        "loop1.spin2": 'OBJ\n  a : "loop2"\n',
        "loop2.spin2": 'OBJ\n  a : "loop1"\n  sd : "micro_sd_fat32_fs"\n',
    })
    _, d = diamonds(g)
    return [r for r, _, _ in d] == ["top.spin2"]


def main():
    bad = 0
    for name, fn in CASES:
        try:
            ok = bool(fn())
        except Exception as exc:                      # a crash is a failure, not a traceback
            ok = False
            name += "  [raised %s]" % exc.__class__.__name__
        print("  %-52s %s" % (name, "ok" if ok else "FAIL"))
        if not ok:
            bad += 1
    print("%d case(s), %d failure(s)" % (len(CASES), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
