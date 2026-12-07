#!/usr/bin/env python3
"""Tests for catalog_generate.py and catalog_expect_build.py.

Run:  python3 -I tools/test_catalog_generate.py

The oracles are not the decoder's own output. They are (1) register dumps and decoded values that
DOCs/cards/CARD-STATE.md already states for the 35 censused cards (PSN, manufacturing date, silicon
key, pre-2.0 split), (2) the sector counts the August census itself printed (the "C1:" lines of
tools/logs/census_drawer35_260824.log, when that log is present), (3) values worked by hand from the
SD Physical Layer spec tables, and (4) the CRC7 check values of CMD0 and CMD8.
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction

import warnings

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# The assertions below read small generated files in one expression; the interpreter closes them at once, and
# unittest's default of reporting that would bury the result lines.
warnings.simplefilter("ignore", ResourceWarning)


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


CG = load("catalog_generate")
EB = load("catalog_expect_build")

VIOLET = {
    "CID": "$12 $34 $56 $41 $53 $54 $43 $00 $20 $00 $00 $0F $14 $01 $76 $4D",
    "CSD": "$40 $0E $00 $32 $5B $59 $00 $01 $D1 $EB $7F $80 $0A $40 $00 $A1",
    "SCR": "$02 $C5 $84 $83 $00 $00 $00 $00",
}
CLOUDISK = {   # CSD version 1.0, SDSC, SD_SPEC 1
    "CID": "$05 $00 $0C $61 $73 $64 $66 $67 $22 $00 $00 $16 $80 $01 $9B $00",
    "CSD": "$00 $0E $00 $32 $5B $5A $83 $BF $DD $FF $FF $9F $0A $80 $40 $00",
    "SCR": "$01 $85 $00 $00 $00 $00 $00 $00",
}
IDENTIFY_OTHER_CID = "$AD $4C $53 $55 $53 $44 $30 $30 $20 $35 $84 $1E $2E $A1 $97 $27"   # an August card's CID (the Amazon Basics, table row 9 since 2026-12-01); every use replaces its PSN, so table membership does not matter here
VIOLET_SDSTAT_LO = ("$00 $00 $00 $00 $08 $00 $00 $00 $04 $04 $90 $00 $08 $0A $39 $1E $00 $08 $00 $00 $00 $01 $00 $00 "
                    "$00 $00 $00 $00 $00 $00 $00 $00")


def b(text):
    return CG.reg_bytes(text)


AUGUST_ARCHIVE = os.path.join(ROOT, "DOCs", "cards", "archive", "catalog-2026-08-24")

# The four stage-4 rows of the August DOCs/cards/CARD-STATE.md, copied as they stand there (the D1 cards of plan
# section 4.2). A fixture, not a read of the tree's file, which generate --write replaces.
AUGUST_STAGE4_ROWS = """\
| Lexar Silver Plus 128GB | `$AD_LX128_2.2` | `$300ED3B0` | 2026/2 | **stage4** | -7 | 0 | 0/0 | $00/$00 | 0/0 | 2/3 |
| Amazon Basics 64GB SDXC | `$AD_USD00_2.0` | `$35841E2E` | 2025/7 | **stage4** | -7 | 0 | 0/0 | $00/$00 | 0/0 | 2/3 |
| Lexar Silver Plus 128GB | `$AD_LX128_2.2` | `$300ED10C` | 2026/2 | **stage4** | -7 | 0 | 0/0 | $00/$00 | 0/0 | 2/3 |
| Lexar Blue MicroSD XC A2 128GB | `$C9_MSSD0_6.1` | `$34490F1E` | 2025/4 | **stage4** | -7 | 0 | 0/0 | $00/$00 | 0/0 | 2/3 |
"""


def august_doc(name):
    """The August copy of a document the generator publishes: the archive's (plan section 2) once it exists, else the
    document in the tree. Before the archive exists the tree's copy is the August one, because generate --write and figures
    --write both refuse without the archive; after it, the tree's copy may be a regenerated one, and is not an oracle."""
    if name == "SD-CARD-PERFORMANCE.md":
        found = sorted(p for p in (os.path.join(AUGUST_ARCHIVE, n) for n in
                                   (os.listdir(AUGUST_ARCHIVE) if os.path.isdir(AUGUST_ARCHIVE) else []))
                       if re.fullmatch(r"SD-CARD-PERFORMANCE.*\.md", os.path.basename(p)))
        return found[0] if found else os.path.join(ROOT, "DOCs", name)
    archived = os.path.join(AUGUST_ARCHIVE, name)
    return archived if os.path.isfile(archived) else os.path.join(ROOT, "DOCs", "cards", name)


class Decoders(unittest.TestCase):
    def test_bits_counts_from_the_top_byte(self):
        reg = [0x80, 0x01]
        self.assertEqual(CG.bits(reg, 15, 15), 1)
        self.assertEqual(CG.bits(reg, 0, 0), 1)
        self.assertEqual(CG.bits(reg, 15, 8), 0x80)
        self.assertEqual(CG.bits(reg, 7, 0), 0x01)
        with self.assertRaises(ValueError):
            CG.bits(reg, 16, 0)

    def test_crc7_reproduces_the_command_check_values(self):
        # On the wire the check byte is crc7 << 1 | 1: CMD0 is $95 and CMD8 (arg $1AA) is $87, so crc7 is $4A and $43
        # (the values the census's self-check uses).
        self.assertEqual(CG.crc7([0x40, 0, 0, 0, 0]), 0x4A)
        self.assertEqual(CG.crc7([0x48, 0, 0, 1, 0xAA]), 0x43)
        self.assertEqual(CG.crc7([0x40, 0, 0, 0, 0]) << 1 | 1, 0x95)
        self.assertEqual(CG.crc7([0x48, 0, 0, 1, 0xAA]) << 1 | 1, 0x87)

    def test_cid_violet(self):
        cid = CG.decode_cid(b(VIOLET["CID"]))
        self.assertEqual(cid["mid"], 0x12)
        self.assertEqual(cid["oid"], "\x34\x56")
        self.assertEqual(cid["pnm"].rstrip("\x00"), "ASTC")
        self.assertEqual(cid["prv"], "2.0")
        self.assertEqual(cid["psn_hex"], "00000F14")
        self.assertEqual((cid["year"], cid["month"]), (2023, 6))
        self.assertTrue(cid["crc7_ok"])
        self.assertEqual(cid["end_bit"], 1)

    def test_cid_with_a_dummy_crc_is_flagged(self):
        cid = CG.decode_cid(b(CLOUDISK["CID"]))
        self.assertEqual(cid["crc7"], 0)
        self.assertFalse(cid["crc7_ok"])
        self.assertEqual(cid["pnm"], "asdfg")
        self.assertEqual((cid["year"], cid["month"]), (2025, 11))

    def test_csd_version_2_capacity_and_speed(self):
        csd = CG.decode_csd(b(VIOLET["CSD"]))
        self.assertEqual(csd["version"], "2.0")
        self.assertEqual(csd["c_size"], 0x01D1EB)
        self.assertEqual(csd["capacity_mb"], 59638)          # the census printed "59_638MB"
        self.assertEqual(csd["capacity_sectors"], 59638 * 2048)
        self.assertEqual(csd["tran_speed_hz"], 25_000_000)   # $32 = 0_0110_010b, Table 5-6
        self.assertEqual(csd["perm_write_protect"], 0)
        self.assertTrue(csd["crc7_ok"])

    def test_csd_version_1_capacity(self):
        csd = CG.decode_csd(b(CLOUDISK["CSD"]))
        self.assertEqual(csd["version"], "1.0")
        self.assertEqual(csd["read_bl_len"], 10)
        self.assertEqual(csd["c_size"], 3839)
        self.assertEqual(csd["c_size_mult"], 7)
        # (3839 + 1) * 2^(7+2) blocks of 2^10 bytes, worked by hand from section 5.3.2
        self.assertEqual(csd["capacity_bytes"], 3840 * 512 * 1024)
        self.assertEqual(csd["capacity_mb"], 1920)

    def test_tran_speed_codes(self):
        self.assertEqual(CG._tran_speed_hz(0x32), 25_000_000)
        self.assertEqual(CG._tran_speed_hz(0x5A), 50_000_000)
        self.assertEqual(CG._tran_speed_hz(0x0B), 100_000_000)    # 0_0001_011b: 1.0 x 100 Mbit/s
        self.assertEqual(CG._tran_speed_hz(0x2B), 200_000_000)    # 0_0101_011b: 2.0 x 100 Mbit/s
        self.assertIsNone(CG._tran_speed_hz(0x00))                # reserved time value

    def test_scr_violet(self):
        scr = CG.decode_scr(b(VIOLET["SCR"]))
        self.assertEqual(scr["sd_spec"], 2)
        self.assertEqual((scr["sd_spec3"], scr["sd_spec4"], scr["sd_specx"]), (1, 1, 2))
        self.assertEqual(scr["spec_version"], "6.XX")        # identify prints "SD 6.x" for this card
        self.assertEqual(scr["sd_security"], 4)
        self.assertEqual(scr["sd_bus_widths"], 5)
        self.assertEqual(scr["cmd_support"], 0b00011)
        self.assertEqual(scr["cmd23"], 1)
        self.assertEqual(scr["cmd20"], 1)

    def test_cmd_support_is_five_bits_scr_36_to_32(self):
        # Byte 3 = $E3: its top three bits ([39:37]) are SD_SPECX's low bits and a reserved bit, NOT command
        # support. CMD_SUPPORT is [36:32] = 00011.
        scr = CG.decode_scr(b("$02 $35 $80 $E3 $00 $00 $00 $00"))
        self.assertEqual(scr["cmd_support"], 0b00011)
        self.assertEqual(scr["sd_specx"] & 0b11, 0b11)       # bits [39:38] are SD_SPECX's low two bits
        full = CG.decode_scr(b("$02 $35 $80 $1F $00 $00 $00 $00"))
        self.assertEqual(full["cmd_support"], 0b11111)
        self.assertEqual(len(full["cmd_support_names"]), 5)
        only34 = CG.decode_scr(b("$02 $35 $80 $04 $00 $00 $00 $00"))
        self.assertEqual(only34["cmd_support_names"], ["CMD48/49 Extension Register Single Block"])
        self.assertEqual(only34["cmd23"], 0)

    def test_scr_spec_one_card(self):
        scr = CG.decode_scr(b(CLOUDISK["SCR"]))
        self.assertEqual(scr["sd_spec"], 1)
        self.assertEqual(scr["spec_version"], "1.10")

    def test_ocr(self):
        ocr = CG.decode_ocr(b("$C0 $FF $80 $00"))
        self.assertEqual(ocr["ccs"], 1)
        self.assertTrue(ocr["powerup_done"])                 # bit 31 set: the power-up routine is finished (Table 5-1)
        self.assertFalse(CG.decode_ocr(b("$40 $FF $80 $00"))["powerup_done"])   # bit 31 clear: still powering up
        self.assertNotIn("busy_clear", ocr)
        self.assertEqual(ocr["s18a"], 0)
        self.assertEqual(ocr["voltages"][0], "2.7-2.8")
        self.assertEqual(len(ocr["voltages"]), 9)
        sdsc = CG.decode_ocr(b("$80 $FF $80 $00"))
        self.assertEqual(sdsc["ccs"], 0)

    def test_sd_status_violet(self):
        sd = CG.decode_sdstat(b(VIOLET_SDSTAT_LO) + [0] * 32)
        self.assertEqual(sd["speed_class"], 10)
        self.assertEqual(sd["au_size"], "4 MB")
        self.assertEqual(sd["uhs_speed_grade"], 3)           # the card is sold as U3 ...
        self.assertEqual(sd["video_speed_class"], 30)        # ... and V30
        self.assertEqual(sd["performance_move"], 4)

    def test_card_class(self):
        v = CG.decode_csd(b(VIOLET["CSD"]))
        self.assertEqual(CG.card_class(CG.decode_ocr(b("$C0 $FF $80 $00")), v), "SDXC")
        self.assertEqual(CG.card_class(CG.decode_ocr(b("$80 $FF $80 $00")), CG.decode_csd(b(CLOUDISK["CSD"]))), "SDSC")

    def test_card_class_takes_the_sdxc_boundary_from_the_specification(self):
        # Part 1 5.3.3: "The Minimum user area size of SDXC Card is 67,108,864 sectors (32GB). The Minimum value of C_SIZE
        # for SDXC in CSD Version 2.0 is 00FFFFh (65535)." The violet card's CSD with C_SIZE [69:48] (byte 7's low six bits,
        # bytes 8 and 9) replaced, and its CRC-7 computed again
        def csd_with_c_size(c_size):
            reg = b(VIOLET["CSD"])
            reg[7] = (reg[7] & 0xC0) | ((c_size >> 16) & 0x3F)
            reg[8], reg[9] = (c_size >> 8) & 0xFF, c_size & 0xFF
            reg[15] = (CG.crc7(reg[:15]) << 1) | 1
            csd = CG.decode_csd(reg)
            self.assertEqual(csd["c_size"], c_size)
            self.assertTrue(csd["crc7_ok"])
            return csd
        ocr = CG.decode_ocr(b("$C0 $FF $80 $00"))
        below, minimum = csd_with_c_size(0x00FF5F), csd_with_c_size(0x00FFFF)
        self.assertEqual(below["capacity_sectors"], (0xFF5F + 1) * 1024)
        self.assertEqual(minimum["capacity_sectors"], 67_108_864)
        self.assertEqual(minimum["capacity_mb"], 32768)
        self.assertEqual(CG.card_class(ocr, below), "SDHC")
        self.assertEqual(CG.card_class(ocr, minimum), "SDXC")
        self.assertEqual(CG.card_class(ocr, csd_with_c_size(0x00FFFE)), "SDHC")
        # C_SIZE $3F_FFFF is past the SDXC maximum: the driver gives no size, and the class is not known
        self.assertEqual(CG.card_class(ocr, csd_with_c_size(0x3FFFFF)), "unknown")
        self.assertEqual(CG.card_class(ocr, csd_with_c_size(0x3FFEFF)), "SDXC")
        self.assertEqual(CG.SDXC_MIN_SECTORS, 67_108_864)
        # and the boundary is SD_card_identify's own
        with open(os.path.join(ROOT, "src", "UTILS", "SD_card_identify.spin2"), encoding="utf-8") as handle:
            self.assertIn("csdSectors +>= 67_108_864", handle.read())

    def test_wrong_lengths_are_refused(self):
        for func, n in ((CG.decode_cid, 15), (CG.decode_csd, 17), (CG.decode_scr, 7), (CG.decode_ocr, 3), (CG.decode_sdstat, 32)):
            with self.assertRaises(ValueError):
                func([0] * n)

    def test_the_drivers_warning_and_capability_bits_are_the_generators(self):
        # the generator's copy of CW_* and CC_* is held to the driver's CON block, as the table's symbols are to its own
        with open(DRIVER_SOURCE, encoding="utf-8") as handle:
            text = handle.read()
        for name in ("CW_NO_DATA_CRC", "CW_NO_CMD_CRC", "CC_CMD23_SUPPORTED", "CC_CRC_SUPPORTED"):
            m = re.findall(r"(?m)^\s+%s\s*=\s*\$([0-9A-Fa-f]+)\b" % name, text)
            self.assertEqual(len(m), 1, name)
            self.assertEqual(int(m[0], 16), getattr(CG, name), name)

    def test_a_reserved_or_undefined_field_is_never_printed_as_a_value(self):
        self.assertEqual(CG.tran_speed_text(None, 0x00), "reserved ($00)")
        self.assertEqual(CG.tran_speed_text(25_000_000, 0x32), "25000000 Hz")
        self.assertEqual(CG.sdstat_text({"speed_class": None, "speed_class_code": 5, "uhs_speed_grade": 0, "video_speed_class": 0,
                                         "au_size": "4 MB"}), "C? (reserved 5) U none V none AU 4 MB")
        self.assertEqual(CG.sdstat_text({"speed_class": 10, "speed_class_code": 4, "uhs_speed_grade": 2, "video_speed_class": 7,
                                         "au_size": "4 MB"}), "C10 U? (reserved 2) V? (reserved 7) AU 4 MB")
        self.assertEqual(CG.sdstat_text({"speed_class": 10, "speed_class_code": 4, "uhs_speed_grade": 3, "video_speed_class": 30,
                                         "au_size": "4 MB"}), "C10 U3 V30 AU 4 MB")
        self.assertEqual(CG.mdt_text({"year": 2023, "month": 6}), "2023/6")
        for month in (0, 13, 15):
            self.assertEqual(CG.mdt_text({"year": 2023, "month": month}), "2023/%d (date invalid)" % month)
        self.assertEqual(CG.mdt_text(None), "?")

    def test_strict_reg_never_shortens_a_damaged_line(self):
        self.assertEqual(CG.reg_bytes("$12 $34Z $123 $4"), [0x12, 0x34, 0x12])            # the lenient reader, for typed text only
        self.assertIsNone(CG.strict_reg("$12 $34Z $123 $4"))
        self.assertIsNone(CG.strict_reg("$12 $34", 4))
        self.assertEqual(CG.strict_reg("$12 $34", 2), [0x12, 0x34])


class AugustOracles(unittest.TestCase):
    """Every card in CARD-STATE.md: the decoders must agree with what the document's table says."""

    @classmethod
    def setUpClass(cls):
        cls.state = CG.parse_card_state(august_doc("CARD-STATE.md"))
        log = os.path.join(HERE, "logs", "census_drawer35_260824.log")
        cls.c1 = {}
        if os.path.isfile(log):
            for line in CG.read_lines(log):
                m = re.match(r"^C1: (\S+) ([0-9_]+)MB SN:\$([0-9A-Fa-f_]+)", line)
                if m:
                    cls.c1[m.group(3).replace("_", "").upper()] = CG.num(m.group(2))

    def test_table_has_every_card(self):
        self.assertEqual(len(self.state["order"]), 35)

    def test_cid_matches_the_table(self):
        checked = 0
        for psn, row in self.state["rows"].items():
            regs = self.state["regs"].get(psn, {})
            raw = b(regs.get("CID", ""))
            if len(raw) != 16 or not any(raw):
                continue
            cid = CG.decode_cid(raw)
            cells = row["cells"]
            self.assertEqual(cid["psn_hex"], psn)
            self.assertEqual("%d/%d" % (cid["year"], cid["month"]), cells[3].strip(), psn)
            key = "$%02X_%s_%s" % (cid["mid"], cid["pnm"].rstrip("\x00 "), cid["prv"])
            self.assertEqual(key, cells[1].strip("`"), psn)
            checked += 1
        self.assertGreaterEqual(checked, 34)

    def test_august_pre_2_0_label_is_sd_spec_1_and_no_card_is_sd_spec_0(self):
        # August labelled a card "pre-2.0" when SD_SPEC < 2. The driver asks every card at SD_SPEC >= 1, so the
        # three labelled cards (all SD_SPEC 1) were never asked, and no censused card has SD_SPEC 0.
        labelled = set()
        for psn, row in self.state["rows"].items():
            scr = b(self.state["regs"].get(psn, {}).get("SCR", ""))
            if len(scr) == 8 and any(scr):
                spec = CG.decode_scr(scr)["sd_spec"]
                self.assertNotEqual(spec, 0, psn)
                self.assertEqual(spec < 2, re.sub(r"\*", "", row["cells"][4]) == "pre-2.0", psn)
                if spec == 1:
                    labelled.add(psn)
        self.assertEqual(labelled, {"00001680", "00019B39", "000001F4"})

    def test_census_sector_counts_agree_for_csd_v2_cards(self):
        if not self.c1:
            self.skipTest("tools/logs/census_drawer35_260824.log is not in this checkout")
        checked = 0
        for psn, mb in self.c1.items():
            csd = b(self.state["regs"].get(psn, {}).get("CSD", ""))
            if len(csd) != 16:
                continue
            dec = CG.decode_csd(csd)
            if dec["structure"] == 1:
                self.assertEqual(dec["capacity_mb"], mb, psn)
                checked += 1
        self.assertGreaterEqual(checked, 25)

    def test_warn_column_marks_the_dummy_crc_cards(self):
        dummy = {psn for psn, row in self.state["rows"].items() if int(row["cells"][8][1:3], 16) & 4}
        self.assertEqual(dummy, {"00001680", "00019B39", "000001F4"})


# --- synthetic transcripts ---------------------------------------------------------------------

def cog(lines, ts="2026-11-20T10:00:00.000"):
    return "\n".join("[%s] Cog0  %s" % (ts, line) for line in lines) + "\n"


def identify_text(psn="00000F14", warnings="$00", caps="$08", tries=1, last="$01", notes=0, fs="FAT32",
                  clock=300000000, cid_status=0, instrument="instrument ok", stop_status=0, crc_on=0, mid_match=1,
                  csd_status=0, cmd12="$FF", cid=None, replies="$FFFF_FF01", scr_status=0,
                  sdstatus=0, sector0=0, vbr="0"):
    """An identify transcript of the shape SD_card_identify.spin2 prints (test_identify_fixture_lines_have_the_programs_own_keys
    holds every machine line of it to the program's format strings and to the order its header lists). cid_status is the CID
    read's status: not 0 prints CID-READ and withholds REG-CID, L1 and the key lines. csd_status likewise for the CSD, and
    scr_status for the SCR (SCR-READ in place of REG-SCR, "SD ?" on L1). sdstatus not 0 prints L2's "(ACMD13 unavailable)"
    form; sector0 not 0 leaves sector 0 unread (LAYOUT lba0=unread, vbr skipped); vbr is the boot sector read's status text
    ("0", "skipped" or a code). cid is the CID's 16 bytes as "$hh ..." text, the violet card's with the PSN given by default.
    tries, replies and last are the init replies line's."""
    # The violet card's own CID for its own serial number. Another serial number gets another card's CID with that serial
    # number: the violet card's first eight bytes are those of the never-format $0000_0E2F row, and a CID that shares them
    # without being a table row is a near miss the card gate refuses.
    cid_text = cid or cid_with_psn(psn, VIOLET["CID"] if psn == "00000F14" else IDENTIFY_OTHER_CID)
    raw = CG.reg_bytes(cid_text)
    pnm_bytes = raw[3:8]
    pnm = _sanitized(pnm_bytes)
    oid = _sanitized(raw[1:3])
    psn_hex = "%08X" % int.from_bytes(bytes(raw[9:13]), "big")
    year, month = 2000 + ((raw[13] & 0x0F) << 4) + (raw[14] >> 4), raw[14] & 0x0F
    crc_ok = 1 if raw[15] == (CG.crc7(raw[:15]) << 1) | 1 else 0
    csd_text, scr_text = VIOLET["CSD"], VIOLET["SCR"]
    csd_ok = csd_status == 0
    lines = ["CLOCK: %d" % clock,
             "init replies: CMD12 %s, CMD0 tries %d replies %s last %s, probe $0000_0000" % (cmd12, tries, replies, last),
             "init notes: count %d, last cause 0 on CMD0 byte $00, busy waits before a command 0" % notes]
    if cid_status == 0:
        lines.append("  REG-CID: " + cid_text)
    else:
        lines.append("CID-READ: status=%d" % cid_status)
    lines.append("  REG-SCR: " + scr_text if scr_status == 0 else "SCR-READ: status=%d" % scr_status)
    lines.append("  REG-CSD: " + csd_text if csd_ok else "CSD-READ: status=%d" % csd_status)
    if cid_status == 0:
        lines.append("REG-CRC7: cid=%d csd=%d" % (crc_ok, 1 if csd_ok else -1))
    if sector0 != 0:
        vbr, fs = "skipped", "Unread"                     # the program's fsUnread text on L1
    lines += ["LAYOUT: lba0=mbr p1_type=$0C p1_start=$00002000 p1_start_ok=1" if sector0 == 0
              else "LAYOUT: lba0=unread p1_type=$00 p1_start=$00000000 p1_start_ok=0",
              "ID-READ: cid=%d scr=%d csd=%d sdstatus=%d sector0=%d vbr=%s mid_match=%d"
              % (cid_status, scr_status, csd_status, sdstatus, sector0, vbr, mid_match)]
    if cid_status == 0:
        lines.append("L1: MID $%02X (vendor guess: %s) %s SDXC claimed 58GB [%s] %s rev2.0 SN:%s %d/%02d"
                     % (raw[0], {0x12: "Gigastone OEM", 0xAD: "Longsys/Lexar"}.get(raw[0], "Unknown"), pnm, fs,
                        "SD 6.x" if scr_status == 0 else "SD ?", "$%s_%s" % (psn_hex[:4], psn_hex[4:]), year, month))
    else:
        lines.append("CID unreadable: L1 and the catalog key lines are withheld")
    lines += ["L2: Class 10, U3, V30, SPI 25000 kHz  [P2FMTER]" if sdstatus == 0
              else "L2: SPI 25000 kHz  [P2FMTER]  (ACMD13 unavailable)",
              "L3: CSD claims TRAN_SPEED = 25 MHz (raw $32); cardWarnings() = %s" % warnings if csd_ok
              else "L3: CSD unread; cardWarnings() = %s" % warnings,
              "L4: command-CRC ENFORCES (probe=1); capabilities=%s, warnings=%s" % (caps, warnings),
              "  CRC-SCAN: probe=1 verdict=ENFORCES caps=%s warnings=%s" % (caps, warnings)]
    if cid_status == 0:
        lines += ["  SILICON-KEY: $%02X_%s_2.0" % (raw[0], pnm),
                  "  CARD-ID: $%02X_%s_2.0_%s_%d%02d" % (raw[0], pnm, psn_hex, year, month),
                  "CATALOG-CARD: tool=card_identify drv=1.8.0 mid=$%02X pnm=%s prv=2.0 psn=$%s mdt=%d/%d sysclk=%d spi_hz=25000000 "
                  "oid=%s pnm_hex=%s csd_sectors=%d csd_status=%d cid_crc7=%d mdt_ok=1"
                  % (raw[0], pnm, psn_hex, year, month, clock, oid, "".join("%02X" % x for x in pnm_bytes),
                     59638 * 2048 if csd_ok else 0, csd_status, crc_ok)]
    lines += ["IDENTIFY-RESULT: answers=%d init_status=0" % (1 if cid_status == 0 else 0),
              "STOP: status=%d crc_on_after_stop=%d" % (stop_status, crc_on),
              instrument, "END_SESSION"]
    return cog(lines)


def _sanitized(field):
    """The name SD_card_identify.sanitizeName makes of a CID text field: the space and NUL padding cut, then printable ASCII
    other than space and '_' as it is and any other byte '?'; an all-padding field is '-'."""
    kept = list(field)
    while kept and kept[-1] in (0, 0x20):
        kept.pop()
    if not kept:
        return "-"
    return "".join(chr(x) if 0x21 <= x <= 0x7E and x != 0x5F else "?" for x in kept)


DRIVER_SOURCE = os.path.join(ROOT, "src", "micro_sd_fat32_fs.spin2")
_HS_HEAD = ["  [do_attempt_high_speed] Attempting high-speed mode...",
            "  [probeHighSpeed] Checking card capabilities...",
            "  [probeHighSpeed] SD_SPEC=2",
            "  [probeHighSpeed] Card is SD 1.10 or later - CMD6 supported"]


def hs_trace(kind):
    """The driver's DEBUG[CH_HSPEED] lines for one outcome of attemptHighSpeed(), in the order and the words the driver
    prints them (test_trace_fixtures_are_the_drivers_own_lines holds every one of them to src/micro_sd_fat32_fs.spin2).
    kinds: declined, undetermined, baseline, switch_failed, verify_failed, mismatch, verified."""
    if kind == "declined":
        return _HS_HEAD + ["  [probeHighSpeed] High-speed function not supported",
                           "  [do_attempt_high_speed] Card does not support high-speed"]
    if kind == "undetermined":
        return _HS_HEAD[:2] + ["  [probeHighSpeed] Failed to read SCR: -7",
                               "  [do_attempt_high_speed] Could not determine high-speed support"]
    supported = _HS_HEAD + ["  [probeHighSpeed] High-speed (50 MHz) IS SUPPORTED"]
    if kind == "baseline":
        return supported + ["  [do_attempt_high_speed] Baseline read FAILED at current speed"]
    switching = supported + ["  [applyHighSpeed] Sending CMD6 switch command..."]
    if kind == "switch_failed":
        return switching + ["  [applyHighSpeed] CMD6 switch failed: -7", "  [do_attempt_high_speed] Failed to switch to high-speed"]
    switched = switching + ["  [applyHighSpeed] Successfully switched to high-speed mode",
                            "  [do_attempt_high_speed] SPI set to 40_000_000 Hz, verifying (read-only)..."]
    if kind == "verify_failed":
        return switched + ["  [do_attempt_high_speed] VERIFICATION FAILED (-4) - falling back to the default-mode rate"]
    if kind == "mismatch":
        return switched + ["  [do_attempt_high_speed] VERIFICATION FAILED (1) - falling back to the default-mode rate"]
    if kind == "verify_unusable":
        return supported + ["  [do_attempt_high_speed] Verify sector holds one byte value -- it cannot show a misaligned read"]
    if kind == "legacy_verify_failed":
        return switched + ["  [do_attempt_high_speed] Verify read FAILED at 50 MHz - falling back to the default-mode rate"]
    if kind == "legacy_mismatch":
        return switched + ["  [do_attempt_high_speed] VERIFICATION FAILED - 3 long mismatches",
                           "  [do_attempt_high_speed] Falling back to the default-mode rate"]
    if kind == "verified":
        return switched + ["  [do_attempt_high_speed] VERIFIED - high-speed mode ACTIVE at 40_000_000 Hz, read delay 4"]
    if kind == "legacy_verified":
        # both lines in the form archived census logs carry
        return switching + ["  [applyHighSpeed] Successfully switched to high-speed mode",
                            "  [do_attempt_high_speed] SPI set to 50 MHz, verifying (read-only)...",
                            "  [do_attempt_high_speed] VERIFIED - 50 MHz high-speed mode ACTIVE, read delay 4"]
    raise ValueError(kind)


def cmd6_status(supported):
    """A CMD6 switch-function status block (check mode, 64 bytes): function group 1 support bits (bits 415:400, bytes 12 and
    13) $8003 when High-Speed is supported, $8001 when it is not, function group 1 selection 1 or 0, data structure version 1
    (byte 17) and a maximum current of $0140 (bytes 0-1); every other byte zero."""
    status = [0] * 64
    status[0], status[1] = 0x01, 0x40
    status[12], status[13] = 0x80, (0x03 if supported else 0x01)
    status[16] = 0x01 if supported else 0x00
    status[17] = 0x01
    return status


def cmd6_status_declined(version=0):
    """The check-mode block a card that does not support High-Speed answers to the census's query for it, as the
    specification gives it (4.3.10.2): support bits $8001, the function group 1 selection $F (the selected function was
    invalid), a maximum current of 0 ("If one of the selected functions was wrong, the return value will be 0"), and
    the data structure version given."""
    status = [0] * 64
    status[12], status[13] = 0x80, 0x01
    status[16] = 0x0F
    status[17] = version
    return status


def cmd6_switch_result(result):
    """The block a card answers to the CMD6 mode 1 switch to High-Speed (4.3.10.3): support bits $8001, the function
    group 1 result given ($F: the selection was refused and nothing changed; 1: the card switched), data structure
    version 1, and a maximum current of 0 for a refusal or $0140 for a switch."""
    status = cmd6_status_declined(1)
    status[16] = result
    if result != 0x0F:
        status[0], status[1] = 0x01, 0x40
    return status


def dict_with(status, changes):
    """A copy of a 64-byte status with the bytes at the indexes in changes replaced."""
    out = list(status)
    for index, value in changes.items():
        out[index] = value
    return out


def census_text(hs_ok=1, hs_err=0, active=1, warnings=0, caps=8, crc_hs="0/0", flush=0, instrument="instrument ok", clock=320000000,
                trace="auto", traced=1, psn="$00000F14", cmd6="auto", asked=1, distinct="auto", csd_parsed=1, vbr="ok",
                omit=(), end=True, extra=(), stop=(0, 0, 0), cmd6sw="auto", arms=True, busy_field="busy_us"):
    """A census transcript of the shape SD_card_census.spin2 prints (extra: lines added before the verdict). trace names the driver's high-speed trace (hs_trace kinds;
    "auto" is verified for a card that switched and declined for one that did not; None prints no trace lines, as a build
    without SD_DBG_HSPEED). cmd6 is the card's own CMD6 status the instrument printed as REG-CMD6-LO / REG-CMD6-HI:
    "supported", "unsupported", "auto" (supported when the card switched) or None for none. cmd6sw is the answer to the switch
    the census asks of a card whose CMD6 status does not offer High-Speed, printed as REG-CMD6SW-LO / REG-CMD6SW-HI: a
    group 1 result (cmd6_switch_result()), "fail" for a CMD6SW-READ line of E_TIMEOUT, "unconfirmed" for one of
    E_IO_ERROR (the switch back not confirmed), None for none, or "auto" ($F, the refusal, for an unsupported cmd6 and
    none otherwise, as the census asks it). arms prints the CENSUS-ARMS line the census prints after CLOCK (False: a
    build before it). distinct is HS-VERIFY-SECTOR's
    distinct_bytes ("auto": 2 for a card that switched, none printed for one that did not). vbr is "ok", "skipped1",
    "skipped2" or None. csd_parsed 0 prints CARD-DRV's unknown form (with probe_status -6). stop is the STOP line's (status,
    crc_on_after_stop, hs_active_after_stop).
    omit names line prefixes left out, for the one-fault tests. The machine lines are built from the
    program's own format strings (instrument_line / instrument_parts), so a changed line breaks the fixture."""
    if trace == "auto":
        trace = "verified" if hs_ok else "declined"
    if cmd6 == "auto":
        cmd6 = "supported" if hs_ok else "unsupported"
    if distinct == "auto":
        distinct = 2 if hs_ok else None
    lines = ["CLOCK: %d" % clock]
    if arms:
        lines.append(instrument_line(CENSUS_SOURCE, "CENSUS-ARMS:", 1))
    for name, reg in (("CID", VIOLET["CID"]), ("CSD", VIOLET["CSD"]), ("SCR", VIOLET["SCR"]),
                      ("SDSTAT-LO", VIOLET_SDSTAT_LO), ("SDSTAT-HI", " ".join(["$00"] * 32))):
        lines.append("  REG-%s: %s" % (name, reg))
    if cmd6sw == "auto":
        cmd6sw = 0x0F if cmd6 == "unsupported" else None
    if cmd6 is not None:
        status = cmd6_status(cmd6 == "supported")
        for name, part in (("CMD6-LO", status[:32]), ("CMD6-HI", status[32:])):
            lines.append("  REG-%s: %s" % (name, " ".join("$%02X" % x for x in part)))
    if cmd6sw in ("fail", "unconfirmed"):
        lines.append(instrument_line(CENSUS_SOURCE, "%s-READ: status=", "CMD6SW", -1 if cmd6sw == "fail" else -7))
    elif cmd6sw is not None:
        answer = cmd6_switch_result(cmd6sw)
        for name, part in (("CMD6SW-LO", answer[:32]), ("CMD6SW-HI", answer[32:])):
            lines.append("  REG-%s: %s" % (name, " ".join("$%02X" % x for x in part)))
    lines += ["  REG-OCR: $C0 $FF $80 $00",
              instrument_line(CENSUS_SOURCE, "REG-CRC7:", 1, 1),
              (instrument_parts(CENSUS_SOURCE, ("CARD-DRV: sectors=", " csd_parsed=1"), 59638 * 2048, 25000000, 100, 128)
               if csd_parsed else instrument_line(CENSUS_SOURCE, "CARD-DRV: unknown", 59638 * 2048, -6)),
              "MBR-READ: status=0", "  REG-MBR-P1: $00 $00 $00 $00 $0C $00 $00 $00 $00 $08 $00 $00 $00 $00 $00 $00",
              "  REG-MBR-SIG: $55 $AA"]
    if vbr == "ok":
        lines.append(instrument_line(CENSUS_SOURCE, "VBR-READ: lba=", 2048, 0))
    elif vbr in ("skipped1", "skipped2"):
        with open(CENSUS_SOURCE, encoding="utf-8") as handle:
            literal = re.findall(r'@"(VBR-READ: skipped reason=%d)"', handle.read())[0]
        lines.append(fill_literal(literal, [int(vbr[-1])]))
    if trace:
        lines += hs_trace(trace)
    if distinct is not None:
        lines.append(instrument_line(CENSUS_SOURCE, "HS-VERIFY-SECTOR:", distinct))
    lines += [
        "CATALOG-CARD: tool=card_census drv=1.8.0 mid=$12 pnm=ASTC prv=2.0 psn=%s mdt=2023/6 sysclk=%d spi_hz=25000000" % (psn, clock),
        instrument_parts(CENSUS_SOURCE, ("CATALOG-ROW: instr=census op=capability", " hs_hz="),
                         hs_ok, asked, hs_err, active, traced, 43750000, 0, 0, warnings, caps),
        "CATALOG-ROW: instr=census op=probe miso_held=0 cmd0_resp=1 %s=%d crc_std=0/0 crc_hs=%s crc_post=0/0" % (busy_field, flush, crc_hs),
        "C4: read us  A(512/32K)=900/13_900  B=480/13_800  C=640/11_500"] + list(extra) + [
        instrument_line(CENSUS_SOURCE, "STOP:", *stop),
        instrument]
    if end:
        lines.append("END_SESSION")
    lines = [l for l in lines if not any(l.strip().startswith(p) for p in omit)]
    return cog([census_card_tag(l) for l in lines])


CENSUS_TAGGED = re.compile(r"^(CLOCK:|CENSUS-ARMS:|CARD-DRV:|HS-VERIFY-SECTOR:|CATALOG-CARD:|CATALOG-ROW: instr=census|STOP:)")


def census_card_tag(line, number=1):
    """The census line with the card=<n> the census ends each of those lines in (SD_card_census.spin2 cardRow()); any other
    line, and one that already ends so, as it is."""
    if CENSUS_TAGGED.match(line) and not re.search(r"\scard=\d+\s*$", line):
        return "%s card=%d" % (line.rstrip(), number)
    return line


def noinit_census():
    """The one-shot census of a card that would not initialize, as SD_card_census.spin2 prints it: the probe row, the STOP
    line and a BROKEN verdict (the census did not run, so it vouches for nothing)."""
    with open(CENSUS_SOURCE, encoding="utf-8") as handle:
        reason = re.findall(r'@"(the card did not initialize[^"]*)"', handle.read())
    if len(reason) != 1:
        raise AssertionError("the census's did-not-initialize reason is not in its source exactly once")
    return ["CENSUS-NOINIT: status=-8 probe=stale", census_card_tag(instrument_line(CENSUS_SOURCE, "STOP:", 0, 0, 0)),
            "instrument BROKEN: " + reason[0], "END_SESSION"]


LOAD_SOURCE = os.path.join(ROOT, "diagnostic-tests", "SD_hs_load_arm.spin2")
CAPACITY_SOURCE = os.path.join(ROOT, "diagnostic-tests", "SD_capacity_check.spin2")
CENSUS_SOURCE = os.path.join(ROOT, "diagnostic-tests", "SD_card_census.spin2")
LOAD_PHASE_NAMES = ("single_write", "multi_write", "single_read", "multi_read", "xmulti_read", "xsingle_read")


def load_text(errors=0, mism=0, skipped=None, instrument="instrument ok", omit=(), end=True, retries=(0, 0, 0), dropped=0,
              clock_dropped=0, reread=(0, 0), known=(0, 0, 0), prefill=(384, 384, 0, 0, 0), active_end=1, back=(25000000, 0),
              closed=(0, 0, 0, 0), phase_skipped=None, written=384, read=768, bytes_compared=393216, multiblock=(4, 4, 6, 6),
              scratch=None, refused=None, phases=LOAD_PHASE_NAMES, psn="00000F14", cmd_crc=1,
              read_records=(6, 0, 0, 0, 0, 1, 0), wedged=None, wedge_skips=False):
    """A load-arm transcript of the shape SD_hs_load_arm.spin2 prints, every machine line built from the program's own format
    string. The keyword arguments are the one-fault knobs: errors/mism per phase, retries (crc_mismatch, read_retry,
    write_retry), read_records (reads, fail_path_5, status_unverified, reply_fault, cmd23_lost, cmd23_at_start,
    cmd13_unreliable), wedged (the card_wedged line's at and call, printed before the closed line; None prints none),
    wedge_skips (the default_reread and known_answer lines as the arm prints them once the card has wedged, skipped=wedged),
    dropped (a phase's clock_dropped), clock_dropped (the clock line's), reread (mismatch_sectors, errors),
    known (write, read, mismatch_bytes), prefill (sectors, complement_ok, expected_match, other, errors), active_end, back (the
    returned line's spi_hz, active), closed, phase_skipped (the first phase's skipped= word), scratch (a failed scratch's
    create, write, sync), refused (a CARD-REFUSED reason), omit (line prefixes left out), phases (the names printed)."""
    lines = ["CLOCK: 320000000", instrument_line(LOAD_SOURCE, "CARD: psn=", psn, "sd+raw+speed")]
    if refused:
        lines.append(instrument_line(LOAD_SOURCE, "CARD-REFUSED:", refused))
    if skipped:
        lines.append("HS-NEGOTIATE: ok=0 err=0 active=0 spi_hz=25000000")
        lines.append("HS-LOAD: skipped " + skipped)
    else:
        if scratch:
            lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: scratch", *scratch))
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: geometry", 2048, 32, 8192, 16384, 2, 2, 24))
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: prefill", *prefill))
        lines.append("HS-NEGOTIATE: ok=1 err=0 active=1 spi_hz=43750000")
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: begin", 43750000, 16384, 384, "5EED1234", cmd_crc))
        for i, phase in enumerate(phases):
            if phase_skipped and i == 0:
                lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: phase=%s sectors=0", phase, 43750000, 0, phase_skipped))
            else:
                lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: phase=%s sectors=%d", phase, 64, errors, 0, mism, 43750000, dropped))
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: summary", written, read, bytes_compared, mism * 6, mism * 6 * 512))
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: first_mismatch", -1, -1, 0, 0))
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: multiblock", *multiblock))
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: clock", 43750000, 43750000, active_end, 43750000, 43750000, clock_dropped))
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: retries", *retries))
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: read_records", *read_records))
        if wedge_skips:
            lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: default_reread mismatch_sectors=0 errors=0 skipped=", "wedged"))
            lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: known_answer write=%d read=%d mismatch_bytes=-1 skipped=",
                                         -11, -11, "wedged"))
        else:
            lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: default_reread mismatch_sectors=%d", *reread))
            lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: known_answer write=%d read=%d mismatch_bytes=%d", *known))
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: returned", *back))
        if wedged:
            lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: card_wedged", wedged[0], wedged[1], -11))
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: closed", *closed))
    lines.append(instrument)
    if end:
        lines.append("END_SESSION")
    lines = [l for l in lines if not any(l.strip().startswith(p) for p in omit)]
    return cog(lines)


def instrument_line(source, prefix, *values):
    """The machine line an instrument prints, built from the format string in the instrument's own source: the one
    sFormatStr literal that begins with prefix, its %d / %s / %.8x fields filled from values in order. A fixture made
    this way breaks when the instrument's line changes, instead of agreeing with an old copy of it."""
    with open(source, encoding="utf-8") as handle:
        text = handle.read()
    hits = re.findall(r'@"(' + re.escape(prefix) + r'[^"]*)"', text)
    if len(hits) != 1:
        raise AssertionError("%s: expected one format string starting %r, found %d" % (source, prefix, len(hits)))
    return fill_literal(hits[0], values)


def fill_literal(literal, values):
    """A sFormatStr literal's %d / %u / %s / %.8x fields filled from values in order (a hex field is given as its text);
    too few or too many values is an error, so a field added to or dropped from the program breaks the fixture."""
    fields = iter(values)
    try:
        text = re.sub(r"%\.?\d*[dsux]", lambda m: str(next(fields)), literal)
    except StopIteration:
        raise AssertionError("the format %r takes more fields than the %d values given" % (literal, len(values)))
    if next(fields, None) is not None:
        raise AssertionError("the format %r takes fewer fields than the %d values given" % (literal, len(values)))
    return text


def instrument_parts(source, prefixes, *values):
    """A machine line the instrument builds in pieces (a sFormatStr then a second one appended): each piece's literal is
    found by its prefix in the source, the pieces joined, and the fields filled in order."""
    with open(source, encoding="utf-8") as handle:
        text = handle.read()
    literals = []
    for prefix in prefixes:
        hits = re.findall(r'@"(' + re.escape(prefix) + r'[^"]*)"', text)
        if len(hits) != 1:
            raise AssertionError("%s: expected one format string starting %r, found %d" % (source, prefix, len(hits)))
        literals.append(hits[0])
    return fill_literal("".join(literals), values)


def cap_text(claimed=2000000, verified=None, wrap="no", stopped="none", instrument="instrument ok", psn="$000001F4", held=None,
             total=None, first_fail=-1, proof="every-modular-wrap", lost=0, gap_mismatch=0, gap_errors=0, gap_skipped=0,
             expected_match=0, known="pass", stop=0, omit=(), end=True, refused=None, witness=None, errors=None, prefill_errors=(0, 0)):
    """A capacity-check transcript of the shape SD_capacity_check.spin2 prints, every machine line built from the program's own
    format string. verified defaults to claimed - 1, the highest LBA the instrument can print: its last probe is the card's
    final claimed sector. total defaults to the 64 probes, the 976 lattice points and the 2048 witness sectors a 2000000-sector
    claim plans. The keyword arguments are the one-fault knobs (held of total points, first_fail_lba, proof, probes lost
    between the two read-backs, gap mismatches and errors, CAP-PREFILL's expected_match and errors, the self-check's known
    answer, CAP-CLOSED's stop, CAP-WITNESS's nine values, CAP-ERRORS's nine, line prefixes to omit)."""
    if verified is None:
        verified = claimed - 1
    if total is None:
        total = 64 + 976 + 2048
    if held is None:
        held = total
    if witness is None:
        witness = (2048, 2048, 2048, 2048, 0, 0, 0, 0, 0)
    if errors is None:
        errors = (0, 0, 0, 0, 0, 0, 0, 0, 8)      # write, first_read, read, lattice, alias, unwritten_matches, prefill, gap, limit
    lines = ["CLOCK: 320000000", instrument_line(CAPACITY_SOURCE, "CARD: psn=", psn.lstrip("$"))]
    if refused:
        lines.append(instrument_line(CAPACITY_SOURCE, "CARD-REFUSED:", refused))
    lines += [
        instrument_line(CAPACITY_SOURCE, "CAP-PLAN:", claimed, 105882, claimed - claimed // 10, claimed - 1, 64, 16, 2048, 976, 8192, 60, "0000BEEF"),
        instrument_line(CAPACITY_SOURCE, "CAP-PREFILL:", 1040, 1040, 1040, 1040, expected_match, 0, *prefill_errors),
        instrument_line(CAPACITY_SOURCE, "CAP-READBACK:", 64, 64, lost, 8192, gap_mismatch, gap_errors, gap_skipped),
        instrument_line(CAPACITY_SOURCE, "CAP-LATTICE:", 2048, 976, 976, 0),
        instrument_line(CAPACITY_SOURCE, "CAP-SUMMARY:", 64, 64, 64, 0, 400, 400, 0),
        instrument_line(CAPACITY_SOURCE, "CAP-ERRORS:", *errors),
        instrument_line(CAPACITY_SOURCE, "CAP-WITNESS:", *witness),
        instrument_line(CAPACITY_SOURCE, "CAPACITY:", claimed, verified, first_fail, held, total, wrap, proof, stopped),
        instrument_line(CAPACITY_SOURCE, "CAP-SELFCHECK:", 64, known, 105882),
        instrument_line(CAPACITY_SOURCE, "CAP-CLOSED:", stop),
        instrument]
    if end:
        lines.append("END_SESSION")
    lines = [l for l in lines if not any(l.strip().startswith(p) for p in omit)]
    return cog(lines)


class Parsing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="catgen_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as handle:
            handle.write(text)
        return path

    def test_psn_of_identify_prefers_the_machine_line_and_falls_back_to_sn(self):
        p = self.write("i.log", identify_text())
        self.assertEqual(CG.parse_log(p)["psn"], "00000F14")
        text = "\n".join(l for l in identify_text().splitlines() if "CATALOG-CARD" not in l) + "\n"
        self.assertEqual(CG.parse_log(self.write("j.log", text))["psn"], "00000F14")

    def test_identify_facts(self):
        f = CG.parse_log(self.write("i.log", identify_text(warnings="$04")))
        self.assertTrue(f["answers"])
        self.assertEqual(f["warnings"], 4)
        self.assertEqual(f["clock_hz"], 300000000)
        self.assertEqual(f["init_replies"]["tries"], 1)

    def test_an_older_drivers_recovery_line_is_accepted_and_not_read(self):
        # the driver has no recovery ladder now; a transcript from one that had prints its record, which changes nothing
        new = identify_text()
        stop = next(l for l in new.splitlines() if "STOP:" in l)
        old = new.replace(stop, stop.replace("STOP:", "recovery: state 0 runs 1 rung reached 2 recovered at 2 in 40 ms, "
                                                      "L2 saw 0") + "\n" + stop, 1)
        self.assertIn("recovery: state", old)
        f = CG.parse_log(self.write("old.log", old))
        self.assertTrue(f["answers"])
        self.assertNotIn("recovery", f)
        self.assertEqual(CG.check_step("1", "00000F14", self.write("old1.log", old), 0, None),
                         CG.check_step("1", "00000F14", self.write("new1.log", new), 0, None))

    def test_a_card_that_never_answered(self):
        p = self.write("n.log", cog(["initCardOnly() failed: error -3 -- the card is not readable",
                                     "recovery: state 0 runs 0 rung reached 0 recovered at 0 in 0 ms, L2 saw 0, L5 0"]))
        facts = CG.facts_of("1", p)
        self.assertEqual(facts["answers"], 0)
        self.assertNotIn("psn", facts)

    def test_hs_classes(self):
        census = CG.parse_log(self.write("c.log", census_text()))
        clean = CG.parse_log(self.write("l.log", load_text()))
        bad = CG.parse_log(self.write("lb.log", load_text(errors=1, mism=2)))
        skipped = CG.parse_log(self.write("ls.log", load_text(skipped="switched=0 err=0 spi_hz=25000000")))
        self.assertEqual(CG.classify_hs(census, clean, None)[0], "holds")
        self.assertEqual(CG.classify_hs(census, bad, None)[0], "switches but misbehaves")
        self.assertEqual(CG.classify_hs(census, None, None)[0], "unclassified")
        self.assertEqual(CG.classify_hs(census, skipped, None)[0], "unclassified")
        self.assertIn("re-establish", CG.classify_hs(census, skipped, None)[1])
        decline = CG.parse_log(self.write("d.log", census_text(hs_ok=0, hs_err=0, active=0)))
        self.assertEqual(CG.classify_hs(decline, None, None)[0], "declines cleanly")

    def failed(self, name, trace, crc_hs="0/0", err=-7, traced=1):
        return CG.parse_log(self.write(name, census_text(hs_ok=0, hs_err=err, active=0, crc_hs=crc_hs, trace=trace,
                                                         traced=traced)))

    def test_the_verify_failure_line_is_read_by_its_status_and_old_logs_still_read(self):
        # the driver's one failure line names its status: 1 is a mismatch, any other status a failed read
        self.assertTrue(self.failed("vf.log", "verify_failed")["hs_evidence"].get("verify_failed"))
        self.assertFalse(self.failed("vf2.log", "verify_failed")["hs_evidence"].get("mismatch"))
        self.assertTrue(self.failed("mm.log", "mismatch")["hs_evidence"].get("mismatch"))
        self.assertFalse(self.failed("mm2.log", "mismatch")["hs_evidence"].get("verify_failed"))
        self.assertEqual(CG.hs_vocab(self.failed("vf3.log", "verify_failed")), "stage4")
        # a verify sector of one byte value stops the attempt before the switch: stage 2, and no verdict on the card
        u = self.failed("u.log", "verify_unusable")
        self.assertTrue(u["hs_evidence"].get("verify_unusable"))
        self.assertEqual(CG.hs_vocab(u), "stage2")
        self.assertEqual(CG.classify_hs(u, None, None)[0], "unclassified")
        # archived census logs carry the earlier driver's phrases, and are read as before
        self.assertTrue(self.failed("lv.log", "legacy_verify_failed")["hs_evidence"].get("verify_failed"))
        self.assertTrue(self.failed("lm.log", "legacy_mismatch")["hs_evidence"].get("mismatch"))
        self.assertEqual(CG.hs_vocab(self.failed("lm2.log", "legacy_mismatch")), "stage4")
        # the verified line in its archived form ("VERIFIED - 50 MHz ...") is read as verified too
        lv = CG.parse_log(self.write("lvok.log", census_text(trace="legacy_verified")))
        self.assertTrue(lv["hs_evidence"].get("verified"))
        self.assertTrue(lv["hs_evidence"].get("verify_reached"))

    def test_a_failed_negotiation_is_classed_from_the_traced_stage_and_never_from_the_august_label(self):
        # The card switched and our verify read failed: the D1 fingerprint (crc_hs 2/3) is pending D1, whatever August said.
        for august in (None, {"hs_august": "stage4"}, {"hs_august": "yes"}, {"hs_august": "decline"}):
            for trace in ("verify_failed", "mismatch"):
                c = self.failed("d1.log", trace, crc_hs="2/3")
                self.assertEqual(CG.classify_hs(c, None, august)[0], "pending D1", (august, trace))
        # ... the same failure with another crc_hs is a card that switches but misbehaves
        for august in (None, {"hs_august": "stage4"}):
            c = self.failed("m.log", "verify_failed", crc_hs="0/0")
            self.assertEqual(CG.classify_hs(c, None, august)[0], "switches but misbehaves")
        # a switch that failed is a card that claims high speed and fails
        c = self.failed("s3.log", "switch_failed")
        self.assertEqual(CG.classify_hs(c, None, None)[0], "claims and fails")
        self.assertEqual(CG.hs_vocab(c), "stage3")
        # stages 1 and 2 (could not ask, baseline read failed) are not a verdict on the card's high speed
        self.assertEqual(CG.classify_hs(self.failed("s2.log", "baseline"), None, None)[0], "unclassified")
        self.assertEqual(CG.hs_vocab(self.failed("s2b.log", "baseline")), "stage2")
        self.assertEqual(CG.hs_vocab(self.failed("s1.log", "undetermined")), "stage1")
        self.assertEqual(CG.hs_vocab(self.failed("s4.log", "mismatch")), "stage4")

    def test_a_census_built_without_the_trace_cannot_class_a_failure(self):
        c = self.failed("nt.log", None, crc_hs="2/3", traced=0)
        cls, why = CG.classify_hs(c, None, {"hs_august": "stage4"})
        self.assertEqual(cls, "unclassified")
        self.assertIn("SD_DBG_HSPEED", why)
        self.assertEqual(CG.hs_vocab(c), "err-7")

    def test_trace_fixtures_are_the_drivers_own_lines(self):
        # every line the fixtures print is the start of a DEBUG[CH_HSPEED] string literal in the driver, and every phrase
        # the generator reads is in one: the test breaks when the driver's words move, not when an old copy of them does
        with open(DRIVER_SOURCE, encoding="utf-8") as handle:
            literals = [m.strip() for m in re.findall(r'DEBUG\[CH_HSPEED\]\("([^"]*)"', handle.read())]
        self.assertGreater(len(literals), 20)
        for kind in ("declined", "undetermined", "baseline", "switch_failed", "verify_failed", "mismatch", "verified"):
            for line in hs_trace(kind):
                self.assertTrue(any(line.strip().startswith(lit) for lit in literals), line)
        for name, text in CG._HS_EVIDENCE:
            self.assertTrue(any(lit.startswith(text) for lit in literals), (name, text))

    def test_hs_evidence_comes_from_the_trace_lines(self):
        c = CG.parse_log(self.write("v.log", census_text()))
        for name in ("attempted", "claims", "switched", "verify_reached", "verified"):
            self.assertTrue(c["hs_evidence"].get(name), name)
        self.assertFalse(c["hs_evidence"].get("verify_failed"))
        d = CG.parse_log(self.write("d.log", census_text(hs_ok=0, hs_err=0, active=0)))
        self.assertTrue(d["hs_evidence"].get("not_offered"))
        self.assertEqual(d["hs_stage"], 1)

    def test_psn_text_needs_exactly_eight_hex_digits(self):
        self.assertEqual(CG.psn_text("$0000_0F14"), (True, "00000F14"))
        self.assertEqual(CG.psn_text("$0000_0f14"), (True, "00000F14"))
        self.assertEqual(CG.psn_text("00000F14"), (True, "00000F14"))
        for bad in ("$0F14", "$0000_0F1", "$0000_0F145", "$0000_0G14", "", "$"):
            self.assertFalse(CG.psn_text(bad)[0], bad)

    def test_norm_psn_takes_every_spelling(self):
        for text in ("$0000_0F14", "0x0000_0F14", "0X00000f14", "00000F14", "0000_0f14", "F14", "0xf14", "0Xf14", "$f14",
                     "0x_f14", " $0000_0F14 "):
            self.assertEqual(CG.norm_psn(text), "00000F14", text)
        for bad in ("xyz", "", "$", "0x", "123456789", "0xG"):
            with self.assertRaises(ValueError):
                CG.norm_psn(bad)

    def test_every_truncated_line_is_recognised(self):
        for line in ("CENSUS-TRUNCATED: a machine line hit the 256-byte cap", "HS-LOAD-TRUNCATED: a machine line hit the cap",
                     "CAP-TRUNCATED: a machine line hit the cap and the line above it is incomplete"):
            f = CG.parse_log(self.write("t.log", cog(["CLOCK: 320000000", line, "instrument ok"])))
            self.assertTrue(f.get("truncated"), line)
        self.assertFalse(CG.parse_log(self.write("n.log", cog(["CLOCK: 320000000", "instrument ok"]))).get("truncated"))

    def test_load_multiblock_line_is_parsed(self):
        f = CG.parse_log(self.write("l.log", load_text()))
        self.assertEqual(f["load_multiblock"], {"write_runs": 4, "write_observed": 4, "read_runs": 6, "read_observed": 6})

    def test_only_sd_spec_0_is_not_asked(self):
        zero_spec = "$00 $85 $00 $00 $00 $00 $00 $00"
        text = census_text(hs_ok=0, hs_err=0, active=0).replace(VIOLET["SCR"], zero_spec)
        c = CG.parse_log(self.write("p.log", text))
        self.assertEqual(CG.classify_hs(c, None, None)[0], "not asked")
        self.assertEqual(CG.hs_vocab(c), "no-cmd6")
        # SD_SPEC 1 is asked by the driver: a clean refusal is a decline, never "not asked"
        spec1 = census_text(hs_ok=0, hs_err=0, active=0).replace(VIOLET["SCR"], CLOUDISK["SCR"])
        c1 = CG.parse_log(self.write("p1.log", spec1))
        self.assertEqual(CG.classify_hs(c1, None, None)[0], "declines cleanly")
        self.assertEqual(CG.hs_vocab(c1), "decline")
        # an all-zero SCR is a failed read, not SD_SPEC 0 and not evidence that the card declined
        dead = census_text(hs_ok=0, hs_err=0, active=0).replace(VIOLET["SCR"], "$00 $00 $00 $00 $00 $00 $00 $00")
        self.assertEqual(CG.classify_hs(CG.parse_log(self.write("p0.log", dead)), None, None)[0], "unclassified")
        self.assertNotIn("sd_spec", CG.facts_of("4", self.write("p0b.log", dead)))
        # ... and so is an absent one
        gone = census_text(hs_ok=0, hs_err=0, active=0, omit=("REG-SCR",))
        self.assertEqual(CG.classify_hs(CG.parse_log(self.write("pg.log", gone)), None, None)[0], "unclassified")
        # a census that says the driver did not ask is "not asked", whatever the SCR
        unasked = CG.parse_log(self.write("pa.log", census_text(hs_ok=0, hs_err=0, active=0, asked=0)))
        self.assertEqual(CG.classify_hs(unasked, None, None)[0], "not asked")
        self.assertEqual(CG.hs_vocab(unasked), "not-asked")
        # a census that does not say the driver asked (no hs_asked=1) cannot show a decline
        no_asked = CG.parse_log(self.write("pn.log", census_text(hs_ok=0, hs_err=0, active=0).replace("hs_asked=1 ", "")))
        self.assertNotIn("hs_asked", no_asked["capability"])
        self.assertEqual(CG.classify_hs(no_asked, None, None)[0], "unclassified")
        self.assertIsNone(CG.hs_vocab(no_asked))                # the word agrees: no decline, the HS cell's **?**
        self.assertEqual(CG.hs_cell(CG.hs_vocab(no_asked)), "**?**")
        self.assertEqual(CG.facts_of("4", self.write("p1b.log", spec1))["sd_spec"], 1)
        self.assertEqual(CG.facts_of("4", self.write("p0c.log", text))["sd_spec"], 0)

    def test_only_newline_ends_a_line_and_only_ascii_space_separates_fields(self):
        path = os.path.join(self.tmp, "bytes.log")
        with open(path, "wb") as handle:
            handle.write(b"A: x=1\x85y=2\x0bz=3\x1cw=4\xa0v=5\r\nB: q=1\x0c\nlast")
        lines = CG.read_lines(path)
        self.assertEqual(len(lines), 3)                       # 0x85, 0x0B, 0x0C and 0x1C do not end a line; \r\n and \n do
        self.assertEqual(lines[2], "last")
        fields = CG.kv(lines[0])
        self.assertEqual(fields, {"x": "1?y=2", "z": "3?w=4?v=5"})   # only the ASCII vertical tab separates; the others are '?'
        self.assertEqual(lines[1], "B: q=1")                  # the form feed is trimmed as ASCII space

    def test_hs_vocabulary_matches_august(self):
        self.assertEqual(CG.hs_vocab(CG.parse_log(self.write("c.log", census_text()))), "yes")
        self.assertEqual(CG.hs_vocab(CG.parse_log(self.write("d.log", census_text(hs_ok=0, hs_err=0, active=0)))), "decline")


class Classification(unittest.TestCase):
    """classify_hs: 'holds' needs every proof; each missing or failing piece is built alone and must not hold."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="catcls_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.n = 0

    def parse(self, text):
        self.n += 1
        path = os.path.join(self.tmp, "t%d.log" % self.n)
        with open(path, "w") as handle:
            handle.write(text)
        return CG.parse_log(path)

    def cls(self, census=None, **load_kw):
        return CG.classify_hs(self.parse(census or census_text()), self.parse(load_text(**load_kw)), None)

    def test_the_clean_run_holds(self):
        self.assertEqual(self.cls()[0], "holds")

    def test_each_missing_or_broken_proof_leaves_the_card_unclassified(self):
        faults = {
            "instrument BROKEN": dict(instrument="instrument BROKEN: x"),
            "no instrument line": dict(instrument="no verdict"),
            "truncated": dict(instrument="instrument ok\nHS-LOAD-TRUNCATED: x"),
            "five phases": dict(phases=LOAD_PHASE_NAMES[:5]),
            "a repeated phase": dict(phases=LOAD_PHASE_NAMES[:5] + ("single_write",)),
            "nothing written": dict(written=0),
            "nothing compared": dict(bytes_compared=0),
            "no multi-block write runs": dict(multiblock=(0, 0, 6, 6)),
            "a multi-block read run unobserved": dict(multiblock=(4, 4, 6, 5)),
            "no retries line": dict(omit=("HS-LOAD: retries",)),
            "no default_reread line": dict(omit=("HS-LOAD: default_reread",)),
            "no known_answer line": dict(omit=("HS-LOAD: known_answer",)),
            "no prefill line": dict(omit=("HS-LOAD: prefill",)),
            "prefill expected_match": dict(prefill=(384, 384, 3, 0, 0)),
            "prefill errors": dict(prefill=(384, 384, 0, 0, 2)),
            "no returned line": dict(omit=("HS-LOAD: returned",)),
            "returned above the default rate": dict(back=(43750000, 0)),
            "returned still active": dict(back=(25000000, 1)),
            "returned at 0 Hz": dict(back=(0, 0)),
            "a failed close": dict(closed=(-1, 0, 0, 0)),
            "a failed delete": dict(closed=(0, -4, 0, 0)),
            "no closed line": dict(omit=("HS-LOAD: closed",)),
            "a skipped phase": dict(phase_skipped="error-limit"),
            "a wedged phase": dict(phase_skipped="wedged"),
            "a failed scratch": dict(scratch=(-5, 0, 0)),
            "a refused card": dict(refused="bad-crc"),
            "no clock line": dict(omit=("HS-LOAD: clock",)),
            "no summary": dict(omit=("HS-LOAD: summary",)),
            "no multiblock line": dict(omit=("HS-LOAD: multiblock",)),
            "a known answer compared nothing": dict(known=(0, 0, -1)),
            "a known answer whose write code is not a number": dict(known=("x", 0, -1)),
            "a known answer whose read code is not a number": dict(known=(0, "-", -1)),
            "no begin line": dict(omit=("HS-LOAD: begin",)),
        }
        for what, kw in faults.items():
            cls, why = self.cls(**kw)
            self.assertEqual(cls, "unclassified", (what, why))

    def test_a_field_missing_from_a_load_line_is_never_read_as_zero(self):
        # each field the verdict reads, dropped alone from its line (or damaged), leaves the card unclassified
        clean = load_text()
        cases = []
        for key in ("sectors", "errors", "first_err", "mismatch_sectors", "hz"):
            cases.append(("phase " + key, re.sub(r"(HS-LOAD: phase=single_read[^\n]*?) %s=[^ \n]+" % key, r"\1", clean)))
        for key in ("mismatch_sectors", "mismatch_bytes"):
            cases.append(("summary " + key, re.sub(r"(HS-LOAD: summary[^\n]*?) %s=[^ \n]+" % key, r"\1", clean)))
        for key in ("crc_mismatch", "read_retry", "write_retry"):
            cases.append(("retries " + key, re.sub(r"(HS-LOAD: retries[^\n]*?) %s=[^ \n]+" % key, r"\1", clean)))
        cases.append(("begin cmd_crc", clean.replace(" cmd_crc=1", "")))
        cases.append(("a damaged phase errors", clean.replace("phase=multi_read sectors=64 errors=0", "phase=multi_read sectors=64 errors=0x")))
        cases.append(("a phase that moved nothing", clean.replace("phase=multi_read sectors=64", "phase=multi_read sectors=0")))
        for what, text in cases:
            self.assertNotEqual(text, clean, what)
            cls, why = CG.classify_hs(self.parse(census_text()), self.parse(text), None)
            self.assertEqual(cls, "unclassified", (what, why))

    def test_the_known_answer_is_the_instruments_own_line(self):
        # the arm prints mismatch_bytes=-1 when a transfer failed and nothing was compared
        with open(LOAD_SOURCE, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("bad := -1", text)
        self.assertEqual(instrument_line(LOAD_SOURCE, "HS-LOAD: known_answer write=%d read=%d mismatch_bytes=%d", -7, 0, -1),
                         "HS-LOAD: known_answer write=-7 read=0 mismatch_bytes=-1")

    def test_each_misbehaviour_the_card_shows_is_switches_but_misbehaves(self):
        faults = {
            "a phase error": dict(errors=1),
            "a mismatch": dict(mism=1),
            "a CRC mismatch retry": dict(retries=(1, 0, 0)),
            "a read retry": dict(retries=(0, 2, 0)),
            "a write retry": dict(retries=(0, 0, 3)),
            "a phase clock drop": dict(dropped=1),
            "a clock-line drop": dict(clock_dropped=1),
            "a default-rate re-read mismatch": dict(reread=(2, 0)),
            "a default-rate re-read error": dict(reread=(0, 1)),
            "out of high speed at the end": dict(active_end=0),
        }
        for what, kw in faults.items():
            cls, why = self.cls(**kw)
            self.assertEqual(cls, "switches but misbehaves", (what, why))

    def test_a_known_answer_transfer_that_returned_an_error_is_the_cards_failure(self):
        # the arm writes and reads its known answer after the high-speed phases, at the default rate it hands the card back
        # at, and prints mismatch_bytes=-1 with the error code when a transfer fails: that is a failure the card showed,
        # not an unproven measurement
        for known in ((-7, 0, -1), (0, -7, -1), (-7, -3, -1), (-7, 0, 0)):
            verdict, failures, _ = CG.load_judgement(self.parse(load_text(known=known)))
            self.assertIs(verdict, False, known)
            self.assertIn("the known-answer write/read at the default rate, after the high-speed phases, returned an error "
                          "(write=%d read=%d)" % known[:2], failures, known)
            cls, why = self.cls(known=known)
            self.assertEqual(cls, "switches but misbehaves", (known, why))

    def test_a_read_the_drivers_records_flag_is_the_cards_failure(self):
        self.assertIs(CG.load_judgement(self.parse(load_text()))[0], True)
        for index, key in enumerate(("fail_path_5", "status_unverified", "reply_fault", "cmd23_lost"), 1):
            records = [6, 0, 0, 0, 0, 1, 0]
            records[index] = 2
            verdict, failures, _ = CG.load_judgement(self.parse(load_text(read_records=tuple(records))))
            self.assertIs(verdict, False, key)
            self.assertIn("the driver's read records flag 2 multi-block read(s): %s=2" % key, failures, key)
            cls, why = self.cls(read_records=tuple(records))
            self.assertEqual(cls, "switches but misbehaves", (key, why))

    def test_a_read_records_line_that_is_absent_or_incomplete_leaves_the_run_unproven(self):
        whole = load_text()
        line = [l for l in whole.splitlines() if "HS-LOAD: read_records" in l][0]
        cases = {"no line": load_text(omit=("HS-LOAD: read_records",)),
                 "no cmd13_unreliable": whole.replace(line, line.replace(" cmd13_unreliable=0", "")),
                 "reads damaged": whole.replace(line, line.replace("reads=6", "reads=1x")),
                 "no read counted beside read_runs=6": whole.replace(line, line.replace("reads=6", "reads=0")),
                 "fewer reads than read_runs": whole.replace(line, line.replace("reads=6", "reads=5")),
                 "fail_path_5 absent": whole.replace(line, line.replace(" fail_path_5=0", ""))}
        for key in ("status_unverified", "reply_fault", "cmd23_lost"):
            cases[key + " damaged"] = whole.replace(line, line.replace(" %s=0" % key, " %s=q" % key))
        for what, text in cases.items():
            self.assertNotEqual(text, whole, what)
            verdict, _, unproven = CG.load_judgement(self.parse(text))
            self.assertIsNone(verdict, what)
            self.assertTrue(any("read_records" in u for u in unproven), (what, unproven))

    def test_a_card_that_wedged_after_the_switch_is_the_cards_failure_wherever_it_wedged(self):
        # a wedge at the return to the default rate or at the close-down leaves the phases clean and the close-out
        # failed: the card_wedged line makes it the card's failure, never an unproven run
        for at, call, kw in (("return_to_default", "setSPISpeed", dict(back=(43750000, 1))),
                             ("close_down", "stop", dict(closed=(0, 0, 0, -11))),
                             ("multi_read", "readSectorsRaw", {})):
            verdict, failures, _ = CG.load_judgement(self.parse(load_text(wedged=(at, call), **kw)))
            self.assertIs(verdict, False, at)
            self.assertIn("the card wedged at=%s call=%s" % (at, call), failures, at)
        # once the card has wedged the arm prints its re-read and known-answer lines with skipped=wedged instead of making
        # those calls: the card's failure, with or without the card_wedged line, never an unproven run
        for wedged in (("multi_read", "readSectorsRaw"), None):
            verdict, failures, _ = CG.load_judgement(self.parse(load_text(wedged=wedged, wedge_skips=True)))
            self.assertIs(verdict, False, wedged)
            self.assertTrue(any("wedged" in x for x in failures), (wedged, failures))
            cls, why = self.cls(wedged=wedged, wedge_skips=True)
            self.assertEqual(cls, "switches but misbehaves", (wedged, why))

    def test_a_known_answer_byte_difference_with_both_transfers_returned_is_the_arms_fault(self):
        # the arm makes itself BROKEN when the known answer reads back different bytes over two transfers that returned
        # (SD_hs_load_arm.spin2 knownAnswer): the host takes that as unproven, never as the card's failure
        with open(LOAD_SOURCE, encoding="utf-8") as handle:
            reasons = re.findall(r'setBrokenValue\(@"(the known-answer sector[^"]*)", bad\)', handle.read())
        self.assertEqual(len(reasons), 1)
        text = load_text(known=(0, 0, 5), instrument="instrument BROKEN: %s 5" % reasons[0])
        verdict, failures, unproven = CG.load_judgement(self.parse(text))
        self.assertIsNone(verdict)
        self.assertFalse(any("known-answer" in f for f in failures), failures)
        self.assertTrue(any("read back 5 different byte(s) with both transfers returned" in u for u in unproven), unproven)
        cls, why = CG.classify_hs(self.parse(census_text()), self.parse(text), None)
        self.assertEqual(cls, "unclassified", why)

    def test_the_census_side_faults(self):
        self.assertEqual(CG.classify_hs(self.parse(census_text(instrument="instrument BROKEN: x")), self.parse(load_text()), None)[0],
                         "unclassified")
        self.assertEqual(CG.classify_hs(self.parse(census_text(instrument="instrument ok\nCENSUS-TRUNCATED: x")), self.parse(load_text()), None)[0],
                         "unclassified")
        self.assertEqual(CG.classify_hs(self.parse(census_text(active=0)), self.parse(load_text()), None)[0], "unclassified")
        self.assertEqual(CG.hs_vocab(self.parse(census_text(active=0))), "disagree")
        cls, why = CG.classify_hs(self.parse(census_text(distinct=1)), self.parse(load_text()), None)
        self.assertEqual(cls, "unclassified")
        self.assertIn("distinct", why)
        self.assertEqual(CG.classify_hs(self.parse(census_text(distinct=0)), self.parse(load_text()), None)[0], "unclassified")
        # an absent HS-VERIFY-SECTOR line is not a pass: unclassified, and the HS cell says unverified, never yes
        absent = self.parse(census_text(distinct=None))
        cls, why = CG.classify_hs(absent, self.parse(load_text()), None)
        self.assertEqual(cls, "unclassified")
        self.assertIn("no HS-VERIFY-SECTOR", why)
        self.assertEqual(CG.hs_vocab(absent), "unverified")
        self.assertEqual(CG.hs_vocab(self.parse(census_text(distinct=1))), "unverified")
        # hs_ok=1 with an error code is a contradiction, not a pass
        self.assertEqual(CG.classify_hs(self.parse(census_text(hs_err=-7)), self.parse(load_text()), None)[0], "unclassified")

    def test_the_hs_cell_prints_the_code_the_census_gave(self):
        self.assertEqual(CG.hs_cell("err-5"), "**err-5**")
        self.assertEqual(CG.hs_cell("err3"), "**err3**")
        self.assertEqual(CG.hs_cell("yes"), "**yes**")
        self.assertEqual(CG.hs_cell("stage4"), "**stage4**")
        self.assertEqual(CG.hs_cell("unverified"), "unverified")
        self.assertEqual(CG.hs_cell(None), "**?**")          # the legend's word for a result the census does not show


class CheckStep(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="catchk_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.expect = {"meta": {"clock_hz": {"identify": 300000000, "census": 320000000, "hs_load": 320000000}},
                       "cards": {"00000F14": {"flags": {"dummy_crc": False, "counterfeit": False}, "hs_august": "yes",
                                              "identify": {"mid": 0x12, "pnm": "ASTC", "prv": "2.0", "mdt": "2023/6",
                                                           "warnings": 0, "caps_cmd23": 0},
                                              "august": {"flush": 0}},
                                 "000001F4": {"flags": {"dummy_crc": True, "counterfeit": True}, "hs_august": "pre-2.0",
                                              "hs_august_asked": False, "identify": {}, "august": {}}}}

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as handle:
            handle.write(text)
        return path

    def check(self, step, psn, text, run_exit=0, cold=None, census=None):
        path = self.write("step%s.log" % step, text)
        return CG.check_step(step, psn, path, run_exit, self.expect, cold, census)

    def test_a_clean_identify_has_no_canary(self):
        self.assertEqual(self.check("1", "00000F14", identify_text()), [])

    def test_the_benchmark_steps_run_at_the_benchmark_clock(self):
        # 3h and 5b are the benchmark's two runs; the plan names 320 MHz for both (a bare build, and the same with -D HIGH_SPEED)
        self.expect["meta"]["clock_hz"]["benchmark"] = 320000000
        for step in ("3h", "5b"):
            text = "\n".join(self.check(step, "00000F14", bench_text(FIGS_300, sysclk=300000000)))
            self.assertIn("ran at 300000000 Hz, the plan names 320000000 Hz", text, step)
            text = "\n".join(self.check(step, "00000F14", bench_text(FIGS_300, sysclk=320000000)))
            self.assertNotIn("the plan names", text, step)
        # the clock line the benchmark prints first is read as a suite's is, with no CATALOG-CARD line at all
        clock_only = bench_text(FIGS_300, with_card=False, sysclk=320000000,
                                extra=["* CLOCK: clkfreq=300000000 RT_CLKFREQ=300000000"])
        self.assertIn("ran at 300000000 Hz, the plan names 320000000 Hz", "\n".join(self.check("3h", "00000F14", clock_only)))
        # a benchmark transcript with no clock at all is a CANARY
        none = bench_text(FIGS_300, with_card=False, sysclk=320000000)
        self.assertIn("the program printed no CLOCK line (expected 320000000 Hz)", "\n".join(self.check("5b", "00000F14", none)))

    def test_identify_deviations_are_flagged(self):
        out = self.check("1", "00000F14", identify_text(warnings="$40", tries=3, last="$FF", notes=2, clock=250000000))
        text = "\n".join(out)
        self.assertIn("cardWarnings() is $40", text)
        self.assertIn("init replies not in the well-behaved form", text)
        self.assertIn("init notes count 2", text)
        self.assertIn("250000000 Hz", text)

    def test_closing_identify_is_compared_with_the_cold_one(self):
        cold = self.write("cold.log", identify_text())
        same = self.check("7", "00000F14", identify_text(fs="exFAT"), cold=cold)      # the volume type may change
        self.assertEqual(same, [])
        moved = self.check("7", "00000F14", identify_text(warnings="$04"), cold=cold)
        self.assertTrue(any("L3 line changed since step 1" in l for l in moved), moved)

    def test_census_matches_august_and_flags_a_change(self):
        self.assertEqual(self.check("4", "00000F14", census_text()), [])
        out = "\n".join(self.check("4", "00000F14", census_text(hs_ok=0, hs_err=0, active=0)))
        self.assertIn("high-speed result is decline, the August census had yes", out)

    def test_a_census_without_hs_asked_shows_no_decline_and_is_a_canary(self):
        # the census always prints hs_asked: a row without 0 or 1 there is a CANARY, and its word is not decline
        decline = census_text(hs_ok=0, hs_err=0, active=0)
        self.assertEqual([l for l in self.check("4", "00000F14", decline) if "hs_asked" in l], [])
        for what, text in (("absent", decline.replace("hs_asked=1 ", "")), ("2", decline.replace("hs_asked=1 ", "hs_asked=2 "))):
            self.assertNotEqual(text, decline, what)
            out = "\n".join(self.check("4", "00000F14", text))
            self.assertIn("the capability row's hs_asked=%s is absent or not 0 or 1" % what, out, what)
            self.assertNotIn("high-speed result is decline", out, what)
            f = CG.parse_log(self.write("na.log", text))
            self.assertIsNone(CG.hs_vocab(f), what)
            self.assertEqual(CG.classify_hs(f, None, None)[0], "unclassified", what)
        # hs_asked=0 is a census that says the driver did not ask: no CANARY for the field
        unasked = census_text(hs_ok=0, hs_err=0, active=0, asked=0)
        self.assertFalse(any("is absent or not 0 or 1" in l for l in self.check("4", "00000F14", unasked)))

    def test_a_census_scr_that_cannot_be_the_cards_is_a_canary(self):
        clean = census_text()
        self.assertFalse(any("not a valid SCR" in l for l in self.check("4", "00000F14", clean)))
        for bad in ("$00 $00 $00 $00 $00 $00 $00 $00", "$02 $C4 $84 $83 $00 $00 $00 $00", "$02 $C1 $84 $83 $00 $00 $00 $00"):
            out = "\n".join(self.check("4", "00000F14", clean.replace(VIOLET["SCR"], bad)))
            self.assertIn("the census's REG-SCR (%s) is not a valid SCR" % bad, out, bad)

    def test_a_card_august_never_asked_raises_no_canary_on_its_class(self):
        # 000001F4 carries August's pre-2.0 label with SD_SPEC 1: no baseline. Whether it switches or declines now, the
        # class is recorded, never flagged.
        for kwargs in ({}, {"hs_ok": 0, "hs_err": 0, "active": 0}):
            out = self.check("4", "000001F4", census_text(**kwargs))
            self.assertFalse(any("high-speed result" in l for l in out), out)
        # ... and a card that was asked in August still is flagged
        self.assertTrue(any("high-speed result" in l for l in
                            self.check("4", "00000F14", census_text(hs_ok=0, hs_err=0, active=0))))

    def test_instrument_broken_and_missing_verdicts(self):
        broken = "\n".join(self.check("4", "00000F14", census_text(instrument="instrument BROKEN: clock is not the one asked")))
        self.assertIn("instrument BROKEN: clock is not the one asked", broken)
        missing = "\n".join(self.check("5", "00000F14", load_text(instrument="END_SESSION")))
        self.assertIn("no 'instrument ok' line", missing)
        wrong_clock = "\n".join(self.check("4", "00000F14", census_text(clock=300000000)))
        self.assertIn("ran at 300000000 Hz", wrong_clock)

    def test_load_arm_failure_is_a_canary(self):
        out = "\n".join(self.check("5", "00000F14", load_text(errors=1, mism=3)))
        self.assertIn("switches but misbehaves", out)
        # a failing phase beside a damaged field of another is named, never a crash and never a 0
        damaged = load_text(mism=3).replace("phase=single_write sectors=64 errors=0", "phase=single_write sectors=64 errors=0x")
        out = "\n".join(self.check("5", "00000F14", damaged))
        self.assertIn("load arm phase multi_write: errors=0 first_err=0 mismatch_sectors=3 (switches but misbehaves)", out)
        self.assertNotIn("phase single_write: errors=0 ", out)
        verify = "\n".join(self.check("5", "00000F14", load_text(skipped="switched=1 err=-7 spi_hz=25000000")))
        self.assertIn("high-speed verify failed in the load arm", verify)
        self.assertEqual(self.check("5", "00000F14", load_text()), [])

    def test_a_load_arm_that_skips_after_a_verified_census_is_a_canary(self):
        verified = self.write("census_yes.log", census_text())
        declined = self.write("census_no.log", census_text(hs_ok=0, hs_err=0, active=0))
        for skipped in ("switched=0 err=0 spi_hz=25000000", "switched=1 err=-7 spi_hz=25000000", "switched=0 err=-7 spi_hz=25000000"):
            out = "\n".join(self.check("5", "00000F14", load_text(skipped=skipped), census=verified))
            self.assertIn("load arm could not re-establish high speed", out, skipped)
        # the arm that was never going to switch, behind a census that did not, has nothing to re-establish
        out = self.check("5", "00000F14", load_text(skipped="switched=0 err=0 spi_hz=25000000"), census=declined)
        self.assertEqual(out, [])
        # a clean load behind a verified census is clean
        self.assertEqual(self.check("5", "00000F14", load_text(), census=verified), [])

    def test_a_truncated_line_in_any_instrument_is_a_canary(self):
        for step, make in (("5", lambda: load_text(instrument="instrument ok\nHS-LOAD-TRUNCATED: a machine line hit the cap")),
                           ("6b", lambda: cap_text(instrument="instrument ok\nCAP-TRUNCATED: a machine line hit the cap")),
                           ("4", lambda: census_text(instrument="instrument ok\nCENSUS-TRUNCATED: a machine line hit the cap"))):
            out = "\n".join(self.check(step, "00000F14", make()))
            self.assertIn("buffer cap", out, step)

    def test_a_card_that_switches_against_its_own_check_is_a_canary_and_a_refusal_is_quiet(self):
        # the refusal, $F, is every card's expected answer (catalog_expect.json hs_switch_anyway_expected)
        quiet = "\n".join(self.check("4", "43694009", census_of(cid_with(psn="43694009"), "43694009", hs_ok=0, hs_err=0,
                                                                active=0)))
        self.assertNotIn("switch asked", quiet)
        self.assertNotIn("CMD6SW", quiet)
        for result, words in ((1, "returned result 1: it switched against its own check (the driver switched it back); "
                                  "expected $F"),
                              (0, "returned result $0, expected $F")):
            out = "\n".join(self.check("4", "43694009", census_of(cid_with(psn="43694009"), "43694009", hs_ok=0, hs_err=0,
                                                                  active=0, cmd6sw=result)))
            self.assertIn(words, out, result)
        failed = "\n".join(self.check("4", "43694009", census_of(cid_with(psn="43694009"), "43694009", hs_ok=0, hs_err=0,
                                                                 active=0, cmd6sw="fail")))
        self.assertIn("the CMD6SW read failed (CMD6SW-READ: status=-1)", failed)
        self.assertNotIn("lines are missing", failed)
        # a card whose check offers High-Speed is not asked, and nothing is said of it
        self.assertNotIn("switch asked", "\n".join(self.check("4", "00000F14", census_text())))

    def test_a_census_that_asks_the_switch_and_prints_no_answer_is_a_canary_and_an_older_one_is_quiet(self):
        decline = dict(hs_ok=0, hs_err=0, active=0, cmd6sw=None)
        lost = "\n".join(self.check("4", "43694009", census_of(cid_with(psn="43694009"), "43694009", **decline)))
        self.assertIn("its transcript has neither REG-CMD6SW-LO/-HI nor CMD6SW-READ: the answer's lines are missing", lost)
        older = "\n".join(self.check("4", "43694009", census_of(cid_with(psn="43694009"), "43694009", arms=False, **decline)))
        self.assertNotIn("lines are missing", older)
        # a card the census does not ask (its check offers High-Speed, or its SCR is not valid) misses nothing
        self.assertNotIn("lines are missing", "\n".join(self.check("4", "00000F14", census_text())))
        invalid = census_of(cid_with(psn="43694009"), "43694009", **decline).replace(VIOLET["SCR"], "$02 $C4 $84 $83 $00 $00 $00 $00")
        self.assertNotIn("lines are missing", "\n".join(self.check("4", "43694009", invalid)))
        # the CENSUS-ARMS line is the census's own, ends in card=, and is read
        line = [l for l in census_text().splitlines() if "CENSUS-ARMS:" in l][0]
        self.assertTrue(line.endswith("CENSUS-ARMS: switch_anyway=1 card=1"), line)

    def test_a_switch_all_census_does_not_judge_the_result_of_a_high_speed_card_but_still_needs_its_lines(self):
        def switch_all(**kw):
            text = census_text(**kw)
            self.assertIn("CENSUS-ARMS: switch_anyway=1 card=1", text)
            return text.replace("CENSUS-ARMS: switch_anyway=1 card=1", "CENSUS-ARMS: switch_anyway=1 switch_all=1 card=1")
        # a High-Speed card that switched (result 1) is the expected reading there: no canary
        answered = "\n".join(self.check("4", "00000F14", switch_all(cmd6sw=1)))
        self.assertNotIn("switch asked", answered)
        self.assertNotIn("CMD6SW", answered)
        self.assertNotIn("lines are missing", answered)
        # the same card with its REG-CMD6SW lines missing is a canary
        lost = "\n".join(self.check("4", "00000F14", switch_all(cmd6sw=None)))
        self.assertIn("lines are missing", lost)
        # a block of one repeated byte is still a canary for it
        text = switch_all(cmd6sw=1)
        for name in ("CMD6SW-LO", "CMD6SW-HI"):
            text = re.sub(r"(REG-%s:).*" % name, r"\1 " + " ".join(["$AA"] * 32), text)
        self.assertIn("block of one byte value", "\n".join(self.check("4", "00000F14", text)))

    def test_a_census_psn_that_is_not_eight_hex_digits_is_a_canary(self):
        out = "\n".join(self.check("4", "00000F14", census_text(psn="$0F14")))
        self.assertIn("not exactly 8 hex digits", out)
        self.assertEqual(self.check("4", "00000F14", census_text(psn="$0000_0F14")), [])

    def test_a_census_without_the_trace_is_a_canary(self):
        out = "\n".join(self.check("4", "00000F14", census_text(trace=None, traced=0)))
        self.assertIn("SD_DBG_HSPEED", out)

    def test_each_census_fault_alone_is_a_canary(self):
        faults = {name + " read": (census_text(extra=["%s-READ: status=-7" % name]), "%s read failed" % name)
                  for name in ("CID", "CSD", "SCR", "SDSTAT", "CMD6")}
        faults.update({
            "READS-FAILED": (census_text(extra=["READS-FAILED: CSD SCR"]), "READS-FAILED: CSD SCR"),
            "no REG-CSD": (census_text(omit=("REG-CSD",)), "no REG-CSD"),
            "hs_traced=1 without the attempt": (census_text().replace("[do_attempt_high_speed] Attempting high-speed mode", "[x] gone"),
                                                "'Attempting high-speed mode' line is absent"),
            "hs_ok=1 over a uniform sector": (census_text(distinct=1), "a dead link reads the same"),
            "csd_parsed=0": (census_text(csd_parsed=0), "the size probe did not show that the driver holds a size for this "
                             "card (probe_status=-6): the kept clock, timeout and erase size are withheld"),
            "cid=unread": (census_text(extra=["CATALOG-CARD: tool=card_census drv=1.8.0 cid=unread sysclk=320000000 spi_hz=25000000"]),
                           "cid=unread"),
            "VBR skipped, no signature": (census_text(vbr="skipped1"), "reason=1"),
            "VBR skipped, start 0": (census_text(vbr="skipped2"), "reason=2"),
            "VBR read failed": (census_text().replace("VBR-READ: lba=2048 status=0", "VBR-READ: lba=2048 status=-7"), "boot record read failed"),
            "hs_ok and hs_active differ": (census_text(active=0), "hs_ok=1 but hs_active=0"),
            "hs_ok=1 with no verify sector": (census_text(distinct=None), "no HS-VERIFY-SECTOR line"),
            "stop() failed": (census_text(stop=(-20, 0, 0)), "handed the card back badly: status -20"),
            "stop() left CRC on": (census_text(stop=(0, 1, 0)), "the driver's record of command CRC checking after it crc_on_after_stop=1 (1 means the card may still be checking)"),
            "stop() left high speed on": (census_text(stop=(0, 0, 1)), "the driver still records the card in high speed (hs_active_after_stop=1): its CMD0 was not answered idle, "
                                          "or stop() found the worker already stopped and sent the card no CMD0"),
            "no hs_active_after_stop": (census_text().replace(" hs_active_after_stop=0", ""), "has no hs_active_after_stop"),
            "no STOP line": (census_text(omit=("STOP:",)), "no STOP line"),
            "NOINIT": (cog(noinit_census()), "could not initialize"),
        })
        for what, (text, phrase) in faults.items():
            out = self.check("4", "00000F14", text)
            self.assertTrue(any(l.startswith("CANARY") and phrase in l for l in out), (what, out))

    def test_a_capacity_line_without_stopped_or_first_fail_lba_is_a_canary(self):
        clean = cap_text()
        for key, phrase in (("stopped", "no stopped="), ("first_fail_lba", "no first_fail_lba=")):
            text = re.sub(r"(CAPACITY:[^\n]*?) %s=[^ \n]+" % key, r"\1", clean)
            self.assertNotEqual(text, clean, key)
            out = self.check("6b", "000001F4", text)
            self.assertTrue(any(l.startswith("CANARY") and phrase in l for l in out), (key, out))

    def test_a_load_arm_or_capacity_check_that_names_no_card_is_a_canary(self):
        for step, text in (("5", load_text(omit=("CARD: psn=",))), ("6b", cap_text(omit=("CARD: ",)))):
            self.assertNotIn("CARD: psn=", text, step)
            out = self.check(step, "00000F14" if step == "5" else "000001F4", text)
            self.assertTrue(any(l.startswith("CANARY") and "prints no CARD: psn= line" in l for l in out), (step, out))
        self.assertEqual(self.check("5", "00000F14", load_text()), [])

    # Init's five CMD0s all unanswered (init replies tries 5, replies $FFFF_FFFF, last $FF). The driver ends init
    # E_NO_CARD then, so an identify that answered after it is an older driver's transcript.
    INIT_NO_REPLY = dict(tries=5, replies="$FFFF_FFFF", last="$FF")

    def test_a_gate_or_recovery_identify_is_judged_as_an_identify(self):
        for step in ("pre-3b", "pre-rf1", "pre-2-retry", "R1", "R12"):
            out = "\n".join(self.check(step, "00000F14", identify_text(tries=3, last="$FF", notes=2, clock=250000000)))
            for phrase in ("init replies not in the well-behaved form", "init notes count 2", "250000000 Hz"):
                self.assertIn(phrase, out, step)
            self.assertEqual(self.check(step, "00000F14", identify_text()), [], step)
            # the August fields are steps 1 and 7's, and whether it answered is the runner's own CANARY
            self.assertEqual(self.check(step, "00000F14", identify_text(warnings="$40")), [], step)
            self.assertEqual(self.check(step, "00000F14", cog(["IDENTIFY-RESULT: answers=0 init_status=-3"])), [], step)
        # an id that is neither is not judged as one
        self.assertFalse(CG.is_gate_identify_step("Rx"))
        self.assertFalse(CG.is_gate_identify_step("rf1"))

    def test_init_unanswered_cmd0s_are_a_canary_of_every_identify_the_recovery_identifys_included(self):
        # no identify is excused its init replies: a recovery identify is judged as any identify
        for step in ("1", "pre-3b", "R1", "R12"):
            out = self.check(step, "00000F14", identify_text(**self.INIT_NO_REPLY))
            text = "\n".join(out)
            self.assertIn("CANARY: 00000F14 step %s: init replies not in the well-behaved form: CMD0 tries 5" % step, text)
            self.assertNotIn("NOTE:", text, step)

    def test_every_id_read_status_of_an_identify_is_judged(self):
        self.assertEqual(self.check("1", "00000F14", identify_text()), [])
        self.assertEqual(self.check("1", "00000F14", identify_text(vbr="skipped")), [])      # no partition to read is no failure
        for step in ("1", "7", "pre-3b", "R1"):
            for name, kwargs in (("scr", dict(scr_status=-7)), ("csd", dict(csd_status=-3)), ("sdstatus", dict(sdstatus=-7)),
                                 ("sector0", dict(sector0=-1000)), ("vbr", dict(vbr="-7"))):
                out = self.check(step, "00000F14", identify_text(**kwargs))
                self.assertTrue(any(l.startswith("CANARY: 00000F14 step %s: a read the identify made failed" % step) and
                                    "%s=" % name in l for l in out), (step, name, out))
        # a status that is not a number, or absent, is not shown to be a success; a missing line shows none of them
        text = identify_text().replace(" sdstatus=0", " sdstatus=x")
        self.assertTrue(any("a read the identify made failed (ID-READ sdstatus=x" in l for l in self.check("1", "00000F14", text)))
        text = identify_text().replace(" sector0=0", "")
        self.assertTrue(any("ID-READ sector0=absent" in l for l in self.check("1", "00000F14", text)))
        text = "\n".join(l for l in identify_text().splitlines() if "ID-READ:" not in l) + "\n"
        self.assertTrue(any("no ID-READ line" in l for l in self.check("1", "00000F14", text)))

    def test_a_census_that_switched_with_an_error_is_a_canary_and_not_yes(self):
        text = census_text(hs_err=-7)
        out = self.check("4", "00000F14", text)
        self.assertTrue(any("hs_ok=1 with hs_err=-7" in l for l in out), out)
        self.assertEqual(CG.hs_vocab(CG.parse_log(self.write("e.log", text))), "disagree")

    def test_a_card_whose_scr_is_all_zero_or_unread_is_never_a_decline(self):
        # A decline needs a valid SCR that says SD_SPEC 1 or above, and no-cmd6 a valid SCR that says SD_SPEC 0. An all-zero
        # SCR is not valid (its SD_BUS_WIDTHS lacks bits 0 and 2, which every card sets), so it shows neither, and nor does
        # an SCR the census did not read: its card is unknown.
        clean = census_text(hs_ok=0, hs_err=0, active=0)
        self.assertEqual(CG.hs_vocab(CG.parse_log(self.write("dec.log", clean))), "decline")
        zero = re.sub(r"REG-SCR:[^\n]*", "REG-SCR: $00 $00 $00 $00 $00 $00 $00 $00", clean)
        self.assertNotEqual(zero, clean)
        self.assertEqual(CG.hs_vocab(CG.parse_log(self.write("zero.log", zero))), "unknown")
        unread = "\n".join(l for l in clean.splitlines() if "REG-SCR:" not in l) + "\n"
        self.assertNotEqual(unread, clean)
        self.assertEqual(CG.hs_vocab(CG.parse_log(self.write("unread.log", unread))), "unknown")

    def test_the_scr_rule_gives_the_hs_word_and_the_class_one_reading(self):
        # Physical Layer 5.6: "any SD Card shall set at least bits 0 and 2" of SD_BUS_WIDTHS. An SCR not read, damaged, or
        # lacking either bit (an all-zero one included) gives no SD_SPEC: HS unknown, class unclassified, no sd_spec fact.
        # A valid SCR with SD_SPEC 0 is no-cmd6 and "not asked"; one with SD_SPEC 1 or above, refused cleanly, a decline.
        clean = census_text(hs_ok=0, hs_err=0, active=0)
        scr_line = lambda text: re.sub(r"REG-SCR:[^\n]*", "REG-SCR: " + text, clean)
        cases = {
            "not read": ("\n".join(l for l in clean.splitlines() if "REG-SCR:" not in l) + "\n", "unknown", "unclassified", None),
            "damaged": (clean.replace(VIOLET["SCR"], VIOLET["SCR"].replace("$C5", "$C5Z")), "unknown", "unclassified", None),
            "all zero": (scr_line("$00 $00 $00 $00 $00 $00 $00 $00"), "unknown", "unclassified", None),
            "no bit 0 (widths $4)": (scr_line("$02 $C4 $84 $83 $00 $00 $00 $00"), "unknown", "unclassified", None),
            "no bit 2 (widths $1)": (scr_line("$02 $C1 $84 $83 $00 $00 $00 $00"), "unknown", "unclassified", None),
            "SD_SPEC 0 with no bus width (widths $0)": (scr_line("$00 $80 $00 $00 $00 $00 $00 $00"), "unknown", "unclassified", None),
            "valid, SD_SPEC 0": (scr_line("$00 $85 $00 $00 $00 $00 $00 $00"), "no-cmd6", "not asked", 0),
            "valid, SD_SPEC 0, widths $F": (scr_line("$00 $8F $00 $00 $00 $00 $00 $00"), "no-cmd6", "not asked", 0),
            "valid, SD_SPEC 1": (scr_line(CLOUDISK["SCR"]), "decline", "declines cleanly", 1),
            "valid, SD_SPEC 2": (clean, "decline", "declines cleanly", 2),
        }
        for what, (text, word, cls, spec) in cases.items():
            path = self.write("scr.log", text)
            f = CG.parse_log(path)
            self.assertEqual(CG.hs_vocab(f), word, what)
            got_cls, why = CG.classify_hs(f, None, None)
            self.assertEqual(got_cls, cls, what)
            if word == "unknown":
                self.assertIn("no valid SCR", why, what)
            self.assertEqual(CG.facts_of("4", path).get("sd_spec"), spec, what)
            self.assertEqual(CG.scr_spec(f), spec, what)
        self.assertTrue(CG.scr_valid(b(VIOLET["SCR"])))
        self.assertFalse(CG.scr_valid([0] * 8))
        self.assertFalse(CG.scr_valid(b(VIOLET["SCR"])[:7]))

    def test_the_published_legend_defines_every_hs_word(self):
        doc = CG.build_state_doc([], None, set(), "")
        legend = [l for l in doc.splitlines() if l.startswith("`HS` keeps the August vocabulary")][0]
        for word in ("yes", "decline", "no-cmd6", "unverified", "disagree", "unknown", "not-asked", "errN"):
            self.assertIn("`%s`" % word if word not in ("yes", "decline", "no-cmd6") else word, legend, word)
        self.assertIn("`unknown` is a card the census holds no valid SCR of", legend)
        self.assertIn("SD_BUS_WIDTHS lacks bit 0 or bit 2", legend)
        # each word's own definition, not only its place in the vocabulary list
        self.assertIn("`yes` is a card that negotiated high speed and verified it over a verify sector", legend)
        self.assertIn("`decline` is a card the census says was asked (hs_asked=1) whose valid SCR says SD_SPEC 1 or above", legend)
        self.assertIn("`no-cmd6` is a card whose valid SCR says SD_SPEC 0, which the driver sends no CMD6", legend)
        self.assertIn("`unverified` for a card that negotiated over a verify sector that cannot tell a dead link", legend)
        self.assertIn("`disagree` for a census whose capability row contradicts itself", legend)
        self.assertIn("`not-asked` is a census that says the driver did not ask the card", legend)
        self.assertIn("`errN` a negotiation that failed with error N", legend)
        self.assertIn("`**?**` is a census that does not show the result", legend)
        self.assertIn("an err=0 row that would read as a decline without hs_asked=1", legend)

    def test_an_invalid_scr_is_marked_and_observed_as_no_card_s_sd_spec(self):
        def summary(scr):
            return {"psn": "00000F14", "name": "x", "canaries": [], "hs_class": "holds", "hs_reason": "", "excluded": {},
                    "decoded": {"scr": CG.decode_scr(b(scr))}, "census": {"regs": {"SCR": b(scr)}}}
        valid0, invalid0 = "$00 $85 $00 $00 $00 $00 $00 $00", "$00 $80 $00 $00 $00 $00 $00 $00"
        self.assertIn("SD_SPEC is 0", CG.behaviour_doc([summary(valid0)], {}))
        self.assertNotIn("SD_SPEC is 0", CG.behaviour_doc([summary(invalid0)], {}))
        self.assertIn("(SPEC=0) (not a valid SCR: SD_BUS_WIDTHS $0 lacks bit 0 or bit 2)", CG.decoded_row(summary(invalid0)))
        self.assertNotIn("not a valid SCR", CG.decoded_row(summary(valid0)))

    def test_the_census_crc7_rule_is_the_identifys(self):
        # the counterfeit flag excuses neither register: a CSD CRC-7 that fails is a canary, and a CID one is excused only
        # for the stored 16 bytes of a table row
        stored = "$05 $00 $0C $61 $73 $64 $66 $67 $22 $00 $00 $01 $F4 $01 $9C $00"
        self.assertTrue(self.expect["cards"]["000001F4"]["flags"]["counterfeit"])
        clean = census_text(psn="$000001F4")
        self.assertIn("REG-CRC7: cid=1 csd=1", clean)
        out = self.check("4", "000001F4", clean.replace("REG-CRC7: cid=1 csd=1", "REG-CRC7: cid=1 csd=0"))
        self.assertTrue(any("the CSD's own CRC7 does not match" in l for l in out), out)
        out = self.check("4", "000001F4", clean.replace("REG-CRC7: cid=1 csd=1", "REG-CRC7: cid=0 csd=1"))
        self.assertTrue(any("the CID's own CRC7 does not match" in l for l in out), out)
        on_row = clean.replace(VIOLET["CID"], stored).replace("REG-CRC7: cid=1 csd=1", "REG-CRC7: cid=0 csd=1")
        self.assertFalse(any("the CID's own CRC7" in l for l in self.check("4", "000001F4", on_row)))

    def test_a_dummy_crc_flag_alone_does_not_excuse_the_census_crc_counters(self):
        cold_set = self.write("cold04.log", identify_text("000001F4", warnings="$04"))
        cold_clear = self.write("cold00.log", identify_text("000001F4", warnings="$00"))
        for key in ("crc_std", "crc_post"):
            text = census_text(psn="$000001F4").replace("%s=0/0" % key, "%s=1/1" % key)
            for cold, flagged in ((None, True), (cold_clear, True), (cold_set, False)):
                out = self.check("4", "000001F4", text, cold=cold)
                self.assertEqual(any("%s=1/1" % key in l for l in out), flagged, (key, cold, out))

    def test_capacity_wrap_is_a_canary(self):
        # the instrument's last probe is LBA claimed - 1, so a card that holds everything prints verified-to = claimed - 1
        full = self.check("6b", "000001F4", cap_text())
        self.assertEqual([l for l in full if not l.startswith("NOTE")], [])
        wrap = "\n".join(self.check("6b", "000001F4", cap_text(verified=900000, wrap="yes")))
        self.assertIn("fake capacity", wrap)
        short = "\n".join(self.check("6b", "000001F4", cap_text(verified=1999998)))
        self.assertIn("capacity not verified to the claim", short)
        self.assertIn("a full pass prints 1999999", short)
        stopped = "\n".join(self.check("6b", "000001F4", cap_text(stopped="error-limit")))
        self.assertIn("error limit", stopped)
        self.assertIn("lower bound", stopped)

    def test_capacity_says_what_the_proof_excludes(self):
        # the NOTE is read from the proof field: the full proof says every modular wrap is excluded, and what is not claimed
        notes = [l for l in self.check("6b", "000001F4", cap_text()) if l.startswith("NOTE")]
        self.assertEqual(len(notes), 1)
        self.assertIn("every wrap of the form LBA -> LBA mod N, for every N from 1 to claimed-1, is excluded", notes[0])
        self.assertNotIn("power-of-two", notes[0])
        # a lattice-only proof says exactly what it leaves out, and is never called verified
        out = self.check("6b", "000001F4", cap_text(proof="lattice-2048"))
        note = [l for l in out if l.startswith("NOTE")][0]
        self.assertIn("N / gcd(N, 2048)", note)
        self.assertTrue(any(l.startswith("CANARY") and "capacity UNPROVEN: proof=lattice-2048" in l for l in out), out)
        # and the published texts read the field too
        self.assertIn("only a wrap at a power-of-two size", CG.capacity_proof_text({"proof": "pow2-only"}))
        cap = CG.parse_log(self.write("lat.log", cap_text(proof="lattice-2048")))["capacity"]
        row = CG.decoded_row({"name": "x", "psn": "000001F4", "capacity": cap,
                              "decoded": {"csd": None, "scr": None, "ocr": None, "sdstat": None}})
        self.assertIn("capacity UNPROVEN (proof=lattice-2048)", row)

    def test_the_capacity_fixture_is_the_instruments_own_line(self):
        self.assertEqual(instrument_line(CAPACITY_SOURCE, "CAPACITY:", 2000000, 1999999, -1, 3088, 3088, "no", "every-modular-wrap", "none"),
                         "CAPACITY: claimed=2000000 verified-to=1999999 first_fail_lba=-1 held=3088 of 3088 wrap=no "
                         "proof=every-modular-wrap stopped=none")
        self.assertEqual(instrument_line(CAPACITY_SOURCE, "CAP-WITNESS:", 2048, 2048, 2048, 2048, 0, 0, 0, 0, 0),
                         "CAP-WITNESS: sectors=2048 written=2048 read=2048 held=2048 mismatched=0 left_over=0 aliases=0 "
                         "write_errors=0 read_errors=0")
        # the generator's reader and the instrument's writer agree on every field name
        f = CG.parse_log(self.write("c.log", cap_text()))
        self.assertEqual(f["capacity"], {"claimed": 2000000, "verified_to": 1999999, "wrap": "no", "stopped": "none",
                                         "held": 3088, "total": 3088, "first_fail_lba": -1, "proof": "every-modular-wrap"})
        self.assertEqual(f["cap_witness"]["held"], 2048)
        self.assertEqual(f["cap_readback"]["lost_between"], 0)
        self.assertEqual(f["cap_selfcheck"]["known_answer"], "pass")
        self.assertEqual(f["cap_closed"], {"stop": 0})

    def test_the_capacity_proof_words_are_the_instruments_own(self):
        with open(CAPACITY_SOURCE, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn('@"%s"' % CG.CAPACITY_FULL_PROOF, text)
        self.assertIn('@"lattice-%d"', text)
        self.assertIn('@"pow2-only"', text)

    def test_the_capacity_claim_is_held_to_the_census(self):
        census = self.write("census.log", census_text())
        ok = self.check("6b", "000001F4", cap_text(claimed=59638 * 2048), census=census)
        self.assertEqual([l for l in ok if l.startswith("CANARY")], [])
        out = self.check("6b", "000001F4", cap_text(claimed=2000000), census=census)
        self.assertTrue(any("differs from the census's driver sector count" in l for l in out), out)
        unknown = self.write("census_u.log", census_text(csd_parsed=0).replace("CARD-DRV: unknown sectors=122138624", "CARD-DRV: unknown sectors=x"))
        out = self.check("6b", "000001F4", cap_text(claimed=59638 * 2048), census=unknown)
        self.assertTrue(any("gives no driver sector count" in l for l in out), out)

    def test_every_capacity_fault_alone_is_a_canary(self):
        faults = {
            "wrap yes": (dict(wrap="yes"), "fake capacity"),
            "wrap unknown": (dict(wrap="unknown"), "neither yes nor no"),
            "held below total": (dict(held=3000), "only 3000 of 3088 points held"),
            "first_fail_lba present": (dict(first_fail=1234), "first_fail_lba=1234"),
            "proof pow2-only": (dict(proof="pow2-only"), "capacity UNPROVEN"),
            "proof lattice only": (dict(proof="lattice-2048"), "capacity UNPROVEN: proof=lattice-2048"),
            "proof absent kind": (dict(proof="nothing"), "proof=nothing"),
            "no CAP-WITNESS": (dict(omit=("CAP-WITNESS",)), "no CAP-WITNESS"),
            "witness not whole": (dict(witness=(2048, 2048, 2048, 2040, 8, 0, 8, 0, 0)), "CAP-WITNESS held=2040 of sectors=2048"),
            "witness read error": (dict(witness=(2048, 2048, 2048, 2048, 0, 0, 0, 0, 1)), "CAP-WITNESS read_errors=1"),
            "witness alias": (dict(witness=(2048, 2048, 2048, 2048, 0, 0, 3, 0, 0)), "CAP-WITNESS aliases=3"),
            "a CAP-ERRORS count": (dict(errors=(0, 0, 2, 0, 0, 0, 0, 0, 8)), "CAP-ERRORS read=2"),
            "a failed first read-back": (dict(errors=(0, 3, 0, 0, 0, 0, 0, 0, 8)), "CAP-ERRORS first_read=3"),
            "no CAP-ERRORS": (dict(omit=("CAP-ERRORS",)), "no CAP-ERRORS"),
            "prefill write errors": (dict(prefill_errors=(1, 0)), "CAP-PREFILL write_errors=1"),
            "no CAP-CLOSED": (dict(omit=("CAP-CLOSED",)), "no CAP-CLOSED"),
            "lost between read-backs": (dict(lost=2), "lost_between"),
            "gap mismatch": (dict(gap_mismatch=1), "gap_mismatch_sectors=1"),
            "gap errors": (dict(gap_errors=3), "gap_errors=3"),
            "prefill expected_match": (dict(expected_match=1), "expected_match=1"),
            "known answer fail": (dict(known="fail"), "known_answer=fail"),
            "known answer skipped": (dict(known="skipped"), "known_answer=skipped"),
            "stop negative": (dict(stop=-20), "CAP-CLOSED stop=-20"),
            "no CAP-READBACK": (dict(omit=("CAP-READBACK",)), "no CAP-READBACK"),
            "no CAP-PREFILL": (dict(omit=("CAP-PREFILL",)), "no CAP-PREFILL"),
            "no CAP-SELFCHECK": (dict(omit=("CAP-SELFCHECK",)), "no CAP-SELFCHECK"),
            "a refused card": (dict(refused="near-miss"), "CARD-REFUSED"),
            "a truncated line": (dict(instrument="instrument ok\nCAP-TRUNCATED: x"), "buffer cap"),
        }
        for what, (kw, phrase) in faults.items():
            out = self.check("6b", "000001F4", cap_text(**kw))
            self.assertTrue(any(l.startswith("CANARY") and phrase in l for l in out), (what, out))
        # a malformed CAPACITY line is not a pass
        bad = cap_text().replace("claimed=2000000", "claimed=2000x")
        self.assertTrue(any("malformed" in l or "no CAPACITY" in l for l in self.check("6b", "000001F4", bad)))
        # a damaged value is unknown, never 0: each one alone is a canary
        for field, phrase in (("lost_between=0", "CAP-READBACK lost_between is absent"),
                              ("gap_errors=0", "CAP-READBACK gap_errors is absent"),
                              ("expected_match=0", "CAP-PREFILL expected_match=absent"),
                              ("stop=0", "no CAP-CLOSED line with stop")):
            damaged = cap_text().replace(field, field.replace("=0", "=1x"), 1)
            out = self.check("6b", "000001F4", damaged)
            self.assertTrue(any(l.startswith("CANARY") and phrase in l for l in out), (field, out))
        # and the one clean transcript has none, the pow2 NOTE aside
        self.assertEqual([l for l in self.check("6b", "000001F4", cap_text()) if l.startswith("CANARY")], [])

    SUITE_FAIL = ["* Test #4: CRC match count increases by one after a raw sector read", "   -> FAIL",
                  "* Test #9: Something else", "   -> FAIL", "* 40 Tests - Pass: 38, Fail: 2"]

    def test_suite_failures(self):
        out = self.check("3b", "00000F14", cog(self.SUITE_FAIL), run_exit=5)
        self.assertEqual(len(out), 1)
        self.assertIn("#4", out[0])
        self.assertIn("#9", out[0])
        self.assertEqual(self.check("3b", "00000F14", cog(["* Test #1: ok", "   -> pass", "* 1 Tests - Pass: 1, Fail: 0"])), [])

    REG_CRC_TITLE = "Register reads recover from one corrupt CRC and return the register a clean read does"
    CRC_ONLY = ["* Test #4: " + REG_CRC_TITLE, "   -> FAIL", "* 1 Tests - Pass: 0, Fail: 1"]
    CRC_AND_OTHER = ["* Test #4: " + REG_CRC_TITLE, "   -> FAIL", "* Test #9: Something else", "   -> FAIL",
                     "* 40 Tests - Pass: 38, Fail: 2"]

    def dummy_cold(self, psn="000001F4", warnings="$04"):
        return self.write("cold_%s_%s.log" % (psn, warnings.strip("$")), identify_text(psn, warnings=warnings))

    def test_dummy_crc_failures_are_premise_invalid_not_canaries(self):
        cold = self.dummy_cold()
        out = self.check("3b", "000001F4", cog(self.CRC_ONLY), run_exit=5, cold=cold)
        self.assertEqual([l.split(":")[0] for l in out], ["PREMISE-INVALID"], out)
        # the CRC suite classifies the card's data-CRC kind itself: nothing in it is set aside
        crc_suite = self.check("3a", "000001F4", cog(self.CRC_ONLY), run_exit=5, cold=cold)
        self.assertEqual([l.split(":")[0] for l in crc_suite], ["CANARY"], crc_suite)
        # only a test on the named list is premise-invalid; any other failure still is a canary
        mixed = self.check("3b", "000001F4", cog(self.CRC_AND_OTHER), run_exit=5, cold=cold)
        self.assertTrue(any(l.startswith("PREMISE-INVALID") and "#4" in l for l in mixed), mixed)
        self.assertTrue(any(l.startswith("CANARY") and "#9" in l for l in mixed), mixed)
        self.assertFalse(any(l.startswith("CANARY") and "#4" in l for l in mixed), mixed)
        # a title that only says "CRC" is not on the list, in this suite or another
        for step in ("3b", "3e", "6"):
            other = self.check(step, "000001F4", cog(["* Test #4: CRC match count increases by one after a raw sector read",
                                                      "   -> FAIL", "* 1 Tests - Pass: 0, Fail: 1"]), run_exit=5, cold=cold)
            self.assertEqual([l.split(":")[0] for l in other], ["CANARY"], (step, other))
        # a listed title in a suite it does not belong to is not set aside either
        wrong = self.check("3c", "000001F4", cog(self.CRC_ONLY), run_exit=5, cold=cold)
        self.assertEqual([l.split(":")[0] for l in wrong], ["CANARY"], wrong)
        # a card with a real CRC gets no such excuse
        real = self.check("3b", "00000F14", cog(self.CRC_ONLY), run_exit=5, cold=self.dummy_cold("00000F14", "$00"))
        self.assertEqual([l.split(":")[0] for l in real], ["CANARY"])

    def test_the_dummy_crc_excuse_needs_the_flag_and_the_cold_identify_together(self):
        # the warnings bit alone is the driver's own verdict: a driver that set it wrongly would excuse exactly the tests that
        # show it. Without the flag the failure stays a CANARY, and the disagreement is named.
        alone = self.check("3b", "00000F14", cog(self.CRC_ONLY), run_exit=5, cold=self.dummy_cold("00000F14", "$04"))
        self.assertFalse(any(l.startswith("PREMISE-INVALID") for l in alone), alone)
        self.assertTrue(any(l.startswith("CANARY") and "#4" in l for l in alone), alone)
        self.assertTrue(any(l.startswith("CANARY") and "no dummy_crc flag" in l for l in alone), alone)
        # the flag over a cold identify whose bit is clear: the card sent a real CRC, the premise held, nothing is excused
        clear = self.check("3b", "000001F4", cog(self.CRC_ONLY), run_exit=5, cold=self.dummy_cold("000001F4", "$00"))
        self.assertFalse(any(l.startswith("PREMISE-INVALID") for l in clear), clear)
        self.assertTrue(any(l.startswith("CANARY") and "CW_NO_DATA_CRC clear" in l for l in clear), clear)
        # the flag with no cold identify at all: nothing shows the card sent a dummy CRC this seating
        none = self.check("3b", "000001F4", cog(self.CRC_ONLY), run_exit=5)
        self.assertFalse(any(l.startswith("PREMISE-INVALID") for l in none), none)
        self.assertTrue(any(l.startswith("CANARY") and "#4" in l for l in none), none)

    def test_the_set_aside_titles_are_the_suites_own(self):
        for step, source in CG.DATA_CRC_SUITE_SOURCES.items():
            with open(os.path.join(ROOT, "src", "regression-tests", source), encoding="utf-8") as handle:
                text = handle.read()
            for title in CG.DATA_CRC_SET_ASIDE[step]:
                self.assertIn('"%s"' % title, text, (step, title))

    def test_a_set_aside_failure_still_leaves_every_other_marker_a_canary(self):
        # exit 5 with the one set-aside failure and a SETUP FAILED line: the set-aside test explains its own lines only
        text = self.CRC_ONLY[:2] + ["SETUP FAILED: card gone"] + self.CRC_ONLY[2:]
        out = self.check("3b", "000001F4", cog(text), run_exit=5, cold=self.dummy_cold())
        self.assertTrue(any(l.startswith("PREMISE-INVALID") for l in out), out)
        self.assertTrue(any(l.startswith("CANARY") and "SETUP FAILED" in l for l in out), out)

    def test_suite_totals_are_held_to_the_failed_tests(self):
        # a fail count the desk scan cannot find a test for
        out = self.check("3c", "00000F14", cog(["* Test #1: ok", "   -> pass", "* 1 Tests - Pass: 0, Fail: 1"]), run_exit=5)
        self.assertTrue(any("the totals line says 1 test(s) failed and the desk scan found 0" in l for l in out), out)
        # pass + fail short of the count with nothing NOT RUN
        out = self.check("3c", "00000F14", cog(["* Test #1: ok", "   -> pass", "* 3 Tests - Pass: 1, Fail: 0"]))
        self.assertTrue(any("does not add up" in l for l in out), out)
        # exit 0 does not hide a failure total
        out = self.check("3c", "00000F14", cog(["* Test #1: ok", "   -> FAIL", "* 1 Tests - Pass: 0, Fail: 1"]), run_exit=0)
        self.assertTrue(any(l.startswith("CANARY") for l in out), out)

    def test_expect_mismatch_lines_are_failures_the_totals_count(self):
        # the framework adds one failure to the Fail count per "EXPECT MISMATCH" line (checkExpectation()): no test failed,
        # the totals line says Fail: 1, and that is neither "does not add up" nor a failed count the desk scan cannot place
        text = ["* Test #1: ok", "   -> pass", "* Test #2: ok", "   -> pass",
                "*  EXPECT MISMATCH: 2 test(s) opened, 3 declared", "* 2 Tests - Pass: 2, Fail: 1"]
        out = self.check("3a", "00000F14", cog(text), run_exit=5)
        self.assertFalse(any("does not add up" in l for l in out), out)
        self.assertFalse(any("the totals line says" in l for l in out), out)
        # a Fail count one above what the lines account for is still reported
        out = self.check("3a", "00000F14", cog(text[:4] + ["* 2 Tests - Pass: 2, Fail: 2"]), run_exit=5)
        self.assertTrue(any("the totals line says 2 test(s) failed" in l for l in out), out)
        # a failed test plus an EXPECT MISMATCH line: Fail: 2 over 2 tests, Pass: 1
        mixed = ["* Test #1: ok", "   -> pass", "* Test #2: bad", "   -> FAIL",
                 "*  EXPECT MISMATCH: 1 sub-check(s) run in the fixed tests, 2 declared", "* 2 Tests - Pass: 1, Fail: 2"]
        out = self.check("3a", "00000F14", cog(mixed), run_exit=5)
        self.assertFalse(any("does not add up" in l or "the totals line says" in l for l in out), out)

    def test_check_step_needs_its_exit_status(self):
        rc = subprocess.run([sys.executable, "-I", os.path.join(HERE, "catalog_generate.py"), "check-step", "--psn", "00000F14",
                             "--step", "3b", "--log", self.write("e.log", cog(["* 1 Tests - Pass: 1, Fail: 0"]))],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE).returncode
        self.assertEqual(rc, 2)

    def test_not_run_is_a_note_never_a_canary(self):
        out = self.check("3a", "00000F14", cog(["* Test #1: x", "   -> NOT RUN: unknown card", "* 1 Tests - Pass: 0, Fail: 0"]))
        self.assertEqual([l.split(":")[0] for l in out], ["NOTE"])

    def test_a_line_printed_twice_with_two_values_or_damaged_is_a_canary_and_unfit(self):
        base = census_text()
        prefix = "[2026-11-20T10:00:00.000] Cog0  "
        cases = {
            "a second CLOCK": (base.replace("CLOCK: 320000000 card=1\n", "CLOCK: 320000000 card=1\n" + prefix + "CLOCK: 300000000 card=1\n", 1),
                               "two different CLOCK lines"),
            "a second capability row": (base + [l for l in base.splitlines() if "op=capability" in l][0].replace("caps=8", "caps=10") + "\n",
                                        "two different capability row lines"),
            "a second STOP": (base.replace("instrument ok", "STOP: status=-1 crc_on_after_stop=0 hs_active_after_stop=0 card=1\ninstrument ok"),
                              "two different STOP lines"),
            "a second REG-CSD": (base.replace("  REG-OCR:", "  REG-CSD: " + CLOUDISK["CSD"] + "\n" + prefix + "  REG-OCR:"), "two different REG-CSD lines"),
            "a damaged REG-SCR token": (base.replace(VIOLET["SCR"], VIOLET["SCR"].replace("$C5", "$C5Z")), "REG-SCR line is damaged"),
            "a short REG-OCR": (base.replace("REG-OCR: $C0 $FF $80 $00", "REG-OCR: $C0 $FF $80"), "REG-OCR line is damaged"),
        }
        for what, (text, phrase) in cases.items():
            self.assertNotEqual(text, base, what)
            out = self.check("4", "00000F14", text)
            self.assertTrue(any(l.startswith("CANARY") and phrase in l for l in out), (what, out))
            unfit = CG.transcript_unfit(CG.parse_log(self.write("u.log", text)), "00000F14", kind="census")
            self.assertTrue(unfit and (phrase.split(" line")[0] in unfit), (what, unfit))
        # the same line printed twice, word for word, says nothing new
        twice = base.replace("instrument ok", "STOP: status=0 crc_on_after_stop=0 hs_active_after_stop=0 card=1\ninstrument ok")
        self.assertEqual(twice.count("STOP: status=0 crc_on_after_stop=0 hs_active_after_stop=0 card=1"), 2)
        self.assertIsNone(CG.transcript_unfit(CG.parse_log(self.write("t.log", twice)), "00000F14", kind="census"))
        # a census line cut in capture (no card=<n> at its end) is a canary and unfit, as a damaged register is: a value in
        # it may read as a smaller one
        cut = base.replace("hs_active_after_stop=0 card=1", "hs_active_after_stop=0")
        self.assertNotEqual(cut, base)
        out = self.check("4", "00000F14", cut)
        self.assertTrue(any(l.startswith("CANARY") and "does not end in card=<n>" in l for l in out), out)
        unfit = CG.transcript_unfit(CG.parse_log(self.write("c.log", cut)), "00000F14", kind="census")
        self.assertTrue(unfit and "does not end in card=<n>" in unfit, unfit)
        # a damaged register is not read at all, never shortened
        f = CG.parse_log(self.write("d.log", cases["a damaged REG-SCR token"][0]))
        self.assertNotIn("SCR", f["regs"])

    def test_an_identify_whose_card_line_and_l1_name_two_cards_is_a_canary_and_unfit(self):
        text = identify_text().replace("psn=$00000F14", "psn=$00000F15")
        out = self.check("1", "00000F14", text)
        self.assertTrue(any(l.startswith("CANARY") and "name two cards" in l for l in out), out)
        f = CG.parse_log(self.write("c.log", text))
        self.assertIn("is 00000F15", CG.transcript_unfit(f, "00000F14", kind="cold"))
        self.assertIn("its L1 PSN is 00000F14", CG.transcript_unfit(f, "00000F15", kind="cold"))     # neither card's evidence

    # The three counterfeits the table holds by their stored 16 bytes (CID byte 15 $00: no CRC-7 and an end bit of 0)
    STORED_CRC_CIDS = {"000001F4": "$05 $00 $0C $61 $73 $64 $66 $67 $22 $00 $00 $01 $F4 $01 $9C $00",
                       "00001680": "$05 $00 $0C $61 $73 $64 $66 $67 $22 $00 $00 $16 $80 $01 $9B $00",
                       "00019B39": "$05 $00 $0C $61 $73 $64 $66 $67 $22 $00 $01 $9B $39 $01 $9B $00"}

    def test_a_stored_crc_cid_the_table_permits_is_not_a_crc7_canary_and_any_other_is(self):
        crc_canary = "a register's own CRC7 does not match"
        for psn, cid in self.STORED_CRC_CIDS.items():
            raw = CG.reg_bytes(cid)
            self.assertFalse(CG.decode_cid(raw)["crc7_ok"], psn)
            self.assertIsNotNone(CG.stored_cid_row(raw, CG.CARDS_TABLE_PATH), psn)            # the table's own row
            out = self.check("1", psn, identify_text(psn, cid=cid, warnings="$04"))
            self.assertIn("REG-CRC7: cid=0", open(os.path.join(self.tmp, "step1.log")).read(), psn)
            self.assertFalse(any(crc_canary in l for l in out), (psn, out))
            # one byte changed: no row holds those 16 bytes, so the failed CRC-7 is a canary again
            changed = cid.replace("$01 $9C $00", "$01 $9D $00") if psn == "000001F4" else cid.replace("$67 $22", "$67 $23")
            self.assertNotEqual(changed, cid)
            self.assertIsNone(CG.stored_cid_row(CG.reg_bytes(changed), CG.CARDS_TABLE_PATH), psn)
            out = self.check("1", psn, identify_text(psn, cid=changed, warnings="$04"))
            self.assertTrue(any(crc_canary in l for l in out), (psn, out))
        # the counterfeit flag alone clears nothing: a flagged card whose CID fails its CRC-7 and is no table row is a canary
        self.assertTrue(self.expect["cards"]["000001F4"]["flags"]["counterfeit"])
        bad = self.STORED_CRC_CIDS["000001F4"][:-3] + "$01"
        out = self.check("1", "000001F4", identify_text("000001F4", cid=bad, warnings="$04"))
        self.assertTrue(any(crc_canary in l for l in out), out)

    def test_the_identifys_date_and_crc_verdicts_are_read(self):
        bad_date = identify_text().replace("mdt_ok=1", "mdt_ok=0")
        self.assertTrue(any("mdt_ok=0" in l for l in self.check("1", "00000F14", bad_date)))
        disagree = identify_text().replace("cid_crc7=1", "cid_crc7=0")
        self.assertTrue(any("cid_crc7=0 and the desk's CRC-7" in l for l in self.check("1", "00000F14", disagree)))
        self.assertEqual(self.check("1", "00000F14", identify_text()), [])

    def test_a_clock_is_read_only_from_the_lines_that_state_one(self):
        f = CG.parse_log(self.write("k.log", cog(["SOMETHING: clkfreq=200000000", "instrument ok"])))
        self.assertNotIn("clock_hz", f)
        f = CG.parse_log(self.write("s.log", cog(["* CLOCK: clkfreq=270000000 RT_CLKFREQ=270000000 default_hp=6 default_hz=22500000 hs_hz=45000000"])))
        self.assertEqual(f["clock_hz"], 270000000)

    def test_the_d1_class_is_the_fingerprint_the_d1_cards_showed_and_no_other(self):
        # only the crc_hs the D1 cards showed is the fingerprint; every other value keeps its crc_hs CANARY
        for crc_hs, cls in (("2/3", "pending D1"), ("1/1", "switches but misbehaves"), ("4/9", "switches but misbehaves"),
                            ("2/2", "switches but misbehaves"), ("3/3", "switches but misbehaves"),
                            ("02/3", "switches but misbehaves"),
                            ("0/0", "switches but misbehaves"), ("0/2", "switches but misbehaves"),
                            ("3/0", "switches but misbehaves"), ("x/3", "switches but misbehaves")):
            c = CG.parse_log(self.write("d1.log", census_text(hs_ok=0, hs_err=-7, active=0, crc_hs=crc_hs, trace="verify_failed")))
            self.assertEqual(CG.classify_hs(c, None, None)[0], cls, crc_hs)
            exempt = not any("crc_hs=" in l for l in self.check("4", "00000F14", census_text(hs_ok=0, hs_err=-7, active=0,
                                                                                                crc_hs=crc_hs, trace="verify_failed")))
            self.assertEqual(exempt, cls == "pending D1" or crc_hs == "0/0", crc_hs)

    def test_the_d1_fingerprint_is_the_value_the_stage4_cards_recorded(self):
        # every stage4 row of the August CARD-STATE.md carries the one crc_hs value the fingerprint names, and it is one
        # verify read whose every attempt the driver made failed its CRC. The rows are a fixture copy of the August
        # table's (AUGUST_STAGE4_ROWS): generate --write replaces the tree's CARD-STATE.md, and this test must not
        # change its answer when it does.
        rows = [l for l in AUGUST_STAGE4_ROWS.splitlines() if l.startswith("| ") and "**stage4**" in l]
        self.assertEqual(len(rows), 4)
        self.assertEqual({row.strip().strip("|").split("|")[-1].strip() for row in rows}, {CG.D1_CRC_HS})
        # the fixture is held to the record: august_doc() is the archive's copy once it exists, and the tree's until then,
        # which is the August one because generate --write refuses without the archive
        with open(august_doc("CARD-STATE.md"), encoding="utf-8") as handle:
            recorded = [l for l in handle.read().splitlines() if l.startswith("| ") and "**stage4**" in l]
        self.assertEqual(recorded, rows)
        with open(DRIVER_SOURCE, encoding="utf-8") as handle:
            m = re.search(r"^\s*MAX_READ_CRC_RETRIES\s*=\s*(\d+)", handle.read(), re.M)
        retries = int(m.group(1))
        self.assertEqual(CG.D1_CRC_HS, "%d/%d" % (retries - 1, retries))

    def test_format_must_report_success(self):
        self.assertEqual(self.check("2", "00000F14", cog(["FORMAT SUCCESSFUL"])), [])
        self.assertIn("FORMAT SUCCESSFUL", "\n".join(self.check("rf1", "00000F14", cog(["FORMAT FAILED"]))))


class ExpectTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.built = EB.build(august_doc("CARD-STATE.md"), august_doc("CARD-STATE-NOTES.md"),
                             august_doc("COUNTERFEIT-CARDS.md"), os.path.join(ROOT, "DOCs", "cards"))

    def flagged(self, flag):
        return {p for p, c in self.built["cards"].items() if c["flags"][flag]}

    def test_flags(self):
        self.assertEqual(self.flagged("no_cmd6"), set())     # no censused card is SD_SPEC 0
        self.assertNotIn("pre_2_0", self.built["cards"]["000001F4"]["flags"])
        self.assertEqual({p for p, c in self.built["cards"].items() if c.get("hs_august_asked") is False},
                         {"00001680", "00019B39", "000001F4"})
        self.assertEqual(self.flagged("dummy_crc"), {"00001680", "00019B39", "000001F4"})
        self.assertEqual(self.flagged("counterfeit"), {"00001680", "00019B39", "000001F4", "0AA81F11", "D9FB539C"})
        self.assertEqual(self.flagged("never_format"), {"00000E2F"})
        self.assertEqual(self.flagged("conditional"), {"5BFECCD8"})

    def test_every_flag_names_its_source(self):
        for psn, card in self.built["cards"].items():
            for flag, value in card["flags"].items():
                if value:
                    self.assertTrue(card["flag_sources"].get(flag), (psn, flag))

    def test_scope(self):
        scopes = {p: c["scope"] for p, c in self.built["cards"].items()}
        self.assertEqual({p for p, s in scopes.items() if s == "cannot-run"}, {"00000000", "0000058F", "D9FB539C"})
        self.assertEqual(scopes["33549024"], "retired")
        self.assertEqual(scopes["31899471"], "full")
        self.assertEqual(scopes["00000E2F"], "read-only-elsewhere")
        self.assertEqual(sum(1 for s in scopes.values() if s == "full"), 32)     # the plan's 32 seatings

    def test_every_card_expects_the_switch_asked_anyway_to_be_refused(self):
        # 4.3.10.3: a selection the card does not support is refused with $F and changes nothing
        self.assertEqual({c.get("hs_switch_anyway_expected") for c in self.built["cards"].values()}, {"$F"})

    def test_august_classes(self):
        c = self.built["cards"]
        self.assertEqual(c["00000F14"]["hs_class_expected"], "holds")
        self.assertEqual(c["300ED3B0"]["hs_class_expected"], "pending D1")
        self.assertEqual(c["43694009"]["hs_class_expected"], "declines cleanly")
        self.assertTrue(c["000001F4"]["hs_class_expected"].startswith("no baseline"))

    def scratch(self, name, text):
        folder = tempfile.mkdtemp(prefix="catexp_")
        self.addCleanup(shutil.rmtree, folder, True)
        path = os.path.join(folder, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def build_with(self, card_state=None, notes=None):
        return EB.build(card_state or august_doc("CARD-STATE.md"), notes or august_doc("CARD-STATE-NOTES.md"),
                        august_doc("COUNTERFEIT-CARDS.md"), os.path.join(ROOT, "DOCs", "cards"))

    def test_sd_spec_and_no_cmd6_come_only_from_a_valid_scr(self):
        # Table 5-21: every card sets SD_BUS_WIDTHS bits 0 and 2, so an SCR without them states no SD_SPEC and no no_cmd6
        text = open(august_doc("CARD-STATE.md"), encoding="utf-8").read()
        m = re.search(r"### `\$00000F14` .*?\nSCR: ([^\n]*)", text, re.S)
        self.assertIsNotNone(m)
        for scr, spec, no_cmd6 in (("$00 $80 $00 $00 $00 $00 $00 $00", None, False),     # SD_SPEC 0, widths $0
                                   ("$00 $00 $00 $00 $00 $00 $00 $00", None, False),     # all zero
                                   ("$00 $85 $00 $00 $00 $00 $00 $00", 0, True),         # SD_SPEC 0, widths $5
                                   ("$01 $85 $00 $00 $00 $00 $00 $00", 1, False)):
            doc = self.scratch("CARD-STATE.md", text[:m.start(1)] + scr + text[m.end(1):])
            card = self.build_with(card_state=doc)["cards"]["00000F14"]
            self.assertEqual(card["identify"]["scr"], scr)
            self.assertEqual(card["identify"].get("sd_spec"), spec, scr)
            self.assertEqual(card["flags"]["no_cmd6"], no_cmd6, scr)
        # the dead EVO's all-zero SCR records no SD_SPEC in the built table
        self.assertNotIn("sd_spec", self.built["cards"]["00000000"]["identify"])

    def test_a_card_the_notes_name_only_by_a_list_line_refuses_the_build(self):
        notes = open(august_doc("CARD-STATE-NOTES.md"), encoding="utf-8").read()
        row = [l for l in notes.splitlines() if l.startswith("| `$31899471`")][0]
        listed = CG.unpublished_line({"psn": "31899471", "cells": [c.strip() for c in row.strip().strip("|").split("|")]})
        self.assertIsNotNone(CG._NOTE_LIST_LINE.match(listed))
        with self.assertRaises(ValueError) as caught:
            self.build_with(notes=self.scratch("CARD-STATE-NOTES.md", notes.replace(row, listed)))
        self.assertIn("$31899471 only by a list line", str(caught.exception))
        # a list line whose card a table row names builds as before
        extra = "\n" + CG.superseded_line({"psn": "00000F14", "superseded": True, "body": "a note"}) + "\n"
        built = self.build_with(notes=self.scratch("CARD-STATE-NOTES.md", notes + extra))
        self.assertEqual(built, self.built)

    def test_the_file_in_the_tree_is_what_the_builder_makes(self):
        path = os.path.join(HERE, "catalog_expect.json")
        if not os.path.isfile(path):
            self.skipTest("catalog_expect.json has not been generated")
        self.assertEqual(json.load(open(path)), json.loads(json.dumps(self.built)))

    def test_expect_get_reads_the_table(self):
        out = os.popen("python3 -I %s expect-get 000001F4 2>&1" % os.path.join(HERE, "catalog_generate.py")).read()
        self.assertIn("counterfeit=1", out)
        self.assertIn("dummy_crc=1", out)
        self.assertIn("no_cmd6=0", out)
        self.assertIn("hs_august_asked=0", out)


class Generate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="catgen_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.catalog = os.path.join(self.tmp, "catalog")
        self.cards = os.path.join(self.tmp, "cards")
        os.makedirs(self.cards)
        for name in ("CARD-STATE.md", "CARD-STATE-NOTES.md"):
            shutil.copy(august_doc(name), os.path.join(self.cards, name))
        self.expect = os.path.join(HERE, "catalog_expect.json")
        self.folder = self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census_text()),
                                             "5": ("05-hs_load.log", load_text())})
        with open(os.path.join(self.folder, "CANARY"), "w") as handle:
            handle.write("CANARY: 00000F14 step 3b: FAIL in test(s) #4 x\n")

    BUILD_TXT = ("psn={psn}\nstart_utc=t\npnut_ts=v1.55.12\nsource_sha=abc\nclean\ndirty_files=\nmd5_table_source_sha=abc\n"
                 "flags: no_cmd6=0 counterfeit=0 dummy_crc=0 conditional=0\nmode=full\npnut-term-ts: x\ndirty_tools=\n"
                 "catalog_expect_path=tools/catalog_expect.json\ncatalog_cards_dir=DOCs/cards\nend_utc=t\nvisit_exit=0\n")

    def seat(self, psn, logs, status="ran", exit_code="0", rows=None):
        """A seating folder: the transcripts given as {step: (file name, text)}, a steps.tsv naming them, the empty
        CANARY file the runner writes before the first step, and the clean build.txt of a visit that ended 0."""
        folder = os.path.join(self.catalog, psn)
        os.makedirs(folder, exist_ok=True)
        if not os.path.isfile(os.path.join(folder, "CANARY")):
            open(os.path.join(folder, "CANARY"), "w").close()
        with open(os.path.join(folder, "build.txt"), "w") as handle:
            handle.write(self.BUILD_TXT.format(psn=psn))
        tsv = ["step\tname\tstatus\trun_test_exit\tseconds\tclock_hz\tlog\tstart_utc\tnote"]
        for step, (name, text) in logs.items():
            with open(os.path.join(folder, name), "w") as handle:
                handle.write(text)
            tsv.append("\t".join([step, "x", status, exit_code, "1", "320000000", name, "t", ""]))
        for row in rows or []:
            tsv.append(row)
        with open(os.path.join(folder, "steps.tsv"), "w") as handle:
            handle.write("\n".join(tsv) + "\n")
        return folder

    def run_gen(self, *extra):
        return CG.main(["generate", "--catalog-dir", self.catalog, "--cards-dir", self.cards, "--expect", self.expect] + list(extra))

    def generated(self, name):
        with open(os.path.join(self.catalog, "_generated", name)) as handle:
            return handle.read()

    def test_files_and_rows(self):
        self.assertEqual(self.run_gen(), 0)
        gen = os.path.join(self.catalog, "_generated")
        for name in ("CARD-STATE.generated.md", "CARD-STATE-NOTES.generated.md", "behaviour-candidates.md",
                     "isp_rt_cards.candidates.txt", "high-speed-candidates.md", "cards.json"):
            self.assertTrue(os.path.isfile(os.path.join(gen, name)), name)
        state = open(os.path.join(gen, "CARD-STATE.generated.md")).read()
        row = [l for l in state.splitlines() if l.startswith("| Gigastone \"Camera Plus\" 64GB SDXC")][0]
        self.assertIn("`$12_ASTC_2.0`", row)
        self.assertIn("**yes**", row)
        self.assertIn("holds", row)
        self.assertIn("v2.0 59638 MB", state)
        self.assertIn("CMD23 Set Block Count", state)
        self.assertIn("C10 U3 V30 AU 4 MB", state)
        # the violet card is already in the table with these values: generate keeps it, as cards-rows does (no second row)
        isp = open(os.path.join(gen, "isp_rt_cards.candidates.txt")).read()
        self.assertIn("KEPT: PSN 00000F14 is already in the table with the same values", isp)
        self.assertNotIn("BYTE    $12", isp)
        hs = open(os.path.join(gen, "high-speed-candidates.md")).read()
        self.assertIn("Gigastone", hs.split("## Every card")[0])
        beh = open(os.path.join(gen, "behaviour-candidates.md")).read()
        self.assertIn("step 3b: FAIL in test(s) #4", beh)

    def test_a_census_with_no_valid_scr_is_unknown_and_unclassified_in_its_one_row(self):
        # the HS cell and the class cell of one card's row read the SCR one way: an invalid SCR gives no SD_SPEC. The census
        # prints the card's CMD6 status for an SCR whose SD_SPEC field is 1 or more (an all-zero one prints none), so each
        # transcript carries the CMD6 lines a census of it would: the violet card's own supported status for widths $4 with
        # SD_SPEC 2, none for the all-zero SCR. Neither states a value the violet card's table row contradicts, so no
        # candidate row is refused (exit 0); the census's invalid SCR is a CANARY, which withholds the card from --write only.
        for scr, cmd6 in (("$02 $C4 $84 $83 $00 $00 $00 $00", "supported"), ("$00 $00 $00 $00 $00 $00 $00 $00", None)):
            text = census_text(hs_ok=0, hs_err=0, active=0, cmd6=cmd6).replace(VIOLET["SCR"], scr)
            self.seat("00000F14", {"4": ("04-census.log", text)})
            self.assertEqual(self.run_gen(), 0, scr)
            state = self.generated("CARD-STATE.generated.md")
            row = [l for l in state.splitlines() if l.startswith("| ") and "`$00000F14`" in l][0]
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            self.assertEqual((cells[4], cells[11]), ("unknown", "unclassified"), (scr, row))
            self.assertNotIn("no-cmd6", row)
            hs = self.generated("high-speed-candidates.md")
            self.assertIn("the census holds no valid SCR", hs)
        # and a valid SCR that says SD_SPEC 0 is no-cmd6 and not asked, in the HS cell and the class cell alike (the census
        # asks such a card for no CMD6 status, so the transcript has none)
        spec0 = census_text(hs_ok=0, hs_err=0, active=0, cmd6=None).replace(VIOLET["SCR"], "$00 $85 $00 $00 $00 $00 $00 $00")
        self.seat("00000F14", {"4": ("04-census.log", spec0)})
        self.assertEqual(self.run_gen(), 0)
        row = [l for l in self.generated("CARD-STATE.generated.md").splitlines() if l.startswith("| ") and "`$00000F14`" in l][0]
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        self.assertEqual((cells[4], cells[11]), ("no-cmd6", "not asked"), row)

    def test_cards_without_a_new_transcript_keep_their_august_row_in_the_notes_only(self):
        self.assertEqual(self.run_gen(), 0)
        gen = os.path.join(self.catalog, "_generated")
        state = open(os.path.join(gen, "CARD-STATE.generated.md")).read()
        notes = open(os.path.join(gen, "CARD-STATE-NOTES.generated.md")).read()
        table = state.split("## Every card")[1].split("## Decoded registers")[0]
        self.assertNotIn("300ED3B0", table)                       # never mixed into a regenerated table
        self.assertIn("| `$300ED3B0` |", notes)
        line = [l for l in notes.splitlines() if l.startswith("| `$300ED3B0`")][0]
        self.assertIn("August row, not re-run", line)
        self.assertIn("driver `v1.8.0`", line)
        self.assertIn("census_drawer35_260824.log", line)
        self.assertIn("| `$33549024` |", notes)                    # the hand-kept row survives
        self.assertNotIn("| `$00000F14` |", notes)                 # the regenerated card is not duplicated

    def test_write_is_refused_without_the_archive(self):
        before = open(os.path.join(self.cards, "CARD-STATE.md")).read()
        self.assertEqual(self.run_gen("--write"), 3)
        self.assertEqual(open(os.path.join(self.cards, "CARD-STATE.md")).read(), before)

    def make_archive(self, performance=True, skip=()):
        """The archive plan section 2 asks for: a copy of every document in DOCs/cards/ and the performance table's copy."""
        archive = os.path.join(self.cards, "archive", "catalog-2026-08-24")
        os.makedirs(archive)
        for name in os.listdir(self.cards):
            if name.endswith(".md") and name not in skip:
                shutil.copy(os.path.join(self.cards, name), archive)
        if performance:
            with open(os.path.join(archive, "SD-CARD-PERFORMANCE.md"), "w") as handle:
                handle.write("| Card | MB/s |\n")
        return archive

    def test_write_needs_every_archive_item_not_only_card_state(self):
        before = open(os.path.join(self.cards, "CARD-STATE.md")).read()
        # CARD-STATE.md alone (the old guard's one condition)
        archive = os.path.join(self.cards, "archive", "catalog-2026-08-24")
        os.makedirs(archive)
        shutil.copy(os.path.join(self.cards, "CARD-STATE.md"), archive)
        self.assertEqual(self.run_gen("--write"), 3)
        shutil.rmtree(os.path.join(self.cards, "archive"))
        # everything but the performance table's copy
        self.make_archive(performance=False)
        self.assertEqual(self.run_gen("--write"), 3)
        shutil.rmtree(os.path.join(self.cards, "archive"))
        # everything but the notes
        self.make_archive(skip=("CARD-STATE-NOTES.md",))
        self.assertEqual(self.run_gen("--write"), 3)
        self.assertEqual(open(os.path.join(self.cards, "CARD-STATE.md")).read(), before)
        self.assertEqual(CG.archive_missing(self.cards), ["CARD-STATE-NOTES.md"])
        shutil.rmtree(os.path.join(self.cards, "archive"))
        self.assertEqual(CG.archive_missing(self.cards), ["the archive directory itself"])
        self.make_archive()
        self.assertEqual(CG.archive_missing(self.cards), [])

    def test_write_with_the_archive_replaces_the_docs(self):
        self.make_archive()
        self.assertEqual(self.run_gen("--write"), 0)
        new = open(os.path.join(self.cards, "CARD-STATE.md")).read()
        self.assertIn("catalog_generate.py", new)
        self.assertIn("| `$300ED3B0` |", new)                      # the notes section carries the kept August rows
        # a rerun after the write still reads the August rows from the archive, not from the rewritten file
        self.assertEqual(self.run_gen(), 0)
        notes = open(os.path.join(self.catalog, "_generated", "CARD-STATE-NOTES.generated.md")).read()
        self.assertIn("August row, not re-run", notes)

    def test_superseded_and_underscore_folders_are_ignored(self):
        os.makedirs(os.path.join(self.catalog, "_superseded", "00000F14-261120-100000"))
        for name in ("_work-00000F99-261120-100000", "_refused-00000F99-261120-100000"):
            os.makedirs(os.path.join(self.catalog, name))
        self.assertEqual(self.run_gen(), 0)
        found, ignored = CG.collect_cards(self.catalog)
        self.assertEqual(list(found), ["00000F14"])
        self.assertEqual(ignored, [])

    def test_a_mis_named_folder_is_reported_and_not_dropped_silently(self):
        os.makedirs(os.path.join(self.catalog, "00000f14-old"))
        found, ignored = CG.collect_cards(self.catalog)
        self.assertEqual([n for n, _ in ignored], ["00000f14-old"])
        self.assertEqual(self.run_gen(), 0)
        self.assertIn("Folders ignored", self.generated("behaviour-candidates.md"))

    def test_a_folder_holding_another_cards_step_1_transcript_is_skipped(self):
        # a refused visit leaves a fresh folder holding the cold identify of the card that was actually seated
        self.seat("00000F77", {"1": ("01-identify-cold.log", identify_text("00000F14"))})
        found, ignored = CG.collect_cards(self.catalog)
        self.assertNotIn("00000F77", found)
        self.assertTrue(any(n == "00000F77" and "another card" in why for n, why in ignored), ignored)
        # the same when only the CID carries the other PSN
        self.seat("00000F78", {"1": ("01-identify-cold.log", identify_text("00000F78").replace("psn=$00000F78", "psn=$00000F14"))})
        found, ignored = CG.collect_cards(self.catalog)
        self.assertNotIn("00000F78", found)
        # an invalid PSN on the card line is reported too
        self.seat("00000F79", {"1": ("01-identify-cold.log", identify_text("00000F79").replace("psn=$00000F79", "psn=$0F79"))})
        found, ignored = CG.collect_cards(self.catalog)
        self.assertTrue(any(n == "00000F79" and "not 8 hex" in why for n, why in ignored), ignored)

    def test_the_generated_state_names_the_never_format_card_on_one_line(self):
        self.assertEqual(self.run_gen(), 0)
        lines = [l for l in self.generated("CARD-STATE.generated.md").splitlines() if "never-format" in l and "`$0000_0E2F`" in l]
        self.assertEqual(len(lines), 1, lines)

    def visit(self, kind, ts, logs, psn=None):
        """A partial visit folder _<kind>/<PSN>-<ts> holding the transcripts given, as the runner promotes one."""
        return self.seat("_%s/%s-%s" % (kind, psn or NEW_PSN, ts), logs)

    def new_card_logs(self, census=True):
        logs = {"1": ("01-identify-cold.log", identify_text(NEW_PSN, cid=cid_with_psn(NEW_PSN)))}
        if census:
            logs["4"] = ("04-census.log", new_card_census())
        return logs

    def summaries(self):
        self.assertEqual(self.run_gen(), 0)
        return {c["psn"]: c for c in json.loads(self.generated("cards.json"))}

    def test_a_census_only_visit_gives_a_row_marked_as_one(self):
        folder = self.visit("census-only", "261120-100000", self.new_card_logs())
        found, ignored = CG.collect_cards(self.catalog)
        self.assertEqual(found[NEW_PSN], folder)
        self.assertEqual(ignored, [])
        card = self.summaries()[NEW_PSN]
        self.assertEqual((card["state"], card["provenance"], card["visit"]), ("census", "census-only", NEW_PSN + "-261120-100000"))
        state = self.generated("CARD-STATE.generated.md")
        row = [l for l in state.splitlines() if l.startswith("| ") and "`$%s`" % NEW_PSN in l][0]
        self.assertIn("census-only visit %s-261120-100000" % NEW_PSN, row)
        self.assertIn("has no full seating", state)
        full = [l for l in state.splitlines() if "`$00000F14`" in l][0]
        self.assertNotIn("visit", full)                         # a full seating carries no provenance mark

    def test_a_step1_only_visit_is_a_partial_card_marked_as_one(self):
        self.visit("step1-only", "261120-100000", self.new_card_logs(census=False))
        card = self.summaries()[NEW_PSN]
        self.assertEqual((card["state"], card["provenance"]), ("identify-only", "step1-only"))
        gen = "CARD-STATE.generated.md"
        table = self.generated(gen).split("## Every card")[1].split("## Decoded registers")[0]
        self.assertNotIn(NEW_PSN, table)                        # no census, no row
        notes = self.generated("CARD-STATE-NOTES.generated.md")
        line = [l for l in notes.splitlines() if "`$%s`" % NEW_PSN in l][0]
        self.assertIn("a step1-only visit, %s-261120-100000, not a full seating" % NEW_PSN, line)

    def test_the_seating_wins_over_a_partial_visit_of_the_same_card(self):
        seating = self.seat(NEW_PSN, self.new_card_logs(census=False))
        self.visit("census-only", "261120-100000", self.new_card_logs())
        found, _ = CG.collect_cards(self.catalog)
        self.assertEqual(found[NEW_PSN], seating)
        self.assertEqual(self.summaries()[NEW_PSN]["provenance"], "full")

    def test_a_census_only_visit_beats_any_step1_only_visit_then_the_newest_wins(self):
        older_step1 = self.visit("step1-only", "261119-100000", self.new_card_logs(census=False))
        self.assertEqual(CG.collect_cards(self.catalog)[0][NEW_PSN], older_step1)
        census = self.visit("census-only", "261120-100000", self.new_card_logs())
        self.visit("step1-only", "261120-100001", self.new_card_logs(census=False))
        self.assertEqual(CG.collect_cards(self.catalog)[0][NEW_PSN], census)
        newest = self.visit("census-only", "261121-090000", self.new_card_logs())
        self.assertEqual(CG.collect_cards(self.catalog)[0][NEW_PSN], newest)
        # two visits of one second: the -2 suffix is the later one
        later = os.path.join(self.catalog, "_census-only", NEW_PSN + "-261121-090000-2")
        os.rename(self.visit("census-only", "261121-090001", self.new_card_logs()), later)
        self.assertEqual(CG.collect_cards(self.catalog)[0][NEW_PSN], later)

    def test_refused_and_superseded_visits_are_never_read(self):
        for kind in ("_refused", "_superseded"):
            self.seat("%s/%s-261120-100000" % (kind, NEW_PSN), self.new_card_logs())
        found, ignored = CG.collect_cards(self.catalog)
        self.assertNotIn(NEW_PSN, found)
        self.assertEqual(ignored, [])
        self.assertNotIn(NEW_PSN, self.summaries())

    def test_a_partial_visit_that_is_misnamed_or_another_cards_is_reported(self):
        self.seat("_census-only/%s-today" % NEW_PSN, self.new_card_logs())
        self.seat("_step1-only/%s-261120-100000" % NEW_PSN, {"1": ("01-identify-cold.log", identify_text("00000F14"))})
        found, ignored = CG.collect_cards(self.catalog)
        self.assertNotIn(NEW_PSN, found)
        names = dict(ignored)
        self.assertIn("not <8-digit", names["_census-only/%s-today" % NEW_PSN])
        self.assertIn("another card", names["_step1-only/%s-261120-100000" % NEW_PSN])

    def test_an_ignored_seating_does_not_hide_a_partial_visit(self):
        self.seat(NEW_PSN, {"1": ("01-identify-cold.log", identify_text("00000F14"))})
        visit = self.visit("census-only", "261120-100000", self.new_card_logs())
        found, ignored = CG.collect_cards(self.catalog)
        self.assertEqual(found[NEW_PSN], visit)
        self.assertEqual([n for n, _ in ignored], [NEW_PSN])

    def census_state(self, **seat_kw):
        """Seat 00000F99 (not in the table) with a cold identify and a census whose CID is that card's."""
        cid = cid_with_psn(NEW_PSN)
        logs = seat_kw.pop("logs", None) or {"1": ("01-identify-cold.log", identify_text(NEW_PSN, cid=cid)),
                                             "4": ("04-census.log", new_card_census())}
        self.seat(NEW_PSN, logs, **seat_kw)
        self.assertEqual(self.run_gen(), 0)
        return {c["psn"]: c for c in json.loads(self.generated("cards.json"))}[NEW_PSN]

    def test_a_new_card_becomes_a_row_and_a_candidate(self):
        card = self.census_state()
        self.assertEqual(card["state"], "census")
        isp = self.generated("isp_rt_cards.candidates.txt")
        self.assertIn("BYTE    $12, $34, $56, $41, $53, $54, $43, $00, $20, $00, $00, $0F, $99, $01, $76", isp)
        self.assertIn("CLASS_SDXC, EXPECT_NO, NEVER_FORMAT", isp)           # 00000F99 is not in catalog_expect.json: held back

    def test_only_steps_that_ran_and_exited_0_are_read(self):
        for status, code in (("skipped", "0"), ("ran", "5"), ("ran", "3"), ("ran", "")):
            shutil.rmtree(os.path.join(self.catalog, NEW_PSN), ignore_errors=True)
            card = self.census_state(status=status, exit_code=code)
            self.assertNotEqual(card["state"], "census", (status, code))
            self.assertIsNone(card["paths"]["census"], (status, code))

    def test_a_named_log_that_is_missing_is_not_replaced_by_a_glob(self):
        folder = self.seat(NEW_PSN, {"4": ("04-census.log", new_card_census())})
        os.rename(os.path.join(folder, "04-census.log"), os.path.join(folder, "04-census-other.log"))
        self.assertEqual(self.run_gen(), 0)
        card = {c["psn"]: c for c in json.loads(self.generated("cards.json"))}[NEW_PSN]
        self.assertNotEqual(card["state"], "census")

    def test_a_transcript_is_not_used_unless_it_is_this_cards_and_whole(self):
        cid = cid_with_psn(NEW_PSN)
        good = {"1": ("01-identify-cold.log", identify_text(NEW_PSN, cid=cid)), "4": ("04-census.log", new_card_census())}
        faults = {
            "a census of another PSN": ("4", new_card_census("00000F98"), "is 00000F98"),
            "a census whose card line names another PSN": ("4", new_card_census().replace("psn=$00000F99", "psn=$00000F98"), "is 00000F98"),
            "an invalid card-line PSN": ("4", new_card_census().replace("psn=$00000F99", "psn=$0F99"), "not 8 hex"),
            "a BROKEN instrument": ("4", new_card_census(instrument="instrument BROKEN: x"), "instrument BROKEN"),
            "no instrument line": ("4", new_card_census(instrument="nothing"), "instrument absent"),
            "a truncated line": ("4", new_card_census(instrument="instrument ok\nCENSUS-TRUNCATED: x"), "TRUNCATED"),
            "no END_SESSION": ("4", new_card_census(end=False), "END_SESSION"),
            "a hang": ("4", new_card_census(end=False) + "[SYSTEM] Timeout expired\n", "hung"),
            "a NOINIT census": ("4", cog(noinit_census()), "NOINIT"),
            "a cold identify with another CID": ("1", identify_text(NEW_PSN, cid=cid_with_psn(NEW_PSN, IDENTIFY_OTHER_CID)), "differ"),
        }
        for what, (step, text, phrase) in faults.items():
            shutil.rmtree(os.path.join(self.catalog, NEW_PSN), ignore_errors=True)
            logs = dict(good)
            logs[step] = (good[step][0], text)
            card = self.census_state(logs=logs)
            reasons = " ".join(card["excluded"].values())
            self.assertIn(phrase, reasons, (what, card["excluded"]))
            if step == "4" or what == "a cold identify with another CID":
                self.assertNotEqual(card["state"], "census", what)
            else:
                self.assertEqual(card["state"], "census", what)          # a bad cold log does not unmake a good census

    def test_the_terminals_end_marker_line_ends_the_transcript_and_a_programs_copy_does_not(self):
        # pnut-term-ts writes its own line for the marker and never the program's END_SESSION line (every bench census
        # to 2026-11-29 has this shape and no bare END_SESSION)
        cid = cid_with_psn(NEW_PSN)
        terminal = '[2026-11-20T10:00:01.000] [SYSTEM] End marker "END_SESSION" detected - initiating shutdown\n'
        for what, tail, used in (("the terminal's line", terminal, True),
                                 ("a program's copy", cog(['[SYSTEM] End marker "END_SESSION" detected']), False)):
            shutil.rmtree(os.path.join(self.catalog, NEW_PSN), ignore_errors=True)
            logs = {"1": ("01-identify-cold.log", identify_text(NEW_PSN, cid=cid)),
                    "4": ("04-census.log", new_card_census(end=False) + tail)}
            card = self.census_state(logs=logs)
            reasons = " ".join(card["excluded"].values())
            if used:
                self.assertEqual(card["state"], "census", (what, card["excluded"]))
            else:
                self.assertIn("END_SESSION", reasons, what)

    def test_a_failed_census_is_named_in_the_notes_and_not_dropped(self):
        card = self.census_state(logs={"4": ("04-census.log", cog(noinit_census()))})
        self.assertEqual(card["state"], "census failed: NOINIT")
        notes = self.generated("CARD-STATE-NOTES.generated.md")
        self.assertTrue(any(l.startswith("| `$00000F99`") and "census failed: NOINIT" in l for l in notes.splitlines()), notes)
        # an August card whose new census failed is not described as having no new transcript
        shutil.rmtree(os.path.join(self.catalog, NEW_PSN))
        self.seat("300ED3B0", {"4": ("04-census.log", cog(noinit_census()))})
        self.assertEqual(self.run_gen(), 0)
        line = [l for l in self.generated("CARD-STATE-NOTES.generated.md").splitlines() if l.startswith("| `$300ED3B0`")][0]
        self.assertIn("census failed: NOINIT", line)
        self.assertNotIn("No new transcript", line)

    def test_every_note_row_of_a_regenerated_card_is_dropped(self):
        with open(os.path.join(self.cards, "CARD-STATE-NOTES.md"), "a") as handle:
            handle.write("| `$00000F14` | `$12_ASTC_2.0` | 2023/6 | A hand-kept status that is not 'Owes a census row'. |\n")
        self.assertEqual(self.run_gen(), 0)
        notes = self.generated("CARD-STATE-NOTES.generated.md")
        self.assertNotIn("| `$00000F14` |", notes)
        # ... from the table, and never silently: it is listed as superseded, and carried on by the next run
        self.assertIn("- `$00000F14` (superseded by its regenerated row): `$12_ASTC_2.0` · 2023/6 · A hand-kept status", notes)
        shutil.copy(os.path.join(self.catalog, "_generated", "CARD-STATE-NOTES.generated.md"), os.path.join(self.cards, "CARD-STATE-NOTES.md"))
        self.assertEqual(self.run_gen(), 0)
        self.assertEqual(self.generated("CARD-STATE-NOTES.generated.md").count("- `$00000F14` (superseded by its regenerated row)"), 1)

    def state_cells(self, psn="00000F14"):
        row = [l for l in self.generated("CARD-STATE.generated.md").split("## Every card")[1].splitlines()
               if l.startswith("| ") and "`$%s`" % psn in l][0]
        return [c.strip() for c in row.strip().strip("|").split("|")]

    def test_the_state_row_says_every_cell(self):
        self.assertEqual(self.run_gen(), 0)
        self.assertEqual(self.state_cells(), ["Gigastone \"Camera Plus\" 64GB SDXC", "`$12_ASTC_2.0`", "`$00000F14`", "2023/6", "**yes**",
                                              "0", "0", "0/0", "$00/$08", "0/0", "0/0", "holds", "clean", "-"])
        header = [l for l in self.generated("CARD-STATE.generated.md").splitlines() if l.startswith("| Card | Silicon key")][0]
        self.assertTrue(header.rstrip().endswith("| class | load | capacity |"), header)

    def test_the_load_cell_tells_not_run_from_not_proven(self):
        # a clean load arm
        self.assertEqual(self.run_gen(), 0)
        self.assertEqual(self.state_cells()[12], "clean")
        # a load arm that ran and is not proven is not "did not run"
        self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census_text()),
                               "5": ("05-hs_load.log", load_text(omit=("HS-LOAD: retries",)))})
        self.assertEqual(self.run_gen(), 0)
        self.assertEqual(self.state_cells()[12], "unproven")
        # a step 5 whose transcript could not be used
        self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census_text()),
                               "5": ("05-hs_load.log", load_text(end=False))})
        self.assertEqual(self.run_gen(), 0)
        self.assertEqual(self.state_cells()[12], "unusable")
        # no step 5 at all
        self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census_text())})
        self.assertEqual(self.run_gen(), 0)
        self.assertEqual(self.state_cells()[12], "-")
        # a load verdict behind a census that did not verify high speed is still the arm's, and says the census's word
        for load, cell in ((load_text(), "clean (census unverified)"), (load_text(errors=1), "FAILED (census unverified)")):
            self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census_text(distinct=None)),
                                   "5": ("05-hs_load.log", load)})
            self.assertEqual(self.run_gen(), 0)
            self.assertEqual(self.state_cells()[4], "unverified")
            self.assertEqual(self.state_cells()[12], cell)
        # a census whose capability row says it switched with an error is no verified switch either
        self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census_text(hs_err=-7)),
                               "5": ("05-hs_load.log", load_text(errors=1))})
        self.assertEqual(self.run_gen(), 0)
        self.assertEqual(self.state_cells()[4], "disagree")
        self.assertEqual(self.state_cells()[12], "FAILED (census disagree)")
        self.assertNotIn("**Negotiate high speed** (verified) | **1**", self.generated("CARD-STATE.generated.md"))

    def test_the_state_and_decoded_rows_show_the_counterfeit_flag_and_the_capacity_verdict(self):
        data = CG.load_expect(self.expect)
        data["cards"]["00000F14"]["flags"]["counterfeit"] = True
        self.expect = os.path.join(self.tmp, "expect.json")
        with open(self.expect, "w") as handle:
            json.dump(data, handle)
        claimed = 59638 * 2048
        logs = {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census_text()),
                "5": ("05-hs_load.log", load_text())}
        for kw, cell in ((dict(), "verified"),
                         (dict(proof="lattice-2048"), "UNPROVEN (proof=lattice-2048)"),
                         (dict(wrap="yes", verified=900000), "**FAKE** (the claimed range wraps)"),
                         (dict(stopped="error-limit"), "UNPROVEN (stopped=error-limit)"),
                         (dict(held=3000), "UNPROVEN (3000 of 3088 points held)"),
                         (dict(lost=2), "UNPROVEN (a capacity CANARY stands)")):
            self.seat("00000F14", dict(logs, **{"6b": ("06b-capacity.log", cap_text(psn="$00000F14", claimed=claimed, **kw))}))
            self.assertEqual(self.run_gen(), 0, kw)
            cells = self.state_cells()
            self.assertEqual(cells[13], cell, kw)
            self.assertIn("**(counterfeit)**", cells[0])
            decoded = [l for l in self.generated("CARD-STATE.generated.md").split("## Decoded registers")[1].splitlines()
                       if "`$00000F14`" in l][0]
            self.assertIn("**(counterfeit)**", decoded)
            self.assertIn("counterfeit: the capacity is what the registers claim", decoded)
            if cell != "verified":
                self.assertIn("capacity %s" % cell.replace("**", ""), decoded.replace("**", ""), kw)
        # a capacity transcript that could not be used
        self.seat("00000F14", dict(logs, **{"6b": ("06b-capacity.log", cap_text(psn="$00000F14", claimed=claimed, end=False))}))
        self.assertEqual(self.run_gen(), 0)
        self.assertEqual(self.state_cells()[13], "unusable")

    def test_the_decoded_row_says_every_cell(self):
        self.assertEqual(self.run_gen(), 0)
        decoded = [l for l in self.generated("CARD-STATE.generated.md").split("## Decoded registers")[1].splitlines()
                   if "`$00000F14`" in l][0]
        cells = [c.strip() for c in decoded.strip().strip("|").split("|")]
        self.assertEqual(cells, ["Gigastone \"Camera Plus\" 64GB SDXC", "`$00000F14`", "v2.0 59638 MB", "25000000 Hz", "SDXC CCS",
                                 "SD 6.XX (SPEC=2)", "CMD23 Set Block Count, CMD20 Speed Class Control", "sec 4, bus $5",
                                 "$C0FF8000 S18A=0", "C10 U3 V30 AU 4 MB"])

    def test_the_candidacy_and_behaviour_documents_say_what_they_were_given(self):
        self.assertEqual(self.run_gen(), 0)
        hs = self.generated("high-speed-candidates.md")
        candidates = hs.split("## Candidates (class **holds**)")[1].split("##")[0]
        self.assertIn("- Gigastone \"Camera Plus\" 64GB SDXC `$00000F14`: negotiated, verified, load arm clean", candidates)
        row = [l for l in hs.split("## Every card")[1].splitlines() if "`$00000F14`" in l][0]
        self.assertTrue(row.startswith("| Gigastone \"Camera Plus\" 64GB SDXC | `$00000F14` | **holds** | yes | negotiated, verified, "
                                       "load arm clean | -100 / -2300 |"), row)
        beh = self.generated("behaviour-candidates.md")
        section = beh.split("## Gigastone \"Camera Plus\" 64GB SDXC `$00000F14`")[1]
        self.assertIn("- CANARY: 00000F14 step 3b: FAIL in test(s) #4 x\n  - [ ] new behaviour  - [ ] seen-on addition  - [ ] punch-list defect",
                      section)

    def test_an_august_note_row_carries_the_august_rows_own_cells(self):
        self.assertEqual(self.run_gen(), 0)
        august = CG.parse_card_state(os.path.join(self.cards, "CARD-STATE.md"))
        cells = august["rows"]["300ED3B0"]["cells"]
        line = [l for l in self.generated("CARD-STATE-NOTES.generated.md").splitlines() if l.startswith("| `$300ED3B0`")][0]
        self.assertIn("%s: HS %s, err %s, flush clocks (August's measure) %s, WP %s, warn/caps %s, CRC std %s, CRC hs %s." % (
            cells[0], cells[4], cells[5], cells[6], cells[7], cells[8], cells[9], cells[10]), line)
        self.assertTrue(line.startswith("| `$300ED3B0` | %s | %s |" % (cells[1], cells[3])), line)

    def test_two_readings_of_one_register_are_not_merged_silently(self):
        other_csd = VIOLET["CSD"].replace("$5B $59", "$5B $5A")
        self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text().replace(VIOLET["CSD"], other_csd)),
                               "4": ("04-census.log", census_text()), "5": ("05-hs_load.log", load_text())})
        summary, _ = CG.summarise_card("00000F14", self.folder, CG.load_expect(self.expect))
        self.assertTrue(any("step 4" in c and "REG-CSD differs between the cold identify and the census" in c
                            for c in summary["canaries"]), summary["canaries"])
        self.make_archive()
        self.assertEqual(self.run_gen("--write"), 3)

    def test_a_card_canary_withholds_that_card_and_a_seating_canary_refuses_the_write(self):
        # two seated cards: the violet card and 00000F99. A CANARY of 00000F99's own identify (1, 7), census (4), load arm
        # (5) or capacity check (6b) withholds its row and names it; the violet card is written. Step 6 (error_injection: how
        # the card behaves under forced faults) and a suite withhold nothing. A step-0 CANARY, on either card, describes the
        # build and refuses the whole write.
        self.make_archive()
        open(os.path.join(self.folder, "CANARY"), "w").close()
        other = self.seat(NEW_PSN, self.new_card_logs())
        august = open(os.path.join(self.cards, "CARD-STATE.md")).read()
        # the runner's gate and recovery identifies are identifies, and an identity finding is the card's at any step
        for step, text, held in (("1", "something", True), ("4", "something", True), ("5", "something", True),
                                 ("6b", "something", True), ("7", "something", True), ("3b", "something", False),
                                 ("6", "something", False), ("pre-3b", "something", True), ("R1", "something", True),
                                 ("3c", "IDENTITY-CHANGED: something", True), ("rf1", "IDENTITY-UNKNOWN: something", True),
                                 ("pre-5", "CARD-GATE: something", True), ("6", "PSN-INVALID: something", True)):
            with open(os.path.join(self.cards, "CARD-STATE.md"), "w") as handle:
                handle.write(august)
            with open(os.path.join(other, "CANARY"), "w") as handle:
                handle.write("CANARY: %s step %s: %s\n" % (NEW_PSN, step, text))
            self.assertEqual(self.run_gen("--write"), 0, step)
            written = open(os.path.join(self.cards, "CARD-STATE.md")).read()
            table = written.split("## Every card")[1].split("## Decoded registers")[0]
            self.assertIn("`$00000F14`", table, step)                              # the other card is written
            self.assertEqual("`$%s`" % NEW_PSN in table, not held, step)
            notes = open(os.path.join(self.cards, "CARD-STATE-NOTES.md")).read()
            line = [l for l in notes.splitlines() if l.startswith("| `$%s`" % NEW_PSN)]
            if held:
                self.assertEqual(len(line), 1, (step, notes))
                self.assertIn("Withheld from the regenerated table", line[0], step)
                self.assertIn("step %s: %s" % (step, text), line[0], step)
                self.assertNotIn("`$%s`" % NEW_PSN, written.split("## Decoded registers")[1].split("## Status notes")[0], step)
            else:
                self.assertEqual(line, [], step)
        # a step-0 CANARY on either card refuses everything
        for folder, psn in ((other, NEW_PSN), (self.folder, "00000F14")):
            with open(os.path.join(self.cards, "CARD-STATE.md"), "w") as handle:
                handle.write(august)
            open(os.path.join(other, "CANARY"), "w").close()
            open(os.path.join(self.folder, "CANARY"), "w").close()
            with open(os.path.join(folder, "CANARY"), "w") as handle:
                handle.write("CANARY: %s step 0: DIRTY-SOURCE: built from a tree with uncommitted changes\n" % psn)
            self.assertEqual(self.run_gen("--write"), 3, psn)
            self.assertEqual(open(os.path.join(self.cards, "CARD-STATE.md")).read(), august, psn)

    def test_a_census_or_load_canary_refuses_write_and_a_suite_canary_does_not(self):
        # one card alone: a CANARY of its own withholds its only row, and a write of no row is refused; step 6 and a suite
        # withhold nothing
        self.make_archive()
        for step, rc in (("0", 3), ("1", 3), ("4", 3), ("5", 3), ("6b", 3), ("7", 3), ("3b", 0), ("6", 0)):
            with open(os.path.join(self.folder, "CANARY"), "w") as handle:
                handle.write("CANARY: 00000F14 step %s: something\n" % step)
            before = open(os.path.join(self.cards, "CARD-STATE.md")).read()
            self.assertEqual(self.run_gen("--write"), rc, step)
            if rc == 3:
                self.assertEqual(open(os.path.join(self.cards, "CARD-STATE.md")).read(), before, step)

    def test_each_runner_step0_canary_refuses_write_and_disqualifies_holds(self):
        # the runner's own step-0 lines (catalog_pass.sh record_canary 0 ...) block --write and the high-speed candidacy
        self.make_archive()
        for text in ("DIRTY-SOURCE: built from a tree with uncommitted changes in the source scope",
                     "DIRTY-TOOLS: the judging code is not clean and committed: catalog_generate.py",
                     "OVERRIDE: CATALOG_EXPECT replaces the expectation table with /tmp/x.json",
                     "OVERRIDE: CATALOG_CARDS_DIR replaces the card-state directory with /tmp/cards"):
            with open(os.path.join(self.folder, "CANARY"), "w") as handle:
                handle.write("CANARY: 00000F14 step 0: %s\n" % text)
            self.assertEqual(self.run_gen("--write"), 3, text)
            hs = self.generated("high-speed-candidates.md")
            self.assertNotIn("Gigastone", hs.split("## Disqualified")[0].split("## Candidates")[1], text)
            self.assertIn("step 0: %s" % text.split(":")[0], hs, text)

    def test_a_missing_canary_file_is_not_clean(self):
        self.make_archive()
        open(os.path.join(self.folder, "CANARY"), "w").close()
        self.assertEqual(self.run_gen("--write"), 0)                 # the clean seating writes
        os.remove(os.path.join(self.folder, "CANARY"))
        self.assertEqual(self.run_gen("--write"), 3)
        self.assertIn("no CANARY file", open(os.path.join(self.catalog, "_generated", "behaviour-candidates.md")).read()
                      + open(os.path.join(self.catalog, "_generated", "high-speed-candidates.md")).read())

    def test_the_generator_reads_build_txt_itself(self):
        self.make_archive()
        open(os.path.join(self.folder, "CANARY"), "w").close()
        path = os.path.join(self.folder, "build.txt")
        clean = open(path).read()
        for what, text in (("no build.txt", None),
                           ("dirty source", clean.replace("dirty_files=\n", "dirty_files=src/x.spin2\n")),
                           ("dirty tools", clean.replace("dirty_tools=\n", "dirty_tools=catalog_generate.py:modified\n")),
                           ("expect override", clean.replace("catalog_expect.json\n", "catalog_expect.json (set by CATALOG_EXPECT)\n")),
                           ("cards override", clean.replace("DOCs/cards\n", "DOCs/cards (set by CATALOG_CARDS_DIR)\n")),
                           ("no dirty_files line", clean.replace("dirty_files=\n", "")),
                           ("no visit_exit line", clean.replace("visit_exit=0\n", "")),
                           ("a refused end in a seating folder", clean.replace("visit_exit=0\n", "visit_exit=20\n")),
                           ("a stopped end in a seating folder", clean.replace("visit_exit=0\n", "visit_exit=30\n")),
                           ("a step-1-only end in a seating folder", clean.replace("visit_exit=0\n", "visit_exit=12\n"))):
            self.assertNotEqual(text, clean, what)
            if text is None:
                os.remove(path)
            else:
                with open(path, "w") as handle:
                    handle.write(text)
            self.assertEqual(self.run_gen("--write"), 3, what)
            with open(path, "w") as handle:
                handle.write(clean)
        self.assertEqual(self.run_gen("--write"), 0)
        # the ends the runner places a seating with are each accepted, and a wrong one is named
        for end in ("10", "11"):
            with open(path, "w") as handle:
                handle.write(clean.replace("visit_exit=0\n", "visit_exit=%s\n" % end))
            self.assertEqual(self.run_gen("--write"), 0, end)
        with open(path, "w") as handle:
            handle.write(clean.replace("visit_exit=0\n", "visit_exit=20\n"))
        self.assertTrue(any("step 0: build.txt says visit_exit=20" in l for l in CG.build_canaries(self.folder, "00000F14")))
        self.assertEqual(CG.VISIT_ENDS, {"full": ("0", "10", "11"), "census-only": ("0", "10", "11"), "step1-only": ("12",)})
        with open(path, "w") as handle:
            handle.write(clean)

    def test_a_census_canary_the_canary_file_lacks_is_derived_and_blocks_write(self):
        # the CANARY file says nothing; check_step on the step 4 transcript does (stop() left CRC checking on)
        self.make_archive()
        open(os.path.join(self.folder, "CANARY"), "w").close()
        with open(os.path.join(self.folder, "04-census.log"), "w") as handle:
            handle.write(census_text(stop=(0, 1, 0)))
        self.assertEqual(self.run_gen("--write"), 3)
        summary, _ = CG.summarise_card("00000F14", self.folder, CG.load_expect(self.expect))
        self.assertTrue(any("step 4" in c and "crc_on_after_stop=1 (1 means the card may still be checking)" in c for c in summary["canaries"]), summary["canaries"])

    def test_an_identify_canary_the_canary_file_lacks_is_derived_and_blocks_write(self):
        # the closing identify's L3 line moved since step 1: check_step on the step 7 transcript says so, the file does not
        self.make_archive()
        open(os.path.join(self.folder, "CANARY"), "w").close()
        self.assertEqual(self.run_gen("--write"), 0)
        self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census_text()),
                               "5": ("05-hs_load.log", load_text()), "7": ("07-identify-closing.log", identify_text(warnings="$04"))})
        before = open(os.path.join(self.cards, "CARD-STATE.md")).read()
        self.assertEqual(self.run_gen("--write"), 3)
        self.assertEqual(open(os.path.join(self.cards, "CARD-STATE.md")).read(), before)
        summary, _ = CG.summarise_card("00000F14", self.folder, CG.load_expect(self.expect))
        self.assertTrue(any("step 7" in c and "changed since step 1" in c for c in summary["canaries"]), summary["canaries"])
        # a step 1 transcript that departs from the card's August row is derived the same way
        self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text(tries=3)), "4": ("04-census.log", census_text()),
                               "5": ("05-hs_load.log", load_text())})
        self.assertEqual(self.run_gen("--write"), 3)

    def test_a_gate_or_recovery_identify_canary_the_canary_file_lacks_is_derived_and_blocks_write(self):
        # the CANARY file says nothing; check_step on a gate identify steps.tsv names does. A recovery identify is judged as
        # any identify: init replies that are not the well-behaved form, a note, or a failed read withhold the card.
        no_reply = CheckStep.INIT_NO_REPLY
        self.make_archive()
        for step, text, rc in (("pre-3b", identify_text(tries=2), 3), ("pre-rf1", identify_text(notes=2), 3),
                               ("R1", identify_text(**no_reply), 3),
                               ("R1", identify_text(scr_status=-7), 3),
                               ("R1", identify_text(notes=2), 3), ("R1", identify_text(sdstatus=-7), 3),
                               ("R1", identify_text(), 0),
                               ("R2", identify_text(tries=3, last="$FF"), 3), ("pre-3b", identify_text(), 0)):
            logs = self.base_logs()
            logs[step] = ("%s-identify.log" % step, text)
            folder = self.seat("00000F14", logs)
            open(os.path.join(folder, "CANARY"), "w").close()
            before = open(os.path.join(self.cards, "CARD-STATE.md")).read()
            self.assertEqual(self.run_gen("--write"), rc, (step, text))
            summary, _ = CG.summarise_card("00000F14", folder, CG.load_expect(self.expect))
            blocking = [c for c in summary["canaries"] if CG.card_blocking(c)]
            self.assertEqual(bool(blocking), rc == 3, (step, summary["canaries"]))
            if rc == 3:
                self.assertTrue(all("step %s:" % step in c for c in blocking), blocking)
                self.assertEqual(open(os.path.join(self.cards, "CARD-STATE.md")).read(), before, step)
            with open(os.path.join(self.cards, "CARD-STATE.md"), "w") as handle:
                handle.write(before)
        # a gate identify that ran with exit 0 and whose transcript is not in the folder is not judged clean
        folder = self.seat("00000F14", self.base_logs(), rows=["pre-3c\tidentify-before-3c\tran\t0\t5\tn/a\tgone.log\tt\t"])
        open(os.path.join(folder, "CANARY"), "w").close()
        self.assertEqual(self.run_gen("--write"), 3)

    def test_a_step6_canary_is_recorded_and_does_not_block_write(self):
        self.make_archive()
        with open(os.path.join(self.folder, "CANARY"), "w") as handle:
            handle.write("CANARY: 00000F14 step 6: FAIL in test(s) #12 a forced CMD25 stall\n")
        self.assertEqual(self.run_gen("--write"), 0)
        self.assertIn("step 6: FAIL in test(s) #12", self.generated("behaviour-candidates.md"))
        hs = self.generated("high-speed-candidates.md")
        self.assertIn("Gigastone", hs.split("## Every card")[0].split("## Candidates")[1])     # still a candidate

    def base_logs(self):
        return {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census_text()),
                "5": ("05-hs_load.log", load_text())}

    def test_a_write_blocking_step_with_no_transcript_or_skipped_by_failure_is_derived_and_blocks_write(self):
        # the CANARY file says nothing; steps.tsv says what the step did
        self.make_archive()
        cases = (
            ("7\tidentify-closing\tran\t3\t5\tn/a\t07-identify-closing.log\tt\t", "step 7: the step ran and has no transcript"),
            ("7\tidentify-closing\tran\t0\t5\tn/a\t07-gone.log\tt\t", "step 7: the step ran and has no transcript"),
            ("6b\tcapacity\tran\t5\t5\tn/a\t\tt\t", "step 6b: the step ran and has no transcript"),
            ("7\tidentify-closing\tskipped\t\t\t\t\tt\tthe card stopped answering", "step 7: skipped by failure, not by scope"),
            ("7\tidentify-closing\tnot-run\t\t\t\t\tt\tthe judging code changed during the visit", "steps.tsv says not-run"),
        )
        for row, phrase in cases:
            logs = self.base_logs()
            folder = self.seat("00000F14", logs, rows=[row])
            if "07-identify-closing.log" in row:
                with open(os.path.join(folder, "07-identify-closing.log"), "w") as handle:
                    handle.write(identify_text())
            open(os.path.join(folder, "CANARY"), "w").close()
            before = open(os.path.join(self.cards, "CARD-STATE.md")).read()
            self.assertEqual(self.run_gen("--write"), 3, row)
            self.assertEqual(open(os.path.join(self.cards, "CARD-STATE.md")).read(), before, row)
            summary, _ = CG.summarise_card("00000F14", folder, CG.load_expect(self.expect))
            self.assertTrue(any(phrase in c for c in summary["canaries"]), (row, summary["canaries"]))
        # a skip by a scope rule is no finding, on a step the runner gives that rule to, in a seating the runner gives it in
        for note, given in CG.SCOPE_SKIP_NOTES.items():
            if "6b" not in given or CG.SCOPE_SKIP_KINDS[note] != "full":
                continue
            folder = self.seat("00000F14", self.base_logs(), rows=["6b\tcapacity\tskipped\t\t\t\t\tt\t%s" % note])
            open(os.path.join(folder, "CANARY"), "w").close()
            self.assertEqual(self.run_gen("--write"), 0, note)
        # a partial visit's note in a full seating is a skip by failure: the runner gives "census-only run" only to a
        # census-only visit's folder, and "conditional card: cold identify only" only to a step-1-only one's
        for note in ("census-only run", "conditional card: cold identify only"):
            folder = self.seat("00000F14", self.base_logs(), rows=["6b\tcapacity\tskipped\t\t\t\t\tt\t%s" % note])
            open(os.path.join(folder, "CANARY"), "w").close()
            self.assertEqual(self.run_gen("--write"), 3, note)
            summary, _ = CG.summarise_card("00000F14", folder, CG.load_expect(self.expect))
            self.assertTrue(any("step 6b: skipped by failure, not by scope: %s" % note in c for c in summary["canaries"]),
                            (note, summary["canaries"]))
        # and in the folder kind the runner gives it in, the same note is a scope skip
        for kind, note in (("census-only", "census-only run"), ("step1-only", "conditional card: cold identify only")):
            folder = self.visit(kind, "261120-100000", self.new_card_logs(census=kind == "census-only"))
            with open(os.path.join(folder, "steps.tsv"), "a") as handle:
                handle.write("7\tidentify-closing\tskipped\t\t\t\t\tt\t%s\n" % note)
            derived = CG.derived_canaries(folder, NEW_PSN, CG.read_steps(folder), CG.load_expect(self.expect))
            self.assertFalse(any("skipped by failure" in c for c in derived), (kind, derived))
            other = "conditional card: cold identify only" if kind == "census-only" else "census-only run"
            with open(os.path.join(folder, "steps.tsv"), "a") as handle:
                handle.write("6b\tcapacity\tskipped\t\t\t\t\tt\t%s\n" % other)
            derived = CG.derived_canaries(folder, NEW_PSN, CG.read_steps(folder), CG.load_expect(self.expect))
            self.assertTrue(any("step 6b: skipped by failure, not by scope: %s" % other in c for c in derived), (kind, derived))
            shutil.rmtree(folder)
        # a scope note on a step the runner never gives it to is a skip by failure
        for step, note in (("7", "not a counterfeit"), ("6b", "step 4 did not switch and verify high speed"),
                           ("4", "census-only run")):
            folder = self.seat("00000F14", self.base_logs(), rows=["%s\tx\tskipped\t\t\t\t\tt\t%s" % (step, note)])
            open(os.path.join(folder, "CANARY"), "w").close()
            self.assertEqual(self.run_gen("--write"), 3, (step, note))
            summary, _ = CG.summarise_card("00000F14", folder, CG.load_expect(self.expect))
            self.assertTrue(any("step %s: skipped by failure, not by scope: %s" % (step, note) in c for c in summary["canaries"]),
                            (step, note, summary["canaries"]))

    def test_the_scope_skip_notes_are_the_runners_own(self):
        with open(os.path.join(HERE, "catalog_pass.sh"), encoding="utf-8") as handle:
            runner = handle.read()
        # each note at the steps the runner gives it: a skip_step of its own, or the loop that records the skipped rows
        loops = {m.group(2): tuple(m.group(1).split()) for m in
                 re.finditer(r'for s in ([0-9a-z ]+); do add_step_row "\$s" "" skipped "" "" "" "" "\$\(now_utc\)" "([^"]+)"', runner)}
        step1_loop = re.search(r'for s in ([0-9a-z ]+); do add_step_row "\$s" "" skipped "" "" "" "" "\$\(now_utc\)" "\$1"', runner)
        self.assertIsNotNone(step1_loop)
        for note, given in CG.SCOPE_SKIP_NOTES.items():
            singles = tuple(re.findall(r'skip_step (\S+) \S+ "%s" 0' % re.escape(note), runner))
            if note in loops:
                self.assertEqual(given, loops[note], note)
            elif re.search(r'step1_skips "%s"' % re.escape(note), runner):
                self.assertEqual(given, tuple(step1_loop.group(1).split()), note)
            else:
                self.assertEqual(given, singles, note)
                self.assertTrue(singles, note)
        # each note in the kind of folder the runner gives it in: the VISIT_KIND it last set before the note's first use
        self.assertEqual(set(CG.SCOPE_SKIP_KINDS), set(CG.SCOPE_SKIP_NOTES))
        for note, kind in CG.SCOPE_SKIP_KINDS.items():
            at = runner.index('"%s"' % note)
            kinds = re.findall(r"(?m)^\s*VISIT_KIND=(\S+)", runner[:at])
            self.assertTrue(kinds, note)
            self.assertEqual(kinds[-1], kind, note)
            self.assertIn(kind, CG.VISIT_ENDS, note)
        # and the runner's skips by failure are not among them
        for note in ("the card stopped answering",):
            self.assertIn('"%s"' % note, runner)
            self.assertNotIn(note, CG.SCOPE_SKIP_NOTES)
        # every BLOCKED_WHY assignment, whole: the text before its first $ is a prefix no scope note may begin with
        blocked = re.findall(r'BLOCKED_WHY="((?:[^"\\]|\\.)*)"', runner)
        self.assertGreaterEqual(len(blocked), 3, blocked)
        for why in blocked:
            fixed = why.split("$", 1)[0]
            self.assertTrue(fixed, why)
            for note in CG.SCOPE_SKIP_NOTES:
                self.assertFalse(note.startswith(fixed), (why, note))

    def test_the_visit_ends_are_the_runners_place_folder_arms(self):
        with open(os.path.join(HERE, "catalog_pass.sh"), encoding="utf-8") as handle:
            runner = handle.read()
        body = re.search(r"(?ms)^place_folder\(\) \{\n(.*?)^\}", runner).group(1)
        arms = re.search(r'(?ms)case "\$VISIT_KIND:\$code" in\n(.*?)\n\s*esac', body).group(1)
        ends = {}
        for pattern in re.findall(r"(?m)^\s*([a-z0-9|:-]+)\)", arms):
            for alternative in pattern.split("|"):
                kind, code = alternative.split(":")
                ends.setdefault(kind, []).append(code)
        self.assertEqual({k: tuple(v) for k, v in ends.items()}, CG.VISIT_ENDS)
        self.assertIn("*)", arms)                                 # every other end is the _refused/ arm's
        # a partial visit's folder with an end the runner never places it with is a step-0 CANARY, and one with its own is not
        for kind, wrong, right in (("census-only", "12", "0"), ("step1-only", "0", "12")):
            folder = self.visit(kind, "261120-100000", self.new_card_logs(census=kind == "census-only"))
            path = os.path.join(folder, "build.txt")
            clean = open(path).read()
            for end, bad in ((wrong, True), (right, False)):
                with open(path, "w") as handle:
                    handle.write(clean.replace("visit_exit=0\n", "visit_exit=%s\n" % end))
                found = [c for c in CG.build_canaries(folder, NEW_PSN) if "visit_exit=%s" % end in c]
                self.assertEqual(bool(found), bad, (kind, end, found))
                if bad:
                    self.assertTrue(found[0].startswith("CANARY: %s step 0:" % NEW_PSN), found)
            shutil.rmtree(folder)

    def test_a_withheld_cards_hand_kept_note_is_one_row_and_kept_word_for_word(self):
        self.make_archive()
        open(os.path.join(self.folder, "CANARY"), "w").close()
        other = self.seat(NEW_PSN, self.new_card_logs())
        hand = "| `$%s` | `$12_ASTC_2.0` | 2023/6 | Owes a census row. |\n" % NEW_PSN
        with open(os.path.join(self.cards, "CARD-STATE-NOTES.md"), "a") as handle:
            handle.write(hand)
        with open(os.path.join(other, "CANARY"), "w") as handle:
            handle.write("CANARY: %s step 4: something\n" % NEW_PSN)
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(self.run_gen("--write"), 0)
        notes = open(os.path.join(self.cards, "CARD-STATE-NOTES.md")).read()
        rows = [l for l in notes.splitlines() if l.startswith("| `$%s`" % NEW_PSN)]
        self.assertEqual(len(rows), 1, notes)
        self.assertIn("Withheld from the regenerated table", rows[0])
        unpublished = notes.split(CG.UNPUBLISHED_HEADING)[1]
        self.assertIn("- `$%s` (hand-kept; its card has no published row now): `$12_ASTC_2.0` · 2023/6 · Owes a census row."
                      % NEW_PSN, unpublished)
        self.assertNotIn(NEW_PSN, notes.split(CG.SUPERSEDED_HEADING)[1].split(CG.UNPUBLISHED_HEADING)[0]
                         if CG.SUPERSEDED_HEADING in notes else "")
        # the console names the notes of the file written, not the preview's
        self.assertNotIn("SUPERSEDED NOTE: `$%s`" % NEW_PSN, buf.getvalue())
        self.assertIn("UNPUBLISHED NOTE: `$%s`" % NEW_PSN, buf.getvalue())
        # the next run, the card published, carries the note under the superseded heading, once
        open(os.path.join(other, "CANARY"), "w").close()
        self.assertEqual(self.run_gen("--write"), 0)
        notes = open(os.path.join(self.cards, "CARD-STATE-NOTES.md")).read()
        self.assertEqual(notes.count("- `$%s` (superseded by its regenerated row): `$12_ASTC_2.0` · 2023/6 · Owes a census row."
                                     % NEW_PSN), 1, notes)
        self.assertNotIn(CG.UNPUBLISHED_HEADING, notes)

    def test_a_superseded_note_whose_card_has_no_row_now_is_not_called_superseded(self):
        with open(os.path.join(self.cards, "CARD-STATE-NOTES.md"), "a") as handle:
            handle.write("\n%s\n\n- `$%s` (superseded by its regenerated row): `$12_ASTC_2.0` · 2023/6 · RETIRED.\n"
                         % (CG.SUPERSEDED_HEADING, NEW_PSN))
        self.assertEqual(self.run_gen(), 0)                       # no folder of NEW_PSN: it has no row
        notes = self.generated("CARD-STATE-NOTES.generated.md")
        self.assertNotIn(CG.SUPERSEDED_HEADING, notes)
        self.assertIn("- `$%s` (hand-kept; its card has no published row now): `$12_ASTC_2.0` · 2023/6 · RETIRED." % NEW_PSN,
                      notes.split(CG.UNPUBLISHED_HEADING)[1])

    def test_a_withheld_cards_candidate_row_says_it_is_withheld(self):
        other = self.seat(NEW_PSN, self.new_card_logs())
        with open(os.path.join(other, "CANARY"), "w") as handle:
            handle.write("CANARY: %s step 7: IDENTITY-CHANGED: another card\n" % NEW_PSN)
        self.assertEqual(self.run_gen(), 0)
        isp = self.generated("isp_rt_cards.candidates.txt")
        self.assertIn("' WITHHELD: PSN %s: its catalog row is withheld by a CANARY of its own (1; the first: CANARY: %s step 7: "
                      "IDENTITY-CHANGED: another card)" % (NEW_PSN, NEW_PSN), isp)
        self.assertNotIn("WITHHELD: PSN 00000F14", isp)

    def test_a_pending_d1_card_is_listed_for_the_desk(self):
        logs = self.new_card_logs(census=False)
        logs["4"] = ("04-census.log", new_card_census(hs_ok=0, hs_err=-7, active=0, crc_hs="2/3", trace="verify_failed"))
        self.seat(NEW_PSN, logs)
        self.assertEqual(self.run_gen(), 0)
        self.assertIn("OBSERVED: high-speed class pending D1", self.generated("behaviour-candidates.md"))

    def test_an_ignored_folder_blocks_write(self):
        self.make_archive()
        open(os.path.join(self.folder, "CANARY"), "w").close()
        os.makedirs(os.path.join(self.catalog, "00000f14-old"))
        self.assertEqual(self.run_gen("--write"), 3)
        shutil.rmtree(os.path.join(self.catalog, "00000f14-old"))
        self.assertEqual(self.run_gen("--write"), 0)

    def test_write_with_no_regenerated_card_is_refused(self):
        self.make_archive()
        shutil.rmtree(self.folder)
        self.seat(NEW_PSN, self.new_card_logs(census=False))
        before = open(os.path.join(self.cards, "CARD-STATE.md")).read()
        self.assertEqual(self.run_gen("--write"), 3)
        self.assertEqual(open(os.path.join(self.cards, "CARD-STATE.md")).read(), before)

    def test_a_load_or_capacity_transcript_of_another_card_or_refused_is_not_used(self):
        # through summarise_card, as generate reads them: the instrument names another PSN, or refused the card
        for kind, step, name, text, phrase in (
                ("load", "5", "05-hs_load.log", load_text(psn="00000F98"), "is 00000F98"),
                ("load", "5", "05-hs_load.log", load_text(refused="near-miss"), "CARD-REFUSED"),
                ("capacity", "6b", "06b-capacity.log", cap_text(psn="$00000F98"), "is 00000F98"),
                ("capacity", "6b", "06b-capacity.log", cap_text(psn="$00000F14", refused="near-miss"), "CARD-REFUSED")):
            self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census_text()),
                                   step: (name, text)})
            summary, _ = CG.summarise_card("00000F14", self.folder, CG.load_expect(self.expect))
            self.assertIn(phrase, summary["excluded"].get(kind, ""), (kind, summary["excluded"]))
            self.assertIsNone(summary["paths"][kind])

    def test_a_load_or_capacity_transcript_that_names_no_card_is_not_used(self):
        f = CG.parse_log(self.write_log("l.log", load_text().replace("CARD: psn=", "CARD: xsn=")))
        self.assertIn("no CARD: psn= line", CG.transcript_unfit(f, "00000F14", kind="load"))
        f = CG.parse_log(self.write_log("c.log", cap_text(psn="$00000F14").replace("CARD: psn=", "CARD: xsn=")))
        self.assertIn("no CARD: psn= line", CG.transcript_unfit(f, "00000F14", kind="capacity"))
        bare = census_text().replace("psn=$00000F14 ", "")
        bare = "\n".join(l for l in bare.splitlines() if "REG-CID" not in l) + "\n"
        f = CG.parse_log(self.write_log("b.log", bare))
        self.assertIn("names no card", CG.transcript_unfit(f, "00000F14", kind="census"))
        self.assertIsNone(CG.transcript_unfit(CG.parse_log(self.write_log("g.log", load_text())), "00000F14", kind="load"))

    def write_log(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as handle:
            handle.write(text)
        return path

    def test_a_refused_candidate_row_is_counted_in_the_exit_status_and_blocks_write(self):
        # a census whose CID is damaged is refused by card_row(); generate reports it as the exit status
        bad = new_card_census().replace(cid_with_psn(NEW_PSN), cid_with_psn(NEW_PSN).replace("$41", "$42", 1))
        cid = cid_with_psn(NEW_PSN)
        self.seat(NEW_PSN, {"4": ("04-census.log", bad)})
        self.assertEqual(self.run_gen(), 2)
        self.assertIn("REFUSED, no row", self.generated("isp_rt_cards.candidates.txt"))
        self.make_archive()
        self.assertEqual(self.run_gen("--write"), 3)

    def test_a_failure_leaves_the_previous_outputs_whole(self):
        self.assertEqual(self.run_gen(), 0)
        before = self.generated("CARD-STATE.generated.md")
        with open(os.path.join(self.cards, "CARD-STATE.md"), "w") as handle:      # an August state that cannot be parsed
            handle.write("")
        broken = os.path.join(self.tmp, "bad.json")
        with open(broken, "w") as handle:
            handle.write("{not json")
        rc = CG.main(["generate", "--catalog-dir", self.catalog, "--cards-dir", self.cards, "--expect", broken])
        self.assertEqual(rc, 2)
        self.assertEqual(self.generated("CARD-STATE.generated.md"), before)
        self.assertEqual([n for n in os.listdir(self.catalog) if n.startswith("_generated.")], [])

    def busy_cell_of(self, **census_args):
        self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census_text(**census_args))})
        self.assertEqual(self.run_gen(), 0)
        row = [l for l in self.generated("CARD-STATE.generated.md").splitlines() if l.startswith("| Gigastone \"Camera Plus\" 64GB SDXC")][0]
        return [c.strip() for c in row.strip("|").split("|")][6]

    def test_the_busy_figure_is_microseconds_and_an_archived_flush_is_labelled_as_the_old_measure(self):
        self.assertEqual(self.busy_cell_of(flush=1234), "1234")
        self.assertEqual(self.busy_cell_of(flush=0), "0")
        self.assertEqual(self.busy_cell_of(flush=500000), "**500000+**")
        self.assertEqual(self.busy_cell_of(flush=65536, busy_field="flush_extra"), "**65536+** flush clks (old)")
        self.assertEqual(self.busy_cell_of(flush=7, busy_field="flush_extra"), "7 flush clks (old)")

    def test_the_c1_flush_field_is_named_by_the_probe_row_that_says_which_measure_it_is(self):
        c1 = "C1: ASTC 61056MB SN:$00000F14  probe miso=0 resp=1 flush=%d"
        for field, key, other in (("busy_us", "busy_us", "flush_clocks"), ("flush_extra", "flush_clocks", "busy_us")):
            path = os.path.join(self.tmp, "c1_%s.log" % field)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(census_text(flush=42, busy_field=field, extra=(c1 % 42,)))
            parsed = CG.parse_log(path)
            self.assertEqual(parsed["c1"].get(key), 42, parsed.get("c1"))
            self.assertNotIn(other, parsed["c1"])
            self.assertNotIn("flush_field", parsed["c1"])

    def test_absent_fields_print_a_question_mark_and_a_bad_cid_crc_is_marked(self):
        census = census_text(omit=("CATALOG-ROW: instr=census op=probe",)).replace("warnings=0 caps=8", "caps=8")
        self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text()), "4": ("04-census.log", census)})
        self.assertEqual(self.run_gen(), 0)
        row = [l for l in self.generated("CARD-STATE.generated.md").splitlines() if l.startswith("| Gigastone \"Camera Plus\" 64GB SDXC")][0]
        cells = [c.strip() for c in row.strip("|").split("|")]
        self.assertEqual(cells[6], "?")                       # flush
        self.assertEqual(cells[8], "?/$08")                   # warn/caps
        bad_cid = VIOLET["CID"][:-2] + "4C"
        self.seat("00000F14", {"1": ("01-identify-cold.log", identify_text(cid=bad_cid)), "4": ("04-census.log", census_text().replace(VIOLET["CID"], bad_cid))})
        self.assertEqual(self.run_gen(), 2)               # card_row() refuses a CID that fails its CRC-7: counted in the exit status
        row = [l for l in self.generated("CARD-STATE.generated.md").splitlines() if l.startswith("| Gigastone \"Camera Plus\" 64GB SDXC")][0]
        self.assertIn("CID CRC-7 bad", row)

    def test_real_single_card_august_logs_decode(self):
        logs = sorted(f for f in os.listdir(os.path.join(HERE, "logs")) if f.startswith("SD_card_census_260824-")) \
            if os.path.isdir(os.path.join(HERE, "logs")) else []
        built = 0
        for name in logs:
            f = CG.parse_log(os.path.join(HERE, "logs", name))
            if "capability" not in f or "CID" not in f["regs"] or not f["regs"]["CID"]:
                continue
            dec = CG.decode_regs(f)
            self.assertEqual(dec["cid"]["psn_hex"], f["psn"], name)
            # an August census predates the HS-VERIFY-SECTOR line, so a card that negotiated reads "unverified", never "yes";
            # it predates hs_asked too, so a card that said no shows no decline (None, the HS cell's **?**)
            vocab = CG.hs_vocab(f)
            self.assertIn(vocab, ("unverified", None, "no-cmd6", "stage4", "stage1", "stage2", "stage3", "err-7"), name)
            if "hs_asked" not in f["capability"]:
                self.assertNotEqual(vocab, "decline", name)
            if "hs_verify_sector" not in f:
                self.assertNotEqual(vocab, "yes", name)
            built += 1
        if not logs:
            self.skipTest("no August single-card census logs in this checkout")
        self.assertGreater(built, 0)


class CommandLine(unittest.TestCase):
    """What the runner sees: exit status and the two streams of python3 -I tools/catalog_generate.py."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="catcli_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.log = os.path.join(self.tmp, "i.log")
        with open(self.log, "w") as handle:
            handle.write(identify_text())

    def run_cli(self, *args):
        proc = subprocess.run([sys.executable, "-I", os.path.join(HERE, "catalog_generate.py")] + list(args),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        return proc.returncode, proc.stdout, proc.stderr

    def test_check_step_always_ends_with_its_checked_line(self):
        rc, out, err = self.run_cli("check-step", "--psn", "00000F14", "--step", "1", "--log", self.log, "--exit", "0")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip().splitlines()[-1], "CHECKED: step 1 findings %d" % len([l for l in out.splitlines()
                                                                                        if l.startswith(("CANARY", "NOTE", "PREMISE"))]))
        bad = os.path.join(self.tmp, "w.log")
        with open(bad, "w") as handle:
            handle.write(identify_text(warnings="$40", clock=250000000))
        rc, out, err = self.run_cli("check-step", "--psn", "00000F14", "--step", "1", "--log", bad, "--exit", "0")
        self.assertEqual(rc, 0, err)
        self.assertIn("CANARY: 00000F14 step 1", out)
        self.assertRegex(out.strip().splitlines()[-1], r"^CHECKED: step 1 findings [1-9]")

    def test_facts_always_print_something(self):
        rc, out, _ = self.run_cli("facts", "--step", "1", "--log", os.path.join(self.tmp, "nonexistent.log"))
        self.assertEqual(rc, 0)
        self.assertIn("readable=0", out)

    def test_an_os_error_is_one_line_on_both_streams_and_exit_2(self):
        rc, out, err = self.run_cli("check-step", "--psn", "00000F14", "--step", "1", "--log", self.log, "--exit", "0",
                                    "--expect", os.path.join(self.tmp, "no_such_expect.json"))
        self.assertEqual(rc, 2)
        self.assertEqual(len(out.strip().splitlines()), 1, out)
        self.assertEqual(out.strip(), err.strip())
        self.assertTrue(out.startswith("catalog_generate: FileNotFoundError:"), out)

    def test_any_other_exception_is_caught_the_same_way(self):
        # an expectation table that is valid JSON of the wrong shape fails with an AttributeError deep in the checker
        wrong = os.path.join(self.tmp, "wrong.json")
        with open(wrong, "w") as handle:
            handle.write("[1]")
        rc, out, err = self.run_cli("check-step", "--psn", "00000F14", "--step", "1", "--log", self.log, "--exit", "0", "--expect", wrong)
        self.assertEqual(rc, 2, (out, err))
        self.assertTrue(out.startswith("catalog_generate: AttributeError:"), out)
        self.assertEqual(out.strip(), err.strip())
        garbled = os.path.join(self.tmp, "garbled.json")
        with open(garbled, "w") as handle:
            handle.write("{not json")
        rc, out, err = self.run_cli("expect-get", "00000F14", "--expect", garbled)
        self.assertEqual(rc, 2)
        self.assertTrue(out.startswith("catalog_generate: JSONDecodeError:"), out)

    def test_a_malformed_psn_is_an_error_not_a_silence(self):
        rc, out, err = self.run_cli("expect-get", "zzz")
        self.assertEqual(rc, 2)
        self.assertIn("not a PSN", out)
        self.assertIn("not a PSN", err)

    def test_an_invalid_psn_is_never_padded_into_a_serial_number(self):
        short = os.path.join(self.tmp, "short.log")
        with open(short, "w") as handle:
            handle.write(identify_text().replace("psn=$00000F14", "psn=$0F14"))
        rc, out, _ = self.run_cli("psn-of", short)
        self.assertEqual((rc, out.strip()), (2, "psn_invalid=1"))
        rc, out, _ = self.run_cli("facts", "--step", "1", "--log", short)
        self.assertEqual(rc, 2)
        self.assertIn("psn_invalid=1", out.splitlines())
        # a good transcript says nothing of it
        rc, out, _ = self.run_cli("psn-of", self.log)
        self.assertEqual((rc, out.strip()), (0, "00000F14"))
        rc, out, _ = self.run_cli("facts", "--step", "1", "--log", self.log)
        self.assertEqual(rc, 0)
        self.assertNotIn("psn_invalid", out)
        # the CATALOG-CARD psn alone is invalid: it does not become the serial number, and the L1 line's SN is still read
        f = CG.parse_log(short)
        self.assertEqual(f["psn"], "00000F14")
        self.assertEqual(f["psn_invalid"], "$0F14")

    def test_a_scope_less_entry_is_an_error_in_expect_get(self):
        path = os.path.join(self.tmp, "noscope.json")
        with open(path, "w") as handle:
            json.dump({"cards": {"00000F14": {"name": "x", "flags": {}}}}, handle)
        rc, out, err = self.run_cli("expect-get", "00000F14", "--expect", path)
        self.assertEqual(rc, 2)
        self.assertIn("no scope", out)


# --- the performance benchmark's transcripts ---------------------------------------------------------

PERF_DOC = august_doc("SD-CARD-PERFORMANCE.md")          # the August table, which the real-document tests describe
BENCH_SRC = os.path.join(ROOT, "src", "UTILS", "SD_performance_benchmark.spin2")
AMAZON_CARD = {"mid": "$AD", "pnm": "USD00", "prv": "2.0", "psn": "$35841E2E", "mdt": "2025/7"}


def bench_card(card=None, drv="1.8.0", sysclk=300000000, spi_hz=25000000):
    c = dict(AMAZON_CARD, **(card or {}))
    return ("CATALOG-CARD: tool=performance_benchmark drv=%s mid=%s pnm=%s prv=%s psn=%s mdt=%s sysclk=%d spi_hz=%d"
            % (drv, c["mid"], c["pnm"], c["prv"], c["psn"], c["mdt"], sysclk, spi_hz))


def bench_row(op, size, kbps, run=1, arm="std", spi_hz=25000000, kbps_printed=None, retries=0, mismatch=0, crc_val=1,
              omit_key=None, moved=None):
    """A CATALOG-ROW whose avg_us gives kbps through the benchmark's own arithmetic (bytes * 1000 // avg_us)."""
    avg = size * 1000 // kbps
    printed = size * 1000 // avg if kbps_printed is None else kbps_printed
    line = ("CATALOG-ROW: instr=throughput run=%d op=%s bytes=%d avg_us=%d min_us=%d max_us=%d kbps=%d pct_bus=10 "
            "limiter=mixed spi_hz=%d crc_val=%d crc_retries=%d crc_mismatch=%d moved=%d arm=%s"
            % (run, op, size, avg, avg - 1, avg + 1, printed, spi_hz, crc_val, retries, mismatch,
               size if moved is None else moved, arm))
    if omit_key:
        line = re.sub(r" %s=\S+" % omit_key, "", line)
    return line


SEALED_300 = "a" * 32
SEALED_250 = "b" * 32


def binary_stamp(md5):
    """The line run_test.sh appends to the transcript it keeps (run_test.sh: '[SYSTEM] run_test.sh BINARY md5=...')."""
    return "[SYSTEM] run_test.sh BINARY md5=%s file=SD_performance_benchmark.bin\n" % md5


def build_stamp(clock_hz, defines=""):
    """The BUILD line run_test.sh appends beside it (lib_verdict.sh rv_record_build_clock)."""
    return "[SYSTEM] run_test.sh BUILD clock_hz=%d defines=%s\n" % (clock_hz, defines)


# The session header pnut-term-ts writes at the top of every headless transcript (as in tools/logs/*.log): the lines
# before the first timestamp, then the terminal's own [SYSTEM] lines, which name the timeout the run was given.
TERMINAL_HEADER = ("=== Headless Mode Session Started at 2026-11-20T10:00:00.000 ===\nPNut-Term-TS: v1.0.5\nMode: Headless (no GUI)\n"
                   "End Markers: \"END_SESSION\", \"DEBUG_END_SESSION\"\nTimeout: 120 seconds\n=====================================\n\n"
                   "[2026-11-20T10:00:00.000] [SYSTEM] Headless mode started\n"
                   "[2026-11-20T10:00:00.000] [SYSTEM] Timeout configured: 120 seconds\n")


def udec_text(value):
    """A number as the P2 debugger's udec_() prints it: digits grouped by '_' in threes (32_768)."""
    return "{:,}".format(value).replace(",", "_")


def bench_text(figures, card=None, with_card=True, end=True, extra=(), drop=None, md5=SEALED_300, sysclk=300000000, build="auto",
               verify=True, header=True, **row_kw):
    """A benchmark transcript of the shape SD_performance_benchmark.spin2 prints, after the terminal's session header
    (header) and before the stamps run_test.sh appends after the run. build is the BUILD line's text ("auto": the sysclk's,
    with its one SD_TEST_CLK_<MHz> symbol, as run_test.sh records a build given -D SD_TEST_CLK_<MHz>; None: none). verify
    prints the benchmark's "verify: <size> bytes match" line before each raw write row, as runRawWriteTest does once the
    read-back compared equal, with the size through udec_()."""
    lines = ["Driver version: 1.8.0"]
    if with_card:
        lines.append(bench_card(card, sysclk=sysclk))
    for (column, op, size, _), kbps in zip(CG.PERF_COLUMNS, figures):
        if column != drop:
            if op == "raw_write" and verify:
                lines.append("    verify: %s bytes match" % udec_text(size))
            lines.append(bench_row(op, size, kbps, **row_kw))
    lines.extend(extra)
    if end:
        lines.append("END_SESSION")
    if build == "auto":
        build = build_stamp(sysclk, "SD_TEST_CLK_%d" % (sysclk // 1_000_000))
    return (TERMINAL_HEADER if header else "") + cog(lines) + (binary_stamp(md5) if md5 else "") + (build or "")


# The figures of a fixture card at 300 MHz and at 250 MHz, typed here from nothing: the test's own known answers.
FIGS_300 = [1386, 774, 2425, 2305, 1245, 846]
FIGS_250 = [1203, 686, 2234, 2106, 1057, 766]
OTHER_CARD = {"psn": "$00000F14", "pnm": "ASTC", "mid": "$12", "prv": "2.0", "mdt": "2023/6"}


def roundtrip(figures):
    """The kbps a row prints for a typed figure: the benchmark's own bytes * 1000 // avg_us over the average bench_row writes."""
    return [size * 1000 // (size * 1000 // k) for (_, _, size, _), k in zip(CG.PERF_COLUMNS, figures)]


# A small performance document in the shape of DOCs/SD-CARD-PERFORMANCE.md section 6: text before and after, a count claim,
# the old caption and the hand-made table (a name row, then one designator row per clock, for two cards at two clocks).
FIXTURE_DOC = """HEADTEXT

### Benchmarked (2 cards)

Prose that mentions no table.

### Performance Ranking

*Ranked by average of 350/250 MHz composite scores. All throughput values in KB/s.*

| Rank | Card / Designator | MHz | Score | File Rd | File Wr | Rd 64x | Wr 64x | Rd 1x | Wr 1x |
|:----:|:-------------------|:---:|------:|--------:|--------:|-------:|-------:|------:|------:|
| | | | | | | | | | |
| 1 | Amazon Basics fixture | | | | | | | | |
| | `Longsys/Lexar USD00 SDXC 58GB [FAT32] SD 6.x rev2.0 SN:$3584_1E2E 2025/07` | 300 | **99** | 1 | 1 | 1 | 1 | 1 | 1 |
| | `Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]` | 250 | **98** | 1 | 1 | 1 | 1 | 1 | 1 |
| | | | | | | | | | |
| 2 | Violet fixture | | | | | | | | |
| | `Gigastone ASTC SDXC 58GB [FAT32] SD 6.x rev2.0 SN:00000F14 2023/06` | 300 | **50** | 1 | 1 | 1 | 1 | 1 | 1 |
| | `Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]` | 250 | **50** | 1 | 1 | 1 | 1 | 1 | 1 |
| | | | | | | | | | |

TAILTEXT
"""


class PerformanceFigures(unittest.TestCase):
    """The figures command: published figures computed from benchmark transcripts, and the refusals."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="perffig_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.out = os.path.join(self.tmp, "figures.md")
        self.expect = os.path.join(self.tmp, "expect.json")
        self.write_expect()

    # The expectation table the figures are held to: the fixture cards with the identify block each transcript's card line
    # names, every one scope full, and the changes given ({psn: {key: value}}, a "flags" value merged into the flags).
    FIXTURE_CARDS = {"35841E2E": (0xAD, "USD00", "2.0", "2025/7"), "00000F14": (0x12, "ASTC", "2.0", "2023/6"),
                     "00000F99": (0xAD, "NEWCD", "2.0", "2025/7")}

    def write_expect(self, **changes):
        cards = {}
        for psn, (mid, pnm, prv, mdt) in self.FIXTURE_CARDS.items():
            entry = {"name": "fixture " + psn, "scope": "full", "flags": {"counterfeit": False, "never_format": False},
                     "identify": {"mid": mid, "pnm": pnm, "prv": prv, "mdt": mdt}}
            for key, value in changes.get(psn, {}).items():
                if key == "flags":
                    entry["flags"].update(value)
                else:
                    entry[key] = value
            cards[psn] = entry
        with open(self.expect, "w") as handle:
            json.dump({"cards": cards, "never_format_floor": ["00000E2F"]}, handle)

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as handle:
            handle.write(text)
        return path

    def run_cli(self, *paths):
        proc = subprocess.run([sys.executable, "-I", os.path.join(HERE, "catalog_generate.py"), "figures",
                               "--out", self.out, "--expect", self.expect] + list(paths),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        return proc.returncode, proc.stdout, proc.stderr

    def test_transcripts_that_are_not_one_build_are_refused(self):
        figures = FIGS_300
        other = OTHER_CARD
        a = self.write("a.log", bench_text(figures))
        cases = {
            "no stamp": ([self.write("n.log", bench_text(figures, md5=None))], "no binary md5 is stamped"),
            "two stamps in one": ([self.write("t.log", bench_text(figures) + binary_stamp("c" * 32))], "binary md5s"),
            "two builds at one clock": ([a, self.write("d.log", bench_text(figures, card=other, md5="d" * 32))],
                                        "not all one build"),
            "not the sealed build": ([a, "--sealed-md5", "e" * 32], "not the sealed build"),
            "not that clock's sealed build": ([a, "--sealed-md5", "300=" + "e" * 32], "not the sealed 300 MHz build"),
            "two clocks, one binary": ([a, self.write("same.log", bench_text(FIGS_250, card=other, sysclk=250000000))],
                                       "carry the same binary md5"),
            "a malformed sealed md5": ([a, "--sealed-md5", "300=zz"], "neither"),
        }
        for what, (args, phrase) in cases.items():
            rc, out, _ = self.run_cli(*args)
            self.assertEqual(rc, 2, (what, out))
            self.assertIn(phrase, out, what)
            self.assertFalse(os.path.exists(self.out), what)
        # one build per clock is the rule: another clock is another binary, and the sealed set names both
        b250 = self.write("b250.log", bench_text(FIGS_250, card=other, md5=SEALED_250, sysclk=250000000))
        rc, out, err = self.run_cli(a, b250, "--sealed-md5", "300=" + SEALED_300, "--sealed-md5", "250=" + SEALED_250)
        self.assertEqual(rc, 0, out + err)

    def test_a_stamp_a_program_printed_is_not_the_stamp(self):
        # a line the program printed carries the cog prefix and a timestamp; only a raw line begins with [SYSTEM]
        forged = cog(["[SYSTEM] run_test.sh BINARY md5=%s file=x" % SEALED_300, "[SYSTEM] run_test.sh BUILD clock_hz=300000000 defines="])
        text = bench_text(FIGS_300, md5=None, build=None).replace("END_SESSION", forged + "END_SESSION")
        # with the forged lines only, there is no stamp
        rc, out, _ = self.run_cli(self.write("f.log", text))
        self.assertEqual(rc, 2)
        self.assertIn("no binary md5 is stamped", out)

    def test_the_build_line_is_read_and_held_to_the_card_line(self):
        cases = {
            "no BUILD line": (bench_text(FIGS_300, build=None), "no BUILD line"),
            "two BUILD lines": (bench_text(FIGS_300) + build_stamp(300000000, "SD_TEST_CLK_300"), "more than one BUILD line"),
            "a clock the card line does not carry": (bench_text(FIGS_300, build=build_stamp(250000000)), "asked for 250000000 Hz"),
            "a define that is not a clock symbol": (bench_text(FIGS_300, build=build_stamp(300000000, "REPEAT_3")), "-D REPEAT_3"),
            "a clock symbol and another": (bench_text(FIGS_300, build=build_stamp(300000000, "SD_TEST_CLK_300,HIGH_SPEED")), "-D "),
        }
        for what, (text, phrase) in cases.items():
            rc, out, _ = self.run_cli(self.write("x.log", text))
            self.assertEqual(rc, 2, (what, out))
            self.assertIn(phrase, out, what)
        rc, out, err = self.run_cli(self.write("ok.log", bench_text(FIGS_300, build=build_stamp(300000000, "SD_TEST_CLK_300"))))
        self.assertEqual(rc, 0, out + err)

    def test_a_clock_above_320_mhz_needs_internal_and_is_never_written(self):
        text = bench_text(FIGS_300, sysclk=350000000)
        rc, out, _ = self.run_cli(self.write("hi.log", text))
        self.assertEqual(rc, 2)
        self.assertIn("above the formally supported 320000000 Hz", out)
        rc, out, err = self.run_cli(self.write("hi2.log", text), "--internal")
        self.assertEqual(rc, 0, out + err)
        cards, doc = self.make_doc()
        before = open(doc, encoding="utf-8").read()
        rc, out, _ = self.run_write(cards, doc, self.write("hi3.log", text), "--internal", "--sealed-md5", "350=" + SEALED_300)
        self.assertEqual(rc, 2)
        self.assertIn("never published", out)
        self.assertEqual(open(doc, encoding="utf-8").read(), before)

    def test_a_transcript_that_reports_a_fault_is_refused_whatever_rows_follow(self):
        # the speed-dropped line is the one the benchmark prints, read out of its source so that a change of wording is caught
        with open(os.path.join(ROOT, "src", "UTILS", "SD_performance_benchmark.spin2"), encoding="utf-8") as handle:
            dropped = re.search(r'debug\("  (NOTE: speed was dropped[^"]*)"\)', handle.read())
        self.assertIsNotNone(dropped, "the benchmark no longer prints its speed-was-dropped NOTE")
        # the benchmark's own shapes: every failure line begins ERROR:, and the markers that follow it are the generator's
        # other refusals, which must also refuse a line that does not begin that way
        for marker in ("ERROR: raw write moved 1536 of 32768 bytes (status -7)", "ERROR: VERIFY MISMATCH: offset 4 expected $12 got $34",
                       "ERROR: VERIFY read-back FAILED at sector +3 (status -7)",
                       "ERROR: CONFIRMED WRITE CORRUPTION: 9 byte(s) still wrong at 25000 kHz",
                       "VERIFY MISMATCH: offset 4 expected $12 got $34", "VERIFY read-back FAILED at sector +3",
                       "CONFIRMED WRITE CORRUPTION: 9 byte(s) still wrong at 25000 kHz",
                       "  " + dropped.group(1),
                       "ERROR: VERIFY second read-back ALSO failed, cannot attribute (status -7)",
                       "VERIFY second read-back ALSO failed, cannot attribute",
                       "ERROR: HIGH-SPEED NEGOTIATION FAILED, not a decline (status -7)",
                       "STACK GUARD VIOLATION: cog 2", "HANG SIGNATURE: B suite-silent",
                       "[SYSTEM] Timeout expired", "[SYSTEM] run_test.sh SILENCE STOP: silent=61s limit=60s"):
            rc, out, _ = self.run_cli(self.write("m.log", bench_text(FIGS_300, extra=[marker])))
            self.assertEqual(rc, 2, marker)
            self.assertIn("reports a fault", out, marker)
            self.assertFalse(os.path.exists(self.out), marker)

    def test_error_text_inside_a_line_the_card_supplied_is_not_a_failure_line(self):
        # a volume label is the card's own text: ERROR: inside it is not the benchmark reporting a failure
        for line in ("  Volume: ERROR: DISK", "  Volume: MY ERROR:LABEL"):
            rc, out, err = self.run_cli(self.write("l.log", bench_text(FIGS_300, extra=[line])))
            self.assertEqual(rc, 0, (line, out + err))
        # the same text at the start of a line is a failure line, however the terminal prefixed it
        rc, out, _ = self.run_cli(self.write("l2.log", bench_text(FIGS_300, extra=["ERROR: DISK"])))
        self.assertEqual(rc, 2)
        self.assertIn("reports a fault", out)

    def test_every_refusal_marker_the_benchmark_prints_is_in_its_source(self):
        with open(os.path.join(ROOT, "src", "UTILS", "SD_performance_benchmark.spin2"), encoding="utf-8") as handle:
            source = handle.read()
        # the framework's and run_test.sh's markers are not the benchmark's to print
        printed_by_benchmark = [m for m in CG._FIGURE_REFUSALS
                                if m in ("ERROR:", "VERIFY MISMATCH", "read-back FAILED", "read-back ALSO failed",
                                         "CONFIRMED WRITE CORRUPTION", "speed was dropped")]
        self.assertEqual(len(printed_by_benchmark), 6)
        for marker in printed_by_benchmark:
            self.assertIn(marker, source, marker)

    def test_crc_trouble_in_a_published_column_is_refused_and_crc_val_0_is_marked_na(self):
        for kw in (dict(retries=1), dict(mismatch=2)):
            rc, out, _ = self.run_cli(self.write("c.log", bench_text(FIGS_300, **kw)))
            self.assertEqual(rc, 2, kw)
            self.assertIn("CRC retr", out)
        for key in ("crc_retries", "crc_mismatch", "crc_val"):
            rc, out, _ = self.run_cli(self.write("k.log", bench_text(FIGS_300, omit_key=key)))
            self.assertEqual(rc, 2, key)
            self.assertIn("no numeric %s=" % key, out)
        rc, out, _ = self.run_cli(self.write("v.log", bench_text(FIGS_300, crc_val=2)))
        self.assertEqual(rc, 2)
        self.assertIn("crc_val=2", out)
        rc, out, err = self.run_cli(self.write("na.log", bench_text(FIGS_300, crc_val=0)))
        self.assertEqual(rc, 0, out + err)
        self.assertIn("crc_val=0, CRC checking was off", out)
        self.assertIn("File Rd: crc_val=0", out)

    def test_a_row_whose_moved_is_not_its_bytes_or_is_absent_is_refused(self):
        rc, out, _ = self.run_cli(self.write("s.log", bench_text(FIGS_300, moved=100)))
        self.assertEqual(rc, 2)
        self.assertIn("moved 100 bytes where bytes=", out)
        rc, out, _ = self.run_cli(self.write("n.log", bench_text(FIGS_300, omit_key="moved")))
        self.assertEqual(rc, 2)
        self.assertIn("no numeric moved=", out)
        rc, out, _ = self.run_cli(self.write("e.log", bench_text(
            FIGS_300, extra=["  ERROR: file write moved 4096 of 32768 (status 0)"])))
        self.assertEqual(rc, 2)
        self.assertIn("reports a fault", out)

    def make_doc(self, archive=True):
        """A cards folder, its archive when asked for, and a copy of the published performance document."""
        cards = os.path.join(self.tmp, "cards")
        os.makedirs(cards, exist_ok=True)
        with open(os.path.join(cards, "CARD-STATE.md"), "w") as handle:
            handle.write("# state\n")
        with open(os.path.join(cards, "CARD-STATE-NOTES.md"), "w") as handle:
            handle.write("# notes\n")
        if archive:
            arch = os.path.join(cards, "archive", "catalog-2026-08-24")
            os.makedirs(arch, exist_ok=True)
            for name in ("CARD-STATE.md", "CARD-STATE-NOTES.md"):
                shutil.copy(os.path.join(cards, name), arch)
            shutil.copy(PERF_DOC, os.path.join(arch, "SD-CARD-PERFORMANCE.md"))
        doc = os.path.join(self.tmp, "SD-CARD-PERFORMANCE.md")
        with open(doc, "w", encoding="utf-8") as handle:
            handle.write(FIXTURE_DOC)
        if archive:
            shutil.copy(doc, os.path.join(cards, "archive", "catalog-2026-08-24", "SD-CARD-PERFORMANCE.md"))
        return cards, doc

    def run_write(self, cards, doc, *paths):
        proc = subprocess.run([sys.executable, "-I", os.path.join(HERE, "catalog_generate.py"), "figures", "--out", self.out,
                               "--write", "--cards-dir", cards, "--perf-doc", doc, "--expect", self.expect] + list(paths),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        return proc.returncode, proc.stdout, proc.stderr

    def both_clocks(self, fig300=FIGS_300, fig250=FIGS_250, extra_cards=()):
        """Four transcripts: the two fixture cards of FIXTURE_DOC at both clocks; the sealed arguments name each clock's build."""
        logs = [self.write("amazon_300.log", bench_text(fig300)),
                self.write("amazon_250.log", bench_text(fig250, md5=SEALED_250, sysclk=250000000)),
                self.write("violet_300.log", bench_text([k // 2 for k in fig300], card=OTHER_CARD)),
                self.write("violet_250.log", bench_text([k // 2 for k in fig250], card=OTHER_CARD, md5=SEALED_250, sysclk=250000000))]
        return logs + ["--sealed-md5", "300=" + SEALED_300, "--sealed-md5", "250=" + SEALED_250]

    def test_write_is_refused_without_the_archive_and_the_document_is_unchanged(self):
        cards, doc = self.make_doc(archive=False)
        before = open(doc, encoding="utf-8").read()
        rc, out, err = self.run_write(cards, doc, *self.both_clocks())
        self.assertEqual(rc, 3, out + err)
        self.assertIn("REFUSED: --write needs the archive", err)
        self.assertEqual(open(doc, encoding="utf-8").read(), before)
        # a refused transcript touches the document no more than the archive refusal does
        cards, doc = self.make_doc(archive=True)
        before = open(doc, encoding="utf-8").read()
        rc, out, _ = self.run_write(cards, doc, self.write("n.log", bench_text([1, 1, 1, 1, 1, 1], with_card=False)))
        self.assertEqual(rc, 2, out)
        self.assertEqual(open(doc, encoding="utf-8").read(), before)

    def test_write_replaces_the_caption_and_the_table_and_nothing_else(self):
        cards, doc = self.make_doc(archive=True)
        before = open(doc, encoding="utf-8").read()
        rc, out, err = self.run_write(cards, doc, *self.both_clocks())
        self.assertEqual(rc, 0, out + err)
        after = open(doc, encoding="utf-8").read()
        self.assertTrue(after.startswith("HEADTEXT\n\n### Benchmarked (2 cards)\n"))          # everything before the caption is as it was
        self.assertTrue(after.endswith("\nTAILTEXT\n"))                                          # and everything after the table
        self.assertEqual(after.count(CG.FIGURES_BEGIN), 1)
        self.assertEqual(after.count(CG.FIGURES_END), 1)
        self.assertNotIn("Ranked by average of 350/250", after)                                   # the old caption is gone
        self.assertIn("Ranked by the average of each card's place at 300/250 MHz", after)         # the new one is inside the markers
        block = after.split(CG.FIGURES_BEGIN)[1].split(CG.FIGURES_END)[0]
        self.assertIn("Ranked by the average of each card's place", block)
        # Rank and designator kept: the rank row carries the document's own name, the clock rows its designators
        self.assertIn("| 1 | Amazon Basics fixture | | | | | | | | |", after)
        self.assertIn("| | `Longsys/Lexar USD00 SDXC 58GB [FAT32] SD 6.x rev2.0 SN:$3584_1E2E 2025/07` | 300 | **100** | %s |"
                      % " | ".join("{:,}".format(k) for k in roundtrip(FIGS_300)), after)
        self.assertIn("| | `Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]` | 250 |", after)
        self.assertIn("| 2 | Violet fixture |", after)
        self.assertIn("amazon_300.log", block)
        self.assertIn("binary md5 `%s`" % SEALED_300, block)
        # a second write replaces the block between its markers, keeps one, and the document around it is unchanged
        rc, out, err = self.run_write(cards, doc, *self.both_clocks(fig300=[1000, 500, 2000, 2000, 1000, 500]))
        self.assertEqual(rc, 0, out + err)
        again = open(doc, encoding="utf-8").read()
        self.assertEqual(again.count(CG.FIGURES_BEGIN), 1)
        self.assertIn("| 1,000 | 500 | 2,000 | 2,000 | 1,000 | 500 |", again)
        self.assertNotIn("1,386", again)
        self.assertTrue(again.startswith("HEADTEXT\n") and again.endswith("\nTAILTEXT\n"))
        self.assertIn("| 1 | Amazon Basics fixture |", again)                                  # the name survived its own regeneration

    def test_write_needs_a_sealed_md5_for_every_clock(self):
        cards, doc = self.make_doc()
        before = open(doc, encoding="utf-8").read()
        logs = self.both_clocks()[:4]
        for args, phrase in ((logs, "missing: 250, 300 MHz"),
                             (logs + ["--sealed-md5", "300=" + SEALED_300], "missing: 250 MHz"),
                             (logs + ["--sealed-md5", SEALED_300, "--sealed-md5", SEALED_250], "missing: 250, 300 MHz")):
            rc, out, _ = self.run_write(cards, doc, *args)
            self.assertEqual(rc, 2, args)
            self.assertIn(phrase, out)
            self.assertEqual(open(doc, encoding="utf-8").read(), before)

    def test_write_needs_every_card_and_clock_the_table_holds_now(self):
        cards, doc = self.make_doc()
        before = open(doc, encoding="utf-8").read()
        full = self.both_clocks()
        for drop, phrase in ((3, "00000F14@250 MHz"), (2, "00000F14@300 MHz"), (1, "35841E2E@250 MHz")):
            args = [a for i, a in enumerate(full) if i != drop]
            rc, out, _ = self.run_write(cards, doc, *args)
            self.assertEqual(rc, 2, drop)
            self.assertIn("would drop", out)
            self.assertIn(phrase, out)
            self.assertEqual(open(doc, encoding="utf-8").read(), before)
        # a card that the table does not hold is an addition, and the document's count claim must already say so
        extra = self.write("new_300.log", bench_text(FIGS_300, card={"psn": "$00000F99", "pnm": "NEWCD"}))
        extra2 = self.write("new_250.log", bench_text(FIGS_250, card={"psn": "$00000F99", "pnm": "NEWCD"}, md5=SEALED_250, sysclk=250000000))
        rc, out, _ = self.run_write(cards, doc, *(full[:4] + [extra, extra2] + full[4:]))
        self.assertEqual(rc, 2)
        self.assertIn("says 'Benchmarked (2 cards)' and the table would hold 3", out)
        self.assertEqual(open(doc, encoding="utf-8").read(), before)
        with open(doc, "w", encoding="utf-8") as handle:
            handle.write(before.replace("Benchmarked (2 cards)", "Benchmarked (3 cards)"))
        rc, out, err = self.run_write(cards, doc, *(full[:4] + [extra, extra2] + full[4:]))
        self.assertEqual(rc, 0, out + err)

    def test_a_lone_marker_is_refused_and_the_document_is_unchanged(self):
        cards, doc = self.make_doc()
        for marker in (CG.FIGURES_BEGIN, CG.FIGURES_END):
            text = FIXTURE_DOC.replace("### Performance Ranking\n", "### Performance Ranking\n" + marker + "\n")
            with open(doc, "w", encoding="utf-8") as handle:
                handle.write(text)
            rc, out, _ = self.run_write(cards, doc, *self.both_clocks())
            self.assertEqual(rc, 2, marker)
            self.assertIn("exactly one of each", out)
            self.assertEqual(open(doc, encoding="utf-8").read(), text)
        text = FIXTURE_DOC.replace("### Performance Ranking\n", "### Performance Ranking\n%s\n%s\n" % (CG.FIGURES_END, CG.FIGURES_BEGIN))
        with open(doc, "w", encoding="utf-8") as handle:
            handle.write(text)
        rc, out, _ = self.run_write(cards, doc, *self.both_clocks())
        self.assertEqual(rc, 2)

    def test_a_document_without_the_heading_or_a_card_with_no_serial_is_refused(self):
        cards, doc = self.make_doc()
        with open(doc, "w", encoding="utf-8") as handle:
            handle.write(FIXTURE_DOC.replace("### Performance Ranking", "### Something"))
        rc, out, _ = self.run_write(cards, doc, *self.both_clocks())
        self.assertEqual(rc, 2)
        self.assertIn("Performance Ranking", out)
        with open(doc, "w", encoding="utf-8") as handle:
            handle.write(FIXTURE_DOC.replace("SN:$3584_1E2E", "no serial"))
        rc, out, _ = self.run_write(cards, doc, *self.both_clocks())
        self.assertEqual(rc, 2)
        self.assertIn("has no serial number", out)

    def test_the_real_documents_table_parses_to_cards_with_serials(self):
        # the parser against the document as it stands (a read: nothing is generated from it)
        with open(PERF_DOC, encoding="utf-8") as handle:
            old = CG.parse_ranking(handle.read())
        self.assertEqual(len(old), 15)
        for psn, card in old.items():
            self.assertEqual(sorted(card["designators"]), [250, 350], psn)

    def test_the_remaining_refusals_each_alone(self):
        cases = {
            "a row at another SPI rate than the card's": (bench_text(FIGS_300, spi_hz=20000000), "ran at 20000000 Hz"),
            "a card line with no spi_hz": (bench_text(FIGS_300).replace(" spi_hz=25000000", "", 1), "has no spi_hz="),
            "an mdt that is not year/month": (bench_text(FIGS_300, card={"mdt": "2025-7"}), "not year/month"),
            "a sysclk that is not a whole MHz": (bench_text(FIGS_300, sysclk=300000500), "not a whole MHz"),
            "a psn that is not 8 hex digits": (bench_text(FIGS_300, card={"psn": "$0F14"}), "not 8 hex digits"),
        }
        for what, (text, phrase) in cases.items():
            rc, out, _ = self.run_cli(self.write("x.log", text))
            self.assertEqual(rc, 2, (what, out))
            self.assertIn(phrase, out, what)

    def test_scores_round_half_up_in_integers(self):
        cards = [{"mhz": 300, "figures": dict(zip([c[0] for c in CG.PERF_COLUMNS], f))} for f in
                 ([1000, 500, 2000, 2000, 1000, 500], [500, 500, 2000, 2000, 1000, 500], [1, 1, 1, 1, 1, 1])]
        CG.perf_scores(cards)
        self.assertEqual([c["score"] for c in cards][:2], [100, 88])       # 100 - 25/2 = 87.5 rounds up
        self.assertEqual(cards[1]["score_exact"], Fraction(175, 2))
        # a score that float arithmetic would put just under .5
        near = [{"mhz": 1, "figures": {c[0]: 1 for c in CG.PERF_COLUMNS}}, {"mhz": 1, "figures": {c[0]: 1 for c in CG.PERF_COLUMNS}}]
        near[1]["figures"]["File Rd"] = 2
        near[0]["figures"]["File Rd"] = 1
        CG.perf_scores(near)
        self.assertEqual(near[0]["score"], 88)                              # 75 + 25 * 1/2 = 87.5
        self.assertEqual(near[1]["score"], 100)

    def test_every_card_is_held_to_the_expectation_table(self):
        cases = {
            "a PSN the table does not list": (dict(), bench_text(FIGS_300, card={"psn": "$00000F97"}), "not in catalog_expect.json"),
            "the never-format floor": (dict(), bench_text(FIGS_300, card={"psn": "$00000E2F"}), "never-format PSN 00000E2F"),
            "a never-format flag": ({"35841E2E": {"flags": {"never_format": True}}}, bench_text(FIGS_300), "never-format PSN 35841E2E"),
            "a retired card": ({"35841E2E": {"scope": "retired"}}, bench_text(FIGS_300), "scope retired"),
            "a card that cannot run": ({"35841E2E": {"scope": "cannot-run"}}, bench_text(FIGS_300), "scope cannot-run"),
            "another MID": (dict(), bench_text(FIGS_300, card={"mid": "$03"}), "MID is $03"),
            "another PNM": (dict(), bench_text(FIGS_300, card={"pnm": "USD01"}), "PNM is USD01"),
            "another PRV": (dict(), bench_text(FIGS_300, card={"prv": "3.0"}), "PRV is 3.0"),
            "another MDT": (dict(), bench_text(FIGS_300, card={"mdt": "2025/8"}), "MDT is 2025/8"),
            "an entry with no identify block": ({"35841E2E": {"identify": {}}}, bench_text(FIGS_300), "has none"),
        }
        for what, (changes, text, phrase) in cases.items():
            self.write_expect(**changes)
            rc, out, _ = self.run_cli(self.write("x.log", text))
            self.assertEqual(rc, 2, (what, out))
            self.assertIn(phrase, out, what)
            self.assertFalse(os.path.exists(self.out), what)

    def test_a_counterfeit_is_marked_in_its_name_and_designators(self):
        self.write_expect(**{"35841E2E": {"flags": {"counterfeit": True}}})
        rc, out, err = self.run_cli(self.write("a.log", bench_text(FIGS_300)))
        self.assertEqual(rc, 0, out + err)
        self.assertIn("| 1 | `$AD_USD00_2.0_35841E2E_202507` **(counterfeit)** |", out)
        self.assertIn("| | `$AD_USD00_2.0_35841E2E_202507` **(counterfeit)** | 300 |", out)
        cards, doc = self.make_doc()
        rc, out, err = self.run_write(cards, doc, *self.both_clocks())
        self.assertEqual(rc, 0, out + err)
        after = open(doc, encoding="utf-8").read()
        self.assertIn("| 1 | Amazon Basics fixture **(counterfeit)** |", after)
        self.assertIn("SN:$3584_1E2E 2025/07` **(counterfeit)** | 300 |", after)

    def test_a_table_that_is_not_publishable_says_so_in_its_first_line(self):
        rc, out, _ = self.run_cli(self.write("a.log", bench_text(FIGS_300)))
        self.assertEqual(rc, 0, out)
        self.assertTrue(out.startswith("**PREVIEW, UNSEALED:"), out)
        self.assertTrue(open(self.out).read().startswith("**PREVIEW, UNSEALED:"))
        rc, out, _ = self.run_cli(self.write("a.log", bench_text(FIGS_300)), "--sealed-md5", SEALED_300)        # a bare md5: a preview
        self.assertTrue(out.startswith("**PREVIEW, UNSEALED:"), out)
        rc, out, _ = self.run_cli(self.write("a.log", bench_text(FIGS_300)), "--sealed-md5", "300=" + SEALED_300)
        self.assertEqual(rc, 0, out)
        self.assertTrue(out.startswith("*Ranked by"), out)
        rc, out, _ = self.run_cli(self.write("h.log", bench_text(FIGS_300, sysclk=340000000)), "--internal",
                                  "--sealed-md5", "340=" + SEALED_300)
        self.assertEqual(rc, 0, out)
        self.assertTrue(out.startswith("**INTERNAL, NOT FOR PUBLICATION:"), out)
        # one clock sealed and one not is a preview, and names the clock that is not
        rc, out, _ = self.run_cli(*(self.both_clocks()[:4] + ["--sealed-md5", "300=" + SEALED_300]))
        self.assertEqual(rc, 0, out)
        self.assertTrue(out.startswith("**PREVIEW, UNSEALED: no --sealed-md5 <MHz>=<md5> holds the 250 MHz"), out)

    def test_a_sealed_md5_for_a_clock_no_transcript_has_is_refused(self):
        rc, out, _ = self.run_cli(self.write("a.log", bench_text(FIGS_300)), "--sealed-md5", "300=" + SEALED_300,
                                  "--sealed-md5", "320=" + SEALED_250)
        self.assertEqual(rc, 2, out)
        self.assertIn("names 320 MHz, and no transcript was measured at it", out)

    def test_the_build_must_name_the_clock_it_ran_at(self):
        for what, build, phrase in (("no symbol", build_stamp(300000000), "no -D symbol"),
                                    ("another clock's symbol", build_stamp(300000000, "SD_TEST_CLK_250"), "-D SD_TEST_CLK_250")):
            rc, out, _ = self.run_cli(self.write("x.log", bench_text(FIGS_300, build=build)))
            self.assertEqual(rc, 2, (what, out))
            self.assertIn(phrase, out, what)
            self.assertIn("exactly -D SD_TEST_CLK_300", out, what)

    def test_a_bare_build_is_the_320_mhz_default_and_only_that(self):
        # the benchmark built with no clock symbol runs at 320 MHz: that transcript is a published build
        rc, out, err = self.run_cli(self.write("b320.log", bench_text(FIGS_300, sysclk=320000000, build=build_stamp(320000000))))
        self.assertEqual(rc, 0, out + err)
        # a bare build at any other clock is not the build its figure names
        for hz in (250000000, 300000000):
            rc, out, _ = self.run_cli(self.write("bx.log", bench_text(FIGS_300, sysclk=hz, build=build_stamp(hz))))
            self.assertEqual(rc, 2, hz)
            self.assertIn("no -D symbol", out, hz)
            self.assertIn("exactly -D SD_TEST_CLK_%d" % (hz // 1_000_000), out, hz)
        # a bare build whose recorded clock differs from the card line's is still the clock mismatch
        rc, out, _ = self.run_cli(self.write("bm.log", bench_text(FIGS_300, sysclk=320000000, build=build_stamp(300000000))))
        self.assertEqual(rc, 2)
        self.assertIn("asked for 300000000 Hz", out)

    def test_a_raw_write_row_needs_its_own_verify_line(self):
        rc, out, _ = self.run_cli(self.write("x.log", bench_text(FIGS_300, verify=False)))
        self.assertEqual(rc, 2, out)
        self.assertIn("no \"verify: 32768 bytes match\" line", out)
        # a verify line of another size does not stand for this row
        text = bench_text(FIGS_300).replace("verify: 512 bytes match", "verify: 4096 bytes match")
        rc, out, _ = self.run_cli(self.write("y.log", text))
        self.assertEqual(rc, 2, out)
        self.assertIn("no \"verify: 512 bytes match\" line", out)

    def test_no_figure_is_read_from_a_missing_field(self):
        for key in ("bytes", "avg_us", "kbps", "spi_hz"):
            rc, out, _ = self.run_cli(self.write("k.log", bench_text(FIGS_300, omit_key=key)))
            self.assertEqual(rc, 2, (key, out))
            self.assertIn("no numeric %s=" % key, out, key)
            self.assertNotIn("Traceback", out)
        rc, out, _ = self.run_cli(self.write("o.log", bench_text(FIGS_300, omit_key="op")))
        self.assertEqual(rc, 2, out)
        self.assertIn("no op=", out)

    def test_a_product_name_that_is_not_one_printable_token_is_refused(self):
        rc, out, _ = self.run_cli(self.write("s.log", bench_text(FIGS_300, card={"pnm": "USD 00"})))
        self.assertEqual(rc, 2, out)
        self.assertIn("not key=value", out)
        path = os.path.join(self.tmp, "n.log")
        with open(path, "wb") as handle:
            handle.write(bench_text(FIGS_300).replace("pnm=USD00", "pnm=USD0\x01").encode("latin-1"))
        rc, out, _ = self.run_cli(path)
        self.assertEqual(rc, 2, out)
        self.assertIn("not printable ASCII", out)
        # the bytes the transcript reader shows as '?' (white space to Python, not to ASCII) are refused all the same
        for byte in "\x1c\x1d\x1e\x1f\x85\xa0":
            path = os.path.join(self.tmp, "w.log")
            with open(path, "wb") as handle:
                handle.write(bench_text(FIGS_300).replace("pnm=USD00", "pnm=USD0" + byte).encode("latin-1"))
            rc, out, _ = self.run_cli(path)
            self.assertEqual(rc, 2, (repr(byte), out))
            self.assertIn("not printable ASCII", out, repr(byte))

    def test_the_raw_pnm_is_checked_on_the_card_line_read_and_no_other(self):
        # a line whose CogN prefix ends in a byte Unicode calls white space is not a card line to read_lines(), and must
        # not be one to the raw check either: ahead of the real card line it would be checked in that line's place
        text = bench_text(FIGS_300)
        card = [l for l in text.splitlines() if "CATALOG-CARD:" in l]
        self.assertEqual(len(card), 1)
        decoy = re.sub(r"Cog(\d)\s+CATALOG-CARD:", "Cog\\1\xa0CATALOG-CARD:", card[0])
        self.assertNotEqual(decoy, card[0])
        bad = card[0].replace("pnm=USD00", "pnm=USD0\xa0")
        self.assertNotEqual(bad, card[0])
        path = os.path.join(self.tmp, "decoy.log")
        with open(path, "wb") as handle:
            handle.write(text.replace(card[0], decoy + "\n" + bad).encode("latin-1"))
        rc, out, _ = self.run_cli(path)
        self.assertEqual(rc, 2, out)
        self.assertIn("not printable ASCII", out)
        # the decoy alone ahead of a good card line refuses nothing
        with open(path, "wb") as handle:
            handle.write(text.replace(card[0], decoy.replace("pnm=USD00", "pnm=USD0\x01") + "\n" + card[0]).encode("latin-1"))
        rc, out, err = self.run_cli(path)
        self.assertEqual(rc, 0, out + err)

    def test_the_terminals_session_header_and_the_programs_grouped_verify_line_are_read(self):
        # every pnut-term-ts transcript opens with the timeout it was given; the benchmark prints its verify size grouped
        text = bench_text(FIGS_300)
        self.assertIn("\nTimeout: 120 seconds\n", text)
        self.assertIn("[SYSTEM] Timeout configured: 120 seconds", text)
        self.assertIn("verify: 32_768 bytes match", text)
        rc, out, err = self.run_cli(self.write("h.log", text))
        self.assertEqual(rc, 0, out + err)
        with open(os.path.join(ROOT, "src", "UTILS", "SD_performance_benchmark.spin2"), encoding="utf-8") as handle:
            self.assertRegex(handle.read(), r'debug\("    verify: ", udec_\(')

    def test_write_counts_only_the_cards_the_new_table_holds(self):
        # violet's old rows are both above 320 MHz and dropped: the table then holds one card, and the claim is held to one
        cards, doc = self.make_doc()
        text = FIXTURE_DOC.replace("### Benchmarked (2 cards)", "### Benchmarked (1 cards)")
        text = text.replace("SN:00000F14 2023/06` | 300 |", "SN:00000F14 2023/06` | 350 |").replace(
            "[P2FMTER]` | 250 | **50**", "[P2FMTER]` | 340 | **50**")
        self.assertEqual(text.count("| 350 |") + text.count("| 340 |"), 2)
        with open(doc, "w", encoding="utf-8") as handle:
            handle.write(text)
        amazon = [p for p in self.both_clocks() if "violet" not in p]
        rc, out, err = self.run_write(cards, doc, *(amazon + ["--drop-above-supported"]))
        self.assertEqual(rc, 0, out + err)
        self.assertIn("DROPPED: the old table's 00000F14 row at 350 MHz", out)

    def test_a_row_of_a_card_no_transcript_can_supply_says_so(self):
        cards, doc = self.make_doc()
        self.write_expect(**{"00000F14": {"scope": "retired"}})
        amazon = [p for p in self.both_clocks() if "violet" not in p]
        rc, out, _ = self.run_write(cards, doc, *amazon)
        self.assertEqual(rc, 2, out)
        self.assertIn("00000F14 (scope retired): the expectation table refuses every transcript of it, so no transcript of it "
                      "is ever accepted and its rows must be removed from the document by hand", out)
        # a never-format card at scope full can supply no transcript either: check_against_expect refuses each one
        self.write_expect(**{"00000F14": {"flags": {"never_format": True}}})
        rc, out, _ = self.run_write(cards, doc, *amazon)
        self.assertEqual(rc, 2, out)
        self.assertIn("00000F14 (never-format): the expectation table refuses every transcript of it", out)
        self.assertEqual(CG.unsuppliable_why("00000E2F", {"cards": {"00000E2F": {"scope": "full", "flags": {}}}}), "never-format")
        self.assertEqual(CG.unsuppliable_why("12345678", {"cards": {}}), "not listed")
        whole = {"mid": 0x12, "pnm": "ASTC", "prv": "2.0", "mdt": "2023/6"}
        self.assertIsNone(CG.unsuppliable_why("00000F14", {"cards": {"00000F14": {"scope": "full", "flags": {}, "identify": whole}}}))
        # an entry with no identify block, or one lacking any of its four fields, can match no card line: every transcript
        # is refused, and the --write refusal says so
        for lacking in (None, "mid", "pnm", "prv", "mdt"):
            ident = {} if lacking is None else {k: v for k, v in whole.items() if k != lacking}
            self.assertEqual(CG.unsuppliable_why("00000F14", {"cards": {"00000F14": {"scope": "full", "flags": {}, "identify": ident}}}),
                             CG.UNSUPPLIABLE_NO_IDENTIFY, lacking)
        self.write_expect(**{"00000F14": {"identify": {}}})
        rc, out, _ = self.run_write(cards, doc, *amazon)
        self.assertEqual(rc, 2, out)
        self.assertIn("00000F14 (no identify block (catalog_expect.json lacks its MID, PNM, PRV or MDT)): the expectation table "
                      "refuses every transcript of it", out)

    def test_write_needs_a_count_claim_and_every_claim_must_match(self):
        cards, doc = self.make_doc()
        for text, phrase in ((FIXTURE_DOC.replace("### Benchmarked (2 cards)", "### Benchmarked"), "carries no card-count claim"),
                             (FIXTURE_DOC.replace("Prose that mentions no table.", "Based on 15 cards benchmarked at both clocks."),
                              "says '15 cards benchmarked'")):
            with open(doc, "w", encoding="utf-8") as handle:
                handle.write(text)
            rc, out, _ = self.run_write(cards, doc, *self.both_clocks())
            self.assertEqual(rc, 2, out)
            self.assertIn(phrase, out)
            self.assertEqual(open(doc, encoding="utf-8").read(), text)

    def test_a_row_above_320_mhz_is_dropped_only_when_asked_and_stale_prose_is_named(self):
        # the shipped table's shape: the old rows at 350 and 250 MHz, a methodology line naming both
        old = FIXTURE_DOC.replace("| 300 | **99** |", "| 350 | **99** |").replace("| 300 | **50** |", "| 350 | **50** |") \
            .replace("Prose that mentions no table.", "Six metrics are measured at 350 MHz and 250 MHz.")
        cards, doc = self.make_doc()
        with open(doc, "w", encoding="utf-8") as handle:
            handle.write(old)
        rc, out, _ = self.run_write(cards, doc, *self.both_clocks())
        self.assertEqual(rc, 2, out)
        self.assertIn("35841E2E@350 MHz", out)
        self.assertIn("only with --drop-above-supported", out)
        self.assertEqual(open(doc, encoding="utf-8").read(), old)
        rc, out, err = self.run_write(cards, doc, *(self.both_clocks() + ["--drop-above-supported"]))
        self.assertEqual(rc, 0, out + err)
        self.assertIn("DROPPED: the old table's 35841E2E row at 350 MHz", out)
        self.assertIn("DROPPED: the old table's 00000F14 row at 350 MHz", out)
        self.assertRegex(out, r"STALE: \S+:\d+ names a clock the old table had and the new one does not: Six metrics are measured at 350 MHz")
        after = open(doc, encoding="utf-8").read()
        # the designators keep their order: the first line of the two-line designator stays on the first row
        self.assertIn("| | `Longsys/Lexar USD00 SDXC 58GB [FAT32] SD 6.x rev2.0 SN:$3584_1E2E 2025/07` | 300 |", after)
        # a supported clock the old table holds and no transcript gives is still refused, with or without the flag
        rc, out, _ = self.run_write(cards, doc, *(self.both_clocks()[:3] + self.both_clocks()[4:] + ["--drop-above-supported"]))
        self.assertEqual(rc, 2, out)
        self.assertIn("00000F14@250 MHz", out)

    def test_an_old_row_whose_serial_names_another_cards_date_is_refused(self):
        cards, doc = self.make_doc()
        text = FIXTURE_DOC.replace("SN:$3584_1E2E 2025/07", "SN:$3584_1E2E 2019/03")
        with open(doc, "w", encoding="utf-8") as handle:
            handle.write(text)
        rc, out, _ = self.run_write(cards, doc, *self.both_clocks())
        self.assertEqual(rc, 2, out)
        self.assertIn("one serial number, two cards", out)
        self.assertEqual(open(doc, encoding="utf-8").read(), text)

    def test_rank_cards_places_ties_averages_clocks_and_notes_a_card_measured_at_one(self):
        def card(cid, psn, mhz, score):
            return {"card_id": cid, "psn": psn, "mhz": mhz, "score_exact": Fraction(score)}
        cards = [card("A", "1", 300, 90), card("B", "2", 300, 90), card("C", "3", 300, 50),
                 card("A", "1", 250, 40), card("B", "2", 250, 80), card("C", "3", 250, 60)]
        ranks, order = CG.rank_cards(cards)
        # 300 MHz: A and B tie for place 1, C is place 3 (the next place is skipped). 250 MHz: B 1, C 2, A 3.
        self.assertEqual(ranks["A"][1], Fraction(4, 2))           # (1 + 3) / 2
        self.assertEqual(ranks["B"][1], Fraction(2, 2))           # (1 + 1) / 2
        self.assertEqual(ranks["C"][1], Fraction(5, 2))           # (3 + 2) / 2
        self.assertEqual(order, ["B", "A", "C"])
        self.assertEqual([ranks[c][0] for c in order], [1, 2, 3])
        # two cards with one mean rank share it, and the next rank is skipped; the mean score breaks the order only
        tied = [card("A", "1", 300, 90), card("B", "2", 300, 90), card("C", "3", 300, 10)]
        ranks, order = CG.rank_cards(tied)
        self.assertEqual((ranks["A"][0], ranks["B"][0], ranks["C"][0]), (1, 1, 3))
        # a card measured at one clock only says so in the published notes
        cards = [card("A", "1", 300, 90), card("A", "1", 250, 90), card("B", "2", 300, 50)]
        ranks, _ = CG.rank_cards(cards)
        self.assertEqual(ranks["B"][3], [300])
        self.assertEqual(ranks["A"][3], [300, 250])

    def test_a_table_that_names_one_serial_twice_is_refused(self):
        doubled = FIXTURE_DOC.replace("SN:00000F14", "SN:$3584_1E2E")
        with self.assertRaises(CG.FigureRefused) as caught:
            CG.parse_ranking(doubled)
        self.assertIn("35841E2E", str(caught.exception))

    def test_two_transcripts_that_give_one_psn_two_identities_are_refused(self):
        a = self.write("a.log", bench_text(FIGS_300))
        b = self.write("b.log", bench_text(FIGS_250, card={"pnm": "USD01"}, md5=SEALED_250, sysclk=250000000))
        rc, out, _ = self.run_cli(a, b, "--sealed-md5", "300=" + SEALED_300, "--sealed-md5", "250=" + SEALED_250)
        self.assertEqual(rc, 2, out)
        self.assertIn("one PSN", out)

    def test_a_published_figure_is_reproduced_from_a_transcript(self):
        # known answers typed here: a 512-byte read of 1,245 KB/s is 411 us (512 * 1000 // 411 = 1,245), and the figure on the
        # row is the transcript's own kbps, digit for digit and comma for comma
        rc, out, err = self.run_cli(self.write("amazon_300.log", bench_text(FIGS_300)))
        self.assertEqual(rc, 0, out + err)
        row = [l for l in out.splitlines() if l.startswith("| | `$AD_USD00_2.0_35841E2E_202507`")]
        self.assertEqual(len(row), 1, out)
        cells = [c.strip() for c in row[0].strip().strip("|").split("|")]
        self.assertEqual(cells[2], "300")
        self.assertEqual(cells[3], "**100**")                 # alone at its clock, it is the best card in every column
        self.assertEqual(cells[4:10], ["{:,}".format(k) for k in roundtrip(FIGS_300)])
        self.assertEqual(roundtrip(FIGS_300)[4], 1245)        # the typed known answer above
        self.assertTrue(os.path.isfile(self.out))
        self.assertIn("| 1 | `$AD_USD00_2.0_35841E2E_202507` |", out)

    def test_a_transcript_with_a_missing_card_is_refused_and_nothing_is_written(self):
        figures = [1386, 774, 2425, 2305, 1245, 846]
        cases = {
            "no_card.log": bench_text(figures, with_card=False),
            "withheld.log": cog(["CATALOG-ROWS-WITHHELD: the card could not be identified, so no CATALOG-ROW can be placed",
                                 "END_SESSION"]),
            "row_first.log": cog([bench_row("raw_read", 512, 1245), bench_card()] +
                                 [bench_row(op, size, k) for (_, op, size, _), k in zip(CG.PERF_COLUMNS, figures)] +
                                 ["END_SESSION"]),
        }
        for name, text in cases.items():
            rc, out, err = self.run_cli(self.write(name, text))
            self.assertEqual(rc, 2, (name, out))
            self.assertIn("FigureRefused", out)
            self.assertIn("the card is missing", out, name)
            self.assertEqual(out.strip(), err.strip())
            self.assertFalse(os.path.exists(self.out), name)
        # one good transcript beside a refused one still writes nothing
        good = self.write("good.log", bench_text(figures))
        rc, out, _ = self.run_cli(good, os.path.join(self.tmp, "no_card.log"))
        self.assertEqual(rc, 2)
        self.assertFalse(os.path.exists(self.out))

    def test_the_other_refusals(self):
        figures = [1386, 774, 2425, 2305, 1245, 846]
        refused = {
            "a missing column": (bench_text(figures, drop="Rd 64x"), "no Rd 64x row"),
            "no END_SESSION": (bench_text(figures, end=False), "cut short"),
            "a kbps the arithmetic does not give": (bench_text(figures, kbps_printed=999), "bytes * 1000 // avg_us"),
            "a high-speed arm": (bench_text(figures, arm="hs_ok"), "standard arm"),
            "two runs": (bench_text(figures, extra=[bench_row("raw_read", 512, 1200, run=2)]), "more than one run"),
            "two cards": (bench_text(figures, extra=[bench_card({"psn": "$00000F14"})]), "two CATALOG-CARD"),
            "another tool": (cog(["CATALOG-CARD: tool=speed_characterize drv=1.8.0", "END_SESSION"]), "not the performance benchmark"),
        }
        for what, (text, phrase) in refused.items():
            rc, out, _ = self.run_cli(self.write("x.log", text))
            self.assertEqual(rc, 2, (what, out))
            self.assertIn(phrase, out, what)
        a = self.write("a.log", bench_text(figures))
        b2 = self.write("b.log", bench_text(figures, card=None).replace("drv=1.8.0", "drv=1.7.0"))
        rc, out, _ = self.run_cli(a, b2)
        self.assertEqual(rc, 2)
        self.assertIn("one table states one driver", out)
        rc, out, _ = self.run_cli(a, self.write("a2.log", bench_text(figures)))
        self.assertEqual(rc, 2)
        self.assertIn("one figure has one transcript", out)

    def test_scores_are_shares_of_the_best_card_at_the_same_clock(self):
        best = [1000, 500, 2000, 2000, 1000, 500]
        half = [500, 250, 1000, 1000, 500, 250]
        other = OTHER_CARD
        rc, out, err = self.run_cli(self.write("best.log", bench_text(best)),
                                    self.write("half.log", bench_text(half, card=other)))
        self.assertEqual(rc, 0, out + err)
        self.assertIn("| | `$AD_USD00_2.0_35841E2E_202507` | 300 | **100** |", out)
        self.assertIn("| | `$12_ASTC_2.0_00000F14_202306` | 300 | **50** |", out)
        # the weights add to 100, so one column at half costs exactly its weight's half
        mixed = list(best)
        mixed[0] = 500                                          # File Rd, weight 25
        rc, out, _ = self.run_cli(self.write("best.log", bench_text(best)), self.write("mixed.log", bench_text(mixed, card=other)))
        self.assertIn("| | `$12_ASTC_2.0_00000F14_202306` | 300 | **88** |", out)   # 100 - 12.5, half up
        # the better card is rank 1
        self.assertLess(out.index("| 1 | `$AD_USD00"), out.index("| 2 | `$12_ASTC"))
        self.assertEqual(sum(w for _, _, _, w in CG.PERF_COLUMNS), 100)

    def test_the_fixture_lines_are_the_benchmarks_own_shape(self):
        # the keys of each fixture line, in order, are the keys of the benchmark's format strings, in order
        with open(BENCH_SRC, encoding="latin-1") as handle:
            src = handle.read()
        card_fmt = "".join(re.findall(r'@"(CATALOG-CARD: [^"]*)"', src) + re.findall(r'@"( psn=[^"]*)"', src))
        row_fmt = "".join(re.findall(r'@"(CATALOG-ROW: [^"]*)"', src) + re.findall(r'@"( max_us=[^"]*)"', src) +
                          re.findall(r'@"( crc_val=[^"]*)"', src) + re.findall(r'@"( arm=[^"]*)"', src))
        keys = lambda text: re.findall(r"([\w-]+)=", text)
        self.assertTrue(keys(card_fmt) and keys(row_fmt))
        self.assertEqual(keys(bench_card()), keys(card_fmt))
        self.assertEqual(keys(bench_row("raw_read", 512, 1245)), keys(row_fmt))
        self.assertIn("CATALOG-ROWS-WITHHELD", src)               # the benchmark's own refusal, which the generator reads


# --- the identify utility's transcript ------------------------------------------------------------------

IDENTIFY_SOURCE = os.path.join(ROOT, "src", "UTILS", "SD_card_identify.spin2")
# The machine-line emitter the identify prints through: the CLOCK line and the REG lines' format strings are built there.
LINES_SOURCE = os.path.join(ROOT, "src", "UTILS", "isp_machine_lines.spin2")


def fill_format(pattern, values):
    """A Spin2 sFormatStr format with its %d / %u / %s / %x fields (and their .N precision) filled from values, in order,
    the way isp_mem_strings prints them: hex in capitals, a precision zero-pads."""
    fields = iter(values)

    def one(match):
        value = next(fields)
        width = int(match.group(1)) if match.group(1) else 0
        if match.group(2) == "s":
            return str(value)
        text = ("%X" % value) if match.group(2) == "x" else str(value)
        return text.zfill(width) if value >= 0 else text
    return re.sub(r"%\.?(\d*)([dsux])", one, pattern)


class IdentifyTranscript(unittest.TestCase):
    """The identify's output as the catalog tools read it: the fixture against the program's source, and what the host does
    with a failed read."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="catident_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        with open(IDENTIFY_SOURCE, encoding="utf-8") as handle:
            self.src = handle.read()
        with open(LINES_SOURCE, encoding="utf-8") as handle:
            self.lines_src = handle.read()

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as handle:
            handle.write(text)
        return path

    def fixture_lines(self, **kw):
        return [CG._COG.sub("", CG._TS.sub("", l)).strip() for l in identify_text(**kw).splitlines()]

    def literals(self, *patterns):
        # a machine line's format string, from the identify's source or the emitter it prints through; a literal both hold
        # is joined twice and fails the comparison
        text = self.src + "\n" + self.lines_src
        return "".join(hit for pattern in patterns for hit in re.findall(pattern, text))

    def test_identify_fixture_lines_have_the_programs_own_keys(self):
        # every machine line of the fixture is the program's own format string with the fixture's values in it: a key renamed,
        # added, dropped or reordered in the program, or a field's width changed, breaks this test
        keys = lambda text: re.findall(r"([\w-]+)=", text)
        lines = self.fixture_lines()
        by_prefix = {l.split(":")[0]: l for l in lines}
        card_fmt = self.literals(r'@"(CATALOG-CARD: [^"]*)"', r'@"( psn=[^"]*)"', r'@"( oid=[^"]*)"', r'@"( csd_sectors=[^"]*)"')
        card = fill_format(card_fmt, ["1.8.0", 0x12, "ASTC", 2, 0, 0x0F14, 2023, 6, 300000000, 25000000, "4V",
                                      0x41, 0x53, 0x54, 0x43, 0x00, 59638 * 2048, 0, 1, 1])
        self.assertEqual(by_prefix["CATALOG-CARD"], card)
        self.assertEqual(keys(by_prefix["CATALOG-CARD"]), keys(card_fmt))
        expected = {
            "CLOCK": fill_format(self.literals(r'@"(CLOCK: [^"]*)"'), [300000000]),
            "REG-CRC7": fill_format(self.literals(r'@"(REG-CRC7: [^"]*)"'), [1, 1]),
            "LAYOUT": fill_format(self.literals(r'@"(LAYOUT: [^"]*)"'), ["mbr", 0x0C, 0x2000, 1]),
            "ID-READ": fill_format(self.literals(r'@"(ID-READ: [^"]*)"'), [0, 0, 0, 0, 0, "0", 1]),
            "CRC-SCAN": fill_format(self.literals(r'@"(  CRC-SCAN: [^"]*)"'), [1, "ENFORCES", 8, 0]).strip(),
            "SILICON-KEY": fill_format(self.literals(r'@"(  SILICON-KEY: [^"]*)"'), [0x12, "ASTC", 2, 0]).strip(),
            "CARD-ID": fill_format(self.literals(r'@"(  CARD-ID: [^"]*)"', r'@"(_%\.8x_[^"]*)"'),
                                   [0x12, "ASTC", 2, 0, 0x0F14, 2023, 6]).strip(),
            "IDENTIFY-RESULT": fill_format(self.literals(r'@"(IDENTIFY-RESULT: [^"]*)"'), [1, 0]),
            "STOP": fill_format(self.literals(r'@"(STOP: [^"]*)"'), [0, 0]),
        }
        for prefix, want in expected.items():
            self.assertTrue(want, prefix)
            self.assertEqual(by_prefix[prefix], want, prefix)
        # the register lines: "  REG-NAME:" then " $hh" per byte
        reg = self.literals(r'@"(  REG-%s:)"') + "".join([self.literals(r'@"( \$%\.2x)"')] * 16)
        self.assertEqual(by_prefix["REG-CID"], fill_format(reg, ["CID"] + list(CG.reg_bytes(VIOLET["CID"]))).strip())
        # the failed-read line
        self.assertEqual(self.fixture_lines(cid_status=-7)[3], fill_format(self.literals(r'@"(CID-READ: [^"]*)"'), [-7]))

    def test_the_human_lines_begin_as_the_fixture_does(self):
        for text in ('debug("L1: MID "', 'debug("L2: ", zstr_', 'debug("L2: SPI "', 'debug("L3: CSD claims TRAN_SPEED = "',
                     'debug("L3: CSD unread; cardWarnings() = "', 'debug("L4: command-CRC "', 'debug("init replies: CMD12 "',
                     'debug("init notes: count "', 'debug("initCardOnly() failed: error "',
                     'debug("instrument ok")', 'debug("instrument BROKEN: "', 'debug("CID unreadable: L1 and the catalog key lines are withheld")',
                     'debug("END_SESSION")'):
            self.assertIn(text, self.src)
        self.assertNotIn('debug("recovery: ', self.src)       # the driver has no recovery ladder, and no record of one is printed
        l1 = [l for l in self.fixture_lines() if l.startswith("L1:")][0]
        self.assertRegex(l1, r"^L1: MID \$12 \(vendor guess: [^)]+\) ASTC SDXC claimed 58GB \[FAT32\] SD 6\.x rev2\.0 SN:\$0000_0F14 2023/06$")

    def test_the_header_lists_the_lines_in_the_order_the_program_prints_them(self):
        header = self.src.split("\nCON\n")[0]
        position = -1
        for prefix in ("CLOCK:", "init replies:", "init notes:", "REG-CID:", "REG-SCR:", "REG-CSD:", "REG-CRC7:", "LAYOUT:",
                       "ID-READ:", "L1:", "L2:", "L3:", "L4:", "CRC-SCAN:", "SILICON-KEY:", "CARD-ID:", "CATALOG-CARD:",
                       "IDENTIFY-RESULT:", "STOP:", "instrument ok"):
            m = re.search(r"(?m)^''\s+" + re.escape(prefix), header)
            self.assertIsNotNone(m, prefix)
            self.assertGreater(m.start(), position, "%s is out of order in the header" % prefix)
            position = m.start()
        self.assertIn("SN:$4E33_00C4", header)
        self.assertNotIn("Four-line", header)
        # and the fixture prints them in that order
        prefixes = [l.split(":")[0] for l in self.fixture_lines()]
        self.assertEqual([p for p in prefixes if p in ("CLOCK", "REG-CID", "L1", "CATALOG-CARD", "IDENTIFY-RESULT", "STOP")],
                         ["CLOCK", "REG-CID", "L1", "CATALOG-CARD", "IDENTIFY-RESULT", "STOP"])

    def test_the_identify_transcript_is_read_whole(self):
        f = CG.parse_log(self.write("i.log", identify_text()))
        self.assertTrue(f["answers"])
        self.assertEqual(f["regs"]["CID"], b(VIOLET["CID"]))
        self.assertEqual(f["regs"]["CSD"], b(VIOLET["CSD"]))
        self.assertEqual(f["regs"]["SCR"], b(VIOLET["SCR"]))
        self.assertEqual(f["reg_crc7"], {"cid": 1, "csd": 1})
        self.assertEqual(f["identify_result"], {"answers": 1, "init_status": 0})
        self.assertEqual(f["id_read"]["vbr"], 0)
        self.assertEqual(f["stop"], {"status": 0, "crc_on_after_stop": 0})
        self.assertEqual(f["catalog_card"]["pnm_hex"], "4153544300")
        self.assertEqual(f["catalog_card"]["csd_sectors"], str(59638 * 2048))
        self.assertEqual(f["l3_tran_mhz"], 25)
        facts = CG.facts_of("1", self.write("j.log", identify_text()))
        self.assertEqual(facts["answers"], 1)
        self.assertEqual(facts["sd_spec"], 2)                  # read from the identify's own REG-SCR now
        self.assertEqual(facts["psn"], "00000F14")

    def test_a_failed_cid_read_is_not_an_answer(self):
        text = identify_text(cid_status=-7)
        self.assertNotIn("REG-CID", text)
        self.assertNotIn("L1:", text)
        self.assertNotIn("CATALOG-CARD", text)
        f = CG.parse_log(self.write("n.log", text))
        self.assertFalse(f["answers"])
        self.assertNotIn("psn", f)
        self.assertEqual(f["read_failed"], {"CID": -7})
        facts = CG.facts_of("1", self.write("o.log", text))
        self.assertEqual(facts["answers"], 0)
        self.assertNotIn("psn", facts)
        out = "\n".join(CG.check_step("1", "00000F14", self.write("p.log", text), 0, None))
        self.assertIn("did not answer the identify", out)

    def test_an_unread_sector_0_prints_the_programs_own_file_system_text(self):
        with open(IDENTIFY_SOURCE, encoding="utf-8") as handle:
            literal = re.findall(r'fsUnread\s+BYTE\s+"([^"]*)"', handle.read())
        self.assertEqual(len(literal), 1)
        l1 = [l for l in identify_text(sector0=-7).splitlines() if "L1: " in l][0]
        self.assertIn(" [%s] " % literal[0], l1)

    def test_an_l1_line_alone_is_not_an_answer_when_the_result_line_says_no(self):
        text = identify_text().replace("answers=1", "answers=0")
        self.assertFalse(CG.parse_log(self.write("q.log", text))["answers"])

    def test_the_cold_step_reads_what_the_card_gate_reads(self):
        sys.path.insert(0, HERE)
        import card_gate
        cid, why = card_gate.cid_from_log(self.write("g.log", identify_text()))
        self.assertEqual(why, "")
        self.assertEqual(list(cid), b(VIOLET["CID"]))
        cid, why = card_gate.cid_from_log(self.write("h.log", identify_text(cid_status=-7)))
        self.assertIsNone(cid)
        self.assertIn("no REG-CID", why)

    def test_the_closing_identify_compares_real_registers(self):
        cold = CG.parse_log(self.write("cold.log", identify_text()))
        same = CG.parse_log(self.write("same.log", identify_text()))
        self.assertEqual(CG._identify_differences(cold, same), [])
        other_cid = cid_with_psn("00000F15")
        diffs = CG._identify_differences(cold, CG.parse_log(self.write("moved.log", identify_text("00000F15"))))
        labels = [d[0] for d in diffs]
        self.assertIn("REG-CID", labels)
        self.assertIn("CATALOG-CARD psn", labels)
        self.assertIn("CATALOG-CARD pnm_hex", [d[0] for d in CG._identify_differences(
            cold, CG.parse_log(self.write("pnm.log", identify_text().replace("pnm_hex=4153544300", "pnm_hex=4153544400"))))])
        self.assertIn("CATALOG-CARD csd_sectors", [d[0] for d in CG._identify_differences(
            cold, CG.parse_log(self.write("csd.log", identify_text().replace("csd_sectors=122138624", "csd_sectors=122138625"))))])
        self.assertEqual(CG.parse_log(self.write("cid.log", identify_text()))["regs"]["CID"], b(VIOLET["CID"]))
        self.assertNotEqual(b(other_cid), b(VIOLET["CID"]))

    def test_the_identity_check_decodes_the_name_from_the_hex(self):
        ident = {"mid": 0x12, "pnm": "A B", "prv": "2.0", "mdt": "2023/6"}
        text = identify_text().replace("pnm=ASTC", "pnm=A?B").replace("pnm_hex=4153544300", "pnm_hex=4120420000")
        out = []
        CG._check_identity(out.append, CG.parse_log(self.write("pnm.log", text)), ident)
        self.assertEqual(out, [])                              # the card's name is "A B"; the key spells it A?B
        wrong = []
        CG._check_identity(wrong.append, CG.parse_log(self.write("pnm2.log", text)), dict(ident, pnm="A C"))
        self.assertTrue(any("CID pnm is A B" in l for l in wrong), wrong)

    def test_the_identity_check_compares_the_registers_the_identify_printed(self):
        f = CG.parse_log(self.write("regs.log", identify_text()))
        ident = {"cid": VIOLET["CID"], "csd": VIOLET["CSD"], "scr": VIOLET["SCR"]}
        out = []
        CG._check_identity(out.append, f, ident)
        self.assertEqual(out, [])
        moved = []
        CG._check_identity(moved.append, f, dict(ident, csd=VIOLET["CSD"].replace("$40", "$41", 1)))
        self.assertEqual(len(moved), 1, moved)
        self.assertIn("CSD differs from the August register dump", moved[0])

    def test_the_identify_self_check_and_its_findings_are_canaries(self):
        def check(text):
            return "\n".join(CG.check_step("1", "00000F14", self.write("c.log", text), 0, None))
        self.assertEqual(check(identify_text()), "")
        self.assertIn("instrument BROKEN: the CRC", check(identify_text(instrument="instrument BROKEN: the CRC")))
        self.assertIn("no 'instrument ok' line", check(identify_text(instrument="END_SESSION")))
        self.assertIn("buffer cap", check(identify_text().replace("STOP:", "IDENTIFY-TRUNCATED: x\n" + cog(["STOP:"]).rstrip("\n"))))
        # mid_match=0 is a different ID or an init that could not read the CID (the driver holds 0); an identify whose own
        # CID read failed prints no L1 and answers=0, so it is never judged here and the line does not name that cause
        out = check(identify_text(mid_match=0))
        self.assertIn("(a different ID, or init could not read the CID and holds 0)", out)
        self.assertNotIn("own CID read failed", out)
        # an SCR read reported as SUCCESS whose bytes cannot be the card's register (SD_BUS_WIDTHS lacks bit 0 or bit 2)
        for bad in ("$00 $00 $00 $00 $00 $00 $00 $00", "$02 $C4 $84 $83 $00 $00 $00 $00", "$02 $C1 $84 $83 $00 $00 $00 $00"):
            self.assertIn("ID-READ says the SCR read succeeded and its bytes (%s) are not a valid SCR" % bad,
                          check(identify_text().replace(VIOLET["SCR"], bad)), bad)
        self.assertNotIn("not a valid SCR", check(identify_text().replace(VIOLET["SCR"], "$01 $85 $00 $00 $00 $00 $00 $00")))
        self.assertIn("the driver's record of command CRC checking after it crc_on_after_stop=1 (1 means the card may still be checking)",
                      check(identify_text(crc_on=1)))
        self.assertIn("handed the card back badly", check(identify_text(crc_on=1)))
        self.assertIn("handed the card back badly", check(identify_text(stop_status=-20)))
        self.assertIn("own CRC7 does not match", check(identify_text().replace("REG-CRC7: cid=1", "REG-CRC7: cid=0")))

    def test_none_is_not_ff(self):
        f = CG.parse_log(self.write("none.log", identify_text(cmd12="none", last="none", tries=0)))
        self.assertIsNone(f["init_replies"]["cmd12"])
        self.assertIsNone(f["init_replies"]["last"])
        out = "\n".join(CG.check_step("1", "00000F14", self.write("none2.log", identify_text(last="none", tries=0)), 0, None))
        self.assertIn("last reply none", out)
        f = CG.parse_log(self.write("ff.log", identify_text(cmd12="$FF", last="$FF")))
        self.assertEqual(f["init_replies"]["cmd12"], 0xFF)

    def test_an_unread_csd_leaves_l3_without_a_claim(self):
        f = CG.parse_log(self.write("u.log", identify_text(csd_status=-7, warnings="$04")))
        self.assertNotIn("l3_tran_mhz", f)
        self.assertEqual(f["warnings"], 4)
        self.assertNotIn("CSD", f["regs"])
        self.assertEqual(f["read_failed"], {"CSD": -7})
        self.assertEqual(f["catalog_card"]["csd_sectors"], "0")
        self.assertEqual(f["catalog_card"]["csd_status"], "-7")

    def test_a_reserved_tran_speed_still_parses(self):
        text = identify_text().replace("25 MHz (raw $32)", "0 MHz (raw $0B, reserved)")
        f = CG.parse_log(self.write("r.log", text))
        self.assertEqual(f["l3_tran_mhz"], 0)
        self.assertEqual(f["warnings"], 0)


# --- candidate isp_rt_cards.spin2 rows ----------------------------------------------------------------

CARDS_TABLE = os.path.join(ROOT, "src", "regression-tests", "isp_rt_cards.spin2")
NEW_PSN = "00000F99"


def cid_with_psn(psn_hex, base=None):
    """The violet card's CID with another serial number and its own CRC-7 recomputed: a CID that is valid and not in the table."""
    raw = CG.reg_bytes(base or VIOLET["CID"])
    raw[9:13] = list(int(psn_hex, 16).to_bytes(4, "big"))
    raw[15] = (CG.crc7(raw[:15]) << 1) | 1
    return " ".join("$%02X" % x for x in raw)


def new_card_census(psn=NEW_PSN, **kw):
    """census_text() for a card that is not in the table: a census of card_census's own shape (the REG-, CATALOG-CARD and
    CATALOG-ROW lines test_catalog_generate's census_text mirrors from SD_card_census.spin2) with another CID."""
    return census_text(psn="$" + psn, **kw).replace(VIOLET["CID"], cid_with_psn(psn))


class CardsRows(unittest.TestCase):
    """cards-rows: a census transcript becomes a candidate isp_rt_cards.spin2 row, or nothing is written."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="catrows_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.out = os.path.join(self.tmp, "rows.txt")
        self.expect = os.path.join(self.tmp, "expect.json")
        self.write_expect()
        with open(CARDS_TABLE, "rb") as handle:
            self.table_before = handle.read()

    def write_expect(self, **flags_by_psn):
        """The expectation table the rows are built against: every card scope full, with the flags given for a PSN."""
        def card(psn, name, extra=None, identity=True):
            flags = dict(flags_by_psn.get(psn, {}))
            flags.update(extra or {})
            entry = {"name": name, "scope": "full", "flags": flags}
            if identity:
                # the identify block of the card whose census the tests build (new_card_census): its CID and what it decodes to
                cid = VIOLET["CID"] if psn == "00000F14" else cid_with_psn(psn)
                entry["identify"] = {"mid": 0x12, "pnm": "ASTC", "prv": "2.0", "mdt": "2023/6", "cid": cid}
            return entry
        with open(self.expect, "w") as handle:
            json.dump({"cards": {NEW_PSN: card(NEW_PSN, "fixture"), "00000F98": card("00000F98", "fx", {"never_format": True}),
                                 "00000F14": card("00000F14", "violet"),
                                 "00000F96": {"name": "retired", "scope": "retired", "scope_reason": "fixture", "flags": {}},
                                 "00000F95": card("00000F95", "dead-cmd6"), "00000F94": card("00000F94", "fake")}}, handle)

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as handle:
            handle.write(text)
        return path

    def run_rows(self, *paths, **kw):
        proc = subprocess.run([sys.executable, "-I", os.path.join(HERE, "catalog_generate.py"), "cards-rows", "--out", self.out,
                               "--expect", self.expect, "--table", kw.get("table", CARDS_TABLE)] + list(paths),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        return proc.returncode, proc.stdout, proc.stderr

    def refused(self, *paths, **kw):
        rc, out, err = self.run_rows(*paths, **kw)
        self.assertEqual(rc, 2, (out, err))
        self.assertTrue(out.startswith("catalog_generate: CardRowsRefused: "), out)
        self.assertEqual(out.strip(), err.strip())
        self.assertFalse(os.path.exists(self.out), "a refused run wrote a file")
        return out

    def tearDown(self):
        with open(CARDS_TABLE, "rb") as handle:
            self.assertEqual(handle.read(), self.table_before, "cards-rows touched the table")

    def test_a_census_becomes_a_candidate_row_with_its_sources(self):
        log = self.write("census.log", new_card_census())
        rc, out, err = self.run_rows(log)
        self.assertEqual(rc, 0, (out, err))
        text = open(self.out).read()
        self.assertIn("BYTE    $12, $34, $56, $41, $53, $54, $43, $00, $20, $00, $00, $0F, $99, $01, $76, $27\n", text)  # the CID's 16 bytes
        self.assertIn("BYTE    EXPECT_YES, DATA_CRC_REAL, EXPECT_NO, EXPECT_YES, CLASS_SDXC, EXPECT_NO, MAY_FORMAT", text)
        self.assertIn("CARD-ID $12_ASTC_2.0_00000F99_202306", text)
        self.assertIn("(%d rows after these are added)" % (len(CG.parse_cards_table(CARDS_TABLE)) + 1), text)     # the count is derived, never set
        self.assertNotIn("CARD_COUNT", text)
        self.assertIn("the specification (Table 7-2, CMD59 mandatory); agrees:", text)
        self.assertIn("CMD6 status, function group 1 support bits $8003, High-Speed (bit 1) set", text)
        # every value cites its line: the line numbers are those of the transcript
        lines = open(log).read().splitlines()
        cap = [n for n, l in enumerate(lines, 1) if "op=capability" in l][0]
        cid = [n for n, l in enumerate(lines, 1) if "REG-CID" in l][0]
        self.assertIn("census.log:%d REG-CID" % cid, text)
        self.assertIn("census.log:%d capability caps=$08, $08 set" % cap, text)
        self.assertIn("census.log:%d capability warnings=$00" % cap, text)
        self.assertIn("never format", text)
        self.assertNotIn("UNKNOWN: ", out)

    def test_a_value_the_census_does_not_state_is_unknown_and_said_so(self):
        text = new_card_census()
        text = "\n".join(l for l in text.splitlines() if "op=capability" not in l and "REG-OCR" not in l and "REG-CSD" not in l
                         and "REG-CMD6" not in l) + "\n"
        rc, out, err = self.run_rows(self.write("c.log", text))
        self.assertEqual(rc, 0, (out, err))
        # every column read from the transcript and with no line for it is unknown; CMD12 garbled is not read from the
        # transcript (the specification's NO, for a card not flagged counterfeit) and never format is catalog_expect.json's
        rows = open(self.out).read()
        self.assertIn("BYTE    EXPECT_UNKNOWN, EXPECT_UNKNOWN, EXPECT_UNKNOWN, EXPECT_UNKNOWN, CLASS_UNKNOWN, EXPECT_NO, MAY_FORMAT", rows)
        for column in ("command CRC", "data CRC", "CMD23", "high speed", "class"):
            self.assertIn("UNKNOWN: PSN %s %s:" % (NEW_PSN, column), out)
        self.assertNotIn("UNKNOWN: PSN %s CMD12 garbled:" % NEW_PSN, out)
        # and the file's header says which columns are not read from a transcript line, and never that every one is
        header = " ".join(l[2:] for l in rows.split("\n\n", 1)[0].splitlines())
        self.assertNotIn("Every value is read from the transcript line cited beside it", header)
        self.assertIn("Two columns are never read from the transcript: CMD12 garbled is the specification's NO", header)
        # and the class a counterfeit flag sets, and the no_cmd6 high speed, are named as values no line gives
        self.assertIn("class from the OCR and CSD (CLASS_UNKNOWN for a card flagged counterfeit, whatever they state)", header)
        self.assertIn("NO for a card catalog_expect.json flags no_cmd6, with no line", header)
        self.assertIn("never format is catalog_expect.json's and the floor's", header)
        self.assertIn("the key (bytes 0-14) and byte 15", header)

    def one_column(self, column_index, text, expect=None, **kw):
        """Build a row from text and return the symbol in one column (0 command CRC .. 5 CMD12 garbled, 6 never format), with
        stdout."""
        if expect is not None:
            self.write_expect(**expect)
        rc, out, err = self.run_rows(self.write("one.log", text), **kw)
        self.assertEqual(rc, 0, (out, err))
        line = [l for l in open(self.out).read().splitlines() if l.lstrip().startswith("BYTE    EXPECT_") or "BYTE    DATA" in l][-1]
        return [s.strip() for s in line.split("BYTE", 1)[1].split(",")][column_index], out

    def test_command_crc_is_unknown_without_evidence_and_never_defaulted_to_yes(self):
        symbol, out = self.one_column(0, new_card_census(caps=0, warnings=0))
        self.assertEqual(symbol, "EXPECT_UNKNOWN")
        self.assertIn("UNKNOWN: PSN %s command CRC" % NEW_PSN, out)
        self.assertEqual(self.one_column(0, new_card_census(caps=8))[0], "EXPECT_YES")
        self.assertEqual(self.one_column(0, new_card_census(caps=0, warnings=0x10))[0], "EXPECT_YES")   # NO is flagged, the specification's YES stays
        self.assertIn("DISAGREES: PSN %s command CRC" % NEW_PSN, self.one_column(0, new_card_census(caps=0, warnings=0x10))[1])

    def test_a_dummy_crc_card_with_no_capability_row_is_unknown(self):
        text = "\n".join(l for l in new_card_census().splitlines() if "op=capability" not in l) + "\n"
        symbol, out = self.one_column(1, text, expect={NEW_PSN: {"dummy_crc": True}})
        self.assertEqual(symbol, "EXPECT_UNKNOWN")
        self.assertIn("UNKNOWN: PSN %s data CRC" % NEW_PSN, out)

    def test_class_is_unknown_while_the_ocr_power_up_bit_is_clear(self):
        text = new_card_census().replace("REG-OCR: $C0 $FF $80 $00", "REG-OCR: $40 $FF $80 $00")
        symbol, out = self.one_column(4, text)
        self.assertEqual(symbol, "CLASS_UNKNOWN")
        self.assertIn("power-up bit", out)
        self.assertEqual(self.one_column(4, new_card_census())[0], "CLASS_SDXC")

    def test_a_cmd6_status_that_is_not_an_answer_leaves_high_speed_unknown(self):
        good = cmd6_status(True)
        broken = {
            "all zero": [0] * 64,
            "all $FF": [0xFF] * 64,
            "all one repeated byte": [0x5A] * 64,
            "function 0 not listed": dict_with(good, {12: 0x80, 13: 0x02}),
            "selection $F": dict_with(good, {16: 0x0F}),
            "version and current both 0": dict_with(good, {0: 0, 1: 0, 17: 0}),
        }
        for what, status in broken.items():
            text = new_card_census(cmd6=None)
            lo = "  REG-CMD6-LO: " + " ".join("$%02X" % x for x in status[:32])
            hi = "  REG-CMD6-HI: " + " ".join("$%02X" % x for x in status[32:])
            text = text.replace("  REG-OCR:", lo + "\n  REG-CMD6-HI-PLACE\n  REG-OCR:").replace("  REG-CMD6-HI-PLACE", hi)
            symbol, out = self.one_column(3, text)
            self.assertEqual(symbol, "EXPECT_UNKNOWN", what)
            self.assertIn("not an answer", out, what)
        self.assertEqual(self.one_column(3, new_card_census())[0], "EXPECT_YES")

    def test_cmd12_garbled_is_the_specifications_no_with_its_source(self):
        # every candidate row states the specification's answer, with its citation; no census line can say otherwise
        symbol, _ = self.one_column(5, new_card_census())
        self.assertEqual(symbol, "EXPECT_NO")
        self.assertIn("CMD12 garbled  EXPECT_NO: the specification: Table 7-3", open(self.out).read())
        self.assertEqual(CG.ROW_COLUMNS[-2:], ("CMD12 garbled", "never format"))

    def test_may_format_needs_the_entrys_identify_block_to_equal_the_transcripts_cid(self):
        base_identity = {"mid": 0x12, "pnm": "ASTC", "prv": "2.0", "mdt": "2023/6", "cid": cid_with_psn(NEW_PSN)}
        self.assertEqual(self.one_column(6, new_card_census())[0], "MAY_FORMAT")
        faults = {
            "another MID": dict(base_identity, mid=0xAD),
            "another PNM": dict(base_identity, pnm="ASTD"),
            "another PRV": dict(base_identity, prv="2.1"),
            "another MDT": dict(base_identity, mdt="2023/7"),
            "another CID byte": dict(base_identity, cid=cid_with_psn(NEW_PSN).replace("$43", "$44", 1)),
            "the same PSN under another CID": dict(base_identity, cid=cid_with_psn(NEW_PSN, IDENTIFY_OTHER_CID)),
            "no cid": {k: v for k, v in base_identity.items() if k != "cid"},
            "no mid": {k: v for k, v in base_identity.items() if k != "mid"},
            "no mdt": {k: v for k, v in base_identity.items() if k != "mdt"},
            "a short cid": dict(base_identity, cid=" ".join(cid_with_psn(NEW_PSN).split()[:15])),
        }
        for what, identity in faults.items():
            with open(self.expect, "w") as handle:
                json.dump({"cards": {NEW_PSN: {"name": "fx", "scope": "full", "flags": {}, "identify": identity}}}, handle)
            rc, out, err = self.run_rows(self.write("f.log", new_card_census()))
            self.assertEqual(rc, 0, (what, out, err))
            self.assertIn("CLASS_SDXC, EXPECT_NO, NEVER_FORMAT", open(self.out).read(), what)
            self.assertIn("UNKNOWN: PSN %s never format" % NEW_PSN, out, what)
            os.remove(self.out)
        # a scope-full entry with no identify block at all
        with open(self.expect, "w") as handle:
            json.dump({"cards": {NEW_PSN: {"name": "fx", "scope": "full", "flags": {}}}}, handle)
        rc, out, _ = self.run_rows(self.write("g.log", new_card_census()))
        self.assertEqual(rc, 0)
        self.assertIn("NEVER_FORMAT", open(self.out).read())

    def test_the_remaining_card_row_refusals_each_alone(self):
        base = new_card_census()
        cid = cid_with_psn(NEW_PSN)
        raw = CG.reg_bytes(cid)
        caps_line = [l for l in base.splitlines() if "op=capability" in l][0]
        other_status = cmd6_status(False)
        end_zero = cid[:-3] + "$%02X" % (raw[15] & 0xFE)
        cases = {
            "two different capability rows": (base + caps_line.replace("caps=8", "caps=10") + "\n", "two different capability rows"),
            "two different REG-OCR lines": (base + "REG-OCR: $80 $FF $80 $00\n", "two different REG-OCR"),
            "two different REG-CSD lines": (base + "REG-CSD: " + CLOUDISK["CSD"] + "\n", "two different REG-CSD"),
            "two different CMD6 lines": (base + "REG-CMD6-LO: " + " ".join("$%02X" % x for x in other_status[:32]) + "\n",
                                         "two different REG-CMD6"),
            "hs_ok out of range": (base.replace("hs_ok=1", "hs_ok=2"), "outside 0..1"),
            "hs_active out of range": (base.replace("hs_active=1", "hs_active=2"), "outside 0..1"),
            "hs_asked not a number": (base.replace("hs_asked=1", "hs_asked=q"), "not a decimal number"),
            "a CSD that fails its CRC-7": (base.replace(VIOLET["CSD"], VIOLET["CSD"][:-3] + "$A3"), "fails its own CRC-7"),
            "a CID whose end bit is clear": (base.replace(cid, end_zero), "end bit"),
            "a CATALOG-CARD psn of 4 digits": (base.replace("psn=$00000F99", "psn=$0F99"), "is not 8 hex digits"),
        }
        for what, (text, phrase) in cases.items():
            self.assertIn(phrase, self.refused(self.write("r.log", text)), what)

    LERDISK_CID = "$05 $00 $0C $61 $73 $64 $66 $67 $22 $00 $00 $01 $F4 $01 $9C $00"

    def counterfeit_census(self, cid):
        return self.write("lerdisk.log", census_text(psn="$000001F4").replace(VIOLET["CID"], cid))

    def test_a_counterfeit_cid_equal_to_a_table_row_gives_a_row_that_says_so(self):
        expect = CG.load_expect(os.path.join(HERE, "catalog_expect.json"))
        row = CG.card_row(self.counterfeit_census(self.LERDISK_CID), expect)
        self.assertEqual(row["key"], tuple(CG.reg_bytes(self.LERDISK_CID)))
        self.assertIn("the stored CRC-7 is invalid", row["stored_crc"])
        self.assertIn("matched by its exact stored 16 bytes", row["stored_crc"])
        self.assertIn("its CRC-7 and end bit would be $49", row["stored_crc"])
        text = CG.cards_rows_text([row], len(CG.parse_cards_table(CARDS_TABLE)))
        self.assertIn("CID CRC-7 ... the stored CRC-7 is invalid", text)
        valid = CG.card_row(self.write("n.log", new_card_census()), expect)
        self.assertIsNone(valid["stored_crc"])

    def test_a_counterfeit_cid_that_differs_from_every_table_row_is_still_refused(self):
        expect = CG.load_expect(os.path.join(HERE, "catalog_expect.json"))
        for what, cid in (("byte 14", self.LERDISK_CID.replace("$01 $9C $00", "$01 $9D $00")),
                          ("byte 15", self.LERDISK_CID[:-3] + "$01"),
                          ("the serial number", self.LERDISK_CID.replace("$01 $F4", "$01 $F5"))):
            with self.assertRaises(CG.CardRowsRefused, msg=what) as caught:
                CG.card_row(self.counterfeit_census(cid), expect)
            self.assertIn("fails its own CRC-7", str(caught.exception), what)

    def test_a_scope_less_entry_is_refused(self):
        with open(self.expect, "w") as handle:
            json.dump({"cards": {NEW_PSN: {"name": "fx", "flags": {}}}}, handle)
        self.assertIn("has no scope", self.refused(self.write("s.log", new_card_census())))

    def test_the_never_format_floor_holds_with_an_expect_that_lacks_the_psn(self):
        with open(self.expect, "w") as handle:
            json.dump({"cards": {}}, handle)                  # no entry for 00000E2F anywhere
        census = self.write("e2f.log", new_card_census(psn="00000E2F"))
        row = CG.card_row(census, CG.load_expect(self.expect))
        self.assertEqual(row["answers"]["never format"], "NEVER_FORMAT")
        self.assertIn("never-format flag or floor for PSN 00000E2F", row["cite"]["never format"])
        # the real table already holds that card as NEVER_FORMAT, so the command keeps it and writes nothing
        rc, out, err = self.run_rows(census)
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("KEPT: PSN 00000E2F", out)
        # and with an entry that says scope full, no flag and an identify block equal to the CID, the floor still wins
        data = {"cards": {"00000E2F": {"name": "e2f", "scope": "full", "flags": {}, "identify": {
            "mid": 0x12, "pnm": "ASTC", "prv": "2.0", "mdt": "2023/6", "cid": cid_with_psn("00000E2F")}}}}
        row = CG.card_row(census, data)
        self.assertEqual(row["answers"]["never format"], "NEVER_FORMAT")
        self.assertIn("floor", row["cite"]["never format"])
        # a floor the expectation file itself carries
        data = {"cards": {}, "never_format_floor": [NEW_PSN]}
        self.assertEqual(CG.card_row(self.write("f99.log", new_card_census()), data)["answers"]["never format"], "NEVER_FORMAT")

    def record_cold(self, folder, name="01-identify-cold.log", exit_code="0"):
        """The steps.tsv a seating carries, naming its step 1 transcript: cards-rows reads a cold identify only from it."""
        with open(os.path.join(folder, "steps.tsv"), "w") as handle:
            handle.write("step\tname\tstatus\trun_test_exit\tseconds\tclock_hz\tlog\tstart_utc\tnote\n"
                         "1\tcold identify\tran\t%s\t1\t300000000\t%s\tt\t\n" % (exit_code, name))

    def test_a_cold_identify_of_another_card_is_not_read(self):
        folder = os.path.join(self.tmp, "othercold")
        os.makedirs(folder)
        census = os.path.join(folder, "04-census.log")
        with open(census, "w") as handle:
            handle.write(new_card_census(caps=0))
        with open(os.path.join(folder, "01-identify-cold.log"), "w") as handle:       # the violet card's cold log, not this card's
            handle.write(identify_text().replace("command-CRC ENFORCES", "command-CRC IGNORES-cmd59").replace("verdict=ENFORCES", "verdict=IGNORES-cmd59"))
        self.record_cold(folder)
        rc, out, err = self.run_rows(census)
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("UNKNOWN: PSN %s cold identify" % NEW_PSN, out)
        self.assertIn("EXPECT_UNKNOWN, DATA_CRC_REAL", open(self.out).read())       # its IGNORES verdict was not taken for this card

    def test_an_unverified_switch_is_still_cross_checked_against_the_cmd6_status(self):
        expect = CG.load_expect(self.expect)
        # the census says it switched over no verify sector that tells a dead link from data, and CMD6 says not supported
        row = CG.card_row(self.write("u.log", new_card_census(distinct=None, cmd6="unsupported")), expect)
        self.assertTrue(any("not supported and the census says the card switched (unverified)" in d for d in row["disagree"]),
                        row["disagree"])
        # CMD6 says supported: the note says the switch was not verified, never that the negotiation failed
        row = CG.card_row(self.write("v.log", new_card_census(distinct=None, cmd6="supported")), expect)
        self.assertTrue(any("switched without verifying it" in d for d in row["disagree"]), row["disagree"])
        self.assertFalse(any("negotiation failed" in d for d in row["disagree"]), row["disagree"])
        self.assertEqual(CG.card_row(self.write("w.log", new_card_census()), expect)["disagree"], [])

    def test_a_census_that_claims_a_switch_and_contradicts_itself_is_cross_checked(self):
        # hs_ok=1 with a non-zero hs_err is the vocabulary's disagree, and still a census that says the card switched
        expect = CG.load_expect(self.expect)
        row = CG.card_row(self.write("x.log", new_card_census(hs_err=-7, cmd6="unsupported")), expect)
        self.assertTrue(any("not supported and the census says the card switched (disagree)" in d for d in row["disagree"]),
                        row["disagree"])
        row = CG.card_row(self.write("y.log", new_card_census(hs_err=-7, cmd6="supported")), expect)
        self.assertTrue(any("the census's capability row contradicts itself (disagree" in d for d in row["disagree"]),
                        row["disagree"])
        self.assertFalse(any("negotiation failed" in d for d in row["disagree"]), row["disagree"])
        # hs_active=1 with hs_ok=0 says the driver holds the card in high speed: a switch the CMD6 status contradicts too
        row = CG.card_row(self.write("z.log", new_card_census(hs_ok=0, hs_err=0, active=1, cmd6="unsupported")), expect)
        self.assertTrue(any("not supported and the census says the card switched (disagree)" in d for d in row["disagree"]),
                        row["disagree"])
        # a row that says no switch at all, against a CMD6 status that says not supported, agrees
        row = CG.card_row(self.write("n.log", new_card_census(hs_ok=0, hs_err=0, active=0, cmd6="unsupported")), expect)
        self.assertEqual(row["disagree"], [])

    def test_a_census_with_no_valid_scr_or_not_asked_is_named_so_against_a_supported_cmd6_status(self):
        expect = CG.load_expect(self.expect)
        # an invalid SCR whose SD_SPEC field is 2 (widths $4): the census asks such a card for its CMD6 status, as it does
        # not ask a card whose SCR reads all zero, so this is the transcript that reaches the branch
        invalid = new_card_census(hs_ok=0, hs_err=0, active=0, cmd6="supported").replace(VIOLET["SCR"], "$02 $C4 $84 $83 $00 $00 $00 $00")
        row = CG.card_row(self.write("u.log", invalid), expect)
        self.assertTrue(any("the census holds no valid SCR, so whether the driver asked the card is not shown (unknown)" in d
                            for d in row["disagree"]), row["disagree"])
        row = CG.card_row(self.write("a.log", new_card_census(hs_ok=0, hs_err=0, active=0, asked=0, cmd6="supported")), expect)
        self.assertTrue(any("supported and the census says not-asked" in d for d in row["disagree"]), row["disagree"])
        for row in (CG.card_row(self.write("u2.log", invalid), expect), row):
            self.assertFalse(any("negotiation failed" in d for d in row["disagree"]), row["disagree"])

    def test_high_speed_needs_the_cards_own_cmd6_status_bytes(self):
        rc, out, err = self.run_rows(self.write("c.log", new_card_census(cmd6=None)))     # the census says it switched; the card's bytes are absent
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("EXPECT_YES, DATA_CRC_REAL, EXPECT_NO, EXPECT_UNKNOWN, CLASS_SDXC", open(self.out).read())
        self.assertIn("UNKNOWN: PSN %s high speed: no REG-CMD6-LO / REG-CMD6-HI" % NEW_PSN, out)
        rc, out, err = self.run_rows(self.write("d.log", new_card_census(cmd6="unsupported")))   # bytes say no; the driver's census says it switched
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("EXPECT_YES, DATA_CRC_REAL, EXPECT_NO, EXPECT_NO, CLASS_SDXC", open(self.out).read())
        self.assertIn("DISAGREES: PSN %s high speed: the CMD6 status says High-Speed is not supported" % NEW_PSN, out)

    def test_decode_cmd6_status_reads_function_group_1_support_bits(self):
        self.assertTrue(CG.decode_cmd6_status(cmd6_status(True))["high_speed_supported"])
        self.assertFalse(CG.decode_cmd6_status(cmd6_status(False))["high_speed_supported"])
        status = [0] * 64
        status[11], status[14], status[16] = 0xFF, 0xFF, 0x1F           # bytes beside bits 415:400, and the selection nibble
        decoded = CG.decode_cmd6_status(status)
        self.assertEqual(decoded["group1_support"], 0)
        self.assertEqual(decoded["group1_selected"], 0x0F)
        with self.assertRaises(CG.CardRowsRefused):
            CG.decode_cmd6_status([0] * 63)
        self.assertIsNone(CG.decode_cmd6_status(cmd6_status(True))["invalid"])
        for status in ([0] * 64, [0xFF] * 64, [0x33] * 64, status):
            self.assertIsNotNone(CG.decode_cmd6_status(status)["invalid"])
        self.assertEqual(CG.decode_cmd6_status(cmd6_status(True))["max_current"], 0x0140)
        self.assertEqual(CG.decode_cmd6_status(cmd6_status(True))["version"], 1)

    def test_a_decliners_in_spec_check_answer_is_an_answer(self):
        # 4.3.10.2: a check of a function the card does not support answers $F for it, and a maximum current of 0
        for version in (0, 1):
            declined = cmd6_status_declined(version)
            decoded = CG.decode_cmd6_status(declined)
            self.assertIsNone(decoded["invalid"], version)
            self.assertFalse(decoded["high_speed_supported"])
            self.assertEqual(decoded["group1_selected"], 0x0F)
        # $F from a card whose support bits list High-Speed contradicts itself, and stays not an answer
        self.assertIsNotNone(CG.decode_cmd6_status(dict_with(cmd6_status(True), {16: 0x0F}))["invalid"])
        # a selection that is not $F with a version and a maximum current both 0 stays not an answer
        self.assertIsNotNone(CG.decode_cmd6_status(dict_with(cmd6_status(True), {0: 0, 1: 0, 17: 0}))["invalid"])

    def test_cards_rows_reads_a_decliners_in_spec_block_as_no_and_a_supporting_card_as_before(self):
        expect = CG.load_expect(self.expect)
        lo = " ".join("$%02X" % x for x in cmd6_status_declined(0)[:32])
        text = re.sub(r"REG-CMD6-LO: [^\n]*", "REG-CMD6-LO: " + lo, new_card_census(hs_ok=0, hs_err=0, active=0, cmd6="unsupported"))
        row = CG.card_row(self.write("dec.log", text), expect)
        self.assertEqual(row["answers"]["high speed"], "EXPECT_NO")
        self.assertFalse(any("high speed" in u for u in row["unknown"]), row["unknown"])
        self.assertEqual(row["disagree"], [])
        row = CG.card_row(self.write("sup.log", new_card_census()), expect)
        self.assertEqual(row["answers"]["high speed"], "EXPECT_YES")
        self.assertIn("function group 1 support bits $8003, High-Speed (bit 1) set", row["cite"]["high speed"])

    def test_no_cmd6_flag_gives_no_without_status_bytes(self):
        self.write_expect(**{NEW_PSN: {"no_cmd6": True}})
        rc, out, err = self.run_rows(self.write("c.log", new_card_census(cmd6=None)))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("EXPECT_YES, DATA_CRC_REAL, EXPECT_NO, EXPECT_NO, CLASS_SDXC", open(self.out).read())
        self.assertIn("no_cmd6 flag", open(self.out).read())

    def test_counterfeit_flag_leaves_the_class_and_cmd12_garbled_unknown(self):
        self.write_expect(**{"00000F94": {"counterfeit": True}})
        rc, out, err = self.run_rows(self.write("c.log", new_card_census(psn="00000F94")))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("EXPECT_YES, DATA_CRC_REAL, EXPECT_NO, EXPECT_YES, CLASS_UNKNOWN, EXPECT_UNKNOWN, MAY_FORMAT", open(self.out).read())
        self.assertIn("UNKNOWN: PSN 00000F94 class: catalog_expect.json flags the card counterfeit", out)
        self.assertIn("UNKNOWN: PSN 00000F94 CMD12 garbled: catalog_expect.json flags the card counterfeit", out)

    def test_a_counterfeits_census_is_not_refused_for_its_cmd12_column(self):
        # The table holds the three counterfeits UNKNOWN in the CMD12 column, so the row builder answers UNKNOWN for a card
        # catalog_expect.json flags counterfeit, and a census of one is never refused for that column.
        expect = CG.load_expect(os.path.join(HERE, "catalog_expect.json"))
        self.assertTrue(expect["cards"]["000001F4"]["flags"]["counterfeit"])
        table = {tuple(cid): answers for cid, answers, _ in CG.parse_cards_table(CARDS_TABLE)}
        self.assertEqual(table[tuple(CG.reg_bytes(self.LERDISK_CID))]["CMD12 garbled"], "EXPECT_UNKNOWN")
        # a census that states no capability and no CMD6 status: every column the row holds UNKNOWN is unread, so the
        # columns it states are CMD12 garbled (UNKNOWN here) and never format, and the card is KEPT
        quiet = self.write("lerdisk-quiet.log", census_text(psn="$000001F4", cmd6=None, omit=("CATALOG-ROW: instr=census op=capability",))
                           .replace(VIOLET["CID"], self.LERDISK_CID))
        row = CG.card_row(quiet, expect)
        self.assertEqual(row["answers"]["CMD12 garbled"], "EXPECT_UNKNOWN")
        self.assertIn("flags the card counterfeit", row["cite"]["CMD12 garbled"])
        result = CG.build_rows([(quiet, None)], expect, CARDS_TABLE, strict=False)
        self.assertEqual(result["refused"], [])
        self.assertEqual([r["psn"] for r in result["kept"]], ["000001F4"])
        self.assertEqual(result["new"], [])
        # a census that states its capabilities and its CMD6 status is KEPT as well: the row's UNKNOWN columns record
        # nothing, so a value stated against them is no difference (generate counts no refusal, so --write is not refused
        # for it), and the KEPT note names each such column with the value the census states
        full = self.counterfeit_census(self.LERDISK_CID)
        self.assertIn("REG-CMD6-LO", open(full).read())
        self.assertIn("op=capability", open(full).read())
        result = CG.build_rows([(full, None)], expect, CARDS_TABLE, strict=False)
        self.assertEqual(result["refused"], [], result["refused"])
        self.assertEqual([r["psn"] for r in result["kept"]], ["000001F4"])
        note = CG.kept_text(result["kept"][0])
        self.assertIn("it holds UNKNOWN (not recorded) in command CRC (census EXPECT_YES)", note)
        self.assertIn("high speed (census EXPECT_YES)", note)
        self.assertNotIn("CMD12 garbled", note)
        CG.build_rows([(full, None)], expect, CARDS_TABLE, strict=True)        # cards-rows: no refusal raised
        # a value the table does record still refuses when the census states another: never format is MAY_FORMAT there
        never = dict(expect, cards=dict(expect["cards"], **{"000001F4": dict(expect["cards"]["000001F4"], scope="retired")}))
        result = CG.build_rows([(full, None)], never, CARDS_TABLE, strict=False)
        self.assertEqual(len(result["refused"]), 1, result)
        self.assertIn("never format: table MAY_FORMAT", result["refused"][0][1])
        # a card not flagged counterfeit still gets the specification's NO, with its source
        valid = CG.card_row(self.write("n.log", new_card_census()), expect)
        self.assertEqual(valid["answers"]["CMD12 garbled"], "EXPECT_NO")
        self.assertIn("Table 7-3", valid["cite"]["CMD12 garbled"])

    def test_a_scope_that_is_not_full_is_never_format(self):
        rc, out, err = self.run_rows(self.write("c.log", new_card_census(psn="00000F96")))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("CLASS_SDXC, EXPECT_NO, NEVER_FORMAT", open(self.out).read())
        self.assertIn("scope retired", open(self.out).read())

    def test_a_transcript_with_command_crc_proved_and_refused_is_refused(self):
        # caps $08 (CC_CRC_SUPPORTED) beside warnings $10 (CW_NO_CMD_CRC): both cannot be true
        self.assertIn("CW_NO_CMD_CRC", self.refused(self.write("c.log", new_card_census(caps=8, warnings=0x10))))

    def test_a_command_crc_the_transcript_contradicts_keeps_the_specification_and_is_flagged(self):
        text = new_card_census(caps=0)
        folder = os.path.join(self.tmp, "ignores")
        os.makedirs(folder)
        with open(os.path.join(folder, "01-identify-cold.log"), "w") as handle:
            handle.write(identify_text(NEW_PSN, cid=cid_with_psn(NEW_PSN)).replace("command-CRC ENFORCES", "command-CRC IGNORES-cmd59").replace("verdict=ENFORCES", "verdict=IGNORES-cmd59"))
        with open(os.path.join(folder, "04-census.log"), "w") as handle:
            handle.write(text)
        self.record_cold(folder)
        rc, out, err = self.run_rows(os.path.join(folder, "04-census.log"))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("EXPECT_YES, DATA_CRC_REAL, EXPECT_NO, EXPECT_YES, CLASS_SDXC", open(self.out).read())        # the specification's YES stays
        self.assertIn("DISAGREES: PSN %s command CRC: the specification says YES and the transcript says NO" % NEW_PSN, out)

    def test_two_command_crc_sources_that_disagree_are_flagged_and_neither_wins(self):
        # the census proved the card checks command CRC (caps $08); the cold identify says it ignores CMD59
        folder = os.path.join(self.tmp, "conflict")
        os.makedirs(folder)
        with open(os.path.join(folder, "01-identify-cold.log"), "w") as handle:
            handle.write(identify_text(NEW_PSN, cid=cid_with_psn(NEW_PSN)).replace("command-CRC ENFORCES", "command-CRC IGNORES-cmd59").replace("verdict=ENFORCES", "verdict=IGNORES-cmd59"))
        with open(os.path.join(folder, "04-census.log"), "w") as handle:
            handle.write(new_card_census(caps=8))
        self.record_cold(folder)
        rc, out, err = self.run_rows(os.path.join(folder, "04-census.log"))
        self.assertEqual(rc, 0, (out, err))
        text = open(self.out).read()
        self.assertIn("EXPECT_YES, DATA_CRC_REAL", text)                       # the specification's value stays
        self.assertIn("DISAGREES: PSN %s command CRC: the transcripts' own sources disagree" % NEW_PSN, out)
        self.assertNotIn("agrees:", text.split("command CRC")[1].split("\n")[0])
        self.assertIn("caps=$08, $08 set", text)
        self.assertIn("IGNORES-cmd59", text)

    def test_cards_rows_reads_the_cold_identify_beside_the_census_as_the_generator_does(self):
        folder = os.path.join(self.tmp, "withcold")
        os.makedirs(folder)
        census = os.path.join(folder, "04-census.log")
        with open(census, "w") as handle:
            handle.write(new_card_census(caps=0))                 # caps $08 clear: only the cold identify's verdict can speak
        rc, out, err = self.run_rows(census)
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("the transcript has no caps $08, probe verdict or CW_NO_CMD_CRC", open(self.out).read())
        with open(os.path.join(folder, "01-identify-cold.log"), "w") as handle:
            handle.write(identify_text(NEW_PSN, cid=cid_with_psn(NEW_PSN)))
        # a 01-*.log no steps.tsv records is not this seating's step 1, and is not read
        rc, out, err = self.run_rows(census)
        self.assertEqual(rc, 0, (out, err))
        self.assertNotIn("command-CRC verdict ENFORCES", open(self.out).read())
        self.record_cold(folder)
        rc, out, err = self.run_rows(census)
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("command-CRC verdict ENFORCES", open(self.out).read())
        # a recorded step 1 that hung, or whose instrument did not say ok, gives no verdict
        for what, text in (("hung", identify_text(NEW_PSN, cid=cid_with_psn(NEW_PSN)).replace("END_SESSION", "[SYSTEM] Timeout expired")),
                           ("no instrument ok", identify_text(NEW_PSN, cid=cid_with_psn(NEW_PSN), instrument="no verdict"))):
            with open(os.path.join(folder, "01-identify-cold.log"), "w") as handle:
                handle.write(text)
            rc, out, err = self.run_rows(census)
            self.assertEqual(rc, 0, (what, out, err))
            self.assertNotIn("command-CRC verdict ENFORCES", open(self.out).read(), what)
            self.assertIn("UNKNOWN: PSN %s cold identify" % NEW_PSN, out, what)

    def test_a_census_that_did_not_end_cleanly_gives_no_row(self):
        # transcript_unfit() holds the direct command to what generate requires of a census
        base = new_card_census()
        cases = {
            "no instrument ok": (new_card_census(instrument="no verdict"), "instrument absent"),
            "no END_SESSION": (new_card_census(end=False), "END_SESSION"),
            "a hang": (new_card_census(end=False) + "[SYSTEM] Timeout expired\n", "hung"),
            "a refused card": (base.replace("instrument ok", "CARD-REFUSED: reason=near-miss\ninstrument ok"), "CARD-REFUSED"),
            "a NOINIT line": (base.replace("instrument ok", "CENSUS-NOINIT: status=-8 probe=stale\ninstrument ok"), "NOINIT"),
            "two clock lines": (base.replace("CLOCK: 320000000", "CLOCK: 320000000\n[2026-11-20T10:00:00.000] Cog0  CLOCK: 300000000"),
                                "two different CLOCK lines"),
        }
        for what, (text, phrase) in cases.items():
            self.assertIn(phrase, self.refused(self.write("u.log", text)), what)

    def test_a_card_the_expectation_table_does_not_know_is_held_from_formatting(self):
        rc, out, err = self.run_rows(self.write("c.log", new_card_census(psn="00000F97")))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("CLASS_SDXC, EXPECT_NO, NEVER_FORMAT", open(self.out).read())
        self.assertIn("UNKNOWN: PSN 00000F97 never format", out)

    def test_a_dummy_crc_card_and_a_declining_card_are_read_from_their_rows(self):
        # warnings $04 with no dummy_crc flag for the card: the specification's REAL stays, and the difference is flagged
        rc, out, err = self.run_rows(self.write("c.log", new_card_census(hs_ok=0, hs_err=0, active=0, warnings=4, caps=10)))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("BYTE    EXPECT_YES, DATA_CRC_REAL, EXPECT_YES, EXPECT_NO, CLASS_SDXC, EXPECT_NO, MAY_FORMAT", open(self.out).read())
        self.assertIn("DISAGREES: PSN %s data CRC: the transcript shows CW_NO_DATA_CRC but catalog_expect.json has no dummy_crc flag" % NEW_PSN, out)
        # the flag and the transcript together list the dummy; caps $0A: command CRC yes, CMD23 yes; the CMD6 status says no high speed
        self.write_expect(**{NEW_PSN: {"dummy_crc": True}})
        rc, out, err = self.run_rows(self.write("d.log", new_card_census(hs_ok=0, hs_err=0, active=0, warnings=4, caps=10)))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("BYTE    EXPECT_YES, DATA_CRC_DUMMY, EXPECT_YES, EXPECT_NO, CLASS_SDXC, EXPECT_NO, MAY_FORMAT", open(self.out).read())
        self.assertIn("DISAGREES: PSN %s data CRC: a recorded dummy-CRC card" % NEW_PSN, out)
        # the flag alone, over a transcript whose warnings are clear, is flagged and the row stays REAL
        rc, out, err = self.run_rows(self.write("e.log", new_card_census()))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("DATA_CRC_REAL", open(self.out).read())
        self.assertIn("catalog_expect.json flags dummy_crc but this transcript shows CW_NO_DATA_CRC clear", out)

    def test_a_failed_negotiation_is_unknown_not_no(self):
        # without the card's own status bytes the driver's failed negotiation says nothing about the card
        rc, out, err = self.run_rows(self.write("c.log", new_card_census(hs_ok=0, hs_err=-7, active=0, trace="verify_failed", cmd6=None)))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("EXPECT_NO, EXPECT_UNKNOWN, CLASS_SDXC", open(self.out).read())
        self.assertIn("UNKNOWN: PSN %s high speed" % NEW_PSN, out)
        # with them it is the card's answer, and the failed negotiation is flagged against it
        rc, out, err = self.run_rows(self.write("d.log", new_card_census(hs_ok=0, hs_err=-7, active=0, trace="verify_failed", cmd6="supported")))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("EXPECT_NO, EXPECT_YES, CLASS_SDXC", open(self.out).read())
        self.assertIn("the census negotiation failed", out)

    def test_refuses_a_transcript_with_no_cid(self):
        text = "\n".join(l for l in new_card_census().splitlines() if "REG-CID" not in l) + "\n"
        self.assertIn("no REG-CID", self.refused(self.write("nocid.log", text)))

    def test_refuses_an_empty_and_a_cid_less_identify(self):
        self.assertIn("no REG-CID", self.refused(self.write("empty.log", "")))
        # an identify carries the CID now, but a row is built from the census's registers and rows
        self.assertIn("an identify's transcript", self.refused(self.write("ident.log", identify_text())))
        # and an identify whose CID read failed carries none
        self.assertIn("no REG-CID", self.refused(self.write("ident2.log", identify_text(cid_status=-7))))

    def test_refuses_two_different_cids_in_one_transcript(self):
        text = new_card_census()
        other = cid_with_psn("00000F98")
        text = text.replace("REG-OCR:", "REG-CID: %s\n[2026-11-20T10:00:00.000] Cog0  REG-OCR:" % other, 1)
        out = self.refused(self.write("two.log", text))
        self.assertIn("two different CIDs", out)

    def test_refuses_a_cid_the_catalog_card_line_contradicts(self):
        text = census_text(psn="$00000F98").replace(VIOLET["CID"], cid_with_psn("00000F99"))
        self.assertIn("two cards", self.refused(self.write("mix.log", text)))

    def test_refuses_malformed_fields(self):
        base = new_card_census()
        cid = cid_with_psn(NEW_PSN)
        bad_cid = base.replace(cid, cid.replace("$41", "$4", 1))
        self.assertIn("malformed byte", self.refused(self.write("a.log", bad_cid)))
        short = base.replace(cid, " ".join(cid.split()[:15]))
        self.assertIn("15 bytes", self.refused(self.write("b.log", short)))
        flipped = base.replace(cid, cid.replace("$41", "$42", 1))
        self.assertIn("CRC-7", self.refused(self.write("c.log", flipped)))
        self.assertIn("is not a decimal number", self.refused(self.write("d.log", base.replace("warnings=0", "warnings=zz"))))
        self.assertIn("outside 0..255", self.refused(self.write("e.log", base.replace("caps=8", "caps=300"))))
        self.assertIn("malformed byte", self.refused(self.write("f.log", base.replace("REG-OCR: $C0", "REG-OCR: $CQ"))))
        self.assertIn("*-TRUNCATED", self.refused(self.write("g.log", base + "CENSUS-TRUNCATED: x\n")))
        self.assertIn("instrument reports", self.refused(self.write("h.log", new_card_census(instrument="instrument BROKEN: x"))))
        garbled = base.replace("hs_ok=1", "hs_ok=x")
        self.assertIn("not a decimal number", self.refused(self.write("i.log", garbled)))

    def test_refuses_two_transcripts_of_one_card_that_disagree(self):
        a = self.write("a.log", new_card_census())
        b = self.write("b.log", new_card_census(caps=10))
        out = self.refused(a, b)
        self.assertIn("different rows", out)
        self.assertIn("CMD23", out)

    def test_one_bad_transcript_among_good_ones_writes_nothing(self):
        good = self.write("good.log", new_card_census())
        bad = self.write("bad.log", "\n".join(l for l in new_card_census("00000F98").splitlines() if "REG-CID" not in l) + "\n")
        self.refused(good, bad)

    def test_two_cards_make_two_rows(self):
        a = self.write("a.log", new_card_census())
        b = self.write("b.log", new_card_census("00000F98"))
        rc, out, err = self.run_rows(a, b)
        self.assertEqual(rc, 0, (out, err))
        text = open(self.out).read()
        self.assertEqual(text.count("                BYTE    $12"), 2)
        self.assertIn("(%d rows after these are added)" % (len(CG.parse_cards_table(CARDS_TABLE)) + 2), text)
        self.assertIn("CLASS_SDXC, EXPECT_NO, NEVER_FORMAT", text)             # 00000F98 carries the never-format flag in the fixture table

    def table_with(self, answers_line):
        """A scratch copy of the real table whose first record carries answers_line."""
        text = open(CARDS_TABLE).read()
        old = "                BYTE    EXPECT_YES, DATA_CRC_REAL, EXPECT_NO, EXPECT_YES, CLASS_SDXC, EXPECT_NO, MAY_FORMAT\n"
        self.assertIn(old, text)
        path = os.path.join(self.tmp, "table.spin2")
        with open(path, "w") as handle:
            handle.write(text.replace(old, "                BYTE    " + answers_line + "\n", 1))
        return path

    def test_a_cid_already_in_the_table_with_the_same_values_writes_nothing(self):
        # the first table entry is the violet card: its census, with the values the table holds, is identical
        rc, out, err = self.run_rows(self.write("v.log", census_text()))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("KEPT: PSN 00000F14", out)
        self.assertFalse(os.path.exists(self.out))

    def test_a_cid_already_in_the_table_with_different_values_is_refused_with_the_difference(self):
        self.write_expect(**{"00000F14": {"dummy_crc": True}})          # the card is recorded as a dummy-CRC card, so its transcript can say DUMMY
        out = self.refused(self.write("v.log", census_text(hs_ok=0, hs_err=0, active=0, warnings=4, caps=10)))
        self.assertIn("already in isp_rt_cards.spin2 with different values", out)
        self.assertIn("data CRC: table DATA_CRC_REAL", out)
        self.assertIn("census DATA_CRC_DUMMY", out)
        self.assertIn("CMD23: table EXPECT_NO", out)
        self.assertIn("high speed: table EXPECT_YES", out)
        self.assertIn("isp_rt_cards.spin2:", out)

    def test_the_difference_is_found_in_a_scratch_table_too(self):
        table = self.table_with("EXPECT_YES, DATA_CRC_DUMMY, EXPECT_NO, EXPECT_YES, CLASS_SDXC, EXPECT_NO, MAY_FORMAT")
        out = self.refused(self.write("v.log", census_text()), table=table)
        self.assertIn("data CRC: table DATA_CRC_DUMMY", out)

    def test_a_malformed_table_is_refused(self):
        path = os.path.join(self.tmp, "t.spin2")
        with open(path, "w") as handle:
            handle.write("DAT { the table }\n  cardTable BYTE $12, $34\n  cardTableEnd\nDAT { names }\n")
        self.assertIn("16 $hh bytes", self.refused(self.write("c.log", new_card_census()), table=path))

    def test_a_table_that_repeats_a_key_is_refused(self):
        text = open(CARDS_TABLE).read()
        first = "                BYTE    $9F, $54"
        self.assertIn(first, text)
        # a copy of the second row's two BYTE lines, placed before cardTableEnd
        lines = text.splitlines()
        at = next(n for n, line in enumerate(lines) if line.startswith(first))
        copy = lines[at:at + 2]
        lines[lines.index("  cardTableEnd"):lines.index("  cardTableEnd")] = copy
        path = os.path.join(self.tmp, "dup.spin2")
        with open(path, "w") as handle:
            handle.write("\n".join(lines) + "\n")
        self.assertIn("repeats the key", self.refused(self.write("c.log", new_card_census()), table=path))


# --- the card table is the one owner of never-format -------------------------------------------------------

SHELL_PASS = os.path.join(HERE, "catalog_pass.sh")
EXPECT_JSON = os.path.join(HERE, "catalog_expect.json")
SPEC_CMD_NEVER = re.compile(r'\[ "\$1" = "([0-9A-Fa-f]{8})" \]')       # catalog_pass.sh never_format(): a PSN written into the shell


def table_psns(table_path):
    """{8-hex PSN: never-format symbol} of every row of the table (CID bytes 9-12 of its key)."""
    return {"%02X%02X%02X%02X" % tuple(key[9:13]): answers["never format"] for key, answers, _ in CG.parse_cards_table(table_path)}


def owner_gaps(table_path, shell_text, expect):
    """What the card table, the one owner of never-format, does not cover. {list name: [PSN, ...]} of every PSN that another
    owner holds never-format and the table does not mark never-format (any symbol but MAY_FORMAT), and of every table row
    the expectation table keeps from being written (scope not full, or a never-format flag) that the table lets be written."""
    rows = table_psns(table_path)
    never = {psn for psn, symbol in rows.items() if symbol != "MAY_FORMAT"}
    lists = {"generator NEVER_FORMAT_FLOOR": set(CG.NEVER_FORMAT_FLOOR),
             "catalog_pass.sh never_format()": set(m.upper() for m in SPEC_CMD_NEVER.findall(shell_text)),
             "catalog_expect.json never_format_floor": set(expect.get("never_format_floor", []))}
    gaps = {name: sorted(psns - never) for name, psns in lists.items() if psns - never}
    held_back = sorted(psn for psn, card in expect.get("cards", {}).items()
                       if psn in rows and psn not in never and (card.get("scope") != "full" or card.get("flags", {}).get("never_format")))
    if held_back:
        gaps["catalog_expect.json cards the table lets be written"] = held_back
    return gaps


REC_OFFSET_NAMES = {"command CRC": "REC_CMD_CRC", "data CRC": "REC_DATA_CRC", "CMD23": "REC_CMD23",
                    "high speed": "REC_HIGH_SPEED", "class": "REC_CLASS", "CMD12 garbled": "REC_CMD12_GARBLED",
                    "never format": "REC_NEVER_FORMAT"}


def con_mismatches(table_path):
    """Every way the generator's copy of the table's constants (ROW_SYMBOLS) differs from the CON block of the .spin2."""
    con = CG.parse_cards_con(table_path)
    out = []
    for column, symbols in CG.ROW_SYMBOLS.items():
        for symbol, value in symbols.items():
            if con.get(symbol) != value:
                out.append("%s: %s is %r in the table, %r in the generator" % (column, symbol, con.get(symbol), value))
    known = {symbol for symbols in CG.ROW_SYMBOLS.values() for symbol in symbols}
    for name in con:
        if re.match(r"(EXPECT_|DATA_CRC_|CLASS_|MAY_FORMAT|NEVER_FORMAT)", name) and name not in known:
            out.append("%s is in the table's CON block and not in the generator's ROW_SYMBOLS" % name)
    if con.get("CID_KEY_BYTES") != CG.CARD_KEY_BYTES:
        out.append("CID_KEY_BYTES is %r in the table, CARD_KEY_BYTES is %r in the generator" % (con.get("CID_KEY_BYTES"), CG.CARD_KEY_BYTES))
    if con.get("CID_BYTES") != CG.CARD_CID_BYTES:
        out.append("CID_BYTES is %r in the table, CARD_CID_BYTES is %r in the generator" % (con.get("CID_BYTES"), CG.CARD_CID_BYTES))
    if con.get("RECORD_BYTES") != CG.CARD_CID_BYTES + len(CG.ROW_COLUMNS):
        out.append("RECORD_BYTES is %r in the table, the generator's CID plus %d columns is %d"
                   % (con.get("RECORD_BYTES"), len(CG.ROW_COLUMNS), CG.CARD_CID_BYTES + len(CG.ROW_COLUMNS)))
    if con.get("RECORD_BYTES") != CG.CARD_RECORD_BYTES:
        out.append("RECORD_BYTES is %r in the table, CARD_RECORD_BYTES is %r in the generator" % (con.get("RECORD_BYTES"), CG.CARD_RECORD_BYTES))
    if con.get("REC_KEY") != 0:
        out.append("REC_KEY is %r in the table, the key starts at 0" % con.get("REC_KEY"))
    if con.get("REC_CID_CRC") != CG.CARD_KEY_BYTES:
        out.append("REC_CID_CRC is %r in the table, the stored byte 15 follows the key at %d" % (con.get("REC_CID_CRC"), CG.CARD_KEY_BYTES))
    for index, column in enumerate(CG.ROW_COLUMNS):
        name = REC_OFFSET_NAMES[column]
        if con.get(name) != CG.CARD_CID_BYTES + index:
            out.append("%s is %r in the table, column %r is at offset %d in the generator" % (name, con.get(name), column, CG.CARD_CID_BYTES + index))
    return out


class CardTableOwner(unittest.TestCase):
    """isp_rt_cards.spin2 is the owner of what the project's tools hold never-format, and the generator's copy of its
    constants cannot drift from it."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="cardowner_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.text = open(CARDS_TABLE, encoding="utf-8").read()
        self.shell = open(SHELL_PASS, encoding="utf-8").read()
        self.expect = json.load(open(EXPECT_JSON, encoding="utf-8"))

    def scratch(self, text):
        path = os.path.join(self.tmp, "table.spin2")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_every_other_never_format_list_is_a_subset_of_the_tables_never_rows(self):
        shell_psns = SPEC_CMD_NEVER.findall(self.shell)
        self.assertTrue(shell_psns, "catalog_pass.sh's never_format() no longer holds a PSN literal this test can read")
        self.assertEqual(owner_gaps(CARDS_TABLE, self.shell, self.expect), {})
        self.assertIn("00000E2F", table_psns(CARDS_TABLE))
        self.assertEqual(table_psns(CARDS_TABLE)["00000E2F"], "NEVER_FORMAT")

    def test_a_table_that_lets_the_floor_card_be_written_fails_the_check_for_every_list(self):
        lifted = self.text.replace("CLASS_SDXC, EXPECT_NO, NEVER_FORMAT", "CLASS_SDXC, EXPECT_NO, MAY_FORMAT")
        self.assertNotEqual(lifted, self.text)
        gaps = owner_gaps(self.scratch(lifted), self.shell, self.expect)
        self.assertEqual(sorted(gaps), ["catalog_expect.json cards the table lets be written", "catalog_expect.json never_format_floor",
                                        "catalog_pass.sh never_format()", "generator NEVER_FORMAT_FLOOR"])
        for psns in gaps.values():
            self.assertIn("00000E2F", psns)

    def test_a_shell_list_that_names_a_card_the_table_does_not_hold_fails(self):
        gaps = owner_gaps(CARDS_TABLE, self.shell + '\n    [ "$1" = "00000F00" ] && return 0\n', self.expect)
        self.assertEqual(gaps, {"catalog_pass.sh never_format()": ["00000F00"]})

    def test_a_row_the_expectation_table_holds_back_must_be_never_format_in_the_table(self):
        held = json.loads(json.dumps(self.expect))
        held["cards"]["00000F14"]["scope"] = "retired"
        self.assertEqual(owner_gaps(CARDS_TABLE, self.shell, held),
                         {"catalog_expect.json cards the table lets be written": ["00000F14"]})

    def test_the_generators_symbols_are_the_tables_constants(self):
        self.assertEqual(con_mismatches(CARDS_TABLE), [])

    def test_a_constant_that_drifts_is_found(self):
        drifted = self.text.replace("MAY_FORMAT        = $A5", "MAY_FORMAT        = $A6")
        self.assertNotEqual(drifted, self.text)
        self.assertEqual(len(con_mismatches(self.scratch(drifted))), 1)
        added = self.text.replace("  CLASS_SDXC        = 3", "  CLASS_SDXC        = 3\n  CLASS_SDUC        = 4")
        self.assertIn("CLASS_SDUC is in the table's CON block and not in the generator's ROW_SYMBOLS", con_mismatches(self.scratch(added)))

    def test_a_drifted_record_layout_is_found(self):
        for old, new in (("CID_KEY_BYTES     = 15", "CID_KEY_BYTES     = 12"), ("RECORD_BYTES      = 23", "RECORD_BYTES      = 24"),
                         ("REC_CLASS         = 20", "REC_CLASS         = 19"), ("REC_NEVER_FORMAT  = 22", "REC_NEVER_FORMAT  = 21"),
                         ("REC_CMD12_GARBLED = 21", "REC_CMD12_GARBLED = 22"),
                         ("REC_CID_CRC       = 15", "REC_CID_CRC       = 16"), ("CID_BYTES         = 16", "CID_BYTES         = 15")):
            drifted = self.text.replace(old, new)
            self.assertNotEqual(drifted, self.text, old)
            self.assertTrue(con_mismatches(self.scratch(drifted)), old)

    def test_a_table_line_the_parser_does_not_take_is_refused(self):
        for old, new in (("                BYTE    $9F,", "                byte    $9F,"), ("                BYTE    $9F,", "  rowTwo        BYTE    $9F,"),
                         ("                BYTE    $9F,", "                WORD    $9F,")):
            changed = self.text.replace(old, new, 1)
            self.assertNotEqual(changed, self.text, new)
            with self.assertRaises(CG.CardRowsRefused, msg=new):
                CG.parse_cards_table(self.scratch(changed))

    def test_a_table_with_no_end_label_is_refused(self):
        changed = self.text.replace("  cardTableEnd\n", "", 1)
        self.assertNotEqual(changed, self.text)
        with self.assertRaises(CG.CardRowsRefused):
            CG.parse_cards_table(self.scratch(changed))

    def test_the_safe_value_is_the_zero_value(self):
        con = CG.parse_cards_con(CARDS_TABLE)
        self.assertEqual(con["EXPECT_UNKNOWN"], 0)
        self.assertEqual(con["CLASS_UNKNOWN"], 0)
        self.assertNotEqual(con["MAY_FORMAT"], 0)                       # the permit is explicit: a zero byte is never a permit
        self.assertNotEqual(con["NEVER_FORMAT"], con["MAY_FORMAT"])
        self.assertEqual(con["DATA_CRC_DUMMY"], con["EXPECT_NO"])
        self.assertEqual(con["DATA_CRC_REAL"], con["EXPECT_YES"])

    def test_each_row_has_one_name_in_the_tables_order_and_a_unique_key(self):
        rows = CG.parse_cards_table(CARDS_TABLE)
        names = CG.parse_cards_names(CARDS_TABLE)
        self.assertEqual(len(names), len(rows))
        for (key, _, _), name in zip(rows, names):
            self.assertIn("%02X%02X%02X%02X" % tuple(key[9:13]), name.upper())     # the name carries the row's PSN, so the order is the table's
        keys = [key[:CG.CARD_KEY_BYTES] for key, _, _ in rows]          # the key is bytes 0-14, whatever byte 15 is
        self.assertEqual(len(set(keys)), len(keys))

    def test_each_rows_cid_is_the_cid_its_comment_quotes_and_that_cid_checks_unless_catalog_expect_stores_it(self):
        # A row whose byte 15 fails its CRC-7 is a MAY_FORMAT row holding the very CID catalog_expect.json stores for its PSN
        rows = CG.parse_cards_table(CARDS_TABLE)
        quoted = re.findall(r"key \.+ CID ((?:\$[0-9A-Fa-f]{2} ){15}\$[0-9A-Fa-f]{2})\b", self.text)
        self.assertEqual(len(quoted), len(rows))
        for (key, answers, line), cid in zip(rows, quoted):
            raw = CG.reg_bytes(cid)
            self.assertEqual(tuple(raw), key, "row at line %d" % line)
            if raw[15] == (CG.crc7(raw[:15]) << 1) | 1:
                continue
            psn = "%02X%02X%02X%02X" % tuple(raw[9:13])
            self.assertEqual(answers["never format"], "MAY_FORMAT", "the row at line %d fails its CRC-7 and is not MAY_FORMAT" % line)
            stored = self.expect["cards"].get(psn, {}).get("identify", {}).get("cid")
            self.assertEqual(stored and CG.reg_bytes(stored), raw,
                             "the row at line %d fails its CRC-7 and is not catalog_expect.json's stored CID for PSN %s" % (line, psn))

    def test_the_table_ends_at_a_label_and_the_names_between_two(self):
        self.assertRegex(self.text, r"(?m)^\s+cardTableEnd\s*$")
        self.assertRegex(self.text, r"(?m)^\s+nameFirst\b")
        self.assertRegex(self.text, r"(?m)^\s+nameEnd\s*$")
        self.assertNotIn("CARD_COUNT", self.text)                       # the count is derived from the table's size, never written


def cid_with(base=VIOLET["CID"], psn=None, mid=None, pnm=None, prv=None, mdt=None, crc_ok=True):
    """A CID as a REG- line's text: base with the fields given replaced (Table 5-2: MID byte 0, PNM bytes 3-7, PRV byte 8,
    PSN bytes 9-12, MDT bytes 13-14 as [19:8]), and its CRC-7 byte made right again, or wrong with crc_ok False."""
    cid = b(base)
    if mid is not None:
        cid[0] = mid
    if pnm is not None:
        cid[3:8] = list(pnm.encode("latin-1").ljust(5, b"\x00"))
    if prv is not None:
        major, minor = prv.split(".")
        cid[8] = (int(major) << 4) | int(minor)
    if psn is not None:
        cid[9:13] = list(int(psn, 16).to_bytes(4, "big"))
    if mdt is not None:
        year, month = (int(x) for x in mdt.split("/"))
        value = ((year - 2000) << 4) | month
        cid[13], cid[14] = (value >> 8) & 0x0F, value & 0xFF
    cid[15] = (CG.crc7(cid[:15]) << 1) | 1
    if not crc_ok:
        cid[15] ^= 0x02
    return " ".join("$%02X" % x for x in cid)


def census_of(cid, psn, **kw):
    """census_text() for another card: its REG-CID line cid and its CATALOG-CARD psn (8 hex digits)."""
    return census_text(psn="$" + psn, **kw).replace(VIOLET["CID"], cid)


class IdentityPass(unittest.TestCase):
    """The identity pass's desk side: holder positions, the catalog match, the high-speed indicator and the summary."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="catid_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.expect = CG.load_expect()

    def write_log(self, text):
        path = os.path.join(self.tmp, "w.log")
        with open(path, "w") as handle:
            handle.write(text)
        return path

    def record(self, text, run_exit=0, position=1):
        path = os.path.join(self.tmp, "c%d.log" % position)
        with open(path, "w") as handle:
            handle.write(text)
        return dict(CG.identity_record(position, path, run_exit, self.expect))

    def seat(self, position, text, run_exit=0):
        """A pos-NN/ folder as catalog_pass.sh --identity leaves it: census.log and record.txt."""
        folder = os.path.join(self.tmp, "ident", "pos-%02d" % position)
        os.makedirs(folder)
        with open(os.path.join(folder, "census.log"), "w") as handle:
            handle.write(text)
        log = os.path.join(folder, "census.log")
        with open(os.path.join(folder, "record.txt"), "w") as handle:
            for key, value in CG.identity_record(position, log, run_exit, self.expect):
                handle.write("%s=%s\n" % (key, value))

    def run_cli(self, *args):
        proc = subprocess.run([sys.executable, "-I", os.path.join(HERE, "catalog_generate.py")] + list(args),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        return proc.returncode, proc.stdout, proc.stderr

    @staticmethod
    def read(path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def test_the_holder_order_is_ten_ten_ten_and_five(self):
        self.assertEqual(CG.IDENTITY_POSITIONS, 35)
        for position, want in ((1, (1, 1)), (10, (1, 10)), (11, (2, 1)), (20, (2, 10)), (21, (3, 1)), (30, (3, 10)),
                               (31, (4, 1)), (35, (4, 5))):
            self.assertEqual(CG.identity_slot(position), want, position)
        for bad in (0, 36, -1, "3"):
            with self.assertRaises(ValueError):
                CG.identity_slot(bad)
        rc, out, _ = self.run_cli("identity-position", "--position", "36")
        self.assertEqual(rc, 2)
        rc, out, _ = self.run_cli("identity-position", "--position", "12")
        self.assertEqual((rc, out.split()), (0, ["position=12", "holder=2", "slot=2", "positions=35"]))

    def test_a_card_whose_whole_cid_is_on_record_is_matched(self):
        rec = self.record(census_text())
        self.assertEqual((rec["result"], rec["psn"], rec["basis"], rec["scope"]), ("matched", "00000F14", "CID", "full"))
        self.assertEqual(rec["entry"], self.expect["cards"]["00000F14"]["name"])
        self.assertEqual((rec["census_clean"], rec["census_why"]), (1, ""))
        self.assertEqual((rec["hs_claim"], rec["hs_switch"], rec["hs_verify"], rec["hs_vocab"]), ("yes", "accepted", "ok", "yes"))
        self.assertEqual((rec["holder"], rec["slot"]), (1, 1))

    def test_a_decliner_and_a_card_with_no_cmd6_say_so(self):
        rec = self.record(census_text(hs_ok=0, hs_err=0, active=0))
        self.assertEqual((rec["hs_claim"], rec["hs_switch"], rec["hs_verify"], rec["hs_vocab"]),
                         ("no", "asked anyway: refused (result $F, nothing changed)", "n/a", "decline"))
        for answer, want in ((1, "asked anyway: ACCEPTED against its own check (result 1; switched back)"),
                             (0, "asked anyway: result $0 (the function it is in)"),
                             ("fail", "asked anyway: unread (CMD6SW status -1)"),
                             ("unconfirmed", "asked anyway: switch back NOT confirmed (CMD6SW status -7)"),
                             (None, "not sent (the card says no)")):
            rec = self.record(census_text(hs_ok=0, hs_err=0, active=0, cmd6sw=answer))
            self.assertEqual(rec["hs_switch"], want, answer)
        # the census asks it only of a card whose check says no: a card that offers High-Speed prints no answer to it
        self.assertNotIn("REG-CMD6SW", census_text())
        self.assertEqual(CG.parse_log(self.write_log(census_text(hs_ok=0, hs_err=0, active=0)))["regs"]["CMD6SW-LO"][16], 0x0F)
        damaged = census_text(hs_ok=0, hs_err=0, active=0).replace("REG-CMD6SW-HI: $00", "REG-CMD6SW-HI: $0")
        self.assertIn("CMD6SW-HI", CG.parse_log(self.write_log(damaged))["damaged_reg"])
        spec0 = census_text(hs_ok=0, hs_err=0, active=0, cmd6=None, trace=None).replace(VIOLET["SCR"], "$00 $85 $00 $00 $00 $00 $00 $00")
        rec = self.record(spec0)
        self.assertEqual(rec["hs_claim"], "no CMD6 (SD_SPEC 0)")
        self.assertEqual(rec["result"], "matched")

    def test_a_claim_that_fails_to_switch_and_a_verify_that_fails_are_told_apart(self):
        rec = self.record(census_text(hs_ok=0, hs_err=-9, active=0, trace="switch_failed", cmd6="supported"))
        self.assertEqual((rec["hs_claim"], rec["hs_switch"], rec["hs_verify"]), ("yes", "refused", "n/a"))
        rec = self.record(census_text(hs_ok=0, hs_err=-7, active=0, trace="verify_failed", cmd6="supported"))
        self.assertEqual((rec["hs_claim"], rec["hs_switch"], rec["hs_verify"]), ("yes", "accepted", "read failed"))
        rec = self.record(census_text(hs_ok=1, distinct=1))
        self.assertEqual(rec["hs_verify"], "unproven (the verify sector holds one byte value)")

    def test_a_psn_the_catalog_does_not_hold_is_unmatched(self):
        rec = self.record(census_of(cid_with(psn="12345678"), "12345678"))
        self.assertEqual((rec["result"], rec["psn"], rec["entry"]), ("unmatched", "12345678", ""))
        self.assertIn("not in the expectation table", rec["why"])

    def test_a_held_psn_with_another_cid_is_a_mismatch_never_a_match(self):
        rec = self.record(census_of(cid_with(psn="000001C7"), "000001C7"))
        self.assertEqual(rec["result"], "mismatch")
        self.assertIn("differs from the one on record", rec["why"])

    def test_an_entry_with_no_cid_on_record_is_matched_by_mid_pnm_prv_and_mdt(self):
        red = cid_with(psn="31899471", mid=173, pnm="MSSD0", prv="6.1", mdt="2024/11")
        rec = self.record(census_of(red, "31899471"))
        self.assertEqual((rec["result"], rec["basis"]), ("matched", "MID, PNM, PRV and MDT (the entry records no CID)"))
        rec = self.record(census_of(cid_with(psn="31899471", mid=173, pnm="MSSD0", prv="6.1", mdt="2024/10"), "31899471"))
        self.assertEqual(rec["result"], "mismatch")
        self.assertIn("MDT 2024/10, not 2024/11", rec["why"])

    def test_the_never_format_card_is_read_and_recorded_never_format(self):
        never = cid_with(psn="00000E2F", mid=0x12, pnm="ASTC", prv="2.0", mdt="2023/6")
        rec = self.record(census_of(never, "00000E2F"))
        self.assertEqual((rec["result"], rec["scope"]), ("matched", "read-only-elsewhere"))
        self.assertIn("NEVER FORMAT", rec["handling"])

    def test_a_counterfeit_whose_recorded_cid_fails_its_crc7_is_matched_by_that_cid(self):
        # the Lerdisk 1 GB sends byte 15 $00 (CRC 0, end bit 0): its recorded CID is the card's own, as the card gate holds
        recorded = self.expect["cards"]["000001F4"]["identify"]["cid"]
        self.assertFalse(CG.decode_cid(b(recorded))["end_bit"])
        rec = self.record(census_of(recorded, "000001F4"))
        self.assertEqual((rec["result"], rec["psn"], rec["basis"]), ("matched", "000001F4", "CID"))
        # the same failing CRC on a CID the table does not record for its PSN is still never matched
        other = b(recorded)
        other[14] ^= 0x01
        rec = self.record(census_of(" ".join("$%02X" % x for x in other), "000001F4"))
        self.assertEqual(rec["result"], "unidentified")
        self.assertIn("is not the CID the expectation table records for PSN $0000_01F4", rec["why"])

    def test_an_all_zero_cid_never_matches_the_entry_that_records_one(self):
        # the faulty Samsung $0000_0000's entry records 16 x $00: a read that did not happen must not match it
        self.assertEqual(self.expect["cards"]["00000000"]["identify"]["cid"], " ".join(["$00"] * 16))
        rec = self.record(census_of(" ".join(["$00"] * 16), "00000000"))
        self.assertEqual((rec["result"], rec["psn"]), ("unidentified", ""))
        self.assertIn("bytes 0-14 are all $00: a read that did not happen", rec["why"])
        # bytes 0-14 of one other value are a floating line, even with a byte 15 that is their CRC-7
        stuck = [0xFF] * 15
        stuck.append((CG.crc7(stuck) << 1) | 1)
        rec = self.record(census_of(" ".join("$%02X" % x for x in stuck), "FFFFFFFF"))
        self.assertEqual(rec["result"], "unidentified")
        self.assertIn("a floating or stuck line", rec["why"])

    def test_a_card_with_no_sound_cid_is_unidentified(self):
        rec = self.record(census_text().replace(VIOLET["CID"], cid_with(crc_ok=False)))
        self.assertEqual(rec["result"], "unidentified")
        self.assertIn("CRC-7", rec["why"])
        rec = self.record(cog(noinit_census()), run_exit=5)
        self.assertEqual((rec["result"], rec["census_clean"]), ("unidentified", 0))
        self.assertIn("did not initialize", rec["why"])
        rec = self.record(census_text().replace("REG-CID: " + VIOLET["CID"], "CID-READ: status=-7"))
        self.assertEqual(rec["result"], "unidentified")
        self.assertIn("CID-READ: status=-7", rec["why"])
        rec = dict(CG.identity_record(3, os.path.join(self.tmp, "absent.log"), 3, self.expect))
        self.assertEqual(rec["result"], "unidentified")

    def test_a_census_that_did_not_end_clean_keeps_its_match_and_says_so(self):
        rec = self.record(census_text(), run_exit=3)
        self.assertEqual((rec["result"], rec["census_clean"]), ("matched", 0))
        self.assertIn("run_test.sh exit 3", rec["census_why"])
        rec = self.record(census_text(instrument="instrument BROKEN: a machine line reached the buffer cap"))
        self.assertEqual((rec["result"], rec["census_clean"]), ("matched", 0))

    def test_the_summary_has_every_position_and_names_duplicates_and_unplaced_entries(self):
        self.seat(1, census_text())
        self.seat(2, census_of(cid_with(psn="12345678"), "12345678"))
        self.seat(12, census_text())
        ident = os.path.join(self.tmp, "ident")
        os.makedirs(os.path.join(ident, "_superseded", "pos-03-261128-000000"))
        rc, out, err = self.run_cli("identity-summary", "--identity-dir", ident)
        self.assertEqual(rc, 0, err)
        text = self.read(os.path.join(ident, "SUMMARY.md"))
        rows = [l for l in text.splitlines() if re.match(r"^\| \d+ \|", l)]
        self.assertEqual(len(rows), 35)
        self.assertIn("Seated: 3 of 35. Matched: 0.", text)
        self.assertRegex(rows[0], r"^\| 1 \| 1\.1 \| `\$0000_0F14` \| .*\(full\) \| claims yes; switch accepted; verify ok \[yes\] \| "
                                  r"matched by CID; DUPLICATE: the same CID as position 12 \|$")
        self.assertIn("unmatched", rows[1])
        self.assertTrue(rows[2].endswith("| not seated |"), rows[2])
        self.assertIn("2.2", rows[11])
        unplaced = text.split("## Catalog entries no position names")[1].split("The high-speed")[0]
        self.assertNotIn("`$0000_0F14`", unplaced)          # read twice, so placed: the duplicate is the desk's to settle
        self.assertIn("`$0000_01C7` Gigastone Camera Plus 32GB (full)", unplaced)
        self.assertNotIn("1234", unplaced)                   # an unmatched card names no entry
        rc, out, err = self.run_cli("identity-record", "--position", "5", "--log", os.path.join(ident, "pos-01", "census.log"),
                                    "--exit", "0", "--identity-dir", ident)
        self.assertEqual(rc, 0, err)
        self.assertIn("duplicate_of=1,12", out.splitlines())
        self.assertIn("result=matched", out.splitlines())

    def test_the_summary_is_derived_from_the_transcript_not_the_record(self):
        self.seat(1, census_text())
        ident = os.path.join(self.tmp, "ident")
        path = os.path.join(ident, "pos-01", "record.txt")
        text = self.read(path).replace("result=matched", "result=unmatched").replace("entry=", "entry=TYPED ")
        with open(path, "w") as handle:
            handle.write(text)
        rc, _, err = self.run_cli("identity-summary", "--identity-dir", ident)
        self.assertEqual(rc, 0, err)
        summary = self.read(os.path.join(ident, "SUMMARY.md"))
        self.assertIn("Matched: 1.", summary)
        self.assertNotIn("TYPED", summary)


def emit_fixtures(directory):
    """The transcripts test_catalog_pass.sh feeds its stub run_test.sh, one file each."""
    os.makedirs(directory, exist_ok=True)
    suite_pass = ["* Test #1: a test", "   -> pass", "* 1 Tests - Pass: 1, Fail: 0"]
    suite_fail = ["* Test #4: CRC match count increases by one after a raw sector read", "   -> FAIL",
                  "* 2 Tests - Pass: 1, Fail: 1"]
    suite_hang = ["* Test #4: a long test", "[SYSTEM] Timeout expired",
                  "HANG SIGNATURE: B suite-silent last_tick=t5s ticks_silent=2s"]
    files = {
        "ident_violet.log": identify_text("00000F14"),
        "ident_lerdisk.log": identify_text("000001F4", warnings="$04"),
        "ident_other.log": identify_text("000001C7"),
        "ident_never.log": identify_text("00000E2F"),
        "ident_none.log": cog(["initCardOnly() failed: error -3 -- the card is not readable",
                               "IDENTIFY-RESULT: answers=0 init_status=-3"]),
        # the serial number and the answer are right and the CID's CRC-7 byte is wrong: the card gate refuses it
        "ident_badcid.log": identify_text("00000F14").replace(VIOLET["CID"], VIOLET["CID"][:-2] + "4C"),
        # an answer with no REG-CID line at all, as the program did before it printed one: the card gate cannot judge it
        "ident_nocid.log": "\n".join(l for l in identify_text("00000F14").splitlines() if "REG-CID" not in l) + "\n",
        "format_ok.log": cog(["Sectors/cluster: 32", "FORMAT SUCCESSFUL"]),
        "format_fail.log": cog(["FORMAT FAILED"]),
        "suite_pass.log": cog(suite_pass),
        "suite_fail.log": cog(suite_fail),
        "suite_hang.log": cog(suite_hang),
        "census_yes.log": census_text(),
        "census_decline.log": census_text(hs_ok=0, hs_err=0, active=0),
        # an SD_SPEC 0 card: the driver asks no CMD6 of a version 1.0x card, so the census prints no CMD6 status
        "census_spec0.log": census_text(hs_ok=0, hs_err=0, active=0, cmd6=None).replace(VIOLET["SCR"],
                                                                                         "$00 $85 $00 $00 $00 $00 $00 $00"),
        # a card that would not initialize: the probe row, the STOP line and a BROKEN verdict
        "census_noinit.log": cog(noinit_census()),
        "suite_fail_other.log": cog(["* Test #9: Something else", "   -> FAIL", "* 2 Tests - Pass: 1, Fail: 1"]),
        "load_ok.log": load_text(),
        "load_skipped.log": load_text(skipped="switched=0 err=0 spi_hz=25000000"),
        # the claim is the census fixtures' driver sector count (CARD-DRV sectors=), so one card is described throughout
        "cap_ok.log": cap_text(claimed=59638 * 2048),
    }
    for name, text in files.items():
        with open(os.path.join(directory, name), "w") as handle:
            handle.write(text)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "emit-fixtures":
        emit_fixtures(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "emit-census-sample":
        with open(sys.argv[2], "w") as sample:
            sample.write(new_card_census())
    else:
        unittest.main(verbosity=1)
