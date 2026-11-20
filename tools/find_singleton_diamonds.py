#!/usr/bin/env python3
"""find_singleton_diamonds.py -- compute which top-level files reach the driver TWICE.

WHY THIS EXISTS. `micro_sd_fat32_fs` is a DAT singleton: one mailbox, one lock, one worker
cog, one set of SPI pins. Several top-level files declare it twice -- directly, and again
inside a utility object that declares it too. That only works because the compiler MERGES
byte-identical objects back into one copy, and the merge is a compiler BEHAVIOUR, not a
language guarantee. `check_single_driver.sh` proves the merge happened; this computes what
it must prove it for.

⭐ IT REPLACES A HAND-MAINTAINED LIST, WHICH GOES WRONG IN BOTH DIRECTIONS. A curated array
misses a probe created after the list was written, and keeps a suite whose second
declaration was designed away when `isp_rt_utilities` stopped declaring the driver. A gate
whose scope is hand-maintained certifies only history.

WHAT COUNTS AS A DIAMOND. Paths, not reachability: a root that reaches the driver by one
route cannot produce two copies of it, however deep that route is. A root with two or more
distinct routes can. Declarations inside `#ifdef` blocks are counted SEPARATELY and still
count toward the total, because a `-D` on the command line decides them and this script
cannot know which will be set -- being conservative here costs one extra map, and missing a
conditional diamond costs a binary with two worker cogs.

WHAT IT DOES NOT KNOW. Overrides that change a child's compiled image (the mechanism behind
`p2kbSpin2ObjectImageDedup`) are invisible to a text scan -- this finds the SHAPE that makes
a split possible, and the map check is what proves it did not happen.

Usage:  tools/find_singleton_diamonds.py [--verbose]
        prints one repo-relative path per line; exit 3 if the tree yielded no roots at all.
Tests:  tools/test_find_singleton_diamonds.py
"""

import os
import re
import subprocess
import sys

DRIVER = "micro_sd_fat32_fs"

OBJ_HDR = re.compile(r"^OBJ\b", re.I)
SEC_HDR = re.compile(r"^(CON|VAR|DAT|PUB|PRI)\b", re.I)
OBJ_DECL = re.compile(r'^\s*\w+\s*(\[[^\]]*\])?\s*:\s*"([^"]+)"')
COND_OPEN = re.compile(r"^\s*#\s*(ifdef|ifndef|if)\b")
COND_END = re.compile(r"^\s*#\s*endif\b")


def parse_children(text, by_base):
    """Return [(child_path, is_conditional)] for one source file's OBJ blocks."""
    out = []
    in_obj = False
    depth = 0
    for line in text.split("\n"):
        if COND_OPEN.match(line):
            depth += 1
        elif COND_END.match(line):
            depth = max(0, depth - 1)
        if OBJ_HDR.match(line):
            in_obj = True
            continue
        if SEC_HDR.match(line):
            in_obj = False
        if in_obj:
            m = OBJ_DECL.match(line)
            if m:
                base = os.path.splitext(os.path.basename(m.group(2)))[0]
                for cand in by_base.get(base, []):
                    out.append((cand, depth > 0))
    return out


def build_graph(files, read):
    by_base = {}
    for f in files:
        by_base.setdefault(os.path.splitext(os.path.basename(f))[0], []).append(f)
    return {f: parse_children(read(f), by_base) for f in files}


def path_counts(graph, node, seen=()):
    """(unconditional, conditional) distinct route counts from node to the driver."""
    if os.path.splitext(os.path.basename(node))[0] == DRIVER:
        return 1, 0
    if node in seen:                       # a cycle contributes no new route
        return 0, 0
    uncond = cond = 0
    for kid, is_cond in graph.get(node, []):
        ku, kc = path_counts(graph, kid, seen + (node,))
        if is_cond:
            cond += ku + kc
        else:
            uncond += ku
            cond += kc
    return uncond, cond


def diamonds(graph):
    named = {c for kids in graph.values() for c, _ in kids}
    roots = sorted(f for f in graph if f not in named)
    out = []
    for r in roots:
        u, c = path_counts(graph, r)
        if u + c >= 2:
            out.append((r, u, c))
    return roots, out


def main():
    verbose = "--verbose" in sys.argv[1:]
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                          capture_output=True, text=True).stdout.strip()
    if not root:
        sys.stderr.write("not a git repository -- refusing to guess the tree\n")
        return 2
    # The working tree is judged, not the index: a source not yet added (a new suite) must be
    # checked before it is committed, and a path the index still names but the tree no longer
    # holds (a removed or renamed file) is not a source.
    listed = subprocess.run(["git", "-C", root, "ls-files", "--cached", "--others",
                             "--exclude-standard", "*.spin2"],
                            capture_output=True, text=True).stdout.split()
    files = sorted({f for f in listed if os.path.isfile(os.path.join(root, f))})
    if not files:
        sys.stderr.write("git ls-files matched no .spin2 sources -- REFUSING.\n"
                         "A discovery failure is not an empty result.\n")
        return 3

    def read(rel):
        with open(os.path.join(root, rel), errors="replace") as fh:
            return fh.read()

    graph = build_graph(files, read)
    roots, found = diamonds(graph)
    if not roots:
        sys.stderr.write("every source is declared by another -- no roots, REFUSING.\n")
        return 3
    if verbose:
        sys.stderr.write("%d source(s), %d root(s), %d diamond(s)\n"
                         % (len(files), len(roots), len(found)))
        for r, u, c in found:
            sys.stderr.write("  %-58s %d unconditional + %d conditional route(s)\n" % (r, u, c))
    for r, _, _ in found:
        print(r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
