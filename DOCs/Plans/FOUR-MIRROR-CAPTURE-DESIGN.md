# Four-mirror capture — the instrument, its limits, and what it can actually deliver

**Status 2026-08-26:** design conversation, nothing built. Baton held by the **container**; no
bench run pending.

> ⭐ **Read §10 first if you want the point.** This is not a one-off probe for the phase question —
> it is the first direct observation of a bus this project has only ever been able to reason about
> by intervention, and it is the standing bring-up instrument for **three sockets**, one of which
> does not exist yet. §11 is the two-phase plan: **build and certify the digital instrument, then
> decide whether the ADC extension is owed.** Everything here is unblocked by hardware — the jumper and its 100 Ω are fitted
and measured phase-transparent (session 74, four bands reproduced four-for-four).

✅ **Stephen's flagged "whole other leg" was the ADC observation — that each mirror pin can run in
ADC mode instead of as a plain digital input. It is answered in §9, alongside the digital form.**

> **Revision note, 2026-08-26.** This document previously claimed that one sector read could
> calibrate the SCK mirror path to ~20 ps by exploiting MISO as an asynchronous edge source.
> **That claim is withdrawn — see §5.3.** MISO is not asynchronous to sysclk, so the statistics it
> rested on do not apply.
>
> **§3, §4, §7, §8 and §9 are new.** §9 answers the ADC leg. §3 states what the instrument *is* in one place, §4 what being
> all-digital costs, §7 specifies each of the five measurements with its own limits, and §8 says
> what would change to get the most out of each — including two upgrades (U2, U3) that are the
> difference between a suggestive campaign and a decisive one.

---

## 1. Where the campaign stands (so this reads from cold)

| front | state |
|---|---|
| Streamer capture of SCK | **Direct capture is dead, structurally.** The streamer captures from `IN`, and on a pin running a smart-pin mode `IN` is the flag; `SCK`'s `P_TRANSITION` can never be disabled — it *is* the clock. ⚠ Capture through a routed non-smart neighbour is documented to work and is **reopened** (§10.7.2 correction, 2026-09-19) |
| Edge counting via jumper | **Working.** 4,736 SCK rises per sector read, decomposing exactly (4,096 + 16 CRC + 624 command/R1/poll/trailing); MOSI 15 |
| hp=5 write cliff | **Fixed and proven on silicon.** Losing pad ≡ −6 (mod hp); `effectiveTxAlignDelay()` moves 4 → 6 at hp=5 only |
| Read side | **Different mechanism** — one clean window, ~11 ns fixed time constant, not a phase |
| Wedge §4.3 | **Confirmed twice.** Prompt reselect during programming → `-3`. Wedge is **transient** (re-init returns 0) |
| §7.4 item 4 ("don't deselect") | **Premise refuted.** Holding CS asserted still returns `-3` — the deselect is *not* what arms the rejection |
| Owed | **Full re-parade** (driver + roster moved repeatedly), and the stale **590** test total from that parade's own `ShowTestEndCounts()` |

---

## 2. The proposal

**Mirror the four bus signals to four ordinary pins and capture those**, rather than capturing the
bus pins directly.

Stephen's framing: *"4 regular pins reading 4 smart pins… there should be nothing you can't see."*

**Why it works:** the blocked channel is blocked because a smart pin is live on it. A mirror pin
carries no smart pin, so the streamer reads it normally. Already proven for SCK — the existing
P61→P55 jumper is exactly this, and it is what produced the 4,736.

**Pins:** four adjacent free pins inside one 8-aligned group, e.g. **P48–P51**, captured with an
8-pin `WFBYTE` mode at base 48 (1 byte/sample). Base 48 is 16-aligned, which also sidesteps the
pin-base/mode-constant overlap that cost a session earlier (`AMBIGUOUS-1` in the P2KB gaps log).

> ⭐ **Superseded by U1 (§8.1): use all eight channels, P48–P55.** The mode writes one byte per
> sample whether four pins are read or eight, so four channels are currently being discarded at
> zero saving. §2 and §3 describe the original four-signal proposal; **U1 is the version to build.**

---

## 3. ⭐ THE INSTRUMENT, STATED PLAINLY

This section exists because the instrument was never described in one place. Everything below is
what a reader needs to know before trusting any number it produces.

**It is a 4-channel, 1-bit-per-channel, sysclk-rate digital logic analyser built from the P2's own
streamer, recording into hub RAM** — eight channels once U1 is taken up, which costs nothing.

| property | value | source |
|---|---|---|
| channels | 4 (SCK, MOSI, MISO, CS) mirrored to P48–P51 — **U1 raises this to 8 on P48–P55 at no cost** | design |
| vertical resolution | **1 bit per channel. There is no amplitude axis.** | — |
| decision threshold | the pin's Schmitt trigger: **1.65 V rising, 1.35 V falling** (~300 mV hysteresis) | `p2kbArchIoPinTiming` |
| sample instant | **sysclk edges only** — "the NCO operates on every system clock cycle" | `p2kbArchNcoTiming` |
| max sample rate | 1 sample/sysclk (`SETXFRQ $8000_0000`) | `p2kbArchNcoTiming` |
| sample period | 5.000 / 4.000 / 3.333 / **2.857 ns** at 200 / 250 / 300 / 350 MHz | — |
| record width | 1 byte/sample in 8-pin mode | Silicon Doc |
| depth | 32 KB buffer = **32,768 samples** = 93.6 µs at 350 MHz | — |
| trigger | software: main cog fires a hub flag immediately before the API call | session 41 design |
| execution | **the capture owns a cog**: poll → `WRFAST` → `SETXFRQ` → `XINIT` → `WAITXFI`, uninterrupted in cogexec | `p2kbArchFifo` |
| input path | pad → Schmitt → buffer → synchroniser, **2–3 sysclks**, plus Schmitt +1–2 ns | `p2kbArchIoPinTiming` |

**What one capture contains** at 25 MHz SCK / 350 MHz sysclk (hp=7, 14 samples per SCK cycle):
2,340 SCK cycles ≈ **292 bytes of payload** — a window, not a whole sector. At 43.75 MHz / 350 MHz
(hp=4, 8 samples per cycle) a 32 KB capture is exactly 4,096 SCK cycles — **the entire 512-byte
data phase**, because 4,096 × 8 = 32,768 sysclks precisely.

**Why the capture must own a cog.** The hub FIFO's two roles — streamer transfer and hubexec
instruction prefetch — are **mutually exclusive**, and `RDFAST`/`WRFAST`/`XINIT`/`XCONT` are
forbidden in hubexec. Spin2 interprets from hub, so the earlier "arm the streamer and return to
Spin2" design **tore down its own `WRFAST`**: a few samples landed, then nothing. That is the
`trans=1 / interior=0` seen in two separate sessions. The poll uses `RDLONG`, which is not a FIFO
operation and is therefore legal.

---

## 4. ⛔ WHAT IT CANNOT SEE — THE COST OF BEING ALL-DIGITAL

The instrument records **when the P2's input register changed state**. That is not the same
quantity as when the signal crossed a voltage, and it is nothing like an analog waveform. Six
consequences, in descending order of how much they matter:

**4.1 No amplitude axis, at all.** Overshoot, ringing, undershoot, droop, a marginal high that
never reaches 2.0 V, a slow RC edge that loiters in the forbidden band — **every one of these is
invisible**. If a card's signal integrity is the actual fault, this instrument will show a clean
digital trace and tell us nothing. It can only ever answer *when*, never *how well*.

> ⭐ **Narrowed by §9.** Running a mirror pin in ADC mode recovers an amplitude axis **at
> bit-and-slower timescales** — enough to settle the *marginal high* named above, which is a DC
> question. Everything faster than about two bit periods stays invisible.

**4.2 Rising and falling edges are timed at different voltages.** The Schmitt trips at 1.65 V
going up and 1.35 V going down. A pulse-*width* measurement therefore carries a systematic error
of `300 mV ÷ slew_rate`: about **0.3 ns at 1 V/ns, but 3 ns at 0.1 V/ns**. Any eye-width or
duty-cycle number from this instrument is biased by an amount we cannot measure with this
instrument. Edge-*to*-edge measurements between two signals of the *same* direction (rise-to-rise)
avoid this; width measurements do not.

**4.3 The recorded edge is late by the input path, not by a knowable amount.** Pad → Schmitt →
buffer → synchroniser is 2–3 sysclks plus 1–2 ns of Schmitt delay. This is **common-mode across
four identical pins in identical modes**, so it cancels in channel differences — which is what we
want anyway — but it means **no absolute timestamp from this instrument is meaningful**. Only
differences are.

**4.4 An edge landing near a sample instant is recorded nondeterministically.** That is
metastability at a clock-domain crossing, resolved by the synchroniser but not eliminated as a
decision. In practice it affects only edges within tens of ps of a sample boundary — but it means
a single-shot reading of a marginal edge can differ run to run, and **a difference of one sample
between two runs is not automatically a real change**.

**4.5 Mirroring MISO loads the net being measured.** SCK and MOSI mirrors tap P2 *outputs*; the
MISO mirror taps a P2 *input* — a net driven by the card. Adding a pad and 4″ of wire to that net
adds capacitance to the very signal whose timing we are measuring. **This is what the 100 Ω series
resistor is for** — it decouples the added pad-plus-wire capacitance from the monitored net — and
it is why session 74's phase-transparency control mattered. That control was run on **one** stub;
four must be re-verified the same way, on card `$0000_0F14`, **not assumed**.

**4.6 The eye edges are digital.** We see input-register transitions, not analog crossings. For
deciding *where to sample*, that is arguably the right quantity — a sampler sees what the input
register sees. But it must be said plainly rather than implying a scope-grade eye.

---

## 5. QUANTIZATION — AND THE ONE LEVER THAT BEATS IT

### 5.1 The floor

Samples occur on sysclk edges and nowhere else. **The P2 has no sub-sysclk timing resolution
anywhere** — not in the streamer (the NCO advances on every system clock cycle; a fractional NCO
rate makes samples *irregular in whole sysclks*, never sub-sysclk), and not in the smart pins,
which run on the same clock. A single capture at a single sysclk therefore resolves time to
**±1 sample: ±2.857 ns at 350 MHz**.

Against the quantity we care about — a launch delay of order **16 ns** — that is an 18 % error,
and it is **not enough to separate the stage-4 band edges (15.0 / 16.0 / 16.7 / 17.1 ns) from one
another**. Single-sysclk capture cannot do the job the campaign needs. This must be said before
any capture number is quoted.

### 5.2 The lever that works: sweep sysclk

A delay fixed **in time** quantises differently at each sample period, so several sysclks bound it
from both sides. This is the same technique that produced the ~11 ns read-side constant from band
edges, so it is already validated on this campaign's own data.

**But the earlier table under-counted the unknowns.** Let `t_s` be the moment the SCK mirror edge
arrives and `D` the delay to the MISO mirror edge. Both are recorded on the same grid, at sample
indices `a = ceil(t_s/T)` and `b = ceil((t_s+D)/T)`. Writing `φ = frac(t_s/T)`:

```
    n = b − a  ⇒  n − φ ≤ D/T < n + 1 − φ ,  φ ∈ [0,1)
    ⇒  D ∈ ( (n−1)·T , (n+1)·T )        — width 2T, not T
```

**`φ` is a second unknown**, and it cannot be averaged away inside one capture: SCK's period is an
integer number of sysclks, so **every SCK edge in the record has the same `φ`**. Capturing 4,096
edges yields 4,096 *identical* readings, not 4,096 independent ones.

The good news is that `φ` is *determined* by `t_s`, which is fixed in ns — so across N sysclks we
have N constraints in **2** unknowns, and the feasible region is a 2-D intersection that shrinks
as points are added.

| points | realistic bound on `D` |
|---|---|
| 1 sysclk | ±2.9 ns (350 MHz) |
| 4 sysclks (200/250/300/350) | **≈ ±1.0–1.5 ns** — *not* the ±0.71 ns previously claimed, which assumed `φ = 0` |
| 10–20 sysclks | ≈ ±0.5 ns or better |

⚠ **The 10–20-point row is conditional.** Holding SCK at exactly 25 MHz forces `sysclk = 50 × hp`
MHz — only 200/250/300/350 are usable in range. Sweeping more freely means **SCK rate varies with
sysclk**, which is legitimate *only if `D` is rate-independent* — which is precisely what the BIT-CENTERING §13 fixed-delay model asserts. So: sweep freely, then check that the four constant-rate points agree
with the free ones. **They must, or the model is wrong** — and that disagreement would be a
finding, not a nuisance.

⭐ **One more falsification for free.** The 2-D intersection assumes `D` is constant across the
sweep. **If the feasible region comes out empty, that constancy is refuted** — the instrument
falsifies its own premise rather than silently fitting a number.

### 5.3 ⛔ WITHDRAWN: the asynchronous-dither calibration

The previous revision proposed calibrating the SCK mirror's ≈1.56 ns offset to ~20 ps by counting
the fraction of edges where mirror and direct land in different samples, on the argument that
**"MISO is card-driven, hence asynchronous."**

**That argument is wrong, and the ±20 ps figure is void.** SCK is generated by a smart pin
toggling every `hp` sysclks, so SCK edges land at exact sysclk boundaries. The card launches
DataOut *from the SCK edge it receives* — the SD spec's own parameter is literally "Output Delay
from SDCLK". So MISO edges are **`SCK edge + fixed delay`, and therefore just as sysclk-locked as
SCK is.** There is no uniform dither. Averaging N identical measurements does not beat
quantization; dither is what makes averaging work, and there is none.

Residual real jitter (card output jitter, tens of ps) dithers only ~1–3 % of a 2.857 ns window,
and P2 PLL jitter is largely common to the sample clock and SCK because they share a source. **No
statistical route to sub-sample resolution exists here.** §5.2's sysclk sweep is the only lever.

> This would have been the **third** time an instrument on this campaign was wrong before it was
> built — once in statistics, once in the execution model, and now once in statistics again. It
> was caught by asking what the instrument cannot do *before* writing it, which is the whole
> purpose of this document.

### 5.4 The SCK mirror offset, recomputed

From `p2kbArchIoPinTiming` (150 ps/inch FR4; Schmitt +ve threshold 1.65 V; Schmitt adds 1–2 ns;
10 pF ≈ +1 ns rise):

| component | value | note |
|---|---|---|
| wire propagation, 4 in × 150 ps/in | 0.60 ns | firm |
| RC at the receiver, 50 % crossing = 0.693 τ | **0.76 ns** | assumed 100 Ω × ~11 pF — **ignores source impedance** |
| slower edge through the Schmitt | ~0.20 ns | |
| **total** | **≈ 1.56 ns** | **±0.6 ns honest uncertainty** |

Against the sample: 0.31 samples at 200 MHz, rising to **0.55 samples at 350 MHz**.

⛔ **Calculating it out is not sufficient** — the ±0.6 ns uncertainty consumes essentially the
whole ±1.0 ns budget of §5.2, because pad and flying-wire capacitance are estimates rather than
datasheet values.

**And the common-mode fix does not fully cancel it.** Making all four stubs identical 4″ + 100 Ω
cancels the wire and the pad, but the **RC term is set by `(R_source + 100 Ω) × C`, and `R_source`
differs between channels**: SCK and MOSI mirrors are driven by a P2 pad (~100 Ω in 30 mA mode),
the MISO mirror by the card's output driver (unknown, and not specified — see §5.5). A plausible
50–150 Ω spread in `R_source` moves the 50 % crossing by a few hundred ps. **So Fix A reduces the
offset to a residual of order 0.2–0.4 ns rather than removing it.** That residual is inside the
±1.0 ns budget, but it is not zero and must not be reported as zero.

**⭐ But 1.56 ns is the wrong number to worry about.** Every quantity this instrument produces is a
channel *difference*, and writing the capture out shows what actually survives. With `m_X` the stub
delay on channel X and `p` the input-path delay (§4.3, common to identical pins):

```
    D_apparent = (t_MISO + m_MISO + p) − (t_SCK + m_SCK + p)
               = D + (m_MISO − m_SCK)        ≡  D + Δm
```

`p` cancels, and **the ≈1.56 ns absolute offset cancels with it** — it appears in both channels. The
only surviving term is **Δm, the difference *between* stubs**, and that is the quantity the design
must control. The earlier text computed and fretted over the absolute figure; it is not in the
answer.

**⛔ And Δm cannot be separated from `D` by any amount of sweeping.** Δm is a propagation-plus-RC
delay through passive copper — **constant in nanoseconds, with no sysclk dependence whatever**.
`D` is also constant in nanoseconds (that is the BIT-CENTERING §13 model). Two ns-constants entering the same
difference are **algebraically indistinguishable**: the sysclk sweep of §5.2 resolves the *sum*
`D + Δm` to ±0.1 ns, and **no number of points can split it.** There is no sysclk-varying wavefront
term to cancel, because the wavefront offset does not vary with sysclk — which is precisely why it
is dangerous.

**So Δm must be removed physically, not mathematically. It can be, and exactly — see U6 (§8.1).**

Identical wire lengths remain **desirable**, and are **required if U6's swap is not performed**;
ragged lengths otherwise manufacture the very skew the design is trying to remove. U6 relaxes the
requirement by cancelling Δm outright, whatever its value.

### 5.5 There is no spec number to check against

Checked in-tree against `DOCs/Specs/Part1PhysicalLayer.txt`: §6.6.6 *Bus Timing (Default)* and
§6.6.7 *Bus Timing (High-Speed Mode)* both read **"Description here is a blank in the Simplified
Specification"** — figures 6-10 through 6-13 are present, the numeric tables are not. The 1.8 V
tables (§6.7.3) are likewise removed. `tODLY` appears only in the glossary, defined as *"Output
Delay from SDCLK under all delay parameters condition"*, and the one substantive mention binds
UHS50/UHS104 cards, not our 3.3 V modes.

**Consequence: there is no published expectation for card output delay at 3.3 V.** Measurement is
the only source, and no measured value can be called out-of-spec. That strengthens the case for
building the instrument and forbids any claim that a card "violates" a delay figure.

---

## 6. Build constraints, learned the hard way

- **16-pin mode writes 2 bytes/sample.** A previous overrun in that mode wrote past a 32 KB buffer
  into the driver's DAT and corrupted the mailbox mid-read. **Guard zones from the start.** 8-pin
  mode at 1 byte/sample avoids it and doubles depth.
- **Four stubs, not one.** One 100 Ω stub was measured phase-transparent. **Four must be
  re-verified the same way** — same control, same card `$0000_0F14`.
- **Identical wire lengths**, per §5.4.
- **A `-D WRONG_BASE` arm that MUST FAIL.** If the capture's checks pass with a deliberately wrong
  pin base, they are vacuous and every green result from the instrument is meaningless. This gate
  is not optional; it is how we learn the instrument works before we believe what it says.
- **Every arm prints its own SYSCLK.** A `_CLKFREQ` change does not alter binary size, so a build
  flag that failed to take is otherwise invisible.
- ⭐ **A flag is proven by what it MADE HAPPEN, not by what it made different** (bench, session 84).
  A build-size delta is circumstantial — it says the binary changed. **Behavioural proof is stronger
  and belongs in the transcript**: `PATTERN_LBA` was proven by its banner printing *and*
  `non-zero bytes` going 0 → 512 **in the same run**, which shows the write happened and the card
  returned it. Prefer that form of evidence wherever an arm can produce it.

---

## 7. THE FIVE MEASUREMENTS — SPECIFIED, EACH WITH ITS OWN LIMITS

Each measurement below is specified as: **the quantity**, **the procedure**, **the computation**,
**the precision**, **what this instrument cannot do for this particular measurement**, and **what
outcome would falsify it**. The limits differ per measurement — that is why they are listed per
measurement rather than once at the top.

**Summary, so the order of work is visible:**

| # | measurement | grade | run cost | governing limit |
|---|---|---|---|---|
| 4 | cross-check vs band-derived ns edges | ⭐ **STRONG** | 8 runs (2 cards) | needs one number at ±1 ns; falsifiable |
| 1 | SCK→MISO loop delay, per card | ✅ **GOOD, conditionally** | 4 runs/card | needs the sysclk sweep; §5.2 |
| 5 | continuum vs two classes | ⚠ **UNDERPOWERED as specified** | 24+ runs (6+ cards) | ±1 ns against a possible 2 ns split |
| 3 | where our sampling instant sits | ⚠ **INFERENCE, not measurement** | rides on M1/M2 | the sampling instant is not observable |
| 2 | the data eye | ⛔ **RE-SCOPE — it is a histogram** | rides on M1 | horizontal only; no amplitude axis, ever |

**All five share one procedural prerequisite.** MISO only produces an edge where the data *changes*
— a sector of `$00` yields no edges at all. So a known high-transition pattern must be written to
the scratch LBA once, in RAW mode, before any capture. `$AA` (`10101010`) transitions every bit
and yields the maximum 4,096 edges per sector; M2 additionally needs varied run lengths (below).
Writes stay confined to LBA `100_000`, as in the bit-centering campaign.

---

### 7.1 ⭐ M4 — CROSS-CHECK AGAINST THE BAND-DERIVED ns EDGES · **do this one first**

**Quantity.** Whether the *directly measured* loop delay (M1) is consistent with the delay
*inferred* from pass/fail band edges — the stage-4 lower edges of 15.0 / 16.0 / 16.7 / 17.1 ns
across sysclk 200–350, and the ~11 ns read-side constant.

**Procedure.** Run M1 on **two cards with opposite band behaviour**: a stage-4 card (bounded lower
edge) and the Red (lower edge unbounded at every rate). 4 sysclk points each = 8 runs.

**Computation.** Not an equality test. The band edge is the threshold of a *pass/fail* process; the
loop delay is a *physical* time. They are expected to differ by a fixed offset — the smart pin's
setup requirement plus the streamer start offset — which is unknown but **common to every card on
the same board**. So the test is:

```
    offset(card) = D_measured(card) − band_edge(card)
    PREDICTION: offset is THE SAME for every card, within the error bars.
```

That is a much stronger test than "the two numbers are close", and it is falsifiable.

**Precision.** ±1.0–1.5 ns on `D`, against a 2.1 ns spread across the four band edges. Adequate,
not luxurious.

**Pre-registered prediction** (from the BIT-CENTERING §13 fixed-delay model): stage-4 ≈ **16 ns** SCK-edge →
MISO; the Red **materially less**.

**⛔ Limits specific to M4.**
1. **Not fully independent in method.** The band edges came from a sysclk sweep, and M1 uses a
   sysclk sweep. The *physics* being read is genuinely different — pass/fail of a decoded byte
   versus direct edge timing — but a systematic error common to sysclk sweeping would appear in
   both. Say so rather than calling them independent.
2. **n = 2 is thin.** A "constant offset" claim over two cards is weak; four or more makes it real.
   M5 supplies them if it runs.
3. If the offset is *not* constant, this instrument cannot say **which** of the two numbers is
   wrong — only that they disagree.

**What falsifies it.** A card-dependent offset. **Disagreement is worth more than agreement here**
— it would mean one of the two routes to a delay is measuring something other than what we think.

---

### 7.2 ✅ M1 — SCK→MISO LOOP DELAY, PER CARD

**Quantity.** `D` = the interval from the SCK edge that clocks out a data bit, to the MISO
transition presenting that bit, as seen at the mirror pins.

⚠ **This is a LOOP delay, not the card's output delay.** It contains, and cannot separate: P2 SCK
pad → board → card input, the card's internal launch, and card pad → board → P2 MISO net. **Card
comparisons on one socket are clean** (board terms are common); **absolute values are not** the
card's `tODLY` and must never be reported as such — the more so because §5.5 shows there is no
published `tODLY` to compare them to.

**Procedure.**
- Write the `$AA` pattern to LBA `100_000` once (RAW mode).
- Capture one sector read at **sysclk 200 / 250 / 300 / 350 MHz with hp 4 / 5 / 6 / 7**, which
  holds SCK at **exactly 25.000 MHz** in all four arms — the constant-rate row.
- 32 KB, 8-pin mode, base 48, `SETXFRQ $8000_0000` (1 sample/sysclk), capture cog owns the cog.
- **Repeat each sysclk point at least twice** (see limit 5).
- Locate the data phase by the `$FE` start token; measure only within it.

**Computation.** For each measured bit, `n = (MISO edge sample) − (launching SCK rise sample)`. All
bits at one sysclk should give the same `n`. Then, with `T_i = 1/f_i` and `φ = frac(t_s·f_i)` where
`t_s` (the SCK mirror edge's absolute position) is a second unknown fixed in ns:

```
    n_i − φ_i  ≤  D/T_i  <  n_i + 1 − φ_i          for i = 200, 250, 300, 350 MHz
    → intersect the four constraints over (t_s, D); report the surviving D-interval
```

**Precision.** ±1.0–1.5 ns from four points. ±0.5 ns only if the sweep can be widened past
`sysclk = 50 × hp`, which is licensed **only if `D` is rate-independent** (§5.2).

**⭐ The discriminator this measurement exists to settle.** Compare `n` across the four sysclks:

| observation | meaning |
|---|---|
| `n` **constant in sysclks** across the sweep | it is a **PHASE** — scales with the clock |
| `D` **constant in ns**, so `n` grows with sysclk | it is a **PROPAGATION DELAY** — the BIT-CENTERING §13 model |

**⛔ Limits specific to M1.**
1. **Loop delay, not card delay** — as above. Never attribute it to the card alone.
2. **Mirror residual.** The common-mode cancellation of §5.4 leaves 0.2–0.4 ns, because the MISO
   mirror is driven by the card's output impedance while SCK/MOSI mirrors are driven by a P2 pad.
   That residual is inside the ±1 ns budget but is **not zero**.
3. **Only transitioning bits produce edges** — hence the `$AA` prerequisite.
4. **Repetition inside one capture adds nothing.** Every SCK edge shares the same `φ` (§5.2), so
   4,096 edges are 4,096 identical readings. Resolution comes only from the sysclk sweep.
5. **Metastability at boundaries.** An edge within tens of ps of a sample instant is recorded
   nondeterministically. A 1-sample disagreement between repeats of the same sysclk point is
   therefore **not noise to be averaged away** — it localises `D` near a known boundary and should
   be recorded as a straddle, not a mean.
6. **Drift between arms.** Timing moves ~0.3 %/10 °C and ~2 %/100 mV. Four arms are four separate
   builds and downloads; a warm board and a cold board are not the same instrument.

**What falsifies it.** **An empty feasible region** — no `(t_s, D)` satisfies all four constraints.
That refutes the premise that `D` is constant across the sweep, and it is a result, not a failure.

---

### 7.3 ⛔ M2 — THE DATA EYE · **must be re-scoped and renamed**

**Quantity as originally stated** — an eye diagram — **is not obtainable by this instrument.** What
*is* obtainable: **a horizontal edge-position histogram at a fixed threshold** — the distribution
of MISO transition times relative to the launching SCK edge, over many bits.

**Procedure.** Same captures as M1, but the per-bit values are **kept rather than collapsed**. The
pattern must differ from M1's: `$AA` has uniform run length and therefore uniform ISI, which
produces an artificially narrow histogram. Use a pattern with **mixed run lengths** (1, 2, 3, 4
identical bits) and **record the preceding run length with every edge**, so any spread can be
attributed to ISI rather than to the instrument.

**Computation.** Histogram of `n` over the ~4,096 transitions, per sysclk; convert bins to ns and
overlay the four sysclks.

**Precision.** Bin width = one sample = **2.857 ns at 350 MHz**. The effect is ~4 samples wide, so
expect a shape with **about four bins in it**.

**⛔ Limits specific to M2 — this is the measurement the instrument serves worst.**
1. **There is no vertical axis. Ever.** Eye *height*, overshoot, ringing, droop, a marginal high
   that never reaches 2.0 V — all invisible (§4.1). If signal integrity is the real fault, this
   measurement will show a clean histogram and say nothing.
2. **Width is biased and the bias is unmeasurable here.** Rising edges are timed at 1.65 V and
   falling at 1.35 V, so any width or duty figure carries `300 mV ÷ slew_rate` of systematic error —
   0.3 ns at 1 V/ns, **3 ns at 0.1 V/ns** (§4.2). Prefer rise-to-rise comparisons, which cancel it.
3. **Repetition adds no resolution.** Every bit shares `φ`, so a narrow histogram does **not** mean
   a clean signal — it means the ISI is smaller than one sample. Absence of spread is absence of
   evidence, not evidence of absence.
4. **Four bins is a shape, not a distribution.** Do not fit, do not quote a standard deviation, do
   not compute an eye-opening percentage from it.
5. **Only transitions are visible**, so the histogram is a sample of the bits, not of the waveform.

**What falsifies it.** Nothing — it is a survey, not a test. **That is precisely why it ranks last**
and why deliverable 4 goes first.

---

### 7.4 ⚠ M3 — WHERE OUR SAMPLING INSTANT SITS IN THE EYE · **inference, not measurement**

**Quantity.** The offset between the MISO smart pin's sampling instant and the data-valid window.

**⛔ The capture cannot observe this.** MISO's smart pin is **disabled** during capture — that is
what frees the pin for the streamer — so the sampling instant does not exist to be recorded. No
change to the instrument fixes this; it is structural.

**Procedure — two instruments, combined.**
- **(a)** the capture (M2) gives the data-valid window edges in ns relative to the SCK edge;
- **(b)** the **existing** align-delay band sweep gives the set of `align_delay` values that decode
  correctly;
- overlay the pass band, converted to ns, on the data window.

**Computation.** Interval overlay. The result is *where the pass band sits inside the data window*.

**⛔ Limits specific to M3.**
1. **The headline limit:** the sampling instant is **not observable**, only computed from the mode
   relative to the SCK edge.
2. **The trap:** `align_delay` moves the **streamer start**, which is *not* the same quantity as
   where the MISO smart pin samples. Conflating them is the error this note exists to prevent.
3. **The two instruments share no measured anchor.** The capture records SCK; the band sweep
   records nothing. Their time bases are aligned **by calculation**, so the overlay carries an
   unquantified systematic — it is an assumption, not a result.
4. The proposed two-pass check (capture one pass, read normally the next, compare the decoded byte
   against the waveform) validates the **decode chain**. It is a **consistency check, not a
   measurement** of the sampling instant, and must not be reported as one.

**What falsifies it.** A pass band that lies **outside** the measured data window would mean one of
the two instruments is mis-anchored — informative, but it would not say which.

---

### 7.5 ⚠ M5 — CONTINUUM VS TWO CLASSES, ACROSS CARDS

**Quantity.** The distribution of `D` (M1) across many cards. A **unimodal spread** supports the
physical-delay model and licenses a per-card **runtime** pad — Stephen's stated goal. A **clean
bimodal split falsifies the simple delay model**, because a physical propagation delay should not
come in exactly two values.

**Procedure.** M1 on **≥ 6 cards**, drawn from the census's 18 negotiating / 4 stage-4. Four sysclk
arms per card = **24+ runs**. Read-only apart from the one `$AA` pattern write per card.

**Computation.** Plot the per-card `D` intervals; test for a gap wider than the error bars.

**⛔ Limits specific to M5.**
1. **Underpowered as specified.** ±1.0 ns against a class separation that might be ~2 ns is about
   **1.4σ** — that will not settle a bimodality question. Needs the widened sysclk sweep (itself
   conditional on rate-independence) or more cards, and probably both.
2. **All cards must be measured on the SAME socket.** The two sockets already differ by a measured
   ~7.5 MHz timing delta; mixing them makes socket a confound that looks exactly like a class split.
3. **Selection bias.** The drawer is not a random sample of the market, and the exclusions fall on
   the small side of the split: the Kingston 2 GB heats when powered and is excluded, and it is
   stage-4-adjacent. ⚠ **CORRECTED 2026-08-26 (Q3):** this previously also excluded `$0000_0E2F`
   as "may never be seated". **That was wrong — the axis is FORMAT, not seating.** That card is
   seatable and read-only-testable; only formatting is forbidden. It is therefore **available to
   the ensemble** as a read arm, which removes one of the two exclusions this caveat rested on.
4. **Per-card stability is a precondition.** M1's empty-region test must pass **for every card**
   before the ensemble means anything — a card whose `D` is not constant cannot be placed on the
   axis at all.
5. Thermal drift across a 24-run session (limit 6 of M1) is a bigger deal here than anywhere else,
   because the comparison is *between* runs rather than within one.

**What falsifies it.** A clean bimodal split **falsifies the simple fixed-delay model** — and that
is the outcome most worth having, because it would say the pad cannot be derived from a single
per-card delay number and the runtime rule needs a different input.

---

## 8. ⭐ STRENGTHENING THE PASSES — THE BEST WE CAN DO FOR EACH

§7 specifies each measurement as currently conceived. This section says what would change to get
the most out of each, and what grade that buys. **Six of these are cross-cutting (§8.1) — they lift
every measurement at once, and two of them are the difference between a suggestive campaign and a
decisive one.**

---

### 8.1 SIX CHANGES THAT LIFT EVERY MEASUREMENT

#### U1 — Use all eight channels. The mode already captures them, free.

8-pin mode writes **1 byte per sample whether four pins are used or eight**. Base 48 covers
P48–P55. Capturing only four signals **throws four channels away at zero saving**. Spend them:

| pin | signal | what it buys |
|---|---|---|
| P48 | SCK | the reference edge |
| P49 | **SCK′** — a second identical stub off the same net | ⭐ **the instrument's noise floor**: any P48/P49 disagreement is pad skew + synchroniser + metastability, and **nothing physical**. We currently have no empirical noise figure at all |
| P50 | **MOSI** | ⭐ the known-answer control — see U2 |
| P51 | MISO | the measurand |
| P52 | **MISO′** — a second identical stub | noise floor on a **card-driven** net, where the source impedance differs from a P2 pad (§5.4) |
| P53 | CS | transaction framing — cheap, keep it |
| P54/P55 | a smart-pin square wave at a known integer period | confirms the sample rate is the rate we believe |

The cost is wire and solder, not capture depth. **Nothing is given up.**

#### U2 — ⭐ MOSI is a known-answer control, and it rides free in every capture

MOSI is launched by the P2's own smart pin from the same SCK. That path is a **digital pipeline**,
so its offset from SCK is fixed **in sysclks**. MISO's offset, if the BIT-CENTERING §13 model is right, is fixed
**in nanoseconds**. So one capture contains **both limbs of the campaign's central question**,
measured by the same instrument, in the same run, on the same grid:

```
    SCK → MOSI    constant in SYSCLKS across the sweep   ← MUST hold, or the instrument is broken
    SCK → MISO    constant in NANOSECONDS across sweep   ← the hypothesis under test
```

**This is the positive control the instrument has never had.** It has been wrong twice — once in
statistics, once in the execution model — and on neither occasion could anything on the board have
caught it. This would have.

> **Make it a gate.** If `SCK→MOSI` does not come out constant in sysclks, **no other number from
> that run is reportable.** Same standing as the `-D WRONG_BASE` arm: a check that must fail when
> it should, paired with a check that must pass when it should.

#### U3 — ⭐⭐ Fine sysclk stepping turns the quantiser into a null detector

**This is the single largest gain available, and it costs bench runs rather than hardware.**

A coarse sweep gives one integer `n` per sysclk. Step sysclk **finely** and `n` **flips** from `k`
to `k+1` at some frequency — and near that flip the reading becomes **unstable run to run**
(metastability, §4.4). **That instability is not noise. It is the balance point**, and it localises
the edge to within the metastability window — tens of ps — rather than one sample.

```
    coarse sweep  →  find where n changes
    fine-step sysclk across that region
    →  find the frequency where repeated runs split ~50/50   ← the null
```

**Sensitivity:** at `D ≈ 16 ns`, a 1 MHz change in sysclk moves `D·f` by 0.016 samples, so a full
sample takes ~60 MHz. **A 1 MHz step therefore resolves about 1/60 of a sample ≈ 0.05 ns.** Several
flips across the range over-determine the two unknowns of §5.2 heavily.

**Effect: ±1.0–1.5 ns becomes roughly ±0.1 ns — and it fixes M1, M4 and M5 simultaneously.**

#### U4 — Sweep sysclk at RUNTIME, in one binary

`CLKSET(mode, freq)` sets clock mode and frequency at runtime, **updates `clkfreq` automatically**,
and needs ~10–20 ms for PLL lock (`p2kbSpin2Clkset`). So the entire sweep fits in **one build and
one download** instead of one per point.

That matters beyond convenience: it **removes build-to-build and thermal drift between points** —
M1's limit 6 and M5's limit 5 — because every point is taken seconds apart on one warm board rather
than across separate download cycles. **U3 is only practical because of U4**: a 20-point fine sweep
is 20 rebuilds otherwise.

**Two requirements, both mandatory:**
- **DEBUG's baud derives from `clkfreq`.** Changing sysclk mid-run corrupts the transcript.
  **Buffer every result in hub, restore the original sysclk, then print.** Nothing is emitted while
  the clock is swept.
- **The driver derives its SPI half-period from `clkfreq`.** After each `CLKSET` the SPI clock must
  be re-established, or SCK runs at the wrong rate — **silently**, since binary size does not
  change. **Every point prints its own measured sysclk and SCK rate**, per §6.

#### U5 — Forward/reverse ordering on the sysclk axis

Sweep up, then back down, in one session. Monotonic drift (thermal, supply) shows as a
forward/reverse disagreement cell-for-cell. This is the campaign's existing `-D REVERSE` discipline
applied to a new axis — and it has already caught order contamination once, which is why the `+3`
constant was not trusted.

#### U6 — ⭐⭐ The stub swap is not a control. It is an EXACT cancellation.

§5.4 shows the surviving error term is `Δm = m_MISO − m_SCK`, and that **no sweep can separate it
from `D`** because both are ns-constants. It has to go physically. **A reversal does it exactly.**

Run the sweep twice, with the bench **physically exchanging the two mirror wires at the P2 end**
between passes. With stubs `A` and `B`:

```
    pass 1   SCK via A, MISO via B :   apparent₁ = D + m_B − m_A
    pass 2   SCK via B, MISO via A :   apparent₂ = D + m_A − m_B

    ⭐  mean       ½(apparent₁ + apparent₂) = D          ← Δm cancels EXACTLY
    ⭐  half-diff  ½(apparent₁ − apparent₂) = m_B − m_A   ← Δm is MEASURED
```

This is the classic swapped-lead reversal from metrology, and it gives both numbers from one extra
pass. The intervals compose correctly: if the §5.2 fit returns `[l₁,u₁]` and `[l₂,u₂]`, then
`D ∈ [½(l₁+l₂), ½(u₁+u₂)]`.

> **Consequence for the build: cutting the stubs to identical lengths stops being a requirement.**
> The swap cancels their difference whatever it is. That removes a fiddly and error-prone
> constraint — but only if the swap is actually performed, so it is a swap **or** matched lengths,
> never neither.

**⛔ What the swap does NOT cancel, and why.** Exchanging the wires swaps which *stub* each signal
traverses; it does **not** swap which *end drives*. SCK stays P2-driven, MISO stays card-driven. So
with `m = prop(C) + 0.693·(R_source + R_ser)·C + schmitt`, the mean leaves:

```
    ½(apparent₁ + apparent₂) = D + 0.693 · (R_card − R_P2) · C̄        ,  C̄ = ½(C_A + C_B)
```

**Two things fall out of that expression, and one of them is counter-intuitive:**

1. **The 100 Ω series resistor does not appear.** `R_ser` is common to both channels and drops out
   entirely. **Lowering it would not reduce this residual** — and lowering it *would* weaken the
   isolation the resistor exists to provide. Leave it at 100 Ω.
2. **The residual is proportional to `C̄`.** So **shorten the stubs**. Going 4″ → 1″ takes wire
   capacitance from ≈6 pF to ≈1.5 pF, `C̄` from ≈11 pF to ≈6.5 pF, and the residual from ≈0.38 ns
   to ≈0.22 ns. **Short stubs are the only lever on this term** — length matters, matching no
   longer does.

**⭐ And a zero calibration bounds what is left.** With CS deasserted the card's DO is high-impedance
in SPI mode, so the **P2 can drive the MISO net itself** and both edges then have the *same* source
impedance. Run the swap pair again in that state: the mean must come out at the P2's own pin-to-pin
skew, i.e. **≈ 0**. Any departure is the instrument's offset, and it is directly subtractable. This
is the DC limb of the existing DC / 137-edge self-test discipline, extended to the mirror path.

> ⚠ **Three guard-rails on the zero calibration, and they are not optional.**
> - It must run **through a driver-side facility, never a test cog poking pins**. A test cog reading
>   or driving the bus directly has already cost this project three sessions.
> - Its result is a **board** number **by construction**. It must never be recorded, quoted, or
>   filed as a property of any card.
> - Drive weakly (1.5 mA, ~2000 Ω) in case a card drives DO while deselected, so contention is
>   current-limited rather than a fight.

---

### 8.2 M4 — cross-check · **from suggestive comparison to real convergence test**

| change | why |
|---|---|
| ⭐ **Re-run the band sweep in the SAME session as the capture, same card, same build** | As specified, M4 compares a capture taken *now* against band edges from sessions 39–41 — importing temperature, driver version and seating differences as candidate explanations for any disagreement. **This is the biggest single strengthener for M4** and it costs one extra arm |
| **n = 2 → n ≥ 4** (two stage-4, two negotiating) | "the offset is constant" needs replicates; two points define a line and prove nothing |
| **U2 gate** | attributes a disagreement to the instrument rather than to the physics |
| **U3 precision** | ±0.1 ns against a 2.1 ns spread across the four band edges — comfortable rather than marginal |
| **Pre-register the offset** before measuring | §9 of the brief already requires this; it stops a story being fitted afterwards |

**Best achievable: a same-session, four-card, ±0.1 ns test of a constant offset, carrying a positive
control.** That is a convergence test between two independent routes to a delay — not a comparison.

### 8.3 M1 — loop delay · **±1 ns → ~±0.1 ns, with rate-independence tested rather than assumed**

| change | why |
|---|---|
| **U3 + U4** | the precision, and the practicality of getting it |
| **Run BOTH grids: the constant-rate four (`sysclk = 50 × hp`) AND the free fine grid** | the free grid is licensed *only* if `D` is rate-independent — so **check the four constant-rate points against the free ones**. Self-validating: the assumption that permits the method is tested by the method |
| **U1's SCK′ duplicate stub** | turns "a 1-sample disagreement between repeats" from a judgement call into a comparison against a **measured** noise floor |
| **U5 forward/reverse** | drift |
| **U6 stub swap** | cancels `Δm` **exactly** rather than bounding it; leaves only the source-impedance term, which the zero calibration bounds and short stubs shrink |
| **Hunt straddles deliberately** rather than treating them as noise | a straddling point pins `D` to a boundary within tens of ps — a straddle is **more** informative than a clean reading, and the current spec would average it away |

⛔ **Stays broken:** it remains a **loop** delay. Separating board round-trip from card launch needs
a different board, and the Edge socket is not probeable. No amount of precision fixes attribution.

**Best achievable: `D` to ~±0.1 ns, rate-independence tested, drift removed, noise floor measured —
still a loop delay, and still reported as one.**

### 8.4 M2 — the eye · **stop histogramming; regress against run length**

The rescue is to change the *question*, not the instrument.

⭐ **ISI depends on the preceding run length.** Design the pattern with balanced runs of 1–8
identical bits and **record the preceding run length with every edge**. Then group by run length
and compare groups:

- edges in different run-length groups sit at genuinely **different physical times**;
- so different **fractions** of each group land in sample `k` versus `k+1`;
- **comparing group fractions therefore yields sub-sample resolution.**

**Run length is a *physical* dither, and it works where repetition does not** (§5.2) — repetition
re-measures the same edge, run length moves it. Combine with U3: each sysclk slides the grid
against the fixed edge positions, slicing the ISI distribution differently.

⛔ **Stays broken:** no amplitude axis, ever; and the 300 mV Schmitt width bias is unmeasurable from
inside. Mitigate by preferring **rise-to-rise** comparisons within a run-length group, which cancel
the threshold asymmetry.

**Best achievable: an ISI-versus-run-length curve at sub-ns resolution, horizontal only.** That is a
far better deliverable than "the eye" — it predicts which data patterns are worst case, which is a
live candidate for why some cards fail. **Rename it accordingly; do not ship the word "eye".**

### 8.5 M3 — sampling instant · **anchored inference instead of a calculated one**

| change | why |
|---|---|
| ⭐ **U2 supplies the missing anchor** | M3's limit 3 was that capture and band sweep share **no measured reference**. MOSI is visible in the capture *and* launched by the same smart-pin infrastructure the driver's `align_delay` is expressed against. That makes it a shared, measured anchor — "aligned by calculation" becomes "aligned through a channel present in both" |
| **Interleave, never compare across sessions** | sweep `align_delay` and at each value take **both** a capture and a normal read, same card, same run. Every other variable held |

⛔ **Stays broken:** the sampling instant is **not observable** — MISO's smart pin is disabled to
free the pin for the streamer. That is structural, and no change to the instrument reaches it.

**Best achievable: an anchored inference with everything else controlled — enough to place the
sample point in the window and state a margin, not enough to call it a measurement.** It must keep
being reported as an inference.

### 8.6 M5 — continuum vs classes · **underpowered → decisive, for free**

| change | why |
|---|---|
| ⭐ **U3, inherited from M1** | **this is the whole fix.** ±1 ns against a ~2 ns split was ≈1.4σ; ~±0.1 ns makes it ≈20σ. M5 becomes decisive on the back of M1's upgrade, with **no extra cards required for power** |
| **One socket, enforced** | the two sockets differ by a measured ~7.5 MHz; mixing them manufactures a split that looks exactly like a class boundary |
| **Interleave cards** — A,B,C then C,B,A | drift across a long session shows as an order effect rather than hiding in the spread |
| **Carry `SCK→MOSI` per card as a covariate** | it is P2-side only, so it **must** be identical for every card. Any card-to-card variation in it is instrument or board drift, and can be **subtracted from `D`** |
| **Coverage** | all reachable stage-4 cards (minus the two standing exclusions) and 8+ negotiating, from the census's 18/4 |

**Best achievable: a decisive unimodal-versus-bimodal ruling with drift subtracted via a per-card
control.** More cards then buy coverage rather than power.

---

### 8.7 ⛔ WHAT STAYS BROKEN NO MATTER WHAT

Four limits are structural. No pass design, precision, or run count reaches them, and they should
be stated in any result this instrument produces:

1. **No amplitude axis** *(⭐ partially lifted — see §9)*. The ADC option recovers **levels** at
   bit-and-slower timescales, which settles the *marginal high* case. What stays structural is
   amplitude at **edge** timescales: ringing, overshoot and edge shape above ~12 MHz. Only a scope
   sees those, and the Edge module socket is not probeable.
2. **The loop delay cannot be decomposed** into board round-trip and card launch.
3. **The MISO sampling instant is not observable** while the pin is being captured.
4. **The Schmitt width bias cannot be measured from inside** the instrument that has it.

Everything else above is reachable, and most of it is reachable cheaply.

---

## 9. ⭐ THE ADC OPTION — AN AMPLITUDE AXIS, BUT NOT AT EDGE TIMESCALES

**Stephen's observation:** each mirror pin can be run in ADC mode instead of as a plain digital
input. §4.1 says the instrument's worst limit is having **no amplitude axis at all**. So: does the
ADC lift it?

**The answer, up front.** The ADC **cannot** time edges — it is one to two orders of magnitude too
slow, and that is fundamental rather than a tuning problem. But it **can** measure the bus's actual
*logic levels*, and one of the failures §4.1 named — *"a marginal high that never reaches 2.0 V"* —
lives entirely at DC. **So it lifts part of the limit, on a different timescale, and it costs no
pins: it is a mode on a mirror we are already fitting, taken as a separate pass.**

### 9.1 What the hardware actually offers

| mode | what it produces | cadence | resolution |
|---|---|---|---|
| `%11000` X=`%00` **SINC2 sampling** | complete conversion in hardware, power-of-2 periods | 128 clocks → **366 ns** @350 MHz | 8 bits |
| `%11000` X=`%01` **SINC2 filtering** | accumulator, software difference | period settable by `WYPIN` **up to 11,585 clocks** | trades rate for bits; the basis of the µV-absolute technique |
| `%11000` X=`%11` **bitstream capture** | **raw sigma-delta, 1 bit/sysclk**, 32-bit snapshot every 32 clocks | 1 bit per sysclk | 1 bit — amplitude only after decimation |
| `%11010` **P_ADC_SCOPE** | 8-bit sample **every clock**, windowed FIR (68/45/28-tap Tukey/Hann) | 1 sample/sysclk | 8-bit word, **~5–6 effective bits** |

Supporting facts, all from `p2kbArchSmartPin11000AdcInternalClock`, `p2kbArchSmartPin11010AdcScopeTrigger`
and `p2kbAppNoteP2an001SinglePinInstrumentationAdc`:

- Pin input resistance **~500 kΩ** — negligible DC load on the monitored net.
- Ratiometric absolute measurement is available: `µV = (pin − GIO)/(VIO − GIO) × 3_300_000`.
- **Pin-to-pin absolute spread up to 15 mV** (designer-stated, not a characterised spec). It is a
  hardware matching limit, so **averaging does not remove it** — but it **cancels entirely** when
  the same pin compares one card against another, which is how we would use it.
- A multi-pin measurement must stay inside **one four-pin silicon power group** (P48–P51, P52–P55).
- **`SETSCP`/`GETSCP` — the four-channel scope pipe.** `SETSCP` enables it and sets the input pin
  base from `D[5:2]`, so **the base must be a multiple of 4**. `GETSCP` returns
  `D = {ch3[7:0], ch2[7:0], ch1[7:0], ch0[7:0]}` — **four 8-bit samples packed into one long, in
  2 clocks**. ⚠ The scope-mode page also says this pipe can feed *the streamer*; that claim rests on
  one sentence and **is not corroborated by the `SETSCP`/`GETSCP` instruction pages, so treat the
  streamer path as unconfirmed.** It is not needed — see §9.5.1, which uses the documented cog
  path.

### 9.2 ⛔ The governing trade — and why it forbids edge timing

A sigma-delta converter buys amplitude resolution with time. **Amplitude × time is a fixed budget**,
and the exchange rate is set by the modulator, not by us. Against our signal:

| view | effective time window @350 MHz | in SCK bit periods (25 MHz, 40 ns) |
|---|---|---|
| SCK bit period | 40 ns | 1 |
| **fastest ADC view** — scope, 28-tap Hann | **80 ns** | **2.0** |
| scope, 68-tap Tukey | 194 ns | 4.9 |
| SINC2 sampling, 128 clocks | 366 ns | 9.1 |

**The fastest amplitude view available is two bit periods wide.** It cannot resolve a bit, let alone
a 2 ns edge. Raw bitstream mode does not escape this: it gives 1 bit/sysclk, and recovering
amplitude means decimating over N samples — spending exactly the time resolution back again. **The
trade is the physics, not the configuration.**

> ⛔ **Therefore the ADC contributes nothing to M1, M3 or M4, and nothing to M2's fast features.**
> Ringing, overshoot and reflections above ~12 MHz remain invisible. **§8.7's limit 1 is narrowed,
> not removed.**

### 9.3 ⭐ The trick that makes it useful: measure levels slowly, on purpose

The level questions **do not need speed** — and the driver already runs the bus at 400 kHz during
init, where one bit is **2.5 µs**. At that rate the 28-tap scope window is 3 % of a bit and SINC2
at 128 clocks is 15 % of a bit. **The ADC resolves individual bits comfortably; it simply must not
be asked to do so at 25 MHz.**

Three static targets, all easy:

| target | how to hold the line still | what it answers |
|---|---|---|
| **V_OH of the card's driver** | read a sector of `$FF` **at 400 kHz** | does MISO's high actually clear `VIH` = 2.0 V, and by how much |
| **V_OL of the card's driver** | read a sector of `$00`, or simply sample **during the busy signal** — the card holds DO low for **milliseconds** while programming | is the low solid; free, card-driven, full-strength, no special pattern |
| **idle / pull-up level** | CS deasserted, DO high-Z | a **board** number: the pull-up rail (never file it against a card) |

### 9.4 Is 8 bits enough? — the direct answer

**For the question that matters, yes; for a driver-impedance number, no — and the fix is integration
time, not bits.**

- **Scope mode's ~5–6 effective bits** over 3.3 V is **~52–103 mV**. That is comfortably enough to
  separate 3.3 V from 2.4 V from 2.0 V, so it settles *"is this high marginal?"* — the go/no-go
  question — on its own.
- **It is not enough to infer a driver impedance**, where tens of millivolts are the signal.
- **For a real number, use SINC2 filtering with long integration.** The line is static, so we can
  integrate as long as we like — `WYPIN` allows up to 11,585 clocks per sample, and the app note's
  technique reaches microvolts. **Bits stop being the limit; the 15 mV pin-matching floor becomes
  it — and that floor cancels in same-pin card-to-card comparison.**

### 9.5 Which pins benefit — and it costs no pins

**ADC is worth it on exactly two channels**, and both are modes on mirrors U1 already fits:

| channel | mode | why |
|---|---|---|
| **MISO mirror** | ADC | the **only** channel whose levels we do not control. Everything interesting is here |
| **one P2-driven mirror** (SCK or MOSI) | ADC | ⭐ **known-answer control**, the same discipline as U2: a P2 pad's `V_OH`/`V_OL` are known good, so it proves the ADC path works and calibrates that pin's 15 mV offset |
| CS, and the second P2-driven signal | digital only | nothing to learn; their levels are ours and already known |

⭐ **ADC mode is a `WRPIN` change, not a rewire.** The same physical stub can be a digital channel in
one pass and an ADC channel in the next. **So the ADC costs passes, not pins** — U1's eight digital
channels stand unchanged, and no extra wire is cut.

**Recommendation: take levels as a separate low-speed pass, keep all eight channels digital for the
timing passes.** Levels are static, so nothing is lost by separating them.

⭐ **P52–P55 is the right home if ADC channels are ever allocated permanently, and for two
independent reasons that happen to agree:** it is one four-pin **silicon power group** (the ADC's
reference domain), *and* 52 is a **multiple of 4**, which `SETSCP`'s `D[5:2]` pin base requires.

#### 9.5.1 ⭐ Simultaneous levels and timing, without needing the streamer to carry ADC data

The "separate passes" limitation is not actually forced. **Each cog has its own hub FIFO** — that
is why a cog's streamer conflicts with *its own* hubexec prefetch (§3) and not with another cog's.
So two cogs can capture at once:

| cog | role | mechanism |
|---|---|---|
| **A** | digital timing, 8 channels | streamer → `WRFAST`/`XINIT`, as already designed |
| **B** | amplitude, 4 channels | `GETSCP` (2 clocks) + `WFLONG`, in cogexec, its own FIFO |

Cog B costs **no streamer** and **no unconfirmed feature** — `GETSCP` is an ordinary 2-clock
instruction returning four channels at once. A tight `GETSCP`/`WFLONG` loop captures four 8-bit
channels every few sysclks, which is far faster than the ~80 ns the filter can actually resolve, so
**the loop is never the bottleneck**.

**What this buys:** levels and timing **in the same transaction**, which is the one thing separate
passes cannot give — and it is exactly what the transient question needs. **Supply droop during a
burst** (does `V_OH` sag as the transfer proceeds?) becomes answerable, and it is a plausible
mechanism for a card that reads fine at the start of a sector and badly at the end.

### 9.5.2 ⭐⭐ THE FOUR-PIN POWER DOMAIN — what it actually constrains, and the allocation it forces

**There are two groupings and they are different numbers** (`p2kbArchPinPowerDomains`). Getting them
confused is the whole trap:

```
SILICON — 16 ISOLATED DOMAINS OF FOUR (true on every board):

    | P48 P49 P50 P51 | P52 P53 P54 P55 | P56 P57 P58 P59 | P60 P61 P62 P63 |
    └─── VIO_48_51 ───┘└─── VIO_52_55 ──┘└─── VIO_56_59 ──┘└─── VIO_60_63 ──┘
      own package pin    own package pin    own package pin    own package pin
      own bond wire      own bond wire      own bond wire      own bond wire

BOARD (P2 Edge) — 8 LDOs OF EIGHT (a board property, not the chip's):

    |◄─────────────── V48, 300 mA ──────────────►|◄────────── V56 ──────────►|
```

The package even shows it physically: each rail repeats `P(n), P(n+1), VIO_n_(n+3), P(n+2), P(n+3),
VDD` — **the VIO pin sits centred inside the exact four I/O pins it names.**

#### Why four and not eight

On an Edge, two adjacent silicon groups share an LDO **net**, so eight pins *look* like one domain.
**They are not.** Each four-pin group reaches the die through **its own package pin and its own bond
wire**, so **IR drop and bond-wire drop still differ between them.** "Within eight" is an
Edge-specific relaxation; **"within four" is correct on every board.**

#### ⭐ What it actually constrains — and it is narrower than it sounds

The ADC is **ratiometric**: it divides by `(VIO − GIO)` **of that pin's own four-pin group**. So each
group is a slightly different **ruler**.

| what you are doing | does the group matter? |
|---|---|
| **one pin, absolute reading** | ✅ **No.** Each pin's own ruler is self-consistent and supply drift divides out — that is what makes a single-pin reading absolute. Any pin, anywhere |
| **comparing two ADC channels** | ⛔ **Yes.** Cross-group means two readings taken with **two different rulers**, differing by bond-wire and IR drop |
| **any digital channel** | ✅ **No — not at all.** The rule is purely about ADC references. Digital mirrors ignore it completely |

> ⚠ **Note in passing:** the SD signals themselves **straddle a boundary** — P58/P59 are in
> `VIO_56_59`, P60/P61 in `VIO_60_63`. Irrelevant, because they carry live smart pins and are never
> ADC channels. It is only a trap for someone who later tries to measure the bus pins directly.

#### ⭐ Why this makes the two-channel choice *mandatory* rather than merely tidy

§9.5 chose **two** ADC channels — the MISO mirror (measurand) and one P2-driven mirror (known-answer
control) — because CS is quasi-static and the second P2-driven line is redundant. **The domain rule
now upgrades that from a preference to a requirement**: the control only *functions* as a control if
it is **compared against** the measurand, and a cross-group comparison compares two different
rulers. **Both must sit in the same four-pin group.**

⭐ **And the hardware agrees with itself:** `SETSCP` captures **exactly four pins at a multiple-of-4
base** — which is **exactly one silicon power domain**. The scope pipe's granularity *is* the ADC
reference granularity. **One `SETSCP` block = one reference domain = our four mirrors at P52–P55.**

#### ⚠ The conflict this exposes, and how the fourth stub resolves it

**ADC mode is a `WRPIN` change, not a rewire**, so the four stubs are re-roled per pass — except for
one clash: **the timing measurand is MISO and the level measurand is *also* MISO**, and one mirror
cannot be digital and ADC in the same instant. So §9.5.1's droop question (does `V_OH` sag as a
burst proceeds?) needs **two mirrors on the MISO net.**

**Drop CS to get it** — framing already comes from the software trigger (§3), so CS costs nothing.
⭐ **And that same second MISO tap is U1's `MISO′` duplicate stub**, the noise-floor channel on the
card-driven net. **One wire, two roles.**

| pin | net | digital (timing) pass | ADC (level) pass | simultaneous pass |
|---|---|---|---|---|
| **P52** | SCK | SCK mirror | ⭐ **ADC control** — P2-driven, known-good levels | SCK mirror |
| **P53** | MOSI | ⭐ **U2 known-answer control** | ADC (redundant — free, so take it) | U2 control |
| **P54** | MISO | ⭐ **the measurand** | ⭐ **ADC measurand** | the measurand |
| **P55** | MISO, 2nd tap | ⭐ **`MISO′` noise floor** | ADC | ⭐ **ADC — live level, alongside timing** |

**All four inside `VIO_52_55`.** Three digital mirrors is the certification minimum (SCK, MOSI,
MISO). CS is dropped and costs nothing.

⭐ **And the freeing consequence:** the `SCK′` duplicate — the noise floor on the *P2-driven* side —
can live at **P48–P51, a different silicon group**, because **digital channels do not care about the
domain at all.** P48–P51 is already inside the same base-48 capture window, so it is free.

### 9.6 Which of the five measurements benefit

| # | measurement | does the ADC help? |
|---|---|---|
| M1 | loop delay | ⛔ **No.** Edge timing; §9.2 forbids it |
| M4 | band cross-check | ⛔ **No.** Rides on M1 |
| M3 | sampling instant | ⛔ **No.** Rides on M1/M2 |
| M2 | eye / edge histogram | ⚠ **Partly, and importantly.** No help with edge *position* or fast ringing — but it supplies the **vertical context the histogram structurally lacks**: the levels the edges are moving *between*. A histogram plus measured `V_OH`/`V_OL` is a far more honest artefact than a histogram alone |
| M5 | continuum vs classes | ⭐ **Yes — and it adds an axis we have never drawn** |

### 9.7 ⭐ THE NEW AXIS: DRIVE LEVEL PER CARD

This is the strongest thing the ADC brings, and it is not a refinement of an existing measurement —
it is a column the campaign has never had.

**Every card in the roster is characterised by timing and by capability. None is characterised by
how hard it drives.** Yet §5.4 shows the one error term the stub swap **cannot** cancel is
`0.693·(R_card − R_P2)·C̄` — it depends on the card's output impedance, and we have never measured
anything about a card's output stage.

**Add `V_OH` and `V_OL` per card, on the same pin, at 400 kHz**, and two things follow:

1. **It is a candidate physical explanation for the stage-4 class.** If stage-4 cards drive
   systematically weaker, the "class" stops being a bare label and becomes a measured property.
   ⭐ **And it is a falsification test for the class itself**: §7.5 says a clean bimodal *delay*
   split falsifies the simple delay model — if the split instead tracks **drive level**, that is
   the mechanism, and the delay was a symptom.
2. **It bounds §5.4's residual per card** rather than leaving it a global estimate.

⚠ **Deriving `R_card` outright needs a known DC load**, which the ~500 kΩ ADC input is not. Fitting a
switchable pull-down would do it — but that **loads the live bus**, and it is exactly the kind of
change this project does not make casually. **It is a separate proposal needing its own decision;
do not fold it into this build.** `V_OH` unloaded is still a usable covariate without it.

### 9.8 What must be verified before relying on any of it

Two unknowns, and the first one could be a windfall:

1. ⭐ **Does a pin in ADC mode still present a digital `IN` to the streamer — and is it the raw
   sigma-delta comparator bit?** *(Non-blocking: §9.5.1's cog path does not depend on the answer.
   This is upside, not a prerequisite.)* If **yes**, the existing 8-pin digital capture picks up the raw
   bitstream **for free, in the same record**, and software can then decimate with any window it
   likes — choosing the time/amplitude trade **per region, after the fact**, which is strictly
   better than the hardware FIR. If **no**, those pins contribute garbage to the digital record and
   must be masked. **Cheap to settle, and worth settling first.**
2. **Does the ADC-mode input present a different capacitance to the stub than a digital input?** If
   it does, an ADC pass and a digital pass are not measuring the same loaded net, and §4.5's
   loading concern differs between them. Levels are robust to this; it matters only if 9.8.1 opens
   the shared-capture route.

⚠ **A third item is a constraint, not an unknown:** the app note warns the ADC works "from ~10 MHz
up" and that **over-clocking to gain resolution is the wrong move — use integration time.** The
level passes should therefore run at a **normal sysclk**, and must not be folded into U3's fine
sysclk sweep.

### 9.9 What the ADC still cannot do

Restating §8.7's limit 1 in its **narrowed** form, so no one over-reads this section:

- ⛔ **No amplitude information at edge timescales.** Ringing, overshoot, reflections and edge shape
  above ~12 MHz remain invisible. The ADC moved the amplitude limit from *"everywhere"* to
  *"anything faster than about two bit periods"* — a real gain, and a bounded one.
- ⛔ **It does not measure the stub's capacitive loading** (§4.5), which is an AC effect.
- ⛔ **It does not help edge timing at all**, so §8.7's limits 2, 3 and 4 are untouched.

---

## 10. ⭐⭐ PURPOSE — WHY THIS INSTRUMENT MATTERS BEYOND THE PHASE QUESTION

### 10.1 It converts this campaign from inference to observation

**The Edge socket has never been probeable.** Every result this campaign holds was obtained by
*diagnosis by intervention*: change the driver, run it, infer a cause from pass and fail. The
sessions 39–41 bands, the `+3` constant, the ~11 ns read-side time constant, the whole notion of a
"stage-4 class" — **all inferred, none observed.** That is why the campaign has been wrong twice
about its own instruments and once about a headline finding: inference has no independent check.

**This instrument is the first direct observation of the bus, ever, in this project.** That is a
change of kind, not of degree — and it is why it deserves to be built and *certified* rather than
run once and believed.

**It also outlives the question that prompted it.** The phase work will close; this stays. It is
the standing bring-up instrument for the driver on **every socket**, including one that does not
exist yet.

### 10.2 Three sockets, one technique

| socket | signals | mirror geometry | span |
|---|---|---|---|
| Edge module onboard microSD | 4 (P58–P61) | ⭐ **four mirrors at P52–P55** (§10.5.1) | one 8-pin window at base 48 |
| external microSD connector | 4 | **2 above + 2 below** | 8 pins |
| future **6-signal 4-bit / quad** card | 6 | **3 above + 3 below** | 12 pins |

**One technique covers all three**, and the 6-signal case scales without redesign — which matters,
because the 4-bit/quad interface is the driver's next performance leap and it will need dialling in
on hardware nobody has characterised.

### 10.3 ⭐ No flying wires — and what that fixes

**The mirrors are adjacent pins on the same header, not 4″ of flying wire.** That is a materially
better instrument than §5.4 was written against, and the numbers move:

| term | 4″ flying wire | adjacent header pin |
|---|---|---|
| propagation @150 ps/in | 0.60 ns | **~0.02 ns** |
| wire capacitance | ~6 pF | **<1 pF** |
| `C̄` (wire + pad) | ~11 pF | **~5.5 pF** |
| **§5.4 uncancellable residual** `0.693·(R_card−R_P2)·C̄` | ≈0.38 ns | **≈0.19 ns** |

⭐ **And it removes an unstated variable.** Flying-wire dress changes between sessions; a header
position does not. Every cross-session comparison this campaign makes has silently assumed the
wiring was the same, and with flying wires it was not verifiably so.

> ⚠ **§5.4's numbers are now a placeholder** — they were computed for 4″ stubs. **Recompute them
> for the real geometry before quoting any of them.**

> ⚠ **One thing gets harder.** If the mirror connection is a fixed adapter rather than removable
> jumpers, **U6's swap becomes impractical** — and U6 is what cancels `Δm` *exactly*. Either keep
> the mirror connections **swappable**, or **prove `Δm` is below the noise floor** by construction
> (matched adjacent traces should put it in the tens of ps). **One or the other is required; the
> geometry does not make the problem go away, it only makes the second option plausible.**

### 10.4 The capture window fits — differently per socket

**4 signals — one 8-pin window, nothing extra.** `[2 mirrors][4 signals][2 mirrors]` is exactly
**8 pins**. The four signal channels sit inside the window and read junk (their smart pins are
live, §1) — **harmless, because each pin's bit is independent; simply ignore those four columns.**
No second cog, no 16-pin mode. **Constraint:** the four signals must sit at offsets **2–5 of an
8-aligned group**.

**6 signals — 12 pins, so the window must grow.** Two options:

| option | cost |
|---|---|
| **16-pin mode at a 16-aligned base** (e.g. P40–P55) | 2 bytes/sample → **half depth**: 16,384 samples = 46.8 µs @350 MHz. §6's overrun history applies — **guard zones from the start** |
| **two cogs, two 8-pin windows** (each cog has its own FIFO — §9.5.1) | needs a **cross-alignment reference**: mirror one common signal into *both* groups so the two records align on its edges |

**16-pin mode is the simpler answer** and 46.8 µs is ample; two cogs is the fallback if depth turns
out to matter more than simplicity.

### 10.5 ⭐ PIN AVAILABILITY — AND THE EDGE SOCKET IS NOT BLOCKED AFTER ALL

From `p2kbHwEdgeStandardModuleEdgeStandardModule` (P2-EC Rev D):

| pins | status |
|---|---|
| **P0–P55** | **fully free** |
| P56, P57 | buffered LEDs — inputs of a **`74LVC2G04GW` dual inverter**; usable, the buffer never drives the pin |
| P58–P61 | flash **and** microSD (shared) — **the four SPI signals** |
| P62, P63 | serial programming — TX/RX to the PropPlug |

**The pin order is `P55 < P56 < P57 < [P58 P59 P60 P61] < P62 < P63`.**

> ⛔ **An earlier revision called this a hard blocker.** It is not. That conclusion came from
> assuming the mirrors had to be the *immediately* adjacent pins, two above and two below, carried
> over from the external-connector case. **Nothing requires that symmetry, and nothing requires
> adjacency** — only free pins on the same header, a few positions away.

#### 10.5.1 ⭐⭐ THE ANSWER: ALL FOUR MIRRORS AT P52–P55

**P52, P53, P54, P55 — four free pins, all below the SPI signals, and everything converges on them:**

| requirement | why P52–P55 satisfies it |
|---|---|
| **all four SPI lines covered** | SCK, MOSI, MISO, CS — one mirror each |
| **one 8-pin capture window** | base **48** is 8-aligned and spans P48–P55, so **all four mirrors land in a single `WFBYTE` capture** at 1 byte/sample. No 16-pin mode, no second cog |
| **U1's eight channels** | P48–P51 are the **four spare channels in the same window** — SCK′ and MISO′ duplicate stubs (the noise floor) plus room to spare |
| **§9's ADC constraint** | P52–P55 is **one four-pin silicon power group** — the ADC's reference domain |
| **`SETSCP`'s pin base** | `D[5:2]` requires a **multiple of 4**, and **52 is** |
| **P62 / P63** | ⭐ **never touched.** No PropPlug interaction, no debug relocation, no isolation switch |
| **P56 / P57** | not needed either — the `74LVC2G04` question becomes moot |

⭐ **So the Edge socket takes the full four-mirror treatment with no flying wires, no serial
changes, and no extra hardware.** Traces run from P58–P61 to P52–P55 — a few positions along the
same header.

> ⛔ **This makes §10.6's debug relocation unnecessary.** It is retained below only because the
> knowledge is worth keeping for a socket where pins ever do get tight.

#### 10.5.2 ✅ THE MODULE QUESTION IS CLOSED — standard P2-EC, confirmed twice

The P2-EC32MB would have killed this plan outright: **P40–P57 are PSRAM** on that variant, taking
away P48–P55 *and* P56/P57. **It is not the fitted board.**

| evidence | where |
|---|---|
| *"✅ CLEARED 2026-08-26 — board swapped, no PSRAM, jumper fitted"* — Stephen hit the PSRAM conflict on an EC32MB and swapped boards the same day | `ROUND-16-RUN-SHEET.md:135` |
| ⭐ **Empirical, not just declared:** session 39's transcript reads `P55 -> SCK (jumper): 4_736` and `P56 -> MOSI: 15` — **P55/P56/P57 demonstrably work as plain input pins on the seated board** | `SOCKET-SHMOO-RUN-NOTES.md:15489` |

**P48–P55 are free. §10.5.1's plan stands, and P55 has already been proven in service as a mirror
pin — it is the existing `P61→P55` jumper.**

#### 10.5.3 ⚠ Capture base — use 48, and do not rely on non-aligned bases

`p2kbArchPinSelection` describes the streamer's pin base **two ways that do not agree**: as a 6-bit
`pin_base << 17` taking any pin (its worked example uses base **20**), and as a `%ppp` 32-pin group
plus a sub-pin field whose table implies **N-aligned** groups for sub-8-pin modes.

⛔ **Do not resolve this by assumption.** This is the same pin-base / mode-constant overlap already
logged as `AMBIGUOUS-1` in the P2KB gaps log, **and it has cost this project a session once.**

✅ **Base 48 is correct under either reading** — which is a further reason for §10.5.1's allocation.
If a non-aligned base is ever wanted, **settle the ambiguity on hardware first**, with the
`-D WRONG_BASE` arm as the control.

### 10.6 Relocating the debug serial — NOT NEEDED, retained for the record

⚠ **§10.5.1 supersedes this section for the Edge socket.** It is kept because the mechanism is real
and may be wanted if a future socket runs out of pins — for example the 6-signal card, or the
P2-EC32MB variant where P48–P55 do not exist.

**The mechanism.** `DEBUG_PIN_TX` (default **62**) and `DEBUG_PIN_RX` (default **63**) are CON
integer constants that move the *debug* stream. **Download stays on P62/P63 — that is the ROM boot
loader, fixed in silicon, and `DEBUG_PIN_*` does not touch it.** `DEBUG_BAUD` defaults to
`DOWNLOAD_BAUD`; `DEBUG_DELAY` covers the sync gap. One caveat in the KB — *"must be 62 for DEBUG
windows to open"* — does not apply to us, since we capture text headlessly.

**Cost, if it is ever taken up:**
- ⚠ **`run_test.sh` would need a second port** — it downloads *and* captures on one device today.
  Prove that on a do-nothing build before any measurement session depends on it.
- ⚠ **A blind spot opens**: anything failing before debug comes up on the new pins is invisible on
  both ports. Keep a known-good old-pins build for bisecting.

**And the pin-by-pin picture, which is the part worth remembering:**

⭐ **With the PropPlug left attached, it conditions only ONE of the two lines — P63.** The
directions are what decide it:

| pin | PropPlug side | conditioned? | usable as a mirror? |
|---|---|---|---|
| **P62** — P2 TX | PropPlug **RX**, an **input** | ✅ **No** — high-Z receiver, a weak pull at most | ✅ **Yes**, once `DEBUG_PIN_TX` moves. The ROM drives P62 only during the serial window, and the SD lines are quiescent by then — the ROM releases P58–P61 to high-Z before opening it |
| **P63** — P2 RX | PropPlug **TX**, an **output** | ⛔ **Yes** — a UART TX **idles HIGH and never stops driving** | ⛔ **Not as a streamer mirror**, while a PropPlug is attached. An always-on *external* driver, for the whole session and not merely during download — the one case a start delay genuinely cannot reach, because our code is not what is driving |

> ⭐ **Scope that correctly — P63 is not useless, and this project already uses it.** The existing
> `-D EDGE_COUNTER` instrument puts a **smart-pin counter on P63 reading SCK at rel−2** (and CS at
> rel−3), which works precisely because **a smart pin's B input can be taken from a relative
> neighbour, so P63's own pin level never enters the measurement.** The PropPlug holding it high is
> irrelevant there.
>
> **The streamer has no such mux — it samples pin `IN` states directly.** So the distinction is:
> **P63 is fine as a smart-pin counter host, and unusable as a streamer mirror.** Those are
> different instruments and the constraint applies to only one of them.

⚠ **And even where P62 is electrically free, it is the *worst* mirror pin available**, for a reason
unrelated to all of the above: it carries **the PropPlug's RX input capacitance plus its cable** —
plausibly **10–20 pF** against the ~5.5 pF a bare short stub sees. That makes P62's mirror the
**slowest-edged channel in the set**, with the largest `Δm` *and* the worst §4.2 Schmitt-asymmetry
contribution. **U6's swap cancels the `Δm`; it does not fix the degraded edge rate.**

⭐ **Capacitance therefore ranks the candidates the same way the capture window already did:**

```
    P52–P55  (bare, short, matched)   >   P56/P57  (+1.5 pF gate input)   >   P62  (+ cable)
    P63  — unusable while a PropPlug is attached
```

**Two independent reasons converging on P52–P55 (§10.5.1).**

> **An earlier revision claimed boot-time flash/SD traffic would corrupt the download. That was
> wrong** — during the ROM's boot attempt nothing is downloading yet, and by the time the serial
> window opens those pins are released. **The only durable constraint is P63's always-on external
> driver**, and §10.5.1 sidesteps it by never using P63.

---

### 10.7 ⭐⭐ CAN THE RELATIVE-PIN MUX REPLACE THE WIRES? — and can it CASCADE?

**Stephen's question:** smart pin on P54 reading rel−2 (P52), then another reading rel−2 (P50) —
does a cascade give us two readers?

**The mechanism, verified** (`p2kbArchSmartPins`, `WRPIN` = `%AAAA_BBBB_FFF_M…_TT_SSSSS_0`):

| field | bits | reach |
|---|---|---|
| `%AAAA` A-input selector | 31:28 | this pin, **rel ±1, ±2, ±3**, this pin's OUT bit — each optionally **inverted** |
| `%BBBB` B-input selector | 27:24 | **same encoding, independently** |
| `%FFF` | 23:21 | A/B logic — `A AND B`, `A OR B`, **`A XOR B`** — plus four debounce filters |

#### 10.7.1 Two readers: **yes — but not by cascading**

**A cascade is not needed, and the direct route is better.** Every pin carries **its own independent
A and B selectors**, so a signal physically on P52 can be watched simultaneously by smart pins on
**P49, P50, P51, P53, P54, P55** — *six* independent readers, no wires, no chaining. And because
each pin has **two** selectors, one pin can watch **two** neighbours at once, or watch their
**XOR** — a pin that goes high exactly when two channels disagree is one `WRPIN` away.

#### 10.7.1a ⭐⭐ THE ONE TABLE — THREE READERS, THREE DIFFERENT ANSWERS

**This is the fact that gets muddled, so it lives in one place.** "Can we see a pin's data on another
pin?" has **three** answers because the P2 has **three different readers**, and they do not behave
alike:

| reader | reads **its own** pin | reads a **neighbour** via the `AAAA`/`BBBB` selector |
|---|---|---|
| **`pinread()` / `TESTP`** | ⚠ the pin's **level** — **but the smart pin's `IN` FLAG instead, if a smart pin is live on it** (logged `FINDABLE-1`; this project has paid for it once) | n/a |
| ⭐ **Smart pin** (counter, timer, ADC…) | yes | **YES for the neighbour's physical READ STATE** — ±1, ±2, ±3. ⛔ **Whether that still holds when the neighbour runs a LIVE smart pin is UNPROVEN** — see the correction below |
| ⛔ **Streamer** | the **physical pad** — ⛔ **corrupted if that pin has a live smart pin** | ⛔ **NO. Measured INERT, session 71. The streamer ignores the mux entirely** |

⚠⚠ **CORRECTION (2026-08-29): the snippet below is STALE AND THE CLAIM ABOVE IT WAS OVERSTATED.**
The three `startCounter()` calls quoted here **are not in `SD_bus_capture.spin2` any more** — they were
replaced by the G9 machinery (`G9_OBSERVER`/`G9_CONTROL` at rel −3, and `P62_OBSERVER`/`P62_CTL_OBS` at
rel −1, `SD_bus_capture.spin2:859-881`). ⛔ **And the live-smart-pin half has never been measured.**
The current source labels P62 rel −1 → P61 SCK **"THE PIN ON TRIAL"** (`:874`), and the gate table at
`DOCs/Research/SD-BUS-INSTRUMENT-GUIDE.md:265` marks G9 **"Not yet run."** `ROUND-16-RUN-SHEET.md:3037`
says it plainly: *"No log carries a G9 verdict, so it has never run on silicon."*

⭐ **Why this correction matters more than its size.** This paragraph was read on 2026-08-29 as evidence
that GAP-2 in `P2KB-GAPS-RUNNING-LOG.md` could be closed, and that log is **hand-delivered to the P2KB
maintainers**. Acting on it would have published a measurement we have only ever *built the experiment
for*. The experiment is a good one — matched control on the same route, two distinct primes so a
cross-wired route cannot read as a pass, and not one `debug()` in the measurement path — but a designed
control is not a result. **Keep this row UNPROVEN until G9 returns a verdict.**

The superseded snippet, kept only so the stale form is recognisable if it resurfaces elsewhere:

```
    startCounter(62, $7000_0000)   ' rel-1 -> P61 SCK    a smart pin reading a LIVE P_TRANSITION pin
    startCounter(56, $3000_0000)   ' rel+3 -> P59 MOSI   measured 15 -- NO WIRE
    startCounter(57, $3000_0000)   ' rel+3 -> P60 CS     THE CONTROL
```

⭐ **`P56 -> MOSI: 15` is a real count taken through the mux with no wire at all.** That is the "yes".
Session 71's inert streamer mirror is the "no". **Both are correct; they are different readers.**

##### What that means for this instrument, stated once

| task | needs a wire? | why |
|---|---|---|
| **Counting or timing** SCK, MOSI, CS | ⭐ **No** | a smart pin reaches them through the mux, live smart pins and all |
| **Capturing a waveform** of MISO, MOSI, CS | **No** | the streamer reads those pads directly; the driver disables their smart pins for the burst |
| ⛔ **Capturing a waveform of SCK** | ⛔ **YES — a wire, always** | only the streamer captures; it cannot use the mux, and SCK's `P_TRANSITION` is live for the whole transaction and corrupts its pad reading |

**That single cell is why the jumper exists, and it is the entire hardware requirement.**

##### And one operational rule that is already settled

⛔ **NEVER configure anything on P63.** Session 73 put a counter there and *"the transcript died at
that exact line"*; session 72 ran one on **P62 with the transcript intact.** The instrument's own
output says *"My briefing had P62 and P63 swapped; the bench's evidence corrected it."*

⚠ §10.7.4 flags that this **contradicts two P2KB pages** on which pin is TX. **The naming dispute is
unresolved; the operational rule is not** — **P62 is the proven-safe observer, P63 is never touched**,
whatever the label turns out to be.

#### 10.7.2 ⛔⛔ REFUTED ON HARDWARE — SESSION 71 ALREADY RAN THIS, AND IT WAS INERT

> ⛔ **CORRECTION, 2026-09-19 — THIS SECTION'S REFUTATION DOES NOT HOLD, AND THE THREE "DEAD"
> VERDICTS BELOW ARE REOPENED.** Session 71's SCK mirror sat on **P62**, which every `debug()`
> reconfigures as the serial transmitter (found in session 132: a P62 counter counted 1,009 of
> 1,009 only when read before the first `debug()`). That run printed before it captured, so its
> mirror was gone before the capture began, and the inert result could not decide the question.
> The documented mechanism is the opposite of this section's conclusion: **the streamer captures
> from `{INB, INA}`**, and a non-smart neighbour whose A input is routed from a bus pin carries that
> pin's level (Silicon Doc v35; Parallax's Spin2 v55 LOGIC example; P2KB `p2kbArchPinCapture`).
> Neighbour capture from a pin running a live smart-pin mode has **not** been measured on silicon,
> here or by P2KB. The text below is kept as the record of what was concluded at the time.

**Everything §10.7.3–§10.7.4a proposed rests on the streamer sampling a pin's redirected `IN`. It
does not. That was measured, not reasoned, and it was measured before this document existed.**

From `diagnostic-tests/SD_bus_capture.spin2`, the `MIRROR` arm's own record:

> *"Session 71 ruled the streamer question empirically and AGAINST my inference. The mirror was
> **INERT** — byte-identical to the control, with bit 6 reading 0 while bit 5 read 1 and bit 1
> reading 1 while bit 2 read 0, so neither mirror tracked its target. The routing was checked
> correct against P2KB's `AAAA` table… IF THE STREAMER SAMPLED `IN`, BIT 6 WOULD HAVE FOLLOWED P61.
> IT DID NOT. **THE STREAMER READS THE PIN, NOT `IN`.**"*

**Consequences, and they are total:**

| proposal | status |
|---|---|
| §10.7.3 "the mirror wires may be unnecessary" | ⛔ **DEAD.** The streamer reads the pad, not the mux |
| the **wireless** option (all four via mux) | ⛔ **DEAD** |
| the **hybrid** (SCK wired, three via mux) | ⛔ **DEAD** — its three mux'd channels cannot reach the streamer |
| §10.7.2's cascade question | ⚠ **moot for capture.** Still open for *smart-pin* instruments, where the `AAAA` selector demonstrably works — that is how `EDGE_COUNTER` counts SCK on a neighbour |
| §10.5.1's **wired** plan | ✅ **UNAFFECTED — and now the only option, not merely the safest** |

> ⭐ **The correct reading of the two facts together**, from the same source: *"the streamer reads
> the pin, AND a live smart pin on that pin corrupts the reading."* Our own driver has said so since
> 2026-01-23 — *"The smart pin **INTERFERES WITH** streamer's direct pin reading"* — which is
> **interferes**, not "the streamer reads the flag."

#### 10.7.3 ⛔ WHY SCK SPECIFICALLY NEEDS A WIRE — and the other three do not

This is the fact the whole mirror concept exists for, and it is narrower than four channels:

| signal | smart pin during a sector read | streamer-capturable directly? |
|---|---|---|
| **SCK** | `P_TRANSITION`, **live for the entire transaction — it IS the clock and can never be disabled** | ⛔ **Never.** Corrupted in an unspecified way |
| MISO | **disabled by the driver** before the streamer burst, deliberately | ✅ Yes |
| MOSI | disabled for the burst | ✅ Yes |
| CS | plain GPIO — no smart pin at all | ✅ Yes |

⭐⭐ **So exactly ONE signal needs a mirror: SCK.** The other three are already readable on their own
pins. The `P61→P55` jumper was never a workaround — **it is the instrument**, and it is what produced
the 4,736.

⚠ **And every streamer-derived SCK figure from sessions 51–73 is VOID** — the sparse ~1-per-3.12 µs
signal, the rate-independence ladder, the concurrency result. All true measurements of a
`P_TRANSITION` completion flag rather than a clock.

#### 10.7.4 ⚠ TWO RECORD DISCREPANCIES TO SETTLE, NEITHER BLOCKING

1. ⛔ **P62/P63 — which is TX?** `p2kbHwEdgeStandardModuleEdgeStandardModule` and
   `p2kbSpin2SpecialConfigurationSymbols` both say **P62 = P2's TX, P63 = P2's RX**. The instrument's
   header says the opposite — *"NEVER PUT A COUNTER ON P63. It is the P2's TX serial line: session 73
   configured it and the transcript died mid-line and never recovered. P62 is the RX side and hosted
   a counter in session 72 with the transcript intact"* — a correction made at session 75 **on
   empirical evidence** (a dead transcript). **Two documents against one measurement. Unresolved.**
   ✅ **Nothing in the current plan touches either pin, so it blocks nothing** — but §10.6's text
   asserts the P2KB reading and must not be trusted until this is settled.
2. ⭐ **The base-alignment ambiguity is already written up** — `DOCs/Agent-Reports/P2KB-FINDINGS-STREAMER-PIN-SELECTION.md`
   — and **the instrument already defends against it**: `modeFor()` **FORCES** `D[22:17]` rather than
   ORing, because `X_8P_4DAC2_WFBYTE`'s own `6<<16` **sets bits 17 and 18**, so the natural-looking
   `CAP_MODE_BASE | (56 << 17)` yields an effective base of **59, not 56.** §10.5.3 rediscovered the
   ambiguity; the tree already had the finding *and* the mitigation.

---

## 11. ⭐ THE TWO-PHASE PLAN — BUILD AND CERTIFY THE DIGITAL INSTRUMENT FIRST

**Phase 1: build the digital instrument and certify it. Phase 2: build the ADC extension only if
Phase 1 leaves a question it can answer — then certify that, and contrast the two.**

This ordering is right for a reason worth stating: **the ADC is a second instrument, not a better
one.** §9.2 shows the two do not compete — they answer disjoint questions on disjoint timescales.
Building both at once would mean certifying neither.

### 11.1 Can we meet the expected digital goals? — the honest answer

**Four of five, and the fifth only after it is renamed.**

| # | measurement | Phase 1 verdict |
|---|---|---|
| M4 | band cross-check | ⭐ **MET** — same-session, 4 cards, ±0.1 ns, with a positive control |
| M1 | loop delay per card | ✅ **MET** — ~±0.1 ns via U3+U4, rate-independence tested not assumed |
| M5 | continuum vs classes | ⭐ **MET** — decisive at ~20σ, inheriting M1's precision |
| M3 | sampling instant | ⚠ **MET AS AN INFERENCE ONLY** — anchored by U2, all else controlled. **It will never be a measurement**; the sampling instant is not observable |
| M2 | the data eye | ⛔ **NOT MET AS SPECIFIED.** Met only in the rescoped form: an ISI-versus-run-length curve, sub-ns, horizontal only |

> ⚠ **Declare M2's rescope and M3's inference status at the START of Phase 1, not in the results.**
> Both are structural, both are already known, and a limit disclosed up front is a specification —
> the same limit disclosed at the end reads as a failure.

### 11.2 ⭐ THE CERTIFICATION SUITE — what must pass before any output is believed

**This is Phase 1's real deliverable.** An instrument that has been wrong twice does not get
believed because it produced a plausible number; it gets believed because it passed gates designed
to catch it being wrong.

| # | gate | must | catches |
|---|---|---|---|
| 1 | `-D WRONG_BASE` arm | **MUST FAIL** | vacuous checks — if it passes, every green result is meaningless |
| 2 | `SCK→MOSI` (U2) | **constant in SYSCLKS** across the sweep | the instrument mis-timing edges; it is a digital pipeline and cannot be otherwise |
| 3 | `SCK` vs `SCK′` (U1) | agreement within a **measured** noise floor | pad skew, synchroniser, metastability — and it *produces* the noise floor the other gates are judged against |
| 4 | ⭐ **4,736 SCK rises per sector read** | reproduced, decomposing **4,096 + 16 + 624** | **the best gate of the set** — a known answer of independent origin, already established by the jumper edge-count work |
| 5 | DC + 137-edge self-tests | pass | the existing discipline, unchanged |
| 6 | zero calibration (U6) | reads **≈ 0** | instrument offset |
| 7 | forward/reverse sweep (U5) | agreement **cell-for-cell** | drift and order contamination |
| 8 | stub swap (U6) | mean stable, half-difference **repeatable** | `Δm`, and proves the cancellation is real rather than assumed |

⭐ **Certification is PER SOCKET.** Different stubs, different pins, different loading, different
encumbrances (§10.5). **A certificate earned on the external socket does not transfer to the Edge
socket or to the 6-signal card.** Gates 3, 4, 6, 7 and 8 re-run on each.

### 11.3 Phase 2 gate — when is the ADC worth building?

**Do not build it speculatively.** Pre-register the triggers now, so the decision is not made by
enthusiasm later. Build Phase 2 if **any** of these fires:

1. A card is suspected of a **marginal high** — the failure §4.1 named and digital cannot see.
2. **M5's delay split is not clean** — then drive level (§9.7) is the next axis to draw, and it is
   the one axis the roster has never had.
3. A card **reads cleanly early in a sector and badly late** — supply droop during a burst, which
   needs level and timing in the *same* transaction (§9.5.1).

If none fires, Phase 1 answered the question and Phase 2 is not owed.

### 11.4 The contrast, pre-registered

State the expected outcome **before** running both, so the comparison cannot be fitted afterwards:

| | digital instrument | ADC extension |
|---|---|---|
| time resolution | **~0.1 ns** (U3 null detection) | ~80 ns (28-tap window) |
| amplitude resolution | **none** | ~50–100 mV, or µV with long integration |
| answers | *when* an edge happened | *what level* the line reached |

⭐ **The pre-registered prediction is that neither subsumes the other and the contrast shows no
overlap.** If the contrast instead shows one instrument answering the other's questions, **something
is wrong with our model of one of them** — and that would be the finding, not the disappointment.

---

## 11.5 ⭐⭐ BUILD READINESS — WHAT ALREADY EXISTS, AND WHAT TONIGHT COULD SETTLE

**The instrument is not a blank page. `diagnostic-tests/SD_bus_capture.spin2` is 119 KB with roughly
thirty build arms**, and much of §7's machinery is already in it.

### 11.5.1 What exists today

| asset | state |
|---|---|
| **`SD_bus_capture.spin2`** | capture cog (`WRFAST`→`SETXFRQ`→`XINIT`→`WAITXFI`), software trigger, guard checks, `captureLanded()`, `plausibleBus()` | 
| ⭐ **`measureLaunchDelay(sckBit, misoBit, csIdx, hp)`** | **M1 is already coded** — line 2092 |
| ⭐ **channel identification from known-truth signatures** | CS low across the burst; SCK period exactly `2×hp`; the mapping is **discovered, not asserted** |
| ⭐ **`-D WRONG_BASE`** | the must-fail control — **certification gate 1 already exists** |
| **`-D SYSCLK_200/250/300`** (350 default) | **M1's four-point grid is already buildable** |
| **`-D EDGE_COUNTER -D SCK_JUMPER`** | the working silicon SCK route — the 4,736 |
| **self-tests** | DC hi/lo and 137-edge, both already in service |
| **hardware fitted** | the `P61→P55` 100 Ω jumper, measured phase-transparent (session 74, four bands four-for-four); card `$0000_0F14` seated |

### 11.5.2 ⭐⭐ The gap is ONE WIRE, and it is a MOVE not an addition

§10.7.3 collapses the hardware requirement: **only SCK needs a mirror.** MISO, MOSI and CS are
already streamer-readable on their own pins.

The capture runs at **base 56**, whose window is **P56–P63**. The fitted jumper lands SCK on **P55 —
one pin outside it.**

```
   base-56 window:   P56  P57  P58   P59   P60  P61   P62  P63
                     bit0 bit1 bit2  bit3  bit4 bit5  bit6 bit7
                      ·    ·   MISO  MOSI  CS   SCK    ·    ·
                                                (corrupt — live P_TRANSITION)

   ⭐ move the jumper P61 → P57 :   bit1 becomes CLEAN SCK
```

⭐ **Moving the jumper from P55 to P57 puts a clean SCK inside the existing window, alongside MISO,
MOSI and CS — four good channels in one capture, with no code change to the window and no new
hardware.** That would be **the first complete four-channel bus capture this project has ever had.**

⚠ **Two cautions on the move:** P57 carries the `74LVC2G04` input (~1.5 pF extra, §10.5), and the
100 Ω's phase transparency was measured **at P55** — so **re-run session 74's four-band control at
P57** before trusting a band result through it. For a *launch-delay* reading the transparency
matters less, because §5.4's `Δm` is what the swap or a both-ways read handles.

### 11.5.3 What 1–3 bench runs tonight would be for

**All three are read-only, need no card write, and the card already seated will do.**

| # | run | what it settles | why tonight |
|---|---|---|---|
| **1** | ⭐⭐ jumper moved **P61→P57**, capture at base 56, **default 350 MHz** | **The first four-channel capture with a clean SCK** — and `measureLaunchDelay()` yields the **first direct SCK→MISO figure this project has ever taken** | It is the whole point of the instrument, and the hardware is one wire away |
| **2** | ⭐ same build, **`-D WRONG_BASE`** | **Certification gate 1 — it MUST FAIL.** If it passes, run 1's numbers are meaningless | Costs one download; without it run 1 is uncertified |
| **3** | ⭐ same, **`-D SYSCLK_250`** (or 300) | **The delay-vs-phase discriminator** — constant in *sysclks* means phase, constant in *nanoseconds* means propagation delay (§7.2). Two points do not bound `D`, but they **rule on which kind of thing it is** | It is the campaign's central question and two points already answer it |

⛔ **Run 2 is not optional and should not be deferred to "later."** The `MIRROR` arm looked correct
and was inert; the streamer SCK channel looked like data for twenty sessions and was a completion
flag. **A must-fail control is the only thing that has ever caught either.**

⚠ **Order matters:** run **2 before 1** if only two slots exist. An uncertified measurement is worse
than none, because it gets believed.

### 11.5.4 What is still missing for full Phase 1

Not needed tonight, and none of it blocks the three runs above:

- **U1's duplicate stubs** (`SCK′`, `MISO′`) — the measured noise floor. Needs two more wires.
- **U2's MOSI known-answer control as a *gate*** — MOSI is already captured; what is missing is the
  assertion that `SCK→MOSI` comes out **constant in sysclks**, and the refusal to report anything
  else from a run where it does not.
- **U6's swap** — needs two stubs to exchange.
- **U3/U4's fine sysclk sweep at runtime** via `CLKSET`, with results buffered and printed only
  after the clock is restored.
- **The certification suite run as a set**, per socket, rather than as scattered arms.

---

## 11.6 ⭐⭐ MEASURED — THE INSTRUMENT WAS BUILT AND CERTIFIED, SESSIONS 81–88

**This section is the record. Everything above it is design; this is what the hardware said.**

### 11.6.1 The certification gates, and what they returned

| gate (§11.2) | result |
|---|---|
| **4 — reproduce a known answer** | ✅ **4,736 SCK rises/sector**, 6/6 reads, decomposing `4,096 + 16 + 624` |
| **2 — a forced signature** | ✅ **ratio exactly 2.000** — SCK 4,681 vs `32768/7`, MISO 2,340 vs `32768/14`, both exact |
| **1 — `-D WRONG_BASE` must fail** | ✅ in place; the launch gate additionally **refused three of four candidate layouts** by design |
| **3 — noise floor** | ⚠ not run — needs the duplicate stubs (§8.1 U1) |
| **6 — zero calibration** | ⚠ not run |
| **7 — forward/reverse** | ⚠ not run |
| **8 — stub swap** | ⚠ not run; ⛔ **session 74's phase transparency was measured at P55 and has NOT been re-measured at P57** — this gates *band* work |

### 11.6.2 ⭐ The five measurements, as they actually stand

| # | status |
|---|---|
| **M1** launch delay | ⭐⭐ **TAKEN.** `mean = 10.000 sysclks`, **one bin, 2,340 edges, zero spread**. Launch = `mean − hp` = **3 sysclks ≈ 8.6 ns** at 350 MHz, ±1 sysclk |
| **M2** edge histogram | ⭐ **exists** — the distribution prints. `$AA` has uniform run length so it shows one bin; the ISI-vs-run-length form needs a mixed pattern |
| **M3** sampling instant | ⚠ unrun. Its anchor (U2's SCK→MOSI control) needs a **write** capture, since MOSI is corrupt on a read |
| **M4** band cross-check | ⚠ unrun. Needs the band sweep in the same session **and** the P57 transparency re-check |
| **M5** continuum vs classes | ⚠ unrun — **but see 11.6.4: it may not need U3 after all** |

### 11.6.3 ⭐⭐ FOUR THINGS THE HARDWARE SETTLED THAT THE DESIGN GOT WRONG

1. ⛔ **"The burst was never in the window" was never true.** It was a **blank probe sector**.
   `$0000_5A5A` returned **0 non-zero bytes, 0 bit transitions**; sector 0 on a P2FMTER volume is
   **10 bytes / 32 transitions**. The capture had been reporting an empty sector correctly for
   twelve sessions. **`secBuf` had held the card's own answer since session 42 and was read zero
   times.** *Suspect the reference before the hardware.*
2. ⚠ **~~The mux cannot feed the streamer~~ — WITHDRAWN 2026-09-19** (see the correction at
   §10.7.2). Session 71's inert result was confounded by its mirror sitting on P62, which every
   `debug()` reconfigures. The documented mechanism is that the streamer captures from `IN`, which a
   non-smart neighbour's routed A input drives, so the wire-free schemes in §10.7 are **reopened**,
   not dead. Neither outcome has yet been measured on a clean rig.
3. ⭐ **Only the clock ever needs a mirror.** The data line is **released for its own burst** —
   MISO for reads, MOSI for writes — so one jumper per socket serves both directions. **The
   4-mirror harness in §10.5.1 was over-specified by 3 wires.**
4. ⭐ **`TESTP` on a smart-pinned pin returns the flag**, which silently prevented arming twice.
   The mirror **repairs** it: a plain pin returns a real level, so the edge-skip design works.

### 11.6.4 ⭐ WHAT THIS CHANGES FOR THE DRIVER — the practical ranking

Only three of the five can change driver code, and the order is not the order they were designed in:

| | driver consequence |
|---|---|
| **M3** | ⭐⭐ *"move the default `align_delay` by N"* — one line, no new runtime machinery |
| **M5** | ⭐⭐ decides the **shape**: a computed knob, or a two-way classifier |
| **M1** | ⭐ decides **phase vs propagation delay** — the model the other two rest on |
| M4, M2 | ⛔ **change nothing.** Confidence and context |

⭐⭐ **And U3 (fine sysclk stepping) may be off the critical path entirely.** 0F14 measures ≈8.6 ns
against the BIT-CENTERING §13 model's ≈16 ns for a stage-4 card — a **2.6 sysclk** difference, **visible on the
existing 1-sysclk grid.** Classifying cards needs no `CLKSET` machinery; only *measuring one
precisely* does.

⚠ **And none of the five gives the driver a runtime capability.** Whatever is learned must come out
as a **rule** (the shipped `effectiveTxAlignDelay()` pattern), a **runtime self-calibration** (read a
known sector at several pads at mount, keep the best), or a table (already rejected). **Whether the
self-calibration is viable may matter more than any of the five.**

---

## 12. Open question, before anything is built

✅ **Nothing on this document is blocked, and no pin question remains open.** The Edge socket's
supposed blocker did not exist (§10.5.1), and the module question is closed — standard P2-EC,
confirmed by the run sheet *and* by P55/P56/P57 working in a transcript (§10.5.2).

**Phase 1 (§11) is buildable as specified.** The remaining unknowns are all things the certification
suite is designed to measure rather than assume.

---

## 14. ⭐⭐ THE SEAM AXIS — WHICH EDGES ACTUALLY MATTER, AND THE ONES WE HAVE NEVER LOOKED AT

**Added 2026-08-26, container, session 91.** This section proposes no instrument. It asks a prior
question: *of all the edges this bus produces, which ones would change what the driver does?* — and
it answers that the campaign has been looking at the wrong ones. Numbered §14 simply as the next section.
(The six *"§13 model"* cross-references in §5.2, §7.1, §8.1 and §11.6.4 are **cross-document** — they
name `BIT-CENTERING-RUN-BRIEF.md` §13, the fixed-delay model, whose 15.0 ns stage-4 figure is the
"≈16 ns" cited in §11.6.4. They read as internal and are now qualified in place.)

### 14.1 ⭐⭐ The reframe: every measurement we have is INTERIOR, every fault we have had is at a SEAM

M1 through M5 are all **interior** measurements. Each treats the burst as an infinite periodic train
and asks about a representative cycle somewhere in the middle: how long after an SCK edge does MISO
move, how wide is the eye, where does our sampling instant sit, is the delay a continuum or two
classes. All five are questions about *steady state*.

**Every fault this project has actually shipped or chased has been a seam fault.**

| fault | where it actually lives |
|---|---|
| hp=5 write cliff | the **first** SCK transition after DIR-rise — the write path's own comment: *"the first SCK transition slips by a full half-period"* |
| stored whole-sector shift (`a41c839`) | `RDFAST`'s variable latency sitting **inside the entry window** |
| Phase 1.5 read fix | `WYPIN` landing after the first base-period boundary |
| wedge → `-3` (§4.3, §7.4) | the **CS** transitions around a card that is programming |
| interrupted burst (session 90) | **gaps** — a continuity property; neither entry, nor interior |

⛔ **An interior measurement cannot see any of them.** A periodic train that is one whole bit out of
index looks *perfectly in phase* from the middle. The campaign has been instrumenting the middle of
the burst, and the driver's failures live at its edges.

### 14.2 ⭐⭐ THE CARD FRAMES BYTES FROM CS — so the ranking is not ours to choose

This is spec, not inference:

> **SD Physical Layer §7.2** — *"Every command or data block is built of 8-bit bytes and is byte
> aligned with the CS signal (i.e. the length is a multiple of 8 clock cycles). **The card starts to
> count SPI bus clock cycle at the assertion of the CS signal.** Every command or data token shall be
> aligned with 8-clock cycle boundary."*
> `DOCs/Specs/Part1PhysicalLayer.txt:27219`

The card's byte frame has exactly one origin: **the CS falling edge.** Everything after it is a
running count of SCK edges from that origin. Our 4,736-edge budget (`4,096 + 16 + 624`) *is* that
count — and we have only ever measured it as a **total, at the end, with the seams unlocated.**

Three consequences, and they set the whole agenda below:

1. ⛔ **One extra or missing SCK edge anywhere between CS assertion and the burst re-frames every
   byte that follows, for the rest of the selection.** It is not a local error, and nothing inside
   the burst recovers from it. A total that comes out right can still be a transaction that was
   wrong in the middle and wrong again in compensation.
2. ⭐ **Phase and index are different quantities.** M1/M3 measure *phase* — where within a bit cell
   an edge falls, a sub-bit quantity. An **index** error is a whole number of bit cells. The fault
   at `a41c839` was an index error: *495/495 bytes shifted, three patterns.* **No phase measurement
   can see it.**
3. ⛔ **Our reference sector is the one pattern that cannot reveal an index error.** LBA 100,000
   holds `$AA × 512`. `$AA` has uniform run length — that is exactly why M2 shows one bin — and a
   one-bit rotation of an alternating pattern **is identical to itself**. Every capture this
   campaign has taken is maximally blind to the precise fault class this driver has actually
   shipped. *This is the same shape of error as the blank probe sector in §11.6.3: the reference,
   not the hardware.*

### 14.3 The six seams in one sector read, and what sits in each window today

A "seam" is a change of control regime on the bus. There are six per `readSector`, and the driver
crosses all six with **interpreted Spin2** on at least one side.

| # | seam | what changes hands | what sits in the window **today** |
|---|---|---|---|
| **S1** | `pinl(cs)` → first command byte | Spin2 → smart pin | Spin2 method entry, `cmd()` framing |
| **S2** | byte → byte in the token poll | smart pin → smart pin | full Spin2 loop: `sp_transfer_8` call/return, `GETMS()`, two compares, `DEBUG` guards |
| **S3** | last poll byte → burst start | smart pin **torn down** → streamer | `pinclear`/`pinf`, then **five Spin2 statements, four of them hub byte reads** (`diag_before_b0..b3`, `diag_spi_period`) |
| **S4** | inside the ORG block | cog → SCK smart pin + streamer | `FLTL`/`DIRH`/`WYPIN`/`WAITX`/`XINIT` — the only seam that has ever been engineered |
| **S5** | `WAITXFI` → CRC bytes | streamer → smart pin **rebuilt** | **eight Spin2 statements**, four of them hub byte reads, then `WRPIN`/`WXPIN`/`pinh` |
| **S6** | last CRC byte → `pinh(cs)` | smart pin → Spin2 | CRC compute, cache commit |

⭐ **S4 is the only seam anyone has ever looked at, and it is the only one with a tuning knob.** S3
and S5 have never been measured, and both of them contain *diagnostic* Spin2 — code added to
observe the burst, sitting inside the window that determines the burst's alignment. That is the
same structural mistake the write path's own comment warns against in capitals (*"a
variable-latency instruction must not sit inside the phase window"*), committed on the read side,
in the name of diagnostics.

⚠ **And `WAITXFI` does not mean "the clock stopped."** P2KB is explicit: *"The streamer-finished
event flag is set whenever the streamer runs out of commands to process"* (`p2kbPasm2Waitxfi`). SCK
is a free-running `P_TRANSITION` armed with 8,192 transitions and **nothing in the driver ever waits
for it.** S5 therefore tears down and rebuilds the MISO smart pin on a clock whose state is
assumed, not checked.

### 14.4 ⭐ THE RANKING — which edges matter, by the only test that counts

§11.6.4 established the test: *does it change driver code?* Applied to seams:

| rank | edge-to-edge measurement | driver consequence |
|---|---|---|
| **1** | ⭐⭐ **CS fall → running SCK edge count at each seam** | The card's own frame origin (§14.2). Converts a 4,736 **total** into a per-seam **budget**. Any index error becomes locatable rather than merely detectable |
| **2** | ⭐⭐ **first SCK rise of burst → streamer's first driven/sampled bit**, *in whole bits* | Decides whether `effectiveTxAlignDelay()`'s sawtooth is a **phase** law or an **index** law. Gates whether `tx_wypin_early` is ever safe to ship |
| **3** | ⭐⭐ **S2 inter-byte gap** (last SCK of byte *n* → first SCK of byte *n+1*) | Largest throughput lever in the driver for small transfers. Decides whether the poll/command loop moves to PASM |
| **4** | ⭐ **S3 `t_entry` and S5 `t_exit`** | Decides whether the diagnostic Spin2 comes out of the windows. Decomposes the census residual (#115) |
| **5** | ⭐ **CS fall → first SCK; last SCK → CS rise; CS rise → next CS fall** | The wedge (`-3`) is a CS-timing question that has only ever been probed **by intervention**, never observed |
| **6** | ⚠ **S5 exit skew: last streamer sample vs last SCK transition** | Read path appears safe *by construction* (below); the write path does not, and neither has been checked |
| — | ⛔ interior eye, interior jitter (M2) | **Changes nothing.** Already ranked so in §11.6.4 |

### 14.5 "Is the streamer content in phase?" — it is THREE questions, and we ask one

| view | what it answers | instrument | can it see an index error? |
|---|---|---|---|
| **Phase** (time) | where in the bit cell the edge falls, sub-bit | mirror capture — M1/M3 machinery, already built | ⛔ **No** |
| **Index** (count) | how many whole SCK cycles between the burst's first edge and the streamer's first bit | mirror capture **+ a non-uniform pattern** | ✅ Yes |
| **Content** (payload) | what the card actually stored or returned | `SD_stored_shift_probe` technique — **no capture at all** | ✅ Yes, directly |

⭐ **The content view is the cheapest and the strongest, and it already exists.** It is what proved
the `a41c839` fault at the card (*495/495 bytes shifted*). It needs no wires, no capture cog, no
alignment argument — and it is **false-negative-only** in exactly the sense Stephen requires of new
verification code: a probe that fails to detect a slip reports "clean," never "shifted."

⛔ **Its one precondition is a pattern with non-uniform run length**, which `$AA` is not. A
position-stamped sector (`byte[i] := i`, or any sequence whose every 8-bit window is unique) makes
the *content itself* name the slip and its size. **This is the single highest-value change on this
page and it is a one-line change to a test fixture.**

Used together the three views cross-check: phase and index come from the capture, content comes
from the card, and they are independent paths to the same number. Agreement is real corroboration;
disagreement localises the fault to the instrument or the driver.

### 14.6 "Is there a huge lag at the boundary?" — and why it is the census's missing term

Define, all in SCK-cycle-equivalents so they compare against payload directly:

```
t_entry  = last SCK edge of the command/token regime  ->  first SCK edge of the streamer burst
t_exit   = last SCK edge of the streamer burst        ->  first SCK edge of the CRC regime
t_gap[n] = last SCK edge of poll byte n               ->  first SCK edge of poll byte n+1
```

The census task (#115) models `total = payload + residual` and asks whether the residual is
clock-invariant (normal) or growing (poll pressure — *ours*, and fixable). **It plans to infer that
from two clock points.** These three quantities *are* the residual, decomposed:

```
residual  =  t_entry + t_exit + SUM(t_gap[n]) + card latency
```

⭐ Measuring the seams answers the census's question **directly rather than by inference from a
two-point fit** — and it separates the one term we control (Spin2 in the windows) from the one we
do not (card latency). A residual that is 80% `SUM(t_gap)` is a driver defect with a known fix. A
residual that is 80% card latency is a card property, and the predictor hunt should stop.

### 14.7 ⭐⭐ SESSION 90 MAY HAVE ALREADY MEASURED THIS, ACCIDENTALLY

Session 90 reported the read burst **interrupted at lower sysclk** — 350 MHz = 64 contiguous
blocks; 250 = 37 blocks over span 41, four gaps; 200 = 27 over span 63, **thirty-six gaps** — and
classified it *"a finding about the driver rather than the instrument."*

⛔ **That classification is wrong, and its own transcripts say so.** This was checked against the
archived logs in session 91, container-side, with no bench run and no new build.

**First, the units.** A block is **64 bytes of serially-packed per-channel bits = 512 samples**, the
buffer is 32,768 samples, and density is **SCK edges per block** = `512/hp`: 73.1 at hp=7, 102.4 at
hp=5, 128.0 at hp=4. That reproduces all three reported densities and also reproduces the M1 pair
exactly (`64 × 73.1 = 4,681` edges = **2,340 cycles** = the SCK 4,681 / MISO 2,340 of §11.6.2).

**Now the actual block shapes**, from the encoding candidate each transcript marks `<<< SAW THE BUS`:

| sysclk | block profile |
|---|---|
| 350 | `73` × **64 blocks, every one** — saturated, no end in view |
| 250 | `102–103` × 33 blocks, then **block 33 → 47**, then `16, 2, 14` at blocks 37/39/40 |
| 200 | `128` × 14 blocks, then **block 14 → 55**, then `16, 15, 1` at 18/20/21, then `13–16` at 45–62 |

⭐⭐ **The burst is perfectly contiguous at every rate. It is not interrupted anywhere. It simply
ENDS inside the window at 250 and 200 MHz** — at block 33 and block 14 respectively — and everything
after that is the post-burst, byte-at-a-time regime. **The "thirty-six gaps" are the seams, not a
broken burst.**

**Why the window slides.** The capture is a fixed 32,781 **sysclks**, so it covers a larger fraction
of a transaction that is itself shorter in sysclks as sysclk falls:

| sysclk | read | window opens | window covers |
|---|---|---|---|
| 350 | 217,944 sysclks (623 µs) | 58.5% in | 15.0% of the read |
| 250 | 174,312 sysclks (697 µs) | 62.4% in | 18.8% |
| 200 | 152,720 sysclks (764 µs) | 63.9% in | **21.5%** |

At 350 the window is narrow enough to sit wholly inside the data phase. At 200 it is half again as
wide *in transaction-fraction* and slides off the end of it. **Every transcript prints these offsets,
and prints `*** THE CAPTURE CLOSED BEFORE THE READ FINISHED. ***` in capitals.** The information
needed to reject the interrupted-burst reading was in the same transcript as the reading.

⛔ **Instrument defect found while checking this: the µs conversions are hardcoded to 350 MHz.** At
the 200 MHz arm the log prints *"capture window: 32_781 sysclks (93 us)"* for what is really 164 µs,
and *"read window: 152_720 sysclks (436 us)"* for what is really 764 µs. Sysclk counts are correct
throughout; **only the parenthesised µs are wrong, and they are wrong on every non-350 arm.** Any
conclusion drawn in µs from a non-350 transcript needs re-checking.

✅ **THE µs DEFECT IS FIXED.** `reportWindowPlacement()` computes its conversions from `CLKFREQ`,
and `SD_bus_capture.spin2:1100` carries the history so it is not re-introduced.

⛔⛔ **BUT THE 93 µs IS NOT STALE. IT IS LIVE, MEASURED, AND IT IS THE INSTRUMENT'S BIGGEST OPEN
DEFECT** *(container, 2026-08-28, checking a bench observation that turned out the other way)*.

Session 115 reported the figure as a leftover from the 32_768-sample era, on the reasonable ground
that the header now prints `window = 229_376 sysclks (655 us)`. **Checked against the A2.2
transcript, it is not.** That header line is the buffer's **capacity**. The same run's GETCT-stamped
WINDOW PLACEMENT block reports what the capture **actually did**:

```
transaction  : 227_048 sysclks (648 us)
capture      :  32_864 sysclks  (93 us)
opened 8_172 sysclks after the transaction began,
closed -186_012 sysclks after the transaction ended.
*** THE CAPTURE CLOSED BEFORE THE TRANSACTION FINISHED. ***
```

**32_864 / 227_048 = 14.5 % coverage** — which is precisely the *"93 µs vs 648–1066 µs = 8.8–14 %"*
the campaign has been routing on. The number was never a leftover. **The instrument declares 655 µs
of depth and delivers 93 µs**, and it says so in every transcript that carries the block.

⭐⭐ **AND THE SHORTFALL IS EXACTLY SEVENFOLD.** `229_376 / 32_768 = 7.000`, and the measured
32_864 sysclks is 32_768 plus 96 of stamping overhead. The capture is landing **one chunk's worth**
of a buffer that needs four `CAP_CHUNK_MAX` chunks to fill — but 32_768 is not `CAP_CHUNK_MAX`
(65_535) either, so ⛔ **do not adopt "the chain is not running" as the cause yet.** It is a lead.

⭐ **THE DECISIVE MEASUREMENT ALREADY EXISTS AND WAS SIMPLY NOT ENABLED.** The capture cog stores
`GETPTR - pBuf` — the bytes the FIFO actually wrote — into `CTLB_ENDPTR`, and `reportReduction()`
prints it as `FIFO endptr` beside the computed expectation. It is behind `RPT_REDUCE`, which the
A2.2 run did not set. **One flag discriminates the whole question:**

| `FIFO endptr` reads | conclusion |
|---|---|
| ≈ **229_376** | the streamer wrote the whole buffer; `T1 − T0` is mis-measured and the *timing* is the defect |
| ≈ **32_768** | the streamer genuinely stopped early; the *depth* is the defect, and G1 has been failing on it |

⛔ **THIS IS ALMOST CERTAINLY WHY G1 FAILS 144 vs 4_736.** A capture that closes 186_012 sysclks
before the transaction ends sees 14.5 % of the read — and 14.5 % of 4_736 rises is ~687, the right
order for a window that caught the command and the token-polling preamble and nothing else. **G1 is
not evidence about the driver until the capture covers the transaction it is judging.**

### 14.7.1 ⭐⭐ AND THE INTER-BYTE GAP IS ALREADY MEASURED — rank 3, from the archive

The 200 MHz tail is not noise. On SCK it is a **regular train of single bytes**: blocks 46, 48, 50,
52, 55, 57, 59, 62, each carrying **exactly 16 edges = 8 SCK cycles = one byte.**

```
byte-to-byte spacing  = 2.286 blocks = 1,170 sysclks = 5.85 µs
the byte itself       =    64 sysclks  (8 SCK cycles x 8 sysclks)
dead bus per byte     = 1,106 sysclks = 138 SCK cycles
gap : byte            = 17.3 : 1
bus efficiency        = 5.5%
```

⭐⭐ **In the byte-at-a-time regime this driver runs the SPI bus at 5.5% efficiency: 138 idle SCK
cycles for every 8 it uses.** That is `t_gap` from §14.6, measured, on hardware, from a transcript
taken for another purpose entirely.

**This confirms pre-registered P2 (predicted >10×, measured 17.3×; predicted <10% efficiency,
measured 5.5%) and P3 (the sparse region is the byte-at-a-time regime, not a fragmented burst).**
Both were called before the archive was opened, in the commit that added this section.

⚠ **Scope it honestly.** This is one card, one sysclk, one instrument, on the *post-burst* stretch —
CRC, trailing clocks, deselect — rather than the pre-burst token poll. The poll loop has more Spin2
per iteration (`GETMS()`, two compares, a `DEBUG` guard) than the CRC path does, so **5.5% is
plausibly the optimistic end.** The 624 non-payload edges of the 4,736 budget are ~39 bytes; at 146
sysclks apiece that is ~5,700 sysclks of bus time carrying 39 bytes, against ~10,700 sysclks of
overhead — a number that now wants confirming rather than inferring.

### 14.8 ✅ The interior is safe by construction — closing a worry rather than opening one

The streamer and SCK are **two independent open-loop generators**, nominally rate-matched, that must
stay in lockstep for 4,096 bits with nothing locking them. That deserves a number rather than a
shrug.

With `spi_period = hp` and `xfrq := $4000_0000 / hp` (one sample per full SCK period):

| hp | xfrq | NCO period (sysclks) | ideal | drift over 4,096 bits |
|---|---|---|---|---|
| 7 | 153,391,689 | 14.0000000131 | 14 | **0.00005 sysclk** |
| 4 | 268,435,455 (after the `-1`) | 8.0000000298 | 8 | **0.0001 sysclk** |

⭐ **Accumulated interior drift is four orders of magnitude below one sysclk, and six below one bit
cell.** The open-loop design is sound, the `xfrq -= 1` correction is not load-bearing for drift, and
**no interior mechanism can produce a bit slip.** Which is precisely the point of this section: if
the interior cannot slip and the driver has demonstrably slipped, **the slip entered at a seam.**

### 14.9 ⭐ IF WE COULD MEASURE ANYTHING — ranked by value per line of new code

Stephen's constraint governs: *less new test code is better*, and *new verification code must be
capable only of false negatives.*

| | measurement | how | cost | risk class |
|---|---|---|---|---|
| **A** | ⭐⭐ **A shared timebase for every seam, with no wires at all** | `GETCT` reads the **system** counter — *"free-running… increments every clock"* (`p2kbPasm2Getct`), **common to all cogs**. Stamp it into a hub array at each regime change, inside the ORG blocks where it costs 2 clocks and is exact; the capture cog stamps its own `XINIT`. Every seam then carries an absolute timestamp on a clock shared with the capture | ~8 `GETCT`+`WRLONG` pairs behind a compile flag | false-negative-only: a missing stamp reads as zero |
| **B** | ⭐⭐ **A non-uniform reference sector** | replace `$AA × 512` with `byte[i] := i` | one line in a fixture | false-negative-only |
| **C** | ⭐⭐ **A sliding capture window** | the transaction is ~620 µs and the window ~187 µs, but density is *exactly* theoretical, so the transaction is highly repeatable. Sweep the trigger offset over repeated reads and stitch | one `WAITX` before `XINIT`, plus a loop | a badly placed window shows nothing — it cannot invent an edge |
| **D** | ⭐ **Running edge count against CS**, not total | count per seam, not per sector | analysis only, on existing captures | — |
| **E** | ⚠ **Is the MISO pad floating during the S3/S5 teardown?** | a **DC** question at a seam — exactly what §9.3's measure-levels-slowly trick is for. **This is the ADC leg's first concrete application**, and §9 currently has none | §9 machinery | §9.8 gates apply |
| — | ⛔ **True analog edge shape at a seam** | not available. §4.1 stands | — | — |
| — | ⛔ **Sub-sysclk on a single shot** | foreclosed: M1 measured **zero spread**, so averaging cannot narrow it. Only varying sysclk does | — | — |

⭐ **A and B together are the whole proposal.** A gives every seam a timestamp on a clock the capture
shares; B makes an index error visible in the payload. Neither needs a wire, a pin, or a bench
session to design. **Both are false-negative-only.**

### 14.10 ✅ WHAT RODE FREE — run in session 91, container-side, no build and no card

All three were done. Results in §14.7 / §14.7.1:

1. ✅ **Signal-gap vs recorder-gap** — **neither.** The burst is contiguous at every rate and simply
   ends inside the window; the window placement is the variable. M1's numbers are unaffected, because
   the 350 MHz window is saturated end to end.
2. ✅ **The S2 inter-byte gap** — **measured: 17.3× the byte, 5.5% bus efficiency** (§14.7.1).
3. ✅ **Window placement against the edge budget** — the window opens 58–64% into the read at every
   arm and covers 15–21.5% of it, and the instrument prints so. ⛔ **Plus an instrument defect: the
   µs conversions are hardcoded to 350 MHz** (§14.7).

### 14.11 ⛔ PRE-REGISTERED, so nothing gets a story fitted afterwards

Following §9's discipline. These are predictions from instruction-timing models, **to be measured,
not asserted**:

- **P1 — `t_entry` (S3) is 200–600 sysclks**, dominated by the five diagnostic Spin2 statements. If
  it measures under 50, the interpreter is far faster than assumed and P2 must be revised down with it.
- ✅ **P2 — CONFIRMED, §14.7.1.** Predicted >10×; **measured 17.3×**. Predicted <10% efficiency;
  **measured 5.5%.** Post-burst regime, 200 MHz, from the archive.
- ✅ **P3 — CONFIRMED, §14.7.** One contiguous run (blocks 0–14), remainder scattered in **exactly
  8-cycle clumps**. The burst is not interrupted at any rate.
- **P4 — ⚠ `tx_wypin_early` is predicted to produce a ONE-BIT INDEX SLIP at hp=7 with the default
  pad.** In that arm `WYPIN` precedes `WAITX tx_pad`, so the first SCK transition lands at tick
  `hp = 7` while `XINIT` lands at roughly `tx_pad + 6 ≈ 10` (±2 for instruction timing). **The clock's
  first rising edge therefore precedes the streamer's first driven bit, and the card clocks in
  whatever `pinl(_mosi)` left — a zero the driver never intended to send.** The ±2 uncertainty does
  not reach the conclusion: 8..12 all exceed 7. The shipped order does not have this exposure,
  because `WYPIN` is last. ⛔ **If this arm ever measures *better* than shipped, that result needs
  explaining before it is believed** — and it must not be promoted to default on a pass/fail read
  alone, because `$AA` cannot show the slip it is predicted to cause (§14.2 item 3).
- **P5 — control limb**: a position-stamped sector written and read back on the shipped build shows
  **zero** shift. Per [[feedback_measure_both_limbs_before_shipping]], the probe is not verified
  until its negative case is measured.

### 14.12 What this changes for the driver

| finding | consequence |
|---|---|
| index ≠ phase, and `$AA` is blind to index | ⭐⭐ **the reference fixture changes**, and every past capture is re-scoped to phase-only |
| diagnostic Spin2 sits inside S3 and S5 | ⭐⭐ **move it out** — the same rule the write path already enforces in capitals |
| ⭐⭐ **S2 measured at 5.5% bus efficiency** — 138 idle SCK cycles per 8 used | ⭐⭐ **PASM poll loop.** No longer conditional: this is the largest throughput lever in the driver for small transfers, and it is the census's residual, identified |
| session 90's interrupted burst | ⛔ **retracted** — window artifact, not a driver finding (§14.7). The burst is contiguous at every rate |
| `WAITXFI` ≠ clock stopped | ⭐ the write path's exit needs an explicit check; the read path is safe by construction and should say so in a comment rather than by luck |
| interior drift < 0.001 sysclk | ✅ **closed** — the open-loop pair needs no defence, and no future session needs to re-open it |
| CS timing never observed | ⭐ the wedge (`-3`) gets its first direct observation instead of another intervention |

⚠ **And the §11.6.4 caveat applies here unchanged:** none of this gives the driver a *runtime*
capability. Whatever the seams say must come out as a **rule**, a **runtime self-calibration**, or a
table (rejected). What the seam axis adds is that **a self-calibration would be measuring the wrong
thing if it swept phase alone** — a pad sweep scored on `$AA` cannot distinguish a correct pad from
one that is a whole bit out.

---

## 15. ⭐⭐ THE FOUR-WIRE RIG — the whole conversation, both directions, one timebase

**Added 2026-08-26, session 91.** §14 established *which* edges matter. This section is the
instrument that can actually see them, and it is a different class of thing from what §2–§11
designed. **The four-mirror harness stops being a phase probe and becomes a bus decoder.**

### 15.1 What changed, and what it retires

| standing position | status |
|---|---|
| §10.7.3 / §11.6.3-3 — *"exactly ONE signal needs a mirror: SCK; the other three are readable on their own pins"* | ⛔ **RETIRED.** True for the burst interior only. `sp_transfer_8()` runs `WXPIN`/`WYPIN`/`DRVL` on MOSI and `WXPIN`/`AKPIN`/`DIRH` on MISO **on every byte**, so through S1, S2, S5 and S6 both carry live smart pins and the direct reads of P58/P59 are corrupted exactly as SCK's is. The verdict did not become wrong — **§14 moved the scope to the seams, where it does not hold** |
| §10.5.1's 4-wire plan, *"over-specified by 3 wires"* | ✅ **REINSTATED**, and now the minimum rather than the maximum |
| §10.7's neighbour-routing schemes | ⚠ **partly revived** — see §15.5. Dead for capture, alive at the landing pads |
| §9.5.2's P52–P55 allocation | ⚠ **superseded** by §15.2's mapping, which is better for a reason §9.5.2 did not consider |

### 15.2 The harness

```
   P58 (MISO) ──100Ω──▶ P48        card → P2      what the card SENDS
   P59 (MOSI) ──100Ω──▶ P49        P2 → card      what the card is TOLD
   P60 (CS)   ──100Ω──▶ P50        P2 → card      what the card is TOLD
   P61 (SCK)  ──100Ω──▶ P51        P2 → card      what the card is TOLD

   capture base 48.  Resistor at the SOURCE end, as on the existing P61→P57 stub.
```

⭐ **A constant −10 translation, and that is the point.** Three properties fall out of the offset
being constant that do not fall out of any other mapping:

1. ⭐⭐ **Equal-length stubs.** All four wires span the same physical distance, so they carry the
   same delay. **Channel-to-channel differentials are only trustworthy if the stubs match** — and
   this is what makes the whole differential method valid rather than merely convenient.
2. **No crossovers.** A straight parallel harness, which is also the lowest-coupling geometry.
3. **Trivial channel↔pin map**: capture bit *k* is bus pin `58+k`. No decoder table, and **no repeat
   of the "hunt for which channel saw the bus"** that today's transcripts perform (`busiest ch=`).

**Power domain:** P48–P51 is exactly `VIO_48_51` — one silicon group (§9.5.2). The ADC pass
therefore works without rearrangement: **MISO (P48) is the measurand and SCK (P51) is the P2-driven
known-level control, on the same ruler.** `MISO′` — §9.5.1's droop second tap — needs no fifth wire:
**re-plug the CS stub onto the MISO net for the level pass**, since CS is irrelevant while measuring
levels.

### 15.3 ⭐⭐ What the landing pads see — and the one precision to hold

**The wire presents the pad value.** It is indifferent to what is driving the source — smart pin or
streamer — so one landing pad serves every regime. That is the property §14 needs and the property
the direct pins cannot offer.

And the four together are **both limbs of the conversation**: three P2 outputs (what the card is
told) and one card output (what it says back), on one timebase, at one place.

⚠ **The precision, and it must not be lost in the write-up.** The stubs tap the **P2 end** of each
net. This is *what the P2 launched* and *what the card returned* — **not** what the card's input pin
saw, which is downstream of the trace, the socket and the card's own threshold, and which the Edge
socket cannot be probed for.

⭐ **The gap is smaller than it sounds, because MISO says what the card DID about it:**

| P2 launched | card answered | fault localises to |
|---|---|---|
| well-formed | correct | — |
| well-formed | wrong | **the net or the card** |
| malformed | anything | **us** |

**That discriminator has never existed on this project.** Every conclusion about a card to date has
been drawn from the *outcome* of a transaction — a status code, a CRC result, whether data came back
shifted — never from the conversation itself. This is the both-limbs shape of
[[feedback_measure_both_limbs_before_shipping]] applied to the bus.

### 15.4 ⭐⭐ It is a protocol decoder now

SCK + MOSI + MISO + CS is exactly the set required to reconstruct **every byte in both directions**:
command, R1, tokens, data phase, CRC, data-response, busy. Sampling margin is ample — 14 samples per
SCK cycle at hp=7, 8 at hp=4.

**Four things that unlocks, in order of value:**

1. ⭐⭐ **Framing stops being inferred.** §14.2: the card counts clocks from CS assertion and frames
   on 8-clock boundaries. With CS *and* SCK on one timebase the running edge count from the CS fall
   is directly available — **§14.4 rank 1, delivered.** A decoder that finds a byte boundary off a
   multiple of 8 from CS **is** an index-error detector, and it is **false-negative-only**: a
   decoder that cannot parse says so; it cannot invent a clean transaction. The position-stamped
   sector (§14.9-B) remains worth having as an independent check, but stops being the only route.
2. ⭐⭐ **§14.7.1's 5.5% gets its attribution.** We measured 138 idle SCK cycles per byte but cannot
   currently say *which* bytes. Decoded, each is named: driver polling `$FF`, or card holding busy.
   **That separates our Spin2 overhead from the card making us wait** — which is precisely the
   census's open question (#115: clock-invariant is normal, *growing* is poll pressure and ours).
   It converts a rate into an attribution.
3. ⭐ **The wedge becomes observable.** §4.3 / §7.4 has been chased entirely by intervention. With
   CS, SCK and MISO together, the card asserting busy and the exact CS motion relative to it are
   both visible — **§14.4 rank 5**, and the first direct look at a defect we have only ever poked.
4. **Every response byte becomes visible**, not only the one `diag_last_token` happens to retain.

### 15.5 ⭐ THE GAP-2 EXEMPTION — neighbour observers work at the landing pads

GAP-2 asks whether neighbour-routing reads a pin that has a **live smart pin** on it. That is the
hard case — it is why session 90's rig watched P61's live `P_TRANSITION` — and it is still
confounded.

⭐ **On a landing pad the question does not arise.** The landing pad is a plain pin: no smart pin, no
`IN` flag, just a pad carrying a voltage. Neighbour-routing a *plain* pad is the easy case that
§10.7.1a already records as working — it is how `EDGE_COUNTER` operates. **Observers at the landing
pads are available today, with no dependency on GAP-2 closing.**

They deliver **smart pins, not capture channels** — mux→streamer remains inert (session 71). That is
not a downgrade, because a smart pin has one property the capture never will:

| | capture | neighbour smart pin |
|---|---|---|
| resolution | 1 sysclk, per edge | aggregate (counts, periods) |
| duration | bounded by hub RAM | **unbounded — the whole transaction, and a write's busy period too** |
| buffer | hub | none |

⭐ **The highest-value single observer would be on SCK's landing pad (P51),** because SCK is the one
signal whose *source* can never be captured — `P_TRANSITION` is live for the entire transaction and
can never be disabled. A counter there would re-measure the 4,736 budget **continuously, across the
whole transaction**, as a standing gate rather than a one-off — **if it could run alongside a
capture. It cannot; see the correction below.**

⚠ **Correction (2026-08-27): the observer is not reachable, and this section previously contradicted
§15.13 about why.** `p2kbPasm2Wrpin`'s smart-pin AAAA/BBBB input selector spans only relative
−3..+3 (`x001`=+1 … `x011`=+3, `x101`=−3 … `x111`=−1), so the only pins that can observe P51 are
P48/P49/P50/P52/P53/P54. P48–P51 **are** the harness, and P52/P53/P54 are **all** inside the
8-pin capture window P48..P55 (§15.2). **There is no pin that can observe P51 and stay outside the
capture window** — not at P52, not anywhere. §15.13's "P52–P55 free for the SCK observer" was
equally wrong, for the same reason.

**Disposition:** the G9 landing-pad counter and every capture arm are made **mutually exclusive**,
enforced with a build-time `#error` in `diagnostic-tests/SD_bus_capture.spin2` — asking for both in
one build fails to compile rather than silently contending for a pin. `seamCensus()` derives the
same SCK-rise count from the captured event stream instead, so **G9 is a cross-check taken on a
separate run, not a requirement a capture run must also satisfy.**

### 15.6 ⛔ RATE IS ALREADY MAXED — depth and channels are the levers

**There is no capture rate to improve.** The instrument runs `SETXFRQ $8000_0000` = **1 sample per
sysclk**, which §3 documents as the ceiling (`p2kbArchNcoTiming`). The three real levers:

| lever | mechanism | ceiling |
|---|---|---|
| **depth** | bigger buffer + `XCONT` chaining | hub RAM |
| **channels** | `X_8P_4DAC2_WFBYTE` → `X_16P_2DAC8_WFWORD` (`$F000_0000`) | 16 pins, 2 bytes/sample |
| **effective resolution** | **vary sysclk** (§5.2) — the only thing that beats 1-sysclk quantization, and M1's zero spread proves averaging cannot | — |

**Chaining, verified:** `WRFAST D[13:0]` is block size in 64-byte units with **`0 = max` (16,384
blocks = 1 MB)**, so the hub side imposes no wrap. One streamer command caps at **65,535 samples**
(count is bits[15:0]). `XCONT` buffers the next command to *"execute on final NCO rollover,
**continuing phase**"* — seamless. Pattern: `XINIT`, `XCONT`, then loop `WAITXMT` / `XCONT`.

⚠ **Correction (2026-08-27): the line this replaces said "`modeFor()`'s forcing should be kept
regardless." That instruction is wrong and must not be followed.** The old `modeFor()` computed
`(CAP_MODE_BASE & !$007E_0000) | ((pinBase & $3F) << 17)`, masking D[22:17] clear before inserting
the base. `p2kbArchModesReference` (`field_notation`) states pin-select bits number *"NONE at
8 pins and wider, where every bit of D[19:16] is fixed."* For `X_8P_4DAC2_WFBYTE` (`$E006_0000`,
`d_19_16 = %0110`), the mask destroys that config nibble, leaving `%0000`, which under mode `%1110`
is the `%p00a` row: `X_4P_4DAC1_WFBYTE` — a **four-pin** mode, silently captured and analysed as
eight channels.

The `$F000_0000` observation above is still true as far as it goes — no bits are set in [22:17]
there, so the forcing is a no-op in 16-pin mode — but §15.13 makes 8-pin the *production* mode,
where the forcing is live and destroys the config nibble every time. "No bits set in 16-pin mode"
is not a reason to keep code that is live and wrong in the mode actually shipped.

`modeFor()` no longer forces; it composes the base with `|` per the same P2KB entry's
`field_notation_caveat` (EF-065), and `diagnostic-tests/SD_bus_capture.spin2` records the reasoning
at the `modeFor()` definition. **This does not retroactively void the sessions 81–88 results
(§11.6):** the old `modeFor()`'s own comment hedged — *"whether it is the CORRECT reading is what
BASE_SWEEP measures"* — and `encodingSweep()` tried six candidate mode words and empirically
accepted the OR-composed one, so those results came through the sweep, not the forced path. But
`encodingSweep()` is retired in the current instrument — the harness settles the channel map by
construction instead — which removes that empirical backstop, so the forcing had to go with it.

#### 15.6.1 ⭐ What 512 KB actually buys

| sysclk | read | 8-pin | 16-pin |
|---|---|---|---|
| 350 | 217,944 sysclks | **213 KB — 42% of hub** | 426 KB — 83% |
| 250 | 174,312 | 170 KB — 33% | 340 KB — 67% |
| 200 | 152,720 | 149 KB — 29% | 298 KB — 58% |

✅ **A whole read fits, at every rate, in both modes.** 8-pin at 350 MHz leaves 58% of hub free;
16-pin at 350 leaves 17%, which is tight but real.

⛔ **A whole WRITE does not fit, and never will.** The programming busy period is the problem:

```
write data phase  (hp=7)   =  57,344 sysclks =   56 KB      fits easily
programming busy  1 ms     = 350,000 sysclks =  342 KB      fits, barely, alone
programming busy  5 ms     = 1,750,000       = 1,709 KB     ⛔ 3.3x hub
```

⭐ **So the write side forces a variable-rate capture**, and that shapes the instrument:

- full rate through command, token, data phase, CRC and the data-response token;
- **decimate through busy** — `SETXFRQ` to a slow rate and `XCONT`, since busy is a level, not an
  edge, and needs only enough resolution to timestamp its onset and release;
- full rate again for the release and the trailing clocks.

⚠ **Changing `xfrq` between chained `XCONT` commands is a GATE, not an assumption.** It is the one
mechanism here with no precedent in this project, and §15.11 registers it as such. The fallback if
it fails is two triggered captures — data phase, then busy release — which costs the continuous
timebase across busy but nothing else.

### 15.7 ⭐⭐ THE EDGE INVENTORY — a READ, end to end

Every edge pair that matters, in transaction order. **"Knob" names what in the driver could change
if the reading is wrong.**

| # | edge pair | regime | what it measures | knob |
|---|---|---|---|---|
| R1 | **CS↓ → first SCK↑** | Spin2→smartpin | setup; **origin of the card's byte frame** (§7.2) | CS sequencing |
| R2 | SCK↑ → MOSI transition, CMD17 | smartpin TX | **phase cell 1** (see §15.9) | — |
| R3 | SCK↑ → MISO transition, R1 | smartpin RX | **phase cell 2**; card launch delay | `miso_wxpin` |
| R4 | **last SCK of byte *n* → first SCK of byte *n+1*** | poll loop | ⭐⭐ `t_gap` — **measured 17.3×, 5.5% efficiency** | ⭐⭐ **PASM poll loop** |
| R5 | MISO `$FF`→`$FE` | poll | token detection latency | — |
| R6 | **last poll SCK → first burst SCK** | S3 | ⭐ `t_entry` — the 5 diagnostic Spin2 statements | move diags out |
| R7 | `pinclear`/`pinf` → card driving | S3 | ⚠ **MISO float window** — a level question, not timing | §9 ADC pass |
| R8 | `DIRH _sck` → first SCK↑ | S4 | launch alignment; the Phase-1.5 rule | — |
| R9 | ⭐⭐ **first SCK↑ → streamer's first sample**, in **whole bits** | S4 | ⭐⭐ **INDEX** — invisible to every phase measurement | `effectiveAlignDelay()` |
| R10 | SCK↑ → MISO transition, burst | S4 streamer RX | **phase cell 3**; M1 = **10.000 sysclks, zero spread** | `align_delay` |
| R11 | last streamer sample vs last SCK transition | S5 | exit skew. Read path safe *by construction* (`align_delay+2` late) — **unverified** | — |
| R12 | **last burst SCK → first CRC SCK** | S5 | `t_exit` — 8 Spin2 statements | move diags out |
| R13 | `WRPIN`/`WXPIN`/`pinh` vs SCK state | S5 | ⚠ smart-pin rebuild under a clock nothing waits for | explicit wait |
| R14 | last CRC SCK → CS↑ | S6 | spec: ≥8 clocks after last data block — **the 16 CRC clocks satisfy it** | — |
| R15 | **CS↑ → next CS↓** | S6 | ⭐ reselect interval — **the wedge's own variable** | reselect policy |

### 15.8 ⭐⭐ THE EDGE INVENTORY — a WRITE, end to end

| # | edge pair | regime | what it measures | knob |
|---|---|---|---|---|
| W1 | CS↓ → first SCK↑, CMD24 | Spin2→smartpin | frame origin | — |
| W2 | SCK↑ → MISO, R1 | smartpin RX | R1 latency | — |
| W3 | SCK↑ → MOSI, `$FE` token | smartpin TX | **phase cell 1** immediately before the handover | — |
| W4 | `pinclear`/`pinl` → first burst SCK | S3-write | ⚠ **MOSI is held LOW** through this window | — |
| W5 | ⭐⭐⭐ **first SCK↑ vs streamer's first driven bit** | S3-write | ⭐⭐⭐ **THE most important edge pair in the driver.** §14.11 **P4** predicts `tx_wypin_early` puts the first SCK edge at tick `hp` while `XINIT` lands near `tx_pad+6` — **the card would clock in a zero we never sent.** `$AA` cannot show it | ⭐⭐ `tx_wypin_early`, `effectiveTxAlignDelay()` |
| W6 | SCK↑ → MOSI transition, burst | S4 streamer TX | **phase cell 4** — the cell the hp=5 cliff lives in | `tx_align_delay` |
| W7 | last streamer bit vs last SCK | S5-write | exit skew — **NOT safe by construction here**; `XINIT` precedes `WYPIN` in the shipped order | — |
| W8 | burst end → CRC bytes | S5-write | MOSI smart-pin rebuild | — |
| W9 | CRC → **data-response token** | smartpin RX | `$05` accepted / `$0B` CRC error / `$0D` write error | — |
| W10 | ⭐ response → **busy onset** (MISO↓) | — | how promptly the card commits | — |
| W11 | ⭐ **busy release** (MISO↑) | — | programming time, **per card** — the number the roster wants | — |
| W12 | busy release → 8 trailing clocks | — | spec: *"8 clocks after the CRC status token"* — ⚠ **never verified in this driver** | trailing-clock policy |
| W13 | trailing → CS↑, and CS↑ → next CS↓ | S6 | ⭐ **the wedge, exactly**: §4.3 reselect-during-programming → `-3` | reselect policy |

⭐ **W5, W7 and W13 are the three that can change shipped driver code**, and none of them has ever
been observed.

### 15.9 ⭐⭐ THE FOUR PHASE CELLS — and the test that has never been possible

Bit phase is not one quantity. It is **four**, one per (direction × mechanism):

| cell | signal | driven by | appears in | measured? |
|---|---|---|---|---|
| **1** | MOSI | smart pin `P_SYNC_TX` | commands, `$FE`, CRC | ⛔ never |
| **2** | MISO | smart pin `P_SYNC_RX` | R1, tokens, CRC, response | ⛔ never |
| **3** | MISO | **streamer RX** | read burst | ✅ M1 — 10.000 sysclks, zero spread |
| **4** | MOSI | **streamer TX** | write burst | ⛔ never directly; inferred from the pad sawtooth |

⭐⭐ **Cells 1 and 3 are the same wire in two regimes. So are 2 and 4's counterparts.** With four
mirrors, **all four cells appear in a single capture** — so *"there should be no difference between
streamer and smart pin other than timing"* stops being an assumption and becomes a **within-capture,
within-pin differential**, which is the strongest form of that test available.

**Three ways it could be false, all of which this rig catches:**

- **drive strength** — `pinclear()` leaves `WRPIN = 0` (default drive); `spi_tx_mode` is
  `P_SYNC_TX | P_OE`. Different drive → different edge rate → a shifted crossing through a fixed
  Schmitt threshold (§4.2);
- **a float window** at the MISO teardown (R7) — a **level** difference, not a timing one, and only
  the §9 ADC pass can settle it;
- **a handover glitch** on MOSI (W4), currently invisible because MOSI's direct pin is corrupted in
  the regime either side of it.

### 15.10 What this finally makes answerable

| question | why it was stuck | what the rig gives |
|---|---|---|
| **high-speed vs standard** | four `E_IO_ERROR` exits all return −7 and are indistinguishable from outside (task #111) | the CMD6 exchange **decoded** — which stage, and what the card actually returned |
| **the banding** | bands are pass/fail maps of *which pad passes*; no reading measures *where centre is* (BITCENTER brief) | the four phase cells at each hp rung → the `pad ≡ −6 (mod hp)` sawtooth tested against **observed phase**, not against pass/fail |
| **card differences** | M5 underpowered; launch delay known for exactly one card | M1 per card, plus W11 programming time and R3 R1-latency — three independent per-card axes from one capture |
| **the wedge** | intervention only; premise already refuted once | R15/W13 observed directly against MISO busy |
| **the residual** | one fitted number (#115) | decomposed into R4 + R6 + R12 + card latency, **and attributed** by decode |

### 15.11 ⭐ CERTIFICATION GATES FOR THE NEW RIG

Nothing below is believed until these pass. Following §11.2, and per Stephen's standing rule that
**new verification code must be capable only of false negatives.**

| # | gate | pass condition | returned |
|---|---|---|---|
| **G1** | reproduce the known answer | **4,736 SCK rises/sector** on the P51 landing pad | ⚠ **PASS (read arm) / NOT TESTED (write arm)** — `260901-022958`, `260901-023359`. ⛔ Now scoped **per arm**, and `G1_EXPECTED_RISES` was itself shown wrong by cross-check (session 132: two independent mechanisms read `4_576`, the same 160 deficit). **Repair open; do not compare against that constant.** |
| **G2** | ⭐ **stub transparency, at the new location** | ⛔ session 74 measured this at **P55** and it has never been re-measured. Must be re-run for **all four**, and the MISO stub specifically — it is the only one tapping a **card-driven** net (§4.5) | ⛔ **not yet run on this rig** |
| **G3** | ⭐⭐ **mirror ≡ direct** | 16-pin window, **CS is the reference**: the only signal with no smart pin at either end, so mirror and direct are both always clean. Their difference **is** the stub delay | ⛔ **not yet run on this rig** |
| **G4** | wrong-base must FAIL | `-D WRONG_BASE`, as today | ⛔ **not yet run on this rig** |
| **G5** | ⭐ **decode round-trip** | the decoder must reproduce the driver's own known command bytes. A decoder that cannot parse must **say so**, never emit a plausible transaction | ✅ **PASS, four for four** — `260831-223327`, `260831-231218`, `260901-022958`, `260901-023359` |
| **G6** | ⭐ **`XCONT` chain seamlessness** | a chained capture across a command boundary must show **no discontinuity** in the SCK grid at the seam | ✅ **PASS, four for four** — same four captures |
| **G7** | ⭐⭐ **mid-chain `SETXFRQ`** | the variable-rate write capture (§15.6.1). **No precedent in this project — treat as most likely to fail.** Fallback: two triggered captures | ⛔ **not yet run on this rig** |
| **G8** | four-stub loading | the bus must behave identically with four stubs as with one. ⚠ Four taps now, one on a card-driven net | ⛔ **not yet run on this rig** |
| **G9** | landing-pad neighbour | a counter on P52 reading P51 (rel−1, **plain** pad) must return **4,736** — the GAP-2 exemption, tested on the easy case, **as its own build** (§15.5's correction: G9 and every capture arm are mutually exclusive, enforced with a build-time `#error`) | ⛔ **not yet run on this rig** |

⚠ **G1, G5 and G6 have now been executed on this rig; G2, G3, G4, G7, G8 and G9 have NOT — say so
plainly, so an unrun gate does not read as a passed one.** Verdicts are read from the `gates=` field
of each capture's `[[CAP-H]]` header, and the standing record with its evidence is
`DOCs/Research/BENCH-CERTIFICATION-RECORD.md`. ⭐ `G1:NOTTESTED` on the write arm is CORRECT
behaviour rather than a gap: `g1Verdict()` returns NOT-TESTED when no established count exists for
an arm instead of fabricating a verdict. For context only, because it does not transfer: the *prior* one-wire rig (capture
base 56, SCK jumper moved to P57 — §11.5.2, not the four-mirror harness this section certifies)
passed its own certification suite's gates 1, 2 and 4 (§11.6.1: `-D WRONG_BASE` failing as required,
the forced SCK/MISO ratio signature, and the 4,736-rises reproduction). That suite's gate 3 (the
noise floor) and gates 6, 7 and 8 (zero calibration, forward/reverse sweep, stub swap) were **never
run there either**. Different rig, different base, different pins — none of it certifies G1–G9.

⚠ **Correction (2026-08-27): G3 does NOT settle §10.7.4's P62/P63 TX-vs-RX record "for free."** This
section previously claimed it did. During a capture the main cog is asleep in `WAITATN` inside the
driver call, so no `debug()` runs and there is **no serial traffic in the capture window at all** —
a quiet reading on P62/P63 proves nothing about which pin carries debug TX, it only proves the main
cog was waiting. Settling that record needs a capture taken while a `debug()` statement is actually
executing, which G3 as specified does not provide.

### 15.12 ⛔ What it still cannot do

§4 stands, narrowed only where §9 narrows it:

- **no amplitude axis** in the digital pass — R7's float window and any marginal high need the ADC
  pass, and a mirror cannot be digital and ADC in the same instant;
- **rise and fall are timed at different voltages** (1.65 V / 1.35 V) — width measurements carry an
  unmeasurable bias; rise-to-rise differentials do not;
- **1-sysclk quantization**, and **M1's zero spread forecloses beating it by averaging** — only
  varying sysclk narrows it;
- **the card's own input pin is not observable**, and the Edge socket is not probeable (§15.3);
- **a whole write does not fit in hub** (§15.6.1) — variable rate or two captures, either way.

### 15.13 ⭐ THE SHAPE OF THE WORK

Two phases, and the split is **build the thing / use the thing**:

**Phase A — build and shake out the instrument.** Four-wire harness, 16-pin certify pass, 8-pin
production mode, `XCONT` chaining to whole-transaction depth, variable-rate write capture, the
decoder, and G1–G9. **Nothing is measured until this passes.**

**Phase B — build each measurement, shake it out, then characterize.** The edge inventories of §15.7
and §15.8 are the work-list, **ordered by driver consequence, not by transaction order** — W5, R9,
R4 and W13 first, because those four are the ones that can change shipped code. Then a card set
chosen to *exhibit* the differences rather than to cover the drawer.

⭐ **Production runs are 8-pin at base 48; 16-pin is a certification mode.** The decode needs exactly
four channels, so 8-pin carries the science at half the bandwidth and twice the depth per byte, with
P52–P55 free for driver-toggled seam markers captured *within* the same 8-pin window. ⚠ **Correction
(2026-08-27): they are not free for an independent SCK observer** — that claim contradicted §15.5,
and §15.5 now carries the resolution: P52/P53/P54 are the only pins that can neighbour-read P51, and
all three sit inside this same capture window, so the G9 landing-pad counter is a **separate,
mutually-exclusive build**, not a channel this window has spare. **Certify wide, run narrow.**

### 15.14 ⭐⭐ THE RESOLUTION LOCK — and the scaling test that breaks it

**Raised by Stephen mid-design, session 91, and it is a real conflation — including one in §15.6's
own table.**

#### 15.14.1 ⛔ The lock: oversampling ratio IS the parameter under test

The sampler runs at 1 sample/sysclk. SCK is `P_TRANSITION` counting sysclks, so its period is
**exactly `2 × hp` sysclks**. Therefore:

```
    samples per SCK bit cell  =  2 x hp        ALWAYS
    hp = ceil(sysclk / (2 x f_spi))
```

| sysclk | f_spi | hp | **samples/cell** | cell |
|---|---|---|---|---|
| 350 | 25 MHz | 7 | **14** | 40 ns |
| 350 | 43.75 | 4 | **8** | 22.9 ns |
| 200 | 25 | 4 | **8** | 40 ns |
| 350 | 12.5 | 14 | **28** | 80 ns |
| 350 | 400 kHz | 438 | **876** | 2.5 µs |

⛔ **There is no combination of sysclk and f_spi that decouples them.** Resolution is welded to `hp`,
and `hp` is the very parameter the banding work is about. **You cannot zoom in on hp=4** — slowing
down to get more samples per cell *makes it a different hp*, and you are then measuring a cell that
does not ship.

⚠ **Correction to §15.6:** that table lists *"vary sysclk"* as the resolution lever, citing §5.2.
True, but incomplete — **varying sysclk at fixed `f_spi` also varies `hp`**, so the resolution axis
and the condition axis are the same axis. §5.2's lever is real but it buys resolution *by changing
the condition*, which is exactly the confound.

⚠ **And a practical consequence:** at high oversampling a capture covers very few bits. At
`f_spi = 400 kHz` a 32 K window holds **37 bit cells**. So high-`osr` work is a **seam instrument** —
a few bytes at enormous resolution — and low-`osr` work is a **burst instrument**. That split maps
exactly onto §14: seams need resolution, the burst needs span.

#### 15.14.2 What survives a speed change, and what does not

The discriminator is the **units of the thing being measured**:

| class | example | survives a speed change? |
|---|---|---|
| ⭐ **Structure** — counted in *bits* | R9/W5 index; W5's *ordering* (does the first SCK edge precede the streamer's first driven bit?); framing against CS; decode correctness | ✅ **Yes.** Measure it wherever it reads most easily |
| ⭐ **Our own intervals** — counted in *sysclks* | `t_entry`, `t_exit`, `t_gap`, `align_delay`, `tx_pad` | ✅ **Yes** — they are `WAITX` and instruction counts, independent of `f_spi` entirely |
| ⛔ **Margin** — a *fraction of the bit cell* | where centre is, eye width, which pad wins, why hp=5 loses | ⛔ **No.** These exist only near the margin. At 400 kHz the launch delay is 0.3% of the cell and **nothing fails** |

⛔ **This project has already paid for that last row once.** From `effectiveAlignDelay()`'s own
comment: *"That sweep reached 43.75 MHz by SETTING the clock, which leaves the card in default speed
mode driven above spec… **Measuring the convenient state instead of the shipping state inverted the
conclusion.**"*

⭐ **So the rule is: structure may be measured at convenient speed; margin must be measured at
shipping speed.** And a measurement must say which it is before it is taken.

#### 15.14.3 ⭐⭐ THE SCALING TEST — two axes, three verdicts

**Stephen's point, and it is the resolution of the whole worry: this rig can *test* whether a
quantity stays relative to the speed change.** Two independent knobs separate three cases that have
never been separated:

| hold | vary | separates |
|---|---|---|
| `f_spi` | **sysclk** | bit cell fixed in ns, sysclk period changes → distinguishes **ns-constant** from **sysclk-constant** |
| **sysclk** | `f_spi` | sysclk fixed in ns, bit cell changes → distinguishes **fraction-of-cell** from **ns-constant** |

| a measured interval `D` is… | …therefore it is | whose |
|---|---|---|
| constant in **sysclks** | a `WAITX` / instruction count | ⭐ **ours — fixable** |
| constant in **nanoseconds** | a **propagation delay** | the card's silicon (the BIT-CENTERING §13 model) |
| constant as a **fraction of the bit cell** | a true **phase** | the interface |

⭐⭐ **This is M1's open question, finally given its axes.** §7.2 posed exactly this fork — *"`D`
constant in ns → it is a PROPAGATION DELAY; `D` constant in sysclks → it is a phase"* — and §11.6.2
records that **only the 350 MHz point exists.** The `f_spi` axis has never been drawn at all.

⭐ **And the four-wire rig makes the test cheap**, because both limbs are in one capture. Today a
speed comparison means comparing runs taken under different conditions. With four mirrors the
*within-capture* differentials are fixed points — MOSI-vs-SCK and MISO-vs-SCK are measured against
each other in the same sample — so only the *grid* varies between runs, not the measurement method.
**That is the difference between a comparison and a control.**

#### 15.14.4 ⚠ The axis the BITCENTER brief does not draw

`BIT-CENTERING-RUN-BRIEF.md` builds a sysclk grid: a constant-rate row (hp 4/5/6/7 at exactly
25 MHz via sysclk 200/250/300/350) and a constant-`hp` row (hp=4 at 25 / 31.25 / 43.75).

⛔ **Both rows move `hp`, and `hp` is `osr`.** So every cell in that grid is measured at a *different
resolution*, and the brief's own complaint — that the residues confound `hp` with bit rate — is
**reproduced by its replacement grid**, one level down. `f_spi` at fixed sysclk is the third axis,
and it is the one that holds sysclk period constant while moving the cell.

⭐ **This does not invalidate the brief.** Its rows are the right rows for a *margin* question, which
is what bit-centering is. What §15.14 adds is that the brief's readings must be labelled
**margin**, so nobody later reads a structural conclusion off them — and that the **structural**
questions (R9, W5, framing) should be taken on a separate, high-`osr`, low-`f_spi` pass where they
are unambiguous, then confirmed to be `hp`-invariant rather than assumed so.
