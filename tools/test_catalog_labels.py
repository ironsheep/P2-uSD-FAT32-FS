#!/usr/bin/env python3
"""test_catalog_labels.py -- catalog_labels.py on small synthetic drivers and programs, and on the real tree.

Usage:  python3 -I tools/test_catalog_labels.py

The synthetic cases prove the three rules the label is derived by: (a) the calls a program, and the objects of its OBJ tree,
make through the driver object under any alias; (b) the closure over the driver's own static call graph; (c) the worker's
command dispatch (a PUB that queues a command code reaches that code's arm of the dispatcher, and the dispatcher's
always-run text). The real-tree cases hold every program the catalog runs to the same plain grep a reader would make:
every call the program's OBJ tree makes through the driver object that names a method the driver declares is in the
program's label, and a program that sends any command has spiFollowClock (the worker's always-run text) in it.
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import catalog_labels as cl  # noqa: E402

DRIVER = """{Spin2_v47}
'' a synthetic driver
CON
  CMD_NONE = 0
  CMD_A = 1
  CMD_B = 2
  CMD_C = 3
  CMD_D = 4
  SOME_CONSTANT = 5

OBJ
  child : "driver_child"

PUB alpha() : s
'' calls beta, which calls gamma
  s := beta()

PUB beta() : s
  s := gamma(1)
  if s
    child.hidden()                  ' another object's method: not the driver's hidden()

PRI gamma(x) : r
  r := x

PRI hidden() : r
  r := 0

PUB queueA() : s
  s := send_command(CMD_A, 0, 0, 0)

PUB queueB() : s, d
  s, d := postRequest(CMD_B, 1, 2, 3)

PUB queueD() : s
  s := send_command(CMD_D, 0, 0, 0)

PUB onlyCommentMentions() : s
  ' gamma() is named here but not called
  s := 0 { and gamma() in a block comment }
  debug("gamma() in a string")

PUB start() : s
  s := cogspin(NEWCOG, fs_worker(1), @stack)

PRI send_command(op, p0, p1, p2) : s
  s := postRequest(op, p0, p1, p2)

PRI postRequest(op, p0, p1, p2) : s
  s := 0

PRI fs_worker(a) | cur_cmd
  repeat
    if clkfreq <> spi_clk_hz
      spiFollowClock()
    case cur_cmd
      CMD_NONE:
        s := 0
      CMD_A:
        handlerA()
      CMD_B:
        handlerB()
        wk_status := helperB()
#ifdef SOME_FLAG
      CMD_C:
        handlerC()
#endif
      CMD_D:
        if x
          handlerD()
        else
          s := 1
      other:
        handlerOther()
    finalize()

PRI spiFollowClock() : r
  r := spiApply()

PRI spiApply() : r
  r := 0

PRI finalize() : r
  r := 0

PRI handlerA() : r
  r := deepA()

PRI deepA() : r
  r := 0

PRI handlerB() : r
  r := 0

PRI helperB() : r
  r := 0

PRI handlerC() : r
  r := 0

PRI handlerD() : r
  r := 0

PRI handlerOther() : r
  r := 0

PUB unusedPub() : r
  r := unusedPri()

PRI unusedPri() : r
  r := 0

DAT
stack   long 0
"""

CHILD = """CON
  X = 1
PUB hidden() : r
  r := 0
"""

# the program: its own alias of the driver (an array too), and a child that calls the driver under its own alias
PROGRAM = """OBJ
  drv   : "driver"
  pool[2] : "driver.spin2"
  util  : "util_object"

PUB go()
  drv.ALPHA()
  pool[1].queueA()
  util.work()
"""

UTIL = """OBJ
  d : "driver"
  other : "leaf_object"

PUB work()
  d.queueB()
  other.run()
"""

LEAF = """PUB run()
  ' sd.queueD() in a comment is not a call
  return 0
"""


class Tree:
    """A scratch directory of source files."""

    def __init__(self, files):
        self.dir = tempfile.TemporaryDirectory()
        self.path = self.dir.name
        for name, text in files.items():
            with open(os.path.join(self.path, name), "w", encoding="utf-8") as handle:
                handle.write(text)

    def p(self, name):
        return os.path.join(self.path, name)

    def close(self):
        self.dir.cleanup()


def label(tree, program="program.spin2", driver="driver.spin2"):
    labels, seeds, _ = cl.derive(tree.p(driver), [tree.p(program)], [])
    return set(labels), set(seeds)


class SyntheticTests(unittest.TestCase):
    def setUp(self):
        self.t = Tree({"driver.spin2": DRIVER, "driver_child.spin2": CHILD, "program.spin2": PROGRAM,
                       "util_object.spin2": UTIL, "leaf_object.spin2": LEAF})
        self.addCleanup(self.t.close)

    # (a) the calls the program and its OBJ tree make through the driver object
    def test_a_calls_under_every_alias_and_through_child_objects(self):
        _, seeds = label(self.t)
        self.assertEqual(seeds, {"alpha", "queueA", "queueB"})     # drv.ALPHA (any case), pool[1].queueA, util's d.queueB

    def test_a_comment_mention_is_not_a_call(self):
        _, seeds = label(self.t)
        self.assertNotIn("queueD", seeds)                           # leaf_object names sd.queueD() in a comment only

    def test_a_unresolved_object_is_an_error_not_a_skip(self):
        t = Tree({"driver.spin2": DRIVER, "driver_child.spin2": CHILD,
                  "program.spin2": 'OBJ\n  drv : "driver"\n  gone : "no_such_object"\nPUB go()\n  drv.alpha()\n'})
        self.addCleanup(t.close)
        with self.assertRaises(cl.LabelError):
            label(t)

    def test_a_driver_is_found_by_file_not_by_alias_name(self):
        t = Tree({"driver.spin2": DRIVER, "driver_child.spin2": CHILD,
                  "program.spin2": 'OBJ\n  sd : "driver_child"\n  filesystem : "driver"\nPUB go()\n  sd.hidden()\n  filesystem.beta()\n'})
        self.addCleanup(t.close)
        labels, seeds = label(t)
        self.assertEqual(seeds, {"beta"})                           # sd is the child object here, not the driver
        self.assertNotIn("hidden", labels)

    # (b) the closure over the driver's call graph
    def test_b_closure_follows_pub_and_pri_calls(self):
        labels, _ = label(self.t)
        for name in ("alpha", "beta", "gamma"):
            self.assertIn(name, labels)

    def test_b_a_call_through_another_object_is_not_the_drivers(self):
        labels, _ = label(self.t)
        self.assertNotIn("hidden", labels)                          # beta() calls child.hidden(), not the driver's hidden()

    def test_b_comments_and_strings_make_no_edge(self):
        t = Tree({"driver.spin2": DRIVER, "driver_child.spin2": CHILD,
                  "program.spin2": 'OBJ\n  drv : "driver"\nPUB go()\n  drv.onlyCommentMentions()\n'})
        self.addCleanup(t.close)
        labels, _ = label(t)
        self.assertEqual(labels, {"onlyCommentMentions"})

    def test_b_what_nothing_reaches_is_not_in_the_label(self):
        labels, _ = label(self.t)
        for name in ("unusedPub", "unusedPri", "handlerC", "handlerOther"):
            self.assertNotIn(name, labels)

    # (c) the worker's command dispatch
    def test_c_a_queued_command_reaches_its_arm_and_the_always_run_text(self):
        labels, _ = label(self.t)
        for name in ("queueA", "send_command", "postRequest", "handlerA", "deepA",       # CMD_A's arm
                     "queueB", "handlerB", "helperB",                                    # CMD_B's arm
                     "fs_worker", "spiFollowClock", "spiApply", "finalize"):             # the dispatcher's text outside the arms
            self.assertIn(name, labels)

    def test_c_an_arm_nothing_queues_is_not_reached(self):
        labels, _ = label(self.t)
        for name in ("handlerD", "handlerC", "handlerOther"):
            self.assertNotIn(name, labels)

    def test_c_the_arm_of_the_code_a_program_queues_is_reached(self):
        t = Tree({"driver.spin2": DRIVER, "driver_child.spin2": CHILD,
                  "program.spin2": 'OBJ\n  drv : "driver"\nPUB go()\n  drv.queueD()\n'})
        self.addCleanup(t.close)
        labels, _ = label(t)
        self.assertIn("handlerD", labels)
        self.assertNotIn("handlerA", labels)
        self.assertIn("spiFollowClock", labels)

    def test_c_launching_the_worker_reaches_its_always_run_text_and_no_arm(self):
        t = Tree({"driver.spin2": DRIVER, "driver_child.spin2": CHILD,
                  "program.spin2": 'OBJ\n  drv : "driver"\nPUB go()\n  drv.start()\n'})
        self.addCleanup(t.close)
        labels, _ = label(t)
        self.assertEqual(labels, {"start", "fs_worker", "spiFollowClock", "spiApply", "finalize"})

    def test_c_a_program_that_sends_nothing_does_not_reach_the_worker(self):
        t = Tree({"driver.spin2": DRIVER, "driver_child.spin2": CHILD,
                  "program.spin2": 'OBJ\n  drv : "driver"\nPUB go()\n  drv.gamma()\n'})
        self.addCleanup(t.close)
        labels, _ = label(t)
        self.assertEqual(labels, {"gamma"})

    def test_union_over_two_programs(self):
        t = Tree({"driver.spin2": DRIVER, "driver_child.spin2": CHILD,
                  "one.spin2": 'OBJ\n  drv : "driver"\nPUB go()\n  drv.gamma()\n',
                  "two.spin2": 'OBJ\n  drv : "driver"\nPUB go()\n  drv.handlerOther()\n'})
        self.addCleanup(t.close)
        labels, _, _ = cl.derive(t.p("driver.spin2"), [t.p("one.spin2"), t.p("two.spin2")], [])
        self.assertEqual(set(labels), {"gamma", "handlerOther"})

    def test_why_names_a_path(self):
        _, seeds = label(self.t)
        driver = cl.Driver(DRIVER)
        self.assertEqual(driver.why(seeds, "deepA"), ["queueA", "handlerA", "deepA"])
        self.assertIsNone(driver.why(seeds, "unusedPub"))


class LoudFailureTests(unittest.TestCase):
    """The tool refuses a source it cannot be trusted on, with a message, rather than print a label that may be short."""

    def refused(self, driver_text, expect):
        t = Tree({"driver.spin2": driver_text, "driver_child.spin2": CHILD,
                  "program.spin2": 'OBJ\n  drv : "driver"\nPUB go()\n  drv.alpha()\n'})
        self.addCleanup(t.close)
        with self.assertRaises(cl.LabelError) as caught:
            cl.derive(t.p("driver.spin2"), [t.p("program.spin2")], [])
        self.assertIn(expect, str(caught.exception))
        # and the command line says so and exits 2
        run = subprocess.run([sys.executable, "-I", os.path.join(HERE, "catalog_labels.py"), "--driver", t.p("driver.spin2"),
                              "--program", t.p("program.spin2"), "--root", t.path], capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn(expect, run.stderr)
        self.assertEqual(run.stdout, "")

    def test_the_synthetic_driver_itself_is_accepted(self):
        t = Tree({"driver.spin2": DRIVER, "driver_child.spin2": CHILD, "program.spin2": 'OBJ\n  drv : "driver"\nPUB go()\n  drv.alpha()\n'})
        self.addCleanup(t.close)
        self.assertIn("alpha", cl.derive(t.p("driver.spin2"), [t.p("program.spin2")], [])[0])

    def test_a_driver_with_no_worker(self):
        text = DRIVER.replace("PRI fs_worker(a)", "PRI not_the_worker(a)").replace("fs_worker(1)", "not_the_worker(1)")
        self.refused(text, "the driver has no fs_worker")

    def test_a_queued_command_with_no_arm(self):
        text = DRIVER.replace("PUB queueD()", "PUB queueE() : s\n  s := send_command(CMD_E, 0, 0, 0)\n\nPUB queueD()")
        self.refused(text, "CMD_E (queued by queueE)")

    def test_an_always_run_text_the_worker_cannot_reach(self):
        text = DRIVER.replace("      spiFollowClock()\n", "      finalize()\n")
        self.assertNotEqual(text, DRIVER)
        self.refused(text, "spiFollowClock() is not reachable from fs_worker")

    def test_a_block_comment_left_open(self):
        text = DRIVER.replace("DAT\nstack", "PUB broken() : s\n  s := 0 { never closed\n\nDAT\nstack")
        self.refused(text, "block comment is still open")

    def test_an_open_block_comment_in_a_program_too(self):
        t = Tree({"driver.spin2": DRIVER, "driver_child.spin2": CHILD,
                  "program.spin2": 'OBJ\n  drv : "driver"\nPUB go()\n  drv.alpha()\n{ never closed\n'})
        self.addCleanup(t.close)
        with self.assertRaises(cl.LabelError):
            cl.derive(t.p("driver.spin2"), [t.p("program.spin2")], [])

    def test_a_method_declared_twice_with_different_bodies(self):
        text = DRIVER.replace("DAT\nstack", "PUB alpha() : s\n  s := gamma(2)\n\nDAT\nstack")
        self.refused(text, "declares a method twice with bodies that differ, one copy outside every preprocessor conditional (alpha)")

    def test_a_method_declared_twice_with_the_same_body_is_fine(self):
        same = "PUB alpha() : s\n'' calls beta, which calls gamma\n  s := beta()\n\n"
        text = DRIVER.replace("DAT\nstack", same + "DAT\nstack")
        t = Tree({"driver.spin2": text, "driver_child.spin2": CHILD, "program.spin2": 'OBJ\n  drv : "driver"\nPUB go()\n  drv.alpha()\n'})
        self.addCleanup(t.close)
        self.assertIn("beta", cl.derive(t.p("driver.spin2"), [t.p("program.spin2")], [])[0])

    def test_conditional_variants_are_one_method_with_both_bodies(self):
        variants = ("#ifdef SOME_FLAG\nPRI variant() : r\n  r := onlyIf()\n#else\nPRI variant() : r\n  r := onlyElse()\n#endif\n"
                    "PRI onlyIf() : r\n  r := 0\n\nPRI onlyElse() : r\n  r := 0\n\n")
        text = DRIVER.replace("DAT\nstack", variants + "PUB viaVariant() : r\n  r := variant()\n\nDAT\nstack")
        t = Tree({"driver.spin2": text, "driver_child.spin2": CHILD,
                  "program.spin2": 'OBJ\n  drv : "driver"\nPUB go()\n  drv.viaVariant()\n'})
        self.addCleanup(t.close)
        labels = set(cl.derive(t.p("driver.spin2"), [t.p("program.spin2")], [])[0])
        self.assertTrue({"variant", "onlyIf", "onlyElse"} <= labels)


def step_programs():
    """The source file of every program the catalog runner builds, from its own --list-binaries (the benchmark's two
    builds are one file)."""
    out = subprocess.run([os.path.join(HERE, "catalog_pass.sh"), "--list-binaries"], capture_output=True, text=True, check=True,
                         cwd=HERE).stdout.split()
    return [os.path.normpath(os.path.join(HERE, b[:-4] + ".spin2")) for b in out]


def uncommented(text):
    """The text with `'` comments and nesting `{ }` block comments blanked, strings kept. Its own few lines, not the tool's
    strip_code(), so this grep stays independent of what it checks. A call left only inside a commented-out (disabled) test
    is not one the program makes."""
    out, depth, in_str, i = [], 0, False, 0
    while i < len(text):
        c = text[i]
        if depth:
            depth += (c == "{") - (c == "}")
            out.append("\n" if c == "\n" else " ")
        elif in_str:
            in_str = c not in '"\n'
            out.append(c)
        elif c == '"':
            in_str = True
            out.append(c)
        elif c == "{":
            depth = 1
            out.append(" ")
        elif c == "'":
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def grep_driver_calls(program, driver_path):
    """A plain grep of the program's OBJ tree: every `alias.name` (or `alias[..].name`) of an alias of the driver, in the
    text of every file the tree names, comments left out (uncommented()). Its own tree walk, not the tool's."""
    search = [os.path.join(ROOT, d) for d in cl.DEFAULT_SEARCH]
    driver_real = os.path.realpath(driver_path)
    seen, found = set(), set()
    todo = [os.path.realpath(program)]
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = uncommented(handle.read())
        aliases = []
        for m in re.finditer(r'^[ \t]+(\w+)[ \t]*(?:\[[^\]\n]*\])?[ \t]*:[ \t]*"([^"\n]+)"', text, re.M):
            name = m.group(2)
            fname = name if name.endswith(".spin2") else name + ".spin2"
            for d in [os.path.dirname(path)] + search:
                if os.path.isfile(os.path.join(d, fname)):
                    real = os.path.realpath(os.path.join(d, fname))
                    if real == driver_real:
                        aliases.append(m.group(1))
                    else:
                        todo.append(real)
                    break
        for alias in aliases:
            for m in re.finditer(r"\b" + re.escape(alias) + r"(?:\[[^\]\n]*\])?\.(\w+)", text, re.I):
                found.add(m.group(1))
    return found


class RealTreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.driver_path = os.path.join(ROOT, "src", "micro_sd_fat32_fs.spin2")
        cls.driver = cl.Driver(cl.read_text(cls.driver_path))
        cls.programs = step_programs()
        cls.search = [os.path.join(ROOT, d) for d in cl.DEFAULT_SEARCH]

    def test_the_driver_was_read(self):
        self.assertGreater(len(cls_names(self.driver)), 400)
        for name in ("attemptHighSpeed", "spiFollowClock", "unmount", "fs_worker", "send_command", "postRequest"):
            self.assertIn(name.lower(), self.driver.names)
        self.assertIn("cmd_unmount", self.driver.arms)               # the dispatcher's arms were read
        self.assertIn("do_unmount", self.driver.arms["cmd_unmount"])
        self.assertIn("spiFollowClock", self.driver.always)          # the always-run text was read

    def test_the_catalog_runs_fourteen_programs(self):
        self.assertEqual(len(self.programs), 14)

    def test_every_call_a_plain_grep_finds_is_in_the_label(self):
        for program in self.programs:
            with self.subTest(program=os.path.relpath(program, ROOT)):
                labels, _, _ = cl.derive(self.driver_path, [program], self.search, self.driver)
                have = {m.lower() for m in labels}
                want = {n for n in grep_driver_calls(program, self.driver_path) if n.lower() in self.driver.names}
                self.assertTrue(want, "the grep found no driver call: the walk is broken")
                self.assertEqual(sorted(n for n in want if n.lower() not in have), [])

    def test_a_program_that_sends_a_command_has_spiFollowClock(self):
        for program in self.programs:
            with self.subTest(program=os.path.relpath(program, ROOT)):
                labels, seeds, driver = cl.derive(self.driver_path, [program], self.search, self.driver)
                reached = driver.closure(seeds)
                sends = [m for m in reached if driver.queues.get(m)]
                self.assertTrue(sends, "no reached method queues a command")
                self.assertIn("spiFollowClock", labels)
                self.assertIn("fs_worker", labels)

    def test_known_dependencies_of_the_steps(self):
        def lab(rel):
            labels, _, _ = cl.derive(self.driver_path, [os.path.join(ROOT, rel)], self.search, self.driver)
            return set(labels)
        life = lab("src/regression-tests/SD_RT_lifecycle_tests.spin2")
        for name in ("start", "stop", "unmount", "initCardOnly", "spiFollowClock", "do_unmount"):
            self.assertIn(name, life)
        bench = lab("src/UTILS/SD_performance_benchmark.spin2")
        for name in ("attemptHighSpeed", "unmount", "spiFollowClock", "createFileNew", "freeSpace"):
            self.assertIn(name, bench)
        speed = lab("src/regression-tests/SD_RT_speed_tests.spin2")
        for name in ("setSPISpeed", "getSPIFrequency", "attemptHighSpeed"):
            self.assertIn(name, speed)
        mount = lab("src/regression-tests/SD_RT_mount_tests.spin2")
        for name in ("setSPISpeed", "getSPIFrequency"):
            self.assertIn(name, mount)
        ident = lab("src/UTILS/SD_card_identify.spin2")
        self.assertIn("spiFollowClock", ident)

    def test_every_queued_command_has_an_arm(self):
        queued = {c for codes in self.driver.queues.values() for c in codes}
        self.assertGreater(len(queued), 30)
        self.assertEqual(sorted(c for c in queued if c not in self.driver.arms), [])
        self.driver.validate()

    def test_every_queued_command_a_program_reaches_adds_its_handlers(self):
        for program in self.programs:
            with self.subTest(program=os.path.relpath(program, ROOT)):
                labels, seeds, driver = cl.derive(self.driver_path, [program], self.search, self.driver)
                have = set(labels)
                # the static graph alone, with no dispatch followed, from the seeds
                seen, work = set(), list(seeds)
                while work:
                    m = work.pop()
                    if m in seen:
                        continue
                    seen.add(m)
                    work.extend(driver.calls.get(m, ()))
                codes = {c for m in seen for c in driver.queues.get(m, ())}
                self.assertTrue(codes, "no command is queued from the seeds")
                for code in sorted(codes):
                    missing = sorted(h for h in driver.arms[code] if h not in have)
                    self.assertEqual(missing, [], code)

    def test_the_command_line_prints_the_same_list(self):
        program = os.path.join(ROOT, "src", "UTILS", "SD_card_identify.spin2")
        out = subprocess.run([sys.executable, "-I", os.path.join(HERE, "catalog_labels.py"), "--driver", self.driver_path,
                              "--program", program], capture_output=True, text=True, check=True).stdout.split()
        labels, _, _ = cl.derive(self.driver_path, [program], self.search, self.driver)
        self.assertEqual(out, labels)
        self.assertEqual(out, sorted(out, key=str.lower))


def cls_names(driver):
    return driver.names


if __name__ == "__main__":
    unittest.main(verbosity=1)
