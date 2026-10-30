#!/usr/bin/env python3
"""Diff a hub dump taken at run time against the .bin it was loaded from.

WHAT IT ANSWERS
---------------
Which bytes of the program in hub are no longer what the compiler wrote, and what each one
is: which object image, whether it is CODE (the method table at the head of an image, or a
method's bytecode, inline strings and inline PASM included) or DAT (named by the DAT symbol
it falls in), or VAR or stack, which the .bin carries no reference for. Code bytes never
change at run time, so a code difference is the headline: something wrote memory it does not
own.

WHERE THE PROGRAM SITS
----------------------
The .bin is the image the loader received; the program's object images start at the map's
"Hub base" FILE OFFSET in it. Where they sit in hub at run time is a separate fact, and this
tool does not take it from the map: the dump's notes carry @suite_stack as the running program
computed it (NOTE_ANCHOR_DAT), so the run-time base is that minus SUITE_STACK's map address.
When the two disagree, the run-time one is used and the disagreement is reported. Below the
run-time base sits what the loader left (the interpreter and its setup); it is compared with the
same offsets of the .bin and reported apart, because nothing establishes that the loader leaves
those bytes as the file has them.

Image layout, as the map shows it: each image is its method table, then its DAT, then its
methods' bytecode. The table runs to the lowest DAT or method offset, DAT to the lowest method
offset, code to the image's end.

Run:  python3 tools/hub_diff.py --bin X.bin --map X.map --transcript T.log
      python3 tools/hub_diff.py --bin X.bin --map X.map --hub hub.bin --base 0x1888
      add --all to list every differing byte, --json for machine-readable output
"""

import argparse
import bisect
import json
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rec_extract  # noqa: E402

RE_HUB_BASE = re.compile(r"^\s*Hub base\s+\$([0-9A-Fa-f]+)")
RE_CODE_BYTES = re.compile(r"^\s*Code/DAT bytes\s+(\d+)")
RE_RANGE = re.compile(r"^\s*\$([0-9A-Fa-f]+)-\$([0-9A-Fa-f]+)\s+(\d+)\s+#(\d+)\s+(\S+)(?:\s+(.*))?$")
RE_SECTION = re.compile(r"^--- #(\d+) (\S+) ---")
RE_METHOD = re.compile(r"^\s{2}(\S+)\s+\+\$([0-9A-Fa-f]+)\s+\$([0-9A-Fa-f]+)\s*$")
RE_DAT = re.compile(r"^\s{2}(BYTE|WORD|LONG)\s+(\S+)\s+\+\$([0-9A-Fa-f]+)\s+\$([0-9A-Fa-f]+)\s*$")


class MapError(Exception):
    pass


class Image(object):
    def __init__(self, number, start, end, source):
        self.number = number
        self.start = start                      # map address of the first byte
        self.end = end                          # map address of the last byte
        self.source = source
        self.methods = []                       # [(offset, name)]
        self.dat = []                           # [(offset, name, type)]

    def finish(self):
        self.methods.sort()
        self.dat.sort()
        firsts = [o for o, _ in self.methods] + [o for o, _, _ in self.dat]
        self.table_end = min(firsts) if firsts else self.end - self.start + 1
        self.code_start = (min(o for o, _ in self.methods) if self.methods
                           else self.end - self.start + 1)
        self._m_off = [o for o, _ in self.methods]
        self._d_off = [o for o, _, _ in self.dat]

    def classify(self, offset):
        """(region, symbol, offset into symbol) for an offset into this image."""
        if offset < self.table_end:
            return "code", "(method table)", offset
        if offset >= self.code_start:
            k = bisect.bisect_right(self._m_off, offset) - 1
            moff, name = self.methods[k]
            return "code", name, offset - moff
        k = bisect.bisect_right(self._d_off, offset) - 1
        if k < 0:
            return "dat", "(unnamed DAT)", offset - self.table_end
        doff, name, kind = self.dat[k]
        return "dat", "%s %s" % (kind, name), offset - doff


class BuildMap(object):
    """The parts of a pnut-ts .map this tool needs."""

    def __init__(self, path):
        self.path = path
        self.hub_base = None
        self.code_bytes = None
        self.images = {}
        self.var_blocks = []                    # [(start, end, image, instance)]
        section = None
        current = None
        sub = None
        with open(path, "r", errors="replace") as handle:
            for line in handle:
                line = line.rstrip("\n")
                m = RE_HUB_BASE.match(line)
                if m:
                    self.hub_base = int(m.group(1), 16)
                    continue
                m = RE_CODE_BYTES.match(line)
                if m:
                    self.code_bytes = int(m.group(1))
                    continue
                if line.strip() == "Images":
                    section = "images"
                    continue
                if line.strip() == "VAR blocks":
                    section = "var"
                    continue
                m = RE_SECTION.match(line)
                if m:
                    section = "detail"
                    current = self.images.get(int(m.group(1)))
                    sub = None
                    continue
                if line.startswith("==="):
                    section = None if "MEMORY LAYOUT" not in line else section
                    continue
                if section in ("images", "var"):
                    m = RE_RANGE.match(line)
                    if not m:
                        continue
                    start, end, num = int(m.group(1), 16), int(m.group(2), 16), int(m.group(4))
                    if section == "images":
                        self.images[num] = Image(num, start, end, m.group(5))
                    else:
                        self.var_blocks.append((start, end, num, m.group(5)))
                    continue
                if section == "detail" and current is not None:
                    stripped = line.strip()
                    if stripped in ("Methods", "DAT", "PASM labels", "Inline PASM", "Child slots"):
                        sub = stripped
                        continue
                    if sub == "Methods":
                        m = RE_METHOD.match(line)
                        if m and m.group(1) != "Name":
                            current.methods.append((int(m.group(2), 16), m.group(1)))
                    elif sub == "DAT":
                        m = RE_DAT.match(line)
                        if m:
                            current.dat.append((int(m.group(3), 16), m.group(2), m.group(1)))
        if self.hub_base is None or not self.images:
            raise MapError("%s: no hub base or no image table" % path)
        for image in self.images.values():
            image.finish()
        self.image_end = max(i.end for i in self.images.values()) + 1
        self.var_end = max([e + 1 for _, e, _, _ in self.var_blocks] or [self.image_end])

    def symbol(self, image_number, name):
        image = self.images[image_number]
        for off, sym, _ in image.dat:
            if sym == name:
                return image.start + off
        raise MapError("image #%d has no DAT symbol %s" % (image_number, name))

    def where(self, addr):
        """Classify a MAP address: (image or None, region, symbol, offset)."""
        for image in self.images.values():
            if image.start <= addr <= image.end:
                region, sym, off = image.classify(addr - image.start)
                return image, region, sym, off
        for start, end, num, inst in self.var_blocks:
            if start <= addr <= end:
                return self.images.get(num), "var", "VAR %s" % inst, addr - start
        if addr < self.image_end:
            return None, "pad", "(between images)", 0
        return None, "stack", "(cog 0 stack / free hub)", addr - self.var_end


class Diff(object):
    def __init__(self, hub_addr, map_addr, region, image, symbol, offset, want, got):
        self.hub_addr = hub_addr
        self.map_addr = map_addr
        self.region = region
        self.image = image
        self.symbol = symbol
        self.offset = offset
        self.want = want
        self.got = got

    def as_dict(self):
        return {"hub": "$%05X" % self.hub_addr,
                "map": None if self.map_addr is None else "$%05X" % self.map_addr,
                "region": self.region,
                "image": None if self.image is None else "#%d %s" % (self.image.number,
                                                                     self.image.source),
                "symbol": self.symbol, "offset": self.offset,
                "bin": "%02X" % self.want, "hub_byte": "%02X" % self.got}


def compare(binary, build_map, hub, base, known=None):
    """Every differing byte between `hub` (from $00000) and the program in `binary`.

    `base` is the run-time hub address of map address 0. Returns (diffs, counts), where
    counts[(region, image number)] = [bytes compared, bytes differing].
    """
    diffs = []
    counts = {}
    file_base = build_map.hub_base
    prefix_len = min(base, len(hub), len(binary))

    def tally(key, differ):
        slot = counts.setdefault(key, [0, 0])
        slot[0] += 1
        if differ:
            slot[1] += 1

    for addr in range(prefix_len):
        if known is not None and not known[addr]:
            continue
        differ = hub[addr] != binary[addr]
        tally(("loader", None), differ)
        if differ:
            diffs.append(Diff(addr, None, "loader", None, "(below the program)", addr,
                              binary[addr], hub[addr]))

    for map_addr in range(build_map.image_end):
        hub_addr = base + map_addr
        file_off = file_base + map_addr
        if hub_addr >= len(hub) or file_off >= len(binary):
            break
        if known is not None and not known[hub_addr]:
            continue
        image, region, sym, off = build_map.where(map_addr)
        differ = hub[hub_addr] != binary[file_off]
        tally((region, image.number if image else None), differ)
        if differ:
            diffs.append(Diff(hub_addr, map_addr, region, image, sym, off,
                              binary[file_off], hub[hub_addr]))
    return diffs, counts


def runtime_base(build_map, notes, anchor_image=1, anchor_symbol="SUITE_STACK"):
    """The run-time base from the dump's @suite_stack, or None when the notes lack it."""
    if not notes:
        return None
    runtime = notes[rec_extract.NOTE_ANCHOR_DAT]
    if not runtime:
        return None
    return runtime - build_map.symbol(anchor_image, anchor_symbol)


def report(diffs, counts, build_map, base, notes, show_all, stream=None):
    stream = stream or sys.stdout
    print("map       %s" % build_map.path, file=stream)
    print("          map hub base $%05X (the image's FILE offset in the .bin); "
          "run-time base used $%05X" % (build_map.hub_base, base), file=stream)
    if base != build_map.hub_base:
        print("  NOTE    the program runs at $%05X, not at the map's hub base $%05X; every "
              "hub address below is run-time" % (base, build_map.hub_base), file=stream)
    if notes:
        stk = notes[rec_extract.NOTE_ANCHOR_STK]
        var_end = base + build_map.var_end
        print("          VAR ends at $%05X; go()'s frame on cog 0's stack is at $%05X%s"
              % (var_end, stk, "" if stk >= var_end else "  ** BELOW VAR END: base is wrong **"),
              file=stream)

    print("", file=stream)
    print("  %-8s %-34s %10s %10s" % ("region", "image", "compared", "DIFFER"), file=stream)
    for (region, num), (seen, bad) in sorted(counts.items(), key=lambda kv: (kv[0][1] or 0, kv[0][0])):
        name = "-" if num is None else "#%d %s" % (num, build_map.images[num].source)
        print("  %-8s %-34s %10d %10d" % (region, name, seen, bad), file=stream)

    code = [d for d in diffs if d.region == "code"]
    print("", file=stream)
    if code:
        print("CODE BYTES THAT CHANGED: %d -- the program's own instructions or method "
              "tables were written at run time" % len(code), file=stream)
        for d in code if show_all else code[:200]:
            print("  hub $%05X  map $%05X  #%d %-22s +$%04X  bin %02X  hub %02X"
                  % (d.hub_addr, d.map_addr, d.image.number, d.symbol, d.offset, d.want, d.got),
                  file=stream)
        if not show_all and len(code) > 200:
            print("  ... %d more (--all)" % (len(code) - 200), file=stream)
    else:
        print("code bytes that changed: none", file=stream)

    print("", file=stream)
    by_sym = {}
    for d in diffs:
        if d.region == "dat":
            by_sym.setdefault((d.image.number, d.symbol), []).append(d)
    print("DAT bytes that changed, by symbol (run-time state; expected for variables):",
          file=stream)
    for (num, sym), items in sorted(by_sym.items(), key=lambda kv: kv[1][0].map_addr):
        first = items[0]
        print("  #%d %-34s %6d byte(s), first at +$%04X (hub $%05X)"
              % (num, sym, len(items), first.offset, first.hub_addr), file=stream)
        if show_all:
            for d in items:
                print("      +$%04X  bin %02X  hub %02X" % (d.offset, d.want, d.got), file=stream)
    loader = [d for d in diffs if d.region == "loader"]
    if loader:
        print("", file=stream)
        print("below the program: %d byte(s) differ from the .bin's same offsets (no "
              "reference is established for these)" % len(loader), file=stream)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Diff a run-time hub dump against its .bin.")
    parser.add_argument("--bin", required=True, help="the .bin that was loaded")
    parser.add_argument("--map", required=True, help="that build's .map (pnut-ts -m)")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--transcript", help="transcript holding the REC META and REC HUB blocks")
    src.add_argument("--hub", help="a raw hub image from $00000 (rec_extract -o writes one)")
    parser.add_argument("--base", type=lambda s: int(s, 0),
                        help="run-time hub base, when the dump carries no notes")
    parser.add_argument("--all", action="store_true", dest="show_all",
                        help="list every differing byte")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    build_map = BuildMap(args.map)
    with open(args.bin, "rb") as handle:
        binary = handle.read()

    notes = None
    known = None
    if args.transcript:
        dumps = rec_extract.load(args.transcript)
        hub_dump = dumps.get(rec_extract.HEAD_HUB)
        if hub_dump is None:
            print("  REFUSED: no '** %s:' block in %s" % (rec_extract.HEAD_HUB, args.transcript),
                  file=sys.stderr)
            return 2
        meta = dumps.get(rec_extract.HEAD_META)
        if meta is not None and len(meta.data) >= rec_extract.NOTE_LONGS * 4:
            notes = list(struct.unpack_from("<%dI" % rec_extract.NOTE_LONGS, bytes(meta.data), 0))
            if notes[rec_extract.NOTE_MAGIC] != rec_extract.REC_MAGIC:
                notes = None
            else:
                hub_dump.finish(notes[rec_extract.NOTE_HUB_BYTES])
        hub = bytes(hub_dump.data)
        known = hub_dump.known
        holes = hub_dump.holes()
        if holes:
            print("  NOTE: REC HUB has holes, not compared: %s"
                  % ", ".join("$%05X+%d" % h for h in holes[:8]), file=sys.stderr)
    else:
        with open(args.hub, "rb") as handle:
            hub = handle.read()

    base = args.base
    derived = runtime_base(build_map, notes)
    if base is None:
        base = derived
    if base is None:
        base = build_map.hub_base
        print("  NOTE: no run-time anchor and no --base; assuming the map's hub base $%05X"
              % base, file=sys.stderr)
    elif derived is not None and derived != base:
        print("  NOTE: --base $%05X disagrees with the dump's anchor, which puts it at $%05X"
              % (base, derived), file=sys.stderr)

    diffs, counts = compare(binary, build_map, hub, base, known)
    if args.json:
        print(json.dumps({"base": base, "map_hub_base": build_map.hub_base,
                          "counts": {"%s %s" % k: v for k, v in counts.items()},
                          "diffs": [d.as_dict() for d in diffs]}, indent=2))
    else:
        report(diffs, counts, build_map, base, notes, args.show_all)
    return 1 if any(d.region == "code" for d in diffs) else 0


if __name__ == "__main__":
    sys.exit(main())
