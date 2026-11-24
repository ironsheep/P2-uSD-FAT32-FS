#!/usr/bin/env python3
"""Tests for restore_replay.py.

Run:  python3 -I tools/test_restore_replay.py

Transcript lines are built the way a headless log carries them: a timestamp and 'Cog1' prefix on each line, some lines
glued to the end of the one before, and terminal colour codes in places. Every case that reads a file runs the command
line, so the exit codes are what run_regression.sh sees.
"""

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "restore_replay.py")

spec = importlib.util.spec_from_file_location("restore_replay", TOOL)
RR = importlib.util.module_from_spec(spec)
sys.modules["restore_replay"] = RR
spec.loader.exec_module(RR)


ROOT = os.path.dirname(HERE)
VEHICLE = os.path.join(ROOT, "diagnostic-tests", "SD_sector_restore.spin2")
MOUNT_SUITE = os.path.join(ROOT, "src", "regression-tests", "SD_RT_mount_tests.spin2")

# The violet Gigastone's CID (isp_rt_cards.spin2 entry 0), and another card's
CID_A = bytes([0x12, 0x34, 0x56, 0x41, 0x53, 0x54, 0x43, 0x00, 0x20, 0x00, 0x00, 0x0F, 0x14, 0x01, 0x76, 0x4D])
CID_B = bytes([0x9F, 0x54, 0x49, 0x30, 0x30, 0x30, 0x30, 0x30, 0x00, 0x00, 0x01, 0xB9, 0xD5, 0x01, 0x59, 0x93])


# The headless terminal's banner and its end-marker detection line, copied from a real log (tools/logs/SD_card_identify_*)
BANNER = ('=== Headless Mode Session Started at 2026-11-23T23:06:17.481 ===\nPNut-Term-TS: v1.1.2\n'
          'Mode: Headless (no GUI)\nEnd Markers: "END_SESSION", "DEBUG_END_SESSION"\nTimeout: 120 seconds\n'
          '=====================================\n\n')
END_LINE = '[2026-11-23T23:06:20.463] [SYSTEM] End marker "END_SESSION" detected - initiating shutdown\n'


def sector(seed):
    return bytes((seed * 7 + i) & 0xFF for i in range(512))


def restore_lines(lba, data, offs=RR.OFFSETS):
    return ["Cog1  RESTORE lba=%d off=%d bytes=%s" % (lba, o, data[o:o + 64].hex().upper()) for o in offs]


def card_line(cid=CID_A):
    return "Cog1  RESTORE-CARD cid=%s" % cid.hex().upper()


def run(args, text=None):
    """Run the command line on a log holding text; returns (exit, stdout, the log's path's directory object)."""
    tmp = tempfile.TemporaryDirectory()
    log = os.path.join(tmp.name, "suite.log")
    with open(log, "w") as fh:
        fh.write(text or "")
    proc = subprocess.run([sys.executable, "-I", TOOL, args[0], log] + args[1:], capture_output=True, text=True)
    return proc.returncode, proc.stdout, tmp


class OwedParsing(unittest.TestCase):
    def test_complete_owed_sector(self):
        data = sector(1)
        text = "\n".join(["Cog1 START"] + restore_lines(100, data) + ["Cog1 the suite hangs here"])
        owed, incomplete = RR.owed(text)
        self.assertEqual(owed, [(100, data)])
        self.assertEqual(incomplete, [])

    def test_restored_sector_is_not_owed(self):
        data = sector(2)
        text = "\n".join(restore_lines(200, data) + ["Cog1  RESTORED lba=200"])
        self.assertEqual(RR.owed(text), ([], []))

    def test_restored_then_changed_again_is_owed(self):
        old, new = sector(3), sector(4)
        text = "\n".join(restore_lines(300, old) + ["RESTORED lba=300"] + restore_lines(300, new))
        self.assertEqual(RR.owed(text), ([(300, new)], []))

    def test_a_complete_set_followed_by_a_different_complete_set_owes_the_second(self):
        first, second = sector(30), sector(31)
        text = "\n".join(restore_lines(500, first) + restore_lines(500, second))
        self.assertEqual(RR.owed(text), ([(500, second)], []))

    def test_a_set_printed_again_then_restored_is_not_owed(self):
        # the found record, the record printed again with new counts, then the RESTORED line that closes the latest
        text = "\n".join(restore_lines(510, sector(32)) + restore_lines(510, sector(33)) + ["Cog1  RESTORED lba=510"])
        self.assertEqual(RR.owed(text), ([], []))

    def test_a_set_restored_then_printed_twice_owes_the_last(self):
        a, b, c = sector(34), sector(35), sector(36)
        text = "\n".join(restore_lines(520, a) + ["Cog1  RESTORED lba=520"] + restore_lines(520, b) + restore_lines(520, c))
        self.assertEqual(RR.owed(text), ([(520, c)], []))

    def test_a_complete_set_followed_by_a_partial_one_is_incomplete_and_not_owed(self):
        text = "\n".join(restore_lines(530, sector(37)) + restore_lines(530, sector(38), offs=(0, 64, 128)))
        self.assertEqual(RR.owed(text), ([], [(530, [192, 256, 320, 384, 448])]))

    def test_incomplete_set_is_reported_not_owed(self):
        data = sector(5)
        text = "\n".join(restore_lines(400, data, offs=(0, 64, 128, 192, 256, 320)))   # the suite died at line 6
        owed, incomplete = RR.owed(text)
        self.assertEqual(owed, [])
        self.assertEqual(incomplete, [(400, [384, 448])])

    def test_two_sectors_one_owed_one_restored(self):
        a, b = sector(6), sector(7)
        text = "\n".join(restore_lines(10, a) + restore_lines(20, b) + ["RESTORED lba=10"])
        self.assertEqual(RR.owed(text), ([(20, b)], []))

    def test_two_sectors_both_owed_in_lba_order(self):
        a, b = sector(8), sector(9)
        text = "\n".join(restore_lines(90, b) + restore_lines(30, a))
        owed, incomplete = RR.owed(text)
        self.assertEqual(owed, [(30, a), (90, b)])
        self.assertEqual(incomplete, [])

    def test_a_restart_at_offset_zero_replaces_an_earlier_partial_set(self):
        a, b = sector(10), sector(11)
        text = "\n".join(restore_lines(50, a, offs=(0, 64, 128)) + restore_lines(50, b))
        self.assertEqual(RR.owed(text), ([(50, b)], []))

    def test_a_reprint_that_lost_its_offset_zero_line_is_not_merged_into_the_set_before(self):
        a, b = sector(40), sector(41)
        text = "\n".join(restore_lines(600, a) + restore_lines(600, b, offs=RR.OFFSETS[1:]))
        self.assertEqual(RR.owed(text), ([], [(600, [64, 128, 192, 256, 320, 384, 448])]))

    def test_a_set_whose_first_line_is_not_offset_zero_is_incomplete(self):
        text = "\n".join(restore_lines(610, sector(42), offs=RR.OFFSETS[1:]))
        self.assertEqual(RR.owed(text), ([], [(610, [64, 128, 192, 256, 320, 384, 448])]))
        text = "\n".join(restore_lines(610, sector(42)) + ["RESTORED lba=610"] + restore_lines(610, sector(43), offs=(64, 128)))
        self.assertEqual(RR.owed(text), ([], [(610, [64, 128])]))

    def test_a_line_out_of_turn_or_repeated_spoils_its_set(self):
        data = sector(44)
        lines = restore_lines(620, data)
        skipped = lines[:3] + lines[4:]                               # off=192 lost
        self.assertEqual(RR.owed("\n".join(skipped)), ([], [(620, [256, 320, 384, 448])]))
        repeated = lines[:3] + [lines[2]] + lines[3:]                 # off=128 twice
        self.assertEqual(RR.owed("\n".join(repeated)), ([], [(620, [128, 192, 256, 320, 384, 448])]))
        after_full = lines + [lines[7]]                               # a ninth line
        self.assertEqual(RR.owed("\n".join(after_full)), ([], [(620, [448])]))

    def test_a_line_split_by_a_timestamp_or_hit_by_a_nul_is_incomplete(self):
        data = sector(45)
        lines = restore_lines(630, data)
        split = lines[:3] + [lines[3][:40] + "\n[2026-11-24T10:00:00.001] Cog1  " + lines[3][40:]] + lines[4:]
        owed, incomplete = RR.owed("\n".join(split))
        self.assertEqual(owed, [])
        self.assertEqual(incomplete[0][0], 630)
        nul = lines[:3] + [lines[3][:40] + "~" + lines[3][41:]] + lines[4:]       # run_test.sh maps a NUL to "~"
        owed, incomplete = RR.owed("\n".join(nul))
        self.assertEqual(owed, [])
        self.assertEqual(incomplete[0][0], 630)

    def test_a_line_with_too_many_hex_digits_is_not_read_as_its_prefix(self):
        data = sector(46)
        lines = restore_lines(640, data)
        for extra in ("A", "AB"):                                     # 129 and 130 digits
            long_line = lines[:2] + [lines[2] + extra] + lines[3:]
            owed, incomplete = RR.owed("\n".join(long_line))
            self.assertEqual(owed, [], extra)
            self.assertEqual(incomplete[0][0], 640, extra)
        owed, incomplete = RR.owed("\n".join(long_line))
        self.assertEqual(owed, [])
        self.assertEqual(incomplete[0][0], 640)

    def test_restore_shaped_text_that_is_not_a_record_is_ignored(self):
        self.assertEqual(RR.owed("begins RESTORE lba=1234 off=64 bytes=40414243"), ([], []))

    def test_glued_lines_and_colour_codes(self):
        data = sector(12)
        lines = restore_lines(60, data)
        text = "\x1b[32m" + "".join(l + "[2026-11-24T10:00:00.001] Cog1  " for l in lines[:4]) + "\x1b[0m\n" + "\n".join(lines[4:])
        self.assertEqual(RR.owed(text), ([(60, data)], []))

    def test_restored_is_not_mistaken_for_a_restore_line(self):
        self.assertEqual(RR.owed("RESTORED lba=7"), ([], []))


class CommandLine(unittest.TestCase):
    def test_exit_codes_and_plan(self):
        data = sector(13)
        code, out, tmp = run(["owed"], "\n".join([card_line()] + restore_lines(70, data)))
        self.assertEqual(code, RR.EXIT_OWED)
        self.assertIn("OWED lba=70", out)
        self.assertIn("CARD cid=%s" % CID_A.hex().upper(), out)
        tmp.cleanup()
        code, out, tmp = run(["owed"], "\n".join(restore_lines(70, data) + ["RESTORED lba=70"]))
        self.assertEqual(code, RR.EXIT_NONE)
        self.assertEqual(out, "")
        tmp.cleanup()
        code, out, tmp = run(["owed"], "\n".join(restore_lines(70, data, offs=(0, 64))))
        self.assertEqual(code, RR.EXIT_INCOMPLETE)
        self.assertIn("INCOMPLETE lba=70", out)
        tmp.cleanup()
        proc = subprocess.run([sys.executable, "-I", TOOL, "owed", "/nonexistent/suite.log"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, RR.EXIT_UNREADABLE)

    def test_plan_holds_every_byte(self):
        a, b = sector(14), sector(15)
        with tempfile.TemporaryDirectory() as d:
            log, plan = os.path.join(d, "s.log"), os.path.join(d, "plan.spin2")
            with open(log, "w") as fh:
                fh.write("\n".join([card_line()] + restore_lines(5, a) + restore_lines(6, b)))
            proc = subprocess.run([sys.executable, "-I", TOOL, "owed", log, "--plan", plan], capture_output=True, text=True)
            self.assertEqual(proc.returncode, RR.EXIT_OWED)
            with open(plan) as fh:
                body = fh.read()
        self.assertIn("plan_count      LONG    2", body)
        self.assertIn("plan_lbas       LONG    5, 6", body)
        got = []
        for line in body.splitlines():
            if line.strip().startswith("BYTE"):
                got += [int(x.strip()[1:], 16) for x in line.split("BYTE", 1)[1].split(",")]
        self.assertEqual(bytes(got), a + b)

    def test_the_plan_carries_the_card_lines_cid(self):
        data = sector(16)
        with tempfile.TemporaryDirectory() as d:
            log, plan = os.path.join(d, "s.log"), os.path.join(d, "plan.spin2")
            with open(log, "w") as fh:
                fh.write("\n".join(["Cog1 START", card_line(CID_B)] + restore_lines(9, data)))
            proc = subprocess.run([sys.executable, "-I", TOOL, "owed", log, "--plan", plan], capture_output=True, text=True)
            self.assertEqual(proc.returncode, RR.EXIT_OWED, proc.stdout)
            with open(plan) as fh:
                body = fh.read()
        self.assertEqual(plan_cid(body), CID_B)
        self.assertEqual(body, RR.plan_text([(9, data)], CID_B))

    def test_the_trees_plan_is_the_empty_plan(self):
        path = os.path.join(HERE, "..", "diagnostic-tests", "restore", "SD_sector_restore_plan.spin2")
        with open(path) as fh:
            body = fh.read()
        self.assertEqual(body, RR.plan_text([]))
        self.assertEqual(plan_cid(body), bytes(16))                 # an all-zero CID, which no card's CID equals

    def test_the_empty_command_writes_the_empty_plan(self):
        with tempfile.TemporaryDirectory() as d:
            plan = os.path.join(d, "plan.spin2")
            proc = subprocess.run([sys.executable, "-I", TOOL, "empty", plan], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0)
            with open(plan) as fh:
                self.assertEqual(fh.read(), RR.plan_text([]))

    def test_plan_refuses_too_many_sectors(self):
        with self.assertRaises(ValueError):
            RR.plan_text([(i, bytes(512)) for i in range(RR.MAX_PLAN_SECTORS + 1)], CID_A)

    def test_plan_refuses_sectors_without_a_card(self):
        with self.assertRaises(ValueError):
            RR.plan_text([(1, bytes(512))])
        with self.assertRaises(ValueError):
            RR.plan_text([(1, bytes(512))], bytes(16))
        with self.assertRaises(ValueError):
            RR.plan_text([(1, bytes(512))], CID_A[:15])


def plan_cid(body):
    """The 16 bytes of a plan's plan_cid line."""
    lines = [l for l in body.splitlines() if l.strip().startswith("plan_cid")]
    assert len(lines) == 1, body
    return bytes(int(x.strip()[1:], 16) for x in lines[0].split("BYTE", 1)[1].split(","))


class CardLine(unittest.TestCase):
    """The card line ties the owed sectors to the card they were read from; every way it cannot is its own exit."""

    def owed_with_plan(self, lines):
        """(exit, stdout, plan written) for a log of lines, run with --plan."""
        with tempfile.TemporaryDirectory() as d:
            log, plan = os.path.join(d, "s.log"), os.path.join(d, "plan.spin2")
            with open(log, "w") as fh:
                fh.write("\n".join(lines))
            proc = subprocess.run([sys.executable, "-I", TOOL, "owed", log, "--plan", plan], capture_output=True, text=True)
            return proc.returncode, proc.stdout, os.path.exists(plan)

    def test_the_exit_codes_are_distinct(self):
        codes = [RR.EXIT_NONE, RR.EXIT_OWED, RR.EXIT_INCOMPLETE, RR.EXIT_UNREADABLE, RR.EXIT_NO_CARD, RR.EXIT_TWO_CARDS,
                 RR.EXIT_ZERO_CID]
        self.assertEqual(len(set(codes)), len(codes))
        for code in (RR.EXIT_NO_CARD, RR.EXIT_TWO_CARDS, RR.EXIT_ZERO_CID):
            self.assertIn("    %d  " % code, RR.__doc__)

    def test_card_line_is_found_glued_and_coloured(self):
        text = "\x1b[32mCog1 START" + card_line().replace("Cog1  ", "") + "[2026-11-24T10:00:00.001] Cog1  next line\x1b[0m\n"
        good, malformed = RR.card_lines(text)
        self.assertEqual([cid for _, cid in good], [CID_A])
        self.assertEqual(malformed, 0)

    def test_a_set_with_no_card_line_is_refused(self):
        code, out, planned = self.owed_with_plan(restore_lines(70, sector(20)))
        self.assertEqual(code, RR.EXIT_NO_CARD)
        self.assertIn("REFUSED: no RESTORE-CARD line", out)
        self.assertIn("OWED lba=70", out)
        self.assertFalse(planned)

    def test_a_set_that_starts_before_the_card_line_is_refused(self):
        code, out, planned = self.owed_with_plan(restore_lines(70, sector(21)) + [card_line()] + restore_lines(80, sector(22)))
        self.assertEqual(code, RR.EXIT_NO_CARD)
        self.assertIn("lba 70", out)
        self.assertFalse(planned)

    def test_a_card_line_that_is_not_32_hex_digits_is_refused(self):
        for bad in ("Cog1  RESTORE-CARD cid=%s" % CID_A.hex().upper()[:30], "Cog1  RESTORE-CARD cid=%s" % CID_A.hex(),
                    "Cog1  RESTORE-CARD"):
            code, out, planned = self.owed_with_plan([card_line(), bad] + restore_lines(70, sector(23)))
            self.assertEqual(code, RR.EXIT_NO_CARD, bad)
            self.assertIn("not followed by cid= and 32 hex digits", out)
            self.assertFalse(planned)

    def test_two_different_card_lines_are_refused(self):
        code, out, planned = self.owed_with_plan([card_line(CID_A)] + restore_lines(70, sector(24)) + [card_line(CID_B)])
        self.assertEqual(code, RR.EXIT_TWO_CARDS)
        self.assertIn(CID_A.hex().upper(), out)
        self.assertIn(CID_B.hex().upper(), out)
        self.assertFalse(planned)

    def test_a_card_line_with_too_many_hex_digits_is_refused(self):
        for extra in ("A", "AB"):                                     # 33 and 34 digits
            code, out, planned = self.owed_with_plan([card_line() + extra] + restore_lines(70, sector(28)))
            self.assertEqual(code, RR.EXIT_NO_CARD, extra)
            self.assertFalse(planned)

    def test_a_plan_that_cannot_be_written_is_exit_2_and_leaves_no_partial_file(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "s.log")
            with open(log, "w") as fh:
                fh.write("\n".join([card_line()] + restore_lines(70, sector(29))))
            plan = os.path.join(d, "no_such_dir", "plan.spin2")
            proc = subprocess.run([sys.executable, "-I", TOOL, "owed", log, "--plan", plan], capture_output=True, text=True)
            self.assertEqual(proc.returncode, RR.EXIT_UNREADABLE)
            self.assertIn("cannot write", proc.stdout)
            proc = subprocess.run([sys.executable, "-I", TOOL, "empty", plan], capture_output=True, text=True)
            self.assertEqual(proc.returncode, RR.EXIT_UNREADABLE)
            self.assertEqual(os.listdir(d), ["s.log"])

    def test_the_same_card_line_twice_is_one_card(self):
        code, out, planned = self.owed_with_plan([card_line(), card_line()] + restore_lines(70, sector(25)))
        self.assertEqual(code, RR.EXIT_OWED, out)
        self.assertTrue(planned)

    def test_an_all_zero_card_cid_is_refused(self):
        code, out, planned = self.owed_with_plan([card_line(bytes(16))] + restore_lines(70, sector(26)))
        self.assertEqual(code, RR.EXIT_ZERO_CID)
        self.assertIn("all zero", out)
        self.assertFalse(planned)

    def test_nothing_owed_needs_no_card_line(self):
        code, out, planned = self.owed_with_plan(restore_lines(70, sector(27)) + ["RESTORED lba=70"])
        self.assertEqual(code, RR.EXIT_NONE)
        self.assertFalse(planned)
        code, out, planned = self.owed_with_plan(restore_lines(70, sector(27), offs=(0, 64)))
        self.assertEqual(code, RR.EXIT_INCOMPLETE)
        self.assertFalse(planned)

    def test_the_mount_suite_prints_the_card_line_before_its_first_restore_record(self):
        with open(MOUNT_SUITE, encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn('@"RESTORE-CARD cid="', src)
        first_card = src.index("printRestoreCard()\n")
        first_record = src.index(":= saveFound()")
        self.assertLess(first_card, first_record)

    def test_the_ladder_probe_prints_the_card_line_before_its_restore_records(self):
        probe = os.path.join(ROOT, "diagnostic-tests", "SD_init_ladder_probe.spin2")
        with open(probe, encoding="utf-8") as fh:
            src = fh.read()
        body = src[src.index("PRI printRestoreRecord()"):]
        self.assertLess(body.index('@"RESTORE-CARD cid="'), body.index('@"RESTORE lba="'))
        self.assertIn('@"RESTORED lba="', src)


class Verify(unittest.TestCase):
    GOOD = (BANNER + "RESTORE-WRITE lba=5 status=0\nRESTORE-VERIFY lba=5 MATCH\n"
            "RESTORE-WRITE lba=6 status=0\nRESTORE-VERIFY lba=6 MATCH\n"
            "RESTORE-DONE planned=2 written=2 matched=2\n  stop() status 0\n" + END_LINE)

    def test_a_log_without_a_clean_stop_or_end_session_is_named(self):
        done = self.GOOD.split("  stop()")[0]
        ok, problems = RR.judge(done, [5, 6])
        self.assertFalse(ok)
        self.assertTrue(any("END_SESSION" in p for p in problems), problems)
        self.assertTrue(any("stop() status" in p for p in problems), problems)
        ok, problems = RR.judge(done + "  stop() status -4\n" + END_LINE, [5, 6])
        self.assertFalse(ok)
        self.assertTrue(any("not 0" in p for p in problems), problems)

    def test_the_banner_alone_is_not_an_end_session(self):
        text = self.GOOD.replace(END_LINE, "")
        self.assertIn('End Markers: "END_SESSION"', text)
        ok, problems = RR.judge(text, [5, 6])
        self.assertFalse(ok)
        self.assertTrue(any("END_SESSION" in p for p in problems), problems)

    def test_all_matched(self):
        self.assertEqual(RR.judge(self.GOOD, [5, 6]), (True, []))

    def test_grouped_digits_as_udec_prints_them(self):
        text = (BANNER + "RESTORE-WRITE lba=8_192 status=0\nRESTORE-VERIFY lba=8_192 MATCH\n"
                "RESTORE-WRITE lba=1_048_576 status=0\nRESTORE-VERIFY lba=1_048_576 MATCH\n"
                "RESTORE-DONE planned=2 written=2 matched=2\n  stop() status 0\n" + END_LINE)
        self.assertEqual(RR.judge(text, [8192, 1048576]), (True, []))

    def test_a_read_back_that_came_before_its_write_is_named(self):
        text = ("RESTORE-VERIFY lba=5 MATCH\nRESTORE-WRITE lba=5 status=0\n"
                "RESTORE-DONE planned=1 written=1 matched=1\n")
        ok, problems = RR.judge(text, [5])
        self.assertFalse(ok)
        self.assertTrue(any("before the write" in p for p in problems), problems)

    def test_mismatch_write_failure_and_missing_done_are_named(self):
        text = (BANNER + "RESTORE-WRITE lba=5 status=-4\nRESTORE-VERIFY lba=5 MISMATCH\n"
                "RESTORE-WRITE lba=6 status=0\nRESTORE-VERIFY lba=6 MATCH\n  stop() status 0\n" + END_LINE)
        ok, problems = RR.judge(text, [5, 6])
        self.assertFalse(ok)
        self.assertEqual(len(problems), 3)
        self.assertTrue(any("write status -4" in p for p in problems))
        self.assertTrue(any("MISMATCH" in p for p in problems))
        self.assertTrue(any("RESTORE-DONE" in p for p in problems))

    def test_a_sector_the_vehicle_never_reported(self):
        ok, problems = RR.judge(self.GOOD, [5, 6, 7])
        self.assertFalse(ok)
        self.assertTrue(any("lba 7" in p for p in problems))

    def test_command_line_exit(self):
        code, out, tmp = run(["verify", "--lbas", "5,6"], self.GOOD)
        self.assertEqual(code, 0)
        tmp.cleanup()
        code, out, tmp = run(["verify", "--lbas", "5,6,7"], self.GOOD)
        self.assertEqual(code, 1)
        tmp.cleanup()


class VehicleRefusal(unittest.TestCase):
    """The lines the write-back vehicle prints when it refuses the seated card, as a headless log carries them. The
    vehicle's source must hold each literal, and verify must fail every one of them."""

    @staticmethod
    def refusal_log(reason):
        return (BANNER + "[2026-11-20T10:00:00.100] Cog0  \n"
                "[2026-11-20T10:00:00.101] Cog0  === SD SECTOR RESTORE ===\n"
                "[2026-11-20T10:00:00.400] Cog0  RESTORE-REFUSED reason=%s\n"
                "[2026-11-20T10:00:00.500] Cog0    stop() status 0\n"
                "[2026-11-20T10:00:01.000] Cog0  \n" % reason + END_LINE)

    def test_the_vehicle_prints_each_refusal_line_this_test_builds(self):
        with open(VEHICLE, encoding="utf-8") as fh:
            src = fh.read()
        for reason in RR.REFUSAL_REASONS:
            self.assertIn('debug("RESTORE-REFUSED reason=%s")' % reason, src)
        self.assertIn("cards.neverFormat(@seatedCid)", src)
        self.assertIn("plan_cid", src)
        # every other literal judge() reads, as the vehicle prints it (udec_() and sdec_() group digits)
        for literal in ('debug("RESTORE-WRITE lba=", udec_(lba), " status=", sdec_(status))',
                        'debug("RESTORE-VERIFY lba=", udec_(lba), " READ-FAILED")',
                        'debug("RESTORE-VERIFY lba=", udec_(lba), " MATCH")',
                        'debug("RESTORE-VERIFY lba=", udec_(lba), " MISMATCH")',
                        'debug("RESTORE-DONE planned=", udec_(plan_count), " written=", udec_(written), " matched=", udec_(matched))',
                        'debug("  stop() status ", sdec_(status))',
                        'debug("END_SESSION")'):
            self.assertIn(literal, src)

    def test_a_refusal_transcript_fails_verify_and_names_the_reason(self):
        for reason in RR.REFUSAL_REASONS:
            ok, problems = RR.judge(self.refusal_log(reason), [5])
            self.assertFalse(ok, reason)
            self.assertTrue(any("refused the card (reason=%s)" % reason in p for p in problems), problems)
            self.assertTrue(any("RESTORE-DONE" in p for p in problems), problems)

    def test_a_refusal_fails_verify_even_with_no_lba_planned(self):
        ok, problems = RR.judge(self.refusal_log("cid-mismatch") + "RESTORE-DONE planned=0 written=0 matched=0\n", [])
        self.assertFalse(ok)

    def test_a_refusal_transcript_fails_on_the_command_line(self):
        code, out, tmp = run(["verify", "--lbas", "5"], self.refusal_log("never-format"))
        self.assertEqual(code, 1)
        self.assertIn("reason=never-format", out)
        tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
