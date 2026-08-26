# Four-mirror capture — design state, for resuming after a context clear

**Status 2026-08-26:** design conversation, nothing built. The baton is held by the
**container**; no bench run is pending. Everything below is unblocked by hardware — the jumper
and its 100 Ω are fitted and measured transparent.

⚠ **Stephen flagged "a whole other leg we haven't spoken of" that should be considered before
building. That has not been raised yet — ask for it before acting on this document.**

---

## 1. Where the campaign stands (so this reads from cold)

| front | state |
|---|---|
| Streamer capture of SCK | **Dead, structurally.** A live smart pin blocks the streamer's read of that pin, and `SCK`'s `P_TRANSITION` can never be disabled — it *is* the clock |
| Edge counting via jumper | **Working.** 4,736 SCK rises per sector read, decomposing exactly (4,096 + 16 CRC + 624 command/R1/poll/trailing); MOSI 15 |
| hp=5 write cliff | **Fixed and proven on silicon.** Losing pad ≡ −6 (mod hp); `effectiveTxAlignDelay()` moves 4 → 6 at hp=5 only |
| Read side | **Different mechanism** — one clean window, ~11 ns fixed time constant, not a phase |
| Wedge §4.3 | **Confirmed twice.** Prompt reselect during programming → `-3`. Wedge is **transient** (re-init returns 0) |
| §7.4 item 4 ("don't deselect") | **Premise refuted.** Holding CS asserted still returns `-3` — the deselect is *not* what arms the rejection |
| Owed | **Full re-parade** (driver + roster moved repeatedly), and the stale **590** test total from that parade's own `ShowTestEndCounts()` |

---

## 2. The proposal

**Mirror all four bus signals to four ordinary pins and capture those**, rather than capturing the
bus pins directly.

Stephen's framing: *"4 regular pins reading 4 smart pins… there should be nothing you can't see."*

**Why it works:** the blocked channel is blocked because a smart pin is live on it. A mirror pin
carries no smart pin, so the streamer reads it normally. This is already proven for SCK — the
existing P61→P55 jumper is exactly this, and it is what produced the 4,736.

**Pins:** four adjacent free pins inside one 8-aligned group, e.g. **P48–P51**, captured with an
8-pin `WFBYTE` mode at base 48 (1 byte/sample). Base 48 is 16-aligned, which also sidesteps the
pin-base/mode-constant overlap that cost a session earlier (`AMBIGUOUS-1` in the P2KB gaps log).

---

## 3. Resolution — the numbers, computed

**Quantisation:** 1 sample = 1 sysclk.

| sysclk | ns/sample | samples/bit @hp=7 | @hp=4 |
|---|---|---|---|
| 200 MHz | 5.000 | 14 | 8 |
| 250 MHz | 4.000 | 14 | 8 |
| 300 MHz | 3.333 | 14 | 8 |
| 350 MHz | **2.857** | 14 | 8 |

**Depth**, 8-pin mode, 1 byte/sample:

| buffer | samples | hp=7 (25 MHz) | hp=4 (43.75 MHz) |
|---|---|---|---|
| 16 KB | 16,384 | 1,170 SCK cycles ≈ 146 B | 2,048 cycles ≈ 256 B |
| 32 KB | 32,768 | 2,340 cycles ≈ 292 B | **4,096 cycles = the entire 512-byte data phase** |

> At hp=4 the whole data phase is 4,096 × 8 = **exactly 32,768 sysclks**. A 32 KB capture records
> a complete high-speed transaction rather than a window.

**Sub-sample resolution by sysclk dithering.** A fixed delay quantises to `floor(D × f)`, so
several sysclks bound it from both sides. Worked for D = 11 ns:

| sysclk | samples | bound |
|---|---|---|
| 350 MHz | 3 | [8.57, 11.43) |
| 300 MHz | 3 | **[10.00, 11.43)** |
| 250 MHz | 2 | [8.00, 12.00) |
| 200 MHz | 2 | [10.00, 15.00) |

**Four sysclks bound an 11 ns delay to ±0.71 ns.** This is the same technique that produced the
~11 ns read-side constant from band edges, so it is already validated on this campaign's data.

---

## 4. ⭐ The SCK wavefront offset — the precise finding

**Question (Stephen):** SCK reaches its mirror through 4″ of wire and a series 100 Ω; the other
three are connected within the P2. *Can we calculate out the difference?*

**Computed from `p2kbArchIoPinTiming` (150 ps/inch; Schmitt +ve threshold 1.65 V of 3.3 V;
Schmitt adds +1–2 ns; 10 pF ≈ +1 ns rise):**

| component | value |
|---|---|
| wire propagation, 4 in × 150 ps/in | 0.60 ns |
| RC at the receiver: 100 Ω × ~11 pF (≈6 pF wire + ≈5 pF pad), 50% crossing = 0.693 τ | 0.76 ns |
| slower edge through the Schmitt | ~0.20 ns |
| **total** | **≈ 1.56 ns** |

**The RC term exceeds the propagation term** — it is the resistor into pad-plus-wire capacitance
doing most of the work, not the four inches.

**Against the sample:** 0.31 samples at 200 MHz, rising to **0.55 samples at 350 MHz.**

⛔ **CALCULATION ALONE IS NOT SUFFICIENT.** Honest uncertainty is **±0.6 ns**, because pad and
flying-wire capacitance are estimates rather than datasheet values — and the target effective
resolution is ±0.71 ns. **Calculating it out would consume the entire error budget.**

### 4.1 Fix A — make it common-mode (design)

**Mirror all four through identical 4″ + 100 Ω.** Every channel then carries the same ≈1.56 ns
and it cancels in any channel difference — and every quantity we want *is* a channel difference.

> **This is the real argument for four wires: cancellation, not visibility.** It requires the four
> wires be cut **the same length**; ragged lengths manufacture the skew being removed.

### 4.2 Fix B — measure it (calibration)

An **asynchronous** edge dithers uniformly across the sample window, so the **fraction** of edges
where mirror and direct land in different samples **is** `delay ÷ sample_period`. **MISO is
card-driven, hence asynchronous.**

Expected fraction at 350 MHz ≈ **55 %**:

| edges | fraction error | → delay error |
|---|---|---|
| 500 | ±2.23 % | **±0.064 ns** |
| 4,096 (one sector) | ±0.78 % | **±0.022 ns** |

**One sector read calibrates the path to ~20 ps.** This turns quantisation from the limit into
the instrument.

*Note a sub-sample delay canNOT be resolved by comparing two* synchronous *edges — a
sysclk-synchronous signal lands on a sample boundary and the offset shows as a fixed 0-or-1
sample, identically at every reachable sysclk. The asynchronous source is what makes it
measurable.*

### 4.3 Do both

Identical wires for cancellation, **and** the fractional calibration to prove the cancellation is
real rather than assumed — the same discipline as the DC / 137-edge self-test pair.

---

## 5. What it is for — the five deliverables

Originally promised for the streamer instrument, which turned out unable to read SCK. **The
jumper revived them by putting SCK on a pin with no smart pin on it.**

1. **SCK→MISO launch delay per card, in sysclks.** Most directly obtainable. Anchoring — finding
   bit boundaries — was the old blocker and is solved by having a visible clock.
2. **The data eye.** Derived from the same capture, accumulated over many bits. The effect is
   ~4 samples wide, so this needs the multi-sysclk accumulation, not a single run.
3. **Where our sampling instant sits in the eye.** ⚠ **Weakest of the five.** MISO's smart pin is
   *disabled* during capture, so the sampling instant cannot be observed — only computed from the
   mode relative to the SCK edge. To make it observational: two passes on the same sector, capture
   the waveform in one and let the driver read normally in the other, then check the decoded byte
   against what the waveform says. **Trap:** `align_delay` moves the *streamer* start, which is
   not the same quantity as where the MISO smart pin samples.
4. **Cross-check against the band-derived ns edges.** ⭐ **Do this first** — it is a falsifiable
   test rather than a survey, exercises the whole capture path, and we already have ~11 ns from an
   independent route. **Disagreement would be worth more than agreement.**
5. **Continuum vs two classes across cards.** Last; needs cards. Decides whether a per-card
   *runtime* pad is coherent — which is Stephen's stated goal (best performance on every card,
   decided at runtime, not compile time). The write-failure specimen `$0000_0E2F` may never be
   seated.

---

## 6. Build constraints, learned the hard way

- **16-pin mode writes 2 bytes/sample.** A previous overrun in that mode wrote past a 32 KB buffer
  into the driver's DAT and corrupted the mailbox mid-read. **Guard zones from the start.**
  8-pin mode at 1 byte/sample avoids it and doubles depth.
- **Four stubs, not one.** One 100 Ω stub was measured phase-transparent (session 74's four bands
  reproduced exactly). **Four must be re-verified the same way, not assumed** — same control, same
  card `$0000_0F14`.
- **The eye edges are digital.** We see when the P2's input register changes state, not the analog
  crossing. For deciding where to sample, that is arguably the right quantity — but say so rather
  than implying a scope-grade eye.
