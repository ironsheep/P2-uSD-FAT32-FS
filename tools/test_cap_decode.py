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

    # --- the byte where the start token was awaited --------------------------
    # Only 0000_xxxx with a low bit set is a data error token; a start token shifted by a bit
    # ($7F for $FE) is a misframe and is recorded as one, not named as an error token.
    class _Stub(object):
        def __init__(self, miso):
            self.miso = miso
            self.mosi = 0xFF
            self.first_rise = 0
            self.last_rise = 0

    def _read_after_r1(token_byte):
        txn = decode.Transaction(None, [_Stub(0xFF), _Stub(token_byte)], 0)
        return decode._frame_read(txn, 0)

    shifted = _read_after_r1(0x7F)
    check("a shifted start token ($7F) is recorded as a misframe, not as an error token",
          shifted.phase("data-error-token") is None and len(shifted.failures) == 1
          and "misframed or unknown byte $7F" in str(shifted.failures[0]),
          str([str(f) for f in shifted.failures]))
    check("a misframed byte leaves the transaction decodable as far as it went",
          shifted.phase("data-token") is None and shifted.phase("payload") is None)
    errtok = _read_after_r1(0x08)
    check("a real data error token ($08, out of range) is named as one with no parse failure",
          errtok.phase("data-error-token") is not None and not errtok.failures
          and errtok.phase("data-error-token").detail["out_of_range"] == 1,
          str(errtok.phase("data-error-token").detail if errtok.phase("data-error-token") else None))
    check("a byte with no low bit set ($70) is not an error token",
          _read_after_r1(0x70).phase("data-error-token") is None)
    for stray in (0x00, 0xFC, 0xFD, 0x7F):
        t = _read_after_r1(stray)
        check("$%02X where a read's start token was awaited is a labelled misframe, not a block"
              % stray,
              t.phase("misframed-token") is not None
              and t.phase("misframed-token").detail["token"] == stray
              and t.phase("data-token") is None and t.phase("data-error-token") is None
              and len(t.failures) == 1,
              str([p.name for p in t.phases]))
    # A stray byte, then a $FE and a whole block: both are recorded, and the block is decoded.
    good = synth.synth_read()
    good_txn = decode.decode_file(write("stray-read.cap", good)).read_transactions()[0]
    body = good_txn.bytes
    token_at = good_txn.phase("data-token").first
    stray_list = list(body[:token_at]) + [_Stub(0x7F)] + list(body[token_at:])
    stray_txn = decode.Transaction(good_txn.envelope, stray_list, 0)
    stray_txn = decode._frame_read(stray_txn, good_txn.phase("response").last + 1)
    check("a stray byte before a good $FE leaves the block decoded and both recorded",
          stray_txn.phase("misframed-token") is not None
          and stray_txn.phase("data-token") is not None
          and stray_txn.payload == good.reference and len(stray_txn.failures) == 1,
          str([p.name for p in stray_txn.phases]))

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
    # $87 is CMD8's byte, and it is what an older driver sent on every command but
    # CMD0 -- so this is what an archived capture of a CMD17 frame carries, and what
    # a genuine bus error would look like on a current capture. The card ignores the field in SPI mode either way, so the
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
    # nothing. Reporting that case identically to a window that had truncated the block
    # held real captures unqualified, so the two must be told apart. The discriminator is a data CRC that validates over 512 bytes -- a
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

    # --- a command is not conjured from the tail of a cut envelope ----------
    # When the recorder overwrote the front of an envelope, the first byte that is not $FF is
    # wherever the surviving ring begins: inside a write's data block, say, where one byte in
    # four has bits 7:6 = %01. That is not a command. Cut a write at every eighth clock through
    # its block: without the overwritten-bytes evidence the old reading stands (a command with
    # a bad CRC-7 appears), and with it no cut yields a command that fails its CRC-7.
    wsck = write_cap.ledger["sck_rises"]
    bad_lenient = bad_strict = 0
    for k in range(100, len(wsck) - 200, 8):
        start = wsck[k] - 3
        for extra, tally in (({}, "lenient"), ({"rec_valid_from_sample": "50"}, "strict")):
            header = dict(write_cap.header, samples=str(len(write_cap.samples) - start), **extra)
            cut = decode.Capture("cut", header, write_cap.samples[start:])
            for t in decode.decode(cut).transactions:
                if t.command is not None and not t.phase("command").detail["crc7_ok"]:
                    if tally == "lenient":
                        bad_lenient += 1
                    else:
                        bad_strict += 1
    check("a cut with no overwrite evidence keeps the old reading (a bad-CRC command appears)",
          bad_lenient > 0, str(bad_lenient))
    check("a cut with overwritten bytes never yields a command that fails its CRC-7",
          bad_strict == 0, str(bad_strict))
    start = write_cap.ledger["cs_fall"] + 1
    header = dict(write_cap.header, samples=str(len(write_cap.samples) - start),
                  rec_valid_from_sample="50")
    cut = decode.decode(decode.Capture("cut", header, write_cap.samples[start:]))
    check("a whole command with a valid CRC-7 after a cut is still decoded",
          cut.transactions and cut.transactions[0].command == 24
          and cut.transactions[0].phase("command").detail["crc7_ok"], str(cut.transactions))
    result = decode.decode(decode.Capture("cut", dict(write_cap.header,
                                                      samples=str(len(write_cap.samples))),
                                          write_cap.samples))
    check("an envelope that is not cut is unaffected",
          result.ok and result.write_transactions()[0].command == 24)
    driver_like = synth.synth_write(synth.Config(command=synth.CMD24_WRITE_SINGLE,
                                                 command_crc=0x87))
    start = driver_like.ledger["cs_fall"]
    header = dict(driver_like.header, samples=str(len(driver_like.samples) - start))
    result = decode.decode(decode.Capture("atfall", header, driver_like.samples[start:]))
    check("an envelope armed at the CS fall (nothing overwritten) still reports a bad CRC-7",
          result.transactions and result.transactions[0].command == 24
          and result.transactions[0].phase("command").detail["crc7_ok"] is False)

    # --- a CS rise that closes an envelope the previous capture left open --
    # The driver holds CS low with SCK silent after a register block, longer than the
    # recorder's quiet period, so the recorder closes the segment inside the hold and the CS
    # rise opens a segment of its own: CS high, nothing moving, no SCK edge at all.
    idle = read_cap.samples[-1]
    tail = bytes([idle]) * 300
    tail_header = dict(read_cap.header, samples=str(len(tail)))
    tail_cap = decode.Capture("tail", tail_header, tail)
    try:
        decode.decode(tail_cap)
        refused_alone = False
    except decode.DecodeError as exc:
        refused_alone = "never rises" in str(exc)
    check("a zero-SCK capture is refused when nothing says an envelope was left open",
          refused_alone)
    result = decode.decode(tail_cap, follows_open_envelope=True)
    check("a zero-SCK capture after an open envelope is its close, not a decode failure",
          result.cs_close_tail and result.cs_close_rise_sample == 0 and result.ok
          and not result.transactions, str(result.notes))
    chan = tail_cap.chan
    low_then_rise = bytes([idle & ~(1 << chan.cs)]) * 100 + tail
    result = decode.decode(decode.Capture("tail", dict(tail_header, samples=str(len(low_then_rise))),
                                          low_then_rise), follows_open_envelope=True)
    check("the CS rise inside a tail is located by its sample",
          result.cs_close_tail and result.cs_close_rise_sample == 100)

    def tail_variant(name, mutate):
        samples = bytearray(tail)
        mutate(samples)
        cap = decode.Capture(name, dict(tail_header), bytes(samples))
        try:
            decode.decode(cap, follows_open_envelope=True)
        except decode.DecodeError:
            return True
        return False

    def cs_falls(s):
        for i in range(100, 200):
            s[i] &= ~(1 << chan.cs)

    def mosi_moves(s):
        s[50] ^= 1 << chan.mosi

    def miso_moves(s):
        s[50] ^= 1 << chan.miso

    def cs_ends_low(s):
        s[-1] &= ~(1 << chan.cs)

    check("a zero-SCK capture where CS falls is still refused even after an open envelope",
          tail_variant("cs_fall", cs_falls))
    check("a zero-SCK capture with MOSI activity is still refused",
          tail_variant("mosi", mosi_moves))
    check("a zero-SCK capture with MISO activity is still refused",
          tail_variant("miso", miso_moves))
    check("a zero-SCK capture that ends with CS low is still refused",
          tail_variant("cs_low", cs_ends_low))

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

    _run_base56(read_cap, write_cap)

    # --- the digest check is the standard, not something of ours -----------
    check("the loader's digest is CRC-32/ISO-HDLC",
          binascii.crc32(b"123456789") & 0xFFFFFFFF == 0xCBF43926)


def _chanmap_for(layout, **bits):
    """The layout's chanmap text with some signals moved to other bits."""
    lanes = dict(layout.bits)
    lanes.update(bits)
    return ",".join("b%d=%s" % (bit, sig) for sig, bit in sorted(lanes.items(),
                                                                 key=lambda kv: kv[1]))


def _run_base56(landed_read, landed_write):
    """The base-56 nearest-neighbour layout: b0=MOSI b1=MISO b4=CS b7=SCK, base 56.

    SD Physical Layer v9.10 sections, checked against DOCs/Specs/Part1PhysicalLayer.txt:
    7.3.1.1 Command Format, 7.3.2.1 Format R1, 7.3.3.2 Start Block Tokens, 7.2.3 Data Read
    (the 512-byte block plus its 16-bit CRC).
    """
    lay = synth.LAYOUT_BASE56
    read56 = synth.synth_read(synth.Config(layout=lay))
    write56 = synth.synth_write(synth.Config(command=synth.CMD24_WRITE_SINGLE, layout=lay))

    # --- the layout is what the plan says, and the file states it ------------------
    check("base-56 layout is b0=MOSI b1=MISO b4=CS b7=SCK at base 56",
          lay.base == 56 and lay.bits == {"MOSI": 0, "MISO": 1, "CS": 4, "SCK": 7})
    check("a base-56 capture writes that chanmap and chanbase into its header",
          read56.header["chanmap"] == "b0=MOSI,b1=MISO,b4=CS,b7=SCK"
          and read56.header["chanbase"] == "56" and read56.header["base"] == "56",
          str(read56.header["chanmap"]))
    check("lanes 2, 3, 5 and 6 of a base-56 capture are never driven",
          all(byte & 0x6C == 0 for byte in read56.samples))

    # --- edge: CMD17 read decodes to its SD Physical Layer parts -------------------
    path = write("read56.cap", read56)
    result = decode.decode_file(path)
    check("a base-56 CMD17 read decodes with no parse failure", result.ok,
          "; ".join(str(f) for t in result.transactions for f in t.failures))
    check("the decoder reports the base-56 lanes it took from the header",
          (result.capture.chan.mosi, result.capture.chan.miso,
           result.capture.chan.cs, result.capture.chan.sck) == (0, 1, 4, 7))
    txn = result.read_transactions()[0]
    cmd = txn.phase("command").detail
    check("base-56: command frame (7.3.1.1) is CMD17 with its argument, start/end bits "
          "and a verified CRC-7",
          cmd["index"] == 17 and cmd["arg"] == 0x0F14 and cmd["crc7_ok"] is True
          and (bytes.fromhex(cmd["frame"])[0] & 0xC0) == 0x40
          and bytes.fromhex(cmd["frame"])[5] & 1 == 1, str(cmd))
    check("base-56: R1 (7.3.2.1) is $00, idle state clear, bit 7 clear",
          txn.phase("response").detail["r1"] == 0x00
          and txn.phase("response").detail["ncr_bytes"] == 1,
          str(txn.phase("response").detail))
    check("base-56: start-block token (7.3.3.2) is $FE",
          txn.phase("data-token").detail["token"] == 0xFE)
    check("base-56: 512 data bytes decode to exactly the block the card sent (7.2.3)",
          txn.phase("payload").detail["length"] == 512
          and txn.payload == read56.reference)
    check("base-56: the data CRC-16 (7.2.3) verifies",
          txn.phase("data-crc").detail["crc_ok"] is True
          and txn.phase("data-crc").detail["crc_seen"]
          == synth.crc16_ccitt_zero(read56.reference))
    check("base-56: phases are the same named set as landed-pad, in order",
          [p.name for p in txn.phases]
          == ["command", "response", "token-poll", "data-token", "payload", "data-crc"])
    landed_txn = decode.decode_file(write("read48.cap", landed_read)).read_transactions()[0]
    check("the same transaction decodes identically from either layout",
          landed_txn.payload == txn.payload
          and landed_txn.phase("command").detail == txn.phase("command").detail
          and [(p.name, p.first, p.last) for p in landed_txn.phases]
          == [(p.name, p.first, p.last) for p in txn.phases])
    check("base-56: the CMD13 follow-up envelope is its own transaction",
          len([t for t in result.transactions if t.command == 13 and t.ok]) == 1)

    wresult = decode.decode_file(write("write56.cap", write56))
    wtxn = wresult.write_transactions()[0]
    check("a base-56 CMD24 write decodes: block, data-response and busy",
          wresult.ok and wtxn.payload == write56.reference
          and wtxn.phase("data-response").detail["accepted"] is True
          and wtxn.phase("busy") is not None)

    # --- error: a chanmap that is not exactly one lane per signal -----------------
    refuses("a chanmap naming MOSI twice is REFUSED",
            write("dup_name.cap", read56, None,
                  {"chanmap": "b0=MOSI,b1=MISO,b2=MOSI,b4=CS,b7=SCK"}),
            "MOSI twice")
    refuses("a chanmap putting two signals on one bit is REFUSED",
            write("dup_bit.cap", read56, None,
                  {"chanmap": "b0=MOSI,b0=MISO,b4=CS,b7=SCK"}),
            "both MOSI and MISO on b0")
    refuses("a chanmap omitting SCK is REFUSED",
            write("no_sck.cap", read56, None, {"chanmap": "b0=MOSI,b1=MISO,b4=CS"}),
            "SCK")
    refuses("a chanmap omitting CS is REFUSED",
            write("no_cs.cap", read56, None, {"chanmap": "b0=MOSI,b1=MISO,b7=SCK"}),
            "CS")
    refuses("a chanmap omitting MOSI is REFUSED",
            write("no_mosi.cap", read56, None, {"chanmap": "b1=MISO,b4=CS,b7=SCK"}),
            "MOSI")
    refuses("a chanmap naming a signal that is not an SD lane is REFUSED",
            write("alien.cap", read56, None,
                  {"chanmap": "b0=MOSI,b1=MISO,b4=CS,b7=SCK,b2=MARK"}),
            "not one of")
    refuses("a chanmap with a lane outside the 8-bit sample is REFUSED",
            write("wide.cap", read56, None,
                  {"chanmap": "b0=MOSI,b1=MISO,b4=CS,b8=SCK"}),
            "outside")

    # --- error, the negative limb: a map that parses but is not TRUE ---------------
    refuses("base-56 samples under a MOSI/MISO-swapped chanmap are REFUSED, not decoded",
            write("swap_mosi_miso.cap", read56, None,
                  {"chanmap": _chanmap_for(lay, MOSI=1, MISO=0)}),
            "swapped")
    refuses("a base-56 WRITE under a MOSI/MISO-swapped chanmap is REFUSED as well",
            write("swap_write.cap", write56, None,
                  {"chanmap": _chanmap_for(lay, MOSI=1, MISO=0)}),
            "swapped")
    refuses("landed-pad samples under a MOSI/MISO-swapped chanmap are REFUSED",
            write("swap_landed.cap", landed_read, None,
                  {"chanmap": _chanmap_for(synth.LAYOUT_LANDED_PAD, MOSI=2, MISO=3)}),
            "swapped")
    refuses("base-56 samples with SCK and CS swapped in the map are REFUSED",
            write("swap_sck_cs.cap", read56, None,
                  {"chanmap": _chanmap_for(lay, SCK=4, CS=7)}),
            "quieter")
    refuses("base-56 samples with SCK and MOSI swapped in the map are REFUSED",
            write("swap_sck_mosi.cap", read56, None,
                  {"chanmap": _chanmap_for(lay, SCK=0, MOSI=7)}),
            "quieter")
    refuses("base-56 samples read through the LANDED-PAD map are REFUSED (SCK lane silent)",
            write("wrong_layout.cap", read56, None,
                  {"chanmap": synth.LAYOUT_LANDED_PAD.chanmap_text()}),
            "never rises")
    refuses("landed-pad samples read through the BASE-56 map are REFUSED",
            write("wrong_layout2.cap", landed_read, None,
                  {"chanmap": lay.chanmap_text()}),
            "never rises")
    silent = bytes(b & ~(1 << lay.bits["SCK"]) & 0xFF for b in read56.samples)
    refuses("a capture whose SCK lane never toggles is REFUSED",
            write("no_clock.cap", read56, silent), "never rises")

    # --- the swap detector is evidence, not a veto on every odd capture ------------
    # An older driver's fixed CRC-7 byte must still decode under the CORRECT map: the swap
    # rule looks for a CRC-valid command on the MISO lane, and finds a command on MOSI.
    old_driver = synth.synth_read(synth.Config(command_crc=0x87, layout=lay))
    result = decode.decode_file(write("old_crc56.cap", old_driver))
    txn = result.read_transactions()[0]
    check("a base-56 capture with a wrong CRC-7 under the correct map is still decoded",
          txn.phase("command").detail["crc7_ok"] is False
          and txn.payload == old_driver.reference)
    swapped_map = {"chanmap": _chanmap_for(lay, MOSI=1, MISO=0)}
    refuses("a swap is still caught when the CMD17 CRC-7 is bad but the CMD13 after it is good",
            write("old_crc_swapped_full.cap", old_driver, None, swapped_map), "swapped")
    # The documented limit: when NO command in the capture carries a valid CRC-7 the swap
    # has no CRC evidence, so it is not REFUSED -- but it must never come out as a
    # transaction. The window is cut before the (valid-CRC) CMD13 envelope.
    only_cmd17 = old_driver.samples[:old_driver.ledger["cs_rise"] + 50]
    result = decode.decode_file(write(
        "old_crc_swapped.cap", old_driver, only_cmd17, swapped_map))
    check("a swapped map on a bad-CRC capture yields parse failures and no payload",
          all(t.payload is None for t in result.transactions) and not result.ok,
          str([str(f) for t in result.transactions for f in t.failures]))
    quiet_map = decode.decode_file(write("q56.cap", read56))
    check("a correctly mapped base-56 capture is not refused by any lane rule",
          quiet_map.ok)


if __name__ == "__main__":
    sys.exit(main())
