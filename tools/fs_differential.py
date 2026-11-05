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
    presence      optional, with "presence" in fields: "new_only" (the line is absent in OLD
                  and present in NEW; a line that vanishes from NEW is not explained) or
                  "old_only"
    required      true: the difference MUST appear, or the entry's prediction failed
    required_unless  id of another entry; the entry is not required when that one fired
                  (the line it predicts does not exist in the run that cut it out)
    required_if_fired  id of another entry; the entry is required when that one fired
    only_if_fired id of another entry; this one explains a difference only when that one
                  explained at least one (a consequence that is allowed only with its cause)
    constrain     optional: the size of the difference, not only its existence. An object
                  with
                    expect   "line_new": old minus new must equal the value of the INFO-style
                                         line (tag, name) in the NEW transcript, or
                             "line_old": ... in the OLD transcript, or
                             "line_delta": old minus new must equal old minus new of the
                                         line (tag, name) in the two transcripts, or
                             "fired_count": the number of differences entry `of` explained
                    tag, name   the reference line (not for fired_count)
                    scale       optional integer the base amount is multiplied by (default 1)
                    plus        optional list of {"fired": id, "clusters": n}: n clusters are
                                added to the demand, but only when entry id fired. The
                                clusters of plus and of fired_count are counts of clusters
                    unit        "cells" (default) or "sectors": with "sectors" the cluster
                                counts (plus terms, fired_count) are multiplied by INFO
                                sectors-per-cluster. A line base is already in its own unit
                    field       "value" (default) or "hex": which field of the line is held
                                to the demand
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
    if not (entry["tag"] == tag
            and fnmatch.fnmatchcase(name, entry.get("name", "*"))
            and diff["fields"] <= set(entry["fields"])):
        return False
    if "presence" in diff["fields"]:
        direction = entry.get("presence")
        if direction == "new_only" and diff["old"] is not None:
            return False
        if direction == "old_only" and diff["new"] is not None:
            return False
    return True


def is_required(entry, fired):
    """An entry's prediction must appear when it is required, unless the entry named by
    required_unless fired, or when the entry named by required_if_fired fired."""
    if entry.get("required"):
        waiver = entry.get("required_unless")
        return not (waiver is not None and fired.get(waiver, 0) > 0)
    cause = entry.get("required_if_fired")
    return cause is not None and fired.get(cause, 0) > 0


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


def expected_delta(constrain, old, new, fired):
    """The old-minus-new amount a constrained entry demands, or None when a line it needs is
    missing from a transcript. The plus terms count only for entries that fired."""
    kind = constrain["expect"]
    scale = constrain.get("scale", 1)
    clusters = 0
    if kind == "fired_count":
        base = 0
        clusters = fired.get(constrain["of"], 0) * scale
    else:
        ref = (constrain["tag"], constrain["name"], 0)
        if kind == "line_new":
            base = new[ref][0] * scale if ref in new else None
        elif kind == "line_old":
            base = old[ref][0] * scale if ref in old else None
        elif kind == "line_delta":
            base = (old[ref][0] - new[ref][0]) * scale if ref in old and ref in new else None
        else:
            base = None
        if base is None:
            return None
    for term in constrain.get("plus", []):
        if fired.get(term["fired"], 0) > 0:
            clusters += term["clusters"]
    if constrain.get("unit") == "sectors" and clusters != 0:
        ref = ("INFO", "sectors-per-cluster", 0)
        if ref not in old or ref not in new or old[ref][0] != new[ref][0]:
            return None
        clusters *= old[ref][0]
    return base + clusters


def field_of(record, field):
    """The value, or the hex digest read as a number, of a (value, hex) record."""
    return record[0] if field == "value" else int(record[1], 16)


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
        if fired.get(entry["id"], 0) == 0 and not is_required(entry, fired):
            continue
        want = expected_delta(constrain, old, new, fired)
        if want is None:
            violations += 1
            out.write("  CONSTRAINT UNCHECKABLE  %s: a reference line (%s|%s, or INFO|sectors-per-cluster) "
                      "is missing from a transcript or differs between them\n"
                      % (entry["id"], constrain.get("tag", "-"), constrain.get("name", "-")))
            continue
        field = constrain.get("field", "value")
        sign = constrain.get("sign")
        if sign == "negative" and want >= 0 or sign == "positive" and want <= 0:
            violations += 1
            out.write("  CONSTRAINT VIOLATED  %s: old minus new is %d, expected %s\n"
                      % (entry["id"], want, sign))
        checked = []
        for diff in by_index.get(entry["id"], []):
            if field in diff["fields"]:
                checked.append((diff["key"], field_of(diff["old"], field) - field_of(diff["new"], field)))
        if constrain.get("every_line"):
            checked = []
            for key in old:
                if (key[0] == entry["tag"] and fnmatch.fnmatchcase(key[1], entry.get("name", "*"))
                        and key in new):
                    checked.append((key, field_of(old[key], field) - field_of(new[key], field)))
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
        if is_required(entry, fired) and count == 0:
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
            kind = constrain.get("expect")
            if (kind not in ("line_new", "line_old", "line_delta", "fired_count")
                    or (kind == "fired_count" and constrain.get("of") is None)
                    or (kind != "fired_count" and ("tag" not in constrain or "name" not in constrain))
                    or constrain.get("sign") not in (None, "negative", "positive")
                    or constrain.get("unit") not in (None, "cells", "sectors")
                    or constrain.get("field") not in (None, "value", "hex")
                    or not isinstance(constrain.get("scale", 1), int)):
                raise BadInput("manifest entry %s has a malformed constrain" % entry["id"])
        if entry.get("presence") not in (None, "new_only", "old_only"):
            raise BadInput("manifest entry %s has a malformed presence" % entry["id"])
    for entry in entries:
        links = [entry.get("only_if_fired"), entry.get("required_unless"),
                 entry.get("required_if_fired"), (entry.get("constrain") or {}).get("of")]
        links += [term.get("fired") for term in (entry.get("constrain") or {}).get("plus", [])]
        for link in links:
            if link is not None and link not in ids:
                raise BadInput("entry %s names unknown id %s" % (entry["id"], link))
    return entries


# ---------------------------------------------------------------- self test

def synthetic(lines, end=None):
    """A transcript of (tag, name, value, digest) lines. end, when given, is the END line's
    (value, digest); by default it is the line count and 0."""
    body = ["DIFF|START|script|0|$0000_0000|;"]
    for tag, name, value, digest in lines:
        body.append("DIFF|%s|%s|%d|$%08X|;" % (tag, name, value, digest))
    end_value, end_digest = end if end is not None else (len(lines), 0)
    body.append("DIFF|END|script|%d|$%08X|;" % (end_value, end_digest))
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


DEFAULT_MANIFEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fs_differential_expected.json")

# The shipped manifest's entries that act on a run in which the pre-change driver wrongly
# extends a directory; the cases below run against these, not against copies of them
MISFIRE_IDS = ("lazy-first-cluster-fat-used", "free-space-real-clusters",
               "free-space-lazy-after-deletes", "free-space-lazy-end", "fsinfo-free-count",
               "extend-misfire-listing", "extend-misfire-seclive", "extend-misfire-delete-steps",
               "extend-misfire-empties-alive", "extend-misfire-free-delta-cells",
               "extend-misfire-free-delta-sectors", "dotdot-parent-first-cluster")


def scenario(fire=True, latesub="both", spc=8, spare=100, new_alive=10, **over):
    """An (old, new) pair of transcripts for a run of the script.

    fire     the pre-change driver extended BIGDIR wrongly: one empty file's delete failed
             there (so it counts one more alive), its listing lost 6 entries, one extra
             cluster was allocated
    latesub  "both": a line in both, the digest differing (the '..' difference);
             "same": a line in both with the same digest; "cut": no LATESUB line in OLD;
             "dropped": a line in OLD, none in NEW
    over     replaces the old-minus-new amount of one line: fatused, free (both FREE lines),
             fsi, cells, sectors, alive; or end_plus (NEW's END hex minus OLD's)
    """
    old_alive = new_alive + (1 if fire else 0)
    extra = 1 if fire else 0
    delta = {"fatused": old_alive + extra,
             "free": (spare - old_alive - extra) * spc,
             "fsi": -(old_alive + extra),
             "cells": -(old_alive - new_alive),
             "sectors": -(old_alive - new_alive) * spc,
             "alive": old_alive - new_alive}
    delta.update({k: v for k, v in over.items() if k in delta})
    end_plus = over.get("end_plus", {"cut": 1, "both": 0, "same": 0, "dropped": -1}[latesub])
    delstep = (-40, 0) if fire else (0, 0)
    seclive = (2, 8) if fire else (8, 8)
    listing = (20, 26) if fire else (26, 26)

    def pair(tag, name, new_value, key):
        return ((tag, name, new_value + delta[key], 0), (tag, name, new_value, 0))

    rows = [pair("FATUSED", "FAT1", 18, "fatused"),
            pair("FREE", "after-deletes", 100000, "free"),
            pair("FREE", "end", 99000, "free"),
            pair("FSI", "free-count", 5000, "fsi"),
            pair("INFO", "free-delta-cells", spare - new_alive, "cells"),
            pair("INFO", "free-delta-sectors", (spare - new_alive) * spc, "sectors"),
            pair("INFO", "empties-alive", new_alive, "alive")]
    old = [("INFO", "sectors-per-cluster", spc, 0), ("INFO", "spare-fat-sectors", spare * spc, 0),
           ("FREE", "start", 5000000 + spare * spc, 0),
           ("STEP", "deleteFile FILE0001.TXT", delstep[0], 0),
           ("LIST", "/BIGDIR", listing[0], 0), ("SECLIVE", "BIGDIR", seclive[0], 0)]
    new = [("INFO", "sectors-per-cluster", spc, 0), ("INFO", "spare-fat-sectors", spare * spc, 0),
           ("FREE", "start", 5000000, 0),
           ("STEP", "deleteFile FILE0001.TXT", delstep[1], 0),
           ("LIST", "/BIGDIR", listing[1], 0), ("SECLIVE", "BIGDIR", seclive[1], 0)]
    for old_row, new_row in rows:
        old.append(old_row)
        new.append(new_row)
    if latesub in ("both", "same", "dropped"):
        old.append(("DIR", "LATESUB", 1, 0xB if latesub == "same" else 0xA))
    if latesub in ("both", "same", "cut"):
        new.append(("DIR", "LATESUB", 1, 0xB))
    return (synthetic(old, end=(114, 14)), synthetic(new, end=(114, 14 + end_plus)))


def misfire_cases():
    shipped = {entry["id"]: entry for entry in load_manifest(DEFAULT_MANIFEST)}
    manifest = [entry for ident, entry in shipped.items() if ident in MISFIRE_IDS]
    cases = []

    def add(title, pair, expected):
        cases.append((title, pair[0], pair[1], manifest, expected))

    add("misfire: every cluster counted, LATESUB in both with '..' difference", scenario(), EXIT_OK)
    add("no misfire: no extra cluster, LATESUB in both with '..' difference",
        scenario(fire=False, latesub="both"), EXIT_OK)
    add("misfire: LATESUB missing from OLD must fail", scenario(latesub="cut"), EXIT_DIFF)
    add("misfire: LATESUB in both with no digest difference must fail", scenario(latesub="same"), EXIT_DIFF)
    add("no misfire: LATESUB in both with no digest difference must fail",
        scenario(fire=False, latesub="same"), EXIT_DIFF)
    add("misfire: FATUSED one cluster too high", scenario(fatused=10 + 1 + 1 + 1), EXIT_DIFF)
    add("misfire: FATUSED one cluster too low (no extra)", scenario(fatused=10 + 1 + 1 - 1), EXIT_DIFF)
    add("no misfire: FATUSED with a misfire cluster", scenario(fire=False, latesub="both", fatused=10 + 1),
        EXIT_DIFF)
    add("no misfire: FATUSED one low", scenario(fire=False, latesub="both", fatused=10 - 1), EXIT_DIFF)
    add("misfire: FREE one cluster short (no extra)", scenario(free=(100 - 11) * 8), EXIT_DIFF)
    add("misfire: FREE one cluster over", scenario(free=(100 - 13) * 8), EXIT_DIFF)
    add("no misfire: FREE carrying an extra cluster", scenario(fire=False, latesub="both", free=(100 - 10 - 1) * 8),
        EXIT_DIFF)
    add("misfire: FSI with the spare term (old demand)", scenario(fsi=100 - 10), EXIT_DIFF)
    add("misfire: FSI positive by the old count", scenario(fsi=11 + 1), EXIT_DIFF)
    add("misfire: FSI without the extra cluster", scenario(fsi=-11), EXIT_DIFF)
    add("no misfire: FSI with an extra cluster", scenario(fire=False, latesub="both", fsi=-11), EXIT_DIFF)
    add("empties-alive differing with no delete step",
        scenario(fire=False, latesub="both", alive=1, cells=-1, sectors=-8), EXIT_DIFF)
    add("delete step differs but empties-alive does not", scenario(alive=0, cells=0, sectors=0), EXIT_DIFF)
    add("empties-alive differing by two for one step", scenario(alive=2), EXIT_DIFF)
    add("free-delta-cells off by one", scenario(cells=-2), EXIT_DIFF)
    add("free-delta-sectors off by a cluster", scenario(sectors=-16), EXIT_DIFF)
    add("LATESUB missing from OLD with no misfire", scenario(fire=False, latesub="cut"), EXIT_DIFF)
    add("LATESUB present in OLD, gone from NEW", scenario(latesub="dropped"), EXIT_DIFF)
    add("END hex differing by two", scenario(end_plus=2), EXIT_DIFF)
    add("END hex differing with LATESUB in both", scenario(latesub="both", end_plus=1), EXIT_DIFF)
    add("END hex equal though LATESUB was cut out", scenario(latesub="cut", end_plus=0), EXIT_DIFF)
    return cases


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
    cases.extend(misfire_cases())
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
