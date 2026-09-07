#!/usr/bin/env python3
"""Certify the P2 .cap EXPORTER against the host's reference producer -- no hardware.

    python3 diagnostic-tests/cert_cap_export.py

WHY THIS EXISTS, AND WHAT IT CAN AND CANNOT SAY.

tools/test_cap_extract.py certifies the CONSUMER: build_transcript() feeds cap_extract.py
exactly what the P2 is *specified* to emit, and every negative limb is exercised. Nothing
certified the PRODUCER. The producer is Spin2 running on a P2, and this container has no
serial device, so the honest thing is to say precisely what is being compared here:

  * This file carries a TRANSCRIPTION of the emitter in diagnostic-tests/SD_bus_capture.spin2
    -- exportCapture(), exportHeader(), capPutB64(), crc16Byte(), crc32Byte(), certFill().
    It is a model of that code, NOT an execution of it. A defect faithfully mirrored in both
    would survive this check. What survives it instead is EVERY DESIGN DECISION: the framing,
    the base64 alphabet and padding, the sequence width and case, both checksum definitions,
    what the CRC-16 is taken over, the trailer's fields, and the header's grammar.

  * The transcription does not RETYPE the emitter's constants. It PARSES them out of the
    .spin2 source -- polynomials, initial values, the LCG triple, the bytes per line, the
    base64 alphabet, the marker strings. A constant edited on the P2 side and not here is
    therefore caught rather than silently diverged from, which is the failure mode a
    hand-copied model always eventually has.

  * The CRC implementations are proved twice over: against the two published check vectors
    (CRC-16/CCITT-FALSE of "123456789" = 0x29B1, CRC-32/ISO-HDLC = 0xCBF43926), and against
    cap_extract's own independent implementations over random data. The P2 runs the SAME two
    vectors at runtime, in capCrcSelfTest(), and REFUSES TO EXPORT if either misses -- so the
    silicon limb of this proof is taken on the bench and is not owed to this file. capB64SelfTest()
    extends the same gate to the base64 alphabet, which the checksums cannot see: capPutB64()
    and crc16Line() both read the same raw pBuf independently, so a corrupted capB64Alpha
    entry changes only the emitted characters, never the bytes the CRC checks.

  * The P2 emits its header as five [[CAP-H]] lines with keys in a fixed order, where
    build_transcript() emits one line with keys sorted. Both parse to a dict, which is what
    the format specifies, so the header is compared BY FIELD and the data lines and trailer
    are compared BYTE FOR BYTE.

Exit 0 = every limb passed. Exit 1 = at least one failed.
"""

import binascii
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOLS = os.path.join(ROOT, "tools")
SPIN = os.path.join(HERE, "SD_bus_capture.spin2")

sys.path.insert(0, TOOLS)

import cap_extract as cap                      # noqa: E402
import test_cap_extract as ref                 # noqa: E402  -- the REFERENCE PRODUCER

PASSED = []
FAILED = []


def check(name, ok, detail=""):
    if ok:
        PASSED.append(name)
    else:
        FAILED.append((name, detail))


# --------------------------------------------------------------------------------------
# Read the P2's constants OUT OF the P2's source. Nothing below is retyped.
# --------------------------------------------------------------------------------------

def spin_source():
    with open(SPIN, "r", errors="replace") as handle:
        return handle.read()


def spin_con(text, name):
    """One CON assignment, as an int. Spin2 writes hex with '$' and groups digits with '_'."""
    match = re.search(r"(?m)^\s*%s\s*=\s*([^\s'].*?)\s*(?:'|$)" % re.escape(name), text)
    if not match:
        raise KeyError("CON %s not found in %s" % (name, SPIN))
    raw = match.group(1).strip().replace("_", "")
    if raw.startswith("$"):
        return int(raw[1:], 16)
    return int(raw, 10)


def spin_con_last(text, name):
    """The LAST assignment to a CON name. Several of these live inside #ifdef chains, and the
    trailing branch is the #else -- which is the one a build naming no arm at all takes."""
    matches = re.findall(r"(?m)^\s*%s\s*=\s*([^\s'].*?)\s*(?:'|$)" % re.escape(name), text)
    if not matches:
        raise KeyError("CON %s not found in %s" % (name, SPIN))
    raw = matches[-1].strip().replace("_", "")
    return int(raw[1:], 16) if raw.startswith("$") else int(raw, 10)


def spin_dat_string(text, label):
    """One single-line `label BYTE "text", 0` DAT string."""
    match = re.search(r'(?m)^\s*%s\s+BYTE\s+"([^"]*)"\s*,\s*0\s*$' % re.escape(label), text)
    if not match:
        raise KeyError("DAT string %s not found in %s" % (label, SPIN))
    return match.group(1)


def strip_negative_limb_branches(text):
    """Drop every `#ifdef <FLAG>_NEG_<something>` branch, keeping the `#else` arm.

    *** THIS FILE MODELS THE DEFAULT BUILD, AND A NEGATIVE-LIMB FLAG IS NOT IT. ***
    The corrupted-alphabet limb (`-D B64_NEG_CORRUPT`) deliberately puts a SECOND
    `capB64Alpha BYTE "..."` line in the source. `spin_dat_string()` takes the first
    match, so without this the certifier would parse the DELIBERATELY BROKEN table and
    then cheerfully certify the emitter against it -- a detector steered by the very
    text it inspects, which is the failure this project already has a name for. Caught
    on 2026-09-07 the moment the flag was added: 6 checks flipped to failed and the
    reported alphabet had a 'U' at index 19.

    Keeping the `#else` arm rather than dropping the whole block is what makes this a
    fix instead of a workaround: the healthy definition survives no matter which order
    the two arms are written in, so nobody can re-break it by tidying the branches.
    """
    out, depth = [], 0
    for line in text.split("\n"):
        bare = line.strip()
        if re.match(r'^#ifdef\s+\w*_NEG_\w+', bare):
            depth += 1
            continue
        if depth:
            if bare.startswith("#else"):
                depth -= 1
            elif bare.startswith("#endif"):
                depth -= 1
            continue
        out.append(line)
    return "\n".join(out)


SRC = strip_negative_limb_branches(spin_source())

CAP_GRAMMAR_VER = spin_con(SRC, "CAP_GRAMMAR_VER")
CAP_LINE_BYTES = spin_con(SRC, "CAP_LINE_BYTES")
CAP_SEQ_DIGITS = spin_con(SRC, "CAP_SEQ_DIGITS")
CAP_CRC16_DIGITS = spin_con(SRC, "CAP_CRC16_DIGITS")
CAP_CRC32_DIGITS = spin_con(SRC, "CAP_CRC32_DIGITS")
CAP_HEAD_BYTES = spin_con(SRC, "CAP_HEAD_BYTES")
CAP_BUF_BYTES = spin_con(SRC, "CAP_BUF_BYTES")

CRC16_POLY = spin_con(SRC, "CRC16_POLY")
CRC16_INIT = spin_con(SRC, "CRC16_INIT")
CRC16_VECTOR = spin_con(SRC, "CRC16_VECTOR")
CRC32_POLY_REF = spin_con(SRC, "CRC32_POLY_REF")
CRC32_INIT = spin_con(SRC, "CRC32_INIT")
CRC32_VECTOR = spin_con(SRC, "CRC32_VECTOR")

CERT_LCG_SEED = spin_con(SRC, "CERT_LCG_SEED")
CERT_LCG_MUL = spin_con(SRC, "CERT_LCG_MUL")
CERT_LCG_ADD = spin_con(SRC, "CERT_LCG_ADD")
CERT_LCG_SHIFT = spin_con(SRC, "CERT_LCG_SHIFT")

CH_BASE = spin_con(SRC, "CH_BASE")
CH_WINDOW = spin_con(SRC, "CH_WINDOW")
MIRROR_OFFSET = spin_con(SRC, "MIRROR_OFFSET")
SD_MISO = spin_con(SRC, "SD_MISO")
SD_MOSI = spin_con(SRC, "SD_MOSI")
SD_CS = spin_con(SRC, "SD_CS")
SD_SCK = spin_con(SRC, "SD_SCK")
CAP_CHUNK_MAX = spin_con(SRC, "CAP_CHUNK_MAX")
CAP_XFRQ = spin_con(SRC, "CAP_XFRQ")
# -D CERT_EXPORT names no PATTERN_*/PROBE_* arm, so PROBE_SECTOR takes its #else branch.
PROBE_SECTOR_DEFAULT = spin_con_last(SRC, "PROBE_SECTOR")

B64_ALPHA = spin_dat_string(SRC, "capB64Alpha")
HEX_DIGITS = spin_dat_string(SRC, "capHexDigits")
MARK_BEGIN = spin_dat_string(SRC, "capBegin")
MARK_HDR = spin_dat_string(SRC, "capHdr")
MARK_DATA = spin_dat_string(SRC, "capData")
MARK_END = spin_dat_string(SRC, "capEnd")
MARK_END_BYTES = spin_dat_string(SRC, "capEndBytes")
MARK_END_CRC = spin_dat_string(SRC, "capEndCrc")


# --------------------------------------------------------------------------------------
# The transcription. Each function mirrors the Spin2 method named beside it.
# --------------------------------------------------------------------------------------

def spin_dat_lengths(text):
    """Every DAT string in the file, as name -> byte length (terminator excluded).

    Handles the multi-line form the prose pool uses:

        label   BYTE  "first line", 13, 10
                BYTE  "second line", 0

    Numeric items count one byte each; the trailing 0 terminator does not.
    """
    lengths = {}
    current = None
    for line in text.splitlines():
        head = re.match(r'^\s*([A-Za-z_]\w*)\s+BYTE\s+(.*)$', line)
        cont = re.match(r'^\s+BYTE\s+(.*)$', line)
        if head:
            current = head.group(1)
            lengths[current] = 0
            items = head.group(2)
        elif cont and current:
            items = cont.group(1)
        else:
            if line.strip() and not line.strip().startswith("'"):
                current = None
            continue
        for token in re.findall(r'"[^"]*"|[^,\s]+', items):
            if token.startswith('"'):
                lengths[current] += len(token) - 2
            elif token.strip() == "0":
                pass                                    # the terminator
            elif re.fullmatch(r"\d+", token.strip()):
                lengths[current] += 1                   # 13 / 10, a real byte
    return lengths


def crc_tables_init():
    """crcTablesInit() -- built from the bitwise definitions, never typed in."""
    tab16 = []
    for idx in range(16):
        acc = idx << 12
        for _ in range(4):
            if acc & 0x8000:
                acc = ((acc << 1) ^ CRC16_POLY) & 0xFFFF
            else:
                acc = (acc << 1) & 0xFFFF
        tab16.append(acc)
    tab32 = []
    for idx in range(256):
        acc = idx
        for _ in range(8):
            acc = (acc >> 1) ^ CRC32_POLY_REF if acc & 1 else acc >> 1
        tab32.append(acc)
    return tab16, tab32


TAB16, TAB32 = crc_tables_init()


def crc16_byte(crc, val):
    """crc16Byte() -- CRC-16/CCITT-FALSE, nibble-wide, MSB-first."""
    crc = ((crc << 4) ^ TAB16[((crc >> 12) ^ (val >> 4)) & 0xF]) & 0xFFFF
    crc = ((crc << 4) ^ TAB16[((crc >> 12) ^ (val & 0xF)) & 0xF]) & 0xFFFF
    return crc


def crc32_byte(crc, val):
    """crc32Byte() -- CRC-32/ISO-HDLC, byte-wide, reflected. No init, no final XOR."""
    return (crc >> 8) ^ TAB32[(crc ^ val) & 0xFF]


def crc16_of(data):
    """crc16Of()"""
    crc = CRC16_INIT
    for val in data:
        crc = crc16_byte(crc, val)
    return crc


def crc32_of(data):
    """crc32Of()"""
    crc = CRC32_INIT
    for val in data:
        crc = crc32_byte(crc, val)
    return crc ^ CRC32_INIT


def crc16_line(seq, chunk):
    """crc16Line() -- the sequence as four BIG-ENDIAN bytes, then the payload."""
    crc = CRC16_INIT
    for shift in (24, 16, 8, 0):
        crc = crc16_byte(crc, (seq >> shift) & 0xFF)
    for val in chunk:
        crc = crc16_byte(crc, val)
    return crc


def put_hex(value, digits):
    """capPutHex() -- fixed width, UPPERCASE, and NO leading sigil."""
    return "".join(HEX_DIGITS[(value >> (idx * 4)) & 0xF]
                   for idx in range(digits - 1, -1, -1))


def put_b64(chunk):
    """capPutB64() -- standard alphabet, '=' padded."""
    out = []
    idx = 0
    while idx < len(chunk):
        left = len(chunk) - idx
        trio = chunk[idx] << 16
        if left > 1:
            trio |= chunk[idx + 1] << 8
        if left > 2:
            trio |= chunk[idx + 2]
        out.append(B64_ALPHA[(trio >> 18) & 0x3F])
        out.append(B64_ALPHA[(trio >> 12) & 0x3F])
        out.append(B64_ALPHA[(trio >> 6) & 0x3F] if left > 1 else "=")
        out.append(B64_ALPHA[trio & 0x3F] if left > 2 else "=")
        idx += 3
    return "".join(out)


def cert_fill(n_bytes):
    """certFill() -- the LCG the host fixture uses, run on the P2 instead."""
    out = bytearray()
    state = CERT_LCG_SEED
    for _ in range(n_bytes):
        state = (state * CERT_LCG_MUL + CERT_LCG_ADD) & 0xFFFFFFFF
        out.append((state >> CERT_LCG_SHIFT) & 0xFF)
    return bytes(out)


def mode_for(pin_base):
    """modeFor() -- CAP_MODE_8P is written as an OR of two literals, so it is read as one."""
    shift = spin_con(SRC, "CAP_GROUP_SHIFT")
    span = spin_con(SRC, "CAP_GROUP_SPAN")
    match = re.search(r"(?m)^\s*CAP_MODE_8P\s*=\s*(.+?)\s*(?:'|$)", SRC)
    mode = 0
    for token in match.group(1).split("|"):
        mode |= int(token.strip().lstrip("$").replace("_", ""), 16)
    return mode | ((pin_base // span) << shift)


def p2_header_lines(payload, sysclk=350_000_000, cap_base=48, driver="1.8.0"):
    """exportHeader() for the -D CERT_EXPORT arm. Values a card would supply are 0."""
    chan = {
        "MISO": SD_MISO - MIRROR_OFFSET - CH_BASE,
        "MOSI": SD_MOSI - MIRROR_OFFSET - CH_BASE,
        "CS": SD_CS - MIRROR_OFFSET - CH_BASE,
        "SCK": SD_SCK - MIRROR_OFFSET - CH_BASE,
    }
    head = "".join(put_hex(byte, 2) for byte in payload[:CAP_HEAD_BYTES])
    lines = [
        MARK_HDR + " ".join([
            "capver=%d" % CAP_GRAMMAR_VER,
            "capseq=0",
            "chanmap=b%d=MISO,b%d=MOSI,b%d=CS,b%d=SCK"
            % (chan["MISO"], chan["MOSI"], chan["CS"], chan["SCK"]),
            "base=%d" % cap_base,
            "chanbase=%d" % CH_BASE,
            "samples=%d" % len(payload),
            "width=%d" % CH_WINDOW,
        ]) + " ",
        MARK_HDR + " ".join([
            "sysclk=%d" % sysclk, "hp=0", "cellgap=0", "spihz=0",
            "xfrq=%s" % put_hex(CAP_XFRQ, 8),
            "mode=%s" % put_hex(mode_for(cap_base), 8),
            "chunkmax=%d" % CAP_CHUNK_MAX, "armdelay=0", "csarm=1",
        ]) + " ",
        MARK_HDR + " ".join([
            "arm=CERT_EXPORT", "driver=%s" % driver,
            "sector=%d" % PROBE_SECTOR_DEFAULT,
            "psn=%s" % put_hex(0, 8),
            "endptr=0", "stage=0", "events=0", "depthshort=0", "guard=intact",
        ]) + " ",
        MARK_HDR + " ".join([
            "fixture=synthetic-lcg",
            "lcgseed=%s" % put_hex(CERT_LCG_SEED, 8),
            "lcgmul=%d" % CERT_LCG_MUL,
            "lcgadd=%d" % CERT_LCG_ADD,
            "lcgshift=%d" % CERT_LCG_SHIFT,
            "fixhead=%s" % head,
        ]),
        MARK_HDR + "gates=" + ",".join(
            "G%d:NA" % n for n in range(1, 10)),
    ]
    return lines


def p2_transcript(payload, prefix=""):
    """exportCapture() -- the whole [[CAP-BEGIN]] .. [[CAP-END]] block, as bytes on the wire."""
    lines = [prefix + MARK_BEGIN]
    lines += [prefix + line for line in p2_header_lines(payload)]

    crc32 = CRC32_INIT
    seq = 0
    offset = 0
    while offset < len(payload):
        chunk = payload[offset:offset + CAP_LINE_BYTES]
        lines.append(prefix + MARK_DATA
                     + put_hex(seq, CAP_SEQ_DIGITS) + " "
                     + put_b64(chunk) + " "
                     + put_hex(crc16_line(seq, chunk), CAP_CRC16_DIGITS))
        for val in chunk:
            crc32 = crc32_byte(crc32, val)
        offset += len(chunk)
        seq += 1

    lines.append(prefix + MARK_END + str(seq)
                 + MARK_END_BYTES + str(len(payload))
                 + MARK_END_CRC + put_hex(crc32 ^ CRC32_INIT, CAP_CRC32_DIGITS))
    return lines


# --------------------------------------------------------------------------------------
# The limbs
# --------------------------------------------------------------------------------------

def limb_check_vectors():
    check("CRC-16/CCITT-FALSE reproduces its published check vector",
          crc16_of(b"123456789") == CRC16_VECTOR,
          "got %04X want %04X" % (crc16_of(b"123456789"), CRC16_VECTOR))
    check("CRC-32/ISO-HDLC reproduces its published check vector",
          crc32_of(b"123456789") == CRC32_VECTOR,
          "got %08X want %08X" % (crc32_of(b"123456789"), CRC32_VECTOR))
    check("the vectors the P2 checks at runtime are these vectors",
          CRC16_VECTOR == 0x29B1 and CRC32_VECTOR == 0xCBF43926,
          "the .spin2 CON block names %04X / %08X" % (CRC16_VECTOR, CRC32_VECTOR))


def limb_against_independent_implementations():
    """The P2's table algorithms against implementations that share no code with them."""
    import random
    random.seed(20260828)
    bad16 = bad32 = None
    for _ in range(300):
        data = bytes(random.randrange(256) for _ in range(random.randrange(1, 300)))
        if crc32_of(data) != binascii.crc32(data) & 0xFFFFFFFF:
            bad32 = data
            break
        if crc16_of(data) != cap.crc16_ccitt_false(data):
            bad16 = data
            break
    check("the emitter's CRC-32 table agrees with zlib over 300 random inputs",
          bad32 is None, repr(bad32))
    check("the emitter's CRC-16 table agrees with cap_extract's bitwise loop over 300 inputs",
          bad16 is None, repr(bad16))


def limb_fill_rule_is_the_host_fixture():
    mine = cert_fill(4096)
    theirs = ref.synthetic_samples(4096)
    check("certFill()'s LCG is synthetic_samples(), byte for byte",
          mine == theirs,
          "first difference at %s" % next((i for i in range(len(mine))
                                           if mine[i] != theirs[i]), None))
    check("the fill rule is NOT a counter (no byte-position period of 256)",
          any(mine[i] != mine[i + 256] for i in range(0, 1024)),
          "the fill repeats every 256 bytes, which would hide a lost line")


def limb_framing_matches_reference_producer(payload):
    mine = p2_transcript(payload)
    theirs = ref.build_transcript(payload)

    mine_data = [ln for ln in mine if ln.startswith(MARK_DATA)]
    theirs_data = [ln for ln in theirs if ln.startswith(MARK_DATA)]
    check("[[CAP-BEGIN]] is byte-identical to the reference producer's",
          mine[0] == theirs[0], "%r vs %r" % (mine[0], theirs[0]))
    check("line count agrees with the reference producer",
          len(mine_data) == len(theirs_data),
          "%d vs %d" % (len(mine_data), len(theirs_data)))
    first_bad = next((i for i in range(min(len(mine_data), len(theirs_data)))
                      if mine_data[i] != theirs_data[i]), None)
    check("every [[CAP-D]] line is byte-identical to the reference producer's",
          first_bad is None,
          "" if first_bad is None else
          "line %d:\n      P2  %s\n      ref %s"
          % (first_bad, mine_data[first_bad], theirs_data[first_bad]))
    check("[[CAP-END]] is byte-identical to the reference producer's",
          mine[-1] == theirs[-1], "%r vs %r" % (mine[-1], theirs[-1]))


def limb_line_geometry(payload):
    mine = [ln for ln in p2_transcript(payload) if ln.startswith(MARK_DATA)]
    full = mine[0].split()
    check("a full line carries 96 raw bytes as 128 base64 characters",
          len(full[2]) == 128 and CAP_LINE_BYTES == 96,
          "%d chars for %d bytes" % (len(full[2]), CAP_LINE_BYTES))
    check("the sequence is 6 hex digits and the line CRC is 4",
          len(full[1]) == CAP_SEQ_DIGITS == 6 and len(full[3]) == CAP_CRC16_DIGITS == 4)
    check("'=' padding appears on the FINAL line only",
          all("=" not in ln.split()[2] for ln in mine[:-1]),
          "a non-final line carries padding")
    check("the payload alphabet can never collide with the '[[' markers",
          set(B64_ALPHA) | {"="} <= set(
              "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="),
          "the alphabet in the .spin2 is not the standard one")
    seqs = [int(ln.split()[1], 16) for ln in mine]
    check("sequence numbers ascend from 0 with no gaps",
          seqs == list(range(len(seqs))))


def limb_header_grammar(payload):
    fields = {}
    for line in p2_transcript(payload):
        match = cap.RE_HDR.search(line)
        if match:
            fields.update(cap.parse_header_line(match.group("kv")))
    required = ["capver", "capseq", "chanmap", "sysclk", "base", "samples", "hp", "spihz",
                "arm", "sector", "psn", "driver", "gates", "fixture", "endptr", "stage",
                "guard", "depthshort", "chanbase", "width", "mode", "xfrq", "armdelay",
                "csarm", "chunkmax", "cellgap", "fixhead"]
    missing = [key for key in required if key not in fields]
    check("the header carries every field only the P2 can know", not missing,
          "missing: %s" % missing)
    check("capver is the grammar version the extractor accepts",
          fields.get("capver") == str(cap.CAP_GRAMMAR_VERSION),
          "header says %r, extractor wants %r"
          % (fields.get("capver"), cap.CAP_GRAMMAR_VERSION))
    check("every gate verdict is present in the header",
          all("G%d:" % n in fields.get("gates", "") for n in range(1, 10)),
          "gates=%r" % fields.get("gates"))
    check("no header value carries whitespace (it would become a second field)",
          all(" " not in val for val in fields.values()))
    check("fixhead names the head of the exported buffer",
          fields.get("fixhead", "").lower()
          == payload[:CAP_HEAD_BYTES].hex(),
          "header %r vs payload %r"
          % (fields.get("fixhead"), payload[:CAP_HEAD_BYTES].hex()))


def limb_end_to_end(payload, prefix):
    """The whole path: emitter -> transcript -> extractor -> .cap on disk."""
    tmp = tempfile.mkdtemp(prefix="certcap-")
    try:
        path = os.path.join(tmp, "run.log")
        with open(path, "w") as handle:
            handle.write("\n".join(p2_transcript(payload, prefix=prefix)) + "\n")
        written, failures = cap.extract(path, tmp, ROOT, verbose=False)
        check("the extractor accepts the emitter's transcript" + (" (harness prefix)" if prefix else ""),
              len(written) == 1 and not failures, "failures: %s" % failures)
        if not written:
            return
        with open(written[0], "rb") as handle:
            blob = handle.read()
        head, body = blob.split(b"\n\n", 1)
        check("the written .cap is byte-identical to the fill rule" + (" (harness prefix)" if prefix else ""),
              body == payload,
              "%d bytes written, %d expected" % (len(body), len(payload)))
        check("the verified digest is recorded INSIDE the .cap" + (" (harness prefix)" if prefix else ""),
              ("verified_crc32=%08X" % (binascii.crc32(payload) & 0xFFFFFFFF)).encode()
              in head)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def limb_negative(payload):
    """A dropped line must be refused, naming the right sequence number."""
    tmp = tempfile.mkdtemp(prefix="certcap-")
    try:
        lines = p2_transcript(payload)
        data_at = [i for i, ln in enumerate(lines) if ln.startswith(MARK_DATA)]
        del lines[data_at[2]]
        path = os.path.join(tmp, "run.log")
        with open(path, "w") as handle:
            handle.write("\n".join(lines) + "\n")
        written, failures = cap.extract(path, tmp, ROOT, verbose=False)
        check("a line dropped from the emitter's own transcript is REFUSED, naming its seq",
              not written and failures and "000003" in failures[0],
              "written=%d failures=%s" % (len(written), failures))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def b64_selftest_would_pass(alpha):
    """Mirrors b64OneCase()/capB64SelfTest(): encode "M"/"Ma"/"Man" through the GIVEN
    alphabet -- not necessarily the real one -- and compare against the published RFC 4648
    vectors TQ==/TWE=/TWFu, which are independent constants and never derived from alpha.
    Returns True only if all three match, exactly the "ok" capB64SelfTest() ORs into
    exportCapture()'s refusal gate alongside capCrcSelfTest().
    """
    def enc(chunk):
        out = []
        idx = 0
        while idx < len(chunk):
            left = len(chunk) - idx
            trio = chunk[idx] << 16
            if left > 1:
                trio |= chunk[idx + 1] << 8
            if left > 2:
                trio |= chunk[idx + 2]
            out.append(alpha[(trio >> 18) & 0x3F])
            out.append(alpha[(trio >> 12) & 0x3F])
            out.append(alpha[(trio >> 6) & 0x3F] if left > 1 else "=")
            out.append(alpha[trio & 0x3F] if left > 2 else "=")
            idx += 3
        return "".join(out)

    vector = b"Man"
    want = {1: "TQ==", 2: "TWE=", 3: "TWFu"}
    return all(enc(vector[:n]) == want[n] for n in (1, 2, 3))


def limb_alphabet_is_the_shipping_one():
    """⛔ THE CERTIFIER MUST NOT BE STEERABLE BY THE SOURCE IT INSPECTS.

    Everything below rests on B64_ALPHA being the alphabet the DEFAULT build ships.
    A negative-limb flag adds a second definition on purpose, so this asserts the one
    that was parsed is the standard RFC 4648 table -- by value, not by trusting that
    the stripper above caught the branch.
    """
    check("the parsed alphabet is the standard RFC 4648 table, not a negative limb's",
          B64_ALPHA == ("ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                        "abcdefghijklmnopqrstuvwxyz0123456789+/"),
          "parsed %r -- a corrupted-alphabet branch has steered the certifier" % B64_ALPHA)


def limb_b64_selftest():
    """The MANDATORY NEGATIVE LIMB for capB64SelfTest(): a self-test shown only healthy
    input has not been tested. This corrupts ONE entry of the alphabet this file already
    parsed out of SD_bus_capture.spin2 -- an IN-MEMORY string, never the repo file -- and
    confirms the comparison b64OneCase() performs would FAIL, which is what makes
    exportCapture()'s refusal gate fire. It also confirms the real, uncorrupted alphabet
    passes, so both limbs are measured and not just the one that always says yes.

    *** THE CORRUPTED INDEX MUST BE ONE THE TEST VECTORS ACTUALLY EXERCISE. *** Index 0
    ('A') is silently unreachable by "TQ==%TWE=%TWFu" -- corrupting it produces a
    self-test that still reports PASS, which would make this negative limb worthless
    without ever failing loudly. Indices 4, 5, 16, 19, 22 and 46 are the ones the three
    vectors actually touch; this corrupts index 19 ('T').

    *** NOT HARDWARE-VERIFIED. *** This proves the DESIGN refuses -- the same comparison
    b64OneCase() performs, computed in Python against the alphabet parsed from the .spin2
    source. It does not execute Spin2 and does not prove capB64SelfTest() refuses on P2
    silicon; this file's own module docstring says why that limb is owed to the bench.
    """
    check("base64 self-test PASSES against the real, uncorrupted capB64Alpha",
          b64_selftest_would_pass(B64_ALPHA),
          "computed vectors did not match TQ==/TWE=/TWFu against %r" % B64_ALPHA)

    corrupted = list(B64_ALPHA)
    corrupted[19] = B64_ALPHA[20]              # 'T' -> 'U': collides with an entry the
    corrupted = "".join(corrupted)             # vectors actually exercise (index 19)
    check("base64 self-test FAILS against a corrupted capB64Alpha (negative limb)",
          not b64_selftest_would_pass(corrupted),
          "a corrupted alphabet still reproduced TQ==/TWE=/TWFu -- capB64SelfTest() cannot "
          "see this fault class and would wrongly sign the export")


def limb_source_invariants():
    """Facts about the .spin2 that this model depends on, checked mechanically."""
    check("the emitter has exactly ONE debug() call site",
          len(re.findall(r"(?m)^\s*debug\(zstr_\(@capLine\)\)\s*$", SRC)) == 1,
          "found %d" % len(re.findall(r"(?m)^\s*debug\(zstr_\(@capLine\)\)\s*$", SRC)))
    export = SRC[SRC.index("PRI declareExportArm("):SRC.index("PRI certFill(")]
    others = re.findall(r"(?m)^\s*debug\(", export)
    check("no other debug() appears anywhere in the export path",
          len(others) == 1, "found %d debug( call sites in the export region" % len(others))
    check("the export refuses when its checksum or base64 self-test misses",
          re.search(
              r"if \(not capCrcSelfTest\(\)\) or \(not capB64SelfTest\(\)\)\s*\n\s*"
              r"capPutStr\(@capRefuse\)",
              SRC)
          is not None)
    check("the base64 self-test measures the REAL emit path, not a reimplementation",
          re.search(r"PRI b64OneCase\(nSrc, pWant, pLabel\).*?capPutB64\(@b64CheckVector, nSrc\)",
                     SRC, re.DOTALL) is not None)
    check("no literal '$' precedes a uhex_/shex_ formatter anywhere in the file",
          not re.search(r"\$\s*\"?\s*,?\s*(u|s)hex_", SRC)
          and not re.search(r'\$",\s*\.\.\.', SRC))
    check("the file is ASCII apart from box-drawing",
          all(ord(chunk) < 128 or 0x2500 <= ord(chunk) <= 0x259F for chunk in SRC))
    # capPutDec() is UNSIGNED. Spin2's TRUE is -1, so a comparison handed straight to a
    # decimal field stamps 4294967295 into a header nobody would think to re-read.
    # *** THE DEFECT THIS CATCHES WAS REAL. *** certPlan is over 600 characters and the line
    # buffer was 320, so capPutChar() stopped at the wall and the certification limb's own
    # explanation ended mid-sentence -- with nothing but capLineOver to say so.
    lengths = spin_dat_lengths(SRC)
    cap_line_max = spin_con(SRC, "CAP_LINE_MAX")
    reached = set(re.findall(r"capPutStr\(@(\w+)\)", SRC))
    reached |= set(re.findall(r"capFieldStr\(@\w+,\s*@(\w+)\)", SRC))
    oversize = sorted((name, lengths[name]) for name in reached
                      if name in lengths and lengths[name] >= cap_line_max)
    check("every string reaching capPutStr() fits inside CAP_LINE_MAX",
          not oversize and len(reached) > 20,
          "buffer is %d; oversize: %s (%d strings resolved)"
          % (cap_line_max, oversize, len(reached)))
    check("CAP_LINE_MAX clears a full data line with room to spare",
          cap_line_max > len(MARK_DATA) + CAP_SEQ_DIGITS + 1 + 128 + 1 + CAP_CRC16_DIGITS)

    truthy = re.findall(r"(?m)^\s*capField\(@\w+,[^)]*(?:<>|==|<=|>=)", SRC)
    check("no unsigned header field is handed a Spin2 truth value", not truthy,
          "found: %s" % truthy)


def main():
    payload = cert_fill(CAP_BUF_BYTES)

    limb_source_invariants()
    limb_check_vectors()
    limb_against_independent_implementations()
    limb_fill_rule_is_the_host_fixture()
    limb_framing_matches_reference_producer(payload)
    limb_line_geometry(payload)
    limb_header_grammar(payload)
    limb_end_to_end(payload, "")
    limb_end_to_end(payload, "[2026-08-28T14:21:35.084] Cog0  ")
    limb_negative(payload)
    limb_alphabet_is_the_shipping_one()
    limb_b64_selftest()

    # A short final line is the case the full buffer happens to exercise -- 229_376 is
    # 2_389 full lines plus 32 bytes -- but say so rather than leave it to arithmetic.
    tail = len(payload) % CAP_LINE_BYTES
    check("the full buffer exercises a SHORT final line", tail != 0,
          "229_376 divides evenly by %d, so padding is never exercised" % CAP_LINE_BYTES)

    for name in PASSED:
        print("  PASS  %s" % name)
    for name, why in FAILED:
        print("  FAIL  %s%s" % (name, ("\n        " + why) if why else ""))
    print("\n%d passed, %d failed  (%d lines, %d bytes exported)"
          % (len(PASSED), len(FAILED),
             (len(payload) + CAP_LINE_BYTES - 1) // CAP_LINE_BYTES, len(payload)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
