# Export failures — the whole symptom set, 2026-09-07

**What this is.** The symptom collection that should have preceded every hypothesis in `«#182»`
and never did. Gathered mechanically from all 180 `tools/logs/SD_bus_capture_*.log`, of which
**26 carry a capture block**: 17 complete, 9 truncated.

⛔ **It supersedes the causal reading in `EXPORT-HANG-FAILURE-SHAPE-2026-09-07.md` §5 and the
candidate framing in `«#182»`.** Both are wrong in ways named in §5 below. The measurements in the
older document stand; its interpretation does not.

**Method.** `defect-fixing` §1 — *collect every symptom before forming any theory; the pattern
across several side effects points more directly than any single symptom.* Stephen names the
operation **triangulating from the system's symptoms**. It was written down and it was not run;
see §6.

---

## 1. The set

| # | symptom | runs | evidence |
|---|---|---|---|
| **S1** | **Export truncates** | **9 of 26** | stop points **11, 12, 148, 259, 588, 886, 966, 1594, 1701** — nine events, **nine distinct points**, no clustering |
| **S2** | **Empty record emitted** | 1 (`260903-180635`) | seq `2D9`: a debug record carrying **only the harness prefix**, 32 bytes, nothing after it — same millisecond as the record before |
| **S3** | **Stale record emitted** | 1 (`260831-221628`) | seq `521` emitted **twice, byte-identical** (payload and CRC); seq `522` never emitted; sequence resumes correctly at `523`. ⭐ **In a run that COMPLETED** |
| **S4** | **Payload characters destroyed** | 1 (`260903-180635`) | onset line **666**, persists to the last line emitted; 7 020 of 7 040 characters at one quartet position |
| **S5** | **Lone garbage records** | 1 (`260905-200050`) | **574 records** of 1–3 non-ASCII bytes each, ~95 ms apart, spanning 52 s — in a run that truncated at 259 |
| **S6** | *(negative)* | 17 complete runs | **zero** payload corruption, ever |

**Nine truncations to one corruption event.** Every hypothesis in `«#182»` addressed S4.

---

## 2. ⭐ What the collection says that no single symptom did

**S2 and S3 are the same fault.** In both, the bytes handed to the transmitter were **not what the
cog had just assembled** — once *stale* (the previous record re-sent), once *empty*. That is not
memory corruption. It is a hand-off failure at the boundary where `capEmitLine()` gives `capLine`
to the debug transmitter and the cog immediately begins overwriting it for the next record.

**S1, S2, S3 and S5 are all that one boundary**, in four states: **stale, empty, garbage, stopped.**
Truncation is the terminal case, not a separate disease.

⛔ **S3 occurred in a run that completed and passed its own trailer CRC-32.** So the fault can occur
with neither truncation nor corruption, and it is invisible to every integrity check the format has
except the sequence — which caught it. That is the sequence field earning its place.

---

## 3. ⛔ A CLAIM I MADE AND RETRACTED THE SAME DAY

I cited `p2kbArchDebugInterrupt`'s limitation — *"Debug can disrupt streamer operations.
Workaround: disable debug when using streamer"* — as though it applied here. **It does not, and
Stephen caught it.** The capture and the export are **strictly sequential, by design, for exactly
this reason.** Verified across every export path:

| path | capture cog stopped before the export? |
|---|---|
| `go()` main flow | `waitCapture()` at `:2403` COGSTOPs at `:3420`; export at `:2546` ✅ |
| `ARM_AT_INIT_CLOCKS` | `runInitClockCapture()` calls `waitCapture()` at `:5235`, returns, then export at `:2322` ✅ |
| `CERT_EXPORT` | `certFill()` fills `capBuf` **by arithmetic** — no capture cog is ever launched ✅ |

⭐ **The lesson is not "check P2KB" — I did check it.** It is that an authoritative quotation
applied without verifying its **precondition** is still a borrowed claim. The design had already
closed that door and I reopened it on paper.

⭐⭐ **What IS true from the same source, and it is about debug rather than the streamer:**
`DEBUG_COGS` (`p2kbSpin2SpecialConfigurationSymbols`) is an **8-bit mask, bit N = cog N, default
`%1111_1111`** — *"if a cog's bit is clear, debug() statements running on that cog will NOT produce
output, even if the code was compiled"*, and it is listed as *"useful for reducing debug overhead
in multi-cog applications."* ⛔ **It is set NOWHERE in this tree**, so every run we have ever taken
gave all eight cogs debug capability. This vehicle runs three cogs; only one ever emits. Added as
`-D DEBUG_COGS_MAIN`.

## 3b. ⛔⛔ THE ATTRIBUTION GAP IN EVERYTHING ABOVE

**Every symptom in §1 was observed by comparing the DECODED LOG against what the producer was
supposed to emit.** That comparison merges four segments into one verdict:

> P2 emit → USB/serial link → `pnut-term-ts` decode → `run_test.sh` sanitiser → log file

Stephen has ruled the decode lossless, and the sanitiser is measured (`CTRL_SET` is control bytes
only). ⛔ **But nothing we own separates the P2's emit from the link.** So when §2 says *"the bytes
handed to the transmitter were not what the cog had just assembled"*, that places S2 and S3 at the
**producer** on evidence that cannot put them there. Read §2 as *"the bytes that reached the log
were not the ones the rule predicts"* until D6 below says which segment.

⭐ A HYPOTHESIS ALREADY IN THE SOURCE that I walked past, and it is measured rather than argued
(`SD_bus_capture.spin2`, the comment above the main export call): *"ARM 1 moved 2 390 lines in
4.762 s = 1.99 ms per line. The A limb ran ELEVEN LINES AT THE SAME ~2 ms CADENCE and then
stalled... What differs between the arm that finished and the arm that did not is not the export at
all — it is HOW MUCH WAS PRINTED BEFORE IT: `CERT_EXPORT` carries 93 DEBUG records, `EXPORT_CAP`
carries 208."* **The export does not decelerate; it hits a wall.** ⚠ And its own counter-evidence:
nine truncations at nine **distinct** points argues against a fixed cumulative ceiling, which would
stop in the same place every time. Both halves are recorded.

## 4. ⛔ What is UNDECIDABLE from this evidence, and why more captures cannot fix it

S4's destroyed characters sit at quartet position 3 mod 4 — 7 020 of 7 020 in one bucket. Two
readings predict **identical output**:

- **alphabet index 31 is corrupt** — `capB64Alpha[31]` is `'f'`, so every read of that slot emits a
  bad byte; or
- **every 4th byte of the emitted string is corrupt** — position 3 of the payload lands at line
  offset 20, which is ≡ 0 mod 4.

Every one of the 220 corrupted lines is the **constant `$DF` run**, whose base64 is `39/f`
repeating. In that data, *"index 31"* and *"position 3"* are the same characters. **No line in any
log distinguishes them**, and no further capture can, because the discriminator requires payload
content that puts other values at that position.

⭐ **This is the single strongest argument for a purpose-built transmitter**: content that sweeps
all 64 alphabet indices separates the two readings in one run. Capture data never will.

⚠ Supporting fact for either reading: **`capB64Alpha` sits in a block of string constants that
nothing in the program ever writes.** A stray write there is not an overflow from a neighbour — it
is something computing a wrong address.

---

## 5. ⛔ Corrections to the record

1. **"A transient that heals itself" — FALSE, and it was mine.** The corruption runs from line 666
   to line 886, which is simply where the transcript **stops**: no `[[CAP-END]]`, no
   `[[CAP-DONE]]`, 886 of 2 390 lines. Nothing healed. I mistook the end of the log for the end of
   the corruption, and built an argument about "losing both edges of a transient" on top of it.
   ⭐ Stephen's objection — *nothing rewrites a table back, so a transient is not believable* — was
   correct, and the data says there was no transient. His challenge **strengthened** the persistent
   -damage reading rather than weakening it.
2. **"Position 3 mod 4 = the top byte of each long = long-strided writes" — FALSE.** The
   position-locking is a property of the constant `$DF` data, not a stride signature. It would have
   sent us hunting a DMA overrun that is not there.
3. **"Mode C and Mode S are two faults; a cause for one need not explain the other" — NOT
   ESTABLISHED.** It was inferred from *corrupted vs. not corrupted* and overlooked that
   **truncation is common to both**. Nine truncations; one of them also corrupted.
4. **`«#182»`'s original `f` signature was RIGHT.** The refutation that struck it compared 7 020
   U+FFFD against 2 580 surviving `f`s, which is not the test. ⚠ And my "restoration" reached the
   right verdict by the wrong mechanism — see correction 2.
5. **`guard=intact` in every header means only that the STREAMER stayed inside `capBuf`.** It is
   sampled once, before the first line is emitted, and `capGuard` sits on the wrong side of
   `capStack` to see a stack overflow at all. Closed in `b119ef9`.

---

## 6. ⭐ Why the collection was never gathered

`«#182»` is a well-written task. It hands over seven candidates, A–G, with three already refuted
and a named prerequisite. **A candidate list looks like the output of symptom collection. It is
not.** Receiving hypotheses feels like being further along than you are, and it skips the step that
would have shown the hypotheses were aimed at the 1-in-26 outlier while nothing watched the 9-in-26.

All seven candidates address *"the export failure"* — **singular**. The plan never distinguished
truncation from corruption, so inheriting the candidates meant inheriting a symptom set of one.

⛔ A well-specified task record makes this **more** likely, not less. Recorded in `.claude/doctrine-overlay.md`, *Instantiates D1 — a candidate list is not a symptom set* (was CLAUDE.md P1 before the 2026-09-11 doctrine split).

---

## 6b. ⛔⛔ THE 35% FAILURE RATE IS WRONG, AND SO WAS MY DEFENCE OF IT

**Raised by the bench at crossing 35 and adjudicated here, because it was mine to answer.** Their
question: either something changed and 35% is stale, **or the historical baseline over-counted
independent failures** — crossing 34 showed a truncating run *arms the state that breaks its
successors*, so any run sitting downstream of a truncation was never an independent sample.

⛔ **They also flagged that I had blocked that reading with an unverified claim** — that the 26
baseline runs were each first-after-a-power-cycle. **I had not checked it, and it does not hold.**
`rig-state:121` documents *fourteen power cycles* in **session 146 alone**; the baseline spans ten
days across many sessions, and **no capture log records a power cycle at all**, so the collection
regime is not recoverable from the artifacts. I asserted a fact that cannot be verified and used it
to rule out a hypothesis. That is the same failure this document's §6 is about.

### What the artifacts actually say — all 40 capture runs with a block

| measure | value |
|---|---|
| all runs / failures | **40 / 10 = 25.0%**, not 35% — today's twelve clean runs moved it |
| failures sitting **directly downstream of another failure** | **4 of 10** — `60828-173223`, `60831-215716`, `60831-220817`, `60906-231449` |
| rate with those four treated as contaminated | **6 / 36 = 16.7%** |

⭐ **So the honest range is 17–25%, not 35%**, and the upper end still contains samples we now know
can be non-independent. ⚠ Whether a power cycle intervened in those four gaps (6.7, 11, 69 minutes)
is unknown and unknowable from the logs — so this bounds the rate rather than settling it.

### ⭐⭐ AND A PATTERN THAT MAY MATTER MORE THAN THE RATE

Splitting every run by how long the rig sat idle before it:

| | failures / runs | rate |
|---|---|---|
| after a gap **> 1 hour** | 5 / 12 | **42%** |
| after a gap **< 1 hour** | 5 / 27 | **19%** |

⭐ **Failures skew heavily toward the first run after the rig has been sitting.** That is consistent
with crossing 35's twelve back-to-back completions and with crossing 33's four, and it is a
completely different shape from "a memoryless per-line hazard".

⛔ **NOT UPGRADED TO A FINDING.** n = 12 and 27, the runs are heterogeneous in arm and vehicle
vintage, and idle time is confounded with everything a human does between sessions — including the
power cycles we cannot see. ⭐ But it is directly testable and cheap: **the first run after a
deliberate idle, against a back-to-back run, on the same build.**

### What this costs the argument built on 35%

⚠ The case that transport reliability is a **prerequisite** rested partly on a 35% tax making a
20-capture suite unpriceable. At 17–25%, concentrated on first-run-after-idle, that suite may be
far cheaper than argued — **and the mitigation may be procedural (warm the rig) rather than a fix.**
⛔ The argument is not withdrawn: an unattributed fault in the offload path is still a defect, and
`«#182»` still requires a named cause. But **the urgency arithmetic was overstated and it was
overstated by me.**

## 7. The discriminating observations, pre-registered

⛔ None of these is *"run it until it fails."* Each names what it separates.

| # | observation | separates |
|---|---|---|
| **D1** | Standalone transmitter: no card, no streamer, no capture buffer, no SD driver | If S1/S2/S3/S5 **persist** → the fault is in the emit path or host chain. If they **vanish** → it is in what was removed |
| **D2** | Same transmitter, content sweeping all 64 alphabet indices | **Settles §4** — index-31 vs. every-4th-byte, in one run |
| **D3** | Same transmitter, one arm waiting for transmit completion between records | If S1–S5 vanish → the `capLine` hand-off race is confirmed and the fix is in the emit path |
| **D4** | Post-export stack guard and watermark (`b119ef9`, already built) | Whether the capture cog's 64 longs are anywhere near their wall |
| **D5** | Records carrying the same bytes in **hex and base64** side by side | Table/encoder fault vs. wire fault, per record. The current format has this by accident — hex framing stayed clean through all 220 corrupted lines, which is what rules out the wire |
| **D6** | ⭐⭐ `pnut-term-ts -u` — the **USB-level TX/RX byte dump**, wired through `run_test.sh` as `-u` | **THE ATTRIBUTION GAP IN §3b.** It splits the chain in the middle: *rule vs. USB bytes* = producer; *USB bytes vs. decoded log* = host chain. Available on every arm, costs a character |
| **D7** | `-D DEBUG_COGS_MAIN` (`%0000_0001`) against the default `%1111_1111` | Whether the **other cogs' debug capability** is involved at all. One constant, one rebuild; a null result removes a candidate rather than leaving it open |

### ⭐ What D6 settles, per symptom — pre-registered

| symptom | USB dump shows | verdict |
|---|---|---|
| **S1** truncation | bytes continue past the last logged line | host chain stopped, not the P2 |
| | byte stream stops too | the P2 stopped, or the link died — and *mid-record vs. at a record boundary* further splits those |
| **S2** empty record | a bare CR/LF on the wire | the P2 emitted an empty string |
| | the full record on the wire | the host chain lost the payload |
| **S3** stale record | the same bytes twice | the producer sent it twice |
| | once only | the host chain duplicated it |
| **S4** corruption | a non-ASCII byte at that position | producer-side — **and it names the byte, which we do not currently have** |
| | `f` on the wire | the corruption is host-side decode ⛔ which would contradict the losslessness ruling, so it is a large finding either way |
| **S5** garbage | what those bytes actually are | — |

⭐ **And the TX side makes a candidate visible that nothing else could:** flow control, a break, or
host-side buffer behaviour during a continuous 2 Mbaud burst. Host-side overrun would fit truncation
at varying points and a dropped record, and it is invisible in every observation taken so far.
⚠ It would not obviously produce a **byte-identical duplicate**, so S3 still points elsewhere.

⭐⭐ **Run the soak (§D1) WITH `-u` and there are three independent views of every record** — the
rule, the wire, and the log. Two comparisons, and between them the fault is bracketed to one
segment of the path. That is the complete triangulation, and none of it needs a card.

⭐ **D1, D2, D3 and D5 are one vehicle.** That is the next build, and none of it needs a card.
