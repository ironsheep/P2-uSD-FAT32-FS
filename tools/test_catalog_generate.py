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
VIOLET_SDSTAT_LO = ("$00 $00 $00 $00 $08 $00 $00 $00 $04 $04 $90 $00 $08 $0A $39 $1E $00 $08 $00 $00 $00 $01 $00 $00 "
                    "$00 $00 $00 $00 $00 $00 $00 $00")


def b(text):
    return CG.reg_bytes(text)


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

    def test_wrong_lengths_are_refused(self):
        for func, n in ((CG.decode_cid, 15), (CG.decode_csd, 17), (CG.decode_scr, 7), (CG.decode_ocr, 3), (CG.decode_sdstat, 32)):
            with self.assertRaises(ValueError):
                func([0] * n)


class AugustOracles(unittest.TestCase):
    """Every card in CARD-STATE.md: the decoders must agree with what the document's table says."""

    @classmethod
    def setUpClass(cls):
        cls.state = CG.parse_card_state(os.path.join(ROOT, "DOCs", "cards", "CARD-STATE.md"))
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


def identify_text(psn="00000F14", warnings="$00", caps="$08", tries=1, last="$01", runs=0, notes=0, fs="FAT32",
                  clock=300000000):
    return cog([
        "init replies: CMD12 $FF, CMD0 tries %d replies $0000_0001 last %s, probe $0000_0000" % (tries, last),
        "init notes: count %d, last cause 0 on CMD0 byte $00, busy waits before a command 0" % notes,
        "L1: Gigastone OEM ASTC SDXC 58GB [%s] SD 6.x rev2.0 SN:%s 2023/06" % (fs, "$%s_%s" % (psn[:4], psn[4:])),
        "L2: SPI 25 MHz  [P2FMTER]",
        "L3: CSD claims TRAN_SPEED = 25 MHz; cardWarnings() = %s" % warnings,
        "L4: command-CRC ENFORCES (probe=1); capabilities=%s, warnings=%s" % (caps, warnings),
        "  CRC-SCAN: probe=1 verdict=ENFORCES caps=%s warnings=%s" % (caps, warnings),
        "  SILICON-KEY: $12_ASTC_2.0",
        "  CARD-ID: $12_ASTC_2.0_00000F14_202306",
        "CATALOG-CARD: tool=card_identify drv=1.8.0 mid=$12 pnm=ASTC prv=2.0 psn=$%s mdt=2023/6 sysclk=%d spi_hz=25000000" % (psn, clock),
        "recovery: state 0 runs %d rung reached 0 recovered at 0 in 0 ms, L2 saw 0, L5 0" % runs,
    ])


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
                            "  [do_attempt_high_speed] SPI set to 50 MHz, verifying (read-only)..."]
    if kind == "verify_failed":
        return switched + ["  [do_attempt_high_speed] Verify read FAILED at 50 MHz - falling back to the default-mode rate"]
    if kind == "mismatch":
        return switched + ["  [do_attempt_high_speed] VERIFICATION FAILED - 3 long mismatches",
                           "  [do_attempt_high_speed] Falling back to the default-mode rate"]
    if kind == "verified":
        return switched + ["  [do_attempt_high_speed] VERIFIED - 50 MHz high-speed mode ACTIVE"]
    raise ValueError(kind)


def census_text(hs_ok=1, hs_err=0, active=1, warnings=0, caps=8, crc_hs="0/0", flush=0, instrument="instrument ok", clock=320000000,
                trace="auto", traced=1, psn="$00000F14"):
    """A census transcript. trace names the driver's high-speed trace (hs_trace kinds; "auto" is verified for a card that
    switched and declined for one that did not; None prints no trace lines, as a build without SD_DBG_HSPEED)."""
    if trace == "auto":
        trace = "verified" if hs_ok else "declined"
    lines = ["CLOCK: %d" % clock]
    for name, reg in (("CID", VIOLET["CID"]), ("CSD", VIOLET["CSD"]), ("SCR", VIOLET["SCR"]),
                      ("SDSTAT-LO", VIOLET_SDSTAT_LO), ("SDSTAT-HI", " ".join(["$00"] * 32))):
        lines.append("  REG-%s: %s" % (name, reg))
    lines += ["  REG-OCR: $C0 $FF $80 $00", "REG-CRC7: cid=1 csd=1",
              "CARD-DRV: sectors=%d max_hz=25000000 read_to_ms=100 erase_sectors=128" % (59638 * 2048),
              "MBR-READ: status=0", "  REG-MBR-P1: $00 $00 $00 $00 $0C $00 $00 $00 $00 $08 $00 $00 $00 $00 $00 $00",
              "  REG-MBR-SIG: $55 $AA"]
    if trace:
        lines += hs_trace(trace)
    lines += [
        "CATALOG-CARD: tool=card_census drv=1.8.0 mid=$12 pnm=ASTC prv=2.0 psn=%s mdt=2023/6 sysclk=%d spi_hz=25000000" % (psn, clock),
        "CATALOG-ROW: instr=census op=capability hs_ok=%d hs_err=%d hs_active=%d hs_traced=%d hs_hz=43750000 perm_wp=0 tmp_wp=0 "
        "warnings=%d caps=%d" % (hs_ok, hs_err, active, traced, warnings, caps),
        "CATALOG-ROW: instr=census op=probe miso_held=0 cmd0_resp=1 flush_extra=%d crc_std=0/0 crc_hs=%s crc_post=0/0" % (flush, crc_hs),
        "C4: read us  A(512/32K)=900/13_900  B=480/13_800  C=640/11_500",
        instrument]
    return cog(lines)


def load_text(errors=0, mism=0, skipped=None, instrument="instrument ok"):
    lines = ["CLOCK: 320000000", "CARD: psn=$00000F14", "HS-NEGOTIATE: ok=1 err=0 active=1 spi_hz=43750000"]
    if skipped:
        lines.append("HS-LOAD: skipped " + skipped)
    else:
        lines.append("HS-LOAD: begin sectors=300")
        for phase in ("single_write", "multi_write", "single_read", "multi_read", "xmulti_read", "xsingle_read"):
            lines.append("HS-LOAD: phase=%s sectors=100 errors=%d first_err=0 mismatch_sectors=%d" % (phase, errors, mism))
        lines.append("HS-LOAD: summary written=200 read=400 bytes_compared=204800 mismatch_sectors=%d mismatch_bytes=%d" % (mism * 6, mism * 6 * 512))
        lines.append(instrument_line(LOAD_SOURCE, "HS-LOAD: multiblock", 4, 4, 6, 6))
        lines.append("HS-LOAD: closed close=0 delete=0 unmount=0 stop=0")
    lines.append(instrument)
    return cog(lines)


LOAD_SOURCE = os.path.join(ROOT, "diagnostic-tests", "SD_hs_load_arm.spin2")
CAPACITY_SOURCE = os.path.join(ROOT, "diagnostic-tests", "SD_capacity_check.spin2")


def instrument_line(source, prefix, *values):
    """The machine line an instrument prints, built from the format string in the instrument's own source: the one
    sFormatStr literal that begins with prefix, its %d / %s / %.8x fields filled from values in order. A fixture made
    this way breaks when the instrument's line changes, instead of agreeing with an old copy of it."""
    with open(source, encoding="utf-8") as handle:
        text = handle.read()
    hits = re.findall(r'@"(' + re.escape(prefix) + r'[^"]*)"', text)
    if len(hits) != 1:
        raise AssertionError("%s: expected one format string starting %r, found %d" % (source, prefix, len(hits)))
    fields = iter(values)
    return re.sub(r"%\.?\d*[dsx]", lambda m: str(next(fields)), hits[0])


def cap_text(claimed=2000000, verified=None, wrap="no", stopped="none", instrument="instrument ok", psn="$000001F4"):
    """A capacity-check transcript. verified defaults to claimed - 1, the highest LBA the instrument can print: its last
    probe is the card's final claimed sector."""
    if verified is None:
        verified = claimed - 1
    return cog(["CLOCK: 320000000", "CARD: psn=%s" % psn,
                instrument_line(CAPACITY_SOURCE, "CAPACITY:", claimed, verified, wrap, stopped), instrument])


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
        self.assertEqual(f["recovery"]["runs"], 0)
        self.assertEqual(f["init_replies"]["tries"], 1)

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
        # an all-zero SCR is a failed read, not SD_SPEC 0
        dead = census_text(hs_ok=0, hs_err=0, active=0).replace(VIOLET["SCR"], "$00 $00 $00 $00 $00 $00 $00 $00")
        self.assertEqual(CG.classify_hs(CG.parse_log(self.write("p0.log", dead)), None, None)[0], "declines cleanly")
        self.assertNotIn("sd_spec", CG.facts_of("4", self.write("p0b.log", dead)))
        self.assertEqual(CG.facts_of("4", self.write("p1b.log", spec1))["sd_spec"], 1)
        self.assertEqual(CG.facts_of("4", self.write("p0c.log", text))["sd_spec"], 0)

    def test_hs_vocabulary_matches_august(self):
        self.assertEqual(CG.hs_vocab(CG.parse_log(self.write("c.log", census_text()))), "yes")
        self.assertEqual(CG.hs_vocab(CG.parse_log(self.write("d.log", census_text(hs_ok=0, hs_err=0, active=0)))), "decline")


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

    def test_identify_deviations_are_flagged(self):
        out = self.check("1", "00000F14", identify_text(warnings="$40", tries=3, last="$FF", runs=1, notes=2, clock=250000000))
        text = "\n".join(out)
        self.assertIn("cardWarnings() is $40", text)
        self.assertIn("init replies not in the well-behaved form", text)
        self.assertIn("init notes count 2", text)
        self.assertIn("recovery ladder ran 1 time", text)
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

    def test_a_census_psn_that_is_not_eight_hex_digits_is_a_canary(self):
        out = "\n".join(self.check("4", "00000F14", census_text(psn="$0F14")))
        self.assertIn("not exactly 8 hex digits", out)
        self.assertEqual(self.check("4", "00000F14", census_text(psn="$0000_0F14")), [])

    def test_a_census_without_the_trace_is_a_canary(self):
        out = "\n".join(self.check("4", "00000F14", census_text(trace=None, traced=0)))
        self.assertIn("SD_DBG_HSPEED", out)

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

    def test_capacity_says_what_wrap_no_does_not_exclude(self):
        notes = [l for l in self.check("6b", "000001F4", cap_text()) if l.startswith("NOTE")]
        self.assertEqual(len(notes), 1)
        self.assertIn("no power-of-two wrap was found", notes[0])
        self.assertIn("non_pow2_wrap=not-tested", notes[0])

    def test_the_capacity_fixture_is_the_instruments_own_line(self):
        self.assertEqual(instrument_line(CAPACITY_SOURCE, "CAPACITY:", 2000000, 1999999, "no", "none"),
                         "CAPACITY: claimed=2000000 verified-to=1999999 wrap=no non_pow2_wrap=not-tested stopped=none")
        # the generator's reader and the instrument's writer agree on every field name
        f = CG.parse_log(self.write("c.log", cap_text()))
        self.assertEqual(f["capacity"], {"claimed": 2000000, "verified_to": 1999999, "wrap": "no",
                                         "non_pow2_wrap": "not-tested", "stopped": "none"})

    SUITE_FAIL = ["* Test #4: CRC match count increases by one after a raw sector read", "   -> FAIL",
                  "* Test #9: Something else", "   -> FAIL", "* 40 Tests - Pass: 38, Fail: 2"]

    def test_suite_failures(self):
        out = self.check("3b", "00000F14", cog(self.SUITE_FAIL), run_exit=5)
        self.assertEqual(len(out), 1)
        self.assertIn("#4", out[0])
        self.assertIn("#9", out[0])
        self.assertEqual(self.check("3b", "00000F14", cog(["* Test #1: ok", "   -> pass", "* 1 Tests - Pass: 1, Fail: 0"])), [])

    def test_dummy_crc_failures_are_premise_invalid_not_canaries(self):
        crc_only = ["* Test #4: CRC match count increases by one after a raw sector read", "   -> FAIL",
                    "* 1 Tests - Pass: 0, Fail: 1"]
        out = self.check("3a", "000001F4", cog(crc_only), run_exit=5)
        self.assertEqual([l.split(":")[0] for l in out], ["PREMISE-INVALID"], out)
        # only a failure whose title concerns CRC is premise-invalid -- in every suite, the CRC suite included; any
        # other failure still is a canary
        for step in ("3a", "6"):
            mixed = self.check(step, "000001F4", cog(self.SUITE_FAIL), run_exit=5)
            self.assertTrue(any(l.startswith("PREMISE-INVALID") and "#4" in l for l in mixed), (step, mixed))
            self.assertTrue(any(l.startswith("CANARY") and "#9" in l for l in mixed), (step, mixed))
            self.assertFalse(any(l.startswith("CANARY") and "#4" in l for l in mixed), (step, mixed))
        # a card with a real CRC gets no such excuse
        real = self.check("3a", "00000F14", cog(self.SUITE_FAIL), run_exit=5)
        self.assertEqual([l.split(":")[0] for l in real], ["CANARY"])

    def test_not_run_is_a_note_never_a_canary(self):
        out = self.check("3a", "00000F14", cog(["* Test #1: x", "   -> NOT RUN: unknown card", "* 1 Tests - Pass: 0, Fail: 0"]))
        self.assertEqual([l.split(":")[0] for l in out], ["NOTE"])

    def test_format_must_report_success(self):
        self.assertEqual(self.check("2", "00000F14", cog(["FORMAT SUCCESSFUL"])), [])
        self.assertIn("FORMAT SUCCESSFUL", "\n".join(self.check("rf1", "00000F14", cog(["FORMAT FAILED"]))))


class ExpectTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.built = EB.build(os.path.join(ROOT, "DOCs", "cards", "CARD-STATE.md"),
                             os.path.join(ROOT, "DOCs", "cards", "CARD-STATE-NOTES.md"),
                             os.path.join(ROOT, "DOCs", "cards", "COUNTERFEIT-CARDS.md"), os.path.join(ROOT, "DOCs", "cards"))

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

    def test_august_classes(self):
        c = self.built["cards"]
        self.assertEqual(c["00000F14"]["hs_class_expected"], "holds")
        self.assertEqual(c["300ED3B0"]["hs_class_expected"], "pending D1")
        self.assertEqual(c["43694009"]["hs_class_expected"], "declines cleanly")
        self.assertTrue(c["000001F4"]["hs_class_expected"].startswith("no baseline"))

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
            shutil.copy(os.path.join(ROOT, "DOCs", "cards", name), os.path.join(self.cards, name))
        self.expect = os.path.join(HERE, "catalog_expect.json")
        folder = os.path.join(self.catalog, "00000F14")
        os.makedirs(folder)
        for name, text in (("01-identify-cold.log", identify_text()), ("04-census.log", census_text()),
                           ("05-hs_load.log", load_text())):
            with open(os.path.join(folder, name), "w") as handle:
                handle.write(text)
        with open(os.path.join(folder, "CANARY"), "w") as handle:
            handle.write("CANARY: 00000F14 step 3b: FAIL in test(s) #4 x\n")

    def run_gen(self, *extra):
        return CG.main(["generate", "--catalog-dir", self.catalog, "--cards-dir", self.cards, "--expect", self.expect] + list(extra))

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
        isp = open(os.path.join(gen, "isp_rt_cards.candidates.txt")).read()
        self.assertIn("BYTE    $12, $34, $56, $41, $53, $54, $43, $00, $00, $00, $0F, $14", isp)
        self.assertIn("EXPECT_YES, DATA_CRC_REAL, EXPECT_NO, EXPECT_YES, CLASS_SDXC, MAY_FORMAT", isp)       # caps $08: CMD23 bit clear
        hs = open(os.path.join(gen, "high-speed-candidates.md")).read()
        self.assertIn("Gigastone", hs.split("## Every card")[0])
        beh = open(os.path.join(gen, "behaviour-candidates.md")).read()
        self.assertIn("step 3b: FAIL in test(s) #4", beh)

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
        self.assertEqual(self.run_gen(), 0)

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
            self.assertIn(CG.hs_vocab(f), ("yes", "decline", "no-cmd6", "stage4", "stage1", "stage2", "stage3", "err-7"), name)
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
        rc, out, err = self.run_cli("check-step", "--psn", "00000F14", "--step", "1", "--log", self.log)
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip().splitlines()[-1], "CHECKED: step 1 findings %d" % len([l for l in out.splitlines()
                                                                                        if l.startswith(("CANARY", "NOTE", "PREMISE"))]))
        bad = os.path.join(self.tmp, "w.log")
        with open(bad, "w") as handle:
            handle.write(identify_text(warnings="$40", clock=250000000))
        rc, out, err = self.run_cli("check-step", "--psn", "00000F14", "--step", "1", "--log", bad)
        self.assertEqual(rc, 0, err)
        self.assertIn("CANARY: 00000F14 step 1", out)
        self.assertRegex(out.strip().splitlines()[-1], r"^CHECKED: step 1 findings [1-9]")

    def test_facts_always_print_something(self):
        rc, out, _ = self.run_cli("facts", "--step", "1", "--log", os.path.join(self.tmp, "nonexistent.log"))
        self.assertEqual(rc, 0)
        self.assertIn("readable=0", out)

    def test_an_os_error_is_one_line_on_both_streams_and_exit_2(self):
        rc, out, err = self.run_cli("check-step", "--psn", "00000F14", "--step", "1", "--log", self.log,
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
        rc, out, err = self.run_cli("check-step", "--psn", "00000F14", "--step", "1", "--log", self.log, "--expect", wrong)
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


# --- the performance benchmark's transcripts ---------------------------------------------------------

PERF_DOC = os.path.join(ROOT, "DOCs", "SD-CARD-PERFORMANCE.md")
BENCH_SRC = os.path.join(ROOT, "src", "UTILS", "SD_performance_benchmark.spin2")
AMAZON_CARD = {"mid": "$AD", "pnm": "USD00", "prv": "2.0", "psn": "$35841E2E", "mdt": "2025/7"}


def bench_card(card=None, drv="1.8.0", sysclk=350000000, spi_hz=25000000):
    c = dict(AMAZON_CARD, **(card or {}))
    return ("CATALOG-CARD: tool=performance_benchmark drv=%s mid=%s pnm=%s prv=%s psn=%s mdt=%s sysclk=%d spi_hz=%d"
            % (drv, c["mid"], c["pnm"], c["prv"], c["psn"], c["mdt"], sysclk, spi_hz))


def bench_row(op, size, kbps, run=1, arm="std", spi_hz=25000000, kbps_printed=None, retries=0):
    """A CATALOG-ROW whose avg_us gives kbps through the benchmark's own arithmetic (bytes * 1000 // avg_us)."""
    avg = size * 1000 // kbps
    printed = size * 1000 // avg if kbps_printed is None else kbps_printed
    return ("CATALOG-ROW: instr=throughput run=%d op=%s bytes=%d avg_us=%d min_us=%d max_us=%d kbps=%d pct_bus=10 "
            "limiter=mixed spi_hz=%d crc_val=1 crc_retries=%d crc_mismatch=0 arm=%s"
            % (run, op, size, avg, avg - 1, avg + 1, printed, spi_hz, retries, arm))


SEALED_300 = "a" * 32
SEALED_250 = "b" * 32


def binary_stamp(md5):
    """The line run_test.sh appends to the transcript it keeps (run_test.sh: '[SYSTEM] run_test.sh BINARY md5=...')."""
    return "[SYSTEM] run_test.sh BINARY md5=%s file=SD_performance_benchmark.bin\n" % md5


def bench_text(figures, card=None, with_card=True, end=True, extra=(), drop=None, md5=SEALED_300, **row_kw):
    lines = ["Driver version: 1.8.0"]
    if with_card:
        lines.append(bench_card(card))
    for (column, op, size, _), kbps in zip(CG.PERF_COLUMNS, figures):
        if column != drop:
            lines.append(bench_row(op, size, kbps, **row_kw))
    lines.extend(extra)
    if end:
        lines.append("END_SESSION")
    return cog(lines) + (binary_stamp(md5) if md5 else "")


def published_row(serial, mhz):
    """The six KB/s cells of one card's row at one clock, read from DOCs/SD-CARD-PERFORMANCE.md itself."""
    with open(PERF_DOC, encoding="utf-8") as handle:
        for line in handle:
            if serial in line and ("| %d |" % mhz) in line:
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                return cells[-6:]
    raise AssertionError("no %d MHz row for %s in %s" % (mhz, serial, PERF_DOC))


class PerformanceFigures(unittest.TestCase):
    """The figures command: published figures computed from benchmark transcripts, and the refusals."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="perffig_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.out = os.path.join(self.tmp, "figures.md")

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as handle:
            handle.write(text)
        return path

    def run_cli(self, *paths):
        proc = subprocess.run([sys.executable, "-I", os.path.join(HERE, "catalog_generate.py"), "figures",
                               "--out", self.out] + list(paths),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        return proc.returncode, proc.stdout, proc.stderr

    def test_transcripts_that_are_not_one_build_are_refused(self):
        figures = [1386, 774, 2425, 2305, 1245, 846]
        other = {"psn": "$00000F14", "pnm": "ASTC", "mid": "$12"}
        a = self.write("a.log", bench_text(figures))
        cases = {
            "no stamp": ([self.write("n.log", bench_text(figures, md5=None))], "no binary md5 is stamped"),
            "two stamps in one": ([self.write("t.log", bench_text(figures) + binary_stamp("c" * 32))], "binary md5s"),
            "two builds at one clock": ([a, self.write("d.log", bench_text(figures, card=other, md5="d" * 32))],
                                        "not all one build"),
            "not the sealed build": ([a, "--sealed-md5", "e" * 32], "not the sealed build"),
        }
        for what, (args, phrase) in cases.items():
            rc, out, _ = self.run_cli(*args)
            self.assertEqual(rc, 2, (what, out))
            self.assertIn(phrase, out, what)
            self.assertFalse(os.path.exists(self.out), what)
        # one build per clock is the rule: another clock is another binary, and the sealed set names both
        b250 = self.write("b250.log", bench_text(figures, card=other, md5=SEALED_250).replace("sysclk=350000000", "sysclk=250000000"))
        rc, out, err = self.run_cli(a, b250, "--sealed-md5", SEALED_300, "--sealed-md5", SEALED_250)
        self.assertEqual(rc, 0, out + err)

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
        shutil.copy(PERF_DOC, doc)
        return cards, doc

    def run_write(self, cards, doc, *paths):
        proc = subprocess.run([sys.executable, "-I", os.path.join(HERE, "catalog_generate.py"), "figures", "--out", self.out,
                               "--write", "--cards-dir", cards, "--perf-doc", doc] + list(paths),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        return proc.returncode, proc.stdout, proc.stderr

    def test_write_is_refused_without_the_archive_and_the_document_is_unchanged(self):
        cards, doc = self.make_doc(archive=False)
        before = open(doc, encoding="utf-8").read()
        rc, out, err = self.run_write(cards, doc, self.write("a.log", bench_text([1386, 774, 2425, 2305, 1245, 846])))
        self.assertEqual(rc, 3, out + err)
        self.assertIn("REFUSED: --write needs the archive", err)
        self.assertEqual(open(doc, encoding="utf-8").read(), before)
        # a refused transcript touches the document no more than the archive refusal does
        cards, doc = self.make_doc(archive=True)
        before = open(doc, encoding="utf-8").read()
        rc, out, _ = self.run_write(cards, doc, self.write("n.log", bench_text([1, 1, 1, 1, 1, 1], with_card=False)))
        self.assertEqual(rc, 2, out)
        self.assertEqual(open(doc, encoding="utf-8").read(), before)

    def test_write_replaces_the_section_6_table_and_nothing_else(self):
        cards, doc = self.make_doc(archive=True)
        before = open(doc, encoding="utf-8").read()
        figures = [int(c.replace(",", "")) for c in published_row("SN:$3584_1E2E", 350)]
        log = self.write("a.log", bench_text(figures))
        rc, out, err = self.run_write(cards, doc, log)
        self.assertEqual(rc, 0, out + err)
        after = open(doc, encoding="utf-8").read()
        head, _, rest = before.partition("| Rank | Card / Designator |")
        self.assertTrue(after.startswith(head))                                   # everything before the table is as it was
        tail = before.split("| | `Class 4, U0, V0, SPI 25 MHz  [P2FMTER]` | 250 | **55** |")[1].split("\n", 1)[1]
        self.assertTrue(after.endswith(tail))                                     # and everything after it
        self.assertNotIn("| Rank | Card / Designator |", after)
        self.assertIn(CG.FIGURES_BEGIN, after)
        self.assertIn("| `$AD_USD00_2.0_35841E2E_202507` | 350 | **100** | 1,386 | 774 | 2,425 | 2,305 | 1,245 | 846 | a.log |", after)
        # a second write replaces the generated block, between its markers, and leaves one block
        rc, out, err = self.run_write(cards, doc, self.write("b.log", bench_text([1000, 500, 2000, 2000, 1000, 500])))
        self.assertEqual(rc, 0, out + err)
        again = open(doc, encoding="utf-8").read()
        self.assertEqual(again.count(CG.FIGURES_BEGIN), 1)
        self.assertNotIn("a.log", again)
        self.assertIn("| 1,000 | 500 | 2,000 | 2,000 | 1,000 | 500 | b.log |", again)
        self.assertTrue(again.startswith(head) and again.endswith(tail))

    def test_a_published_figure_is_reproduced_from_a_transcript(self):
        # the Amazon Basics card's 350 MHz row, as the published document prints it
        cells = published_row("SN:$3584_1E2E", 350)
        figures = [int(c.replace(",", "")) for c in cells]
        rc, out, err = self.run_cli(self.write("amazon_350.log", bench_text(figures)))
        self.assertEqual(rc, 0, out + err)
        row = [l for l in out.splitlines() if l.startswith("| `$AD_USD00_2.0_35841E2E_202507`")]
        self.assertEqual(len(row), 1, out)
        generated = [c.strip() for c in row[0].strip().strip("|").split("|")]
        self.assertEqual(generated[3:9], cells)               # the six KB/s cells, digit for digit and comma for comma
        self.assertEqual(generated[1], "350")
        self.assertEqual(generated[2], "**100**")             # alone at its clock, it is the best card in every column
        self.assertTrue(os.path.isfile(self.out))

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
        other = {"psn": "$00000F14", "pnm": "ASTC", "mid": "$12"}
        rc, out, err = self.run_cli(self.write("best.log", bench_text(best)),
                                    self.write("half.log", bench_text(half, card=other)))
        self.assertEqual(rc, 0, out + err)
        self.assertIn("| `$AD_USD00_2.0_35841E2E_202507` | 350 | **100** |", out)
        self.assertIn("| `$12_ASTC_2.0_00000F14_202507` | 350 | **50** |", out)
        # the weights add to 100, so one column at half costs exactly its weight's half
        mixed = list(best)
        mixed[0] = 500                                          # File Rd, weight 25
        rc, out, _ = self.run_cli(self.write("best.log", bench_text(best)), self.write("mixed.log", bench_text(mixed, card=other)))
        self.assertIn("| `$12_ASTC_2.0_00000F14_202507` | 350 | **88** |", out)   # 100 - 12.5, half up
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
        with open(self.expect, "w") as handle:
            json.dump({"cards": {NEW_PSN: {"name": "fixture", "flags": {}}, "00000F98": {"name": "fx", "flags": {"never_format": True}},
                                 "00000F14": {"name": "violet", "flags": {}}}}, handle)
        with open(CARDS_TABLE, "rb") as handle:
            self.table_before = handle.read()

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
        self.assertIn("BYTE    $12, $34, $56, $41, $53, $54, $43, $00, $00, $00, $0F, $99", text)
        self.assertIn("BYTE    EXPECT_YES, DATA_CRC_REAL, EXPECT_NO, EXPECT_YES, CLASS_SDXC, MAY_FORMAT", text)
        self.assertIn("CARD-ID $12_ASTC_2.0_00000F99_202306", text)
        self.assertIn("CARD_COUNT to 5", text)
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
        text = "\n".join(l for l in text.splitlines() if "op=capability" not in l and "REG-OCR" not in l and "REG-CSD" not in l) + "\n"
        rc, out, err = self.run_rows(self.write("c.log", text))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("BYTE    EXPECT_UNKNOWN, EXPECT_UNKNOWN, EXPECT_UNKNOWN, EXPECT_UNKNOWN, CLASS_UNKNOWN, MAY_FORMAT", open(self.out).read())
        for column in ("command CRC", "data CRC", "CMD23", "high speed", "class"):
            self.assertIn("UNKNOWN: PSN %s %s:" % (NEW_PSN, column), out)

    def test_a_card_the_expectation_table_does_not_know_is_held_from_formatting(self):
        rc, out, err = self.run_rows(self.write("c.log", new_card_census(psn="00000F97")))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("CLASS_SDXC, NEVER_FORMAT", open(self.out).read())
        self.assertIn("UNKNOWN: PSN 00000F97 never format", out)

    def test_a_dummy_crc_card_and_a_declining_card_are_read_from_their_rows(self):
        rc, out, err = self.run_rows(self.write("c.log", new_card_census(hs_ok=0, hs_err=0, active=0, warnings=4, caps=10)))
        self.assertEqual(rc, 0, (out, err))
        # caps $0A: command CRC yes, CMD23 yes; warnings $04: dummy data CRC; the card declined high speed
        self.assertIn("BYTE    EXPECT_YES, DATA_CRC_DUMMY, EXPECT_YES, EXPECT_NO, CLASS_SDXC, MAY_FORMAT", open(self.out).read())

    def test_a_failed_negotiation_is_unknown_not_no(self):
        rc, out, err = self.run_rows(self.write("c.log", new_card_census(hs_ok=0, hs_err=-7, active=0, trace="verify_failed")))
        self.assertEqual(rc, 0, (out, err))
        self.assertIn("EXPECT_NO, EXPECT_UNKNOWN, CLASS_SDXC", open(self.out).read())
        self.assertIn("UNKNOWN: PSN %s high speed" % NEW_PSN, out)

    def test_refuses_a_transcript_with_no_cid(self):
        text = "\n".join(l for l in new_card_census().splitlines() if "REG-CID" not in l) + "\n"
        self.assertIn("no REG-CID", self.refused(self.write("nocid.log", text)))

    def test_refuses_an_empty_and_a_cid_less_identify(self):
        self.assertIn("no REG-CID", self.refused(self.write("empty.log", "")))
        self.assertIn("no REG-CID", self.refused(self.write("ident.log", identify_text())))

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
        b = self.write("b.log", new_card_census(warnings=4))
        out = self.refused(a, b)
        self.assertIn("different rows", out)
        self.assertIn("data CRC", out)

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
        self.assertIn("set CARD_COUNT to 6", text)
        self.assertIn("CLASS_SDXC, NEVER_FORMAT", text)             # 00000F98 carries the never-format flag in the fixture table

    def table_with(self, answers_line):
        """A scratch copy of the real table whose first record carries answers_line."""
        text = open(CARDS_TABLE).read()
        old = "                BYTE    EXPECT_YES, DATA_CRC_REAL, EXPECT_NO, EXPECT_YES, CLASS_SDXC, MAY_FORMAT\n"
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
        out = self.refused(self.write("v.log", census_text(hs_ok=0, hs_err=0, active=0, warnings=4, caps=10)))
        self.assertIn("already in isp_rt_cards.spin2 with different values", out)
        self.assertIn("data CRC: table DATA_CRC_REAL", out)
        self.assertIn("census DATA_CRC_DUMMY", out)
        self.assertIn("CMD23: table EXPECT_NO", out)
        self.assertIn("high speed: table EXPECT_YES", out)
        self.assertIn("isp_rt_cards.spin2:", out)

    def test_the_difference_is_found_in_a_scratch_table_too(self):
        table = self.table_with("EXPECT_YES, DATA_CRC_DUMMY, EXPECT_NO, EXPECT_YES, CLASS_SDXC, MAY_FORMAT")
        out = self.refused(self.write("v.log", census_text()), table=table)
        self.assertIn("data CRC: table DATA_CRC_DUMMY", out)

    def test_a_malformed_table_is_refused(self):
        path = os.path.join(self.tmp, "t.spin2")
        with open(path, "w") as handle:
            handle.write("DAT { the table }\n  cardTable BYTE $12, $34\nDAT { names }\n")
        self.assertIn("12 $hh bytes", self.refused(self.write("c.log", new_card_census()), table=path))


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
                               "recovery: state 0 runs 0 rung reached 0 recovered at 0 in 0 ms, L2 saw 0, L5 0"]),
        "format_ok.log": cog(["Sectors/cluster: 32", "FORMAT SUCCESSFUL"]),
        "format_fail.log": cog(["FORMAT FAILED"]),
        "suite_pass.log": cog(suite_pass),
        "suite_fail.log": cog(suite_fail),
        "suite_hang.log": cog(suite_hang),
        "census_yes.log": census_text(),
        "census_decline.log": census_text(hs_ok=0, hs_err=0, active=0),
        "census_spec0.log": census_text(hs_ok=0, hs_err=0, active=0).replace(VIOLET["SCR"], "$00 $85 $00 $00 $00 $00 $00 $00"),
        "suite_fail_other.log": cog(["* Test #9: Something else", "   -> FAIL", "* 2 Tests - Pass: 1, Fail: 1"]),
        "load_ok.log": load_text(),
        "load_skipped.log": load_text(skipped="switched=0 err=0 spi_hz=25000000"),
        "cap_ok.log": cap_text(),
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
