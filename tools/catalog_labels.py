#!/usr/bin/env python3
"""catalog_labels.py -- the driver methods a program depends on, derived from the source.

Usage:  python3 -I tools/catalog_labels.py --driver src/micro_sd_fat32_fs.spin2 --program <program.spin2>... [--csv]
        [--root DIR] [--search DIR]... [--why METHOD]

The catalog runner (catalog_pass.sh) records, beside every driver-dependent field a seating measures, the names of the
driver methods the field depends on, so that a later change to the driver re-measures only the fields its diff reaches.
A hand-kept list of those names missed six things under two independent readers; this tool derives the list instead.
It prints one sorted method list (one name per line, or comma separated with --csv), the union over every --program.

HOW A LABEL IS DERIVED
  (a) The calls. The program's OBJ block names the driver under one alias or several (resolved by file, so a renamed
      alias or an object array is found); every object of the program's OBJ tree that is found in the search path (the
      program's own directory, then <root>/src, src/UTILS, src/DEMO, src/regression-tests, its apparatus and
      diagnostic-tests; --search adds more) is read the same way, because the suites call the driver through
      isp_rt_utilities and other objects. Every `alias.method` any of them names that the driver declares is a seed. The
      tree is never entered below the driver itself (the driver's own children are not its callers).
  (b) The driver's call graph. The closure of the seeds over every PUB and PRI that a method of the driver calls by its
      bare name (a call written `obj.name` is another object's, never the driver's).
  (c) The worker's dispatch. A PUB that queues a command (`send_command(CMD_X, ...)` or `postRequest(CMD_X, ...)`)
      reaches the handler of that code: the arm of the dispatcher's `case` (fs_worker's `case cur_cmd`) labelled CMD_X.
      And whatever queues any command reaches the dispatcher's always-run text: the part of its body that is outside every
      arm (spiFollowClock() and the clock checks before a command, the completion after it, the idle duties). A static call to the dispatcher
      (start() launching it) reaches the same text and no arm.
  Preprocessor conditionals are not evaluated: a call under #ifdef is a call, so a label may name a method that one
  build leaves out. That is the safe side: a label that is too wide re-measures a field it need not, one that is too
  narrow misses a field a change reached.

Spin2 is case-insensitive; names are matched without case and printed as the driver declares them. Comments (`'`, `{ }`,
`{{ }}`) and string literals are blanked before anything is read.

Exit 0 with the list, 2 for a usage error or a source that cannot be read (an object the OBJ tree names that is not in the
search path is an error, never skipped: a skipped object is a label that may be short).
"""

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.dirname(HERE)
DEFAULT_SEARCH = ("src", "src/UTILS", "src/DEMO", "src/regression-tests", "src/regression-tests/apparatus",
                  "diagnostic-tests")
DISPATCHER = "fs_worker"
ALWAYS_RUN = "spiFollowClock"   # a method the dispatcher runs before every command: proof its always-run text was read
SECTION = re.compile(r"^(CON|VAR|OBJ|DAT|PUB|PRI)\b", re.I)
METHOD = re.compile(r"^(PUB|PRI)\s+([A-Za-z_]\w*)", re.I)
CALL = re.compile(r"(?<![\w.])([A-Za-z_]\w*)\s*\(")
QUEUE = re.compile(r"(?<![\w.])(?:send_command|postRequest)\s*\(\s*(CMD_\w+)", re.I)
OBJ_ENTRY = re.compile(r'^\s+([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*:\s*"([^"]+)"')
CASE = re.compile(r"^(\s*)case\s+\S.*$", re.I)
ARM = re.compile(r"^(\s*)((?:CMD_\w+|other)(?:\s*,\s*CMD_\w+)*)\s*:(.*)$", re.I)


class LabelError(Exception):
    pass


def strip_code(text, keep_strings=False):
    """The text with comments blanked, and string literals too unless keep_strings, newlines and columns kept.

    A `'` outside a string begins a comment to the end of the line; `{` begins a block comment that nests and ends at its
    `}` (so `{{ ... }}` is one)."""
    out = []
    depth = 0
    for line in text.split("\n"):
        res = []
        in_str = False
        i = 0
        while i < len(line):
            c = line[i]
            if depth:
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                res.append(" ")
            elif in_str:
                if c == '"':
                    in_str = False
                    res.append(c)
                else:
                    res.append(c if keep_strings else " ")
            elif c == '"':
                in_str = True
                res.append(c)
            elif c == "'":
                break
            elif c == "{":
                depth = 1
                res.append(" ")
            else:
                res.append(c)
            i += 1
        out.append("".join(res).rstrip())
    if depth:
        raise LabelError("a block comment is still open at the end of the source (%d unclosed `{`): everything after it "
                         "would be blanked and its calls lost" % depth)
    return "\n".join(out)


def indent_of(line):
    return len(line) - len(line.lstrip())


class Driver:
    """The driver's methods, the calls each makes, the commands each queues and the dispatcher's arms."""

    def __init__(self, text, dispatcher=DISPATCHER):
        self.dispatcher = dispatcher
        self.names = {}            # lower-case name -> the declared name
        self.bodies = {}           # declared name -> its body's lines (comments and strings blanked)
        self._split(strip_code(text))
        lower = {k for k in self.names}
        self.calls = {}            # declared name -> the driver methods its text calls
        self.queues = {}           # declared name -> the command codes it queues (lower-case)
        self.arms = {}             # command code (lower-case) -> the driver methods its arm calls
        self.always = set()        # the dispatcher's calls outside every arm
        self.dispatch_codes = set()
        for name, lines in self.bodies.items():
            body = "\n".join(lines)
            self.queues[name] = {m.group(1).lower() for m in QUEUE.finditer(body)}
            if name.lower() == dispatcher.lower():
                continue
            self.calls[name] = self._callees(body, lower)
        if dispatcher.lower() in self.names:
            self._read_dispatcher(self.names[dispatcher.lower()], lower)
            self.calls[self.names[dispatcher.lower()]] = set(self.always)

    def _split(self, text):
        current = None
        self.versions = {}         # lower-case name -> every distinct (declaration, body) the source gives it
        copies = []                # (declared name, declaration line, body lines, conditional), in source order
        cond = 0                   # how many #if blocks the line is inside
        for line in text.split("\n"):
            head = line.lstrip().lower()
            if head.startswith(("#if", "#ifdef", "#ifndef")):
                cond += 1
            elif head.startswith("#endif") and cond:
                cond -= 1
            m = METHOD.match(line)
            if m:
                current = m.group(2)
                copies.append((current, line, [], cond > 0))
                continue
            if SECTION.match(line):
                current = None
                continue
            if current is not None:
                copies[-1][2].append(line)
        # A method declared twice is one method when the copies agree. Copies that differ and sit in preprocessor
        # conditionals (an #ifdef / #else pair, only one of which a build compiles) are read as one method whose body is
        # every copy's text: a label too wide is the safe side. Copies that differ with one of them outside every
        # conditional are two different methods under one name, which no build can have: validate() refuses them. The
        # body the graph reads is every copy's text.
        plain = set()              # names with a copy outside every conditional
        for name, decl, body, conditional in copies:
            key = name.lower()
            norm = (re.sub(r"\s+", " ", decl.strip()),
                    tuple(re.sub(r"\s+", " ", l.strip()) for l in body if l.strip() and not l.lstrip().startswith("#")))
            if norm not in self.versions.setdefault(key, []):
                self.versions[key].append(norm)
            if not conditional:
                plain.add(key)
            if key in self.names:
                self.bodies[self.names[key]] = self.bodies[self.names[key]] + [""] + body
            else:
                self.names[key] = name
                self.bodies[name] = list(body)
        self.unconditional_dups = {k for k, v in self.versions.items() if len(v) > 1 and k in plain}

    def validate(self):
        """Refuse a driver the derivation cannot be trusted on, naming why (each is a LabelError):
        no dispatcher; a command code queued by some method with no arm in the dispatcher; the bus's clock follow
        (spiFollowClock(), which the dispatcher runs before every command) not reachable from the dispatcher, which says
        its always-run text was not read; a method declared twice with bodies that differ."""
        d = self.names.get(self.dispatcher.lower())
        if d is None:
            raise LabelError("the driver has no %s: the worker's dispatch cannot be read, so a command's handler would be "
                             "missing from every label" % self.dispatcher)
        queued = {}
        for name, codes in self.queues.items():
            for c in codes:
                queued.setdefault(c, name)
        missing = sorted("%s (queued by %s)" % (c.upper(), queued[c]) for c in queued if c not in self.arms)
        if missing:
            raise LabelError("a command code is queued and %s has no arm for it: %s" % (d, ", ".join(missing)))
        if not self.arms:
            raise LabelError("%s has no `case` whose arms are CMD_ codes: the dispatch could not be read" % d)
        if ALWAYS_RUN.lower() not in self.names:
            raise LabelError("the driver has no %s()" % ALWAYS_RUN)
        if self.names[ALWAYS_RUN.lower()] not in self.closure([d]):
            raise LabelError("%s() is not reachable from %s: the always-run text before a command would be missing from "
                             "every label" % (ALWAYS_RUN, d))
        dup = sorted(self.names[n] for n in self.unconditional_dups)
        if dup:
            raise LabelError("the driver declares a method twice with bodies that differ, one copy outside every "
                             "preprocessor conditional (%s): no build can hold both" % ", ".join(dup))

    def _callees(self, body, lower):
        found = set()
        for m in CALL.finditer(body):
            declared = self.names.get(m.group(1).lower())
            if declared is not None and m.group(1).lower() in lower:
                found.add(declared)
        return found

    def _read_dispatcher(self, name, lower):
        """The arms of every `case` in the dispatcher whose labels are CMD_ codes, and its text outside them."""
        lines = self.bodies[name]
        keep = [True] * len(lines)
        i = 0
        while i < len(lines):
            m = CASE.match(lines[i])
            if not m or lines[i].lstrip().startswith("#"):
                i += 1
                continue
            j = i + 1
            while j < len(lines) and (not lines[j].strip() or lines[j].lstrip().startswith("#")):
                j += 1
            if j >= len(lines) or not ARM.match(lines[j]) or not lines[j].lstrip().upper().startswith(("CMD_", "OTHER")):
                i += 1
                continue
            arm_indent = indent_of(lines[j])
            if arm_indent <= indent_of(lines[i]):
                i += 1
                continue
            k = j
            current = None
            while k < len(lines):
                line = lines[k]
                if not line.strip() or line.lstrip().startswith("#"):
                    if current is not None:
                        keep[k] = False
                    k += 1
                    continue
                if indent_of(line) <= arm_indent:
                    am = ARM.match(line) if indent_of(line) == arm_indent else None
                    if am is None:
                        break
                    current = [c.strip().lower() for c in am.group(2).split(",")]
                    for c in current:
                        self.dispatch_codes.add(c)
                        self.arms.setdefault(c, set())
                    keep[k] = False
                    self._arm_text(current, am.group(3), lower)
                else:
                    keep[k] = False
                    self._arm_text(current, line, lower)
                k += 1
            i = k
        outside = "\n".join(line for line, kept in zip(lines, keep) if kept)
        self.always = self._callees(outside, lower)
        # a call to the dispatcher from inside its own arms is not a call to the arms
        self.always.discard(name)

    def _arm_text(self, codes, text, lower):
        if codes is None:
            return
        found = self._callees(text, lower)
        for c in codes:
            self.arms[c] |= found

    def closure(self, seeds):
        """Every method reached from the seeds (declared names), following (b) and (c)."""
        reached = set()
        work = []
        d = self.names.get(self.dispatcher.lower())

        def push(m):
            if m not in reached:
                reached.add(m)
                work.append(m)

        for s in seeds:
            declared = self.names.get(s.lower())
            if declared is not None:
                push(declared)
        while work:
            m = work.pop()
            for c in self.calls.get(m, ()):
                push(c)
            codes = self.queues.get(m, ())
            if codes and d is not None:
                push(d)
            for code in codes:
                for c in self.arms.get(code, ()):
                    push(c)
        return reached

    def why(self, seeds, target):
        """A path from a seed to the target in the same graph, as method names, or None."""
        target = self.names.get(target.lower())
        if target is None:
            return None
        d = self.names.get(self.dispatcher.lower())
        parent = {}
        work = []
        for s in seeds:
            declared = self.names.get(s.lower())
            if declared is not None and declared not in parent:
                parent[declared] = None
                work.append(declared)
        while work:
            m = work.pop(0)
            nxt = list(self.calls.get(m, ()))
            codes = self.queues.get(m, ())
            if codes and d is not None:
                nxt.append(d)
            for code in codes:
                nxt.extend(self.arms.get(code, ()))
            for c in sorted(nxt):
                if c not in parent:
                    parent[c] = m
                    work.append(c)
        if target not in parent:
            return None
        path = []
        cur = target
        while cur is not None:
            path.append(cur)
            cur = parent[cur]
        return list(reversed(path))


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError as exc:
        raise LabelError("cannot read %s: %s" % (path, exc))


def obj_entries(text):
    """(alias, file name) of every OBJ entry in the source."""
    entries = []
    section = None
    for line in strip_code(text, keep_strings=True).split("\n"):
        if line.lstrip().startswith("#"):
            continue
        m = SECTION.match(line)
        if m:
            section = m.group(1).upper()
            continue
        if section == "OBJ":
            e = OBJ_ENTRY.match(line)
            if e:
                entries.append((e.group(1), e.group(2)))
    return entries


def resolve(name, here, search):
    base = name if name.lower().endswith(".spin2") else name + ".spin2"
    for d in [here] + list(search):
        path = os.path.join(d, base)
        if os.path.isfile(path):
            return os.path.realpath(path)
    return None


def driver_calls(program, driver_path, driver, search):
    """The driver methods any object of the program's OBJ tree calls through its driver object (declared names)."""
    driver_real = os.path.realpath(driver_path)
    seen = set()
    seeds = set()
    todo = [os.path.realpath(program)]
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        text = read_text(path)
        aliases = []
        for alias, fname in obj_entries(text):
            found = resolve(fname, os.path.dirname(path), search)
            if found is None:
                raise LabelError("%s names the object \"%s\" and it is not in the search path: its calls to the driver "
                                 "cannot be read" % (path, fname))
            if found == driver_real:
                aliases.append(alias)
            else:
                todo.append(found)
        if not aliases:
            continue
        code = strip_code(text)
        for alias in aliases:
            rx = re.compile(r"(?<![\w.])" + re.escape(alias) + r"\s*(?:\[[^\]]*\])?\s*\.\s*([A-Za-z_]\w*)", re.I)
            for m in rx.finditer(code):
                declared = driver.names.get(m.group(1).lower())
                if declared is not None:
                    seeds.add(declared)
    return seeds


def derive(driver_path, programs, search, driver=None):
    """(sorted labels, seeds, driver) for the union of the programs."""
    if driver is None:
        driver = Driver(read_text(driver_path))
    driver.validate()
    seeds = set()
    for program in programs:
        seeds |= driver_calls(program, driver_path, driver, search)
    return sorted(driver.closure(seeds), key=str.lower), seeds, driver


def main(argv=None):
    p = argparse.ArgumentParser(description="the driver methods a program depends on")
    p.add_argument("--driver", required=True, help="the driver source")
    p.add_argument("--program", action="append", required=True, help="a program source (the union is printed)")
    p.add_argument("--root", default=DEFAULT_ROOT, help="the repository root the default search path is under")
    p.add_argument("--search", action="append", default=[], help="a directory to find objects in, besides the defaults")
    p.add_argument("--csv", action="store_true", help="comma separated on one line")
    p.add_argument("--why", metavar="METHOD", help="print a call path from the program to METHOD instead of the list")
    args = p.parse_args(argv)
    search = [os.path.join(args.root, d) for d in DEFAULT_SEARCH] + args.search
    try:
        labels, seeds, driver = derive(args.driver, args.program, search)
    except LabelError as exc:
        print("catalog_labels.py: %s" % exc, file=sys.stderr)
        return 2
    if args.why:
        path = driver.why(seeds, args.why)
        if path is None:
            print("catalog_labels.py: %s is not reached" % args.why, file=sys.stderr)
            return 1
        print(" -> ".join(path))
        return 0
    if not labels:
        print("catalog_labels.py: no call to the driver found in %s" % ", ".join(args.program), file=sys.stderr)
        return 2
    print(",".join(labels) if args.csv else "\n".join(labels))
    return 0


if __name__ == "__main__":
    sys.exit(main())
