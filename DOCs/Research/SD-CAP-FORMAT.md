# The `.cap` Capture Format

A `.cap` file is a bus capture taken by the four-wire SD instrument, carried off the Propeller 2
over its debug serial link, and written to disk by a host-side extractor that verifies it on the
way through. Every analysis this instrument supports reads `.cap` files and nothing else.

The format exists to make one guarantee: **a `.cap` file that opens is byte-identical to what the
P2 captured.** Analysis never has to ask whether its input survived the wire, because a file that
did not survive is never written.

## Applicability

You need this document if you are writing something that produces or consumes `.cap` files — an
extractor, a decoder, an analysis pass — or if you are rebuilding the instrument on your own
hardware. If you only want to run the instrument and read its output, the instrument guide covers
that and this does not.

## What travels, and what does not

The P2 dumps **raw samples**. It does not compress, reduce, or interpret them.

That is a deliberate choice against an obvious alternative. The sample stream is highly
compressible — transition encoding, which is run-length encoding by another name, reduces a typical
capture about fivefold — and the encoder is cheap in cycles. It is not cheap in code, and code on
the instrument is code that can silently corrupt a measurement. At the link's throughput the whole
raw buffer moves in under two seconds, so compression buys time that was never scarce and spends
correctness that is. Reduction happens on the host, where it is a tested function rather than an
instrument.

**Limitation:** this reasoning holds only while the transfer is fast relative to a bench operation.
If the debug link's per-line overhead turns out to dominate, the trade changes and compression comes
back into scope. Measure before assuming.

## The transfer envelope

Capture payload travels as marked lines inside the ordinary debug transcript. The transcript
remains a complete, readable log; the extractor copies out of it and never edits it.

```
[[CAP-BEGIN]]
[[CAP-H]] key=value key=value ...
[[CAP-H]] key=value key=value ...
[[CAP-D]] 000000 <128 base64 characters> A31F
[[CAP-D]] 000001 <128 base64 characters> 7C02
...
[[CAP-END]] lines=002390 bytes=00229376 crc32=8A1E44C9
```

**The markers cannot collide with payload.** Base64 spends only `A-Za-z0-9+/=`, so a line opening
with `[[` is unambiguously structure and never data. The extractor anchors on that token wherever it
appears in a line, which keeps it independent of whatever prefix the terminal harness adds.

A line carries **96 raw bytes as 128 base64 characters**. At the instrument's 224 KB eight-pin
buffer that is 2,390 lines and roughly 363 KB of transcript, against 224 KB of payload — about 1.6x,
of which base64 is 1.33x and framing is the rest.

### Data lines

`[[CAP-D]] <seq> <payload> <crc16>`

- `seq` — six hex digits, ascending from `000000` with no gaps. **This is what detects a lost line.**
  A checksum cannot; a line that never arrived has no checksum to fail.
- `payload` — 128 base64 characters, standard alphabet, `=` padding on the final line only.
- `crc16` — four hex digits. **CRC-16/CCITT-FALSE** (polynomial `0x1021`, initial value `0xFFFF`, no
  reflection, no final XOR) over the sequence number as four big-endian bytes followed by the 96
  decoded payload bytes. Binding the sequence into the checksum means a line that is intact but out
  of place still fails.

### Two fields the header must always carry

`capver` — the grammar version, starting at `1`. A reader that does not recognise the value refuses
the file rather than guessing. Its absence is the omission that costs most later: a format with no
version number can never be changed without silently breaking every reader of every file already
written.

`capseq` — which capture this is within its transcript, from `0`. **A single run may take several
captures**, a read and a write being the ordinary case, so the extractor writes one `.cap` per
`[[CAP-BEGIN]]`/`[[CAP-END]]` pair and names them by this index. A transcript containing an
unterminated block is a truncated run: the completed captures before it are written and the partial
one is not.

`chanmap` — which bit of each sample byte carries which signal, written out rather than implied by
the base pin. A capture whose channel assignment has to be inferred from a build symbol is a capture
whose meaning lives outside the file.

### The trailer

`[[CAP-END]] lines=<n> bytes=<n> crc32=<8 hex>`

**CRC-32/ISO-HDLC** (the zlib/PNG convention: polynomial `0xEDB88320` reflected, initial value
`0xFFFFFFFF`, final XOR `0xFFFFFFFF`) over the entire reassembled sample buffer, with the line and
byte counts.

### ⛔ THE FORMAT NAMES STANDARD ALGORITHMS, AND THAT IS A DELIBERATE CONSTRAINT ON THE PRODUCER

An earlier draft of this document specified the checksums as *"whatever the P2's hardware CRC engine
returns"*. **That was wrong, and this driver's own source is the proof.** Its SD CRC-16 reads:

```
crc := ((GETCRC(@data, $8408, 512) ^ CRC_BASE_512) REV 31) >> 16
```

`GETCRC`'s raw output is not a standard CRC. It needs an XOR against a base constant and a bit
reversal — and **`CRC_BASE_512` is the engine's output over 512 ZERO BYTES, so the compensation is
LENGTH-SPECIFIC.** A per-line checksum over 96 bytes would need its own constant, and the final short
line would need a third.

⛔ **AND THE LENGTH-SPECIFIC CONSTANT IS THE SECOND OBSTACLE, NOT THE FIRST.** An earlier draft of
this section argued only from it, which invites the reader to go looking for a cleverer
compensation. There is none, and the driver's own constant says why: `$8408` is documented in that
source as *"CRC-16-CCITT in LSB-first (reflected) form"*. **The engine consumes each byte
LSB-first; CRC-16/CCITT-FALSE consumes it MSB-first.** They are therefore *different functions of
the same data*, not one function wearing a different output transform — so **no XOR-and-reverse
relates them at any length.** A producer that wants the named standard computes it, in software or
from a table. It does not adapt the engine.

**So the format specifies the result, never the mechanism.** A producer may use the hardware engine
with whatever compensation makes it match, or a software loop, or a table — that is an
implementation choice. What it may not do is define the wire value as an artefact of one part's
undocumented behaviour. **A published format has to be implementable from this page by someone who
does not own a Propeller 2**, and "reproduce GETCRC's quirks" is not implementable from anything.

⭐ The synthetic-buffer certification below is what proves the producer actually matches the named
standard. Until that limb passes, the producer's checksum is a claim.

**The trailer is the check that matters most.** Corruption on a short local serial link is rare;
truncation is not. A transcript that ends early because a session timed out yields a file in which
every line checksums perfectly and a third of the capture is simply absent. Only the counts and the
whole-stream digest can see that.

## The header, and why provenance is part of integrity

`[[CAP-H]]` lines carry `key=value` pairs, whitespace separated, extensible. Unknown keys are
preserved by the extractor and ignored by analysis.

The fields divide by who can know them.

**Stamped by the P2**, because nothing else can observe them: sysclk, capture base pin, channel map,
sample count, SPI half-period and negotiated frequency, the arm's build symbols, probe sector, card
PSN, fixture identity as read from the wire, driver version, and **every capture-gate verdict**.

**Stamped by the extractor**, because nothing on the P2 can know them: the source tree revision,
whether that tree was clean, the capture-vehicle revision, the host timestamp, and the transcript
the payload was extracted from.

Provenance belongs in the same write as the checksums for the same reason the checksums do: neither
is recoverable afterwards. Integrity establishes that the bytes are what the instrument sent.
Provenance establishes what they mean. A capture whose conditions were never written down is
trustworthy and still unusable — a figure taken through a window of undocumented width and placement
costs more to reconstruct later than it ever cost to record.

**Integrity is not validity.** A flawlessly transferred record of a mis-armed capture is flawless and
worthless. That is why the gate verdicts are header fields rather than transcript prose: a trusted
file must also carry whether the capture qualified. A chunking defect once delivered one seventh of
the instrument's declared depth for weeks, and every byte of it was uncorrupted.

## What the extractor must do

1. Locate `[[CAP-BEGIN]]`, read `[[CAP-H]]` lines, then data lines to `[[CAP-END]]`.
2. Verify each data line's CRC-16 and the unbroken sequence.
3. Reassemble the sample buffer and verify its length and CRC-32 against the trailer.
4. **Only on complete success**, write the `.cap` — header first, then the raw bytes — and record
   the verified CRC-32 and counts *inside* the file.
5. On any failure, write nothing under the `.cap` name. Report which check failed and at which
   sequence number, and leave the transcript untouched.

Rule 4 is what makes trust portable. If verification lives only in the extractor's exit code, then
trust is really "somebody ran the extractor," which is process memory. Carrying the digest inside
the file lets any reader re-verify in milliseconds, years later, having inherited none of the
context in which it was taken.

Rule 5 is what makes trust categorical. A partial `.cap` written with a warning becomes an analysis
input the moment the warning scrolls off. There is no quarantine state and no caveated capture:
either the file exists and is trusted, or it does not exist.

## Immutability

A verified `.cap` is never modified. Derived artifacts — reduced transition streams, decoded byte
sequences, measured intervals — are new files that name their source's CRC-32. This is what makes
the audit trail an artifact rather than an assertion, and it is what bounds the cost of a decoder
defect: a wrong analysis is re-run over stored captures, not re-measured over re-seated hardware.

## Certifying the path

The transfer path is instrument code and is certified the way the rest of the instrument is —
against content known by construction, before it ever carries a real measurement.

Dump a **synthetic buffer** whose bytes are generated by a known rule, extract it, and compare the
resulting `.cap` byte for byte against the same rule computed on the host. This exercises framing,
base64, both checksums, sequence continuity, the trailer, the extractor and the digest, with no
card, no bus, and no dependence on the capture being any good. Only then point it at hardware.

**More to do:** the negative limbs are owed alongside the positive one. A corrupted line, a deleted
line, a truncated transcript and a reordered pair must each be shown to fail, and to fail naming the
right sequence number. A verifier that has only ever been shown valid input has not been tested.
