# SD bus edge measurements — run 01

**Run 01, 2026-09-01. Host-side, container. No hardware was used to produce this record:**
every number below is taken from `.cap` files already on disk, by `tools/cap_measure.py`.

This is the artifact sprint plan §11 ruling 6 asks for. It records what the twenty-six
measurements returned, each against the expectation registered **before** the run, and what
each departure does and does not license anyone to conclude.

> ⚠⚠ **THE SUBSTRATE IS PRESENT BUT NOT TRACKED, AND THAT HAS AN EXPIRY NOBODY HAS DATED.**
>
> ✅ **Verified 2026-09-07:** both `.cap` files named below are on disk in `TEMP-NO-COMMIT/`
> (230 041 and 230 070 bytes) and **still measurable** — `python3 tools/cap_measure.py
> TEMP-NO-COMMIT/SD_bus_capture_260901-022958.0.cap --reference v2` reproduces the readings today.
> So every row here can be re-derived and adjudicated **right now**.
>
> ⛔ **What is not true is that they are SAFE.** `TEMP-NO-COMMIT/` is **untracked** — not ignored
> by a rule, simply never added — so there is exactly **one copy**, in a working tree the container
> and the bench share over virtiofs. It survives no clean checkout, no fresh clone, and no tidy-up
> of that directory. Stephen ruled on 2026-09-07 that `.cap` files are not worth keeping until a
> certification run exists, because until then we cannot know which measurements provided
> certification. **That ruling stands and this note is not an argument against it** — it records
> the consequence so a future reader is not surprised by it.
>
> ⭐ **The practical instruction: if you need to re-verify a row against the substrate, do it while
> the files are there.** After that, what survives is the METHOD rather than the evidence — the
> commands at the end of this document are exact, `cap_measure.py` is certified 111/0 against
> synthetic content, and every row records the expectation registered **before** the run, so a
> fresh capture can be measured the same way against the same pre-registration. A later
> disagreement with no substrate to adjudicate it is two observations, not one of them being wrong.

---

## 1. What was measured, and why these two captures

| | read | write |
|---|---|---|
| capture | `SD_bus_capture_260901-022958.0.cap` | `SD_bus_capture_260901-023359.0.cap` |
| arm | `EXPORT_CAP+PROBE_STAMPED` | `EXPORT_CAP+WRITE_CAPTURE+PATTERN_LBA` |
| card | `$0000_0F14` | `$0000_0F14` |
| sysclk / hp / f_spi | 350 MHz / 7 / 25 MHz | 350 MHz / 7 / 25 MHz |
| sector | 100 000 | 100 000 |
| driver | 1.8.0 | 1.8.0 |
| samples | 229 376 | 229 376 |

They are the **v2 slip-complete pair** — the same block, both directions, on a position stamp
that cannot hide a half-sector slip. That is why they were chosen over the v1 pair: a
measurement is only worth taking on a capture whose payload is known by construction.

### The certification gate ran first, and it passed

`tools/cap_shakeout.py` over the pair: **19 passed, 0 failed.** Both captures frame their
command, validate CRC-7, frame the data token, **reconstruct the v2 position stamp exactly for
all 512 bytes**, and validate CRC-16 over the block — read `62678`, write `62678`, the same
value from opposite directions.

⭐ **This is what makes the rest of the document readable.** The decoder demonstrably frames a
transaction whose content is known by construction, so a later disagreement between decoder and
driver is a **driver finding until shown otherwise** rather than a suspected instrument bug.
That discrimination rule is stated here, before the first disagreement, rather than after it.

---

## 2. The twenty-six, as returned

`R7`, `R8` and `W13` are not failures. `R7` is an impedance question a digital capture cannot
answer and `R8` needs a marker channel this capture does not declare; both return a reasoned
**NOT MEASURABLE**, which is a result.

⭐ **`W13`'s reason was left blank here and is now established** (2026-09-04, host-side, no
hardware). It is not an instrument limit and not a discarded fragment — **the CS rise `W13`
measures to is not in the artifact.** Every write capture this project holds ends with CS still
asserted, because the card's busy period outruns the sample budget; `cap_decode` reports the
envelope as `CS 0..(open)`. `W13` therefore returns `NO DATA`, correctly, on all three write
captures. The busy-release-armed capture does not rescue it either: that arm opens *after* the
write's CS rise has already happened, so it holds a poll fragment and a `CMD13`, and no write
transaction at all. **`W13`'s interval straddles the busy period from both sides, which is the
same trap that moved `W10` and `W11` to a driver-side counter.** Closing it needs either a
capture that spans a write's CS rise together with the following CS fall, or the `W10`/`W11`
treatment — a decision, not a re-run. `W10` and `W11` are excluded by design and belong to the
driver-side `GETCT` counter (task #148), not to the capture instrument.

### ⛔ ROUND 78 (2026-09-06) RAN THE BUSY-RELEASE ARM FOR W12 AND W13. IT ADVANCED NEITHER, AND THIS PAGE SAID SO TWO DAYS EARLIER.

**What was commissioned:** crossing 27 sent the bench to `-D WRITE_CAPTURE -D ARM_AT_BUSY_RELEASE`
to settle *"W12 — the spec's eight trailing clocks after the CRC status token, which this driver has
never been verified to provide."*

⛔ **BOTH HALVES OF THAT SENTENCE WERE WRONG, AND BOTH WERE ALREADY ANSWERED ON THIS PAGE.**

1. **W12 had been verified since 2026-09-04** — the row above reads *at least 504 clocks (a floor)*
   against a registered *at least 8*, **as registered**. Round 78 re-measured it as **8**, which is a
   weaker lower bound than the 504 already recorded. ⭐ It confirms rather than advances.
2. **W13 cannot be reached by this arm, and the paragraph at the top of this section says why:**
   *"The busy-release-armed capture does not rescue it either: that arm opens after the write's CS
   rise has already happened, so it holds a poll fragment and a `CMD13`, and no write transaction at
   all."*

⭐⭐ **THAT PREDICTION IS EXACTLY WHAT ROUND 78 CAPTURED**, which is worth stating because it is a
clean confirmation of a host-side deduction: the decode reads `$FF` trailing byte → **CS rise** →
`$4D` (CMD13 `SEND_STATUS`) → args + CRC → `R2 = $00 $00`. **A poll fragment and a CMD13, and no
write transaction — as predicted, two days in advance, with no hardware.**

⚠ **So the "8 SCK rises between CS fall and rise" are the teardown of the BUSY-POLL envelope, not
the clocks after the CRC status token.** The status token precedes the busy period; this window
opens at its release. The bench flagged the gap itself and derived the only claim the window
supports — *at least 8 somewhere after the token* — which is correct and which the existing 504
already covers.

### ⭐ WHAT ROUND 78 DID CONTRIBUTE, AND IT IS NOT NOTHING

**The complete write teardown, decoded end to end, which no capture had shown:** trailing clocks with
CS still asserted → deselect → `CMD13 SEND_STATUS` → `R2 = $00 $00`, no error. **A well-behaved
teardown, measured rather than assumed.** That is new evidence about what the driver does after a
write, even though it is neither W12 nor W13.

⛔ **W13's disposition is UNCHANGED and still needs a decision, not a re-run:** either a capture
spanning a write's CS rise *together with the following CS fall*, or the `W10`/`W11` treatment of
moving it to a driver-side counter.

### ⛔ THE PROCESS FAILURE, RECORDED BECAUSE IT IS THE SECOND OF ITS KIND IN ONE SESSION

The container commissioned a bench run for two rows **this page had already settled**, by taking the
task text's *"never been verified"* at face value instead of reading the artifact. The project's own
standing rule is *check the artifact before requesting a run*, and it exists because it has already
closed three planned tasks for free. ⭐ **A stale task text is an assertion about the tree; this page
is closer to the tree than the task text is, and it should have been read first.**

### Read arm — 3 departures, 5 as registered, 5 first readings

| id | value | registered | verdict |
|---|---|---|---|
| R1 | 1 177 samples | UNKNOWN | first reading |
| R2 | 6.000 samples | UNKNOWN (cell 1 never measured) | first reading |
| R3 | 12 samples | UNKNOWN (cell 2 never measured) | first reading |
| R4 | 18.500 ratio | between 8.65 and 34.6 | as registered |
| R5 | 1 800 samples | UNKNOWN | first reading |
| **R6** | **1 785 samples** | between 200 and 600 | **DEPARTURE** |
| R9 | 0 bits | exactly 0 | as registered |
| **R10** | **12 samples** (min 11, max 13, spread 2, n 2 049) | exactly 10, zero spread | **DEPARTURE** |
| R11 | 1 sample | at least 1 | as registered |
| **R12** | **2 044 samples** | between 320 and 960 | **DEPARTURE** |
| R13 | 0 clocks | exactly 0 | as registered |
| R14 | 16 clocks | at least 8 | as registered |
| R15 | 4 344 samples | UNKNOWN | first reading |

### Write arm — 1 departure, 3 as registered, 6 first readings

| id | value | registered | verdict |
|---|---|---|---|
| W1 | 1 165 samples | UNKNOWN | first reading |
| W2 | 12.000 samples | UNKNOWN (no published bound exists) | first reading |
| W3 | 6.000 samples | UNKNOWN (cell 1 never measured) | first reading |
| **W4** | **False** | exactly true | **DEPARTURE** |
| W5 | 0 bits of slip | at least 1 | as registered |
| W6 | 10 samples (min 10, max 10, **zero spread**, n 2 048) | UNKNOWN (cell 4 never measured directly) | first reading |
| W7 | 4 samples | UNKNOWN — the sign IS the question | first reading |
| W8 | 9 191 samples | UNKNOWN | first reading |
| W9 | token 5 | exactly 5 | as registered |
| W12 | **at least 504** clocks (a floor) | at least 8 | as registered |

⭐ **W12 answers a question that had never been asked of this driver.** The spec's eight trailing
clocks after the CRC status token have never been verified to be provided. **They are: at least
504.**

⚠ **`504` is a floor, not a count, and this document published it as a count until 2026-09-04.**
W12 runs from the data-response token to the CS rise, and this capture ends with CS still
asserted — so the count stops at the sample boundary instead. **The verdict is unaffected, and
only because W12 registers a *lower* bound:** truncation can only shrink the number, so clearing
*at least 8* with a floor clears it for real. Against an at-most bound the same reading would
prove nothing. `cap_measure` now labels the row `A FLOOR, NOT A COUNT` whenever the envelope did
not close, and carries `truncated_by_capture_end` in the detail for machine readers.

### The one within-capture relation that could be checked

`R3 vs R10 — as registered, delta 0, tolerance 1.` The smart-pin cell and the streamer cell on
the read path agree **exactly**. That is the B4 pre-registration — *no difference between
streamer and smart pin other than timing* — holding on the read side, measured within a single
capture and therefore immune to run-to-run drift.

---

## 2a. Repeatability — the same measurements over an independent pair

The v1 pair (`260831-223327` read, `260831-231218` write) was taken on a **different day, in a
different session, against a different position-stamp fixture** (v1, data CRC `16602`). Same
card, same `hp`, same `f_spi`. Running the identical twenty-six over it is a free control the
instrument had never been given.

| id | v1 pair | v2 pair | delta |
|---|---|---|---|
| R1 | 1 193 | 1 177 | 16 (1.3 %) |
| R2 | 6.000 | 6.000 | **0** |
| R3 | 12.000 | 12 | **0** |
| R4 | 18.500 | 18.500 | **0** |
| R5 | 1 805 | 1 800 | 5 |
| R6 | 1 790 | 1 785 | 5 (0.3 %) |
| **R10** | **12** (11/12/13, n 2 048) | **12** (11/12/13, n 2 049) | **0** |
| R11 | 3 | 1 | 2 |
| R12 | 2 030 | 2 044 | 14 (0.7 %) |
| R13 | 0 | 0 | **0** |
| R14 | 16 | 16 | **0** |
| R15 | 4 328 | 4 344 | 16 |
| W1 | 1 172 | 1 165 | 7 |
| W2 | 12.000 | 12.000 | **0** |
| W3 | 6.000 | 6.000 | **0** |
| W4 | False | False | same |
| W5 | 0 | 0 | **0** |
| W6 | 10 (zero spread) | 10 (zero spread) | **0** |
| W7 | 4 | 4 | **0** |
| W8 | 9 184 | 9 191 | 7 |
| W9 | 5 | 5 | **0** |
| W12 | 504 (a floor) | 504 (a floor) | **0** |

⭐⭐ **Every phase cell is identical across the two runs, and every statement-cost window agrees
to better than 1.5 %.** R11 is the only row that moves by more than noise (3 → 1); it registers
*at least 1* and both readings pass.

Two things follow, and they are the most load-bearing results in this document:

- **The instrument is reproducible.** Not asserted — measured, across days, sessions and two
  different fixtures. Nothing downstream has to treat a single capture as a single anecdote.
- **The departures are stable properties, not noise.** R6 at 1 785/1 790 and R12 at 2 030/2 044
  are not a bad run. Whatever puts those windows three times over their band does it every time,
  which is what makes §4 worth chasing rather than shrugging at.

---

## 3. The departures, disposed of one at a time

### R10 — EXPLAINED. It is not a continuity failure, and reading it as one would discard a good run.

R10's registered prior is `exactly 10, zero spread`, sourced from *"the only loop delay this
project has measured: 10.000 sysclks, one bin, 2340 edges, zero spread, on one card at hp=7."*
Its departure text says a departure means *"something in the rig or the driver moved, and no
other reading in the run is trustworthy until it is explained."*

**It is explained, and the explanation is already in this repo.**
`DOCs/Plans/ROUND-16-RUN-SHEET.md:2357` — *"M1 DOES NOT REPRODUCE, AND 78 % OF THE GAP IS NOT
THE FIXTURE (2026-08-28, sessions 121-122)"* — records this:

| | raw mean | bins | samples |
|---|---|---|---|
| archived M1 (`$AA`) | 10.000 | ONE, zero spread | 2 340 |
| position stamp, 2026-08-28 (sessions 121-122) | **12.031** | **three (11, 12, 13)** | **2 047** |
| position stamp, v1 pair, 2026-08-31 | **12** | **three (11, 12, 13)** | **2 048** |
| **position stamp, v2 pair, 2026-09-01** | **12** | **three (11, 12, 13)** | **2 049** |

**Three independent captures spanning four days, three sessions and two fixtures, all
identical.** This run reproduces the current rig's own position-stamp figure to **two samples of
`n` and identical bins**, and the run before it did too. So R10 is not evidence that anything moved — **it is the continuity result the
gate was asking for.** What it actually shows is that `cap_measure.py` registers against the
**archive** prior when the project holds **two** priors and has already established that the
archive one does not reproduce on this rig.

⛔ **Whether to retire the archive is not settled here, and must not be.** The run sheet reserves
it explicitly (`:2435-2438`, *Decisions waiting for Stephen*, item 2): *"That may mean the ARCHIVE
needs retiring rather than our number needing explaining — **not called here**."* The archived
figure is measurement-conditioned in ways never written down — a 32 768-sample window placed
58.5 % into the read, sampling the one part of the burst that does not drift. **Stephen's call.**

### ⭐⭐⭐ RE-REGISTRATION 2026-09-06 — the continuity control is RE-BASED ON THIS RIG, with a stated tolerance

**Authored under `DOCs/Plans/INSTRUMENT-REPAIR-SPRINT-PLAN.md` §2.2, task «#174». This is a
RE-REGISTRATION, authored against the record — not an edit to a number in a task.** ⛔ Editing a
registered expectation after seeing its data is the one thing this discipline exists to prevent;
the same ruling was already made for W4.

**Why the old control is falsified, and it is not about the card.** The archived M1 —
`10.000 sysclks, ONE bin, zero spread, n = 2 340` — was taken on a **different rig topology**:
SCK mirrored **through a jumper from P61 to P57** while MISO was read **directly off the card's own
pin** (`DOCs/Analysis/M1-ARCHIVE-PRIMARY-EVIDENCE.md:32-46`). The current rig mirrors **both**
signals through equal-length stubs (SCK at P53, MISO at P50, uniform offset −8). ⛔ **For a
RELATIVE timing measurement — one signal's edge against another's — a mirrored-vs-direct pair and
a mirrored-vs-mirrored pair are DIFFERENT INSTRUMENTS.** That difference was never controlled for
in any archive comparison, and it has the right sign and a plausible magnitude for the whole gap.

⚠ **And the failure mode of the old control is the one that matters:** it registers **zero
spread**, so it **fails on a healthy rig**. Three bins is this instrument's normal, reproducible
behaviour — three independent captures, four days, three sessions, two fixtures, all identical. A
control that a healthy instrument cannot pass is not a control; it is a standing false alarm that
trains its readers to ignore it.

#### The re-registered control — `M1-RIG` (supersedes the archived M1 prior for CONTINUITY USE ONLY)

**Base dataset:** the **2026-09-01 v2 pair**, `n = 2 049` — this rig's own reading, taken before
this re-registration was written.

| | registered |
|---|---|
| **measurand** | the position-stamp interval, (MISO change observed) − (SCK rise observed), reported by `cap_measure.py` as row `R10` |
| **reference value** | **12 sysclks** (raw mean 12.031 at n = 2 047 on 2026-08-28; integer 12 at n = 2 048 and n = 2 049) |
| **tolerance — central value** | mean within **11.5 … 12.5** |

> ⚠ **UNRECONCILED, AND RECORDED HERE BECAUSE IT TOUCHES THIS TOLERANCE'S LOWER EDGE.**
> Two live documents give different values for the **same** quantity — what this rig currently
> reads for M1. `DOCs/Analysis/M1-ARCHIVE-PRIMARY-EVIDENCE.md:46` says *"Archive 10.000; current
> **11.50**; difference +1.50 sysclks"*, while this record's own §3 table (`:214-222`) puts the
> current rig at **12**, three bins, across three independent measurements over four days.
>
> ⭐ **11.50 is exactly the lower bound registered above**, so the discrepancy is not academic: a
> reading of 11.50 passes this control at its edge under one document's number and sits below
> centre under the other's. The tolerance is **not** being widened or narrowed to accommodate it —
> that would be fitting the registration to the data, which is what re-registration exists to
> prevent.
>
> **Not reconciled here, deliberately.** The likely explanation is that 11.50 came from a different
> dataset or session than the 2026-09-01 v2 pair this control is based on (sessions 121–122 read
> 12.031), but **that is a hypothesis and it has not been checked.** ⛔ It is UNKNOWN which figure
> `M1-ARCHIVE-PRIMARY-EVIDENCE.md:46` was computed from. **What settles it:** identify that
> figure's source dataset and either correct the sentence or state which topology and sample it
> describes. Raised by task «#174»; belongs to the documentation pass, «#184».

| **tolerance — spread** | occupied bins are a subset of **{11, 12, 13}**; **max − min ≤ 2** |
| **sample floor** | `n ≥ 2 000` |
| **scope** | ⛔ **THIS RIG ONLY — the four-mirror, equal-length-stub topology.** Any change to which signals are mirrored, or to stub length, INVALIDATES this control and requires a fresh re-registration. State the topology beside any reading offered against it. |

#### Pre-registered outcomes — both limbs, written before the next run

| outcome | verdict |
|---|---|
| mean in 11.5–12.5, bins ⊆ {11,12,13}, n ≥ 2 000 | ✅ **CONTINUITY HOLDS.** The rig and the driver are where they were. Downstream rows may be read. |
| a **fourth bin** appears (any sample at ≤ 10 or ≥ 14) | ⛔ **DEPARTURE.** Something in the rig or the driver moved. No other reading in that run is trustworthy until it is explained. |
| mean outside 11.5–12.5 with bins still ⊆ {11,12,13} | ⛔ **DEPARTURE** — a distribution shift inside the same bins is still a shift; report the bin populations, do not average it away. |
| `n < 2 000` | ⚠ **INCONCLUSIVE, not a pass.** A short capture cannot exhibit a rare fourth bin. |

⭐⭐ **THE NEGATIVE LIMB, AND IT IS THE POINT.** Handed the **archived** M1 dataset — 10.000,
one bin, zero spread — this control **FAILS**: 10 is outside 11.5–12.5 *and* outside the bin set,
so it trips the departure limb twice. **A control that cannot fail on the dataset it replaced would
be an instrument shown only healthy input**, which is the defect being repaired here. ⚠ That
failure is **expected and correct**; it is a statement about the topology, **not** a claim that the
archived run was wrong on its own rig.

⛔ **WHAT THIS DOES NOT DECIDE.** Whether to **retire** the archived M1 prior remains
**Stephen's call**, reserved at `ROUND-16-RUN-SHEET.md:2438` and still open in §6 below. This
re-registration changes only which prior the **continuity gate** measures against, and it changes
it because the archive prior was measured on a different instrument. ⛔ It is **not** licence to
edit the archived figure anywhere.

⚠ **Not yet applied in code.** `cap_measure.py` still registers `R10` against the archive prior,
which is why R10 reads as a departure on healthy runs. Changing that is a **tooling** change and
belongs to a task of its own; **this document is the registration, and the tool must be made to
cite it — never the other way round.**

### R6 and R12 — the confound is RESOLVED. The de-gated measurement is in.

R6 registers `200-600` because *"five statements sit in this window"*; R12 registers `320-960`
as that prior scaled by `8/5` for eight statements. On the instrumented vehicle they measured
**1 785** and **2 044**, and could not be read as findings of any kind: the priors price the
shipped statements, and the capture was not executing the shipped ones. See §4.

**A de-gated capture vehicle was built (`84184d9`) and the pair re-taken 2026-09-02.** The arm
was verified rather than assumed — `git merge-base --is-ancestor 84184d9 <capture SHA>` answers
*yes* for the de-gated pair and *no* for the instrumented one.

| row | band | instrumented | de-gated | delta |
|---|---|---|---|---|
| **R6** | 200–600 | 1 785 | **1 051** | **−734** |
| **R12** | 320–960 | 2 044 | **1 092** | **−952** |

⛔ **The refuting outcome was pre-registered and did not occur.** A drop under ~100 would have
meant the statements are not what dominates these windows. The drops are 734 and 952, so the
per-statement model is **confirmed in direction and under-estimated in magnitude**. The bands
were written before the run and are not adjusted here. Other read rows that moved: R1 −16,
R4 −0.125, R5 −734, R15 −112.

⚠ **Both readings are still over their bands after de-gating** — R6 by ~1.75×, R12 by ~1.14× —
so the disposition open item below survives this run. And the ratio argument survives with it:
on the de-gated pair `1092 / 1051 = 1.04` against a predicted `1.6`.

⭐ The same pair answered the question that carried the expensive remedy: **all five
pre-registered phase cells (R2, R3, R10, W3, W6) came back exactly identical, every delta zero.**
The shipped phase pads are not in question. ⛔ One measured thing is unexplained and is not to be
smoothed over: the two arms moved in **opposite** directions — read down 8 SCK rises, write up 72,
with W12 carrying exactly that 72. The mechanism offered (a de-gated host polls faster and so
issues more poll bytes across the card's fixed busy time) predicts the write rise exactly and
predicts the read should rise too. It fell. Full sheet: `DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md`
§§1–3 of the R43 entry.

Two things are worth recording even so, and neither depends on the confound:

- **The per-statement model does not survive its own ratio.** Eight statements against five
  predicts `1.6`. Observed is `2044 / 1785 = 1.145`. R12's pre-registration named this outcome in
  advance — *"a reading outside the band impeaches the scaling before it impeaches the driver"* —
  and that is what happened. Whatever dominates these windows, **it is not proportional to
  statement count.**
- **Both are ~3× the top of their band, not under it.** The only revision condition registered
  for R6 was the *downward* one (*"a reading under 50 would mean the interpreter is far faster
  than assumed"*). Nothing was pre-registered for a reading three times too slow, so this
  direction has no agreed disposition and needs one.

### W4 — the departure is real, but its stated meaning does not fit the data.

W4 asks whether MOSI is low for the whole window and registers `exactly true`. It returned
`False`, and the departure text says *"any MOSI activity in this window is a handover glitch."*

The detail does not support that reading:

```
mosi_transitions_in_window   1
samples_mosi_high         3036
window_samples            3339
```

MOSI is **high for 91 % of the window with exactly one transition**. That is a line sitting at a
sustained level, which is what an idle-high SPI line looks like. A handover glitch is a brief
excursion from a line otherwise at rest — few samples, not 3 036 of 3 339. **So the row is
departing because its expectation about idle polarity looks wrong, not because a glitch was
seen.**

**Resolving the window into runs settles the shape, and reproduces across both pairs:**

| | MOSI HIGH | then MOSI LOW | LOW begins, before the first burst clock |
|---|---|---|---|
| v2 write | 3 036 samples (216.9 bit cells) | **303 samples (21.6 bit cells)** | 21.6 bit cells early |
| v1 write | 3 031 samples (216.5 bit cells) | **303 samples (21.6 bit cells)** | 21.6 bit cells early |

So MOSI is **high across almost the whole teardown and goes low late** — the exact inverse of the
registered premise, *"the driver drives MOSI low across the teardown"*, which the pre-registration
itself admits was never looked at (*"whether it stays low has never been looked at"*). **It is not
low across the teardown at all.** With no SCK edges anywhere in this window the card samples
nothing, so a high MOSI here is harmless — but the row as written cannot say so.

⛔ **And the question W4 SHOULD be asking cannot be answered by either capture we hold.** The
pre-registration anticipates the streamer driving bit 0 *about half a cell* early; the measurement
shows LOW starting **21.6 bit cells** early, some forty times that. Two explanations fit — the
streamer pre-loads bit 0 very early, or the teardown simply drives MOSI low late — and they are
**not separable here, because both the v1 and the v2 position stamps begin `$00`**, so the first
transmitted bit is `0` in both and *both* explanations predict LOW either way.

### ⭐ DETERMINATION 2026-09-06 — W4 IS A **DRIVE/TIMING** QUESTION, NOT A LEVEL QUESTION. NO ANALOGUE PASS IS OWED.

Task «#135» carried an open decision — *"establish first whether W4's window is a drive question or a
level question before requesting anything"* — because a **float window is a level question** that a
digital capture cannot settle (*"a digital capture records a level, never an impedance"*), and that
would have sent W4 to the section 9 ADC pass.

⛔⛔ **IT DOES NOT, AND THE REASON IS THAT THE TWO CONCERNS ARE ABOUT DIFFERENT PINS.** The float-window
caveat is about **MISO** at teardown, where the card releases the line and impedance is the whole
question. **W4 is about MOSI**, which *we* drive and never release in this window. Nothing about W4
turns on impedance.

⭐ **And the data above already settles it as a timing question.** The window resolves cleanly into
runs — MOSI high 3 036 samples, then low 303 samples, **reproducing across both the v1 and v2 pairs**
to the sample. That is a question about *when a driven line changes*, which a digital capture answers
completely; the reason the two hypotheses are not separable is **not** impedance but that both
position stamps begin `$00`, so both predict the same waveform.

**Disposition, and both halves are already tracked:**

| what is owed | where it lives |
|---|---|
| the discriminating fixture (first payload byte with MSB set) | task **«#169»** |
| re-writing W4's registered expectation and departure text | task **«#140»** — a re-registration, never a quiet edit |

⛔ **So no analogue pass is owed on W4 and none should be requested.** ⚠ And the standing caution is
unchanged: **W4 must not be cited as support for the B4 handover hypothesis** until «#169» has run.

⭐ **The discriminator is cheap and should be built before W4 is cited for anything: a fixture whose
first payload byte has its MSB set.** If the early LOW is the streamer pre-loading bit 0, that
fixture drives the window HIGH instead; if it is the teardown, the window still goes LOW. One
capture settles it. Until then W4 must not be read as support for the B4 handover hypothesis, and
its registered expectation and departure text both need re-writing — which belongs with the
re-registration in task #140, not to a quiet edit here.

---

## 4. ⛔ The finding of this run, and it is about the vehicle rather than the card

**The thirteen diagnostic statements A0.2 was to remove from `readSector`'s S3 and S5 windows
are still in those windows. They were gated, not relocated — and the capture vehicle turns the
gate on.**

Five statements, immediately after the start-token wait and before the burst — exactly R6's
window (`src/micro_sd_fat32_fs.spin2:10070-10076`):

```
#ifdef SD_INCLUDE_DEBUG
      diag_before_b0 := BYTE[p_buf]
      diag_before_b1 := BYTE[p_buf+1]
      diag_before_b2 := BYTE[p_buf+2]
      diag_before_b3 := BYTE[p_buf+3]
      diag_spi_period := spi_period
#endif
```

Eight statements after the burst — exactly R12's window (`:10127-10136`): `diag_last_sector`,
`diag_last_buftype`, `diag_last_token`, `diag_p_buf`, `diag_buf_byte0..3`, four of them hub byte
reads, behind the same `#ifdef`.

And the capture vehicle (`diagnostic-tests/SD_bus_capture.spin2:602`):

```
#pragma exportdef SD_INCLUDE_INSTRUMENT
```

`SD_INCLUDE_INSTRUMENT` **implies** `SD_INCLUDE_DEBUG`. So every capture this campaign has taken
measured those windows **with all thirteen statements compiled in and executing.**

**What this licenses and what it does not:**

- Every statement-cost reading in this record — R1, R6, R12, W1, W8 — is a reading of the
  **instrumented** driver. The **shipped** driver's windows have never been measured.
- It does **not** by itself invalidate the 5.5 % bus-efficiency headline, which was derived from
  `t_gap` on the post-burst stretch at 200 MHz from the archive. But that figure now has a named
  reason to be re-derived on a build a user would actually ship.
- It is the project's own absolute rule arriving on the project's own measurement rig:
  *never place instrumentation in the critical path for timing-sensitive areas* — **not even
  gated default-off.** If removing it changes the measurement, the measurement was shaped wrong.

### The confound reduces to one call, and that is what makes it fixable

Measured in the container on 2026-09-01, by building the capture vehicle three ways and running
`check_compiles.sh` on each:

| build | result |
|---|---|
| `exportdef SD_INCLUDE_INSTRUMENT` (as shipped) | 104/0 |
| `exportdef SD_INCLUDE_DEBUG` instead | **104/0 — `SD_INCLUDE_INSTRUMENT` is not needed at all** |
| neither | **103/1** — `SD_bus_capture.spin2:1683: Expected an object constant, structure, or method` |

Line 1683 is `halfPeriod := sd.debugGetCurrentHp()`. It is the **only** thing standing between the
capture vehicle and a build with no driver diagnostics in it. Of the ten driver methods the capture
calls, the others need `SD_INCLUDE_RAW`, `SD_INCLUDE_REGISTERS`, `SD_INCLUDE_SPEED` or no gate at all
— none needs `SD_INCLUDE_DEBUG`.

⭐ **So the whole confound is one dependency: the capture must read `hp`, and the only getter for
`hp` lives behind the same flag that injects thirteen statements into the window being measured.**

That looked like the *"if removing it breaks the measurement, it was shaped wrong"* clause of the rule
biting. **It was not — the dependency is not real.**

#### ⭐⭐ `hp` is already derivable from the public API, so no driver change is needed

`debugGetCurrentHp()` is **diagnostic-only by its own doc comment** (*"Production applications must
NOT call this"*), and every caller in the tree is a diagnostic or a regression test. But the driver
sets both values at the same two sites, one computed **from** the other (`:4870`, `:9146`):

```spin2
spi_period := half_period                        ' hp
spi_freq   := clkfreq / (half_period * 2)        ' what getSPIFrequency() returns
```

So **`hp = clkfreq / (2 * getSPIFrequency())`**, and `getSPIFrequency()` (`:3140`) is **ungated**.
Integer division could have destroyed the recovery, so it was checked rather than assumed: **9 970
combinations across ten clock frequencies and hp 4–1000, zero mismatches** — it recovers exactly
everywhere the driver can run.

**The capture vehicle can therefore compute `hp` itself and build with no `SD_INCLUDE_DEBUG` at all.**
The confound is removable *in the vehicle*: no driver change, no gate move, nothing to authorise.

⛔ **What that leaves is the driver-hygiene half, and it should NOT be ruled on yet.** Whether A0.2
should be finished — the thirteen statements relocated rather than gated in place — is better answered
with the number than without it. Once the vehicle stops pulling `SD_INCLUDE_DEBUG` in, the bench can
capture **both** builds, and **the R6/R12 delta between them is the answer**: the eradication's real
timing price, which has never been measured and is exactly what A0.2 was supposed to deliver.

#### ⛔⛔ It is not just this campaign. EVERY timing and throughput instrument builds the same way.

Surveyed 2026-09-01 across `diagnostic-tests/`:

| instrument | exports | what it produces |
|---|---|---|
| `SD_bus_capture` | `SD_INCLUDE_INSTRUMENT` | this campaign's captures |
| `SD_speed_characterize` | ✅ **SPLIT 2026-09-05** — default arm exports RAW/REGISTERS/SPEED/HEALTH only; `-D OVERSPEED_ARM` adds `SD_INCLUDE_INSTRUMENT` | **the card catalog's throughput numbers** — now taken on the clean arm |
| `SD_streamer_speed_test` | `SD_INCLUDE_ALL` | streamer throughput |
| `SD_frequency_characterize` | `SD_INCLUDE_ALL` | rate characterization |
| `SD_tx_phase_shmoo` | `SD_INCLUDE_ALL` | **the write-side pad sweeps** |
| `SD_hs_align_sweep` | `SD_INCLUDE_ALL` | **`align_delay` sweeps** |
| `SD_phase_sweep_test` | `SD_INCLUDE_ALL` | **phase sweeps** |

⭐ **`SD_speed_characterize` was split into two arms on 2026-09-05**, because it was the one
instrument on this list whose contamination reached a *published* artifact. The mechanism is worth
stating plainly: it needs `debugSetOverspeedAllowed()` to drive a card past its declared ceiling,
that knob is behind `SD_INCLUDE_INSTRUMENT`, and **INSTRUMENT force-defines `SD_INCLUDE_DEBUG`** —
which is what puts thirteen diagnostic statements inside the very `readSector` windows the tool
times. So the build that can probe overspeed is, by construction, a build whose throughput is not
the shipped driver's. The default arm now drops both flags and accepts that requests above the
ceiling are clamped; `-D OVERSPEED_ARM` opts back in for ceiling-hunting only.

⛔ **Every catalog throughput figure taken before 2026-09-05 came from the contaminated build.**
`CATALOG-ROW` now carries an `arm=` field and `tools/harvest_catalog.sh` keys on it, labelling a row
with no `arm=` as **UNKNOWN** rather than CATALOG — a missing measurement must never render as a
clean one. Stephen ruled 2026-09-05 that the catalog is **re-derived** on the clean arm rather than
annotated: *"we have not yet gotten to accurate numbers since the last release. the reread pass is
still upcoming so this was fixed just in time."*

⚠ **The three `SD_INCLUDE_ALL` phase sweeps are deliberately NOT being de-contaminated.** R43
measured all five pre-registered phase cells as **exactly identical** between the clean and
contaminated arms, so the pads they produced are not in question — and a sweep must *set* the pad it
sweeps via `debugSetTxAlignDelay`, which is behind INSTRUMENT, so it may not be de-contaminatable at
all (`b04274b`).

`SD_INCLUDE_ALL` implies `SD_INCLUDE_DEBUG`. **So every number this project has ever measured about
timing or throughput was measured with those thirteen statements executing.** Two consequences, and
they are not of equal weight:

**The lighter one — throughput.** The card catalog's KB/s figures are the instrumented driver's, not
the shipped driver's. That is H3's own subject and is now recorded there.

**⛔ The heavier one — the phase pad tables, which ship.** `FOUR-WIRE-BUS-DECODER-SPRINT-PLAN.md:171`
describes the five S3 statements as *"sitting **inside the phase window that sets the burst's
alignment**."* The pad and `align_delay` values baked into the driver were chosen from sweeps run on
a build that contains them — and **production ships without them**.

⚠ **There is a good reason to expect this is harmless, and it is not good enough on its own.** The
statements execute *before* the burst starts, and the burst's alignment is a `WAITX` measured from
the SCK start — so delaying the whole burst should shift SCK and streamer together and leave the
*relative* phase untouched. That is a mechanism argument, not a measurement, and this project has
had three confident mechanism arguments invert on measurement.

⭐ **The clean-build capture already owed settles this for free, and it is the more important half of
that run.** The phase cells R2, R3 and R10 are measured in every capture. Take them on both builds:
**identical means phase is unaffected and the pad tables stand; a shift means the shipped pads were
chosen on a build no user runs.** Nothing extra needs building — the rows are already there.

⛔⛔ **And the sweeps cannot be fixed the way this capture vehicle was — they are irreducibly
instrumented.** `SD_bus_capture` needed the gate for one read-only getter, so deriving `hp` removed
it. The sweeps call `debugSetTxAlignDelay()`, `debugSetAlignDelayOffset()`, `debugSetSampleMode()`,
`debugSetTxWypinEarly()`, `debugSetTxPadRuleEnabled()` and `debugSetAlignFloorRuleEnabled()` — the
behaviour-changing knobs, all behind `#ifdef SD_INCLUDE_INSTRUMENT` (`:3771`), which the driver's
header (`:30`) states **implies `SD_INCLUDE_DEBUG`**. **A sweep must set the pad it sweeps, so it can
never run without the gate that brings the thirteen statements.**

⛔ **So the two outcomes of the R2/R3/R10 comparison are not equally cheap.** Unaffected, and the
sweeps' results are valid for production despite being taken instrumented — nothing more is owed.
Affected, and *"re-run the sweeps clean"* **is not an available remedy**; the pads would have to be
re-derived from captures, which is a larger piece of work than the sweep infrastructure that produced
them. That asymmetry is worth knowing before the run, not after.

⚠ **And the capture cannot tell you any of this.** The `[[CAP-H]]` header records the capture arm,
the card, `sysclk`, `hp`, `spihz` and every gate verdict — but **not the driver's compiled feature
set**. A reader holding only the `.cap` file cannot determine which build produced it. For a
campaign whose measurements are dominated by which statements were compiled in, that is a
missing header field, and the missing axis is **build configuration**: every number here sits at
one undrawn point on it.

⚠ Related, and visible in the header: `host_tree_clean=no`. Both captures were taken against a
dirty tree, so neither can be attributed to an exact source state.

---

## 5. One coincidence, recorded as a coincidence

Phase cell 4 — the write path's streamer TX — measured **10 samples, zero spread, n 2 048**.
The archived M1 figure that R10 fails against is **10.000 sysclks, zero spread**. The read
path's cell 3 measures 12 with spread 2.

The match is exact and this document does **not** offer a theory about it. It is written down
because it is the kind of coincidence that is either meaningless or the whole answer, and
because whoever settles the archive question (§3) should know it exists before they start.

---

## 6. What this run leaves open

| | needs |
|---|---|
| Retire the archived M1 prior, or keep it and explain our number | **Stephen's decision** — reserved at ROUND-16-RUN-SHEET.md:2438 |
| R6/R12 — a registered disposition for a reading *over* the band | pre-registration, before the next run. ⚠ De-gating shrank the excess (R6 ~1.75×, R12 ~1.14×) but did not remove it |
| The two arms moved in **opposite** directions on the de-gated pair | an explanation covering **both**; the offered mechanism covers only the write. n=1 |
| W4 — is the early LOW the streamer pre-loading bit 0, or the teardown driving low late | **a fixture whose first payload byte has its MSB set** — task #169. Both stamps we hold begin `$00`, so neither can separate them |
| W4's registered expectation and departure text | both are wrong as written; **re-registration**, task #140 — not a quiet edit |
| **W13 — the trailing clocks and the CS rise at the end of a write** | ⛔ **A DECISION, NOT A RUN — taken in §7 below.** No existing arm can produce it; do not commission one |
| `[[CAP-H]]` records no compiled feature set | a header field, per `DOCs/Research/SD-CAP-FORMAT.md` |
| R8 needs a marker channel; R7 needs an analogue pass | B-campaign scope |

**Reproduce this record:**

```bash
python3 tools/cap_shakeout.py <read.cap> <write.cap>
python3 tools/cap_measure.py <capture.cap> --reference v2 --verbose
```

⚠ The `.cap` files are untracked, so identify a capture by its `[[CAP-H]]` fields — card PSN,
arm, `sysclk`, `hp`, gate verdicts — never by filename.

---

## 7. ⭐⭐⭐ W13 — RECORDED AS A DECISION, BECAUSE NO RUN CAN PRODUCE IT

**Taken 2026-09-06 under `DOCs/Plans/INSTRUMENT-REPAIR-SPRINT-PLAN.md` §2.4, task «#174»,
closing out B6.** ⛔ **This is a disposition, not a result.** W13 is still unmeasured; what changes
is that it is no longer waiting on a bench run, because **no bench run in this project's inventory
can deliver it.**

### Why there is no instrument — established, then confirmed

W13 asks for the trailing clocks **and the CS rise** at the end of a write. Its interval
**straddles the card's busy period from both sides**, and that is precisely what defeats every arm
we hold:

| arm | what it does | why W13 is out of reach |
|---|---|---|
| write capture, armed on **CS fall** | opens at the start of the write | the card's busy period **outruns the sample budget**; every such capture this project holds ends with CS still asserted (`cap_decode` reports `CS 0..(open)`). `W13` returns `NO DATA`, **correctly**, on all three |
| write capture, armed on **busy release** | opens when the card releases MISO | opens **after** the write's CS rise has already happened. It holds a poll fragment and a `CMD13`, and **no write transaction at all** |

⭐⭐ **That second row was deduced on 2026-09-04 with no hardware, and ROUND 78 then captured
exactly it** — `$FF` trailing byte → CS rise → `$4D` (`CMD13 SEND_STATUS`) → args + CRC →
`R2 = $00 $00`. **The prediction was confirmed to the byte, two days in advance.** ⛔ Re-running
that arm cannot change the answer, and it must not be commissioned again: crossing 27 already spent
a bench crossing proving it.

### ⛔ And the other half of B6 has no instrument either — nor may one be re-added

B6 also asks for a capture spanning a **reselect during programming**, the sequence that produces
`-3`. **No arm in the capture vehicle produces that sequence.** The `keep_cs_on_busy_timeout` fork
that could once have produced one was **removed from the driver in the de-experiment task, because
its premise had already been refuted.** ⛔ **There is no flag to toggle, and
`keep_cs_on_busy_timeout` must NOT be re-added.** That half stays open and needs a vehicle that
does not exist yet.

### The decision

⭐ **W13 moves to the `W10`/`W11` treatment: a driver-side counter at sysclk resolution.**

`W10` and `W11` are the precedent and they are precedent for exactly this reason — they were
excluded from the capture instrument **by design** and assigned to a driver-side `GETCT` counter
(task `#148`). W13 fails for the same structural cause (an interval straddling the busy period,
unbounded on both sides by the sample budget), so it gets the same remedy and rides the same
mechanism. **Two failures with one cause get one fix, not two.**

**The rejected alternative, and why.** The other admissible route is *a capture spanning a write's
CS rise together with the following CS fall*. It is not chosen because it needs a **new arming
mode** in the capture vehicle plus a sample budget large enough to span an entire card busy period
— the very budget whose exhaustion created the problem. ⚠ It is **not refuted**, only more
expensive than the counter for the same reading; if the counter route later proves impossible, this
is where to go next.

**Scope of the counter.** It must span **the last data clock of a write through the following CS
rise**, at `GETCT` resolution, on the driver's own side of the bus — the same shape as `W10`/`W11`,
so it is an extension of `#148`'s mechanism rather than a second one. ⛔ **Building it is a
separate task**; this entry is the decision that it be built, and the record that no capture
campaign is owed for W13.

**B6 status after this decision:** five of six harvest cells measured **in duplicate**; the sixth
(W13) **dispositioned to the driver-side counter**; the reselect/`-3` half **open, with no
instrument and no sanctioned route to one.**
