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
              It writes nothing under DOCs/ unless --write is given, and --write refuses unless the
              archive DOCs/cards/archive/catalog-2026-08-24/ holds every item plan section 2 lists: a copy
              of each document in DOCs/cards/ and the copy of SD-CARD-PERFORMANCE.md's per-card table.
  expect-get  print one card's expectation as key=value lines (the runner reads these)
  psn-of      print the PSN (8 hex digits) a transcript names, or nothing
  facts       print what a transcript shows as key=value lines (the runner's decisions)
  check-step  compare one step's transcript with the expectation table; print CANARY,
              PREMISE-INVALID and NOTE lines (the runner records them), then one closing line
              "CHECKED: step <id> findings <n>" so that an empty answer can never be taken for a clean one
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
              END_SESSION is missing, when the transcripts come from two drivers or repeat a card at one
              clock, and when their stamped binary md5s (run_test.sh's "[SYSTEM] run_test.sh BINARY md5="
              line) are not one build per clock, or, with --sealed-md5, not the sealed build's. It
              writes nothing under DOCs/ unless --write is given, which replaces the section 6
              ranking table of DOCs/SD-CARD-PERFORMANCE.md and is refused, as generate --write is,
              unless the archive DOCs/cards/archive/catalog-2026-08-24/ is complete.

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
import sys
import time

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

# ---------------------------------------------------------------------------------------------
# Reading a transcript
# ---------------------------------------------------------------------------------------------

_TS = re.compile(r"^\[\d{4}-\d\d-\d\dT[\d:.]+\]\s?")
_COG = re.compile(r"^\.?Cog[0-7]\s+")


def read_lines(path):
    """The transcript's lines with pnut-term-ts's timestamp and 'CogN' prefix removed."""
    with open(path, "rb") as handle:
        text = handle.read().decode("latin-1")
    out = []
    for raw in text.splitlines():
        line = _TS.sub("", raw.rstrip("\r"))
        line = _COG.sub("", line)
        out.append(line.strip())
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
    return dict(re.findall(r"([\w-]+)=(\S+)", line))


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
    out["crc7_ok"] = out["crc7"] == crc7(reg[:15])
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
    """SDSC, SDHC or SDXC: the OCR's CCS bit, then capacity (SDHC to 32 GB), as SD_card_identify decides."""
    if ocr is not None:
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
                f["reg_crc7"] = {k: int(v) for k, v in kv(rest).items()}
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
                valid, f["psn"] = psn_text(card["psn"])
                if not valid:
                    f["psn_invalid"] = card["psn"]
            if "sysclk" in card and "clock_hz" not in f:
                f["clock_hz"] = int(card["sysclk"])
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
            entry = kv(body)
            if word == "skipped":
                f["load_skipped"] = {k: int(v) for k, v in entry.items() if re.fullmatch(r"-?\d+", v)}
            elif word == "summary":
                f["load_summary"] = {k: int(v) for k, v in entry.items() if re.fullmatch(r"-?\d+", v)}
            elif word == "multiblock":
                f["load_multiblock"] = {k: int(v) for k, v in entry.items() if re.fullmatch(r"-?\d+", v)}
            elif "phase" in entry:
                f.setdefault("load_phases", []).append(
                    {k: (int(v) if re.fullmatch(r"-?\d+", v) else v) for k, v in entry.items()})
            elif word == "closed":
                f["load_closed"] = {k: int(v) for k, v in entry.items() if re.fullmatch(r"-?\d+", v)}
        elif line.startswith("CAPACITY:"):
            cap = kv(line)
            f["capacity"] = {"claimed": int(cap["claimed"]), "verified_to": int(cap["verified-to"]),
                             "wrap": cap.get("wrap"), "non_pow2_wrap": cap.get("non_pow2_wrap"),
                             "stopped": cap.get("stopped")} if "claimed" in cap and "verified-to" in cap else {}
        elif line.startswith("CARD:") and "psn=" in line:
            f["instrument_psn"] = kv(line)["psn"].lstrip("$").replace("_", "").upper().rjust(8, "0")
        elif line.startswith("CAP-ALIAS:"):
            f["cap_alias"] = line
        if line.startswith("CARD-DRV:"):
            f["card_drv"] = {k: int(v) for k, v in kv(line).items()}
        elif line.startswith("MBR-READ:"):
            f["mbr_read"] = int(kv(line)["status"])
        elif line.startswith("VBR-READ:"):
            f["vbr_read"] = {k: int(v) for k, v in kv(line).items()}
        elif line.startswith("CENSUS-NOINIT:"):
            f["noinit"] = {k: int(v) for k, v in kv(line).items()}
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
        m = re.match(r"^L3: CSD claims TRAN_SPEED = (\d+) MHz; cardWarnings\(\) = \$([0-9A-Fa-f]{2})", line)
        if m:
            f["l3"] = line
            f["l3_tran_mhz"] = int(m.group(1))
            f["warnings"] = int(m.group(2), 16)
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
        m = re.match(r"^init replies: CMD12 \$([0-9A-Fa-f_]+), CMD0 tries ([0-9_]+) replies \$([0-9A-Fa-f_]+) "
                     r"last \$([0-9A-Fa-f_]+), probe \$([0-9A-Fa-f_]+)", line)
        if m:
            f["init_replies"] = {"cmd12": num("$" + m.group(1)), "tries": num(m.group(2)),
                                 "replies": num("$" + m.group(3)), "last": num("$" + m.group(4)),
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
        if "[SYSTEM] Timeout expired" in line or "run_test.sh HANG SIGNATURE" in line:
            f["hang"] = line
        if re.search(r"HANG SIGNATURE: ", line):
            f["hang"] = line
    f["hs_stage"] = hs_stage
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
    return {"failed": failed, "not_run": not_run, "totals": totals, "markers": markers}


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


def hs_vocab(c):
    """The HS vocabulary from a census transcript: yes, decline, no-cmd6 (SD_SPEC 0, never asked), stageN, err.
    ("pre-2.0" is August's label, kept only where an archived August row is quoted.)"""
    cap = c.get("capability")
    if not cap:
        return None
    hs_ok, hs_err = int(cap.get("hs_ok", 0)), int(cap.get("hs_err", 0))
    if hs_ok == 1:
        return "yes"
    if hs_err != 0:
        return "stage%d" % c["hs_stage"] if c.get("hs_stage") else "err%d" % hs_err
    scr = c.get("regs", {}).get("SCR")
    if scr and len(scr) == 8 and any(scr) and bits(scr, 59, 56) == 0:
        return "no-cmd6"
    return "decline"


def load_clean(load):
    """The load arm's verdict from its machine lines: True clean, False a failure, None no measurement."""
    if load is None:
        return None
    if "load_skipped" in load and "load_summary" not in load:
        return None                       # the arm did not run a load: no measurement
    phases = load.get("load_phases", [])
    summary = load.get("load_summary")
    if not phases and summary is None:
        return None
    # Coordinator interface: a phase or summary with errors > 0 or mismatch_sectors > 0 is a failure.
    for entry in phases + ([summary] if summary else []):
        if entry.get("errors", 0) > 0 or entry.get("mismatch_sectors", 0) > 0 or entry.get("mismatch_bytes", 0) > 0:
            return False
    return summary is not None and len(phases) >= 1


def classify_hs(census, load, expect_card=None):
    """The plan's high-speed class (section 4.2) and the reason, from the transcripts' own evidence: the census's
    capability row, the driver's high-speed trace lines (the stage a failed negotiation reached), its crc_hs
    window, and the load arm's result. August's label is never an input: expect_card is accepted so callers keep
    one signature, and is not read."""
    if census is None or "capability" not in census:
        return "unclassified", "no census transcript"
    if census.get("instrument", "").startswith("BROKEN"):
        return "unclassified", "census instrument " + census["instrument"]
    cap = census["capability"]
    hs_ok, hs_err = int(cap.get("hs_ok", 0)), int(cap.get("hs_err", 0))
    active = int(cap.get("hs_active", 0))
    traced = int(cap.get("hs_traced", 0)) == 1
    scr = census.get("regs", {}).get("SCR")
    spec = bits(scr, 59, 56) if scr and len(scr) == 8 else None
    evidence = census.get("hs_evidence", {})
    if hs_ok == 1 and active == 1:
        clean = load_clean(load)
        if clean is True:
            return "holds", "negotiated, verified, load arm clean"
        if clean is False:
            return "switches but misbehaves", "negotiated and verified, then the load arm failed"
        if load is not None and "load_skipped" in load:
            return "unclassified", "negotiated and verified; the load arm could not re-establish high speed"
        return "unclassified", "negotiated and verified; no load-arm measurement"
    if hs_err == 0:
        if spec == 0 and any(scr):
            return "not asked", "SD 1.0x card (SD_SPEC 0): no CMD6, the driver does not ask"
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
    if "warnings" in f:
        out["warnings"] = f["warnings"]
    scr = f["regs"].get("SCR")
    if scr and len(scr) == 8 and any(scr):          # an all-zero SCR is a failed read, not SD_SPEC 0
        out["sd_spec"] = bits(scr, 59, 56)
    if "clock_hz" in f:
        out["clock_hz"] = f["clock_hz"]
    out["instrument"] = f.get("instrument", "absent")
    if is_format_step(step):
        out["format_ok"] = 1 if f.get("format_success") and not f.get("format_failed") else 0
    if step == "4":
        cap = f.get("capability")
        out["hs_verified"] = 1 if cap and cap.get("hs_ok") == "1" and cap.get("hs_active") == "1" else 0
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
                    canary("init replies not in the well-behaved form: CMD0 tries %d, last reply $%02X (a card in step "
                           "answers the first CMD0 with $01)" % (rep["tries"], rep["last"]))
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
        dummy = _dummy_crc(card, cold)
        invalid = []
        real = []
        for number, title in s["failed"]:
            # Only a failure whose test title concerns CRC is explained by a card that sends a dummy CRC; any other
            # failure, in any suite, is the card's or the driver's and stays a CANARY.
            crc_test = re.search(r"crc", title, re.I)
            (invalid if dummy and crc_test else real).append((number, title))
        for number, title in invalid:
            lines.append("PREMISE-INVALID: %s step %s: test #%d \"%s\" failed on a dummy-CRC card; the suite assumes a "
                         "real CRC" % (psn, step, number, title))
        if real:
            canary("FAIL in test(s) %s" % "; ".join("#%d %s" % (n, t) for n, t in real))
        elif run_exit in (4, 5) and not invalid:
            first = s["markers"][0] if s["markers"] else "no failure marker found by the desk scan"
            canary("run_test.sh exit %s without a failed test line: %s" % (run_exit, first))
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
        if load_clean(f) is False:
            for ph in f.get("load_phases", []):
                if ph.get("errors", 0) or ph.get("mismatch_sectors", 0):
                    canary("load arm phase %s: errors=%d first_err=%s mismatch_sectors=%d (switches but misbehaves)"
                           % (ph.get("phase"), ph.get("errors", 0), ph.get("first_err"), ph.get("mismatch_sectors", 0)))
            sm = f.get("load_summary", {})
            if sm.get("mismatch_sectors", 0) or sm.get("mismatch_bytes", 0):
                canary("load arm summary: mismatch_sectors=%d mismatch_bytes=%d (switches but misbehaves)"
                       % (sm.get("mismatch_sectors", 0), sm.get("mismatch_bytes", 0)))
        elif load_clean(f) is None and not sk:
            canary("the load arm printed no phase or summary lines")
        cl = f.get("load_closed")
        if cl and any(v < 0 for v in cl.values()):
            canary("load arm close-out reported a failure: %s" % " ".join("%s=%d" % kvp for kvp in cl.items()))
    if step == "6b":
        cap = f.get("capacity")
        if not cap:
            canary("no CAPACITY line")
        else:
            if cap.get("wrap") == "yes":
                canary("fake capacity: the claimed range wraps (claimed=%d verified-to=%d)" % (cap["claimed"], cap["verified_to"]))
            elif cap["verified_to"] < cap["claimed"] - 1:
                # the last probe is LBA claimed - 1, so a card that holds everything prints verified-to = claimed - 1
                canary("capacity not verified to the claim: claimed=%d verified-to=%d (a full pass prints %d)"
                       % (cap["claimed"], cap["verified_to"], cap["claimed"] - 1))
            if cap.get("stopped") not in (None, "none"):
                canary("the capacity check stopped at its error limit (stopped=%s): verified-to=%d is a lower bound"
                       % (cap["stopped"], cap["verified_to"]))
            lines.append("NOTE: %s step 6b: wrap=%s means only that no power-of-two wrap was found; a wrap at another size "
                         "was not tested (non_pow2_wrap=%s)" % (psn, cap.get("wrap"), cap.get("non_pow2_wrap") or "not-tested"))
    return lines


def _check_identity(canary, f, ident):
    """Identify fields against the August row, where there is one."""
    if not ident:
        return
    cc = f.get("catalog_card", {})
    checks = (("mid", "$%02X" % ident["mid"] if "mid" in ident else None, (cc.get("mid") or "").upper()),
              ("pnm", ident.get("pnm"), cc.get("pnm")),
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
    for key in ("mid", "pnm", "prv", "psn", "mdt", "spi_hz"):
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
    if int(cap.get("hs_traced", 0)) != 1:
        canary("the census was built without -D SD_DBG_HSPEED (hs_traced=%s): the driver's high-speed stage lines are "
               "absent, so a failed negotiation cannot be classed" % cap.get("hs_traced", "absent"))
    cls, why = classify_hs(f, None, card)
    expected = (card or {}).get("hs_august")
    got = hs_vocab(f)
    # August's "pre-2.0" label marks a card the August driver never asked (SD_SPEC 1 asdfg class): no baseline,
    # so the class itself raises no CANARY; the result is only recorded.
    if (card or {}).get("hs_august_asked", True) is False:
        expected = None
    if expected and expected != "none" and got and got != expected:
        canary("high-speed result is %s, the August census had %s (%s)" % (got, expected, why))
    if int(cap.get("hs_active", 0)) != int(cap.get("hs_ok", 0)):
        canary("hs_ok=%s but hs_active=%s" % (cap.get("hs_ok"), cap.get("hs_active")))
    if ident:
        if ident.get("warnings") is not None and int(cap.get("warnings", 0)) != ident["warnings"]:
            canary("warnings $%02X, the August row has $%02X" % (int(cap["warnings"]), ident["warnings"]))
        if ident.get("caps_cmd23") is not None:
            got_cmd23 = 1 if int(cap.get("caps", 0)) & 0x02 else 0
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
        canary("boot record read failed: lba %d status %d" % (vbr.get("lba", -1), vbr["status"]))
    if "MBR-P1" in f["regs"] and len(f["regs"]["MBR-P1"]) == 16 and f["regs"]["MBR-P1"][4] not in (0x0B, 0x0C):
        canary("partition 1 type is $%02X after our format, not FAT32 ($0B/$0C)" % f["regs"]["MBR-P1"][4])
    if "MBR-SIG" in f["regs"] and f["regs"]["MBR-SIG"] != [0x55, 0xAA]:
        canary("MBR signature is %s, not $55 $AA" % " ".join("$%02X" % b for b in f["regs"]["MBR-SIG"]))
    crc7s = f.get("reg_crc7", {})
    if crc7s.get("cid") == 0 and not flags.get("counterfeit"):
        canary("the CID's own CRC7 does not match its bytes")
    if crc7s.get("csd") == 0 and not flags.get("counterfeit"):
        canary("the CSD's own CRC7 does not match its bytes")
    dec = decode_regs(f)
    drv = f.get("card_drv")
    if drv and "csd" in dec and dec["csd"].get("capacity_sectors") is not None:
        if drv["sectors"] != dec["csd"]["capacity_sectors"]:
            canary("the driver's sector count %d differs from the CSD decode %d"
                   % (drv["sectors"], dec["csd"]["capacity_sectors"]))
    if not (f["regs"].get("SDSTAT-LO") and f["regs"].get("SDSTAT-HI")):
        canary("no SD Status (ACMD13) was captured")
    flush = None
    if "probe" in f and "flush_extra" in f["probe"]:
        flush = int(f["probe"]["flush_extra"])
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


def step_log(card_dir, steps, step_id, glob_pat):
    entry = steps.get(step_id)
    if entry and entry.get("log") and os.path.isfile(os.path.join(card_dir, entry["log"])):
        return os.path.join(card_dir, entry["log"])
    hits = sorted(glob.glob(os.path.join(card_dir, glob_pat)))
    hits = [h for h in hits if h.endswith(".log")]
    return hits[-1] if hits else None


def canary_lines(card_dir):
    path = os.path.join(card_dir, "CANARY")
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8") as handle:
        return [line.rstrip("\n") for line in handle if line.strip()]


def summarise_card(psn, card_dir, expect):
    card_expect = expect.get("cards", {}).get(psn)
    steps = read_steps(card_dir)
    paths = {
        "cold": step_log(card_dir, steps, "1", "01-*.log"),
        "census": step_log(card_dir, steps, "4", "04-*.log"),
        "load": step_log(card_dir, steps, "5", "05-*.log"),
        "capacity": step_log(card_dir, steps, "6b", "06b-*.log"),
        "closing": step_log(card_dir, steps, "7", "07-*.log"),
    }
    parsed = {k: (parse_log(v) if v else None) for k, v in paths.items()}
    census, cold = parsed["census"], parsed["cold"]
    merged = {}
    for src in (cold, census):
        if src:
            merged.update({k: v for k, v in src["regs"].items() if v})
    carrier = {"regs": merged}
    decoded = decode_regs(carrier)
    cls, why = classify_hs(census, parsed["load"], card_expect)
    summary = {
        "psn": psn,
        "name": (card_expect or {}).get("name") or "(record owed)",
        "dir": card_dir,
        "state": "census" if census and ("capability" in census) else ("identify-only" if cold else "none"),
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
    flush = int(probe.get("flush_extra", 0)) if probe else 0
    cid = dec.get("cid")
    mdt = "%d/%d" % (cid["year"], cid["month"]) if cid else "?"
    wp = "%s/%s" % (cap.get("perm_wp", "?"), cap.get("tmp_wp", "?"))
    warn = int(cap.get("warnings", 0))
    caps = int(cap.get("caps", 0))
    load = {True: "clean", False: "FAILED", None: "-"}[summary["load_clean"]]
    return "| %s | `%s` | `$%s` | %s | %s | %s | %s | %s | $%02X/$%02X | %s | %s | %s | %s |" % (
        summary["name"], silicon_key(dec, census), summary["psn"], mdt, hs_cell(summary["hs_vocab"]),
        cap.get("hs_err", "?"), "**65536+**" if flush >= 65536 else flush, wp, warn, caps,
        probe.get("crc_std", "?"), probe.get("crc_hs", "?"), summary["hs_class"], load)


def decoded_row(summary):
    dec = summary["decoded"]
    csd, scr, ocr, sd = dec.get("csd"), dec.get("scr"), dec.get("ocr"), dec.get("sdstat")
    cells = [summary["name"], "`$%s`" % summary["psn"]]
    cells.append("v%s %d MB%s" % (csd["version"], csd["capacity_mb"], "" if csd["crc7_ok"] else " (CSD CRC7 bad)")
                 if csd and csd.get("capacity_mb") is not None else "?")
    cells.append("%s Hz" % csd["tran_speed_hz"] if csd else "?")
    cells.append("%s %s" % (card_class(ocr, csd), "CCS" if ocr and ocr["ccs"] else "no CCS") if ocr or csd else "?")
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
        if int(s["census"].get("probe", {}).get("flush_extra", 0)) >= 65536:
            tallies["sat"] += 1
    out = []
    out.append("# Card State — what we know about every card\n")
    out.append("**Generated** from `tools/logs/catalog/*/` by `tools/catalog_generate.py`. **Do not hand-edit.**\n")
    out.append("**Driver %s · %d cards regenerated in the catalog pass · every figure from one seating per card.**\n"
               % (" / ".join("`v%s`" % d for d in sorted(drivers)) or "`unknown`", n))
    out.append("> *** A row here comes from its own seating's census transcript and from nothing else. *** A card with no new\n"
               "> transcript is not in this table: its August row is kept, marked with the driver it was taken on, in the\n"
               "> status notes at the end of this file.\n")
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


def build_notes(summaries, august, notes_rows, expect):
    have = {s["psn"] for s in summaries}
    out = ["| PSN | Silicon key | MDT | Status |", "|---|---|---|---|"]
    for row in notes_rows:
        if row["psn"] in have and "Owes a census row" in row["line"]:
            continue                               # the census row now exists
        out.append(row["line"])
    seen = {r["psn"] for r in notes_rows}
    drv = august["driver"] if august else "?"
    log = august["log"] if august else "?"
    for psn in (august["order"] if august else []):
        if psn in have or psn in seen:
            continue
        cells = august["rows"][psn]["cells"]
        status = ("**August row, not re-run.** Taken on driver `v%s` from `%s`, 2026-08-24; no new transcript, so it is "
                  "kept here and not in the regenerated table. %s: HS %s, err %s, flush %s, WP %s, warn/caps %s, "
                  "CRC std %s, CRC hs %s." % (drv, log, cells[0], cells[4], cells[5], cells[6], cells[7], cells[8],
                                              cells[9], cells[10]))
        card = expect.get("cards", {}).get(psn, {})
        if card.get("scope") in ("cannot-run", "retired"):
            status += " Scope: %s (%s)." % (card["scope"], card.get("scope_reason", ""))
        out.append("| `$%s` | %s | %s | %s |" % (psn, cells[1], cells[3], status))
    return "\n".join(out) + "\n"


def isp_rows(summaries, expect):
    """The candidate rows of every censused card, each built by card_row() -- the one owner of how a transcript becomes a
    row. A card whose transcript card_row() refuses gets a comment saying why, and no row."""
    rows, refused = [], []
    for s in summaries:
        if not s["census"]:
            continue
        try:
            rows.append(card_row(s["census"]["path"], expect, (s["cold"] or {}).get("path")))
        except CardRowsRefused as exc:
            refused.append("' REFUSED, no row: %s" % exc)
    try:
        count = len(parse_cards_table(CARDS_TABLE_PATH))
    except (OSError, CardRowsRefused):
        count = 0
    text = cards_rows_text(rows, count)
    return text + "".join(line + "\n" for line in refused)


def hs_doc(summaries, all_cards):
    by_class = {}
    for s in summaries:
        by_class.setdefault(s["hs_class"], []).append(s)
    out = ["# High-speed candidacy — catalog pass\n",
           "Generated by `tools/catalog_generate.py` from `tools/logs/catalog/*/`. The classes are the plan's section 4.2; "
           "this pass only finds candidates, and front 6 certifies them.\n",
           "## Candidates (class **holds**)\n"]
    for s in by_class.get("holds", []):
        out.append("- %s `$%s`: %s" % (s["name"], s["psn"], s["hs_reason"]))
    if not by_class.get("holds"):
        out.append("- none")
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
            items.append("OBSERVED: CSD CRC7 is $%02X, computed $%02X" % (csd["crc7"], crc7(s["census"]["regs"]["CSD"][:15])
                                                                       if s["census"] and s["census"]["regs"].get("CSD") else 0))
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
                         "wrap was found; a wrap at another size was not tested (non_pow2_wrap=%s)"
                         % (cap["claimed"], cap["verified_to"], cap.get("wrap"), cap.get("non_pow2_wrap") or "not-tested"))
        if not items:
            continue
        out.append("## %s `$%s`\n" % (s["name"], s["psn"]))
        for item in items:
            out.append("- %s\n  - [ ] new behaviour  - [ ] seen-on addition  - [ ] punch-list defect" % item)
        out.append("")
    if len(out) == 2:
        out.append("No canaries and no observations.\n")
    return "\n".join(out) + "\n"


def collect_cards(catalog_dir):
    found = {}
    if not os.path.isdir(catalog_dir):
        return found
    for name in sorted(os.listdir(catalog_dir)):
        if name.startswith("_") or name.startswith("."):
            continue
        path = os.path.join(catalog_dir, name)
        if os.path.isdir(path) and re.fullmatch(r"[0-9A-F]{8}", name):
            found[name] = path
    return found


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
# run_test.sh stamps the binary it downloaded into the transcript it keeps
_BINARY_STAMP = re.compile(r"^\[SYSTEM\] run_test\.sh BINARY md5=([0-9a-f]{32})\b")


class FigureRefused(Exception):
    """A transcript the published figures cannot be computed from."""


def read_benchmark(path):
    """One benchmark transcript's card and its published-column rows.

    @returns dict with card_id, drv, mhz, spi_hz, figures {column: kbps}, crc {column: (retries, mismatches)}, source
    @raises FigureRefused naming the transcript and the reason
    """
    name = os.path.basename(path)
    card = None
    rows = {}
    ended = False
    md5s = set()
    for line in read_lines(path):
        stamp = _BINARY_STAMP.match(line)
        if stamp:
            md5s.add(stamp.group(1))
            continue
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
            rows[key] = (kbps, num(fields.get("crc_retries", "0")), num(fields.get("crc_mismatch", "0")))
        elif line == "END_SESSION":
            ended = True
    if card is None:
        raise FigureRefused("%s: the card is missing: no CATALOG-CARD line" % name)
    if not ended:
        raise FigureRefused("%s: no END_SESSION; the transcript is cut short" % name)
    if len(md5s) != 1:
        raise FigureRefused("%s: %s; a figure names the one build that measured it (run it through run_test.sh)"
                            % (name, "no binary md5 is stamped" if not md5s else "binary md5s %s are stamped" % ", ".join(sorted(md5s))))
    sysclk = num(card["sysclk"])
    if sysclk % 1_000_000 != 0:
        raise FigureRefused("%s: sysclk=%d is not a whole MHz" % (name, sysclk))
    figures, crc = {}, {}
    for column, op, size, _ in PERF_COLUMNS:
        if (op, size) not in rows:
            raise FigureRefused("%s: no %s row (%s, %d bytes)" % (name, column, op, size))
        figures[column] = rows[(op, size)][0]
        crc[column] = rows[(op, size)][1:]
    # The benchmark's own CARD-ID form, MID_PNM_PRV_PSN_YYYYMM ("$AD_USD00_2.0_35841E2E_202507")
    year, _, month = card["mdt"].partition("/")
    if not (year.isdigit() and month.isdigit()):
        raise FigureRefused("%s: the CATALOG-CARD line's mdt=%s is not year/month" % (name, card["mdt"]))
    card_id = "%s_%s_%s_%s_%s%02d" % (card["mid"], card["pnm"], card["prv"], card["psn"].lstrip("$"), year, int(month))
    return {"card_id": card_id, "drv": card["drv"], "mhz": sysclk // 1_000_000, "spi_hz": num(card["spi_hz"]),
            "figures": figures, "crc": crc, "source": name, "md5": md5s.pop()}


def check_one_build(cards, sealed):
    """Every transcript at one clock was measured by the same binary, and, when the sealed build's md5s are given,
    by one of them. A clock is a different binary, so the rule is per clock."""
    by_clock = {}
    for c in cards:
        by_clock.setdefault(c["mhz"], {}).setdefault(c["md5"], []).append(c["source"])
    for mhz, builds in sorted(by_clock.items()):
        if len(builds) > 1:
            raise FigureRefused("the %d MHz transcripts are not all one build: %s" % (
                mhz, "; ".join("md5 %s in %s" % (m, ", ".join(s)) for m, s in sorted(builds.items()))))
    if sealed:
        wanted = set(m.lower() for m in sealed)
        for c in cards:
            if c["md5"] not in wanted:
                raise FigureRefused("%s was measured by binary md5 %s, which is not the sealed build (%s)"
                                    % (c["source"], c["md5"], ", ".join(sorted(wanted))))


def replace_ranking_table(doc_text, block):
    """The document with its section 6 ranking table replaced by block. A table written before sits between the
    figures markers and is replaced whole; a hand-made one is the run of table lines after the heading."""
    lines = doc_text.split("\n")
    if FIGURES_BEGIN in lines and FIGURES_END in lines:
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
    return "\n".join(lines[:start] + block + lines[end:])


def perf_scores(cards):
    """Each card's score: every column's share of the best card at the same clock, weighted as
    section 6 says, rounded half up to a whole number."""
    best = {}
    for c in cards:
        for column, _, _, _ in PERF_COLUMNS:
            key = (c["mhz"], column)
            best[key] = max(best.get(key, 0), c["figures"][column])
    for c in cards:
        total = 0.0
        for column, _, _, weight in PERF_COLUMNS:
            top = best[(c["mhz"], column)]
            total += weight * (c["figures"][column] / top if top > 0 else 0.0)
        c["score"] = int(total + 0.5)


def figures_doc(cards):
    """The published table's columns, one row per card and clock, with the transcript behind each."""
    lines = ["<!-- generated by tools/catalog_generate.py figures; every figure is computed from the transcripts named -->",
             "",
             "Driver %s. KB/s is bytes * 1000 / average microseconds per iteration, as the benchmark computes it. "
             "A score is each column's share of the best card at the same clock among the %d transcript(s) given, "
             "weighted as DOCs/SD-CARD-PERFORMANCE.md section 6 says." % (cards[0]["drv"], len(cards)),
             "",
             "| Card ID | MHz | Score | " + " | ".join(c[0] for c in PERF_COLUMNS) + " | Transcript |",
             "|:--|:--:|--:|" + "--:|" * len(PERF_COLUMNS) + ":--|"]
    for c in sorted(cards, key=lambda c: (-c["mhz"], -c["score"], c["card_id"])):
        cells = ["{:,}".format(c["figures"][column]) for column, _, _, _ in PERF_COLUMNS]
        lines.append("| `%s` | %d | **%d** | %s | %s |" % (c["card_id"], c["mhz"], c["score"], " | ".join(cells), c["source"]))
    dirty = [(c, column) for c in cards for column, _, _, _ in PERF_COLUMNS if c["crc"][column] != (0, 0)]
    if dirty:
        lines.append("")
        for c, column in dirty:
            lines.append("- `%s` %d MHz %s: %d CRC retr(ies), %d mismatch(es) during the measurement"
                         % (c["card_id"], c["mhz"], column, c["crc"][column][0], c["crc"][column][1]))
    return "\n".join(lines) + "\n"


def cmd_figures(args):
    cards = [read_benchmark(path) for path in args.transcripts]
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
    check_one_build(cards, args.sealed_md5)
    perf_scores(cards)
    text = figures_doc(cards)
    write_text(os.path.abspath(args.out), text)
    sys.stdout.write(text)
    print("wrote %d row(s) to %s" % (len(cards), args.out))
    if args.write:
        missing = archive_missing(args.cards_dir)
        if missing:
            print("REFUSED: --write needs the archive %s complete first (plan section 2); missing: %s; nothing under "
                  "DOCs/ was touched" % (os.path.join(args.cards_dir, "archive", "catalog-2026-08-24"), ", ".join(missing)),
                  file=sys.stderr)
            return 3
        with open(args.perf_doc, encoding="utf-8") as handle:
            doc = handle.read()
        block = [FIGURES_BEGIN] + text.rstrip("\n").split("\n") + [FIGURES_END]
        write_text(os.path.abspath(args.perf_doc), replace_ranking_table(doc, block))
        print("replaced the section 6 table of %s" % args.perf_doc)
    return 0


# ---------------------------------------------------------------------------------------------
# Candidate rows for src/regression-tests/isp_rt_cards.spin2, one per census transcript
# ---------------------------------------------------------------------------------------------

CARDS_TABLE_PATH = os.path.join(ROOT, "src", "regression-tests", "isp_rt_cards.spin2")
CARDS_ROWS_PATH = os.path.join(GENERATED_DIR, "isp_rt_cards.rows.generated.txt")

# The columns of a record, in the table's order, and the value each symbol stands for (isp_rt_cards.spin2 CON).
ROW_COLUMNS = ("command CRC", "data CRC", "CMD23", "high speed", "class", "never format")
ROW_SYMBOLS = {
    "command CRC": {"EXPECT_NO": 0, "EXPECT_YES": 1, "EXPECT_UNKNOWN": 2},
    "data CRC": {"DATA_CRC_DUMMY": 0, "DATA_CRC_REAL": 1, "EXPECT_NO": 0, "EXPECT_YES": 1, "EXPECT_UNKNOWN": 2},
    "CMD23": {"EXPECT_NO": 0, "EXPECT_YES": 1, "EXPECT_UNKNOWN": 2},
    "high speed": {"EXPECT_NO": 0, "EXPECT_YES": 1, "EXPECT_UNKNOWN": 2},
    "class": {"CLASS_SDSC": 0, "CLASS_SDHC": 1, "CLASS_SDXC": 2, "CLASS_UNKNOWN": 3},
    "never format": {"MAY_FORMAT": 0, "NEVER_FORMAT": 1},
}
ROW_UNKNOWN = {"command CRC": "EXPECT_UNKNOWN", "data CRC": "EXPECT_UNKNOWN", "CMD23": "EXPECT_UNKNOWN",
               "high speed": "EXPECT_UNKNOWN", "class": "CLASS_UNKNOWN"}
CAP_INT_FIELDS = ("hs_ok", "hs_err", "hs_active", "warnings", "caps")


class CardRowsRefused(Exception):
    """A transcript or the table the rows would join cannot give a candidate row; nothing was written."""


def parse_cards_table(path):
    """The records of isp_rt_cards.spin2's cardTable: [(key bytes tuple, {column: symbol}, line number)]. The table is
    the BYTE lines between 'DAT { the table }' and 'DAT { names }': a 12-byte key line, then a 6-symbol answer line."""
    with open(path, encoding="utf-8") as handle:
        text_lines = handle.read().splitlines()
    start = end = None
    for n, line in enumerate(text_lines):
        if re.match(r"^DAT\s*\{\s*the table\s*\}", line):
            start = n
        elif re.match(r"^DAT\s*\{\s*names\s*\}", line):
            end = n
    if start is None or end is None or end < start:
        raise CardRowsRefused("%s: no 'DAT { the table }' to 'DAT { names }' section" % path)
    records, pending = [], None
    for n in range(start, end):
        m = re.match(r"^\s*(?:cardTable\s+)?BYTE\s+(.+?)\s*$", text_lines[n])
        if not m:
            continue
        tokens = [t.strip() for t in m.group(1).split(",")]
        if pending is None:
            if len(tokens) != 12 or not all(re.fullmatch(r"\$[0-9A-Fa-f]{2}", t) for t in tokens):
                raise CardRowsRefused("%s:%d: a table key line is 12 $hh bytes, got %r" % (path, n + 1, m.group(1)))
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
        raise CardRowsRefused("%s:%d: a key line with no answer line after it" % (path, pending[1]))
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


def card_row(path, expect, cold_path=None):
    """One transcript's candidate row: {"key", "answers", "cite", "card_id", "unknown", "name"}. Raises CardRowsRefused
    for a transcript with no CID, with two different CIDs, or with a malformed field; it guesses nothing."""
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
    if not cid["crc7_ok"] or cid["end_bit"] != 1:
        raise CardRowsRefused("%s:%d: the CID fails its own CRC-7 or end bit (printed %02X, computed %02X); its bytes are damaged"
                              % (base, cid_line, cid["crc7"], cid["crc7_computed"]))
    if "psn_invalid" in f:
        raise CardRowsRefused("%s: the CATALOG-CARD psn=%s is not 8 hex digits" % (base, f["psn_invalid"]))
    if f.get("psn") and f["psn"] != cid["psn_hex"]:
        raise CardRowsRefused("%s: the transcript names PSN %s and its REG-CID line %d carries PSN %s; two cards in one transcript"
                              % (base, f["psn"], cid_line, cid["psn_hex"]))
    if f.get("truncated"):
        raise CardRowsRefused("%s: a *-TRUNCATED line; the transcript is incomplete" % base)
    if str(f.get("instrument", "")).startswith("BROKEN"):
        raise CardRowsRefused("%s: the instrument reports %s" % (base, f["instrument"]))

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

    answers, cite, unknown = {}, {}, []

    def unread(column, why):
        answers[column] = ROW_UNKNOWN[column]
        cite[column] = "not read: " + why
        unknown.append("%s: %s" % (column, why))

    # command CRC: the driver's capability bit CC (caps $08), else an identify transcript's probe verdict.
    verdict = (parse_log(cold_path).get("crc_verdict") if cold_path and os.path.isfile(cold_path) else None) or f.get("crc_verdict")
    if cap is not None and "caps" in cap and cap["caps"] & 0x08:
        answers["command CRC"], cite["command CRC"] = "EXPECT_YES", "%s:%d capability caps=$%02X, $08 set" % (base, cap_line, cap["caps"])
    elif verdict == "ENFORCES":
        answers["command CRC"], cite["command CRC"] = "EXPECT_YES", "%s command-CRC verdict ENFORCES" % base
    elif verdict == "IGNORES-cmd59":
        answers["command CRC"], cite["command CRC"] = "EXPECT_NO", "%s command-CRC verdict IGNORES-cmd59" % base
    else:
        unread("command CRC", "caps $08 is not set and no probe verdict is in the transcript, so a clear bit is not a refusal")
    if cap is not None and "warnings" in cap:
        dummy = cap["warnings"] & 0x04
        answers["data CRC"] = "DATA_CRC_DUMMY" if dummy else "DATA_CRC_REAL"
        cite["data CRC"] = "%s:%d capability warnings=$%02X, CW_NO_DATA_CRC ($04) %s" % (
            base, cap_line, cap["warnings"], "set" if dummy else "clear")
    else:
        unread("data CRC", "no capability row with warnings=")
    if cap is not None and "caps" in cap:
        yes = cap["caps"] & 0x02
        answers["CMD23"] = "EXPECT_YES" if yes else "EXPECT_NO"
        cite["CMD23"] = "%s:%d capability caps=$%02X, CC_CMD23_SUPPORTED ($02) %s" % (base, cap_line, cap["caps"], "set" if yes else "clear")
    else:
        unread("CMD23", "no capability row with caps=")
    vocab = hs_vocab(f) if cap is not None and "hs_ok" in cap and "hs_err" in cap else None
    if vocab == "yes":
        answers["high speed"] = "EXPECT_YES"
    elif vocab in ("decline", "no-cmd6"):
        answers["high speed"] = "EXPECT_NO"
    if vocab is not None and "high speed" in answers:
        cite["high speed"] = "%s:%d capability hs_ok=%d hs_err=%d, census result %s" % (base, cap_line, cap["hs_ok"], cap["hs_err"], vocab)
    elif vocab is not None:
        unread("high speed", "census result %s (a failed negotiation is neither yes nor no)" % vocab)
    else:
        unread("high speed", "no capability row with hs_ok= and hs_err=")

    ocr_regs, csd_regs = _reg_lines(f, "OCR", 4, base), _reg_lines(f, "CSD", 16, base)
    for label, regs in (("OCR", ocr_regs), ("CSD", csd_regs)):
        if any(r != regs[0][1] for _, r in regs[1:]):
            raise CardRowsRefused("%s: two different REG-%s lines, %d and %d" % (base, label, regs[0][0], regs[1][0]))
    ocr = decode_ocr(ocr_regs[0][1]) if ocr_regs else None
    csd = decode_csd(csd_regs[0][1]) if csd_regs else None
    if csd is not None and not csd["crc7_ok"]:
        raise CardRowsRefused("%s:%d: the CSD fails its own CRC-7" % (base, csd_regs[0][0]))
    cls = card_class(ocr, csd) if (ocr is not None or csd is not None) else "unknown"
    if cls == "unknown":
        unread("class", "no OCR/CSD pair that names a capacity")
    else:
        answers["class"] = "CLASS_" + cls
        cite["class"] = "%s: %s" % (base, ", ".join(
            x for x in ("REG-OCR line %d CCS=%d" % (ocr_regs[0][0], ocr["ccs"]) if ocr else "",
                        "REG-CSD line %d capacity %d MB" % (csd_regs[0][0], csd["capacity_mb"]) if csd and csd.get("capacity_mb") is not None else "")
            if x))

    # never format: a census does not say. The expectation table and the floor do.
    floor = set(expect.get("never_format_floor", [])) | set(NEVER_FORMAT_FLOOR)
    known = expect.get("cards", {}).get(cid["psn_hex"])
    if cid["psn_hex"] in floor or (known or {}).get("flags", {}).get("never_format"):
        answers["never format"], cite["never format"] = "NEVER_FORMAT", "catalog_expect.json never-format flag or floor for PSN %s (not the transcript)" % cid["psn_hex"]
    elif known is not None:
        answers["never format"], cite["never format"] = "MAY_FORMAT", "catalog_expect.json lists PSN %s without a never-format flag (not the transcript)" % cid["psn_hex"]
    else:
        answers["never format"], cite["never format"] = "NEVER_FORMAT", "PSN %s is not in catalog_expect.json: held back from formatting until a person says otherwise" % cid["psn_hex"]
        unknown.append("never format: PSN %s is not in catalog_expect.json; the row says NEVER_FORMAT until a person decides" % cid["psn_hex"])
    card_id = "$%02X_%s_%s_%s_%d%02d" % (cid["mid"], cid["pnm"].rstrip(), cid["prv"], cid["psn_hex"], cid["year"], cid["month"])
    return {"key": tuple(raw[0:8] + raw[9:13]), "answers": answers, "cite": cite, "unknown": unknown, "card_id": card_id,
            "source": base, "cid_line": cid_line, "raw": raw, "psn": cid["psn_hex"]}


def cards_rows_text(rows, table_count):
    out = ["' Candidate isp_rt_cards.spin2 rows -- generated by tools/catalog_generate.py cards-rows from census transcripts.",
           "' Every value is read from the transcript line cited beside it; a value no line states is EXPECT_UNKNOWN or",
           "' CLASS_UNKNOWN, never a guess. These are the DRIVER'S verdicts on the card (the 'baseline: driver verdict' kind):",
           "' review each one before it enters the table. Key = CID MID, OID, PNM, then PSN (the PRV is not part of it).",
           "' To add a row: put its two BYTE lines after the last entry of cardTable, add its name line to the names DAT and an",
           "' argument to cardName()'s lookupz, and set CARD_COUNT to %d." % (table_count + len(rows)), ""]
    for i, row in enumerate(rows):
        out.append("  ' %d: CARD-ID %s, from %s" % (table_count + i, row["card_id"], row["source"]))
        out.append("  '    key ......... CID %s, %s:%d REG-CID" % (_bytes_line(row["raw"]), row["source"], row["cid_line"]))
        for column in ROW_COLUMNS:
            out.append("  '    %s %s: %s" % ((column + " ").ljust(13, "."), row["answers"][column], row["cite"][column]))
        out.append("  '    name line ... nameCard%s  BYTE    \"%s\", 0" % (row["psn"], row["card_id"]))
        out.append("                BYTE    " + ", ".join("$%02X" % b for b in row["key"]))
        out.append("                BYTE    " + ", ".join(row["answers"][c] for c in ROW_COLUMNS))
        out.append("")
    return "\n".join(out) + "\n"


def cmd_cards_rows(args):
    expect = load_expect(args.expect)
    table = parse_cards_table(args.table)
    by_key = {key: (answers, n) for key, answers, n in table}
    rows, seen = [], {}
    for path in args.transcripts:
        row = card_row(path, expect)
        before = seen.get(row["key"])
        if before is not None:
            diffs = ["%s: %s in %s, %s in %s" % (c, before["answers"][c], before["source"], row["answers"][c], row["source"])
                     for c in ROW_COLUMNS if before["answers"][c] != row["answers"][c]]
            if diffs:
                raise CardRowsRefused("%s and %s name the same card (PSN %s) and give different rows: %s"
                                      % (before["source"], row["source"], row["psn"], "; ".join(diffs)))
            continue
        seen[row["key"]] = row
        rows.append(row)
    new_rows, kept = [], []
    for row in rows:
        have = by_key.get(row["key"])
        if have is None:
            new_rows.append(row)
            continue
        answers, line = have
        diffs = []
        for column in ROW_COLUMNS:
            census = row["answers"][column]
            if census in ("EXPECT_UNKNOWN", "CLASS_UNKNOWN"):
                continue                                # the census states nothing: no conflict with a value held by the table
            if ROW_SYMBOLS[column][census] != ROW_SYMBOLS[column][answers[column]]:
                diffs.append("%s: table %s (%s:%d), census %s (%s)" % (column, answers[column], os.path.basename(args.table),
                                                                     line, census, row["cite"][column]))
        if diffs:
            raise CardRowsRefused("PSN %s is already in %s with different values: %s" % (row["psn"], os.path.basename(args.table), "; ".join(diffs)))
        kept.append(row)
    for row in new_rows:
        for note in row["unknown"]:
            print("UNKNOWN: PSN %s %s" % (row["psn"], note))
    for row in kept:
        print("KEPT: PSN %s is already in the table with the same values; no row written" % row["psn"])
    if not new_rows:
        print("cards-rows: no new row; nothing written")
        return 0
    write_text(os.path.abspath(args.out), cards_rows_text(new_rows, len(table)))
    print("cards-rows: wrote %d candidate row(s) to %s" % (len(new_rows), args.out))
    return 0


def cmd_generate(args):
    expect = load_expect(args.expect)
    catalog_dir = args.catalog_dir
    out_dir = os.path.join(catalog_dir, "_generated")
    cards = collect_cards(catalog_dir)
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
    notes_text = build_notes(summaries, august, notes_rows, expect)
    write_text(os.path.join(out_dir, "CARD-STATE.generated.md"), build_state_doc(summaries, august, drivers, notes_text))
    write_text(os.path.join(out_dir, "CARD-STATE-NOTES.generated.md"), notes_text)
    write_text(os.path.join(out_dir, "behaviour-candidates.md"), behaviour_doc(summaries + partial, expect))
    write_text(os.path.join(out_dir, "isp_rt_cards.candidates.txt"), isp_rows(summaries, expect))
    write_text(os.path.join(out_dir, "high-speed-candidates.md"), hs_doc(summaries, expect.get("cards", {})))
    slim = []
    for s in summaries + partial:
        item = {k: v for k, v in s.items() if k not in ("census", "cold")}
        item["decoded"] = json.loads(json.dumps(s["decoded"], default=str))
        slim.append(item)
    write_text(os.path.join(out_dir, "cards.json"), json.dumps(slim, indent=1, sort_keys=True, default=str) + "\n")
    print("generated %d card row(s), %d card(s) without a census transcript, into %s"
          % (len(summaries), len(partial), out_dir))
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
        with open(os.path.join(out_dir, "CARD-STATE.generated.md"), encoding="utf-8") as handle:
            generated_state = handle.read()
        write_text(os.path.join(args.cards_dir, "CARD-STATE.md"), generated_state)
        write_text(os.path.join(args.cards_dir, "CARD-STATE-NOTES.md"), notes_text)
        print("wrote CARD-STATE.md and CARD-STATE-NOTES.md under %s" % args.cards_dir)
    return 0


def cmd_expect_get(args):
    expect = load_expect(args.expect)
    psn = norm_psn(args.psn)
    card = expect.get("cards", {}).get(psn)
    floor = set(expect.get("never_format_floor", [])) | set(NEVER_FORMAT_FLOOR)
    print("known=%d" % (1 if card else 0))
    print("never_format_floor=%d" % (1 if psn in floor else 0))
    if card:
        flags = card.get("flags", {})
        print("name=%s" % card.get("name", ""))
        print("scope=%s" % card.get("scope", "full"))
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
    if f.get("psn"):
        print(f["psn"])
    return 0


def cmd_facts(args):
    for key, value in facts_of(args.step, args.log).items():
        print("%s=%s" % (key, value))
    return 0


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
    c.add_argument("--exit", type=int, default=0)
    c.add_argument("--cold-log", default=None)
    c.add_argument("--census-log", default=None, help="the step 4 transcript, which step 5 is judged against")
    c.add_argument("--expect", default=EXPECT_PATH)
    fg = sub.add_parser("figures")
    fg.add_argument("transcripts", nargs="+", help="SD_performance_benchmark transcripts, one card and one clock each")
    fg.add_argument("--out", default=FIGURES_PATH)
    fg.add_argument("--sealed-md5", action="append", default=[], help="an md5 of the sealed build; repeat for each clock's binary")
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
