#!/usr/bin/env python3
"""Classify the observer's IMGDIFF runs against a build's pnut-ts --map.

Usage: imagediff.py <log> <map>

The observer (isp_rt_utilities dumpImageDiff) prints, at its first invariant trip, every run of
longs in hub $0..image-end that differs from the snapshot it took at launch:

    IMGDIFF $0000_6834 n=1 old=$0000_0000 $0000_0000 new=$0000_0003 $0000_0000

Most runs are data the suite legitimately wrote. This sorts them by what the map says lives
there. A run inside a method's BYTECODE is never legitimate -- code is never written -- so
those are listed first: they are the finding, and their old/new longs fingerprint the writer.

The runtime hub base of the top object is recovered from the log, not assumed: the suite cog
is launched on SUITE_STACK, so base = (suite cog's PTRA in its INIT line) - SUITE_STACK offset.
"""
import re
import sys


def parse_map(path):
    text = open(path).read()
    images = []          # (start, end, source)
    for a, b, src in re.findall(r'^  \$([0-9A-F]+)-\$([0-9A-F]+)\s+\d+\s+#\d+\s+(\S+)', text, re.M):
        images.append((int(a, 16), int(b, 16), src))
    var_blocks = [(int(a, 16), int(b, 16), inst)
                  for a, b, inst in re.findall(r'^  \$([0-9A-F]+)-\$([0-9A-F]+)\s+\d+\s+#\d+\s+(\(top\)|[A-Z][A-Z0-9_.\[\]]*)$', text, re.M)]
    methods, dats = [], []
    for block in text.split('\n--- #')[1:]:
        src = block.split('---', 1)[0].strip().split(' ', 1)[1]
        for name, addr in re.findall(r'^  ([A-Z_][A-Z0-9_]*)\s+\+\$[0-9A-F]+\s+\$([0-9A-F]+)$', block.split('\n  DAT')[0], re.M):
            methods.append((int(addr, 16), src, name))
        for kind, name, addr in re.findall(r'^  (LONG|WORD|BYTE)\s+(\S+)\s+\+\$[0-9A-F]+\s+\$([0-9A-F]+)$', block, re.M):
            dats.append((int(addr, 16), src, kind + ' ' + name))
    suite_stack = re.search(r'^  LONG\s+SUITE_STACK\s+\+\$([0-9A-F]+)', text, re.M)
    return images, var_blocks, sorted(methods), sorted(dats), int(suite_stack.group(1), 16) if suite_stack else None


def classify(off, images, var_blocks, methods, dats):
    if off < 0:
        return 'LOW', 'below the program (interpreter / loader area)'
    for a, b, inst in var_blocks:
        if a <= off <= b:
            return 'VAR', 'VAR of ' + inst
    for a, b, src in images:
        if a <= off <= b:
            first_code = min((m for m in methods if a <= m[0] <= b), default=None)
            if first_code and off >= first_code[0]:
                m = max(m for m in methods if a <= m[0] <= off)
                return 'CODE', '%s %s +%d' % (src, m[2], off - m[0])
            d = [x for x in dats if a <= x[0] <= off]
            if d:
                x = max(d)
                return 'DAT', '%s %s +%d' % (src, x[2], off - x[0])
            return 'TABLE', src + ' method/object table'
    return 'ABOVE', 'above the image (cog 0 stack)'


def main():
    log, mapf = sys.argv[1], sys.argv[2]
    images, var_blocks, methods, dats, suite_off = parse_map(mapf)
    lines = open(log, errors='replace').read().splitlines()
    inits = [re.search(r'Cog1  INIT \$([0-9A-F_]+) \$([0-9A-F_]+)', l) for l in lines]
    inits = [m for m in inits if m]
    if not inits or suite_off is None:
        sys.exit('cannot recover the hub base: no Cog1 INIT line or no SUITE_STACK in the map')
    base = int(inits[0].group(2).replace('_', ''), 16) - suite_off
    print('runtime hub base of the top object: $%05X' % base)
    rows = []
    for l in lines:
        m = re.search(r'IMGDIFF \$([0-9A-F_]+) n=(\d+) old=\$([0-9A-F_]+) \$([0-9A-F_]+) new=\$([0-9A-F_]+) \$([0-9A-F_]+)((?: \$[0-9A-F_]+)*)', l)
        if not m:
            continue
        hub = int(m.group(1).replace('_', ''), 16)
        kind, where = classify(hub - base, images, var_blocks, methods, dats)
        more = m.group(7).replace('$', '').strip()          # new longs 3 and 4, when the observer printed them
        rows.append((kind, hub, int(m.group(2)), where, m.group(3), m.group(4), m.group(5), (m.group(6) + ' ' + more).strip()))
    order = {'CODE': 0, 'LOW': 1, 'TABLE': 2, 'ABOVE': 3, 'VAR': 4, 'DAT': 5}
    for r in sorted(rows, key=lambda r: (order[r[0]], r[1])):
        print('%-5s $%05X n=%-5d %-60s old=%s %s new=%s %s' % r)
    counts = {}
    for r in rows:
        counts[r[0]] = counts.get(r[0], 0) + 1
    print('runs by kind:', counts)


if __name__ == '__main__':
    main()
