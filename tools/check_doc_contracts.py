#!/usr/bin/env python3
"""check_doc_contracts.py -- does a documented code sample TEST a status the way the API returns it?

check_doc_api.sh proves a documented call EXISTS. It cannot see a correct method called with an
inverted test, which is how the quick-start sample `if not sd.mount(...)` shipped wrong for five
months: mount() returns SUCCESS (0), and `not 0` is TRUE in Spin2, so a healthy card read
"Mount failed!".

THE CONTRACT, derived from the driver every run (nothing here lists methods): a public method
of src/micro_sd_fat32_fs.spin2 whose return variable is named `status`, `handle`, `bytes_read`
or `bytes_written` returns 0 / a non-negative value on success and a NEGATIVE error code on
failure. Success is therefore never "true" and failure never "false": TRUE is -1 in Spin2, the
same 32 bits as E_TIMEOUT, so a truth test on one of these cannot be right.

THE CHECK, over the fenced ```spin2 blocks of the same user-facing Markdown set check_doc_api.sh
audits: in the condition of an if / ifnot / elseif / elseifnot / while / until line, a call to
one of those methods (receiver.method(...)) must be followed by a comparison operator
(after any closing parentheses). A call that is negated (not / ! / ifnot / elseifnot / until)
or simply used as a truth value is reported. `if (st := sd.mount(...)) < 0` passes;
`if not sd.mount(...)` and `if sd.mount(...)` fail.

Opt-outs: the same marker and rules as check_doc_api.sh (an HTML comment on the line before
the fence, `<!-- api-audit: <reason> -->`, for a block that does not claim to be callable),
and lines under a `' BEFORE` comment up to the next `' AFTER` comment, which a migration
guide uses to show the old wrong code on purpose.

NOT covered (stated, not hidden): a status stored and tested later through a flag, a test
spread over several lines, unqualified calls, inline code spans, and methods whose return
variable is named something else (counts, booleans). A status-returning method with an
unusual return name needs its name added to STATUS_RETURNS below.

Usage:  tools/check_doc_contracts.py [--root <repo-root>] [--self-test]
Exit:   0 clean | 1 at least one sample tests a status wrongly | 2 nothing could be checked
"""
import os
import re
import subprocess
import sys

STATUS_RETURNS = ("status", "handle", "bytes_read", "bytes_written")
DRIVER = "src/micro_sd_fat32_fs.spin2"
EXCLUDE = re.compile(r"^(DOCs/Plans/|DOCs/Agent-Reports/|DOCs/Analysis/|DOCs/procedures/|\.claude/|diagnostic-tests/)")
COND = re.compile(r"^\s*(repeat\s+while|repeat\s+until|elseifnot|elseif|ifnot|if|while|until)\b(.*)$", re.I)
NEGATING_KW = {"ifnot", "elseifnot", "until", "repeat until"}
CMP = re.compile(r"^\s*(<>|==|=>|=<|<=|>=|<|>|=)")
CALL = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)\s*\(")


def status_methods(driver_text):
    names = set()
    ret = r"(?:%s)" % "|".join(STATUS_RETURNS)
    for m in re.finditer(r"^PUB\s+([A-Za-z0-9_]+)\s*\([^)]*\)\s*:\s*(" + ret + r")\b", driver_text, re.M | re.I):
        names.add(m.group(1).lower())
    return names


def strip_comment(line):
    inq = False
    for i, ch in enumerate(line):
        if ch == '"':
            inq = not inq
        elif ch == "'" and not inq:
            return line[:i]
    return line


def call_end(text, open_idx):
    """index just past the paren matching text[open_idx] == '(', or -1"""
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    return -1


def judge_line(code, methods):
    """-> list of (receiver.method, why) for one line of Spin2 code"""
    m = COND.match(code)
    if not m:
        return []
    kw = re.sub(r"\s+", " ", m.group(1).lower())
    cond = m.group(2)
    out = []
    for c in CALL.finditer(cond):
        if c.group(2).lower() not in methods:
            continue
        end = call_end(cond, c.end() - 1)
        if end < 0:
            continue
        rest = cond[end:]
        while rest.lstrip().startswith(")"):
            rest = rest.lstrip()[1:]
        compared = bool(CMP.match(rest))
        before = cond[:c.start()].rstrip()
        negated = kw in NEGATING_KW or bool(re.search(r"(?:^|[^A-Za-z0-9_])(not|!)\s*\(*$", before, re.I)) \
            or before.endswith("!")
        name = "%s.%s" % (c.group(1), c.group(2))
        if compared:
            continue
        if negated:
            out.append((name, "negated: `not` on a status that is 0 on success reads success as failure"))
        else:
            out.append((name, "used as a truth value: the call returns 0 / non-negative on success and a negative code on failure, so compare it (< 0, == 0)"))
    return out


def scan_markdown(path, text, methods):
    findings = []
    in_block = False
    skip_block = False
    before = False
    prev = ""
    for n, line in enumerate(text.splitlines(), 1):
        fence = re.match(r"^\s*```\s*([A-Za-z0-9_+-]*)", line)
        if fence:
            if not in_block:
                in_block = fence.group(1).lower().startswith("spin")
                skip_block = bool(re.search(r"<!--\s*api-audit:\s*\S", prev))
            else:
                in_block = False
                skip_block = False
            prev = line
            continue
        if in_block:
            # a migration sample shows the OLD wrong code on purpose: lines between a
            # `' BEFORE` comment and the next `' AFTER` comment (or the fence end) are exempt
            if re.match(r"^\s*'\s*BEFORE\b", line, re.I):
                before = True
            elif re.match(r"^\s*'\s*AFTER\b", line, re.I):
                before = False
        else:
            before = False
        if in_block and not skip_block and not before:
            for name, why in judge_line(strip_comment(line), methods):
                findings.append((path, n, name, why, line.strip()))
        prev = line
    return findings


def self_test():
    methods = {"mount", "readhandle", "openfileread", "iscomplete_not_status"}
    cases = [
        ("if not sd.mount(CS, MOSI, MISO, SCK)", True),
        ("if sd.mount(CS, MOSI, MISO, SCK)", True),
        ("ifnot sd.mount(CS, MOSI, MISO, SCK)", True),
        ("if sd.mount(CS, MOSI, MISO, SCK) < 0", False),
        ("if (st := sd.mount(CS, MOSI, MISO, SCK)) < 0", False),
        ("if sd.readHandle(h, @buf, 512)", True),
        ("if sd.readHandle(h, @buf, 512) > 0 AND ok", False),
        ("while sd.readHandle(h, @buf, 512) <> 0", False),
        ("  elseif not sd.openFileRead(p)", True),
        ("status := sd.mount(CS, MOSI, MISO, SCK)", False),
        ("if not sd.isFileContiguous(@path)", False),  # a boolean predicate is not in the set
    ]
    bad = 0
    for code, expect in cases:
        got = bool(judge_line(code, methods))
        flag = "ok " if got == expect else "BAD"
        if got != expect:
            bad += 1
        print("%s flagged=%-5s expected=%-5s  %s" % (flag, got, expect, code))
    print("self-test: %d case(s), %d wrong" % (len(cases), bad))
    return 1 if bad else 0


def main(argv):
    if "--self-test" in argv:
        return self_test()
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    if "--root" in argv:
        root = os.path.abspath(argv[argv.index("--root") + 1])
    drv = os.path.join(root, DRIVER)
    if not os.path.isfile(drv):
        print("check_doc_contracts: %s not found -- nothing checked" % drv, file=sys.stderr)
        return 2
    with open(drv, encoding="utf-8", errors="replace") as f:
        methods = status_methods(f.read())
    if not methods:
        print("check_doc_contracts: derived zero status-returning methods from the driver -- nothing checked", file=sys.stderr)
        return 2
    try:
        listed = subprocess.run(["git", "-C", root, "ls-files", "--full-name", "*.md"],
                                capture_output=True, text=True, check=True).stdout.split("\n")
    except (OSError, subprocess.CalledProcessError) as e:
        print("check_doc_contracts: cannot list tracked Markdown (%s) -- nothing checked" % e, file=sys.stderr)
        return 2
    docs = sorted(p for p in listed if p and not EXCLUDE.match(p))
    if not docs:
        print("check_doc_contracts: no user-facing Markdown discovered -- nothing checked", file=sys.stderr)
        return 2
    findings = []
    blocks = 0
    for rel in docs:
        full = os.path.join(root, rel)
        if not os.path.isfile(full):
            continue
        with open(full, encoding="utf-8", errors="replace") as f:
            text = f.read()
        blocks += len(re.findall(r"^\s*```\s*spin", text, re.M | re.I))
        findings += scan_markdown(rel, text, methods)
    print("doc contracts: %d status-returning method(s) derived from the driver; %d document(s), %d spin block(s) scanned"
          % (len(methods), len(docs), blocks))
    for path, n, name, why, src in findings:
        print("  %s:%d  %s -- %s\n      %s" % (path, n, name, why, src))
    if findings:
        print("RESULT: FAIL -- %d sample(s) test a status wrongly" % len(findings))
        return 1
    print("RESULT: PASS -- no sample tests a status-returning call by truth value")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
