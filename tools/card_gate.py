#!/usr/bin/env python3
"""card_gate.py -- judge, from a card program's transcript, whether the card seated may be written.

    card_gate.py <log> [--table <isp_rt_cards.spin2>] [--expect-psn <PSN>] [--step1]
    card_gate.py <log> --same-as <cold log> [--require-cid]

The log is the transcript of a program that prints the card's raw CID as a REG-CID line (SD_card_identify, which
tools/run_regression.sh runs before any sweep that downloads to hardware and tools/catalog_pass.sh runs as its cold
step; SD_card_census and SD_format_card print the same line). A CID whose read failed has no REG-CID line, so it cannot
be judged. The rule is neverFormat()'s rule in src/regression-tests/isp_rt_cards.spin2, applied from the host so that it
holds in every build, including the flag builds that cannot compile the in-suite gate. Each row of the table holds a
card's whole CID, byte 15 as that card stores it. An EXACT MAY_FORMAT match is a MAY_FORMAT row equal to the CID in all
16 bytes. The card is REFUSED when:
  * the table holds no row, or no never-format row;
  * its CID is all zero (a read that never happened);
  * byte 15 is not the CRC-7 (x^7 + x^3 + 1, bytes 0-14) with its end bit, unless an exact MAY_FORMAT match names the
    card and no never-format row is a near miss of it;
  * bytes 0-14 are all equal (a floating or stuck line), whatever any row says;
  * bytes 0-14 equal those of a never-format row, whatever byte 15 is and whatever any MAY_FORMAT row says (every row
    is consulted);
  * its CID is a near miss of a never-format row (bytes 0-7 equal, bytes 0-14 not), unless it has a valid CRC-7, an
    exact MAY_FORMAT match and a manufacturer ID that is not $00 or $FF;
  * the manufacturer ID is $00 or $FF (what a floating or idle line reads), unless an exact MAY_FORMAT match names the
    card and no never-format row is a near miss of it.
An exact MAY_FORMAT match therefore wins over the CRC-7 rule and the manufacturer rule, and never over a never-format
row, a near miss of one, or bytes 0-14 all equal. A correctly read CID that matches no never-format row and is no near
miss of one is PERMITTED, known or not. The table is read from isp_rt_cards.spin2 by catalog_generate.parse_cards_table;
there is no second copy of it here.

THE DENY-LIST IS THE TABLE'S never-format ROWS AND NOTHING ELSE. A later never-format card needs its own row (and a
vector in apparatus/card_gate_vectors.txt) before this gate can refuse it by its CID; its PSN also goes into the runner's
floor and CARD-STATE markers.

With --expect-psn the CID is also joined to the serial number the caller was given: a permitted CID is refused unless
its bytes 9-12 equal that PSN (PSN-JOIN), and a CID whose own bytes 9-12 are the never-format floor PSN $0000_0E2F is
refused whatever else it says (FLOOR). Each of these refusals has its own wording, as the table-row and near-miss ones
do.

With --step1 the transcript must be a COMPLETE cold identify: an IDENTIFY-RESULT line with answers=1, an ID-READ line
whose mid_match is 1 (two CID reads that disagree are refused), 'instrument ok', a STOP line with status 0 and
crc_on_after_stop=0, no truncated line, and a serial number printed as exactly 8 hex digits wherever it is printed. A
transcript that lacks any of this cannot be judged.

--same-as compares the log with the cold identify's transcript: when the log carries a REG-CID line its 16 bytes must
equal the cold CID's, and every serial number it prints (L1, CATALOG-CARD, CARD:) must equal the cold CID's bytes 9-12.
A log that carries neither is the same card by default, unless --require-cid asks for the CID line (the formatter).

Exit 0 permitted (same card), 1 refused (a different card), 2 cannot judge (no CID line, a damaged one, two different
CIDs, an incomplete step-1 transcript, an unreadable table or log). Exit 2 refuses too: a caller proceeds only on exit 0.
One line is printed, naming the card and the verdict.
"""

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import catalog_generate as cg  # noqa: E402

PERMIT, REFUSE, UNJUDGED = 0, 1, 2
NEAR_BYTES = 8     # CID bytes 0-7: manufacturer, OEM, product name
CID_BYTES = 16
FLOOR_PSN = 0x00000E2F      # the card that is never written
NO_CID = "no REG-CID line"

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


def judge(cid, records):
    """(exit code, reason) for a 16-byte CID against the table's records (parse_cards_table's result: each key is a row's
    16 CID bytes). Any never-format symbol but MAY_FORMAT forbids, and every row is consulted. A never-format row is
    matched on bytes 0-14, so a byte 15 that differs never clears it; a MAY_FORMAT row is matched on all 16 bytes."""
    if not records:
        return REFUSE, "the table holds no row: a table that names no card cannot clear one"
    if all(answers["never format"] == "MAY_FORMAT" for _, answers, _ in records):
        return REFUSE, "the table holds no never-format row: its rows are lost"
    if not any(cid):
        return REFUSE, "CID is all zero: the read did not happen"
    key = tuple(cid[:cg.CARD_KEY_BYTES])
    whole = tuple(cid[:cg.CARD_CID_BYTES])
    exact = [line for row, answers, line in records if answers["never format"] == "MAY_FORMAT" and tuple(row) == whole]
    want = (cg.crc7(cid[:15]) << 1) | 1
    crc_ok = cid[15] == want
    if not crc_ok and not exact:
        return REFUSE, "byte 15 is $%02X, its CRC-7 and end bit require $%02X: identity not established" % (cid[15], want)
    if len(set(cid[:15])) == 1:
        return REFUSE, "degenerate CID (bytes 0-14 all equal): a floating line, not a card"
    mid_bad = cid[0] in (0x00, 0xFF)
    for row, answers, line in records:
        if answers["never format"] != "MAY_FORMAT" and tuple(row[:cg.CARD_KEY_BYTES]) == key:
            return REFUSE, "never-format row at line %d of the table" % line
    near = [line for row, answers, line in records
            if answers["never format"] != "MAY_FORMAT" and tuple(row[:NEAR_BYTES]) == tuple(cid[:NEAR_BYTES])]
    if exact:
        if not crc_ok and near:
            return REFUSE, ("byte 15 is $%02X, its CRC-7 and end bit require $%02X; the MAY_FORMAT row at line %d holds all 16 "
                            "bytes, but this CID is a near miss of the never-format row at line %d (bytes 0-7 equal, the rest "
                            "not): the row does not win over it" % (cid[15], want, exact[0], near[0]))
        if mid_bad and near:
            return REFUSE, ("manufacturer ID $%02X with a MAY_FORMAT row at line %d, but a near miss of the never-format row at "
                            "line %d (bytes 0-7 equal, the rest not): the row does not win over it" % (cid[0], exact[0], near[0]))
        if not crc_ok:
            return PERMIT, ("table row at line %d says MAY_FORMAT and equals all 16 bytes, byte 15 $%02X as the card stores "
                            "it (its CRC-7 and end bit would be $%02X)" % (exact[0], cid[15], want))
        return PERMIT, "table row at line %d says MAY_FORMAT" % exact[0]
    if near:
        return REFUSE, "near miss of the never-format row at line %d (bytes 0-7 equal, the rest not)" % near[0]
    if mid_bad:
        return REFUSE, "manufacturer ID $%02X and no MAY_FORMAT row names this card: a floating line, not a card" % cid[0]
    return PERMIT, "CRC-7 valid, in no never-format row and no near miss of one"


def judge_bytes(cid, blob):
    """judge() for a table held as raw bytes, as the Spin2 side holds it: CARD_RECORD_BYTES per record, the 16 CID bytes
    first and the never-format byte last (any value but MAY_FORMAT forbids). A size that is not a whole number of records
    refuses."""
    size = cg.CARD_RECORD_BYTES
    if len(blob) % size:
        return REFUSE, "the table is %d bytes, not a whole number of %d-byte records" % (len(blob), size)
    records = []
    for n in range(len(blob) // size):
        rec = blob[n * size:(n + 1) * size]
        symbol = "MAY_FORMAT" if rec[size - 1] == cg.ROW_SYMBOLS["never format"]["MAY_FORMAT"] else "NEVER_FORMAT"
        records.append((tuple(rec[:cg.CARD_CID_BYTES]), {"never format": symbol}, n + 1))
    return judge(cid, records)


def judge_card(cid, records, expect_psn=None):
    """judge(), then the two PSN rules: the CID's own serial number is not the floor card's (FLOOR), and it is the serial
    number the caller expects (PSN-JOIN)."""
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
    """(exit code, why) when the transcript is not a complete cold identify, else None."""
    try:
        parsed = cg.parse_log(path)
    except OSError as err:
        return UNJUDGED, "cannot read %s: %s" % (path, err)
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
        return UNJUDGED, "STOP: crc_on_after_stop=%s, not 0: the card is left checking command CRC" % stop.get("crc_on_after_stop")
    if parsed.get("truncated"):
        return UNJUDGED, "a machine line hit the buffer cap (a *-TRUNCATED line)"
    idr = parsed.get("id_read")
    if idr is None:
        return UNJUDGED, "no ID-READ line: whether two CID reads agree is not stated"
    if idr.get("mid_match") == 0:
        return REFUSE, "MID-MATCH: the driver's manufacturer ID is not the CID's (mid_match=0): the two CID reads disagree"
    if idr.get("mid_match") != 1:
        return UNJUDGED, "ID-READ mid_match is %r" % idr.get("mid_match")
    for where, raw, valid, _ in printed_psns(parsed):
        if not valid:
            return REFUSE, "PSN-TEXT: the %s line prints serial number %r, which is not exactly 8 hex digits" % (where, raw)
    return None


def same_card(log, cold, require_cid):
    """(exit code, line) comparing a transcript with the cold identify's."""
    cold_cid, why = cid_from_log(cold)
    if cold_cid is None:
        return UNJUDGED, "card gate: CANNOT JUDGE (the cold transcript has no usable CID: %s)" % why
    cid, why = cid_from_log(log)
    if cid is None and why != NO_CID:
        return UNJUDGED, "card gate: CANNOT JUDGE (%s)" % why
    if cid is None and require_cid:
        return UNJUDGED, "card gate: CANNOT JUDGE (this transcript prints no REG-CID line: the card cannot be named)"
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
    seen = "REG-CID" if cid is not None else "no REG-CID"
    return PERMIT, "card gate: same card as the cold identify (%s; %s)" % (card_name(cold_cid), seen)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1].strip())
    parser.add_argument("log", help="a transcript with a REG-CID line")
    parser.add_argument("--table", default=cg.CARDS_TABLE_PATH, help="isp_rt_cards.spin2 (default: the project's)")
    parser.add_argument("--expect-psn", default=None, help="the serial number the card must carry in CID bytes 9-12")
    parser.add_argument("--step1", action="store_true", help="the transcript must be a complete cold identify")
    parser.add_argument("--same-as", default=None, metavar="COLD_LOG", help="compare with the cold identify's transcript")
    parser.add_argument("--require-cid", action="store_true", help="with --same-as: the log must print a REG-CID line")
    args = parser.parse_args(argv)

    if args.same_as is not None:
        code, line = same_card(args.log, args.same_as, args.require_cid)
        print(line)
        return code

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
            word = "REFUSED" if code == REFUSE else "CANNOT JUDGE"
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


if __name__ == "__main__":
    sys.exit(main())
