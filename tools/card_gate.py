#!/usr/bin/env python3
"""card_gate.py -- judge, from a card program's transcript, whether the card seated may be written.

    card_gate.py <log> [--table <isp_rt_cards.spin2>] [--expect-psn <PSN>] [--step1]
    card_gate.py <log> --same-as <cold log> [--require-cid]

The log is the transcript of a program that prints the card's raw CID as a REG-CID line (SD_card_identify, which
tools/run_regression.sh runs before any sweep that downloads to hardware and tools/catalog_pass.sh runs as its cold
step; SD_card_census and SD_format_card print the same line). A CID whose read failed has no REG-CID line (the program
prints a CID-READ line instead), so it cannot be judged (exit 2); with --step1 such a transcript is READ-FAILED (exit 3)
before its CID is looked for. The rule is neverFormat()'s rule in src/regression-tests/isp_rt_cards.spin2 (its header,
THE WRITE GATE), applied from the host so that it holds in every build, including the flag builds that cannot compile
the in-suite gate;
verdict() answers the same refusal word as refusalTokenIn(), in the same order. Each row of the table holds a card's
whole CID, byte 15 as that card stores it. The card is REFUSED, whatever any row says, when:
  * the table holds no row, or no never-format row (bad-table);
  * bytes 0-14 are all equal: all 16 bytes zero, a read that never happened (unread), or a floating or stuck line
    (bad-crc when byte 15 also fails its CRC-7, else degenerate);
  * bytes 0-14 equal those of a never-format row, whatever byte 15 is (never-format-row; every row is consulted);
  * bytes 9-12 are a never-format row's serial number (never-format-psn, reported as FLOOR);
  * bytes 0-14 differ from a never-format row's in NEAR_MISS_BITS bits or fewer, wherever the bits fall (near-miss, by
    distance).
It is REFUSED too, unless an EXACT MAY_FORMAT match (a MAY_FORMAT row equal to the CID in all 16 bytes) clears the rule:
  * byte 15 is not the CRC-7 (x^7 + x^3 + 1, bytes 0-14) with its end bit (bad-crc);
  * the manufacturer ID is $00 or $FF, what a floating or idle line reads (degenerate);
  * bytes 0-7 equal a never-format row's and bytes 0-14 do not, another unit of that card's model (near-miss, by model).
With an exact MAY_FORMAT match, the CRC-7 and manufacturer rules refuse only a CID that is also a near miss by model, and
the near miss by model refuses only a CID whose CRC-7 also fails or whose manufacturer ID is also $00 or $FF: so the
violet card $0000_0F14, which shares bytes 0-7 with the never-format $0000_0E2F row and is 6 bits from its key, is
PERMITTED by its row, as are the counterfeits whose rows store byte 15 as $00. An exact match never clears a rule of the
first list. Any other CID, known or not, is PERMITTED when no rule refuses it. The table is read from isp_rt_cards.spin2
by catalog_generate.parse_cards_table; there is no second copy of it here.

NEAR_MISS_BITS is isp_rt_cards.spin2's constant of the same name, held equal to it by tools/test_card_gate.py and pinned
on both sides by the boundary vectors of apparatus/card_gate_vectors.txt. It is the largest distance that still permits
every catalog card that may be written (the violet card, at 6 bits, is the nearest).

THE DENY-LIST IS THE TABLE'S never-format ROWS AND NOTHING ELSE. A later never-format card needs its own row (and a
vector in apparatus/card_gate_vectors.txt) before this gate can refuse it by its CID; its PSN also goes into the runner's
floor and CARD-STATE markers.

judge_card() adds two rules on top: a CID whose own bytes 9-12 are FLOOR_PSN, $0000_0E2F, is refused whatever the table
says (FLOOR, which the table's never-format-psn rule already gives while the table holds that row), and with
--expect-psn a permitted CID is refused unless its bytes 9-12 equal the serial number the caller was given (PSN-JOIN).
Each refusal has its own wording.

With --step1 the transcript is READ-FAILED (exit 3) when it holds a CID-READ line (the CID read failed) or an ID-READ
line on which any status of cid, scr, csd, sdstatus, sector0 or vbr is non-zero, absent or not a number (vbr=skipped is
not a failure; catalog_generate.id_read_failures() owns the rule). A failed read is the card's side failing, not a
judgement of the card's identity, so it has an exit of its own: a caller that tells the two apart (catalog_pass.sh)
reads 3 as a card that answers but misbehaves, and a caller that does not (run_regression.sh) refuses on it as on any
exit but 0. It must also be a COMPLETE cold identify: an IDENTIFY-RESULT line with answers=1, an ID-READ line (without
one the identify cannot be judged, exit 2) whose mid_match is 1 (this read's manufacturer ID, CID byte 0, equals the one
the driver holds from init; mid_match=0, a different ID, is refused). A failed CID read also prints mid_match=0, but it
is READ-FAILED first and never reaches that rule. When init could not read the CID the driver holds 0, so mid_match=0
also refuses that init for every card but one whose manufacturer ID is $00: such a card shows mid_match=1 either way,
and mid_match does not show that its init read the CID (the driver exposes nothing that does). Its identity does not
rest on that: the PSN judged here is this read's own CID, and a manufacturer ID of $00 is permitted only
by a MAY_FORMAT row equal to it in all 16 bytes. Then 'instrument ok', a STOP line with status 0 and crc_on_after_stop=0,
no truncated line, and a serial number printed as exactly 8 hex digits wherever it is printed. crc_on_after_stop is the
driver's record of the card's command-CRC checking, and 0 is the state the stop asks for: the card took stop()'s
CMD59(0) with a clean reply, or checking was already recorded off. A card that refuses a command on its CRC-7 or as
illegal does not execute it and keeps its state (Physical Layer 4.6.1); 4.6.1 does not cover an address or parameter
error (R1 bits 5 and 6, 7.3.2.1), and the driver treats that the same, since nothing shows the card took the command.
On every refusal the driver keeps its record as it was (do_set_cmd_crc()), so 1 is any of: the CMD59(0)
refused, on its CRC-7 or with an illegal-command, address or parameter bit; the CMD59(0) unanswered; or, with checking
recorded on, the worker already stopped, so that stop() sent the card nothing. A transcript that lacks any of this
cannot be judged.

--same-as compares the log with the cold identify's transcript, and FAILS CLOSED: the log must carry a REG-CID line
whose 16 bytes equal the cold CID's, and every serial number it prints (L1, CATALOG-CARD, CARD:) must equal the cold
CID's bytes 9-12. A log with no REG-CID line is never the same card: it cannot be judged (exit 2), and one whose printed
serial number is another card's is refused (exit 1). --require-cid is accepted and changes nothing, since the CID is
always required. --same-as is a comparison only: combined with --step1, --expect-psn or --table it cannot be judged
(exit 2), because those options would otherwise be ignored without a word; a caller that wants both runs both.

Exit 0 permitted (same card); 1 refused (a different card, a CID the table or the FLOOR or PSN-JOIN rule refuses, or
with --step1 a mid_match=0 or a printed serial number that is not 8 hex digits); 2 cannot judge (no CID line, a damaged
one, two different CIDs, an incomplete step-1 transcript, an unreadable table or log, options that do not combine, or
any fault of this program itself); 3 READ-FAILED (--step1 only: a read of the card failed). Exits 1, 2 and 3 all
refuse: a caller proceeds only on exit 0. One line is printed, naming the card and the verdict; a READ-FAILED line
begins "card gate: READ-FAILED".
"""

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

try:
    import catalog_generate as cg  # noqa: E402
except Exception as _err:  # noqa: BLE001 -- a gate that cannot load its rule refuses, in one line
    if __name__ == "__main__":
        print("card gate: CANNOT JUDGE (catalog_generate.py cannot be loaded: %s: %s): the sweep is refused"
              % (type(_err).__name__, " ".join(str(_err).split())))
        sys.exit(2)
    raise

PERMIT, REFUSE, UNJUDGED, READ_FAILED = 0, 1, 2, 3
MODEL_BYTES = 8     # CID bytes 0-7: manufacturer, OEM, product name; what a near miss by model shares
PSN_AT, PSN_BYTES = 9, 4    # CID bytes 9-12: the serial number
NEAR_MISS_BITS = 5  # isp_rt_cards.spin2 NEAR_MISS_BITS: bytes 0-14 this many bits or fewer from a never-format key refuse
CID_BYTES = 16
FLOOR_PSN = 0x00000E2F      # the card that is never written
NO_CID = "no REG-CID line"

# refusalTokenIn()'s words, in isp_rt_cards.spin2's DAT order; verdict() answers one of them, or "" for a permit
WORDS = ("unread", "bad-crc", "degenerate", "never-format-row", "never-format-psn", "near-miss", "bad-table")

_CID_LINE = re.compile(r"^REG-CID:\s*(.*)$")


def cid_from_log(path):
    """The 16 CID bytes of the log's REG-CID line, or (None, why). Repeats of one CID are one; two CIDs are refused."""
    try:
        lines = cg.read_lines(path)
    except OSError as err:
        return None, "cannot read %s: %s" % (path, err)
    found = []
    for line in lines:
        m = _CID_LINE.match(line)
        if not m:
            continue
        tokens = m.group(1).split()
        if len(tokens) != CID_BYTES or not all(re.fullmatch(r"\$[0-9A-Fa-f]{2}", t) for t in tokens):
            return None, "a REG-CID line that is not 16 $hh bytes: %r" % line
        value = tuple(int(t[1:], 16) for t in tokens)
        if value not in found:
            found.append(value)
    if not found:
        return None, NO_CID
    if len(found) > 1:
        return None, "%d different REG-CID lines (more than one card in the transcript)" % len(found)
    return found[0], ""


def cid_psn(cid):
    """The serial number in CID bytes 9-12, as an integer."""
    return int.from_bytes(bytes(cid[9:13]), "big")


def psn_label(psn):
    return "$%04X_%04X" % (psn >> 16, psn & 0xFFFF)


def card_name(cid):
    """A short name for the line printed: PSN, manufacturer byte and product name."""
    pnm = "".join(chr(b) if 32 <= b < 127 else "?" for b in cid[3:8]).strip()
    psn = "%08X" % cid_psn(cid)
    return "PSN $%s_%s MID $%02X PNM '%s'" % (psn[:4], psn[4:], cid[0], pnm)


def normalise_psn(text):
    """An integer from '$0000_0F14', '0xF14', 'f14' (up to 8 hex digits), or None."""
    t = text.strip().replace("_", "").replace("$", "")
    if t[:2] in ("0x", "0X"):
        t = t[2:]
    if not re.fullmatch(r"[0-9A-Fa-f]{1,8}", t):
        return None
    return int(t, 16)


def key_distance(a, b):
    """The bits in which two CIDs' bytes 0-14 differ (isp_rt_cards.spin2 keyDistance())."""
    return sum(bin(x ^ y).count("1") for x, y in zip(a[:cg.CARD_KEY_BYTES], b[:cg.CARD_KEY_BYTES]))


def verdict(cid, records):
    """(exit code, word, reason) for a 16-byte CID against the table's records (parse_cards_table's result: each key is a
    row's 16 CID bytes). word is refusalTokenIn()'s word for the rule that refused, in its order, or "" for a permit. Any
    never-format symbol but MAY_FORMAT forbids, and every row is consulted. A never-format row is matched on bytes 0-14,
    so a byte 15 that differs never clears it; a MAY_FORMAT row is matched on all 16 bytes."""
    if not records:
        return REFUSE, "bad-table", "the table holds no row: a table that names no card cannot clear one"
    want = (cg.crc7(cid[:cg.CARD_KEY_BYTES]) << 1) | 1
    crc_ok = cid[15] == want
    if len(set(cid[:cg.CARD_KEY_BYTES])) == 1:
        if not any(cid):
            return REFUSE, "unread", "CID is all zero: the read did not happen"
        if not crc_ok:
            return REFUSE, "bad-crc", ("degenerate CID (bytes 0-14 all equal) whose byte 15 is $%02X, its CRC-7 and end bit "
                                       "require $%02X: a floating line, not a card" % (cid[15], want))
        return REFUSE, "degenerate", "degenerate CID (bytes 0-14 all equal): a floating line, not a card"
    never = [(row, line) for row, answers, line in records if answers["never format"] != "MAY_FORMAT"]
    for row, line in never:
        if key_distance(row, cid) == 0:
            return REFUSE, "never-format-row", "never-format row at line %d of the table" % line
    if not never:
        return REFUSE, "bad-table", "the table holds no never-format row: its rows are lost"
    psn = tuple(cid[PSN_AT:PSN_AT + PSN_BYTES])
    for row, line in never:
        if tuple(row[PSN_AT:PSN_AT + PSN_BYTES]) == psn:
            return REFUSE, "never-format-psn", ("FLOOR: CID bytes 9-12 are %s, the serial number of the card that table line "
                                                "%d says is never written" % (psn_label(cid_psn(cid)), line))
    for row, line in never:
        bits = key_distance(row, cid)
        if bits <= NEAR_MISS_BITS:
            return REFUSE, "near-miss", ("near miss of the never-format row at line %d (bytes 0-14 differ from its key in %d "
                                         "bits, %d or fewer is a misread of it)" % (line, bits, NEAR_MISS_BITS))
    whole = tuple(cid[:cg.CARD_CID_BYTES])
    exact = [line for row, answers, line in records if answers["never format"] == "MAY_FORMAT" and tuple(row) == whole]
    mid_bad = cid[0] in (0x00, 0xFF)
    model = [line for row, line in never if tuple(row[:MODEL_BYTES]) == tuple(cid[:MODEL_BYTES])]
    if exact and model and (mid_bad or not crc_ok):
        clause = ("the MAY_FORMAT row at line %d holds all 16 bytes, but this CID is also a near miss by model of the "
                  "never-format row at line %d (bytes 0-7 equal, the rest not): the row does not win over both"
                  % (exact[0], model[0]))
        if not crc_ok:
            return REFUSE, "bad-crc", "byte 15 is $%02X, its CRC-7 and end bit require $%02X; %s" % (cid[15], want, clause)
        return REFUSE, "degenerate", "manufacturer ID $%02X: %s" % (cid[0], clause)
    if exact:
        if not crc_ok:
            return PERMIT, "", ("table row at line %d says MAY_FORMAT and equals all 16 bytes, byte 15 $%02X as the card "
                                "stores it (its CRC-7 and end bit would be $%02X)" % (exact[0], cid[15], want))
        return PERMIT, "", "table row at line %d says MAY_FORMAT" % exact[0]
    if not crc_ok:
        return REFUSE, "bad-crc", "byte 15 is $%02X, its CRC-7 and end bit require $%02X: identity not established" % (cid[15], want)
    if mid_bad:
        return REFUSE, "degenerate", "manufacturer ID $%02X and no MAY_FORMAT row names this card: a floating line, not a card" % cid[0]
    if model:
        return REFUSE, "near-miss", "near miss by model of the never-format row at line %d (bytes 0-7 equal, the rest not)" % model[0]
    return PERMIT, "", "CRC-7 valid, in no never-format row, serial number or near miss of one"


def judge(cid, records):
    """(exit code, reason): verdict() without the word."""
    code, _, reason = verdict(cid, records)
    return code, reason


def records_from_bytes(blob):
    """The records of a table held as raw bytes, as the Spin2 side holds it: CARD_RECORD_BYTES per record, the 16 CID bytes
    first and the never-format byte last (any value but MAY_FORMAT forbids); None for a size that is not a whole number of
    records."""
    size = cg.CARD_RECORD_BYTES
    if len(blob) % size:
        return None
    records = []
    for n in range(len(blob) // size):
        rec = blob[n * size:(n + 1) * size]
        symbol = "MAY_FORMAT" if rec[size - 1] == cg.ROW_SYMBOLS["never format"]["MAY_FORMAT"] else "NEVER_FORMAT"
        records.append((tuple(rec[:cg.CARD_CID_BYTES]), {"never format": symbol}, n + 1))
    return records


def verdict_bytes(cid, blob):
    """verdict() for a table held as raw bytes (records_from_bytes()). A size that is not a whole number of records
    refuses, bad-table."""
    records = records_from_bytes(blob)
    if records is None:
        return REFUSE, "bad-table", ("the table is %d bytes, not a whole number of %d-byte records"
                                     % (len(blob), cg.CARD_RECORD_BYTES))
    return verdict(cid, records)


def judge_bytes(cid, blob):
    """(exit code, reason): verdict_bytes() without the word."""
    code, _, reason = verdict_bytes(cid, blob)
    return code, reason


def judge_card(cid, records, expect_psn=None):
    """judge(), then the two PSN rules: the CID's own serial number is not the floor card's (FLOOR), and it is the serial
    number the caller expects (PSN-JOIN). FLOOR holds whatever the table says; while the table holds the $0000_0E2F row,
    judge() has already refused such a CID (never-format-psn)."""
    code, reason = judge(cid, records)
    if code != PERMIT:
        return code, reason
    psn = cid_psn(cid)
    if psn == FLOOR_PSN:
        return REFUSE, ("FLOOR: CID bytes 9-12 are %s, the card that is never written, though no table row names this CID"
                        % psn_label(psn))
    if expect_psn is not None and psn != expect_psn:
        return REFUSE, ("PSN-JOIN: CID bytes 9-12 are %s, the serial number given was %s: the CID read is not this card's"
                        % (psn_label(psn), psn_label(expect_psn)))
    return PERMIT, reason


_SN_TEXT = re.compile(r"\bSN:\$([0-9A-Fa-f_]+)")
_PSN_FIELD = re.compile(r"\bpsn=(\$?[0-9A-Fa-f_]+)")


def printed_psns(parsed):
    """[(where, raw text, valid, integer)] for every serial number the transcript prints as text: L1, CATALOG-CARD, CARD:."""
    out = []
    for line in parsed["lines"]:
        where = None
        m = None
        if line.startswith("L1:"):
            where, m = "L1", _SN_TEXT.search(line)
        elif line.startswith("CATALOG-CARD:"):
            where, m = "CATALOG-CARD", _PSN_FIELD.search(line)
        elif line.startswith("CARD:") and "psn=" in line:
            where, m = "CARD", _PSN_FIELD.search(line)
        if where and m:
            raw = m.group(1)
            valid, text = cg.psn_text(raw)
            out.append((where, raw, valid, int(text, 16) if valid else None))
    return out


def step1_problem(path):
    """(exit code, why) when the transcript is not a complete cold identify, else None. A failed read is READ_FAILED, the
    card's side failing, which a caller can tell from a refusal of the card (REFUSE) and from a transcript that cannot be
    judged (UNJUDGED)."""
    try:
        parsed = cg.parse_log(path)
    except OSError as err:
        return UNJUDGED, "cannot read %s: %s" % (path, err)
    for line in parsed["lines"]:
        if line.startswith("CID-READ:"):
            return READ_FAILED, "the identify's CID read failed (%s): the card is not shown to have answered whole" % line
    failed = cg.id_read_failures(parsed)
    if failed:
        return READ_FAILED, ("the ID-READ line shows %s: a read of the card failed or is not shown to have succeeded"
                             % ", ".join(failed))
    result = parsed.get("identify_result")
    if result is None:
        return UNJUDGED, "no IDENTIFY-RESULT line: the identify did not run to its end"
    if result.get("answers") != 1:
        return UNJUDGED, "IDENTIFY-RESULT says answers=%s" % result.get("answers")
    if parsed.get("instrument") != "ok":
        return UNJUDGED, "the instrument's self-check is %r, not 'instrument ok'" % parsed.get("instrument", "absent")
    stop = parsed.get("stop")
    if stop is None:
        return UNJUDGED, "no STOP line: the identify did not stop the driver"
    if stop.get("status") != 0:
        return UNJUDGED, "STOP: status=%s, not 0" % stop.get("status")
    if stop.get("crc_on_after_stop") != 0:
        return UNJUDGED, ("STOP: crc_on_after_stop=%s, not 0: the card may still check command CRC, because stop()'s "
                          "CMD59(0) was refused (on its CRC-7 or with an illegal-command, address or parameter bit) or drew "
                          "no reply, or the worker had already stopped and stop() sent the card nothing"
                          % stop.get("crc_on_after_stop"))
    if parsed.get("truncated"):
        return UNJUDGED, "a machine line hit the buffer cap (a *-TRUNCATED line)"
    idr = parsed.get("id_read")
    if idr is None:
        return UNJUDGED, "no ID-READ line: whether this read's manufacturer ID is the one the driver holds from init is not stated"
    if idr.get("mid_match") == 0:
        return REFUSE, ("MID-MATCH: mid_match=0: the CID's byte 0 read here is not the manufacturer ID the driver holds "
                        "from init (a different ID, or init could not read the CID and holds 0)")
    if idr.get("mid_match") != 1:
        return UNJUDGED, "ID-READ mid_match is %r" % idr.get("mid_match")
    for where, raw, valid, _ in printed_psns(parsed):
        if not valid:
            return REFUSE, "PSN-TEXT: the %s line prints serial number %r, which is not exactly 8 hex digits" % (where, raw)
    return None


def same_card(log, cold, require_cid=True):
    """(exit code, line) comparing a transcript with the cold identify's. It fails closed: a transcript with no REG-CID
    line is never the same card (exit 2), whatever it prints; one that prints another card's serial number is refused
    (exit 1). require_cid is kept for callers that pass it; the CID is always required."""
    del require_cid
    cold_cid, why = cid_from_log(cold)
    if cold_cid is None:
        return UNJUDGED, "card gate: CANNOT JUDGE (the cold transcript has no usable CID: %s)" % why
    cid, why = cid_from_log(log)
    if cid is None and why != NO_CID:
        return UNJUDGED, "card gate: CANNOT JUDGE (%s)" % why
    if cid is not None and cid != cold_cid:
        return REFUSE, ("card gate: SAME-CARD REFUSED: the CID in this transcript is %s, the cold identify's is %s"
                        % (card_name(cid), card_name(cold_cid)))
    try:
        parsed = cg.parse_log(log)
    except OSError as err:
        return UNJUDGED, "card gate: CANNOT JUDGE (cannot read %s: %s)" % (log, err)
    cold_psn = cid_psn(cold_cid)
    for where, raw, valid, value in printed_psns(parsed):
        if not valid:
            return REFUSE, "card gate: SAME-CARD REFUSED: the %s line prints serial number %r, which is not exactly 8 hex digits" % (where, raw)
        if value != cold_psn:
            return REFUSE, ("card gate: SAME-CARD REFUSED: the %s line prints serial number %s, the cold identify's CID says %s"
                            % (where, psn_label(value), psn_label(cold_psn)))
    if cid is None:
        return UNJUDGED, ("card gate: CANNOT JUDGE (this transcript prints no REG-CID line: the card cannot be named, so it "
                          "is not the same card by default)")
    return PERMIT, "card gate: same card as the cold identify (%s; REG-CID)" % card_name(cold_cid)


class _Parser(argparse.ArgumentParser):
    """An argument error is a CANNOT JUDGE line and exit 2, like every other refusal of this program."""

    def error(self, message):
        print("card gate: CANNOT JUDGE (%s): the sweep is refused" % message)
        sys.exit(UNJUDGED)


def run(argv=None):
    parser = _Parser(description=__doc__.strip().split("\n")[0])
    parser.add_argument("log", help="a transcript with a REG-CID line")
    parser.add_argument("--table", default=None, help="isp_rt_cards.spin2 (default: the project's)")
    parser.add_argument("--expect-psn", default=None, help="the serial number the card must carry in CID bytes 9-12")
    parser.add_argument("--step1", action="store_true", help="the transcript must be a complete cold identify")
    parser.add_argument("--same-as", default=None, metavar="COLD_LOG", help="compare with the cold identify's transcript")
    parser.add_argument("--require-cid", action="store_true", help="with --same-as: accepted; the CID is always required")
    args = parser.parse_args(argv)

    if args.same_as is not None:
        mixed = [name for name, given in (("--step1", args.step1), ("--expect-psn", args.expect_psn is not None),
                                          ("--table", args.table is not None)) if given]
        if mixed:
            print("card gate: CANNOT JUDGE (--same-as is a comparison only and does not combine with %s: run each check "
                  "on its own): the sweep is refused" % ", ".join(mixed))
            return UNJUDGED
        code, line = same_card(args.log, args.same_as)
        print(line)
        return code
    if args.table is None:
        args.table = cg.CARDS_TABLE_PATH

    expect = None
    if args.expect_psn is not None:
        expect = normalise_psn(args.expect_psn)
        if expect is None:
            print("card gate: CANNOT JUDGE (--expect-psn %r is not a serial number): the sweep is refused" % args.expect_psn)
            return UNJUDGED

    if args.step1:
        problem = step1_problem(args.log)
        if problem is not None:
            code, why = problem
            word = {REFUSE: "REFUSED", READ_FAILED: "READ-FAILED"}.get(code, "CANNOT JUDGE")
            if code == READ_FAILED:
                print("card gate: %s (step-1 transcript: %s): a read of the card failed" % (word, why))
            else:
                print("card gate: %s (step-1 transcript: %s): the sweep is refused" % (word, why))
            return code

    cid, why = cid_from_log(args.log)
    if cid is None:
        print("card gate: CANNOT JUDGE (%s): the sweep is refused" % why)
        return UNJUDGED
    try:
        records = cg.parse_cards_table(args.table)
    except (OSError, cg.CardRowsRefused) as err:
        print("card gate: CANNOT JUDGE %s (card table unreadable: %s): the sweep is refused" % (card_name(cid), err))
        return UNJUDGED
    code, reason = judge_card(cid, records, expect)
    print("card gate: %s: %s -- %s" % (card_name(cid), "PERMITTED" if code == PERMIT else "REFUSED", reason))
    return code


def main(argv=None):
    """run(), with any fault of this program read as one CANNOT JUDGE line and exit 2, never a traceback and Python's
    exit 1, which a caller would read as a refusal of a different card."""
    try:
        return run(argv)
    except SystemExit:
        raise
    except Exception as err:  # noqa: BLE001 -- every fault is a refusal, said in one line
        print("card gate: CANNOT JUDGE (the card gate itself failed: %s: %s): the sweep is refused"
              % (type(err).__name__, " ".join(str(err).split())))
        return UNJUDGED


if __name__ == "__main__":
    sys.exit(main())
