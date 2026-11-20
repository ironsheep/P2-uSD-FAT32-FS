# The Four-Wire Bus Decoder — a SPI logic analyser built from the P2's own streamer

Four short wires, four spare pins, and one spare cog turn a P2 into a 4-channel digital logic
analyser that records its **own** SPI bus at one sample per system clock — and then decodes the
conversation back into bytes, both directions, framed against chip select. We built it to
characterize a microSD card interface. Nothing about it is specific to SD: any four-wire SPI
peripheral driven by a P2 can be watched the same way.

This document is the build-and-use guide. It covers how the instrument is driven, what it
answers that no driver-side counter can, how to rebuild the wiring harness, and how to move the
technique to another socket.

> **Status — 27 August 2026.** The instrument is built and its analysis path proves itself
> against synthetic vectors before it is pointed at hardware. **Its hardware certification gates
> have not yet been run.** Sections 1–5 are the design and the procedures. Section 6, where
> measured results belong, is deliberately empty. **No number anywhere in this document is a
> reading taken with this rig**; the one measured figure quoted (§2.3) is called out as coming
> from archived captures made with an earlier, one-wire version of the same technique.
>
> **Update — 17 November 2026.** The **nearest-neighbour form** (no harness wires: monitor pins routed inside the P2,
> as the bus recorder `src/regression-tests/isp_bus_monitor.spin2` uses it) is **certified in use**:
> - `SD_recorder_window_proof` proved it against CS and SCK edges on a known schedule, across ring wraps and
>   multi-segment sessions, on both regression cards (crossings 119 and 129–132);
> - crossing 119's capture caused the 8 GB card's half-rate output after a CRC refusal, with the wire decode agreeing
>   with the driver at every MISO sample point and the second card as the control.
>
> The **landed-pad harness** described in Parts 1 and 3 is still uncertified: its gates have not run.

---

## 0. Applicability

You want this if any of the following is true:

1. **You have an SPI peripheral that misbehaves and your driver cannot tell you why.** Your
   driver reports a status code, a CRC result, a timeout. None of those says whether the bytes
   on the wire were well formed. This does.
2. **You are tuning a bit-timing parameter** — a sampling delay, a launch alignment, a clock
   divisor — and you want to see the phase relationship rather than infer it from pass/fail.
3. **You suspect a throughput problem is yours rather than the peripheral's.** Bus efficiency —
   the fraction of the selection that actually carries a clock — is not visible from any counter
   a driver can keep. It is trivially visible on the wire.
4. **You are porting a driver to different wiring** and want to know what the connector cost you.

You do **not** need an external logic analyser, a scope, or a second board. You need four pieces
of wire, four resistors, and four free pins in the right place.

### 0.1 What it is not

It is an **all-digital** instrument. It records when the P2's input register changed state. It
has no amplitude axis at all — see §5 for the full list of what that forecloses. If your fault
is signal integrity, this rig will show you a clean digital trace and tell you nothing.

---

## Part 1 — How we use it

### 1.1 The capture vehicle

Everything below is driven from one file:

```
diagnostic-tests/SD_bus_capture.spin2
```

Its own header block is the authority on its arms and is kept current with the code. Read it
before running anything; this section is the orientation, not a replacement.

The file is built and run like any other test in this repository, from the `tools/` directory:

```
cd tools
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D PATTERN_LBA
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D PATTERN_LBA -D WRITE_CAPTURE
```

`-D <SYMBOL>` is repeatable and is passed through to the compiler.

### 1.2 The arms

Each arm is a **separate build**. The arms change compile-time constants, not code paths taken
at runtime, so a build always declares every selected constant in its first few output lines —
a flag that failed to take is otherwise invisible, because most of these arms produce a binary
of identical size.

| Arm | What it does |
|---|---|
| *(no flag)* | 8-pin capture at base 48 of one ordinary sector read, whole transaction, then event reduction, seam census and protocol decode. **Read-only.** |
| `-D CAPTURE` | Names the default explicitly. Its only purpose is to make the counter exclusion below a check that can actually fire. |
| `-D PATTERN_LBA` | Writes a **position-stamped** sector (`byte[i] := i`) first, then reads it back. The one pattern that makes an *index* error visible in the payload. **This arm writes to the card.** |
| `-D PATTERN_AA` | Writes `$AA` × 512 first. Preserves an older forced-signature gate. **Also writes.** |
| `-D PROBE_MBR` | Reads sector 0 instead of the default probe sector. Read-only. |
| `-D WRITE_CAPTURE` | Spends the capture window on the **write** rather than the read-back. Requires a `PATTERN_*` arm. |
| `-D G9_COUNTER` | **No capture.** Silicon edge counters cross-check the landing pads on a mechanism that shares nothing with the streamer. |
> **Retired: `CERTIFY_ROUTING`, `WIDE_AT_40` and `LEGACY_CHUNK`.** 16-pin capture is gone
> from the instrument, and with it the arm that certified mirror against source in one window. If you
> are working from an older note that names any of those three, **the flag no longer exists and
> passing it builds the DEFAULT ARM SILENTLY** — you would get an ordinary capture believing you had
> run a certification. The compiler cannot warn you: an undefined `-D` symbol is simply a symbol
> nothing tests for. See §G3 in the gate table for what replaced the certification.

| `-D WRONG_BASE` | Captures at base 40 (P40..P47), where nothing of ours lives. **The detection path must fail here.** A pass means every green result is vacuous. |
| `-D G9_COUNTER` | **No capture.** A silicon edge counter on P52 reading P51, plus a control on P53 reading P50. A cross-check on a mechanism that is not the streamer. |
| `-D HARNESS_CONTINUITY` | **No card seated, no capture, no card operation of any kind.** Drives each bus pin one at a time and asserts that exactly the mapped landing pad follows. See §3.6. |
| `-D SD_TEST_CLK_200/250/300` | System clock axis; default is 320 MHz. 201, 251, 301 and 340 are accepted too: the one `SD_TEST_CLK_<MHz>` family every program takes its clock from. |
| `-D FSPI_12M5/6M25/400K` | SPI-frequency axis at fixed system clock. **Structure only** — see §1.7. |
| `-D ARM_CS2` / `-D ARM_CS3` | Arm on the 2nd / 3rd chip-select fall instead of the 1st. |
| `-D NO_WARMUP` | Do not discard a first read after card init. |
| `-D DUMP_EVENTS` | Print the head of the reduced event stream. |

**Some combinations do not compile, on purpose.** The file carries `#error` guards for every
pairing where one of the two requests would otherwise be silently discarded:

| Excluded pair | Why it cannot be satisfied |
|---|---|
| `HARNESS_CONTINUITY` + any capture arm, or + `G9_COUNTER` | The continuity arm runs with an **empty socket** and drives the bus, MISO included. Every other arm needs a seated card and a live transaction. Together, one request always loses — and the losing one would be driving MISO into a card that is driving it back. |
| `G9_COUNTER` + any capture arm | Pin geometry. A smart pin's input selector reaches only relative −3..+3, so the only pins that can observe the SCK landing pad P51 are P48, P49, P50, P52, P53 and P54. P48–P51 *are* the harness; P52, P53 and P54 are all inside the 8-pin capture window P48..P55. **There is no pin that can observe P51 and stay outside the capture window.** |
| `PATTERN_LBA` + `PATTERN_AA` | Two different patterns written to the same sector; whichever ran last would silently decide the reference. |
| `WRITE_CAPTURE` with no `PATTERN_*` | There is no write transaction to capture. |

### 1.3 The four channels

The harness (§3) mirrors each bus signal onto a landing pad exactly ten pin positions below it,
so **captured bit *k* is bus pin 58 + *k***. There is no decoder table and no hunt for which
channel saw the bus.

| Captured bit | Landing pad | Bus pin | Signal | Direction | What it tells you |
|---|---|---|---|---|---|
| 0 | P48 | P58 | MISO′ | card → P2 | **What the card sent.** The only card-driven channel. |
| 1 | P49 | P59 | MOSI′ | P2 → card | What the card was told. |
| 2 | P50 | P60 | CS′ | P2 → card | The **byte-frame origin** (§1.5) and the selection boundary. |
| 3 | P51 | P61 | SCK′ | P2 → card | The clock. Every byte boundary is counted from this. |
| 4–7 | P52..P55 | — | undriven | — | **Masked out of every reduction.** A floating input toggles at sample rate and would drown the event stream. |

Three of the four are P2 outputs and one is the card's output, so a single capture holds **both
limbs of the conversation on one timebase at one place**.

### 1.4 What the instrument does, step by step

The capture **owns a cog**. This is not a preference. The P2's hub FIFO has two mutually
exclusive roles — streamer transfer, and instruction prefetch for hub-executed code — and
`RDFAST`/`WRFAST`/`XINIT`/`XCONT` are forbidden while a cog is hub-executing. Spin2 interprets
from hub, so any design that arms the streamer and then returns to Spin2 tears down its own
`WRFAST`: a few samples land and then nothing. The whole capture sequence therefore runs
uninterrupted in cog-executed PASM2.

The certified order is:

```
poll a hub trigger flag        ← set by the main cog immediately before the driver call
pre-arm WRFAST + SETXFRQ       ← so only XINIT stands between the trigger edge and sample 0
wait for the Nth CS fall       ← TESTP on the CS landing pad
XINIT                          ← window opens
XCONT ... XCONT                ← chained to full depth
WAITXFI                        ← streamer finished
GETCT stamps                   ← window placement, against the caller's own stamps
event reduction                ← strictly after WAITXFI, so it cannot perturb the capture
```

Three details in that sequence carry their own reasoning:

- **The trigger pin is the landing pad, not the bus.** P50 is a plain pin with no smart pin on
  it, so `TESTP` returns its *level*. `TESTP` on a pin running a smart pin returns the smart
  pin's IN flag instead — a trap that once made a skip loop count per-byte completion flags and
  hang on a threshold it could never reach.
- **A single streamer command caps at 65,535 samples** (the count field is D[15:0]). Depth beyond
  that comes from `XCONT`, which buffers the next command to execute on final NCO rollover
  *continuing phase* — so the sample grid does not break at a chunk boundary. That is a claim
  about hardware, and the instrument tests it rather than asserting it (§1.6, G6).
- **The reduction runs after `WAITXFI`.** It re-purposes the FIFO for reading, and `RDFAST` waits
  for the prior `WRFAST` to finish, which is what flushes the tail of the capture into hub before
  it is read back.

**Depth and rate.** The sampler runs `SETXFRQ $8000_0000` — one sample per system clock, which is
the streamer's documented ceiling. There is no capture rate to improve. The levers are depth and
channel count:

| Mode | Packing | Buffer | Samples | Window at 320 MHz |
|---|---|---|---|---|
| 8-pin (production) | 1 byte/sample | 224 KB | 229,376 | 717 µs |
| 16-pin (certification) | 2 bytes/sample | 288 KB | 147,456 | 461 µs |

**The two buffers differ on purpose.** The 16-pin arm never reduces its capture — the reducer is a
byte reducer and 16-pin packs two bytes per sample, so the capture cog skips reduction and the arm
returns before any analyser that walks events. The 80 KB event array it would otherwise hold is
therefore dead weight there: it shrinks to 18 KB — enough for the startup self-test, which is its
only remaining reader — and the capture buffer takes the released 62 KB. That is a move between two
arrays rather than new hub demand, and it buys the certification window 28 % more depth. The 8-pin
arm cannot make the same trade: its reducer runs, and every analyser downstream walks the events.

A whole 512-byte sector read is about 218,000 system clocks (681 µs at 320 MHz), so **one 8-pin window
holds the entire transaction** and every regime change lands inside it. The 16-pin window is about
two thirds of one, which is what a within-capture stub differential needs and all it claims. A
whole *write* does not fit and never will: five milliseconds of programming busy is 1,600,000
system clocks, more than three times hub RAM. The write arm captures command through
data-response and as much busy as fits, and says so.

**Certify wide, run narrow.** 16-pin mode exists so that a landing pad and the source pin driving
it appear in the *same* capture. Production runs are 8-pin, because the decode needs exactly four
channels and 8-pin carries the same science at half the bandwidth.

### 1.5 How a capture is read

The raw sample stream is reduced, in PASM2, to an **event stream**: one long per sample at which
any unmasked channel changed, packed as `(sampleIndex << 8) | channelState`. Coincident changes
are one event. Everything downstream walks events, not samples.

The report comes out in four blocks.

**(a) Window placement.** Where the capture window sat inside the transaction, computed from
`GETCT` stamps taken by the capturing cog and by the caller. This block is what retracts a
plausible-looking but bogus reading: a window that closed before the transaction finished
produces a trace that looks like an interrupted burst and is nothing of the kind. If it says the
capture closed early, believe it before you believe anything derived from the tail.

**(b) Seam census.** The running clock count against chip select, which is the whole point:

- `CS falls at sample N` / `CS rises at sample M`, and the selection length between them.
- **CS fall → first SCK rise** — the setup interval, and the origin of the card's byte frame.
- **SCK rises between the CS fall and the CS rise** — the transaction's total edge budget.
- **Byte frame from CS**: that total expressed as *bytes + leftover clocks*. A non-zero remainder
  is an **index error**, and the report says so in those words.
- The **longest contiguous run** of rises spaced exactly one bit cell apart — that run is the
  bulk data phase, and its ends locate the entry and exit seams.
- **`t_entry`** and **`t_exit`** — the gaps immediately before and after that run, in system clocks
  *and* in bit-cell equivalents so they compare directly against payload.
- Every inter-rise gap that is **not** one bit cell, counted, summed and ranked largest-first with
  the sample it starts at. **The largest gaps are the seams, located rather than merely counted.**
- **Bus efficiency**: how many of the selection's system clocks actually carry a clock edge.
- **Channel liveness** — per channel, did this stub transition at all inside the window. This is
  passive: it is derived from the already-reduced event stream, drives nothing and reads no pin.
  It is a **dead-wire detector, not a continuity test**: a channel that moved is carrying; a
  channel that never moved is a *suspect*, because the signal may genuinely have held still.

**(c) Protocol decode.** SPI mode 0: data is valid on the **rising** SCK edge, MSB first. The
decoder assembles MOSI and MISO simultaneously, eight rises to a byte, **starting the count at the
CS fall**, and emits byte pairs.

What that gives you and what it does not:

- It gives you **every byte in both directions**, indexed by byte offset from the CS fall:
  command frame, R1 response, poll bytes, the data token, the data phase, the CRC bytes, the data
  response token, busy. Because the offset is counted from CS, a token that is *not* on an
  8-clock boundary is visible as such.
- It gives you a **round-trip check**: the driver's own command frame — the opcode byte plus its
  four argument bytes, derived from the sector the run chose rather than typed into a table — must
  appear in the first 24 decoded bytes. It also reports any partial trailing byte.
- It does **not** label tokens semantically. It hands you the bytes and the frame origin; you read
  the protocol off the byte-pair listing. That is deliberate — the decoder is
  **false-negative-only**. A decoder that cannot parse says it cannot parse; it never invents a
  plausible transaction.

**(d) Gate summary.** One line per certification gate, with an explicit **NOT-TESTED** code for
any gate this arm did not reach. Silence is not a verdict: a gate that never ran must not read
like one that passed.

### 1.6 Procedures, expected results, and failure signatures

A procedure with no stated failure mode is decoration. Each row below is a check that can fail.

| Run | Expected result | Failure signature and what it means |
|---|---|---|
| Startup self-test, **every** capture arm | The analysis path reproduces known answers on synthetic vectors before the card is touched | *"ANALYSIS SELF-TEST FAILED"* and the run refuses to continue. The reducer or the decoder is broken; nothing measured afterwards would mean anything. |
| Startup self-test, continuity arm | The verdict evaluator classifies hand-built OPEN / SWAP / SHORT / STUCK vectors correctly | *"CONTINUITY SELF-TEST FAILED"* and the arm refuses to run. An inverted comparison otherwise passes a green bench run in silence. |
| **G1** — reproduce the known answer | 4,736 SCK rises between the CS fall and the CS rise, for one 512-byte sector read | Any other count. Either the channel map is wrong, the window is misplaced, or the transaction genuinely differs. **Not yet run on this rig.** |
| **G2** — stub transparency | `-D HARNESS_CONTINUITY`, empty socket: four PASS verdicts plus an OPEN on the negative control | Any verdict other than PASS on a real stub, or anything other than OPEN on the control. See §3.6. **Not yet run.** |
| **G3** — mirror ≡ direct | **Closed, in two halves.** *Completeness* is served by smart-pin counters observing the source pins through the input selector, compared against the mirrors' captured edge counts — a standing check on every capture, not a one-off. *Delay* is closed by arithmetic: a 4-inch stub is ~500–600 ps one way against a 3.125 ns sysclk at 320 MHz, which is 0.19 samples, and it is common-mode across four matched stubs so it cancels in every differential | A source-versus-mirror edge-count disagreement on any channel. |
| **G4** — a wrong base must FAIL | `-D WRONG_BASE`: G1 must **fail** | G1 *passing* at base 40. Then every green result from this instrument is meaningless. **G4 is only interpretable if the no-flag arm passed from the same seating** — a broken instrument fails at every base. **Not yet run.** |
| **G5** — decode round-trip | The expected command frame appears within the first 24 decoded bytes | *"the expected command frame … is NOT in the first 24 decoded bytes"* — either the channel map is wrong or the framing origin is not CS. **Not yet run.** |
| **G6** — `XCONT` seamlessness | At every chunk boundary inside the located burst, the SCK half-period either side is still hp | A break in the SCK grid at a boundary; or *"NOT TESTABLE"* if no burst was located. **Not yet run.** |
| **G7** — mid-chain `SETXFRQ` | Rate change between chained `XCONT` commands, for the variable-rate write capture | **Not built.** It has no precedent in this project and is registered as the mechanism most likely to fail. Fallback if it does: two triggered captures. |
| **G8** — four-stub loading | The bus behaves identically with four stubs fitted as with one | A bench comparison, not a software gate. **Not yet run.** |
| **G9** — landing-pad neighbour | `-D G9_COUNTER`: a counter on P52 reading P51 returns 4,736 | Any other count. This is a cross-check on a mechanism that is not the streamer, taken on its own run. **Not yet run.** |
| **G10/G11/G12** — standing observer gate, MISO/MOSI/CS | Silicon edge counters on P55/P56/P57, `+3`-routed onto MISO/MOSI/CS, brought up every capture and compared against the streamer's own mirror rise count. A control on P47 (`+3` onto the MISO pad) proves the two measurement intervals agree, and an OUT-bit witness (a distinct prime injected after the reading is safely in hub) discriminates a dead counter from a real zero. | **A real zero**: source silent, mirror not — instrument/route fault, verdict FAIL. **A dead counter (VOID)**: the witness does not read back its prime — nothing was measured, verdict NOT-TESTED, never FAIL. **An off-model control**: the P47 reading disagrees with this run's MISO mirror — the interval-equivalence assumption failed on this run, all three verdicts become NOT-TESTED. `-D OBS_NO_MISO` withdraws the MISO channel (the P55-perturbation A/B); on that build G10 reads N/A, not FAIL or NOT-TESTED. ✅ **THAT A/B IS CLOSED BY MEASUREMENT: across a build with the flag and one without, MOSI, CS and the control read identical digit for digit, only MISO moved, and the mirror was unchanged — so the P55 observer does not perturb the capture.** ⛔ Do not repeat the A/B. ⚠ And do not read that as exonerating `OBS_NO_MISO` of the HANGS: hangs were recorded both with the flag and without it, and the single completion was without it, so the flag is not the hang discriminator either way. |
| Buffer guard | *"guard: intact"* — 64 sentinel bytes after the DMA target are untouched | *"GUARD VIOLATED — THE STREAMER OVERRAN THE BUFFER"*, and the run aborts. A streamer writes at system-clock rate with no bounds check of any kind; a 16-pin mode issued with an 8-pin count once wrote 64 KB into a 32 KB buffer and straight through live driver state. |
| Capture landed | The buffer is no longer all-sentinel | *"buffer still all-sentinel. The streamer never wrote."* Look at the reported stage marker: mode word, `WRFAST` setup, or the CS trigger. |
| Reduction produced something | At least two events | *"THE REDUCER EMITTED n EVENT(S)"* and the run stops. Either nothing moved on the captured pins, or the reduction never ran. |
| CS present | The census reports where CS fell | *"CS IS NOT LOW ANYWHERE IN THIS WINDOW"* — the CS channel is not on the bit the map says it is, so the base is wrong. |

### 1.7 The resolution lock — read this before planning any measurement

The sampler runs at one sample per system clock. The bus clock is generated by a smart pin
counting system clocks, so its period is exactly `2 × hp` system clocks, where
`hp = ceil(sysclk / (2 × f_spi))`. Therefore:

```
samples per bit cell = 2 × hp        always
```

**Oversampling ratio *is* hp.** No combination of system clock and SPI frequency decouples them,
so **resolution and the condition under test are one axis**. You cannot zoom in on hp = 4:
slowing down to get more samples per cell makes it a different hp, and you are then measuring a
cell that does not ship.

Every reading must therefore be labelled before it is taken:

| Class | Counted in | Survives a speed change? |
|---|---|---|
| **STRUCTURE** — index, ordering, framing against CS, decode correctness, entry/exit intervals, inter-byte gaps | bits or system clocks | **Yes.** Measure it wherever it reads most easily. |
| **MARGIN** — where the bit centre is, eye width, which alignment wins | a *fraction* of the bit cell | **No.** Must be measured at shipping speed. |

The `-D FSPI_*` arms are structure-only for exactly this reason: at 400 kHz nothing fails, which
is precisely why margin cannot be read off them.

Two independent knobs break the lock for the one question it obscures — *what kind of delay is
this?*

| A measured interval is constant in… | …therefore it is | whose problem |
|---|---|---|
| system clocks | an instruction or an explicit wait | **yours** — fixable |
| nanoseconds | a propagation delay | the peripheral's silicon |
| a fraction of the bit cell | a true phase | the interface |

Hold the SPI frequency and vary the system clock (`-D SD_TEST_CLK_*`) to separate the first two. Hold
the system clock and vary the SPI frequency (`-D FSPI_*`) to separate the third.

---

## Part 2 — Why: what this answers that an API-level measurement cannot

### 2.1 The general point

**A driver can tell you what it did. Only the wire tells you what the bus did.**

Every counter a driver carries is a count of things the driver chose to do: bytes requested,
retries taken, milliseconds elapsed, status codes returned. None of them is a measurement of the
bus. The gap between those two is where a whole class of faults lives, and it is invisible from
inside.

Concretely, three things a driver cannot report about itself:

1. **Whether the bytes it sent were well formed on the wire.** A driver knows what it *asked* the
   hardware to send. It does not know what the hardware launched.
2. **Where its own time went.** Total elapsed time is one number. Which regime consumed it is a
   different question, and answering it by fitting a model to two clock readings is inference, not
   measurement.
3. **Whether an error is its fault or the peripheral's.** This is the important one, and it needs
   both limbs of the conversation.

### 2.2 The discriminator that only both limbs can give

Because the harness carries what the P2 *launched* and what the card *returned* on one timebase,
a fault localises immediately:

| P2 launched | Peripheral answered | Fault localises to |
|---|---|---|
| well formed | correct | — |
| well formed | wrong | **the net or the peripheral** |
| malformed | anything | **us** |

Before this rig, every conclusion this project drew about a card came from the **outcome** of a
transaction — a status code, a CRC result, data coming back shifted — never from the conversation
itself. That third row is the one that changes what you do next, and no amount of outcome data
distinguishes it from the second.

### 2.3 The worked example: 5.5 % bus efficiency

> **Provenance.** The figures in this subsection were derived in software from **archived captures
> taken with an earlier, one-wire version of this technique**, for an entirely different purpose.
> They are **not** a reading from the four-wire rig, which has taken no measurements. They are one
> card, one system clock (200 MHz), and the *post-burst* stretch of one transaction — the CRC,
> trailing clocks and deselect — rather than the pre-burst poll loop. Treat the number as an
> existence proof of the method, not as a characterization of the driver.

In the byte-at-a-time regime — the stretches where the driver moves one byte per loop iteration
rather than streaming — the archived capture shows a regular train of single bytes:

```
byte-to-byte spacing   = 1,170 system clocks  = 5.85 µs
the byte itself        =    64 system clocks  (8 SCK cycles × 8 clocks)
dead bus per byte      = 1,106 system clocks  = 138 SCK cycles
gap : byte             = 17.3 : 1
bus efficiency         = 5.5 %
```

**138 idle clock cycles for every 8 used.**

Now consider how you would have found that from inside the driver. You would not have. Every
counter says the byte was sent and the byte was correct. Elapsed time is dominated by the sector
transfer, so the aggregate throughput number does not flag it either. The overhead is *between*
the operations the driver counts, in the Spin2 loop that surrounds each byte, and there is no
API-level observation that has access to it.

On the wire it is not subtle. It is the largest single throughput lever in the driver for small
transfers, and it turns a vague "the residual is bigger than we expected" into a specific,
addressable finding: move the poll loop into PASM2.

The decoded byte stream goes one step further and **attributes** the idle time. Each poll byte is
either the driver sending filler while it waits, or the peripheral holding the bus busy. Those are
the same on a timing trace and completely different in consequence — one is your bug, the other is
physics. Only the decode separates them.

### 2.4 Index is not phase, and phase measurements cannot see index

This is the trap that motivated the whole rig, and it generalises to any synchronous bus.

- **Phase** is where within a bit cell an edge falls. It is a sub-bit quantity.
- **Index** is *which* bit cell. It is a whole number of cells.

A periodic train that is one whole bit out of index looks **perfectly in phase** from the middle
of a burst. Every phase measurement this project had taken was an interior measurement, and every
fault it had actually shipped was an index or boundary fault. An interior measurement cannot see
any of them.

Two consequences you should carry into your own use of the rig:

1. **Count edges from chip select, not from the start of the burst.** The SD specification is
   explicit that the card starts counting bus clock cycles at the assertion of CS and that every
   token is aligned to an 8-clock boundary from that origin (SD Physical Layer §7.2). One extra or
   missing clock edge anywhere between CS assertion and the burst **re-frames every byte that
   follows for the rest of the selection**. A total that comes out right can still be a
   transaction that was wrong in the middle and wrong again in compensation. That is why the
   census reports *bytes + leftover clocks* rather than a total.
2. **Choose a reference pattern with non-uniform run length.** A one-bit rotation of `$AA` is
   identical to itself. A reference sector filled with `$AA` is maximally blind to precisely the
   fault class an index error produces. A position-stamped sector (`byte[i] := i`) makes the
   *content itself* name the slip and its size — which is why `-D PATTERN_LBA` exists, and why the
   content check needs no capture at all.

The three views cross-check each other, and they are independent paths to the same number:

| View | Answers | Instrument | Sees an index error? |
|---|---|---|---|
| **Phase** | where in the bit cell the edge falls | this capture rig | **No** |
| **Index** | how many whole cycles between two references | this capture rig **+ a non-uniform pattern** | Yes |
| **Content** | what the peripheral actually stored or returned | read the data back — no capture at all | Yes, directly |

Agreement between them is real corroboration. Disagreement localises the fault to the instrument
or to the driver.

---

## Part 3 — The hardware harness

**This section is self-contained.** A reader with a P2 Edge module, four resistors and four wires
should be able to build the harness from here without any other document.

### 3.1 The wiring

```
                   100 Ω
   P58 (MISO) ──[═══════]──────────────────▶  P48        card → P2   what the card SENDS
   P59 (MOSI) ──[═══════]──────────────────▶  P49        P2 → card   what the card is TOLD
   P60 (CS)   ──[═══════]──────────────────▶  P50        P2 → card   what the card is TOLD
   P61 (SCK)  ──[═══════]──────────────────▶  P51        P2 → card   what the card is TOLD
                   ▲
                   └── resistor at the SOURCE end, right at the bus pin

   Capture base pin: 48.  Window: P48..P55, 8 pins.
   Landing pads P48..P51 are INPUTS and are never driven by any capture arm.
   P52..P55 are inside the window, undriven, and masked out of every reduction.
```

Four wires, four 100 Ω resistors, one constant offset of −10 pin positions. On a P2 Edge module
these are short jumpers between positions on the same header, not flying leads.

### 3.2 Why each wire is there

| Wire | Carries | Why you need it |
|---|---|---|
| **SCK′** (P61→P51) | the bus clock | The timebase. Every byte boundary is a count of edges on this channel. **It is the one signal that can never be read on its own pin**: its smart pin runs continuously for the whole transaction and can never be disabled, and a live smart pin corrupts a direct streamer read of that pin. |
| **CS′** (P60→P50) | chip select | The **frame origin**, and the capture's own trigger. Without it you have edges with no reference and the byte framing is guesswork. |
| **MOSI′** (P59→P49) | P2 → peripheral data | Half the conversation, and a free known-answer control: you know what the driver meant to send, so a decoded command frame that does not match is an instrument fault, not a peripheral fault. |
| **MISO′** (P58→P48) | peripheral → P2 data | The other half. **The only channel carrying something you do not already know.** Everything in §2.2 depends on it. |

**Why all four, when three of them are P2 outputs you could arguably read directly?** Because the
driver reconfigures the smart pins on MOSI and MISO **on every byte** through the command frame,
the token poll, the CRC and the deselect. Through all of those regimes a direct read of the bus
pin is corrupted exactly as SCK's would be. A **landing pad is a plain pin** — no smart pin, no IN
flag, just a pad carrying a voltage — so it presents the pad value and is indifferent to what
drives the source. One pad serves every regime. That is the property direct pins cannot offer, and
it is why the harness is four wires rather than one.

### 3.3 Why the resistor, and why it goes at the source

Three of the four stubs tap P2 **outputs**. The MISO stub taps a P2 **input** — a net driven by
the peripheral. Adding a pad and a wire to that net adds capacitance to the very signal whose
timing you are measuring.

**The 100 Ω series resistor decouples the added pad-plus-wire capacitance from the monitored net.**
Placing it **at the source end**, right at the bus pin, is what makes that work: the wire and the
landing pad both sit *behind* the resistor as seen from the bus, so the monitored net sees an RC
in series rather than the stub capacitance directly. Put the resistor at the landing-pad end
instead and the wire capacitance hangs straight off the net you are trying not to disturb, and the
resistor isolates only the pad — which is the smaller half of the load.

This is also ordinary source termination practice for a short stub, and it costs nothing on a
signal you are only sampling.

**Verify rather than assume.** That the stubs are transparent — that the bus behaves the same with
four taps as with none — is a certification gate (G2/G8), not a given. It has not been re-measured
for this four-wire harness.

### 3.4 Why one constant offset

The offset is −10 for every wire. Three properties fall out of it that do not fall out of any
other mapping:

1. **Equal-length stubs.** All four wires span the same physical distance and therefore carry the
   same delay. **Channel-to-channel differentials are only trustworthy if the stubs match** — this
   is what makes the differential method valid rather than merely convenient.
2. **No crossovers.** A straight parallel harness, which is also the lowest-coupling geometry.
3. **A trivial channel map.** Captured bit *k* is bus pin 58 + *k*. No decoder table, and no
   hunting for which channel saw the bus.

If you relocate the harness, keep the offset constant. Change the four bus pin numbers and the
offset **together or not at all**.

### 3.5 The base-pin alignment requirement — get this wrong and you get silence, not an error

**The capture base pin must be a multiple of 8.** This is not a convention; it is a consequence of
how the streamer encodes the base, and getting it wrong selects a **different streamer mode**
rather than a different window.

Here is the mechanism, from the P2 documentation:

- A streamer mode word carries the mode in D[31:28] and a **configuration nibble** in D[19:16].
- In narrow modes, some bits of D[19:16] are *pin-select* bits. **The count of pin-select bits
  shrinks as the pin group widens — three for a 1-pin mode, two for 2-pin, one for 4-pin, and
  NONE at 8 pins and wider, where every bit of D[19:16] is fixed by the mode.**
- So at 8 pins and wider, the base lives **entirely** in D[22:20], the 32-pin group selector.
  Those eight groups start at pins 0, 8, 16, 24, 32, 40, 48 and 56 respectively — the group
  granularity **is** 8 pins.
- **Consequence:** an unaligned base has low bits with nowhere to go. They land in the config
  nibble and change the mode. For our 8-pin capture mode, corrupting the config nibble turns it
  into a **four-pin** mode — which captures happily, writes plausible-looking bytes, and is then
  analysed as eight parallel channels. Nothing errors. You get data, and the data is wrong.

Two rules follow, and the instrument enforces both:

- **Compose the mode word with `|`, never with `+`.** With `+`, a base that is not a multiple of
  the group width carries out of the pin field and changes the mode.
- **Refuse to arm on an unaligned base.** The capture vehicle checks `base mod 8` before launching
  the capture cog and aborts with a message rather than taking a silently-wrong capture.

Base 48 selects the group whose low eight pins are P48..P55 — exactly our window. The
`-D WRONG_BASE` arm uses base 40, which is *also* 8-aligned on purpose: an unaligned base would be
silently realigned by the hardware, and the diagnosis would be muddied by the realignment instead
of showing the wrong window.

### 3.6 Certifying the harness — the empty-socket continuity arm

Build `-D HARNESS_CONTINUITY` and run it **with no card in the socket**. This arm takes no capture
and performs no card operation of any kind.

**Why the socket must be empty:** this is the only arm that can test the MISO stub. MISO is the
*peripheral's* output. With a card seated, driving it is bus contention — which is why the check
this replaced tested three wires and inferred the fourth. With nothing in the socket, nobody else
owns that net. And MISO is the stub that matters most: it is the only one tapping a line the card
drives, which makes it the first suspect if the harness ever perturbs the bus.

**The protocol — one pin at a time.** Each bus pin is driven HIGH, then LOW, on its own, while
**all four landing pads are read at each level** in a single atomic pin read. The mapped pad must
follow both levels and no other pad may move. Driving all four together could only ever answer
"did something move"; driving them one at a time separates the failure modes **by construction**:

| Verdict | Meaning | The repair |
|---|---|---|
| **PASS** | the mapped pad followed both levels; nothing else moved | — |
| **OPEN** | no pad followed, and no pad moved at all | the wire is missing or unsoldered |
| **SWAP** | a *different* pad followed | the wire lands on the wrong pin |
| **SHORT** | more than one pad responded | a short or coupling between stubs |
| **STUCK** | the mapped pad held one level while another moved | a shorted pad, or a fitted-but-dead stub |
| **INVERTED** | the mapped pad moved, but the wrong way | wiring through something that inverts |

**The negative control, and why it is not optional.** One extra pin — **P54**, which has no mirror
wire — is driven exactly like the four real ones, and **the only correct result is OPEN**. Without
it, four passes prove only that the rig says yes; they never prove it can say no. The expectation
is printed *before* the reading is taken, so no story can be fitted afterwards.

P54 is chosen and every other candidate is excluded for a reason worth knowing if you relocate the
harness: P48–P51 are the landing pads; P58–P61 are the sources; P62 and P63 are the debug serial
pins (§3.7); **P55 and P57 may still carry legacy jumpers** from an earlier one-wire rig, and
driving a pin strapped to SCK would make SCK's own mirror follow it, failing the control for a
reason that has nothing to do with the pads; P56 carries a buffered-LED input on the Edge module,
which adds a gate load for no gain; P52 and P53 are the neighbour-counter observer pins. P54 is
free, never jumpered, carries no buffer, and is the farthest of the bare pins from the landing-pad
group — so benign capacitive coupling is least likely to be misread as a follow.

**Safety ordering.** CS is driven HIGH first and **held** high through the MISO, MOSI, SCK and
control tests, and CS is tested last. A card tri-states its data output while deselected, so a
card left in the socket by accident still cannot fight MISO. Every driven pin is released back to
an input when the arm finishes.

**The evaluator proves itself first.** The verdict logic runs against hand-built vectors before
the arm touches a pin, and refuses to run if it misclassifies any of them. A verdict function that
has only ever been seen to agree has been *run*, not verified — and an inverted comparison passes
a green bench run in silence.

### 3.7 ⛔ Do not use P62 or P63

**P62 is the debug serial transmit pin. P63 is the debug serial receive pin.** These are the P2
defaults (`DEBUG_PIN_TX` = 62, `DEBUG_PIN_RX` = 63), and P62 in particular *must* be 62 for the
debug windows to work at all. On a P2 Edge module they go to the programming plug.

Neither is available as an observer pin, and the reason P62 looks available is exactly the trap:

- A counter placed on **P63** killed the transcript mid-line, and it never recovered.
- A counter placed on **P62** returned **exactly zero** — and the debug transcript survived
  intact. That combination was once read as evidence that P62 was safe. **It is the opposite.**
  A surviving transcript is precisely what you get when the debug interrupt wins the pin: every
  `debug()` call reconfigures P62 as a serial transmitter and destroys the counter configuration
  before it can be read back. The transcript surviving and the counter reading zero are the *same*
  observation, and the zero was never a reading.

If you take one thing from this: **a measurement that returns a clean zero from a pin something
else owns is not a measurement.** Check what else is configured on the pin before you believe it.

> ⚠⚠ **THE NEAREST-NEIGHBOUR FORM MUST BE RE-CERTIFIED BEFORE USE.**
> The instrument has had two capture forms: **landed pads** and **nearest neighbour** (a smart pin whose
> A-input is routed from a bus pin within ±3). ⭐ **Nearest neighbour is the form going forward** (Stephen,
> 2026-11-04): the landed pads gave signal trouble, and their wires are removed (`.claude/rig-state`,
> verified open at crossing 79). The landed-pad sections of this guide describe a retired rig; a pad layout
> can be re-landed on other pins if it is ever needed again. Nearest neighbour
> was blocked by an accidental pin setting that is understood and preventable, and is believed to
> work. In that form the P2's debug **receive** line, **P63**, is unused and
> may be the capture cog's observer for the connector's high-order pin (P61, SCK) — the only legal
> neighbour for it, since P58–P60 are bus pins and P62 is the debug transmitter.
>
> ✅ **Status, 2026-11-13: the nearest-neighbour form is proven by known answers, on both regression cards.**
> It runs as the flight recorder in `src/regression-tests/isp_bus_monitor.spin2`. The P63 conflict is resolved
> by moving the debugger's receive pin (`DEBUG_PIN_RX = 54` in every suite that arms it), so P63 is the capture
> cog's alone. The proofs:
> - `diagnostic-tests/SD_recorder_window_proof.spin2`, 11 of 11 on both cards (crossing 119): a pin pattern on a
>   known schedule, ring wrap, multi-segment sessions, and the debugger's memory unchanged.
> - The resend and erase probes' dry runs, where the wire agrees with the driver byte for byte on an idle frame.
> - The inverted-CRC control, whose `$EB` token reads the same at all three sample points.
>
> The record of that work, which the warning below asked for, follows.
>
> ⛔ **(Historical, before 2026-11-12) Before the nearest-neighbour form is used for any measurement, RE-CERTIFY it.** "Believed tested"
> is not certified. The re-certification must explain the P63 observation above (a counter on P63 killed
> the transcript) — for instance, whether the debugger configures P63 at startup (`DEBUG_PIN_RX` defaults
> to 63) — and must show P63 is the capture cog's alone. **What to do about P62 is decided then**, not now.
> Every pin still has exactly one owning cog.

### 3.8 Electrical notes

- The P2 is a **3.3 V** part and is not natively 5 V tolerant. Everything here assumes 3.3 V
  logic on both ends.
- The landing pads are read through each pin's **Schmitt trigger**: approximately 1.65 V going up
  and 1.35 V going down, roughly 300 mV of hysteresis. Rising and falling edges are therefore
  timed at *different voltages* — see §5.
- The input path is pad → buffer → synchroniser, on the order of two to three system clocks, plus
  one to two nanoseconds of Schmitt delay. This is **common-mode across four identical pins in
  identical modes**, so it cancels in channel differences, which is what you want anyway.
- **No capture arm ever configures a smart pin on a landing pad or drives one.** All four pads are
  floated inputs; the streamer's capture mode enables hub *writing*, not pin output. The single
  exception is the continuity arm of §3.6, which is its own build, drives only the *bus* side, and
  runs with an empty socket.

---

## Part 4 — Moving it to other sockets

### 4.1 Four wires is a characterization posture, not a permanent installation

**Four wires exist to characterize an interface.** They answer questions about index, framing,
phase and attribution that you ask once, while you are working out what the edge does.

**Once the edge is understood, single-wire SCK is the expected steady state.** A single mirror on
the clock is enough for routine analysis — edge counts, budget checks, locating where time went at
the level of "which regime" — and it costs one wire, one resistor and one pin. That is the posture
a socket should sit in when nobody is actively characterizing it.

This is a real reduction in cost, not a compromise. Set against it, be clear about what one wire
gives up: no decode, no both-limbs discriminator (§2.2), no attribution of idle time between
"ours" and "the peripheral's", and no visibility of the data lines at all. If a question needs any
of those, it needs the four-wire harness.

### 4.2 Relocating the harness

The harness is soldered to one socket's nets. A different socket needs a different harness, and
three things move together:

1. **The four bus pin numbers** — the socket's actual CS / MOSI / MISO / SCK.
2. **The mirror offset** — one constant, applied to all four.
3. **The capture base** — which must be **8-aligned** (§3.5), and must be the landing pad of the
   *lowest-numbered* bus signal so that captured bit *k* is bus pin *base + offset + k*.

The general recipe, for any four-wire SPI peripheral on any P2:

- Find four **consecutive free pins** whose lowest is a multiple of 8. That is your capture window
  base and your four landing pads.
- Choose the offset so the four bus signals map onto those four pads **in the same order**, with
  one constant offset. If the bus signals are not consecutive, or not in the same order, you lose
  the trivial channel map and gain a decoder table — workable, but you will pay for it every time
  you read a capture.
- Fit 100 Ω at each source pin.
- Certify with the empty-socket continuity arm (§3.6) and the wrong-base arm before believing
  anything.

Worked example for the second socket on the reference rig — an externally-wired microSD adapter
on a header — where the bus signals are MISO P18, MOSI P19, CS P20, SCK P21: they are already
consecutive and in the same order, so a single constant offset onto an 8-aligned group of four
free pins reproduces the geometry exactly. **That socket is not currently instrumented, and stays
single-wire SCK unless something demands otherwise.**

### 4.3 The third socket, and what would move the wire set

There are three sockets in play: the P2 Edge module's onboard microSD slot (currently carrying the
four-wire harness), the external adapter socket, and a socket for a card operated in its 4-bit
mode.

**The other two stay single-wire.** The four-wire set moves only if a bring-up genuinely demands
it — and if it does, a couple more wires at the destination make a full bench there, and the wire
set relocates rather than being duplicated.

⛔ **Six-wire capture — the 4-bit interface, with its four data lines plus clock and command — is
a v2.0 concern and is not near.** It is not scoped, nothing here is pre-built for it, and it is
not on a plan. It is named only so that a reader wondering whether the technique caps out at four
channels knows that it does not: the streamer's 16-pin mode captures sixteen channels at two bytes
per sample, at half the depth for a given buffer, and the same harness discipline applies. That is
the extent of what is known and the extent of what is claimed.

---

## 5. What the instrument cannot do

Stated plainly, because an instrument whose limits are not stated gets trusted past them.

- **No amplitude axis, at all.** Overshoot, ringing, undershoot, droop, a marginal high that never
  reaches the input threshold, a slow edge that loiters in the forbidden band — every one of these
  is invisible. If a peripheral's signal integrity is the actual fault, this rig shows a clean
  digital trace and tells you nothing. It answers *when*, never *how well*.
- **Rise and fall are timed at different voltages** (about 1.65 V and 1.35 V). Any pulse-*width*
  or duty-cycle number therefore carries a systematic bias of roughly `300 mV ÷ slew rate` — under
  a nanosecond on a fast edge, several nanoseconds on a slow one — and the bias cannot be measured
  with this instrument. Rise-to-rise differentials between two channels avoid it; width
  measurements do not.
- **Absolute timestamps are meaningless; only differences are.** The input path delay is not known
  to better than a system clock or two. It is common-mode across four identical pins, so it
  cancels in channel differences — which is the only thing you should be quoting.
- **An edge landing near a sample instant is recorded non-deterministically.** A one-sample
  difference between two runs is not automatically a real change.
- **Quantization is one system clock and cannot be beaten by averaging** — a zero-spread
  measurement forecloses that. Varying the system clock is the only lever (§1.7).
- **The peripheral's own input pin is not observable.** The stubs tap the **P2 end** of each net.
  That is *what the P2 launched* and *what the peripheral returned* — not what the peripheral's
  input pin saw, which is downstream of the trace, the socket and the peripheral's own threshold.
  On a soldered-down socket there is nothing to probe. §2.2 is what narrows this gap: MISO says
  what the peripheral *did* about whatever it received.
- **A whole write does not fit in hub RAM** and never will (§1.4). Either capture at variable rate
  — which depends on an untested mechanism, G7 — or take two triggered captures and give up the
  continuous timebase across the busy period.

---

## 6. Measured results

**Empty by design.** The certification measurements have not been taken.

This section will carry the certification-gate results and the worked examples drawn from them.
Until it does, treat every gate in §1.6 as **not yet run**, and note that an unrun gate is not a
passed one. The one measured figure quoted anywhere in this document is the bus-efficiency example
in §2.3, and its provenance is stated there: archived captures from an earlier one-wire rig, not a
run of this instrument.

---

## 7. Sources

**In this repository:**

- `diagnostic-tests/SD_bus_capture.spin2` — the capture vehicle. Its header block is the authority
  on its arms and their exclusions, and is kept current with the code.
- The SD Physical Layer specification (see `DOCs/Specs/README.md` for where to download it), for the byte-framing rule of §2.4.

**Propeller 2 documentation** — every P2 fact in this document is taken from the P2 Knowledge Base
rather than from recall, because a wrong pin number here costs a reader their board:

| Fact | Source entry |
|---|---|
| Streamer mode encoding; the config nibble is fully fixed at 8 pins and wider; compose with `\|` not `+` | `p2kbArchModesReference` |
| The 32-pin group selector in D[22:20] and its 8-pin granularity | `p2kbArchPinSelection` |
| One sample per system clock is the streamer's ceiling (`SETXFRQ $8000_0000`) | `p2kbArchNcoTiming` |
| `XCONT` buffers the next command to execute on final NCO rollover, continuing phase | `p2kbPasm2Xcont` |
| `WAITXFI` fires when the streamer runs out of commands — **not** when a clock stops | `p2kbPasm2Waitxfi` |
| Smart-pin A/B input selectors reach only relative −3..+3 | `p2kbPasm2Wrpin` |
| Schmitt thresholds 1.65 V / 1.35 V; input path pad → buffer → synchroniser, 2–3 clocks | `p2kbArchIoPinTiming` |
| `DEBUG_PIN_TX` defaults to 62 and must be 62 for debug windows; `DEBUG_PIN_RX` defaults to 63 | `p2kbSpin2SpecialConfigurationSymbols` |
| The hub FIFO's two roles are mutually exclusive; FIFO instructions are forbidden in hub-exec | `p2kbArchFifo` |
