#!/usr/bin/env python3
"""
seed_verdict.py - say, per test title, whether a suite run against a seeded driver caught it

Usage:
    python3 -I seed_verdict.py MUTATION LOG [--suite SUITE] [--run-exit N]
    python3 -I seed_verdict.py --selftest

MUTATION is a name in seed_fault_expected.json; LOG is the run_test.sh log of one suite run
against that mutant's tree. The suite is read from the log's download line unless --suite
names it. --run-exit is run_test.sh's own exit status when the caller has it (lib_verdict.sh
defines them): 1 (compile failed), 2 (download failed), 3 (timeout) and 64 (usage error) mean
the suite did not complete; 6 (the seal refused the binary) means it never ran, and no line of the
log is read as a result. 0, 4 (completed, the terminal exited non-zero) and 5 (completed with
failure markers -- every caught mutant) mean it ran, and the log decides.

For every title in the mutation's must_fail list for that suite, one verdict:

  FAIL        caught: the test ran and scored a failure (good)
  PASS        survived: the test ran and scored a pass against the wrong driver (bad)
  ABSENT      the suite ran to its end and the title never started
  SUITE-DIED  the suite did not run to its end (no log, compile or download failure, timeout,
              a hang signature, no END_SESSION, or no totals line) and the title has no score

A title that started and scored nothing in a suite that finished is reported FAIL, because the
framework's own count check scores it a failure; the line says so. A title that ran more than
once is FAIL if any run failed, PASS only if every run passed.

Then the OTHER failing titles (tests that failed and are not in must_fail; the mutation's
also_expected titles are marked) and one overall line:

  KILLED        every must_fail title is FAIL
  SURVIVED      at least one must_fail title is PASS
  INCONCLUSIVE  no title passed, but some are ABSENT or SUITE-DIED

Exit status: 0 KILLED, 1 SURVIVED, 3 INCONCLUSIVE, 2 usage or an unreadable manifest/log argument.
"""

import argparse
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "seed_fault_expected.json")

TEST_START = re.compile(r"\* Test #(\d+): (.*?)\s*$")
TEST_SCORE = re.compile(r"->\s+(pass|FAIL)\b")
TOTALS = re.compile(r"\* (\d+) Tests - Pass: (\d+), Fail: (\d+)")
DOWNLOAD = re.compile(r"Starting download: (\w+)\.bin")


def load_manifest(path):
    try:
        with open(path, "rb") as handle:
            return json.loads(handle.read().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit("manifest %s unusable: %s" % (path, exc))


def read_log(path):
    try:
        with open(path, "rb") as handle:
            return handle.read().decode("utf-8", errors="replace").split("\n")
    except OSError:
        return None


def parse_log(lines):
    """Return (tests, facts): tests is a list of [number, title, score] in log order, where
    score is 'pass', 'FAIL' or None; facts describes how the run ended."""
    tests = []
    facts = {"suite": None, "end_session": False, "timeout": False, "hang": False,
             "totals": None, "shortfall": 0}
    current = None
    for line in lines:
        match = DOWNLOAD.search(line)
        if match and facts["suite"] is None:
            facts["suite"] = match.group(1)
        if "[SYSTEM] Timeout expired" in line:
            facts["timeout"] = True
        if "HANG SIGNATURE" in line:
            facts["hang"] = True
        if "END_SESSION" in line and "End Markers:" not in line:
            facts["end_session"] = True
        if "SUB-CHECK SHORTFALL" in line:
            facts["shortfall"] += 1
        match = TOTALS.search(line)
        if match:
            facts["totals"] = tuple(int(g) for g in match.groups())
        match = TEST_START.search(line)
        if match:
            current = [int(match.group(1)), match.group(2), None]
            tests.append(current)
            continue
        match = TEST_SCORE.search(line)
        if match and current is not None:
            if current[2] != "FAIL":            # a failure is never overwritten by a later pass line
                current[2] = match.group(1)
    return tests, facts


def suite_died(lines, facts, run_exit):
    """The reason the suite did not run to its end, or None."""
    if lines is None:
        return "no log"
    if run_exit == 6:
        return "run_test.sh exited 6: the seal refused the binary before the download"
    if run_exit in (1, 2, 3, 64):
        return "run_test.sh exited %d" % run_exit
    if not any(line.strip() for line in lines):
        return "empty log"
    if facts["suite"] is None and facts["totals"] is None and not facts["end_session"]:
        return "no download line and no test output (compile or download failure)"
    if facts["timeout"]:
        return "timeout expired"
    if facts["hang"]:
        return "hang signature in the log"
    if not facts["end_session"]:
        return "END_SESSION never seen"
    if facts["totals"] is None:
        return "no totals line"
    return None


def classify(titles, tests, died):
    """One verdict per must_fail title: (verdict, note)."""
    out = {}
    for title in titles:
        runs = [t for t in tests if t[1] == title]
        if not runs:
            out[title] = ("SUITE-DIED", died) if died else ("ABSENT", "the title never started")
            continue
        scores = [t[2] for t in runs]
        if "FAIL" in scores:
            out[title] = ("FAIL", "ran %d time(s)" % len(runs) if len(runs) > 1 else "")
        elif all(s == "pass" for s in scores):
            out[title] = ("PASS", "ran %d time(s)" % len(runs) if len(runs) > 1 else "")
        elif died:
            out[title] = ("SUITE-DIED", "started, no score; " + died)
        else:
            out[title] = ("FAIL", "started and scored nothing; the framework's count check scores that a failure")
    return out


def verdict_line(results):
    verdicts = [v for v, _ in results.values()]
    if "PASS" in verdicts:
        return "SURVIVED", 1
    if verdicts and all(v == "FAIL" for v in verdicts):
        return "KILLED", 0
    return "INCONCLUSIVE", 3


def report(mutation_name, manifest, lines, suite_arg, run_exit, out):
    mutation = next((m for m in manifest["mutations"] if m["name"] == mutation_name), None)
    if mutation is None:
        out("no mutation named %s in the manifest" % mutation_name)
        return 2
    tests, facts = parse_log(lines or [])
    suite = suite_arg or facts["suite"]
    if suite is None:
        if len(mutation["suites"]) == 1:
            suite = next(iter(mutation["suites"]))
        else:
            out("the log does not name its suite; give --suite (one of: %s)" % ", ".join(sorted(mutation["suites"])))
            return 2
    if suite not in mutation["suites"]:
        out("mutation %s names no must_fail titles for %s (it names: %s)"
            % (mutation_name, suite, ", ".join(sorted(mutation["suites"]))))
        return 2
    groups = mutation["suites"][suite]
    must = list(groups.get("must_fail", []))
    also = set(groups.get("also_expected", []))
    died = suite_died(lines, facts, run_exit)
    if run_exit == 6:
        tests = []          # nothing was downloaded: no line of the log is this run's result
    results = classify(must, tests, died)

    out("mutation %s against %s" % (mutation_name, suite))
    out("run: %s" % ("DID NOT COMPLETE (%s)" % died if died else "completed (END_SESSION and a totals line)"))
    if facts["shortfall"]:
        out("run: %d SUB-CHECK SHORTFALL line(s) in the log" % facts["shortfall"])
    for title in must:
        verdict, note = results[title]
        out("  %-10s %s%s" % (verdict, title, "  [%s]" % note if note else ""))
    if not must:
        out("  (the mutation names no must_fail title for this suite)")

    other = []
    seen = set()
    for number, title, score in tests:
        if score == "FAIL" and title not in must and (number, title) not in seen:
            seen.add((number, title))
            other.append((number, title))
    out("OTHER failing titles: %d" % len(other))
    for number, title in other:
        out("  #%-4d %s%s" % (number, title, "  [also_expected]" if title in also else ""))

    word, status = verdict_line(results)
    out("VERDICT: %s (%d of %d must_fail title(s) FAIL)"
        % (word, sum(1 for v, _ in results.values() if v == "FAIL"), len(must)))
    return status


# ---------------------------------------------------------------------------------------------

def synth_log(tests, end=True, totals=True, timeout=False, hang=False, suite="SD_RT_demo_tests"):
    lines = ["=== Headless Mode Session Started ===",
             'End Markers: "END_SESSION", "DEBUG_END_SESSION"',
             "[2026-11-03T10:00:00.000] [SYSTEM] Starting download: %s.bin to RAM" % suite]
    for number, (title, score) in enumerate(tests, 1):
        lines.append("[2026-11-03T10:00:01.000] Cog1  * Test #%d: %s" % (number, title))
        if score == "pass":
            lines.append("[2026-11-03T10:00:01.001] Cog1     -> pass")
        elif score == "FAIL":
            lines.append("[2026-11-03T10:00:01.001] Cog1    Sub-Test: something")
            lines.append("[2026-11-03T10:00:01.001] Cog1     -> Sub-FAIL")
            lines.append("[2026-11-03T10:00:01.002] Cog1     -> FAIL")
    if totals:
        lines.append("[2026-11-03T10:00:09.000] Cog1  * %d Tests - Pass: 0, Fail: 0" % len(tests))
    if hang:
        lines.append("[2026-11-03T10:00:09.500] Cog0  HANG SIGNATURE: C worker-wiped")
    if timeout:
        lines.append("[2026-11-03T10:05:00.000] [SYSTEM] Timeout expired")
    if end:
        lines.append('[2026-11-03T10:00:10.000] [SYSTEM] End marker "END_SESSION" detected - initiating shutdown')
    return lines


def selftest():
    manifest = {"mutations": [{
        "name": "demo", "suites": {"SD_RT_demo_tests": {
            "must_fail": ["A", "B", "C"], "also_expected": ["X"]}}}]}
    failures = 0

    def run(lines, run_exit=None):
        captured = []
        status = report("demo", manifest, lines, None, run_exit, captured.append)
        return status, "\n".join(captured)

    def expect(title, condition):
        nonlocal failures
        if not condition:
            failures += 1
        print("selftest: %-64s %s" % (title, "ok" if condition else "WRONG"))

    status, text = run(synth_log([("A", "FAIL"), ("B", "FAIL"), ("C", "FAIL"), ("Z", "pass")]))
    expect("every must_fail title failing is KILLED, exit 0", status == 0 and "VERDICT: KILLED" in text)

    status, text = run(synth_log([("A", "FAIL"), ("B", "pass"), ("C", "FAIL")]))
    expect("a must_fail title that passed is PASS and SURVIVED, exit 1",
           status == 1 and re.search(r"PASS\s+B", text) is not None and "VERDICT: SURVIVED" in text)

    status, text = run(synth_log([("A", "FAIL"), ("C", "FAIL")]))
    expect("a title that never started in a finished suite is ABSENT, INCONCLUSIVE, exit 3",
           status == 3 and re.search(r"ABSENT\s+B", text) is not None and "VERDICT: INCONCLUSIVE" in text)

    status, text = run(synth_log([("A", "FAIL")], end=False, timeout=True, totals=False))
    expect("a timed-out suite: unseen titles are SUITE-DIED, the failed one stays FAIL",
           status == 3 and re.search(r"SUITE-DIED\s+B", text) is not None and re.search(r"FAIL\s+A", text) is not None)

    status, text = run(synth_log([("A", "FAIL"), ("B", "FAIL"), ("C", "FAIL")], hang=True))
    expect("a hang signature marks the run as not completed even when every title failed",
           "DID NOT COMPLETE" in text and "hang signature" in text and status == 0)

    status, text = run(synth_log([("A", "FAIL")], totals=False))
    expect("END_SESSION without a totals line is SUITE-DIED for the titles not seen",
           re.search(r"SUITE-DIED\s+B", text) is not None and "no totals line" in text)

    status, text = run(None)
    expect("a missing log is SUITE-DIED for every title",
           status == 3 and text.count("SUITE-DIED") == 3 and "no log" in text)

    status, text = run(synth_log([("A", "FAIL")]), run_exit=1)
    expect("run_test.sh exit 1 (compile failure) is SUITE-DIED for the unseen titles",
           re.search(r"SUITE-DIED\s+B", text) is not None)

    status, text = run(synth_log([("A", "FAIL"), ("B", "FAIL"), ("C", "FAIL")]), run_exit=5)
    expect("run_test.sh exit 5 (completed, failure markers) is judged from the log: KILLED",
           status == 0 and "VERDICT: KILLED" in text)

    status, text = run(synth_log([("A", "FAIL")]), run_exit=64)
    expect("run_test.sh exit 64 (usage error) is SUITE-DIED for the unseen titles",
           re.search(r"SUITE-DIED\s+B", text) is not None)

    status, text = run(synth_log([("A", "FAIL"), ("B", "FAIL"), ("C", "FAIL")]), run_exit=6)
    expect("run_test.sh exit 6 (the seal refused the binary) is never KILLED, and says why",
           status != 0 and "VERDICT: KILLED" not in text and "seal refused" in text)

    status, text = run(synth_log([("A", "FAIL"), ("B", "FAIL"), ("C", "FAIL"), ("X", "FAIL"), ("Y", "FAIL"), ("Z", "pass")]))
    expect("other failing titles are listed, also_expected marked",
           "OTHER failing titles: 2" in text and re.search(r"X\s+\[also_expected\]", text) is not None
           and re.search(r"Y\s*$", text, re.M) is not None)

    status, text = run(synth_log([("A", "pass"), ("A", "FAIL"), ("B", "pass"), ("B", "pass"), ("C", "FAIL")]))
    expect("a title run twice is FAIL if either run failed, PASS only if all passed",
           re.search(r"FAIL\s+A", text) is not None and re.search(r"PASS\s+B", text) is not None)

    lines = synth_log([("A", "FAIL"), ("B", "FAIL")], end=False, totals=False, timeout=True)
    lines.append("[2026-11-03T10:00:01.500] Cog1  * Test #3: C")
    lines.append("[2026-11-03T10:00:01.501] Cog1     -> Sub-FAIL")
    status, text = run(lines)
    expect("a test cut off after a Sub-FAIL line is SUITE-DIED: only its own result line scores",
           re.search(r"SUITE-DIED\s+C", text) is not None)

    lines = synth_log([("A", "FAIL"), ("B", "FAIL")])
    lines.append("[2026-11-03T10:00:01.500] Cog1  * Test #3: C")
    status, text = run(lines)
    expect("a test that started and scored nothing, in a finished suite, is FAIL with a note",
           re.search(r"FAIL\s+C\s+\[started and scored nothing", text) is not None)

    print("selftest: %s" % ("all cases behaved" if failures == 0 else "%d case(s) WRONG" % failures))
    return 0 if failures == 0 else 1


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("mutation", nargs="?")
    parser.add_argument("log", nargs="?")
    parser.add_argument("--suite")
    parser.add_argument("--run-exit", type=int)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.mutation or not args.log:
        parser.error("give a mutation name and a log, or --selftest")
    return report(args.mutation, load_manifest(MANIFEST), read_log(args.log), args.suite,
                  args.run_exit, print)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
