#!/usr/bin/env python3
"""restore_replay.py -- find the sectors a suite owes the card, and judge their write-back.

    restore_replay.py owed   <suite log> [--plan <out.spin2>]
    restore_replay.py verify <vehicle log> --lbas <n,n,...>
    restore_replay.py empty  <plan file>

A suite that overwrites a sector it must give back first names the card it read the sector from, once, before its
first RESTORE line:

    RESTORE-CARD cid=<32 upper-case hex digits: the card's 16 CID bytes as readCIDRaw() delivers them>

then prints the sector's bytes, 8 lines of 64 bytes:

    RESTORE lba=<decimal> off=<0,64,...,448> bytes=<128 upper-case hex digits>

and, to close the sector's record:

    RESTORED lba=<decimal>

RESTORED says one of three things: the sector was written back and read back as its last record holds; the case that
recorded it wrote nothing to it; or the record is withdrawn because its bytes may no longer be written back. In every
sense nothing is owed for that lba.

For each lba the LAST event decides. A complete set of eight RESTORE lines (offsets 0 to 448) with no RESTORED after
it is OWED: the suite ended, by a timeout, a silence stop or a kill, before it gave the sector back. A RESTORE line
at offset 0 starts a set afresh, so a set printed again for the same lba, with different bytes, replaces the one
before it: the latest set decides. Complete, it is owed; cut short, the lba is INCOMPLETE and no earlier set for it is
written back, because the earlier bytes were replaced. A RESTORED line closes the record the sector holds, which is
that latest set. A bare RESTORED, with no set of its own after the one it follows, closes that set: not owed. A set
that is missing an offset is INCOMPLETE and cannot be written back, so it is reported and never guessed at. A set's
lines must come at offsets 0, 64, ..., 448 in turn: a line that is lost, split by a timestamp, cut short, repeated or
off the grid makes every later line of its set out of turn, and the set is INCOMPLETE (a set whose off=0 line is lost
is INCOMPLETE too, never merged into the set before it). A line with more than 128 hex digits is not read, and
neither is a CID line with more than 32. Lines are found anywhere in the text (a headless log glues a line to the one
before it), after the terminal's colour codes are removed. A NUL byte reaches this parser as "~" (run_test.sh maps
it so), which spoils the line it fell in, and the set is INCOMPLETE. No checksum of the sector is printed by the suites, so the bytes of a whole, in-turn set are
taken as the log carries them.

`owed` prints one line per owed sector and one per incomplete set. When a sector is owed, the card line decides whose
sectors they are: the plan carries that CID (plan_cid), and diagnostic-tests/SD_sector_restore.spin2 writes nothing
to a card whose CID is not plan_cid in all 16 bytes. With --plan it writes a Spin2 object fragment, the include of
the vehicle (diagnostic-tests/restore/SD_sector_restore_plan.spin2): the count, the LBAs, the CID and the bytes.
`empty <plan>` writes the empty plan back, which is the file the tree holds: no sector, and an all-zero plan_cid that
no card's CID equals.

Exit codes of `owed`:
     0  nothing owed and nothing incomplete
    10  sectors are owed (and, if any, incomplete sets are named too), all from the one card the card line names;
        with --plan, the plan is written
    11  no sector is owed and a set is incomplete
     2  the log cannot be read, the plan cannot hold the owed sectors, or the plan cannot be written (`empty` exits 2 for
        that too; the plan is written to <plan>.part and renamed, so a kill between the two leaves a .part file and
        the plan as it was, and the next write replaces the .part file)
    12  sectors are owed and a set has no card line before it (none at all, none before that set's first RESTORE
        line, or a RESTORE-CARD line that is not 32 hex digits): whose sectors they are is not known; no plan is written
    13  sectors are owed and the log carries two different card lines: no plan is written
    14  sectors are owed and the card line's CID is all zero (a CID that was never read, and the empty plan's own
        plan_cid): no plan is written
Every exit but 0 and 10 means nothing may be written back.

`verify` reads the transcript of that vehicle and exits 0 only when every named lba has a RESTORE-VERIFY ... MATCH
line after it, a RESTORE-WRITE ... status=0 line before it, the transcript carries RESTORE-DONE with all of them
counted, a last "stop() status" line of 0 and END_SESSION, and no RESTORE-REFUSED line. Exit 1 otherwise, naming what
is missing. The caller must also treat a nonzero exit of the vehicle's own run as a failure: verify reads only the text.
The vehicle prints, before any write, one of

    RESTORE-REFUSED reason=cid-unread       the seated card's CID could not be read
    RESTORE-REFUSED reason=never-format     the card table's neverFormat() refuses the seated card
    RESTORE-REFUSED reason=cid-mismatch     the seated card's CID is not plan_cid

and ends with nothing written.
"""

import argparse
import os
import re
import sys

OFFSETS = tuple(range(0, 512, 64))
CID_BYTES = 16
EXIT_NONE, EXIT_OWED, EXIT_INCOMPLETE, EXIT_UNREADABLE = 0, 10, 11, 2
EXIT_NO_CARD, EXIT_TWO_CARDS, EXIT_ZERO_CID = 12, 13, 14
MAX_PLAN_SECTORS = 64                       # the vehicle's plan is hub memory: 64 sectors is 32 KB
REFUSAL_REASONS = ("cid-unread", "never-format", "cid-mismatch")

_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b[@-Z\\-_]")
# A RESTORE line is whole when no further hex digit follows its 128 (a glued next line begins with the log's "[" of
# its timestamp), and a card line when none follows its 32. A line that is not whole is not read at all, and the set
# it belonged to loses its turn (see scan()). Nothing here reads a fragment, because the suites' own self-checks
# print RESTORE-shaped text that is not a record.
_EVENT = re.compile(
    r"RESTORE lba=(\d+) off=(\d+) bytes=([0-9A-F]{128})(?![0-9A-F])"
    r"|RESTORED lba=(\d+)")
_CARD = re.compile(r"RESTORE-CARD cid=([0-9A-F]{32})(?![0-9A-F])")
_CARD_ANY = re.compile(r"RESTORE-CARD")
# The vehicle prints its numbers with the debugger's udec_() and sdec_(), which group digits with
# underscores (8192 prints as 8_192), so the vehicle's patterns take the grouped form and _num()
# drops the underscores.
_WRITE = re.compile(r"RESTORE-WRITE lba=(\d[\d_]*) status=(-?\d[\d_]*)")
_VERIFY = re.compile(r"RESTORE-VERIFY lba=(\d[\d_]*) (MATCH|MISMATCH|READ-FAILED)")
_DONE = re.compile(r"RESTORE-DONE planned=(\d[\d_]*) written=(\d[\d_]*) matched=(\d[\d_]*)")


_BANNER = re.compile(r'End Markers: "[^"]*"(, "[^"]*")*')
_STOP = re.compile(r"stop\(\) status (-?\d[\d_]*)")


def _num(text):
    return int(text.replace("_", ""))
_REFUSED = re.compile(r"RESTORE-REFUSED reason=([a-z-]+)")


class PlanRefused(Exception):
    """The owed sectors cannot be tied to one card; .code is the exit code that says why."""

    def __init__(self, code, why):
        Exception.__init__(self, why)
        self.code = code


def clean(text):
    """The log without terminal colour codes."""
    return _ANSI.sub("", text)


def ended(text):
    """Whether the terminal saw the program's END_SESSION: the text, with the headless banner's own naming of the marker
    (End Markers: "END_SESSION", "DEBUG_END_SESSION") taken out of its line, still holds END_SESSION. The rule of
    lib_verdict.sh rv_completion(): the banner is printed before anything is downloaded."""
    return any("END_SESSION" in _BANNER.sub("", line) for line in text.splitlines())


def read_text(path):
    with open(path, "rb") as fh:
        return clean(fh.read().decode("utf-8", "replace"))


def scan(text):
    """The last event per lba: {lba: ("restore", {off: 128 hex}, start, stray) | ("restored", None, None, None)}, in
    order of first sight. start is the text position of the set's first RESTORE line. A set's lines must arrive at
    offsets 0, 64, 128, ... in turn; stray lists the offsets that did not (a line lost, split, repeated or off the
    grid puts every line after it out of turn), and a set with any stray is spoiled, never completed by guesswork."""
    state = {}
    for m in _EVENT.finditer(text):
        if m.group(4) is not None:
            state[int(m.group(4))] = ("restored", None, None, None)
            continue
        lba, off, data = int(m.group(1)), int(m.group(2)), m.group(3)
        kind, parts, start, stray = state.get(lba, ("restored", None, None, None))
        if kind != "restore" or off == 0:
            parts, start, stray = {}, m.start(), []     # a new set: the last one was given back, or this one starts over
        if stray or off != 64 * len(parts):
            stray.append(off)                           # not the offset this set was due
        else:
            parts[off] = data
        state[lba] = ("restore", parts, start, stray)
    return state


def owed_sets(text):
    """(owed, incomplete): owed is [(lba, 512 bytes, start)] in lba order; incomplete is [(lba, [offsets])], the
    offsets that came out of turn, else the offsets missing."""
    owed_list, incomplete = [], []
    for lba, (kind, parts, start, stray) in sorted(scan(clean(text)).items()):
        if kind != "restore":
            continue
        missing = [o for o in OFFSETS if o not in parts]
        if stray or missing:
            incomplete.append((lba, stray or missing))
        else:
            owed_list.append((lba, bytes.fromhex("".join(parts[o] for o in OFFSETS)), start))
    return owed_list, incomplete


def owed(text):
    """(owed, incomplete): owed is [(lba, 512 bytes)] in lba order; incomplete is [(lba, [missing offsets])]."""
    owed_list, incomplete = owed_sets(text)
    return [(lba, data) for lba, data, _ in owed_list], incomplete


def card_lines(text):
    """[(position, 16 CID bytes)] of every well-formed card line, and the count of RESTORE-CARD lines that are not."""
    text = clean(text)
    good = [(m.start(), bytes.fromhex(m.group(1))) for m in _CARD.finditer(text)]
    return good, len(_CARD_ANY.findall(text)) - len(good)


def owed_card(text, owed_list):
    """The 16-byte CID the owed sectors were read from. Raises PlanRefused when they cannot be tied to one card.
    owed_list is owed_sets()'s first list."""
    good, malformed = card_lines(text)
    if malformed:
        raise PlanRefused(EXIT_NO_CARD, "%d RESTORE-CARD line(s) not followed by cid= and 32 hex digits" % malformed)
    if not good:
        raise PlanRefused(EXIT_NO_CARD, "no RESTORE-CARD line: the card the sectors came from is not named")
    cids = []
    for _, cid in good:
        if cid not in cids:
            cids.append(cid)
    if len(cids) > 1:
        raise PlanRefused(EXIT_TWO_CARDS, "%d different RESTORE-CARD lines: %s" % (len(cids), ", ".join(c.hex().upper() for c in cids)))
    first = good[0][0]
    early = [lba for lba, _, start in owed_list if start < first]
    if early:
        raise PlanRefused(EXIT_NO_CARD, "lba %s: the set starts before the RESTORE-CARD line" % ",".join(str(lba) for lba in early))
    if not any(cids[0]):
        raise PlanRefused(EXIT_ZERO_CID, "the RESTORE-CARD CID is all zero: a CID that was never read")
    return cids[0]


def plan_text(owed_list, cid=bytes(CID_BYTES)):
    """The generated include: DAT lines holding the count, the LBAs, the source card's CID and every sector's 512 bytes.
    The empty plan carries an all-zero CID; a plan that writes must carry a real one."""
    if len(owed_list) > MAX_PLAN_SECTORS:
        raise ValueError("%d owed sectors exceed the vehicle's plan of %d" % (len(owed_list), MAX_PLAN_SECTORS))
    if len(cid) != CID_BYTES:
        raise ValueError("a plan's CID is %d bytes, got %d" % (CID_BYTES, len(cid)))
    if owed_list and not any(cid):
        raise ValueError("a plan that writes sectors must carry the source card's CID, not an all-zero one")
    out = ["' The sectors a suite owes the card, written by tools/restore_replay.py for SD_sector_restore.spin2.",
           "' The tree holds the empty plan: no sector is written unless a replay has just generated one.",
           "' plan_cid is the CID of the card the sectors were read from; the vehicle writes to no other card.", "DAT"]
    out.append("    plan_count      LONG    %d" % len(owed_list))
    out.append("    plan_lbas       LONG    " + (", ".join(str(lba) for lba, _ in owed_list) or "0"))
    out.append("    plan_cid        BYTE    " + ", ".join("$%02X" % b for b in cid))
    out.append("    ALIGNL")
    out.append("    plan_bytes" + ("      BYTE    0" if not owed_list else ""))
    for _, data in owed_list:
        for i in range(0, 512, 32):
            out.append("                    BYTE    " + ", ".join("$%02X" % b for b in data[i:i + 32]))
    return "\n".join(out) + "\n"


def judge(text, lbas):
    """(ok, [problems]) for the write-back vehicle's transcript against the lbas it was given."""
    text = clean(text)
    written = {_num(m.group(1)): (_num(m.group(2)), m.start()) for m in _WRITE.finditer(text)}
    verdict = {_num(m.group(1)): (m.group(2), m.start()) for m in _VERIFY.finditer(text)}
    problems = []
    for reason in _REFUSED.findall(text):
        problems.append("the vehicle refused the card (reason=%s): nothing was written" % reason)
    for lba in lbas:
        if written.get(lba, (None,))[0] != 0:
            problems.append("lba %d: write %s" % (lba, "status %d" % written[lba][0] if lba in written else "not reported"))
        if verdict.get(lba, (None,))[0] != "MATCH":
            problems.append("lba %d: read-back %s" % (lba, verdict[lba][0] if lba in verdict else "not reported"))
        elif lba in written and verdict[lba][1] < written[lba][1]:
            problems.append("lba %d: the read-back came before the write" % lba)
    if not ended(text):
        problems.append("no END_SESSION line: the vehicle's log was cut short")
    stops = _STOP.findall(text)
    if not stops:
        problems.append("no stop() status line: the vehicle did not report stopping its worker")
    elif _num(stops[-1]) != 0:
        problems.append("the vehicle's stop() status was %s, not 0" % stops[-1])
    done = _DONE.findall(text)
    if not done:
        problems.append("no RESTORE-DONE line: the vehicle did not finish")
    elif _num(done[-1][0]) != len(lbas) or _num(done[-1][2]) != len(lbas):
        problems.append("RESTORE-DONE planned=%s written=%s matched=%s, expected %d of each" %
                        (done[-1][0], done[-1][1], done[-1][2], len(lbas)))
    return (not problems), problems


def write_plan(path, body):
    """Write the plan whole or not at all: to a sibling file, then renamed over the plan. False, after saying why,
    when it cannot be written; the plan already on disk is then untouched."""
    tmp = path + ".part"
    try:
        with open(tmp, "w") as fh:
            fh.write(body)
        os.replace(tmp, path)
    except OSError as err:
        print("restore_replay: cannot write %s: %s" % (path, err))
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False
    return True


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    po = sub.add_parser("owed")
    po.add_argument("log")
    po.add_argument("--plan")
    pv = sub.add_parser("verify")
    pv.add_argument("log")
    pv.add_argument("--lbas", required=True)
    pe = sub.add_parser("empty")
    pe.add_argument("plan")
    args = ap.parse_args(argv)
    if args.cmd == "empty":
        return EXIT_UNREADABLE if not write_plan(args.plan, plan_text([])) else 0
    try:
        text = read_text(args.log)
    except OSError as err:
        print("restore_replay: cannot read %s: %s" % (args.log, err))
        return EXIT_UNREADABLE
    if args.cmd == "verify":
        lbas = [int(x) for x in args.lbas.split(",") if x]
        ok, problems = judge(text, lbas)
        for p in problems:
            print("restore_replay: " + p)
        return 0 if ok else 1
    owed_list, incomplete = owed_sets(text)
    for lba, data, _ in owed_list:
        print("OWED lba=%d (512 bytes, first 8: %s)" % (lba, data[:8].hex().upper()))
    for lba, missing in incomplete:
        print("INCOMPLETE lba=%d (offsets missing or out of turn: %s) -- cannot be written back" %
              (lba, ",".join(str(o) for o in missing)))
    if not owed_list:
        return EXIT_INCOMPLETE if incomplete else EXIT_NONE
    try:
        cid = owed_card(text, owed_list)
    except PlanRefused as err:
        print("REFUSED: %s -- nothing is planned and nothing may be written back" % err)
        return err.code
    print("CARD cid=%s" % cid.hex().upper())
    if args.plan:
        try:
            body = plan_text([(lba, data) for lba, data, _ in owed_list], cid)
        except ValueError as err:
            print("restore_replay: " + str(err))
            return EXIT_UNREADABLE
        if not write_plan(args.plan, body):
            return EXIT_UNREADABLE
    return EXIT_OWED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
