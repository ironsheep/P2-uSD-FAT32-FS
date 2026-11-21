#!/usr/bin/env python3
"""gen_card_vectors.py -- the CID vectors of the card-table write gate, read once and handed to both sides.

    gen_card_vectors.py            print the DAT block for RT_apparatus_helpers.spin2 (paste it between its markers)
    gen_card_vectors.py --check    exit 0 when the block in RT_apparatus_helpers.spin2 is the one the vector file generates

The vectors live in src/regression-tests/apparatus/card_gate_vectors.txt (its header gives the line formats). Each carries
the answer the gate must give: PERMIT, or REFUSE with the refusal word (REFUSE:near-miss). Spin2 cannot read a text file,
so the apparatus holds a generated copy of them, with the refusal words in card_gate.WORDS order; tools/test_card_gate.py
holds the copy to the file and runs the same vectors through card_gate.verdict() for the project's table and
card_gate.verdict_bytes() for a scratch table. This script writes no file: its output is pasted into the apparatus.
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import catalog_generate as cg  # noqa: E402
import card_gate  # noqa: E402

ROOT = os.path.dirname(HERE)
VECTORS_PATH = os.path.join(ROOT, "src", "regression-tests", "apparatus", "card_gate_vectors.txt")
APPARATUS_PATH = os.path.join(ROOT, "src", "regression-tests", "apparatus", "RT_apparatus_helpers.spin2")
BEGIN = "' BEGIN GENERATED card_gate_vectors.txt"
END = "' END GENERATED card_gate_vectors.txt"
VEC_BYTES = 18          # table index, expected answer, 16 CID bytes
REAL = 0xFF             # the table index of the project's own table
REFUSE, PERMIT = 1, 0   # the expected neverFormat() answer
WORDS = card_gate.WORDS # the refusal words; a vector's answer byte is 0 for PERMIT, else 1 + the word's index here


class VectorsRefused(Exception):
    """The vector file is malformed."""


def _byte(token, where):
    if not re.fullmatch(r"\$[0-9A-Fa-f]{2}", token):
        raise VectorsRefused("%s: %r is not a $hh byte" % (where, token))
    return int(token[1:], 16)


def answer(token, where):
    """(expect, word) from a vector's answer token: PERMIT, or REFUSE:<word> with a word of WORDS."""
    if token == "PERMIT":
        return PERMIT, ""
    if token.startswith("REFUSE:") and token[len("REFUSE:"):] in WORDS:
        return REFUSE, token[len("REFUSE:"):]
    raise VectorsRefused("%s: %r is not PERMIT or REFUSE:<word> with a word of %s" % (where, token, ", ".join(WORDS)))


def answer_byte(word):
    """The answer byte of the generated block: 0 for a permit, else 1 + the word's index in WORDS."""
    return WORDS.index(word) + 1 if word else 0


def load(path=VECTORS_PATH):
    """(tables, vectors). tables: [(name, bytes)] in file order. vectors: [(name, expect, table index or REAL, 16 CID bytes,
    word)], word "" for a permit."""
    tables, index, blobs, vectors, names = [], {}, {}, [], set()
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    for number, raw in enumerate(lines, 1):
        text = raw.split("#", 1)[0].split()
        if not text:
            continue
        where = "%s:%d" % (os.path.basename(path), number)
        kind, args = text[0], text[1:]
        if kind == "table" and len(args) == 1:
            if args[0] in index or args[0] == "real":
                raise VectorsRefused("%s: table %s declared twice" % (where, args[0]))
            index[args[0]] = len(index)
            blobs[args[0]] = bytearray()
        elif kind == "row" and len(args) == 18 and args[0] in blobs:
            row = [_byte(t, where) for t in args[1:16]]
            row.append((cg.crc7(row) << 1) | 1 if args[16] == "crc" else _byte(args[16], where))
            blobs[args[0]].extend(row)
            blobs[args[0]].extend([0] * (cg.CARD_RECORD_BYTES - cg.CARD_CID_BYTES - 1))
            blobs[args[0]].append(_byte(args[17], where))
        elif kind == "trim" and len(args) == 2 and args[0] in blobs and args[1].isdigit():
            del blobs[args[0]][len(blobs[args[0]]) - int(args[1]):]
        elif kind == "pad" and len(args) == 2 and args[0] in blobs and args[1].isdigit():
            blobs[args[0]].extend([0] * int(args[1]))
        elif kind == "vec" and len(args) == 19 and (args[2] == "real" or args[2] in index):
            if args[0] in names or not re.fullmatch(r"[A-Za-z0-9_]+", args[0]):
                raise VectorsRefused("%s: vector name %r repeats or is not letters, digits and underscores" % (where, args[0]))
            names.add(args[0])
            expect, word = answer(args[1], where)
            cid = [_byte(t, where) for t in args[3:18]]
            cid.append((cg.crc7(cid) << 1) | 1 if args[18] == "crc" else _byte(args[18], where))
            vectors.append((args[0], expect, REAL if args[2] == "real" else index[args[2]], cid, word))
        else:
            raise VectorsRefused("%s: not a line this file holds: %r" % (where, raw))
    tables = [(name, bytes(blobs[name])) for name in sorted(index, key=index.get)]
    if not vectors:
        raise VectorsRefused("%s: no vectors" % path)
    return tables, vectors


def hexes(values):
    return ", ".join("$%02X" % v for v in values)


def block(path=VECTORS_PATH):
    """The generated text, BEGIN line to END line, one trailing newline."""
    tables, vectors = load(path)
    out = [BEGIN + " by tools/gen_card_vectors.py: do not edit; change the file and generate again",
           "' The scratch tables the vectors name (records of %d bytes: %d CID, %d answers, the never-format byte)"
           % (cg.CARD_RECORD_BYTES, cg.CARD_CID_BYTES, cg.CARD_RECORD_BYTES - cg.CARD_CID_BYTES - 1),
           "' then each table's offset and size (two bytes each, low first), then the vectors, then their names, then the",
           "' refusal words. A vector is 18 bytes: its table (%d: the project's own), the answer the gate must give (0 permit;" % REAL,
           "' otherwise refuse, with the word numbered from 1 in the order of vecWordFirst), and the 16 CID bytes."]
    first = True
    offsets = []
    position = 0
    for name, blob in tables:
        offsets.append((position, len(blob)))
        out.append("    %s' table %s, %d bytes" % ("vecTabData      " if first else "                    ", name, len(blob)))
        first = False
        for at in range(0, len(blob), cg.CARD_RECORD_BYTES):
            out.append("                    BYTE    %s" % hexes(blob[at:at + cg.CARD_RECORD_BYTES]))
        position += len(blob)
    if first:
        out.append("    vecTabData")
    out.append("    vecTabDir       BYTE    %s" % hexes([b for off, size in offsets for b in (off & 255, off >> 8, size & 255, size >> 8)]))
    for number, (name, expect, table, cid, word) in enumerate(vectors):
        label = "    vecFirst        " if number == 0 else "                    "
        out.append("%sBYTE    %d, %d, %s    ' %s %s" % (label, table, answer_byte(word), hexes(cid), name, word or "permit"))
    out.append("    vecEnd")
    for number, (name, expect, table, cid, word) in enumerate(vectors):
        label = "    vecNameFirst    " if number == 0 else "                    "
        out.append('%sBYTE    "%s", 0' % (label, name))
    out.append("    vecNameEnd")
    for number, word in enumerate(WORDS):
        label = "    vecWordFirst    " if number == 0 else "                    "
        out.append('%sBYTE    "%s", 0    \' %d' % (label, word, number + 1))
    out.append("    vecWordEnd")
    out.append(END)
    return "\n".join(out) + "\n"


def block_in(path=APPARATUS_PATH):
    """The generated block as it stands in the apparatus source, or None when the markers are not there once each."""
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    m = re.search(r"^" + re.escape(BEGIN) + r".*?^" + re.escape(END) + r"\n", text, re.S | re.M)
    if not m or text.count(BEGIN) != 1 or text.count(END) != 1:
        return None
    return m.group(0)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--check"]:
        have = block_in()
        if have is None:
            print("gen_card_vectors: no generated block in %s" % APPARATUS_PATH)
            return 1
        if have != block():
            print("gen_card_vectors: the block in %s is not the one card_gate_vectors.txt generates" % APPARATUS_PATH)
            return 1
        print("gen_card_vectors: the apparatus copy is current")
        return 0
    if argv:
        print(__doc__)
        return 64
    sys.stdout.write(block())
    return 0


if __name__ == "__main__":
    sys.exit(main())
