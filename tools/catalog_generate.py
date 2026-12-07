#!/usr/bin/env python3
"""catalog_generate.py -- the catalog pass's desk side: decode a seating's transcripts, compare them
with the expectation table, and write the catalog from them.

Run it as  python3 -I tools/catalog_generate.py <command> ...   (the isolated flag is deliberate:
nothing next to the script, and nothing in the transcripts, may be imported by accident).

Commands
  generate    read tools/logs/catalog/<PSN>/ for every card and write, under
              tools/logs/catalog/_generated/ :
                CARD-STATE.generated.md        the regenerated CARD-STATE.md (rows for cards with a
                                               census transcript, decoded registers, raw registers)
                CARD-STATE-NOTES.generated.md  the notes file: hand-kept status rows, plus every
                                               card with no new transcript kept at its archived
                                               August row, marked with the driver it was taken on
                behaviour-candidates.md        every CANARY and every observation worth a behaviour entry
                isp_rt_cards.candidates.txt    candidate rows in isp_rt_cards.spin2's DAT shape
                high-speed-candidates.md       the high-speed class of every card, and the candidates
                cards.json                     the decoded summary the files above were drawn from
              It reads only the steps.tsv rows whose status is ran and whose run_test.sh exit is 0, and
              only a transcript whose PSN and CID are the folder's, whose instrument says ok, that has no
              *-TRUNCATED line, no damaged REG- line and no single-line kind printed twice with two
              values, and that ends cleanly; a transcript that is not used is named (the state of the
              card then says why, e.g. "census failed: NOINIT"). Every output is built in a temporary
              directory and swapped in whole; a candidate row that is refused is counted in the exit
              status (2), and with --write it refuses the whole write (exit 3). It writes nothing under
              DOCs/ unless --write is given, and --write refuses
              unless the archive DOCs/cards/archive/catalog-2026-08-24/ holds every item plan section 2
              lists (a copy of each document in DOCs/cards/ and the copy of SD-CARD-PERFORMANCE.md's
              per-card table), while a seating (step 0) CANARY exists for any card (it describes the
              build and the judging, not one card), and while any folder is ignored. A card with an
              identify (steps 1 and 7, and the runner's gate and recovery identifies pre-<step> and R<n>),
              census, load-arm or capacity CANARY of its own, or an identity CANARY (IDENTITY-CHANGED,
              IDENTITY-UNKNOWN, CARD-GATE, PSN-INVALID, PSN-MISMATCH) at any step, is withheld: its
              row is not written and the notes name it, and every other card is written (a write
              that would withhold every card is refused). The identify, census, load-arm and capacity
              CANARYs are derived again from the transcripts and steps.tsv, as well as read from the
              CANARY file. The identity CANARYs are catalog_pass.sh's alone and are read from the
              CANARY file only: the runner stops a visit on each of them and files its folder under
              _refused/, which is not read. A step-6 CANARY (error_injection: how the card behaves
              under forced faults) is recorded and withholds nothing. Every identify, a recovery
              identify included, is a CANARY when a read it made failed (a status on its ID-READ line
              that is not 0, a vbr that is neither 0 nor skipped). A recovery identify R<n> (the runner
              runs it only after a hang) is judged as any identify: its fresh init is the recovery. A
              transcript from an older driver may carry a "recovery:" line (that driver's recovery
              ladder); it is accepted and not read. A hang in a suite (3a-3e) or in step 6 is followed
              by a recovery identify R<n>, and withholds the card only when that identify shows a
              CANARY of its own (the runner's included when it did not answer), or when a step whose findings
              withhold the card (4, 5, 6b or 7) was skipped by failure after it: the card stopped
              answering, or the writes were blocked (a reformat after the hang refused, unguarded or
              failed twice), so step 5 or 6b was skipped for what blocked them. A hang in a format
              (step 2 or a reformat) has no R<n> after it: the identify that follows is the retry's
              write gate, pre-<id>-retry, judged as every gate identify, and a format that fails twice
              blocks the writes, with the same effect on steps 5 and 6b. A hang in step 4, 5, 6b or 7
              withholds the card through that step's own row: it ran and has no transcript to judge
              (a hang in 4, 5 or 6b is followed by an R<n> as well). A hang in step 1 ends the visit
              before the card is identified: its folder is filed under _refused/, which is not read,
              so the card has no row at all, published or withheld.
  expect-get  print one card's expectation as key=value lines (the runner reads these); a card whose
              entry has no scope is an error
  psn-of      print the PSN (8 hex digits) a transcript names, or nothing; an invalid PSN prints
              "psn_invalid=1" and exits 2
  facts       print what a transcript shows as key=value lines (the runner's decisions); an invalid PSN
              adds "psn_invalid=1" and the exit status is 2
  check-step  compare one step's transcript with the expectation table; print CANARY,
              PREMISE-INVALID and NOTE lines (the runner records them), then one closing line
              "CHECKED: step <id> findings <n>" so that an empty answer can never be taken for a clean one.
              --exit (run_test.sh's exit status for the step) is required.
  cards-rows  candidate isp_rt_cards.spin2 rows from census transcripts:
                cards-rows <census.log>... [--out FILE] [--table isp_rt_cards.spin2] [--expect FILE]
              Writes (default tools/logs/catalog/_generated/isp_rt_cards.rows.generated.txt) each card's two BYTE
              lines in the table's own syntax, with each value's source cited beside it. Not every value comes
              from a transcript line: command CRC and data CRC are the specification's answers (YES, REAL) when a
              line speaks for them, that line cited as agreeing or DISAGREES, and data CRC is DUMMY only for a card
              catalog_expect.json flags dummy_crc whose transcript shows it; high speed is NO for a card
              catalog_expect.json flags no_cmd6, with no line; class is CLASS_UNKNOWN for a card it flags
              counterfeit, whatever its OCR and CSD state; CMD12 garbled is the specification's NO, with no line
              (EXPECT_UNKNOWN for a card flagged counterfeit); never format is catalog_expect.json's and the
              floor's. CMD23, the other high-speed answers (the card's CMD6 status bytes) and the other classes
              are read from the cited line, and a column read from the transcript that no line states is
              EXPECT_UNKNOWN / CLASS_UNKNOWN and is named on stdout ("UNKNOWN: ..."). The
              table is only read. It refuses, writing nothing and exiting 2: a transcript with no REG-CID, with two
              different CIDs or a PSN its CID does not carry, with a malformed REG-/capability field, a damaged CID
              (CRC-7), a truncated or BROKEN instrument, no 'instrument ok', no END_SESSION, a hang, a CARD-REFUSED
              or a NOINIT line; two transcripts of one card that disagree; and a CID already in the table whose
              stated values differ from the values the table records (every difference is reported; a table
              column that holds EXPECT_UNKNOWN or CLASS_UNKNOWN records nothing, so no stated value differs from
              it, and the card is KEPT with those columns named). The cold identify is read only when the
              folder's steps.tsv records it as step 1, and only when it is this card's and whole.
  figures     the published performance figures (DOCs/SD-CARD-PERFORMANCE.md section 6: six KB/s
              columns and the weighted score) from SD_performance_benchmark transcripts, written to
              tools/logs/catalog/_generated/performance-figures.generated.md (or --out) and printed.
              Every number is computed from the transcript's CATALOG-CARD and CATALOG-ROW lines and
              none is typed. A transcript is refused, and nothing is written, when its card is
              missing (no CATALOG-CARD, a row before the card, or the benchmark's CATALOG-ROWS-WITHHELD),
              when it holds two cards, when a published column has no row or more than one run, when a
              row's kbps is not its bytes * 1000 // avg_us, when a row lacks a field the figure is read
              from, when a raw write row has no "verify: <bytes> bytes match" line of its own size before
              it, when a row is not the standard arm, when END_SESSION is missing, when it carries an
              a line beginning ERROR:, VERIFY MISMATCH, read-back FAILED, CONFIRMED WRITE CORRUPTION, speed was dropped, STACK
              GUARD, HANG SIGNATURE, SILENCE STOP or [SYSTEM] Timeout expired line, when a published column has a CRC retry or mismatch
              (a column measured with crc_val=0 is marked n/a), when its system clock is above 320 MHz
              (unless --internal, which never writes), when run_test.sh's BUILD line (read at the start of
              a raw line, as the shell reads it) is missing, has a clock other than the card line's
              sysclk, or defines anything but the one SD_TEST_CLK_<MHz> symbol that names that clock (a build with
              no symbol is the benchmark's 320 MHz default, and is accepted at 320 MHz only), when
              the card line's pnm holds a byte that is not printable ASCII or a field is not key=value,
              when the transcripts come from two drivers, repeat a card at one clock or give one PSN two
              card identities, and when their stamped binary md5s (run_test.sh's "[SYSTEM] run_test.sh
              BINARY md5=" line, at the start of a raw line) are not one build per clock, two clocks share
              a build, or, with --sealed-md5 <MHz>=<md5>, not that clock's sealed build (a sealed md5 for a
              clock no transcript has is refused too). Every card is held to the expectation table
              (--expect): a PSN the table does not list, a never-format card, a card whose scope is not
              full, and a card whose MID, PNM, PRV or MDT is not its entry's are refused; a counterfeit is
              marked so in its name and designators. A table that is not publishable (no --sealed-md5 for
              some clock, or --internal) is headed PREVIEW or INTERNAL. It writes nothing under DOCs/ unless
              --write is given, which needs a --sealed-md5 for every clock, every (card, clock) of the
              table it replaces (with --drop-above-supported, a row of the old table at a clock above 320
              MHz is dropped instead, and named), and at least one count claim in the document
              ("Benchmarked (<n> cards)" or "<n> cards benchmarked"), every one of which matches; it
              replaces the section 6 caption and ranking table (the Rank and designator columns kept, the
              rank averaged across the clocks) between the figures markers, prints as STALE every line
              outside them that names a clock the old table had and the new one does not, and is refused,
              as generate --write is, unless the archive DOCs/cards/archive/catalog-2026-08-24/ is
              complete.
  identity-position  --position N: the holder and slot of a place in Stephen's holder order (plan section 0: holders
              of 10, 10, 10 and 5, so positions 1 to 35), as key=value lines; a position outside them is an error.
  identity-record  --position N --log <census.log> --exit <run_test.sh exit> [--identity-dir DIR]: one seating of the
              identity pass as key=value lines (catalog_pass.sh --identity writes them to the position's record.txt):
              the CID the census read, the catalog entry it names and the high-speed indicator. The entry is matched only
              when catalog_expect.json holds the CID's PSN and the CID equals the one on record there, all 16 bytes (an
              entry that records no CID: its MID, PNM, PRV and MDT); a PSN it holds with another CID is a mismatch, one
              it does not hold is unmatched, and a CID that is absent, unread, damaged or fails its CRC-7 is
              unidentified. None of them is placed on the nearest entry. With --identity-dir, duplicate_of names the
              other positions that read the same CID.
  identity-summary  [--identity-dir DIR]: writes SUMMARY.md in the identity folder (default
              tools/logs/catalog/_identity/): one row per position, position | holder.slot | PSN | catalog entry |
              high-speed indicator | identity, each re-derived from that position's census transcript, and the catalog
              entries no position names.
  identity-registers  [--identity-dir DIR] [--out FILE]: prints (or writes) a Markdown section of the raw registers of
              all 35 cards from the identity pass's census transcripts (pos-NN/census.log): PSN, MID, PNM, PRV, MDT, the
              CID, CSD, SCR and OCR as hex, the CMD6 check's maximum current and group 1 support word, the census's
              capability row (hs_ok, hs_err), and in a collapsible table the 64-byte SD Status and CMD6 block. A card
              that did not initialize prints "not read at this seating" and the reason. A missing log, a damaged or
              repeated REG- line, a cut transcript or a missing register is refused (exit 2).

Every command exits 0 on success. A failure of any kind (a bad argument aside) prints one line,
"catalog_generate: <ExceptionName>: <text>", to stdout and to stderr and exits 2; the runner records it.

Every register decoder below is pinned to the SD Physical Layer Simplified Specification Version
9.10 (DOCs/Specs/Part1PhysicalLayer.txt) by a citation beside the field. A bit range is written the
way the specification writes it, [hi:lo], and read through bits(), which counts from the register's
most significant bit exactly as the register is shifted out: byte 0 of a REG- line is the top byte.
"""

import argparse
import glob
import json
import os
import re
import shutil
import sys
import time
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CATALOG_DIR = os.path.join(HERE, "logs", "catalog")
GENERATED_DIR = os.path.join(CATALOG_DIR, "_generated")
EXPECT_PATH = os.path.join(HERE, "catalog_expect.json")
CARDS_DIR = os.path.join(ROOT, "DOCs", "cards")
ARCHIVE_DIR = os.path.join(CARDS_DIR, "archive", "catalog-2026-08-24")

# The never-format floor, whatever any table says (CLAUDE.md, Settled: "$0000_0E2F may be seated and
# read, never formatted").
NEVER_FORMAT_FLOOR = ("00000E2F",)


def never_format_floor(expect):
    """The never-format PSNs: the expectation table's floor list and NEVER_FORMAT_FLOOR together."""
    return set(expect.get("never_format_floor", [])) | set(NEVER_FORMAT_FLOOR)

# ---------------------------------------------------------------------------------------------
# Reading a transcript
# ---------------------------------------------------------------------------------------------

# ASCII classes only: a byte the transcript holds that Unicode calls white space never ends a prefix, in the lines
# read_lines() gives and in the untranslated ones alike, so the two read the same line at the same index.
_TS = re.compile(r"^\[\d{4}-\d\d-\d\dT[\d:.]+\]\s?", re.ASCII)
_COG = re.compile(r"^\.?Cog[0-7]\s+", re.ASCII)
_TERMINAL_END_MARKER = '[SYSTEM] End marker "END_SESSION" detected'


# A byte that str.isspace() / re's \s treat as white space and ASCII does not: 0x1C-0x1F, 0x85 and 0xA0 once the
# bytes are read as latin-1. They are made '?' so that no pattern below can split a field on a byte a card or a
# program printed; only \n ends a line and only ASCII white space is trimmed.
_NOT_ASCII_SPACE = str.maketrans({c: "?" for c in "\x1c\x1d\x1e\x1f\x85\xa0"})
_ASCII_SPACE = " \t\n\r\x0b\x0c"


def raw_lines(path):
    """The file's lines exactly as written (latin-1, split on \\n only), with no prefix removed: the lines run_test.sh
    appends after the run (BINARY, BUILD) are read from these, at the start of the line, as the shell reads them."""
    with open(path, "rb") as handle:
        text = handle.read().decode("latin-1").translate(_NOT_ASCII_SPACE)
    parts = text.split("\n")
    if parts and parts[-1] == "":
        parts.pop()
    return [p.rstrip("\r") for p in parts]


def _untranslated_lines(path):
    """read_lines() without _NOT_ASCII_SPACE: every byte as the transcript holds it (latin-1), for a check that must see a
    byte read_lines() would show as '?'."""
    with open(path, "rb") as handle:
        parts = handle.read().decode("latin-1").split("\n")
    if parts and parts[-1] == "":
        parts.pop()
    return [_COG.sub("", _TS.sub("", p.rstrip("\r"))).strip(_ASCII_SPACE) for p in parts]


def read_lines(path):
    """The transcript's lines with pnut-term-ts's timestamp and 'CogN' prefix removed."""
    out = []
    for raw in raw_lines(path):
        line = _TS.sub("", raw)
        line = _COG.sub("", line)
        out.append(line.strip(_ASCII_SPACE))
    return out


def num(text):
    """A number printed by a P2 program: '$' hex, '_' grouped, or plain decimal."""
    if text is None:
        return None
    text = text.strip().replace("_", "")
    if text.startswith("$"):
        return int(text[1:], 16)
    if text.startswith("-$"):
        return -int(text[2:], 16)
    return int(text)


def kv(line):
    """key=value tokens of a machine line."""
    return dict(re.findall(r"([\w-]+)=(\S+)", line, re.ASCII))


_DECIMAL = re.compile(r"-?\d+")


def ints(line):
    """The key=value tokens of a machine line whose value is a decimal number, as ints; a value that is anything
    else (a cut one, a word) is left out. A caller that needs a key reads it with need(), which answers None for an
    absent or dropped key, so that a damaged value is never read as 0."""
    return {k: int(v) for k, v in kv(line).items() if _DECIMAL.fullmatch(v)}


def need(entry, key):
    """entry[key] when the parsed line holds it as a number, else None: an absent or non-decimal field is unknown,
    never 0."""
    if not entry:
        return None
    value = entry.get(key)
    return value if isinstance(value, int) else None


def dec(text, default=None):
    """int(text) when text is a decimal number (a P2 program's '_' grouping removed), else default."""
    if text is None:
        return default
    text = str(text).replace("_", "")
    return int(text) if _DECIMAL.fullmatch(text) else default


def reg_bytes(text):
    """Every '$hh' in text, leniently: a damaged token is shortened or dropped. Only for text this program or its tests
    typed; a transcript's REG- line is read with strict_reg()."""
    return [int(tok[1:], 16) for tok in re.findall(r"\$[0-9A-Fa-f]{2}", text)]


# The byte count of every REG- line whose register has a fixed size (the instruments' lines.regHex() calls).
REG_LENGTHS = {"CID": 16, "CSD": 16, "SCR": 8, "OCR": 4, "SDSTAT-LO": 32, "SDSTAT-HI": 32, "CMD6-LO": 32, "CMD6-HI": 32,
               "CMD6SW-LO": 32, "CMD6SW-HI": 32, "MBR-P1": 16, "MBR-SIG": 2}


def strict_reg(text, count=None):
    """The bytes of a REG- line's text, or None when a token is not exactly '$' and two hex digits or, with count, the
    line does not hold exactly count of them: a damaged token is never shortened or dropped."""
    tokens = text.split()
    if not all(re.fullmatch(r"\$[0-9A-Fa-f]{2}", t) for t in tokens):
        return None
    if count is not None and len(tokens) != count:
        return None
    return [int(t[1:], 16) for t in tokens]


# ---------------------------------------------------------------------------------------------
# The register decoders
# ---------------------------------------------------------------------------------------------


def bits(reg, hi, lo):
    """Bits [hi:lo] of a register given MSB-first as a list of bytes (REG- line order)."""
    width = 8 * len(reg)
    value = 0
    for byte in reg:
        value = (value << 8) | byte
    if hi >= width or lo < 0 or hi < lo:
        raise ValueError("bits [%d:%d] outside a %d-bit register" % (hi, lo, width))
    return (value >> lo) & ((1 << (hi - lo + 1)) - 1)


def crc7(data):
    """CRC-7, polynomial x^7 + x^3 + 1, MSB first (Physical Layer spec section 4.5)."""
    crc = 0
    for byte in data:
        for bit in range(7, -1, -1):
            feedback = ((crc >> 6) & 1) ^ ((byte >> bit) & 1)
            crc = (crc << 1) & 0x7F
            if feedback:
                crc ^= 0x09
    return crc


def decode_cid(reg):
    """CID, 128 bits -- Table 5-2 (spec p.224) and section 5.2."""
    if len(reg) != 16:
        raise ValueError("CID needs 16 bytes, got %d" % len(reg))
    mid = bits(reg, 127, 120)                 # Table 5-2 MID  [127:120]
    oid = bits(reg, 119, 104)                 # OID  [119:104], two ASCII characters
    pnm = bits(reg, 103, 64)                  # PNM  [103:64], five ASCII characters
    prv = bits(reg, 63, 56)                   # PRV  [63:56], BCD "n.m"
    psn = bits(reg, 55, 24)                   # PSN  [55:24]
    mdt = bits(reg, 19, 8)                    # MDT  [19:8]; [23:20] reserved
    year = 2000 + bits(reg, 19, 12)           # "y" [19:12], 0 = 2000 (section 5.2)
    month = bits(reg, 11, 8)                  # "m" [11:8], 1 = January
    crc = bits(reg, 7, 1)                     # CRC  [7:1]
    return {
        "mid": mid,
        "oid": oid.to_bytes(2, "big").decode("latin-1"),
        "oid_raw": oid,
        "pnm": pnm.to_bytes(5, "big").decode("latin-1").rstrip("\x00 "),   # padded with NUL or space in the CID
        "prv": "%d.%d" % (prv >> 4, prv & 15),
        "psn": psn,
        "psn_hex": "%08X" % psn,
        "mdt": mdt,
        "year": year,
        "month": month,
        "crc7": crc,
        "crc7_computed": crc7(reg[:15]),
        "crc7_ok": crc == crc7(reg[:15]),
        "end_bit": bits(reg, 0, 0),           # [0:0] "not used, always 1"
    }


def _tran_speed_hz(code):
    """TRAN_SPEED -- Table 5-6 (spec p.227): bits [2:0] unit, [6:3] time value."""
    units = {0: 100_000, 1: 1_000_000, 2: 10_000_000, 3: 100_000_000}
    values = {1: 1.0, 2: 1.2, 3: 1.3, 4: 1.5, 5: 2.0, 6: 2.5, 7: 3.0, 8: 3.5, 9: 4.0, 10: 4.5, 11: 5.0,
              12: 5.5, 13: 6.0, 14: 7.0, 15: 8.0}
    unit = code & 7
    value = (code >> 3) & 15
    if unit not in units or value not in values:
        return None
    return int(round(units[unit] * values[value]))


def decode_csd(reg):
    """CSD, 128 bits -- version 1.0 Table 5-4 (spec p.226), version 2.0 Table 5-16 (spec p.234)."""
    if len(reg) != 16:
        raise ValueError("CSD needs 16 bytes, got %d" % len(reg))
    out = {"structure": bits(reg, 127, 126)}            # CSD_STRUCTURE [127:126], Table 5-3
    out["tran_speed_code"] = bits(reg, 103, 96)         # TRAN_SPEED [103:96], Tables 5-4 and 5-16
    out["tran_speed_hz"] = _tran_speed_hz(out["tran_speed_code"])
    out["ccc"] = bits(reg, 95, 84)                      # CCC [95:84]
    out["read_bl_len"] = bits(reg, 83, 80)              # READ_BL_LEN [83:80]
    out["dsr_imp"] = bits(reg, 76, 76)                  # DSR_IMP [76:76]
    out["perm_write_protect"] = bits(reg, 13, 13)       # PERM_WRITE_PROTECT [13:13]
    out["tmp_write_protect"] = bits(reg, 12, 12)        # TMP_WRITE_PROTECT [12:12]
    out["crc7"] = bits(reg, 7, 1)                       # CRC [7:1]
    out["crc7_computed"] = crc7(reg[:15])
    out["crc7_ok"] = out["crc7"] == out["crc7_computed"]
    if out["structure"] == 0:
        out["version"] = "1.0"
        out["c_size"] = bits(reg, 73, 62)               # C_SIZE [73:62], Table 5-4
        out["c_size_mult"] = bits(reg, 49, 47)          # C_SIZE_MULT [49:47], Table 5-4 / 5-12
        out["write_bl_len"] = bits(reg, 25, 22)         # WRITE_BL_LEN [25:22]
        out["erase_blk_en"] = bits(reg, 46, 46)         # ERASE_BLK_EN [46:46]
        out["sector_size"] = bits(reg, 45, 39)          # SECTOR_SIZE [45:39]
        out["wp_grp_size"] = bits(reg, 38, 32)          # WP_GRP_SIZE [38:32]
        out["wp_grp_enable"] = bits(reg, 31, 31)        # WP_GRP_ENABLE [31:31]
        # Section 5.3.2: memory capacity = BLOCKNR * BLOCK_LEN, BLOCKNR = (C_SIZE+1) * MULT,
        # MULT = 2^(C_SIZE_MULT+2), BLOCK_LEN = 2^READ_BL_LEN.
        blocknr = (out["c_size"] + 1) * (1 << (out["c_size_mult"] + 2))
        out["capacity_bytes"] = blocknr * (1 << out["read_bl_len"])
    elif out["structure"] == 1:
        out["version"] = "2.0"
        out["c_size"] = bits(reg, 69, 48)               # C_SIZE [69:48], Table 5-16
        # Section 5.3.3: memory capacity = (C_SIZE + 1) * 512 KByte.
        out["capacity_bytes"] = (out["c_size"] + 1) * 512 * 1024
    else:
        out["version"] = "reserved (%d)" % out["structure"]   # Table 5-3: 2 is SDUC (3.0), 3 reserved
        out["capacity_bytes"] = None
    if out["capacity_bytes"] is not None:
        out["capacity_mb"] = out["capacity_bytes"] // (1024 * 1024)
        out["capacity_sectors"] = out["capacity_bytes"] // 512
    return out


# SCR CMD_SUPPORT: Table 5-17 gives the field as SCR[36:32], FIVE bits; Table 5-23 names them.
CMD_SUPPORT_BITS = (
    (36, "ACMD53/54 Secure Receive/Send"),
    (35, "CMD58/59 Extension Register Multi-Block"),
    (34, "CMD48/49 Extension Register Single Block"),
    (33, "CMD23 Set Block Count"),
    (32, "CMD20 Speed Class Control"),
)

_SPEC_NAMES = {0: "1.0/1.01", 1: "1.10", 2: "2.00"}


def decode_scr(reg):
    """SCR, 64 bits -- Table 5-17 (spec p.240), Table 5-19 (p.241), Table 5-23 (p.245)."""
    if len(reg) != 8:
        raise ValueError("SCR needs 8 bytes, got %d" % len(reg))
    out = {
        "scr_structure": bits(reg, 63, 60),             # SCR_STRUCTURE [63:60]
        "sd_spec": bits(reg, 59, 56),                   # SD_SPEC [59:56]
        "data_stat_after_erase": bits(reg, 55, 55),     # DATA_STAT_AFTER_ERASE [55:55]
        "sd_security": bits(reg, 54, 52),               # SD_SECURITY [54:52], Table 5-20
        "sd_bus_widths": bits(reg, 51, 48),             # SD_BUS_WIDTHS [51:48], Table 5-21
        "sd_spec3": bits(reg, 47, 47),                  # SD_SPEC3 [47:47]
        "ex_security": bits(reg, 46, 43),               # EX_SECURITY [46:43]
        "sd_spec4": bits(reg, 42, 42),                  # SD_SPEC4 [42:42]
        "sd_specx": bits(reg, 41, 38),                  # SD_SPECX [41:38]
        "cmd_support": bits(reg, 36, 32),               # CMD_SUPPORT [36:32] -- five bits (Table 5-17)
        "manufacturer": bits(reg, 31, 0),               # reserved for manufacturer usage [31:0]
    }
    out["cmd_support_names"] = [name for bit, name in CMD_SUPPORT_BITS if bits(reg, bit, bit)]
    out["cmd23"] = bits(reg, 33, 33)                    # Table 5-23: CMD23 is SCR[33]
    out["cmd20"] = bits(reg, 32, 32)                    # Table 5-23: CMD20 is SCR[32]
    # Table 5-19: the version number from the four fields together.
    spec, s3, s4, sx = out["sd_spec"], out["sd_spec3"], out["sd_spec4"], out["sd_specx"]
    if spec in (0, 1) and s3 == 0:
        out["spec_version"] = _SPEC_NAMES[spec]
    elif spec == 2 and s3 == 0:
        out["spec_version"] = "2.00"
    elif spec == 2 and s3 == 1 and sx == 0 and s4 == 0:
        out["spec_version"] = "3.0X"
    elif spec == 2 and s3 == 1 and sx == 0:
        out["spec_version"] = "4.XX"
    elif spec == 2 and s3 == 1 and 1 <= sx <= 5:
        out["spec_version"] = "%d.XX" % (sx + 4)
    else:
        out["spec_version"] = "reserved"
    return out


def decode_ocr(reg):
    """OCR, 32 bits -- Table 5-1 (spec p.223)."""
    if len(reg) != 4:
        raise ValueError("OCR needs 4 bytes, got %d" % len(reg))
    voltages = [name for bit, name in zip(range(15, 24), ("2.7-2.8", "2.8-2.9", "2.9-3.0", "3.0-3.1", "3.1-3.2",
                                                          "3.2-3.3", "3.3-3.4", "3.4-3.5", "3.5-3.6"))
                if bits(reg, bit, bit)]            # bits 15-23: the VDD voltage window
    return {
        "value": bits(reg, 31, 0),
        "powerup_done": bits(reg, 31, 31) == 1,         # bit 31: power-up status, set when the power-up routine is finished
        "ccs": bits(reg, 30, 30),                       # bit 30: Card Capacity Status
        "uhs2": bits(reg, 29, 29),                      # bit 29: UHS-II Card Status
        "co2t": bits(reg, 27, 27),                      # bit 27: Over 2TB support Status
        "s18a": bits(reg, 24, 24),                      # bit 24: Switching to 1.8V Accepted
        "voltages": voltages,
    }


_AU_SIZE = {0: "not defined", 1: "16 KB", 2: "32 KB", 3: "64 KB", 4: "128 KB", 5: "256 KB", 6: "512 KB", 7: "1 MB",
            8: "2 MB", 9: "4 MB", 10: "8 MB", 11: "12 MB", 12: "16 MB", 13: "24 MB", 14: "32 MB", 15: "64 MB"}
_SPEED_CLASS = {0: 0, 1: 2, 2: 4, 3: 6, 4: 10}


def decode_sdstat(reg):
    """SD Status, 512 bits (ACMD13) -- Table 4-44 (spec p.125-126), Tables 4-45, 4-47, 4-52, 4-54."""
    if len(reg) != 64:
        raise ValueError("SD Status needs 64 bytes, got %d" % len(reg))
    cls = bits(reg, 447, 440)                           # SPEED_CLASS [447:440], Table 4-45
    return {
        "dat_bus_width": bits(reg, 511, 510),           # DAT_BUS_WIDTH [511:510]
        "secured_mode": bits(reg, 509, 509),            # SECURED_MODE [509]
        "sd_card_type": bits(reg, 495, 480),            # SD_CARD_TYPE [495:480]
        "protected_area": bits(reg, 479, 448),          # SIZE_OF_PROTECTED_AREA [479:448]
        "speed_class_code": cls,
        "speed_class": _SPEED_CLASS.get(cls),
        "performance_move": bits(reg, 439, 432),        # PERFORMANCE_MOVE [439:432]
        "au_size_code": bits(reg, 431, 428),            # AU_SIZE [431:428], Table 4-47
        "au_size": _AU_SIZE[bits(reg, 431, 428)],
        "erase_size": bits(reg, 423, 408),              # ERASE_SIZE [423:408]
        "erase_timeout": bits(reg, 407, 402),           # ERASE_TIMEOUT [407:402]
        "erase_offset": bits(reg, 401, 400),            # ERASE_OFFSET [401:400]
        "uhs_speed_grade": bits(reg, 399, 396),         # UHS_SPEED_GRADE [399:396], Table 4-52
        "uhs_au_size_code": bits(reg, 395, 392),        # UHS_AU_SIZE [395:392], Table 4-53
        "video_speed_class": bits(reg, 391, 384),       # VIDEO_SPEED_CLASS [391:384], Table 4-54
        "vsc_au_size": bits(reg, 377, 368),             # VSC_AU_SIZE [377:368]
        "sus_addr": bits(reg, 367, 346),                # SUS_ADDR [367:346]
        "app_perf_class": bits(reg, 339, 336),          # APP_PERF_CLASS [339:336]
        "performance_enhance": bits(reg, 335, 328),     # PERFORMANCE_ENHANCE [335:328]
        "wp_upc_support": bits(reg, 315, 315),          # WP_UPC_SUPPORT [315]
        "boot_partition_support": bits(reg, 314, 314),  # BOOT_PARTITION_SUPPORT [314]
        "discard_support": bits(reg, 313, 313),         # DISCARD_SUPPORT [313]
        "fule_support": bits(reg, 312, 312),            # FULE_SUPPORT [312]
    }


SDXC_MIN_SECTORS = 67_108_864       # section 5.3.3: the minimum SDXC user area, C_SIZE $00FFFF, (65535 + 1) * 1024 sectors


def card_class(ocr, csd):
    """SDSC, SDHC or SDXC: the OCR's CCS bit, then capacity, as SD_card_identify decides: SDXC from SDXC_MIN_SECTORS
    sectors up (section 5.3.3: "The Minimum user area size of SDXC Card is 67,108,864 sectors (32GB)", C_SIZE $00FFFF),
    SDHC below it. The CCS bit is valid only once the card's power-up routine is finished (OCR bit 31, Table 5-1); with
    that bit clear the class is unknown. With CCS clear the card is SDSC, and a structure-0 CSD with no OCR is SDSC,
    whatever the CSD's size. Otherwise a CSD the driver gives no size for is "unknown" too: a version 2.0 C_SIZE
    of $3F_FFFF (past the SDXC maximum $3F_FEFF), a version 1.0 READ_BL_LEN outside 9..11 (Table 5-8), or a structure
    the driver does not decode (2, 3). The class is the driver's, so it is read from the CSD by the driver's rules, not
    from what an instrument printed for a CSD the driver gives no size."""
    if ocr is not None:
        if not ocr["powerup_done"]:
            return "unknown"
        if not ocr["ccs"]:
            return "SDSC"
    elif csd is not None and csd["structure"] == 0:
        return "SDSC"
    if csd is None or csd.get("capacity_sectors") is None:
        return "unknown"
    if csd["structure"] == 1 and csd["c_size"] == 0x3FFFFF:
        return "unknown"
    if csd["structure"] == 0 and not 9 <= csd["read_bl_len"] <= 11:
        return "unknown"
    return "SDXC" if csd["capacity_sectors"] >= SDXC_MIN_SECTORS else "SDHC"


# ---------------------------------------------------------------------------------------------
# Parsing one transcript
# ---------------------------------------------------------------------------------------------

# The driver's DEBUG[CH_HSPEED] lines (src/micro_sd_fat32_fs.spin2, do_attempt_high_speed, probeHighSpeed and
# applyHighSpeed), each by the text it prints after its "[method]" tag. They are in a transcript only when the
# census was built with -D SD_DBG_HSPEED (its capability row says so in hs_traced).
_HS_EVIDENCE = (
    ("attempted", "[do_attempt_high_speed] Attempting high-speed mode"),
    ("claims", "[probeHighSpeed] High-speed (50 MHz) IS SUPPORTED"),
    ("not_offered", "[do_attempt_high_speed] Card does not support high-speed"),
    ("undetermined", "[do_attempt_high_speed] Could not determine high-speed support"),
    ("baseline_failed", "[do_attempt_high_speed] Baseline read FAILED"),
    ("switch_sent", "[applyHighSpeed] Sending CMD6 switch command"),
    ("switched", "[applyHighSpeed] Successfully switched to high-speed mode"),
    ("switch_failed", "[do_attempt_high_speed] Failed to switch to high-speed"),
    ("verify_reached", "[do_attempt_high_speed] SPI set to"),
    ("verify_unusable", "[do_attempt_high_speed] Verify sector holds one byte value"),
    ("verified", "[do_attempt_high_speed] VERIFIED - "),
)
# The two prefixes above match the driver's lines in both of their forms: the current one, which names the clock it
# set ("SPI set to 40_000_000 Hz, verifying", "VERIFIED - high-speed mode ACTIVE at 40_000_000 Hz"), and the one archived
# census logs carry ("SPI set to 50 MHz, verifying", "VERIFIED - 50 MHz high-speed mode ACTIVE").
# The driver's one verify-failure line carries its status: HS_VERIFY_MISMATCH (1) is a read that passed and differed
# from the baseline; any other status is a failed read.
_HS_VERIFY_FAILED = re.compile(r"\[do_attempt_high_speed\] VERIFICATION FAILED \((-?\d+)\)")
_HS_VERIFY_MISMATCH = 1
# Phrases of the driver before its High-Speed entry chose a read delay per card group: archived census logs carry
# them. They are read, but are not phrases the current driver prints.
_HS_EVIDENCE_LEGACY = (
    ("verify_failed", "[do_attempt_high_speed] Verify read FAILED at 50 MHz"),
    ("mismatch", "[do_attempt_high_speed] VERIFICATION FAILED - "),
)
# Where a failed attempt stopped, from the evidence: 1 the card was not asked or declined, 2 the baseline read
# failed, 3 the switch failed, 4 the card switched and the verify read or comparison failed.
_HS_STAGE_OF = {"not_offered": 1, "undetermined": 1, "baseline_failed": 2, "verify_unusable": 2, "switch_failed": 3,
                "verify_failed": 4, "mismatch": 4}


# The crc_hs value every card of the D1 set showed (plan section 4.2's stage-4 cards; the stage-4 rows of the August
# CARD-STATE.md, kept in DOCs/cards/archive/catalog-2026-08-24/ once the catalog is written): 2 retries and 3
# mismatches, one verify read whose every attempt (MAX_READ_CRC_RETRIES, 3, in src/micro_sd_fat32_fs.spin2) failed its
# CRC.
D1_CRC_HS = "2/3"


def is_d1_fingerprint(crc_hs):
    """The shared fingerprint of the open driver defect D1 (the stage-4 half-bit displacement, plan section 4.2): the
    crc_hs field exactly as the D1 cards printed it, D1_CRC_HS. Any other text, a verify that failed with other CRC
    counts, with none, or a field that is not two decimals, is not the fingerprint: the card keeps its crc_hs CANARY."""
    return crc_hs == D1_CRC_HS


def psn_text(raw):
    """(valid, text) of a printed PSN: '$' and '_' stripped; valid only when what is left is exactly 8 hex digits.
    An invalid value is reported by the caller, never taken as a serial number."""
    t = raw.strip().replace("_", "").lstrip("$")
    return bool(re.fullmatch(r"[0-9A-Fa-f]{8}", t)), t.upper().rjust(8, "0")


# The lines an instrument prints once (besides CLOCK, CATALOG-CARD, the two capability and probe rows, every HS-LOAD word but
# progress and the phases, CAPACITY and the REG- lines, which parse_log() checks where it reads them). CAP-PROGRESS,
# CAP-PROBE and CAP-ALIAS are printed many times and are not in the list.
_CENSUS_TAGGED = re.compile(r"^(CLOCK|CENSUS-ARMS|CARD-DRV|HS-VERIFY-SECTOR|CATALOG-CARD|CATALOG-ROW|STOP):")
_CENSUS_TAG_END = re.compile(r"\scard=\d+\s*$")
_SINGLE_LINE_KINDS = re.compile(r"^(CAP-(?:PLAN|PREFILL|READBACK|LATTICE|SUMMARY|ERRORS|WITNESS|SELFCHECK|CLOSED)|CARD|STOP|CENSUS-ARMS|"
                                r"CARD-DRV|MBR-READ|VBR-READ|IDENTIFY-RESULT|ID-READ|HS-VERIFY-SECTOR|CENSUS-NOINIT|L1|L3|L4|"
                                r"CRC-SCAN|SILICON-KEY|CARD-ID):")


def parse_log(path):
    """Everything a CATALOG transcript can tell, from any one instrument. Missing things are absent.

    Every instrument prints each of its single-line kinds once. A second line of a kind that says something else is
    recorded in f["repeated"] (the later line's value is the one kept, and neither can be trusted), a REG- line with a
    token that is not '$hh' or a byte count its register does not have in f["damaged_reg"] (and no bytes are kept for
    it), and a CATALOG-CARD psn= and an L1 SN: that differ in f["psn_conflict"]; transcript_unfit() refuses all three (the
    third through the L1 claim) and check_step() names each. A census line that does not end in card=<n> (CLOCK:,
    CARD-DRV:, HS-VERIFY-SECTOR:, CATALOG-CARD:, a CATALOG-ROW of instr=census, STOP:) is recorded in f["cut_line"];
    transcript_unfit() refuses the transcript for it and check_step() names it."""
    lines = read_lines(path)
    f = {"path": path, "lines": lines, "regs": {}, "rows": [], "answers": False, "hs_evidence": {}, "repeated": []}
    first = {}

    def once(kind, value):
        if kind not in first:
            first[kind] = value
        elif first[kind] != value and kind not in f["repeated"]:
            f["repeated"].append(kind)

    # a census ends CLOCK:, CARD-DRV:, HS-VERIFY-SECTOR:, CATALOG-CARD:, each CATALOG-ROW of instr=census and STOP: with
    # card=<n>, so a reader can tell that the line was printed to its end; one that does not end so was cut in capture
    # (or is older than the tag), and a value in it may read as a smaller one
    untagged = [line for line in lines
                if _CENSUS_TAGGED.match(line) and not _CENSUS_TAG_END.search(line)
                and (not line.startswith("CATALOG-ROW:") or kv(line).get("instr") == "census")]

    hs_stage = 0
    for line in lines:
        m = re.match(r"^REG-([A-Z0-9-]+):\s*(.*)$", line)
        if m:
            name, rest = m.group(1), m.group(2)
            if name == "CRC7":
                once("REG-CRC7", rest)
                f["reg_crc7"] = ints(rest)
            else:
                reg = strict_reg(rest, REG_LENGTHS.get(name))
                if reg is None:
                    f.setdefault("damaged_reg", []).append(name)
                else:
                    once("REG-" + name, tuple(reg))
                    f["regs"][name] = reg
            continue
        m = re.match(r"^CLOCK:\s*([0-9_]+)", line)
        if m:
            once("CLOCK", num(m.group(1)))
            f["clock_hz"] = num(m.group(1))
            continue
        if line.startswith("CATALOG-CARD:"):
            card = kv(line)
            once("CATALOG-CARD", card)
            f["catalog_card"] = card
            f["tool"] = card.get("tool")
            if "psn" in card:
                valid, text = psn_text(card["psn"])
                if valid:
                    f["psn"] = text
                else:
                    f["psn_invalid"] = card["psn"]          # never taken as a serial number; the L1 line's SN may still be
            if card.get("cid") == "unread":
                f["cid_unread"] = True
            if "sysclk" in card and "clock_hz" not in f and dec(card["sysclk"]) is not None:
                f["clock_hz"] = dec(card["sysclk"])
            continue
        if line.startswith("CATALOG-ROW:"):
            row = kv(line)
            f["rows"].append(row)
            if row.get("op") == "capability":
                once("capability row", row)
                f["capability"] = row
            elif row.get("op") == "probe":
                once("probe row", row)
                f["probe"] = row
            continue
        m = _SINGLE_LINE_KINDS.match(line)
        if m:
            once(m.group(1), line)
        for name, text in _HS_EVIDENCE + _HS_EVIDENCE_LEGACY:
            if text in line:
                f["hs_evidence"][name] = True
                hs_stage = max(hs_stage, _HS_STAGE_OF.get(name, 0))
        vm = _HS_VERIFY_FAILED.search(line)
        if vm:
            name = "mismatch" if int(vm.group(1)) == _HS_VERIFY_MISMATCH else "verify_failed"
            f["hs_evidence"][name] = True
            hs_stage = max(hs_stage, _HS_STAGE_OF[name])
        if line.startswith("HS-LOAD:"):
            body = line[len("HS-LOAD:"):].strip()
            word = body.split(" ", 1)[0]
            entry = ints(body)
            f.setdefault("load_lines", []).append(body)
            if word != "progress" and "phase" not in kv(body):
                once("HS-LOAD " + word, body)
            for key, value in entry.items():
                f.setdefault("load_kv", {}).setdefault(key, []).append(value)
            if word == "skipped":
                f["load_skipped"] = entry
            elif word == "summary":
                f["load_summary"] = entry
            elif word == "multiblock":
                f["load_multiblock"] = entry
            elif word == "begin":
                f["load_begin"] = entry
            elif word == "scratch":
                f["load_scratch"] = entry
            elif word == "first_mismatch":
                f["load_first_mismatch"] = entry
            elif word == "clock":
                f["load_clock"] = entry
            elif word == "returned":
                f["load_returned"] = entry
            elif word == "geometry":
                f["load_geometry"] = entry
            elif word == "prefill":
                f["load_prefill"] = entry
            elif word == "known_answer":
                f["load_known_answer"] = entry
                f["load_known_answer_skipped"] = kv(body).get("skipped")      # a word: ints() leaves it out
            elif word == "progress":
                pass                                  # keeps the log growing for the runner's silence watchdog; no verdict
            elif word == "retries":
                f["load_retries"] = entry
            elif word == "read_records":
                f["load_read_records"] = entry
                f["load_read_records_fields"] = kv(body)     # every key the line carries, a word-valued one included
            elif word == "card_wedged":
                f["load_card_wedged"] = kv(body)     # at= and call= are words: the line is kept as its text values
            elif word == "default_reread":
                f["load_default_reread"] = entry
                f["load_default_reread_skipped"] = kv(body).get("skipped")
            elif "phase" in kv(body):
                f.setdefault("load_phases", []).append(
                    {k: (int(v) if _DECIMAL.fullmatch(v) else v) for k, v in kv(body).items()})
            elif word == "closed":
                f["load_closed"] = entry
        elif line.startswith("CAPACITY:"):
            once("CAPACITY", line)
            cap = kv(line)
            claimed, verified = dec(cap.get("claimed")), dec(cap.get("verified-to"))
            if claimed is None or verified is None:
                f["capacity"] = {}
            else:
                f["capacity"] = {"claimed": claimed, "verified_to": verified, "wrap": cap.get("wrap"), "stopped": cap.get("stopped")}
                for key in ("held", "first_fail_lba", "proof", "probes", "total"):
                    if key in cap:
                        f["capacity"][key] = dec(cap[key]) if _DECIMAL.fullmatch(cap[key].replace("_", "")) else cap[key]
                m = re.search(r"\bheld=([0-9_]+) of ([0-9_]+)", line)        # "held=<n> of <total>"
                if m:
                    f["capacity"]["held"], f["capacity"]["total"] = dec(m.group(1)), dec(m.group(2))
        elif line.startswith("CARD-REFUSED:"):
            f["card_refused"] = kv(line).get("reason", "unstated")
        elif line.startswith("CAP-READBACK:"):
            f["cap_readback"] = ints(line)
        elif line.startswith("CAP-LATTICE:"):
            f["cap_lattice"] = ints(line)
        elif line.startswith("CAP-PREFILL:"):
            f["cap_prefill"] = ints(line)
        elif line.startswith("CAP-SELFCHECK:"):
            f["cap_selfcheck"] = kv(line)
        elif line.startswith("CAP-CLOSED:"):
            f["cap_closed"] = ints(line)
        elif line.startswith("CAP-SUMMARY:"):
            f["cap_summary"] = ints(line)
        elif line.startswith("CAP-PLAN:"):
            f["cap_plan"] = ints(line)
        elif line.startswith("CAP-ERRORS:"):
            f["cap_errors"] = ints(line)
        elif line.startswith("CAP-WITNESS:"):
            f["cap_witness"] = ints(line)
        elif line.startswith("CARD:") and "psn=" in line:
            valid, text = psn_text(kv(line)["psn"])
            if "build" in kv(line):
                f["instrument_build"] = kv(line)["build"]
            if valid:
                f["instrument_psn"] = text
            else:
                f["instrument_psn_invalid"] = kv(line)["psn"]
        elif line.startswith("CAP-ALIAS:"):
            f["cap_alias"] = line
        if line.startswith("CARD-DRV:"):
            f["card_drv"] = ints(line)
            if re.match(r"^CARD-DRV:\s*unknown\b", line):
                f["card_drv_unknown"] = True
        elif line.startswith("MBR-READ:"):
            f["mbr_read"] = ints(line).get("status", -1)           # a status that is not a number is not a success
        elif line.startswith("VBR-READ:"):
            if re.match(r"^VBR-READ:\s*skipped\b", line):
                f["vbr_skipped"] = ints(line).get("reason", -1)
            else:
                f["vbr_read"] = ints(line)
        elif line.startswith("CENSUS-NOINIT:"):
            f["noinit"] = ints(line)
        elif line.startswith("IDENTIFY-RESULT:"):
            f["identify_result"] = ints(line)
        elif line.startswith("ID-READ:"):
            f["id_read"] = {k: int(v) if _DECIMAL.fullmatch(v) else v for k, v in kv(line).items()}
        elif line.startswith("STOP:"):
            f["stop"] = ints(line)
        elif line.startswith("CENSUS-ARMS:"):
            f["census_arms"] = ints(line)            # the questions the census build asks beyond the registers
        elif line.startswith("READS-FAILED:"):
            f["reads_failed_names"] = line.split(":", 1)[1].split()
        elif line.startswith("HS-VERIFY-SECTOR:"):
            f["hs_verify_sector"] = ints(line)
        elif re.match(r"^(CID|SCR|CSD|SDSTAT|CMD6|CMD6SW|OCR)-READ:", line):    # a register read that failed: no REG- line follows
            f.setdefault("read_failed", {})[line.split("-", 1)[0]] = ints(line).get("status", -1)
        elif re.match(r"^[A-Z][A-Z0-9-]*-TRUNCATED\b", line):      # CENSUS-TRUNCATED, HS-LOAD-TRUNCATED, CAP-TRUNCATED
            f["truncated"] = True
        m = re.match(r"^C1: (\S+) ([0-9_]+)MB SN:\$([0-9A-Fa-f_]+)\s+probe miso=(\d) resp=(\d) flush=([0-9_]+)", line)
        if m:
            # flush= is the init busy wait's microseconds in a census of the current driver and the recovery flush
            # clocks in an archived one; the field is kept as read and named once the probe row says which (below)
            f["c1"] = {"pnm": m.group(1), "mb": num(m.group(2)), "sn": num("$" + m.group(3)),
                       "miso": int(m.group(4)), "resp": int(m.group(5)), "flush_field": num(m.group(6))}
        m = re.match(r"^L1: (.*) SN:\$([0-9A-Fa-f_]+) (\d{4}/\d\d)\s*$", line)
        if m:
            f["l1"] = line
            f["l1_head"] = m.group(1)
            f["l1_psn"] = m.group(2).replace("_", "").upper().rjust(8, "0")
            f["answers"] = True
            if "psn" not in f:
                f["psn"] = f["l1_psn"]
        m = re.match(r"^L3: CSD claims TRAN_SPEED = (\d+) MHz(?: \(raw \$[0-9A-Fa-f]{2}(?:, reserved)?\))?; "
                     r"cardWarnings\(\) = \$([0-9A-Fa-f]{2})", line)
        if m:
            f["l3"] = line
            f["l3_tran_mhz"] = int(m.group(1))
            f["warnings"] = int(m.group(2), 16)
        m = re.match(r"^L3: CSD unread; cardWarnings\(\) = \$([0-9A-Fa-f]{2})", line)
        if m:
            f["l3"] = line                    # no l3_tran_mhz: the card made no claim that was read
            f["warnings"] = int(m.group(1), 16)
        m = re.match(r"^L4: command-CRC (\S+) \(probe=(\d+)\); capabilities=\$([0-9A-Fa-f]{2}), "
                     r"warnings=\$([0-9A-Fa-f]{2})", line)
        if m:
            f["l4"] = line
            f["crc_verdict"] = m.group(1)
            f["crc_probe"] = int(m.group(2))
            f["caps"] = int(m.group(3), 16)
            f.setdefault("warnings", int(m.group(4), 16))
        m = re.match(r"^CRC-SCAN: probe=(\d+) verdict=(\S+) caps=\$([0-9A-Fa-f]{2}) warnings=\$([0-9A-Fa-f]{2})", line)
        if m:
            f["crc_scan"] = line
            f["crc_verdict"] = m.group(2)
        for key in ("SILICON-KEY", "CARD-ID"):
            if line.startswith(key + ":"):
                f[key.lower().replace("-", "_")] = line.split(":", 1)[1].strip()
        m = re.match(r"^init replies: CMD12 (\$[0-9A-Fa-f_]+|none), CMD0 tries ([0-9_]+) replies \$([0-9A-Fa-f_]+) "
                     r"last (\$[0-9A-Fa-f_]+|none), probe \$([0-9A-Fa-f_]+)", line)
        if m:
            # "none" is a step init never reached (the driver's -1); $FF is a step that drew no reply at all
            f["init_replies"] = {"cmd12": None if m.group(1) == "none" else num(m.group(1)), "tries": num(m.group(2)),
                                 "replies": num("$" + m.group(3)), "last": None if m.group(4) == "none" else num(m.group(4)),
                                 "probe": num("$" + m.group(5)), "line": line}
        m = re.match(r"^init notes: count ([0-9_]+), last cause (-?[0-9_]+) on CMD(-?[0-9_]+) byte "
                     r"\$([0-9A-Fa-f_]+), busy waits before a command ([0-9_]+)", line)
        if m:
            f["init_notes"] = {"count": num(m.group(1)), "cause": num(m.group(2)), "op": num(m.group(3)),
                               "byte": num("$" + m.group(4)), "waits": num(m.group(5)), "line": line}
        # An older driver's identify printed a "recovery:" line (its recovery ladder's record); the driver has no
        # ladder now, and the line is not read.
        m = re.match(r"^initCardOnly\(\) failed: error (-?\d+)", line)
        if m:
            f["init_error"] = int(m.group(1))
        m = re.match(r"^C4: read us  A\(512/32K\)=([0-9_]+)/([0-9_]+)  B=([0-9_]+)/([0-9_]+)  C=([0-9_]+)/([0-9_]+)", line)
        if m:
            vals = [num(x) for x in m.groups()]
            f["abc"] = {"A": vals[0:2], "B": vals[2:4], "C": vals[4:6]}
        if line.startswith("instrument ok"):
            f["instrument"] = "ok"
        elif line.startswith("instrument BROKEN"):
            f["instrument"] = "BROKEN: " + line.split(":", 1)[1].strip() if ":" in line else "BROKEN"
        if "FORMAT SUCCESSFUL" in line:
            f["format_success"] = True
        if "FORMAT FAILED" in line:
            f["format_failed"] = True
        m = re.search(r"Sectors/cluster:\s*(\d+)", line)
        if m:
            f["spc"] = int(m.group(1))
        # A clock is read from the CLOCK line, the CATALOG-CARD sysclk and the framework's own "* CLOCK: clkfreq=" line, never
        # from a clkfreq= any other line happens to carry.
        m = re.match(r"^\* CLOCK: clkfreq=([0-9_]+)", line)
        if m and "clock_hz" not in f:
            f["clock_hz"] = num(m.group(1))
        if "[SYSTEM] Timeout expired" in line or "run_test.sh HANG SIGNATURE" in line or "run_test.sh SILENCE STOP" in line:
            f["hang"] = line
        if re.search(r"HANG SIGNATURE: ", line):
            f["hang"] = line
        if line == "END_SESSION":
            f["end_session"] = True
    # pnut-term-ts does not write the program's END_SESSION line to the log: it writes its own line saying it saw the
    # marker. That line carries no Cog prefix, so a program printing the same text (which arrives as "CogN ...") is not
    # taken for it.
    if any(_TS.sub("", raw).startswith(_TERMINAL_END_MARKER) for raw in raw_lines(path)):
        f["end_session"] = True
    f["hs_stage"] = hs_stage
    if untagged and (f.get("tool") == "card_census" or any(r.get("instr") == "census" for r in f["rows"])):
        f["cut_line"] = untagged[0]
    if f.get("l1_psn") and f.get("psn") and f["l1_psn"] != f["psn"]:
        f["psn_conflict"] = (f["psn"], f["l1_psn"])         # the CATALOG-CARD psn= and the L1 SN: name two cards
    # An identify that prints IDENTIFY-RESULT says in it whether the card answered; an L1 line alone is not that.
    result = f.get("identify_result")
    if result is not None and result.get("answers") != 1:
        f["answers"] = False
    # The C1 line's flush= field, named by the measure the transcript's probe row carries: busy_us (current driver) or
    # flush_clocks (an archived transcript, whose flush_extra row says so). With no probe row it stays unnamed.
    if "c1" in f:
        field = f["c1"].pop("flush_field")
        if "busy_us" in f.get("probe", {}):
            f["c1"]["busy_us"] = field
        elif "flush_extra" in f.get("probe", {}):
            f["c1"]["flush_clocks"] = field
        else:
            f["c1"]["flush_field"] = field
    return f


def decode_regs(f):
    """Decode every register the transcript carries."""
    out = {}
    regs = f.get("regs", {})
    for name, func in (("CID", decode_cid), ("CSD", decode_csd), ("SCR", decode_scr), ("OCR", decode_ocr)):
        if name in regs and regs[name]:
            try:
                out[name.lower()] = func(regs[name])
            except ValueError as exc:
                out[name.lower() + "_error"] = str(exc)
    if "SDSTAT-LO" in regs and "SDSTAT-HI" in regs:
        try:
            out["sdstat"] = decode_sdstat(regs["SDSTAT-LO"] + regs["SDSTAT-HI"])
        except ValueError as exc:
            out["sdstat_error"] = str(exc)
    return out


# ---------------------------------------------------------------------------------------------
# Suite transcripts (run_test.sh's logs of SD_RT_* suites)
# ---------------------------------------------------------------------------------------------

_TEST_HDR = re.compile(r"^\* Test #([0-9_]+): (.*)$")
_FAIL_PATTERNS = (
    re.compile(r"^-> ([A-Z]+ )*FAIL"),
    re.compile(r"^-> Sub-FAIL"),
    re.compile(r"^SETUP FAILED"),
    re.compile(r"^\* +BAD TEST COUNTS"),
    re.compile(r"^\* [0-9_]+ Tests - Pass: [0-9_]+, Fail: [1-9]"),
    re.compile(r"^\* HANG SIGNATURE: "),
    re.compile(r"STACK GUARD VIOLATION"),
)


# The lines the framework prints and scores as one failure each, apart from any failed test: "*  EXPECT MISMATCH: ..."
# and "*  CLOCK MISMATCH ...". (Its other additions to the Fail count -- ledger writers, helper stacks, cogs left running,
# BAD TEST COUNTS -- add a count that is not one per line, and stay a disagreement the runner reports.)
_EXTRA_FAIL_LINE = re.compile(r"^\*\s+(EXPECT|CLOCK) MISMATCH")


def suite_facts(f):
    """Failed tests (number, title), NOT RUN count and the totals line of a suite transcript."""
    cur = None
    failed = []
    seen = set()
    markers = []
    marker_tests = []
    not_run = 0
    extra_fail = 0
    totals = None
    for line in f["lines"]:
        m = _TEST_HDR.match(line)
        if m:
            cur = (num(m.group(1)), m.group(2))
            continue
        if re.match(r"^-> FAIL\b", line) and not re.match(r"^-> FAIL \(test #", line):
            if cur and cur[0] not in seen:
                seen.add(cur[0])
                failed.append(cur)
        m = re.match(r"^-> FAIL \(test #([0-9_]+) re-scored", line)
        if m:
            n = num(m.group(1))
            if n not in seen:
                seen.add(n)
                title = cur[1] if cur and cur[0] == n else ""
                failed.append((n, title))
        if re.match(r"^-> NOT RUN", line):
            not_run += 1
        # The framework adds one failure to the totals line's Fail count for each of these lines (isp_rt_utilities.spin2
        # checkExpectation() and the CLOCK MISMATCH checks in the totals), though no test of the run failed.
        if _EXTRA_FAIL_LINE.match(line):
            extra_fail += 1
        m = re.match(r"^\* ([0-9_]+) Tests - Pass: ([0-9_]+), Fail: ([0-9_]+)", line)
        if m:
            totals = (num(m.group(1)), num(m.group(2)), num(m.group(3)))
        if any(p.search(line) for p in _FAIL_PATTERNS):
            markers.append(line)
            marker_tests.append((line, cur[0] if cur else None))
    return {"failed": failed, "not_run": not_run, "totals": totals, "markers": markers, "marker_tests": marker_tests,
            "extra_fail": extra_fail}


# ---------------------------------------------------------------------------------------------
# The expectation table
# ---------------------------------------------------------------------------------------------


def load_expect(path=None):
    path = path or EXPECT_PATH
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def norm_psn(text):
    """8 upper-case hex digits from '$0000_0F14', '0xF14', 'f14', ..."""
    t = text.strip().upper().replace("_", "")
    if t.startswith("$"):
        t = t[1:]
    if t.startswith("0X"):
        t = t[2:]
    if not re.fullmatch(r"[0-9A-F]{1,8}", t):
        raise ValueError("not a PSN: %r" % text)
    return t.rjust(8, "0")


def cap_int(cap, key):
    """A capability- or probe-row field as an int, or None when it is absent or not a decimal number: an absent field
    is never read as 0."""
    return dec(cap.get(key)) if cap else None


BUSY_CEILING_US = 500000    # the init busy wait's ceiling: a busy_us at or above it is censored, "at least this"
FLUSH_SATURATED = 65536     # the old recovery flush's saturation: a flush_extra at or above it is censored


def probe_busy(probe):
    """(value, legacy) from a census probe row. value is busy_us, the microseconds the init's busy wait ran (0 when no
    wait ran; BUSY_CEILING_US and above is censored), with legacy False. An archived transcript carries flush_extra
    instead, the recovery flush clocks of an earlier driver: a different measure in a different unit, returned with
    legacy True so it is never mixed with busy_us. (None, False) when the row holds neither."""
    value = cap_int(probe, "busy_us")
    if value is not None:
        return value, False
    value = cap_int(probe, "flush_extra")
    return value, value is not None


def busy_cell(probe):
    """The table cell for a probe row's busy figure: '?' when absent, '**500000+**' when censored, and an archived
    transcript's flush clocks labelled as such."""
    value, legacy = probe_busy(probe)
    if value is None:
        return "?"
    if legacy:
        return ("**65536+**" if value >= FLUSH_SATURATED else str(value)) + " flush clks (old)"
    return "**500000+**" if value >= BUSY_CEILING_US else str(value)


SCR_BUS_WIDTHS_REQUIRED = 0b0101    # SD_BUS_WIDTHS bits 0 (1 bit) and 2 (4 bit): "any SD Card shall set at least bits 0 and 2"


def scr_valid(scr):
    """True for an SCR that can be the card's: eight bytes whose SD_BUS_WIDTHS (SCR[51:48], Table 5-21) has bits 0 and 2
    set, since every card that meets the specification supports the 1-bit and 4-bit buses and "shall set at least bits 0 and 2 (SD_BUS_WIDTH=
    "0101")" (section 5.6). An SCR that fails that, an all-zero one included, is a failed or misdelivered read, not the
    card's register, and says nothing of its SD_SPEC; an identify or a catalog pass census that prints one is a CANARY.
    harvest_catalog.sh holds the same rule."""
    return bool(scr) and len(scr) == 8 and (bits(scr, 51, 48) & SCR_BUS_WIDTHS_REQUIRED) == SCR_BUS_WIDTHS_REQUIRED


def scr_spec(census):
    """SD_SPEC (SCR[59:56]) of the transcript's SCR, or None when the SCR was not read, is damaged (parse_log keeps no
    bytes for a damaged REG-SCR line) or is not valid (scr_valid(): an all-zero SCR included)."""
    scr = census.get("regs", {}).get("SCR")
    if scr_valid(scr):
        return bits(scr, 59, 56)
    return None


def verify_sector_live(c):
    """True when the census's HS-VERIFY-SECTOR line is present and the sector holds at least two byte values: the
    high-speed verify then compared a sector that can tell a dead link from data. An absent line is not a pass."""
    distinct = need(c.get("hs_verify_sector"), "distinct_bytes")
    return distinct is not None and distinct >= 2


def hs_vocab(c):
    """The HS vocabulary from a census transcript, or None when the transcript does not show one (no capability row, one
    without hs_ok or hs_err, or an err=0 row whose valid SCR says SD_SPEC 1 or above with no hs_asked=1 to show the card
    was asked; the HS cell prints None as **?**): yes (verified over a sector that tells a dead link from data),
    unverified (hs_ok=1 without that), decline (hs_asked=1, its valid SCR says SD_SPEC 1 or above, and it said no), no-cmd6
    (its valid SCR says SD_SPEC 0: the driver sends it no CMD6, so it was never asked), unknown (the census holds no
    valid SCR: not read, damaged, or its SD_BUS_WIDTHS lacks bit 0 or bit 2, an all-zero SCR included, scr_valid();
    the card's SD_SPEC is not shown, so whether the driver asked it and was declined is not shown either: never a
    decline, never no-cmd6; a driver whose own SCR read failed reports a non-zero hs_err, which is an err row, not
    this), not-asked (the census says the driver did not ask), stageN, errN,
    disagree (the capability row contradicts itself: hs_ok and hs_active differ, or hs_ok=1 comes with a non-zero
    hs_err, as classify_hs() reads it). classify_hs() gives the same reading of the SCR: no-cmd6 is its "not asked",
    unknown its "unclassified".
    ("pre-2.0" is August's label, kept only where an archived August row is quoted.)"""
    cap = c.get("capability")
    if not cap:
        return None
    hs_ok, hs_err, active = cap_int(cap, "hs_ok"), cap_int(cap, "hs_err"), cap_int(cap, "hs_active")
    if hs_ok is None or hs_err is None:
        return None
    if active is not None and active != hs_ok:
        return "disagree"
    if hs_ok == 1 and hs_err != 0:
        return "disagree"
    if hs_ok == 1:
        return "yes" if verify_sector_live(c) else "unverified"
    if hs_err != 0:
        return "stage%d" % c["hs_stage"] if c.get("hs_stage") else "err%d" % hs_err
    if cap_int(cap, "hs_asked") == 0:
        return "not-asked"
    spec = scr_spec(c)
    if spec is None:
        return "unknown"
    if spec == 0:
        return "no-cmd6"
    if cap_int(cap, "hs_asked") != 1:
        return None                     # a decline needs hs_asked=1 to show the card was asked (classify_hs's rule)
    return "decline"


LOAD_PHASES = ("single_write", "multi_write", "single_read", "multi_read", "xmulti_read", "xsingle_read")
LOAD_DEFAULT_HZ = 25_000_000          # the rate the arm hands the card back at (SD_hs_load_arm DEFAULT_HZ)
# the read_records counts of reads a driver record flagged (SD_hs_load_arm THE READ RECORDS); each above 0 is a failure
LOAD_READ_RECORD_FLAGS = ("fail_path_5", "status_unverified", "reply_fault", "cmd23_lost")


def load_judgement(load):
    """The load arm's verdict from its machine lines: (verdict, failures, unproven). The verdict is True clean, False a
    failure the card showed, None no measurement or one that cannot be trusted. failures are what the card did wrong;
    unproven is every required line or value that is absent or wrong, so that nothing is clean by omission."""
    if load is None:
        return None, [], ["no load-arm transcript"]
    if "load_skipped" in load and "load_summary" not in load:
        return None, [], ["the arm did not run a load"]
    phases = load.get("load_phases", [])
    summary = load.get("load_summary")
    if not phases and summary is None:
        return None, [], ["no phase or summary line"]
    failures, unproven = [], []
    for ph in phases:
        if (need(ph, "errors") or 0) > 0 or (need(ph, "mismatch_sectors") or 0) > 0:
            failures.append("phase %s: errors=%s first_err=%s mismatch_sectors=%s"
                            % (ph.get("phase"), ph.get("errors"), ph.get("first_err"), ph.get("mismatch_sectors")))
    if summary and ((need(summary, "mismatch_sectors") or 0) > 0 or (need(summary, "mismatch_bytes") or 0) > 0):
        failures.append("summary: mismatch_sectors=%s mismatch_bytes=%s"
                        % (summary.get("mismatch_sectors"), summary.get("mismatch_bytes")))
    retries = load.get("load_retries")
    if retries is not None:
        for key, value in sorted(retries.items()):
            if value != 0:
                failures.append("the driver retried: %s=%d" % (key, value))
    # the driver's records of each multi-block read in the phases (the arm's THE READ RECORDS): a read one of them flags
    # returned its data and is still the card misbehaving at that clock, as a retry is. A line without cmd13_unreliable
    # is not the arm's whole line, and is read as no line (below).
    records = load.get("load_read_records")
    if records is not None and "cmd13_unreliable" not in load.get("load_read_records_fields", {}):
        records = None
    if records is not None:
        for key in LOAD_READ_RECORD_FLAGS:
            value = need(records, key)
            if value is not None and value != 0:
                failures.append("the driver's read records flag %d multi-block read(s): %s=%d" % (value, key, value))
    for value in load.get("load_kv", {}).get("clock_dropped", []):
        if value != 0:
            failures.append("the clock dropped out of high speed (clock_dropped=%d)" % value)
    wedged = load.get("load_card_wedged")
    if wedged is not None:
        # printed once, at the first E_CARD_WEDGED after the switch, wherever it came: a phase, the return to the default
        # rate or the close-down; it is the card's result in each
        failures.append("the card wedged at=%s call=%s" % (wedged.get("at", "absent"), wedged.get("call", "absent")))
    else:
        # once the card has wedged the arm does not make the default-rate re-read and known-answer calls: it prints those
        # lines with skipped=wedged, and that is the card's failure, not a measurement that was left out
        for name, key in (("default-rate re-read", "load_default_reread_skipped"),
                          ("known-answer", "load_known_answer_skipped")):
            if load.get(key) == "wedged":
                failures.append("the card wedged (the %s line says skipped=wedged)" % name)
                break
    reread = load.get("load_default_reread")
    if (need(reread, "mismatch_sectors") or 0) > 0 or (need(reread, "errors") or 0) > 0:
        failures.append("the default-rate re-read differs from what was written or failed (mismatch_sectors=%s errors=%s): "
                        "the write side" % (reread.get("mismatch_sectors"), reread.get("errors")))
    known = load.get("load_known_answer")
    known_write, known_read = need(known, "write"), need(known, "read")
    if known_write is not None and known_read is not None and (known_write != 0 or known_read != 0):
        # the arm writes and reads the known answer after the high-speed phases, at the default rate it handed the card
        # back at: a transfer error there is the card's (a byte difference with both transfers returned is the arm's own
        # fault, below)
        failures.append("the known-answer write/read at the default rate, after the high-speed phases, returned an error "
                        "(write=%d read=%d)" % (known_write, known_read))
    clock = load.get("load_clock")
    if clock is not None and clock.get("active_end") == 0:
        failures.append("the card was out of high speed when the load ended (active_end=0)")

    # what is needed before a measurement can be called clean
    if load.get("instrument") != "ok":
        unproven.append("the load instrument says %s" % load.get("instrument", "nothing"))
    if load.get("truncated"):
        unproven.append("a *-TRUNCATED line: the transcript is incomplete")
    if load.get("hang"):
        unproven.append("the run hung or fell silent")
    names = sorted(ph.get("phase") for ph in phases)
    if names != sorted(LOAD_PHASES):
        unproven.append("the six phases %s are not each reported once (got %s)" % (", ".join(LOAD_PHASES), ", ".join(map(str, names)) or "none"))
    if summary is None:
        unproven.append("no summary line")
    else:
        for key in ("written", "read", "bytes_compared"):
            if (need(summary, key) or 0) <= 0:
                unproven.append("summary %s=%s: nothing was moved or compared" % (key, summary.get(key, "absent")))
        for key in ("mismatch_sectors", "mismatch_bytes"):
            if need(summary, key) is None:
                unproven.append("summary %s is absent or not a number: a mismatch is not ruled out" % key)
    for ph in phases:
        if "skipped" in ph:
            continue
        for key in ("sectors", "errors", "first_err", "mismatch_sectors", "hz"):
            if need(ph, key) is None:
                unproven.append("phase %s: %s is absent or not a number" % (ph.get("phase"), key))
        if (need(ph, "sectors") or 0) <= 0:
            unproven.append("phase %s moved no sector (sectors=%s) and does not say it was skipped" % (ph.get("phase"), ph.get("sectors")))
    if retries is not None:
        for key in ("crc_mismatch", "read_retry", "write_retry"):
            if need(retries, key) is None:
                unproven.append("retries %s is absent or not a number: a retry is not ruled out" % key)
    begin = load.get("load_begin")
    if begin is None or need(begin, "cmd_crc") is None:
        unproven.append("no begin line with cmd_crc: whether a command could have been misaddressed unseen is not stated")
    mb = load.get("load_multiblock")
    if mb is None:
        unproven.append("no multiblock line: nothing shows the multi-block commands ran")
    else:
        for kind in ("write", "read"):
            runs, seen = mb.get(kind + "_runs"), mb.get(kind + "_observed")
            if runs is None or seen is None or runs <= 0 or seen != runs:
                unproven.append("multi-block %s runs=%s observed=%s: the driver did not record each run" % (kind, runs, seen))
    if clock is None or "active_end" not in clock:
        unproven.append("no clock line with active_end")
    elif clock["active_end"] != 1 and not failures:
        unproven.append("active_end=%d" % clock["active_end"])
    if retries is None:
        unproven.append("no retries line: the driver's CRC retry counters were not read")
    if records is None:
        unproven.append("no read_records line with cmd13_unreliable: the driver's records of the multi-block reads were "
                        "not read")
    else:
        for key in ("reads",) + LOAD_READ_RECORD_FLAGS:
            if need(records, key) is None:
                unproven.append("read_records %s is absent or not a number: a flagged read is not ruled out" % key)
        # the arm counts a read in the records apart from the multi-block runs it counts, so the records cannot cover fewer
        # reads than there were multi-block read runs
        reads = need(records, "reads")
        read_runs = mb.get("read_runs") if mb is not None else None
        if reads is not None and isinstance(read_runs, int) and (reads < read_runs or (read_runs > 0 and reads == 0)):
            unproven.append("read_records reads=%d is below the multi-block read runs (read_runs=%d): the driver's records "
                            "were read for fewer of the multi-block reads than ran" % (reads, read_runs))
    if clock is None or "clock_dropped" not in clock or any("clock_dropped" not in ph for ph in phases):
        unproven.append("clock_dropped is not reported on the clock line and on every phase")
    for ph in phases:
        if "skipped" in ph:
            unproven.append("phase %s did not run (skipped=%s)" % (ph.get("phase"), ph["skipped"]))
    if known is None or need(known, "mismatch_bytes") is None:
        unproven.append("no known_answer line: no known answer crossed the card path")
    elif known_write is None or known_read is None:
        unproven.append("the known_answer line's write=%s read=%s is not a number: whether the transfer ran is not stated"
                        % (known.get("write", "absent"), known.get("read", "absent")))
    elif known_write != 0 or known_read != 0 or known["mismatch_bytes"] < 0:
        unproven.append("the known answer did not cross the card path (write=%s read=%s mismatch_bytes=%s): a transfer failed "
                        "and nothing was compared" % (known.get("write"), known.get("read"), known.get("mismatch_bytes")))
    elif known["mismatch_bytes"] > 0:
        # both transfers returned and the bytes differ: the arm calls that its own fault (instrument BROKEN), so it is
        # never read as the card's failure, whatever the verdict line says
        unproven.append("the known-answer sector read back %d different byte(s) with both transfers returned: the arm "
                        "reports that as its own fault, not the card's" % known["mismatch_bytes"])
    prefill = load.get("load_prefill")
    if need(prefill, "expected_match") is None or need(prefill, "errors") is None:
        unproven.append("no prefill line with expected_match and errors: nothing shows the region did not already hold the "
                        "expected patterns")
    elif prefill["expected_match"] != 0 or prefill["errors"] != 0:
        unproven.append("prefill expected_match=%d errors=%d: sectors already held the expected pattern, or the pre-fill failed; "
                        "a dropped write could read back as good" % (prefill["expected_match"], prefill["errors"]))
    if load.get("card_refused"):
        unproven.append("the arm refused the card (CARD-REFUSED: reason=%s)" % load["card_refused"])
    if need(reread, "mismatch_sectors") is None or need(reread, "errors") is None:
        unproven.append("no default_reread line with mismatch_sectors and errors")
    back = load.get("load_returned")
    if back is None or "spi_hz" not in back or "active" not in back:
        unproven.append("no returned line: the clock handed back at the end is not judged")
    elif not (0 < back["spi_hz"] <= LOAD_DEFAULT_HZ) or back["active"] != 0:
        unproven.append("the card was not handed back at the default rate (spi_hz=%d active=%d)" % (back["spi_hz"], back["active"]))
    scratch = load.get("load_scratch")
    if scratch is not None and (scratch.get("create", -1) < 0 or scratch.get("write") != 512 or scratch.get("sync") != 0):
        unproven.append("the scratch file failed (%s)" % " ".join("%s=%s" % kvp for kvp in sorted(scratch.items())))
    closed = load.get("load_closed")
    if closed is None:
        unproven.append("no closed line")
    elif any(need(closed, key) is None for key in ("close", "delete", "unmount", "stop")):
        unproven.append("the closed line lacks close, delete, unmount or stop: the close-out is not shown")
    elif any(v < 0 for v in closed.values()):
        unproven.append("the close-out failed (%s)" % " ".join("%s=%d" % kvp for kvp in closed.items()))
    trusted = load.get("instrument") == "ok" and not load.get("truncated")
    if failures and trusted:
        return False, failures, unproven
    if unproven:
        return None, failures, unproven
    return True, failures, unproven


def load_clean(load):
    """The load arm's verdict: True clean, False a failure the card showed, None no measurement or an unproven one."""
    return load_judgement(load)[0]


def classify_hs(census, load, expect_card=None):
    """The plan's high-speed class (section 4.2) and the reason, from the transcripts' own evidence: the census's
    capability row, the driver's high-speed trace lines (the stage a failed negotiation reached), its crc_hs
    window, and the load arm's result. August's label is never an input: expect_card is accepted so callers keep
    one signature, and is not read."""
    if census is None or "capability" not in census:
        return "unclassified", "no census transcript"
    if census.get("instrument") != "ok":
        return "unclassified", "census instrument %s" % census.get("instrument", "absent")
    if census.get("truncated"):
        return "unclassified", "the census transcript is truncated"
    cap = census["capability"]
    hs_ok, hs_err, active = cap_int(cap, "hs_ok"), cap_int(cap, "hs_err"), cap_int(cap, "hs_active")
    if hs_ok is None or hs_err is None or active is None:
        return "unclassified", "the capability row lacks hs_ok, hs_err or hs_active"
    if hs_ok != active:
        return "unclassified", "hs_ok=%d and hs_active=%d disagree" % (hs_ok, active)
    traced = cap_int(cap, "hs_traced") == 1
    spec = scr_spec(census)
    evidence = census.get("hs_evidence", {})
    if hs_ok == 1:
        if hs_err != 0:
            return "unclassified", "hs_ok=1 with hs_err=%d: the negotiation's result and its error disagree" % hs_err
        if not verify_sector_live(census):
            distinct = need(census.get("hs_verify_sector"), "distinct_bytes")
            if distinct is None:
                return "unclassified", "negotiated, but there is no HS-VERIFY-SECTOR line: nothing shows the verify sector could tell a dead link from data"
            return "unclassified", ("negotiated, but the verify read compared a sector of %d distinct byte value(s): a dead "
                                    "link reads the same" % distinct)
        verdict, failures, unproven = load_judgement(load)
        if verdict is True:
            return "holds", "negotiated, verified, load arm clean"
        if verdict is False:
            return "switches but misbehaves", "negotiated and verified, then the load arm failed: " + "; ".join(failures[:2])
        if load is not None and "load_skipped" in load:
            return "unclassified", "negotiated and verified; the load arm could not re-establish high speed"
        return "unclassified", "negotiated and verified; the load arm is not proven: " + "; ".join(unproven[:2])
    if cap_int(cap, "hs_asked") == 0 and hs_err == 0:
        return "not asked", "the census says the driver did not ask the card for high speed (hs_asked=0)"
    if hs_err == 0:
        if spec == 0:
            return "not asked", "SD 1.0x card (SD_SPEC 0): no CMD6, the driver does not ask"
        if spec is None:
            return "unclassified", ("the census holds no valid SCR (not read, damaged, or its SD_BUS_WIDTHS lacks bit 0 or "
                                    "bit 2, an all-zero SCR included): the card's SD_SPEC, and so whether it was asked, is "
                                    "not known")
        if cap_int(cap, "hs_asked") != 1:
            return "unclassified", "the census does not say the driver asked (no hs_asked=1): a decline is not shown"
        return "declines cleanly", "asked, the card said no, ERROR() 0"
    if not traced:
        return "unclassified", "high-speed error %d and the census was built without SD_DBG_HSPEED: the stage is not traced" % hs_err
    if evidence.get("verify_unusable"):
        return "unclassified", ("the verify sector holds one byte value, so the driver did not switch (error %d): the "
                                "card was not tried at High-Speed" % hs_err)
    if evidence.get("switch_failed"):
        return "claims and fails", "claims high speed and could not switch (stage 3, error %d)" % hs_err
    if evidence.get("verify_failed") or evidence.get("mismatch"):
        crc_hs = census.get("probe", {}).get("crc_hs")
        if is_d1_fingerprint(crc_hs):
            return "pending D1", ("switched, our verify read failed (error %d) with crc_hs %s: the shared D1 fingerprint"
                                  % (hs_err, crc_hs))
        return "switches but misbehaves", ("switched, then our verify read failed (error %d) with crc_hs %s, not the D1 "
                                           "fingerprint %s" % (hs_err, crc_hs, D1_CRC_HS))
    return "unclassified", "high-speed error %d, stage %s" % (hs_err, census.get("hs_stage") or "not reached")


# ---------------------------------------------------------------------------------------------
# Facts and step checks (the runner calls these)
# ---------------------------------------------------------------------------------------------

STEP_NAMES = {
    "1": "cold identify", "2": "format", "3a": "crc_validation", "3b": "register", "3c": "multiblock",
    "3d": "raw_sector", "3e": "mount", "3f": "lifecycle", "3g": "speed", "3h": "benchmark", "4": "census",
    "5": "high-speed load arm", "5b": "benchmark-hs", "6": "error_injection", "6b": "capacity check", "7": "closing identify",
}
IDENTIFY_STEPS = ("1", "7")
SUITE_STEPS = ("3a", "3b", "3c", "3d", "3e", "3f", "3g", "6")      # 3h and 5b, the benchmark's two runs, are judged by the runner
INSTRUMENT_STEPS = ("4", "5", "6b")
BENCHMARK_STEPS = ("3h", "5b")      # judged by the runner (catalog_pass.sh benchmark_judge); this checks the clock they ran at
CLOCK_EXPECT = {"1": "identify", "7": "identify", "4": "census", "5": "hs_load", "3h": "benchmark", "5b": "benchmark"}

# The only tests a card that sends a dummy data CRC may fail without it being the card's or the driver's fault: the ones
# whose premise is a real data CRC. Exact titles, by step, as the suites' utils.startTest() literals give them
# (test_catalog_generate.py holds each to its source file). Step 3a, the CRC suite, classifies the card's data-CRC kind
# itself and sets nothing aside. A title that is not listed is a CANARY, so a retitled test is never excused by accident.
DATA_CRC_SET_ASIDE = {
    "3b": (
        "Register reads report E_CRC_ERROR, with E_CRC_ERROR in ERROR(), when every attempt's CRC is corrupt, and a clean read follows",
        "Register reads recover from one corrupt CRC and return the register a clean read does",
        "A failed CSD read makes cardSizeSectors() return 0 with the CSD's error in ERROR()",
        "Register reads report E_CRC_ERROR, with E_CRC_ERROR in ERROR(), after every attempt when the received CRC is forced to $0001, $FFFE, $8000, $00FF or $FF00",
        "Register reads accept a received CRC forced to the placeholders $0000 and $FFFF, and return the bytes a clean read returns",
    ),
    "3e": (
        "Probe CRC mismatch does not leave sector 0 cached",
        "On a card with a real data CRC, that mount succeeds: sector 0 was re-read from the card",
    ),
}
DATA_CRC_SUITE_SOURCES = {"3b": "SD_RT_register_tests.spin2", "3e": "SD_RT_mount_tests.spin2"}


def is_gate_identify_step(step):
    """A read-only identify the runner runs between the steps: a write gate's (pre-<step>, before every write) and a
    recovery identify's (R<n>, after a hang)."""
    return step.startswith("pre-") or is_recovery_identify_step(step)


def is_recovery_identify_step(step):
    """The identify the runner runs after a hang (R<n>): its fresh card initialisation is the software recovery."""
    return re.fullmatch(r"R[0-9]+", step) is not None


def is_format_step(step):
    """Step 2, its retry, and the runner's reformats (rf1, rf-after-3c, rf2-retry ...)."""
    return step == "2" or step.startswith("2-") or step.startswith("rf")


def facts_of(step, path):
    """key=value facts about one transcript: what the runner decides from."""
    out = {}
    if not path or not os.path.isfile(path):
        out["readable"] = 0
        return out
    out["readable"] = 1
    f = parse_log(path)
    out["answers"] = 1 if f.get("answers") or "capability" in f else 0
    if "psn" in f:
        out["psn"] = f["psn"]
    if f.get("psn_invalid") is not None:
        out["psn_invalid"] = 1
    if "warnings" in f:
        out["warnings"] = f["warnings"]
    sd_spec = scr_spec(f)
    if sd_spec is not None:                          # only a valid SCR gives one (scr_valid(): an all-zero SCR does not)
        out["sd_spec"] = sd_spec
    if "clock_hz" in f:
        out["clock_hz"] = f["clock_hz"]
    out["instrument"] = f.get("instrument", "absent")
    if is_format_step(step):
        out["format_ok"] = 1 if f.get("format_success") and not f.get("format_failed") else 0
    if step == "4":
        cap = f.get("capability")
        out["hs_verified"] = 1 if cap and cap_int(cap, "hs_ok") == 1 and cap_int(cap, "hs_active") == 1 else 0
    if step in SUITE_STEPS:
        s = suite_facts(f)
        out["failed"] = len(s["failed"])
        out["not_run"] = s["not_run"]
    return out


def _dummy_crc(expect_card, cold):
    """(excused, disagreement): whether a failed real-CRC-premise test is set aside for a dummy data CRC, and, when the two
    sources do not agree, the CANARY text that says so. It takes the expectation table's dummy_crc flag AND this seating's
    cold identify showing CW_NO_DATA_CRC together. The warnings bit alone is the driver's own verdict: a driver that set
    it on a card with a real CRC would excuse exactly the tests that show it. The flag alone, over a cold identify whose
    bit is clear or with no cold identify, does not show the card sent a dummy CRC in this seating."""
    flag = bool(expect_card and expect_card.get("flags", {}).get("dummy_crc"))
    bit = None if cold is None or cold.get("warnings") is None else bool(cold["warnings"] & CW_NO_DATA_CRC)
    if flag and bit:
        return True, None
    if bit and not flag:
        return False, ("the cold identify shows CW_NO_DATA_CRC ($04) and catalog_expect.json has no dummy_crc flag for the card: "
                       "no failure is set aside")
    if flag and bit is False:
        return False, ("catalog_expect.json flags dummy_crc and the cold identify shows CW_NO_DATA_CRC clear: the card sent a real "
                       "CRC, so no failure is set aside")
    return False, None


def check_step(step, psn, path, run_exit, expect, cold_path=None, census_path=None):
    """The CANARY, PREMISE-INVALID and NOTE lines for one step's transcript. census_path is the step 4 transcript,
    which the load arm's step is judged against."""
    lines = []
    card = (expect or {}).get("cards", {}).get(psn)
    meta = (expect or {}).get("meta", {})

    def canary(text):
        lines.append("CANARY: %s step %s: %s" % (psn, step, text))

    if not path or not os.path.isfile(path):
        canary("no transcript was kept (run_test.sh exit %s)" % run_exit)
        return lines
    f = parse_log(path)
    cold = parse_log(cold_path) if cold_path and os.path.isfile(cold_path) else None
    ident = (card or {}).get("identify", {})

    # --- the clock every step ran at --------------------------------------------------------
    want_key = CLOCK_EXPECT.get(step) or ("identify" if is_gate_identify_step(step) else None)
    want_clock = meta.get("clock_hz", {}).get(want_key) if want_key else None
    if want_clock is not None:
        got = f.get("clock_hz")
        if got is None:
            if step in INSTRUMENT_STEPS or step in BENCHMARK_STEPS:
                canary("the program printed no CLOCK line (expected %d Hz)" % want_clock)
        elif got != want_clock:
            canary("ran at %d Hz, the plan names %d Hz" % (got, want_clock))

    # --- what the transcript says twice, or says damaged ------------------------------------
    if step in INSTRUMENT_STEPS or step in IDENTIFY_STEPS or is_gate_identify_step(step):
        for kind in f["repeated"]:
            canary("two different %s lines: the transcript states two values and neither can be taken" % kind)
        for name in f.get("damaged_reg", []):
            canary("the REG-%s line is damaged (a token that is not $hh, or not the register's byte count): its bytes are not read"
                   % name)
        if f.get("cut_line"):
            canary("a census line does not end in card=<n>, so it was cut in capture or predates the tag, and a value in it may "
                   "read as a smaller one: %s" % f["cut_line"][:60])
        if f.get("psn_conflict"):
            canary("the CATALOG-CARD psn=%s and the L1 line's SN %s name two cards" % f["psn_conflict"])

    # --- instruments end with a self-check --------------------------------------------------
    if step in INSTRUMENT_STEPS:
        verdict = f.get("instrument")
        if verdict is None:
            canary("no 'instrument ok' line: the self-check did not run to its end")
        elif verdict != "ok":
            canary("instrument %s" % verdict)
        if f.get("instrument_psn") and f["instrument_psn"] != psn:
            canary("the instrument names PSN %s, not %s" % (f["instrument_psn"], psn))
        if f.get("card_refused"):
            canary("the instrument refused the card (CARD-REFUSED: reason=%s)" % f["card_refused"])
        if f.get("instrument_psn_invalid") is not None:
            canary("the instrument prints PSN %r, which is not exactly 8 hex digits" % f["instrument_psn_invalid"])
        if step in ("5", "6b") and f.get("instrument_psn") is None and f.get("instrument_psn_invalid") is None:
            # the load arm and the capacity check name the card only on this line (transcript_unfit's kind load/capacity)
            canary("it prints no CARD: psn= line, so nothing ties it to the folder's card")
        if f.get("truncated"):
            canary("a machine line hit the buffer cap (a *-TRUNCATED line): the transcript is incomplete")

    # --- identify steps ---------------------------------------------------------------------
    # A write gate's identify and a recovery identify are judged as identifies too (their init replies and notes, their
    # read statuses, and the self-check), each under its own step id; the August fields and step 7's comparison are
    # steps 1 and 7's. Whether a gate identify answered is the runner's own CANARY (catalog_pass.sh whole_answer).
    gate = is_gate_identify_step(step)
    if step in IDENTIFY_STEPS or (gate and f.get("answers")):
        if not f.get("answers"):
            reason = "initCardOnly() error %d" % f["init_error"] if "init_error" in f else "no L1 line"
            canary("the card did not answer the identify (%s)" % reason)
        else:
            if not gate:
                _check_identity(canary, f, ident)
            rep = f.get("init_replies")
            if rep is not None:
                if rep["tries"] != 1 or rep["last"] != 0x01:
                    canary("init replies not in the well-behaved form: CMD0 tries %d, last reply %s (a card in step "
                           "answers the first CMD0 with $01)" % (rep["tries"], "none" if rep["last"] is None else "$%02X" % rep["last"]))
            _check_identify_instrument(canary, f)
            notes = f.get("init_notes")
            if notes is not None and notes["count"] != 0:
                canary("init notes count %d (cause %d on CMD%d, byte $%02X): a card in step shows none"
                       % (notes["count"], notes["cause"], notes["op"], notes["byte"]))
        if step == "7" and cold is not None and cold.get("answers") and f.get("answers"):
            for label, a, b in _identify_differences(cold, f):
                canary("%s changed since step 1: %s -> %s" % (label, a, b))

    # --- the census -------------------------------------------------------------------------
    if step == "4":
        _check_census(canary, f, psn, card, ident, cold)

    # --- suites -----------------------------------------------------------------------------
    if step in SUITE_STEPS:
        s = suite_facts(f)
        # The CRC suite classifies the data-CRC kind of the card itself, so a failure there is never explained away
        # by the card's CRC behaviour; the other suites assume a real CRC and are set aside for it.
        dummy, disagreement = _dummy_crc(card, cold)
        dummy = dummy and step != "3a"
        if disagreement and step != "3a" and s["failed"]:
            canary(disagreement)
        invalid = []
        real = []
        for number, title in s["failed"]:
            # Only a failure of a test on the named list (its premise is a real data CRC) is explained by a card that
            # sends a dummy CRC; any other failure, in any suite, is the card's or the driver's and stays a CANARY.
            explained = dummy and title in DATA_CRC_SET_ASIDE.get(step, ())
            (invalid if explained else real).append((number, title))
        for number, title in invalid:
            lines.append("PREMISE-INVALID: %s step %s: test #%d \"%s\" failed on a dummy-CRC card; the suite assumes a "
                         "real CRC" % (psn, step, number, title))
        if real:
            canary("FAIL in test(s) %s" % "; ".join("#%d %s" % (n, t) for n, t in real))
        if run_exit in (4, 5):
            # Whatever failed test lines were set aside, every other marker stays a CANARY: the totals line is
            # explained only by exactly the set-aside tests, a failure line only by its own set-aside test.
            invalid_numbers = {n for n, _ in invalid}
            rest = []
            for line, test in s["marker_tests"]:
                if test in invalid_numbers and re.match(r"^-> (FAIL|Sub-FAIL)", line):
                    continue
                if re.match(r"^\* [0-9_]+ Tests - Pass: [0-9_]+, Fail: ", line) and s["totals"] and s["totals"][2] == len(invalid):
                    continue
                rest.append(line)
            if not real and (rest or not invalid):
                first = rest[0] if rest else "no failure marker found by the desk scan"
                canary("run_test.sh exit %s with a marker no set-aside test explains: %s" % (run_exit, first))
        totals = s["totals"]
        if totals is not None:
            count, passed, failed_n = totals
            # the Fail count is the failed tests plus one for each EXPECT MISMATCH / CLOCK MISMATCH line the framework printed
            extra_fail = s["extra_fail"]
            if failed_n != len(s["failed"]) + extra_fail:
                canary("the totals line says %d test(s) failed and the desk scan found %d failed test line(s) and %d EXPECT/CLOCK MISMATCH line(s)"
                       % (failed_n, len(s["failed"]), extra_fail))
            test_failed = failed_n - extra_fail if failed_n >= extra_fail else failed_n
            if passed + test_failed != count and passed + test_failed + s["not_run"] != count:
                canary("the totals line does not add up: %d tests, %d passed, %d failed, %d NOT RUN" % (count, passed, failed_n, s["not_run"]))
        if f.get("hang"):
            canary("hang: %s" % f["hang"])
        if s["not_run"]:
            lines.append("NOTE: %s step %s: %d test(s) NOT RUN" % (psn, step, s["not_run"]))
        if s["totals"] is None and run_exit == 0:
            canary("the suite printed no totals line")

    # --- format -----------------------------------------------------------------------------
    if is_format_step(step):
        if not (f.get("format_success") and not f.get("format_failed")):
            canary("the formatter did not report FORMAT SUCCESSFUL")
    if step == "5":
        sk = f.get("load_skipped")
        if sk and sk.get("err", 0) != 0:
            canary("high-speed verify failed in the load arm: err %d, switched %d" % (sk["err"], sk.get("switched", 0)))
        # The runner starts the arm only after the census switched and verified. An arm that then reports skipped,
        # whatever its error, could not put the card back into high speed: the census's verdict did not repeat.
        census = parse_log(census_path) if census_path and os.path.isfile(census_path) else None
        census_cap = census.get("capability") if census else None
        if sk and census_cap and census_cap.get("hs_ok") == "1" and census_cap.get("hs_active") == "1":
            canary("load arm could not re-establish high speed: the census verified it, the arm reports skipped "
                   "(switched %d, err %d)" % (sk.get("switched", 0), sk.get("err", 0)))
        if need(f.get("load_begin"), "cmd_crc") == 0:
            lines.append("NOTE: %s step 5: the load ran with the card's command CRC checking off (cmd_crc=0): a bit error in a "
                         "CMD24/CMD25 address at high speed could have placed a write outside the scratch region, and the card "
                         "is reformatted before anything that follows" % psn)
        verdict, failures, unproven = load_judgement(f)
        if verdict is False:
            # each failure load_judgement() found, in its own words: a field it could not read is printed as printed,
            # never as 0
            for why in failures:
                if why.startswith(("phase ", "summary:")):
                    canary("load arm %s (switches but misbehaves)" % why)
                else:
                    canary("load arm: %s (switches but misbehaves)" % why)
        elif verdict is None and not sk:
            if "load_phases" not in f and "load_summary" not in f:
                canary("the load arm printed no phase or summary lines")
            else:
                canary("the load arm's result is not proven: %s" % "; ".join(unproven))
        cl = f.get("load_closed")
        if cl and any(v < 0 for v in cl.values()):
            canary("load arm close-out reported a failure: %s" % " ".join("%s=%d" % kvp for kvp in cl.items()))
        sc = f.get("load_scratch")
        if sc is not None and (sc.get("create", -1) < 0 or sc.get("write") != 512 or sc.get("sync") != 0):
            canary("the load arm's scratch file failed: %s" % " ".join("%s=%d" % kvp for kvp in sorted(sc.items())))
    if step == "6b":
        census = parse_log(census_path) if census_path and os.path.isfile(census_path) else None
        _check_capacity(canary, lines, f, psn, census)
    return lines


CAPACITY_FULL_PROOF = "every-modular-wrap"


def capacity_proof_text(cap):
    """What the CAPACITY line's proof field says the run excluded, in words (SD_capacity_check.spin2's header)."""
    proof = (cap or {}).get("proof")
    if proof == CAPACITY_FULL_PROOF:
        return ("proof=%s: every wrap of the form LBA -> LBA mod N, for every N from 1 to claimed-1, is excluded; a card whose "
                "address map has another form is excluded only where that map lands one written sector on another" % proof)
    if isinstance(proof, str) and re.fullmatch(r"lattice-[0-9]+", proof):
        return ("proof=%s: only a wrap whose N / gcd(N, %s) is at most the lattice count less one, and a power-of-two N, is "
                "excluded; the witness block or the last probe was not written and read in full" % (proof, proof.split("-", 1)[1]))
    if proof == "pow2-only":
        return "proof=pow2-only: only a wrap at a power-of-two size was looked for"
    return "proof=%s: not a proof the capacity check prints, so nothing is excluded" % (proof if proof is not None else "absent")


def _check_capacity(canary, lines, f, psn, census=None):
    """The capacity check's findings. A claimed capacity is verified only when the wrap answer is yes or no, every point
    held, nothing failed, the last probe held and the proof is every-modular-wrap; any other proof is unproven. Every
    field a judgement reads is required: an absent or damaged one is a canary, never 0. census, when given, is the
    seating's parsed census, whose driver sector count the claim is held to."""
    cap = f.get("capacity")
    if not cap:
        canary("no CAPACITY line" if "capacity" not in f else "the CAPACITY line is malformed (claimed= or verified-to= is not a number)")
        return
    wrap = cap.get("wrap")
    if wrap not in ("yes", "no"):
        canary("the CAPACITY line's wrap=%s is neither yes nor no: the check could not tell" % wrap)
    elif wrap == "yes":
        canary("fake capacity: the claimed range wraps (claimed=%d verified-to=%d)" % (cap["claimed"], cap["verified_to"]))
    if wrap != "yes" and cap["verified_to"] < cap["claimed"] - 1:
        # the last probe is LBA claimed - 1, so a card that holds everything prints verified-to = claimed - 1
        canary("capacity not verified to the claim: claimed=%d verified-to=%d (a full pass prints %d)"
               % (cap["claimed"], cap["verified_to"], cap["claimed"] - 1))
    if cap.get("stopped") is None:
        canary("the CAPACITY line has no stopped=: whether the check ran to its end is not stated")
    elif cap.get("stopped") != "none":
        canary("the capacity check stopped at its error limit (stopped=%s): verified-to=%d is a lower bound"
               % (cap["stopped"], cap["verified_to"]))
    held, total = need(cap, "held"), need(cap, "total")
    if held is None or total is None:
        canary("the number of points that held cannot be judged (no held=<n> of <total> on CAPACITY)")
    elif held < total:
        canary("only %d of %d points held their pattern: verified-to=%d hides the sectors that did not" % (held, total, cap["verified_to"]))
    if cap.get("first_fail_lba") is None:
        canary("the CAPACITY line has no first_fail_lba=: whether a probe failed is not stated")
    elif cap.get("first_fail_lba") not in (-1, "-1", "none"):
        canary("a probe failed: first_fail_lba=%s" % cap["first_fail_lba"])
    proof = cap.get("proof")
    if proof != CAPACITY_FULL_PROOF:
        canary("capacity UNPROVEN: %s" % capacity_proof_text(cap))
    wit = f.get("cap_witness")
    if wit is None:
        canary("no CAP-WITNESS line: the witness block that catches a wrap in the lattice's reach and its last cell did not report")
    else:
        sectors, held_w = need(wit, "sectors"), need(wit, "held")
        if sectors is None or held_w is None or sectors <= 0 or held_w != sectors:
            canary("CAP-WITNESS held=%s of sectors=%s: the witness block was not held whole" % (wit.get("held"), wit.get("sectors")))
        for key in ("write_errors", "read_errors", "aliases", "mismatched", "left_over"):
            if need(wit, key) != 0:
                canary("CAP-WITNESS %s=%s" % (key, wit.get(key, "absent")))
    rb = f.get("cap_readback")
    if rb is None:
        canary("no CAP-READBACK line: the second read-back of the probes did not report")
    else:
        for key in ("lost_between", "gap_mismatch_sectors", "gap_errors", "gap_skipped"):
            if need(rb, key) is None:
                canary("CAP-READBACK %s is absent or not a number" % key)
        if (need(rb, "lost_between") or 0) > 0:
            canary("%d probe(s) held on the first read-back and were lost by the second (lost_between): the card did not keep them"
                   % rb["lost_between"])
        if (need(rb, "gap_mismatch_sectors") or 0) > 0 or (need(rb, "gap_errors") or 0) > 0:
            canary("the gap read-back found gap_mismatch_sectors=%s gap_errors=%s" % (rb.get("gap_mismatch_sectors"), rb.get("gap_errors")))
        if (need(rb, "gap_skipped") or 0) > 0:
            lines.append("NOTE: %s step 6b: the gap read-back skipped %d sector(s)" % (psn, rb["gap_skipped"]))
    pre = f.get("cap_prefill")
    if pre is None:
        canary("no CAP-PREFILL line: nothing shows the probe sectors did not already hold the expected patterns")
    else:
        for key in ("expected_match", "write_errors", "read_errors"):
            if need(pre, key) != 0:
                canary("CAP-PREFILL %s=%s: %s" % (key, pre.get(key, "absent"),
                       "sectors already held the pattern a write would leave, so a dropped write reads as held"
                       if key == "expected_match" else "the pre-fill did not run clean"))
    errs = f.get("cap_errors")
    if errs is None:
        canary("no CAP-ERRORS line")
    else:
        for key in ("write", "first_read", "read", "lattice", "alias", "unwritten_matches", "prefill", "gap"):
            if need(errs, key) != 0:
                canary("CAP-ERRORS %s=%s" % (key, errs.get(key, "absent")))
    sc = f.get("cap_selfcheck")
    if sc is None:
        canary("no CAP-SELFCHECK line")
    elif sc.get("known_answer") != "pass":
        canary("CAP-SELFCHECK known_answer=%s: no known answer crossed the card path" % sc.get("known_answer"))
    closed = f.get("cap_closed")
    if closed is None or need(closed, "stop") is None:
        canary("no CAP-CLOSED line with stop: the hand-back is not shown")
    elif closed["stop"] < 0:
        canary("CAP-CLOSED stop=%d: the card was not handed back cleanly" % closed["stop"])
    if census is not None:
        drv = census.get("card_drv") or {}
        if census.get("card_drv_unknown") or need(drv, "sectors") is None:
            canary("the claim cannot be held to the census: its CARD-DRV line gives no driver sector count")
        elif drv["sectors"] != cap["claimed"]:
            canary("the capacity check's claim %d differs from the census's driver sector count %d" % (cap["claimed"], drv["sectors"]))
    lines.append("NOTE: %s step 6b: wrap=%s; %s" % (psn, cap.get("wrap"), capacity_proof_text(cap)))


ID_READ_STATUSES = ("cid", "scr", "csd", "sdstatus", "sector0", "vbr")     # SD_card_identify's ID-READ line, in its order


def id_read_failures(f):
    """The reads an identify's ID-READ line shows failed, as "<read>=<status>" texts; None when there is no ID-READ line.
    Each status is a read's (0 is SUCCESS); vbr is "skipped" when sector 0 holds no partition to read, which is not a
    failure. A field that is absent or not a number is a failure too: the read is not shown to have succeeded."""
    idr = f.get("id_read")
    if idr is None:
        return None
    out = []
    for key in ID_READ_STATUSES:
        value = idr.get(key)
        if value == 0 or (key == "vbr" and value == "skipped"):
            continue
        out.append("%s=%s" % (key, "absent" if value is None else value))
    return out


def _check_identify_instrument(canary, f):
    """What an answering identify says about itself: its self-check, a truncated line, every read status on its ID-READ
    line, an SCR read reported as SUCCESS whose bytes are not a valid SCR (scr_valid()), the register CRC7s, the CID's
    date, the manufacturer ID read twice, and what stop() returned.
    crc_on_after_stop is the driver's record of the card's command-CRC mode, not a reading of the card. A CMD59 the card
    refuses on its CRC-7 or as an illegal command is not executed and leaves the card's state as it was (Physical Layer
    4.6.1). 4.6.1 does not cover an address or parameter error (R1 bits 5 and 6, 7.3.2.1): nothing shows the card took
    the command then either, and the driver treats it the same. On every refusal the driver leaves its record as it was
    (do_set_cmd_crc()). So 1 means the card
    may still be checking: stop()'s CMD59(0) was refused, or drew no reply, or, with checking recorded on, stop() found
    the worker already stopped and sent the card nothing. 0 means the card took the CMD59(0) with a clean reply, or
    checking was already recorded off and none was sent. 0 is accepted, and is not a proof that the card stopped
    checking; 1 is a CANARY."""
    cc = f.get("catalog_card", {})
    if cc.get("mdt_ok") == "0":
        canary("the identify reports the CID's manufacturing date invalid (CATALOG-CARD mdt_ok=0): not a month of 1 to 12")
    cid = f["regs"].get("CID")
    if cc.get("cid_crc7") in ("0", "1") and cid and len(cid) == 16:
        desk = 1 if decode_cid(cid)["crc7_ok"] and decode_cid(cid)["end_bit"] == 1 else 0
        if int(cc["cid_crc7"]) != desk:
            canary("the identify says cid_crc7=%s and the desk's CRC-7 of the REG-CID bytes says %d: the two disagree"
                   % (cc["cid_crc7"], desk))
    verdict = f.get("instrument")
    if verdict is None:
        canary("no 'instrument ok' line: the identify's self-check did not run to its end")
    elif verdict != "ok":
        canary("instrument %s" % verdict)
    if f.get("truncated"):
        canary("a machine line hit the buffer cap (a *-TRUNCATED line): the transcript is incomplete")
    failed = id_read_failures(f)
    if failed is None:
        canary("no ID-READ line: whether the identify's reads succeeded is not shown")
    elif failed:
        canary("a read the identify made failed (ID-READ %s; 0 is SUCCESS): the card did not answer every read in step"
               % " ".join(failed))
    scr = f["regs"].get("SCR")
    if f.get("id_read", {}).get("scr") == 0 and scr and not scr_valid(scr):
        canary("ID-READ says the SCR read succeeded and its bytes (%s) are not a valid SCR (SD_BUS_WIDTHS lacks bit 0 or "
               "bit 2, Table 5-21, or it is not 8 bytes): a read that cannot have delivered the card's register"
               % " ".join("$%02X" % x for x in scr))
    if f.get("id_read", {}).get("mid_match") == 0:
        # mid_match compares this read's manufacturer ID with the one the driver holds from init, which is 0 when init
        # could not read the CID: a card whose own ID is $00 shows 1 either way, so 1 does not show that its init read it.
        # An identify is judged here only when it answered, which it does only when its own CID read succeeded.
        canary("mid_match=0: the CID read here does not carry the manufacturer ID the driver holds from init (a different "
               "ID, or init could not read the CID and holds 0)")
    # A CID whose CRC-7 fails is a canary unless the desk's own CRC-7 of its bytes fails too and its 16 bytes equal, exactly,
    # a table row the card gate permits by those stored bytes (a counterfeit that never computes its CRC-7:
    # stored_cid_row(), card_gate.judge()'s rule). A counterfeit flag alone is not that, a CID whose bytes check while the
    # instrument says they fail is not that, and a CSD whose CRC-7 fails is always a canary.
    crc7s = f.get("reg_crc7", {})
    stored = (cid is not None and len(cid) == 16 and not (decode_cid(cid)["crc7_ok"] and decode_cid(cid)["end_bit"] == 1)
              and stored_cid_row(cid, CARDS_TABLE_PATH) is not None)
    if (crc7s.get("cid") == 0 and not stored) or crc7s.get("csd") == 0:
        canary("a register's own CRC7 does not match the bytes read (REG-CRC7 %s)"
               % " ".join("%s=%d" % kvp for kvp in crc7s.items()))
    stop = f.get("stop")
    if stop is not None and (stop.get("status") != 0 or stop.get("crc_on_after_stop") == 1):
        canary("stop() handed the card back badly: status %s, the driver's record of command CRC checking after it "
               "crc_on_after_stop=%s (1 means the card may still be checking)"
               % (stop.get("status"), stop.get("crc_on_after_stop")))


def pnm_of_hex(text):
    """The product name a CATALOG-CARD pnm_hex= field carries, decoded as decode_cid decodes the CID's five bytes."""
    try:
        return bytes.fromhex(text).decode("latin-1").rstrip("\x00 ")
    except ValueError:
        return None


def _check_identity(canary, f, ident):
    """Identify fields against the August row, where there is one."""
    if not ident:
        return
    cc = f.get("catalog_card", {})
    # the printed pnm= is sanitized for a key; the name the card holds is in pnm_hex=
    pnm_got = pnm_of_hex(cc["pnm_hex"]) if cc.get("pnm_hex") else cc.get("pnm")
    checks = (("mid", "$%02X" % ident["mid"] if "mid" in ident else None, (cc.get("mid") or "").upper()),
              ("pnm", ident.get("pnm"), pnm_got),
              ("prv", ident.get("prv"), cc.get("prv")),
              ("mdt", ident.get("mdt"), cc.get("mdt")))
    for label, want, got in checks:
        if want is not None and got is not None and want != got:
            canary("CID %s is %s, the August row has %s" % (label, got, want))
    if ident.get("warnings") is not None and f.get("warnings") is not None and f["warnings"] != ident["warnings"]:
        canary("cardWarnings() is $%02X, the August row has $%02X" % (f["warnings"], ident["warnings"]))
    if ident.get("caps_cmd23") is not None and f.get("caps") is not None:
        got = 1 if f["caps"] & 0x02 else 0
        if got != ident["caps_cmd23"]:
            canary("the CMD23 capability bit is %d, the August row has %d" % (got, ident["caps_cmd23"]))
    for name, key in (("CID", "cid"), ("CSD", "csd"), ("SCR", "scr")):
        reg = f.get("regs", {}).get(name)
        want = ident.get(key)
        if reg and want:
            got = " ".join("$%02X" % b for b in reg)
            if got != want:
                canary("%s differs from the August register dump: %s vs %s" % (name, got, want))


def _identify_differences(cold, closing):
    diffs = []

    def strip_fs(line):
        return re.sub(r" \[[^\]]*\]", "", line, count=1) if line else line

    for label, a, b in (
        ("L1 identity", strip_fs(cold.get("l1")), strip_fs(closing.get("l1"))),
        ("L3 line", cold.get("l3"), closing.get("l3")),
        ("L4 line", cold.get("l4"), closing.get("l4")),
        ("SILICON-KEY", cold.get("silicon_key"), closing.get("silicon_key")),
        ("CARD-ID", cold.get("card_id"), closing.get("card_id")),
    ):
        if a != b:
            diffs.append((label, a, b))
    ca, cb = cold.get("catalog_card", {}), closing.get("catalog_card", {})
    for key in ("mid", "pnm", "prv", "psn", "mdt", "spi_hz", "oid", "pnm_hex", "csd_sectors", "csd_status"):
        if ca.get(key) != cb.get(key):
            diffs.append(("CATALOG-CARD " + key, ca.get(key), cb.get(key)))
    for name in ("CID", "CSD", "SCR"):
        if cold["regs"].get(name) != closing["regs"].get(name):
            diffs.append(("REG-" + name, cold["regs"].get(name), closing["regs"].get(name)))
    ra, rb = cold.get("init_replies"), closing.get("init_replies")
    if ra and rb:
        for key in ("tries", "replies", "last"):
            if ra[key] != rb[key]:
                diffs.append(("init replies " + key, ra[key], rb[key]))
    na, nb = cold.get("init_notes"), closing.get("init_notes")
    if na and nb and na["count"] != nb["count"]:
        diffs.append(("init notes count", na["count"], nb["count"]))
    return diffs


# The expected result of the switch the census asks of a card whose check does not offer High-Speed, when the card's
# expectation entry gives none (a card the table does not hold): the specification's answer, $F (4.3.10.3).
HS_SWITCH_ANYWAY_DEFAULT = "$F"


def switch_anyway_applies(f, asked_all=False):
    """True when the census asks this card the switch anyway (SD_card_census.spin2 emitSwitchStatus()): its SCR is valid
    (scr_valid()) and says SD_SPEC 1 or above, and its CMD6 check-mode block was read, can be an answer (not one repeated
    byte, function 0 listed) and does not offer High-Speed (byte 13 bit 1 clear). asked_all is the build that asks every
    card (switch_all=1): a card whose check block offers High-Speed is asked too."""
    spec = scr_spec(f)
    lo, hi = f.get("regs", {}).get("CMD6-LO"), f.get("regs", {}).get("CMD6-HI")
    if spec is None or spec < 1 or not (lo and hi):
        return False
    block = list(lo) + list(hi)
    support = (block[12] << 8) | block[13]
    return len(set(block)) > 1 and bool(support & 1) and (asked_all or not support & 0x0002)


def check_block_offers_high_speed(f):
    """True when the card's CMD6 check-mode block was read and its function group 1 support bits (bytes 12-13) say it
    offers High-Speed (byte 13 bit 1 set)."""
    lo, hi = f.get("regs", {}).get("CMD6-LO"), f.get("regs", {}).get("CMD6-HI")
    if not (lo and hi):
        return False
    block = list(lo) + list(hi)
    return bool(((block[12] << 8) | block[13]) & 0x0002)


def switch_anyway_canary(canary, f, card):
    """Step 4: the answer to the switch the census asks of a card whose CMD6 check-mode block does not offer High-Speed
    (REG-CMD6SW-LO / -HI), held to the card's expectation entry, hs_switch_anyway_expected ($F for every card: the
    selection refused, nothing changed, 4.3.10.3). A result of 1 is a card that switched against its own check; any
    other result, or a block of one repeated byte, is not the expected answer. A failed read is the CMD6SW-READ
    CANARY _check_census already raises. A transcript without the lines is a CANARY only when its CENSUS-ARMS line says
    the build asks the switch (switch_anyway=1) and the card is one it asks (switch_anyway_applies()): the lines were
    lost. A transcript of a build that does not ask, which prints no such line, raises nothing here. A transcript of the
    build that asks every card (its CENSUS-ARMS line says switch_all=1) is not judged on the result of a card whose check
    block offers High-Speed: result 1, the card switched, is the expected reading there. Its missing lines and a block of
    one repeated byte are still canaries."""
    lo, hi = f.get("regs", {}).get("CMD6SW-LO"), f.get("regs", {}).get("CMD6SW-HI")
    result_unjudged = need(f.get("census_arms"), "switch_all") == 1 and check_block_offers_high_speed(f)
    if not (lo and hi):
        if (need(f.get("census_arms"), "switch_anyway") == 1 and switch_anyway_applies(f, need(f.get("census_arms"), "switch_all") == 1)
                and "CMD6SW" not in f.get("read_failed", {}) and "CMD6SW-LO" not in f.get("damaged_reg", [])
                and "CMD6SW-HI" not in f.get("damaged_reg", [])):
            if result_unjudged:
                canary("the census asks the switch of every card (CENSUS-ARMS switch_all=1), and this card's transcript "
                       "has neither REG-CMD6SW-LO/-HI nor CMD6SW-READ: the answer's lines are missing")
            else:
                canary("the census asks the switch of a card whose CMD6 check does not offer High-Speed (CENSUS-ARMS "
                       "switch_anyway=1), this card is one, and its transcript has neither REG-CMD6SW-LO/-HI nor "
                       "CMD6SW-READ: the answer's lines are missing")
        return
    block = list(lo) + list(hi)
    want = num((card or {}).get("hs_switch_anyway_expected") or HS_SWITCH_ANYWAY_DEFAULT)
    if len(set(block)) == 1:
        if result_unjudged:
            canary("the switch asked of every card (CENSUS-ARMS switch_all=1) answered a block of one byte value "
                   "($%02X): not a status" % block[0])
        else:
            canary("the switch asked of a card whose CMD6 check does not offer High-Speed answered a block of one byte "
                   "value ($%02X): not a status, and not the expected result $%X" % (block[0], want))
        return
    if result_unjudged:
        return
    result = block[16] & 0x0F
    if result == want:
        return
    if result == 1:
        canary("the card's CMD6 check says it does not offer High-Speed, and the switch asked anyway returned result 1: it "
               "switched against its own check (the driver switched it back); expected $%X" % want)
    else:
        canary("the switch asked of a card whose CMD6 check does not offer High-Speed returned result $%X, expected $%X"
               % (result, want))


def _check_census(canary, f, psn, card, ident, cold):
    cap = f.get("capability")
    for name, status in sorted(f.get("read_failed", {}).items()):
        canary("the %s read failed (%s-READ: status=%d): a register the row needs was not read" % (name, name, status))
    if f.get("reads_failed_names"):
        canary("READS-FAILED: %s" % " ".join(f["reads_failed_names"]))
    if f.get("cid_unread"):
        canary("the CATALOG-CARD line says cid=unread: the CID could not be read")
    if cap is None:
        if "noinit" in f:
            canary("the census could not initialize the card (CENSUS-NOINIT %s)"
                   % " ".join("%s=%d" % kvp for kvp in f["noinit"].items()))
        else:
            canary("no capability row: the census produced no verdict")
        return
    if f.get("psn_invalid") is not None:
        canary("the census prints PSN %r, which is not exactly 8 hex digits" % f["psn_invalid"])
    elif f.get("psn") and f["psn"] != psn:
        canary("the census names PSN %s, not %s" % (f["psn"], psn))
    if not f["regs"].get("CSD"):
        canary("no REG-CSD: the card's CSD was not captured")
    traced = cap_int(cap, "hs_traced")
    if traced != 1:
        canary("the census was built without -D SD_DBG_HSPEED (hs_traced=%s): the driver's high-speed stage lines are "
               "absent, so a failed negotiation cannot be classed" % cap.get("hs_traced", "absent"))
    elif cap_int(cap, "hs_asked") != 0 and not f.get("hs_evidence", {}).get("attempted"):
        canary("hs_traced=1 and the driver's 'Attempting high-speed mode' line is absent: the trace did not reach the transcript")
    distinct = need(f.get("hs_verify_sector"), "distinct_bytes")
    if cap_int(cap, "hs_ok") == 1 and distinct is None:
        canary("hs_ok=1 and no HS-VERIFY-SECTOR line: nothing shows the verify sector could tell a dead link from data")
    elif cap_int(cap, "hs_ok") == 1 and distinct <= 1:
        canary("hs_ok=1 over a verify sector of %d distinct byte value(s) (HS-VERIFY-SECTOR): a dead link reads the same"
               % distinct)
    # crc_on_after_stop is the driver's record (see _check_identify_instrument): 0 is a card that took the CMD59(0) with a
    # clean reply, or checking already recorded off, and is accepted; 1 is a CMD59(0) refused (on its CRC-7 or with an
    # illegal-command, address or parameter bit) or unanswered, or a worker found already stopped with checking recorded
    # on, so the card may still be checking. hs_active_after_stop is the driver's
    # record of high speed after stop() (isHighSpeedActive()): 1 is a card left in high speed that did not answer the CMD0
    # idle.
    stop = f.get("stop")
    if stop is None or need(stop, "status") is None or need(stop, "crc_on_after_stop") is None:
        canary("no STOP line with status and crc_on_after_stop: the hand-back of the card's settings is not shown")
    elif stop["status"] != 0 or stop["crc_on_after_stop"] != 0:
        canary("stop() handed the card back badly: status %d, the driver's record of command CRC checking after it "
               "crc_on_after_stop=%d (1 means the card may still be checking)"
               % (stop["status"], stop["crc_on_after_stop"]))
    if stop is not None and need(stop, "hs_active_after_stop") is None:
        canary("the STOP line has no hs_active_after_stop: whether stop() took the card out of high speed is not shown")
    elif stop is not None and stop["hs_active_after_stop"] != 0:
        canary("after stop() the driver still records the card in high speed (hs_active_after_stop=%d): its CMD0 was not "
               "answered idle, or stop() found the worker already stopped and sent the card no CMD0"
               % stop["hs_active_after_stop"])
    cls, why = classify_hs(f, None, card)
    expected = (card or {}).get("hs_august")
    got = hs_vocab(f)
    # August's "pre-2.0" label marks a card the August driver never asked (SD_SPEC 1 asdfg class): no baseline,
    # so the class itself raises no CANARY; the result is only recorded.
    if (card or {}).get("hs_august_asked", True) is False:
        expected = None
    if expected and expected != "none" and got and got != expected:
        canary("high-speed result is %s, the August census had %s (%s)" % (got, expected, why))
    switch_anyway_canary(canary, f, card)
    for key in ("hs_ok", "hs_err", "hs_active"):
        if cap_int(cap, key) is None:
            canary("the capability row's %s=%s is absent or not a number" % (key, cap.get(key, "absent")))
    # The census this judges is a catalog pass's, of the program that always prints hs_asked (an August census predates
    # the field): without 0 or 1 there, whether the driver asked the card is not shown, and a decline is not one.
    if cap_int(cap, "hs_asked") not in (0, 1):
        canary("the capability row's hs_asked=%s is absent or not 0 or 1: whether the driver asked the card for high "
               "speed is not shown" % cap.get("hs_asked", "absent"))
    census_scr = f["regs"].get("SCR")
    if census_scr and not scr_valid(census_scr):
        canary("the census's REG-SCR (%s) is not a valid SCR (SD_BUS_WIDTHS lacks bit 0 or bit 2, Table 5-21, or it is "
               "not 8 bytes): a read that printed bytes that cannot be the card's register"
               % " ".join("$%02X" % x for x in census_scr))
    if cap_int(cap, "hs_active") != cap_int(cap, "hs_ok"):
        canary("hs_ok=%s but hs_active=%s" % (cap.get("hs_ok"), cap.get("hs_active")))
    if cap_int(cap, "hs_ok") == 1 and cap_int(cap, "hs_err") not in (None, 0):
        canary("hs_ok=1 with hs_err=%d: the negotiation's result and its error disagree" % cap_int(cap, "hs_err"))
    if ident:
        if ident.get("warnings") is not None and cap_int(cap, "warnings") != ident["warnings"]:
            canary("warnings %s, the August row has $%02X" % (
                "$%02X" % cap_int(cap, "warnings") if cap_int(cap, "warnings") is not None else "absent", ident["warnings"]))
        if ident.get("caps_cmd23") is not None and cap_int(cap, "caps") is not None:
            got_cmd23 = 1 if cap_int(cap, "caps") & 0x02 else 0
            if got_cmd23 != ident["caps_cmd23"]:
                canary("the CMD23 capability bit is %d, the August row has %d" % (got_cmd23, ident["caps_cmd23"]))
    probe = f.get("probe", {})
    # A dummy data CRC excuses the default-rate CRC counters only as it excuses a suite's CRC tests (_dummy_crc): the
    # table's flag and this seating's cold identify showing CW_NO_DATA_CRC together; the flag alone is not that.
    dummy, _ = _dummy_crc(card, cold)
    if probe.get("crc_std") not in (None, "0/0") and not dummy:
        canary("CRC retries/mismatches at default speed: crc_std=%s" % probe["crc_std"])
    if probe.get("crc_hs") not in (None, "0/0") and cls != "pending D1":
        canary("CRC retries/mismatches in the high-speed attempt: crc_hs=%s" % probe["crc_hs"])
    if probe.get("crc_post") not in (None, "0/0") and not dummy:
        canary("CRC retries/mismatches after the attempt: crc_post=%s" % probe["crc_post"])
    for row in f["rows"]:
        if row.get("op") == "raw_read" and row.get("ok") == "0":
            canary("raw read failed: range %s, %s bytes" % (row.get("range"), row.get("bytes")))
    if f.get("mbr_read") not in (None, 0):
        canary("sector 0 read failed after the format: status %d" % f["mbr_read"])
    vbr = f.get("vbr_read")
    if vbr and vbr.get("status") != 0:
        canary("boot record read failed: lba %d status %s" % (vbr.get("lba", -1), vbr.get("status", "absent")))
    if f.get("vbr_skipped") is not None:
        canary("the boot record was not read (VBR-READ: skipped reason=%d; 1 no MBR signature, 2 partition start 0) "
               "after our format" % f["vbr_skipped"])
    if "MBR-P1" in f["regs"] and len(f["regs"]["MBR-P1"]) == 16 and f["regs"]["MBR-P1"][4] not in (0x0B, 0x0C):
        canary("partition 1 type is $%02X after our format, not FAT32 ($0B/$0C)" % f["regs"]["MBR-P1"][4])
    if "MBR-SIG" in f["regs"] and f["regs"]["MBR-SIG"] != [0x55, 0xAA]:
        canary("MBR signature is %s, not $55 $AA" % " ".join("$%02X" % b for b in f["regs"]["MBR-SIG"]))
    # The identify's rule (_check_identify_instrument): a failed CID CRC-7 is excused only for a CID whose desk CRC-7 fails
    # too and whose 16 bytes are, exactly, a table row the card gate permits by those stored bytes (stored_cid_row()); a
    # counterfeit flag alone excuses nothing, and a CSD whose CRC-7 fails is always a canary.
    crc7s = f.get("reg_crc7", {})
    census_cid = f["regs"].get("CID")
    stored = (census_cid is not None and len(census_cid) == 16
              and not (decode_cid(census_cid)["crc7_ok"] and decode_cid(census_cid)["end_bit"] == 1)
              and stored_cid_row(census_cid, CARDS_TABLE_PATH) is not None)
    if crc7s.get("cid") == 0 and not stored:
        canary("the CID's own CRC7 does not match its bytes")
    if crc7s.get("csd") == 0:
        canary("the CSD's own CRC7 does not match its bytes")
    decoded = decode_regs(f)
    drv = f.get("card_drv")
    if f.get("card_drv_unknown") or (drv is not None and drv.get("csd_parsed") == 0):
        canary("CARD-DRV unknown: the size probe did not show that the driver holds a size for this card (probe_status=%s): "
               "the kept clock, timeout and erase size are withheld and may not be this card's"
               % (drv.get("probe_status", "absent") if drv else "absent"))
    elif drv and "csd" in decoded and decoded["csd"].get("capacity_sectors") is not None and "sectors" in drv:
        if drv["sectors"] != decoded["csd"]["capacity_sectors"]:
            canary("the driver's sector count %d differs from the CSD decode %d"
                   % (drv["sectors"], decoded["csd"]["capacity_sectors"]))
    if not (f["regs"].get("SDSTAT-LO") and f["regs"].get("SDSTAT-HI")):
        canary("no SD Status (ACMD13) was captured")
    # The August row holds recovery flush clocks, so it is compared only with an archived transcript's flush_extra;
    # busy_us is another measure and has no August figure to disagree with.
    flush = None
    if "probe" in f:
        value, legacy = probe_busy(f["probe"])
        flush = value if legacy else None
    a_flush = (card or {}).get("august", {}).get("flush")
    if flush is not None and a_flush is not None and (flush >= FLUSH_SATURATED) != (a_flush >= FLUSH_SATURATED):
        canary("recovery flush %s, the August row had %s (the 65536 saturation changed)" % (flush, a_flush))


# ---------------------------------------------------------------------------------------------
# The seating folders
# ---------------------------------------------------------------------------------------------


def read_steps(card_dir):
    """steps.tsv as {step id: {column: value}}; absent file is an empty dict."""
    path = os.path.join(card_dir, "steps.tsv")
    steps = {}
    if not os.path.isfile(path):
        return steps
    with open(path, "r", encoding="utf-8") as handle:
        rows = [line.rstrip("\n").split("\t") for line in handle if line.strip() and not line.startswith("#")]
    if not rows:
        return steps
    header = rows[0]
    for row in rows[1:]:
        entry = dict(zip(header, row))
        steps[entry.get("step", "")] = entry
    return steps


def step_log(card_dir, steps, step_id):
    """(path, why): the transcript steps.tsv names for a step, only when that row says the step ran and run_test.sh
    exited 0 and the named file exists. Otherwise path is None and why says what was missing. There is no guessing
    a file from a pattern: a transcript nobody recorded is not this card's evidence."""
    entry = steps.get(step_id)
    if entry is None:
        return None, "no row for step %s in steps.tsv" % step_id
    if entry.get("status") != "ran":
        return None, "step %s is %s in steps.tsv, not ran" % (step_id, entry.get("status") or "unrecorded")
    if entry.get("run_test_exit") != "0":
        return None, "step %s: run_test.sh exited %s" % (step_id, entry.get("run_test_exit") or "unrecorded")
    name = entry.get("log")
    if not name or os.path.basename(name) != name or not os.path.isfile(os.path.join(card_dir, name)):
        return None, "step %s: the named log %r is not in the folder" % (step_id, name)
    return os.path.join(card_dir, name), None


def transcript_unfit(f, psn, require_end=True, kind=None):
    """Why a parsed transcript cannot be this card's evidence, or None: it names another PSN or CID (on any line that names
    one: CATALOG-CARD, CARD:, L1, REG-CID), or names no card at all, a single-line kind is printed twice with two values, a
    REG- line is damaged, its instrument did not say ok, it hit a buffer cap, it hung, or it was cut short. kind is the step's role: the
    load arm and the capacity check name the card only on their CARD: psn= line, which they must print; a census or an
    identify must name it by CATALOG-CARD psn=, REG-CID or the L1 line."""
    claims = [("PSN", f.get("psn")), ("instrument PSN", f.get("instrument_psn")), ("L1 PSN", f.get("l1_psn"))]
    cid = f["regs"].get("CID")
    if cid and len(cid) == 16:
        claims.append(("REG-CID PSN", decode_cid(cid)["psn_hex"]))
    for label, value in claims:
        if value is not None and value != psn:
            return "its %s is %s and the folder is %s" % (label, value, psn)
    # (a CATALOG-CARD psn= and an L1 SN: that differ cannot both be the folder's: the claims above refuse them)
    if f.get("repeated"):
        return "two different %s lines: the transcript states two values and neither can be taken" % f["repeated"][0]
    if f.get("damaged_reg"):
        return "its REG-%s line is damaged (a token that is not $hh, or not the register's byte count)" % f["damaged_reg"][0]
    if f.get("cut_line"):
        return "a census line does not end in card=<n>, so it was cut in capture or predates the tag: %s" % f["cut_line"][:60]
    if kind in ("load", "capacity") and f.get("instrument_psn") is None and f.get("instrument_psn_invalid") is None:
        return "it prints no CARD: psn= line, so nothing ties it to the folder's card"
    if kind in ("cold", "census", "closing") and "noinit" not in f and not any(v is not None for _, v in claims) \
            and f.get("psn_invalid") is None:
        return "it names no card (no CATALOG-CARD psn=, no REG-CID, no L1 line), so nothing ties it to the folder's card"
    for key, label in (("psn_invalid", "CATALOG-CARD psn"), ("instrument_psn_invalid", "CARD psn")):
        if f.get(key) is not None:
            return "its %s %r is not 8 hex digits" % (label, f[key])
    if "noinit" in f:
        return "NOINIT"
    if f.get("card_refused"):
        return "the instrument refused the card (CARD-REFUSED: reason=%s)" % f["card_refused"]
    if f.get("instrument") != "ok":
        return "instrument %s" % f.get("instrument", "absent")
    if f.get("truncated"):
        return "a *-TRUNCATED line"
    if f.get("hang"):
        return "it hung: %s" % f["hang"]
    if require_end and not f.get("end_session"):
        return "no END_SESSION (cut short)"
    return None


def canary_lines(card_dir, psn=None):
    """The runner's CANARY lines. The runner creates the file, empty, before the first step of every seating, so a
    folder without one is not a seating whose findings are on record: that is itself a step-0 CANARY, never clean."""
    path = os.path.join(card_dir, "CANARY")
    if not os.path.isfile(path):
        return ["CANARY: %s step 0: no CANARY file: the runner's findings for this seating are not on record" % (psn or "?")]
    with open(path, "r", encoding="utf-8") as handle:
        return [line.rstrip("\n") for line in handle if line.strip()]


def build_canaries(card_dir, psn):
    """Step-0 CANARY lines the generator derives itself from the seating's build.txt (tools/catalog_pass.sh writes it
    before the first build): absent, a source or judging-code tree that was not clean, an expectation table or
    card-state directory set by an environment override, no visit_exit= line (the visit's end is not recorded), or a
    visit_exit= that is not an end the runner places a folder of this kind with (VISIT_ENDS)."""
    path = os.path.join(card_dir, "build.txt")
    if not os.path.isfile(path):
        return ["CANARY: %s step 0: no build.txt: what built and judged this seating is not on record" % psn]
    with open(path, "r", encoding="utf-8") as handle:
        rows = [line.rstrip("\n") for line in handle]
    out = []
    fields = {}
    for row in rows:
        key, sep, value = row.partition("=")
        if sep:
            fields.setdefault(key, value)
    for key, label in (("dirty_files", "DIRTY-SOURCE: built from a tree with uncommitted changes in the source scope"),
                       ("dirty_tools", "DIRTY-TOOLS: the judging code is not clean and committed")):
        if key not in fields:
            out.append("CANARY: %s step 0: build.txt has no %s= line: whether the build was clean is not on record" % (psn, key))
        elif fields[key].strip():
            out.append("CANARY: %s step 0: %s (build.txt %s=%s)" % (psn, label, key, fields[key].strip()))
    for key, env in (("catalog_expect_path", "CATALOG_EXPECT"), ("catalog_cards_dir", "CATALOG_CARDS_DIR")):
        if key not in fields:
            out.append("CANARY: %s step 0: build.txt has no %s= line" % (psn, key))
        elif "(set by %s)" % env in fields[key]:
            out.append("CANARY: %s step 0: OVERRIDE: %s replaced the committed path (build.txt %s=%s)" % (psn, env, key, fields[key]))
    # the runner appends visit_exit= when the visit ends (finish() places the folder, then records the end; a refused visit
    # records it first): a folder without it is not a visit whose end was recorded, and one whose end is not one the
    # runner places a folder of this kind with was not put here by the runner
    kind = visit_kind(card_dir)
    if "visit_exit" not in fields:
        out.append("CANARY: %s step 0: build.txt has no visit_exit= line: how the visit ended is not on record" % psn)
    elif fields["visit_exit"].strip() not in VISIT_ENDS.get(kind, ()):
        out.append("CANARY: %s step 0: build.txt says visit_exit=%s, and the runner places a %s visit here only when it ends "
                   "%s: this folder is not where the runner put that visit"
                   % (psn, fields["visit_exit"].strip(), kind, " or ".join(VISIT_ENDS.get(kind, ("(none)",)))))
    return out


# The ends catalog_pass.sh place_folder() gives each kind of folder the generator reads: a seating <PSN>/ ends 0, 10 or 11;
# a census-only visit 0, 10 or 11; a step-1-only visit 12. Every other end goes to _refused/, which is not read.
VISIT_ENDS = {"full": ("0", "10", "11"), "census-only": ("0", "10", "11"), "step1-only": ("12",)}


# The notes catalog_pass.sh gives a step it skips by a scope rule, not by a failure, each with the steps the runner gives
# it to, and (SCOPE_SKIP_KINDS) the kind of folder the runner gives it in (test_catalog_generate.py holds both to the
# runner's source). A skip with any other note, or with a scope note on a step or in a kind of folder the runner never
# gives it to, is a skip by failure.
_AFTER_STEP1 = ("2", "3b", "3d", "3e", "3f", "3g", "3h", "4", "5", "5b", "6b", "3c", "3a", "6", "7")   # the runner's execution order
SCOPE_SKIP_NOTES = {
    "SD 1.0x card (SD_SPEC 0): no CMD6, class not asked": ("5", "5b"),
    "step 4 did not switch and verify high speed": ("5", "5b"),
    "not a counterfeit": ("6b",),
    "census-only run": tuple(s for s in _AFTER_STEP1 if s != "4"),
    "conditional card: cold identify only": _AFTER_STEP1,
}
SCOPE_SKIP_KINDS = {
    "SD 1.0x card (SD_SPEC 0): no CMD6, class not asked": "full",
    "step 4 did not switch and verify high speed": "full",
    "not a counterfeit": "full",
    "census-only run": "census-only",
    "conditional card: cold identify only": "step1-only",
}


def is_scope_skip(step, note, kind="full"):
    """True when note is a scope rule's note, the runner gives it to this step, and it gives it in a folder of this kind
    (visit_kind())."""
    return step in SCOPE_SKIP_NOTES.get(note, ()) and SCOPE_SKIP_KINDS.get(note) == kind


def derived_canaries(card_dir, psn, steps, expect):
    """The CANARY lines the generator derives itself for the steps whose findings withhold the card (the identifies 1
    and 7, the census 4, the load arm 5, the capacity check 6b, and every gate and recovery identify pre-<step> and R<n>
    that steps.tsv names), so that a CANARY file the runner did not finish, or that was edited, cannot make a seating
    clean: check_step's lines on each transcript steps.tsv names, and one line for each of those steps whose row says
    it ran with no transcript to judge (run_test.sh exited non-zero, or the named log is not in the folder), that it
    was skipped by failure (any note but a scope rule's for that step and that kind of folder, is_scope_skip()), or that
    it has a status but ran or skipped. A
    step with no row is not one the visit reached. A gate or recovery identify that did not answer is the runner's own
    finding (the card stopped answering, recorded in steps 5-7's skips and the visit's end), so only one that ran with
    exit 0 is judged here."""
    out = []
    kind = visit_kind(card_dir)
    path_of = {step: step_log(card_dir, steps, step)[0] for step in ("1", "4", "5", "6b", "7")}
    for step in sorted((s for s in steps if is_gate_identify_step(s)), key=lambda s: (s[0], len(s), s)):
        path = step_log(card_dir, steps, step)[0]
        if path is None:
            entry = steps[step]
            if entry.get("status") == "ran" and entry.get("run_test_exit") == "0":
                out.append("CANARY: %s step %s: the identify ran and has no transcript to judge: %s"
                           % (psn, step, step_log(card_dir, steps, step)[1]))
            continue
        out += [l for l in check_step(step, psn, path, 0, expect, path_of["1"]) if l.startswith("CANARY:")]
    for step in ("1", "4", "5", "6b", "7"):
        path = path_of[step]
        if path is None:
            entry = steps.get(step)
            if entry is None:
                continue
            status, note = entry.get("status"), entry.get("note", "")
            if status == "ran":
                out.append("CANARY: %s step %s: the step ran and has no transcript to judge: %s"
                           % (psn, step, step_log(card_dir, steps, step)[1]))
            elif status == "skipped":
                if not is_scope_skip(step, note, kind):
                    out.append("CANARY: %s step %s: skipped by failure, not by scope: %s" % (psn, step, note or "no note"))
            else:
                out.append("CANARY: %s step %s: steps.tsv says %s, not ran or skipped" % (psn, step, status or "nothing"))
            continue
        run_exit = dec(steps.get(step, {}).get("run_test_exit"), 0)
        out += [l for l in check_step(step, psn, path, run_exit, expect, path_of["1"], path_of["4"]) if l.startswith("CANARY:")]
    return out


def register_canaries(psn, cold, census):
    """A step-4 CANARY for every register the cold identify and the census both printed with different bytes: the
    decoded tables would otherwise publish one reading and hide the other."""
    out = []
    if not cold or not census:
        return out
    for name in sorted(set(cold["regs"]) & set(census["regs"])):
        if name != "CID" and cold["regs"][name] and census["regs"][name] and cold["regs"][name] != census["regs"][name]:
            out.append("CANARY: %s step 4: REG-%s differs between the cold identify and the census: %s vs %s"
                       % (psn, name, _bytes_line(cold["regs"][name]), _bytes_line(census["regs"][name])))
    return out


PARTIAL_VISIT_DIRS = {"_census-only": "census-only", "_step1-only": "step1-only"}


def visit_kind(card_dir):
    """'full' for a folder directly under the catalog (a seating), 'census-only' or 'step1-only' for a visit folder under
    _census-only/ or _step1-only/."""
    return PARTIAL_VISIT_DIRS.get(os.path.basename(os.path.dirname(os.path.normpath(card_dir))), "full")


def _union(*groups):
    """The lines of every group, each once, in the order first seen."""
    seen, out = set(), []
    for group in groups:
        for line in group:
            if line not in seen:
                seen.add(line)
                out.append(line)
    return out


def load_cell(census, load, ran):
    """The state row's load cell: '-' the arm did not run; 'unusable' it ran and its transcript could not be used; else
    'clean', 'FAILED' or 'unproven' (it ran and its result is not proven). The arm runs behind a census whose capability
    row says it switched (hs_ok=1, hs_active=1); when that census did not also show the switch verified (HS is not yes),
    the verdict is followed by the census's own word, e.g. 'FAILED (census unverified)': what the arm saw is still the
    card's, and the census did not prove the switch it ran behind."""
    if not ran:
        return "-"
    if load is None:
        return "unusable"
    verdict = {True: "clean", False: "FAILED", None: "unproven"}[load_clean(load)]
    vocab = hs_vocab(census) if census is not None else None
    if vocab == "yes":
        return verdict
    return "%s (census %s)" % (verdict, vocab or "not usable")


def capacity_cell(cap, canaries, ran):
    """The state row's capacity cell: '-' the capacity check did not run; 'unusable' its transcript could not be used;
    '**FAKE** (...)' the claimed range wraps; 'verified' only when the CAPACITY line shows wrap=no, verified-to the last
    claimed sector, no stop, every point held, no failed probe and proof=every-modular-wrap, and no capacity CANARY
    stands; else 'UNPROVEN (<why>)'."""
    if not ran:
        return "-"
    if not cap:
        return "unusable"
    if cap.get("wrap") == "yes":
        return "**FAKE** (the claimed range wraps)"
    why = []
    if cap.get("wrap") != "no":
        why.append("wrap=%s" % cap.get("wrap"))
    if isinstance(cap.get("claimed"), int) and isinstance(cap.get("verified_to"), int) and cap["verified_to"] < cap["claimed"] - 1:
        why.append("verified to %d of %d" % (cap["verified_to"], cap["claimed"]))
    if cap.get("stopped") != "none":
        why.append("stopped=%s" % cap.get("stopped"))
    held, total = need(cap, "held"), need(cap, "total")
    if held is None or total is None:
        why.append("points held not stated")
    elif held < total:
        why.append("%d of %d points held" % (held, total))
    if cap.get("first_fail_lba") not in (-1, "-1", "none"):
        why.append("first_fail_lba=%s" % cap.get("first_fail_lba"))
    if cap.get("proof") != CAPACITY_FULL_PROOF:
        why.append("proof=%s" % cap.get("proof", "absent"))
    if not why and any(canary_step(c) == "6b" for c in canaries):
        why.append("a capacity CANARY stands")
    return "UNPROVEN (%s)" % "; ".join(why) if why else "verified"


def summarise_card(psn, card_dir, expect):
    card_expect = expect.get("cards", {}).get(psn)
    steps = read_steps(card_dir)
    paths, parsed, excluded = {}, {}, {}
    for kind, step_id in (("cold", "1"), ("census", "4"), ("load", "5"), ("capacity", "6b"), ("closing", "7")):
        path, why = step_log(card_dir, steps, step_id)
        paths[kind], parsed[kind] = path, None
        if path is None:
            if step_id in steps:
                excluded[kind] = why                     # a step row exists and says it did not run cleanly
            continue
        f = parse_log(path)
        why = transcript_unfit(f, psn, kind=kind)
        if why:
            excluded[kind] = why
            paths[kind] = None
            if kind == "census" and "noinit" in f:
                excluded[kind] = "NOINIT"
        else:
            parsed[kind] = f
    census, cold = parsed["census"], parsed["cold"]
    if census and cold:
        c_cid, k_cid = census["regs"].get("CID"), cold["regs"].get("CID")
        if not c_cid or not k_cid or c_cid != k_cid:
            note = "the cold identify's CID and the census's CID differ or one is absent: neither is merged"
            for kind in ("cold", "census"):
                excluded[kind] = note
                paths[kind], parsed[kind] = None, None
            census = cold = None
    merged = {}
    for src in (cold, census):
        if src:
            merged.update({k: v for k, v in src["regs"].items() if v})
    carrier = {"regs": merged}
    decoded = decode_regs(carrier)
    cls, why = classify_hs(census, parsed["load"], card_expect)
    if census and "capability" in census:
        state, state_reason = "census", ""
    elif "census" in excluded:
        state, state_reason = "census failed: " + excluded["census"], excluded["census"]
    elif cold:
        state, state_reason = "identify-only", "no census transcript"
    else:
        state, state_reason = "none", excluded.get("cold", "no usable transcript")
    canaries = _union(canary_lines(card_dir, psn), build_canaries(card_dir, psn), derived_canaries(card_dir, psn, steps, expect),
                      register_canaries(psn, cold, census))
    capacity = (parsed["capacity"] or {}).get("capacity")
    summary = {
        "psn": psn,
        "name": (card_expect or {}).get("name") or "(record owed)",
        "counterfeit": bool((card_expect or {}).get("flags", {}).get("counterfeit")),
        "load_cell": load_cell(census, parsed["load"], steps.get("5", {}).get("status") == "ran"),
        "capacity_cell": capacity_cell(capacity, canaries, steps.get("6b", {}).get("status") == "ran"),
        "dir": card_dir,
        "provenance": visit_kind(card_dir),
        "visit": os.path.basename(os.path.normpath(card_dir)),
        "state": state,
        "state_reason": state_reason,
        "excluded": excluded,
        "paths": {k: (os.path.relpath(v, CATALOG_DIR) if v else None) for k, v in paths.items()},
        "steps": steps,
        "decoded": decoded,
        "hs_vocab": hs_vocab(census) if census else None,
        "hs_class": cls,
        "hs_reason": why,
        "load_clean": load_clean(parsed["load"]),
        "capacity": capacity,
        "canaries": canaries,
        "census": census,
        "cold": cold,
    }
    return summary, parsed


# ---------------------------------------------------------------------------------------------
# Archived (August) rows
# ---------------------------------------------------------------------------------------------


def parse_card_state(path):
    """The August CARD-STATE.md: header facts, table rows and raw register blocks, keyed by PSN."""
    with open(path, "r", encoding="utf-8") as handle:
        text = handle.read()
    out = {"rows": {}, "order": [], "regs": {}, "driver": None, "log": None}
    m = re.search(r"\*\*Driver `v([^`]+)`", text)
    if m:
        out["driver"] = m.group(1)
    m = re.search(r"\*\*Generated\*\* from `([^`]+)`", text)
    if m:
        out["log"] = m.group(1)
    in_table = False
    for line in text.splitlines():
        if line.startswith("## Every card"):
            in_table = True
            continue
        if in_table and line.startswith("## "):
            in_table = False
        if in_table and line.startswith("| ") and not line.startswith("| Card") and not line.startswith("|---"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 11:
                psn = cells[2].strip("`$").upper()
                out["rows"][psn] = {"line": line, "cells": cells}
                out["order"].append(psn)
    for m in re.finditer(r"### `\$([0-9A-F]{8})` .*?\n\n```\nCID: (.*?)\nCSD: (.*?)\nSCR: (.*?)\n```", text, re.S):
        out["regs"][m.group(1)] = {"CID": m.group(2), "CSD": m.group(3), "SCR": m.group(4)}
    return out


SUPERSEDED_HEADING = "## Hand-kept notes superseded by a regenerated row"
# A hand-kept note whose card has no published row in this file: its row is withheld by a CANARY of its own, or the card
# had a regenerated row once and has none now. The note is kept word for word, never beside a Withheld row and never
# under SUPERSEDED_HEADING, which would say a row exists.
UNPUBLISHED_HEADING = "## Hand-kept notes of a card with no published row"
WITHHELD_STATUS = "**Withheld from the regenerated table.**"
_SUPERSEDED_LABEL = "superseded by its regenerated row"
_UNPUBLISHED_LABEL = "hand-kept; its card has no published row now"
_NOTE_LIST_LINE = re.compile(r"^- `\$([0-9A-F]{8})` \((%s|%s)\): (.*)$"
                             % (re.escape(_SUPERSEDED_LABEL), re.escape(_UNPUBLISHED_LABEL)))


def parse_notes(path):
    """The notes file's hand-kept table rows, and the note list lines an earlier run wrote under SUPERSEDED_HEADING or
    UNPUBLISHED_HEADING (superseded=True, body: the note's cells as that line keeps them)."""
    rows = []
    if not os.path.isfile(path):
        return rows
    with open(path, "r", encoding="utf-8") as handle:
        note_lines = handle.read().splitlines()
    for line in note_lines:
        if line.startswith("| `$"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 4 and cells[3].startswith(WITHHELD_STATUS):
                continue                     # made afresh by every write from that run's canaries, never hand-kept
            rows.append({"psn": cells[0].strip("`$").upper(), "line": line.rstrip("\n"), "cells": cells})
        m = _NOTE_LIST_LINE.match(line)
        if m:
            rows.append({"psn": m.group(1), "line": line.rstrip("\n"), "superseded": True, "body": m.group(3)})
    return rows


def note_body(row):
    """A note's cells after the PSN, word for word, as one list line keeps them."""
    return row["body"] if row.get("superseded") else " · ".join(row["cells"][1:])


def superseded_line(row):
    """The list line a hand-kept note row becomes once its card has a regenerated row: its cells, kept word for word, in a
    form that is not a table row."""
    return "- `$%s` (%s): %s" % (row["psn"], _SUPERSEDED_LABEL, note_body(row))


def unpublished_line(row):
    """The list line a hand-kept note becomes while its card has no published row (UNPUBLISHED_HEADING)."""
    return "- `$%s` (%s): %s" % (row["psn"], _UNPUBLISHED_LABEL, note_body(row))


def notes_list(text, heading):
    """The list lines under one heading of a notes text, up to the next heading."""
    if heading not in text:
        return []
    part = text.split(heading, 1)[1].split("\n## ", 1)[0]
    return [line for line in part.strip().splitlines() if line.startswith("- ")]


# ---------------------------------------------------------------------------------------------
# Writing the catalog
# ---------------------------------------------------------------------------------------------


def hs_cell(vocab):
    if vocab == "yes":
        return "**yes**"
    if vocab and vocab.startswith("stage"):
        return "**%s**" % vocab
    if vocab and vocab.startswith("err"):
        return "**%s**" % vocab                   # the code the census printed, as it printed it
    return vocab or "**?**"                       # the legend's word for a census that does not show the HS result


def silicon_key(dec, census):
    cid = dec.get("cid")
    if not cid:
        return "?"
    return "$%02X_%s_%s" % (cid["mid"], cid["pnm"].rstrip(), cid["prv"])


def mdt_text(cid):
    """A CID's manufacturing date as year/month, marked when the month is not 1 to 12 (section 5.2), or '?'."""
    if not cid:
        return "?"
    text = "%d/%d" % (cid["year"], cid["month"])
    return text if 1 <= cid["month"] <= 12 else text + " (date invalid)"


def tran_speed_text(hz, code):
    """TRAN_SPEED as Hz, or 'reserved' with its code when Table 5-6 gives the unit or the time value no meaning."""
    return "%s Hz" % hz if hz is not None else "reserved ($%02X)" % code


_UHS_GRADES = (0, 1, 3)                    # Table 4-52: 0 less than 10 MB/s, 1 and 3 the grades; the rest reserved
_VIDEO_CLASSES = (0, 6, 10, 30, 60, 90)    # Table 4-54: 0 not supported; the rest reserved


def sdstat_text(sd):
    """The SD Status cell: speed class, UHS speed grade, video speed class and AU size, a reserved value said so and a 0
    that means 'none' (UHS grade 0, video class 0) never printed as a grade."""
    speed = "C%d" % sd["speed_class"] if sd["speed_class"] is not None else "C? (reserved %d)" % sd["speed_class_code"]
    grade = sd["uhs_speed_grade"]
    uhs = "U none" if grade == 0 else ("U%d" % grade if grade in _UHS_GRADES else "U? (reserved %d)" % grade)
    vsc = sd["video_speed_class"]
    video = "V none" if vsc == 0 else ("V%d" % vsc if vsc in _VIDEO_CLASSES else "V? (reserved %d)" % vsc)
    return "%s %s %s AU %s" % (speed, uhs, video, sd["au_size"])


def card_name(summary):
    """The card's name as its rows print it: the expectation table's, marked when the table flags it counterfeit."""
    name = summary["name"]
    if summary.get("counterfeit"):
        name += " **(counterfeit)**"
    return name


def state_row(summary):
    census = summary["census"]
    dec = summary["decoded"]
    cap = census.get("capability", {})
    probe = census.get("probe", {})
    cid = dec.get("cid")
    wp = "%s/%s" % (cap.get("perm_wp", "?"), cap.get("tmp_wp", "?"))
    warn, caps = cap_int(cap, "warnings"), cap_int(cap, "caps")
    wc = "%s/%s" % ("$%02X" % warn if warn is not None else "?", "$%02X" % caps if caps is not None else "?")
    key = "`%s`" % silicon_key(dec, census)
    if cid and (not cid["crc7_ok"] or cid["end_bit"] != 1):
        key += " (CID CRC-7 bad)"
    name = card_name(summary)
    if summary.get("provenance", "full") != "full":
        name += " (%s visit %s)" % (summary["provenance"], summary["visit"])
    return "| %s | %s | `$%s` | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
        name, key, summary["psn"], mdt_text(cid), hs_cell(summary["hs_vocab"]),
        cap.get("hs_err", "?"), busy_cell(probe), wp, wc,
        probe.get("crc_std", "?"), probe.get("crc_hs", "?"), summary["hs_class"], summary.get("load_cell", "-"),
        summary.get("capacity_cell", "-"))


def decoded_row(summary):
    dec = summary["decoded"]
    csd, scr, ocr, sd = dec.get("csd"), dec.get("scr"), dec.get("ocr"), dec.get("sdstat")
    cells = [card_name(summary), "`$%s`" % summary["psn"]]
    cells.append("v%s %d MB%s" % (csd["version"], csd["capacity_mb"], "" if csd["crc7_ok"] else " (CSD CRC7 bad)")
                 if csd and csd.get("capacity_mb") is not None else "?")
    cells.append(tran_speed_text(csd["tran_speed_hz"], csd["tran_speed_code"]) if csd else "?")
    klass = "%s %s" % (card_class(ocr, csd), "CCS" if ocr and ocr["ccs"] else "no CCS") if ocr or csd else "?"
    if summary.get("counterfeit"):
        klass += "; counterfeit: the capacity is what the registers claim"
    cell = summary.get("capacity_cell")
    if cell is None:
        cell = capacity_cell(summary.get("capacity"), [], bool(summary.get("capacity")))
    if cell not in ("-", "verified"):
        klass += "; capacity %s" % cell.replace("**", "")
    cells.append(klass)
    # an SCR whose SD_BUS_WIDTHS lacks bit 0 or bit 2 is not the card's register (scr_valid()): its fields are shown as
    # read, and marked
    scr_mark = ("" if not scr or (scr["sd_bus_widths"] & SCR_BUS_WIDTHS_REQUIRED) == SCR_BUS_WIDTHS_REQUIRED
                else " (not a valid SCR: SD_BUS_WIDTHS $%X lacks bit 0 or bit 2)" % scr["sd_bus_widths"])
    cells.append("SD %s (SPEC=%d)%s" % (scr["spec_version"], scr["sd_spec"], scr_mark) if scr else "?")
    cells.append(", ".join(scr["cmd_support_names"]) or "none" if scr else "?")
    cells.append("sec %d, bus $%X" % (scr["sd_security"], scr["sd_bus_widths"]) if scr else "?")
    cells.append("$%08X S18A=%d" % (ocr["value"], ocr["s18a"]) if ocr else "?")
    cells.append(sdstat_text(sd) if sd else "?")
    return "| " + " | ".join(cells) + " |"


def _bytes_line(reg):
    return " ".join("$%02X" % b for b in reg) if reg else ""


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(tmp, path)


def build_state_doc(summaries, august, drivers, notes_text):
    n = len(summaries)
    tallies = {"yes": 0, "decline": 0, "pre": 0, "stage4": 0, "other": 0, "sat": 0, "sat_old": 0}
    for s in summaries:
        v = s["hs_vocab"]
        if v == "yes":
            tallies["yes"] += 1
        elif v == "decline":
            tallies["decline"] += 1
        elif v == "no-cmd6":
            tallies["pre"] += 1
        elif v == "stage4":
            tallies["stage4"] += 1
        else:
            tallies["other"] += 1
        busy, legacy = probe_busy(s["census"].get("probe", {}))
        if busy is not None and busy >= (FLUSH_SATURATED if legacy else BUSY_CEILING_US):
            tallies["sat_old" if legacy else "sat"] += 1
    out = []
    out.append("# Card State — what we know about every card\n")
    out.append("**Generated** from `tools/logs/catalog/*/` by `tools/catalog_generate.py`. **Do not hand-edit.**\n")
    out.append("**Driver %s · %d cards regenerated in the catalog pass · every figure from one seating per card.**\n"
               % (" / ".join("`v%s`" % d for d in sorted(drivers)) or "`unknown`", n))
    out.append("> *** A row here comes from its own seating's transcripts and from nothing older: the census, the load arm and the\n"
               "> capacity check, and the seating's cold identify for a register the census did not print (a register both\n"
               "> printed with different bytes is a CANARY, never merged). *** A card with no new transcript is not in this\n"
               "> table: its August row is kept, marked with the driver it was taken on, in the status notes at the end of this file.\n")
    out.append("`$0000_0E2F` is never-format: it is read, never written.\n")
    partial_visits = [s for s in summaries if s.get("provenance", "full") != "full"]
    if partial_visits:
        out.append("A card whose name cell says `census-only visit` has no full seating: its row is from a `--census-only` visit's "
                   "census transcript alone, so the load arm, the capacity check and every suite are absent (`-`), not passed.\n")
    out.append("## Headline\n")
    out.append("| | count |\n|---|---:|")
    out.append("| **Negotiate high speed** (verified) | **%d** |" % tallies["yes"])
    out.append("| **Clean decline** | %d |" % tallies["decline"])
    out.append("| **No CMD6** — `SD_SPEC == 0` (SD 1.0x), never asked | %d |" % tallies["pre"])
    out.append("| **Stage 4** — switched, our verify read failed | **%d** |" % tallies["stage4"])
    out.append("| Other | %d |" % tallies["other"])
    out.append("| Init busy wait **censored** (busy µs ≥500_000, the ceiling) | %d |" % tallies["sat"])
    out.append("| Recovery flush **saturated** (≥65_536 clocks, an archived transcript's old measure) | %d |\n" % tallies["sat_old"])
    out.append("## Every card\n")
    out.append("`HS` keeps the August vocabulary (yes · decline · no-cmd6 · stageN; August's pre-2.0 label survives only in quoted archived rows), "
               "with `unverified` for a card that negotiated over a verify sector that cannot tell a dead link from data, or "
               "without the line that says, and `disagree` for a census whose capability row contradicts itself (hs_ok and "
               "hs_active differ, or hs_ok=1 comes with an error). `yes` is a card that negotiated high speed and verified "
               "it over a verify sector that tells a dead link from data. `decline` is a card the census says was asked "
               "(hs_asked=1) whose valid SCR says SD_SPEC 1 or above and that said no; `no-cmd6` is a card whose valid SCR "
               "says SD_SPEC 0, which the driver sends no CMD6. `unknown` is a card "
               "the census holds no valid SCR of (not read, damaged, or its SD_BUS_WIDTHS lacks bit 0 or bit 2, which every "
               "card sets; an all-zero SCR fails that), so its SD_SPEC is not shown: it is neither decline nor no-cmd6. "
               "`not-asked` is a census that says the driver did not ask the card, and `errN` a negotiation that failed with "
               "error N at a stage the transcript does not show. `**?**` is a census that does not show the result: no "
               "capability row, one without hs_ok or hs_err, or an err=0 row that would read as a decline without hs_asked=1 "
               "to show the card was asked. `class` is the catalog pass's own "
               "(plan section 4.2). `load` is the high-speed load arm's verdict: clean, FAILED, unproven (it ran and its "
               "result is not proven), unusable (it ran and its transcript could not be used), `-` (it did not run); a "
               "verdict taken behind a census that did not verify high speed carries the census's word in brackets, e.g. "
               "`FAILED (census unverified)`. `capacity` is the capacity check's: "
               "verified (every modular wrap excluded and every point held), UNPROVEN with the reason, **FAKE** (the claimed "
               "range wraps), unusable, or `-` (it did not run). A card the expectation table flags counterfeit is marked "
               "**(counterfeit)**: its registers state what the card claims.\n")
    out.append("| Card | Silicon key | PSN | MDT | HS | err | busy µs | WP p/t | warn/caps | CRC std | CRC hs | class | load | capacity |")
    out.append("|---|---|---|---|---|---:|---|---|---|---|---|---|---|---|")
    for s in summaries:
        out.append(state_row(s))
    out.append("")
    out.append("## Decoded registers\n")
    out.append("Decoded by `tools/catalog_generate.py`, each field pinned to the SD Physical Layer spec v9.10 in its source.\n")
    out.append("| Card | PSN | CSD | TRAN_SPEED | Class | SCR | CMD_SUPPORT (SCR[36:32]) | Security | OCR | SD Status |")
    out.append("|---|---|---|---|---|---|---|---|---|---|")
    for s in summaries:
        out.append(decoded_row(s))
    out.append("")
    out.append("## Raw registers\n")
    for s in summaries:
        regs = {}
        for src in (s["cold"], s["census"]):
            if src:
                regs.update({k: v for k, v in src["regs"].items() if v})
        out.append("### `$%s` — %s\n" % (s["psn"], card_name(s)))
        out.append("```")
        for name in sorted(regs):
            out.append("%s: %s" % (name, _bytes_line(regs[name])))
        out.append("```\n")
    out.append("## Status notes since the census\n")
    out.append("Generated into `DOCs/cards/CARD-STATE-NOTES.md` with this file; a card here at its August row was not re-run.\n")
    out.append(notes_text)
    return "\n".join(out) + "\n"


def build_notes(summaries, august, notes_rows, expect, partial=(), withheld=()):
    """The notes file: every hand-kept row whose card has no regenerated row, every card whose regenerated row is withheld
    by a CANARY of its own (withheld: [(summary, its blocking CANARY lines)]) named with the first of them, every card with
    a folder and no usable census named with its state, and every August card with no new transcript at its August row.
    A card with a regenerated row has no note row, whatever the old row said; that row is not dropped silently but listed,
    word for word, under SUPERSEDED_HEADING. A withheld card has one row, its Withheld row: its hand-kept note is listed,
    word for word, under UNPUBLISHED_HEADING. A list line an earlier run wrote under either heading is carried on, under
    SUPERSEDED_HEADING while its card has a row here and under UNPUBLISHED_HEADING while it has none."""
    have = {s["psn"] for s in summaries}
    held = {s["psn"] for s, _ in withheld}
    partial_by_psn = {s["psn"]: s for s in partial}
    out = ["| PSN | Silicon key | MDT | Status |", "|---|---|---|---|"]
    superseded, unpublished = [], []
    for row in notes_rows:
        if row["psn"] in have:
            superseded.append(superseded_line(row))       # the census row now exists
        elif row.get("superseded") or row["psn"] in held:
            unpublished.append(unpublished_line(row))     # the card has no published row now
        else:
            out.append(row["line"])
    for s, lines in withheld:
        cid = s["decoded"].get("cid")
        out.append("| `$%s` | `%s` | %s | %s A CANARY of this card's own stands for its seating (%d; the first: %s), so its "
                   "row is not published; the row is in the generator's preview and every CANARY in behaviour-candidates.md. |"
                   % (s["psn"], silicon_key(s["decoded"], None), mdt_text(cid), WITHHELD_STATUS, len(lines),
                      lines[0].replace("|", "/")))
    seen = {r["psn"] for r in notes_rows if not r.get("superseded")} | held
    drv = august["driver"] if august else "?"
    log = august["log"] if august else "?"
    for psn in (august["order"] if august else []):
        if psn in have or psn in seen:
            continue
        cells = august["rows"][psn]["cells"]
        part = partial_by_psn.get(psn)
        why = ("A folder exists and its state is **%s**: no new transcript could be used. " % part["state"]) if part else "No new transcript. "
        status = ("**August row, not re-run.** Taken on driver `v%s` from `%s`, 2026-08-24. %sIt is "
                  "kept here and not in the regenerated table. %s: HS %s, err %s, flush clocks (August's measure) %s, WP %s, warn/caps %s, "
                  "CRC std %s, CRC hs %s." % (drv, log, why, cells[0], cells[4], cells[5], cells[6], cells[7], cells[8],
                                              cells[9], cells[10]))
        card = expect.get("cards", {}).get(psn, {})
        if card.get("scope") in ("cannot-run", "retired"):
            status += " Scope: %s (%s)." % (card["scope"], card.get("scope_reason", ""))
        out.append("| `$%s` | %s | %s | %s |" % (psn, cells[1], cells[3], status))
    in_august = set(august["order"]) if august else set()
    for psn, part in sorted(partial_by_psn.items()):
        if psn in have or psn in seen or psn in in_august or psn in held:
            continue
        out.append("| `$%s` | ? | ? | **%s.** A folder exists%s and no census row could be made from it%s. |"
                   % (psn, part["state"], ("" if part.get("provenance", "full") == "full"
                                           else " (a %s visit, %s, not a full seating)" % (part["provenance"], part["visit"])), ("; excluded: " + "; ".join("%s: %s" % kvp for kvp in sorted(part["excluded"].items())))
                      if part["excluded"] else ""))
    for heading, lines in ((SUPERSEDED_HEADING, superseded), (UNPUBLISHED_HEADING, unpublished)):
        kept = []
        for line in lines:
            if line not in kept:
                kept.append(line)
        if kept:
            out += ["", heading, ""] + kept
    return "\n".join(out) + "\n"


def isp_rows(summaries, expect, withheld=None):
    """(text, refusals): the candidate rows of every censused card, built by build_rows() exactly as cards-rows builds them
    (the table's keys and values cross-checked, a card already in the table kept, two transcripts of one card compared).
    A transcript that is refused gets a comment saying why and no row, and is counted. A card whose catalog row is
    withheld by a CANARY of its own (withheld: {psn: its blocking CANARY lines}) keeps its candidate row, with a WITHHELD
    comment naming the first of them, so that a row is not pasted without that CANARY being read."""
    entries = [(s["census"]["path"], (s["cold"] or {}).get("path")) for s in summaries if s["census"]]
    result = build_rows(entries, expect, CARDS_TABLE_PATH, strict=False)    # the table is read: an unreadable one raises
    text = cards_rows_text(result["new"], result["count"])
    notes = ["' WITHHELD: PSN %s: its catalog row is withheld by a CANARY of its own (%d; the first: %s); read it before this "
             "card's row is added" % (psn, len(lines), lines[0]) for psn, lines in sorted((withheld or {}).items())]
    notes += ["' KEPT: %s; no row" % kept_text(r) for r in result["kept"]]
    notes += ["' REFUSED, no row: %s: %s" % (os.path.basename(p), why) for p, why in result["refused"]]
    return text + "".join(line + "\n" for line in notes), len(result["refused"])


def canary_step(line):
    """The step id a CANARY line names ('CANARY: <psn> step 4: ...'), or None."""
    m = re.match(r"^CANARY: \S+ step (\S+?):", line)
    return m.group(1) if m else None


# Which CANARY blocks generate --write, and how far. Step 0 is the seating itself: a build from uncommitted source or
# judging code, an expectation table or card-state directory other than the committed one, a missing CANARY file or
# build.txt, an end that is not recorded or not this folder's. It describes the build and the judging, not one card, so
# it refuses the whole write (SEATING_BLOCKING_STEPS). The rest are one card's, and card_blocking() is the rule: its row
# is withheld from what is written and named in the notes, and every other card is written. They are steps 1 and 7 (the
# cold and the closing identify, whose findings are the card's identity), the census, the load arm and the capacity
# check (whose findings are the catalog's), the runner's identifies between the steps (a write gate's pre-<step>, a
# recovery's R<n>, judged as identifies), and an identity finding at any step.
# Step 6 (error_injection) is not among them: how a card behaves under forced faults is a behaviour finding the catalog
# records, not a reason to withhold it; nor are the suites and the formats, except for the identity findings. Every
# CANARY that blocks takes the card out of the high-speed candidacy too.
SEATING_BLOCKING_STEPS = ("0",)
CARD_BLOCKING_STEPS = ("1", "4", "5", "6b", "7")
# A CANARY that says a transcript named another card, or could not be tied to this one, is the card's at whatever step
# the runner recorded it (a suite's or a format's id included). The runner stops the visit on each of them (exit 20 at
# step 1, 30 after it), so such a folder is filed under _refused/ and is not read; a seating folder that carries one is
# withheld all the same.
IDENTITY_CANARY_WORDS = ("IDENTITY-CHANGED", "IDENTITY-UNKNOWN", "CARD-GATE", "PSN-INVALID", "PSN-MISMATCH")


def card_blocking(line):
    """True for a CANARY line that withholds its card's row: one of CARD_BLOCKING_STEPS or of a gate or recovery
    identify, or an identity finding (IDENTITY_CANARY_WORDS) at any step."""
    step = canary_step(line)
    if step is None:
        return False
    if step in CARD_BLOCKING_STEPS or is_gate_identify_step(step):
        return True
    parts = line.split(":", 2)
    return len(parts) == 3 and parts[2].strip().startswith(IDENTITY_CANARY_WORDS)


def _hs_canaries(summary):
    return [c for c in summary["canaries"] if canary_step(c) in SEATING_BLOCKING_STEPS or card_blocking(c)]


def hs_doc(summaries, all_cards):
    by_class = {}
    for s in summaries:
        by_class.setdefault(s["hs_class"], []).append(s)
    out = ["# High-speed candidacy — catalog pass\n",
           "Generated by `tools/catalog_generate.py` from `tools/logs/catalog/*/`. The classes are the plan's section 4.2; "
           "this pass only finds candidates, and front 6 certifies them. A card with a seating, identify, census, "
           "load-arm or capacity CANARY, or an identity CANARY at any step, is never a candidate.\n",
           "## Candidates (class **holds**)\n"]
    held = [s for s in by_class.get("holds", []) if not _hs_canaries(s)]
    for s in held:
        out.append("- %s `$%s`: %s" % (card_name(s), s["psn"], s["hs_reason"]))
    if not held:
        out.append("- none")
    out.append("")
    disq = [s for s in by_class.get("holds", []) if _hs_canaries(s)]
    if disq:
        out.append("## Disqualified by a CANARY\n")
        for s in disq:
            out.append("- %s `$%s`: %s" % (card_name(s), s["psn"], "; ".join(_hs_canaries(s))))
        out.append("")
    out.append("## Every card\n")
    out.append("| Card | PSN | Class | August | Why | A→B / B→C (32 KB us) |")
    out.append("|---|---|---|---|---|---|")
    for s in summaries:
        abc = (s["census"] or {}).get("abc")
        ab = bc = "-"
        if abc:
            ab = "%+d" % (abc["B"][1] - abc["A"][1])
            bc = "%+d" % (abc["C"][1] - abc["B"][1])
        out.append("| %s | `$%s` | **%s** | %s | %s | %s / %s |" % (
            card_name(s), s["psn"], s["hs_class"], all_cards.get(s["psn"], {}).get("hs_august", "-"), s["hs_reason"], ab, bc))
    out.append("")
    out.append("`A→B` is the control (no intervention between the two reads); `B→C` carries the high-speed attempt. "
               "They are recorded for the declining and stage-4 cards and stay internal.\n")
    return "\n".join(out) + "\n"


def behaviour_doc(summaries, expect):
    out = ["# Behaviour candidates — catalog pass\n",
           "Generated by `tools/catalog_generate.py`. Every line is either a CANARY the runner printed or something the "
           "decoders found in the registers. Each is worked at the desk into exactly one of: a new `CARD-BEHAVIORS.md` "
           "entry, a *seen on* addition, or a punch-list defect.\n"]
    for s in summaries:
        items = []
        for line in s["canaries"]:
            items.append(line)
        dec = s["decoded"]
        cid, csd, scr = dec.get("cid"), dec.get("csd"), dec.get("scr")
        if cid and not cid["crc7_ok"]:
            items.append("OBSERVED: CID CRC7 is $%02X, computed $%02X" % (cid["crc7"], cid["crc7_computed"]))
        if csd and not csd["crc7_ok"]:
            items.append("OBSERVED: CSD CRC7 is $%02X, computed $%02X" % (csd["crc7"], csd["crc7_computed"]))
        if scr and scr["sd_spec"] == 0 and (scr["sd_bus_widths"] & SCR_BUS_WIDTHS_REQUIRED) == SCR_BUS_WIDTHS_REQUIRED:
            items.append("OBSERVED: SD_SPEC is 0 (Version 1.0x): the driver does not ask this card for CMD6")
        if scr and dec.get("ocr") and scr["cmd20"] == 0 and card_class(dec.get("ocr"), csd) == "SDXC" and \
                dec.get("sdstat") and (dec["sdstat"]["speed_class"] or dec["sdstat"]["uhs_speed_grade"]
                                       or dec["sdstat"]["video_speed_class"]):
            items.append("OBSERVED: SDXC card with a speed class and no CMD20 in SCR[32] (Table 5-23: mandatory for SDXC "
                         "when a speed class is supported)")
        # pending D1 raises no crc_hs CANARY (the fingerprint is the driver's open defect, not the card's), so it is listed
        # here for the desk
        if s["hs_class"] in ("switches but misbehaves", "claims and fails", "unclassified", "pending D1"):
            items.append("OBSERVED: high-speed class %s (%s)" % (s["hs_class"], s["hs_reason"]))
        cap = s.get("capacity")
        if cap:
            items.append("OBSERVED: capacity check claimed=%s verified-to=%s first_fail_lba=%s held=%s of %s wrap=%s stopped=%s; %s; "
                         "capacity %s" % (cap.get("claimed"), cap.get("verified_to"), cap.get("first_fail_lba"), cap.get("held"),
                                          cap.get("total"), cap.get("wrap"), cap.get("stopped"), capacity_proof_text(cap),
                                          s.get("capacity_cell") or capacity_cell(cap, s["canaries"], True)))
        for kind, why in sorted(s.get("excluded", {}).items()):
            items.append("OBSERVED: the %s transcript was not used: %s" % (kind, why))
        if not items:
            continue
        out.append("## %s `$%s`\n" % (card_name(s), s["psn"]))
        for item in items:
            out.append("- %s\n  - [ ] new behaviour  - [ ] seen-on addition  - [ ] punch-list defect" % item)
        out.append("")
    if len(out) == 2:
        out.append("No canaries and no observations.\n")
    return "\n".join(out) + "\n"


_VISIT_FOLDER = re.compile(r"([0-9A-F]{8})-(\d{6}-\d{6})(?:-(\d+))?")


def _step1_conflict(path, psn):
    """Why the folder's step 1 transcript, when it has one, is not PSN's (it names another card, or a PSN that is not 8 hex
    digits), or None."""
    cold_path, _ = step_log(path, read_steps(path), "1")
    if not cold_path:
        return None
    f = parse_log(cold_path)
    named = {f.get("psn")} - {None}
    cid = f["regs"].get("CID")
    if cid and len(cid) == 16:
        named.add(decode_cid(cid)["psn_hex"])
    if f.get("psn_invalid") is not None:
        return "its step 1 transcript prints PSN %r, which is not 8 hex digits" % f["psn_invalid"]
    if named - {psn}:
        return "its step 1 transcript names PSN %s, not %s: another card's visit" % (", ".join(sorted(named - {psn})), psn)
    return None


def collect_cards(catalog_dir):
    """({PSN: folder}, [(name, reason)]): the one folder that speaks for each card.

    Which folder wins. A seating folder <PSN>/ whose step 1 transcript, when it has one, names that PSN and CID always
    wins. A card with no usable seating takes a partial visit: the folders <PSN>-<YYMMDD-HHMMSS>[-n] under _census-only/
    and _step1-only/. A census-only visit beats every step1-only visit, since a later visit that stopped at step 1 must
    not hide a census already taken; within a kind the newest timestamp wins (the -n suffix orders two visits of one
    second). A visit's folder is read
    exactly as a seating is (summarise_card()); its summary carries provenance 'census-only' or 'step1-only' and the
    visit's folder name, which the generated documents print.

    What is never read. _refused/ and _superseded/ are not read at all, and neither are the other folders that begin with
    '_' or '.' (_generated, _work-*, _refused-*), which are not reported. A seating or visit folder with any other name, or
    whose step 1 transcript names another card, is ignored and named in the second list (a visit as '<kind>/<name>'), so
    that nothing is dropped silently; a seating that is ignored does not stop a partial visit of that PSN being used."""
    found, ignored = {}, []
    if not os.path.isdir(catalog_dir):
        return found, ignored
    for name in sorted(os.listdir(catalog_dir)):
        if name.startswith("_") or name.startswith("."):
            continue
        path = os.path.join(catalog_dir, name)
        if not os.path.isdir(path):
            continue
        if not re.fullmatch(r"[0-9A-F]{8}", name):
            ignored.append((name, "the folder name is not an 8-digit upper-case hex PSN"))
            continue
        why = _step1_conflict(path, name)
        if why:
            ignored.append((name, why))
            continue
        found[name] = path
    newest = {}
    for kind in sorted(PARTIAL_VISIT_DIRS):
        base = os.path.join(catalog_dir, kind)
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            path = os.path.join(base, name)
            if not os.path.isdir(path):
                continue
            label = "%s/%s" % (kind, name)
            m = _VISIT_FOLDER.fullmatch(name)
            if not m:
                ignored.append((label, "the folder name is not <8-digit upper-case hex PSN>-<YYMMDD-HHMMSS>"))
                continue
            why = _step1_conflict(path, m.group(1))
            if why:
                ignored.append((label, why))
                continue
            order = (kind == "_census-only", m.group(2), int(m.group(3) or 1))
            if m.group(1) not in newest or order > newest[m.group(1)][0]:
                newest[m.group(1)] = (order, path)
    for psn, (_, path) in newest.items():
        found.setdefault(psn, path)
    return dict(sorted(found.items())), ignored


ARCHIVE_PERFORMANCE_GLOB = "SD-CARD-PERFORMANCE*.md"


def archive_missing(cards_dir):
    """What plan section 2 requires in DOCs/cards/archive/catalog-2026-08-24/ before any row is replaced, and is not
    there: a non-empty copy of every document directly in DOCs/cards/ (CARD-STATE.md and its notes included), and the
    copy of the shipped SD-CARD-PERFORMANCE.md's per-card table. Names only; empty when the archive is complete."""
    archive = os.path.join(cards_dir, "archive", "catalog-2026-08-24")
    if not os.path.isdir(archive):
        return ["the archive directory itself"]
    missing = []
    wanted = {"CARD-STATE.md", "CARD-STATE-NOTES.md"}
    if os.path.isdir(cards_dir):
        wanted |= {n for n in os.listdir(cards_dir) if n.endswith(".md") and os.path.isfile(os.path.join(cards_dir, n))}
    for name in sorted(wanted):
        copy = os.path.join(archive, name)
        if not (os.path.isfile(copy) and os.path.getsize(copy) > 0):
            missing.append(name)
    if not any(os.path.getsize(p) > 0 for p in glob.glob(os.path.join(archive, ARCHIVE_PERFORMANCE_GLOB))):
        missing.append(ARCHIVE_PERFORMANCE_GLOB + " (the performance table's copy)")
    return missing


# ---------------------------------------------------------------------------------------------
# The published performance figures
# ---------------------------------------------------------------------------------------------

# DOCs/SD-CARD-PERFORMANCE.md section 6, "Methodology": the six published columns, the benchmark
# row each is read from (op, bytes per iteration), and the column's weight in the score (the weights
# add to 100).
PERF_COLUMNS = (
    ("File Rd", "file_read", 262_144, 25),
    ("File Wr", "file_write", 32_768, 20),
    ("Rd 64x", "raw_read", 32_768, 20),
    ("Wr 64x", "raw_write", 32_768, 20),
    ("Rd 1x", "raw_read", 512, 10),
    ("Wr 1x", "raw_write", 512, 5),
)
PERF_TOOL = "performance_benchmark"
PERF_ARM = "std"
FIGURES_PATH = os.path.join(GENERATED_DIR, "performance-figures.generated.md")
PERF_DOC = os.path.join(ROOT, "DOCs", "SD-CARD-PERFORMANCE.md")
PERF_HEADING = "### Performance Ranking"
FIGURES_BEGIN = "<!-- figures:begin -->"
FIGURES_END = "<!-- figures:end -->"
# run_test.sh stamps the binary it downloaded and the build it asked for into the transcript it keeps, after the run,
# at the start of a raw line with no timestamp (lib_verdict.sh rv_build_record). They are matched on the raw line:
# a line a program printed carries a timestamp and a cog prefix and so can never be one of them.
_BINARY_STAMP = re.compile(r"^\[SYSTEM\] run_test\.sh BINARY md5=([0-9a-f]{32})\b")
_BUILD_STAMP = re.compile(r"^\[SYSTEM\] run_test\.sh BUILD clock_hz=([0-9]+) defines=([A-Za-z0-9_,]*)\s*$")
# A line that says the measurement is not one to publish, whatever rows follow it. The benchmark prints the first four
# around its write read-back (verifyRawWrite) and after a failed bulk or file transfer; the framework and run_test.sh
# print the rest. A run that ran out of time is pnut-term-ts's "[SYSTEM] Timeout expired" (as parse_log reads it): the
# terminal's session header names the timeout it was given ("Timeout: <n> seconds", "[SYSTEM] Timeout configured: ..."),
# which every transcript carries and which is no fault.
_FIGURE_REFUSALS = ("ERROR:", "VERIFY MISMATCH", "read-back FAILED", "read-back ALSO failed", "CONFIRMED WRITE CORRUPTION",
                    "speed was dropped", "STACK GUARD", "HANG SIGNATURE", "[SYSTEM] Timeout expired", "SILENCE STOP")
FIGURES_MAX_HZ = 320_000_000        # the formally supported system clock; above it only --internal reads a transcript
BENCH_DEFAULT_HZ = 320_000_000      # the clock the benchmark runs at when it is built with no SD_TEST_CLK_<MHz> symbol


class FigureRefused(Exception):
    """A transcript the published figures cannot be computed from."""


def read_benchmark(path, internal=False):
    """One benchmark transcript's card and its published-column rows.

    @returns dict with card_id, psn, drv, mhz, spi_hz, figures {column: kbps}, crc {column: (retries, mismatches)},
             crc_val {column: 0|1}, source, md5, defines
    @raises FigureRefused naming the transcript and the reason
    """
    name = os.path.basename(path)
    card = None
    rows = {}
    ended = False
    md5s, builds = [], []          # run_test.sh writes each stamp once: a second one, even an equal one, is not its record
    verified = None                # the size the last "verify: <n> bytes match" line names, owed to the next raw write row

    def field(fields, key):
        value = dec(fields.get(key))
        if value is None:
            raise FigureRefused("%s: a CATALOG-ROW %s has no numeric %s=: no figure is read from a missing field"
                                % (name, fields.get("op", "(no op=)"), key))
        return value
    for raw in raw_lines(path):
        stamp = _BINARY_STAMP.match(raw)
        if stamp:
            md5s.append(stamp.group(1))
        build = _BUILD_STAMP.match(raw)
        if build:
            builds.append((int(build.group(1)), build.group(2)))
    untranslated = _untranslated_lines(path)       # line for line with read_lines(): both split on \n alone
    for index, line in enumerate(read_lines(path)):
        if line.startswith("[SYSTEM] run_test.sh BINARY md5=") or line.startswith("[SYSTEM] run_test.sh BUILD "):
            continue
        for marker in _FIGURE_REFUSALS:
            # The benchmark's failure lines begin ERROR: (after the terminal's prefix, which read_lines removed). A text
            # the card supplies, such as the volume label, can hold the word anywhere else in a line, so that marker
            # is matched at the start of the line only; every other marker is matched anywhere, as before.
            if line.startswith(marker) if marker == "ERROR:" else marker in line:
                raise FigureRefused("%s: the transcript carries %r (%s): a measurement that reports a fault is not published"
                                    % (name, marker, line[:100]))
        if line.startswith("CATALOG-ROWS-WITHHELD"):
            raise FigureRefused("%s: the card is missing: the benchmark could not identify it and withheld its rows" % name)
        m = re.match(r"^verify: ([0-9_]+) bytes match$", line)
        if m:
            verified = num(m.group(1))
            continue
        if line.startswith("CATALOG-CARD:"):
            fields = kv(line)
            if fields.get("tool") != PERF_TOOL:
                raise FigureRefused("%s: a CATALOG-CARD of tool=%s, not the performance benchmark" % (name, fields.get("tool")))
            if card is not None:
                raise FigureRefused("%s: two CATALOG-CARD lines; one transcript is one card" % name)
            for key in ("drv", "mid", "pnm", "prv", "psn", "mdt", "sysclk", "spi_hz"):
                if key not in fields:
                    raise FigureRefused("%s: the CATALOG-CARD line has no %s=" % (name, key))
            # The benchmark prints the CID's product name raw: a space in it would split the field and a byte that is
            # not printable would ride into the designator, so either is refused rather than read as part of a name.
            stray = [t for t in line.split(":", 1)[1].split() if not re.fullmatch(r"[\w-]+=\S+", t, re.ASCII)]
            if stray:
                raise FigureRefused("%s: the CATALOG-CARD line has a token that is not key=value (%r): a field holds a space"
                                    % (name, stray[0]))
            if not re.fullmatch(r"[\x21-\x7e]+", fields["pnm"]):
                raise FigureRefused("%s: the CATALOG-CARD pnm=%r holds a byte that is not printable ASCII" % (name, fields["pnm"]))
            card = fields
            # read_lines() made the white-space bytes ASCII does not count as white space '?', which is printable: the
            # pnm is held to printable ASCII again in the bytes the transcript holds, on this same line
            raw_line = untranslated[index] if index < len(untranslated) else ""
            raw_pnm = re.search(r"(?:^|[ :])pnm=([^ \t\r\n]*)", raw_line) if raw_line.startswith("CATALOG-CARD:") else None
            if raw_pnm is None or not re.fullmatch(r"[\x21-\x7e]+", raw_pnm.group(1)):
                raise FigureRefused("%s: the CATALOG-CARD pnm=%r holds a byte that is not printable ASCII"
                                    % (name, raw_pnm.group(1) if raw_pnm else fields["pnm"]))
        elif line.startswith("CATALOG-ROW:"):
            fields = kv(line)
            if fields.get("instr") != "throughput":
                continue
            if card is None:
                raise FigureRefused("%s: the card is missing: a CATALOG-ROW comes before any CATALOG-CARD" % name)
            if "op" not in fields:
                raise FigureRefused("%s: a CATALOG-ROW has no op=" % name)
            size = field(fields, "bytes")
            avg = field(fields, "avg_us")
            kbps = field(fields, "kbps")
            moved = dec(fields.get("moved"))
            if moved is None:
                raise FigureRefused("%s: a %s %d-byte row has no numeric moved=" % (name, fields["op"], size))
            if moved != size:
                raise FigureRefused("%s: a %s row moved %d bytes where bytes=%d: a transfer that was not whole has no figure"
                                    % (name, fields["op"], moved, size))
            if avg <= 0 or kbps != size * 1000 // avg:
                raise FigureRefused("%s: a %s %d-byte row prints kbps=%d where bytes * 1000 // avg_us is %s"
                                    % (name, fields["op"], size, kbps, size * 1000 // avg if avg > 0 else "undefined"))
            key = (fields["op"], size)
            if key in rows:
                raise FigureRefused("%s: more than one run of %s %d bytes; a published figure is one run (build without REPEAT_*)"
                                    % (name, fields["op"], size))
            if fields.get("arm") != PERF_ARM:
                raise FigureRefused("%s: a %s %d-byte row is arm=%s; the published figures are the standard arm"
                                    % (name, fields["op"], size, fields.get("arm")))
            if fields["op"] == "raw_write":
                # the benchmark prints a raw write's row only after its read-back compared equal, and says so first
                if verified != size:
                    raise FigureRefused("%s: a raw_write %d-byte row has no \"verify: %d bytes match\" line before it: a write "
                                        "whose read-back is not shown is not a figure" % (name, size, size))
                verified = None
            if field(fields, "spi_hz") != dec(card["spi_hz"]):
                raise FigureRefused("%s: a %s %d-byte row ran at %s Hz, not the card's %s Hz"
                                    % (name, fields["op"], size, fields["spi_hz"], card["spi_hz"]))
            counters = []
            for key_name in ("crc_retries", "crc_mismatch", "crc_val"):
                value = dec(fields.get(key_name))
                if value is None:
                    raise FigureRefused("%s: a %s %d-byte row has no numeric %s=" % (name, fields["op"], size, key_name))
                counters.append(value)
            if counters[2] not in (0, 1):
                raise FigureRefused("%s: a %s %d-byte row has crc_val=%d, not 0 or 1" % (name, fields["op"], size, counters[2]))
            rows[key] = (kbps, counters[0], counters[1], counters[2])
        elif line == "END_SESSION":
            ended = True
    if card is None:
        raise FigureRefused("%s: the card is missing: no CATALOG-CARD line" % name)
    if not ended:
        raise FigureRefused("%s: no END_SESSION; the transcript is cut short" % name)
    if len(md5s) != 1:
        raise FigureRefused("%s: %s; a figure names the one build that measured it (run it through run_test.sh)"
                            % (name, "no binary md5 is stamped" if not md5s else "binary md5s %s are stamped" % ", ".join(md5s)))
    if len(builds) != 1:
        raise FigureRefused("%s: %s; run_test.sh records the build it asked for" % (
            name, "no BUILD line (clock_hz, defines) is recorded" if not builds else "more than one BUILD line is recorded"))
    build_hz, defines = builds[0]
    sysclk = dec(card["sysclk"])
    if sysclk is None:
        raise FigureRefused("%s: sysclk=%s is not a number" % (name, card["sysclk"]))
    if sysclk % 1_000_000 != 0:
        raise FigureRefused("%s: sysclk=%d is not a whole MHz" % (name, sysclk))
    if build_hz != sysclk:
        raise FigureRefused("%s: the build asked for %d Hz and the card line says sysclk=%d" % (name, build_hz, sysclk))
    # A published figure is the plain build given exactly the one clock symbol of the clock it ran at, except at the
    # benchmark's own default clock: a build with no symbol runs at 320 MHz, and run_test.sh records that clock from the
    # compiler's listing, so a bare build whose recorded clock is 320 MHz is the build that clock names. At any other
    # clock a bare build is not the build the figure names, so its symbol is still required.
    given = [d for d in defines.split(",") if d]
    want = "SD_TEST_CLK_%d" % (sysclk // 1_000_000)
    bare_default = not given and sysclk == BENCH_DEFAULT_HZ
    if given != [want] and not bare_default:
        raise FigureRefused("%s: the build was made with %s; a published figure is the plain build given exactly -D %s, the "
                            "symbol of the clock it ran at (only a build at %d MHz is made with no symbol)"
                            % (name, "-D " + ",".join(given) if given else "no -D symbol", want, BENCH_DEFAULT_HZ // 1_000_000))
    if sysclk > FIGURES_MAX_HZ and not internal:
        raise FigureRefused("%s: sysclk=%d Hz is above the formally supported %d Hz; --internal reads it, and never publishes it"
                            % (name, sysclk, FIGURES_MAX_HZ))
    figures, crc, crc_val = {}, {}, {}
    for column, op, size, _ in PERF_COLUMNS:
        if (op, size) not in rows:
            raise FigureRefused("%s: no %s row (%s, %d bytes)" % (name, column, op, size))
        kbps, retries, mismatch, val = rows[(op, size)]
        if retries != 0 or mismatch != 0:
            raise FigureRefused("%s: the %s column had %d CRC retr(ies) and %d mismatch(es) while it was measured; a figure with "
                                "CRC trouble in it is not published" % (name, column, retries, mismatch))
        figures[column], crc[column], crc_val[column] = kbps, (retries, mismatch), val
    # The benchmark's own CARD-ID form, MID_PNM_PRV_PSN_YYYYMM ("$AD_USD00_2.0_35841E2E_202507")
    year, _, month = card["mdt"].partition("/")
    if not (year.isdigit() and month.isdigit()):
        raise FigureRefused("%s: the CATALOG-CARD line's mdt=%s is not year/month" % (name, card["mdt"]))
    valid, psn = psn_text(card["psn"])
    if not valid:
        raise FigureRefused("%s: the CATALOG-CARD psn=%s is not 8 hex digits" % (name, card["psn"]))
    if dec(card["spi_hz"]) is None:
        raise FigureRefused("%s: the CATALOG-CARD spi_hz=%s is not a number" % (name, card["spi_hz"]))
    card_id = "%s_%s_%s_%s_%s%02d" % (card["mid"], card["pnm"], card["prv"], card["psn"].lstrip("$"), year, int(month))
    return {"card_id": card_id, "psn": psn, "drv": card["drv"], "mhz": sysclk // 1_000_000, "spi_hz": dec(card["spi_hz"]),
            "figures": figures, "crc": crc, "crc_val": crc_val, "source": name, "md5": md5s[0], "defines": defines,
            "mid": card["mid"], "pnm": card["pnm"], "prv": card["prv"], "mdt": "%d/%d" % (int(year), int(month))}


def parse_sealed(values):
    """({MHz: md5}, [bare md5]) from the --sealed-md5 values: '<MHz>=<md5>' names the sealed build of one clock, a bare
    md5 is any clock's (a preview only; --write needs every clock named)."""
    by_clock, bare = {}, []
    for value in values:
        m = re.fullmatch(r"(?:([0-9]+)=)?([0-9a-fA-F]{32})", value.strip())
        if not m:
            raise FigureRefused("--sealed-md5 %r is neither <MHz>=<32 hex digits> nor 32 hex digits" % value)
        md5 = m.group(2).lower()
        if m.group(1) is None:
            bare.append(md5)
        else:
            mhz = int(m.group(1))
            if mhz in by_clock and by_clock[mhz] != md5:
                raise FigureRefused("two different sealed md5s are given for %d MHz" % mhz)
            by_clock[mhz] = md5
    return by_clock, bare


def check_one_build(cards, sealed, require_every_clock=False):
    """Every transcript at one clock was measured by the same binary, no two clocks share one (a clock is a different
    binary), and the sealed build's md5 is the one given for that clock. sealed is the --sealed-md5 list;
    require_every_clock makes a clock with no '<MHz>=<md5>' of its own a refusal (--write)."""
    by_clock = {}
    for c in cards:
        by_clock.setdefault(c["mhz"], {}).setdefault(c["md5"], []).append(c["source"])
    for mhz, builds in sorted(by_clock.items()):
        if len(builds) > 1:
            raise FigureRefused("the %d MHz transcripts are not all one build: %s" % (
                mhz, "; ".join("md5 %s in %s" % (m, ", ".join(s)) for m, s in sorted(builds.items()))))
    owner = {}
    for mhz, builds in sorted(by_clock.items()):
        md5 = next(iter(builds))
        if md5 in owner:
            raise FigureRefused("the %d MHz and %d MHz transcripts carry the same binary md5 %s: two clocks are two builds"
                                % (owner[md5], mhz, md5))
        owner[md5] = mhz
    by_sealed, bare = parse_sealed(sealed)
    unused = sorted(mhz for mhz in by_sealed if mhz not in by_clock)
    if unused:
        raise FigureRefused("--sealed-md5 names %s MHz, and no transcript was measured at %s: a sealed build for a clock that is "
                            "not in the table is a mistyped clock, and the clock it was meant for goes unchecked"
                            % (", ".join(map(str, unused)), "it" if len(unused) == 1 else "them"))
    if require_every_clock:
        missing = sorted(mhz for mhz in by_clock if mhz not in by_sealed)
        if missing:
            raise FigureRefused("--write needs the sealed md5 of every clock as --sealed-md5 <MHz>=<md5>; missing: %s MHz"
                                % ", ".join(map(str, missing)))
    for c in cards:
        if c["mhz"] in by_sealed:
            if c["md5"] != by_sealed[c["mhz"]]:
                raise FigureRefused("%s was measured by binary md5 %s, which is not the sealed %d MHz build (%s)"
                                    % (c["source"], c["md5"], c["mhz"], by_sealed[c["mhz"]]))
        elif bare and c["md5"] not in bare:
            raise FigureRefused("%s was measured by binary md5 %s, which is not the sealed build (%s)"
                                % (c["source"], c["md5"], ", ".join(sorted(bare))))
    return sorted(mhz for mhz in by_clock if mhz not in by_sealed)


def check_against_expect(cards, expect):
    """Every benchmarked card held to the expectation table, refusing (FigureRefused) a PSN that two transcripts give two
    card identities, a PSN the table does not list, a never-format card (the floor or the flag: a benchmark writes to the
    card), a card whose scope is not full, and a card whose MID, PNM, PRV or MDT is not its entry's identify block (a PSN
    alone is not an identity). Marks each card's c["counterfeit"] from the table's flag."""
    ids = {}
    for c in cards:
        ids.setdefault(c["psn"], {}).setdefault(c["card_id"], []).append(c["source"])
    for psn, found in sorted(ids.items()):
        if len(found) > 1:
            raise FigureRefused("PSN %s is given two card identities, %s: one PSN is two cards here, and their places would merge"
                                % (psn, "; ".join("%s in %s" % (k, ", ".join(v)) for k, v in sorted(found.items()))))
    for c in cards:
        entry = expect.get("cards", {}).get(c["psn"])
        why = unsuppliable_why(c["psn"], expect)
        if why == UNSUPPLIABLE_NEVER_FORMAT:
            raise FigureRefused("%s is a benchmark of never-format PSN %s: the benchmark writes to the card, so this transcript "
                                "should not exist, and it is never published" % (c["source"], c["psn"]))
        if why == UNSUPPLIABLE_NOT_LISTED:
            raise FigureRefused("%s: PSN %s is not in catalog_expect.json; a published figure names a card the catalog knows"
                                % (c["source"], c["psn"]))
        if why is not None and why.startswith("scope "):
            raise FigureRefused("%s: PSN %s has scope %s in catalog_expect.json (%s); only a card this pass seats is published"
                                % (c["source"], c["psn"], entry.get("scope", "absent"), entry.get("scope_reason", "")))
        got_of = {"MID": c["mid"].upper(), "PNM": c["pnm"], "PRV": c["prv"], "MDT": c["mdt"]}
        for label, want in _identify_wants(entry):
            if want is None or want != got_of[label]:
                raise FigureRefused("%s: PSN %s's %s is %s and catalog_expect.json's identify block has %s: a PSN alone is not an "
                                    "identity" % (c["source"], c["psn"], label, got_of[label], want if want is not None else "none"))
        c["counterfeit"] = bool(entry.get("flags", {}).get("counterfeit"))


UNSUPPLIABLE_NEVER_FORMAT = "never-format"
UNSUPPLIABLE_NOT_LISTED = "not listed"
UNSUPPLIABLE_NO_IDENTIFY = "no identify block (catalog_expect.json lacks its MID, PNM, PRV or MDT)"


def _identify_wants(entry):
    """[(label, the entry's value or None)] for the four identify fields a benchmark's card line is held to."""
    ident = (entry or {}).get("identify", {})
    mid = "$%02X" % ident["mid"] if isinstance(ident.get("mid"), int) else None
    return [("MID", mid), ("PNM", ident.get("pnm")), ("PRV", ident.get("prv")), ("MDT", ident.get("mdt"))]


def unsuppliable_why(psn, expect):
    """Why check_against_expect refuses every benchmark transcript of the card, or None when it may give one: it is
    never-format (the floor or the flag), not listed, not at scope full, or its entry lacks an identify field a card line
    is held to (no transcript can then match it). check_against_expect takes its refusals from here, so the two cannot
    drift; it then refuses, card by card, an identify field that differs."""
    entry = expect.get("cards", {}).get(psn)
    if psn in never_format_floor(expect) or (entry or {}).get("flags", {}).get("never_format"):
        return UNSUPPLIABLE_NEVER_FORMAT
    if entry is None:
        return UNSUPPLIABLE_NOT_LISTED
    if entry.get("scope") != "full":
        return "scope %s" % entry.get("scope", "absent")
    if any(want is None for _, want in _identify_wants(entry)):
        return UNSUPPLIABLE_NO_IDENTIFY
    return None


def replace_ranking_table(doc_text, block):
    """The document with its section 6 caption and ranking table replaced by block (which carries the figures markers).
    A block written before sits between the markers and is replaced whole; a hand-made table is the caption line, when
    there is one, and the run of table lines after the heading. Exactly one begin and one end marker, in order, or
    none: a lone marker would make a second block."""
    lines = doc_text.split("\n")
    nb, ne = lines.count(FIGURES_BEGIN), lines.count(FIGURES_END)
    if nb or ne:
        if nb != 1 or ne != 1:
            raise FigureRefused("the document has %d figures begin marker(s) and %d end marker(s); it needs exactly one of each "
                                "or neither" % (nb, ne))
        begin, end = lines.index(FIGURES_BEGIN), lines.index(FIGURES_END)
        if end < begin:
            raise FigureRefused("the figures markers in the document are out of order")
        return "\n".join(lines[:begin] + block + lines[end + 1:])
    if PERF_HEADING not in lines:
        raise FigureRefused("the document has no '%s' heading to write the table under" % PERF_HEADING)
    start = lines.index(PERF_HEADING) + 1
    while start < len(lines) and not lines[start].startswith("|"):
        if lines[start].startswith("#"):
            raise FigureRefused("no table follows '%s'" % PERF_HEADING)
        start += 1
    if start >= len(lines):
        raise FigureRefused("no table follows '%s'" % PERF_HEADING)
    end = start
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    first = start
    probe = start - 1
    while probe > 0 and lines[probe].strip() == "":
        probe -= 1
    if lines[probe].startswith("*") and lines[probe].rstrip().endswith("*") and lines[probe] != PERF_HEADING:
        first = probe                                     # the caption above the table is rewritten with it
    return "\n".join(lines[:first] + block + lines[end:])


def perf_scores(cards):
    """Each card's score at its clock: every column's share of the best card at the same clock, weighted as section 6
    says, computed in exact fractions and rounded half up to a whole number. c["score_exact"] keeps the fraction."""
    best = {}
    for c in cards:
        for column, _, _, _ in PERF_COLUMNS:
            key = (c["mhz"], column)
            best[key] = max(best.get(key, 0), c["figures"][column])
    for c in cards:
        total = Fraction(0)
        for column, _, _, weight in PERF_COLUMNS:
            top = best[(c["mhz"], column)]
            if top > 0:
                total += Fraction(weight * c["figures"][column], top)
        c["score_exact"] = total
        c["score"] = int((total * 2 + 1) // 2)


def rank_cards(cards):
    """({card_id: (rank, mean rank Fraction, mean score Fraction, [clocks])}, [card_id in published order]): at each clock
    the cards are placed by exact score (a tie shares a place, the next place is skipped), a card's mean rank is the
    average of its places across the clocks it was measured at, and the published rank orders the cards by that mean (ties
    share it), then by mean score. A card is its card_id (MID, PNM, PRV, PSN and MDT), never its PSN alone."""
    per_clock = {}
    for c in cards:
        per_clock.setdefault(c["mhz"], []).append(c)
    places = {}
    for mhz, group in per_clock.items():
        for c in group:
            places.setdefault(c["card_id"], []).append(1 + sum(1 for o in group if o["score_exact"] > c["score_exact"]))
    scores = {}
    for c in cards:
        scores.setdefault(c["card_id"], []).append(c["score_exact"])
    stats = {}
    for key, p in places.items():
        stats[key] = (Fraction(sum(p), len(p)), sum(scores[key]) / len(scores[key]))
    order = sorted(stats, key=lambda key: (stats[key][0], -stats[key][1], key))
    out = {}
    for i, key in enumerate(order):
        tied = i > 0 and stats[order[i - 1]][0] == stats[key][0]
        rank = out[order[i - 1]][0] if tied else i + 1
        out[key] = (rank, stats[key][0], stats[key][1], sorted({c["mhz"] for c in cards if c["card_id"] == key}, reverse=True))
    return out, order


_SN_IN_DESIGNATOR = re.compile(r"SN:\$?([0-9A-Fa-f]{4}_[0-9A-Fa-f]{4}|[0-9A-Fa-f]{8})")
_ID_IN_DESIGNATOR = re.compile(r"_([0-9A-F]{8})_[0-9]{6}$")


def parse_ranking(doc_text):
    """The ranking table the document holds now (between the figures markers, else after the heading) as
    {psn: {"name", "rank", "designators": {mhz: text}}}. A card whose designators carry no serial number is a refusal:
    a card that cannot be named cannot be shown to be in the new table."""
    lines = doc_text.split("\n")
    if FIGURES_BEGIN in lines and FIGURES_END in lines:
        region = lines[lines.index(FIGURES_BEGIN):lines.index(FIGURES_END)]
    elif PERF_HEADING in lines:
        region = lines[lines.index(PERF_HEADING) + 1:]
    else:
        raise FigureRefused("the document has no '%s' heading" % PERF_HEADING)
    cards, current = [], None
    started = False
    for line in region:
        if started and not line.startswith("|"):
            break
        if not line.startswith("|"):
            continue
        started = True
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or cells[0] in ("Rank", "") and not cells[1] or re.fullmatch(r"[:\-\s|]+", line):
            continue
        if cells[0].isdigit():
            current = {"name": cells[1], "rank": int(cells[0]), "designators": {}, "psn": None}
            cards.append(current)
        elif current is not None and cells[0] == "" and cells[2].isdigit():
            text = cells[1].strip("` ")
            current["designators"][int(cells[2])] = cells[1]
            m = _SN_IN_DESIGNATOR.search(text) or _ID_IN_DESIGNATOR.search(text)
            if m and current["psn"] is None:
                current["psn"] = m.group(1).replace("_", "").upper()
    out = {}
    for c in cards:
        if c["psn"] is None:
            raise FigureRefused("the table's card %r has no serial number (SN:...) in its designators" % c["name"])
        if c["psn"] in out:
            raise FigureRefused("the table names serial number %s twice (%r and %r): two cards that share a PSN cannot be told "
                                "apart by it" % (c["psn"], out[c["psn"]]["name"], c["name"]))
        out[c["psn"]] = c
    return out


def old_designator_mdt(card):
    """The manufacturing date (year, month) the old table's designators state for a card ("SN:... 2025/07", or a CARD-ID's
    _YYYYMM), or None."""
    for text in card.get("designators", {}).values():
        m = re.search(r"SN:\S+ (\d{4})/(\d{1,2})\b", text) or re.search(r"_[0-9A-F]{8}_(\d{4})(\d\d)`?$", text.strip())
        if m:
            return int(m.group(1)), int(m.group(2))
    return None


def figures_doc(cards, old=None, banner=None):
    """The caption and the published table: the document's own columns (Rank, Card / Designator, MHz, Score and the six
    KB/s columns), a card's name row then one designator row per clock, as DOCs/SD-CARD-PERFORMANCE.md section 6 lays
    them out, and under it the transcripts and the binary each clock was measured by. old is the table being replaced
    ({psn: card} from parse_ranking): a card in it keeps its name and its designator text, the designators in their order
    (the first designator row stays the first, whatever clock the rows now carry). A card the expectation table flags
    counterfeit is marked so in its name and its designators. banner, when given, heads the text: a table that is not
    publishable says so in its first line."""
    old = old or {}
    ranks, order = rank_cards(cards)
    clocks = sorted({c["mhz"] for c in cards}, reverse=True)
    spis = sorted({c["spi_hz"] for c in cards})
    spi_text = ("%s Hz SPI" % "{:,}".format(spis[0])) if len(spis) == 1 else "SPI at %s Hz" % ", ".join("{:,}".format(s) for s in spis)
    head = ["**%s**" % banner, ""] if banner else []
    lines = head + ["*Ranked by the average of each card's place at %s MHz (a place is the card's standing among the cards at that "
             "clock by composite score; a tie shares a place). Every row used %s. Driver %s. All throughput values in KB/s; "
             "KB/s is bytes * 1000 / average microseconds per iteration, as the benchmark computes it; a score is each "
             "column's share of the best card at the same clock, weighted as section 6 says.*"
             % ("/".join(str(m) for m in clocks), spi_text, cards[0]["drv"]),
             "",
             "| Rank | Card / Designator | MHz | Score | " + " | ".join(c[0] for c in PERF_COLUMNS) + " |",
             "|:----:|:-------------------|:---:|------:|" + "--------:|" * len(PERF_COLUMNS),
             "|" + " |" * (4 + len(PERF_COLUMNS))]
    mark = " **(counterfeit)**"
    for key in order:
        mine = sorted((c for c in cards if c["card_id"] == key), key=lambda c: -c["mhz"])
        was = old.get(mine[0]["psn"], {})
        fake = any(c.get("counterfeit") for c in mine)
        name = was.get("name") or ("`%s`" % key)
        if fake and "counterfeit" not in name.lower():
            name += mark
        lines.append("| %d | %s |%s" % (ranks[key][0], name, " |" * (2 + len(PERF_COLUMNS))))
        kept = [text for _, text in sorted(was.get("designators", {}).items(), reverse=True)]
        for i, c in enumerate(mine):
            designator = kept[i] if i < len(kept) else "`%s`" % c["card_id"]
            if fake and "counterfeit" not in designator.lower():
                designator += mark
            cells = ["{:,}".format(c["figures"][column]) for column, _, _, _ in PERF_COLUMNS]
            lines.append("| | %s | %d | **%d** | %s |" % (designator, c["mhz"], c["score"], " | ".join(cells)))
        lines.append("|" + " |" * (4 + len(PERF_COLUMNS)))
    lines.append("")
    na = [(c, column) for c in cards for column, _, _, _ in PERF_COLUMNS if c["crc_val"][column] == 0]
    for c, column in na:
        lines.append("- `%s` %d MHz %s: crc_val=0, CRC checking was off for this measurement, so its CRC counters are n/a"
                     % (c["card_id"], c["mhz"], column))
    short = [key for key in order if len(ranks[key][3]) < len(clocks)]
    for key in short:
        lines.append("- `%s`: measured at %s MHz only; its rank averages those clocks" % (key, "/".join(map(str, ranks[key][3]))))
    if na or short:
        lines.append("")
    lines.append("Transcripts (each clock's figures were measured by one binary):")
    lines.append("")
    for mhz in clocks:
        group = [c for c in cards if c["mhz"] == mhz]
        lines.append("- %d MHz, binary md5 `%s`: %s" % (mhz, group[0]["md5"], ", ".join("`%s`" % c["source"] for c in sorted(group, key=lambda c: c["source"]))))
    return "\n".join(lines) + "\n"


def cmd_figures(args):
    cards = [read_benchmark(path, internal=args.internal) for path in args.transcripts]
    drivers = sorted(set(c["drv"] for c in cards))
    if len(drivers) > 1:
        raise FigureRefused("the transcripts come from drivers %s; one table states one driver" % ", ".join(drivers))
    seen = {}
    for c in cards:
        key = (c["card_id"], c["mhz"])
        if key in seen:
            raise FigureRefused("%s and %s are both %s at %d MHz; one figure has one transcript"
                                % (seen[key], c["source"], c["card_id"], c["mhz"]))
        seen[key] = c["source"]
    unsealed = check_one_build(cards, args.sealed_md5, require_every_clock=args.write)
    expect = load_expect(args.expect)
    check_against_expect(cards, expect)
    perf_scores(cards)
    banner = None
    if args.internal:
        banner = "INTERNAL, NOT FOR PUBLICATION: read with --internal, which admits a clock above the formally supported 320 MHz"
    elif unsealed:
        banner = ("PREVIEW, UNSEALED: no --sealed-md5 <MHz>=<md5> holds the %s MHz transcripts to a sealed build; not a table to "
                  "publish" % "/".join(map(str, sorted(unsealed, reverse=True))))
    doc = old = None
    dropped, stale = [], []
    if args.write:
        if args.internal:
            raise FigureRefused("--internal figures are never published: --write refuses them")
        missing = archive_missing(args.cards_dir)
        if missing:
            print("REFUSED: --write needs the archive %s complete first (plan section 2); missing: %s; nothing under "
                  "DOCs/ was touched" % (os.path.join(args.cards_dir, "archive", "catalog-2026-08-24"), ", ".join(missing)),
                  file=sys.stderr)
            return 3
        with open(args.perf_doc, encoding="utf-8") as handle:
            doc = handle.read()
        old = parse_ranking(doc)
        by_psn = {c["psn"]: c for c in cards}
        for psn, card in sorted(old.items()):
            was, now = old_designator_mdt(card), by_psn.get(psn)
            if was is not None and now is not None and "%d/%d" % was != now["mdt"]:
                raise FigureRefused("the table's card with serial number %s was made %d/%02d and the transcript's card %s was made "
                                    "%s: one serial number, two cards" % (psn, was[0], was[1], now["card_id"], now["mdt"]))
        have = {(c["psn"], c["mhz"]) for c in cards}
        gone = sorted((psn, mhz) for psn, card in old.items() for mhz in card["designators"] if (psn, mhz) not in have)
        if args.drop_above_supported:
            dropped = [g for g in gone if g[1] * 1_000_000 > FIGURES_MAX_HZ]
            gone = [g for g in gone if g not in dropped]
        if gone:
            # a card check_against_expect refuses every transcript of can never give one, so its rows can only be taken
            # out of the document by hand
            unsuppliable = sorted((psn, why) for psn, why in {(psn, unsuppliable_why(psn, expect)) for psn, _ in gone}
                                  if why is not None)
            raise FigureRefused("--write would drop (card, clock) rows the table holds now and no transcript gives: %s%s%s" % (
                ", ".join("%s@%s MHz" % g for g in gone),
                "" if args.drop_above_supported or not any(g[1] * 1_000_000 > FIGURES_MAX_HZ for g in gone)
                else " (a row above the formally supported 320 MHz is dropped only with --drop-above-supported)",
                "" if not unsuppliable else
                "; %s: the expectation table refuses every transcript of %s, so no transcript of %s is ever accepted and %s "
                "rows must be removed from the document by hand" % (
                    ", ".join("%s (%s)" % pw for pw in unsuppliable),
                    "it" if len(unsuppliable) == 1 else "them", "it" if len(unsuppliable) == 1 else "them",
                    "its" if len(unsuppliable) == 1 else "their")))
        # the cards the new table holds: every transcript's, and an old card only while a row of it is kept (one whose
        # every row --drop-above-supported dropped is not in the table, and is not counted)
        kept_old = {psn for psn, card in old.items() if any((psn, mhz) not in dropped for mhz in card["designators"])}
        total = len({c["psn"] for c in cards} | kept_old)
        claims = list(re.finditer(r"Benchmarked \((\d+) cards\)|\b(\d+) cards benchmarked\b", doc))
        if not claims:
            raise FigureRefused("the document carries no card-count claim ('Benchmarked (<n> cards)' or '<n> cards benchmarked'): "
                                "nothing in it can be held to the table's %d cards" % total)
        for m in claims:
            if int(m.group(1) or m.group(2)) != total:
                raise FigureRefused("the document says '%s' and the table would hold %d cards; correct the document's claim first"
                                    % (m.group(0), total))
        old_clocks = {mhz for card in old.values() for mhz in card["designators"]} - {c["mhz"] for c in cards}
    text = figures_doc(cards, old, banner)
    write_text(os.path.abspath(args.out), text)
    sys.stdout.write(text)
    print("wrote %d row(s) to %s" % (len(cards), args.out))
    if args.write:
        block = [FIGURES_BEGIN, "<!-- generated by tools/catalog_generate.py figures; every figure is computed from the transcripts named below -->"] \
            + text.rstrip("\n").split("\n") + [FIGURES_END]
        new_doc = replace_ranking_table(doc, block)
        write_text(os.path.abspath(args.perf_doc), new_doc)
        print("replaced the section 6 caption and table of %s" % args.perf_doc)
        for psn, mhz in dropped:
            print("DROPPED: the old table's %s row at %d MHz, above the formally supported 320 MHz (--drop-above-supported)"
                  % (psn, mhz))
        # The prose around the table (the methodology, the tiers, the observations) was written about the old table: every
        # line outside the figures markers that names a clock the old table had and the new one does not is listed for a
        # person to read again. A line that describes some other measurement at that clock is listed too.
        if old_clocks:
            number = re.compile(r"(?<![\w.,])(?:%s)(?![\w.,])" % "|".join(map(str, sorted(old_clocks))))
            inside = False
            for n, line in enumerate(new_doc.split("\n"), 1):
                if line == FIGURES_BEGIN:
                    inside = True
                elif line == FIGURES_END:
                    inside = False
                elif not inside and "MHz" in line and number.search(line):
                    stale.append((n, line))
        for n, line in stale:
            print("STALE: %s:%d names a clock the old table had and the new one does not: %s" % (args.perf_doc, n, line.strip()))
    return 0


# ---------------------------------------------------------------------------------------------
# Candidate rows for src/regression-tests/isp_rt_cards.spin2, one per census transcript
# ---------------------------------------------------------------------------------------------

CARDS_TABLE_PATH = os.path.join(ROOT, "src", "regression-tests", "isp_rt_cards.spin2")
CARDS_ROWS_PATH = os.path.join(GENERATED_DIR, "isp_rt_cards.rows.generated.txt")

# The columns of a record, in the table's order, and the value each symbol stands for (isp_rt_cards.spin2 CON). The safe
# value is the zero value: UNKNOWN for a capability or a class, and anything but MAY_FORMAT for the never-format byte.
# test_catalog_generate.py parses the CON block and holds this copy to it.
ROW_COLUMNS = ("command CRC", "data CRC", "CMD23", "high speed", "class", "CMD12 garbled", "never format")
ROW_SYMBOLS = {
    "command CRC": {"EXPECT_UNKNOWN": 0, "EXPECT_NO": 1, "EXPECT_YES": 2},
    "data CRC": {"EXPECT_UNKNOWN": 0, "DATA_CRC_DUMMY": 1, "DATA_CRC_REAL": 2, "EXPECT_NO": 1, "EXPECT_YES": 2},
    "CMD23": {"EXPECT_UNKNOWN": 0, "EXPECT_NO": 1, "EXPECT_YES": 2},
    "high speed": {"EXPECT_UNKNOWN": 0, "EXPECT_NO": 1, "EXPECT_YES": 2},
    "class": {"CLASS_UNKNOWN": 0, "CLASS_SDSC": 1, "CLASS_SDHC": 2, "CLASS_SDXC": 3},
    "CMD12 garbled": {"EXPECT_UNKNOWN": 0, "EXPECT_NO": 1, "EXPECT_YES": 2},
    "never format": {"NEVER_FORMAT": 1, "MAY_FORMAT": 0xA5},
}
CARD_KEY_BYTES = 15          # CID bytes 0-14: the table's key, and the bytes the CRC-7 covers (isp_rt_cards.spin2 CID_KEY_BYTES)
CARD_CID_BYTES = 16          # a record's first line: the card's whole CID, byte 15 as the card stores it (isp_rt_cards.spin2 CID_BYTES)
CARD_RECORD_BYTES = CARD_CID_BYTES + len(ROW_COLUMNS)    # the CID, then one byte per column (isp_rt_cards.spin2 RECORD_BYTES)
# The spec's command CRC and data CRC answers for every compliant card (isp_rt_cards.spin2 header); a transcript that
# differs is a flagged disagreement, never a changed value.
SPEC_DEFAULT = {"command CRC": "EXPECT_YES", "data CRC": "DATA_CRC_REAL"}
ROW_UNKNOWN = {"command CRC": "EXPECT_UNKNOWN", "data CRC": "EXPECT_UNKNOWN", "CMD23": "EXPECT_UNKNOWN",
               "high speed": "EXPECT_UNKNOWN", "class": "CLASS_UNKNOWN", "CMD12 garbled": "EXPECT_UNKNOWN"}
CAP_INT_FIELDS = ("hs_ok", "hs_asked", "hs_err", "hs_active", "warnings", "caps")
# The driver's bits (micro_sd_fat32_fs.spin2 CW_* and CC_*) the capability row carries
CW_NO_DATA_CRC = 0x04
CW_NO_CMD_CRC = 0x10
CC_CMD23_SUPPORTED = 0x02
CC_CRC_SUPPORTED = 0x08


def decode_cmd6_status(status):
    """The CMD6 switch-function status data (check mode), 64 bytes, most significant byte first (Physical Layer Table 4-13,
    page 86): bits [511:496] the maximum current consumption, [415:400] the support bits of function group 1 (bit i set:
    function i supported; function 0, the default access mode, is always supported; function 1 is High-Speed), bits
    [379:376] the function group 1 selection, bits [375:368] the data structure version. The census asks the check for
    function 1 (High-Speed), so a card that supports it answers 1 (or the function it is in, when that one is busy), and a
    card that does not answers $F with a maximum current of 0, the specification's answer to a selection of a function it
    does not support (4.3.10.2: "0xF if the selected function was invalid"; "If one of the selected functions was wrong,
    the return value will be 0").
    "invalid" is None for a block that can be an answer and the reason otherwise: a block of one repeated byte (a dead
    bus reads all $00 or all $FF), function 0 not supported, a selection of $F from a card whose support bits list
    High-Speed, or, for a selection that is not $F, a version and a maximum current that are both 0."""
    if len(status) != 64:
        raise CardRowsRefused("a CMD6 status is 64 bytes, got %d" % len(status))
    support = (status[12] << 8) | status[13]                 # bit n of 511..0 is byte (511 - n) // 8
    selected = status[16] & 0x0F
    version = status[17]
    max_current = (status[0] << 8) | status[1]
    invalid = None
    if len(set(status)) == 1:
        invalid = "every byte is $%02X: a dead bus, not a status" % status[0]
    elif not support & 1:
        invalid = "function group 1 does not list function 0 (the default access mode) as supported"
    elif selected == 0x0F and support & 0x0002:
        invalid = "function group 1 selection is $F, a function set error, from a card whose support bits list High-Speed"
    elif selected != 0x0F and version == 0 and max_current == 0:
        invalid = "the data structure version and the maximum current are both 0"
    return {"group1_support": support, "high_speed_supported": bool(support & 0x0002), "group1_selected": selected,
            "version": version, "max_current": max_current, "invalid": invalid}


class CardRowsRefused(Exception):
    """A transcript or the table the rows would join cannot give a candidate row; nothing was written."""


def parse_cards_con(path):
    """The constants of isp_rt_cards.spin2's CON block: {name: int}. A value is a $hex or decimal literal or an earlier
    constant's name; a trailing ' comment is dropped. Parsing stops at the first DAT line."""
    values = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle.read().splitlines():
            if re.match(r"^DAT\b", line):
                break
            m = re.match(r"^\s+([A-Z][A-Z0-9_]*)\s*=\s*([^'\s]+)", line)
            if not m:
                continue
            word = m.group(2).replace("_", "")
            if re.fullmatch(r"\$[0-9A-Fa-f]+", word):
                values[m.group(1)] = int(word[1:], 16)
            elif re.fullmatch(r"-?\d+", word):
                values[m.group(1)] = int(word)
            elif m.group(2) in values:
                values[m.group(1)] = values[m.group(2)]
    return values


def parse_cards_names(path):
    """The name strings isp_rt_cards.spin2 holds between its nameFirst and nameEnd labels, in order."""
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    m = re.search(r"^\s+nameFirst\b(.*?)^\s+nameEnd\b", text, re.S | re.M)
    if not m:
        raise CardRowsRefused("%s: no nameFirst ... nameEnd names list" % path)
    return re.findall(r'"([^"]*)"\s*,\s*0', m.group(1))


def parse_cards_table(path):
    """The records of isp_rt_cards.spin2's cardTable: [(CID bytes tuple, {column: symbol}, line number)]. The table is
    the BYTE lines between 'DAT { the table }' and the required cardTableEnd label: a 16-byte CID line (bytes 0-14 the
    key, byte 15 as the card stores it), then an answer line of one symbol per ROW_COLUMNS entry (seven). Any other line
    of data in the section (a lowercase byte, a word, a long, a line with another label) is refused, because Spin2 would
    put it in the table and this parser would not, and the bytes counted must be CARD_RECORD_BYTES for every record."""
    with open(path, encoding="utf-8") as handle:
        text_lines = handle.read().splitlines()
    start = end = None
    for n, line in enumerate(text_lines):
        if re.match(r"^DAT\s*\{\s*the table\s*\}", line):
            start = n
        elif start is not None and end is None and re.match(r"^\s+cardTableEnd\s*$", line):
            end = n
    if start is None or end is None:
        raise CardRowsRefused("%s: no 'DAT { the table }' to 'cardTableEnd' section" % path)
    records, pending, counted = [], None, 0
    for n in range(start + 1, end):
        m = re.match(r"^\s*(?:cardTable\s+)?BYTE\s+(.+?)\s*$", text_lines[n])
        if not m:
            code = text_lines[n].split("'", 1)[0].strip()
            if code and code != "cardTable":
                raise CardRowsRefused("%s:%d: a line in the table section that is not a BYTE row, which Spin2 would still "
                                      "place in the table: %r" % (path, n + 1, code))
            continue
        tokens = [t.strip() for t in m.group(1).split(",")]
        counted += len(tokens)
        if pending is None:
            if len(tokens) != CARD_CID_BYTES or not all(re.fullmatch(r"\$[0-9A-Fa-f]{2}", t) for t in tokens):
                raise CardRowsRefused("%s:%d: a table CID line is %d $hh bytes, got %r" % (path, n + 1, CARD_CID_BYTES, m.group(1)))
            pending = (tuple(int(t[1:], 16) for t in tokens), n + 1)
        else:
            if len(tokens) != len(ROW_COLUMNS):
                raise CardRowsRefused("%s:%d: a table answer line is %d symbols, got %r" % (path, n + 1, len(ROW_COLUMNS), m.group(1)))
            answers = dict(zip(ROW_COLUMNS, tokens))
            for column, symbol in answers.items():
                if symbol not in ROW_SYMBOLS[column]:
                    raise CardRowsRefused("%s:%d: %s is not a %s symbol" % (path, n + 1, symbol, column))
            records.append((pending[0], answers, pending[1]))
            pending = None
    if pending is not None:
        raise CardRowsRefused("%s:%d: a CID line with no answer line after it" % (path, pending[1]))
    if counted != CARD_RECORD_BYTES * len(records):
        raise CardRowsRefused("%s: the table holds %d bytes, %d records need %d" % (path, counted, len(records), CARD_RECORD_BYTES * len(records)))
    return records


def _strict_bytes(text, count, label, where):
    """The $hh bytes of a REG- line. Every token must be a $hh byte and there must be exactly count of them: reg_bytes()
    would drop a damaged token silently, and a damaged key is a wrong card."""
    tokens = text.split()
    bad = [t for t in tokens if not re.fullmatch(r"\$[0-9A-Fa-f]{2}", t)]
    if bad:
        raise CardRowsRefused("%s: %s has a malformed byte %r" % (where, label, bad[0]))
    if len(tokens) != count:
        raise CardRowsRefused("%s: %s has %d bytes, needs %d" % (where, label, len(tokens), count))
    return [int(t[1:], 16) for t in tokens]


def _reg_lines(f, name, count, name_for_file):
    """[(line number, bytes)] of every REG-<name> line, strictly read."""
    out = []
    for n, line in enumerate(f["lines"], 1):
        m = re.match(r"^REG-%s:\s*(.*)$" % re.escape(name), line)
        if m:
            out.append((n, _strict_bytes(m.group(1), count, "REG-" + name, "%s:%d" % (name_for_file, n))))
    return out


def _identity_mismatches(ident, cid, raw):
    """What keeps a transcript's CID from being the expectation entry's identify block: every missing or differing item of
    mid, pnm, prv, mdt and the CID's bytes 0-14. Empty only when all five are present and equal."""
    out = []
    want_cid = strict_reg(ident["cid"]) if isinstance(ident.get("cid"), str) else None
    if want_cid is None or len(want_cid) != 16:
        out.append("the entry has no 16-byte cid")
    elif want_cid[:CARD_KEY_BYTES] != list(raw[:CARD_KEY_BYTES]):
        out.append("CID bytes 0-14 differ")
    for label, want, got in (("mid", ident.get("mid"), cid["mid"]), ("pnm", ident.get("pnm"), cid["pnm"]),
                             ("prv", ident.get("prv"), cid["prv"]), ("mdt", ident.get("mdt"), "%d/%d" % (cid["year"], cid["month"]))):
        if want is None:
            out.append("the entry has no %s" % label)
        elif want != got:
            out.append("%s is %s, the entry has %s" % (label, got, want))
    return out


def stored_cid_row(raw, table_path):
    """(line number, text) when the 16 CID bytes, which fail their CRC-7 or end bit, equal a table row that stores byte 15
    as the card does (a counterfeit that never computes it), else None. The rule is card_gate.judge()'s, applied to the
    table at table_path: this is its only reader here, so the rule has one owner. A table that cannot be read matches
    nothing."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import card_gate
    finally:
        sys.path.pop(0)
    try:
        records = parse_cards_table(table_path)
    except (OSError, CardRowsRefused):
        return None
    code, reason = card_gate.judge(tuple(raw), records)
    if code != card_gate.PERMIT:
        return None
    exact = [line for row, _, line in records if tuple(row) == tuple(raw)]
    return (exact[0], reason) if exact else None


def card_row(path, expect, cold_path=None, table_path=None):
    """One transcript's candidate row: {"key", "answers", "cite", "card_id", "unknown", "name", "stored_crc"}. Raises
    CardRowsRefused for a transcript with no CID, with two different CIDs, or with a malformed field; it guesses nothing.
    A CID that fails its CRC-7 or end bit is refused unless its 16 bytes equal a row of the table at table_path (default
    the shipped table) exactly: such a counterfeit stores byte 15 as it does, and its row says the stored CRC-7 is invalid
    and the card was matched by its exact stored bytes (stored_crc holds that sentence; it is None for a valid CID)."""
    base = os.path.basename(path)
    f = parse_log(path)
    cids = _reg_lines(f, "CID", 16, base)
    if not cids:
        raise CardRowsRefused("%s: no REG-CID line; the key of a row is the card's CID, and a transcript that does not "
                              "carry it cannot name its card" % base)
    distinct = []
    for n, reg in cids:
        if reg not in [r for _, r in distinct]:
            distinct.append((n, reg))
    if len(distinct) > 1:
        raise CardRowsRefused("%s: two different CIDs, line %d %s and line %d %s; one transcript is one card"
                              % (base, distinct[0][0], _bytes_line(distinct[0][1]), distinct[1][0], _bytes_line(distinct[1][1])))
    cid_line, raw = cids[0]
    cid = decode_cid(raw)
    stored_crc = None
    if not cid["crc7_ok"] or cid["end_bit"] != 1:
        match = stored_cid_row(raw, table_path or CARDS_TABLE_PATH)
        if match is None:
            raise CardRowsRefused("%s:%d: the CID fails its own CRC-7 or end bit (printed %02X, computed %02X); its bytes are damaged"
                                  % (base, cid_line, cid["crc7"], cid["crc7_computed"]))
        stored_crc = ("the stored CRC-7 is invalid (byte 15 is $%02X; its CRC-7 and end bit would be $%02X) and the card was "
                      "matched by its exact stored 16 bytes against the table row at line %d" % (raw[15], (cid["crc7_computed"] << 1) | 1, match[0]))
    if "psn_invalid" in f:
        raise CardRowsRefused("%s: the CATALOG-CARD psn=%s is not 8 hex digits" % (base, f["psn_invalid"]))
    if f.get("psn") and f["psn"] != cid["psn_hex"]:
        raise CardRowsRefused("%s: the transcript names PSN %s and its REG-CID line %d carries PSN %s; two cards in one transcript"
                              % (base, f["psn"], cid_line, cid["psn_hex"]))
    if f.get("truncated"):
        raise CardRowsRefused("%s: a *-TRUNCATED line; the transcript is incomplete" % base)
    if str(f.get("instrument", "")).startswith("BROKEN"):
        raise CardRowsRefused("%s: the instrument reports %s" % (base, f["instrument"]))
    if f.get("tool") == "card_identify":
        raise CardRowsRefused("%s: an identify's transcript (tool=card_identify): it carries the CID but not the OCR, SD Status "
                              "or capability rows a candidate row is built from; give the census's transcript" % base)

    caps_rows = [(n, kv(line)) for n, line in enumerate(f["lines"], 1)
                 if line.startswith("CATALOG-ROW:") and "op=capability" in line]
    cap_line = cap = None
    if caps_rows:
        for n, row in caps_rows:
            for key in CAP_INT_FIELDS:
                if key in row and not re.fullmatch(r"-?\d+", row[key]):
                    raise CardRowsRefused("%s:%d: capability field %s=%s is not a decimal number" % (base, n, key, row[key]))
        if any(row != caps_rows[0][1] for _, row in caps_rows[1:]):
            raise CardRowsRefused("%s: two different capability rows, lines %d and %d" % (base, caps_rows[0][0], caps_rows[1][0]))
        cap_line, cap = caps_rows[0][0], {k: int(row) if re.fullmatch(r"-?\d+", row) else row
                                          for k, row in caps_rows[0][1].items()}
        for key, lo, hi in (("warnings", 0, 255), ("caps", 0, 255), ("hs_ok", 0, 1), ("hs_active", 0, 1)):
            if key in cap and not lo <= cap[key] <= hi:
                raise CardRowsRefused("%s:%d: capability field %s=%d is outside %d..%d" % (base, cap_line, key, cap[key], lo, hi))

    answers, cite, unknown, disagree = {}, {}, [], []
    known = expect.get("cards", {}).get(cid["psn_hex"])
    if known is not None and "scope" not in known:
        raise CardRowsRefused("%s: catalog_expect.json's entry for PSN %s has no scope; a card's scope is never defaulted"
                              % (base, cid["psn_hex"]))
    flags = (known or {}).get("flags", {})
    # The cold identify beside the census speaks for command CRC only when it is this card's: its CID's bytes 0-14 are the
    # census's. A cold log that carries another CID, or none, is another card's visit and is not read.
    cold = None
    if cold_path and os.path.isfile(cold_path):
        cold = parse_log(cold_path)
        cold_cid = cold["regs"].get("CID")
        cold_unfit = transcript_unfit(cold, cid["psn_hex"], kind="cold")
        if not cold_cid or len(cold_cid) != 16 or cold_cid[:CARD_KEY_BYTES] != raw[:CARD_KEY_BYTES]:
            unknown.append("cold identify: %s is not read, its CID is absent or is not this card's" % os.path.basename(cold_path))
            cold = None
        elif cold_unfit:
            unknown.append("cold identify: %s is not read: %s" % (os.path.basename(cold_path), cold_unfit))
            cold = None

    def unread(column, why):
        answers[column] = ROW_UNKNOWN[column]
        cite[column] = "not read: " + why
        unknown.append("%s: %s" % (column, why))

    def differs(column, what):
        disagree.append("%s: %s" % (column, what))

    warn = cap["warnings"] if cap is not None and "warnings" in cap else None
    caps = cap["caps"] if cap is not None and "caps" in cap else None
    # Two opposite statements about command CRC in one transcript: the driver proved the card checks it (caps $08) and
    # the driver recorded that the card failed after CMD59 (CW_NO_CMD_CRC). Neither can be trusted, so no row.
    if caps is not None and warn is not None and caps & CC_CRC_SUPPORTED and warn & CW_NO_CMD_CRC:
        raise CardRowsRefused("%s:%d: caps=$%02X (CC_CRC_SUPPORTED set) with warnings=$%02X (CW_NO_CMD_CRC set): the "
                              "transcript says both that the card checks command CRC and that it failed after CMD59"
                              % (base, cap_line, caps, warn))

    # command CRC: the specification's answer for every compliant card (CMD59 is mandatory, Table 7-2). Every source the
    # transcripts carry is read: the census's caps $08 and CW_NO_CMD_CRC, the census's own probe verdict and the cold
    # identify's. They confirm the specification, or one says otherwise and is flagged as a disagreement, or two of them
    # contradict each other and that is flagged; in every case the value stays the specification's.
    answers["command CRC"] = SPEC_DEFAULT["command CRC"]
    sources = []
    if caps is not None and caps & CC_CRC_SUPPORTED:
        sources.append(("EXPECT_YES", "%s:%d capability caps=$%02X, $08 set" % (base, cap_line, caps)))
    if warn is not None and warn & CW_NO_CMD_CRC:
        sources.append(("EXPECT_NO", "%s:%d capability warnings=$%02X, CW_NO_CMD_CRC ($10) set" % (base, cap_line, warn)))
    for name, src in ((base, f), (os.path.basename(cold_path) if cold else None, cold)):
        verdict = (src or {}).get("crc_verdict")
        if verdict == "ENFORCES":
            sources.append(("EXPECT_YES", "%s command-CRC verdict ENFORCES" % name))
        elif verdict == "IGNORES-cmd59":
            sources.append(("EXPECT_NO", "%s command-CRC verdict IGNORES-cmd59" % name))
    said = {value for value, _ in sources}
    text = "; ".join(why for _, why in sources)
    if not sources:
        unread("command CRC", "the transcript has no caps $08, probe verdict or CW_NO_CMD_CRC; the specification's answer (Table 7-2, "
               "CMD59 mandatory) is not evidence about this card, and a clear bit is not a refusal")
    elif len(said) > 1:
        cite["command CRC"] = "the specification (Table 7-2, CMD59 mandatory); DISAGREES: the sources contradict each other: " + text
        differs("command CRC", "the transcripts' own sources disagree (%s); the row keeps the specification's value until a person "
                               "decides" % text)
    elif said == {SPEC_DEFAULT["command CRC"]}:
        cite["command CRC"] = "the specification (Table 7-2, CMD59 mandatory); agrees: " + text
    else:
        cite["command CRC"] = "the specification (Table 7-2, CMD59 mandatory); DISAGREES: " + text
        differs("command CRC", "the specification says YES and the transcript says NO (%s); the row keeps the specification's value until a person decides" % text)

    # data CRC: the specification's REAL, except a card catalog_expect.json flags dummy_crc AND whose transcript shows
    # CW_NO_DATA_CRC (a dummy is listed only with a captured log showing it). Any other difference is flagged.
    dummy_seen = None if warn is None else bool(warn & CW_NO_DATA_CRC)
    dummy_flag = bool(flags.get("dummy_crc"))
    if dummy_seen is None:
        # no capability row: the transcript has no evidence either way, for a card the table flags dummy as for any other
        unread("data CRC", "the transcript has no capability row with warnings=%s" % (
            "; catalog_expect.json flags dummy_crc, which needs a captured log showing it" if dummy_flag else ""))
    elif dummy_flag and dummy_seen:
        answers["data CRC"] = "DATA_CRC_DUMMY"
        cite["data CRC"] = "%s:%d capability warnings=$%02X, CW_NO_DATA_CRC ($04) set, and catalog_expect.json's dummy_crc flag" % (base, cap_line, warn)
        differs("data CRC", "a recorded dummy-CRC card: it departs from the specification's REAL, by flag and transcript together")
    else:
        answers["data CRC"] = SPEC_DEFAULT["data CRC"]
        if dummy_seen:
            cite["data CRC"] = "the specification (section 7.2.3); DISAGREES: %s:%d capability warnings=$%02X, CW_NO_DATA_CRC ($04) set" % (base, cap_line, warn)
            differs("data CRC", "the transcript shows CW_NO_DATA_CRC but catalog_expect.json has no dummy_crc flag for PSN %s; the row keeps REAL until a person records the card" % cid["psn_hex"])
        elif dummy_flag:
            cite["data CRC"] = "the specification (section 7.2.3); DISAGREES with catalog_expect.json's dummy_crc flag"
            differs("data CRC", "catalog_expect.json flags dummy_crc but this transcript shows CW_NO_DATA_CRC clear; DATA_CRC_DUMMY "
                                "needs a captured log showing it")
        else:
            # dummy_seen is False here: the None case (no capability row) is answered above
            cite["data CRC"] = "the specification (section 7.2.3); agrees: %s:%d capability warnings=$%02X, CW_NO_DATA_CRC ($04) clear" % (base, cap_line, warn)

    # CMD23: measured on the card. The specification lists CMD21-23 as reserved in SPI mode (Table 7-3), so no spec value
    # exists; the driver's own probe (capability bit $02) is the baseline.
    if caps is not None:
        yes = caps & CC_CMD23_SUPPORTED
        answers["CMD23"] = "EXPECT_YES" if yes else "EXPECT_NO"
        cite["CMD23"] = "%s:%d capability caps=$%02X, CC_CMD23_SUPPORTED ($02) %s (measured: the specification lists CMD23 as reserved in SPI mode)" % (
            base, cap_line, caps, "set" if yes else "clear")
    else:
        unread("CMD23", "no capability row with caps=")

    # high speed: the card's own answer, the function group 1 support bits of its CMD6 switch-function status data
    # (Table 4-13: bits [415:400], bit 1 = High-Speed), never the driver's verdict. A card the expectation table flags
    # no_cmd6 (SD_SPEC 0) has no CMD6 to ask. The driver's census verdict is cross-checked, and a difference is flagged.
    vocab = hs_vocab(f) if cap is not None and "hs_ok" in cap and "hs_err" in cap else None
    lo, hi = _reg_lines(f, "CMD6-LO", 32, base), _reg_lines(f, "CMD6-HI", 32, base)
    if flags.get("no_cmd6"):
        answers["high speed"], cite["high speed"] = "EXPECT_NO", "catalog_expect.json no_cmd6 flag: the card has no CMD6 to ask (SD_SPEC 0)"
    elif lo and hi:
        if any(r != lo[0][1] for _, r in lo[1:]) or any(r != hi[0][1] for _, r in hi[1:]):
            raise CardRowsRefused("%s: two different REG-CMD6 status lines" % base)
        status = decode_cmd6_status(lo[0][1] + hi[0][1])
        if status["invalid"]:
            unread("high speed", "the CMD6 status bytes are not an answer: %s" % status["invalid"])
        else:
            answers["high speed"] = "EXPECT_YES" if status["high_speed_supported"] else "EXPECT_NO"
            cite["high speed"] = "%s:%d-%d CMD6 status, function group 1 support bits $%04X, High-Speed (bit 1) %s" % (
                base, lo[0][0], hi[0][0], status["group1_support"], "set" if status["high_speed_supported"] else "clear")
        # a census whose capability row says hs_ok=1 or hs_active=1 claims a switch, whatever else that row says
        # (disagree: the other field, or hs_err, contradicts it)
        claims_switch = vocab in ("yes", "unverified") or (
            vocab == "disagree" and (cap_int(cap, "hs_ok") == 1 or cap_int(cap, "hs_active") == 1))
        if status["invalid"]:
            pass
        elif claims_switch and not status["high_speed_supported"]:
            # unverified is a census that says it switched (hs_ok=1) over a verify sector that cannot tell a dead link
            # from data: the switch is still the census's claim
            differs("high speed", "the CMD6 status says High-Speed is not supported and the census says the card switched (%s)" % vocab)
        elif status["high_speed_supported"] and vocab == "disagree":
            differs("high speed", "the CMD6 status says High-Speed is supported and the census's capability row contradicts "
                    "itself (disagree: hs_ok, hs_active and hs_err do not agree)")
        elif status["high_speed_supported"] and vocab == "unverified":
            differs("high speed", "the CMD6 status says High-Speed is supported and the census says the card switched without "
                    "verifying it over a sector that tells a dead link from data (unverified)")
        elif status["high_speed_supported"] and vocab in ("decline", "no-cmd6", "not-asked"):
            differs("high speed", "the CMD6 status says High-Speed is supported and the census says %s" % vocab)
        elif status["high_speed_supported"] and vocab == "unknown":
            differs("high speed", "the CMD6 status says High-Speed is supported and the census holds no valid SCR, so whether "
                    "the driver asked the card is not shown (unknown)")
        elif status["high_speed_supported"] and vocab not in (None, "yes"):
            differs("high speed", "the CMD6 status says High-Speed is supported and the census negotiation failed (%s)" % vocab)
    else:
        unread("high speed", "no REG-CMD6-LO / REG-CMD6-HI status bytes in the transcript; the driver's own verdict%s is not the card's answer"
               % ("" if vocab is None else " (census result %s)" % vocab))

    ocr_regs, csd_regs = _reg_lines(f, "OCR", 4, base), _reg_lines(f, "CSD", 16, base)
    for label, regs in (("OCR", ocr_regs), ("CSD", csd_regs)):
        if any(r != regs[0][1] for _, r in regs[1:]):
            raise CardRowsRefused("%s: two different REG-%s lines, %d and %d" % (base, label, regs[0][0], regs[1][0]))
    ocr = decode_ocr(ocr_regs[0][1]) if ocr_regs else None
    csd = decode_csd(csd_regs[0][1]) if csd_regs else None
    if csd is not None and not csd["crc7_ok"]:
        raise CardRowsRefused("%s:%d: the CSD fails its own CRC-7" % (base, csd_regs[0][0]))
    cls = card_class(ocr, csd) if (ocr is not None or csd is not None) else "unknown"
    if flags.get("counterfeit"):
        unread("class", "catalog_expect.json flags the card counterfeit: the capacity its registers state is not evidence of its class")
    elif cls == "unknown":
        unread("class", "OCR power-up bit (31) is clear, so CCS is not valid" if ocr is not None and not ocr["powerup_done"]
               else "the CSD states a size the driver does not decode (a version 2.0 C_SIZE of $3F_FFFF, a version 1.0 "
                    "READ_BL_LEN outside 9..11, or a CSD_STRUCTURE of 2 or 3)" if csd is not None
               else "no OCR/CSD pair that names a capacity")
    else:
        answers["class"] = "CLASS_" + cls
        cite["class"] = "%s: %s" % (base, ", ".join(
            x for x in ("REG-OCR line %d CCS=%d" % (ocr_regs[0][0], ocr["ccs"]) if ocr else "",
                        "REG-CSD line %d capacity %d MB" % (csd_regs[0][0], csd["capacity_mb"]) if csd and csd.get("capacity_mb") is not None else "")
            if x))

    # CMD12 garbled: whether the card garbles its reply to the CMD12 that stops a multi-block READ. NO for every compliant
    # card, from the specification: Table 7-3 (page 297) gives CMD12 (STOP_TRANSMISSION) an R1b response in SPI mode and
    # says it forces the card to stop transmission in a Multiple Block Read Operation, so a compliant card answers that
    # stop with an R1 the driver reads clean. The column says nothing of the CMD12 that stops a refused multi-block write
    # block (section 7.3.3.1, page 305). A census does not print a multi-block read's failure path (its timing reads are
    # CMD18 reads stopped by CMD12, and it records only their status), so no transcript it prints can show a garbled stop;
    # a card listed YES needs a captured log of its own, entered by hand. A card catalog_expect.json flags counterfeit is
    # UNKNOWN, as the table holds the counterfeits: the specification's answer is no evidence about a card that does not
    # follow it. (build_rows() reads a table UNKNOWN as not recorded, so a counterfeit's stated columns never refuse it.)
    if flags.get("counterfeit"):
        unread("CMD12 garbled", "catalog_expect.json flags the card counterfeit: the specification's answer for a compliant "
               "card is not evidence about it")
    else:
        answers["CMD12 garbled"] = "EXPECT_NO"
        cite["CMD12 garbled"] = ("the specification: Table 7-3 (page 297) gives CMD12 (STOP_TRANSMISSION) an R1b response in "
                                 "SPI mode, forcing the card to stop a Multiple Block Read Operation, so a compliant card "
                                 "answers that stop with an R1 the driver reads clean (a census prints no read's failure path)")

    # never format (never WRITE): a census does not say. The expectation table and the floor do. Only a card the table lists
    # with scope full and no never-format flag may be written; a card outside this pass's seatings (cannot-run, retired,
    # read-only-elsewhere) is NEVER_FORMAT, whatever else its entry says.
    floor = never_format_floor(expect)
    if cid["psn_hex"] in floor or flags.get("never_format"):
        answers["never format"], cite["never format"] = "NEVER_FORMAT", "catalog_expect.json never-format flag or floor for PSN %s (not the transcript)" % cid["psn_hex"]
    elif known is not None and known.get("scope") != "full":
        answers["never format"], cite["never format"] = "NEVER_FORMAT", "catalog_expect.json scope %s for PSN %s (%s): the card is not one this pass seats or writes (not the transcript)" % (
            known.get("scope"), cid["psn_hex"], known.get("scope_reason", ""))
    elif known is not None:
        # A PSN alone is not an identity (small sequential vendor serials collide): the entry's identify block must be
        # this CID. Anything it lacks or contradicts holds the card back, and says why.
        ident = known.get("identify", {})
        mismatches = _identity_mismatches(ident, cid, raw)
        if mismatches:
            answers["never format"], cite["never format"] = "NEVER_FORMAT", (
                "catalog_expect.json lists PSN %s with scope full but this transcript's CID is not the entry's identify block (%s): "
                "held back from formatting (not the transcript)" % (cid["psn_hex"], "; ".join(mismatches)))
            unknown.append("never format: PSN %s is in catalog_expect.json but the identify block does not match this CID (%s); "
                           "the row says NEVER_FORMAT until a person decides" % (cid["psn_hex"], "; ".join(mismatches)))
        else:
            answers["never format"], cite["never format"] = "MAY_FORMAT", "the standing format rule: catalog_expect.json lists PSN %s with scope full, no never-format flag, and an identify block (MID, PNM, PRV, MDT, CID bytes 0-14) equal to this CID (not the transcript)" % cid["psn_hex"]
    else:
        answers["never format"], cite["never format"] = "NEVER_FORMAT", "PSN %s is not in catalog_expect.json: held back from formatting until a person says otherwise" % cid["psn_hex"]
        unknown.append("never format: PSN %s is not in catalog_expect.json; the row says NEVER_FORMAT until a person decides" % cid["psn_hex"])
    # The census is held to what generate holds it to before it reads one: this card's, whole, its instrument ok, ended
    # cleanly, nothing printed twice with two values, no CARD-REFUSED or NOINIT.
    why = transcript_unfit(f, cid["psn_hex"], kind="census")
    if why:
        raise CardRowsRefused("%s: %s" % (base, why))
    card_id = "$%02X_%s_%s_%s_%d%02d" % (cid["mid"], cid["pnm"].rstrip(), cid["prv"], cid["psn_hex"], cid["year"], cid["month"])
    return {"key": tuple(raw[0:CARD_CID_BYTES]), "answers": answers, "cite": cite, "unknown": unknown, "disagree": disagree,
            "card_id": card_id, "source": base, "cid_line": cid_line, "raw": raw, "psn": cid["psn_hex"], "stored_crc": stored_crc}


def cards_rows_text(rows, table_count):
    out = ["' Candidate isp_rt_cards.spin2 rows -- generated by tools/catalog_generate.py cards-rows from census transcripts.",
           "' Each value has its source cited beside it, and no value is a guess. Command CRC and data CRC are the",
           "' specification's answers when a transcript line speaks for them (a line that differs is listed as DISAGREES; data",
           "' CRC is DUMMY only for a card catalog_expect.json flags dummy_crc whose transcript shows it), and EXPECT_UNKNOWN",
           "' when none does; CMD23 is the driver's measured baseline; high speed is read from the card's own",
           "' CMD6 status bytes (NO for a card catalog_expect.json flags no_cmd6, with no line); class from the OCR and CSD",
           "' (CLASS_UNKNOWN for a card flagged counterfeit, whatever they state); a column read from the transcript that no",
           "' line states is EXPECT_UNKNOWN or CLASS_UNKNOWN. Two columns are never read from the transcript: CMD12 garbled",
           "' is the specification's NO for a read's stop, with no line to cite (UNKNOWN for a card flagged counterfeit), and",
           "' never format is catalog_expect.json's and the floor's.",
           "' Review each value before it enters the table. The first BYTE line is the CID's 16 bytes: the key (bytes 0-14)",
           "' and byte 15, which the census checked against its CRC-7.",
           "' To add a row: put its two BYTE lines before cardTableEnd and its name string before nameEnd; the count is derived",
           "' (%d rows after these are added), and the apparatus fails a table whose names, keys or expectations do not match." % (table_count + len(rows)), ""]
    for i, row in enumerate(rows):
        out.append("  ' %d: CARD-ID %s, from %s" % (table_count + i, row["card_id"], row["source"]))
        out.append("  '    key ......... CID %s, %s:%d REG-CID" % (_bytes_line(row["raw"]), row["source"], row["cid_line"]))
        if row.get("stored_crc"):
            out.append("  '    CID CRC-7 ... %s" % row["stored_crc"])
        for column in ROW_COLUMNS:
            out.append("  '    %s %s: %s" % ((column + " ").ljust(13, "."), row["answers"][column], row["cite"][column]))
        for note in row.get("disagree", []):
            out.append("  '    DISAGREES ... %s" % note)
        out.append("  '    name string . BYTE    \"%s\", 0" % row["card_id"])
        out.append("                BYTE    " + ", ".join("$%02X" % b for b in row["key"]))
        out.append("                BYTE    " + ", ".join(row["answers"][c] for c in ROW_COLUMNS))
        out.append("")
    return "\n".join(out) + "\n"


def cold_log_beside(census_path):
    """The cold identify transcript the census transcript's folder records as step 1 (steps.tsv: status ran, run_test.sh
    exit 0, the named file present), or None. A file that only looks like one (01-*.log) and that no steps.tsv row names
    is not this seating's step 1 and is not read. isp_rows() is handed the same transcript through the card's summary, so
    one seating gives one command-CRC answer from either entry point; card_row() reads it only when its CID is the
    census's and it is whole."""
    folder = os.path.dirname(os.path.abspath(census_path))
    recorded, _ = step_log(folder, read_steps(folder), "1")
    return recorded


def build_rows(entries, expect, table_path, strict):
    """The one owner of how census transcripts become candidate rows, for cards-rows and for generate.
    entries is [(census path, cold path or None)]. The table's keys must be unique (a table that repeats one raises).
    Each transcript goes through card_row(); two transcripts of one card must agree; a card already in the table is
    KEPT when every value its transcript states equals the table's and is refused when one differs from a value the table
    records. A table column that holds EXPECT_UNKNOWN or CLASS_UNKNOWN records nothing ("not recorded", never a
    disagreement): a stated value there is no difference, and the KEPT row names it (row["unrecorded"]). With strict a refusal
    raises CardRowsRefused (nothing is written); without it the refusal is collected and the other cards go on.
    Returns {"new": rows, "kept": rows, "refused": [(path, reason)], "count": rows in the table}."""
    table = parse_cards_table(table_path)
    by_key = {}
    for cid, answers, n in table:
        key = cid[:CARD_KEY_BYTES]                  # two rows with the same bytes 0-14 repeat a key, whatever their byte 15
        if key in by_key:
            raise CardRowsRefused("%s: the key at line %d repeats the key at line %d" % (os.path.basename(table_path), n, by_key[key][1]))
        by_key[key] = (answers, n, cid)
    rows, seen, refused = [], {}, []

    def refuse(path, reason):
        if strict:
            raise CardRowsRefused(reason)
        refused.append((path, reason))

    for path, cold in entries:
        try:
            row = card_row(path, expect, cold, table_path)
        except CardRowsRefused as exc:
            refuse(path, str(exc))
            continue
        before = seen.get(row["key"])
        if before is not None:
            diffs = ["%s: %s in %s, %s in %s" % (c, before["answers"][c], before["source"], row["answers"][c], row["source"])
                     for c in ROW_COLUMNS if before["answers"][c] != row["answers"][c]]
            if diffs:
                refuse(path, "%s and %s name the same card (PSN %s) and give different rows: %s"
                       % (before["source"], row["source"], row["psn"], "; ".join(diffs)))
            continue
        seen[row["key"]] = row
        rows.append(row)
    new_rows, kept = [], []
    for row in rows:
        have = by_key.get(row["key"][:CARD_KEY_BYTES])
        if have is None:
            new_rows.append(row)
            continue
        answers, line, table_cid = have
        if table_cid != row["key"]:
            refuse(row["source"], "PSN %s is already in %s (line %d) with CID byte 15 $%02X; the census read $%02X"
                   % (row["psn"], os.path.basename(table_path), line, table_cid[CARD_KEY_BYTES], row["key"][CARD_KEY_BYTES]))
            continue
        diffs, unrecorded = [], []
        for column in ROW_COLUMNS:
            census = row["answers"][column]
            if census in ("EXPECT_UNKNOWN", "CLASS_UNKNOWN"):
                continue                                # the census states nothing: no conflict with a value held by the table
            if answers[column] in ("EXPECT_UNKNOWN", "CLASS_UNKNOWN"):
                # the table records nothing in this column (a counterfeit entry findCard() never finds holds every
                # capability column so): a stated value is not a disagreement with it, and is named in the KEPT note
                unrecorded.append("%s (census %s)" % (column, census))
                continue
            if ROW_SYMBOLS[column][census] != ROW_SYMBOLS[column][answers[column]]:
                diffs.append("%s: table %s (%s:%d), census %s (%s)" % (column, answers[column], os.path.basename(table_path),
                                                                     line, census, row["cite"][column]))
        if diffs:
            refuse(row["source"], "PSN %s is already in %s with different values: %s" % (row["psn"], os.path.basename(table_path), "; ".join(diffs)))
            continue
        row["unrecorded"] = unrecorded
        kept.append(row)
    return {"new": new_rows, "kept": kept, "refused": refused, "count": len(table)}


def kept_text(row):
    """What a KEPT row says: the table already holds the card with the values it records, and, where a column of the table
    holds UNKNOWN (not recorded), the value this census states there."""
    text = "PSN %s is already in the table with the same values" % row["psn"]
    if row.get("unrecorded"):
        text += " where the table records one; it holds UNKNOWN (not recorded) in %s" % ", ".join(row["unrecorded"])
    return text


# ---------------------------------------------------------------------------------------------
# The identity pass (plan section 0, "The identity pass, in Stephen's holder order")
# ---------------------------------------------------------------------------------------------

# The holders the cards are seated from, in order, and how many cards each holds (plan section 0: "10, 10, 10 and then
# 5"). A position is the card's place in that order, 1 to IDENTITY_POSITIONS.
IDENTITY_HOLDERS = (10, 10, 10, 5)
IDENTITY_POSITIONS = sum(IDENTITY_HOLDERS)
IDENTITY_DIR = os.path.join(CATALOG_DIR, "_identity")
IDENTITY_SUMMARY_NAME = "SUMMARY.md"
_IDENTITY_POS_DIR = re.compile(r"pos-(\d{2})")

# What the plan says of each scope the expectation table gives a card, as the record and the summary print it.
IDENTITY_SCOPE_HANDLING = {
    "full": "a full-pass card (plan section 3)",
    "cannot-run": "cannot run: internal records only, never in a published document (plan section 2)",
    "read-only-elsewhere": ("NEVER FORMAT: read only; its catalog row waits until after the release (plan section 2). "
                            "The identity pass wrote nothing to it"),
    "retired": "a retired unit: internal history only; the unit in service replaces its row (plan section 2)",
}


def identity_slot(position):
    """(holder, slot), each counted from 1, of a holder-order position; ValueError for a position outside
    1..IDENTITY_POSITIONS."""
    if not isinstance(position, int) or not 1 <= position <= IDENTITY_POSITIONS:
        raise ValueError("a holder position is 1 to %d, not %r" % (IDENTITY_POSITIONS, position))
    left = position
    for holder, size in enumerate(IDENTITY_HOLDERS, 1):
        if left <= size:
            return holder, left
        left -= size
    raise AssertionError("IDENTITY_HOLDERS does not add up to IDENTITY_POSITIONS")


def psn_dollar(psn):
    """'$0000_0F14' from '00000F14'."""
    return "$%s_%s" % (psn[:4], psn[4:])


def census_identity(f, expect=None):
    """(cid, why): the census transcript's CID as 16 bytes when it can name the card, else None and the reason. A CID is
    taken only from one undamaged REG-CID line whose CRC-7 and end bit are right (Table 5-2: CRC [7:1], bit 0 always 1)
    and whose serial number is the one the CATALOG-CARD line prints, when it prints one: a misread is never matched.
    A CID whose bytes 0-14 are all one value is never taken, whatever its byte 15 and whatever the table records: all
    zero is a read that never happened, and any other single value a floating or stuck line (the card gate's rule,
    card_gate.py verdict(): unread, bad-crc, degenerate). The table's entry for the faulty Samsung $0000_0000 records an
    all-zero CID, and an unread CID must not match it.
    The one exception to the CRC rule is the card gate's (stored_cid_row()): a CID whose CRC-7 or end bit fails is taken
    when the expectation table holds its PSN and records that very CID, all 16 bytes, as the card's own. The
    counterfeits that send a fixed byte 15 are such cards: their recorded CID is what they always send, and no misread
    is that CID."""
    if "noinit" in f:
        return None, "the card did not initialize (CENSUS-NOINIT): no register was read"
    failed = f.get("read_failed", {})
    if "CID" in failed:
        return None, "the CID read failed (CID-READ: status=%s)" % failed["CID"]
    if "CID" in f.get("damaged_reg", []):
        return None, "the REG-CID line is damaged (a token that is not $hh, or not 16 of them)"
    if "REG-CID" in f.get("repeated", []):
        return None, "the transcript prints two different REG-CID lines"
    cid = f.get("regs", {}).get("CID")
    if not cid:
        return None, "the transcript has no REG-CID line"
    if len(set(cid[:15])) == 1:
        return None, ("the CID's bytes 0-14 are all $%02X: %s, not a card's CID, and never matched"
                      % (cid[0], "a read that did not happen" if not any(cid) else "a floating or stuck line"))
    d = decode_cid(cid)
    if (not d["crc7_ok"] or d["end_bit"] != 1) and _recorded_cid(expect, d["psn_hex"]) != list(cid):
        return None, ("the CID fails its CRC-7 or end bit (CRC $%02X, computed $%02X, end bit %d) and is not the CID the "
                      "expectation table records for PSN %s: a misread is never matched"
                      % (d["crc7"], d["crc7_computed"], d["end_bit"], psn_dollar(d["psn_hex"])))
    if f.get("psn_invalid") is not None:
        return None, "the CATALOG-CARD psn %r is not 8 hex digits" % f["psn_invalid"]
    if f.get("psn") and f["psn"] != d["psn_hex"]:
        return None, "the CATALOG-CARD psn %s is not the CID's %s" % (f["psn"], d["psn_hex"])
    return cid, None


def _recorded_cid(expect, psn):
    """The 16-byte CID the expectation table records for a PSN, or None (no entry, no CID, or one that is not 16 bytes)."""
    text = (((expect or {}).get("cards", {}).get(psn) or {}).get("identify") or {}).get("cid") or ""
    return strict_reg(text.strip(), 16) if text.strip() else None


def catalog_match(cid, expect):
    """The catalog entry a sound CID names: {result, psn, entry, scope, basis, why}. result is matched when the expectation
    table holds the CID's PSN and the CID equals the one on record there, all 16 bytes (or, for an entry that records no
    CID, its MID, PNM, PRV and MDT equal the entry's); mismatch when the PSN is held and the rest differs; unmatched when the
    PSN is not held. Nothing else is tried: a card that is not its entry is reported, never placed on the nearest one."""
    d = decode_cid(cid)
    psn = d["psn_hex"]
    out = {"psn": psn, "entry": "", "scope": "", "basis": "", "why": ""}
    card = expect.get("cards", {}).get(psn)
    if card is None:
        out.update(result="unmatched", why="PSN %s is not in the expectation table" % psn_dollar(psn))
        return out
    out["entry"] = card.get("name", "")
    out["scope"] = card.get("scope", "")
    ident = card.get("identify") or {}
    text = (ident.get("cid") or "").strip()
    recorded = strict_reg(text, 16) if text else None
    if text and recorded is None:
        out.update(result="mismatch", why="the entry's recorded CID %r cannot be read as 16 bytes" % text)
        return out
    if recorded is not None:
        if recorded == list(cid):
            out.update(result="matched", basis="CID")
        else:
            differ = [i for i in range(16) if recorded[i] != cid[i]]
            out.update(result="mismatch", why="PSN %s is %s, and the CID differs from the one on record in byte(s) %s"
                       % (psn_dollar(psn), out["entry"], ", ".join(map(str, differ))))
        return out
    seen = {"mid": d["mid"], "pnm": d["pnm"], "prv": d["prv"], "mdt": "%d/%d" % (d["year"], d["month"])}
    missing = [k for k in ("mid", "pnm", "prv", "mdt") if ident.get(k) in (None, "")]
    if missing:
        out.update(result="mismatch", why="the entry records no CID and no %s, so the PSN alone cannot name the card"
                   % ", ".join(missing))
        return out
    wrong = ["%s %s, not %s" % (k.upper(), seen[k], ident[k]) for k in ("mid", "pnm", "prv", "mdt") if str(seen[k]) != str(ident[k])]
    if wrong:
        out.update(result="mismatch", why="PSN %s is %s, and the card's %s" % (psn_dollar(psn), out["entry"], "; ".join(wrong)))
    else:
        out.update(result="matched", basis="MID, PNM, PRV and MDT (the entry records no CID)")
    return out


def identity_handling(match, expect):
    """What the plan says of the matched card, by its scope and the never-format list."""
    if match.get("result") != "matched":
        return ""
    text = IDENTITY_SCOPE_HANDLING.get(match["scope"], "scope %s: not one this pass names" % (match["scope"] or "absent"))
    card = expect.get("cards", {}).get(match["psn"], {})
    if (match["psn"] in never_format_floor(expect) or card.get("flags", {}).get("never_format")) and "NEVER FORMAT" not in text:
        text = "NEVER FORMAT. " + text
    return text


def switch_asked_anyway(f):
    """What the census's switch asked of a card whose check-mode block does not offer High-Speed shows (its REG-CMD6SW-LO
    and REG-CMD6SW-HI lines: CMD6 mode 1, function group 1 set to High-Speed, 4.3.10.3). Byte 16 bits [3:0] are the
    result in function group 1 (Table 4-13 [379:376]): $F, the selection refused and nothing changed; 1, the card switched
    (and the driver switched it back); any other value, the function the card is in, kept because the one asked is busy.
    A transcript without those lines (one made before the census asked) says the switch was not sent."""
    lo, hi = f.get("regs", {}).get("CMD6SW-LO"), f.get("regs", {}).get("CMD6SW-HI")
    if lo and hi:
        block = list(lo) + list(hi)
        if len(set(block)) == 1:
            return "asked anyway: no answer (every byte $%02X)" % block[0]
        result = block[16] & 0x0F
        if result == 0x0F:
            return "asked anyway: refused (result $F, nothing changed)"
        if result == 1:
            return "asked anyway: ACCEPTED against its own check (result 1; switched back)"
        return "asked anyway: result $%X (the function it is in)" % result
    if f.get("read_failed", {}).get("CMD6SW") == -7:
        # E_IO_ERROR: the driver switched the card back and could not confirm it in the default access mode
        return "asked anyway: switch back NOT confirmed (CMD6SW status -7)"
    if "CMD6SW" in f.get("read_failed", {}):
        return "asked anyway: unread (CMD6SW status %s)" % f["read_failed"]["CMD6SW"]
    return "not sent (the card says no)"


def hs_indicator(f):
    """The high-speed indicator of one census transcript: {claim, switch, verify, vocab, cell}.
    claim: the card's CMD6 check-mode status (Physical Layer 4.3.10.2 and Table 4-13: bits [415:400], bytes 12 and 13, the
    function group 1 support bits; bit 1 is High-Speed), yes or no; or why there is none (no CMD6 for an SD_SPEC 0 card,
    4.3.10.1; the read failed; a block that cannot be a status).
    switch: what the driver's trace shows of the CMD6 mode 1 switch (4.3.10.3): accepted, refused, or not sent and why;
    for a card whose check says no, what the switch the census asks anyway answered (switch_asked_anyway()).
    verify: the single-sector read at the high rate, compared with the one taken before the switch: ok (over a sector that
    tells a dead link from data), unproven (a sector of one value), read failed, mismatch, or n/a.
    vocab: hs_vocab(), the generator's own one-word reading."""
    cap = f.get("capability") or {}
    ev = f.get("hs_evidence", {})
    spec = scr_spec(f)
    lo, hi = f.get("regs", {}).get("CMD6-LO"), f.get("regs", {}).get("CMD6-HI")
    if lo and hi:
        block = list(lo) + list(hi)
        support = (block[12] << 8) | block[13]
        if len(set(block)) == 1:
            claim = "unreadable (every byte $%02X)" % block[0]
        elif not support & 1:
            claim = "unreadable (function 0 not listed)"
        else:
            claim = "yes" if support & 0x0002 else "no"
    elif "CMD6" in f.get("read_failed", {}):
        claim = "unread (CMD6 status %s)" % f["read_failed"]["CMD6"]
    elif spec == 0:
        claim = "no CMD6 (SD_SPEC 0)"
    elif spec is None:
        claim = "unknown (no valid SCR)"
    else:
        claim = "not read"
    hs_ok = cap_int(cap, "hs_ok")
    if not cap:
        switch = "unknown (no capability row)"
    elif cap_int(cap, "hs_traced") != 1:
        switch = "accepted" if hs_ok == 1 else "not traced (census built without SD_DBG_HSPEED)"
    elif ev.get("switched"):
        switch = "accepted"
    elif ev.get("switch_failed"):
        switch = "refused"
    elif ev.get("switch_sent"):
        switch = "sent, its answer not traced"
    elif ev.get("baseline_failed"):
        switch = "not sent (the baseline read failed)"
    elif ev.get("verify_unusable"):
        switch = "not sent (the verify sector holds one byte value)"
    elif ev.get("undetermined"):
        switch = "not sent (the card could not be asked)"
    elif ev.get("not_offered") or claim == "no":
        switch = switch_asked_anyway(f)
    elif cap_int(cap, "hs_asked") == 0:
        switch = "not sent (the driver did not ask: hs_asked=0)"
    elif spec == 0:
        switch = "not sent (SD_SPEC 0)"
    else:
        switch = "not reached"
    if hs_ok == 1 or ev.get("verified"):
        verify = "ok" if verify_sector_live(f) else "unproven (the verify sector holds one byte value)"
    elif ev.get("verify_failed"):
        verify = "read failed"
    elif ev.get("mismatch"):
        verify = "mismatch"
    else:
        verify = "n/a"
    vocab = hs_vocab(f) or "?"
    cell = "claims %s; switch %s; verify %s [%s]" % (claim, switch, verify, vocab)
    return {"claim": claim, "switch": switch, "verify": verify, "vocab": vocab, "cell": cell}


def identity_record(position, path, run_exit, expect):
    """One seating's record, as ordered (key, value) pairs: the position, what the census read, the catalog entry it
    names (catalog_match()) and the high-speed indicator (hs_indicator()). result is matched, mismatch, unmatched or
    unidentified (no sound CID: census_identity()); census_clean says whether the census ran to a clean end (run_test.sh
    exit 0 and transcript_unfit() finding nothing), and census_why why not."""
    holder, slot = identity_slot(position)
    rec = [("position", position), ("holder", holder), ("slot", slot), ("run_test_exit", run_exit)]
    if not path or not os.path.isfile(path):
        return rec + [("result", "unidentified"), ("why", "no census transcript was kept"), ("psn", ""), ("cid", ""),
                      ("census_clean", 0), ("census_why", "no transcript")]
    f = parse_log(path)
    cid, why = census_identity(f, expect)
    if cid is None:
        rec += [("result", "unidentified"), ("why", why), ("psn", ""), ("cid", "")]
        match = {}
    else:
        match = catalog_match(cid, expect)
        rec += [("result", match["result"]), ("why", match["why"]), ("psn", match["psn"]), ("cid", _bytes_line(cid)),
                ("entry", match["entry"]), ("scope", match["scope"]), ("basis", match["basis"]),
                ("handling", identity_handling(match, expect))]
    unfit = transcript_unfit(f, match.get("psn") or f.get("psn") or "", kind="census")
    if run_exit != 0:
        unfit = "run_test.sh exit %d%s" % (run_exit, "; " + unfit if unfit else "")
    rec += [("census_clean", 0 if unfit else 1), ("census_why", unfit or "")]
    hs = hs_indicator(f)
    rec += [("hs_claim", hs["claim"]), ("hs_switch", hs["switch"]), ("hs_verify", hs["verify"]), ("hs_vocab", hs["vocab"]),
            ("hs_indicator", hs["cell"])]
    return rec


def read_record(path):
    """A record.txt as a dict of its key=value lines (values kept as text)."""
    out = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            key, sep, value = line.rstrip("\n").partition("=")
            if sep:
                out[key] = value
    return out


def identity_seatings(identity_dir, expect):
    """{position: record dict} for every pos-NN/ folder of the identity directory, each re-derived from its census.log
    (identity_record()) with the run_test.sh exit its record.txt holds; a folder without a readable exit is recorded as
    unidentified. Folders with any other name (_work-*, _superseded, _refused) are not read."""
    out = {}
    if not os.path.isdir(identity_dir):
        return out
    for name in sorted(os.listdir(identity_dir)):
        m = _IDENTITY_POS_DIR.fullmatch(name)
        if not m or not 1 <= int(m.group(1)) <= IDENTITY_POSITIONS:
            continue
        folder = os.path.join(identity_dir, name)
        record_path = os.path.join(folder, "record.txt")
        run_exit = dec(read_record(record_path).get("run_test_exit")) if os.path.isfile(record_path) else None
        position = int(m.group(1))
        if run_exit is None:
            holder, slot = identity_slot(position)
            out[position] = {"position": str(position), "holder": str(holder), "slot": str(slot), "result": "unidentified",
                             "why": "record.txt holds no run_test_exit", "psn": "", "cid": "", "census_clean": "0"}
            continue
        out[position] = {k: str(v) for k, v in identity_record(position, os.path.join(folder, "census.log"), run_exit, expect)}
    return out


def identity_duplicates(seatings):
    """{position: [other positions]} for every seated position whose CID another position also read."""
    by_cid = {}
    for position, rec in seatings.items():
        if rec.get("cid"):
            by_cid.setdefault(rec["cid"], []).append(position)
    return {p: [q for q in group if q != p] for group in by_cid.values() if len(group) > 1 for p in group}


def _md_cell(text):
    return (text or "").replace("|", "\\|").replace("\n", " ")


def identity_summary_text(seatings, expect, stamp):
    """SUMMARY.md: one row per holder position, 1 to IDENTITY_POSITIONS, and the catalog entries no position names."""
    dups = identity_duplicates(seatings)
    matched = [p for p, r in seatings.items() if r.get("result") == "matched" and p not in dups]
    desk = [p for p in seatings if p not in matched]
    lines = ["# Identity pass: holder position to catalog card", "",
             "Generated by `tools/catalog_generate.py identity-summary` at %s from the census transcripts under "
             "`tools/logs/catalog/_identity/pos-NN/` (plan section 0). Nothing in it is typed." % stamp, "",
             "Seated: %d of %d. Matched: %d. For the desk (unmatched, mismatched, duplicated or unidentified): %d." %
             (len(seatings), IDENTITY_POSITIONS, len(matched), len(desk)), "",
             "| Pos | Holder.slot | PSN | Catalog entry | High-speed indicator | Identity |",
             "|---|---|---|---|---|---|"]
    for position in range(1, IDENTITY_POSITIONS + 1):
        holder, slot = identity_slot(position)
        rec = seatings.get(position)
        if rec is None:
            lines.append("| %d | %d.%d | | | | not seated |" % (position, holder, slot))
            continue
        psn = "`%s`" % psn_dollar(rec["psn"]) if rec.get("psn") else ""
        entry = "%s (%s)" % (rec["entry"], rec["scope"]) if rec.get("entry") else ""
        ident = rec.get("result", "")
        if rec.get("basis"):
            ident += " by %s" % rec["basis"]
        if rec.get("why"):
            ident += ": %s" % rec["why"]
        if position in dups:
            ident += "; DUPLICATE: the same CID as position %s" % ", ".join(map(str, dups[position]))
        if rec.get("handling") and rec.get("scope") != "full":
            ident += "; %s" % rec["handling"]
        if rec.get("census_clean") != "1":
            ident += "; census not clean (%s): seat it again" % (rec.get("census_why") or "no reason recorded")
        lines.append("| %d | %d.%d | %s | %s | %s | %s |" % (position, holder, slot, psn, _md_cell(entry),
                                                           _md_cell(rec.get("hs_indicator", "")), _md_cell(ident)))
    placed = {r["psn"] for p, r in seatings.items() if r.get("result") == "matched"}
    unplaced = [(psn, card) for psn, card in expect.get("cards", {}).items() if psn not in placed]
    lines += ["", "## Catalog entries no position names", ""]
    if unplaced:
        lines += ["- `%s` %s (%s)" % (psn_dollar(psn), _md_cell(card.get("name", "")), card.get("scope", "")) for psn, card in unplaced]
    else:
        lines.append("None.")
    lines += ["", "The high-speed indicator reads: claims (the card's CMD6 check-mode support bit for High-Speed); switch "
              "(the CMD6 mode 1 switch, from the driver's trace, or for a card whose check says no, the switch the census "
              "asks it anyway, with its result); verify (one sector read at the high rate, compared with "
              "the same sector read before the switch); and, in brackets, the generator's one-word reading.", ""]
    return "\n".join(lines)


IDENTITY_REGISTER_NEEDED = ("CID", "CSD", "SCR", "OCR")        # a seated card's log must hold these, whole
IDENTITY_REGISTER_PAIRS = (("SDSTAT-LO", "SDSTAT-HI", "SDSTAT"), ("CMD6-LO", "CMD6-HI", "CMD6"))


def _hex_run(reg):
    """The bytes of a register as one run of hex digits, no spaces and no $, exactly as the log printed them."""
    return "".join("%02X" % b for b in reg)


def identity_register_facts(position, path):
    """What one identity census log holds of the registers, for identity-registers: {position, psn, mid, pnm, prv, mdt,
    cid, csd, scr, ocr, crc7, max_current, support, hs, sdstat, cmd6, why}. why is the reason for a card whose registers were
    not read (CENSUS-NOINIT or a failed CID read), and every other field is then empty. A log that is absent, that holds a
    REG- line with a damaged token or a wrong byte count, that prints two different lines of one register, that is cut
    (a -TRUNCATED line), or that lacks a register the card answered for, is refused: CardRowsRefused."""
    where = "position %d (%s)" % (position, path)
    if not os.path.isfile(path):
        raise CardRowsRefused("%s: no census transcript" % where)
    f = parse_log(path)
    if f.get("damaged_reg"):
        raise CardRowsRefused("%s: damaged REG- line(s): %s" % (where, ", ".join(sorted(set(f["damaged_reg"])))))
    if f.get("repeated"):
        raise CardRowsRefused("%s: two different lines of one kind: %s" % (where, ", ".join(f["repeated"])))
    if f.get("truncated"):
        raise CardRowsRefused("%s: the transcript was cut (a -TRUNCATED line)" % where)
    out = {"position": position, "why": ""}
    if "noinit" in f:
        out["why"] = "the card did not initialize at this seating (CENSUS-NOINIT %s): no register was read" % (
            " ".join("%s=%s" % kv_ for kv_ in sorted(f["noinit"].items())))
        return out
    regs = f["regs"]
    failed = f.get("read_failed", {})
    if "CID" in failed:
        out["why"] = "the CID read failed (CID-READ status %s): no register was kept" % failed["CID"]
        return out
    for name in IDENTITY_REGISTER_NEEDED:
        if name not in regs:
            raise CardRowsRefused("%s: no REG-%s line and no %s-READ failure line" % (where, name, name))
    cid = regs["CID"]
    d = decode_cid(cid)
    out.update(psn=psn_dollar(d["psn_hex"]), mid="$%02X" % d["mid"], pnm=d["pnm"], prv=d["prv"],
               mdt="%d/%d" % (d["year"], d["month"]), cid=_hex_run(cid), csd=_hex_run(regs["CSD"]),
               scr=_hex_run(regs["SCR"]), ocr=_hex_run(regs["OCR"]))
    crc = f.get("reg_crc7") or {}
    if "cid" not in crc or "csd" not in crc:
        raise CardRowsRefused("%s: no REG-CRC7 line with cid= and csd=" % where)
    out["crc7"] = "cid %s, csd %s" % ("ok" if crc["cid"] == 1 else "BAD", "ok" if crc["csd"] == 1 else "BAD")
    for lo, hi, name in IDENTITY_REGISTER_PAIRS:
        if lo in regs and hi in regs:
            out[name.lower()] = _hex_run(regs[lo] + regs[hi])
        elif name in failed:
            out[name.lower()] = "not read (%s-READ status %s)" % (name, failed[name])
        else:
            raise CardRowsRefused("%s: REG-%s and REG-%s are not both present and no %s-READ failure line says why"
                                  % (where, lo, hi, name))
    if regs.get("CMD6-LO") and regs.get("CMD6-HI"):
        st = decode_cmd6_status(regs["CMD6-LO"] + regs["CMD6-HI"])
        out["max_current"] = "%d mA" % st["max_current"]
        out["support"] = "$%04X" % st["group1_support"]
    else:
        out["max_current"] = out["support"] = "n/a"
    cap = f.get("capability")
    out["hs"] = ("hs_ok=%s hs_err=%s" % (cap.get("hs_ok", "?"), cap.get("hs_err", "?"))) if cap else "no capability row"
    return out


def identity_registers_text(identity_dir, stamp):
    """The Markdown section identity-registers prints: one row per holder position (registers as hex) and a second, collapsible
    table of the SD Status and CMD6 check blocks. Refused (CardRowsRefused) when any of the 35 logs is."""
    facts = {}
    for position in range(1, IDENTITY_POSITIONS + 1):
        rel = "pos-%02d/census.log" % position
        facts[position] = identity_register_facts(position, os.path.join(identity_dir, rel))
    read = [p for p in facts if not facts[p]["why"]]
    lines = ["## Registers of all %d cards (identity pass, driver v1.8.0, 2026-11-29)" % IDENTITY_POSITIONS, "",
             "Generated by `tools/catalog_generate.py identity-registers` at %s from the census transcripts "
             "`tools/logs/catalog/_identity/pos-NN/census.log` (NN = the card number, 01 to %d, its place in the holder order). "
             "Nothing in these two tables is typed. To regenerate: run that command and paste its output over this section. "
             "These values supersede the August 2026 census values for the same cards; the per-card pages below keep their "
             "history." % (stamp, IDENTITY_POSITIONS), "",
             "Registers read: %d of %d. Not read at this seating: %d. Every register is the raw bytes the log printed, most "
             "significant byte first, with no spaces and no `$`." % (len(read), IDENTITY_POSITIONS, len(facts) - len(read)), "",
             "### Identity and registers", "",
             "| Card | PSN | MID | PNM | PRV | MDT | CID | CSD | SCR | OCR | CRC-7 | CMD6 max current | CMD6 group 1 support | Census capability row |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for position, r in facts.items():
        if r["why"]:
            lines.append("| %d | not read at this seating: %s |||||||||||||" % (position, _md_cell(r["why"])))
            continue
        lines.append("| %d | `%s` | %s | %s | %s | %s | `%s` | `%s` | `%s` | `%s` | %s | %s | %s | %s |" % (
            position, r["psn"], r["mid"], _md_cell(r["pnm"]), r["prv"], r["mdt"], r["cid"], r["csd"], r["scr"], r["ocr"],
            r["crc7"], r["max_current"], r["support"], r["hs"]))
    lines += ["", "### SD Status and CMD6 check block", "",
              "<details><summary>SD Status (64 bytes) and CMD6 check-mode block (64 bytes), per card</summary>", "",
              "| Card | SD Status | CMD6 check block |", "|---|---|---|"]
    for position, r in facts.items():
        if r["why"]:
            lines.append("| %d | not read at this seating | not read at this seating |" % position)
        else:
            lines.append("| %d | `%s` | `%s` |" % (position, r["sdstat"], r["cmd6"]))
    lines += ["", "</details>", ""]
    return "\n".join(lines)


def cmd_identity_registers(args):
    text = identity_registers_text(args.identity_dir, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    if args.out:
        write_text(args.out, text)
        print("identity-registers: wrote %s" % args.out)
    else:
        print(text)
    return 0


def cmd_identity_position(args):
    holder, slot = identity_slot(args.position)
    print("position=%d" % args.position)
    print("holder=%d" % holder)
    print("slot=%d" % slot)
    print("positions=%d" % IDENTITY_POSITIONS)
    return 0


def cmd_identity_record(args):
    expect = load_expect(args.expect)
    seated = identity_seatings(args.identity_dir, expect) if args.identity_dir else {}
    rec = identity_record(args.position, args.log, args.exit, expect)
    values = dict(rec)
    others = [p for p, r in seated.items() if p != args.position and values.get("cid") and r.get("cid") == values["cid"]]
    rec.append(("duplicate_of", ",".join(map(str, others))))
    for key, value in rec:
        print("%s=%s" % (key, str(value).replace("\n", " ")))
    return 0


def cmd_identity_summary(args):
    expect = load_expect(args.expect)
    seatings = identity_seatings(args.identity_dir, expect)
    out = os.path.join(args.identity_dir, IDENTITY_SUMMARY_NAME)
    write_text(out, identity_summary_text(seatings, expect, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
    print("identity-summary: %d of %d positions seated; wrote %s" % (len(seatings), IDENTITY_POSITIONS, out))
    return 0


def cmd_cards_rows(args):
    expect = load_expect(args.expect)
    result = build_rows([(p, cold_log_beside(p)) for p in args.transcripts], expect, args.table, strict=True)
    for row in result["new"]:
        for note in row["unknown"]:
            print("UNKNOWN: PSN %s %s" % (row["psn"], note))
        for note in row["disagree"]:
            print("DISAGREES: PSN %s %s" % (row["psn"], note))
    for row in result["kept"]:
        print("KEPT: %s; no row written" % kept_text(row))
    if not result["new"]:
        print("cards-rows: no new row; nothing written")
        return 0
    write_text(os.path.abspath(args.out), cards_rows_text(result["new"], result["count"]))
    print("cards-rows: wrote %d candidate row(s) to %s" % (len(result["new"]), args.out))
    return 0


def cmd_generate(args):
    expect = load_expect(args.expect)
    catalog_dir = args.catalog_dir
    out_dir = os.path.join(catalog_dir, "_generated")
    build_dir = out_dir + ".tmp-%d" % os.getpid()            # every output is built here and swapped in whole
    shutil.rmtree(build_dir, ignore_errors=True)
    cards, ignored = collect_cards(catalog_dir)
    for name, why in ignored:
        print("IGNORED: folder %s: %s" % (name, why))
    summaries, partial = [], []
    all_summaries = {}
    for psn, path in cards.items():
        summary, _ = summarise_card(psn, path, expect)
        all_summaries[psn] = summary
        if summary["state"] == "census":
            summaries.append(summary)
        else:
            partial.append(summary)
    order = list(expect.get("cards", {}).keys())
    summaries.sort(key=lambda s: (order.index(s["psn"]) if s["psn"] in order else len(order), s["psn"]))
    if args.august_state:
        august_path = args.august_state
    else:
        archived = os.path.join(args.cards_dir, "archive", "catalog-2026-08-24", "CARD-STATE.md")
        august_path = archived if os.path.isfile(archived) else os.path.join(args.cards_dir, "CARD-STATE.md")
    august = parse_card_state(august_path) if os.path.isfile(august_path) else None
    notes_rows = parse_notes(os.path.join(args.cards_dir, "CARD-STATE-NOTES.md")) if not args.notes_from_archive else []

    def drivers_of(group):
        return {(s["census"] or {}).get("catalog_card", {}).get("drv") for s in group} - {None, ""}

    notes_text = build_notes(summaries, august, notes_rows, expect, partial)
    state_text = build_state_doc(summaries, august, drivers_of(summaries), notes_text)
    # what --write would withhold: every card with a CANARY of its own (card_blocking()); the files under _generated/
    # keep every card, so its row can be read
    withheld = {s["psn"]: [c for c in s["canaries"] if card_blocking(c)] for s in summaries}
    withheld = {psn: lines for psn, lines in withheld.items() if lines}
    isp_text, refusals = isp_rows(summaries, expect, withheld)
    behaviour = behaviour_doc(summaries + partial, expect)
    if ignored:
        behaviour += "\n## Folders ignored\n\n" + "".join("- `%s`: %s\n" % kvp for kvp in ignored)
    slim = []
    for s in summaries + partial:
        item = {k: v for k, v in s.items() if k not in ("census", "cold")}
        item["decoded"] = json.loads(json.dumps(s["decoded"], default=str))
        slim.append(item)
    try:
        for name, text in (("CARD-STATE.generated.md", state_text), ("CARD-STATE-NOTES.generated.md", notes_text),
                           ("behaviour-candidates.md", behaviour), ("isp_rt_cards.candidates.txt", isp_text),
                           ("high-speed-candidates.md", hs_doc(summaries, expect.get("cards", {}))),
                           ("cards.json", json.dumps(slim, indent=1, sort_keys=True, default=str) + "\n")):
            write_text(os.path.join(build_dir, name), text)
    except Exception:
        shutil.rmtree(build_dir, ignore_errors=True)         # the previous outputs are untouched
        raise
    old_dir = out_dir + ".old-%d" % os.getpid()
    if os.path.isdir(out_dir):
        os.rename(out_dir, old_dir)
    os.rename(build_dir, out_dir)
    shutil.rmtree(old_dir, ignore_errors=True)
    print("generated %d card row(s), %d card(s) without a census transcript, into %s"
          % (len(summaries), len(partial), out_dir))
    for s in partial:
        print("PARTIAL: $%s: %s" % (s["psn"], s["state"]))
    # what --write writes: the cards no CANARY of their own withholds, and notes that name the withheld ones
    publish = [s for s in summaries if s["psn"] not in withheld]
    held = [(s, withheld[s["psn"]]) for s in summaries if s["psn"] in withheld]
    publish_notes = build_notes(publish, august, notes_rows, expect, partial, held)
    # the note lines are the ones of the file this run writes: the preview's, or with --write the published notes'
    shown_notes = publish_notes if args.write else notes_text
    for line in notes_list(shown_notes, SUPERSEDED_HEADING):
        print("SUPERSEDED NOTE: %s" % line[2:])
    for line in notes_list(shown_notes, UNPUBLISHED_HEADING):
        print("UNPUBLISHED NOTE: %s" % line[2:])
    for psn, lines in sorted(withheld.items()):
        print("WITHHELD: $%s: %d card CANARY line(s), the first: %s" % (psn, len(lines), lines[0]))
    blocking = [c for s in summaries + partial for c in s["canaries"] if canary_step(c) in SEATING_BLOCKING_STEPS]
    if args.write:
        archive = os.path.join(args.cards_dir, "archive", "catalog-2026-08-24")
        missing = archive_missing(args.cards_dir)
        if missing:
            print("REFUSED: --write needs the archive %s complete first (plan section 2); missing: %s; nothing under "
                  "DOCs/ was touched" % (archive, ", ".join(missing)), file=sys.stderr)
            return 3
        if not summaries:
            print("REFUSED: --write with no regenerated card would replace CARD-STATE.md with an empty catalog", file=sys.stderr)
            return 3
        if blocking:
            print("REFUSED: --write while a seating (step 0) CANARY stands: it describes the build and the judging, not one card "
                  "(%d, the first: %s); nothing under DOCs/ was touched" % (len(blocking), blocking[0]), file=sys.stderr)
            return 3
        if ignored:
            print("REFUSED: --write while %d folder(s) are ignored (the first: %s: %s): a card's evidence would be left out "
                  "unseen; nothing under DOCs/ was touched" % (len(ignored), ignored[0][0], ignored[0][1]), file=sys.stderr)
            return 3
        if refusals:
            print("REFUSED: --write with %d candidate row(s) refused; nothing under DOCs/ was touched" % refusals, file=sys.stderr)
            return 3
        if not publish:
            print("REFUSED: --write with every regenerated card withheld by a CANARY of its own (%s) would replace "
                  "CARD-STATE.md with an empty catalog; nothing under DOCs/ was touched"
                  % ", ".join("$" + psn for psn in sorted(withheld)), file=sys.stderr)
            return 3
        publish_state = build_state_doc(publish, august, drivers_of(publish), publish_notes)
        write_text(os.path.join(args.cards_dir, "CARD-STATE.md"), publish_state)
        write_text(os.path.join(args.cards_dir, "CARD-STATE-NOTES.md"), publish_notes)
        print("wrote CARD-STATE.md and CARD-STATE-NOTES.md under %s: %d card row(s); %d withheld by a CANARY of their own%s"
              % (args.cards_dir, len(publish), len(held), (" (%s)" % ", ".join("$" + s["psn"] for s, _ in held)) if held else ""))
    if refusals:
        print("generate: %d candidate row(s) refused (see isp_rt_cards.candidates.txt)" % refusals, file=sys.stderr)
        return 2
    return 0


def cmd_expect_get(args):
    expect = load_expect(args.expect)
    psn = norm_psn(args.psn)
    card = expect.get("cards", {}).get(psn)
    floor = never_format_floor(expect)
    print("known=%d" % (1 if card else 0))
    print("never_format_floor=%d" % (1 if psn in floor else 0))
    if card:
        flags = card.get("flags", {})
        print("name=%s" % card.get("name", ""))
        if "scope" not in card:
            raise ValueError("catalog_expect.json's entry for PSN %s has no scope; a card's scope is never defaulted" % psn)
        print("scope=%s" % card["scope"])
        print("scope_reason=%s" % card.get("scope_reason", ""))
        for key in ("no_cmd6", "counterfeit", "dummy_crc", "never_format", "conditional"):
            print("%s=%d" % (key, 1 if flags.get(key) else 0))
            print("%s_source=%s" % (key, card.get("flag_sources", {}).get(key, "")))
        print("hs_august=%s" % card.get("hs_august", ""))
        print("hs_august_asked=%d" % (1 if card.get("hs_august_asked", True) else 0))
        print("hs_class_expected=%s" % card.get("hs_class_expected", ""))
    for key, value in sorted(expect.get("meta", {}).get("clock_hz", {}).items()):
        print("clock_%s=%d" % (key, value))
    return 0


def cmd_psn_of(args):
    f = parse_log(args.log)
    if f.get("psn_invalid") is not None:
        print("psn_invalid=1")                  # a PSN that is not 8 hex digits is never padded into a serial number
        return 2
    if f.get("psn"):
        print(f["psn"])
    return 0


def cmd_facts(args):
    facts = facts_of(args.step, args.log)
    for key, value in facts.items():
        print("%s=%s" % (key, value))
    return 2 if facts.get("psn_invalid") else 0


def cmd_check_step(args):
    expect = load_expect(args.expect)
    found = check_step(args.step, norm_psn(args.psn), args.log, args.exit, expect, args.cold_log, args.census_log)
    for line in found:
        print(line)
    print("CHECKED: step %s findings %d" % (args.step, len(found)))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--write", action="store_true", help="also write DOCs/cards/CARD-STATE.md and CARD-STATE-NOTES.md "
                   "(refused unless the archive exists)")
    g.add_argument("--catalog-dir", default=CATALOG_DIR)
    g.add_argument("--cards-dir", default=CARDS_DIR)
    g.add_argument("--expect", default=EXPECT_PATH)
    g.add_argument("--august-state", default=None, help="the August CARD-STATE.md (default: the archive's, else DOCs/cards/)")
    g.add_argument("--notes-from-archive", action="store_true", help=argparse.SUPPRESS)
    e = sub.add_parser("expect-get")
    e.add_argument("psn")
    e.add_argument("--expect", default=EXPECT_PATH)
    p = sub.add_parser("psn-of")
    p.add_argument("log")
    fa = sub.add_parser("facts")
    fa.add_argument("--step", required=True)
    fa.add_argument("--log", required=True)
    c = sub.add_parser("check-step")
    c.add_argument("--psn", required=True)
    c.add_argument("--step", required=True)
    c.add_argument("--log", required=True)
    c.add_argument("--exit", type=int, required=True, help="run_test.sh's exit status for the step (required)")
    c.add_argument("--cold-log", default=None)
    c.add_argument("--census-log", default=None, help="the step 4 transcript, which step 5 is judged against")
    c.add_argument("--expect", default=EXPECT_PATH)
    fg = sub.add_parser("figures")
    fg.add_argument("transcripts", nargs="+", help="SD_performance_benchmark transcripts, one card and one clock each")
    fg.add_argument("--out", default=FIGURES_PATH)
    fg.add_argument("--sealed-md5", action="append", default=[], help="the sealed build's md5 as <MHz>=<md5>; repeat for each "
                    "clock (--write needs every clock; a bare md5 is accepted for a preview only)")
    fg.add_argument("--internal", action="store_true", help="read transcripts above 320 MHz (never written to the document)")
    fg.add_argument("--write", action="store_true", help="also replace the section 6 table of DOCs/SD-CARD-PERFORMANCE.md "
                    "(refused unless the archive exists)")
    fg.add_argument("--perf-doc", default=PERF_DOC)
    fg.add_argument("--cards-dir", default=CARDS_DIR)
    fg.add_argument("--expect", default=EXPECT_PATH, help="the expectation table every benchmarked card is held to")
    fg.add_argument("--drop-above-supported", action="store_true", help="with --write, drop (and name) a row of the old table "
                    "at a clock above 320 MHz that no transcript gives, instead of refusing")
    cr = sub.add_parser("cards-rows")
    cr.add_argument("transcripts", nargs="+", help="census transcripts, one card each")
    cr.add_argument("--out", default=CARDS_ROWS_PATH)
    cr.add_argument("--table", default=CARDS_TABLE_PATH, help="isp_rt_cards.spin2, read and never written")
    cr.add_argument("--expect", default=EXPECT_PATH)
    ip = sub.add_parser("identity-position")
    ip.add_argument("--position", type=int, required=True)
    ir = sub.add_parser("identity-record")
    ir.add_argument("--position", type=int, required=True, help="the card's place in the holder order, 1 to %d" % IDENTITY_POSITIONS)
    ir.add_argument("--log", required=True, help="the seating's census transcript")
    ir.add_argument("--exit", type=int, required=True, help="run_test.sh's exit status for the census (required)")
    ir.add_argument("--expect", default=EXPECT_PATH)
    ir.add_argument("--identity-dir", default=None, help="the identity pass's folder, read for a CID another position holds")
    isum = sub.add_parser("identity-summary")
    isum.add_argument("--identity-dir", default=IDENTITY_DIR)
    isum.add_argument("--expect", default=EXPECT_PATH)
    ireg = sub.add_parser("identity-registers")
    ireg.add_argument("--identity-dir", default=IDENTITY_DIR)
    ireg.add_argument("--out", default=None, help="write the section to this file instead of printing it")
    args = parser.parse_args(argv)
    handlers = {"cards-rows": cmd_cards_rows, "generate": cmd_generate, "expect-get": cmd_expect_get, "psn-of": cmd_psn_of, "facts": cmd_facts,
                "check-step": cmd_check_step, "figures": cmd_figures, "identity-position": cmd_identity_position,
                "identity-record": cmd_identity_record, "identity-summary": cmd_identity_summary,
                "identity-registers": cmd_identity_registers}
    try:
        return handlers[args.command](args)
    except Exception as exc:                     # every failure is reported, to both streams, and never swallowed
        message = "catalog_generate: %s: %s" % (type(exc).__name__, exc)
        print(message)
        print(message, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
