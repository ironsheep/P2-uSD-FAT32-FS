#!/usr/bin/env python3
"""Tests for card_gate.py.

Run:  python3 -I tools/test_card_gate.py

The log lines are cut from real SD_card_census transcripts (tools/logs/census_drawer35_260824.log): the pnut-term-ts
timestamp, the 'Cog0' prefix and a REG-CID line of 16 $hh bytes. The cards are the real unknown card of that log (a
valid CID that no table row holds), the $0000_0E2F row of isp_rt_cards.spin2 with its CRC-7 byte recomputed, and
corruptions of those. The transcript, step-1 and same-as cases run the command line, so their exit codes are what
run_regression.sh and catalog_pass.sh see; the vector and rule cases call verdict(), judge() and judge_card() directly.
"""

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(HERE, "card_gate.py")

spec = importlib.util.spec_from_file_location("card_gate", GATE)
CG = importlib.util.module_from_spec(spec)
sys.modules["card_gate"] = CG
spec.loader.exec_module(CG)

sys.path.insert(0, HERE)
import gen_card_vectors as GV  # noqa: E402

# A catalog card whose CID no table row holds (valid CRC-7): the PNY 16 GB $01CD_5CF5, whose candidate row is withheld.
UNKNOWN = "$27 $50 $48 $53 $44 $31 $36 $47 $30 $01 $CD $5C $F5 $01 $28 $1F"
# The $0000_0E2F row's key (CID bytes 0-14, from isp_rt_cards.spin2) before its CRC-7 byte.
E2F_KEY = [0x12, 0x34, 0x56, 0x41, 0x53, 0x54, 0x43, 0x00, 0x20, 0x00, 0x00, 0x0E, 0x2F, 0x01, 0x76]


def with_crc(key):
    return list(key) + [(CG.cg.crc7(key) << 1) | 1]


def hexline(raw):
    return " ".join("$%02X" % x for x in raw)


def log_text(cid_text=None, extra=()):
    """A census transcript's head: the download lines, the CLOCK line, the REG-CID line (when given), then the rest."""
    lines = [
        "[2026-11-20T10:00:00.100] [SYSTEM] Download completed successfully: SD_card_census.bin",
        "[2026-11-20T10:00:00.400] Cog0    CLOCK: 320000000",
    ]
    if cid_text is not None:
        lines.append("[2026-11-20T10:00:00.500] Cog0    REG-CID: " + cid_text)
    lines.extend(extra)
    lines.append("[2026-11-20T10:00:09.000] Cog0    END_SESSION")
    return "\n".join(lines) + "\n"


class CardGate(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.dir.cleanup()

    def gate(self, text, *more):
        path = os.path.join(self.dir.name, "census.log")
        with open(path, "w", encoding="latin-1") as handle:
            handle.write(text)
        done = subprocess.run([sys.executable, "-I", GATE, path] + list(more), capture_output=True, text=True)
        self.assertEqual(done.stderr, "")
        self.assertEqual(len(done.stdout.splitlines()), 1, done.stdout)
        return done.returncode, done.stdout

    def test_unknown_card_with_valid_crc_is_permitted(self):
        code, out = self.gate(log_text(UNKNOWN))
        self.assertEqual(code, 0, out)
        self.assertIn("PERMITTED", out)
        self.assertIn("MID $27", out)

    def test_e2f_row_is_refused(self):
        code, out = self.gate(log_text(hexline(with_crc(E2F_KEY))))
        self.assertEqual(code, 1, out)
        self.assertIn("REFUSED", out)
        self.assertIn("PSN $0000_0E2F", out)
        self.assertIn("never-format row", out)

    def test_near_miss_is_refused(self):
        key = list(E2F_KEY)
        key[9:13] = [0x00, 0x00, 0x0E, 0x30]      # another serial number: bytes 0-7 still equal, CRC-7 recomputed
        code, out = self.gate(log_text(hexline(with_crc(key))))
        self.assertEqual(code, 1, out)
        self.assertIn("near miss", out)

    def test_bad_crc7_is_refused(self):
        raw = [int(t[1:], 16) for t in UNKNOWN.split()]
        raw[15] ^= 0x02
        code, out = self.gate(log_text(hexline(raw)))
        self.assertEqual(code, 1, out)
        self.assertIn("CRC-7", out)

    def test_missing_end_bit_is_refused(self):
        raw = [int(t[1:], 16) for t in UNKNOWN.split()]
        raw[15] &= 0xFE
        code, out = self.gate(log_text(hexline(raw)))
        self.assertEqual(code, 1, out)

    def test_all_zero_cid_is_refused(self):
        code, out = self.gate(log_text(hexline([0] * 16)))
        self.assertEqual(code, 1, out)
        self.assertIn("all zero", out)

    def test_log_without_cid_line_cannot_be_judged(self):
        code, out = self.gate(log_text(None))
        self.assertEqual(code, 2, out)
        self.assertIn("CANNOT JUDGE", out)

    def test_damaged_cid_line_cannot_be_judged(self):
        code, out = self.gate(log_text(" ".join(UNKNOWN.split()[:15])))
        self.assertEqual(code, 2, out)

    def test_two_different_cards_cannot_be_judged(self):
        second = "[2026-11-20T10:00:05.000] Cog0    REG-CID: " + hexline(with_crc(E2F_KEY))
        code, out = self.gate(log_text(UNKNOWN, extra=(second,)))
        self.assertEqual(code, 2, out)

    def test_same_card_twice_is_one_card(self):
        again = "[2026-11-20T10:00:05.000] Cog0    REG-CID: " + UNKNOWN
        code, out = self.gate(log_text(UNKNOWN, extra=(again,)))
        self.assertEqual(code, 0, out)

    def test_missing_log_cannot_be_judged(self):
        done = subprocess.run([sys.executable, "-I", GATE, os.path.join(self.dir.name, "none.log")], capture_output=True, text=True)
        self.assertEqual(done.returncode, 2)

    def test_unreadable_table_cannot_be_judged(self):
        code, out = self.gate(log_text(UNKNOWN), "--table", os.path.join(self.dir.name, "none.spin2"))
        self.assertEqual(code, 2, out)

    # --- a transcript of SD_card_identify, the program the gate runs now -------------------------------------------------

    IDENTIFY_SOURCE = os.path.join(HERE, "..", "src", "UTILS", "SD_card_identify.spin2")
    # the machine-line emitter the identify prints through: the REG lines' format strings are built there
    LINES_SOURCE = os.path.join(HERE, "..", "src", "UTILS", "isp_machine_lines.spin2")

    def identify_log(self, cid_text=None, cid_status=0):
        """The lines SD_card_identify prints around the CID, in its order and its format: the CLOCK line, the init lines, the
        REG-CID line straight after the read (or CID-READ: status=<n> when the read failed), the registers, the result and the
        closing self-check."""
        stamp = "[2026-11-20T10:00:%02d.000] Cog0    "
        lines = ["CLOCK: 300000000",
                 "init replies: CMD12 $FF, CMD0 tries 1 replies $FFFF_FF01 last $01, probe $0000_0000",
                 "init notes: count 0, last cause 0 on CMD0 byte $00, busy waits before a command 0"]
        lines.append("  REG-CID: " + cid_text if cid_status == 0 else "CID-READ: status=%d" % cid_status)
        lines += ["  REG-SCR: $02 $C5 $84 $83 $00 $00 $00 $00",
                  "ID-READ: cid=%d scr=0 csd=0 sdstatus=0 sector0=0 vbr=0 mid_match=1" % cid_status,
                  "IDENTIFY-RESULT: answers=%d init_status=0" % (1 if cid_status == 0 else 0),
                  "STOP: status=0 crc_on_after_stop=0", "instrument ok", "END_SESSION"]
        return "\n".join(stamp % n + line for n, line in enumerate(lines)) + "\n"

    def test_the_identify_prints_the_lines_this_test_builds(self):
        with open(self.IDENTIFY_SOURCE, encoding="utf-8") as handle:
            src = handle.read()
        with open(self.LINES_SOURCE, encoding="utf-8") as handle:
            lines_src = handle.read()
        for literal in ('@"  REG-%s:"', '@" $%.2x"'):
            self.assertIn(literal, lines_src)
        self.assertIn("lines.regHex(p_label, p_bytes, byteCnt)", src)
        for literal in ('@"CID-READ: status=%d"', '@"IDENTIFY-RESULT: answers=%d init_status=%d"'):
            self.assertIn(literal, src)
        self.assertIn('emitRegHex(@"CID", @cid_buf, CID_BYTES)', src)

    def test_an_identify_transcript_with_a_good_cid_is_permitted(self):
        code, out = self.gate(self.identify_log(UNKNOWN))
        self.assertEqual(code, 0, out)
        self.assertIn("PERMITTED", out)
        self.assertIn("MID $27", out)

    def test_an_identify_transcript_with_a_failed_cid_read_cannot_be_judged(self):
        code, out = self.gate(self.identify_log(cid_status=-7))
        self.assertEqual(code, 2, out)
        self.assertIn("no REG-CID", out)

    def test_an_identify_transcript_with_a_damaged_or_never_format_cid_is_refused(self):
        raw = [int(t[1:], 16) for t in UNKNOWN.split()]
        raw[15] ^= 0x02
        code, out = self.gate(self.identify_log(hexline(raw)))
        self.assertEqual(code, 1, out)
        code, out = self.gate(self.identify_log(hexline(with_crc(E2F_KEY))))
        self.assertEqual(code, 1, out)
        self.assertIn("never-format row", out)

    # --- the vectors both sides answer ------------------------------------------------------------------------------------

    def judged(self, table, cid):
        """card_gate's answer to a vector: (expect, word), word "" for a permit."""
        if table == GV.REAL:
            code, word, _ = CG.verdict(cid, CG.cg.parse_cards_table(CG.cg.CARDS_TABLE_PATH))
        else:
            code, word, _ = CG.verdict_bytes(cid, self.tables[table][1])
        return (GV.REFUSE if code == CG.REFUSE else GV.PERMIT), word

    def setUp_vectors(self):
        self.tables, self.vectors = GV.load()

    def test_every_vector_gets_its_answer_and_its_word_from_verdict(self):
        self.setUp_vectors()
        wrong = []
        for name, expect, table, cid, word in self.vectors:
            got = self.judged(table, cid)
            if got != (expect, word):
                wrong.append("%s: %s, the file says %s" % (name, got, (expect, word)))
        self.assertEqual(wrong, [])

    def test_judge_and_judge_bytes_answer_as_verdict(self):
        self.setUp_vectors()
        for name, expect, table, cid, word in self.vectors:
            if table == GV.REAL:
                records = CG.cg.parse_cards_table(CG.cg.CARDS_TABLE_PATH)
                self.assertEqual(CG.judge(cid, records), (CG.verdict(cid, records)[0], CG.verdict(cid, records)[2]), name)
            else:
                blob = self.tables[table][1]
                self.assertEqual(CG.judge_bytes(cid, blob), (CG.verdict_bytes(cid, blob)[0], CG.verdict_bytes(cid, blob)[2]), name)

    def test_every_real_table_vector_gets_its_answer_from_the_command_line(self):
        self.setUp_vectors()
        for name, expect, table, cid, word in self.vectors:
            if table != GV.REAL:
                continue
            code, out = self.gate(log_text(hexline(cid)))
            self.assertEqual(code, expect, "%s: %s" % (name, out))

    def test_every_word_and_every_override_has_a_vector(self):
        self.setUp_vectors()
        words = {v[4] for v in self.vectors}
        self.assertEqual(words, set(CG.WORDS) | {""})
        by_name = {v[0]: v for v in self.vectors}
        expected = {
            # bad-table: no row, a size that is not whole (either way, and before the CID), no never-format row
            "empty_table_valid": "bad-table", "short_table_may_row": "bad-table", "long_table_may_row": "bad-table",
            "short_table_zero_cid": "bad-table", "no_never_row": "bad-table",
            # bytes 0-14 all equal: unread, then bad-crc, then degenerate, before a table with no never-format row
            "all_zero": "unread", "no_never_row_zero_cid": "unread", "zeros_then_03": "bad-crc",
            "all_ff_end_bit_clear": "bad-crc", "zeros_then_one": "degenerate", "all_ff": "degenerate",
            # the never-format key, whatever byte 15 and any MAY_FORMAT row say
            "row_unmarked_0E2F": "never-format-row", "crc_wrong_0E2F": "never-format-row",
            "dup_may_above_never": "never-format-row", "stored_on_0E2F_key": "never-format-row",
            # its serial number, before the distance and the CRC-7, and whatever an exact row says
            "flip_0E2F_byte0": "never-format-psn", "flip_0E2F_byte0_crc_fails": "never-format-psn",
            "psn_0E2F_other_card": "never-format-psn", "psn_exact_may_row": "never-format-psn",
            # the distance, wherever the bits fall, before the CRC-7, and whatever an exact row says
            "misread_0E2F_1bit_crc_fails": "near-miss", "misread_0E2F_3bit_spanning": "near-miss",
            "misread_0E2F_3bit_ends": "near-miss", "misread_0E2F_5bit": "near-miss", "close_exact_may_row": "near-miss",
            "stored_near_0E2F": "near-miss", "violet_toward_twin_1bit": "near-miss",
            # the boundary: 6 bits off and not the same model is a valid unknown card; the same model is a near miss
            "far_0E2F_6bit": "", "model_0E2F_6bit": "near-miss",
            # the rules an exact MAY_FORMAT row clears: CRC-7, manufacturer ID, the near miss by model, each alone
            "stored_exact_may_row": "", "mid00_exact_may_row": "", "midff_exact_may_row": "", "stored_mid00_exact": "",
            "share_may_row": "", "row_violet_0F14": "",
            # and not when the near miss by model comes with a failed CRC-7 or a manufacturer ID of $00 or $FF
            "model_stored_exact": "bad-crc", "model_mid00_exact": "degenerate",
            # the bytes-all-equal rule an exact row never clears
            "stuck_bytes_may_row": "degenerate", "stored_stuck_exact": "bad-crc",
            # with no exact row: bad-crc, then degenerate, then the near miss by model
            "crc_wrong_violet": "bad-crc", "share_near_miss_crc_wrong": "bad-crc", "model_mid00_unknown": "degenerate",
            "mid_00_otherwise_ok": "degenerate", "share_near_miss": "near-miss",
        }
        for name, word in expected.items():
            self.assertIn(name, by_name)
            self.assertEqual(by_name[name][4], word, name)

    def test_the_vectors_cover_what_the_gate_must_decide(self):
        self.setUp_vectors()
        names = {v[0] for v in self.vectors}
        for needed in ("row_violet_0F14", "row_gigastone_8gb", "row_unmarked_0E2F", "row_lexar_red",
                       "row_lerdisk_01F4", "row_cloudisk_1680", "row_cloudisk_19B39",
                       "row_lexar_silver_D3B0", "row_amazon_35841E2E", "row_lexar_blue_0F1E",
                       "row_sandisk_ind_C0A1",
                       "near_0E2F_byte8", "near_0E2F_byte13", "near_0E2F_byte14", "flip_0E2F_byte0", "flip_0E2F_byte7",
                       "all_ff", "zeros_then_one", "zero_byte_row", "zero_byte_psn", "dup_may_above_never",
                       "empty_table_valid", "short_table_may_row", "no_never_row", "share_may_row",
                       "stored00_0E2F", "stored00_near_0E2F", "stored_on_0E2F_key", "stored_on_0E2F_crc_valid",
                       "stored_near_0E2F", "stored_mid00_near_miss", "stored_stuck_exact"):
            self.assertIn(needed, names)
        for psn in ("01F4", "1680", "19B39"):                   # each counterfeit row, every byte changed once
            for pos in range(16):
                self.assertIn("cf_%s_byte%d" % (psn, pos), names)
        by_name = {v[0]: v for v in self.vectors}
        self.assertEqual(by_name["all_ff"][3], [0xFF] * 16)
        self.assertEqual(by_name["zeros_then_one"][3], [0] * 15 + [1])
        never_at = CG.cg.CARD_RECORD_BYTES - 1
        self.assertEqual(self.tables[by_name["zero_byte_row"][2]][1][never_at], 0)     # a scratch row whose never-format byte is 0
        self.assertEqual(by_name["zero_byte_row"][3][:14], by_name["zero_byte_psn"][3][:14])
        self.assertNotEqual(by_name["zero_byte_row"][3][14], by_name["zero_byte_psn"][3][14])

    def test_each_recorded_row_vector_is_the_table_row_with_its_recorded_byte_15(self):
        self.setUp_vectors()
        rows = [key for key, _, _ in CG.cg.parse_cards_table(CG.cg.CARDS_TABLE_PATH)]
        recorded = {v[0]: v[3] for v in self.vectors if v[0].startswith("row_")}
        self.assertEqual([tuple(cid) for cid in recorded.values()], rows)
        stored = {psn: cid for psn, cid in self.catalog_cids().items() if psn in self.STORED_BYTE15_ROWS}
        for cid in recorded.values():
            psn = "%08X" % CG.cid_psn(cid)
            if psn in self.STORED_BYTE15_ROWS:
                self.assertEqual(cid, stored[psn], "the row of PSN %s is catalog_expect.json's stored CID" % psn)
                self.assertNotEqual(cid[15], (CG.cg.crc7(cid[:15]) << 1) | 1)
            else:
                self.assertEqual(cid[15], (CG.cg.crc7(cid[:15]) << 1) | 1)

    def test_the_apparatus_copy_of_the_vectors_is_current(self):
        self.assertEqual(GV.block_in(), GV.block())
        done = subprocess.run([sys.executable, "-I", os.path.join(HERE, "gen_card_vectors.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_an_edited_vector_file_makes_the_copy_stale(self):
        with open(GV.VECTORS_PATH, encoding="utf-8") as handle:
            text = handle.read()
        edited = os.path.join(self.dir.name, "edited.txt")
        with open(edited, "w", encoding="utf-8") as handle:
            handle.write(text.replace("vec all_ff               REFUSE:degenerate", "vec all_ff               REFUSE:bad-crc   ", 1))
        self.assertNotEqual(GV.block(edited), GV.block_in())

    def test_a_vector_without_its_word_is_refused(self):
        with open(GV.VECTORS_PATH, encoding="utf-8") as handle:
            text = handle.read()
        for bad in ("REFUSE ", "REFUSE:nearmiss ", "REFUSE: "):
            edited = os.path.join(self.dir.name, "bad.txt")
            with open(edited, "w", encoding="utf-8") as handle:
                handle.write(text.replace("REFUSE:degenerate", bad.rstrip() + " ", 1))
            with self.assertRaises(GV.VectorsRefused):
                GV.load(edited)

    # --- one definition on both sides: the words, the distance, and the table it permits ----------------------------------

    def cards_source(self):
        with open(CG.cg.CARDS_TABLE_PATH, encoding="utf-8") as handle:
            return handle.read()

    def test_the_words_are_isp_rt_cards_own_in_its_order_and_its_header_lists_each(self):
        import re
        src = self.cards_source()
        dat = re.findall(r'^\s*tok\w+\s+BYTE\s+"([a-z-]+)", 0', src, re.M)
        self.assertEqual(tuple(dat), CG.WORDS)
        self.assertEqual(GV.WORDS, CG.WORDS)
        header = src.split("WHY A CARD IS REFUSED.", 1)[1].split("WHAT A SUITE STATES", 1)[0]
        for word in CG.WORDS:
            self.assertRegex(header, r"''\s+%s \.+" % re.escape(word), word)

    def test_the_near_miss_distance_is_isp_rt_cards_constant(self):
        import re
        m = re.search(r"^\s*NEAR_MISS_BITS\s*=\s*(\d+)", self.cards_source(), re.M)
        self.assertIsNotNone(m)
        self.assertEqual(int(m.group(1)), CG.NEAR_MISS_BITS)

    def test_key_distance_counts_bits(self):
        violet = [0x12, 0x34, 0x56, 0x41, 0x53, 0x54, 0x43, 0x00, 0x20, 0x00, 0x00, 0x0F, 0x14, 0x01, 0x76, 0x4D]
        self.assertEqual(CG.key_distance(violet, with_crc(E2F_KEY)), 6)       # byte 11: 1 bit, byte 12: 5 bits
        self.assertEqual(CG.key_distance(violet, violet[:15] + [0x00]), 0)     # byte 15 is not counted
        self.assertEqual(CG.key_distance([0] * 16, [0xFF] * 16), 120)

    def never_keys(self):
        return [row for row, answers, _ in self.real_records() if answers["never format"] != "MAY_FORMAT"]

    def test_no_may_format_row_lies_within_the_distance_or_carries_a_never_format_serial_number(self):
        never = self.never_keys()
        self.assertTrue(never)
        for row, answers, line in self.real_records():
            if answers["never format"] != "MAY_FORMAT":
                continue
            for key in never:
                self.assertGreater(CG.key_distance(row, key), CG.NEAR_MISS_BITS, "table line %d" % line)
                self.assertNotEqual(tuple(row[9:13]), tuple(key[9:13]), "table line %d" % line)

    def test_every_catalog_card_that_may_be_written_is_outside_the_distance(self):
        # the threshold is the largest that permits every such card: one more bit would refuse the nearest
        import json
        with open(os.path.join(HERE, "catalog_expect.json"), encoding="utf-8") as handle:
            cards = json.load(handle)["cards"]
        never = self.never_keys()
        nearest = None
        for psn, card in cards.items():
            cid = card.get("identify", {}).get("cid")
            if not cid or (card.get("flags") or {}).get("never_format"):
                continue
            raw = [int(t[1:], 16) for t in cid.split()]
            bits = min(CG.key_distance(raw, key) for key in never)
            self.assertGreater(bits, CG.NEAR_MISS_BITS, "PSN %s is %d bits from a never-format key" % (psn, bits))
            nearest = bits if nearest is None else min(nearest, bits)
        self.assertEqual(nearest, CG.NEAR_MISS_BITS + 1)

    def test_every_misread_of_the_never_format_card_up_to_the_distance_is_refused(self):
        import random
        rng = random.Random(20261120)
        e2f = with_crc(E2F_KEY)
        records = self.real_records()
        for weight in range(1, CG.NEAR_MISS_BITS + 1):
            for _ in range(300):
                raw = list(e2f)
                for bit in rng.sample(range(120), weight):           # bytes 0-14
                    raw[bit // 8] ^= 0x80 >> (bit % 8)
                for byte15 in (e2f[15], (CG.cg.crc7(raw[:15]) << 1) | 1):   # the card's byte 15, and one that checks
                    raw[15] = byte15
                    code, word, why = CG.verdict(raw, records)
                    self.assertEqual(code, CG.REFUSE, "%s: %s" % (hexline(raw), why))
                    self.assertIn(word, ("never-format-psn", "near-miss"), hexline(raw))

    def test_the_gate_refuses_a_table_it_cannot_trust(self):
        cid = with_crc([0x70, 0x71, 0x72, 0x73, 0x74, 0x75, 0x76, 0x77, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17])
        self.assertEqual(CG.judge(cid, [])[0], CG.REFUSE)
        may_only = [(tuple(cid), {"never format": "MAY_FORMAT"}, 1)]
        self.assertEqual(CG.judge(cid, may_only)[0], CG.REFUSE)

    def test_the_fixture_card_is_really_not_in_the_table(self):
        raw = [int(t[1:], 16) for t in UNKNOWN.split()]
        keys = [key[:15] for key, _, _ in CG.cg.parse_cards_table(CG.cg.CARDS_TABLE_PATH)]
        self.assertNotIn(tuple(raw[:15]), keys)
        self.assertIn(tuple(E2F_KEY), keys)
        # the vector file's own unknown card: a MAY_FORMAT row would PERMIT it too, so only this check notices
        # when its card joins the table
        self.setUp_vectors()
        unknown_vec = [v for v in self.vectors if v[0] == "valid_unknown_card"]
        self.assertEqual(len(unknown_vec), 1)
        self.assertNotIn(tuple(unknown_vec[0][3][:15]), keys)

    # --- the manufacturer-ID rule ------------------------------------------------------------------------------------------

    G16 = [0x00, 0x34, 0x32, 0x53, 0x44, 0x31, 0x36, 0x47, 0x20, 0x00, 0x00, 0x03, 0xFB, 0x01, 0x92]

    def real_records(self):
        return CG.cg.parse_cards_table(CG.cg.CARDS_TABLE_PATH)

    def test_the_16gb_row_with_mid_00_is_permitted_by_its_exact_row(self):
        code, out = self.gate(log_text(hexline(with_crc(self.G16))))
        self.assertEqual(code, 0, out)
        self.assertIn("table row at line", out)
        self.assertIn("MID $00", out)

    def test_the_16gb_row_is_in_the_table_and_its_crc7_checks(self):
        keys = [key for key, _, _ in self.real_records()]
        self.assertIn(tuple(with_crc(self.G16)), keys)
        self.assertEqual(with_crc(self.G16)[15], 0xD5)

    def test_an_unknown_mid_00_or_ff_card_is_still_refused(self):
        for mid in (0x00, 0xFF):
            key = list(self.G16)
            key[0] = mid
            key[1] = 0x35                       # not the row's OID: no exact row
            code, out = self.gate(log_text(hexline(with_crc(key))))
            self.assertEqual(code, 1, out)
            self.assertIn("manufacturer ID", out)

    def test_a_one_bit_variant_of_the_mid_00_row_is_refused(self):
        key = list(self.G16)
        key[12] ^= 0x01
        code, out = self.gate(log_text(hexline(with_crc(key))))
        self.assertEqual(code, 1, out)

    def test_an_exact_may_row_never_wins_over_a_never_row_a_near_miss_a_crc_failure_or_stuck_bytes(self):
        may = (tuple(with_crc(self.G16)), {"never format": "MAY_FORMAT"}, 2)
        never_same = (tuple(with_crc(self.G16)), {"never format": "NEVER_FORMAT"}, 3)
        never_near = (tuple(with_crc(self.G16[:8] + [0x21, 0, 0, 3, 0xFC, 1, 0x92])), {"never format": "NEVER_FORMAT"}, 1)
        base = (tuple(with_crc([0x60] * 8 + [1, 2, 3, 4, 5, 6, 7])), {"never format": "NEVER_FORMAT"}, 9)
        cid = with_crc(self.G16)
        self.assertEqual(CG.judge(cid, [base, may])[0], CG.PERMIT)
        self.assertEqual(CG.judge(cid, [base, may, never_same])[0], CG.REFUSE)
        code, why = CG.judge(cid, [never_near, may])
        self.assertEqual(code, CG.REFUSE)
        self.assertIn("near miss", why)
        bad = list(cid)
        bad[15] ^= 0x02
        self.assertEqual(CG.judge(bad, [base, may])[0], CG.REFUSE)
        stuck = [0x55] * 15
        stuck_may = (tuple(with_crc(stuck)), {"never format": "MAY_FORMAT"}, 2)
        self.assertEqual(CG.judge(with_crc(stuck), [base, stuck_may])[0], CG.REFUSE)

    def test_a_non_mid_00_may_row_still_beats_a_near_miss_as_before(self):
        # the existing behaviour (share_may_row): only the manufacturer-ID rule is stricter
        may = (tuple(with_crc([0x61] * 8 + [0x21] * 7)), {"never format": "MAY_FORMAT"}, 2)
        never = (tuple(with_crc([0x61] * 8 + [1] * 7)), {"never format": "NEVER_FORMAT"}, 1)
        self.assertEqual(CG.judge(list(may[0]), [never, may])[0], CG.PERMIT)

    # --- a row that stores byte 15 as the card does: an exact 16-byte MAY_FORMAT match wins over the CRC-7 rule -------------

    def stored_row(self, key, byte15=0x00, symbol="MAY_FORMAT", line=2):
        return (tuple(list(key) + [byte15]), {"never format": symbol}, line)

    def test_each_counterfeit_row_is_permitted_by_its_whole_cid_from_the_command_line(self):
        for psn in sorted(self.STORED_BYTE15_ROWS):
            cid = self.catalog_cids()[psn]
            code, out = self.gate(log_text(hexline(cid)))
            self.assertEqual(code, 0, out)
            self.assertIn("equals all 16 bytes", out)

    def test_each_counterfeit_with_any_one_byte_changed_and_byte_15_failing_is_refused(self):
        records = self.real_records()
        for psn in sorted(self.STORED_BYTE15_ROWS):
            cid = self.catalog_cids()[psn]
            for pos in range(16):
                for mask in (0x01, 0x80, 0xFF):
                    changed = list(cid)
                    changed[pos] ^= mask
                    if changed[15] == (CG.cg.crc7(changed[:15]) << 1) | 1:
                        continue                                # a correctly read CID: the standing rule decides it
                    self.assertEqual(CG.judge(changed, records)[0], CG.REFUSE, "PSN %s byte %d ^ $%02X" % (psn, pos, mask))

    def test_a_counterfeits_key_with_its_crc7_byte_is_an_unknown_card_not_the_row(self):
        for psn in sorted(self.STORED_BYTE15_ROWS):
            cid = with_crc(self.catalog_cids()[psn][:15])
            code, why = CG.judge(cid, self.real_records())
            self.assertEqual(code, CG.PERMIT)
            self.assertIn("no never-format row", why)

    def test_a_stored_byte_15_row_never_wins_over_the_never_row_or_a_near_miss(self):
        near_key = list(E2F_KEY)
        near_key[12] = 0x30
        never = (tuple(with_crc(E2F_KEY)), {"never format": "NEVER_FORMAT"}, 9)
        on_key = self.stored_row(E2F_KEY)
        on_near = self.stored_row(near_key)
        for table in ([on_key, never], [never, on_key]):
            code, why = CG.judge(list(on_key[0]), table)
            self.assertEqual(code, CG.REFUSE)
            self.assertIn("never-format row", why)
        for table in ([on_near, never], [never, on_near]):
            code, why = CG.judge(list(on_near[0]), table)
            self.assertEqual(code, CG.REFUSE)
            self.assertIn("near miss", why)
        code, why = CG.judge(list(on_near[0]), [on_near, (tuple(with_crc(self.G16)), {"never format": "NEVER_FORMAT"}, 3)])
        self.assertEqual(code, CG.PERMIT, why)                  # the same row with no never-format row it is a near miss of

    def test_a_stored_byte_15_row_never_wins_over_stuck_bytes(self):
        base = (tuple(with_crc([0x60] * 8 + [1, 2, 3, 4, 5, 6, 7])), {"never format": "NEVER_FORMAT"}, 9)
        stuck = self.stored_row([0x55] * 15)
        self.assertEqual(CG.judge(list(stuck[0]), [base, stuck])[0], CG.REFUSE)
        zero = self.stored_row([0x00] * 15)
        self.assertEqual(CG.judge([0] * 16, [base, zero])[0], CG.REFUSE)

    # --- the PSN join and the floor ------------------------------------------------------------------------------------------

    def test_expect_psn_matching_the_cid_is_permitted(self):
        code, out = self.gate(log_text(hexline(with_crc(E2F_KEY[:9] + [0, 0, 0x0F, 0x14, 1, 0x76]))), "--expect-psn", "$0000_0F14")
        self.assertEqual(code, 0, out)

    def test_expect_psn_that_the_cid_does_not_carry_is_refused_as_a_join(self):
        code, out = self.gate(log_text(hexline(with_crc(E2F_KEY[:9] + [0, 0, 0x0F, 0x14, 1, 0x76]))), "--expect-psn", "0x0F15")
        self.assertEqual(code, 1, out)
        self.assertIn("PSN-JOIN", out)

    def test_a_cid_carrying_the_never_format_serial_number_is_refused_by_the_tables_row(self):
        # another card's bytes with $0000_0E2F in bytes 9-12: the real table's never-format-psn rule refuses it first
        key = [0xAD, 0x4C, 0x53, 0x55, 0x53, 0x44, 0x30, 0x30, 0x20, 0x00, 0x00, 0x0E, 0x2F, 0x01, 0x76]
        keys = [k[:15] for k, _, _ in self.real_records()]
        self.assertNotIn(tuple(key), keys)
        self.assertEqual(CG.verdict(with_crc(key), self.real_records())[1], "never-format-psn")
        code, out = self.gate(log_text(hexline(with_crc(key))))
        self.assertEqual(code, 1, out)
        self.assertIn("FLOOR", out)
        self.assertIn("the serial number of the card that table line", out)
        self.assertNotIn("never-format row", out)
        code, out = self.gate(log_text(hexline(with_crc(key))), "--expect-psn", "0000_0E2F")
        self.assertIn("FLOOR", out)

    # a table that holds a never-format row, and none of $0000_0E2F: judge_card's own FLOOR rule is the only one left
    FAR_NEVER = (tuple(with_crc([0x60] * 8 + [1, 2, 3, 4, 5, 6, 7])), {"never format": "NEVER_FORMAT"}, 9)
    FLOOR_CID = with_crc([0x70, 0x71, 0x72, 0x73, 0x74, 0x75, 0x76, 0x77, 0x20, 0x00, 0x00, 0x0E, 0x2F, 0x01, 0x76])

    def test_judge_cards_floor_refuses_the_floor_serial_number_no_table_row_names(self):
        records = [self.FAR_NEVER]
        self.assertGreater(CG.key_distance(self.FLOOR_CID, self.FAR_NEVER[0]), CG.NEAR_MISS_BITS)
        self.assertEqual(CG.judge(self.FLOOR_CID, records)[0], CG.PERMIT)          # the table permits it
        for expect in (None, CG.FLOOR_PSN):
            code, why = CG.judge_card(self.FLOOR_CID, records, expect)
            self.assertEqual(code, CG.REFUSE, expect)
            self.assertIn("FLOOR: CID bytes 9-12 are $0000_0E2F", why)
            self.assertIn("though no table row names this CID", why)
        # one serial number off is no floor
        other = list(self.FLOOR_CID[:15])
        other[12] = 0x30
        self.assertEqual(CG.judge_card(with_crc(other), records)[0], CG.PERMIT)

    def test_each_never_format_layer_has_its_own_words(self):
        row = self.gate(log_text(hexline(with_crc(E2F_KEY))))[1]
        near = list(E2F_KEY)
        near[12] = 0x30
        near = self.gate(log_text(hexline(with_crc(near))))[1]
        psn = self.gate(log_text(hexline(with_crc([0xAD] + E2F_KEY[1:3] + [0x55] * 5 + E2F_KEY[8:]))))[1]
        floor = CG.judge_card(self.FLOOR_CID, [self.FAR_NEVER])[1]
        self.assertIn("never-format row", row)
        self.assertIn("near miss", near)
        self.assertIn("FLOOR", psn)
        self.assertIn("table line", psn)                      # the table's never-format-psn rule
        self.assertIn("though no table row names this CID", floor)
        self.assertNotIn("table line", floor)                 # judge_card's own
        self.assertNotIn("FLOOR", row)
        self.assertNotIn("FLOOR", near)

    def test_a_malformed_expect_psn_cannot_be_judged(self):
        code, out = self.gate(log_text(UNKNOWN), "--expect-psn", "xyz")
        self.assertEqual(code, 2, out)

    # --- --step1: a complete cold identify -----------------------------------------------------------------------------------------

    def step1_text(self, drop=None, replace=None, cid=UNKNOWN):
        text = self.identify_log(cid)
        lines = text.splitlines()
        out = []
        for line in lines:
            if drop and drop in line:
                continue
            if replace and replace[0] in line:
                line = line.replace(*replace)
            out.append(line)
        return "\n".join(out) + "\n"

    def test_step1_accepts_a_whole_identify(self):
        code, out = self.gate(self.step1_text(), "--step1")
        self.assertEqual(code, 0, out)

    def test_step1_refuses_each_incomplete_transcript(self):
        cases = {
            "no IDENTIFY-RESULT": dict(drop="IDENTIFY-RESULT"),
            "answers=0": dict(replace=("IDENTIFY-RESULT: answers=1", "IDENTIFY-RESULT: answers=0")),
            "no instrument ok": dict(drop="instrument ok"),
            "instrument BROKEN": dict(replace=("instrument ok", "instrument BROKEN: the clock")),
            "no STOP": dict(drop="STOP:"),
            "stop status": dict(replace=("STOP: status=0", "STOP: status=-3")),
            "crc on after stop": dict(replace=("crc_on_after_stop=0", "crc_on_after_stop=1")),
            "no ID-READ": dict(drop="ID-READ:"),
        }
        for name, kwargs in cases.items():
            code, out = self.gate(self.step1_text(**kwargs), "--step1")
            self.assertEqual(code, 2, "%s: %s" % (name, out))
            self.assertIn("step-1 transcript", out, name)

    def test_step1_accepts_a_clean_id_read_with_vbr_skipped(self):
        code, out = self.gate(self.step1_text(), "--step1")
        self.assertEqual(code, 0, out)
        code, out = self.gate(self.step1_text(replace=("vbr=0", "vbr=skipped")), "--step1")
        self.assertEqual(code, 0, out)

    def test_step1_refuses_each_id_read_status_that_is_not_zero(self):
        for field in ("cid", "scr", "csd", "sdstatus", "sector0", "vbr"):
            marker = "%s=0" % field
            code, out = self.gate(self.step1_text(replace=(marker, "%s=-5" % field)), "--step1")
            self.assertEqual(code, CG.READ_FAILED, "%s: %s" % (field, out))
            self.assertTrue(out.startswith("card gate: READ-FAILED ("), out)
            self.assertIn("%s=-5" % field, out)

    def test_step1_refuses_an_id_read_field_that_is_missing_or_not_a_number(self):
        for field in ("scr", "sector0", "vbr"):
            marker = "%s=0" % field
            code, out = self.gate(self.step1_text(replace=(marker, "")), "--step1")
            self.assertEqual(code, CG.READ_FAILED, "%s missing: %s" % (field, out))
            self.assertIn("%s=absent" % field, out)
            code, out = self.gate(self.step1_text(replace=(marker, "%s=x" % field)), "--step1")
            self.assertEqual(code, CG.READ_FAILED, "%s non-numeric: %s" % (field, out))
            self.assertIn("%s=x" % field, out)

    def test_step1_refuses_a_cid_read_line(self):
        text = self.step1_text() + "[2026-11-20T10:00:30.000] Cog0    CID-READ: status=-7\n"
        code, out = self.gate(text, "--step1")
        self.assertEqual(code, CG.READ_FAILED, out)
        self.assertTrue(out.startswith("card gate: READ-FAILED ("), out)
        self.assertIn("CID-READ", out)
        code, out = self.gate(self.identify_log(cid_status=-7), "--step1")
        self.assertEqual(code, CG.READ_FAILED, out)
        self.assertIn("CID-READ: status=-7", out)

    def test_a_failed_read_has_an_exit_and_a_word_of_its_own(self):
        # a failed read is the card's side failing, never a refusal of its identity: exit 3 and READ-FAILED, never the
        # exit 1 and REFUSED a different card gets, nor the exit 2 and CANNOT JUDGE of a transcript that cannot be judged
        self.assertEqual(CG.READ_FAILED, 3)
        self.assertNotIn(CG.READ_FAILED, (CG.PERMIT, CG.REFUSE, CG.UNJUDGED))
        code, out = self.gate(self.step1_text(replace=("sdstatus=0", "sdstatus=-2")), "--step1")
        self.assertEqual(code, 3, out)
        self.assertNotIn("REFUSED", out)
        self.assertNotIn("CANNOT JUDGE", out)
        doc = " ".join(CG.__doc__.split())
        self.assertIn("3 READ-FAILED (--step1 only: a read of the card failed)", doc)
        self.assertNotIn("1 refused (a different card), 2", doc)
        self.assertNotIn("With --step1 the transcript is REFUSED (exit 1, READ-FAILED)", doc)

    def test_step1_refuses_a_failed_read_even_when_the_card_is_permitted_by_its_cid(self):
        code, out = self.gate(self.step1_text(replace=("sdstatus=0", "sdstatus=-2")))
        self.assertEqual(code, 0, out)
        code, out = self.gate(self.step1_text(replace=("sdstatus=0", "sdstatus=-2")), "--step1")
        self.assertEqual(code, CG.READ_FAILED, out)

    def test_step1_refuses_a_mid_match_of_0(self):
        code, out = self.gate(self.step1_text(replace=("mid_match=1", "mid_match=0")), "--step1")
        self.assertEqual(code, 1, out)
        self.assertIn("MID-MATCH", out)
        # SD_card_identify prints mid_match=0 for a different ID, for an init that held 0, and for its own failed CID read;
        # a failed CID read is READ-FAILED before this rule, so the message names only the two causes that reach it
        self.assertIn("(a different ID, or init could not read the CID and holds 0)", out)
        self.assertNotIn("CID read failed", out)
        code, out = self.gate(self.identify_log(cid_status=-7).replace("mid_match=1", "mid_match=0"), "--step1")
        self.assertEqual(code, CG.READ_FAILED, out)
        self.assertNotIn("MID-MATCH", out)

    def test_step1_names_every_cause_of_crc_on_after_stop_1(self):
        # the driver keeps its record as it was on a CMD59(0) the card refuses or that draws no reply, and stop() sends
        # nothing once the worker has stopped. Physical Layer 4.6.1 says a command refused on its CRC-7 or as illegal is
        # not executed; it does not cover an address or parameter error (R1 bits 5 and 6, 7.3.2.1), which the driver
        # treats the same because nothing shows the card took the command
        self.assertIn("4.6.1 does not cover an address or parameter error", " ".join(CG.__doc__.split()))
        code, out = self.gate(self.step1_text(replace=("crc_on_after_stop=0", "crc_on_after_stop=1")), "--step1")
        self.assertEqual(code, 2, out)
        for cause in ("CMD59(0) was refused (on its CRC-7 or with an illegal-command, address or parameter bit)",
                      "or drew no reply", "the worker had already stopped and stop() sent the card nothing"):
            self.assertIn(cause, out)
        self.assertNotIn("the driver's CMD59(0) drew no reply, so", out)
        # the docstring names the same causes
        doc = " ".join(CG.__doc__.split())
        self.assertIn("1 is any of: the CMD59(0) refused, on its CRC-7 or with an illegal-command, address or parameter bit; "
                      "the CMD59(0) unanswered; or, with checking recorded on, the worker already stopped", doc)
        self.assertNotIn("one that the card refused, as off", doc)

    def test_a_manufacturer_id_of_00_is_judged_by_its_cid_and_not_by_mid_match(self):
        # a card whose manufacturer ID is $00 shows mid_match=1 whether or not init read its CID (the driver holds 0 then),
        # so its identity rests on this read's CID: the catalog's Gigastone $0000_03FB is permitted by its exact row, and
        # a CID one bit from it, its CRC-7 computed again, is refused for its manufacturer ID
        gigastone = "$00 $34 $32 $53 $44 $31 $36 $47 $20 $00 $00 $03 $FB $01 $92 $D5"
        code, out = self.gate(self.identify_log(gigastone), "--step1", "--expect-psn", "000003FB")
        self.assertEqual(code, 0, out)
        self.assertIn("MAY_FORMAT", out)
        near = [int(t[1:], 16) for t in gigastone.split()]
        near[14] ^= 0x01
        near[15] = (CG.cg.crc7(near[:15]) << 1) | 1
        code, out = self.gate(self.identify_log(" ".join("$%02X" % v for v in near)), "--step1", "--expect-psn", "000003FB")
        self.assertEqual(code, 1, out)
        self.assertIn("manufacturer ID $00", out)

    def test_step1_without_an_id_read_line_names_what_it_does_not_state(self):
        code, out = self.gate(self.step1_text(drop="ID-READ:"), "--step1")
        self.assertEqual(code, 2, out)
        self.assertIn("whether this read's manufacturer ID is the one the driver holds from init is not stated", out)

    def test_step1_refuses_a_psn_printed_with_the_wrong_number_of_digits(self):
        text = self.step1_text() + "[2026-11-20T10:00:30.000] Cog0    L1: MID $AD x SN:$0F14 2023/06\n"
        code, out = self.gate(text, "--step1")
        self.assertEqual(code, 1, out)
        self.assertIn("PSN-TEXT", out)

    def test_step1_refuses_a_truncated_machine_line(self):
        text = self.step1_text() + "[2026-11-20T10:00:30.000] Cog0    IDENTIFY-TRUNCATED: a line hit the cap\n"
        code, out = self.gate(text, "--step1")
        self.assertEqual(code, 2, out)

    # --- --same-as: the transcript names the card of the cold identify ---------------------------------------------------------------

    def same(self, text, cold_text, *more):
        cold = os.path.join(self.dir.name, "cold.log")
        with open(cold, "w", encoding="latin-1") as handle:
            handle.write(cold_text)
        return self.gate(text, "--same-as", cold, *more)

    def test_same_card_with_the_same_cid_is_permitted(self):
        code, out = self.same(log_text(UNKNOWN), self.identify_log(UNKNOWN), "--require-cid")
        self.assertEqual(code, 0, out)

    def test_another_cid_is_refused(self):
        code, out = self.same(log_text(hexline(with_crc(E2F_KEY))), self.identify_log(UNKNOWN))
        self.assertEqual(code, 1, out)
        self.assertIn("SAME-CARD", out)

    UNKNOWN_PSN = int.from_bytes(bytes([int(t[1:], 16) for t in UNKNOWN.split()][9:13]), "big")

    def test_a_transcript_without_a_cid_is_never_the_same_card(self):
        # fails closed, with --require-cid or without it
        for more in ((), ("--require-cid",)):
            code, out = self.same(log_text(None), self.identify_log(UNKNOWN), *more)
            self.assertEqual(code, 2, out)
            self.assertIn("CANNOT JUDGE", out)
            self.assertIn("not the same card by default", out)

    def test_a_transcript_whose_serial_numbers_all_match_but_that_prints_no_cid_is_not_the_same_card(self):
        for line in ("CARD: psn=$%08X build=raw" % self.UNKNOWN_PSN,
                     "L1: MID $AD x SN:$%04X_%04X 2023/06" % (self.UNKNOWN_PSN >> 16, self.UNKNOWN_PSN & 0xFFFF),
                     "CATALOG-CARD: tool=census psn=$%08X" % self.UNKNOWN_PSN):
            code, out = self.same(log_text(None, extra=("[2026-11-20T10:00:05.000] Cog0    " + line,)),
                                  self.identify_log(UNKNOWN))
            self.assertEqual(code, 2, "%s: %s" % (line, out))

    def test_a_printed_serial_number_that_is_not_the_cold_cids_is_refused(self):
        other = log_text(None, extra=("[2026-11-20T10:00:05.000] Cog0    CARD: psn=$000001C7 build=x",))
        code, out = self.same(other, self.identify_log(UNKNOWN))
        self.assertEqual(code, 1, out)
        self.assertIn("CARD line", out)

    def test_an_l1_serial_number_that_is_not_the_cold_cids_is_refused(self):
        other = log_text(UNKNOWN, extra=("[2026-11-20T10:00:05.000] Cog0    L1: MID $AD x SN:$0000_01C7 2023/06",))
        code, out = self.same(other, self.identify_log(UNKNOWN))
        self.assertEqual(code, 1, out)
        self.assertIn("L1 line", out)

    def test_a_catalog_card_serial_number_that_is_not_the_cold_cids_is_refused(self):
        other = log_text(UNKNOWN, extra=("[2026-11-20T10:00:05.000] Cog0    CATALOG-CARD: tool=census psn=$000001C7",))
        code, out = self.same(other, self.identify_log(UNKNOWN))
        self.assertEqual(code, 1, out)
        self.assertIn("CATALOG-CARD line", out)

    def test_matching_l1_and_catalog_card_serial_numbers_with_the_cid_are_the_same_card(self):
        sn = "%04X_%04X" % (self.UNKNOWN_PSN >> 16, self.UNKNOWN_PSN & 0xFFFF)
        same = log_text(UNKNOWN, extra=("[2026-11-20T10:00:05.000] Cog0    L1: MID $AD x SN:$%s 2023/06" % sn,
                                        "[2026-11-20T10:00:06.000] Cog0    CATALOG-CARD: tool=census psn=$%08X" % self.UNKNOWN_PSN))
        code, out = self.same(same, self.identify_log(UNKNOWN))
        self.assertEqual(code, 0, out)

    def test_a_card_line_with_a_trailing_build_field_is_read_as_its_psn(self):
        same = log_text(UNKNOWN, extra=("[2026-11-20T10:00:05.000] Cog0    CARD: psn=$%08X build=raw,health" % self.UNKNOWN_PSN,))
        code, out = self.same(same, self.identify_log(UNKNOWN))
        self.assertEqual(code, 0, out)
        other = log_text(UNKNOWN, extra=("[2026-11-20T10:00:05.000] Cog0    CARD: psn=$%08X build=raw,health" % (self.UNKNOWN_PSN + 1),))
        self.assertEqual(self.same(other, self.identify_log(UNKNOWN))[0], 1)

    def test_same_as_does_not_combine_with_the_gates_options(self):
        cold = os.path.join(self.dir.name, "cold.log")
        with open(cold, "w", encoding="latin-1") as handle:
            handle.write(self.identify_log(UNKNOWN))
        for more in (("--step1",), ("--expect-psn", "%08X" % self.UNKNOWN_PSN), ("--table", CG.cg.CARDS_TABLE_PATH)):
            code, out = self.gate(log_text(UNKNOWN), "--same-as", cold, *more)
            self.assertEqual(code, 2, "%s: %s" % (more, out))
            self.assertIn("does not combine with %s" % more[0], out)

    def test_a_usage_error_is_one_cannot_judge_line_and_exit_2(self):
        code, out = self.gate(log_text(UNKNOWN), "--no-such-option")
        self.assertEqual(code, 2, out)
        self.assertIn("CANNOT JUDGE", out)

    def test_a_fault_of_the_gate_itself_is_one_cannot_judge_line_and_exit_2(self):
        # an error the gate does not expect, raised where it reads the log
        orig = CG.cg.read_lines
        try:
            def boom(path):
                raise ValueError("injected fault")
            CG.cg.read_lines = boom
            import io
            import contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = CG.main([os.path.join(self.dir.name, "x.log")])
        finally:
            CG.cg.read_lines = orig
        self.assertEqual(code, 2)
        self.assertEqual(len(buf.getvalue().splitlines()), 1, buf.getvalue())
        self.assertIn("the card gate itself failed: ValueError: injected fault", buf.getvalue())

    def test_the_help_text_carries_the_programs_description(self):
        done = subprocess.run([sys.executable, "-I", GATE, "--help"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0)
        self.assertIn("judge, from a card program's transcript", done.stdout)

    def test_a_short_serial_number_is_refused_not_padded(self):
        short = log_text(None, extra=("[2026-11-20T10:00:05.000] Cog0    CARD: psn=$F14",))
        code, out = self.same(short, self.identify_log(UNKNOWN))
        self.assertEqual(code, 1, out)

    def test_a_cold_log_without_a_cid_cannot_be_judged(self):
        code, out = self.same(log_text(UNKNOWN), log_text(None))
        self.assertEqual(code, 2, out)

    def test_two_cids_in_the_transcript_cannot_be_judged_against_the_cold_one(self):
        second = "[2026-11-20T10:00:05.000] Cog0    REG-CID: " + hexline(with_crc(E2F_KEY))
        code, out = self.same(log_text(UNKNOWN, extra=(second,)), self.identify_log(UNKNOWN))
        self.assertEqual(code, 2, out)

    # --- the catalog's own stored CIDs ---------------------------------------------------------------------------------------------------

    # Cards whose stored CID in catalog_expect.json fails its CRC-7 (byte 15 is $00 there). The three counterfeits have a
    # table row holding that whole CID, which permits them; the faulty Samsung's CID is all zero and is refused. The lists
    # are pinned so a change in either is noticed.
    STORED_CID_CRC_FAILS = {"00000000", "000001F4", "00001680", "00019B39"}
    STORED_BYTE15_ROWS = {"000001F4", "00001680", "00019B39"}

    def catalog_cids(self):
        """{PSN: 16 CID bytes} of every catalog_expect.json card with a stored CID."""
        import json
        with open(os.path.join(HERE, "catalog_expect.json"), encoding="utf-8") as handle:
            cards = json.load(handle)["cards"]
        return {psn: [int(t[1:], 16) for t in card["identify"]["cid"].split()]
                for psn, card in cards.items() if card.get("identify", {}).get("cid")}

    def test_the_catalog_cards_whose_stored_cid_fails_its_crc7_are_the_known_ones(self):
        failing = {psn for psn, raw in self.catalog_cids().items() if raw[15] != (CG.cg.crc7(raw[:15]) << 1) | 1}
        self.assertEqual(failing, self.STORED_CID_CRC_FAILS)

    def test_the_table_rows_whose_byte_15_fails_its_crc7_are_the_counterfeits_and_may_format(self):
        failing = {}
        for row, answers, line in self.real_records():
            if row[15] != (CG.cg.crc7(row[:15]) << 1) | 1:
                failing["%08X" % CG.cid_psn(row)] = answers["never format"]
        self.assertEqual(failing, {psn: "MAY_FORMAT" for psn in self.STORED_BYTE15_ROWS})
        cids = self.catalog_cids()
        for psn in self.STORED_BYTE15_ROWS:
            self.assertIn(tuple(cids[psn]), [row for row, _, _ in self.real_records()])
            self.assertEqual(self.gate(log_text(hexline(cids[psn])))[0], 0)
        self.assertEqual(self.gate(log_text(hexline(cids["00000000"])))[0], 1)

    def test_every_stored_cid_carries_the_psn_of_its_catalog_key(self):
        import json
        with open(os.path.join(HERE, "catalog_expect.json"), encoding="utf-8") as handle:
            cards = json.load(handle)["cards"]
        for psn, card in cards.items():
            cid = card.get("identify", {}).get("cid")
            if cid:
                raw = [int(t[1:], 16) for t in cid.split()]
                self.assertEqual("%08X" % CG.cid_psn(raw), psn)


if __name__ == "__main__":
    unittest.main(verbosity=1)
