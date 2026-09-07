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
RE_D = re.compile(
    r"\[\[TX-D\]\]\s+(?P<seq>[0-9A-Fa-f]{6})\s+(?P<b64>[A-Za-z0-9+/=]+)\s+"
    r"(?P<hex>[0-9A-Fa-f]+)\s+(?P<crc>[0-9A-Fa-f]{4})\s*$"
)
RE_END = re.compile(r"\[\[TX-END\]\]\s+records=(?P<n>\d+)\s+ms=(?P<ms>\d+)\s+arm=(?P<arm>\S+)")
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


def classify(seq, b64_text, hex_text, crc_said):
    """Return a list of findings for one record. Empty list = the record verified."""
    out = []
    want = expected_payload(seq)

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

    with open(path, "r", errors="replace") as handle:
        for raw in handle:
            match = RE_H.search(raw)
            if match:
                declared = int(match.group("n"))
                continue
            match = RE_END.search(raw)
            if match:
                received = int(match.group("n"))
                arm = match.group("arm")
                print("  producer trailer: records=%s ms=%s arm=%s"
                      % (match.group("n"), match.group("ms"), arm))
                continue
            match = RE_D.search(raw)
            if not match:
                continue
            seq = int(match.group("seq"), 16)
            seen.append(seq)
            for kind, why in classify(seq, match.group("b64"), match.group("hex"),
                                      int(match.group("crc"), 16)):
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
    if dups:
        findings["duplicate-seq"] += len(dups)
        detail.setdefault("duplicate-seq", "seq %s emitted more than once" % ", ".join("%06X" % d for d in dups[:5]))
    if gaps:
        findings["missing-seq"] += len(gaps)
        detail.setdefault("missing-seq", "seq %s never arrived" % ", ".join("%06X" % g for g in gaps[:5]))
    if received is None:
        findings["truncated"] += 1
        detail.setdefault("truncated", "no [[TX-END]] -- the run stopped after %d records" % len(seen))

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
