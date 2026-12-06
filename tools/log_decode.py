#!/usr/bin/env python3
"""Decode an SD-bus write-logger capture from a PNut-Term transcript: one line per command,
each frame's CRC7 checked, and the list of sectors the card was sent changes to.

WHAT THIS READS
---------------
A program built with the instrument's logging mode prints, once the logger is frozen:

    LOG CAPTURE seq=<n> clk=<clkfreq> proto=SD rx=.. data=.. clkpad=.. cs=.. rxmiso=.. depth=.. <words>
    LOG READING seq=<n> records=<n> overflow=<n> runts=<n> losts=<n> stage=<n> done=<0|1>
                frozen_by=<caller|watcher|end> epoch=<n>
    ** LOG META #$len:        the notes and the control block, 16 bytes a row
    ** LOG RECORDS #$len:     records * 16 bytes, 16 bytes a row

The rows are the format isp_bus_monitor prints and rec_extract.parse_dumps reads. Everything
that depends on the printed form is in read_log_blocks(); the rest of the tool sees a
Capture and nothing else.

THE RECORD (four little-endian longs)
-------------------------------------
    long 0         CT[31:0] at the frame's first byte
    long 1  31:28  type: 1 CMD, 2 NOTE, 3 LOST, 4 TIME, 5 MISO
            27:24  end: 0 NONE, 1 CS_RISE, 2 STOP_TRAN, 3 NEXT_CMD, 4 SINGLE_DONE, 5 FREEZE,
                   6 LOST
            23:16  the CRC byte as sent (CRC7 << 1 | end bit)
            15:8   flags (FLAG_* below)
            7:0    op: 0..63 a command, 64..127 an ACMD
    long 2         CMD: the argument as sent | NOTE: the tag | LOST: the last four raw bytes,
                   oldest in the top byte | TIME: the epoch of the records that follow it
    long 3  15:0   CMD: complete blocks
            31:16  CMD: the fold of the CRC16s the host sent with those blocks
                   LOST: 23:16 where the frame was lost (1 OP, 2 ARG, 3 CRC, 4 IDLE), 15:8 n (the
                   idle bits ahead of the frame's start bit), 7:0 the frame's bytes received

A LOST record's long 1 carries END_LOST (6) in [27:24], the CRC byte as received when its end bit
was 0 in [23:16], and the op (64 added after a CMD55, once the op byte was checked, else 0) in
[7:0]; no CMD record carries END_LOST. A TIME record is written just before the first record of a
new epoch: its long 0 is that record's CT, so its CT read with its epoch is that record's time.

THE CONTROL BLOCK
-----------------
LOG META is the 16 notes (64 bytes) then the 18-long control block, 136 bytes. Note 0 is the LOG1
magic, note 4 LOG_PROTOCOL, note 12 LOG_KEEP, note 14 the bytes of a record. The control block's
last long, at byte 132, is the layout word: [31:24] the tag $B2, [23:16] LOG_PROTOCOL, [15:0] the
bytes of a record. The tag names the control block's layout and the LOST layout above; a capture
whose tag is another is refused.

THE CRC7 AND THE LIST
---------------------
The CRC7 covers the 40 bits start bit, transmission bit, 6-bit index and 32-bit argument,
generator x^7 + x^3 + 1 (SD Physical Layer spec, text copy lines 9847-9860). A record is
believed only when its CRC7 and end bit check, it was framed, and it carries neither the
align-risk nor the block-length flag; anything else is listed SUSPECT. The CHANGED list says
"complete" only when the capture's overflow and LOST counts are both zero and every record
row arrived.

Run:  python3 tools/log_decode.py transcript.log
      python3 tools/log_decode.py transcript.log --changed-only
      python3 tools/log_decode.py transcript.log --byte-addressed --json

Exit: 0 clean | 1 a hole, an incomplete capture, no clock seen or a suspect entry | 2 refused
"""

import argparse
import json
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rec_extract  # noqa: E402

HEAD_META = "LOG META"
HEAD_RECORDS = "LOG RECORDS"
LOG_MAGIC = 0x3147_4F4C                         # "LOG1" in hub byte order
RECORD_BYTES = 16
NOTE_PROTOCOL, NOTE_KEEP, NOTE_REC_BYTES = 4, 12, 14    # the notes' longs the decoder reads
META_NOTE_LONGS = 16
META_CTL_LONGS = 18
META_BYTES = (META_NOTE_LONGS + META_CTL_LONGS) * 4
LAYOUT_OFFSET = (META_NOTE_LONGS + META_CTL_LONGS - 1) * 4
LAYOUT_TAG = 0xB2
PROTOCOL_SD = 1
KEEP_GROUPS = 16                                # LOG_KEEP bit g keeps opcodes 8g..8g+7

T_CMD, T_NOTE, T_LOST, T_TIME, T_MISO = 1, 2, 3, 4, 5
TYPE_NAMES = {T_CMD: "CMD", T_NOTE: "NOTE", T_LOST: "LOST", T_TIME: "TIME", T_MISO: "MISO"}

END_NONE, END_CS_RISE, END_STOP_TRAN, END_NEXT_CMD, END_SINGLE_DONE, END_FREEZE, END_LOST = range(7)
END_NAMES = {END_NONE: "NONE", END_CS_RISE: "CS_RISE", END_STOP_TRAN: "STOP_TRAN",
             END_NEXT_CMD: "NEXT_CMD", END_SINGLE_DONE: "SINGLE_DONE", END_FREEZE: "FREEZE",
             END_LOST: "LOST"}

FLAG_FRAMED = 1 << 0
FLAG_REALIGNED = 1 << 1
FLAG_DATA_CMD = 1 << 2
FLAG_PARTIAL = 1 << 3
FLAG_UNEXPECTED = 1 << 4
FLAG_BLOCKLEN = 1 << 5
FLAG_ALIGN_RISK = 1 << 6
FLAG_KEEP_DROPPED = 1 << 7
# (bit, word printed) for the flags a reader acts on; framed and data-cmd are the normal case.
FLAG_WORDS = ((FLAG_REALIGNED, "realigned"), (FLAG_PARTIAL, "partial"),
              (FLAG_UNEXPECTED, "unexpected"), (FLAG_BLOCKLEN, "blocklen?"),
              (FLAG_ALIGN_RISK, "align?"), (FLAG_KEEP_DROPPED, "dropped-before"))

LOST_AT_OP, LOST_AT_ARG, LOST_AT_CRC, LOST_AT_IDLE = 1, 2, 3, 4
LOST_NAMES = {LOST_AT_OP: "OP", LOST_AT_ARG: "ARG", LOST_AT_CRC: "CRC", LOST_AT_IDLE: "IDLE"}

CMD_NAMES = {0: "GO_IDLE_STATE", 1: "SEND_OP_COND", 6: "SWITCH_FUNC", 8: "SEND_IF_COND",
             9: "SEND_CSD", 10: "SEND_CID", 12: "STOP_TRANSMISSION", 13: "SEND_STATUS",
             16: "SET_BLOCKLEN", 17: "READ_SINGLE_BLOCK", 18: "READ_MULTIPLE_BLOCK",
             23: "SET_BLOCK_COUNT", 24: "WRITE_BLOCK", 25: "WRITE_MULTIPLE_BLOCK",
             27: "PROGRAM_CSD", 32: "ERASE_WR_BLK_START", 33: "ERASE_WR_BLK_END", 38: "ERASE",
             42: "LOCK_UNLOCK", 55: "APP_CMD", 56: "GEN_CMD", 58: "READ_OCR",
             59: "CRC_ON_OFF"}
ACMD_NAMES = {13: "SD_STATUS", 22: "SEND_NUM_WR_BLOCKS", 23: "SET_WR_BLK_ERASE_COUNT",
              41: "SD_SEND_OP_COND", 51: "SEND_SCR"}

ADDRESS_OPS = (24, 25, 32, 33)                  # commands whose argument is a sector
DATA_OPS = (24, 25, 27, 42, 56)                 # commands that carry data blocks to the card
# The opcodes whose records the changed list reads: CMD24, 25, 27, 32, 33, 38, 42, 56 and ACMD23
# (opcode 64 + 23). A LOG_KEEP that drops any of their groups leaves the list incomplete.
LIST_OPCODES = (24, 25, 27, 32, 33, 38, 42, 56, 64 + 23)
SECTOR_BYTES = 512


# --------------------------------------------------------------------------------------
# CRC7 and the CRC16 fold
# --------------------------------------------------------------------------------------

def crc7(bits40):
    """CRC7 of a 40-bit command or response, first bit most significant: the remainder of
    M(x) * x^7 divided by x^7 + x^3 + 1 (spec lines 9850-9855)."""
    crc = 0
    for i in range(39, -1, -1):
        feedback = ((crc >> 6) & 1) ^ ((bits40 >> i) & 1)
        crc = (crc << 1) & 0x7F
        if feedback:
            crc ^= 0x09
    return crc


def frame_bits(index, arg):
    """The 40 protected bits of a command frame: start bit 0, transmission bit 1, index, arg."""
    return ((0x40 | (index & 0x3F)) << 32) | (arg & 0xFFFF_FFFF)


def fold_crc16s(crcs):
    """The fold the logger keeps over a run of blocks: from 0, for each block's CRC16,
    fold = (fold rotated left 1 within 16 bits) XOR crc16."""
    fold = 0
    for value in crcs:
        fold = (((fold << 1) | (fold >> 15)) & 0xFFFF) ^ (value & 0xFFFF)
    return fold


# --------------------------------------------------------------------------------------
# The printed form (everything that depends on the instrument's text is here)
# --------------------------------------------------------------------------------------

RE_CAPTURE = re.compile(r"Cog(?P<cog>\d)\s+LOG CAPTURE\s+(?P<fields>.*?)\s*$")
RE_READING = re.compile(r"Cog(?P<cog>\d)\s+LOG READING\s+(?P<fields>.*?)\s*$")


class LogError(Exception):
    """The transcript cannot be read as a logger capture."""


class Capture(object):
    """One logger capture as printed: its label fields, its reading fields (or None) and the
    two dump blocks (or None)."""

    def __init__(self, label):
        self.label = label                      # dict from the LOG CAPTURE line, or None
        self.reading = None                     # dict from the LOG READING line, or None
        self.lines = []


def read_log_blocks(lines):
    """[Capture] for every capture in a transcript. A transcript with no LOG CAPTURE line is
    one capture whose label is None. The LOG READING line, the LOG META block and the LOG
    RECORDS block that follow a label belong to it. Returns captures with .label, .reading,
    .meta (rec_extract.Dump or None) and .records (rec_extract.Dump or None)."""
    captures = []
    current = None
    for raw in lines:
        match = RE_CAPTURE.search(raw)
        if match:
            current = Capture(rec_extract.parse_label(match.group("fields")))
            captures.append(current)
            continue
        if current is None:
            current = Capture(None)
            captures.append(current)
        current.lines.append(raw)
    if len(captures) > 1 and captures[0].label is None:
        captures.pop(0)                         # lines before the first label belong to no capture
    for cap in captures:
        for raw in cap.lines:
            match = RE_READING.search(raw)
            if match:
                cap.reading = rec_extract.parse_label(match.group("fields"))
        dumps = rec_extract.parse_dumps(cap.lines)
        cap.meta = dumps.get(HEAD_META)
        cap.records = dumps.get(HEAD_RECORDS)
    return captures


# --------------------------------------------------------------------------------------
# Records
# --------------------------------------------------------------------------------------

class Record(object):
    """One 16-byte record, decoded. `missing` is true for a record whose rows never arrived."""

    def __init__(self, index, raw=None):
        self.index = index
        self.missing = raw is None
        if raw is None:
            self.type = 0
            return
        self.l0, l1, self.l2, l3 = struct.unpack("<4I", bytes(raw))
        self.l1 = l1
        self.type = l1 >> 28
        self.end = (l1 >> 24) & 0xF
        self.crc_byte = (l1 >> 16) & 0xFF
        self.flags = (l1 >> 8) & 0xFF
        self.op = l1 & 0xFF
        self.l3 = l3
        self.ct = self.l0
        self.epoch = 0                          # set by assign_times
        self.abs_ct = self.l0
        self.arg = self.l2
        self.blocks = l3 & 0xFFFF
        self.fold = l3 >> 16
        self.is_acmd = self.op >= 64
        self.n = self.op & 0x3F                 # the frame's 6-bit index
        self.lost_where = (l3 >> 16) & 0xFF     # LOST records: where, n and the bytes received
        self.lost_n = (l3 >> 8) & 0xFF
        self.lost_bytes = l3 & 0xFF

    def has(self, flag):
        return bool(self.flags & flag)

    def crc7_ok(self):
        """CRC7 and end bit of a CMD record's frame as sent."""
        return ((self.crc_byte & 1) == 1
                and crc7(frame_bits(self.n, self.arg)) == self.crc_byte >> 1)

    def name(self):
        table = ACMD_NAMES if self.is_acmd else CMD_NAMES
        label = ("ACMD%d" if self.is_acmd else "CMD%d") % self.n
        return label + (" " + table[self.n] if self.n in table else "")

    def tag(self):
        return ("A" if self.is_acmd else "") + "CMD%d" % self.n


def assign_times(records):
    """Give each readable record its epoch and absolute CT. A TIME record carries the new
    epoch and applies to itself and every record after it."""
    epoch = 0
    for rec in records:
        if rec.missing:
            continue
        if rec.type == T_TIME:
            epoch = rec.l2
        rec.epoch = epoch
        rec.abs_ct = (epoch << 32) | rec.ct


def meta_long(capture, index, expect=None, what=""):
    """Long `index` of the LOG META block, or None when the block or those bytes did not arrive.
    With `expect`, a long that arrived and differs is refused."""
    meta = capture.meta
    lo = index * 4
    if meta is None or len(meta.data) < lo + 4 or meta.known[lo:lo + 4] != b"\x01" * 4:
        return None
    value = struct.unpack_from("<I", bytes(meta.data), lo)[0]
    if expect is not None and value != expect:
        raise LogError("LOG META's long %d is $%08X, not %s $%08X" % (index, value, what, expect))
    return value


def dropped_groups(capture):
    """The LOG_KEEP groups (0..15) the capture's keep mask drops, or [] when it keeps all or the
    note did not arrive."""
    keep = meta_long(capture, NOTE_KEEP)
    if keep is None:
        return []
    return [g for g in range(KEEP_GROUPS) if not (keep >> g) & 1]


def parse_records(capture):
    """The records of a capture: (records, error, holes). A record whose rows are not all
    present is a missing Record. Raises LogError when the capture cannot be read at all."""
    reading = capture.reading or {}
    dump = capture.records
    meta_long(capture, 0, LOG_MAGIC, "the LOG1 magic")
    layout = meta_long(capture, LAYOUT_OFFSET // 4)
    if layout is not None:
        if layout >> 24 != LAYOUT_TAG:
            raise LogError("LOG META's layout word is $%08X: its tag is $%02X, not $%02X"
                           % (layout, layout >> 24, LAYOUT_TAG))
        if (layout >> 16) & 0xFF != PROTOCOL_SD:
            raise LogError("LOG META's protocol is %d, and only %d (SD) is decoded"
                           % ((layout >> 16) & 0xFF, PROTOCOL_SD))
        if layout & 0xFFFF != RECORD_BYTES:
            raise LogError("LOG META's record is %d bytes, not %d" % (layout & 0xFFFF, RECORD_BYTES))
    count = reading.get("records")
    if dump is None:
        if count:
            raise LogError("the reading says %d records but there is no '** %s:' block"
                           % (count, HEAD_RECORDS))
        return [], 0
    if count is None:
        size = dump.declared if dump.declared is not None else len(dump.data)
        count = size // RECORD_BYTES
    dump.finish(count * RECORD_BYTES)
    records = []
    holes = 0
    for i in range(count):
        lo = i * RECORD_BYTES
        if dump.all_known(lo, lo + RECORD_BYTES):
            records.append(Record(i, dump.data[lo:lo + RECORD_BYTES]))
        else:
            records.append(Record(i))
            holes += 1
    assign_times(records)
    return records, holes


# --------------------------------------------------------------------------------------
# One line per record
# --------------------------------------------------------------------------------------

def hex_long(value):
    return "$%04X_%04X" % ((value >> 16) & 0xFFFF, value & 0xFFFF)


def time_text(rec, origin, clk):
    delta = rec.abs_ct - origin
    if clk:
        return "+%.6fms" % (delta * 1000.0 / clk)
    return "+%dclk" % delta


def sector_of(rec, byte_addressed):
    return rec.arg // SECTOR_BYTES if byte_addressed else rec.arg


def record_line(rec, origin, clk, byte_addressed):
    if rec.missing:
        return "#%d MISSING (transcript rows lost)" % rec.index
    head = "#%d t=%s " % (rec.index, time_text(rec, origin, clk))
    if rec.type == T_CMD:
        parts = [rec.name(), "arg=" + hex_long(rec.arg)]
        if not rec.is_acmd and rec.n in ADDRESS_OPS:
            parts.append("sector %d" % sector_of(rec, byte_addressed))
        if (not rec.is_acmd and rec.n in DATA_OPS) or rec.blocks or rec.has(FLAG_DATA_CMD):
            parts.append("x%d" % rec.blocks)
        if rec.end == END_STOP_TRAN:
            parts.append("end=$FD")
        elif rec.end != END_NONE:
            parts.append("end=%s" % END_NAMES.get(rec.end, str(rec.end)))
        if rec.blocks:
            parts.append("fold=$%04X" % rec.fold)
        parts.append("crc7=ok" if rec.crc7_ok() else "crc7=BAD")
        parts.extend(word for bit, word in FLAG_WORDS if rec.has(bit))
        return head + " ".join(parts)
    if rec.type == T_NOTE:
        return head + "NOTE tag=%d" % rec.l2
    if rec.type == T_LOST:
        return head + lost_text(rec)
    if rec.type == T_TIME:
        return head + "TIME epoch=%d" % rec.l2
    if rec.type == T_MISO:
        return head + "MISO long1=$%08X long2=$%08X long3=$%08X" % (rec.l1, rec.l2, rec.l3)
    return head + "UNKNOWN type=%d" % rec.type


def lost_text(rec):
    """`LOST at=OP n=0 bytes=2 raw=$FF,$FF,$00,$FF`: where the frame was lost (long 3 [23:16]),
    n (15:8), the frame's bytes received (7:0) and the last four raw bytes, oldest first (long 2).
    The op and the CRC byte follow when the record carries them, then its flag words."""
    raw = ",".join("$%02X" % ((rec.l2 >> s) & 0xFF) for s in (24, 16, 8, 0))
    text = "LOST at=%s n=%d bytes=%d raw=%s" % (
        LOST_NAMES.get(rec.lost_where, str(rec.lost_where)), rec.lost_n, rec.lost_bytes, raw)
    if rec.op:
        text += " op=%d" % rec.op
    if rec.crc_byte:
        text += " crc=$%02X" % rec.crc_byte
    return text + "".join(" " + w for b, w in FLAG_WORDS if rec.has(b))


# --------------------------------------------------------------------------------------
# The addresses-changed list
# --------------------------------------------------------------------------------------

def suspect_reasons(rec, byte_addressed):
    reasons = []
    if not rec.crc7_ok():
        reasons.append("crc7=BAD")
    if not rec.has(FLAG_FRAMED):
        reasons.append("unframed")
    if rec.has(FLAG_ALIGN_RISK):
        reasons.append("align?")
    if rec.has(FLAG_BLOCKLEN):
        reasons.append("blocklen?")
    if rec.end == END_LOST:
        reasons.append("ended LOST")
    if (byte_addressed and not rec.is_acmd and rec.n in ADDRESS_OPS
            and rec.arg % SECTOR_BYTES):
        reasons.append("byte address not a multiple of 512")
    return reasons


def new_entry(kind, start, count, rec, reasons=None, extra=""):
    return {"kind": kind, "start": start, "count": count, "extra": extra,
            "cmds": [(rec.tag(), rec.index)], "reasons": reasons or [], "merged": False}


def classify(records, byte_addressed=False, merge=True):
    """(changed, suspect, not_changed) lists of entries for a record stream; see the module
    header for the rules."""
    changed, suspect, not_changed = [], [], []
    erase = None                                # (stage, [records]) of an open erase sequence
    pending = None                              # (count, record) of the last ACMD23

    def add_write(entry):
        if (merge and changed and changed[-1]["kind"] == "WRITE" and entry["kind"] == "WRITE"
                and changed[-1]["start"] + changed[-1]["count"] == entry["start"]):
            prev = changed[-1]
            prev["count"] += entry["count"]
            prev["cmds"].extend(entry["cmds"])
            prev["extra"] = ""
            prev["merged"] = True
        else:
            changed.append(entry)

    for rec in records:
        if rec.missing:
            erase = None
            continue
        if rec.type == T_LOST:
            erase = None
            pending = None
            suspect.append({"kind": "LOST", "start": 0, "count": 0, "extra": "",
                            "cmds": [("LOST", rec.index)], "reasons": [lost_text(rec)],
                            "merged": False})
            continue
        if rec.type != T_CMD:
            continue
        reasons = suspect_reasons(rec, byte_addressed)
        sector = sector_of(rec, byte_addressed)
        plain = not rec.is_acmd
        n = rec.n

        # the erase sequence: CMD32, CMD33, CMD38, with only CMD13 between
        if plain and n == 13:
            pass
        elif plain and n == 32:
            erase = (32, [rec]) if not reasons else None
        elif plain and n == 33:
            erase = ((33, erase[1] + [rec])
                     if erase and erase[0] == 32 and not reasons else None)
        elif plain and n == 38:
            if erase and erase[0] == 33:
                first, last = erase[1][0], erase[1][1]
                start, end = sector_of(first, byte_addressed), sector_of(last, byte_addressed)
                cmds = [(r.tag(), r.index) for r in erase[1]] + [(rec.tag(), rec.index)]
                if end < start:
                    reasons = reasons + ["end before start"]
                    end = start
                entry = {"kind": "ERASE", "start": start, "count": end - start + 1,
                         "extra": "", "cmds": cmds, "reasons": reasons, "merged": False}
                (suspect if reasons else changed).append(entry)
            else:
                suspect.append(new_entry("ERASE", 0, 0, rec, reasons + ["out of sequence"]))
            erase = None
        else:
            erase = None

        if rec.is_acmd and n == 23 and not reasons:
            pending = (rec.arg, rec) if rec.arg else None
            continue

        if plain and n in (24, 25):
            blocks, partial = rec.blocks, rec.has(FLAG_PARTIAL)
            if reasons:
                suspect.append(new_entry("WRITE", sector, max(blocks + (1 if partial else 0), 1),
                                         rec, reasons))
            else:
                if blocks >= 1:
                    extra = ("crc16=$%04X" if blocks == 1 else "fold=$%04X") % rec.fold
                    add_write(new_entry("WRITE", sector, blocks, rec, extra=extra))
                if partial:
                    suspect.append(new_entry("WRITE", sector + blocks, 1, rec, ["partial block"]))
                if blocks == 0 and not partial:
                    not_changed.append("%s #%d sector %d: no data token followed (end=%s)"
                                       % (rec.tag(), rec.index, sector,
                                          END_NAMES.get(rec.end, str(rec.end))))
                if n == 25 and pending and blocks < pending[0]:
                    first = sector + blocks + (1 if partial else 0)
                    count = pending[0] - blocks - (1 if partial else 0)
                    if count > 0:
                        entry = new_entry("POSSIBLY", first, count, rec)
                        entry["cmds"] = [("ACMD23", pending[1].index), ("CMD25", rec.index)]
                        entry["extra"] = ("ACMD23 #%d named %d, CMD25 #%d stopped at %d (spec 4.3.4)"
                                          % (pending[1].index, pending[0], rec.index, blocks))
                        changed.append(entry)
            pending = None
        elif plain and (n in (27, 42) or (n == 56 and not rec.arg & 1)):
            name = CMD_NAMES[n]
            if reasons:
                suspect.append(new_entry(name, 0, 0, rec, reasons))
            elif rec.blocks >= 1:
                changed.append(new_entry(name, 0, 0, rec))
            else:
                not_changed.append("%s #%d: no data token followed (end=%s)"
                                   % (rec.tag(), rec.index, END_NAMES.get(rec.end, str(rec.end))))
        elif plain and n in (0, 38):
            pending = None
    return changed, suspect, not_changed


def id_text(cmds):
    """`CMD25 #12`, `CMD24 #15,#16`, `CMD32/33/38 #20-#22`: the commands and record numbers."""
    names, ids = [], [i for _, i in cmds]
    for tag, _ in cmds:
        if tag not in names:
            names.append(tag)
    if len(names) > 1 and all(t.startswith("CMD") for t in names):
        name_text = "CMD" + "/".join(t[3:] for t in names)
    else:
        name_text = "+".join(names)
    if len(cmds) > 1 and ids == list(range(ids[0], ids[0] + len(ids))) and len(set(names)) > 1:
        number_text = "#%d-#%d" % (ids[0], ids[-1])
    else:
        number_text = ",".join("#%d" % i for i in ids)
    return "%s %s" % (name_text, number_text)


def entry_line(entry):
    kind = entry["kind"]
    if entry["count"] == 0:
        span, count = "", ""
    elif entry["count"] == 1:
        span, count = "sector  %d" % entry["start"], "(1)"
    else:
        span = "sectors %d..%d" % (entry["start"], entry["start"] + entry["count"] - 1)
        count = "(%d)" % entry["count"]
    if kind == "POSSIBLY":
        tail = entry["extra"]
    else:
        tail = id_text(entry["cmds"])
        if entry["extra"]:
            tail += "   " + entry["extra"]
    if entry["reasons"]:
        tail += "   " + ", ".join(entry["reasons"])
    return ("  %-8s %-22s %-6s %s" % (kind, span, count, tail)).rstrip()


def numbers(reading, name):
    value = (reading or {}).get(name)
    return value if isinstance(value, int) else None


def completeness(reading, records, holes):
    """(complete, overflow, losts): losts is the larger of the reading's count and the LOST
    records seen. complete needs overflow and losts zero and every row present."""
    overflow = numbers(reading, "overflow")
    losts = numbers(reading, "losts")
    seen = sum(1 for r in records if not r.missing and r.type == T_LOST)
    losts = seen if losts is None else max(losts, seen)
    return (overflow == 0 and losts == 0 and holes == 0), overflow, losts


def keep_gaps(capture):
    """The LOG_KEEP groups the capture dropped that hold an opcode the changed list reads."""
    needed = sorted(set(op // 8 for op in LIST_OPCODES))
    return [g for g in dropped_groups(capture) if g in needed]


def changed_list_lines(changed, suspect, not_changed, complete, overflow, losts, holes, gaps=()):
    counts = "overflow=%s losts=%d" % ("?" if overflow is None else overflow, losts)
    if holes:
        counts += " missing=%d" % holes
    if gaps:
        counts += " keep-dropped-groups=%s" % ",".join(str(g) for g in gaps)
    lines = ["CHANGED (%s: %s)" % ("complete" if complete else "INCOMPLETE", counts)]
    lines.extend(entry_line(e) for e in changed)
    if not changed:
        lines.append("  (none)")
    lines.append("SUSPECT")
    lines.extend(entry_line(e) for e in suspect)
    if not suspect:
        lines.append("  (none)")
    lines.append("NOT CHANGED")
    lines.extend("  " + text for text in not_changed)
    if not not_changed:
        lines.append("  (none)")
    return lines


# --------------------------------------------------------------------------------------
# The tool
# --------------------------------------------------------------------------------------

def decode_capture(capture, byte_addressed, merge):
    """Everything one capture yields, as a dict: records, lines, the three lists and the verdict."""
    records, holes = parse_records(capture)
    reading = capture.reading
    clk = (capture.label or {}).get("clk")
    clk = clk if isinstance(clk, int) and clk else None
    readable = [r for r in records if not r.missing]
    origin = readable[0].abs_ct if readable else 0
    lines = [record_line(r, origin, clk, byte_addressed) for r in records]
    changed, suspect, not_changed = classify(records, byte_addressed, merge)
    complete, overflow, losts = completeness(reading, records, holes)
    gaps = keep_gaps(capture)
    complete = complete and not gaps
    runts = numbers(reading, "runts")
    no_clock = (not records) and not runts
    return {"records": records, "record_lines": lines, "holes": holes, "keep_gaps": gaps,
            "changed": changed, "suspect": suspect, "not_changed": not_changed,
            "complete": complete, "overflow": overflow, "losts": losts, "runts": runts,
            "no_clock": no_clock, "reading": reading, "label": capture.label}


def clean(result):
    return (result["complete"] and not result["no_clock"] and not result["suspect"])


def record_json(rec):
    if rec.missing:
        return {"index": rec.index, "missing": True}
    item = {"index": rec.index, "type": TYPE_NAMES.get(rec.type, rec.type), "ct": rec.ct,
            "abs_ct": rec.abs_ct}
    if rec.type == T_CMD:
        item.update({"op": rec.op, "name": rec.name(), "arg": rec.arg, "blocks": rec.blocks,
                     "fold": rec.fold, "end": END_NAMES.get(rec.end, rec.end),
                     "crc_byte": rec.crc_byte, "crc7_ok": rec.crc7_ok(),
                     "flags": [w for b, w in FLAG_WORDS if rec.has(b)]})
    elif rec.type == T_LOST:
        item.update({"where": LOST_NAMES.get(rec.lost_where, rec.lost_where), "n": rec.lost_n,
                     "bytes": rec.lost_bytes, "raw": rec.l2, "op": rec.op,
                     "crc_byte": rec.crc_byte,
                     "flags": [w for b, w in FLAG_WORDS if rec.has(b)]})
    else:
        item.update({"long1": rec.l1, "long2": rec.l2, "long3": rec.l3})
    return item


def result_json(result):
    def entry(e):
        return {"kind": e["kind"], "start": e["start"], "count": e["count"],
                "records": [i for _, i in e["cmds"]], "commands": [t for t, _ in e["cmds"]],
                "reasons": e["reasons"], "note": e["extra"]}
    return {"label": result["label"], "reading": result["reading"],
            "complete": result["complete"], "overflow": result["overflow"],
            "losts": result["losts"], "runts": result["runts"],
            "no_clock_seen": result["no_clock"], "missing_records": result["holes"],
            "keep_dropped_groups": result["keep_gaps"],
            "records": [record_json(r) for r in result["records"]],
            "changed": [entry(e) for e in result["changed"]],
            "suspect": [entry(e) for e in result["suspect"]],
            "not_changed": result["not_changed"]}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Decode a write-logger capture from a transcript: one line per command, "
                    "CRC7 checked, and the list of sectors changed.")
    parser.add_argument("transcript", help="PNut-Term transcript (tools/logs/*.log)")
    parser.add_argument("--byte-addressed", action="store_true",
                        help="arguments are byte addresses (SDSC): divide by 512")
    parser.add_argument("--changed-only", action="store_true",
                        help="print only the addresses-changed list")
    parser.add_argument("--no-merge", action="store_true",
                        help="one WRITE entry per command, none merged")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    try:
        with open(args.transcript, "r", errors="replace") as handle:
            captures = read_log_blocks(handle.readlines())
    except OSError as exc:
        print("  REFUSED: %s" % exc, file=sys.stderr)
        return 2

    status = 0
    results = []
    for cap in captures:
        try:
            result = decode_capture(cap, args.byte_addressed, not args.no_merge)
        except LogError as exc:
            print("  REFUSED: %s" % exc, file=sys.stderr)
            if not args.json:
                print("  REFUSED: %s" % exc)
            status = 2
            results.append({"label": cap.label, "refused": str(exc)})
            continue
        results.append(result_json(result))
        if not clean(result):
            status = max(status, 1)
        if args.json:
            continue
        if cap.label is not None:
            print("=== capture %s" % " ".join("%s=%s" % kv for kv in cap.label.items()))
        if result["no_clock"]:
            print("NO CLOCK SEEN: check the receiver and the clock pad")
        if not args.changed_only:
            for line in result["record_lines"]:
                print(line)
            print("")
        for line in changed_list_lines(result["changed"], result["suspect"],
                                       result["not_changed"], result["complete"],
                                       result["overflow"], result["losts"], result["holes"],
                                       result["keep_gaps"]):
            print(line)
        if cap.label is not None:
            print("")
    if args.json:
        if len(captures) == 1 and captures[0].label is None:
            print(json.dumps(results[0], indent=2))
        else:
            print(json.dumps({"captures": results}, indent=2))
    return status


if __name__ == "__main__":
    sys.exit(main())
