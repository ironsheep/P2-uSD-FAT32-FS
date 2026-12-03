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
whose meaning lives outside the file. Its encoding is specified in the next section.

### The channel map (`chanmap=` and `chanbase=`)

*Revision 2026-10-28: the base-56 layout added beside the landed-pad one
(`RECERTIFY-AND-INSTRUMENT-SPRINT-PLAN.md` §6A item 5). Producers build against this section; the
decoder, `tools/cap_decode.py`, reads it.*

**Which header field.** `chanmap=` on the geometry `[[CAP-H]]` line, with `chanbase=` and `base=`
beside it. It is not new: every capture the vehicle has emitted since the format began carries it.

**Encoding.** `chanmap=` is a comma-separated list of `bN=SIGNAL` entries, no spaces, ascending by
`N`:

- `N` is a decimal sample-bit index, 0 to 7. A sample is one byte, and bit `k` is pin `chanbase + k`
  (the streamer fixes that origin).
- `SIGNAL` is one of `MOSI`, `MISO`, `CS`, `SCK`, in capitals.
- **Exactly one entry per signal, on four distinct bits.** Any other signal name, a repeated signal,
  a shared bit, a missing signal or a bit above 7 makes the map invalid. A bit that appears in no
  entry carries no SD lane and is masked.
- `chanbase=` is the pin number bit 0 refers to, decimal. `base=` is the pin the window actually
  started at. They are equal on a healthy capture; `base` differing from `chanbase` marks a capture
  that did not observe the window its map describes (the deliberate `-D WRONG_BASE` arm).

**Worked examples.**

| layout | `chanbase` | `chanmap=` | lane pins |
|---|---|---|---|
| landed-pad | 48 | `b2=MISO,b3=MOSI,b4=CS,b5=SCK` | bit 2 P50, 3 P51, 4 P52, 5 P53; bits 0, 1, 6, 7 undriven |
| base-56 (nearest-neighbour) | 56 | `b0=MOSI,b1=MISO,b4=CS,b7=SCK` | bit 0 P56 (bus P59 routed in), bit 1 P57 (bus P58 routed in), bit 4 P60 (CS read directly), bit 7 P63 (bus P61 routed in); bits 2, 3, 5, 6 not SD lanes |

For base-56 the plan's phrase `b0=MOSI b1=MISO b4=CS b7=SCK base=56` is written as the `chanmap=` and
`chanbase=56` / `base=56` fields above; `base=56` is not part of the `chanmap=` value.

**Backward compatibility.** The field predates this revision, so there is no older capture without
it, and the rule is: **a capture with no `chanmap=` is refused, never defaulted.** (A silent default
to landed-pad would decode a base-56 capture with a lost field into nonsense, which is the failure
this field exists to prevent.) Landed-pad captures are valid exactly as they are, with no change to
their header. A reader that meets a `chanmap=` it can parse needs no layout name and no build
symbol: the layout is whatever the field says.

**What a reader refuses.** A reader must refuse, not decode, a capture when:

1. the map is invalid (the bullets above); or
2. the map does not describe the samples. A self-consistent map cannot show a swap, so the evidence
   is taken from the samples: the SCK lane must rise; it must carry at least as many edges as any
   other named lane (two per bit against one, and two per transfer for CS); and in a CS window where
   the MISO lane shows a command frame with start bits `01`, end bit 1 and a valid CRC-7 while the
   MOSI lane shows none, MOSI and MISO are swapped. A command frame is SD Physical Layer v9.10
   §7.3.1.1; the response and tokens that follow it are §7.3.2.1 (R1) and §7.3.3.2 (start block).

A swap on a capture whose command CRC-7 is wrong everywhere (an older driver sent a fixed CRC byte) has
no CRC evidence and is not refused. It decodes to parse failures and never to a payload.

### The trailer

`[[CAP-END]] lines=<n> bytes=<n> crc32=<8 hex>`

**CRC-32/ISO-HDLC** (the zlib/PNG convention: polynomial `0xEDB88320` reflected, initial value
`0xFFFFFFFF`, final XOR `0xFFFFFFFF`) over the entire reassembled sample buffer, with the line and
byte counts.

### ✅ SPECIFIED 2026-09-06 — `[[CAP-DONE]]`, the run-level completion marker

`[[CAP-END]]` proves a **block** finished. It cannot prove that past the point where the
transcript itself is lossy, because it is one debug record like any other — a channel that drops
exactly that record leaves a transcript indistinguishable, from the artifact alone, from a
producer that crashed before ever reaching it. Both look like an opened block with no closing
trailer. **Truncation cannot be attributed to producer vs channel from `[[CAP-END]]` alone.**

```
[[CAP-DONE]] captures=<n>
```

Emitted **once, from outside every `[[CAP-BEGIN]]`/`[[CAP-END]]` block**, after the run's last
capture and after any card the run opened has already been unmounted — never inside the interval
either the bus capture or the export loop measures. `n` is the producer's own count of capture
blocks whose `[[CAP-END]]` it fully handed to the debug link, which is P2-side bookkeeping
independent of whether the bytes survive the wire.

Reading it:

- **`[[CAP-DONE]]` present, with a complete block matching its count** — ordinary success.
- **`[[CAP-DONE]]` present, but the transcript's last block is truncated** — the producer's own
  accounting says it got past that block's trailer, so the loss happened on the **channel**, after
  the producer was done. Attributable, not a mystery.
- **No `[[CAP-DONE]]` anywhere in the transcript** — the producer never reached the point where it
  is emitted, so whatever went wrong is the **producer's own run** (crash, hang, an earlier
  refusal) rather than the wire.

The extractor does not verify this line and must not be broken by its presence: `[[CAP-DONE]]`
carries no checksum and closes no block, so a reader that recognises only `[[CAP-BEGIN]]`,
`[[CAP-H]]`, `[[CAP-D]]` and `[[CAP-END]]` skips it exactly as it already skips any other
unrecognised line. It is a forensic marker for attributing a truncation, not a fifth grammar
production the format's producer/consumer contract depends on.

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
An arm may add its own outcome fields. The read-order arm (`-D OS_READ_ORDER`) adds three: `k=`, the
read in the order the capture holds; `kstatus=`, the signed status that read returned; and
`first_fail=`, the first read from 1 to k that returned an error, or `none`.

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

### ✅ SPECIFIED 2026-09-06 — `features=`, the compiled feature set (was RESERVED; the three traps below are why it took this shape)

**The gap.** The header records the capture arm, the card, `sysclk`, `hp`, `spihz` and every gate
verdict — but **not which driver build produced the capture.** On 2026-09-01 that turned out to matter
more than anything else in the file: the thirteen diagnostic statements `SD_INCLUDE_DEBUG` compiles
into `readSector`'s S3 and S5 windows are *inside the intervals R6 and R12 measure*, so two captures
with byte-identical headers can differ by three-fold in those rows and nothing in the file says why.

**This field is NOT YET SPECIFIED, deliberately.** A header field that misreports a build is worse
than no field at all — the format's own rule is that *integrity is not validity*, and a flawlessly
transferred record of a mis-described build is flawless and worthless. Three interacting pnut-ts
behaviours were measured while scoping it, and any design that ignores one of them will lie:

1. **`#pragma exportdef X` is NOT visible to `#ifdef X` in the file that declares it.** Measured on
   v1.55.5 by placing `#ifndef X / #error / #endif` immediately after the `exportdef` and watching the
   build fail there. `exportdef` pushes the symbol *down* to children only. **So a vehicle cannot test
   its own exports** — for those, only a hand-written literal is available, and a literal is an
   assertion the code does not verify.
2. **`-D X` on the compile line IS visible to `#ifdef X` in the top file.** Proven by working code
   rather than a new experiment: `SD_bus_capture.spin2` selects its arms with `-D CAPTURE`,
   `-D WRITE_CAPTURE`, `-D WRONG_BASE`, `-D EXPORT_CAP` and tests them with `#ifdef` in that same file.
   **So for a symbol the vehicle does NOT export, `#ifdef` is authoritative** — the only other route
   in is `-D`, and that is visible.
3. **⛔ The driver resolves its own implication rules with plain `#define`s INSIDE ITSELF, and a plain
   `#define` is file-local.** the preprocessor preamble of `micro_sd_fat32_fs.spin2` turns `SD_INCLUDE_INSTRUMENT` into
   `SD_INCLUDE_DEBUG`, `SD_INCLUDE_DEBUG` into `SD_INCLUDE_HEALTH`, and its `SD_INCLUDE_ALL` block
   defines eight flags. **Those definitions are
   invisible to the consumer.** So a vehicle that exports `INSTRUMENT` and then asks
   `#ifdef SD_INCLUDE_DEBUG` gets **"absent"** while the driver is compiling `DEBUG` in — the exact
   case that produced this whole finding, reported backwards.

**Consequences any specification must satisfy:**

- The trustworthy half is the **negative** one: for symbols the vehicle does not export, `#ifdef`
  proves absence, and absence is what a reader needs to know to trust a timing row.
- The positive half cannot be derived in the vehicle at all. It needs either a hand-maintained literal
  **paired with `#ifdef`/`#error` guards proving no `-D` added anything behind its back**, or the
  **driver** reporting its own compiled set through an **ungated** getter.
- Whichever is chosen, **implications must be resolved the way the driver resolves them**, not
  restated in the consumer — a second copy of the implication rules is a second thing to go stale.

---

## ✅ THE SPECIFICATION

**Key:** `features=` on the third `[[CAP-H]]` line, immediately after `driver=`, because between them
they answer one question — `driver=` gives the version, `features=` gives *which build of it*.

**Value:** eight lowercase hex digits, a 32-bit mask, no `$` prefix — the encoding `psn=`, `xfrq=`
and `mode=` already use. Bits, from the driver's own `SD_FEAT_*` constants:

| bit | flag | bit | flag |
|---|---|---|---|
| 0 | `SD_INCLUDE_ASYNC` | 6 | `SD_INCLUDE_DEBUG` |
| 1 | `SD_INCLUDE_DEFRAG` | 7 | `SD_INCLUDE_INSTRUMENT` |
| 2 | `SD_INCLUDE_RAW` | 8 | `SD_INCLUDE_TEST_HOOKS` |
| 3 | `SD_INCLUDE_REGISTERS` | 9 | `SD_INCLUDE_STACK_CHECK` |
| 4 | `SD_INCLUDE_SPEED` | 10 | reserved: unassigned, must not be reused, must read 0 |
| 5 | `SD_INCLUDE_HEALTH` | 11+ | reserved, must read 0 |

**Source of the value: `sd.compiledFeatures()`, an UNGATED getter in the driver.** The vehicle asks;
it does not compute, and sets no bit itself. Bit 10 and above read 0. `SD_INCLUDE_STACK_REPORT` has no
bit of its own: it implies `SD_INCLUDE_STACK_CHECK`, so a build that carries it reads bit 9. The bit
numbers are the driver's `SD_FEAT_*` constants. The capture vehicle exports `SD_INCLUDE_RAW`,
`SD_INCLUDE_REGISTERS` and `SD_INCLUDE_SPEED` and no other flag, so a capture it writes by default
reads `0000001c`. The bus monitor object (`isp_bus_monitor`) is compiled into regression suites and
writes no `features=` field.

### ⭐ WHY THE DRIVER ANSWERS AND NOT THE VEHICLE — this is the whole design

The section above offers two routes, and **this document's own closing rule chooses between them:**
*"implications must be resolved the way the driver resolves them, not restated in the consumer — a
second copy of the implication rules is a second thing to go stale."* The hand-maintained-literal
route requires exactly that restatement, so it fails the rule it was offered under.

Each trap is then discharged rather than worked around:

- **Trap 1** (`exportdef` invisible to its declarer) — **irrelevant.** The driver never reads its own
  exports; it reads symbols it has *already resolved* into `#define`s.
- **Trap 2** (`-D` visible in the top file) — **not needed, and that is a strength.** No `-D` guard is
  required, because the answer is not assembled from what the vehicle believes it asked for.
  Re-confirmed by compiling on 2026-09-06 anyway (`SD_bus_capture -D ARM_AT_BUSY_RELEASE` without
  `WRITE_CAPTURE` fires its `#error` at `:671`), so the property stays available to other designs.
- **Trap 3** (file-local `#define`s invisible to the consumer) — **discharged at the root.** The mask
  is built *after* the driver's implication block, so `ALL`->eight, `INSTRUMENT`->`DEBUG` and
  `DEBUG`->`HEALTH` are already applied. It reports **what was compiled**, never what was requested.

### ⛔ THE TIER IS CORE, AND A GATED FIELD WOULD HAVE BEEN WORSE THAN NONE

`compiledFeatures()` sits at core tier beside `driverVersion()`, on that constant's own recorded
argument: *a core-only build must still be able to identify itself.* A gated getter would be absent
from precisely the lean builds whose identity a reader most needs — and **an absent answer is
indistinguishable from a mask of zero, which is itself a valid reading.** That is this document's
*integrity is not validity* rule applied to its own header.

⭐ It is also safe on every arm, including those that never open a card: the value is a compile-time
constant, so `HARNESS_CONTINUITY` and `CERT_EXPORT` emit it with no card present.

### Reading it

- `features=00000000` is a **core-only build** — a positive reading, not a missing one. The field's
  *presence* is what distinguishes it from a capture that predates this spec.
- **Bit 6 (`DEBUG`) is the one that moves timing rows.** `R1`, `R6`, `R12`, `W1`, `W8` and possibly
  the phase cells are build-dependent, and a capture with bit 6 set was taken on a driver that
  compiles diagnostic statements *inside* the intervals those rows measure.
- A capture with **no** `features=` key predates 2026-09-06 and cannot identify its build. The caveat
  that used to apply to every capture now applies only to those.

⚠ The three-fold row differences described above are the case this field exists for. The
`host_tree_clean=no` caveat is separate and still stands: a populated `features=` does not make a
capture attributable to an exact source state.

### ✅ SPECIFIED — `srcmir=` / `srcmirmodel=`, the source-vs-mirror observer gate

`gates=` grew from nine tokens to twelve with the three-channel standing observer gate
(described in `SD-BUS-INSTRUMENT-GUIDE.md`): `G10`/`G11`/`G12` are the source-vs-mirror
verdicts for MISO, MOSI and CS. The verdicts alone are an opinion with no numbers behind them,
which is the gap these two keys close.

```
srcmir=miso:1033:1033:1009:1009,mosi:15:15:601:601,cs:2:2:409:409,ctl:1033:1033:211:211
srcmirmodel=route:3,tol:0,drift:0,csmin:1,csmax:3,cal:modelled
```

**`srcmir=`** — one comma-joined tuple per channel, colon-separated, no spaces, in the shape
`gates=` and `chanmap=` already use:

| field | meaning |
|---|---|
| 1 | channel token: `miso` / `mosi` / `cs` / `ctl` |
| 2 | **source** rise count (silicon edge counter, `RDPIN`) — for `ctl`, the pad counter |
| 3 | **mirror** rise count (streamer + reducer, `chanRises[]`) |
| 4 | **witness** count read back after the OUT-bit injection |
| 5 | **witness expected** — the named prime, so the file is self-checking |

**`srcmirmodel=`** — the named constants the verdict was computed against: `route` (the `%AAAA`
value in decimal), `tol` (exact-agreement tolerance for the interval control), `drift` (the
quiescence-probe ceiling), `csmin`/`csmax` (the CS plausibility range), and `cal` — `modelled`
or `unmodelled`, the latter whenever the P47 interval control disagreed with this run's MISO
mirror, or on the `-D WRONG_BASE` negative limb where the comparison is meaningless by
construction.

Both keys are **informational**, never required: every `.cap` on disk before this date predates
them, and a required field would retroactively invalidate captures already banked. A capture
missing `srcmir=` simply predates the observer gate, exactly as one missing `features=` predates
that field.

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
