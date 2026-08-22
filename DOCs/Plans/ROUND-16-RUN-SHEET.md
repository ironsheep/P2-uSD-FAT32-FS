# Round 16 — Bench Run Sheet

**One ordered pass. Read this; the campaign record is
[SOCKET-SHMOO-RUN-BRIEF.md](SOCKET-SHMOO-RUN-BRIEF.md) and you only need it for
background on a step.**

**Goal:** certify v1.8.0 and produce a catalog measured on the driver that ships.
**Gate:** nothing ships until the catalog sweep (Phase 4) has run on the shipping driver.

**Re-planned 2026-08-22.** The campaign now runs as phases, and **Phase 1 is live** —
pre-parade discovery, none of which touches the driver. Step 6 became Phase 4 and does
not run next. Steps 2, 3 and 5 below are closed or deferred and are kept for status only.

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
| **Source SHA to run** | **`4fdb826`** — `git log --oneline -1 -- src/ diagnostic-tests/` |
| **PROVE IT IN THREE LINES** | driver → **`00a8d45`** · roster `src/regression-tests/` → **`35ca016`** · buildable → **`4fdb826`** |
| **What changed** | Two instruments gained CRC-health reporting; one new probe was added. **The driver did NOT move.** |
| **What it invalidated** | *** NOTHING RE-RUNS. *** The driver SHA is unchanged, so the **535 / 0 certification STANDS on both geometries**. The roster SHA is unchanged, so no suite re-runs either. Everything that moved is a measurement vehicle under `src/UTILS/` and `diagnostic-tests/` — not the subject under test |
| **Roster** | **535 / 0**, both geometries, untouched |
| **Resume at** | ▶ **PHASE 1, step P1.1** — the instrument shake-out. The campaign was re-planned 2026-08-22; the old "step 6 next" is superseded |

### Container hand-back, session 14 → 15

**The campaign was re-planned with Stephen on 2026-08-22, and the order changed.
Step 6 is no longer next.** Six decisions were taken; the ones that reach the bench
are below. The full reasoning lives in the todo-mcp context keys
`plan_v180_release_gate` and `plan_hs_default_and_predictor`, not on this page.

**Why the order changed — and it is the whole point of Phase 1.** D1 (busy-recovery)
and D2 (`cardWarnings()` split) are driver changes, a new API `setHighSpeedNegotiation()`
joins them, and the fsck analysis **may** become one. A driver change restarts the
certification parade. So *every* driver-affecting discovery happens **before** the
parade, and there is exactly one parade. Phase 1 is that discovery, and **nothing in
it touches the driver** — which is why it cannot cost you a re-certification.

**Answering the observations your last hand-back raised:**

1. **"`SD_performance_benchmark` re-shake at `0bf1d47` still owed."** Still owed, and
   it is now step **P1.1** — but the instrument moved again since, so the shake-out is
   against `4fdb826`, not `0bf1d47`. Both instruments gained CRC-health fields.
2. **"`SD_speed_characterize` has never run since its 2026-08-19 rewrite."** Unchanged
   and still true; it too has been edited again. Same step P1.1 covers both.
3. **"1b's verified-WRITE-FAILURE path remains unexercised."** *** Answered, and it
   turns out to need no new tool. *** `$0000_0E2F` carries outstanding repairs AND
   cannot write, so running the **fixed** fsck against it exercises the failure path
   directly — and non-destructively, because the repair write physically cannot land.
   That is step **P1.3**. The fix landed 2026-08-21 *after* the two fsck runs that
   found it, so the fixed fsck has never met this card.
4. **"`$0001_9B39` needs one human look at its printed label."** Still owed, still
   Stephen's, unchanged. Not a bench step.

**What I chose NOT to do, and where it now lives:**

- **The harvester's card-name column** — not built. The harvested tables carry silicon
  key and card ID but no human-readable name, which the published catalog needs. It is
  a Phase 0 container item and does **not** block Phase 1; it blocks Phase 4. Named
  here so it is not invisible.
- **The hp=4 write-margin map instrument** — not built. Wanted for Phase 1 and it is
  the one Phase 1 item with no tool. *** Every knob it needs already ships in v1.8.0
  (`debugSetAlignDelayOffset`, `debugSetOverspeedAllowed`, `debugSetAlignFloorRuleEnabled`),
  so it is instrument-only and cannot force a second parade. *** It is being built now;
  if it lands before you reach P1.5 it will be in the tree, and if it does not, P1.5 is
  skipped and Phase 1 is still complete without it.
- **A CRC counter self-test** — deliberately NOT built, because it already exists.
  `SD_RT_crc_validation_tests.spin2` does injection-and-assert on both counters and is
  in the certified 535. What P1.1 validates is the new *instrument* plumbing, not the
  driver's counters.

**The one thing I could get wrong that you can catch:** P1.1 is the first hardware run
of two edited instruments. If the new `crc_val` / `crc_retries` / `crc_mismatch` fields
do not appear, or `harvest_catalog.sh` refuses a field, **that is the fourth hard stop
and it fires before any card that matters is seated.**


### Earlier hand-backs — completed, and deliberately not kept here

Sessions 1 → 2, 2 → 3, and 6 → 7 through 12 → 13 are done and their instructions are spent.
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

**Both measurement instruments were edited on 2026-08-22** and gained CRC-health
reporting. `SD_speed_characterize` additionally still has **never** run on hardware since
its 2026-08-19 rewrite.

So both are in the state the fourth hard stop names — *edited since they last ran on
hardware*. **P1.1 re-establishes them on a retained card, and it is the first step of
Phase 1 for exactly that reason.** No one-shot unit is seated anywhere in Phase 1.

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

## Step 2 — 16d: the speed-policy cell — ⏸ DEFERRED, DO NOT RUN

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
asymmetric policy depends on how many cards actually lose writes in high-speed mode,
and today that is n=1 per card on three cards — with one of the three already
withdrawn on re-measurement. Phase 4 runs both arms on every working card at no extra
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
5. **The card-state confound is void** — unit 4's A/B: 0.0 % on both 32 KB figures,
   ≤ 1.1 % on reads across a format. **No card-state caveat is owed in the published table.**

> **⚠ The ~35 % write-attribution rule was RETIRED as a fleet rule on 2026-08-21.** It was
> one family's own noise floor, and applied to the Lexar it would have dismissed a real
> +43.4 % effect. **Judge every delta against that card's own measured floor.** Now rule 4a
> in `DOCs/cards/CATALOG-PROCEDURE.md`.

---

## ▶ PHASE 1 — pre-parade discovery. NOTHING HERE TOUCHES THE DRIVER

**This is the live section. Start at P1.1 and work down.**

**Why this exists and why it is first.** v1.8.0 is about to take a driver change
(busy-recovery, the `cardWarnings()` split, a new `setHighSpeedNegotiation()` API).
A driver change restarts the certification parade, which is atomic. So everything that
*might* add to that driver change is discovered **now**, before the parade, and the
parade is paid for once. Nothing in Phase 1 edits source, so nothing in Phase 1 can
cost you a re-certification.

**Card handling for this phase.** Steps P1.1, P1.2, P1.5 and P1.6 use retained cards
and are ordinary work. **P1.3 and P1.4 both use `$0000_0E2F`, and their order is
load-bearing — see the warning above P1.4.**

### P1.1 — Shake out both instruments at `4fdb826` — ▶ START HERE

*The fourth hard stop, discharged: both instruments have been edited since they last
ran on hardware, and one of them has never run since its 2026-08-19 rewrite.*

Use a **retained** card. The SanDisk MAX ENDURANCE `$5BFE_CCD8` is the established
shake-out vehicle.

```bash
cd tools
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D REPEAT_3 -t 300
./run_test.sh ../diagnostic-tests/SD_speed_characterize.spin2 -t 300
./harvest_catalog.sh logs/SD_performance_benchmark_<stamp>.log logs/SD_speed_characterize_<stamp>.log
```

**What is new, and what you are checking.** Both instruments now report the driver's
CRC counters as a per-measurement delta. Every `CATALOG-ROW` should carry three new
fields:

```
crc_val=1 crc_retries=0 crc_mismatch=0
```

and the harvested tables should show a new **`CRC`** column reading `clean`.

**PASS** = the fields appear, the harvester exits 0, refuses nothing, and prints one
driver-version banner.
**STOP (§4.4 — instrument contradicting its documented behaviour)** = a field missing,
the harvester refusing a field, or the `CRC` column reading `--` (which means the
fields never arrived).

*Why the counters are worth a step of their own:* a high-speed write regression that is
byte-correct is the signature of retry-driven recovery, and the driver has counted read
retries all along while no instrument reported them. Without this, a sweep can measure a
card losing half its write throughput and discard the one number that says whether the
cause was our timing margin or the card.

**Four render states, so you can tell a real reading from an absent one:** `--` = the
log predates these emitters; `n/a` = the card is `CW_NO_DATA_CRC` and validation was
skipped entirely, so zero would be *by construction* rather than by health (both
counterfeits will read this); a count; and a **bolded** count when mismatches occurred.

### P1.2 — Resolve the Samsung EVO identity — cheap, and it may decide a shipped default

*** We own TWO physical Samsung EVO Select units *** — `samsung-gd4qt-128gb.md` line 15
says so explicitly. The catalog summary row names PSN `C0305565`; the card record's
designator line names `4AC85F42`.

**Why this is worth bench time.** The EVO's **−52 % high-speed write** is the *entire*
evidence base for keeping high speed opt-in. It is n=1, on a two-unit product, with no
unit attribution. If that measurement belongs to a card we cannot name, the case for
opt-in is thinner than the project has been treating it.

```bash
cd tools
./run_test.sh ../src/UTILS/SD_card_identify.spin2          # unit 1
./run_test.sh ../src/UTILS/SD_card_identify.spin2          # unit 2
```

Record both PSNs. **Read-only; no write permission needed.** Both are retained.

If the two arms are cheap to add while the cards are in hand, a `-D REPEAT_3` benchmark
on each — standard arm only — gives the −52 % a variance floor for the first time. That
is the second half of the question and it is worth the extra four minutes.

### P1.3 — fsck's verified-write FAILURE path, on `$0000_0E2F` — ✅ no new tool needed

*** RUN THIS BEFORE P1.4. THE ORDER IS THE PROTECTION. ***

`doRepairWrite()` now checks the write status, reports failure, counts an error and
returns false. Only the **no-repair** path has ever run on hardware, because roster cards
audit clean. `$0000_0E2F` carries **outstanding repairs** *and* **cannot write** — so the
fixed fsck meets its failure path naturally, with no injection hooks at all.

**It is non-destructive precisely because the repair write cannot land.** The card came
through two fsck runs on 2026-08-21 undamaged with both repairs still outstanding. The
1b fix landed *after* those runs, so the fixed fsck has never met this card.

```bash
cd tools
./run_test.sh ../src/UTILS/SD_FAT32_fsck.spin2 -t 300
```

**Confirm all three, and they are the whole test:**

- the line `ERROR: repair write to sector N FAILED` appears
- `Errors:` is **non-zero**, so the run does **not** reach `STATUS: CLEAN`
- the failed repair is **NOT** counted in `Repairs:`

Expect the card to wedge partway — that is its nature and is not a stop here. Capture
the transcript either way.

### P1.4 — Can a wedged card be recovered on the bus? — the D1 design question

> **⚠ RUN P1.3 FIRST. THIS STEP MAY DESTROY WHAT P1.3 MEASURES.**
> Physical Layer §7.2.4 warns that CMD0 mid-programming *"may destroy the data formats
> on the card."* `$0000_0E2F`'s outstanding repairs are the evidence for P1.3 and cannot
> be recreated. Harvest them first.

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_wedge_recovery_probe.spin2 -t 300
```

**Shake it out on a retained card first** — a healthy card reports `NO WEDGE` and exits
before the ladder, which exercises the identity, liveness and provoke stages without
risking anything. Then point it at `$0000_0E2F`.

**What it settles.** D1 is decided (fix it), but the fix's *shape* is not. The spec names
CMD0 — not CMD12, which a busy reselected card rejects along with every other command —
but **the driver already sends CMD0 five times during init, after clocking ~2 s while
MISO is held low, and the specimen survived that.** So a naive "add CMD0 to the recovery
path" fix would probably not have worked, and nothing would have told us until it shipped.
That conclusion is inference: the run that failed had `DEBUG_MASK = 0`. This probe turns
`CH_INIT`, `CH_STATUS` and `CH_RECOVER` on so the CMD0 responses are finally visible, then
climbs three rungs of increasing patience, ending with a **45 s quiet wait** chosen past
the SDSC write timeout so *"it is still programming"* runs out of room rather than staying
open.

**Either outcome is a result.** Recovered → build the driver's recovery to the cheapest
rung that worked. Not recovered → the recovery has a floor set by the silicon, and the
honest fix becomes *detect, report a distinct error, tell the caller the volume may be
inconsistent*. Hand back which, and at which rung.

### P1.5 — hp=4 write-margin map — ⏸ ONLY IF THE INSTRUMENT IS IN THE TREE

**Skip this step if `diagnostic-tests/SD_hp4_write_margin.spin2` does not exist.** It is
being built container-side and may not land before you reach here. Phase 1 is complete
without it.

The last uncharted cell in the timing map: **writes at hp=4 inside verified high-speed
mode.** Round 12d mapped that cell for *reads* (`[-3..+4]` centre 0, which is why offset 0
ships there under the floor rule). Writes there have never been mapped, and offset 0 is
what ships into it.

### P1.6 — `$0000_0E2F` CSD write-protect read — read-only, two minutes

*Ordering note: Stephen placed the dead-card reads after the catalog. This one is pulled
forward because it changes how the D1 fix is designed — if `PERM_WRITE_PROTECT` is set,
the card is not "going busy", it is refusing writes, and a recovery built for a busy
timeout is the wrong shape.*

```bash
cd tools
./run_test.sh ../src/UTILS/SD_card_characterize.spin2 -t 300
```

`SD_card_characterize` uses `initCardOnly()` only — no mount, no writes — and already
decodes `PERM_WRITE_PROTECT` and `TMP_WRITE_PROTECT`. Report both bits.

If `PERM_WRITE_PROTECT` is set the whole card is explained in one line: the controller
has retired it to read-only, which is what a worn card does when its spare block pool is
exhausted. That is an end-of-life state, not a defect — and it would also mean a format
cannot recover it.

---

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

Two arms produce the release numbers for *whichever* policy is eventually chosen —
step 3 is deferred, and two arms are precisely what lets this sweep run without it —
answer the policy question across the whole fleet rather than three cards, and
satisfy the same-instrument comparator rule. One long afternoon instead of two.

**This sweep is also the input to the deferred step 3 decision.** It measures both
arms on every working card, which is what says whether the high-speed write
regression is a fleet property or a single controller family's quirk. Capture both
arms on every card even where the standard arm looks uninteresting.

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

- [x] **Step 5 — COMPLETE 2026-08-21.** Eleven physical units, every one identified before any write, every perishable unit captured completely before it left the socket. 5.1 / 5.2 / 5.2r / 5.2b / 5.3d ✅, **5.3** 5 Camera Plus ✅ (4 measurable, 1 write-failed), **5.3ab** card-state A/B ✅ (n=2, **confound void**), **5.4** 3 Lexar reds ✅ both arms each, **5.5** 2 SanDisk Extremes ✅ both arms each. Five findings; full account in the run notes
- [ ] ▶ **PHASE 1** — pre-parade discovery, six steps, **no driver change**. P1.1 instrument shake-out · P1.2 EVO identity · P1.3 fsck 1b failure path · P1.4 wedge recovery ladder · P1.5 hp=4 map *(only if the instrument lands)* · P1.6 CSD write-protect
- [ ] **PHASE 2** *(container)* — D1 busy-recovery + D2 `cardWarnings()`/`cardCapabilities()` split + `setHighSpeedNegotiation()` + two error-contract fixes + anything Phase 1 found. **One** driver change, then the bundle freezes
- [ ] **PHASE 3** — **ONE parade**, both geometries. Expected total moves off 535, since Phase 2 adds coverage. Plus busy-recovery verified against `$0000_0E2F`
- [ ] **PHASE 4** — catalog tables harvested, single driver-version banner 🔴 **RELEASE GATE**
- [ ] **PHASE 5** — `$0000_0E2F` read-only characterization; its card record written from what that produces
- [ ] **PHASE 6** *(Stephen)* — the high-speed default decision
- [ ] Card records for the two uncatalogued retained Gigastones (`$0000_0E2F`, `$0000_01C7`), plus `$0001_9B39` — that last one needs **one human look at its printed label**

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
re-derive it. Phase 1 needs no write permission beyond the retained shake-out card and
`$0000_0E2F`, whose two steps are read-mostly and ordered to protect their own evidence.
