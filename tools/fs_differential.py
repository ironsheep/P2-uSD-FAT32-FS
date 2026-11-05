#!/usr/bin/env python3
"""
fs_differential.py - compare two transcripts of diagnostic-tests/SD_fs_differential.spin2

Usage:
    python3 -I fs_differential.py OLD_LOG NEW_LOG [--manifest FILE]
    python3 -I fs_differential.py --selftest

Each transcript is a run_test.sh log (or any text) holding the program's DIFF| lines:

    DIFF|<tag>|<name>|<signed decimal>|<$hex long>|;

The two transcripts are matched line by line on (tag, name, occurrence) and every
difference is listed: a value or a digest that differs, or a line only one run printed.
Each difference must then be named by an entry of the expected-differences manifest
(default: fs_differential_expected.json beside this script). An entry is

    id            short name, used by other entries
    fix           the change that explains the difference
    tag           line tag the entry covers
    name          glob over the line name (default "*")
    fields        what may differ: "value", "hex", "presence" (a line only one run has)
    required      true: the difference MUST appear, or the entry's prediction failed
    only_if_fired id of another entry; this one explains a difference only when that one
                  explained at least one (a consequence that is allowed only with its cause)
    constrain     optional: the size of the difference, not only its existence. An object
                  with
                    expect   "line_new": old minus new must equal the value of the INFO-style
                                         line (tag, name) in the NEW transcript, or
                             "line_delta": old minus new must equal old minus new of the
                                         line (tag, name) in the two transcripts
                    tag, name   the reference line
                    every_line  true: EVERY line of the entry's tag and name pattern present
                                in both transcripts must differ by exactly that amount (so a
                                line that does not differ fails when the others do)
                    sign        optional "negative" or "positive": old minus new must have
                                that sign
    reason        why the difference is expected

Exit status:
    0  every difference is named and every required entry fired
    1  a difference no entry names, or a required entry that did not fire
    2  a transcript is unusable: a truncated or malformed DIFF line, no START or END
       line, or more than one of either; or the manifest cannot be read
"""

import argparse
import fnmatch
import json
import os
import re
import sys

# The debugger's sdec_() groups a value of 1_000 or more in threes with underscores, so the
# decimal field takes that form as well as plain digits.
LINE_RE = re.compile(r"DIFF\|([A-Z0-9-]+)\|([^|]*)\|(-?\d+(?:_\d{3})*)\|\$([0-9A-Fa-f_]+)\|;")
MARK_RE = re.compile(r"DIFF\|")
EXIT_OK = 0
EXIT_DIFF = 1
EXIT_BAD_INPUT = 2


class BadInput(Exception):
    pass


def parse(text, label):
    """Return an ordered dict {(tag, name, occurrence): (value, hex)} and the line count."""
    records = {}
    seen = {}
    starts = 0
    ends = 0
    bad = []
    for number, line in enumerate(text.splitlines(), 1):
        if not MARK_RE.search(line):
            continue
        match = LINE_RE.search(line)
        if match is None:
            bad.append("%s line %d: %s" % (label, number, line.strip()[:120]))
            continue
        tag, name, value, digest = match.groups()
        key0 = (tag, name)
        occurrence = seen.get(key0, 0)
        seen[key0] = occurrence + 1
        records[(tag, name, occurrence)] = (int(value.replace("_", "")), digest.replace("_", "").upper())
        if tag == "START":
            starts += 1
        if tag == "END":
            ends += 1
    if bad:
        raise BadInput("malformed or truncated DIFF lines:\n  " + "\n  ".join(bad[:10]))
    if starts != 1 or ends != 1:
        raise BadInput("%s: needs exactly one START and one END line, found %d and %d "
                       "(an unfinished run has no END line)" % (label, starts, ends))
    return records


def differences(old, new):
    """List of dicts: key, fields (a set), old, new."""
    found = []
    keys = list(old.keys()) + [k for k in new.keys() if k not in old]
    for key in keys:
        if key not in new:
            found.append({"key": key, "fields": {"presence"}, "old": old[key], "new": None})
        elif key not in old:
            found.append({"key": key, "fields": {"presence"}, "old": None, "new": new[key]})
        else:
            fields = set()
            if old[key][0] != new[key][0]:
                fields.add("value")
            if old[key][1] != new[key][1]:
                fields.add("hex")
            if fields:
                found.append({"key": key, "fields": fields, "old": old[key], "new": new[key]})
    return found


def explains(entry, diff):
    tag, name, _occurrence = diff["key"]
    return (entry["tag"] == tag
            and fnmatch.fnmatchcase(name, entry.get("name", "*"))
            and diff["fields"] <= set(entry["fields"]))


def attribute(manifest, diffs):
    """Assign each difference to the first entry that explains it and may fire."""
    fired = {}
    assigned = {}
    changed = True
    while changed:
        changed = False
        for index, diff in enumerate(diffs):
            if index in assigned:
                continue
            for entry in manifest:
                gate = entry.get("only_if_fired")
                if gate is not None and gate not in fired:
                    continue
                if explains(entry, diff):
                    assigned[index] = entry["id"]
                    fired[entry["id"]] = fired.get(entry["id"], 0) + 1
                    changed = True
                    break
    return assigned, fired


def show(value):
    if value is None:
        return "(absent)"
    return "%d $%s" % value


def expected_delta(constrain, old, new):
    """The old-minus-new value a constrained entry demands, or None when its reference line
    is missing from a transcript it needs."""
    ref = (constrain["tag"], constrain["name"], 0)
    if constrain["expect"] == "line_new":
        return new[ref][0] if ref in new else None
    if constrain["expect"] == "line_delta":
        return old[ref][0] - new[ref][0] if ref in old and ref in new else None
    return None


def check_constraints(manifest, diffs, assigned, fired, old, new, out):
    """Every constrained entry that fired or is required: each difference it explains, and
    with every_line each line of its tag and name pattern, must differ by exactly the demanded
    amount. Returns the number of violations."""
    violations = 0
    by_index = {}
    for index, entry_id in assigned.items():
        by_index.setdefault(entry_id, []).append(diffs[index])
    for entry in manifest:
        constrain = entry.get("constrain")
        if constrain is None:
            continue
        if fired.get(entry["id"], 0) == 0 and not entry.get("required"):
            continue
        want = expected_delta(constrain, old, new)
        if want is None:
            violations += 1
            out.write("  CONSTRAINT UNCHECKABLE  %s: the reference line %s|%s is missing from a transcript\n"
                      % (entry["id"], constrain["tag"], constrain["name"]))
            continue
        sign = constrain.get("sign")
        if sign == "negative" and want >= 0 or sign == "positive" and want <= 0:
            violations += 1
            out.write("  CONSTRAINT VIOLATED  %s: old minus new is %d, expected %s\n"
                      % (entry["id"], want, sign))
        checked = []
        for diff in by_index.get(entry["id"], []):
            if "value" in diff["fields"]:
                checked.append((diff["key"], diff["old"][0] - diff["new"][0]))
        if constrain.get("every_line"):
            checked = []
            for key in old:
                if (key[0] == entry["tag"] and fnmatch.fnmatchcase(key[1], entry.get("name", "*"))
                        and key in new):
                    checked.append((key, old[key][0] - new[key][0]))
        for key, delta in checked:
            if delta != want:
                violations += 1
                out.write("  CONSTRAINT VIOLATED  %s: %s|%s#%d differs by %d, the run's own numbers demand %d\n"
                          % (entry["id"], key[0], key[1], key[2], delta, want))
    return violations


def run(old_text, new_text, manifest, out):
    try:
        old = parse(old_text, "old")
        new = parse(new_text, "new")
    except BadInput as exc:
        out.write("UNUSABLE INPUT: %s\n" % exc)
        return EXIT_BAD_INPUT
    diffs = differences(old, new)
    assigned, fired = attribute(manifest, diffs)
    by_id = {entry["id"]: entry for entry in manifest}

    out.write("lines: old %d, new %d, differing %d\n" % (len(old), len(new), len(diffs)))
    unnamed = 0
    for index, diff in enumerate(diffs):
        tag, name, occurrence = diff["key"]
        label = "%s|%s#%d" % (tag, name, occurrence)
        if index in assigned:
            entry = by_id[assigned[index]]
            out.write("  NAMED    %-44s %s -> %s  [%s: %s]\n"
                      % (label, show(diff["old"]), show(diff["new"]), entry["id"], entry["fix"]))
        else:
            unnamed += 1
            out.write("  UNNAMED  %-44s %s -> %s\n" % (label, show(diff["old"]), show(diff["new"])))

    missing = 0
    for entry in manifest:
        count = fired.get(entry["id"], 0)
        if entry.get("required") and count == 0:
            missing += 1
            out.write("  PREDICTED DIFFERENCE ABSENT  %s (%s): %s\n"
                      % (entry["id"], entry["fix"], entry["reason"]))
        elif count == 0:
            out.write("  optional entry did not fire: %s\n" % entry["id"])
        else:
            out.write("  entry fired %d time(s): %s\n" % (count, entry["id"]))

    violated = check_constraints(manifest, diffs, assigned, fired, old, new, out)

    ok = unnamed == 0 and missing == 0 and violated == 0
    out.write("RESULT: %s (%d unnamed difference(s), %d predicted difference(s) absent, "
              "%d constraint violation(s))\n" % ("PASS" if ok else "FAIL", unnamed, missing, violated))
    return EXIT_OK if ok else EXIT_DIFF


def load_manifest(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise BadInput("manifest %s unusable: %s" % (path, exc))
    entries = data.get("entries")
    if not isinstance(entries, list):
        raise BadInput("manifest %s has no entries list" % path)
    ids = set()
    for entry in entries:
        for field in ("id", "fix", "tag", "fields", "reason"):
            if field not in entry:
                raise BadInput("manifest entry lacks %r: %r" % (field, entry))
        if entry["id"] in ids:
            raise BadInput("manifest id repeated: %s" % entry["id"])
        ids.add(entry["id"])
        constrain = entry.get("constrain")
        if constrain is not None:
            if (constrain.get("expect") not in ("line_new", "line_delta")
                    or "tag" not in constrain or "name" not in constrain
                    or constrain.get("sign") not in (None, "negative", "positive")):
                raise BadInput("manifest entry %s has a malformed constrain" % entry["id"])
    for entry in entries:
        gate = entry.get("only_if_fired")
        if gate is not None and gate not in ids:
            raise BadInput("entry %s gates on unknown id %s" % (entry["id"], gate))
    return entries


# ---------------------------------------------------------------- self test

def synthetic(lines):
    body = ["DIFF|START|script|0|$0000_0000|;"]
    for tag, name, value, digest in lines:
        body.append("DIFF|%s|%s|%d|$%08X|;" % (tag, name, value, digest))
    body.append("DIFF|END|script|%d|$0000_0000|;" % len(lines))
    return "[2026-11-03T00:00:00.000] Cog1  " + "\n[2026-11-03T00:00:00.001] Cog1  ".join(body) + "\n"


BASE = [
    ("STEP", "mount -", 0, 0),
    ("STEP", "create D0.DAT", 0, 0),
    ("FREE", "end", 1000, 0),
    ("FAT1", "all-sectors", 64, 0x11112222),
    ("DIR", "/", 1, 0x33334444),
    ("DIR", "LATESUB", 1, 0x55556666),
]


def variant(change):
    """BASE with the (value, digest) of the named (tag, name) lines replaced."""
    lines = []
    for tag, name, value, digest in BASE:
        value, digest = change.get((tag, name), (value, digest))
        lines.append((tag, name, value, digest))
    return lines


def selftest():
    def entry(ident, tag, name, fields, required=False, gate=None):
        item = {"id": ident, "fix": "fix-" + ident, "tag": tag, "name": name,
                "fields": fields, "required": required, "reason": "selftest"}
        if gate is not None:
            item["only_if_fired"] = gate
        return item

    equal = synthetic(BASE)
    latesub = synthetic(variant({("DIR", "LATESUB"): (1, 0x77778888)}))
    fat = synthetic(variant({("FAT1", "all-sectors"): (64, 0x99990000)}))
    step = synthetic(variant({("STEP", "create D0.DAT"): (-5, 0)}))
    cases = [
        ("equal transcripts, optional entry only", equal, equal,
         [entry("opt", "FREE", "*", ["value"])], EXIT_OK),
        ("unnamed digest difference must fail", equal, fat, [], EXIT_DIFF),
        ("unnamed step code difference must fail", equal, step,
         [entry("only-dir", "DIR", "*", ["hex"])], EXIT_DIFF),
        ("named required difference present", equal, latesub,
         [entry("dotdot", "DIR", "LATESUB", ["hex"], required=True)], EXIT_OK),
        ("named difference on the wrong name must fail", equal, latesub,
         [entry("dotdot", "DIR", "OTHER", ["hex"])], EXIT_DIFF),
        ("required difference absent must fail", equal, equal,
         [entry("dotdot", "DIR", "LATESUB", ["hex"], required=True)], EXIT_DIFF),
        ("field not allowed by the entry must fail", equal, latesub,
         [entry("dotdot", "DIR", "LATESUB", ["value"])], EXIT_DIFF),
        ("gated entry without its cause must fail", equal, fat,
         [entry("cause", "FREE", "*", ["value"]),
          entry("effect", "FAT1", "*", ["hex"], gate="cause")], EXIT_DIFF),
        ("gated entry with its cause passes", synthetic(BASE),
         synthetic(variant({("FREE", "end"): (990, 0), ("FAT1", "all-sectors"): (64, 0x99990000)})),
         [entry("cause", "FREE", "*", ["value"], required=True),
          entry("effect", "FAT1", "*", ["hex"], gate="cause")], EXIT_OK),
        ("a value grouped by the debugger equals the same value ungrouped", equal,
         equal.replace("|1000|", "|1_000|", 1), [], EXIT_OK),
        ("a grouped value that differs must fail", equal,
         equal.replace("|1000|", "|1_001|", 1), [], EXIT_DIFF),
        ("truncated line is unusable input", equal,
         equal.replace("|$0000_0000|;", "|$0000", 1), [], EXIT_BAD_INPUT),
        ("missing END line is unusable input", equal,
         "\n".join(l for l in equal.splitlines() if "|END|" not in l) + "\n", [], EXIT_BAD_INPUT),
    ]
    # Constrained entries: a FREE difference bound to the run's own spare-cell count, and a
    # listing difference bound to the live entries cut out of a directory's second cluster
    def free_run(start_old, end_old, start_new, end_new):
        info = [("INFO", "spare-fat-sectors", 8, 0)]
        return (synthetic(info + [("FREE", "start", start_old, 0), ("FREE", "end", end_old, 0)]),
                synthetic(info + [("FREE", "start", start_new, 0), ("FREE", "end", end_new, 0)]))

    free_entry = entry("free", "FREE", "*", ["value"], required=True)
    free_entry["constrain"] = {"expect": "line_new", "tag": "INFO", "name": "spare-fat-sectors",
                               "every_line": True, "sign": "positive"}

    def list_run(list_old, list_new, live_old, live_new):
        return (synthetic([("LIST", "/BIGDIR", list_old, 0), ("SECLIVE", "BIGDIR", live_old, 0)]),
                synthetic([("LIST", "/BIGDIR", list_new, 0), ("SECLIVE", "BIGDIR", live_new, 0)]))

    list_entry = entry("misfire", "LIST", "/BIGDIR", ["value"])
    list_entry["constrain"] = {"expect": "line_delta", "tag": "SECLIVE", "name": "BIGDIR",
                               "every_line": True, "sign": "negative"}
    live_entry = entry("live", "SECLIVE", "BIGDIR", ["value"], gate="misfire")

    cases.extend([
        ("FREE lines each 8 above the new: constant, equals the spare",
         *free_run(1008, 508, 1000, 500), [free_entry], EXIT_OK),
        ("FREE lines differing by different amounts must fail",
         *free_run(1008, 507, 1000, 500), [free_entry], EXIT_DIFF),
        ("FREE lines all differing by a constant other than the spare must fail",
         *free_run(1009, 509, 1000, 500), [free_entry], EXIT_DIFF),
        ("a FREE line that does not differ while another does must fail",
         *free_run(1008, 500, 1000, 500), [free_entry], EXIT_DIFF),
        ("a FREE difference in the wrong direction must fail",
         *free_run(992, 492, 1000, 500), [free_entry], EXIT_DIFF),
        ("a listing 6 lower with 6 fewer live entries is accepted",
         *list_run(10, 16, 2, 8), [list_entry, live_entry], EXIT_OK),
        ("a listing 4 lower with 6 fewer live entries must fail",
         *list_run(12, 16, 2, 8), [list_entry, live_entry], EXIT_DIFF),
        ("a listing that is higher must fail",
         *list_run(20, 16, 8, 2), [list_entry, live_entry], EXIT_DIFF),
        ("a listing that differs while the live count does not must fail",
         *list_run(10, 16, 8, 8), [list_entry, live_entry], EXIT_DIFF),
    ])
    failures = 0
    sink = open(os.devnull, "w")
    try:
        for title, old, new, manifest, expected in cases:
            got = run(old, new, manifest, sink)
            verdict = "ok" if got == expected else "WRONG"
            if got != expected:
                failures += 1
            print("selftest: %-52s expected exit %d, got %d: %s" % (title, expected, got, verdict))
    finally:
        sink.close()
    print("selftest: %s" % ("all %d cases behaved" % len(cases) if failures == 0
                            else "%d case(s) WRONG" % failures))
    return EXIT_OK if failures == 0 else EXIT_DIFF


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("old_log", nargs="?")
    parser.add_argument("new_log", nargs="?")
    parser.add_argument("--manifest", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "fs_differential_expected.json"))
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.old_log or not args.new_log:
        parser.error("OLD_LOG and NEW_LOG are required")
    try:
        manifest = load_manifest(args.manifest)
        with open(args.old_log, "r", encoding="utf-8", errors="replace") as handle:
            old_text = handle.read()
        with open(args.new_log, "r", encoding="utf-8", errors="replace") as handle:
            new_text = handle.read()
    except (BadInput, OSError) as exc:
        sys.stdout.write("UNUSABLE INPUT: %s\n" % exc)
        return EXIT_BAD_INPUT
    return run(old_text, new_text, manifest, sys.stdout)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
