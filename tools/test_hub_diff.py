#!/usr/bin/env python3
"""Tests for hub_diff.py, against a build whose every byte and symbol is known.

The fixture is a two-image program in the pnut-ts .map shape (summary, image table, VAR
table, per-image Methods / DAT / Inline PASM / Child slots), a .bin that places it at the
map's hub base, and a hub image that places it somewhere else -- as the loader does -- with
bytes changed in a method's code, in a method table, in a DAT variable and below the program.

What is asserted: the run-time base comes from the dump's anchor, not the map; every changed
byte is found and named by image, region and symbol; code changes are the headline and set the
exit code; a hole in the dump is not compared; a raw hub image with --base gives the same answer.

Run:  python3 tools/test_hub_diff.py
"""

import io
import os
import shutil
import struct
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hub_diff  # noqa: E402
import rec_extract as rec  # noqa: E402

PASSED = []
FAILED = []

MAP_TEXT = """\
================================================================================
PNut-TS Memory Map: FAKE.spin2
Spin2_v41
================================================================================

=== SUMMARY ===

  Code/DAT bytes  256
  VAR bytes         8
  Total bytes     264
  Hub base        $00040

=== OBJECT TREE ===

  Instance  Image  Source       Overrides
  (top)     #1     FAKE.spin2   -
    LEAF    #2     LEAF.spin2   -

=== MEMORY LAYOUT ===

  Images
  Range           Size  Image  Source       Instances
  -------------  -----  -----  -----------  ---------
  $00000-$0007F    128  #1     FAKE.spin2   (top)
  $00080-$000FF    128  #2     LEAF.spin2   LEAF

  VAR blocks
  Range          Size  Image  Instance
  -------------  ----  -----  --------
  $00100-$00103     4  #1     (top)
  $00104-$00107     4  #2     LEAF

=== OBJECT DETAILS ===

--- #1 FAKE.spin2 ---

  Methods
  Name  Offset   Address
  ----  -------  -------
  GO    +$00050  $00050
  RUN   +$00068  $00068

  DAT
  Type  Name         Offset   Address
  ----  -----------  -------  -------
  LONG  SUITE_STACK  +$00010  $00010
  LONG  SUITE_DONE   +$00040  $00040

  Child slots
  Slot  Name  Image  VAR
  ----  ----  -----  -------
  0     LEAF  #2     +$00004

--- #2 LEAF.spin2 ---

  Methods
  Name  Offset   Address
  ----  -------  -------
  FOO   +$00040  $000C0

  DAT
  Type  Name  Offset   Address
  ----  ----  -------  -------
  BYTE  BUF   +$00008  $00088

  Inline PASM
  Name     Cog   Offset   Address
  -------  ----  -------  -------
  LOOP'01  $002  +$00060  $000E0

=== ADDRESS INDEX ===

  Address  Type    Owner  Name
  $00000   IMAGE   #1     (start)
"""

RUN_BASE = 0x20                                 # where the loader really put it
MAP_BASE = 0x40


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
    else:
        FAILED.append((name, detail))


def build_fixture():
    binary = bytes((i * 37 + 11) & 0xFF for i in range(MAP_BASE + 0x100))
    hub = bytearray(RUN_BASE + 0x108 + 0x40)
    hub[0:RUN_BASE] = binary[0:RUN_BASE]
    hub[RUN_BASE:RUN_BASE + 0x100] = binary[MAP_BASE:MAP_BASE + 0x100]
    changes = {
        RUN_BASE + 0x80 + 0x43: "code FOO +3",
        RUN_BASE + 0x04: "method table #1 +4",
        RUN_BASE + 0x41: "DAT SUITE_DONE +1",
        0x05: "below the program",
    }
    for addr in changes:
        hub[addr] ^= 0xA5
    return binary, bytes(hub), changes


def notes_block(hub_len):
    notes = [0] * rec.NOTE_LONGS
    notes[rec.NOTE_MAGIC] = rec.REC_MAGIC
    notes[rec.NOTE_SELF] = 0x3_7F80
    notes[rec.NOTE_HUB_BYTES] = hub_len
    notes[rec.NOTE_ANCHOR_DAT] = RUN_BASE + 0x10          # @SUITE_STACK at run time
    notes[rec.NOTE_ANCHOR_STK] = RUN_BASE + 0x108 + 0x10  # above VAR's end
    return struct.pack("<%dI" % rec.NOTE_LONGS, *notes)


def _run(tmp):
    map_path = os.path.join(tmp, "fake.map")
    with open(map_path, "w") as handle:
        handle.write(MAP_TEXT)
    build_map = hub_diff.BuildMap(map_path)
    check("the map's hub base, image table and VAR table are read",
          build_map.hub_base == MAP_BASE and sorted(build_map.images) == [1, 2]
          and len(build_map.var_blocks) == 2 and build_map.var_end == 0x108)
    image = build_map.images[2]
    check("an image's methods and DAT symbols are read, and inline PASM is not taken for "
          "a method", image.methods == [(0x40, "FOO")] and image.dat == [(0x08, "BUF", "BYTE")],
          str((image.methods, image.dat)))
    check("the method table runs to the first DAT symbol",
          build_map.where(0x80 + 0x07)[1:3] == ("code", "(method table)"))
    check("DAT is named by the symbol it falls in",
          build_map.where(0x80 + 0x09)[1:4] == ("dat", "BYTE BUF", 1))
    check("code is named by the method it falls in",
          build_map.where(0x80 + 0x7F)[1:4] == ("code", "FOO", 0x3F))
    check("past the images is VAR, then the stack",
          build_map.where(0x105)[1] == "var" and build_map.where(0x110)[1] == "stack")

    binary, hub, changes = build_fixture()
    bin_path = os.path.join(tmp, "fake.bin")
    with open(bin_path, "wb") as handle:
        handle.write(binary)

    notes = list(struct.unpack("<%dI" % rec.NOTE_LONGS, notes_block(len(hub))))
    base = hub_diff.runtime_base(build_map, notes)
    check("the run-time base comes from the dump's @suite_stack, not the map",
          base == RUN_BASE, "$%X" % (base or 0))

    diffs, counts = hub_diff.compare(binary, build_map, hub, base)
    found = {d.hub_addr: d for d in diffs}
    check("every changed byte is found, and nothing else",
          sorted(found) == sorted(changes), str(sorted("$%X" % a for a in found)))
    d = found.get(RUN_BASE + 0xC3)
    check("a changed code byte is named by image, method and offset",
          d is not None and (d.region, d.image.number, d.symbol, d.offset) == ("code", 2, "FOO", 3))
    d = found.get(RUN_BASE + 0x04)
    check("a changed method-table byte is code",
          d is not None and (d.region, d.symbol) == ("code", "(method table)"))
    d = found.get(RUN_BASE + 0x41)
    check("a changed DAT byte is named by its symbol",
          d is not None and (d.region, d.symbol, d.offset) == ("dat", "LONG SUITE_DONE", 1))
    d = found.get(0x05)
    check("a changed byte below the program is reported apart", d is not None and d.region == "loader")
    check("the counts tally what was compared and what differs",
          counts[("code", 2)] == [0x40 + 8, 1] and counts[("loader", None)] == [RUN_BASE, 1],
          str(counts))

    # --- the command line, from a transcript --------------------------------
    path = os.path.join(tmp, "run.log")
    with open(path, "w") as handle:
        lines = rec.render_dump(rec.HEAD_META, notes_block(len(hub)))
        lines += rec.render_dump(rec.HEAD_HUB, hub)
        handle.writelines(line + "\n" for line in lines)
    text = io.StringIO()
    with redirect_stdout(text):
        code = hub_diff.main(["--bin", bin_path, "--map", map_path, "--transcript", path])
    out = text.getvalue()
    check("the command line exits 1 when a code byte changed", code == 1, out[-300:])
    check("its report leads with the changed code bytes",
          "CODE BYTES THAT CHANGED: 2" in out and "FOO" in out, out[-600:])
    check("its report says the program runs away from the map's hub base",
          "not at the map's hub base" in out, out[:400])

    # --- a hole in the dump is not compared -----------------------------------
    path = os.path.join(tmp, "holed.log")
    with open(path, "w") as handle:
        lines = rec.render_dump(rec.HEAD_META, notes_block(len(hub)))
        hub_lines = rec.render_dump(rec.HEAD_HUB, hub)
        del hub_lines[1 + (RUN_BASE + 0xC3) // 16]          # the row with the code change
        lines += hub_lines
        handle.writelines(line + "\n" for line in lines)
    text = io.StringIO()
    with redirect_stdout(text):
        code = hub_diff.main(["--bin", bin_path, "--map", map_path, "--transcript", path])
    check("a byte the transcript lost is not reported as changed",
          code == 1 and "CODE BYTES THAT CHANGED: 1" in text.getvalue(), text.getvalue()[-600:])

    # --- a raw hub image with --base gives the same answer ---------------------
    clean = bytearray(hub)
    for addr in (RUN_BASE + 0xC3, RUN_BASE + 0x04):
        clean[addr] ^= 0xA5
    raw = os.path.join(tmp, "hub.bin")
    with open(raw, "wb") as handle:
        handle.write(bytes(clean))
    text = io.StringIO()
    with redirect_stdout(text):
        code = hub_diff.main(["--bin", bin_path, "--map", map_path, "--hub", raw,
                              "--base", "0x20"])
    check("with no code change the command line exits 0 and says none",
          code == 0 and "code bytes that changed: none" in text.getvalue(), text.getvalue()[-400:])


def main():
    tmp = tempfile.mkdtemp(prefix="hubdiff-")
    try:
        _run(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for name in PASSED:
        print("  PASS  %s" % name)
    for name, why in FAILED:
        print("  FAIL  %s -- %s" % (name, why))
    print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
