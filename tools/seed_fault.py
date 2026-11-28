#!/usr/bin/env python3
"""
seed_fault.py - build a copy of the tree with ONE plausible wrong edit in the driver or in a utility

Usage:
    python3 -I seed_fault.py --list
    python3 -I seed_fault.py --check            every mutation's target occurs exactly once in
                                                the driver and every named test title exists
    python3 -I seed_fault.py NAME [NAME ...]    make tools/logs/seed/NAME/ for each name
    python3 -I seed_fault.py --batch TREE N1,N2,...
                                                make tools/logs/seed/TREE/ (TREE begins batch-) holding
                                                every named edit at once, for a batch seed_campaign.sh
                                                planned; edits that overlap are refused
    python3 -I seed_fault.py --selftest

Mutations live in seed_fault_expected.json beside this script. For each, the manifest names
the regression suites and the test titles that must fail when the suite runs against the
mutated driver; a suite that stays green against it has a gap. A mutation edits the driver
unless it carries a "file" (a path from the repository root, such as a utility library), in
which case the edit is made in that file of the copy.

--check reads a suite's live code only (live_code()): a test commented out, which is how a test
is disabled, does not count as one that catches a mutation. A mutation whose every catching test
is disabled moves to the manifest's "uncovered" list, which no tool runs; its "uncovered_comment"
says how it comes back.

A mutation may also carry "pending": {"file": <path from the repository root>, "titles": [...]}.
It names the test that catches the mutation but waits in a file no suite sweep runs yet (a
src/regression-tests/pending/ file). --check proves the file exists and each title is a
startTest() argument in it, exactly as it does for a suite. The swept suites do not catch such a
mutation, so its "suites" entry for them carries survivor_check; when the test is promoted into a
suite, its titles move to that suite's must_fail and "pending" is removed. seed_campaign.sh and
seed_verdict.py ignore the field.

A tree is made by copying src/, tools/ and diagnostic-tests/ (without tools/logs, binaries
or caches) into tools/logs/seed/NAME/, then applying the one edit to that copy's driver.
The edit is refused, and no tree is made, unless its target text occurs EXACTLY ONCE in
the driver. The driver is written by encoding the new text, writing it to a temporary file
beside it, and replacing the driver with it: the file is never truncated in place.

Compile only the suites a mutation names, inside its tree:
    cd tools/logs/seed/NAME/tools && ./compile_one.sh src/regression-tests/<suite>.spin2

Exit status: 0 done, 1 refused or a check failed, 2 usage or an unreadable manifest.
"""

import argparse
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MANIFEST = os.path.join(HERE, "seed_fault_expected.json")
SEED_BASE = os.path.join("tools", "logs", "seed")
COPIED = ("src", "tools", "diagnostic-tests")
SKIPPED = ("logs", "archive", "__pycache__", ".pnut-cache", "*.bin", "*.binary", "*.map",
           "*.lst", "*.obj", "*.flash")


class Refused(Exception):
    pass


def load_manifest(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise SystemExit("manifest %s unusable: %s" % (path, exc))
    names = [m["name"] for m in data["mutations"]]
    if len(set(names)) != len(names):
        raise SystemExit("manifest repeats a mutation name")
    return data


def read_text(path):
    with open(path, "rb") as handle:
        return handle.read().decode("utf-8")


def live_code(text):
    """The Spin2 text with its comments blanked and its strings kept, newlines kept. A `'` outside
    a string comments to the end of the line; `{` opens a block comment that nests (`{{` too) and
    closes at its matching `}`. A test commented out in either form is a disabled test, and
    its startTest() call must not count as a test that catches a mutation."""
    out = []
    depth = 0
    in_str = False
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if depth:
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            out.append("\n" if c == "\n" else " ")
        elif in_str:
            in_str = c != '"' and c != "\n"
            out.append(c)
        elif c == '"':
            in_str = True
            out.append(c)
        elif c == "{":
            depth = 1
            out.append(" ")
        elif c == "'":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def title_helpers(suite_text):
    """Names of the suite's methods that hand their first parameter to startTest()."""
    helpers = []
    pieces = re.split(r'(?m)^(?=(?:PUB|PRI)\s)', suite_text)
    for piece in pieces:
        head = re.match(r'(?:PUB|PRI)\s+(\w+)\s*\(\s*(\w+)', piece)
        if head is None:
            continue
        name, first_param = head.group(1), head.group(2)
        if re.search(r'startTest\s*\(\s*' + re.escape(first_param) + r'\s*\)', piece):
            helpers.append(name)
    return helpers


def count_start_test(suite_text, title):
    """Times the title is the argument of a startTest call, directly or through a helper
    that passes its first parameter to startTest(); not merely text found in the file."""
    quoted = '@"' + title + '"'
    pattern = re.compile(r'startTest\s*\(\s*' + re.escape(quoted) + r'\s*\)')
    total = len(pattern.findall(suite_text))
    # A title held in a DAT string (NAME BYTE "title", 0), which keeps it out of the debug data
    # image, is the argument of startTest(@NAME).
    holder = re.compile(r'(?m)^(\w+)[ \t]+BYTE[ \t]+' + re.escape('"' + title + '"') + r'[ \t]*,[ \t]*0[ \t]*$')
    names = holder.findall(suite_text)
    for name in names:
        total += len(re.findall(r'startTest\s*\(\s*@' + re.escape(name) + r'\s*\)', suite_text))
    for helper in title_helpers(suite_text):
        call = re.compile(r'(?<![\w.])' + re.escape(helper) + r'\s*\(\s*' + re.escape(quoted))
        total += len(call.findall(suite_text))
        # The DAT-string form through a helper: HELPER(@NAME, ...).
        for name in names:
            byname = re.compile(r'(?<![\w.])' + re.escape(helper) + r'\s*\(\s*@' + re.escape(name) + r'\s*[,)]')
            total += len(byname.findall(suite_text))
    return total


def target_file(base, data, mutation):
    """The file of the tree under base that the mutation edits: its own "file", else the driver."""
    return os.path.join(base, mutation.get("file", data["driver"]))


def count_target(driver_path, mutation):
    text = read_text(driver_path)
    return text.count(mutation["target"])


def require_once(driver_path, mutation):
    found = count_target(driver_path, mutation)
    if found != 1:
        raise Refused("mutation %s: its target occurs %d time(s) in %s, not exactly once"
                      % (mutation["name"], found, driver_path))


def apply_mutation(driver_path, mutation):
    """Replace the one occurrence of the target; encode first, write a temp file, os.replace."""
    require_once(driver_path, mutation)
    text = read_text(driver_path)
    changed = text.replace(mutation["target"], mutation["replacement"], 1)
    if changed == text:
        raise Refused("mutation %s: the replacement leaves the driver unchanged" % mutation["name"])
    encoded = changed.encode("utf-8")
    temp_path = driver_path + ".seed-tmp"
    with open(temp_path, "wb") as handle:
        handle.write(encoded)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp_path, driver_path)


def make_tree(root, data, name):
    by_name = {m["name"]: m for m in data["mutations"]}
    if name not in by_name:
        raise Refused("no mutation named %s (see --list)" % name)
    mutation = by_name[name]
    source_driver = target_file(root, data, mutation)
    require_once(source_driver, mutation)            # refuse before anything is copied
    destination = os.path.join(root, SEED_BASE, name)
    if os.path.exists(destination):
        raise Refused("%s exists; remove it yourself to rebuild" % destination)
    os.makedirs(destination)
    try:
        ignore = shutil.ignore_patterns(*SKIPPED)
        for sub in COPIED:
            shutil.copytree(os.path.join(root, sub), os.path.join(destination, sub), ignore=ignore)
        apply_mutation(target_file(destination, data, mutation), mutation)
    except Exception:
        # a tree whose edit did not land is the live driver under a mutation's name: none is left
        shutil.rmtree(destination, ignore_errors=True)
        raise
    return destination


def make_batch_tree(root, data, tree_name, names):
    """One tree holding every named mutation's edit, for a batch seed_campaign.sh planned. Each
    target must occur exactly once in the source and still exactly once after the edits before
    it are applied, so two edits that overlap are refused, and no tree is left behind."""
    by_name = {m["name"]: m for m in data["mutations"]}
    if tree_name in by_name:
        raise Refused("a batch tree may not take a mutation's name (%s)" % tree_name)
    if not re.match(r"^batch-[A-Za-z0-9_.-]+$", tree_name) or ".." in tree_name:
        raise Refused("a batch tree's name begins batch- and is one plain name, not %r" % tree_name)
    if len(names) < 2 or len(set(names)) != len(names):
        raise Refused("a batch names two or more different mutations")
    for name in names:
        if name not in by_name:
            raise Refused("no mutation named %s (see --list)" % name)
        require_once(target_file(root, data, by_name[name]), by_name[name])
    destination = os.path.join(root, SEED_BASE, tree_name)
    if os.path.exists(destination):
        raise Refused("%s exists; remove it yourself to rebuild" % destination)
    os.makedirs(destination)
    try:
        ignore = shutil.ignore_patterns(*SKIPPED)
        for sub in COPIED:
            shutil.copytree(os.path.join(root, sub), os.path.join(destination, sub), ignore=ignore)
        for name in names:
            apply_mutation(target_file(destination, data, by_name[name]), by_name[name])
    except Refused as exc:
        shutil.rmtree(destination, ignore_errors=True)
        raise Refused("batch %s: %s (the edits overlap; no tree is left)" % (tree_name, exc))
    except Exception:
        # any other failure (a copy, a write) leaves no tree either: a part-made tree is not the batch's
        shutil.rmtree(destination, ignore_errors=True)
        raise
    return destination


def check_pending(root, mutation, emit):
    """Problems with the mutation's "pending" entry: the unswept file that holds the test which
    catches it, and the titles it names. The entry is {"file": <path from the repository root>,
    "titles": [<startTest titles>]}. It records where the catching test waits; the swept suites
    do not catch the mutation until that test is promoted, so the mutation's "suites" carries
    survivor_check for them. Nothing here runs the file."""
    pending = mutation.get("pending")
    if pending is None:
        return 0
    problems = 0
    path = os.path.join(root, pending["file"])
    if not os.path.exists(path):
        emit("  %-34s %-14s no such file" % (pending["file"], "pending"))
        return 1
    text = live_code(read_text(path))
    for title in pending["titles"]:
        seen = count_start_test(text, title)
        mark = "ok" if seen >= 1 else "MISSING"
        if seen < 1:
            problems += 1
        emit("  %-34s %-14s %-7s %s" % (os.path.basename(pending["file"]), "pending", mark, title))
    return problems


def check(root, data):
    problems = 0
    for mutation in data["mutations"]:
        driver = target_file(root, data, mutation)
        found = count_target(driver, mutation)
        status = "ok" if found == 1 else "WRONG"
        if found != 1:
            problems += 1
        print("%-34s target occurs %d time(s): %s" % (mutation["name"], found, status))
        for suite, groups in mutation["suites"].items():
            suite_path = os.path.join(root, "src", "regression-tests", suite + ".spin2")
            if not os.path.exists(suite_path):
                print("  %s: no such suite file" % suite)
                problems += 1
                continue
            suite_text = live_code(read_text(suite_path))
            for kind, titles in groups.items():
                for title in titles:
                    seen = count_start_test(suite_text, title)
                    mark = "ok" if seen >= 1 else "MISSING"
                    if seen < 1:
                        problems += 1
                    print("  %-34s %-14s %-7s %s" % (suite, kind, mark, title))
        problems += check_pending(root, mutation, print)
    print("check:%s" % ("clean" if problems == 0 else "%d problem(s)" % problems))
    return 0 if problems == 0 else 1


def listing(data):
    for mutation in data["mutations"]:
        print("%-34s %s: %s" % (mutation["name"], mutation["helper"], mutation["edit"]))
        print("%-34s suites: %s" % ("", ", ".join(sorted(mutation["suites"]))))
    return 0


def selftest():
    base = os.path.join(ROOT, SEED_BASE)
    os.makedirs(base, exist_ok=True)
    work = tempfile.mkdtemp(prefix=".selftest-", dir=base)
    failures = 0

    def expect(title, condition):
        nonlocal failures
        if not condition:
            failures += 1
        print("selftest: %-60s %s" % (title, "ok" if condition else "WRONG"))

    try:
        mini = os.path.join(work, "mini")
        for sub in COPIED:
            os.makedirs(os.path.join(mini, sub))
        driver_rel = os.path.join("src", "micro_sd_fat32_fs.spin2")
        driver = os.path.join(mini, driver_rel)
        original = "alpha\nbeta\nbeta\ngamma\nbox ─ comment\n"
        with open(driver, "wb") as handle:
            handle.write(original.encode("utf-8"))

        util_rel = os.path.join("src", "UTILS", "lib.spin2")
        os.makedirs(os.path.dirname(os.path.join(mini, util_rel)))
        util_original = "one\ntwo\ngamma\n"
        with open(os.path.join(mini, util_rel), "wb") as handle:
            handle.write(util_original.encode("utf-8"))

        def spec(name, target, replacement, file=None):
            made = {"name": name, "target": target, "replacement": replacement,
                    "helper": "h", "edit": "e", "suites": {}}
            if file is not None:
                made["file"] = file
            return made

        data = {"driver": driver_rel, "mutations": [
            spec("absent", "delta", "x"),
            spec("duplicated", "beta", "x"),
            spec("once", "gamma", "GAMMA"),
            spec("same", "alpha", "alpha"),
            spec("in-utility", "two", "TWO", util_rel),
            spec("utility-absent", "alpha", "x", util_rel),
        ]}

        def refused(name):
            try:
                make_tree(mini, data, name)
            except Refused:
                return True
            return False

        expect("a target that is absent is refused", refused("absent"))
        expect("a target that occurs twice is refused", refused("duplicated"))
        expect("a replacement that changes nothing is refused", refused("same"))
        expect("a refusal makes no tree",
               not os.path.exists(os.path.join(mini, SEED_BASE, "absent"))
               and not os.path.exists(os.path.join(mini, SEED_BASE, "duplicated")))
        expect("a refusal leaves the source driver as it was",
               read_text(driver) == original)

        tree = make_tree(mini, data, "once")
        mutated = read_text(os.path.join(tree, driver_rel))
        expect("a target that occurs once is replaced in the copy",
               mutated == original.replace("gamma", "GAMMA"))
        expect("the source driver is not touched by a good run", read_text(driver) == original)
        expect("no temporary file is left beside the copy",
               not os.path.exists(os.path.join(tree, driver_rel + ".seed-tmp")))
        expect("an existing tree is not overwritten", refused("once"))

        # A failure after the copy (the edit's write, here an OSError) leaves no tree: a tree whose edit did not land
        # would be the live driver under the mutation's name.
        live_apply = globals()["apply_mutation"]

        def broken_apply(path, mutation):
            raise OSError("the edit could not be written (selftest)")

        def fails_clean(make):
            globals()["apply_mutation"] = broken_apply
            try:
                make()
            except OSError:
                return True
            except Refused:
                return False
            finally:
                globals()["apply_mutation"] = live_apply
            return False

        expect("a mutation's tree whose edit fails after the copy is removed",
               fails_clean(lambda: make_tree(mini, data, "in-utility"))
               and not os.path.exists(os.path.join(mini, SEED_BASE, "in-utility")))
        data["mutations"].append(spec("second-line", "alpha", "ALPHA2"))
        expect("a batch tree whose edit fails after the copy is removed",
               fails_clean(lambda: make_batch_tree(mini, data, "batch-demo-9", ["in-utility", "second-line"]))
               and not os.path.exists(os.path.join(mini, SEED_BASE, "batch-demo-9")))
        data["mutations"].pop()

        expect("a target absent from the mutation's own file is refused even if the driver has it",
               refused("utility-absent"))
        data["mutations"].append(spec("first-line", "alpha", "ALPHA"))
        batch = make_batch_tree(mini, data, "batch-demo-1", ["first-line", "in-utility"])
        expect("a batch tree carries every member's edit, each in its own file",
               read_text(os.path.join(batch, driver_rel)) == original.replace("alpha", "ALPHA")
               and read_text(os.path.join(batch, util_rel)) == util_original.replace("two", "TWO"))

        def batch_refused(tree_name, names):
            try:
                make_batch_tree(mini, data, tree_name, names)
            except Refused:
                return True
            return False

        data["mutations"].append(spec("eats-gamma", "gamma", "GAMMA"))
        expect("a batch whose second edit's target the first edit consumed is refused, and leaves no tree",
               batch_refused("batch-demo-2", ["once", "eats-gamma"])
               and not os.path.exists(os.path.join(mini, SEED_BASE, "batch-demo-2")))
        expect("a batch of one, a repeated member, a mutation's name and a bad name are refused",
               batch_refused("batch-demo-3", ["once"])
               and batch_refused("batch-demo-4", ["once", "once"])
               and batch_refused("first-line", ["once", "in-utility"])
               and batch_refused("demo-5", ["once", "in-utility"]))

        util_tree = make_tree(mini, data, "in-utility")
        expect("a mutation with a file edits that file of the copy",
               read_text(os.path.join(util_tree, util_rel)) == util_original.replace("two", "TWO"))
        expect("and leaves the copy's driver and the source utility as they were",
               read_text(os.path.join(util_tree, driver_rel)) == original
               and read_text(os.path.join(mini, util_rel)) == util_original)

        suite_text = 'utils.startTest(@"real title")\ndebug("  mentions @\\"only in text\\"")\n' \
                     '    utils.requireSetup(ok, @"SETUP: named only here")\n' \
                     '// @"comment title"\n' \
                     'PRI caseHelper(pTitle, x)\n    utils.startTest(pTitle)\n' \
                     'PRI runAll()\n    caseHelper(@"via helper", 1)\n    other(@"not a helper", 1)\n' \
                     'ttlHeld          BYTE    "held in a DAT string", 0\n' \
                     'ttlUnused        BYTE    "held but never started", 0\n' \
                     'ttlViaHelper     BYTE    "held and given to a helper", 0\n' \
                     'ttlOtherCall     BYTE    "held and given to a non-helper", 0\n' \
                     'PRI heldTest()\n    utils.startTest(@ttlHeld)\n' \
                     'PRI heldHelped()\n    caseHelper(@ttlViaHelper, 2)\n    other(@ttlOtherCall, 2)\n'
        expect("a title that is a startTest argument is found",
               count_start_test(suite_text, "real title") == 1)
        expect("a title passed to a helper that starts a test is found",
               count_start_test(suite_text, "via helper") == 1
               and count_start_test(suite_text, "not a helper") == 0)
        expect("a title held in a DAT string that startTest() is given by address is found; one never started is not",
               count_start_test(suite_text, "held in a DAT string") == 1
               and count_start_test(suite_text, "held but never started") == 0)
        expect("a title held in a DAT string that a helper is given by address is found; one given to a non-helper is not",
               count_start_test(suite_text, "held and given to a helper") == 1
               and count_start_test(suite_text, "held and given to a non-helper") == 0)
        disabled = ('PRI liveTest()\n    utils.startTest(@"live title")\n'
                    "' Disabled: a test commented out with a quote\n"
                    "' PRI quotedTest()\n'     utils.startTest(@\"quoted title\")\n"
                    "' Disabled: a test commented out as a block\n"
                    '{\nPRI blockTest()\n    utils.startTest(@"block title")\n    { a nested comment }\n'
                    '    utils.startTest(@"after nested")\n}\n'
                    'PRI braceInString()\n    utils.startTest(@"a { in a title")\n'
                    '    utils.startTest(@"live after the string")\n')
        live = live_code(disabled)
        expect("a disabled test, commented with a quote or as a nesting block, is not found; a live one is",
               count_start_test(live, "live title") == 1
               and count_start_test(live, "quoted title") == 0
               and count_start_test(live, "block title") == 0
               and count_start_test(live, "after nested") == 0)
        expect("a { inside a title string opens no comment",
               count_start_test(live, "a { in a title") == 1
               and count_start_test(live, "live after the string") == 1)
        expect("live_code() keeps every newline, so line numbers hold",
               live.count("\n") == disabled.count("\n"))
        expect("a title that appears only elsewhere in the file is not found",
               count_start_test(suite_text, "SETUP: named only here") == 0
               and count_start_test(suite_text, "comment title") == 0)

        pending_rel = os.path.join("src", "regression-tests", "pending", "waiting.spin2")
        os.makedirs(os.path.dirname(os.path.join(mini, pending_rel)))
        with open(os.path.join(mini, pending_rel), "wb") as handle:
            handle.write(suite_text.encode("utf-8"))
        lines = []
        expect("a pending title that is a startTest argument is found",
               check_pending(mini, {"pending": {"file": pending_rel, "titles": ["real title"]}},
                             lines.append) == 0)
        expect("a pending title that is absent, and a pending file that is absent, are problems",
               check_pending(mini, {"pending": {"file": pending_rel, "titles": ["no such title"]}},
                             lines.append) == 1
               and check_pending(mini, {"pending": {"file": pending_rel + ".gone", "titles": []}},
                                 lines.append) == 1)
        expect("a mutation with no pending entry has no pending problems",
               check_pending(mini, {}, lines.append) == 0)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("selftest: %s" % ("all cases behaved" if failures == 0 else "%d case(s) WRONG" % failures))
    return 0 if failures == 0 else 1


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("names", nargs="*")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--batch", nargs=2, metavar=("TREE", "NAME,NAME,..."))
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    data = load_manifest(MANIFEST)
    if args.list:
        return listing(data)
    if args.check:
        return check(ROOT, data)
    if args.batch:
        try:
            tree = make_batch_tree(ROOT, data, args.batch[0], [n for n in args.batch[1].split(",") if n])
            print("made %s" % tree)
            return 0
        except Refused as exc:
            print("REFUSED: %s" % exc)
            return 1
    if not args.names:
        parser.error("give a mutation name, or --list, --check or --selftest")
    status = 0
    for name in args.names:
        try:
            tree = make_tree(ROOT, data, name)
            print("made %s" % tree)
        except Refused as exc:
            print("REFUSED: %s" % exc)
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
