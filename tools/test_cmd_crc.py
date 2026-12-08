#!/usr/bin/env python3
"""Cross-check the driver's command CRC-7 against the decoder's, with no card.

WHAT THIS IS FOR. A driver that sends CRC_CMD8 = $87 -- the correct byte for CMD8
with argument $1AA and for nothing else -- as the CRC byte of every command except
CMD0 is legal while CRC checking is off, and no card ever complains, so nothing else
in the tree can see it. cap_decode.py verifies CRC-7 independently and would report
every real capture as crc7_ok=False. This module makes that a standing check.

THE TWO IMPLEMENTATIONS. cap_synth.crc7_command() is a byte-at-a-time CRC-7
written in Python against the SD spec and pinned by test_cap_synth.py to six
published frame bytes. The driver's calcCommandCRC() is a 40-step bit loop
written in PASM2. They were written independently, from the spec, in different
languages. Agreement between them over every command the driver can issue is
real verification; agreement of either with itself is not.

HOW THE DRIVER SIDE IS OBTAINED, and its one honest limit. This module does not
re-type the driver's algorithm. It EXTRACTS the ORG..END block from
src/micro_sd_fat32_fs.spin2 and executes it in a small PASM2 interpreter that
implements exactly the nine instructions the block uses, with the operand and
flag semantics the P2 documentation states. So an edit to the shipped
instructions is exercised here.

    What this DOES cover: the instruction sequence, the operands, the
    conditionals, the loop count, the polynomial, the frame layout, and the
    stop bit.

    What it does NOT cover: that pnut-ts encodes those mnemonics as documented,
    and that P2 silicon executes them as documented. Nothing in a container can
    cover that. sd.debugCalcCommandCRC() exists so the regression suite pins the
    same vectors on hardware; that is the limb this one cannot reach.

Run:  python3 tools/test_cmd_crc.py
"""

import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cap_synth as synth  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRIVER = os.path.join(ROOT, "src", "micro_sd_fat32_fs.spin2")

MASK32 = 0xFFFFFFFF

PASSED = []
FAILED = []


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
    else:
        FAILED.append((name, detail))


# ---------------------------------------------------------------------------
# Reading the driver source
# ---------------------------------------------------------------------------

def driver_source():
    with open(DRIVER, encoding="utf-8") as handle:
        return handle.read()


def spin_number(text):
    """Evaluate a Spin2 integer literal: $hex, %bin, or decimal, with _ allowed."""
    text = text.strip().replace("_", "")
    if text.startswith("$"):
        return int(text[1:], 16)
    if text.startswith("%%"):
        return int(text[2:], 4)
    if text.startswith("%"):
        return int(text[1:], 2)
    return int(text, 10)


def strip_comments(source):
    """Drop Spin2 line comments so identifier searches see code only."""
    out = []
    for line in source.splitlines():
        text = line.split("'", 1)[0]
        out.append(text)
    return "\n".join(out)


def con_symbols(source):
    """Collect simple `NAME = literal` CON entries the PASM block may reference."""
    out = {}
    for line in source.splitlines():
        body = line.split("'", 1)[0]
        match = re.match(r"\s{2,}([A-Za-z_]\w*)\s*=\s*([$%\w]+)\s*$", body)
        if match:
            try:
                out[match.group(1)] = spin_number(match.group(2))
            except ValueError:
                pass
    return out


def command_opcodes(source):
    """The driver's own CMDnn / ACMDnn opcode constants."""
    out = {}
    for name, value in con_symbols(source).items():
        if re.fullmatch(r"A?CMD\d+", name):
            out[name] = value
    return out


def extract_org_block(source, method):
    """Return the lines between ORG and END inside the named method."""
    lines = source.splitlines()
    start = None
    for idx, line in enumerate(lines):
        if line.startswith("PRI " + method) or line.startswith("PUB " + method):
            start = idx
            break
    if start is None:
        return None, None
    setup = []
    body = None
    for line in lines[start + 1:]:
        stripped = line.strip()
        if stripped == "ORG":
            body = []
            continue
        if body is None:
            if stripped and not stripped.startswith("'"):
                setup.append(stripped)
            continue
        if stripped == "END":
            return setup, body
        body.append(line)
    return setup, None


# ---------------------------------------------------------------------------
# A PASM2 interpreter covering exactly the instructions calcCommandCRC uses
# ---------------------------------------------------------------------------

class PasmError(Exception):
    pass


def parse_pasm(lines, symbols):
    """Parse the ORG block into (label, cond, mnemonic, operands, effects)."""
    program = []
    labels = {}
    for raw in lines:
        text = raw.split("'", 1)[0].rstrip()
        if not text.strip():
            continue
        label = None
        if text.startswith(".") or (text[:1] not in (" ", "\t")):
            label = text.split()[0]
            text = text[len(label):]
        tokens = text.split()
        if not tokens:
            if label:
                labels[label] = len(program)
            continue
        cond = None
        if tokens[0].lower().startswith("if_"):
            cond = tokens.pop(0).lower()
        mnemonic = tokens.pop(0).upper()
        effects = []
        while tokens and tokens[-1].lower() in ("wc", "wz", "wcz"):
            effects.append(tokens.pop().lower())
        operands = [item.strip() for item in " ".join(tokens).split(",") if item.strip()]
        if label:
            labels[label] = len(program)
        program.append((cond, mnemonic, operands, effects))
    return program, labels


def operand_value(text, regs, symbols, labels):
    if text.startswith("#"):
        text = text[1:]
        if text in labels:
            return labels[text]
        if text in symbols:
            return symbols[text]
        return spin_number(text)
    if text in regs:
        return regs[text]
    raise PasmError("unknown operand %r" % text)


def run_pasm(program, labels, symbols, regs):
    """Execute the block. regs is mutated; returns it."""
    carry = 0
    pc = 0
    steps = 0
    while pc < len(program):
        steps += 1
        if steps > 2000:
            raise PasmError("interpreter step limit -- the block did not terminate")
        cond, mnemonic, operands, effects = program[pc]
        pc += 1
        if cond == "if_c" and not carry:
            continue
        if cond == "if_nc" and carry:
            continue
        if cond not in (None, "if_c", "if_nc"):
            raise PasmError("unsupported condition %r" % cond)
        dest = operands[0]
        if dest not in regs:
            raise PasmError("write to unknown register %r" % dest)
        src = operand_value(operands[1], regs, symbols, labels) if len(operands) > 1 else 0
        value = regs[dest]

        if mnemonic == "MOV":
            regs[dest] = src & MASK32
        elif mnemonic == "OR":
            regs[dest] = (value | src) & MASK32
        elif mnemonic == "XOR":
            regs[dest] = (value ^ src) & MASK32
        elif mnemonic == "SHL":
            shift = src & 31
            out = (value >> (32 - shift)) & 1 if shift else (value >> 31) & 1
            regs[dest] = (value << shift) & MASK32
            if "wc" in effects or "wcz" in effects:
                carry = out
        elif mnemonic == "RCL":
            shift = src & 31
            out = (value >> (32 - shift)) & 1 if shift else (value >> 31) & 1
            fill = (1 << shift) - 1 if carry else 0
            regs[dest] = ((value << shift) | fill) & MASK32
            if "wc" in effects or "wcz" in effects:
                carry = out
        elif mnemonic == "ZEROX":
            regs[dest] = value & ((1 << ((src & 31) + 1)) - 1)
            if "wc" in effects or "wcz" in effects:
                carry = (regs[dest] >> 31) & 1
        elif mnemonic == "TESTB":
            bit = (value >> (src & 31)) & 1
            if "wc" in effects or "wcz" in effects:
                carry = bit
        elif mnemonic == "DJNZ":
            regs[dest] = (value - 1) & MASK32
            if regs[dest] != 0:
                pc = src
        else:
            raise PasmError("unsupported mnemonic %r" % mnemonic)
    return regs


def make_driver_crc(source):
    """Return a callable (op, arg) -> wire byte, driven by the shipped PASM."""
    setup, body = extract_org_block(source, "calcCommandCRC")
    if body is None:
        raise PasmError("calcCommandCRC has no ORG..END block")
    symbols = con_symbols(source)
    program, labels = parse_pasm(body, symbols)

    # The two Spin2 lines above ORG are the frame layout, so they are pinned by
    # text rather than re-implemented silently: change the layout and this fails.
    expect_setup = ["frame_hi := $40 | op", "frame_lo := arg"]
    if setup != expect_setup:
        raise PasmError("frame setup changed: %r" % (setup,))

    def crc(op, arg):
        regs = {"frame_hi": (0x40 | op) & MASK32, "frame_lo": arg & MASK32,
                "crc_acc": 0, "bit_ctr": 0, "crcByte": 0, "op": op, "arg": arg}
        run_pasm(program, labels, symbols, regs)
        return regs["crcByte"]

    return crc, program, symbols


# ---------------------------------------------------------------------------
# What the decoder says the byte should be
# ---------------------------------------------------------------------------

def reference_crc(op, arg):
    frame = bytes([0x40 | op,
                   (arg >> 24) & 0xFF, (arg >> 16) & 0xFF,
                   (arg >> 8) & 0xFF, arg & 0xFF])
    return (synth.crc7_command(frame) << 1) | 1


# ---------------------------------------------------------------------------
# Every command frame the driver can put on the wire
# ---------------------------------------------------------------------------

CALL_PATTERNS = [
    # (regex, opcode group, argument group, what emits the frame)
    (re.compile(r"(?<![A-Za-z_])cmd\(\s*(A?CMD\d+)\s*,\s*([^)]*)\)"), 1, 2, "cmd()"),
    (re.compile(r"calcCommandCRC\(\s*(A?CMD\d+)\s*,\s*([^)]*)\)"), 1, 2, "hand-built frame"),
    (re.compile(r"fetchDataRegister\(\s*(A?CMD\d+)\s*,\s*([^,]*),"), 1, 2, "fetchDataRegister()"),
    (re.compile(r"fetchAppRegister\(\s*(A?CMD\d+)\s*,\s*([^,]*),"), 1, 2, "fetchAppRegister()"),
    # readR3R7() carries the CMD8/CMD58 collapse guard. It is not a
    # frame builder of its own -- it calls cmd(op, arg) with a VARIABLE opcode and
    # so gets its CRC from calcCommandCRC() like everything else -- but it is the
    # only place CMD8 and CMD58 are now named. Without this pattern the inventory
    # loses both, and the roster below is the only thing that notices.
    (re.compile(r"(?<![A-Za-z_])readR3R7\(\s*(A?CMD\d+)\s*,\s*([^)]*)\)"), 1, 2, "readR3R7()"),
    # CMD12 and CMD13 are hand-built frames whose CRC byte is a named constant,
    # CMD12_CRC and CMD13_CRC. Their argument is 0, sent by the sp_transfer_32(0)
    # on the line before, so the pattern has no argument group; main() pins that
    # three-transfer shape.
    (re.compile(r"(?<![A-Za-z_])sp_transfer_8\(\s*(A?CMD\d+)_CRC\s*\)"), 1, None, "constant-CRC frame"),
]


def literal_argument(text, symbols):
    """Return the argument's value if it is a compile-time constant, else None."""
    text = text.strip()
    if not text:
        return None
    if text in symbols:
        return symbols[text] & MASK32
    try:
        return spin_number(text) & MASK32
    except ValueError:
        return None


def command_inventory(source):
    """Every (opcode name, opcode, argument text, argument value, site) pair."""
    symbols = con_symbols(source)
    opcodes = command_opcodes(source)
    out = []
    for line in source.splitlines():
        body = line.split("'", 1)[0]
        if body.lstrip().startswith("'"):
            continue
        for pattern, op_group, arg_group, site in CALL_PATTERNS:
            for match in pattern.finditer(body):
                name = match.group(op_group)
                if name not in opcodes:
                    continue
                arg_text = match.group(arg_group) if arg_group else "0"
                out.append((name, opcodes[name], arg_text.strip(),
                            literal_argument(arg_text, symbols), site))
    return out


# ---------------------------------------------------------------------------

def main():
    source = driver_source()
    opcodes = command_opcodes(source)

    # --- the algorithm, two implementations, exhaustive over opcode ---------
    try:
        driver_crc, program, symbols = make_driver_crc(source)
        check("calcCommandCRC's ORG block extracts and parses", True)
    except PasmError as exc:
        check("calcCommandCRC's ORG block extracts and parses", False, str(exc))
        for name in PASSED:
            print("  PASS  %s" % name)
        for name, why in FAILED:
            print("  FAIL  %s -- %s" % (name, why))
        print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
        return 1

    check("the polynomial the block folds with is x^7+x^3+1",
          symbols.get("CRC7_POLY_MSB") == 0x09,
          "CRC7_POLY_MSB=%r" % symbols.get("CRC7_POLY_MSB"))
    check("the block walks all 40 frame bits",
          symbols.get("CRC7_FRAME_BITS") == 40,
          "CRC7_FRAME_BITS=%r" % symbols.get("CRC7_FRAME_BITS"))

    rng = random.Random(20260829)
    args = [0, 1, 2, 0x1AA, 512, 0x200, 0xFFFFFFFF, 0x80000000, 0x40000000,
            0x7FFFFFFF, 0xAAAAAAAA, 0x55555555]
    args += [rng.getrandbits(32) for _ in range(120)]
    args += [rng.getrandbits(24) for _ in range(40)]

    bad = []
    for op in range(64):
        for arg in args:
            got = driver_crc(op, arg)
            want = reference_crc(op, arg)
            if got != want:
                bad.append((op, arg, got, want))
    check("the shipped PASM agrees with the decoder over 64 opcodes x %d arguments"
          % len(args), not bad,
          "first of %d: CMD%d arg %08X gave %02X, decoder says %02X"
          % ((len(bad),) + bad[0]) if bad else "")

    # --- the block's own output shape --------------------------------------
    check("every byte the block produces carries the frame end bit",
          all(driver_crc(op, arg) & 1 for op in range(64) for arg in args[:12]))
    check("every byte the block produces fits in eight bits",
          all(driver_crc(op, arg) <= 0xFF for op in range(64) for arg in args[:12]))

    # --- the published vectors, straight through the driver's own PASM -----
    # Five are the constants the driver used to store; the sixth, ACMD51, is the
    # one it stored WRONG. None of these six values originates in this file.
    published = [("CMD0", 0, 0, 0x95), ("CMD8", 8, 0x1AA, 0x87),
                 ("CMD9", 9, 0, 0xAF), ("CMD10", 10, 0, 0x1B),
                 ("CMD12", 12, 0, 0x61), ("CMD55", 55, 0, 0x65),
                 ("ACMD51", 51, 0, 0xC7)]
    for label, op, arg, want in published:
        check("the driver computes the published %s byte" % label,
              driver_crc(op, arg) == want,
              "got %02X, want %02X" % (driver_crc(op, arg), want))

    # --- the NEGATIVE limb: the old byte must be wrong wherever it was used --
    # A check that only ever sees agreement cannot tell a working comparison
    # from an inverted one. $87 was sent for every command but CMD0; it is
    # correct for exactly one frame in the driver's whole repertoire.
    wrong_for_87 = [name for name, op, arg, value, _ in command_inventory(source)
                    if value is not None and reference_crc(op, value) != 0x87]
    check("$87 is the wrong byte for every fixed-argument command but CMD8",
          len(wrong_for_87) >= 8 and "CMD8" not in wrong_for_87,
          "wrong for %s" % sorted(set(wrong_for_87)))
    check("$55 -- the byte the driver stored for ACMD51 -- belongs to CMD17/0",
          reference_crc(17, 0) == 0x55 and reference_crc(51, 0) != 0x55)
    check("$FF -- the byte the register path used to send -- is no issued frame's",
          all(reference_crc(op, value) != 0xFF
              for _, op, _, value, _ in command_inventory(source)
              if value is not None))

    # --- every frame builder in the driver, and nothing left holding a literal
    inventory = command_inventory(source)
    check("the command inventory found every frame builder",
          len(inventory) >= 20, "found %d sites" % len(inventory))

    issued = sorted({name for name, _, _, _, _ in inventory})
    expected_issued = ["ACMD41", "ACMD51", "CMD0", "CMD10", "CMD12", "CMD13",
                       "CMD16", "CMD17", "CMD18", "CMD23", "CMD24", "CMD25",
                       "CMD32", "CMD33", "CMD38", "CMD55", "CMD58", "CMD59",
                       "CMD6", "CMD8", "CMD9"]
    check("every command the driver issues is accounted for",
          issued == sorted(expected_issued),
          "issued %s" % issued)

    # The roster above is by NAME: a readR3R7() call the inventory stopped
    # seeing would leave it unchanged whenever another site names the same
    # command. This check is by SITE: initCard's two R3/R7 commands must be seen
    # at readR3R7() itself.
    via_r3r7 = sorted({name for name, _, _, _, site in inventory
                       if site == "readR3R7()"})
    check("initCard's CMD8 and CMD58 are seen at readR3R7()",
          via_r3r7 == ["CMD58", "CMD8"],
          "readR3R7() sites name %s" % via_r3r7)

    mismatched = []
    for name, op, arg_text, value, site in inventory:
        if value is None:
            continue
        if driver_crc(op, value) != reference_crc(op, value):
            mismatched.append((name, arg_text, site))
    check("every fixed-argument frame the driver issues matches the decoder",
          not mismatched, "%s" % mismatched)

    # CMD59 joins this list for a different reason from the rest. Its argument IS
    # fixed -- one bit, on or off -- but do_set_cmd_crc() picks between the two with
    # a runtime ternary, so the extractor cannot fold it to a literal. That costs
    # nothing: the loop below checks every variable-argument command against the
    # decoder across the whole argument sweep, which is stronger than one vector.
    variable = sorted({name for name, _, _, value, _ in inventory if value is None})
    check("the variable-argument commands are the ones a table could not cover",
          variable == ["ACMD41", "CMD17", "CMD18", "CMD23", "CMD24", "CMD25",
                       "CMD32", "CMD33", "CMD59", "CMD6"],
          "variable: %s" % variable)

    for name in variable:
        op = opcodes[name]
        agree = all(driver_crc(op, arg) == reference_crc(op, arg) for arg in args)
        check("%s agrees with the decoder across every argument tried" % name, agree)

    # --- the drift guard ---------------------------------------------------
    check("no per-command CRC literal table has come back",
          not re.search(r"^\s+CRC_A?CMD\d+\s*=", source, re.M),
          "a CRC_CMDnn constant is defined again")
    check("nothing references a stored per-command CRC any more",
          not re.search(r"(?<![A-Za-z_])CRC_(A?CMD\d+|NONE)(?![A-Za-z_])",
                        strip_comments(source)),
          "a CRC_CMDnn / CRC_NONE reference survives in code")
    # The driver shifts a computed command CRC byte out in exactly two places. Each
    # is named here, so adding a third without routing it through calcCommandCRC
    # fails this rather than passing unnoticed. The two frames that send a constant
    # byte instead, CMD12 and CMD13, are checked on their own below.
    #
    # THE FIRST ONE'S SHAPE MATTERS. The general
    # frame builder TAKES the byte instead of computing it, because
    # probeCommandCrc() has to send a frame whose CRC is wrong on purpose to find
    # out whether the card checks. cmd() is the wrapper that supplies the correct
    # byte for every other caller, and it is checked on its own below -- so the
    # property this file guards is unchanged: there is one place a command frame is
    # assembled, and the byte it carries comes from calcCommandCRC.
    frame_builders = [
        "sp_transfer_8(crc_byte)",
        "sp_transfer_8(calcCommandCRC(cmd_num, arg))"]
    for builder in frame_builders:
        check("frame builder shifts out a routed CRC: %s" % builder.split("(")[0],
              builder in source, builder)
    calls = sorted(line.strip() for line in strip_comments(source).splitlines()
                   if re.search(r"(?<![A-Za-z_])calcCommandCRC\(", line)
                   and not line.startswith("PRI "))
    # Two lines read "crcByte := calcCommandCRC(op, arg)": debugCalcCRC(), and the instrument
    # tier's debugRawFrame() worker (do_debug_raw_frame), whose default byte is the frame's
    # own CRC and whose caller-chosen byte, like probeCommandCrc()'s, is wrong on purpose.
    expected_calls = sorted([
        "crcByte := calcCommandCRC(op, arg)",
        "crcByte := calcCommandCRC(op, arg)",
        "response := cmdWithCRC(op, parm, calcCommandCRC(op, parm))",
        "resp := cmdWithCRC(CMD16, SECTOR_SIZE, calcCommandCRC(CMD16, SECTOR_SIZE) ^ CRC7_ONE_BIT_ERROR)",
        "sp_transfer_8(calcCommandCRC(cmd_num, arg))"])
    check("exactly the known call sites compute a command CRC",
          calls == expected_calls, "found %d calls: %s" % (len(calls), calls))

    # --- the two constant CRC bytes: CMD12_CRC and CMD13_CRC ----------------
    # CMD12 and CMD13 are each sent with argument 0 by one hand-built frame on the
    # per-transfer path, and that frame sends a constant CRC byte rather than
    # calling calcCommandCRC. A constant is the seam the CON block's comment warns
    # of, so each is held to three things here: it is the decoder's byte for its
    # frame (the decoder pinned to $95 for CMD0 and $87 for CMD8 by the published
    # vectors above), it is the byte the shipped PASM computes for the same frame,
    # and it is sent only as the last transfer of its own command's frame, so no
    # builder can send the wrong command's constant.
    const_crcs = {}
    for line in source.splitlines():
        body = line.split("'", 1)[0]
        match = re.match(r"\s+(A?CMD\d+)_CRC\s*=\s*([$%\w]+)\s*$", body)
        if match:
            const_crcs[match.group(1)] = spin_number(match.group(2))
    check("the constant command CRC bytes are CMD12's and CMD13's, and no others",
          sorted(const_crcs) == ["CMD12", "CMD13"], "found %s" % sorted(const_crcs))
    for name, value in sorted(const_crcs.items()):
        op = opcodes.get(name)
        want = reference_crc(op, 0) if op is not None else None
        check("%s_CRC is the decoder's byte for %s with argument 0" % (name, name),
              want is not None and value == want,
              "%s_CRC=%02X, decoder says %s" % (name, value,
                                                "%02X" % want if want is not None else "no opcode"))
        got = driver_crc(op, 0) if op is not None else None
        check("%s_CRC is the byte the shipped PASM computes for that frame" % name,
              got is not None and value == got,
              "%s_CRC=%02X, calcCommandCRC gives %s" % (name, value,
                                                       "%02X" % got if got is not None else "no opcode"))
    code_lines = [l.strip() for l in strip_comments(source).splitlines() if l.strip()]
    const_uses = 0
    off_shape = []
    for idx, line in enumerate(code_lines):
        match = re.search(r"(?<![A-Za-z_])(A?CMD\d+)_CRC(?![A-Za-z0-9_])", line)
        if not match or re.match(r"A?CMD\d+_CRC\s*=", line):
            continue
        const_uses += 1
        name = match.group(1)
        # The command byte goes out either bare or through frameStart(op), the frame sender that
        # counts the frame and sends $40 | op (held to that just below).
        if not (line.endswith("sp_transfer_8(%s_CRC)" % name) and idx >= 2
                and code_lines[idx - 1].endswith("sp_transfer_32(0)")
                and (code_lines[idx - 2].endswith("sp_transfer_8($40 | %s)" % name)
                     or code_lines[idx - 2].endswith("frameStart(%s)" % name))):
            off_shape.append(line)
    check("each constant CRC byte is sent only as the last transfer of its own "
          "command's frame: $40 | op (bare or through frameStart(op)), sp_transfer_32(0), "
          "then the constant",
          const_uses >= 4 and not off_shape,
          "%d uses; off the frame shape: %s" % (const_uses, off_shape))
    frame_start = re.search(r"^PRI frameStart\(op\)[^\n]*\n(.*?)(?=^(?:PRI|PUB|DAT|CON|VAR|OBJ)\b)",
                            strip_comments(source), re.M | re.S)
    check("frameStart(op) sends the command byte $40 | op as its last transfer",
          frame_start is not None
          and [l.strip() for l in frame_start.group(1).splitlines() if "sp_transfer" in l]
          == ["echoed := sp_transfer_8($40 | op)"],
          "frameStart body not found" if frame_start is None else "its transfers differ")
    check("cmd() supplies the CRC of the frame it is building",
          "response := cmdWithCRC(op, parm, calcCommandCRC(op, parm))" in source)
    check("there is exactly ONE general frame builder",
          len(re.findall(r"^PRI cmdWithCRC\(", source, re.M)) == 1 and
          strip_comments(source).count("sp_transfer_8(crc_byte)") == 1)
    crc_byte_sites = sorted(line.strip() for line in strip_comments(source).splitlines()
                            if re.search(r"(?<![A-Za-z_])crc_byte(?![A-Za-z0-9_])", line))
    # The INTENT is that crc_byte cannot leak: it is the frame builder's parameter
    # and the byte that goes on the wire, and nothing else. Pinning the builder's
    # whole signature also pinned its LOCALS, so adding `bForged` broke this check
    # without weakening anything it guards. Assert the two roles instead.
    check("crc_byte exists only as the one frame builder's parameter",
          len(crc_byte_sites) == 2
          and re.match(r"^PRI cmdWithCRC\(op, parm, crc_byte\)\s*:", crc_byte_sites[0])
          and re.fullmatch(r"(\w+\s*&?=\s*)?sp_transfer_8\(crc_byte\)", crc_byte_sites[1]),
          "crc_byte at: %s" % crc_byte_sites)
    check("the register path computes its own CRC rather than taking one",
          "PRI fetchDataRegisterOnce(cmd_num, arg, p_buf, byte_count)" in source and
          "sp_transfer_8(calcCommandCRC(cmd_num, arg))" in source)

    # --- the byte the capability probe sends WRONG ON PURPOSE ---------------
    # probeCommandCrc()'s negative limb is worth nothing if the byte it sends is
    # accidentally correct, and it measures the wrong thing if the corruption
    # lands on bit 0 -- that is the frame's end bit, so the card would be
    # rejecting a malformed command rather than a bad CRC, and R1 would say so
    # with the wrong bit.
    corrupt = symbols.get("CRC7_ONE_BIT_ERROR")
    probe_crc = driver_crc(16, 512)
    check("the probe's corruption mask flips exactly one bit, and not bit 0",
          corrupt is not None and bin(corrupt).count("1") == 1 and (corrupt & 1) == 0,
          "CRC7_ONE_BIT_ERROR=%r" % corrupt)
    check("the probe's control frame CRC-7 carries the end bit",
          (probe_crc & 1) == 1, "CMD16/512 -> %02X" % probe_crc)
    check("so the probe sends a correctly framed command with a wrong CRC",
          corrupt is not None and (probe_crc ^ corrupt) != probe_crc
          and ((probe_crc ^ corrupt) & 1) == 1,
          "correct %02X, sent %02X" % (probe_crc, probe_crc ^ (corrupt or 0)))
    # --- THE ARM A COLLAPSED DECISION WOULD HIDE ---------------------------
    # "The card took CMD59 and kept working" proves only that it TOLERATED the
    # command. If probeCommandCrc() ever folded that into "it enforces", no test
    # against a healthy card could tell -- a card that enforces never walks the
    # NO_ENFORCE arm. So the separation is asserted here, structurally, where it
    # costs no silicon: two distinct verdicts must exist, and the capability bit
    # must be reachable from ONE of them only.
    probe_body = []
    in_probe = False
    for line in strip_comments(source).splitlines():
        if line.startswith("PRI probeCommandCrc("):
            in_probe = True
            continue
        if in_probe and re.match(r"^(PRI|PUB) ", line):
            break
        if in_probe:
            probe_body.append(line.rstrip())
    check("the probe records ACCEPTED-BUT-NOT-ENFORCING as its own verdict",
          any(l.strip() == "cmd_crc_probe := CRCP_NO_ENFORCE" for l in probe_body)
          and any(l.strip() == "cmd_crc_probe := CRCP_ENFORCES" for l in probe_body),
          "verdicts set: %s" % sorted({l.strip() for l in probe_body
                                       if "cmd_crc_probe :=" in l}))
    grants = [i for i, l in enumerate(probe_body)
              if l.strip() == "card_warning_flags |= CC_CRC_SUPPORTED"]
    # Every non-comment mention of the bit, ACCOUNTED FOR BY ROLE. Arithmetic --
    # "total == grants + 2", the 2 being the CON definition and the capability mask --
    # would certify only the tree that was standing when it was typed: adding a
    # withdrawal arm makes the sum go wrong while every role in it is correct. Naming
    # the roles says what the check means, and an unaccounted site reports itself
    # instead of a number.
    bit_lines = [l.strip() for l in strip_comments(source).splitlines()
                 if re.search(r"(?<![A-Za-z_])CC_CRC_SUPPORTED(?![A-Za-z0-9_])", l)]
    by_role = {
        "definition":  [l for l in bit_lines if l.startswith("CC_CRC_SUPPORTED")],
        "mask":        [l for l in bit_lines if l.startswith("CC_CAPABILITY_MASK")],
        "grant":       [l for l in bit_lines if l == "card_warning_flags |= CC_CRC_SUPPORTED"],
        "withdrawal":  [l for l in bit_lines if l == "card_warning_flags &= !CC_CRC_SUPPORTED"],
        "reader":      [l for l in bit_lines if l.startswith("if (card_warning_flags & CC_CRC_SUPPORTED) AND NOT")],
    }
    accounted = [l for sites in by_role.values() for l in sites]
    unaccounted = [l for l in bit_lines if l not in accounted]
    check("the capability bit is granted in exactly one place",
          len(grants) == 1 and len(by_role["grant"]) == 1 and not unaccounted,
          "granted at %s; unaccounted sites: %s" % (grants, unaccounted))

    # THE BIT MUST BE WITHDRAWABLE, AND THIS ARM HAD NO CHECK AT ALL UNTIL NOW.
    # probeCommandCrc() step 5 can earn CRCP_ENFORCES at step 4 and then be refused
    # the use of it -- CW_NO_CMD_CRC makes setCommandCRCChecking() decline the card.
    # A capability bit that outlives the state it mirrors tells a caller the exact
    # opposite of what the driver will do, which is a user-affecting lie about a
    # card's CRC protection. Pin the withdrawal, and pin that it sits in the arm
    # that revokes rather than in one of the arms that never granted.
    withdrawals = [i for i, l in enumerate(probe_body)
                   if l.strip() == "card_warning_flags &= !CC_CRC_SUPPORTED"]
    # Anchor on the nearest verdict ABOVE the withdrawal, not on a line window --
    # strip_comments() leaves comment-only lines as blanks, and the driver explains
    # this arm at length, so a fixed lookback counts prose rather than code.
    verdict_above = next((l.strip() for l in reversed(probe_body[:withdrawals[0]])
                          if l.strip().startswith("cmd_crc_probe :=")), None) \
                    if withdrawals else None
    check("the capability bit is withdrawn when the restore step refuses it",
          len(withdrawals) == 1 and verdict_above == "cmd_crc_probe := CRCP_NO_RESTORE",
          "withdrawn at %s, nearest verdict above: %r" % (withdrawals, verdict_above))
    check("and only the ENFORCES arm grants it",
          len(grants) == 1
          and probe_body[grants[0] - 1].strip() == "cmd_crc_probe := CRCP_ENFORCES",
          "line above the grant: %r" % (probe_body[grants[0] - 1].strip()
                                        if grants else None))

    check("the hardware limb exists and calls the same routine",
          "PUB debugCalcCommandCRC(op, arg) : crcByte" in source and
          "crcByte := calcCommandCRC(op, arg)" in source)

    for name in PASSED:
        print("  PASS  %s" % name)
    for name, why in FAILED:
        print("  FAIL  %s -- %s" % (name, why))
    print("\n%d passed, %d failed" % (len(PASSED), len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
