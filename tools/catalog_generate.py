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
              *-TRUNCATED line and that ends cleanly; a transcript that is not used is named (the state
              of the card then says why, e.g. "census failed: NOINIT"). Every output is built in a
              temporary directory and swapped in whole; a candidate row that is refused is counted in
              the exit status (2). It writes nothing under DOCs/ unless --write is given, and --write
              refuses unless the archive DOCs/cards/archive/catalog-2026-08-24/ holds every item plan
              section 2 lists (a copy of each document in DOCs/cards/ and the copy of
              SD-CARD-PERFORMANCE.md's per-card table), and while a census, load-arm or capacity CANARY
              exists for any card.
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
              lines in the table's own syntax, with the transcript line each value came from cited beside it; a
              value no line states is EXPECT_UNKNOWN / CLASS_UNKNOWN and is named on stdout ("UNKNOWN: ..."). The
              table is only read. It refuses, writing nothing and exiting 2: a transcript with no REG-CID, with two
              different CIDs or a PSN its CID does not carry, with a malformed REG-/capability field, a damaged CID
              (CRC-7), a truncated or BROKEN instrument; two transcripts of one card that disagree; and a CID already
              in the table whose stated values differ (every difference is reported).
  figures     the published performance figures (DOCs/SD-CARD-PERFORMANCE.md section 6: six KB/s
              columns and the weighted score) from SD_performance_benchmark transcripts, written to
              tools/logs/catalog/_generated/performance-figures.generated.md (or --out) and printed.
              Every number is computed from the transcript's CATALOG-CARD and CATALOG-ROW lines and
              none is typed. A transcript is refused, and nothing is written, when its card is
              missing (no CATALOG-CARD, a row before the card, or the benchmark's CATALOG-ROWS-WITHHELD),
              when it holds two cards, when a published column has no row or more than one run, when a
              row's kbps is not its bytes * 1000 // avg_us, when a row is not the standard arm, when
              END_SESSION is missing, when it carries an ERROR:, VERIFY MISMATCH, read-back FAILED,
              CONFIRMED WRITE CORRUPTION, speed dropped, STACK GUARD, HANG SIGNATURE or Timeout line,
              when a published column has a CRC retry or mismatch (a column measured with crc_val=0 is
              marked n/a), when its system clock is above 320 MHz (unless --internal, which never
              writes), when run_test.sh's BUILD line (read at the start of a raw line, as the shell
              reads it) is missing, has a clock other than the card line's sysclk, or defines anything
              but a SD_TEST_CLK_ symbol, when the transcripts come from two drivers or repeat a card at one
              clock, and when their stamped binary md5s (run_test.sh's "[SYSTEM] run_test.sh BINARY md5="
              line, at the start of a raw line) are not one build per clock, two clocks share a build, or,
              with --sealed-md5 <MHz>=<md5>, not that clock's sealed build. It writes nothing under DOCs/
              unless --write is given, which needs a --sealed-md5 for every clock, every (card, clock) of
              the table it replaces, and a count claim in the document that matches; it replaces the
              section 6 caption and ranking table (the Rank and designator columns kept, the rank
              averaged across the clocks) between the figures markers, and is refused, as generate --write
              is, unless the archive DOCs/cards/archive/catalog-2026-08-24/ is complete.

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

_TS = re.compile(r"^\[\d{4}-\d\d-\d\dT[\d:.]+\]\s?")
_COG = re.compile(r"^\.?Cog[0-7]\s+")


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
    else (a cut one, a word) is left out, never read as 0."""
    return {k: int(v) for k, v in kv(line).items() if _DECIMAL.fullmatch(v)}


def dec(text, default=None):
    """int(text) when text is a decimal number (a P2 program's '_' grouping removed), else default."""
    if text is None:
        return default
    text = str(text).replace("_", "")
    return int(text) if _DECIMAL.fullmatch(text) else default


def reg_bytes(text):
    return [int(tok[1:], 16) for tok in re.findall(r"\$[0-9A-Fa-f]{2}", text)]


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


def card_class(ocr, csd):
    """SDSC, SDHC or SDXC: the OCR's CCS bit, then capacity (SDHC to 32 GB), as SD_card_identify decides. The CCS bit is
    valid only once the card's power-up routine is finished (OCR bit 31, Table 5-1); with that bit clear the class is
    unknown."""
    if ocr is not None:
        if not ocr["powerup_done"]:
            return "unknown"
        if not ocr["ccs"]:
            return "SDSC"
    elif csd is not None and csd["structure"] == 0:
        return "SDSC"
    if csd is None or csd.get("capacity_mb") is None:
        return "unknown"
    return "SDXC" if csd["capacity_mb"] > 32768 else "SDHC"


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
    ("verify_reached", "[do_attempt_high_speed] SPI set to 50 MHz, verifying"),
    ("verify_failed", "[do_attempt_high_speed] Verify read FAILED at 50 MHz"),
    ("mismatch", "[do_attempt_high_speed] VERIFICATION FAILED"),
    ("verified", "[do_attempt_high_speed] VERIFIED - 50 MHz high-speed mode ACTIVE"),
)
# Where a failed attempt stopped, from the evidence: 1 the card was not asked or declined, 2 the baseline read
# failed, 3 the switch failed, 4 the card switched and the verify read or comparison failed.
_HS_STAGE_OF = {"not_offered": 1, "undetermined": 1, "baseline_failed": 2, "switch_failed": 3, "verify_failed": 4,
                "mismatch": 4}
# The census's crc_hs retries/mismatches on every card that switched and failed our verify read in August.
D1_CRC_HS = "2/3"


def psn_text(raw):
    """(valid, text) of a printed PSN: '$' and '_' stripped; valid only when what is left is exactly 8 hex digits.
    An invalid value is reported by the caller, never taken as a serial number."""
    t = raw.strip().replace("_", "").lstrip("$")
    return bool(re.fullmatch(r"[0-9A-Fa-f]{8}", t)), t.upper().rjust(8, "0")


def parse_log(path):
    """Everything a CATALOG transcript can tell, from any one instrument. Missing things are absent."""
    lines = read_lines(path)
    f = {"path": path, "lines": lines, "regs": {}, "rows": [], "answers": False, "hs_evidence": {}}
    hs_stage = 0
    for line in lines:
        m = re.match(r"^REG-([A-Z0-9-]+):\s*(.*)$", line)
        if m:
            name, rest = m.group(1), m.group(2)
            if name == "CRC7":
                f["reg_crc7"] = ints(rest)
            else:
                f["regs"][name] = reg_bytes(rest)
            continue
        m = re.match(r"^CLOCK:\s*([0-9_]+)", line)
        if m:
            f["clock_hz"] = num(m.group(1))
            continue
        if line.startswith("CATALOG-CARD:"):
            card = kv(line)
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
                f["capability"] = row
            elif row.get("op") == "probe":
                f["probe"] = row
            continue
        for name, text in _HS_EVIDENCE:
            if text in line:
                f["hs_evidence"][name] = True
                hs_stage = max(hs_stage, _HS_STAGE_OF.get(name, 0))
        if line.startswith("HS-LOAD:"):
            body = line[len("HS-LOAD:"):].strip()
            word = body.split(" ", 1)[0]
            entry = ints(body)
            f.setdefault("load_lines", []).append(body)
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
            elif word == "progress":
                pass                                  # keeps the log growing for the runner's silence watchdog; no verdict
            elif word == "retries":
                f["load_retries"] = entry
            elif word == "default_reread":
                f["load_default_reread"] = entry
            elif "phase" in kv(body):
                f.setdefault("load_phases", []).append(
                    {k: (int(v) if _DECIMAL.fullmatch(v) else v) for k, v in kv(body).items()})
            elif word == "closed":
                f["load_closed"] = entry
        elif line.startswith("CAPACITY:"):
            cap = kv(line)
            claimed, verified = dec(cap.get("claimed")), dec(cap.get("verified-to"))
            if claimed is None or verified is None:
                f["capacity"] = {}
            else:
                f["capacity"] = {"claimed": claimed, "verified_to": verified, "wrap": cap.get("wrap"),
                                 "non_pow2_wrap": cap.get("non_pow2_wrap"), "stopped": cap.get("stopped")}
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
        elif line.startswith("READS-FAILED:"):
            f["reads_failed_names"] = line.split(":", 1)[1].split()
        elif line.startswith("HS-VERIFY-SECTOR:"):
            f["hs_verify_sector"] = ints(line)
        elif re.match(r"^(CID|SCR|CSD|SDSTAT|CMD6|OCR)-READ:", line):    # a register read that failed: no REG- line follows
            f.setdefault("read_failed", {})[line.split("-", 1)[0]] = ints(line).get("status", -1)
        elif re.match(r"^[A-Z][A-Z0-9-]*-TRUNCATED\b", line):      # CENSUS-TRUNCATED, HS-LOAD-TRUNCATED, CAP-TRUNCATED
            f["truncated"] = True
        m = re.match(r"^C1: (\S+) ([0-9_]+)MB SN:\$([0-9A-Fa-f_]+)\s+probe miso=(\d) resp=(\d) flush=([0-9_]+)", line)
        if m:
            f["c1"] = {"pnm": m.group(1), "mb": num(m.group(2)), "sn": num("$" + m.group(3)),
                       "miso": int(m.group(4)), "resp": int(m.group(5)), "flush": num(m.group(6))}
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
        m = re.match(r"^recovery: state ([0-9_]+) runs ([0-9_]+) rung reached ([0-9_]+) recovered at ([0-9_]+) "
                     r"in ([0-9_]+) ms, L2 saw ([0-9_]+), L5 ([0-9_]+)", line)
        if m:
            f["recovery"] = {"state": num(m.group(1)), "runs": num(m.group(2)), "reached": num(m.group(3)),
                             "recovered": num(m.group(4)), "ms": num(m.group(5)), "line": line}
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
        m = re.search(r"clkfreq=([0-9_]+)", line)
        if m and "clock_hz" not in f:
            f["clock_hz"] = num(m.group(1))
        if "[SYSTEM] Timeout expired" in line or "run_test.sh HANG SIGNATURE" in line or "run_test.sh SILENCE STOP" in line:
            f["hang"] = line
        if re.search(r"HANG SIGNATURE: ", line):
            f["hang"] = line
        if line == "END_SESSION":
            f["end_session"] = True
    f["hs_stage"] = hs_stage
    # An identify that prints IDENTIFY-RESULT says in it whether the card answered; an L1 line alone is not that.
    result = f.get("identify_result")
    if result is not None and result.get("answers") != 1:
        f["answers"] = False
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


def suite_facts(f):
    """Failed tests (number, title), NOT RUN count and the totals line of a suite transcript."""
    cur = None
    failed = []
    seen = set()
    markers = []
    marker_tests = []
    not_run = 0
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
        m = re.match(r"^\* ([0-9_]+) Tests - Pass: ([0-9_]+), Fail: ([0-9_]+)", line)
        if m:
            totals = (num(m.group(1)), num(m.group(2)), num(m.group(3)))
        if any(p.search(line) for p in _FAIL_PATTERNS):
            markers.append(line)
            marker_tests.append((line, cur[0] if cur else None))
    return {"failed": failed, "not_run": not_run, "totals": totals, "markers": markers, "marker_tests": marker_tests}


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


def scr_spec(census):
    """SD_SPEC of the census's SCR, or None when the SCR is absent, short or all zero (an all-zero SCR is a failed
    read, not SD_SPEC 0)."""
    scr = census.get("regs", {}).get("SCR")
    if scr and len(scr) == 8 and any(scr):
        return bits(scr, 59, 56)
    return None


def hs_vocab(c):
    """The HS vocabulary from a census transcript: yes, decline, no-cmd6 (SD_SPEC 0, never asked), not-asked (the
    census says the driver did not ask), stageN, err, disagree (hs_ok and hs_active differ).
    ("pre-2.0" is August's label, kept only where an archived August row is quoted.)"""
    cap = c.get("capability")
    if not cap:
        return None
    hs_ok, hs_err, active = cap_int(cap, "hs_ok"), cap_int(cap, "hs_err"), cap_int(cap, "hs_active")
    if hs_ok is None or hs_err is None:
        return None
    if active is not None and active != hs_ok:
        return "disagree"
    if hs_ok == 1:
        return "yes"
    if hs_err != 0:
        return "stage%d" % c["hs_stage"] if c.get("hs_stage") else "err%d" % hs_err
    if cap_int(cap, "hs_asked") == 0:
        return "not-asked"
    if scr_spec(c) == 0:
        return "no-cmd6"
    return "decline"


LOAD_PHASES = ("single_write", "multi_write", "single_read", "multi_read", "xmulti_read", "xsingle_read")
LOAD_DEFAULT_HZ = 25_000_000          # the rate the arm hands the card back at (SD_hs_load_arm DEFAULT_HZ)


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
        if ph.get("errors", 0) > 0 or ph.get("mismatch_sectors", 0) > 0:
            failures.append("phase %s: errors=%s first_err=%s mismatch_sectors=%s"
                            % (ph.get("phase"), ph.get("errors", 0), ph.get("first_err"), ph.get("mismatch_sectors", 0)))
    if summary and (summary.get("mismatch_sectors", 0) > 0 or summary.get("mismatch_bytes", 0) > 0):
        failures.append("summary: mismatch_sectors=%s mismatch_bytes=%s"
                        % (summary.get("mismatch_sectors", 0), summary.get("mismatch_bytes", 0)))
    retries = load.get("load_retries")
    if retries is not None:
        for key, value in sorted(retries.items()):
            if value != 0:
                failures.append("the driver retried: %s=%d" % (key, value))
    for value in load.get("load_kv", {}).get("clock_dropped", []):
        if value != 0:
            failures.append("the clock dropped out of high speed (clock_dropped=%d)" % value)
    reread = load.get("load_default_reread")
    if reread is not None and (reread.get("mismatch_sectors", 0) > 0 or reread.get("errors", 0) > 0):
        failures.append("the default-rate re-read differs from what was written or failed (mismatch_sectors=%d errors=%d): "
                        "the write side" % (reread.get("mismatch_sectors", 0), reread.get("errors", 0)))
    known = load.get("load_known_answer")
    if known is not None and known.get("mismatch_bytes", 0) > 0:
        failures.append("the known-answer window came back wrong through the card path (mismatch_bytes=%d)" % known["mismatch_bytes"])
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
            if summary.get(key, 0) <= 0:
                unproven.append("summary %s=%s: nothing was moved or compared" % (key, summary.get(key, "absent")))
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
    if clock is None or "clock_dropped" not in clock or any("clock_dropped" not in ph for ph in phases):
        unproven.append("clock_dropped is not reported on the clock line and on every phase")
    for ph in phases:
        if "skipped" in ph:
            unproven.append("phase %s did not run (skipped=%s)" % (ph.get("phase"), ph["skipped"]))
    if known is None or "mismatch_bytes" not in known:
        unproven.append("no known_answer line: no known answer crossed the card path")
    prefill = load.get("load_prefill")
    if prefill is None or "expected_match" not in prefill:
        unproven.append("no prefill line: nothing shows the region did not already hold the expected patterns")
    elif prefill["expected_match"] != 0 or prefill.get("errors", 0) != 0:
        unproven.append("prefill expected_match=%d errors=%d: sectors already held the expected pattern, or the pre-fill failed; "
                        "a dropped write could read back as good" % (prefill["expected_match"], prefill.get("errors", 0)))
    if load.get("card_refused"):
        unproven.append("the arm refused the card (CARD-REFUSED: reason=%s)" % load["card_refused"])
    if reread is None or "mismatch_sectors" not in reread:
        unproven.append("no default_reread line")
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
        verify = census.get("hs_verify_sector")
        if verify is not None and verify.get("distinct_bytes", 2) <= 1:
            return "unclassified", ("negotiated, but the verify read compared a sector of %d distinct byte value(s): a dead "
                                    "link reads the same" % verify["distinct_bytes"])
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
            return "unclassified", "the SCR is absent or all zero: whether the card was asked is not known"
        if cap_int(cap, "hs_asked") != 1:
            return "unclassified", "the census does not say the driver asked (no hs_asked=1): a decline is not shown"
        return "declines cleanly", "asked, the card said no, ERROR() 0"
    if not traced:
        return "unclassified", "high-speed error %d and the census was built without SD_DBG_HSPEED: the stage is not traced" % hs_err
    if evidence.get("switch_failed"):
        return "claims and fails", "claims high speed and could not switch (stage 3, error %d)" % hs_err
    if evidence.get("verify_failed") or evidence.get("mismatch"):
        crc_hs = census.get("probe", {}).get("crc_hs")
        if crc_hs == D1_CRC_HS:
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
    "3d": "raw_sector", "3e": "mount", "4": "census", "5": "high-speed load arm", "6": "error_injection",
    "6b": "capacity check", "7": "closing identify",
}
IDENTIFY_STEPS = ("1", "7")
SUITE_STEPS = ("3a", "3b", "3c", "3d", "3e", "6")
INSTRUMENT_STEPS = ("4", "5", "6b")
CLOCK_EXPECT = {"1": "identify", "7": "identify", "4": "census", "5": "hs_load"}

# The only tests a card that sends a dummy data CRC may fail without it being the card's or the driver's fault: the ones
# whose premise is a real data CRC. Exact titles, by step, as the suites' utils.startTest() literals give them
# (test_catalog_generate.py holds each to its source file). Step 3a, the CRC suite, classifies the card's data-CRC kind
# itself and sets nothing aside. A title that is not listed is a CANARY, so a retitled test is never excused by accident.
DATA_CRC_SET_ASIDE = {
    "3b": (
        "Register reads report E_CRC_ERROR, with E_CRC_ERROR in ERROR(), when every attempt's CRC is corrupt, and a clean read follows",
        "Register reads recover from one corrupt CRC and return the register a clean read does",
        "Register reads report E_CRC_ERROR, with E_CRC_ERROR in ERROR(), after every attempt when the received CRC is forced to $0001, $FFFE or $8000",
        "Register reads accept a received CRC forced to the placeholders $0000 and $FFFF, and return the bytes a clean read returns",
    ),
    "3e": (
        "Probe CRC mismatch does not leave sector 0 cached",
        "On a card with a real data CRC, that mount succeeds: sector 0 was re-read from the card",
    ),
}
DATA_CRC_SUITE_SOURCES = {"3b": "SD_RT_register_tests.spin2", "3e": "SD_RT_mount_tests.spin2"}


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
    if sd_spec is not None:                          # an all-zero SCR is a failed read, not SD_SPEC 0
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
    if expect_card and expect_card.get("flags", {}).get("dummy_crc"):
        return True
    if cold is not None and cold.get("warnings") is not None and cold["warnings"] & 0x04:
        return True
    return False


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
    want_key = CLOCK_EXPECT.get(step)
    want_clock = meta.get("clock_hz", {}).get(want_key) if want_key else None
    if want_clock is not None:
        got = f.get("clock_hz")
        if got is None:
            if step in INSTRUMENT_STEPS:
                canary("the instrument printed no CLOCK line (expected %d Hz)" % want_clock)
        elif got != want_clock:
            canary("ran at %d Hz, the plan names %d Hz" % (got, want_clock))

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
        if f.get("truncated"):
            canary("a machine line hit the buffer cap (a *-TRUNCATED line): the transcript is incomplete")

    # --- identify steps ---------------------------------------------------------------------
    if step in IDENTIFY_STEPS:
        if not f.get("answers"):
            reason = "initCardOnly() error %d" % f["init_error"] if "init_error" in f else "no L1 line"
            canary("the card did not answer the identify (%s)" % reason)
        else:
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
        rec = f.get("recovery")
        if rec is not None and rec["runs"] != 0:
            canary("recovery ladder ran %d time(s), rung %d reached, recovered at rung %d in %d ms (expected runs 0)"
                   % (rec["runs"], rec["reached"], rec["recovered"], rec["ms"]))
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
        dummy = _dummy_crc(card, cold) and step != "3a"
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
            if failed_n != len(s["failed"]):
                canary("the totals line says %d test(s) failed and the desk scan found %d failed test line(s)" % (failed_n, len(s["failed"])))
            if passed + failed_n != count and passed + failed_n + s["not_run"] != count:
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
        verdict, failures, unproven = load_judgement(f)
        if verdict is False:
            for ph in f.get("load_phases", []):
                if ph.get("errors", 0) or ph.get("mismatch_sectors", 0):
                    canary("load arm phase %s: errors=%d first_err=%s mismatch_sectors=%d (switches but misbehaves)"
                           % (ph.get("phase"), ph.get("errors", 0), ph.get("first_err"), ph.get("mismatch_sectors", 0)))
            sm = f.get("load_summary", {})
            if sm.get("mismatch_sectors", 0) or sm.get("mismatch_bytes", 0):
                canary("load arm summary: mismatch_sectors=%d mismatch_bytes=%d (switches but misbehaves)"
                       % (sm.get("mismatch_sectors", 0), sm.get("mismatch_bytes", 0)))
            for why in failures:
                if not why.startswith(("phase ", "summary:")):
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
        _check_capacity(canary, lines, f, psn)
    return lines


def _check_capacity(canary, lines, f, psn):
    """The capacity check's findings. A claimed capacity is verified only when the wrap answer is yes or no, every probe
    held, nothing failed and the last probe held; a power-of-two-only proof is said to be unproven."""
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
    if cap.get("stopped") not in (None, "none"):
        canary("the capacity check stopped at its error limit (stopped=%s): verified-to=%d is a lower bound"
               % (cap["stopped"], cap["verified_to"]))
    held = cap.get("held") if isinstance(cap.get("held"), int) else f.get("cap_summary", {}).get("held")
    total = next((cap[k] for k in ("probes", "total") if isinstance(cap.get(k), int)), f.get("cap_plan", {}).get("probes"))
    if held is None or total is None:
        canary("the number of probes that held cannot be judged (no held= on CAPACITY or CAP-SUMMARY, no probes= on CAP-PLAN)")
    elif held < total:
        canary("only %d of %d probes held their pattern: verified-to=%d hides the sectors that did not" % (held, total, cap["verified_to"]))
    if cap.get("first_fail_lba") not in (None, -1, "-1", "none"):
        canary("a probe failed: first_fail_lba=%s" % cap["first_fail_lba"])
    proof = cap.get("proof")
    if proof == "pow2-only":
        canary("capacity UNPROVEN: proof=pow2-only, only a wrap at a power-of-two size was looked for")
    elif not (isinstance(proof, str) and re.fullmatch(r"lattice-[0-9]+", proof)):
        canary("the CAPACITY line's proof=%s is neither lattice-<stride> nor pow2-only" % (proof if proof is not None else "absent"))
    rb = f.get("cap_readback")
    if rb is None:
        canary("no CAP-READBACK line: the second read-back of the probes did not report")
    else:
        if rb.get("lost_between", 0) > 0:
            canary("%d probe(s) held on the first read-back and were lost by the second (lost_between): the card did not keep them"
                   % rb["lost_between"])
        if rb.get("gap_mismatch_sectors", 0) > 0 or rb.get("gap_errors", 0) > 0:
            canary("the gap read-back found gap_mismatch_sectors=%d gap_errors=%d" % (rb.get("gap_mismatch_sectors", 0), rb.get("gap_errors", 0)))
        if rb.get("gap_skipped", 0) > 0:
            lines.append("NOTE: %s step 6b: the gap read-back skipped %d sector(s)" % (psn, rb["gap_skipped"]))
    pre = f.get("cap_prefill")
    if pre is None:
        canary("no CAP-PREFILL line: nothing shows the probe sectors did not already hold the expected patterns")
    elif pre.get("expected_match", 0) > 0:
        canary("CAP-PREFILL expected_match=%d: sectors already held the pattern a write would leave, so a dropped write reads as held"
               % pre["expected_match"])
    sc = f.get("cap_selfcheck")
    if sc is None:
        canary("no CAP-SELFCHECK line")
    elif sc.get("known_answer") != "pass":
        canary("CAP-SELFCHECK known_answer=%s: no known answer crossed the card path" % sc.get("known_answer"))
    closed = f.get("cap_closed")
    if closed is not None and closed.get("stop", 0) < 0:
        canary("CAP-CLOSED stop=%d: the card was not handed back cleanly" % closed["stop"])
    lines.append("NOTE: %s step 6b: wrap=%s means only that no power-of-two wrap was found; a wrap at another size "
                 "was not tested (non_pow2_wrap=%s)" % (psn, cap.get("wrap"), cap.get("non_pow2_wrap") or "not-tested"))


def _check_identify_instrument(canary, f):
    """What an answering identify says about itself: its self-check, a truncated line, the register CRC7s, the
    manufacturer ID read twice, and the CRC mode stop() handed the card back in."""
    verdict = f.get("instrument")
    if verdict is None:
        canary("no 'instrument ok' line: the identify's self-check did not run to its end")
    elif verdict != "ok":
        canary("instrument %s" % verdict)
    if f.get("truncated"):
        canary("a machine line hit the buffer cap (a *-TRUNCATED line): the transcript is incomplete")
    if f.get("id_read", {}).get("mid_match") == 0:
        canary("the CID read here carries a different manufacturer ID from the one init read")
    if f.get("reg_crc7", {}).get("cid") == 0 or f.get("reg_crc7", {}).get("csd") == 0:
        canary("a register's own CRC7 does not match the bytes read (REG-CRC7 %s)"
               % " ".join("%s=%d" % kvp for kvp in f["reg_crc7"].items()))
    stop = f.get("stop")
    if stop is not None and (stop.get("status") != 0 or stop.get("crc_on_after_stop") == 1):
        canary("stop() handed the card back badly: status %s, command CRC checking still on %s"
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


def _check_census(canary, f, psn, card, ident, cold):
    cap = f.get("capability")
    flags = (card or {}).get("flags", {})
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
    verify = f.get("hs_verify_sector")
    if cap_int(cap, "hs_ok") == 1 and verify is not None and verify.get("distinct_bytes", 2) <= 1:
        canary("hs_ok=1 over a verify sector of %d distinct byte value(s) (HS-VERIFY-SECTOR): a dead link reads the same"
               % verify["distinct_bytes"])
    cls, why = classify_hs(f, None, card)
    expected = (card or {}).get("hs_august")
    got = hs_vocab(f)
    # August's "pre-2.0" label marks a card the August driver never asked (SD_SPEC 1 asdfg class): no baseline,
    # so the class itself raises no CANARY; the result is only recorded.
    if (card or {}).get("hs_august_asked", True) is False:
        expected = None
    if expected and expected != "none" and got and got != expected:
        canary("high-speed result is %s, the August census had %s (%s)" % (got, expected, why))
    for key in ("hs_ok", "hs_err", "hs_active"):
        if cap_int(cap, key) is None:
            canary("the capability row's %s=%s is absent or not a number" % (key, cap.get(key, "absent")))
    if cap_int(cap, "hs_active") != cap_int(cap, "hs_ok"):
        canary("hs_ok=%s but hs_active=%s" % (cap.get("hs_ok"), cap.get("hs_active")))
    if ident:
        if ident.get("warnings") is not None and cap_int(cap, "warnings") != ident["warnings"]:
            canary("warnings %s, the August row has $%02X" % (
                "$%02X" % cap_int(cap, "warnings") if cap_int(cap, "warnings") is not None else "absent", ident["warnings"]))
        if ident.get("caps_cmd23") is not None and cap_int(cap, "caps") is not None:
            got_cmd23 = 1 if cap_int(cap, "caps") & 0x02 else 0
            if got_cmd23 != ident["caps_cmd23"]:
                canary("the CMD23 capability bit is %d, the August row has %d" % (got_cmd23, ident["caps_cmd23"]))
    probe = f.get("probe", {})
    if probe.get("crc_std") not in (None, "0/0") and not flags.get("dummy_crc"):
        canary("CRC retries/mismatches at default speed: crc_std=%s" % probe["crc_std"])
    if probe.get("crc_hs") not in (None, "0/0") and cls != "pending D1":
        canary("CRC retries/mismatches in the high-speed attempt: crc_hs=%s" % probe["crc_hs"])
    if probe.get("crc_post") not in (None, "0/0") and not flags.get("dummy_crc"):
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
    crc7s = f.get("reg_crc7", {})
    if crc7s.get("cid") == 0 and not flags.get("counterfeit"):
        canary("the CID's own CRC7 does not match its bytes")
    if crc7s.get("csd") == 0 and not flags.get("counterfeit"):
        canary("the CSD's own CRC7 does not match its bytes")
    decoded = decode_regs(f)
    drv = f.get("card_drv")
    if f.get("card_drv_unknown") or (drv is not None and drv.get("csd_parsed") == 0):
        canary("CARD-DRV reports the driver parsed no CSD (csd_parsed=0): its sector count, clock and timeout are defaults")
    elif drv and "csd" in decoded and decoded["csd"].get("capacity_sectors") is not None and "sectors" in drv:
        if drv["sectors"] != decoded["csd"]["capacity_sectors"]:
            canary("the driver's sector count %d differs from the CSD decode %d"
                   % (drv["sectors"], decoded["csd"]["capacity_sectors"]))
    if not (f["regs"].get("SDSTAT-LO") and f["regs"].get("SDSTAT-HI")):
        canary("no SD Status (ACMD13) was captured")
    flush = None
    if "probe" in f:
        flush = cap_int(f["probe"], "flush_extra")
    a_flush = (card or {}).get("august", {}).get("flush")
    if flush is not None and a_flush is not None and (flush >= 65536) != (a_flush >= 65536):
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


def transcript_unfit(f, psn, require_end=True):
    """Why a parsed transcript cannot be this card's evidence, or None: it names another PSN or CID, its instrument did not
    say ok, it hit a buffer cap, it hung, or it was cut short."""
    claims = [("PSN", f.get("psn")), ("instrument PSN", f.get("instrument_psn"))]
    cid = f["regs"].get("CID")
    if cid and len(cid) == 16:
        claims.append(("REG-CID PSN", decode_cid(cid)["psn_hex"]))
    for label, value in claims:
        if value is not None and value != psn:
            return "its %s is %s and the folder is %s" % (label, value, psn)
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


def canary_lines(card_dir):
    path = os.path.join(card_dir, "CANARY")
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8") as handle:
        return [line.rstrip("\n") for line in handle if line.strip()]


PARTIAL_VISIT_DIRS = {"_census-only": "census-only", "_step1-only": "step1-only"}


def visit_kind(card_dir):
    """'full' for a folder directly under the catalog (a seating), 'census-only' or 'step1-only' for a visit folder under
    _census-only/ or _step1-only/."""
    return PARTIAL_VISIT_DIRS.get(os.path.basename(os.path.dirname(os.path.normpath(card_dir))), "full")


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
        why = transcript_unfit(f, psn)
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
    summary = {
        "psn": psn,
        "name": (card_expect or {}).get("name") or "(record owed)",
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
        "capacity": (parsed["capacity"] or {}).get("capacity"),
        "canaries": canary_lines(card_dir),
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


def parse_notes(path):
    rows = []
    if not os.path.isfile(path):
        return rows
    with open(path, "r", encoding="utf-8") as handle:
        note_lines = handle.read().splitlines()
    for line in note_lines:
        if line.startswith("| `$"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows.append({"psn": cells[0].strip("`$").upper(), "line": line.rstrip("\n"), "cells": cells})
    return rows


# ---------------------------------------------------------------------------------------------
# Writing the catalog
# ---------------------------------------------------------------------------------------------


def hs_cell(vocab):
    if vocab == "yes":
        return "**yes**"
    if vocab and vocab.startswith("stage"):
        return "**%s**" % vocab
    if vocab and vocab.startswith("err"):
        return "**-7 ?**"
    return vocab or "?"


def silicon_key(dec, census):
    cid = dec.get("cid")
    if not cid:
        return "?"
    return "$%02X_%s_%s" % (cid["mid"], cid["pnm"].rstrip(), cid["prv"])


def state_row(summary):
    census = summary["census"]
    dec = summary["decoded"]
    cap = census.get("capability", {})
    probe = census.get("probe", {})
    flush = cap_int(probe, "flush_extra")
    cid = dec.get("cid")
    mdt = "%d/%d" % (cid["year"], cid["month"]) if cid else "?"
    wp = "%s/%s" % (cap.get("perm_wp", "?"), cap.get("tmp_wp", "?"))
    warn, caps = cap_int(cap, "warnings"), cap_int(cap, "caps")
    wc = "%s/%s" % ("$%02X" % warn if warn is not None else "?", "$%02X" % caps if caps is not None else "?")
    load = {True: "clean", False: "FAILED", None: "-"}[summary["load_clean"]]
    key = "`%s`" % silicon_key(dec, census)
    if cid and (not cid["crc7_ok"] or cid["end_bit"] != 1):
        key += " (CID CRC-7 bad)"
    name = summary["name"]
    if summary.get("provenance", "full") != "full":
        name += " (%s visit %s)" % (summary["provenance"], summary["visit"])
    return "| %s | %s | `$%s` | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
        name, key, summary["psn"], mdt, hs_cell(summary["hs_vocab"]),
        cap.get("hs_err", "?"), "?" if flush is None else ("**65536+**" if flush >= 65536 else flush), wp, wc,
        probe.get("crc_std", "?"), probe.get("crc_hs", "?"), summary["hs_class"], load)


def decoded_row(summary):
    dec = summary["decoded"]
    csd, scr, ocr, sd = dec.get("csd"), dec.get("scr"), dec.get("ocr"), dec.get("sdstat")
    cells = [summary["name"], "`$%s`" % summary["psn"]]
    cells.append("v%s %d MB%s" % (csd["version"], csd["capacity_mb"], "" if csd["crc7_ok"] else " (CSD CRC7 bad)")
                 if csd and csd.get("capacity_mb") is not None else "?")
    cells.append("%s Hz" % csd["tran_speed_hz"] if csd else "?")
    klass = "%s %s" % (card_class(ocr, csd), "CCS" if ocr and ocr["ccs"] else "no CCS") if ocr or csd else "?"
    cap = summary.get("capacity") or {}
    if cap.get("proof") == "pow2-only":
        klass += "; capacity UNPROVEN (power-of-two wrap check only)"
    cells.append(klass)
    cells.append("SD %s (SPEC=%d)" % (scr["spec_version"], scr["sd_spec"]) if scr else "?")
    cells.append(", ".join(scr["cmd_support_names"]) or "none" if scr else "?")
    cells.append("sec %d, bus $%X" % (scr["sd_security"], scr["sd_bus_widths"]) if scr else "?")
    cells.append("$%08X S18A=%d" % (ocr["value"], ocr["s18a"]) if ocr else "?")
    cells.append("C%s U%d V%d AU %s" % (sd["speed_class"], sd["uhs_speed_grade"], sd["video_speed_class"], sd["au_size"])
                 if sd else "?")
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
    tallies = {"yes": 0, "decline": 0, "pre": 0, "stage4": 0, "other": 0, "sat": 0}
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
        if (cap_int(s["census"].get("probe", {}), "flush_extra") or 0) >= 65536:
            tallies["sat"] += 1
    out = []
    out.append("# Card State — what we know about every card\n")
    out.append("**Generated** from `tools/logs/catalog/*/` by `tools/catalog_generate.py`. **Do not hand-edit.**\n")
    out.append("**Driver %s · %d cards regenerated in the catalog pass · every figure from one seating per card.**\n"
               % (" / ".join("`v%s`" % d for d in sorted(drivers)) or "`unknown`", n))
    out.append("> *** A row here comes from its own seating's census transcript and from nothing else. *** A card with no new\n"
               "> transcript is not in this table: its August row is kept, marked with the driver it was taken on, in the\n"
               "> status notes at the end of this file.\n")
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
    out.append("| Recovery flush **saturated** (≥65_536) | %d |\n" % tallies["sat"])
    out.append("## Every card\n")
    out.append("`HS` keeps the August vocabulary (yes · decline · no-cmd6 · stageN; August's pre-2.0 label survives only in quoted archived rows). `class` is the catalog pass's own "
               "(plan section 4.2); `load` is the high-speed load arm's verdict, `-` when it did not run.\n")
    out.append("| Card | Silicon key | PSN | MDT | HS | err | flush | WP p/t | warn/caps | CRC std | CRC hs | class | load |")
    out.append("|---|---|---|---|---|---:|---|---|---|---|---|---|---|")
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
        out.append("### `$%s` — %s\n" % (s["psn"], s["name"]))
        out.append("```")
        for name in sorted(regs):
            out.append("%s: %s" % (name, _bytes_line(regs[name])))
        out.append("```\n")
    out.append("## Status notes since the census\n")
    out.append("Generated into `DOCs/cards/CARD-STATE-NOTES.md` with this file; a card here at its August row was not re-run.\n")
    out.append(notes_text)
    return "\n".join(out) + "\n"


def build_notes(summaries, august, notes_rows, expect, partial=()):
    """The notes file: every hand-kept row whose card has no regenerated row, every card with a folder and no usable census
    named with its state, and every August card with no new transcript at its August row. A card with a regenerated row
    has no note row, whatever the old row said."""
    have = {s["psn"] for s in summaries}
    partial_by_psn = {s["psn"]: s for s in partial}
    out = ["| PSN | Silicon key | MDT | Status |", "|---|---|---|---|"]
    for row in notes_rows:
        if row["psn"] in have:
            continue                               # the census row now exists
        out.append(row["line"])
    seen = {r["psn"] for r in notes_rows}
    drv = august["driver"] if august else "?"
    log = august["log"] if august else "?"
    for psn in (august["order"] if august else []):
        if psn in have or psn in seen:
            continue
        cells = august["rows"][psn]["cells"]
        part = partial_by_psn.get(psn)
        why = ("A folder exists and its state is **%s**: no new transcript could be used. " % part["state"]) if part else "No new transcript. "
        status = ("**August row, not re-run.** Taken on driver `v%s` from `%s`, 2026-08-24. %sIt is "
                  "kept here and not in the regenerated table. %s: HS %s, err %s, flush %s, WP %s, warn/caps %s, "
                  "CRC std %s, CRC hs %s." % (drv, log, why, cells[0], cells[4], cells[5], cells[6], cells[7], cells[8],
                                              cells[9], cells[10]))
        card = expect.get("cards", {}).get(psn, {})
        if card.get("scope") in ("cannot-run", "retired"):
            status += " Scope: %s (%s)." % (card["scope"], card.get("scope_reason", ""))
        out.append("| `$%s` | %s | %s | %s |" % (psn, cells[1], cells[3], status))
    in_august = set(august["order"]) if august else set()
    for psn, part in sorted(partial_by_psn.items()):
        if psn in have or psn in seen or psn in in_august:
            continue
        out.append("| `$%s` | ? | ? | **%s.** A folder exists%s and no census row could be made from it%s. |"
                   % (psn, part["state"], ("" if part.get("provenance", "full") == "full"
                                           else " (a %s visit, %s, not a full seating)" % (part["provenance"], part["visit"])), ("; excluded: " + "; ".join("%s: %s" % kvp for kvp in sorted(part["excluded"].items())))
                      if part["excluded"] else ""))
    return "\n".join(out) + "\n"


def isp_rows(summaries, expect):
    """(text, refusals): the candidate rows of every censused card, built by build_rows() exactly as cards-rows builds them
    (the table's keys and values cross-checked, a card already in the table kept, two transcripts of one card compared).
    A transcript that is refused gets a comment saying why and no row, and is counted."""
    entries = [(s["census"]["path"], (s["cold"] or {}).get("path")) for s in summaries if s["census"]]
    result = build_rows(entries, expect, CARDS_TABLE_PATH, strict=False)    # the table is read: an unreadable one raises
    text = cards_rows_text(result["new"], result["count"])
    notes = ["' KEPT: PSN %s is already in the table with the same values; no row" % r["psn"] for r in result["kept"]]
    notes += ["' REFUSED, no row: %s: %s" % (os.path.basename(p), why) for p, why in result["refused"]]
    return text + "".join(line + "\n" for line in notes), len(result["refused"])


def canary_step(line):
    """The step id a CANARY line names ('CANARY: <psn> step 4: ...'), or None."""
    m = re.match(r"^CANARY: \S+ step (\S+?):", line)
    return m.group(1) if m else None


WRITE_BLOCKING_STEPS = ("4", "5", "6b")     # the census, the load arm and the capacity check: their findings are the catalog's


def _hs_canaries(summary):
    return [c for c in summary["canaries"] if canary_step(c) in WRITE_BLOCKING_STEPS]


def hs_doc(summaries, all_cards):
    by_class = {}
    for s in summaries:
        by_class.setdefault(s["hs_class"], []).append(s)
    out = ["# High-speed candidacy — catalog pass\n",
           "Generated by `tools/catalog_generate.py` from `tools/logs/catalog/*/`. The classes are the plan's section 4.2; "
           "this pass only finds candidates, and front 6 certifies them. A card with a census or load-arm CANARY is "
           "never a candidate.\n",
           "## Candidates (class **holds**)\n"]
    held = [s for s in by_class.get("holds", []) if not _hs_canaries(s)]
    for s in held:
        out.append("- %s `$%s`: %s" % (s["name"], s["psn"], s["hs_reason"]))
    if not held:
        out.append("- none")
    out.append("")
    disq = [s for s in by_class.get("holds", []) if _hs_canaries(s)]
    if disq:
        out.append("## Disqualified by a CANARY\n")
        for s in disq:
            out.append("- %s `$%s`: %s" % (s["name"], s["psn"], "; ".join(_hs_canaries(s))))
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
            s["name"], s["psn"], s["hs_class"], all_cards.get(s["psn"], {}).get("hs_august", "-"), s["hs_reason"], ab, bc))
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
        if scr and scr["sd_spec"] == 0 and any(s["census"]["regs"].get("SCR", [0]) if s["census"] else [0]):
            items.append("OBSERVED: SD_SPEC is 0 (Version 1.0x): the driver does not ask this card for CMD6")
        if scr and dec.get("ocr") and scr["cmd20"] == 0 and card_class(dec.get("ocr"), csd) == "SDXC" and \
                dec.get("sdstat") and (dec["sdstat"]["speed_class"] or dec["sdstat"]["uhs_speed_grade"]
                                       or dec["sdstat"]["video_speed_class"]):
            items.append("OBSERVED: SDXC card with a speed class and no CMD20 in SCR[32] (Table 5-23: mandatory for SDXC "
                         "when a speed class is supported)")
        if s["hs_class"] in ("switches but misbehaves", "claims and fails", "unclassified"):
            items.append("OBSERVED: high-speed class %s (%s)" % (s["hs_class"], s["hs_reason"]))
        cap = s.get("capacity")
        if cap:
            items.append("OBSERVED: capacity check claimed=%d verified-to=%d wrap=%s: wrap=no means only that no power-of-two "
                         "wrap was found; a wrap at another size was not tested (non_pow2_wrap=%s)%s"
                         % (cap["claimed"], cap["verified_to"], cap.get("wrap"), cap.get("non_pow2_wrap") or "not-tested",
                            "; capacity UNPROVEN (proof=pow2-only)" if cap.get("proof") == "pow2-only" else ""))
        for kind, why in sorted(s.get("excluded", {}).items()):
            items.append("OBSERVED: the %s transcript was not used: %s" % (kind, why))
        if not items:
            continue
        out.append("## %s `$%s`\n" % (s["name"], s["psn"]))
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
# print the rest.
_FIGURE_REFUSALS = ("ERROR:", "VERIFY MISMATCH", "read-back FAILED", "read-back ALSO failed", "CONFIRMED WRITE CORRUPTION",
                    "speed dropped", "STACK GUARD", "HANG SIGNATURE", "Timeout", "SILENCE STOP")
FIGURES_MAX_HZ = 320_000_000        # the formally supported system clock; above it only --internal reads a transcript
_CLOCK_DEFINE = re.compile(r"SD_TEST_CLK_[0-9]+")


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
    md5s, builds = set(), set()
    for raw in raw_lines(path):
        stamp = _BINARY_STAMP.match(raw)
        if stamp:
            md5s.add(stamp.group(1))
        build = _BUILD_STAMP.match(raw)
        if build:
            builds.add((int(build.group(1)), build.group(2)))
    for line in read_lines(path):
        if line.startswith("[SYSTEM] run_test.sh BINARY md5=") or line.startswith("[SYSTEM] run_test.sh BUILD "):
            continue
        for marker in _FIGURE_REFUSALS:
            if marker in line:
                raise FigureRefused("%s: the transcript carries %r (%s): a measurement that reports a fault is not published"
                                    % (name, marker, line[:100]))
        if line.startswith("CATALOG-ROWS-WITHHELD"):
            raise FigureRefused("%s: the card is missing: the benchmark could not identify it and withheld its rows" % name)
        if line.startswith("CATALOG-CARD:"):
            fields = kv(line)
            if fields.get("tool") != PERF_TOOL:
                raise FigureRefused("%s: a CATALOG-CARD of tool=%s, not the performance benchmark" % (name, fields.get("tool")))
            if card is not None:
                raise FigureRefused("%s: two CATALOG-CARD lines; one transcript is one card" % name)
            for key in ("drv", "mid", "pnm", "prv", "psn", "mdt", "sysclk", "spi_hz"):
                if key not in fields:
                    raise FigureRefused("%s: the CATALOG-CARD line has no %s=" % (name, key))
            card = fields
        elif line.startswith("CATALOG-ROW:"):
            fields = kv(line)
            if fields.get("instr") != "throughput":
                continue
            if card is None:
                raise FigureRefused("%s: the card is missing: a CATALOG-ROW comes before any CATALOG-CARD" % name)
            size = num(fields["bytes"])
            avg = num(fields["avg_us"])
            kbps = num(fields["kbps"])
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
            if num(fields["spi_hz"]) != num(card["spi_hz"]):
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
                            % (name, "no binary md5 is stamped" if not md5s else "binary md5s %s are stamped" % ", ".join(sorted(md5s))))
    if len(builds) != 1:
        raise FigureRefused("%s: %s; run_test.sh records the build it asked for" % (
            name, "no BUILD line (clock_hz, defines) is recorded" if not builds else "more than one BUILD line is recorded"))
    build_hz, defines = next(iter(builds))
    sysclk = dec(card["sysclk"])
    if sysclk is None:
        raise FigureRefused("%s: sysclk=%s is not a number" % (name, card["sysclk"]))
    if sysclk % 1_000_000 != 0:
        raise FigureRefused("%s: sysclk=%d is not a whole MHz" % (name, sysclk))
    if build_hz != sysclk:
        raise FigureRefused("%s: the build asked for %d Hz and the card line says sysclk=%d" % (name, build_hz, sysclk))
    bad_defines = [d for d in defines.split(",") if d and not _CLOCK_DEFINE.fullmatch(d)]
    if bad_defines or len([d for d in defines.split(",") if d]) > 1:
        raise FigureRefused("%s: the build was made with -D %s; a published figure is the plain build (at most one SD_TEST_CLK_ symbol)"
                            % (name, ",".join(d for d in defines.split(",") if d)))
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
    card_id = "%s_%s_%s_%s_%s%02d" % (card["mid"], card["pnm"], card["prv"], card["psn"].lstrip("$"), year, int(month))
    return {"card_id": card_id, "psn": psn, "drv": card["drv"], "mhz": sysclk // 1_000_000, "spi_hz": num(card["spi_hz"]),
            "figures": figures, "crc": crc, "crc_val": crc_val, "source": name, "md5": md5s.pop(), "defines": defines}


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
    """{psn: (rank, mean rank Fraction, mean score Fraction, [clocks])}: at each clock the cards are placed by exact score
    (a tie shares a place, the next place is skipped), a card's mean rank is the average of its places across the
    clocks it was measured at, and the published rank orders the cards by that mean (ties share it), then by mean score."""
    per_clock = {}
    for c in cards:
        per_clock.setdefault(c["mhz"], []).append(c)
    places = {}
    for mhz, group in per_clock.items():
        ordered = sorted(group, key=lambda c: -c["score_exact"])
        for c in group:
            places.setdefault(c["psn"], []).append(1 + sum(1 for o in ordered if o["score_exact"] > c["score_exact"]))
    scores = {}
    for c in cards:
        scores.setdefault(c["psn"], []).append(c["score_exact"])
    stats = {}
    for psn, p in places.items():
        stats[psn] = (Fraction(sum(p), len(p)), sum(scores[psn]) / len(scores[psn]))
    order = sorted(stats, key=lambda psn: (stats[psn][0], -stats[psn][1], psn))
    out = {}
    for i, psn in enumerate(order):
        tied = i > 0 and stats[order[i - 1]][0] == stats[psn][0]
        rank = out[order[i - 1]][0] if tied else i + 1
        out[psn] = (rank, stats[psn][0], stats[psn][1], sorted({c["mhz"] for c in cards if c["psn"] == psn}, reverse=True))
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
        out[c["psn"]] = c
    return out


def figures_doc(cards, old=None):
    """The caption and the published table: the document's own columns (Rank, Card / Designator, MHz, Score and the six
    KB/s columns), a card's name row then one designator row per clock, as DOCs/SD-CARD-PERFORMANCE.md section 6 lays
    them out, and under it the transcripts and the binary each clock was measured by. old is the table being replaced
    ({psn: card} from parse_ranking): a card in it keeps its name and its designator text."""
    old = old or {}
    ranks, order = rank_cards(cards)
    clocks = sorted({c["mhz"] for c in cards}, reverse=True)
    spis = sorted({c["spi_hz"] for c in cards})
    spi_text = ("%s Hz SPI" % "{:,}".format(spis[0])) if len(spis) == 1 else "SPI at %s Hz" % ", ".join("{:,}".format(s) for s in spis)
    lines = ["*Ranked by the average of each card's place at %s MHz (a place is the card's standing among the cards at that "
             "clock by composite score; a tie shares a place). Every row used %s. Driver %s. All throughput values in KB/s; "
             "KB/s is bytes * 1000 / average microseconds per iteration, as the benchmark computes it; a score is each "
             "column's share of the best card at the same clock, weighted as section 6 says.*"
             % ("/".join(str(m) for m in clocks), spi_text, cards[0]["drv"]),
             "",
             "| Rank | Card / Designator | MHz | Score | " + " | ".join(c[0] for c in PERF_COLUMNS) + " |",
             "|:----:|:-------------------|:---:|------:|" + "--------:|" * len(PERF_COLUMNS),
             "|" + " |" * (4 + len(PERF_COLUMNS))]
    for psn in order:
        mine = sorted((c for c in cards if c["psn"] == psn), key=lambda c: -c["mhz"])
        was = old.get(psn, {})
        lines.append("| %d | %s |%s" % (ranks[psn][0], was.get("name") or ("`%s`" % mine[0]["card_id"]), " |" * (2 + len(PERF_COLUMNS))))
        for c in mine:
            designator = was.get("designators", {}).get(c["mhz"]) or "`%s`" % c["card_id"]
            cells = ["{:,}".format(c["figures"][column]) for column, _, _, _ in PERF_COLUMNS]
            lines.append("| | %s | %d | **%d** | %s |" % (designator, c["mhz"], c["score"], " | ".join(cells)))
        lines.append("|" + " |" * (4 + len(PERF_COLUMNS)))
    lines.append("")
    na =[(c, column) for c in cards for column, _, _, _ in PERF_COLUMNS if c["crc_val"][column] == 0]
    for c, column in na:
        lines.append("- `%s` %d MHz %s: crc_val=0, CRC checking was off for this measurement, so its CRC counters are n/a"
                     % (c["card_id"], c["mhz"], column))
    short = [psn for psn in order if len(ranks[psn][3]) < len(clocks)]
    for psn in short:
        lines.append("- `%s`: measured at %s MHz only; its rank averages those clocks"
                     % (next(c["card_id"] for c in cards if c["psn"] == psn), "/".join(map(str, ranks[psn][3]))))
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
    check_one_build(cards, args.sealed_md5, require_every_clock=args.write)
    perf_scores(cards)
    doc = old = None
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
        have = {(c["psn"], c["mhz"]) for c in cards}
        gone = sorted("%s@%s MHz" % (psn, mhz) for psn, card in old.items() for mhz in card["designators"] if (psn, mhz) not in have)
        if gone:
            raise FigureRefused("--write would drop (card, clock) rows the table holds now and no transcript gives: %s" % ", ".join(gone))
        total = len(set(old) | {c["psn"] for c in cards})
        for m in re.finditer(r"Benchmarked \((\d+) cards\)", doc):
            if int(m.group(1)) != total:
                raise FigureRefused("the document says '%s' and the table would hold %d cards; correct the document's claim first"
                                    % (m.group(0), total))
    text = figures_doc(cards, old)
    write_text(os.path.abspath(args.out), text)
    sys.stdout.write(text)
    print("wrote %d row(s) to %s" % (len(cards), args.out))
    if args.write:
        block = [FIGURES_BEGIN, "<!-- generated by tools/catalog_generate.py figures; every figure is computed from the transcripts named below -->"] \
            + text.rstrip("\n").split("\n") + [FIGURES_END]
        write_text(os.path.abspath(args.perf_doc), replace_ranking_table(doc, block))
        print("replaced the section 6 caption and table of %s" % args.perf_doc)
    return 0


# ---------------------------------------------------------------------------------------------
# Candidate rows for src/regression-tests/isp_rt_cards.spin2, one per census transcript
# ---------------------------------------------------------------------------------------------

CARDS_TABLE_PATH = os.path.join(ROOT, "src", "regression-tests", "isp_rt_cards.spin2")
CARDS_ROWS_PATH = os.path.join(GENERATED_DIR, "isp_rt_cards.rows.generated.txt")

# The columns of a record, in the table's order, and the value each symbol stands for (isp_rt_cards.spin2 CON). The safe
# value is the zero value: UNKNOWN for a capability or a class, and anything but MAY_FORMAT for the never-format byte.
# test_catalog_generate.py parses the CON block and holds this copy to it.
ROW_COLUMNS = ("command CRC", "data CRC", "CMD23", "high speed", "class", "never format")
ROW_SYMBOLS = {
    "command CRC": {"EXPECT_UNKNOWN": 0, "EXPECT_NO": 1, "EXPECT_YES": 2},
    "data CRC": {"EXPECT_UNKNOWN": 0, "DATA_CRC_DUMMY": 1, "DATA_CRC_REAL": 2, "EXPECT_NO": 1, "EXPECT_YES": 2},
    "CMD23": {"EXPECT_UNKNOWN": 0, "EXPECT_NO": 1, "EXPECT_YES": 2},
    "high speed": {"EXPECT_UNKNOWN": 0, "EXPECT_NO": 1, "EXPECT_YES": 2},
    "class": {"CLASS_UNKNOWN": 0, "CLASS_SDSC": 1, "CLASS_SDHC": 2, "CLASS_SDXC": 3},
    "never format": {"NEVER_FORMAT": 1, "MAY_FORMAT": 0xA5},
}
CARD_KEY_BYTES = 15          # CID bytes 0-14: the table's key, and the bytes the CRC-7 covers (isp_rt_cards.spin2 CID_KEY_BYTES)
CARD_CID_BYTES = 16          # a record's first line: the card's whole CID, byte 15 as the card stores it (isp_rt_cards.spin2 CID_BYTES)
CARD_RECORD_BYTES = CARD_CID_BYTES + len(ROW_COLUMNS)    # the CID, then one byte per column (isp_rt_cards.spin2 RECORD_BYTES)
# The spec's command CRC and data CRC answers for every compliant card (isp_rt_cards.spin2 header); a transcript that
# differs is a flagged disagreement, never a changed value.
SPEC_DEFAULT = {"command CRC": "EXPECT_YES", "data CRC": "DATA_CRC_REAL"}
ROW_UNKNOWN = {"command CRC": "EXPECT_UNKNOWN", "data CRC": "EXPECT_UNKNOWN", "CMD23": "EXPECT_UNKNOWN",
               "high speed": "EXPECT_UNKNOWN", "class": "CLASS_UNKNOWN"}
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
    [379:376] the function group 1 selection (0xF is a function set error), bits [375:368] the data structure version.
    "invalid" is None for a block that can be an answer and the reason otherwise: a block of one repeated byte (a dead
    bus reads all $00 or all $FF), function 0 not supported, a selection of $F, or a version and a maximum current that
    are both 0."""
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
    elif selected == 0x0F:
        invalid = "function group 1 selection is $F, a function set error"
    elif version == 0 and max_current == 0:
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
    key, byte 15 as the card stores it), then a 6-symbol answer line. Any other line of data in the section (a lowercase
    byte, a word, a long, a line with another label) is refused, because Spin2 would put it in the table and this parser
    would not, and the bytes counted must be CARD_RECORD_BYTES for every record."""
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
    want_cid = reg_bytes(ident.get("cid", "")) if ident.get("cid") else None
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
        if not cold_cid or len(cold_cid) != 16 or cold_cid[:CARD_KEY_BYTES] != raw[:CARD_KEY_BYTES]:
            unknown.append("cold identify: %s is not read, its CID is absent or is not this card's" % os.path.basename(cold_path))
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

    # command CRC: the specification's answer for every compliant card (CMD59 is mandatory, Table 7-2). The transcript
    # confirms it or, when it says otherwise, is flagged as a disagreement: the value stays the specification's.
    verdict = (cold.get("crc_verdict") if cold else None) or f.get("crc_verdict")
    answers["command CRC"] = SPEC_DEFAULT["command CRC"]
    seen = None
    if caps is not None and caps & CC_CRC_SUPPORTED:
        seen = ("EXPECT_YES", "%s:%d capability caps=$%02X, $08 set" % (base, cap_line, caps))
    elif verdict == "ENFORCES":
        seen = ("EXPECT_YES", "%s command-CRC verdict ENFORCES" % base)
    elif verdict == "IGNORES-cmd59":
        seen = ("EXPECT_NO", "%s command-CRC verdict IGNORES-cmd59" % base)
    elif warn is not None and warn & CW_NO_CMD_CRC:
        seen = ("EXPECT_NO", "%s:%d capability warnings=$%02X, CW_NO_CMD_CRC ($10) set" % (base, cap_line, warn))
    if seen is None:
        unread("command CRC", "the transcript has no caps $08, probe verdict or CW_NO_CMD_CRC; the specification's answer (Table 7-2, "
               "CMD59 mandatory) is not evidence about this card, and a clear bit is not a refusal")
    elif seen[0] == SPEC_DEFAULT["command CRC"]:
        cite["command CRC"] = "the specification (Table 7-2, CMD59 mandatory); agrees: " + seen[1]
    else:
        cite["command CRC"] = "the specification (Table 7-2, CMD59 mandatory); DISAGREES: " + seen[1]
        differs("command CRC", "the specification says YES and the transcript says NO (%s); the row keeps the specification's value until a person decides" % seen[1])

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
            differs("data CRC", "catalog_expect.json flags dummy_crc but this transcript %s; DATA_CRC_DUMMY needs a captured log showing it" %
                    ("shows CW_NO_DATA_CRC clear" if dummy_seen is False else "has no capability row"))
        elif dummy_seen is False:
            cite["data CRC"] = "the specification (section 7.2.3); agrees: %s:%d capability warnings=$%02X, CW_NO_DATA_CRC ($04) clear" % (base, cap_line, warn)
        else:
            cite["data CRC"] = "the specification (section 7.2.3); the transcript has no capability row with warnings="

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
        if status["invalid"]:
            pass
        elif vocab == "yes" and not status["high_speed_supported"]:
            differs("high speed", "the CMD6 status says High-Speed is not supported and the census says the card switched (%s)" % vocab)
        elif status["high_speed_supported"] and vocab in ("decline", "no-cmd6"):
            differs("high speed", "the CMD6 status says High-Speed is supported and the census says %s" % vocab)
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
               else "no OCR/CSD pair that names a capacity")
    else:
        answers["class"] = "CLASS_" + cls
        cite["class"] = "%s: %s" % (base, ", ".join(
            x for x in ("REG-OCR line %d CCS=%d" % (ocr_regs[0][0], ocr["ccs"]) if ocr else "",
                        "REG-CSD line %d capacity %d MB" % (csd_regs[0][0], csd["capacity_mb"]) if csd and csd.get("capacity_mb") is not None else "")
            if x))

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
    card_id = "$%02X_%s_%s_%s_%d%02d" % (cid["mid"], cid["pnm"].rstrip(), cid["prv"], cid["psn_hex"], cid["year"], cid["month"])
    return {"key": tuple(raw[0:CARD_CID_BYTES]), "answers": answers, "cite": cite, "unknown": unknown, "disagree": disagree,
            "card_id": card_id, "source": base, "cid_line": cid_line, "raw": raw, "psn": cid["psn_hex"], "stored_crc": stored_crc}


def cards_rows_text(rows, table_count):
    out = ["' Candidate isp_rt_cards.spin2 rows -- generated by tools/catalog_generate.py cards-rows from census transcripts.",
           "' Every value is read from the transcript line cited beside it; a value no line states is EXPECT_UNKNOWN or",
           "' CLASS_UNKNOWN, never a guess. Command CRC and data CRC are the specification's answers (a transcript that differs",
           "' is listed as DISAGREES); CMD23 is the driver's measured baseline; high speed is read from the card's own CMD6",
           "' status bytes. Review each value before it enters the table. The first BYTE line is the CID's 16 bytes: the key (bytes",
           "' 0-14) and byte 15, which the census checked against its CRC-7.",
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
    """The cold identify transcript the catalog runner wrote in the census transcript's folder (step 1, 01-*.log), or None.
    isp_rows() is handed it through the card's summary; cards-rows finds it the way the runner named it, so one
    transcript gives one command-CRC answer from either entry point."""
    folder = os.path.dirname(os.path.abspath(census_path))
    recorded, _ = step_log(folder, read_steps(folder), "1")           # the step row, when the runner wrote one
    if recorded:
        return recorded
    found = sorted(glob.glob(os.path.join(glob.escape(folder), "01-*.log")))
    return found[0] if found else None             # card_row() reads it only when its CID is the census's


def build_rows(entries, expect, table_path, strict):
    """The one owner of how census transcripts become candidate rows, for cards-rows and for generate.
    entries is [(census path, cold path or None)]. The table's keys must be unique (a table that repeats one raises).
    Each transcript goes through card_row(); two transcripts of one card must agree; a card already in the table is
    KEPT when every value its transcript states equals the table's and is refused when one differs. With strict a refusal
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
        diffs = []
        for column in ROW_COLUMNS:
            census = row["answers"][column]
            if census in ("EXPECT_UNKNOWN", "CLASS_UNKNOWN"):
                continue                                # the census states nothing: no conflict with a value held by the table
            if ROW_SYMBOLS[column][census] != ROW_SYMBOLS[column][answers[column]]:
                diffs.append("%s: table %s (%s:%d), census %s (%s)" % (column, answers[column], os.path.basename(table_path),
                                                                     line, census, row["cite"][column]))
        if diffs:
            refuse(row["source"], "PSN %s is already in %s with different values: %s" % (row["psn"], os.path.basename(table_path), "; ".join(diffs)))
            continue
        kept.append(row)
    return {"new": new_rows, "kept": kept, "refused": refused, "count": len(table)}


def cmd_cards_rows(args):
    expect = load_expect(args.expect)
    result = build_rows([(p, cold_log_beside(p)) for p in args.transcripts], expect, args.table, strict=True)
    for row in result["new"]:
        for note in row["unknown"]:
            print("UNKNOWN: PSN %s %s" % (row["psn"], note))
        for note in row["disagree"]:
            print("DISAGREES: PSN %s %s" % (row["psn"], note))
    for row in result["kept"]:
        print("KEPT: PSN %s is already in the table with the same values; no row written" % row["psn"])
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
    drivers = set()
    for s in summaries:
        card = (s["census"] or {}).get("catalog_card", {})
        if card.get("drv"):
            drivers.add(card["drv"])
    notes_text = build_notes(summaries, august, notes_rows, expect, partial)
    state_text = build_state_doc(summaries, august, drivers, notes_text)
    isp_text, refusals = isp_rows(summaries, expect)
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
    blocking = [c for s in summaries + partial for c in s["canaries"] if canary_step(c) in WRITE_BLOCKING_STEPS]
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
            print("REFUSED: --write while a census, load-arm or capacity CANARY stands (%d, the first: %s); nothing under DOCs/ was touched"
                  % (len(blocking), blocking[0]), file=sys.stderr)
            return 3
        if refusals:
            print("REFUSED: --write with %d candidate row(s) refused; nothing under DOCs/ was touched" % refusals, file=sys.stderr)
            return 3
        with open(os.path.join(out_dir, "CARD-STATE.generated.md"), encoding="utf-8") as handle:
            generated_state = handle.read()
        write_text(os.path.join(args.cards_dir, "CARD-STATE.md"), generated_state)
        write_text(os.path.join(args.cards_dir, "CARD-STATE-NOTES.md"), notes_text)
        print("wrote CARD-STATE.md and CARD-STATE-NOTES.md under %s" % args.cards_dir)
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
    cr = sub.add_parser("cards-rows")
    cr.add_argument("transcripts", nargs="+", help="census transcripts, one card each")
    cr.add_argument("--out", default=CARDS_ROWS_PATH)
    cr.add_argument("--table", default=CARDS_TABLE_PATH, help="isp_rt_cards.spin2, read and never written")
    cr.add_argument("--expect", default=EXPECT_PATH)
    args = parser.parse_args(argv)
    handlers = {"cards-rows": cmd_cards_rows, "generate": cmd_generate, "expect-get": cmd_expect_get, "psn-of": cmd_psn_of, "facts": cmd_facts,
                "check-step": cmd_check_step, "figures": cmd_figures}
    try:
        return handlers[args.command](args)
    except Exception as exc:                     # every failure is reported, to both streams, and never swallowed
        message = "catalog_generate: %s: %s" % (type(exc).__name__, exc)
        print(message)
        print(message, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
