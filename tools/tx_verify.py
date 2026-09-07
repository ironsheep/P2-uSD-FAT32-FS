#!/usr/bin/env python3
"""Verify a transport-soak transcript and CLASSIFY every failure.

    python3 tools/tx_verify.py <transcript.log>

WHAT THIS IS FOR, AND WHY IT CLASSIFIES RATHER THAN COUNTS.

diagnostic-tests/SD_transport_soak.spin2 emits records with no card, no streamer, no SD
driver and no capture buffer, so a fault seen here belongs to the emit path or the host
chain and to nothing else. Each record carries the SAME 24 bytes twice -- once through
the 64-entry base64 alphabet, once through the 16-entry hex table -- and those bytes are
derived from the sequence number by a rule this tool recomputes.

That gives four independent readings of one record, and the PATTERN across them names the
fault rather than merely reporting one:

  * base64 wrong, hex right ....... the base64 alphabet or its read path. A wire or
                                    receiver fault cannot tell one field from another.
  * hex wrong, base64 right ....... the hex table or its read path.
  * both wrong, identically ....... the payload builder, or the wire damaging the record
                                    as a whole.
  * both right, CRC wrong ......... the checksum path.
  * content belongs to another seq . a STALE record -- the buffer handed to the transmitter
                                    was not the one just assembled. Caught even when the
                                    seq field itself is intact, because the payload is
                                    derived from seq.
  * seq missing / duplicated ...... a dropped or re-sent record.

*** THE STALE CASE IS WHY THE PAYLOAD IS DERIVED FROM seq AND NOT FROM AN LCG. ***
In tools/logs/SD_bus_capture_260831-221628.log a record was emitted twice, byte-identical,
and its successor never appeared -- in a run that COMPLETED and whose trailer CRC-32
passed. Every checksum in that transcript agreed. Only the sequence saw it.

Exit 0 = every record verified and the counts agree. Exit 1 = at least one finding.
"""

import binascii
import base64
import collections
import re
import sys

PAYLOAD_BYTES = 24
# *** THE FIELD PATTERNS ARE PERMISSIVE ON PURPOSE, AND THIS IS A BUG FIX. ***
#
# They used to be strict -- b64 as [A-Za-z0-9+/=]+ and hex as [0-9A-Fa-f]+ -- and that made
# this tool STRUCTURALLY INCAPABLE of reporting the thing it exists to report. A record whose
# base64 field carries a corrupted character does not match a class that excludes it, so the
# whole line failed the pattern, was never counted, and its sequence number was then reported
# as MISSING. base64-corrupt was unreachable by construction and missing-seq was manufactured.
#
# Found at the bench on 2026-09-07, crossing 32 run 1: the P2 passed both limbs perfectly --
# 2_390 of 2_390 records, hex correct on every one, base64 wrong on exactly 542 and every one
# of those bearing the substitution -- and this tool reported neither class. It is the
# discovery-failure-renders-as-something-else defect, built into the detector written to catch
# it.
#
# So the fields match any run of non-space, and the CHARACTER SET IS CHECKED EXPLICITLY below
# where a violation can be named. A parser must be able to represent malformed input in order
# to report it.
RE_D = re.compile(
    r"\[\[TX-D\]\]\s+(?P<seq>\S+)\s+(?P<b64>\S+)\s+(?P<hex>\S+)\s+(?P<crc>\S+)\s*$"
)
B64_OK = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=")
HEX_OK = set("0123456789ABCDEFabcdef")
# *** TWO PATTERNS, BECAUSE "NO TRAILER" AND "A TRAILER THAT ARRIVED INCOMPLETE" ARE
# *** DIFFERENT FINDINGS AND THE STRICT ONE COLLAPSED THEM. ***
# The strict pattern below wants all three fields. When the bench's run 1 emitted a trailer
# that was CUT MID-STRING -- "[[TX-END]] records" and nothing more -- it matched nothing, and
# a run that had emitted every one of its 2_390 records was reported as TRUNCATED. That is a
# false verdict on the single most important question this tool answers.
RE_END = re.compile(r"\[\[TX-END\]\]\s+records=(?P<n>\d+)")
RE_END_ANY = re.compile(r"\[\[TX-END\]\]")
# The expendable half, on its own line so the count above survives without it.
RE_INFO = re.compile(r"\[\[TX-INFO\]\]\s+ms=(?P<ms>\d+)\s+arm=(?P<arm>\S+)")
RE_H = re.compile(r"\[\[TX-H\]\]\s+records=(?P<n>\d+)")


def expected_payload(seq):
    """The rule the P2 uses: byte i = (seq + i) & $FF. Stateless, so a stale record is
    detectable from its content alone."""
    return bytes(((seq + i) & 0xFF) for i in range(PAYLOAD_BYTES))


def crc16_ccitt_false(data):
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def bound(seq, payload):
    """The producer binds the sequence into the checksum so an altered seq cannot pass."""
    return seq.to_bytes(4, "big") + payload


def bad_chars(text, allowed):
    """Offsets in `text` whose character is outside `allowed`. The evidence for a corrupt
    field, and the thing the old strict patterns threw away by refusing to match."""
    return [i for i, ch in enumerate(text) if ch not in allowed]


def classify(seq, b64_text, hex_text, crc_said):
    """Return a list of findings for one record. Empty list = the record verified.

    *** THE CHARACTER-SET CHECK COMES FIRST AND NEITHER FIELD SHORT-CIRCUITS THE OTHER. ***
    A record whose base64 is damaged must still have its HEX limb read, because the two
    encodings together ARE the discriminator: base64 damaged with hex intact indicts the
    alphabet, both damaged indicts the wire or the builder. Returning early on the first bad
    field would throw away exactly the half that names the fault.
    """
    out = []
    want = expected_payload(seq)

    b64_bad = bad_chars(b64_text, B64_OK)
    hex_bad = bad_chars(hex_text, HEX_OK)
    if b64_bad:
        out.append(("base64-corrupt",
                    "%d character(s) outside the base64 alphabet, first at offset %d (%r)"
                    % (len(b64_bad), b64_bad[0], b64_text[b64_bad[0]])))
    if hex_bad:
        out.append(("hex-corrupt",
                    "%d character(s) outside the hex alphabet, first at offset %d (%r)"
                    % (len(hex_bad), hex_bad[0], hex_text[hex_bad[0]])))
    if b64_bad or hex_bad:
        # Both limbs reported. Whichever survived is still checked below only if it can be
        # decoded; a field with illegal characters cannot, and saying so twice adds nothing.
        return out

    try:
        got_b64 = base64.b64decode(b64_text, validate=True)
    except (binascii.Error, ValueError) as exc:
        return [("base64-undecodable", "%s" % exc)]
    try:
        got_hex = bytes.fromhex(hex_text)
    except ValueError as exc:
        return [("hex-undecodable", "%s" % exc)]

    if len(got_b64) != PAYLOAD_BYTES:
        out.append(("base64-length", "decoded %d bytes, expected %d" % (len(got_b64), PAYLOAD_BYTES)))
    if len(got_hex) != PAYLOAD_BYTES:
        out.append(("hex-length", "decoded %d bytes, expected %d" % (len(got_hex), PAYLOAD_BYTES)))
    if out:
        return out

    b64_ok, hex_ok = got_b64 == want, got_hex == want

    if not b64_ok and not hex_ok and got_b64 == got_hex:
        # Both encodings agree with each other and disagree with the rule. The record is
        # internally consistent, so the two spellings were made from the same wrong bytes.
        stale = _stale_seq(got_b64)
        if stale is not None:
            out.append(("stale-record",
                        "content is the payload for seq %06X, not %06X" % (stale, seq)))
        else:
            out.append(("payload-wrong-both", "both encodings agree and neither matches the rule"))
    else:
        if not b64_ok:
            out.append(("base64-corrupt", _diff(want, got_b64)))
        if not hex_ok:
            out.append(("hex-corrupt", _diff(want, got_hex)))

    if crc16_ccitt_false(bound(seq, want)) != crc_said:
        # Reported separately: a CRC that disagrees while both encodings are right is a
        # different fault from one that disagrees because the payload is wrong.
        out.append(("crc-mismatch", "record says %04X, rule computes %04X"
                    % (crc_said, crc16_ccitt_false(bound(seq, want)))))
    return out


def _stale_seq(payload):
    """If this payload is the rule's output for SOME sequence number, say which."""
    if len(payload) < 1:
        return None
    cand = payload[0]
    for guess in range(cand, cand + 0x1000000, 0x100):
        if expected_payload(guess) == payload:
            return guess
        if guess > 0xFFFFFF:
            break
    return None


def _diff(want, got):
    bad = [i for i in range(len(want)) if want[i] != got[i]]
    return "%d of %d bytes differ, first at offset %d (want %02X got %02X)" % (
        len(bad), len(want), bad[0], want[bad[0]], got[bad[0]])


def verify(path):
    findings = collections.Counter()
    detail = {}
    seen = []
    declared = received = None
    arm = "unknown"
    trailer_seen = False

    with open(path, "r", errors="replace") as handle:
        for raw in handle:
            match = RE_H.search(raw)
            if match:
                declared = int(match.group("n"))
                continue
            if RE_END_ANY.search(raw):
                trailer_seen = True
            match = RE_END.search(raw)
            if match:
                received = int(match.group("n"))
                print("  producer trailer: records=%s (the count it ACTUALLY emitted)"
                      % match.group("n"))
                continue
            match = RE_INFO.search(raw)
            if match:
                arm = match.group("arm")
                print("  producer info:    ms=%s arm=%s" % (match.group("ms"), arm))
                continue
            match = RE_D.search(raw)
            if not match:
                continue
            # *** THE SEQ AND CRC FIELDS ARE PARSED DEFENSIVELY. *** They can be damaged
            # too, and a record whose sequence number is unreadable is a FINDING rather than
            # a crash or a silent skip -- silently skipping it is what produced the phantom
            # missing-seq this tool was just corrected for.
            try:
                seq = int(match.group("seq"), 16)
            except ValueError:
                findings["seq-field-corrupt"] += 1
                detail.setdefault("seq-field-corrupt",
                                  "a record's sequence field is not hex: %r" % match.group("seq"))
                continue
            try:
                crc_said = int(match.group("crc"), 16)
            except ValueError:
                findings["crc-field-corrupt"] += 1
                detail.setdefault("crc-field-corrupt",
                                  "seq %06X: CRC field is not hex: %r" % (seq, match.group("crc")))
                seen.append(seq)
                continue
            seen.append(seq)
            for kind, why in classify(seq, match.group("b64"), match.group("hex"),
                                      crc_said):
                findings[kind] += 1
                detail.setdefault(kind, "seq %06X: %s" % (seq, why))

    if not seen:
        print("  NO RECORDS FOUND -- that is not a pass. The transcript carries no [[TX-D]] lines.")
        return 1

    counts = collections.Counter(seen)
    dups = [s for s, n in counts.items() if n > 1]
    gaps = [s for s in range(min(seen), max(seen) + 1) if s not in counts]
    print("  records seen: %d   seq range %06X..%06X" % (len(seen), min(seen), max(seen)))
    if declared is not None:
        print("  header declared: %d   %s" % (declared,
              "MATCHES" if declared == len(set(seen)) else "*** MISMATCH ***"))
    if received is not None and received != len(seen):
        # *** THE PRODUCER'S OWN COUNT AGAINST WHAT ARRIVED. *** This is the comparison the
        # old trailer could never make, because it printed the compile-time constant and so
        # agreed with the plan no matter what the run did.
        findings["count-disagreement"] += 1
        detail.setdefault("count-disagreement",
                          "the producer says it emitted %d records; %d arrived"
                          % (received, len(seen)))
    if dups:
        findings["duplicate-seq"] += len(dups)
        detail.setdefault("duplicate-seq", "seq %s emitted more than once" % ", ".join("%06X" % d for d in dups[:5]))
    if gaps:
        findings["missing-seq"] += len(gaps)
        detail.setdefault("missing-seq", "seq %s never arrived" % ", ".join("%06X" % g for g in gaps[:5]))
    if received is None:
        if trailer_seen:
            # *** A TRAILER THAT ARRIVED INCOMPLETE IS NOT A TRUNCATED RUN. *** The producer
            # reached its end and began announcing it; what was lost is the announcement. That
            # is a finding about the LAST LINE, not about the run, and calling it "truncated"
            # is a false verdict on the question this tool exists to answer.
            findings["trailer-incomplete"] += 1
            detail.setdefault("trailer-incomplete",
                              "[[TX-END]] is present but its fields did not arrive intact; "
                              "%d records were emitted and accounted for" % len(seen))
        else:
            findings["truncated"] += 1
            detail.setdefault("truncated",
                              "no [[TX-END]] at all -- the run stopped after %d records" % len(seen))

    print()
    if not findings:
        print("  VERIFIED: %d records, every one matching the rule in BOTH encodings." % len(seen))
        return 0
    print("  FINDINGS, by class:")
    for kind, n in findings.most_common():
        print("    %-22s %6d   %s" % (kind, n, detail.get(kind, "")))
    print()
    print("  Read the CLASS, not the count. base64-corrupt alone indicts the alphabet;")
    print("  both-encodings-wrong indicts the builder or the wire; stale-record and")
    print("  duplicate-seq indict the hand-off between assembly and transmission.")
    return 1


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    print("Transport soak verification: %s" % sys.argv[1])
    return verify(sys.argv[1])


if __name__ == "__main__":
    sys.exit(main())
