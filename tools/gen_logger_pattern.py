#!/usr/bin/env python3
"""Generate RT_apparatus_logger.pattern (the drive-step table of the logger's apparatus probe)
and the probe's expected-record DAT, and check the table against the flash rule.

  python3 -I gen_logger_pattern.py generate <pattern-out> <dat-out>
  python3 -I gen_logger_pattern.py check <pattern>

The table: little-endian longs MAGIC, SEGMENTS, STEPS, then SEGMENTS longs (each segment's first
step), then the steps packed two to a byte, the even step in the low nibble. A step nibble is
bit 0 P59 (MOSI / flash DI), bit 1 P60 (SD CS / flash CLK), bit 2 P61 (SD SCK / flash CS),
bit 3 the flash status read's exemption.
"""

import os
import struct
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)

import log_decode as ld          # noqa: E402
import test_log_decode as tld    # noqa: E402

MAGIC = 0x3150_474C               # "LGP1" in hub byte order
B59, B60, B61, BEX = 1, 2, 4, 8
IDLE = B59 | B60 | B61
FLASH_RDSR = 0x05


def crc16(data):
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


def frame(index, arg, bad_arg=None):
    """The six bytes of a command frame; bad_arg replaces the argument after the CRC is made."""
    crc = (ld.crc7(ld.frame_bits(index, arg)) << 1) | 1
    sent = arg if bad_arg is None else bad_arg
    return [0x40 | index, (sent >> 24) & 0xFF, (sent >> 16) & 0xFF, (sent >> 8) & 0xFF,
            sent & 0xFF, crc], crc


BLOCK_SEQ = [0]


def block():
    """512 data bytes, every value 0..255 among them ($FC, $FD and $FE included), and their CRC16."""
    seq = BLOCK_SEQ[0]
    BLOCK_SEQ[0] += 1
    data = [(j * 7 + seq * 13 + 1) & 0xFF for j in range(512)]
    return data, crc16(data)


def bits_of(byte_list):
    out = []
    for byte in byte_list:
        for i in range(7, -1, -1):
            out.append((byte >> i) & 1)
    return out


class Builder(object):
    def __init__(self):
        self.steps = []
        self.cur = IDLE

    def put(self, step):
        self.steps.append(step)
        self.cur = step

    def clock_bits(self, bits):
        cs = self.cur & B60
        for b in bits:
            self.put(cs | (B59 if b else 0))            # SCK low, MOSI set
            self.put(B61 | cs | (B59 if b else 0))      # SCK high: the receiver takes the bit

    def transaction(self, low_bits, high_bytes=1):
        """high_bytes of $FF clocked with CS high, then CS low for low_bits, then CS high and
        MOSI back to 1: every transaction ends in the idle state."""
        assert self.cur == IDLE
        self.clock_bits(bits_of([0xFF] * high_bytes))
        self.put(B61 | (self.cur & B59))                # CS falls, SCK high
        self.clock_bits(low_bits)
        self.put(B61 | B60 | (self.cur & B59))          # CS rises, SCK high
        if self.cur != IDLE:
            self.put(IDLE)

    def runt(self):
        assert self.cur == IDLE
        self.put(B61 | B59)                             # CS falls, SCK high, no clock
        self.put(IDLE)                                  # CS rises

    def flash_status_read(self):
        """Mode 3: P61 low selects the flash, eight P60 rises carry $05 on P59, eight more
        clock the status out on P58 (sampled before each rise), then P61 high."""
        assert self.cur == IDLE
        self.put(B60 | B59)                             # P61 low, P60 high: no clock edge
        for b in bits_of([FLASH_RDSR]):
            self.put(BEX | (B59 if b else 0))           # P60 low, DI set
            self.put(BEX | B60 | (B59 if b else 0))     # P60 rise: the flash takes the bit
        for _ in range(8):
            self.put(BEX | B59)                         # P60 low: the flash shifts a bit out
            self.put(BEX | B60 | B59)                   # P60 rise, after the sample
        self.put(IDLE)                                  # P61 high, P60 unchanged


def cmd_long1(end, crc, flags, op):
    return (ld.T_CMD << 28) | (end << 24) | (crc << 16) | (flags << 8) | op


F_FRAMED, F_REALIGNED, F_DATA, F_PARTIAL, F_UNEXP = 1, 2, 4, 8, 16


def build():
    b = Builder()
    segs = []          # (first step, name)
    expect = {}        # segment number -> [(l1, l2, l3)]

    def seg(name):
        segs.append((len(b.steps), name))

    # 0: the flash's status register, before
    seg("flash status read, before")
    b.flash_status_read()

    # 1 (A1): CMD0
    seg("A1 CMD0")
    fr, crc = frame(0, 0)
    b.transaction(bits_of([0xFF] + fr + [0xFF, 0xFF]))
    expect[1] = [(cmd_long1(ld.END_NONE, crc, F_FRAMED, 0), 0, 0)]

    # 2 (A2): CMD24 $8000_0010, one block
    seg("A2 CMD24")
    arg2 = 0x8000_0010
    fr2, crc2 = frame(24, arg2)
    data, c16 = block()
    b.transaction(bits_of([0xFF] + fr2 + [0xFF, 0xFF, 0xFE] + data + [c16 >> 8, c16 & 0xFF, 0xFF, 0xFF]))
    expect[2] = [(cmd_long1(ld.END_SINGLE_DONE, crc2, F_FRAMED | F_DATA, 24), arg2, (c16 << 16) | 1)]

    # 3 (A3): CMD25 $8000_0100, five blocks, $FD
    seg("A3 CMD25 x5")
    arg3 = 0x8000_0100
    fr, crc = frame(25, arg3)
    body, crcs = [0xFF], []
    for _ in range(5):
        data, c16 = block()
        crcs.append(c16)
        body += [0xFC] + data + [c16 >> 8, c16 & 0xFF, 0xFF, 0xFF]
    b.transaction(bits_of([0xFF] + fr + body + [0xFD, 0xFF, 0xFF]))
    expect[3] = [(cmd_long1(ld.END_STOP_TRAN, crc, F_FRAMED | F_DATA, 25), arg3,
                  (ld.fold_crc16s(crcs) << 16) | 5)]

    # 4 (A4): A2's frame with argument bit 0 flipped after its CRC was made, one block
    seg("A4 CMD24 bad CRC7")
    arg4 = arg2 ^ 1
    fr, crc = frame(24, arg2, bad_arg=arg4)
    data, c16 = block()
    b.transaction(bits_of([0xFF] + fr + [0xFF, 0xFF, 0xFE] + data + [c16 >> 8, c16 & 0xFF, 0xFF, 0xFF]))
    expect[4] = [(cmd_long1(ld.END_SINGLE_DONE, crc2, F_FRAMED | F_DATA, 24), arg4, (c16 << 16) | 1)]

    # 5 (A5): CMD25 $8000_0200, two blocks, then CS rises 100 bytes into the third
    seg("A5 CMD25 cut by CS")
    arg5 = 0x8000_0200
    fr, crc = frame(25, arg5)
    body, crcs = [0xFF], []
    for _ in range(2):
        data, c16 = block()
        crcs.append(c16)
        body += [0xFC] + data + [c16 >> 8, c16 & 0xFF, 0xFF, 0xFF]
    data, _ = block()
    body += [0xFC] + data[:100]
    b.transaction(bits_of([0xFF] + fr + body))
    expect[5] = [(cmd_long1(ld.END_CS_RISE, crc, F_FRAMED | F_DATA | F_PARTIAL, 25), arg5,
                  (ld.fold_crc16s(crcs) << 16) | 2)]

    # 6 (A6): CMD32, CMD33, CMD38, each its own transaction. CMD38's frame is the first byte after
    # CS falls, with two idle bytes clocked while CS is high, as the driver sends its CMD13: the spec
    # aligns a command to the fall of CS, so no idle byte need come first inside the transaction.
    # The same step count as an idle byte inside it, so every later segment starts where it did.
    seg("A6 erase CMD32/33/38")
    expect[6] = []
    for index, arg in ((32, 0x8000_1000), (33, 0x8000_107F)):
        fr, crc = frame(index, arg)
        b.transaction(bits_of([0xFF] + fr + [0xFF, 0xFF]))
        expect[6].append((cmd_long1(ld.END_NONE, crc, F_FRAMED, index), arg, 0))
    fr, crc = frame(38, 0)
    b.transaction(bits_of(fr + [0xFF, 0xFF]), high_bytes=2)
    expect[6].append((cmd_long1(ld.END_NONE, crc, F_FRAMED, 38), 0, 0))

    # 7 (A7): CMD55, ACMD23 32, CMD25 $8000_2000 eight blocks, $FD
    seg("A7 CMD55 ACMD23 CMD25 x8")
    expect[7] = []
    fr, crc = frame(55, 0)
    b.transaction(bits_of([0xFF] + fr + [0xFF, 0xFF]))
    expect[7].append((cmd_long1(ld.END_NONE, crc, F_FRAMED, 55), 0, 0))
    fr, crc = frame(23, 32)
    b.transaction(bits_of([0xFF] + fr + [0xFF, 0xFF]))
    expect[7].append((cmd_long1(ld.END_NONE, crc, F_FRAMED, 64 + 23), 32, 0))
    arg7 = 0x8000_2000
    fr, crc = frame(25, arg7)
    body, crcs = [0xFF], []
    for _ in range(8):
        data, c16 = block()
        crcs.append(c16)
        body += [0xFC] + data + [c16 >> 8, c16 & 0xFF, 0xFF, 0xFF]
    b.transaction(bits_of([0xFF] + fr + body + [0xFD, 0xFF, 0xFF]))
    expect[7].append((cmd_long1(ld.END_STOP_TRAN, crc, F_FRAMED | F_DATA, 25), arg7,
                      (ld.fold_crc16s(crcs) << 16) | 8))

    # 8 (A9): four extra clocks ahead of a CMD17 frame inside one CS-low: realigned, n = 4
    seg("A9 CMD17 realigned")
    arg8 = 0x8000_3000
    fr, crc = frame(17, arg8)
    b.transaction(bits_of([0xFF]) + [1, 1, 1, 1] + bits_of(fr + [0xFF, 0xFF]))
    expect[8] = [(cmd_long1(ld.END_NONE, crc, F_FRAMED | F_REALIGNED, 17), arg8, 0)]

    # 9 (A10): CMD24 $8000_4000 with $3A where the token is awaited
    seg("A10 CMD24 unexpected byte")
    arg9 = 0x8000_4000
    fr, crc = frame(24, arg9)
    data, c16 = block()
    b.transaction(bits_of([0xFF] + fr + [0xFF, 0x3A, 0xFF, 0xFE] + data + [c16 >> 8, c16 & 0xFF, 0xFF, 0xFF]))
    expect[9] = [(cmd_long1(ld.END_SINGLE_DONE, crc, F_FRAMED | F_DATA | F_UNEXP, 24), arg9,
                  (c16 << 16) | 1)]

    # 10 (A11): $00 after $FF, a transmission bit of 0: one LOST record. Long 1: LOST, END_LOST,
    # no CRC byte, F_FRAMED, no op. Long 2: the last four raw bytes when the byte after the $00
    # shows the bad transmission bit: the previous segment's last idle byte, this transaction's
    # first byte, the $00 and that byte, oldest first. Long 3: LOST_AT_OP, n 0, 2 bytes received.
    seg("A11 LOST")
    b.transaction(bits_of([0xFF, 0x00, 0xFF, 0xFF]))
    expect[10] = [((ld.T_LOST << 28) | (ld.END_LOST << 24) | (F_FRAMED << 8) | 0x00,
                   0xFFFF_00FF, (ld.LOST_AT_OP << 16) | (0 << 8) | 2)]

    # 11: a fall and rise of CS with no clock: a runt, no record
    seg("runt")
    b.runt()
    expect[11] = []

    # 12: the flash's status register, after
    seg("flash status read, after")
    b.flash_status_read()

    assert b.cur == IDLE
    return b.steps, segs, expect


def pack(steps, segs):
    head = struct.pack("<3I", MAGIC, len(segs), len(steps))
    head += struct.pack("<%dI" % len(segs), *[s for s, _ in segs])
    body = bytearray((len(steps) + 1) // 2)
    for i, s in enumerate(steps):
        body[i >> 1] |= (s & 0xF) << (4 * (i & 1))
    return head + bytes(body)


def unpack(blob):
    magic, nseg, nsteps = struct.unpack_from("<3I", blob, 0)
    firsts = list(struct.unpack_from("<%dI" % nseg, blob, 12))
    off = 12 + 4 * nseg
    steps = [(blob[off + (i >> 1)] >> (4 * (i & 1))) & 0xF for i in range(nsteps)]
    if len(blob) != off + (nsteps + 1) // 2:
        raise SystemExit("table length %d, header says %d" % (len(blob), off + (nsteps + 1) // 2))
    return magic, firsts, steps


def check(path):
    blob = open(path, "rb").read()
    magic, firsts, steps = unpack(blob)
    problems = []
    if magic != MAGIC:
        problems.append("magic $%08X" % magic)
    # The L2 check of test_log_decode.py, over the whole table as the program drives it, from idle.
    tuples = [("idle", 1, 1, 1)]
    for s in steps:
        tuples.append(("flash_status_read" if s & BEX else "step",
                       (s >> 2) & 1, (s >> 1) & 1, s & 1))
    bad = tld.flash_rule_violations(tuples)
    if bad:
        problems.append("flash rule broken at steps %s" % [i - 1 for i in bad[:10]])
    # Each segment starts from idle and ends in it, so any order of whole segments keeps the rule.
    bounds = firsts + [len(steps)]
    for k in range(len(firsts)):
        lo, hi = bounds[k], bounds[k + 1]
        if hi <= lo or steps[hi - 1] != IDLE:
            problems.append("segment %d does not end in the idle state" % k)
        ex = [i for i in range(lo, hi) if steps[i] & BEX]
        if ex and k not in (0, len(firsts) - 1):
            problems.append("segment %d holds exempt steps" % k)
    # The exempt steps: only the two status reads, each sending $05 and then eight 1 bits.
    for k in (0, len(firsts) - 1):
        lo, hi = bounds[k], bounds[k + 1]
        prev, latched, lowrises = IDLE, [], 0
        for i in range(lo, hi):
            s = steps[i]
            if not (s & B61) and not (prev & B60) and (s & B60):
                latched.append(s & 1)
            prev = s
        if latched[:8] != [0, 0, 0, 0, 0, 1, 0, 1] or latched[8:] != [1] * 8 or len(latched) != 16:
            problems.append("segment %d clocks %s into the flash" % (k, latched))
    # No P60 rise while P61 is low anywhere outside the two reads: the flash takes no bit.
    prev = IDLE
    for k in range(1, len(firsts) - 1):
        for i in range(bounds[k], bounds[k + 1]):
            s = steps[i]
            if (not (s & B61) or not (prev & B61)) and ((s ^ prev) & B60):
                problems.append("SD segment %d moves P60 with P61 low at step %d" % (k, i))
            prev = s
    print("table %s: %d bytes, %d segments, %d steps" % (path, len(blob), len(firsts), len(steps)))
    for k in range(len(firsts)):
        print("  segment %2d: steps %6d..%6d" % (k, bounds[k], bounds[k + 1] - 1))
    if problems:
        for p in problems:
            print("  FAIL  " + p)
        return 1
    print("  PASS  the L2 flash-rule check (test_log_decode.flash_rule_violations) finds no step")
    print("  PASS  every segment ends in the idle state (P61, P60, P59 high)")
    print("  PASS  exempt steps only in the two status reads, each clocking $05 then eight 1 bits")
    print("  PASS  no SD segment moves P60 while P61 is low")
    return 0


def dat_text(expect):
    lines = []
    lines.append("' The records each SD segment must leave, generated with the table: segment k's")
    lines.append("' records are expRecs[expFirst[k] ..], expCount[k] of them, three longs each (longs")
    lines.append("' 1, 2 and 3 of the record; long 0, the counter, is not compared).")
    firsts, counts, idx = [], [], 0
    for k in range(1, 12):
        firsts.append(idx)
        counts.append(len(expect[k]))
        idx += len(expect[k])
    lines.append("    expFirst        BYTE    0, " + ", ".join(str(f) for f in firsts))
    lines.append("    expCount        BYTE    0, " + ", ".join(str(c) for c in counts))
    lines.append("                    ALIGNL")
    first = True
    for k in range(1, 12):
        for l1, l2, l3 in expect[k]:
            name = "expRecs" if first else ""
            first = False
            lines.append("    %-15s LONG    $%04X_%04X, $%04X_%04X, $%04X_%04X        ' segment %d"
                         % (name, l1 >> 16, l1 & 0xFFFF, l2 >> 16, l2 & 0xFFFF, l3 >> 16, l3 & 0xFFFF, k))
    return "\n".join(lines) + "\n"


def main(argv):
    if len(argv) >= 3 and argv[0] == "generate":
        steps, segs, expect = build()
        blob = pack(steps, segs)
        with open(argv[1], "wb") as fh:
            fh.write(blob)
        with open(argv[2], "w") as fh:
            fh.write(dat_text(expect))
            for k, (first, name) in enumerate(segs):
                fh.write("' segment %d at step %d: %s\n" % (k, first, name))
        return check(argv[1])
    if len(argv) == 2 and argv[0] == "check":
        return check(argv[1])
    if len(argv) == 3 and argv[0] == "mutate":
        # Write a copy with P60 flipped on the first SD step whose P61 is low, which check must fail.
        blob = bytearray(open(argv[1], "rb").read())
        magic, firsts, steps = unpack(bytes(blob))
        i = next(j for j in range(firsts[1], len(steps)) if not steps[j] & B61)
        off = 12 + 4 * len(firsts) + (i >> 1)
        blob[off] ^= B60 << (4 * (i & 1))
        open(argv[2], "wb").write(bytes(blob))
        print("flipped P60 at step %d" % i)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
