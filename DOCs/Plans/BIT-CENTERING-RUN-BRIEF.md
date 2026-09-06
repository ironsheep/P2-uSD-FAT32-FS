# Bit-Centering Campaign — Bench Run Brief

**Purpose: stop mapping pass/fail bands and start measuring the physics.** Every phase result this project holds is a pass/fail map — *which pad passes*. This run measures *where the data edge actually sits*, in sysclks, per card, on both bus directions, and separates the two variables (`hp` and bit rate) that every prior measurement confounded.

**Date authored:** 2026-08-25 · **Baton:** container · **Driver:** `b868f7b`, frozen — **no driver change is committed until this run returns.** A second run is anticipated and provided for (§9).

---

## 1. The three questions

**Q1 — Why is the stage-4 read band displaced by exactly half a bit period?**
Three stage-4 cards, three silicon keys, two MIDs, two vendors, band identical cell for cell at delay 6–12, against negotiating cards at 2–8. Bit period at hp=4 is 8 sysclks; the displacement is **exactly 4**. Half a bit period is the signature of a clock-edge relationship, not of per-card variation. Session 39 recorded it as *"an observation, not a mechanism."* This run makes it a mechanism or kills the idea.

**Q2 — Is the phase residue a function of `hp`, of bit rate, or of both?**
Our four residue measurements each come from a different `hp` **and** a different rate:

| hp | Residue | Rate it was measured at |
|---|---|---|
| 4 | 2 | 43.75 MHz |
| 5 | 4 | 35 MHz |
| 7 | 1 | 25 MHz |
| 14 | 8 | 12.5 MHz |

`SPI-PHASE-MARGIN-API.md` concludes "no formula fits them that is worth trusting." **That conclusion is forced by the confound, not by the physics.** §3 separates them.

**Q3 — Do the read centre and the write centre track each other?**
`align_delay` and `tx_align_delay` are both WAITX pads in sysclks, so they are directly commensurable as phase. If they move together across `hp` and rate there is **one** bit-timing relationship and the two pads are projections of it — a model. If they move independently, they must always be measured separately, and that finally explains the missing formula.

**Underneath all three:** we have never computed *where centre is* as a quantity. §6 makes centre-and-margin the reported unit, not a band.

---

### ✅ Q3 IS ANSWERED — 2026-08-26, session 74. **THE TWO SIDES DO NOT TRACK. THEY ARE DIFFERENT MECHANISMS.**

**Measured on the Gigastone Camera Plus 64GB violet `$0000_0F14`, all four rates negotiated:**

| rate | passing band | interior failures |
|---|---|---|
| 25.000 MHz | `[-8..2]` | 0 (11 / 11) |
| 31.250 MHz | `[-8..3]` | 0 (12 / 12) |
| 37.500 MHz | `[-8..3]` | 0 (12 / 12) |
| 43.750 MHz | `[-8..4]` | 0 (13 / 13) |

**The read side is ONE CONTIGUOUS WINDOW. No teeth, no periodicity, no interior failures at any
rate** — against a write side that showed **periodic teeth at every rung with period exactly equal
to `hp`.** The shipped read pad (offset 0) sits inside all four bands with 2–4 sysclks of headroom
above and at least 8 below.

**⭐ AND THE UPPER EDGE IS FLAT IN NANOSECONDS WHILE VARYING IN SYSCLKS** — 10.0, 12.0, 10.0, 11.4
ns for edges of 2, 3, 3, 4 sysclks. **By this campaign's own test (§13.1) that makes the read-side
limit a FIXED TIME CONSTANT of about 11 ns, not a phase.** The write side's teeth are
phase-locked to `hp`; the read side's limit is not. **They are not projections of one relationship
— Q3's second branch is the true one, and it is why no single formula ever fit.**

**⛔ Scope, stated honestly:** only the **upper** edge is a measurement. The instrument correctly
withheld the lower edge as a sweep limit, so **the band widths above are lower bounds** and are not
reported as measured. Failures above the edge are `E_IO_ERROR`, not declines.

**What this settles for the driver:** the defect is **TX-specific**, so the per-`hp` write pad is
the whole fix and the read pad does not move. **That keeps the change to one table with one
non-default entry** — the outcome we hoped for and did not assume.

**⚠ What it does NOT settle, and why:** the brief asked whether the read pad is on a tooth at
`hp = 5`, and briefed the four arms as `hp = 4/5/6/7`. **They are all `hp = 4`** — a high-speed
sweep floors there at every practical sysclk, so the arms vary **bit rate**, not `hp`. *That
instrument cannot ask the `hp` question in high-speed mode at all.* `-D STD_SPEED` can, because at
standard speed `hp` does track sysclk. **Queued, and it requires the P61→P55 jumper REMOVED** — a
stub perturbs exactly the quantity a phase sweep measures.

---

## 2. Where production actually sits today

Derived from data already in the run notes. This is the baseline the run must confirm or overturn.

**READ, hp=4, bit period 8 sysclks:**

| Class | Band (delay) | Centre | Half-width | Production `delay=4` | Proposed `+3` → delay 7 |
|---|---|---|---|---|---|
| Negotiating | 2–8 | **5** | 3 | −1, margin 2 | +2, **margin 1** |
| Stage-4 | 6–12 | **9** | 3 | **−5, two cells OUTSIDE the band** | −2, **margin 1** |

**WRITE, sawtooth period `hp`:**

| hp | Losing phase | Safe centre | Production pad 4 |
|---|---|---|---|
| 4 | ≡2 (mod 4) → 2, 6, 10 | **4** | ✅ exactly centred, margin 2 |
| 5 | ≡4 (mod 5) → 4, 9 | **6–7** | ⛔ **ON the loser**, margin 0 |
| 7 | ≡1 (mod 7) → 1, 8, 15 | **4–5** | ✅ centred, margin 3 |

**`+3`'s one-cell margin is arithmetic, not luck.** Two populations whose optima are half a period apart, each band 7 wide in an 8-wide period: their intersection is necessarily near both edges. That is why the margin did not improve as cards were added.

---

## 3. ⭐ The grid — the axis we have never drawn

`hp = ceil(sysclk / 50)` for a 25 MHz target. Four sysclks give four different `hp` values **at exactly 25.000 MHz**:

| Arm | sysclk | Mode | `hp` | Rate |
|---|---|---|---|---|
| **F** | 200 MHz | standard | **4** | 25.00 MHz |
| **D** | 250 MHz | standard | **5** | 25.00 MHz |
| **E** | 300 MHz | standard | **6** | 25.00 MHz |
| **C** | 350 MHz | standard | **7** | 25.00 MHz |
| **B** | 250 MHz | high speed | **4** | 31.25 MHz |
| **A** | 350 MHz | high speed | **4** | 43.75 MHz |

Read the two axes out of it:

- **Constant rate, varying `hp`:** F, D, E, C — four `hp` values at *identical* 25.000 MHz. If phase depends on `hp`, these differ. If it depends on rate, **all four are identical**.
- **Constant `hp`, varying rate:** F (25.00), B (31.25), A (43.75) — three rates at `hp=4`. If phase depends on rate, these differ.

**One run answers Q2 outright.** No prior measurement could, because no prior measurement held either variable still.

**Arm E also fills a real hole — and the hole is narrower than it was.** `hp=6` is the standard-speed rung for every sysclk from 251–300 MHz, and **its PAD MAP has never been measured.** ⚠ It is no longer true that `hp=6` has never been measured *at all*: round 77 (crossing 26) ran `SYSCLK_300` / `hp=6` clean and measured its **interval cell** — `R1`, `t_entry`, `t_exit` — landing exactly on the trend its neighbours set. That is a **different measurand**, banked in [`../Research/SD-SEAM-SCALING-LAWS.md`](../Research/SD-SEAM-SCALING-LAWS.md) §4. ⛔ **Arm E is still needed for the pad map**; do not read round 77 as having collected it.

### 3.0 ⛔ PIN THE SAMPLE MODE — the driver changes it inside our own row

**Found in source while answering §10.1; it would have invalidated the constant-rate row.**

`pre_edge_threshold` defaults to **5** (L888), and in auto mode the driver selects **pre-edge (`%0_00111`) when `hp <= threshold`**, on-edge (`%1_00111`) otherwise (L3096, L3661, L7731). So across the constant-rate row:

| Arm | `hp` | Auto sample mode |
|---|---|---|
| F | 4 | **PRE-edge** |
| D | 5 | **PRE-edge** |
| E | 6 | **ON-edge** |
| C | 7 | **ON-edge** |

**The mode flips between D and E — in the middle of the row we are using to isolate `hp`.** Run it as-is and a discontinuity there is uninterpretable: `hp`, or the auto-switch, and no way to tell which. That is precisely the confound this grid exists to remove, reintroduced by a default.

**Requirement: every arm pins the sample mode explicitly via `debugSetSampleMode()`, and the run sheet records which mode each cell used.** Run the constant-rate row **twice** — once pinned ON-edge, once pinned PRE-edge. That converts the confound into a *measured axis*: the difference between the two passes **is** the sample-mode contribution, at every `hp`, at constant rate.

It also feeds §5 directly — the sample-mode hypothesis then has four `hp` values of evidence instead of one.

**Arm D is the exposure:** `hp=5` at 25 MHz is the legal, in-spec standard rung for sysclk 201–250, and our shipped pad 4 is the measured losing phase there.

### 3.1 The free control hiding in arm F

At **sysclk 200, high speed and standard speed are the same rung** — `hp=4`, 25 MHz, both. So run F **twice**: once standard, once after a successful CMD6.

Identical `hp`, identical rate, **only the card's output-timing mode differs.** The SD spec changes card output timing in high-speed mode (§7.2.14, "same as SD mode"). If the band shifts between F-STD and F-HS, **the card's high-speed output timing is a mechanism candidate for Q1** — and it costs one extra build on a card already seated.

### 3.2 And it tests stage-4 directly

A stage-4 card at sysclk 200 attempts high speed at **25 MHz**, not 43.75. If it now negotiates, stage-4 is **rate**-dependent. If it still fails at hp=4/25 MHz, stage-4 is **phase**-dependent and the rate is irrelevant. That is a one-build, one-bit answer to a question three sessions have circled.

---

## 4. ⭐ New instrument — `SD_bus_capture.spin2`, a streamer logic analyser

⚠ **Instrument reference updated (2026-08-27).** The sections below (4.1, 4.2) describe the instrument
as it stood when this brief was authored: a single SCK mirror jumpered onto the direct-read capture,
8 pins at base 56. **That design is superseded.** The instrument is now the four-mirror harness of
`FOUR-MIRROR-CAPTURE-DESIGN.md` §15: all four signals are mirrored through 100 Ω stubs onto their own
landing pads — `P58→P48` (MISO), `P59→P49` (MOSI), `P60→P50` (CS), `P61→P51` (SCK) — captured 8-pin
at **base 48**, not the one-wire rig at base 56. `diagnostic-tests/SD_bus_capture.spin2` implements
this current shape; the certification gates are §15.11 there, not §4.2 here. The reasoning below is
retained because the four-pin-mode caution it worked out (§4.1) is the same class of bug that
recurred and was fixed in `FOUR-MIRROR-CAPTURE-DESIGN.md` §15.6 — but do not build from this section;
build from `FOUR-MIRROR-CAPTURE-DESIGN.md` §15.

**This is the instrument that turns phenomenology into physics.** All values below are P2KB-verified, not recalled.

The P2 streamer has a **4-pin capture mode**, and our bus is four consecutive pins:

| Pin | Signal |
|---|---|
| P58 | MISO |
| P59 | MOSI |
| P60 | CS |
| P61 | SCK |

### 4.1 ⛔ The 4-pin mode is WRONG here — our pins straddle a group boundary

**Caught before any code was written; recorded because it is the exact failure class this instrument must be built to resist.**

`p2kbArchPinSelection` describes the same bits two ways: a *sub-pin selection* field `D[19:17]` whose 4-pin table offers only **4-aligned groups** (0–3, 4–7, 8–11 …), and a *pin base* formula `pin_base << 17`. Under the aligned reading, **P58–P61 spans two groups** — 56–59 and 60–63.

A 4-pin capture based at 58 would therefore capture **56–59**: MISO and MOSI, silently **dropping CS and SCK** — the two channels every measurement here depends on. It would have produced plausible, well-formed, meaningless data.

**Therefore: 8-pin capture at base 56.** The 56–63 group contains all four signals; extract bits 2–5.

```
X_8P_4DAC2_WFBYTE  = $E006_0000   ' 8 pins -> WFBYTE   (p2kbSpin2StreamerSymbols)
X_WRITE_ON         = $0080_0000   ' enable WRFAST
mode := $E086_0000 | (56 << 17) | sample_count
SETXFRQ ##$8000_0000              ' 1:1 -- "every clock cycle" (p2kbArchNcoTiming)
```
One byte per sample, 8 pin states. 2 KB hub = 2048 samples = 5.85 µs at 350 MHz.

**This encoding is still ASSERTED, not proven.** §4.2 is why that is acceptable.

**Sysclk-rate capture of all four SPI wires into hub RAM.** At 350 MHz that is 2.857 ns per sample — and since the pad we tune *is* measured in sysclks, the capture resolution exactly matches the resolution of the phenomenon. 8 samples per bit at hp=4.

**Why the measurement is valid.** `p2kbArchIoPinTiming` gives the input path 2–3 clocks of synchronization latency — but that latency is **common to all four channels**. We are measuring SCK-edge-to-MISO-transition, a *relative* delay, so the common offset cancels. Absolute timing is offset; relative timing is exact.

**Sizing:** 4 bits/sample, 8 samples per long. 2 KB of hub = 4096 samples = 11.7 µs at 350 MHz ≈ 64 bytes of SPI traffic at 43.75 MHz. Ample to characterise the eye; a whole sector is neither needed nor affordable.

**What it outputs, per card and arm:**

| Quantity | How |
|---|---|
| **SCK→MISO launch delay**, in sysclks | Edge-find SCK, edge-find MISO, difference. **The physical quantity Q1 is about** |
| Data-valid window (eye) width | Distance between MISO transitions either side of the sampling instant |
| Where our sampling instant sits **inside that eye** | The centring question, measured directly rather than inferred from pass/fail |
| SCK duty and period in sysclks | Confirms `hp` and catches smart-pin surprises |

⚠ **Custody rule — this instrument OBSERVES, it never drives.** Capture runs with pin output disabled; it records the bus while the *driver's worker cog* performs a normal transaction. This is Stephen's neighbour-pin principle applied to all four wires at once. It is **not** a test cog reading pins to infer card state — that error cost three sessions and is recorded in `feedback_never_touch_the_bus_directly`. Nothing here addresses the card; the driver does, exactly as it always does, and we watch.

**Trigger:** CS falling edge, then capture through the data-block start token and the first bytes of payload.

### 4.2 ⭐ PROVING GATE — the instrument identifies its own channels

**The encoding in §4.1 is a reading of documentation that contradicts itself. It is not trusted.** (Written up for the P2KB maintainers as `DOCs/Agent-Reports/P2KB-FINDINGS-STREAMER-PIN-SELECTION.md` — that directory is gitignored by design, so the report is hand-delivered rather than tracked.) The instrument therefore **discovers** its channel mapping from known-truth signatures rather than asserting it:

| Signal | Signature it must exhibit | Ground truth |
|---|---|---|
| **CS** | Low across the burst, high outside | The driver asserts it |
| **SCK** | Period exactly `2 × hp` sysclks | The driver's own clock config |
| **MOSI** | Decodes to `$40 $00 $00 $00 $00 $95` | CMD0 is a fixed byte string |
| **MISO** | Decodes to the card's R1 | Cross-checked against the driver's reported R1 |

**Proof arms, all read-only, any card, run before the campaign:**

| Proof | Passes when | Establishes |
|---|---|---|
| **PROOF-0** | Each of the four signatures is found on exactly one captured bit | Channel map, and the mode word by implication |
| **PROOF-1** | Measured SCK period == `2 × hp` sysclks | Time base and sample rate |
| **PROOF-2** | MOSI decodes to the CMD0 byte string | Bit order, framing, trigger placement |
| **PROOF-3** | MISO R1 matches the driver's own reported R1 | The receive channel carries real card data |
| **PROOF-4** ⭐ | A deliberately wrong base produces **garbage**, and the report says so | **The detection path can fail** |

**PROOF-4 is not optional.** Round 5 of this campaign ran ~336 write cells with zero failures and had to run two deliberately-broken cells before the green grids counted as evidence. A channel map that has never failed is not yet known to be capable of failing.

**If PROOF-0 disagrees with §4.1, that is a successful run, not a failed one** — the report names which captured bit carried which signature, and the encoding is corrected from data. Expect one or two bench round-trips here; budget for them. **No §3 grid result is interpreted through an unproven capture.**

---

## 5. The sample-mode arm — Q1's sharpest test

MISO is configured `P_SYNC_RX | P_PLUS3_B` with `%1_00111` (ON-edge). `debugSetSampleMode()` exists.

`CLAUDE.md` forbids flipping sample modes "to see if it helps." **This is the permitted form: a stated hypothesis with a predicted magnitude, measured in both limbs.**

> **Hypothesis:** the stage-4 read band's displacement is a sampling-edge relationship.
> **Prediction:** flipping to PRE-edge moves the band by **exactly 4 sysclks at hp=4** — half the bit period. Not 3, not 5.

| Result | Reading |
|---|---|
| Stage-4 band moves 6–12 → 2–8, negotiating band unchanged | ⭐ **Mechanism found.** The correction is the edge, and `+3` is a workaround we would have shipped |
| **Both** bands move by 4 | The edge is a global property, not the discriminator. Q1 stays open, and the capture data in §4 becomes the primary evidence |
| Neither moves, or moves by ≠4 | Sampling edge is not the mechanism. Kills the hypothesis cleanly |

Run on **one stage-4 card and one negotiating card** — both limbs, per `feedback_measure_both_limbs_before_shipping`. Measuring only the stage-4 limb is exactly how we would back into a wrong answer.

---

## 6. Reporting unit: centre and margin, never a bare band

Both existing instruments report bands and a "suggested default," and session 39 found the defect that follows from it — `SD_tx_phase_shmoo` printed `SUGGESTED DAT DEFAULT: 16 (band center)` where 16 was the centre of the *sweep range*, from unmeasured limits.

**Specification for every sweep in this campaign:**

1. Report **centre**, **half-width**, and **production's signed distance from centre** — not just a pass band.
2. **Never emit a derived value whose inputs touched a sweep limit.** If a band touches either limit, print `UNBOUNDED — no tooth expressed within sweep` and **withhold the suggestion entirely**.
3. Sweep at least **two full periods** so recurrence confirms the sawtooth model rather than assuming it.
4. Print the raw per-cell verdicts alongside the derived numbers, so a reader can recompute.

This applies to `SD_tx_phase_shmoo`, `SD_hs_align_sweep`, and the new capture instrument.

---

## 7. Cards

**Screen empirically rather than trusting a roster.** The historical record says "two of three controllers share the residue" and "3 of 5 cards" without naming units, and I have not been able to reconstruct the roster. Rather than paper over that, **arm 0 identifies tooth-expressers on the bench**: one pad sweep over two periods per card, ~2 minutes each. A card that fails no cell expresses no tooth and is excluded from write arms — the Lexar Red is already known to be one, so the screen has a positive control for its own negative case.

| Class | Card | Silicon key | Role |
|---|---|---|---|
| **Stage-4** | Lexar Silver Plus **violet** `$300E_D10C` | `$AD_LX128_2.2` | Primary stage-4; the campaign's reference unit |
| **Stage-4** | Lexar **Blue** `$3449_0F1E` | `$C9_MSSD0_6.1` | Different MID/product/PRV, identical band |
| **Stage-4** | **Amazon Basics** `$3584_1E2E` | `$AD_USD00_2.0` | Third key, second vendor |
| **Negotiating** | Lexar **Red** `$3354_9024` | `$AD_MSSD0_6.1` | ⭐ **Near-matched pair with the Blue** — same product & PRV, different MID, opposite outcome |
| **Negotiating** | Gigastone Camera Plus `$0000_0F14` | `$12_ASTC_2.0` | Known tooth-expresser at hp=7; heavy write history, formattable |

**The Blue/Red pair is the most informative object in the drawer** — same product name, same PRV, different MID, opposite stage-4 outcome, bands differing by exactly half a bit period. Any mechanism we propose must explain that pair.

⛔ **`$0000_0E2F` (Gigastone Camera Plus 64 GB, unmarked twin) — NEVER FORMAT.** *Stephen, 2026-08-26:* **"That card can never be formatted."** Its on-disk state is the only evidence behind D1, and formatting destroys it. ✅ **Seating, read-only tests, and deliberately exercising the write-wedge ARE permitted and needed** — it is the only reproducer of *present-but-not-answering*, and writes do not land on it, which is what makes exercising it safe. ⛔ **Never seat the Kingston 2 GB — it heats when powered.**

⚠ *Corrected 2026-08-26 (Q3): this read "never seat" for `$0000_0E2F`. The axis is **format**.*

**Writes:** scratch LBAs 100_000 / 100_001 via `writeSectorRaw` only. No format call anywhere. Read arms and all capture arms are read-only.

---

## 8. Run order

Ordered so the cheapest kills land first and no seating is wasted.

| # | Arm | Cards | Read/Write | Answers |
|---|---|---|---|---|
| 0 | Tooth screen, 2 periods | all five | write | Who is eligible for write arms |
| 1 | **Sample-mode ×2**, read band, hp=4 in HS | violet + Red | read | **Q1 — the sharpest test** |
| 2 | **Bus capture**, arms A / B / F-STD / F-HS | violet + Red | read | **Q1 physics** + §3.1 + §3.2 |
| 3 | Read + write sweep, arm **D** (hp=5 @ 25 MHz) | tooth-expressers | both | The exposure; Q2 |
| 4 | Read + write sweep, arms **F, E, C** (hp 4,6,7 @ 25 MHz) | tooth-expressers | both | **Q2 — constant-rate row** |
| 5 | Read + write sweep, arms **A, B** (hp=4 @ 43.75, 31.25) | tooth-expressers | both | **Q2 — constant-hp row** |
| 6 | Blue + Amazon Basics on the best-discriminating arm | 2 cards | as above | Generality across keys |

Runs 1 and 2 are read-only and can go on any card including one-shots. Runs 3–5 write.

---

## 9. Pre-registered readings

Written **before** the run so no result gets a story fitted to it afterwards.

⚠ **Re-registered against the new rig (2026-08-27).** These readings were written against §4's
one-wire mirror (SCK only, base 56). The instrument is now the four-mirror harness of
`FOUR-MIRROR-CAPTURE-DESIGN.md` §15 — all four signals mirrored, capture base 48 (§4's note above).
The readings themselves do not change: every row here predicts an *outcome* (a band, a shift in
sysclks, a launch-delay direction), not a rig wiring detail, so nothing below needed rewording. The
"Capture shows…" row is measured on the four-mirror harness now, not the one-wire rig.

| Observation | Conclusion |
|---|---|
| F, D, E, C bands **identical** (constant rate, varying hp) | Phase is a function of **bit rate**. Every existing residue is one point on a curve; the per-`hp` table is the wrong shape entirely |
| F, D, E, C bands **differ**, A/B/F identical (constant hp) | Phase is a function of **`hp`**. A per-`hp` table is correct and now measurable in one pass |
| **Both** vary | Phase is a function of both. A 2-D table is required, and this run is its first two rows |
| Read centre tracks write centre across all arms | **One** bit-timing relationship. Derive one pad from the other; one knob's worth of physics |
| They diverge | Independent mechanisms. Explains the missing formula. Both must always be measured |
| Sample-mode flip moves stage-4 band by exactly 4 | ⭐ Q1 solved — correct at the edge, not the delay |
| Capture shows stage-4 cards launching MISO measurably later | Q1 solved physically — a card output-delay property, and `+3` is the right *class* of fix |

**A second run is expected.** If run 1 or 2 identifies a mechanism, the follow-up characterises the *correction* rather than the workaround, and the driver change waits for it. Nothing here is a commitment to ship `+3`.

---

### ✅ THE CONSTANT-`hp` ROW IS ANSWERED IN PART — 2026-09-06, crossing 25. **PHASE IS INDEXED BY `hp`, NOT BY CLOCK RATE.**

**Measured on the P2 Edge socket, full 29-row pad maps, `PERIODIC TOOTH ... NO EXCEPTIONS` on every row:**

| arm | `hp` | rate | failing pads | centre |
|---|---|---|---|---|
| **F** `SYSCLK_200` | 4 | 25.00 MHz | `2 6 10 14 18 22 26 30` | 4 |
| **A** `TX_HS` | 4 | **43.75 MHz** | ⭐ `2 6 10 14 18 22 26 30` | 4 |
| **D** `SYSCLK_250` | 5 | 25.00 MHz | `4 9 14 19 24 29` | 6 |

⭐ **At `hp=4` the tooth set is IDENTICAL at 25.00 MHz and 43.75 MHz** — same residue, same eight
pads, same centre — while `hp=5` gives a different residue, as it must. The band is a function of
`hp`. **A per-`hp` table is the correct shape.**

⛔ **TWO OF THREE CELLS, NOT THREE.** The constant-`hp` row registers F (25.00), **B (31.25)** and
A (43.75). **B was never run.** The conclusion rests on the F/A pair; ⛔ do not upgrade it to a
three-point result. On the sister limb the collection is **two of four**: F and D were mapped and do
differ, but **E and C were never run at 25.000 MHz**, so "F, D, E, C bands differ" is supported at F
and D only.

⚠ **One real difference survives the identical tooth set, and it is the failure MODE, not the
position:** the same pads report `WRITE-FAIL` at 25 MHz and `OTHER` at 43.75 MHz. Whether that
distinguishes two failure paths at one phase is open.

⛔ **A round-75 "weak signal" that contradicted this is REFUTED and must not be revived:** it
reported `pad=2` passing at `hp=4`/43.75 and failing at `hp=4`/25. With the full 29-row map `pad=2`
is a tooth at 43.75 MHz too. The earlier reading came from two `n=1` rows that were themselves
unstable.

Full hand-back: [`SOCKET-SHMOO-RUN-NOTES.md`](SOCKET-SHMOO-RUN-NOTES.md) ROUND 76 and its round-75
addendum; run order [`ROUND-16-RUN-SHEET.md`](ROUND-16-RUN-SHEET.md) crossing 25.

---

## 10. Container prerequisites — before the bench is asked for anything

1. ### ✅ The `-8` question — ANSWERED IN SOURCE. It is a sweep-order artifact, not an offset-path defect.

   **The driver is clean.** `effectiveAlignDelay()` (L10035) at hp=7 computes `7 + offset`, then `if delay < 2: delay := 2`. Offset −7 → 0 → 2. Offset −8 → −1 → 2. **Identical, as the bench said.** `align_delay_offset` is read nowhere else in the driver (only L10061/10063), and `debugSetAlignDelayOffset`'s guard is `offset < -8`, so −8 is accepted and stored normally. There is no boundary special-case anywhere.

   **The asymmetry is in the instrument.** `SD_hs_align_sweep.spin2` initialises the card **once**, above the loop, then per cell does `debugSetAlignDelayOffset` → `setSPISpeed(25_000_000)` → `attemptHighSpeed()`. So **each cell inherits the state the previous cell left**, and:

   - A cell that fails at **stage 2** (baseline) never switched — the card is still in default mode.
   - A cell that fails at **stage 4** (verify) *did* switch — the card is in high-speed mode and `setSPISpeed` must walk it back via `applyDefaultSpeedMode()`.
   - **The first cell has no predecessor at all** — it runs on a card fresh from `initCardOnly()`.

   `OFF_MIN = -8`, so **−8 is always the first cell**, always on a freshly-initialised card, on every run. Deterministic by construction — which is exactly why it reproduced 3 of 3.

   **The decisive test is one build:** add a `-D REVERSE` arm sweeping `OFF_MAX` → `OFF_MIN`.

   | Result | Reading |
   |---|---|
   | −8 still clears the baseline when it is **not** first | The offset value matters. Real finding; the offset path is not a pure function of the computed delay |
   | −8 fails when moved, and whatever is now first clears instead | **Sweep-order artifact.** The "anomaly" is the instrument's first-cell state, and it says nothing about the offset path |

   ⚠ **This escalates beyond the −8 cell.** If cell order matters at all, **every band this instrument has produced is potentially order-contaminated — including the `[2..8]` band that `+3` is derived from.** Band cells are all mid-sweep and share the has-a-predecessor property, so they are probably sound; but "probably" is not the standard we are applying to a constant with one cell of margin. **Run the reverse arm and require forward/reverse agreement cell-for-cell before `+3` is trusted.**

   **Instrument fix regardless of outcome:** re-initialise the card at the top of every cell, so no cell can inherit another's state. Costs run time, buys an unconditional guarantee. The reverse arm then becomes a permanent control rather than a one-off.

   Container-side; **no driver change.**
2. **Build `SD_bus_capture.spin2`** to §4.
3. **Rework both existing instruments** to the §6 reporting contract.
4. **Add the sysclk arms** (200/250/300/350 × standard/HS) as `-D` selected builds — `_CLKFREQ` is a CON, so each is its own binary.
5. **Resolve the planner/doc inconsistency** — `spi_clock_plan.py` reports hp=4's write pad `UNCHARTED` while `SPI-PHASE-MARGIN-API.md:246` records it measured on 2026-08-19.

All five are container-side, move no driver or roster SHA, and can proceed now.

---

## 11. Why this is worth the seatings

We are about to choose a phase constant with **one cell of margin on each side**, for a bus that our own knowledge base says needs tuning at high speed (`p2kbArchIoPinTiming`: *"sdcard_interface: high_speed: 50 MHz (with tuning)"*). Choosing it from pass/fail maps that confound `hp` with rate, without knowing why two card populations sit half a bit period apart, is how a workaround gets shipped as a design.

The P2 gives us a sysclk-resolution, four-channel capture of the exact bus, in the socket where no external analyser can reach. Not using it to answer a bit-timing question would be leaving the instrument in the drawer.

---

## 12. Build commands — every arm, verbatim

All compile clean as of `63f568d`. Run from `tools/`.

### Phase P — PROVE THE CAPTURE. Nothing below it is interpreted until these pass.

```bash
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D WRONG_BASE     # PROOF-4: MUST FAIL
```

Read-only, any card, one `readSectorRaw` of sector `$5A5A`. **Expect one or two round-trips here** — if PROOF-0 reports a channel map that disagrees with the predicted bits 2/3/4/5, that is the run working: it names which bit carried which signature and the encoding is corrected from that.

⛔ **If `WRONG_BASE` PASSES, stop.** The checks are vacuous and every green result from this instrument is meaningless.

### Phase O — the order control. Settles `-8`, and gates `+3`.

```bash
./run_test.sh ../diagnostic-tests/SD_hs_align_sweep.spin2 -D SD_DBG_HSPEED
./run_test.sh ../diagnostic-tests/SD_hs_align_sweep.spin2 -D SD_DBG_HSPEED -D REVERSE
./run_test.sh ../diagnostic-tests/SD_hs_align_sweep.spin2 -D SD_DBG_HSPEED -D REINIT
```

Stage-4 card (violet `$300E_D10C`). Read-only. **Compare forward vs reverse cell for cell.** Disagreement anywhere means the tool has an order dependency and every band it has ever produced — including `[2..8]` — is suspect.

### Phase Q1 — sample mode, both limbs

```bash
./run_test.sh ../diagnostic-tests/SD_hs_align_sweep.spin2 -D SD_DBG_HSPEED -D PIN_ONEDGE
./run_test.sh ../diagnostic-tests/SD_hs_align_sweep.spin2 -D SD_DBG_HSPEED -D PIN_PREEDGE
```

On a **stage-4 card and a negotiating card**. Prediction: if the displacement is a sampling-edge relationship the band moves by **exactly 4** at hp=4. Not 3, not 5.

### Phase Q2 — the grid. Sample mode pinned in every cell.

```bash
# constant-rate row: hp 4,5,6,7 all at exactly 25.000 MHz
for S in SYSCLK_200 SYSCLK_250 SYSCLK_300 ""; do
  ./run_test.sh ../diagnostic-tests/SD_hs_align_sweep.spin2 -D SD_DBG_HSPEED -D PIN_ONEDGE  ${S:+-D $S}
  ./run_test.sh ../diagnostic-tests/SD_hs_align_sweep.spin2 -D SD_DBG_HSPEED -D PIN_PREEDGE ${S:+-D $S}
done

# write side, same arms -- tooth-expressers only (arm 0 screens for them)
./run_test.sh ../diagnostic-tests/SD_tx_phase_shmoo.spin2 -D SYSCLK_250            # hp=5 @ 25.00
./run_test.sh ../diagnostic-tests/SD_tx_phase_shmoo.spin2 -D SYSCLK_200            # hp=4 @ 25.00
./run_test.sh ../diagnostic-tests/SD_tx_phase_shmoo.spin2 -D SYSCLK_300            # hp=6 @ 25.00, NEVER MEASURED
./run_test.sh ../diagnostic-tests/SD_tx_phase_shmoo.spin2 -D TX_HS                 # hp=4 @ 43.75
./run_test.sh ../diagnostic-tests/SD_tx_phase_shmoo.spin2 -D TX_HS -D SYSCLK_250   # hp=4 @ 31.25
```

### Phase C — the free controls (§3.1, §3.2)

```bash
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D SYSCLK_200               # F-STD
./run_test.sh ../diagnostic-tests/SD_hs_align_sweep.spin2 -D SD_DBG_HSPEED -D SYSCLK_200
```

At sysclk 200, high speed and standard are the **same rung** (hp=4, 25 MHz), so running both ways varies only the card's output-timing mode. And a **stage-4 card** here attempts high speed at 25 MHz rather than 43.75 — which says in one build whether stage-4 is a rate problem or a phase problem.

### Reading every transcript

Each instrument now prints `SYSCLK = nnn MHz` in its banner. **A `_CLKFREQ` change does not alter binary size**, so a `-D SYSCLK_*` that failed to take would otherwise be invisible. Check the banner against the arm you meant to run before trusting any cell.

---

## 13. ⭐ THE FIXED-DELAY MODEL — pre-registered before the next run

Session 41 collapsed the search space: **the phase sensitivity and the class split both live
inside CMD6 high-speed mode.** At 25 MHz standard, hp 4–7, both classes, all 25 offsets pass
with zero CRC retries — there is no band at all. Two controls fired in one session: the Red's
F-STD `[-8..16]` versus F-HS `[-8..2]` at *identical* hp, rate and card; and the stage-4 row
going bit-identical to the negotiating row once CMD6 is not entered.

So `"stage-4 card"` is not a card class. **It is a card's behaviour in high-speed mode only.**

### 13.1 Converting the bands to nanoseconds

Every session-40 cell ran `hp=4`, so the bit period was 8 sysclks throughout — but 8 sysclks
is a different *time* at each sysclk.

| sysclk | rate | ns/sysclk | stage-4 (sysclks) | **stage-4 ns** | Red (sysclks) | **Red ns** |
|---|---|---|---|---|---|---|
| 200 | 25.00 | 5.000 | 3–10 | **15.0** – 50.0 | 2–6 | 10.0 – **30.0** |
| 250 | 31.25 | 4.000 | 4–11 | **16.0** – 44.0 | 2–6 | 8.0 – **24.0** |
| 300 | 37.50 | 3.333 | 5–11 | **16.7** – 36.7 | 2–7 | 6.7 – **23.3** |
| 350 | 43.75 | 2.857 | 6–12 | **17.1** – 34.3 | 2–8 | 5.7 – **22.9** |

**The stage-4 lower edge is 15.0 / 16.0 / 16.7 / 17.1 ns.** In sysclks that same edge runs
3, 4, 5, 6 — a 100 % spread. In nanoseconds it is essentially flat.

**A quantity constant in TIME and variable in SYSCLKS is a propagation delay, not a phase.**
It reads as the card's DataOut launch time plus the board round trip.

### 13.2 What the model claims

- **Stage-4 cards** present data ~16 ns after the SCK edge. They need at least that much pad
  before the data exists to sample. Their band therefore *starts* at ~16 ns.
- **The Lexar Red** presents data fast enough that even the minimum pad works — its lower edge
  was unbounded at every rate.
- Production pins `delay = hp = 4` sysclks via the floor rule, which is **20.0 / 16.0 / 13.3 /
  11.4 ns** at sysclk 200/250/300/350. Against a ~16 ns requirement that is pass / marginal /
  short / short — the right shape for *"negotiates at 200 and 250, fails at 350."*

**And it explains why `+3` failed.** A sysclk-invariant CONSTANT cannot express a
sysclk-invariant TIME. No fixed offset can serve the range; the bench reached that conclusion
from the data and the model says why.

### 13.3 ⚠ The known imperfection, stated up front

The model **over-predicts failure at sysclk 300** by about one cell: production's 13.3 ns is
below the measured 16.7 ns lower edge, so the card should fail there — and it negotiates. The
bench independently hit the same one-cell discrepancy from the other direction. **This is a
hypothesis with a known defect, not a conclusion.** It is recorded here so nobody has to
rediscover it, and so a result that resolves it is recognised when it arrives.

### 13.4 Pre-registered readings

| Observation | Conclusion |
|---|---|
| Band edges **flat in ns**, varying in sysclks, across all arms | **Propagation delay.** Pad must be derived from time, at runtime |
| Band edges **flat in sysclks**, varying in ns | Phase. A per-`hp` constant is the right shape after all |
| Neither flat | Both contribute; a two-dimensional model is required |
| Capture's SCK→MISO launch delay ≈ the band-derived ns edge | ⭐ **Two independent routes agree — the model is real** |
| Capture disagrees with the band-derived edge | One of the two instruments is wrong. Do not proceed on either |

---

## 14. ⛔ THE WRITE SIDE HAS NEVER BEEN MEASURED IN THIS CAMPAIGN

Not once. Every cell of sessions 39, 40 and 41 was a **read** band. The write pad is a separate
knob (`tx_align_delay`) with its own separately-measured tooth, and everything above concerns
`align_delay` only.

**If the read side is a launch-delay story, the write side has an equivalent and it is not the
same quantity.** A read is bounded by when the card *presents* data — a delay. A write is
bounded by when the card *samples* ours — a setup requirement. Those are different physics and
they need not move together, which is exactly what §1's Q3 asked and no run has yet answered.

**Required coverage, and it is now the largest hole in the campaign:**

1. **Arm 0 — the tooth screen.** One pad sweep over two periods per card. A card failing no
   cell expresses no tooth and is excluded from write arms. The Lexar Red is a known negative,
   so the screen has a control for its own null result.
2. **Write pad in high-speed mode**, where the read sensitivity lives — `-D TX_HS`. Session 39
   ran this on one card that expressed no tooth, so it constrained nothing.
3. **Write pad at standard speed**, the control. If the read band is flat at 25 MHz standard,
   is the write tooth flat there too? If the write tooth persists where the read band vanishes,
   **the two knobs are independent and must always be measured separately** — and that alone
   changes the driver's shape.
4. **Write pad in nanoseconds**, same conversion as §13.1, across the sysclk arms.

---

## 15. IS LAUNCH DELAY A CONTINUUM OR TWO CLASSES?

If §13 is right, launch delay is a **physical property of each card** and should spread
continuously across the drawer. Two tight clusters would mean something else is going on —
a controller-family behaviour, or a mode difference — and that is worth knowing either way.

We currently have **two** cards characterised across rates. The census identified **18 that
negotiate and 4 stage-4** out of 35, which is a ready-made sample.

**Run the ns-band measurement across at least six cards spanning silicon keys**, and plot the
lower edge in ns. The prediction is a spread, not a gap. **A clean bimodal split would falsify
the simple delay model** and send us back to §13.4's third row.

The Blue/Red pair remains the most informative object available — same product name, same PRV,
different MID, opposite outcome. Any model must explain that pair.

---

## 16. REVISED RUN ORDER

| Phase | What | Why now |
|---|---|---|
| **P** | Capture proving run, **rebuilt on a dedicated cog** | Everything in §13 hinges on it, and it has failed twice |
| **N** | Re-read existing bands in ns (no new runs) | Free; already done in §13.1 |
| **D** | Launch-delay measurement, capture, stage-4 + Red | The direct test of §13 |
| **W** | Write side — arm 0 screen, then `-D TX_HS` and standard | §14, the largest hole |
| **B** | ns-band across six+ cards | §15, continuum vs classes |

**Phase P is still the gate.** No §13 conclusion is drawn through an unproven capture, and the
instrument has now been wrong twice — once in its statistics, once in its execution model.
