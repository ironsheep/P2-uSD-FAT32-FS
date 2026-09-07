# THE THREE-CHANNEL STANDING OBSERVER GATE — design, phase 1

**Status:** DESIGN ONLY. No `.spin2` was edited to produce this. Task «#179», Sprint 1 §5 of
`DOCs/Plans/INSTRUMENT-REPAIR-SPRINT-PLAN.md`. Written against tree `34921fe`.

**Outcome row (of the task's pre-registered table): (b), with a bounded (c) and a bounded (d).**
A design covering all seven required points exists. It is **three channels, but not on one pin** —
the task text's "P57 observes MISO `+1`, MOSI `+2`, CS `+3`" describes P57's *reach*, and a smart
pin has **one** `%AAAA` selector, so those three offsets are three different configurations of one
counter and cannot be simultaneous. Three channels therefore need three pins, and the assignment is
**forced, not chosen** (§1). The mirror's edge count **cannot** be had without extending the
reduction, so that extraction is specified here (§2) — that is limb (d), and it is small.

---

## 0 · What was checked before designing, and what it settled

| checked | result |
|---|---|
| `.claude/rig-state` — fixture map, standing pin constraints | mirrors `P58→P50 P59→P51 P60→P52 P61→P53`; **`P47`/`P56` named available as watchers outside the window**, `P48`/`P49` as same-domain observers; `P61→P57` 100R jumper **permanently `unknown:`**; ⛔ never configure `P63` |
| `SD_bus_capture.spin2:182 / :198 / :205 / :563` | read in full; the P62 exclusion holds (§8) |
| `p2kbPasm2Wrpin` (local KB cache) `source_select` | **authoritative** `%AAAA` table, quoted in §1 |
| `p2kbArchSmartPins` `non_dac_smart_pin_modes` | **`x0 = disabled regardless of DIR`** — `TT=%00` observers cannot drive. Verified, not recalled |
| `p2kbArchSmartPin01110CountAEdgesOptionalBDec` | `X=0` ⇒ continuous totaliser, `Z` always holds the net count; `Y[0]=0` ⇒ count A **rises** only |
| `p2kbArchSmartPins` `what_needs_reset` | changing `%AAAA` **requires `DIRL` first** — a re-route resets the count. Load-bearing in §4 |
| **eight stored `.cap` files in `TEMP-NO-COMMIT/`** | ⭐ answered three questions that would otherwise have cost a bench run — see §0.1 |

⭐ The `.spin2` file carries **zero** non-ASCII characters (measured, `LC_ALL=C grep -c`). §9 of the
sprint plan's *"54-character baseline"* does not describe this file. The invariant the implementer
inherits is the gate's verdict — `cd tools && ./check_style.sh --strict`, rc=0, zero FAIL — never a
hand-carried number.

### 0.1 ⭐⭐ Three things measured off artifacts already on disk, before asking for hardware

Decoded directly from the stored `.cap` payloads (channel map `b2=MISO' b3=MOSI' b4=CS' b5=SCK'`),
`n=3` ordinary read captures (`260831-223327`, `260901-022958`, `260901-192245`):

| | MISO' | MOSI' | CS' | SCK' |
|---|---|---|---|---|
| rises, CS-fall → CS-rise | 1_032 | 9 | 1 | 4_528 / 4_520 |
| rises, **after** the CS rise | 1 | 6 | 1 | 128 |
| **rises, whole window** | **1_033** | **15** | **2** | **4_656 / 4_648** |

1. ⭐ **MISO does not float after deselect.** The driver's own comment
   (`micro_sd_fat32_fs.spin2:13009`) says the pull-up *"does not exist here"* and that a released
   MISO has *"no configured mechanism behind it — UNRESOLVED, punch-listed"*. That made an
   unbounded post-deselect toggle the single largest threat to this gate. **It does not happen:
   2 transitions in ~465 µs of idle window, not the ~115_000 a genuinely floating pin produces**
   (the synthetic `CERT_EXPORT` buffer in the same directory shows what ~115_000 looks like). The
   comparison interval is therefore well-behaved and the gate is viable.
2. ⛔ **There is a post-deselect tail and it is not small on SCK: 128 rises, 6 on MOSI.** Those are
   the driver's trailing clocks. The counter brackets the whole `readSectorRaw()` call and sees
   them; a mirror count taken over CS-fall→CS-rise would not. **This is why §2 counts the mirror
   over the WHOLE WINDOW and not over the selected interval** — an evidence-backed choice, not a
   preference.
3. ⛔ **Every stored `WRITE_CAPTURE` has no CS rise in its window** (`cs_rise=None`, n=3),
   confirming the file header's W13 statement. On such a run the window does **not** contain the
   whole transaction, the counter does, and the pair is not comparable. §5 makes that a **computed**
   runtime condition (`csRiseAt < 0`), never a hand-maintained arm list.

⭐ **MOSI's counts are SMALL — 15 rises, not thousands.** MOSI carries a 6-byte command frame and is
then held high through the payload. A reader who expects a four-figure MOSI number will misread a
healthy run; the report must not imply one.

---

## 1 · Pin and observer assignment — FORCED, and solved from the most-constrained channel out

### 1.1 The reach rule, from P2KB rather than recall

`p2kbPasm2Wrpin`, `source_select` (low three bits of `%AAAA`, `D[31:28]`):

```
x000 this pin      x001 rel +1      x010 rel +2      x011 rel +3
x100 this pin's OUT bit (driven by cogs)
x101 rel -3        x110 rel -2      x111 rel -1
```

This reproduces the file's existing `G9_ROUTE_MINUS1 = $7000_0000` (`%0111` = −1) and
`G9_ROUTE_MINUS3 = $5000_0000` (`%0101` = −3) exactly, so the table and the tree agree.
⭐ `+3` is `%0011` = **`$3000_0000`**.

### 1.2 The enumeration, and why there is only one answer

Candidate observers are pins within ±3 of a source that are not themselves sources, not the debug
pins, and not the four landing pads:

| source | pins within ±3 that are usable |
|---|---|
| **CS P60** | **P57 only** (P58/P59/P61 are sources; P62 is DEBUG TX; P63 is ⛔ permanently out) |
| MOSI P59 | P56, P57 |
| MISO P58 | P55, P56, P57 |
| SCK P61 | P62 (−1) or P63 (−2) — §8 |

Solve the singleton first and the rest collapses:

| channel | source | **observer** | `%AAAA` | note |
|---|---|---|---|---|
| MISO | P58 | **P55** | `+3` | the only pin left within reach |
| MOSI | P59 | **P56** | `+3` | P57 is spoken for |
| CS | P60 | **P57** | `+3` | ⭐ **assign first — nothing else reaches P60** |
| — control — | pad P50 | **P47** | `+3` | §3; outside the window entirely |
| SCK | P61 | none | — | §8, separate `-D P62_PROBE` run |

⭐ **All four counters are `rel +3`, so there is exactly ONE route constant.** That is deliberate:
the fault that would have made G9 report a code defect as a hardware finding on 2026-08-28 was a
per-site route constant that disagreed with its own comment. A design in which every counter uses
the same constant cannot reproduce it.

```
OBS_ROUTE_PLUS3 = $3000_0000                ' AAAA %0011 = relative +3 (p2kbPasm2Wrpin)
OBS_MISO_PIN    = SD_MISO - 3               ' 55
OBS_MOSI_PIN    = SD_MOSI - 3               ' 56
OBS_CS_PIN      = SD_CS   - 3               ' 57
OBS_CTL_PIN     = PAD_MISO - 3              ' 47 -- watches the MISO PAD, not a source
```

⛔ Derive each from `SD_*`/`PAD_*` exactly as `G9_OBSERVER`/`PAD_*` already are. Do not type 55/56/57.

### 1.3 ⚠ The one real risk in this design: P55 is inside the capture window

`P48..P55` is the streamer window. P55 is bit 7 of every sample. The argument that it is harmless:

1. **Bit 7 is already masked out of every reduction.** `CH_MASK = $3C` keeps bits 2..5 only; the
   header states bits 0/1/6/7 are undriven and masked *because* a floating input toggles at sample
   rate. A smart pin there cannot reach any number this instrument computes.
2. **The observer cannot drive.** `TT=%00`; `p2kbArchSmartPins` `non_dac_smart_pin_modes`:
   `x0 = disabled regardless of DIR`. `DIRH` enables the counter, not an output. So the stale
   one-wire-rig jumper that *may* strap P55 to P61 is never driven — and the count comes from
   **P58's** input, not from P55's own pin, which is the same argument the file already makes for
   the P62 probe's control on P57.
3. **The documented streamer/smart-pin interference is self-directed** — a live smart pin corrupts
   the streamer's read *of that pin*. That pin is P55, whose bit is masked and was floating garbage
   already.
4. **The harness designer already intended in-window observers**: `rig-state`'s V2 rationale reads
   *"P48/P49 freed as same-domain observers"*.

⛔ **This is an argument, not a measurement, and it must not be shipped as one.** The settling
limb is cheap and is pre-registered here:

> **P55-PERTURBATION A/B.** Two otherwise identical captures, `-D EXPORT_CAP` on both, one with
> `-D OBS_NO_MISO` (MISO observer not brought up). Compare `G1` `sckRises`, all four `chanMoves`,
> `chanRises`, `csFallAt`/`csRiseAt`, the G5 decode round-trip and the trailer CRC-32.
> **Identical ⇒ P55 does not perturb.** Any difference ⇒ **withdraw MISO**: `G10` becomes
> permanently `G_NA` with the reason stated, and the gate ships as an honestly-labelled
> **two-channel** gate (P56→MOSI, P57→CS). A two-channel gate honestly labelled beats a
> three-channel one that silently drops a channel.

This limb runs **first** at the bench, before any verdict from this gate is believed. It is the
(c) bound on outcome (b).

⚠ `G9_CONTROL` is also P55 and `G9_OBSERVER` is also P56 — but `-D G9_COUNTER` is build-exclusive
with every capture arm, so there is no runtime collision. The new constants must be separately
named (above) so the two uses cannot be textually confused.

⚠ `CONTROL_PIN = 54` (the continuity arm's hardware negative control) is untouched by this design.
Its justifying comment — *"P54 is free … not used by any arm"* — stays true. That is a reason to
prefer P47 for the control over P54.

---

## 2 · How each count is obtained

### 2.1 SOURCE count — a silicon edge counter, reusing `startCounter()` unchanged

`startCounter(pin, aRoute)` at `:5249` already does exactly what is needed and is already derived
behind `COUNTER_ARM`. It is reused verbatim: `pinclear` → `WRPIN(pin, aRoute | P_COUNT_RISES)` →
`WXPIN(pin, 0)` → `pinh` → `WYPIN(pin, 0)`.

`X=0` makes each counter a continuous totaliser whose `Z` always holds the net count
(`p2kbArchSmartPin01110…`), and bring-up resets it to zero — so **one `RDPIN` is the total** and no
`before` variable is needed. That is the P62 arm's own argument, and it removes a whole class of
before/after bookkeeping.

### 2.2 MIRROR count — ⚠ limb (d): it does NOT exist today and must be added

`censusWalk()` already produces `chanMoves[]` — per-channel **transitions** over the whole window.
The counters count **rises**. `reducedCountRises()` counts rises but is hardwired to `BIT_SCK`.
So the mirror's per-channel rise count is genuinely absent.

⭐ **The extraction is P2-side, in `censusWalk()`, and costs no extra pass.** It is three lines
inside the loop the walk already makes:

```
    changed := state ^ prev
    repeat chIdx from CH_FIRST to CH_LAST
        if ((changed >> chIdx) & 1) <> 0
            chanMoves[chIdx]++
            if ((state >> chIdx) & 1) <> 0
                chanRises[chIdx]++
```

plus `chanRises LONG 0[CH_WINDOW]` in DAT beside `chanMoves`, and `longfill(@chanRises, 0,
CH_WINDOW)` beside its existing sibling.

**Why P2-side and not host-side in `tools/`:**
- the gate must render a **verdict in the transcript of the run that took it**, and on arms that
  never export there is no `.cap` for a host tool to read;
- the walk is already being made, so the marginal cost is one test per changed channel — a host
  extractor would re-decode 229_376 samples to learn what one pass already knows;
- `censusWalk()` is already under the analysis self-test (it is run over the synthetic capture
  before the card is touched), so `chanRises` inherits that certification for free.
  ⭐ **The implementer must extend `analysisSelfTest()` to assert a closed-form per-channel rise
  count on the synthetic capture**, exactly as it already asserts `wantRises`. A new counter that
  has never been shown a known answer is not an instrument.

⛔ **Whole window, not CS-fall→CS-rise.** §0.1 measured the reason: the driver's post-deselect tail
carries 128 SCK / 6 MOSI / 1 MISO / 1 CS rises, and the source counter sees them. `chanMoves` is
already whole-window; `chanRises` matches it.

---

## 3 · The live control, and its named range

### 3.1 What the control has to be a control OF

The two counts are taken over **different intervals**:

- **C** = `[startObservers(), readObservers()]` — Spin-bracketed, contains the whole transaction
  plus the arming wait, the marks, and `waitCapture()`'s poll;
- **W** = `[CS fall, CS fall + 229_376 samples]` — the streamer window.

They agree **only if the bus is quiescent everywhere C and W differ.** That is the gate's one
assumption, and G9 has carried the same one, unmeasured, since it was written. So the control is
not a second opinion about the harness — **it is the direct measurement of that assumption.**

### 3.2 ⭐ The control: P47 → `rel +3` → P50, the MISO **pad**

A fourth counter, same `startCounter()`, same `OBS_ROUTE_PLUS3`, watching the *pad* the streamer is
simultaneously capturing. Counter and streamer then measure **the same net over the two intervals**,
so a disagreement can only be the intervals or the mechanism — never the harness.

```
OBS_CTL_EXPECT  = <chanRises[CH_MISO]>      ' a MEASURED number from the same run, not a constant
OBS_CTL_TOL     = 0                         ' NAMED: exact agreement is required
```

**Why exact.** Both count rises of one wire; §0.1 measured the difference region to carry 1 MISO
rise in the tail *inside* the window and none outside it. If `OBS_CTL_TOL` must ever be widened,
that is a finding about the interval model and belongs in the record, not in the constant.

**What an off-model control means, and what it does NOT mean.** ⛔ It does **not** fail the gate.
It means the **interval model is unmodelled on this run**, so all three source-vs-mirror pairs
become `G_NOT_TESTED` with the drift printed. This is deliberately stricter than G9's treatment of
*its* control, and the reason is stated so a reader does not read it as inconsistency: G9's observer
carries an absolute expectation of its own, so an off-model control there only annotates it. Here
the comparison **is** the interval, so an off-model control removes the ground the verdict stands on.

⚠ Under `-D WRONG_BASE` the window is at base 40 and `chanRises[CH_MISO]` is bit 2 of a P40 window
= P42, which carries nothing. **The control is meaningless on that arm and must be declared
UNMODELLED there by construction**, while the three channel verdicts are still expected to FAIL
(§7). Say so; do not let the control silently veto the negative limb.

### 3.3 The per-channel calibration ranges — named, and honestly scoped

| channel | modelled? | constant | basis |
|---|---|---|---|
| CS | ✅ yes | `OBS_CS_RISES_MIN = 1`, `OBS_CS_RISES_MODEL = 2`, `OBS_CS_RISES_MAX = 3` | measured **2** on n=3 stored read captures (§0.1): one rise at deselect, one in the trailing-clock tail |
| MOSI | ⛔ **UNMODELLED** | — | 15 rises measured n=3, but it is the command frame plus whatever the driver's trailing bytes do; it is data-dependent and no closed form exists |
| MISO | ⛔ **UNMODELLED** | — | 1_033 rises measured n=3, but it is **card payload data**. There is no expectation to name and one must not be invented |

⛔ **Do not manufacture ranges for MISO and MOSI.** The gate is differential precisely so that it
needs none — that is the §5 instruction *"two measurements of ONE run, needing no constant"*. What
settles them, if ever wanted, is a `PATTERN_AA` write arm where the payload is known by
construction; that is out of scope here and is named rather than done.

An out-of-range **CS** count prints `CALIBRATION OFF-MODEL` and **does not change G12's verdict** —
the source-vs-mirror comparison is still valid. This is the G9 treatment, and it is right *here*
because the CS range is a plausibility model rather than a precondition.

---

## 4 · ⭐⭐ Dead counter vs real zero — the OUT-bit witness

**A zero from a counter that was never configured, a counter whose route landed on an undriven pin,
and a counter watching a genuinely silent wire are three different findings that render as the same
digit.** Discriminating them is the whole point of the gate. The mechanism:

`%AAAA = x100` selects **"this pin's OUT bit (driven by cogs)"** (P2KB, §1.1). With `TT=%00` the
pad is not driven, so **the cog can inject a known number of edges into a counter without touching
a wire, a pad, or the bus.** After the measurement is safely in hub, each counter is re-routed to
its own OUT bit and given a distinct prime:

```
OBS_ROUTE_OUT   = $4000_0000                ' AAAA %0100 = this pin's OUT bit
OBS_WIT_MISO    = 1009                      ' four distinct primes -- a cross-wired RDPIN
OBS_WIT_MOSI    =  601                      ' reads the WRONG prime, not a plausible one
OBS_WIT_CS      =  409
OBS_WIT_CTL     =  211
```

`witnessObservers()`, per counter: `pinclear` → `WRPIN(pin, OBS_ROUTE_OUT | P_COUNT_RISES)` →
`WXPIN(pin,0)` → `pinh` → `WYPIN(pin,0)` → `pinl(pin)` → `repeat N: pinh(pin); pinl(pin)` →
`RDPIN` into hub. `pinl` first so the first `pinh` is a genuine rise and the count lands on the
prime exactly — the same reasoning the P62 arm already writes down for its stimulus pins.

⚠ Re-routing `%AAAA` **requires** `DIRL` first (`p2kbArchSmartPins`, `what_needs_reset`), which
resets `Z`. That is why the witness is strictly **after** `readObservers()` and can never be before
it.

### The discrimination table — this is the deliverable of point 4

| source count | witness | verdict | what the reader is told |
|---|---|---|---|
| = mirror | = prime | **PASS** | the pair agree and the mechanism is proven alive **on this run** |
| ≠ mirror | = prime | **FAIL** | a real disagreement — named channel, both numbers printed |
| **0**, mirror > 0 | **= prime** | **FAIL** | ⭐ **a REAL zero.** The counter demonstrably counts; the source is silent or the route is wrong. Physically the mirror cannot move without the source, so this is an **instrument/route** fault and the text says so |
| **0**, mirror = 0 | = prime | **NOT-TESTED** | the channel was genuinely quiet in this window (legitimate for CS on a write arm) |
| any | **≠ prime** | ⛔ **NOT-TESTED — VOID** | ⛔ **the counter is DEAD. Nothing was measured and nothing is exonerated.** Never PASS, never FAIL |
| control off-model | — | **all three NOT-TESTED** | §3.2 — the interval model failed, not the harness |

⛔ **A discovery failure never renders as a zero.** The void row is a distinct verdict with its own
text, and the raw witness count is printed beside its expected prime so the reader sees *what* the
dead counter returned rather than only that it was wrong.

### 4.1 The quiescence probe — one more read, and it costs nothing

`readObservers()` takes each count; `reportObserverGate()` re-reads them (`RDPIN` again, before the
witness re-routes anything) and reports the **drift** across the intervening interval, in which the
bus is idle by construction.

```
OBS_DRIFT_MAX   = 0                         ' NAMED
```

`drift > OBS_DRIFT_MAX` ⇒ that channel is `G_NOT_TESTED` with `NET NOT QUIESCENT — <n> rises after
the transaction ended`. §0.1 measured the expected drift as zero, so this normally prints nothing;
when it does print it is reporting something the driver's own comment calls UNRESOLVED
(`micro_sd_fat32_fs.spin2:13009`, the released-MISO level), which makes it worth its two lines.

---

## 5 · The verdict key(s) minted in `DOCs/Research/SD-CAP-FORMAT.md`

Two things are needed and they are different: the **verdicts** (which belong where verdicts already
live) and the **numbers behind them** (without which a `.cap` carries an unauditable opinion).

### 5.1 The verdicts ride in the existing `gates=`, as three new gates

⛔ Not one gate with three channels. The file's own `V_*` block makes the argument:
*"collapsing them back into pass/fail would throw away exactly what the one-at-a-time protocol
bought."* Three channels that can fail independently get three verdicts.

```
GATE_G10 = 9    ' source-vs-mirror, MISO
GATE_G11 = 10   ' source-vs-mirror, MOSI
GATE_G12 = 11   ' source-vs-mirror, CS
GATE_COUNT = 12
```

`gateName()`, `gateShortName()` and `gateInit()` gain the three cases; `exportGateTokens()` needs no
change at all — it already walks `0..GATE_COUNT-1`. `gates=` simply grows from nine tokens to
twelve. ⭐ The verdict **alphabet** is deliberately unchanged: `G_PASS / G_FAIL / G_NOT_TESTED /
G_NA / G_UNSET` cover every row of §4's table, so no `.cap` grammar bump is needed and no existing
reader breaks.

`gateInit()` marks them `G_NA` on every arm that cannot produce them, following the existing
structural pattern: all four `NO_CAPTURE` arms, plus `ARM_AT_BURST`, `ARM_AT_BUSY_RELEASE` and
`ARM_AT_INIT_CLOCKS` — the three arms whose window is **deliberately not the transaction**, so the
counter's interval and the window's cannot agree by construction. ⛔ `WRONG_BASE` is **not** in that
list; it is the negative limb (§7).

### 5.2 The numbers: two new `[[CAP-H]]` keys

```
srcmir=miso:1033:1033:1009:1009,mosi:15:15:601:601,cs:2:2:409:409,ctl:1033:1033:211:211
srcmirmodel=route:3,tol:0,drift:0,csmin:1,csmax:3,cal:modelled
```

**`srcmir=`** — one comma-joined tuple per channel, colon-separated, no spaces. The grammar is
lifted from `gates=` and `chanmap=`, which already use exactly this shape, so the extractor's
`key=value` split needs nothing new.

| field | meaning |
|---|---|
| 1 | channel token: `miso` / `mosi` / `cs` / `ctl` |
| 2 | **source** rise count (`RDPIN`, silicon counter) — for `ctl`, the pad counter |
| 3 | **mirror** rise count (`chanRises[]`, streamer + reducer) |
| 4 | **witness** count read back after the OUT-bit injection |
| 5 | **witness expected** — the named prime, carried so the file is self-checking |

**`srcmirmodel=`** — the named constants the verdict was computed against, so a reader years later
can re-derive it without the tree: `route` = the `%AAAA` value in decimal, `tol` = `OBS_CTL_TOL`,
`drift` = `OBS_DRIFT_MAX`, `csmin`/`csmax` = the CS calibration range, `cal` = `modelled` or
`unmodelled` (the latter whenever the control was off-model, or on `WRONG_BASE`).

⭐ Why both keys and not just the verdicts: the format doc's own rule is that *"a capture whose
conditions were never written down is trustworthy and still unusable."* A verdict with no numbers
and no model is exactly that.

### 5.3 What the host extractor does with them — ⚠ one required `tools/` change

- `tools/cap_extract.py` needs **no change**. `parse_header_line()` splits on whitespace and `=`
  and preserves unknown keys verbatim; `write_cap()` writes `sorted(header)`. Both keys survive.
- `tools/cap_measure.py` **does** need one line: add `"srcmir"` and `"srcmirmodel"` to
  `INFORMATIONAL_HEADER_FIELDS`, beside `"gates"` where they belong. That surfaces a difference
  between two captures without blocking the comparison — which is the right strength, because a
  harness verdict describes the *instrument*, not the transaction being compared.
- ⛔ Neither key becomes a `REQUIRED_HEADER_FIELDS` entry. Every `.cap` already on disk predates
  them, and a required field would retroactively invalidate eight banked captures.

---

## 6 · Where the code goes, and the conditional-compile gate

### 6.1 The gate is DERIVED, following `NO_CAPTURE` / `EXPORT_ARM` / `COUNTER_ARM`

`:818-863` derives `NO_CAPTURE` from each no-capture arm, then `EXPORT_ARM` from the two exporting
arms, then `COUNTER_ARM` from the two counter arms — *"derived rather than typed at the use site
because the two arms share the MACHINERY and nothing else."* This design fits that pattern exactly
and adds one symbol:

```
' OBSERVER_ARM: every arm that takes a capture carries the standing source-side observers.
' Derived from the ABSENCE of NO_CAPTURE rather than listed, so an arm added later is covered
' the day it is written -- a hand-maintained arm list certifies only history.
#ifndef NO_CAPTURE
#define OBSERVER_ARM
#endif

' The observers ARE counters, so the machinery gate follows rather than being duplicated.
#ifdef OBSERVER_ARM
#define COUNTER_ARM
#endif
```

⛔ **Placement matters:** the pnut-ts preprocessor is single-pass, so both blocks must sit **after**
the `NO_CAPTURE` derivations at `:818-840` and the `OBSERVER_ARM → COUNTER_ARM` line must sit after
`OBSERVER_ARM` is defined. Putting `OBSERVER_ARM` above `NO_CAPTURE` silently compiles the observers
into `HARNESS_CONTINUITY`, where they would put live smart pins on P55/P56/P57 during the arm's
`pinread(CH_BASE ADDPINS WIN_SPAN)` — and a `pinread` of a pin carrying a live smart pin returns the
**smart pin's IN flag**, not the level. That would corrupt the one arm that can certify the harness.

⭐ `startCounter()` is reused unchanged, so `COUNTER_ARM` gaining a third source is the entire cost
of the machinery.

### 6.2 Call sites in `go()` — chosen so no instrumentation is in a timing-critical path

```
  warmUpRead()                        (existing)
  preparePattern()                    (existing)
  mark(MK_PATTERN_OK)                 (existing)
+ startObservers()                    <-- four startCounter() calls. No bus access. Counters reset to 0.
  bytefill(@capBuf, ...)              (existing)
  armCapture(capSamples())            (existing)
  triggerCapture()   mark(...)        (existing)  <-- ⛔ NOTHING INSERTED HERE
  status := sd.readSectorRaw(...)     (existing)
  capOk := waitCapture(CAP_WAIT_MS)   (existing)
  mark(MK_CAP_DONE)                   (existing)
+ readObservers()                     <-- four RDPINs into hub. The window is closed.
  ...
+ reportObserverGate()                <-- re-read (drift), witnessObservers(), verdicts, ledger
  reportGateSummary()                 (existing)
```

⛔ **Nothing is inserted between `triggerCapture()` and `readSectorRaw()`.** `triggerCapture()`'s own
comment says it is called *"immediately before the driver API call so the window opens as close as
possible to the traffic."* That is a timing-critical path and P6 forbids instrumentation in it,
gated or not. This is also why the design takes **no `before` reading**: `X=0` bring-up resets the
counter, so the count *is* the total, and the only place a `before` could have gone is the place it
must not go.

⛔ `readObservers()` must precede `WRITE_CAPTURE`'s post-window read-back `sd.readSectorRaw()`, or
that read-back's edges land in the counters.

⭐ Every observing instruction executes **outside** the measured interval: bring-up before the
window is armed, reads after `WAITXFI` has already returned through `waitCapture()`, witness after
that. Nothing runs in the capture cog, which is where the certified ordering lives.

### 6.3 New methods, single exit points, no early returns

| method | role |
|---|---|
| `startObservers()` | four `startCounter()` calls; also honours `-D OBS_NEG_MISROUTE` / `-D OBS_NEG_DEAD` / `-D OBS_NO_MISO` |
| `readObservers()` | four `RDPIN`s into DAT longs. Measures; prints nothing |
| `witnessObservers()` | re-route to `OBS_ROUTE_OUT`, inject the primes, `RDPIN` into DAT. Measures; prints nothing |
| `observerVerdict(src, mir, wit, witExp, drift)` | pure function returning `G_PASS/G_FAIL/G_NOT_TESTED` per §4's table. **Testable without hardware** |
| `reportObserverGate()` | drift re-read, calls the two above, prints, writes the ledger. Rules; measures nothing |
| `exportSrcMir()` | emits `srcmir=` / `srcmirmodel=`, called from `exportHeader()` under `EXPORT_ARM` |

⭐ **`observerVerdict()` is split out for the reason `p62ProbeSilent()` is split from
`reportP62Probe()`**: a method that both measures and rules can never be audited at a glance, and a
pure verdict function can be put under a table-driven self-test the way `continuitySelfTest()` and
`launchDelayAutoSelfTest()` already are. ⛔ **The implementer must add that self-test**, with
vectors covering **every row of §4's table including the VOID row** — a verdict function stuck at
one answer passes exactly the vectors expecting that answer, which is the 2/9 failure this file
already has an entry for. The vectors must expect **at least three distinct verdicts**.

⛔ Single exit points throughout; no early `return`. The existing methods in this file are written
that way and the central `spin2-authoring-guide` gates it.

### 6.4 The DEBUG format-string budget — a hard, measured ceiling

The file records a dose-response: 10_935 bytes completes, 15_347 dies late, 15_737 dies earliest.
New report text is spent against that.

- **Long prose goes in the `pzNNN` DAT string pool** and is emitted with `debug(zstr_(@pzNNN))` —
  the file's established pattern, and the reason it works is that the 16 KB cap counts *literal
  format strings inside `debug()`*, not DAT byte strings.
- **Failure, refusal and VOID limbs are UNGATED**, on every arm. The file's rule:
  *"Any statement that reports a REFUSAL or a FAILURE stays compiled in every arm … A health gate
  that cannot report illness proves nothing, and this project has been bitten by exactly that six
  times."*
- **Healthy per-channel detail lines go under the existing `RPT_CHANNEL`**, which is the observer
  gate's natural neighbour — `reportChannelLiveness()` is the mirror-side dead-wire receipt and this
  is its source-side counterpart. ⛔ Do **not** mint `RPT_OBSERVER`; a symbol is minted on evidence
  of a coherent collection, and this is one report joining an existing one.
- ⛔ **Run `cd tools && ./check_debug_cap.sh` after implementing.** It builds each arm with and
  without `-d` and subtracts; it fails a breach and flags a thin margin.

### 6.5 Compiling it in this container

There is no P2 here, so `run_test.sh` compiles and then fails the download. **`rc=2` means the
compile SUCCEEDED**; `rc=1` is a compile failure. ⛔ `tools/check_compiles.sh` builds
`SD_bus_capture` **bare only** and therefore cannot see inside any `#ifdef`, so targeted builds are
required — at minimum the plain arm, `-D EXPORT_CAP`, `-D WRONG_BASE`, `-D WRITE_CAPTURE -D
PATTERN_LBA`, `-D ARM_AT_INIT_CLOCKS`, `-D OBS_NO_MISO`, `-D OBS_NEG_MISROUTE`, `-D OBS_NEG_DEAD`,
and each `NO_CAPTURE` arm to prove the observers are absent there. ⛔ Never invoke `pnut-ts` or
`flexspin` directly.

---

## 7 · The negative limb — how a disconnected or miscounted channel is DETECTED

An observer shown only healthy input has not been verified. Three limbs, each with its verdict
registered **before** it runs.

### 7.1 `-D WRONG_BASE` — free, already in the tree, exercises all three channels at once

The window moves to base 40; the mirrors are not in it and `chanRises[CH_*]` come from pins that
carry nothing. **Pre-registered: `G10`/`G11`/`G12` all `FAIL`, all four witnesses `= prime`, `cal:
unmodelled` (§3.2).** If any of the three PASSes, the comparison is inverted and the gate is wrong.

### 7.2 ⭐⭐ `-D OBS_NEG_MISROUTE` vs `-D OBS_NEG_DEAD` — the pair that proves the discrimination

These two produce **the same source count — zero — and must produce DIFFERENT verdicts.** That
sentence is the gate's entire reason to exist, made into a runnable experiment.

| build | what it changes | pre-registered verdict |
|---|---|---|
| `-D OBS_NEG_MISROUTE` | MISO observer routed `+2` instead of `+3`, landing on P57 which carries nothing | `G10 = FAIL` — *real zero, counter alive*. Witness MISO **= 1009**. `G11`/`G12` **PASS**, control OK |
| `-D OBS_NEG_DEAD` | MISO observer's `startCounter()` skipped entirely | `G10 = NOT-TESTED (VOID)` — *dead counter*. Witness MISO **≠ 1009** and its raw value printed. `G11`/`G12` **PASS**, control OK |

⭐ Both limbs also carry a second assertion: **`G11`, `G12` and the control are unaffected.** That is
the per-channel isolation property, and it is the same thing the continuity arm's one-at-a-time
protocol buys — a fault must be visible as *one* channel's, not as a smeared aggregate.

⛔ Both are mutually exclusive with each other and `#error` on any `NO_CAPTURE` arm, following the
exclusivity discipline at `:542-720`. The `#error` text must say *why*, as every existing one does.

### 7.3 `-D OBS_NO_MISO` — the P55 perturbation A/B of §1.3

Not a negative limb for the gate; a negative limb for the **design's own riskiest choice**. It also
gives the two-channel fallback a build that already exists if §1.3 goes against us.

### 7.4 The host-side limb, needing no hardware at all

`observerVerdict()`'s self-test (§6.3) runs the whole §4 table in software at start-up, before any
pin is touched — including the VOID row, which no bench build can reach without `-D OBS_NEG_DEAD`.

---

## 8 · P62 / SCK — why it stays out, and the one ordering nobody has tested

⛔ **Row (a) does not fire.** P62 is not usable as a standing per-capture observer:

- `p2kbArch`: `DEBUG_PIN_TX` default = 62 (`:182`), and every `debug()` reconfigures it.
- The evidence is a proper A/B on one pin: **session 72** configured, printed, read **0**;
  **session 132** configured, drove, `RDPIN`'d, *then* printed — **1_009 exact, control 601 exact.**
  Print-before-read destroys it; read-before-print does not. That is a measured negative limb, not
  an assumption.
- ⛔ In `go()`'s capture flow, `mark(MK_TRIGGERED)` prints **immediately before**
  `readSectorRaw()` and `mark(MK_TXN_DONE)` **immediately after**. A capture necessarily prints —
  the export path *is* debug output.

⚠ **One honest qualification, recorded because it is not obvious and a future session will
re-derive it otherwise.** `:563`'s wording — *"a capture arm prints its banner, self-tests and
build declaration **first**"* — assumes the counter is configured before the banner. Nothing forces
that. A counter configured **after** `mark(MK_TRIGGERED)` and read **before** `mark(MK_TXN_DONE)`
would have no `debug()` between configure and read, and `captureCog()` contains no `debug()` at all.
**Two things make that untested rather than available:**

1. it would place a `WRPIN`/`WXPIN`/`DIRH` sequence **exactly in the path `triggerCapture()`'s
   comment protects** (§6.2), which P6 forbids outright;
2. whether the Spin2 DEBUG mechanism touches the TX pin on **`COGINIT`** — `armCapture()` launches
   a cog — is ⛔ **UNKNOWN to this design**, and `p2kbArchDebugInterrupt` in the local cache does not
   answer it.

⛔ So it is not proposed and it is not assumed. It is written down as a **named open question**
with a cheap discriminator: an existing `-D P62_PROBE`-style silent arm that launches a cog between
`startCounter()` and `RDPIN` and reports whether the count survived. **Even if it survived, this
design does not change** — P62's reach is P59..P65, so it adds SCK (and nothing else that P55/P56/P57
do not already reach), and SCK's certification remains the separate no-print `-D P62_PROBE` run the
sprint plan already specifies.

⛔ P63 is never configured, in any limb, for any reason.

---

## 9 · Conformance the implementation is held to

- **Central `spin2-authoring-guide` governs, strength GATE.** `cd tools && ./check_style.sh
  --strict` must exit 0 with zero FAIL. ⛔ The invariant is that verdict — **not** any hand-carried
  character count. The *"non-ASCII baseline of 54"* in the sprint plan's §9 is a phantom for this
  file, which measures **zero** non-ASCII.
- ⛔ **No non-ASCII in `.spin2`**, except Unicode box-drawing (U+2500–U+257F) and block elements
  (U+2580–U+259F) in comments, which are deliberately preserved. This file currently has none;
  adding none keeps it at zero.
- ⛔ **Single exit points.** Back pressure on every new function; no early returns.
- ⛔ **No instrumentation in a timing-critical path**, gated or not (§6.2).
- ⛔ **Never touch the SD bus directly.** No limb of this design drives any of P58..P61. `TT=%00`
  throughout (verified: `p2kbArchSmartPins`, `x0 = disabled regardless of DIR`), so no observer can
  drive even its own pad — which is also what makes the possibly-fitted `P61→P57` and `P61→P55`
  one-wire-rig jumpers harmless.
- ⛔ **Never configure P63.**
- ⛔ **Do not compare against `G1_EXPECTED_RISES`**, in any limb. The comparison is source vs mirror.
- ⛔ **No timing version.** No smart-pin mode resolves finer than the sysclk, and the ~500–600 ps of
  a 4-inch stub is 0.21 samples and common-mode across four matched stubs.
- Compile with targeted `-D` builds via `run_test.sh`; **`rc=2` = compile succeeded** (§6.5).
- Re-run `./check_debug_cap.sh`, `./check_style.sh --strict`, `./check_compiles.sh` before handing
  back.

---

## 10 · What this design does NOT settle — stated, not guessed

| # | open item | why it is open | what settles it |
|---|---|---|---|
| 1 | ⚠ **Does a live smart pin on P55 perturb the capture?** | Argued from four independent grounds (§1.3) and never measured on silicon | the `-D OBS_NO_MISO` A/B, §1.3 — **first bench limb, before any verdict is believed**. Fallback pre-registered: withdraw MISO, ship two channels |
| 2 | ⛔ **MISO and MOSI expected counts are UNMODELLED** | data-dependent; there is no closed form for card payload | a `-D PATTERN_AA` write arm with payload known by construction. Named, not attempted |
| 3 | ⛔ **Does `%AAAA = x100` (own OUT bit) actually clock a counter when `TT=%00` disables the pad?** | P2KB documents the routing as *"this pin's OUT bit (driven by cogs)"* — a register bit, not a pad — but this project has never exercised it | the witness's own first run. If the witnesses read 0 on a healthy build, the OUT-bit route is wrong and §4 falls back to a **pre-capture** witness on the neighbour route, which costs the "alive at the end" property |
| 4 | ⚠ **Does the Spin2 DEBUG mechanism touch P62 on `COGINIT`?** | `p2kbArchDebugInterrupt` in the local cache does not say | §8's discriminator. ⛔ Does not change this design either way |
| 5 | ⚠ **Interval equivalence C ≈ W** | measured quiescent on n=3 stored captures (§0.1), never measured live | the P47 control **is** that measurement, every run (§3.2) |
| 6 | ⚠ `:544`'s `G9_COUNTER`/`CAPTURE` `#error` and the `G9_OBSERVER` CON comment contradict each other | the comment says G9 and the capture can now share a build; the `#error` still forbids it, and `G9_CONTROL` is P55, inside the window | a separate finding. **Out of scope for #179** — recorded so it is not lost, and noted because §1.3 resolves the same P55 question for a different pin |

---

## 11 · Blast radius of the implementation

| artifact | change |
|---|---|
| `diagnostic-tests/SD_bus_capture.spin2` | CON block (§1.2, §3.3, §4); `chanRises[]` + three lines in `censusWalk()` (§2.2); `analysisSelfTest()` extension (§2.2); six methods (§6.3); `OBSERVER_ARM`/`COUNTER_ARM` derivation (§6.1); three `-D` limbs and their `#error`s (§7); `GATE_G10..G12` + `gateInit`/`gateName`/`gateShortName` (§5.1); `exportSrcMir()` in `exportHeader()` (§5.2); `pzNNN` strings |
| `DOCs/Research/SD-CAP-FORMAT.md` | mint `srcmir=` and `srcmirmodel=` (§5.2); note `gates=` now carries twelve tokens |
| `tools/cap_measure.py` | add both keys to `INFORMATIONAL_HEADER_FIELDS` (§5.3) |
| `DOCs/Research/SD-BUS-INSTRUMENT-GUIDE.md` | gate table gains G10/G11/G12 |
| `DOCs/Plans/INSTRUMENT-REPAIR-SPRINT-PLAN.md` | §5 exit criterion; ⚠ §9's "54-character baseline" is a phantom and should be struck |
| `.claude/rig-state` | ⛔ **bench-owned — the container never writes it.** P47/P55/P56/P57 acquire observer roles; the bench records that |
| `CHANGELOG.md` | user-facing only; this is a diagnostic instrument, so likely **no entry** |
