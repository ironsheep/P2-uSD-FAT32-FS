# Round 16 — Bench Run Sheet

**One ordered pass. Read this; the campaign record is
[SOCKET-SHMOO-RUN-BRIEF.md](SOCKET-SHMOO-RUN-BRIEF.md) and you only need it for
background on a step.**

**Goal:** certify v1.8.0 and produce a catalog measured on the driver that ships.
**Gate:** nothing ships until the catalog sweep (Phase 4) has run on the shipping driver.

**Re-planned 2026-08-22.** The campaign runs as phases. **Phase 1 is five-sixths done;
one step remains — P1.4-R — and it is where you start.** None of Phase 1 touches the
driver. Step 6 became Phase 4 and does not run next. Steps 2, 3 and 5 below are closed
or deferred and are kept for status only.

All commands run from `tools/`.

---

## Handoff protocol — it is a skill now, not a section on this page

**Set 2026-08-19; moved off this page 2026-08-21.** The protocol that governs
these two agents — which side you are, custody of the tree, who may change source
and why, when you stop, what each hand-back must carry — is now the
**`dual-agent-handoff`** skill.

**Bench: you already have it.** This tree is a shared mount, so your Claude Code
discovers the skill automatically — it is in your skill list. Invoke
`dual-agent-handoff` and read it before acting on anything below. Run `uname -s`
first; `Darwin` means you are the executing agent, and §4 is your stop list.

```
.claude/skills/dual-agent-handoff/SKILL.md            # the protocol
.claude/skills/dual-agent-handoff/project-overlay.md  # this bench's residue
```

Nothing was dropped in the move. The bench-specific parts — the card hard stops,
the one-shot rule, the `-dirty` mechanics, the second `git log` line that says
whether the *driver* moved — are in the overlay.

**Why it moved off this page:** this run sheet is transient. `DOCs/Plans/README.md`
says plans leave this directory once implemented, and round-16 closeout archives
this file out of git. A durable protocol written into a document scheduled for
deletion leaves with it.

The one line worth repeating here, because it is the one that gets skipped:
**the container never announces a handoff until the instructions are followable.**

---

## ▶ SESSION STATE — read this before anything

*Updated by the container agent at each handback. Bench: confirm the SHAs first.*

| | |
|---|---|
| **Source SHA to run** | **`9bb4996`** — `git log --oneline -1 -- src/ diagnostic-tests/` |
| **PROVE IT IN THREE LINES** | driver → **`9bb4996`** · roster `src/regression-tests/` → **`249c021`** · buildable → **`9bb4996`** |
| **What changed** | The driver's debug channels are reachable from a `-D` flag for the first time, and `getLastInitProbe()` reports what `initCard()` observed **without** depending on debug at all. **The `E_CARD_WEDGED` discriminator is NOT fixed** |
| **What it invalidated** | *** THE DRIVER MOVED, SO YOUR 552 / 0 IS VOID AS A CERTIFICATION. *** It stands as evidence the Phase 2 bundle passes, and I am not asking you to re-run it yet — see the box below. The roster did **not** move |
| **Roster** | **552** expected when the parade does re-run. Unchanged |
| **Resume at** | ▶ **P3.1-M — one short measurement run**, not the parade |

### ▶ DO NOT RE-RUN THE PARADE YET. Read this first.

**The driver moved, so strictly the parade restarts — but running it now would waste it.**
The `E_CARD_WEDGED` discriminator is still broken, so **another driver change is coming
regardless.** Running the parade before that fix pays for it twice.

**Same logic that shaped Phase 1: discover first, certify once.**

```
   P3.1-M   you: one measurement run on $0000_0E2F     <-- YOU ARE HERE
   P3.1-F   me:  fix the discriminator on that evidence
   P3.2     you: ONE parade, both geometries, + the two verifications
```

### ▶ P3.1-M — measure what `initCard()` actually sees. ONE RUN.

**Card `$0000_0E2F`.** Identity read-only first. **Format still refused** — writes that
fail are expected and are the measurement, exactly as before.

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_wedge_recovery_probe.spin2 -D SD_DBG_INIT -D SD_DBG_RECOVER -t 300
```

*** THE `-D` FLAGS ARE THE POINT. *** They are what makes the driver's `[initCard]` lines
appear — the ones this probe's header has promised since P1.4 and never once delivered.

> **There is now a second way in, added after Stephen asked about CON overrides.**
> `DEBUG_MASK` itself cannot be overridden at instantiation — it is a compiler special
> symbol and the override fails with *"Expected a symbol"* — but it now derives from an
> ordinary CON that can be:
>
> ```spin2
> OBJ
>   sd : "micro_sd_fat32_fs" | SD_DEBUG_CHANNELS = $201    ' CH_INIT + CH_RECOVER
> ```
>
> **You do not need it for this run** — the `-D` flags above do the same job and cost you
> no source edit, which is the right shape for the bench. It is recorded because it is the
> better mechanism for a probe that should ALWAYS carry its channels, and because someone
> will try the direct `| DEBUG_MASK =` form and deserves to know why it fails. Both were
> measured: 44_340 bytes default, 50_744 by either route, byte-identical.

**What to report — three numbers, and they decide the fix:**

```
      init probe: MISO_held=? got_CMD0_response=? flush_extra=?
```

| Reading | What it means |
|---|---|
| `MISO_held=0`, small `flush_extra` | The card **released** MISO. The pull-up cannot tell it from an empty socket, so my discriminator is wrong **in design** — sampled at a point where the answer does not exist |
| `MISO_held=1` | A card **is** holding the line, presence is provable there, and `E_CARD_WEDGED` should have fired — a propagation bug, not a design one |
| `MISO_held=0`, `flush_extra` at 65536 | Contradictory; the loop timed out but the pin reads high. Hand it back as an instrument problem |

**My leading hypothesis, offered so you can falsify it rather than confirm it:** the
recovery flush runs with **CS HIGH**, and Physical Layer §7.2.4 says a deselected card
tri-states DataOut — the same clause this probe's own header quotes. If so the 15K pull-up
reads high on a present-but-wedged card exactly as on an empty socket, and I sampled the
one place the distinction is invisible. **I would rather be shown wrong than agreed with.**

**Nothing else this run.** The fsck pass-4 verification (Phase 3 item 2) still waits; it is
independent and will ride with the parade.

### Container hand-back, session 18 → 19

**Both your findings confirmed, and the second one is bigger than the probe.**

1. **`E_CARD_WEDGED` returned −8 — you are right, and the cause is not yet known.**
   Line 7952 is the driver's *only* `E_NO_CARD` assignment, so `card_holds_miso`
   definitely evaluated FALSE; the question is why, and I will not guess a second time.
   The first discriminator shipped on reasoning and failed on hardware — a second guess
   would cost you another run to find out. **P3.1-M measures it instead.**

2. **The debug channel finding — confirmed, and it reaches far past this probe.**
   Your code reading was right in effect. The mechanism is not the missing
   `#pragma exportdef` (that exports *preprocessor* symbols and cannot touch a CON) but
   something worse: *** `DEBUG_MASK` IS A PER-OBJECT CON. *** A consumer's declaration
   governs only its own statements and never reaches the driver.
   **Measured, not reasoned:** the probe compiles to **43_664 bytes whatever it declares**,
   and **52_319** when the *driver's* mask changes.
   *** SO EVERY CONSUMER THAT SET `DEBUG_MASK` FOR DRIVER CHANNELS HAS BEEN BLIND. ***
   `SD_RT_mount_tests`, `SD_RT_raw_sector_tests` and ~6 diagnostic-tests all name driver
   channel bits and receive nothing. Your instinct to treat it as a second finding rather
   than a footnote was correct.

**Fixed:** the driver's `DEBUG_MASK` is now OR'd from ten per-channel `#ifdef` terms, so
`-D SD_DBG_INIT` reaches it from the command line — **no more editing the driver to debug
it**, which is what its own comment used to instruct and why nobody ever did. With no
flags every term is 0 and the binary is byte-identical to before (43_664 either way).

**And a belt-and-braces answer, because debug alone should not have been the only witness:**
`getLastInitProbe()` reports what `initCard()` observed — MISO state, flush clock count,
whether CMD0 answered — packed into one long, **always compiled**, independent of
`DEBUG_MASK`. The probe prints it unconditionally. *Evidence that explains a wedge must
not be the first thing a production build throws away.*

**What I did NOT do, deliberately:**

- **The discriminator is unfixed.** Named here, and P3.1-M exists to inform it.
- **I did not ask you to re-run the parade.** The driver moved so it is void, but another
  driver change is certain, and paying for the parade twice helps nobody. See the box above.
- **fsck pass-4 verification** — still owed, still Phase 3, rides with the parade.

**On your note about P1.4-R:** agreed exactly as you put it. Its "not recoverable at any
rung" conclusion is unaffected — the card did not recover either way — but those `-8`s
were never distinguished from `-9`s, and now the transcript will say which.

**The one thing I could have got wrong that you can catch:** if the `-D` flags produce no
`[initCard]` lines, the mechanism does not work the way I measured and **that is a §4.4
stop** — hand it back rather than proceeding, because then the run cannot answer its own
question either.

### 🔧 D1's SHAPE — DECIDED 2026-08-22 from P1.4-R

**The observation:** on `$0000_0E2F` the wedge survives CMD0-visible `initCardOnly()`,
six retries at 1 s spacing, and **45 s of measured bus-idle quiet with the driver
stopped**. Not recovered at any rung. 45 s is past the SDSC write timeout, so *"it is
still programming"* is closed rather than left open.

**Decision: a bounded single-rung attempt, then a truthful distinct error. Three parts.**

1. **A bounded single-rung attempt — which implementation then found ALREADY EXISTS.**
   *** IMPLEMENTED 2026-08-23: NO recovery code was added, and that is the finding. ***
   `initCard()` already runs a ladder **more aggressive than rung 1**: a baseline recovery
   flush, then up to `RECOVERY_BUSY_TIMEOUT_CLKS` (~2 s) of continued clocking while MISO
   is held low, then five CMD0 retries. **That is precisely the path P1.4-R's rung 1
   exercised**, which is why it returned −8. Adding a re-init would have duplicated a
   mechanism already present and already measured to fail — and on the success path we
   have never once observed, it would have left the driver at init speed with stale mount
   state. *Do not add one later without re-reading this.*

   **Rungs 2 and 3 are NOT going into the driver**, and P1.4-R is the reason: six retries
   bought nothing and 45 s of quiet bought nothing, so a patience ladder would spend a
   caller's time to buy a result we have measured to be absent.
   *** And a 45 s blocking wait inside the driver would violate the project's own
   cog-independence principle outright — CLAUDE.md is explicit that every cycle a cog
   spends waiting is wasted, and 45 s at 350 MHz is 15.75 BILLION wasted cycles. *** The
   probe could afford that wait; the driver cannot.
2. *** `E_CARD_WEDGED = -9` — A NEW UNIQUE ERROR CODE. APPROVED BY STEPHEN 2026-08-22. ***
   *This is the certain part, and it is user-affecting on its own.* Today the sequence is
   `-6 → -3 → -8 → -8`, and `-8` is `E_NO_CARD` — **which is false. The card is present.**
   That single wrong code is what makes a wedged card indistinguishable from an empty
   socket, and it is why the state reads as *"the driver lost the card"* rather than
   *"the card stopped answering"*.

   **Slot:** `-9`, in the **card-level tier** (`E_TIMEOUT` −1 … `E_NO_CARD` −8; the
   filesystem tier does not start until −20). It sits immediately after the code it
   replaces, which is where a reader looking up `-8` will find it.
3. **Tell the caller the volume may be inconsistent.** The provoking write did not land,
   so any FAT or directory state the caller believed is suspect. That belongs in the
   contract, documented, not inferred.

**How the driver tells a wedge from an empty socket — also already measured.** No new
state was needed. `initCard()` step 2 configures a **15K pull-up on MISO** for card-presence
detection, so an empty socket reads MISO **high** while a present card drives the line.
MISO still **low** after the full recovery flush therefore proves a card is there, which an
empty socket physically cannot do; if CMD0 then draws no response, that is a wedge. The
read is captured before `initSPIPins()` reconfigures MISO as a smart pin.

**Why parts 2 and 3 do not depend on part 1 working.** Recovery is speculative — n=1, on
a card with months of in-service history whose failure permanence is undetermined, so it
**cannot** show that a recoverable card does not exist. The transient-busy population
(a slow card under load, a worn card mid-GC) is the one D1 was written for and is
untested. But the *error contract* fix is correct whether or not recovery ever succeeds,
and it is the half a user actually sees. **Ship both; let the cheap attempt be cheap.**

**What still cannot be judged, stated plainly:** D1's *effectiveness*. That needs a card
that CAN be recovered, and none is currently known. The fix will ship with its floor
documented rather than with a claim it cannot support.

### Earlier hand-backs — completed, and deliberately not kept here

Sessions 1 → 2, 2 → 3, and 6 → 7 through 16 → 17 are done and their instructions are spent.
They are removed rather than demoted, because a superseded hand-back is not
harmless: the session 1 → 2 block still ended "continue at **step 2**", which is now
the one step that must **not** run, and a bench agent skimming for its next command
could act on it.

The history is in git (`git log --oneline DOCs/Plans/ROUND-16-RUN-SHEET.md`) and in
the bench's own record, `SOCKET-SHMOO-RUN-NOTES.md`. What survived from those
sessions is already live elsewhere on this page.

## Before you start

```bash
cd tools
./check_doc_version.sh      # must exit 0
```

A sweep run under a stale version constant mislabels every row it produces, and
the mislabelling is indistinguishable from correct data afterwards.

**Instrument status, current as of session 17 (2026-08-23).**

*** THE DRIVER IS NOT CERTIFIED. *** The parade passed **552 / 0 on both geometries** at
`062165e` on 2026-08-23 — but the driver has since moved to `4f7af79`, so that result is
**void as a certification** while standing as evidence the Phase 2 bundle passes. One more
driver change (the discriminator fix) is expected before the parade re-runs for real. Nothing on this page should be read as a live certification claim until
your parade says otherwise.

**Measurement instruments — unchanged and still established.** `SD_performance_benchmark`
and `SD_speed_characterize` last passed their shake-out at `4fdb826` (P1.1) and have not
been edited since. They are **out** of the state the fourth hard stop names, and they are
**not used by Phase 3** — they are Phase 4 vehicles. `SD_card_identify` is verified end to
end, emitter through harvester.

> ⚠ **They WILL be edited during your parade, and that is deliberate.** The harvester's
> card-name column and a `-D REPEAT_10` option are being added in the wait window Phase 3
> creates, so the re-shake is paid once rather than twice. **They are Phase 4 vehicles, so
> this cannot affect your parade** — but it means the buildable SHA may move while you
> run. The **driver and roster SHAs will not.** Those two are frozen; if either moves
> mid-parade, stop.

**Two instruments carry repairs that have never run on hardware:**

- `SD_wedge_recovery_probe` — repaired and then **verified in P1.4-R** (55.4 s run,
  `quiet wait complete: 45_002 ms measured`). No longer outstanding.
- `SD_FAT32_fsck` via `isp_fsck_utility` — the pass-4 fix (`0e6dbb6`) is **still
  unexercised**, and closing that is **Phase 3 item 2** on this page.

`run_test.sh` was repaired 2026-08-22 (CR-1/CR-2) and you verified it on bash 3.2.57
across all five states, so **a green banner from it means what it says.**
`run_regression.sh` was repaired 2026-08-23 — see the hand-back above; it had been unable
to complete `--compile-only` in the container at all.

---

## ✅ Completed — status only

*Procedure collapsed per `dual-agent-handoff` §9. What was actually run is recorded
in `SOCKET-SHMOO-RUN-NOTES.md`; the full text of every step is in this file's git
history. **These do not run again.***

| Step | What it was | Result | Recorded |
|---|---|---|---|
| **0** | Identify and mark the two retained 64 GB Gigastones | Card A `$0000_0E2F` unmarked (record owed), card B `$0000_0F14` marked. **Same silicon key on both** — one product, one silicon | notes, sessions 1–2 |
| **1** | 16a — certify the driver | **534 / 0** both geometries at `00a8d45` (step 4h). **Superseded by 4j's 535 re-baseline** | notes §4h |
| **4** | 16b — Lerdisk in the EDGE socket | Wedge **GONE** (mount 45/45, raw 14/14). Found the `findContiguousRun()` stale-FAT defect; root-caused, fixed, regression test written (4a–4h) | notes §4a–4h |
| **4i** | 16f — Cloudisk twins on a quiesce build | Both clean. Caveat **weakened, not deleted** — no control arm existed | notes §4i |
| **4j** | Re-baseline the suite changes | **535 / 0 on both geometries**, clean closing audits. `$0001_9B39` mount_tests now **45 / 0** (was 44/1 four times) — the #39 test-defect diagnosis **confirmed on hardware** | notes §4j |

> **Carried forward from step 0, because two owed card records need it:** both 64 GB
> units key to `$12_ASTC_2.0_0000xxxx_202306` — same silicon, one product. The marking
> is violet permanent marker as of 2026-08-20 (the green highlighter rubbed off), and
> *marked = catalogued + do-not-deploy*, *unmarked = record owed*.

---

## Step 2 — 16d: the speed-policy cell — ⏸ DEFERRED, DO NOT RUN — **and it may now be moot**

> *** 2026-08-22: 16d HAS PROBABLY LOST ITS SUBJECT. *** It exists to attribute the
> Samsung EVO's **−52 % high-speed write** between *mode* and *clock*. P1.2 showed the
> answer is **neither** — the figure compared a rested card on the standard arm against
> a worked card on the high-speed arm, and at settled state the two arms overlap. There
> is nothing left for 16d to attribute. **Do not run it, and do not fund the campaign
> that would reach it, until Stephen has looked at that finding.** Kept here rather than
> deleted because retiring it is his call, not the container's.

**Deferred 2026-08-19, before it ran. The cell is unreachable with the shipped
driver; the full reasoning is in the punch-list entry "Read/write speed policy is
undecided", which also carries the decision rule and the cost estimate.**

In one line: `setSPISpeed()` CMD6-switches the card *out* of high-speed mode before
applying any hand-set clock, so "high speed negotiated, writes at 25 MHz" cannot be
constructed — and round 8a run 2 already showed that holding the card in high speed
while the host drops to 25 MHz strands the link with a `-7` cascade.

Reaching it needs a debug-only clock knob that skips the switch-back, plus a read-band
phase sweep at hp=7 *inside* high-speed mode to find the sampling centre there. That
is **H2's next campaign, after v1.8.0 tags**, on the retained Samsung — not this
round, whose scarce resource is the one-shot deployment-bound cards.

Nothing downstream depends on it: Phase 4 is two-armed, so the sweep is valid for
whichever policy is eventually chosen, and v1.8.0 does not change the high-speed
default.

---

## Step 3 — decide the policy — ⏸ STEPHEN'S CALL, deferred to Phase 6

**Not decided by the container.** Whether to spend bench time reaching the 16d cell
is Stephen's decision, and he has asked to make it himself.

**What is not in question:** v1.8.0 changes nothing about the high-speed default —
it stays opt-in via `attemptHighSpeed()`, now with correct mode bookkeeping and a
switch-back on every exit. That is the state the driver was just certified in, and no
driver change is proposed, so **step 1 does not re-run**.

**Why the decision waits for Phase 4 rather than preceding it.** The value of any
asymmetric policy depends on how many cards actually lose writes in high-speed mode.
*** As of 2026-08-22 that count is ZERO. *** It was three cards at n=1 each; the PNY was
withdrawn as card noise in 11b, and **the Samsung EVO — the last one standing, and the
whole evidence base — was withdrawn in P1.2 as an arm-order artifact.** There is no
confirmed high-speed write loss in the fleet today. That does not decide D3, because
zero-of-three-measured is not the same as zero-of-twenty-six; it does mean Phase 4 is
now the *first* real evidence rather than a confirmation of existing evidence. Phase 4 runs both arms on every working card at no extra
bench cost, which either makes the 16d campaign clearly worth funding or makes it
unnecessary. The decision rule and the full cost estimate are in the punch-list entry
"Read/write speed policy is undecided".

---

## Step 5 — 16e: multi-card instance variance — ✅ COMPLETE (2026-08-21)

*Procedure collapsed per `dual-agent-handoff` §9. Full account: `SOCKET-SHMOO-RUN-NOTES.md`
sessions 8–14; full text of every sub-step is in this file's git history. **Does not run again.***

**Eleven physical units. Every one identified before any write. Every perishable unit
captured completely before it left the socket. Nothing lost.**

| Set | Units | Run spread | Instance spread | High speed |
|---|---|---|---|---|
| Gigastone Camera Plus 64 GB `$12_ASTC_2.0` | **5** (4 measurable) | **17–34 %** | large | not measured |
| Lexar red 64 GB `$AD_MSSD0_6.1` | **3** | **< 0.1 %** | ~0 | **+47.0 % read / +43.4 % write, all three** |
| SanDisk Extreme 64 GB `$03_SN64G_8.6` | **2** | **< 0.6 %** | ~0 | **DECLINED by both** |
| SanDisk MAX ENDURANCE 32 GB `$03_SH32G_8.0` | 1 | — | — | re-shake vehicle |

Sub-steps 5.1 / 5.2 / 5.2r / 5.2b / 5.3d / 5.3 / 5.3ab / 5.4 / 5.5 — all ✅.

**Five findings, and two of them still govern how you run every later step:**

1. **Run variance is real, large, and card-family-specific** — 17–34 % on one family
   against < 0.1 % on another, same instrument, same day. *** `-D REPEAT_3` and range
   reporting are MANDATORY and cannot be dropped selectively *** — which family a card
   belongs to is only knowable after measuring it.
2. **The instrument is not the variable.** An accidental re-measure of an identical
   configuration 44 s later, with a full reload, reproduced to **0.6 % including writes**.
3. **The Lexar +47 / +44 high-speed claim is a product property** — three units, identical
   to the decimal, all at 43 750 kHz. It was n=1 and about to inform a shipped default.
4. **High speed is not universally available** — both SanDisk Extremes refuse CMD6.
5. **The card-state confound is void — *for a FORMAT*, and only for that.** Unit 4's
   A/B: 0.0 % on both 32 KB figures, ≤ 1.1 % on reads across a format. That result
   stands as measured. *** ⚠ NARROWED 2026-08-22: it does NOT generalise to card state
   at large. *** P1.2 found a *different* card-state effect the A/B never tested —
   **rested versus worked**, worth up to 2.6× on the Samsung EVO's single-sector write
   and enough to manufacture the −52 %. Formatting a card does not rest it. So a
   card-state caveat **is** owed in the published table, just not the one this finding
   ruled out; see rule 5a in `CATALOG-PROCEDURE.md`.

> **⚠ The ~35 % write-attribution rule was RETIRED as a fleet rule on 2026-08-21.** It was
> one family's own noise floor, and applied to the Lexar it would have dismissed a real
> +43.4 % effect. **Judge every delta against that card's own measured floor.** Now rule 4a
> in `DOCs/cards/CATALOG-PROCEDURE.md`.

---

## ✅ PHASE 1 — pre-parade discovery — **COMPLETE 2026-08-22**

*Procedure collapsed per `dual-agent-handoff` §9. Full account in
`SOCKET-SHMOO-RUN-NOTES.md`; full text of every step is in this file's git history.
**None of these run again.***

**It did its job: nothing in it touched the driver, and it found two driver-affecting
things before the parade rather than after — which is the whole reason the phase exists.**

| Step | Result | Recorded |
|---|---|---|
| **P1.1** instrument shake-out | ✅ **PASS** — 45/45 + 9/9 rows carry the CRC fields; harvester exit 0, one v1.8.0 banner, 21 rows, `CRC` = `clean`; all four render states distinguishable | notes, session 15 |
| **P1.2** EVO identity + both arms, both units | ✅ **PASS** — `$4AC8_5F42` and `$C030_5565`; settles `CARD-LABELS.md` L103; instance variance ~0. *** And it RETIRED the −52 %, which was the entire evidence base for high-speed opt-in *** | notes, P1.2 parts 1–3 + "P1.2 COMPLETE" |
| **P1.3** fsck 1b failure path | ✅ **PASS** — all three criteria, 0 successful writes, card unchanged. **Surfaced the pass-4 defect** (fixed `0e6dbb6`, hardware re-verification scheduled for Phase 3) | notes, P1.3 |
| **P1.4-R** wedge recovery ladder | ✅ **PASS — not recovered at any rung.** Instrument fix confirmed independently of the card: 55.4 s run, `quiet wait complete: 45_002 ms measured`. **Decided D1's shape** — see the box near the top | notes, session 16 |
| **P1.5** hp=4 write margin | ⏭ **skipped** — instrument never built. **Moved to Phase 5.** Phase 1 is complete without it | — |
| **P1.6** CSD write-protect | ✅ **PASS** — both WP bits clear. **The card goes busy; it does not refuse.** Ruled out retired-to-read-only and confirmed D1's busy-recovery shape | notes, P1.6 |

> **Two things from Phase 1 govern everything downstream.** P1.2's arm-order finding is
> now rule **5a** in `CATALOG-PROCEDURE.md` and **gates Phase 4**. P1.4-R's null result
> decided D1's shape and, just as importantly, decided what will *not* go into the driver.


## Phases 2–6 — not yours yet

| Phase | What | Where it runs |
|---|---|---|
| **2** | Implement D1 + D2 + `setHighSpeedNegotiation()` + two error-contract fixes + anything Phase 1 found. **One** driver change, then frozen | container |
| **3** | **ONE parade** — full regression, both geometries — plus busy-recovery verified against `$0000_0E2F` | bench |
| **4** | The catalog sweep (below), on the shipping driver | bench |
| **5** | `$0000_0E2F` read-only characterization | bench |
| **6** | The high-speed default decision, with everything in hand | Stephen |

---


## PHASE 4 (was step 6) — 16c: the catalog sweep 🔴 RELEASE GATE — ⏸ NOT YET

**Do not start this until Phase 3's parade is green.** The sweep's whole promise is that
its rows were measured on the driver that ships, and the harvester refuses a table spanning
two driver versions — so a sweep run before the Phase 2 driver change would be thrown away.

**Two-armed: standard and high-speed, same session, same card, same instrument.**

> *** ⚠ NEW GATE, 2026-08-22 — ARM ORDER MUST BE COUNTERBALANCED. DO NOT SWEEP
> STANDARD-FIRST DOWN THE WHOLE ROSTER. ***
>
> Every two-armed run in this campaign held the order constant, so in every pair the
> standard arm measured a **more rested** card. On the Samsung EVO Select that bias
> outweighs a 1.75× clock change and it manufactured the −52 % outright. It is **not
> universal** — Lexar and SanDisk are flat to ±3 %, Gigastone is noisy rather than
> decaying — but which family a card belongs to is only knowable *after* measuring it,
> exactly like rule 4a, so the control cannot be dropped selectively.
>
> **Required of every card in this sweep:** alternate which arm runs first down the
> roster, and record for each arm how much writing the card has taken since it was last
> idle. `CATALOG-PROCEDURE.md` **rule 5a** is the authority and carries the measured
> 2×2. **A rested card's first arm is a one-shot** — treat it the way you treat a
> departing unit.
>
> **Still owed container-side before this runs:** the harvester's card-name column.
> Named so it does not go quiet.

Two arms produce the release numbers for *whichever* policy is eventually chosen —
step 3 is deferred, and two arms are precisely what lets this sweep run without it —
answer the policy question across the whole fleet rather than three cards, and
satisfy the same-instrument comparator rule. One long afternoon instead of two.

**This sweep is also the input to the deferred step 3 decision** — and as of
2026-08-22 it is the *only* input, because the three measured write regressions have
all been withdrawn (PNY as card noise in 11b, the Samsung EVO as an arm-order artifact
in P1.2, and the third was never confirmed). **The question this sweep answers is no
longer "is the known regression a fleet property" but "does any card regress at all".**
Capture both arms on every card even where the standard arm looks uninteresting — a
null result across 26 cards is now a publishable finding in its own right, and it is the
finding that would retire opt-in.

### P4-PRE — Stephen's capacity question, taken as part of this sweep

**Stephen's question:** the Samsung EVO Select line also ships in **64 GB and 32 GB** and
he has units in hand — is the rested/worked write decay **independent of card capacity**?

**Recommendation: run it, but fold it into those units' Phase 4 passes rather than
scheduling a separate experiment.** Two facts decide the placement, and they pull the
same way:

1. *** A card's rested state is spendable exactly once, and it IS the measurement. ***
   Both units are uncatalogued and owe full records, so Phase 4 will seat them anyway.
   If Phase 4 sweeps them standard-first as ordinary catalog cards, **the rested
   measurement is gone permanently** — the same one-shot logic that governs departing
   units, applied to a card state rather than a card.
2. **It is not a Phase 4 blocker.** The release-gate question is not *why* the decay
   happens but *whether our window samples a stable region*, and rules 5 and 5a already
   answer that: publish the range, never an average, and record write history. A card
   that decays inside its three passes shows it in the published range.

**What to run, on each of the 64 GB and 32 GB units, first thing after identity:**

```bash
cd tools
./run_test.sh ../src/UTILS/SD_card_identify.spin2                      # read-only, first
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D REPEAT_5 -t 300
```

`-D REPEAT_5` on the **rested** card gives a five-point decay curve. The comparison is
the **knee position and depth against cumulative bytes written**, not against pass
number, because bytes is the mechanism's variable. Compare to the 128 GB units' curves,
already captured (unit 1: 405 → 289 → 153).

**What it can and cannot conclude, stated in advance.** n=1 unit per capacity **cannot
separate capacity from instance** — precisely the error that produced the −52 %. Three
capacities showing a monotonic trend in knee position is suggestive; a scattered result
is not, and must be reported as not-yet-separable rather than as a null result. **State
the n either way.**

**Why the answer matters beyond this card:** if depth is uniform across capacities it is
an EVO Select firmware property and the story ends. **If depth or onset scales with
capacity, the knee is a write-VOLUME threshold rather than a card identity** — and the
cards that measured flat may simply have caches our three-pass window never exhausts.
That would make the decay a property of *the measurement window*, and every catalog
write row would be sampling an unmeasured curve at an arbitrary point.

Procedure: [../cards/CATALOG-PROCEDURE.md](../cards/CATALOG-PROCEDURE.md).

```bash
./harvest_catalog.sh logs/SD_speed_characterize_*.log logs/SD_performance_benchmark_*.log
```

**Do not hand-type rows.** Harvest them. The script refuses to emit a table
spanning two driver versions.

---

## What "done" looks like

**Completed** *(collapsed above; procedure in the run notes)*

- [x] Step 0 — both 64 GB PSNs recorded, `$0000_0F14` marked (violet since 2026-08-20)
- [x] Step 1 — 534/0 both geometries at `00a8d45`; **superseded by 4j's 535 re-baseline**
- [x] Step 4 — wedge **GONE** (mount 45/45, raw 14/14); 4a–4h complete, chain defect root-caused, fixed and regression-tested
- [x] Step 4i — Cloudisk twins clean on the quiesce build; caveat weakened, not deleted
- [x] **Step 4j — 535 / 0 on both geometries**, clean closing audits; `$0001_9B39` mount_tests **45 / 0**, #39 diagnosis confirmed on hardware
- [x] `findContiguousRun()` stale-FAT defect fixed; `SD_RT_defrag_tests` Test 10 covers it
- [x] `SD_RT_seek_tests` handle leak fixed — the cleanup delete is now scored
- [x] `mount_tests` #39 root-caused as a **test** defect and fixed
- [x] `asdfg` External-only restriction withdrawn in all four places

**Settled — no longer owed by anyone**

- [x] Control-arm decision — **closed**: no debug-only quiesce-disable knob will be built. Case-study §11 keeps its per-card limitation wording

**Deferred by decision**

- [~] Step 2 — 16d cell unreachable on the shipped driver; funding the campaign is Stephen's call
- [~] Step 3 — policy decision waits for **Phase 6**; no default change in v1.8.0 either way

**Outstanding — in phase order**

- [x] **Step 5 — COMPLETE 2026-08-21.** Eleven physical units, every one identified before any write, every perishable unit captured completely before it left the socket. 5.1 / 5.2 / 5.2r / 5.2b / 5.3d ✅, **5.3** 5 Camera Plus ✅ (4 measurable, 1 write-failed), **5.3ab** card-state A/B ✅ (n=2, **format confound void — but see the 2026-08-22 narrowing: rested-vs-worked is a different card-state effect and it is real**), **5.4** 3 Lexar reds ✅ both arms each, **5.5** 2 SanDisk Extremes ✅ both arms each. Five findings; full account in the run notes
- [x] **PHASE 1 — COMPLETE 2026-08-22.** P1.1 ✅ · P1.2 ✅ *(retired the −52 %)* · P1.3 ✅ *(surfaced the fsck pass-4 defect)* · **P1.4-R ✅** *(not recovered at any rung — decided D1's shape)* · P1.6 ✅ *(both WP bits clear)* · P1.5 ⏭ moved to Phase 5
- [x] **PHASE 2 — COMPLETE and FROZEN 2026-08-23.** `E_CARD_WEDGED` (−9) · `cardWarnings()`/`cardCapabilities()` split with `CC_CMD23_SUPPORTED` · `setHighSpeedNegotiation()` · `E_FILE_PROTECTED` (−48) · `E_DIR_FULL` (−49) · new `SD_RT_v180_contract_tests` (17 records) · `run_regression.sh` provenance repair. Driver `062165e`, roster `249c021`
- [~] **PHASE 3 — parade PASSED 552 / 0 both geometries at `062165e` (2026-08-23), now VOID as certification** because the driver moved to `4f7af79`. Stands as evidence the Phase 2 bundle passes
- [ ] ▶ **P3.1-M** *(bench, LIVE)* — ONE measurement run on `$0000_0E2F` with `-D SD_DBG_INIT -D SD_DBG_RECOVER`. **Not the parade**
- [ ] **P3.1-F** *(container)* — fix the `E_CARD_WEDGED` discriminator on that evidence
- [ ] **P3.2** — **ONE parade**, both geometries, **expect 552**, plus `E_CARD_WEDGED` re-verified on `$0000_0E2F` and the fsck pass-4 fix verified on a roster card
- [ ] **P4-PRE** — Stephen's capacity question, folded into the EVO 64 GB / 32 GB units' Phase 4 passes. Rested-first, `-D REPEAT_5`, identity before anything
- [ ] **Directory GROWTH** — the complete fix for `E_DIR_FULL`; only the error contract shipped. Punch-listed, deliberately out of the v1.8.0 bundle
- [ ] **Two test facilities** — `setTestFileAttributes()` and a full-directory builder, without which `E_FILE_PROTECTED` and `E_DIR_FULL` cannot have their PRODUCE paths exercised. Punch-listed
- [ ] **PHASE 4** — catalog tables harvested, single driver-version banner 🔴 **RELEASE GATE**. **Arm order counterbalanced** (rule 5a) and the harvester's card-name column built first
- [ ] **PHASE 5** — `$0000_0E2F` read-only characterization; its card record written from what that produces
- [ ] **PHASE 6** *(Stephen)* — the high-speed default decision
- [ ] Card records for the two uncatalogued retained Gigastones (`$0000_0E2F`, `$0000_01C7`), plus `$0001_9B39` — that last one needs **one human look at its printed label**
- [ ] Card records for the **Samsung EVO Select 64 GB and 32 GB** units — newly in scope via P4-PRE, neither catalogued today
- [ ] Hardware re-verification of the **fsck pass-4 fix** — testable on an ordinary roster card with `setTestFailSector()`; punch-listed, not on the Phase 1 path

**Then and only then** the v1.8.0 release gate is satisfied.

---

## Roster — the Phase 4 FORMAT grant — ✅ RESOLVED TO SERIALS

**Stephen's scope, 2026-08-22, verbatim:** *"any card in catalog is formattable but our
known exceptions (not our cards, dead cards, and our protected write failing card)...
no format perms for these."* Plus: *"those two cards"* — the Samsung EVO Select **64 GB
and 32 GB** — *"should be considered in the catalog from here forward."*

**Resolved by the container against the 26 card records**, reading each record's
`**Unique ID:**` field rather than its first serial-shaped string. *(A naive first-match
extraction was tried and was wrong — it returned a cross-referenced serial for
`gigastone-astc-64gb`. A roster with one wrong serial is worse than none, because the
bench's check is mechanical: read the PSN, is it on the list?)*

### ⚠ THE GRANT IS ABOUT **FORMATTING**, NOT ABOUT WRITING

*** Stephen, 2026-08-22: "I never said readable is formattable... write tests are not the
issue, they are needed here, but FORMATTING is how I distinguish." ***

**These are two different permissions and only one of them is being withheld.** An earlier
version of this table read *"NO WRITE, NO FORMAT"* — that was wrong, and it would have
blocked the exact tests `$0000_0E2F` exists to provide. Corrected: **the axis is format.**

- **Writing** is ordinary test activity. On `$0000_0E2F` it is not merely allowed, it is
  **the measurement** — P1.3 and P1.4-R both provoke writes that must fail, and that
  failure is the result. The session-15 grant said so in as many words.
- **Formatting** is the destructive act, because it replaces the on-disk state — and on a
  card whose state *is* the evidence, that state cannot be recreated.

### ⛔ NO FORMAT — four exceptions

| PSN | Card | Format | Write | Why |
|---|---|---|---|---|
| `$0000_0E2F` | Gigastone Camera Plus 64 GB, unmarked twin | ⛔ **NEVER** | ✅ **YES — and needed** | Open finding. Its on-disk state is the only evidence behind D1, and its wedge is the only reproducer. Writes cannot land on it anyway, which is what makes write-testing safe here |
| `$D9FB_539C` | Samsung 8 GB | ⛔ | — | `not-located` — cannot be found. Moot until it turns up; if it does and runs, capability is superseded and it joins the formattable set |
| `$006C_D5B2` | SanDisk SU01G 1 GB | ⛔ | ⛔ | **Not ours** — customer's card, off-site in Italy. The one entry where writing is *also* out, because the content belongs to someone else |
| *(no record)* | Kingston **2 GB** | ⛔ | — | **Dead** — in hand, unusable. Not the 8 GB `$43F6_5DC9`, which IS in the set. If it turns up working, capability is superseded |

### ⚖ THE CARD IN HAND BEATS THE RECORD — but only about CAPABILITY

**Stephen, 2026-08-22:** *"if we test and one of these appears, having the physical card
and running it supersedes our recorded status."*

**Correct, and it applies to the first two exceptions only.** The four exclusions above
are two different kinds of claim, and only one kind is a claim the card itself can
refute:

| Kind | Exceptions | Does presence supersede it? |
|---|---|---|
| **CAPABILITY** — a claim about whether the card exists or works | `not-located`, `dead` | ✅ **YES.** Find the Samsung 8 GB and it runs → it is not lost. The Kingston 2 GB turns up and passes identity → it is not dead. The record is stale and the card corrects it. **Update the record from the run, then it joins the formattable set** |
| **PERMISSION** — a claim about whether we may write to it | `not ours`, `open finding` | ⛔ **NO. Presence is irrelevant to both.** Holding the customer's SU01G would not make it ours. And *** `$0000_0E2F` IS in hand and DOES run — `initCardOnly()` succeeds on it today *** — so "it runs" cannot be what releases it. Its on-disk state is the evidence for the busy-recovery finding, and it is the only reproducer we have |

*** The distinction matters because `$0000_0E2F` satisfies a literal reading of "the
physical card runs" RIGHT NOW. *** It is present, it initialises, it reads. Under a
blanket precedence rule it would become formattable, and formatting it would destroy the
only specimen behind D1. It stays out until the finding closes and Stephen releases it —
which is a decision, not an observation.

### ✅ FORMATTABLE — 25 catalogued units

`$3584_1E2E` Amazon Basics 64 · `$0000_1680` Cloudisk 2 · `$0000_01C9` Gigastone 32
(marked) · `$0001_B9D5` Gigastone High Endurance 8 · `$0000_0F14` Gigastone Camera Plus
64 (marked) · `$0000_03FB` Gigastone 16 · `$43F6_5DC9` Kingston 8 · `$0000_01F4` Lerdisk
1 · `$3449_0F1E` Lexar PLAY 128 (blue) · `$3354_9024` Lexar red 64 · `$DA00_094B`
Phison/Sony 16 · `$01CD_5CF5` PNY 16 · `$4AC8_5F42` Samsung EVO Select 128 **u1** ·
`$C030_5565` Samsung EVO Select 128 **u2** · `$D276_54A6` Samsung Pro Endurance 128 ·
`$DD1C_1144` SanDisk 64 · `$E05C_352B` SanDisk 128 · `$93E9_C0A1` SanDisk 16 ·
`$5BFE_CCD8` SanDisk MAX ENDURANCE 32 · `$F79E_34F6` SanDisk 128 · `$7E65_0771` SanDisk
Extreme 64 · `$DAAE_E8AD` SanDisk 8 · `$0AA8_1F11` SanDisk 8 · `$0094_0105` Silicon
Power 64 · `$EEBA_D6C0` WD 64

### ✅ FORMATTABLE — 2 twins in the set that owe records

`$0000_01C7` Gigastone 32 GB unmarked twin · `$0001_9B39` Cloudisk 2 GB unmarked twin
*(the latter still needs one human look at its printed label before its record closes)*

### ⚠ FORMATTABLE, BUT IDENTITY NOT YET CAPTURED — 3 units

*** A roster keyed on PSN cannot enumerate a serial nobody has read. *** These are named
rather than numbered, and the rule that keeps *identity precedes permission* intact is:
**capture identity read-only FIRST — tier 1 needs no filesystem — write the PSN into this
table at that moment, and only then does FORMAT permission attach.** That is a closed
grant over a named unit, not an open one.

| Unit | Status |
|---|---|
| **Samsung EVO Select 64 GB** | Newly in catalog per Stephen. No record. **P4-PRE subject** |
| **Samsung EVO Select 32 GB** | Newly in catalog per Stephen. No record. **P4-PRE subject** |
| **SanDisk Extreme 64 GB, 2nd unit `$7DF5_023B`** | PSN known, but **disposition still unresolved** — nothing in the tree says retained or departing. If retained it owes a record and holds this slot; if departing it is a one-shot and leaves the roster |

### 🧬 LOOK-ALIKE UNITS — most of the set IS distinguishable by label

**Stephen, 2026-08-22:** *"maybe two are identical, rest have label differences we can
use... so yes, violet mark on one identical makes them unique. We'll clarify as we run."*

**So this is the existing marking problem, extended — not a new identity crisis.**
*(My first draft of this section said labels were unreliable across the board. Corrected:
the printed label is real information for most of the set and should be used.)*

| Tier | Distinguishes | When |
|---|---|---|
| **Printed label** | Most of the set | Different products — use it |
| **Violet mark** | Members of a look-alike pair | **Marked = catalogued, unmarked = record owed.** Already worked for the 32 GB Gigastone pair; extends to clone pairs unchanged |
| **CID / PSN** | Everything | **The roster check, every seating** |

**The PSN check stays mandatory even when the label is obvious** — not because labels are
worthless, but because **the roster is keyed on PSN, so permission is a PSN question.**
*"Read the serial, is it on the list"* is mechanical and auditable; *"that's the Lexar
red"* is a judgement made with a card already in the socket.

**Which pairs are genuinely identical is OPEN and gets settled as the sweep runs.** Record
it in the run notes when you meet one, and mark one of the pair.

> **Watch for, never yet observed: a duplicate PSN.** Several units here carry low
> sequential serials (`$0000_01C7`, `$0000_01C9`, `$0000_01F4`, `$0000_03FB`), which is
> what naive controller counters look like — so a collision is plausible. Free to catch:
> **reconcile physical cards handled against distinct PSNs captured.** A mismatch means
> PSN has stopped being a unique key for that pair; both then need a second discriminator
> before either is catalogued. Finding, not tidy-up.

**Closing the set (Stephen's proposal, adopted).** The sweep's byproduct is a census of
the drawer. Any physical card whose PSN matched no roster entry is uncatalogued by
definition → identify read-only, mark uniquely in violet, write its record. **No format
permission from this grant** — the roster closed when it was given.

### Not in the set at all — deploy-bound, already captured and leaving

`$0000_0E83`, `$0000_0C0E`, `$0000_0EAF` (Camera Plus) and `$3219_8E9E`, `$3189_9471`
(Lexar red). Fully captured in step 5; they are not catalog members, so the grant does
not reach them and does not need to.

> **Two record-keeping debts this resolution exposed, both container-side:**
> `samsung-gd4qt-128gb.md` **covers two physical units in one file** (`$C030_5565` in
> its `Unique ID`, `$4AC8_5F42` in its designator block), which the one-record-per-unit
> convention forbids — it owes a split to `samsung-gd4qt-128gb-4AC85F42.md`. And the
> **dead Kingston 2 GB is in hand with no record at all**, so nothing in the catalog
> documents why it is excluded. Both are punch-listed.
