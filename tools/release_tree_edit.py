#!/usr/bin/env python3
"""
release_tree_edit.py - apply the named edits of a tag to a release tree (tools/release_tree.sh)

Usage:
    python3 -I release_tree_edit.py --list TAG
    python3 -I release_tree_edit.py --edits-md5 TAG [EDIT ...]
    python3 -I release_tree_edit.py --sealable TAG
    python3 -I release_tree_edit.py TAG TREE [EDIT ...]       apply the named edits, or every edit of the tag

--edits-md5 prints the md5 of the text of exactly the named edits (none named: no edits), the digest a
release tree's marker records as edits_md5. The text is the UTF-8 of the ASCII JSON of the object
{"edits": [[NAME, STEPS], ...], "generators": {GEN: GENERATOR, ...}}: the edits in the order named, STEPS
the edit's list of steps as the manifest has it (its description is not part of it), and GENERATORS
only the generators the steps' replacements name; the JSON is written with sorted object keys, the
separators "," and ":" and no other white space.

--sealable prints what a release tree of the tag may seal, one tab-separated line each: "program" and a
path in the tree for every program that may be sealed, "guarded" and the path of the one program that
needs the guard the tag's edits place, "object" and the path of the object that holds the guard, and "commit"
and the 40 hex digits of the commit the tag is pinned to (a tag is a name that can be moved; the pin is in this
tracked manifest). Every path of an edit's step and of the list is a file under src/, written as it is (no "..",
no "." and no empty component): a release tree is the tag's src/ and this tree's tools/.

The edits are in release_tree_edits.json beside this script. A step replaces its target with its
replacement in one file of the tree; the target must occur exactly once in the file as the steps
before it left it. The token @NAME@ in a replacement is the text of the generator NAME of the
manifest: for each position 0..positions-1, its per_digit text once for each of the digits, then
its per_position text, with {p} the position and {d} the digit. Every edit is applied to the files'
text in memory first, and only when every step of every edit has applied are the files written:
each by encoding the new text, writing a temporary file beside it and replacing the file with it.

Exit: 0 done (--list: the names, one per line, in the order they are applied) | 1 an edit is
refused (nothing is written), or the tag's sealable list is unusable | 2 usage or an unreadable manifest |
3 --sealable: the tag has no sealable list.
"""

import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "release_tree_edits.json")


class Refused(Exception):
    pass


class NoList(Refused):
    pass


class Unusable(Exception):
    pass


def src_path(what, path):
    # A release tree is src/ of the tag, and so are the files an edit changes and the programs a seal may hold: the
    # tree's tools/ is this tree's, and the rebuild (git archive of src/) does not read the tag's other directories.
    parts = path.split("/") if isinstance(path, str) else []
    if (not parts or parts[0] != "src" or len(parts) < 2 or any(p in ("", ".", "..") for p in parts)
            or os.path.normpath(path) != path):
        raise Refused("%s is %r, which is not a file under src/" % (what, path))


def load(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as exc:
        raise Unusable("manifest %s unusable: %s" % (path, exc))


def expand(data, text):
    def generate(match):
        name = match.group(1)
        gen = data.get("generators", {}).get(name)
        if gen is None:
            raise Refused("no generator named %s" % name)
        out = []
        for p in range(gen["positions"]):
            for d in gen["digits"]:
                out.append(gen["per_digit"].replace("{p}", str(p)).replace("{d}", d))
            out.append(gen["per_position"].replace("{p}", str(p)))
        return "".join(out)
    return re.sub(r"@([A-Z][A-Z0-9_]*)@", generate, text)


def apply_edit(data, tree, texts, name, edit):
    # texts maps a file's path to its text as the steps so far leave it; a file is read on its first step.
    for step in edit["steps"]:
        src_path("edit %s: a step's file" % name, step["file"])
        path = os.path.join(tree, step["file"])
        if path not in texts:
            try:
                with open(path, "rb") as handle:
                    texts[path] = handle.read().decode("utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                raise Refused("edit %s: cannot read %s: %s" % (name, path, exc))
        found = texts[path].count(step["target"])
        if found != 1:
            raise Refused("edit %s: its target occurs %d time(s) in %s, not exactly once" % (name, found, step["file"]))
        texts[path] = texts[path].replace(step["target"], expand(data, step["replacement"]), 1)


def edits_md5(data, tag, names):
    edits = data.get("tags", {}).get(tag, {})
    pairs = []
    used = {}
    try:
        for name in names:
            steps = edits[name]["steps"]
            pairs.append([name, steps])
            for step in steps:
                src_path("edit %s: a step's file" % name, step["file"])
                for gen in re.findall(r"@([A-Z][A-Z0-9_]*)@", step["replacement"]):
                    used[gen] = data["generators"][gen]
    except (KeyError, TypeError) as exc:
        raise Refused("the text of the edits of %s is not usable: missing %s" % (tag, exc))
    text = json.dumps({"edits": pairs, "generators": used}, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.md5(text.encode("ascii")).hexdigest()


def sealable(data, tag):
    entry = data.get("sealable", {}).get(tag)
    if not isinstance(entry, dict):
        raise NoList("tag %s has no sealable list" % tag)
    programs = entry.get("programs")
    guarded = entry.get("guarded")
    guard_object = entry.get("guard_object")
    commit = entry.get("commit")
    if not (isinstance(programs, list) and programs and all(isinstance(p, str) and p for p in programs)):
        raise Refused("the sealable list of %s holds no programs" % tag)
    if guarded not in programs or not isinstance(guard_object, str) or not guard_object:
        raise Refused("the sealable list of %s names no guarded program among its programs, or no guard object" % tag)
    if not (isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit)):
        raise Refused("the sealable list of %s pins no commit (40 lower-case hex digits)" % tag)
    for p in programs:
        src_path("a program of the sealable list of %s" % tag, p)
    src_path("the guard object of %s" % tag, guard_object)
    lines = ["program\t%s" % p for p in programs]
    lines.append("guarded\t%s" % guarded)
    lines.append("object\t%s" % guard_object)
    lines.append("commit\t%s" % commit)
    return lines


def write_all(texts):
    for path, text in texts.items():
        temp = path + ".edit-tmp"
        with open(temp, "wb") as handle:
            handle.write(text.encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)


def main(argv):
    try:
        if len(argv) == 3 and argv[1] == "--list":
            data = load(MANIFEST)
            for name in data.get("tags", {}).get(argv[2], {}):
                print(name)
            return 0
        if len(argv) >= 3 and argv[1] == "--edits-md5":
            print(edits_md5(load(MANIFEST), argv[2], argv[3:]))
            return 0
        if len(argv) == 3 and argv[1] == "--sealable":
            for line in sealable(load(MANIFEST), argv[2]):
                print(line)
            return 0
        if len(argv) < 3 or argv[1].startswith("-"):
            sys.stderr.write(__doc__)
            return 2
        tag, tree, wanted = argv[1], argv[2], argv[3:]
        data = load(MANIFEST)
    except Unusable as exc:
        sys.stderr.write("release_tree_edit: %s\n" % exc)
        return 2
    except NoList as exc:
        sys.stderr.write("release_tree_edit: REFUSED -- %s\n" % exc)
        return 3
    except Refused as exc:
        sys.stderr.write("release_tree_edit: REFUSED -- %s\n" % exc)
        return 1
    edits = data.get("tags", {}).get(tag, {})
    names = wanted or list(edits)
    texts = {}
    try:
        for name in names:
            if name not in edits:
                raise Refused("no edit named %s for tag %s" % (name, tag))
        for name in names:
            apply_edit(data, tree, texts, name, edits[name])
    except Refused as exc:
        sys.stderr.write("release_tree_edit: REFUSED -- %s\n" % exc)
        return 1
    write_all(texts)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
