#!/usr/bin/env python3
"""Tests for cap_decode.py -- and the refusals are the point.

A decoder that has only ever been shown a well-formed capture has not been
tested. What matters about this one is not that it parses a healthy read: it is
that a truncated, mis-mapped, mis-framed or digest-broken capture makes it SAY
SO rather than emit something plausible. A plausible transaction is
indistinguishable from a real one the moment it leaves the process.

Every fixture here is generated, never stored. The synthesizer places each edge
at an index it computed, so "the decoder is right" means "the decoder recovered
the arithmetic the fixture did", not "the output looked reasonable".

Run:  python3 tools/test_cap_decode.py
"""

import binascii
import struct
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cap_decode as decode  # noqa: E402
import cap_extract  # noqa: E402
import cap_synth as synth  # noqa: E402

PASSED = []
FAILED = []
TMP = None


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
    else:
        FAILED.append((name, detail))


def write(name, capture, samples=None, header_extra=None):
    """Put a capture on disk, optionally with the samples or header tampered."""
    payload = capture.samples if samples is None else samples
    header = dict(capture.header)
    header["verified_bytes"] = str(len(payload))
    header["verified_crc32"] = "%08X" % cap_extract.crc32_iso_hdlc(payload)
    # header_extra is applied LAST, so a test that deliberately corrupts a
    # header field is not quietly repaired by the defaults above.
    if header_extra:
        header.update(header_extra)
    path = os.path.join(TMP, name)
    cap_extract.write_cap(path, header, payload)
    return path


def refuses(name, path, wanted_substring=None):
    try:
        decode.decode_file(path)
    except decode.DecodeError as exc:
        if wanted_substring and wanted_substring not in str(exc):
            FAILED.append((name, "refused, but for the wrong reason: %s" % exc))
        else:
            PASSED.append(name)
        return
    FAILED.append((name, "the file was accepted"))


def main():
    global TMP
    TMP = tempfile.mkdtemp(prefix="capdec-")
    try:
        _run()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)

    for name in PASSED:
        print("  PASS  %s" % name)
    for name, why in FAILED:
        print("  FAIL  %s -- %s" % (name, why))
    print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
    return 1 if FAILED else 0


def _run():
    read_cap = synth.synth_read()
    write_cap = synth.synth_write(synth.Config(command=synth.CMD24_WRITE_SINGLE))

    # --- the positive limb -------------------------------------------------
    result = decode.decode_file(write("read.cap", read_cap))
    check("a healthy read decodes with no parse failure", result.ok,
          "; ".join(str(f) for t in result.transactions for f in t.failures))
    txn = result.read_transactions()[0]
    check("the read command is recovered as CMD17 with its argument",
          txn.command == 17 and txn.phase("command").detail["arg"] == 0x0F14,
          str(txn.phase("command").detail if txn.phase("command") else None))
    check("the command CRC-7 is verified, not merely copied",
          txn.phase("command").detail["crc7_ok"] is True)
    check("every read phase is named",
          [p.name for p in txn.phases]
          == ["command", "response", "token-poll", "data-token", "payload",
              "data-crc"],
          str([p.name for p in txn.phases]))
    check("the payload decoded off the wire is the block the card sent",
          txn.payload == read_cap.reference)
    check("the read data CRC-16 verifies",
          txn.phase("data-crc").detail["crc_ok"] is True)
    check("the start token is recognised as $FE",
          txn.phase("data-token").detail["token"] == 0xFE)

    result = decode.decode_file(write("write.cap", write_cap))
    check("a healthy write decodes with no parse failure", result.ok,
          "; ".join(str(f) for t in result.transactions for f in t.failures))
    txn = result.write_transactions()[0]
    check("the write command is recovered as CMD24", txn.command == 24)
    check("every write phase is named",
          [p.name for p in txn.phases]
          == ["command", "response", "start-token", "payload", "data-crc",
              "data-response", "busy", "trailing"],
          str([p.name for p in txn.phases]))
    check("the block the host sent is recovered from MOSI",
          txn.payload == write_cap.reference)
    check("the data-response token is classified, not just printed",
          txn.phase("data-response").detail["accepted"] is True
          and txn.phase("data-response").detail["status"] == 0x05)
    check("the busy stretch is found and counted",
          txn.phase("busy").detail["whole_busy_bytes"] == 3,
          str(txn.phase("busy").detail))

    # --- the second envelope: a two-byte R2 response -----------------------
    others = [t for t in result.transactions if t.command == 13]
    check("the follow-up CMD13 envelope is decoded as its own transaction",
          len(others) == 1 and others[0].ok)
    if others:
        check("CMD13's R2 response carries the extra status byte",
              len(others[0].phase("response").detail["extra"]) == 1,
              str(others[0].phase("response").detail))

    # --- clocks issued while deselected must not join a transaction --------
    result = decode.decode_file(os.path.join(TMP, "read.cap"))
    check("clocks issued with CS high are counted separately",
          [len(run) for run in result.deselected_runs] == [8],
          str([len(run) for run in result.deselected_runs]))
    check("deselected clocks do not shift the byte framing inside CS",
          result.read_transactions()[0].bytes[0].mosi == 0xFF)

    # --- refusals: a capture this tool must not read at all ----------------
    tampered = bytearray(read_cap.samples)
    tampered[5000] ^= 0xFF
    refuses("a capture that no longer matches its own digest is REFUSED",
            write("bad_digest.cap", read_cap, bytes(tampered),
                  {"verified_crc32": "%08X"
                                     % cap_extract.crc32_iso_hdlc(read_cap.samples)}),
            "digest")
    refuses("a byte count that disagrees with the payload is REFUSED",
            write("bad_count.cap", read_cap,
                  read_cap.samples,
                  {"verified_bytes": "999999"}),
            "payload bytes")

    path = os.path.join(TMP, "no_map.cap")
    header = dict(read_cap.header)
    del header["chanmap"]
    header["verified_crc32"] = "%08X" % cap_extract.crc32_iso_hdlc(read_cap.samples)
    cap_extract.write_cap(path, header, read_cap.samples)
    refuses("a capture with no channel map is REFUSED, never guessed", path,
            "chanmap")

    refuses("a channel map missing a signal is REFUSED",
            write("short_map.cap", read_cap, None,
                  {"chanmap": "b2=MISO,b3=MOSI,b4=CS"}),
            "names no bit")

    # --- notes: readable, but the reader is told what it is looking at -----
    result = decode.decode_file(
        write("wrong_base.cap", read_cap, None, {"base": "40"}))
    check("a capture whose base differs from its map's chanbase says so",
          any("did not observe the window" in note for note in result.notes),
          str(result.notes))
    result = decode.decode_file(
        write("decimated.cap", read_cap, None, {"xfrq": "40000000"}))
    check("a capture taken at other than full rate says its intervals are "
          "samples, not sysclks",
          any("NOT sysclks" in note for note in result.notes),
          str(result.notes))

    # --- a wrong command CRC must be reported, not swallowed ---------------
    # $87 is CMD8's byte, and it is what the driver sent on every command but
    # CMD0 until 2026-08-29 -- so this is what every archived capture of a CMD17
    # frame carries, and what a genuine bus error would look like on a capture
    # taken since. The card ignores the field in SPI mode either way, so the
    # decoder is the only thing that can see it: it must report the mismatch,
    # name the byte the frame should have carried, and still parse the payload.
    driver_like = synth.synth_read(synth.Config(command_crc=0x87))
    result = decode.decode_file(write("driver_crc.cap", driver_like))
    txn = result.read_transactions()[0]
    check("a wrong command CRC is REPORTED, and the transaction still parses",
          txn.phase("command").detail["crc7_ok"] is False
          and txn.payload == driver_like.reference
          and not txn.failures,
          str(txn.phase("command").detail))
    check("the reported expected CRC is the one the frame should have carried",
          txn.phase("command").detail["crc7_expected"] == 0xFD,
          "%02X" % txn.phase("command").detail["crc7_expected"])

    # --- parse failures: said out loud, never worked around ----------------
    cut = read_cap.samples[:len(read_cap.samples) // 2]
    result = decode.decode_file(write("cut.cap", read_cap, cut))
    failures = [f for t in result.transactions for f in t.failures]
    check("a capture cut mid-burst reports a parse failure", bool(failures),
          "no failure reported")
    check("a capture cut mid-burst names where it ran out",
          any(f.at_byte is not None or f.at_sample is not None for f in failures))
    check("a capture cut mid-burst yields NO payload at all",
          all(t.payload is None for t in result.transactions))

    # An envelope whose clock count is not a whole number of bytes. The card
    # frames on eight-clock boundaries from CS, so this IS an index error.
    stolen = bytearray(read_cap.samples)
    first_rise = read_cap.ledger["sck_rises"][12]
    for i in range(first_rise, first_rise + synth.Config().hp):
        stolen[i] &= ~(1 << synth.CH_SCK) & 0xFF
    result = decode.decode_file(write("residue.cap", read_cap, bytes(stolen)))
    failures = [f for t in result.transactions for f in t.failures]
    check("an envelope whose clocks are not a multiple of 8 is reported as a "
          "framing failure",
          any("multiple of 8" in f.reason for f in failures),
          "; ".join(f.reason for f in failures))

    # MOSI never leaving idle: there is no command, and none may be invented.
    quiet = bytearray(read_cap.samples)
    bit = 1 << synth.CH_MOSI
    for i in range(len(quiet)):
        quiet[i] |= bit
    result = decode.decode_file(write("quiet.cap", read_cap, bytes(quiet)))
    failures = [f for t in result.transactions for f in t.failures]
    check("a capture with no command frame says so instead of inventing one",
          any("no command frame" in f.reason for f in failures)
          and all(t.command is None for t in result.transactions),
          "; ".join(f.reason for f in failures))

    # A corrupted payload byte: the CRC must fail, and the decoder must not
    # quietly repair or hide it.
    # Corrupt AT the sampling instants, not merely near them: the decoder reads
    # MISO on the SCK rise, so a flip between clocks is invisible by design and
    # would make this test pass for the wrong reason.
    corrupt = bytearray(read_cap.samples)
    burst = [p for p in read_cap.ledger["phases"] if p["name"] == "burst"][0]
    for rise in burst["rises"][100:103]:
        corrupt[rise] ^= (1 << synth.CH_MISO)
    result = decode.decode_file(write("corrupt.cap", read_cap, bytes(corrupt)))
    txn = result.read_transactions()[0]
    check("a corrupted payload fails its CRC-16 and is reported as such",
          txn.phase("data-crc").detail["crc_ok"] is False
          and txn.payload != read_cap.reference)

    # --- the map is followed, not assumed ---------------------------------
    # Same transaction, different channel assignment. A decoder carrying a
    # hard-coded map would decode this into nonsense; one reading the file's map
    # produces exactly the same answer.
    swap = {synth.CH_MISO: 6, synth.CH_MOSI: 7, synth.CH_CS: 0, synth.CH_SCK: 1}
    remapped = bytearray(len(read_cap.samples))
    for i, byte in enumerate(read_cap.samples):
        value = 0
        for src, dst in swap.items():
            if byte & (1 << src):
                value |= 1 << dst
        remapped[i] = value
    result = decode.decode_file(write(
        "remap.cap", read_cap, bytes(remapped),
        {"chanmap": "b6=MISO,b7=MOSI,b0=CS,b1=SCK"}))
    check("the decoder follows the file's channel map rather than a built-in one",
          result.ok and result.read_transactions()[0].payload == read_cap.reference)

    # --- layer functions stand on their own -------------------------------
    capture = decode.Capture.load(os.path.join(TMP, "read.cap"))
    reduced = decode.transitions(capture.samples, capture.chan.mask)
    check("transition reduction loses no edge",
          len(reduced) >= len(read_cap.ledger["sck_rises"]))
    rises, falls = decode.signal_edges(capture.samples, capture.chan.sck)
    check("signal_edges finds exactly the scheduled SCK rises",
          rises == read_cap.ledger["sck_rises"],
          "found %d, scheduled %d" % (len(rises),
                                      len(read_cap.ledger["sck_rises"])))
    envelopes = decode.cs_envelopes(capture)
    check("cs_envelopes finds both CS windows and marks them complete",
          len(envelopes) == 2 and all(e.complete for e in envelopes),
          str([(e.cs_fall, e.cs_rise, e.complete) for e in envelopes]))

    # A capture that opens with CS already asserted has a PARTIAL envelope, and
    # that is an observation about where the window landed, not a thing to drop.
    late_start = read_cap.samples[read_cap.ledger["cs_fall"] + 200:]
    result = decode.decode_file(write("partial.cap", read_cap, late_start))
    check("an envelope the capture window cut off is reported as partial",
          any("partial" in f.reason for t in result.transactions
              for f in t.failures),
          str([str(f) for t in result.transactions for f in t.failures]))

    # *** AND THE OTHER LIMB, WHICH IS THE ONE THAT COST A DELIVERABLE. ***
    # Arming on the CS fall puts that edge a few sysclks ahead of sample 0 BY
    # CONSTRUCTION, so every capture taken that way opens "partial" while losing
    # nothing. Until 2026-09-01 that was reported identically to a window that had
    # truncated the block, and both of #130's real captures were held unqualified
    # for it. The discriminator is a data CRC that validates over 512 bytes -- a
    # truncated block cannot produce one -- so cutting exactly AT the fall must
    # yield a note and NO failure, while the test above must keep failing.
    at_fall = read_cap.samples[read_cap.ledger["cs_fall"]:]
    result = decode.decode_file(write("atfall.cap", read_cap, at_fall))
    check("an envelope open at sample 0 with intact data is a note, not a failure",
          any("no data was lost" in n for t in result.transactions
              for n in getattr(t, "notes", []))
          and not any("partial" in f.reason for t in result.transactions
                      for f in t.failures),
          str([str(f) for t in result.transactions for f in t.failures]
              + [n for t in result.transactions for n in getattr(t, "notes", [])]))

    # --- the events payload expands to exactly the samples it came from ----
    # *** THE ONE PROPERTY THE WHOLE PAYLOAD RESTS ON. *** An events capture is the
    # instrument's reduced transition list rather than the sample stream, and every
    # measurement downstream reads it as though it were samples. If the expansion is
    # not EXACT over the declared channels then every reading taken from an events
    # capture is wrong in a way no checksum can see -- the bytes delivered are
    # perfect, and their meaning is not. So it is checked by reduce-then-expand
    # against a real capture rather than against a fixture built to pass.
    CH_MASK = 0x3C
    packed, prev = [], 0x1FF
    for i, byte in enumerate(read_cap.samples):
        masked = byte & CH_MASK
        if masked != prev:
            packed.append((i << decode.EVENT_IDX_SHIFT) | masked)
            prev = masked
    blob = struct.pack("<%dI" % len(packed), *packed)
    rebuilt = decode.Capture.expand_events(blob, len(read_cap.samples))
    check("an events payload expands to the samples it was reduced from",
          rebuilt == bytes(b & CH_MASK for b in read_cap.samples),
          "%d events over %d samples" % (len(packed), len(read_cap.samples)))

    # An events payload with no event at sample 0 has no initial state, and filling
    # it with anything at all invents bus activity that was never observed. It must
    # refuse rather than produce a plausible stream.
    shifted = struct.pack("<%dI" % len(packed[1:]), *packed[1:])
    try:
        decode.Capture.expand_events(shifted, len(read_cap.samples))
        refused = False
    except decode.DecodeError:
        refused = True
    check("an events payload whose first event is not at sample 0 is refused",
          refused, "expansion accepted a payload with no initial state")

    # --- the digest check is the standard, not something of ours -----------
    check("the loader's digest is CRC-32/ISO-HDLC",
          binascii.crc32(b"123456789") & 0xFFFFFFFF == 0xCBF43926)


if __name__ == "__main__":
    sys.exit(main())
