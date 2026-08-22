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
| **Source SHA to run** | **`faf1d12`** — `git log --oneline -1 -- src/ diagnostic-tests/` |
| **PROVE IT IN THREE LINES** | driver → **`00a8d45`** · roster `src/regression-tests/` → **`35ca016`** · buildable → **`faf1d12`** |
| **What changed** | Three repairs to things that lied: the wedge probe's rung-3 wait, fsck's pass-4 verdicts, and `run_test.sh`'s error gate. **The driver did NOT move.** |
| **What it invalidated** | *** NOTHING RE-RUNS. *** Driver SHA unchanged → the **535 / 0 certification STANDS on both geometries**. Roster SHA unchanged → no suite re-runs. What moved is one `src/UTILS/` support vehicle and one `diagnostic-tests/` probe — not the subject under test. **P1.4 re-runs, but only because its own instrument was broken, not because the tree moved under it.** |
| **Roster** | **535 / 0**, both geometries, untouched |
| **Resume at** | ▶ **P1.4-R** — re-run the *fixed* wedge probe on `$0000_0E2F`. It is the one Phase 1 step that did not complete, and D1's fix design is blocked on it |

### Container hand-back, session 15 → 16

**Phase 1 is complete except P1.4, and P1.4 failed because its own instrument was
broken.** Three defects you reported are fixed; three observations needed an answer
rather than a fix; one question of Stephen's is planned below. **The driver did not
move**, so nothing you certified is at risk.

**Answering every observation your hand-back raised — all six, including the ones that
turned out to be non-issues.**

1. **P1.4 rung 3 did not run.** *** You were right, and the cause is worse than a
   missed call: it could never have worked. *** `waitms(45_000)` at 350 MHz overflows
   the 32-bit tick product Spin2 computes for it (`WAITX((CLKFREQ/1000) * ms - 1)`;
   350 000 × 45 000 = 15.75 G, past 2³²), so it returned in ~250 ms — which is exactly
   the 250 ms rung 1 takes for a bare init, and that coincidence is what makes your
   timestamp reading airtight. **Your call to withhold the verdict was correct and I
   have carried it: rungs 1 and 2 stand, rung 3 is unmeasured, and D1's design question
   is open.** *** The tree already documented this exact hazard at
   `SD_la_streamer_read.spin2:63`, which loops `waitms(1000)` for this reason — the
   knowledge existed and was not applied. *** Fixed: `quietWait()` slices the window and
   **measures** it with `getms()`, the closing verdict reports the measured figure, and
   if the wait falls short the verdict is withheld in the transcript rather than
   printed. I swept every `waitms()` in `src/` and `diagnostic-tests/`: **this was the
   only overflowing site**; next largest is `waitms(5000)` at 1.75 G ticks, safe.
2. **fsck pass 4 renders verdicts from failed reads.** Confirmed by code reading, all
   three limbs exactly as you described. **Severity, which you correctly left to me:
   USER-AFFECTING** — it meets *both* limbs of the CLAUDE.md gate (writes wrong data in
   normal use; output misdescribes what the code did). **Fixed**, and your steer on
   shape was right — `readOrFail()` FALSE now reaches the verdict, not just the loop. A
   `scanComplete` flag withholds the sync verdict, declares the free count unmeasured
   instead of printing it, and leaves FSInfo untouched. Sectors that *did* compare are
   still reported, since those reads succeeded. Your "minor, same block" asymmetry is
   fixed too: the primary write's return was discarded while only the backup's counted,
   so a primary-only success scored zero repairs.
3. **`run_test.sh` CR-1 / CR-2.** Both confirmed — I reproduced them in the container
   before touching anything. Fixed: `[[ -r ]]` guard, the `|| echo 0` dropped (a zero
   count is not an error), numeric validation, and **"not scanned" is now its own
   outcome in yellow** rather than collapsing into green. One shared pattern variable so
   the counting and display greps cannot drift. Five states verified here. *** The bash
   3.2 half is yours — the container runs bash 5 and structurally cannot check it. ***
4. **The EVO −52 % is an arm-order artifact.** Accepted in full, and it is the most
   consequential thing to come out of Phase 1. Recorded on the punch list, which now
   carries the 2×2, the withdrawal, and the note that **round 16d has probably lost its
   subject**. Your part-3 self-correction is carried as you wrote it: the decay is
   Samsung-specific, Lexar and SanDisk are flat to ±3 %, **so the Lexar +47/+44 stands
   unaffected**. D3 is untouched — Stephen's Phase 6 call, and you were right not to
   recommend a default change.
5. **`initCardOnly()` succeeded on `$0000_0E2F`, contra #3348.** *** You are the second
   bench session to observe this, and the first observation was never dispositioned —
   that is a container failure, not a repeat by you. *** #3348's description was
   falsified in an earlier session, the call was handed to the container, and it landed
   nowhere durable: the ticket is gone from the todo store and was on no list. **It is
   now a punch-list entry** carrying the corrected description (the discriminators are
   *writes* and *multi-block*, not the init path; the order-dependence is the wedge).
   Drop it; it will not come back to you.
6. **Stephen's capacity question.** Planned below as **P4-PRE**, and the answer to
   "whether to run it at all" is *yes, but folded into Phase 4 rather than scheduled
   against it*. Reasoning in that step — the short version is that your perishability
   constraint is what decides the placement.

**Two things you raised that I am NOT treating as faults, so you can stop carrying them:**

- **Shortfall A, pre-classifying.** Your §4 stop call was yours to make and it was
  right. The severity withdrawal was correct protocol, but note what it cost: nothing.
  I assigned the same classification you had. **Keep sending the analysis** — §3 asks
  you to withhold the *verdict*, not the thinking, and your read of pass 4 saved me the
  diagnosis entirely.
- **Shortfall C, the open-ended grant.** That was Stephen's grant shape, not your error,
  and you protected `$0000_0E2F` correctly under the open-finding rule regardless of
  which reading of "2 of 5" was intended. **I am asking Stephen for a closed enumerated
  roster before Phase 4** — see the roster section at the foot of this page.

**What I chose NOT to do, and where each now lives — none of it is "deferred":**

- **The hp=4 write-margin instrument (P1.5)** — still not built, so P1.5 stays skipped.
  Phase 1 is complete without it and it cannot force a second parade (every knob it
  needs already ships). It moves to **Phase 5**, with the dead-card work.
- **The harvester's card-name column** — still not built. **Blocks Phase 4, not Phase 1.**
  Named again here so it does not go quiet a second time.
- **Arm-order counterbalancing** — designed but not yet a run-sheet procedure; it is now
  **rule 5a** in `CATALOG-PROCEDURE.md` and a punch-list entry, and it **gates Phase 4**.
- **A regression test covering fsck's failure paths** — not written. Punch-listed under
  the 1b entry, which your P1.3 run otherwise discharged.

**The one thing I could have got wrong that you can catch:** the wedge probe's fix is
unexercised. If `quietWait()` prints its progress lines but the run still completes in
seconds, or the `quiet wait complete: N ms measured` line reports a figure far from
45 000, **the fix did not work and that is a §4.4 stop** — hand it back rather than
reading anything into the rungs.

### Earlier hand-backs — completed, and deliberately not kept here

Sessions 1 → 2, 2 → 3, and 6 → 7 through 14 → 15 are done and their instructions are spent.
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

**Instrument status, current as of session 15 (2026-08-22).** The driver is certified
on hardware at **535 / 0 on both geometries**, and it has **not moved since** — the
certification stands. `SD_card_identify` is verified end to end, emitter through harvester.

**Both measurement instruments are now re-established on hardware** — P1.1 passed on
2026-08-22 at `4fdb826`, and neither has been edited since. `SD_performance_benchmark`
and `SD_speed_characterize` both emit the CRC-health fields and the harvester renders
them. They are **out** of the state the fourth hard stop names.

**Two instruments ARE in that state and are the exception.** `SD_wedge_recovery_probe`
and `SD_FAT32_fsck` (via `isp_fsck_utility`) were both repaired 2026-08-22 and have
**not run on hardware since**. Neither is a measurement vehicle for a one-shot card, and
**P1.4-R is itself the shake-out for the probe** — its pass condition is a property of
the fix, not of the card. The fsck change is unexercised and is named in the punch list
as owing hardware re-verification; it is **not** on the Phase 1 path.

`run_test.sh` was also repaired. Its clean-run path now works for the first time since
2026-08-21, so **a green banner from it means something it did not mean yesterday.**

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

## ▶ PHASE 1 — pre-parade discovery. NOTHING HERE TOUCHES THE DRIVER

**Five of six steps are done. One step remains, and it is where you start.**

**Why this phase exists.** v1.8.0 is about to take a driver change (busy-recovery, the
`cardWarnings()` split, a new `setHighSpeedNegotiation()` API). A driver change restarts
the certification parade, which is atomic. So everything that *might* add to that change
is discovered **now**, and the parade is paid for once. Nothing in Phase 1 edits source,
so nothing in Phase 1 can cost you a re-certification.

### ✅ Completed in session 15 — status only

*Procedure collapsed per `dual-agent-handoff` §9. Full account in
`SOCKET-SHMOO-RUN-NOTES.md`; the full text of every step is in this file's git history.
**These do not run again.***

| Step | Result | Recorded |
|---|---|---|
| **P1.1** instrument shake-out | ✅ **PASS** — 45/45 + 9/9 rows carry `crc_val` / `crc_retries` / `crc_mismatch`; harvester exit 0, one v1.8.0 banner, 2 tables, 21 rows, `CRC` = `clean`. All four render states proven distinguishable | notes, session 15 |
| **P1.2** EVO identity + both arms | ✅ **PASS, COMPLETE** — unit 1 `$4AC8_5F42`, unit 2 `$C030_5565`; settles `CARD-LABELS.md` L103. Both units carry both arms at 45 rows / 21 file-tier. **Instance variance ~0** (−2.0 % to +6.0 % standard). *** And it retired the −52 %. *** | notes, P1.2 parts 1–3 + "P1.2 COMPLETE" |
| **P1.3** fsck 1b failure path | ✅ **PASS** — all three criteria; 0 successful writes, card unchanged. **Surfaced the pass-4 defect, now fixed** | notes, P1.3 |
| **P1.5** hp=4 write margin | ⏭ **skipped** — instrument still not in the tree. **Moved to Phase 5.** Phase 1 is complete without it | — |
| **P1.6** CSD write-protect | ✅ **PASS** — `PERM_WRITE_PROTECT: 0`, `TMP_WRITE_PROTECT: 0`. **The card is not write-protected; it goes busy.** D1's busy-recovery shape is the right one, and the retired-to-read-only explanation is ruled out | notes, P1.6 |

> **Carried forward because Phase 4 depends on it:** P1.2 found that the EVO's
> *"−52 % high-speed write regression"* is an **arm-order artifact** — rest state, not
> the clock. That is now rule **5a** in `CATALOG-PROCEDURE.md` and it changes how Phase 4
> must be run. See **P4-PRE** below.

### ▶ P1.4-R — re-run the FIXED wedge probe on `$0000_0E2F` — START HERE

**Your §4.4 stop was correct and the instrument was broken.** `waitms(45_000)` at
350 MHz overflows the tick product Spin2 computes for it, so rung 3's quiet wait
returned in ~250 ms and its verdict rested on nothing. Fixed at `faf1d12`: the wait is
sliced into 1 s pieces and **measured** with `getms()`.

> **⚠ THE CARD IS THE INSTRUMENT HERE, AND IT IS THE ONLY ONE.** `$0000_0E2F` is an
> open-finding card, out of every write grant. This step provokes a write that **cannot
> land** — that is why it is safe — but Physical Layer §7.2.4 warns CMD0 mid-programming
> *"may destroy the data formats on the card."* P1.3 already harvested what it needed, so
> that ordering debt is discharged. **Do not format or repair this card.**

**Shake out on a retained card first** — a healthy card reports `NO WEDGE` and exits
before the ladder. `$5BFE_CCD8` did this correctly in session 15.

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_wedge_recovery_probe.spin2 -t 300
```

**What is new, and what you are checking.** Rung 3 now prints a progress line every 5 s
while the bus is idle, then:

```
  quiet wait complete: 45000 ms measured (asked 45000 ms)
```

**PASS** = that line reports a figure at or near 45 000, and the run takes **~55 s**
rather than ~10 s.
**STOP (§4.4)** = the run completes in seconds, or the measured figure is far below the
asked figure. The fix did not work; hand it back and read nothing into the rungs. The
probe will say so itself — it withholds its own verdict in that case.

**Then the actual question, which is still open.** Rungs 1 and 2 established that the
wedge survives CMD0-visible init plus six retries at 1 s spacing — no recovery within
~7 s of patience. **Whether it recovers given 45 s of real quiet is unmeasured.**
Recovered → build D1's recovery to the cheapest rung that worked. Not recovered → the
recovery has a floor set by the silicon, and the honest fix becomes *detect, report a
distinct error, tell the caller the volume may be inconsistent*. **Hand back which, and
at which rung.** D1 is decided (fix it); its *shape* is what this settles.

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
- [~] **PHASE 1 — five of six done (2026-08-22).** P1.1 ✅ · P1.2 ✅ *(and it retired the −52 %)* · P1.3 ✅ *(and it surfaced the fsck pass-4 defect)* · P1.6 ✅ *(both WP bits clear — the card goes busy, it does not refuse)* · P1.5 ⏭ moved to Phase 5
- [ ] ▶ **P1.4-R** — re-run the **fixed** wedge probe on `$0000_0E2F`. The one Phase 1 step that did not complete; **D1's fix shape is blocked on it**
- [ ] **P4-PRE** — Stephen's capacity question, folded into the EVO 64 GB / 32 GB units' Phase 4 passes. Rested-first, `-D REPEAT_5`, identity before anything
- [ ] **PHASE 2** *(container)* — D1 busy-recovery + D2 `cardWarnings()`/`cardCapabilities()` split + `setHighSpeedNegotiation()` + two error-contract fixes + anything Phase 1 found. **One** driver change, then the bundle freezes
- [ ] **PHASE 3** — **ONE parade**, both geometries. Expected total moves off 535, since Phase 2 adds coverage. Plus busy-recovery verified against `$0000_0E2F`
- [ ] **PHASE 4** — catalog tables harvested, single driver-version banner 🔴 **RELEASE GATE**. **Arm order counterbalanced** (rule 5a) and the harvester's card-name column built first
- [ ] **PHASE 5** — `$0000_0E2F` read-only characterization; its card record written from what that produces
- [ ] **PHASE 6** *(Stephen)* — the high-speed default decision
- [ ] Card records for the two uncatalogued retained Gigastones (`$0000_0E2F`, `$0000_01C7`), plus `$0001_9B39` — that last one needs **one human look at its printed label**
- [ ] Card records for the **Samsung EVO Select 64 GB and 32 GB** units — newly in scope via P4-PRE, neither catalogued today
- [ ] Hardware re-verification of the **fsck pass-4 fix** — testable on an ordinary roster card with `setTestFailSector()`; punch-listed, not on the Phase 1 path

**Then and only then** the v1.8.0 release gate is satisfied.

---

## Roster — the step-6 / Phase 4 write-permission grant

**Set by Stephen 2026-08-22 as a rule rather than a list:** *the current catalog set,
less cards owned by customers and less cards known to be dead.* Resolved against the
26 catalog entries, that is **26 cards** — the 24 surviving entries plus two retained
twins that owe records.

**OUT, and why:** `sandisk-su01g-1gb` `$006C_D5B2` (customer's card, Italy —
`not-in-possession`) · `samsung-00000-8gb` `$D9FB_539C` (`not-located`) ·
Kingston-labelled **2 GB** (dead in round 10a; no card record, so never in the set) ·
**`$0000_0E2F`** (held for evaluation — and it is an open finding, so it drops out of
every grant by the overlay's own rule).

**IN, with a note:** `kingston-sd8gb-8gb` `$43F6_5DC9` is the **working 8 GB** unit, not
the dead 2 GB — `CARD-LABELS.md` is explicit about the distinction. Stephen expects it is
in catalog stock but it **needs locating and testing**. Also newly in: `$0000_01C7`
(Gigastone 32 GB twin) and `$0001_9B39` (Cloudisk 2 GB twin), both owing full records.

**⚠ Still open, and it needs Stephen:** the disposition of **`$7DF5_023B`**, the second
SanDisk Extreme. Nothing in the tree says whether it is retained or departing. If it is
staying it needs a record and a roster slot. The three Camera Plus deploy units
(`$0000_0E83`, `$0000_0C0E`, `$0000_0EAF`) and two Lexar reds (`$3219_8E9E`, `$3189_9471`)
are recorded as deploy-bound and fully captured, so they are treated as leaving.

*** THE GRANT IS NOT LIVE YET. *** It is recorded here so Phase 4 does not have to
re-derive it. **P1.4-R needs no write permission at all** — it provokes a write that
cannot land on a card that is already out of every grant.

### ⚠ Owed by Stephen before Phase 4 — ONE enumerated, closed roster

**The session-15 grant was open-ended** — *"cards for this session are writeable EXCEPT
for Gigastone 64GB unmarked (2 of 5 in our group)"* — and it **expired with that
session**. The overlay names exactly that shape as the failure mode that *"silently
stretches to cover the one subject nobody meant to include"*, and it bit in a small way:
**the bench never resolved which two units "2 of 5" names**, and proceeded on the
open-finding rule instead. No harm followed, because that rule protected `$0000_0E2F`
under either reading — but it protected it by luck of overlap, not by the grant.

**What Phase 4 needs from Stephen, before a card is seated:** one enumerated list of
PSNs that may be written and formatted, fixed at the moment it is given. Not a rule to
be resolved at the bench — *identity precedes permission*, and the check has to be
mechanical: read the PSN, is it on the list? The rule-shaped grant above ("the current
catalog set, less customers' and less dead") is the right *intent*; it needs to be
resolved into serials once, by him, rather than re-derived per card at the socket.

**Two additions to resolve while he is at it:** the disposition of **`$7DF5_023B`** (the
second SanDisk Extreme — nothing in the tree says retained or departing), and the
**Samsung EVO Select 64 GB and 32 GB** units that P4-PRE brings newly into scope.
