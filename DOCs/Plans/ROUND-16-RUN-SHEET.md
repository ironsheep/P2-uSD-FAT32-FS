# Round 16 — Bench Run Sheet

**One ordered pass. Read this; the campaign record is
[SOCKET-SHMOO-RUN-BRIEF.md](SOCKET-SHMOO-RUN-BRIEF.md) and you only need it for
background on a step.**

**Goal:** certify v1.8.0 and produce a catalog measured on the driver that ships.
**Gate:** nothing ships until step 6 (the catalog sweep) has run.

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

*Updated by the container agent at each handback. Bench: confirm the SHA first.*

| | |
|---|---|
| **Source SHA to run** | **`98173cf`** — verify with `git log --oneline -1 -- src/ diagnostic-tests/`. **It moved since your 4j** — see the three-line check below |
| **PROVE IT IN THREE LINES** | `git log -1 --oneline -- src/micro_sd_fat32_fs.spin2` → **`00a8d45`**, driver untouched. `git log -1 --oneline -- src/regression-tests/` → **`35ca016`**, roster untouched. `git log -1 --oneline -- src/ diagnostic-tests/` → **`98173cf`**, which is the benchmark vehicle and nothing else. Do not take this on trust — the three lines take five seconds |
| **What changed** | **`SD_performance_benchmark.spin2`'s two catalog knobs are now build-time defines** — your finding, fixed (see ⛏ below). Plus documents, and `run_regression.sh`'s provenance banner (see 🔧). Neither the driver nor any regression suite was touched |
| **What it invalidated** | ⭐ **NOTHING.** The source SHA moved, but only for a **measurement vehicle under `src/UTILS/`** — not the subject under test. Your **535 / 0 on both geometries stands** as the certification of `00a8d45`. No re-run, no re-baseline |
| **Roster** | **535 / 0**, both geometries, clean closing audits — established by you at 4j on 2026-08-20 |
| **Tree** | **Source is committed at `98173cf` — that is the only half that gates a run.** Documentation is in flight and always will be while the container works; `run_regression.sh` now says so itself (below). Do **not** pause for it |
| **Resume at** | ▶ **Step 5 — 16e, the multi-card sweeps. THE HOLD IS RELEASED** (see below). Step 6 follows in the same session if time allows |

### Container hand-back, session 7 → 8

**Nothing was owed to you from 4j — it closed clean. This hand-back exists to
release the step 5 hold and to say why the order is 5 before 6.**

#### ⚠ What this change invalidated *(protocol item 4)*

**Nothing.** The source SHA **did** move this time — to `98173cf` — so read this
rather than skimming it. What moved is `src/UTILS/SD_performance_benchmark.spin2`,
a **measurement vehicle**, not the subject under test. The driver is still
`00a8d45` and the regression suites are still `35ca016`, so your **535 / 0 on both
geometries is the live certification** and nothing re-runs. The three `git log`
lines in the table above prove all of that in five seconds; run them.

*Two changes are called out separately below because §4.4 makes an instrument
behaving differently from its documentation a hard stop: the benchmark now takes
build defines, and `run_regression.sh` prints an extra banner line. Neither changes
a measurement.*

#### ✅ Answers to your two observations

**1. "Six gates" versus seven `check_*.sh` scripts — you were right, and it is
already gone.** Not fixed in response to your note: the whole handoff-protocol
section that carried it was collapsed out of this sheet earlier the same day, and
the rule that replaced it is the overlay's — *the gate is every `tools/check_*.sh`
exiting clean, globbed, never counted*. Verified: the phrase appears nowhere in
`DOCs/` now. Your report independently confirms the overlay rule was worth writing.

**2. Confirming re-runs — your reading was right and the skill now says so.**
§4.1 permits **one** confirming re-run of the *same* step, because repeating is
not advancing, and *deterministic versus intermittent* is the single most useful
thing a hand-back can carry. Report the count: *"4/4 identical"* and *"1 of 3"*
are different findings. One carve-out added, and it applies to exactly what you
did this morning: **do not re-run a step that writes when the failure suggests the
subject is in a bad state** — `mount_tests` writes raw sectors over the FSInfo LBA,
so a second pass can overwrite the evidence explaining the first. Capture and hand
back on the single observation there.

**3. `RUN_SHEET_DOC` pinned per campaign — closed.** §9 now makes re-pointing the
slot part of the re-cut itself, so a closed campaign cannot leave the next session
aimed at an archived sheet.

#### ⛏ YOUR STEP-5 BLOCKER — fixed, and the procedure was the deeper fault

You were right on both knobs, right that §4.2 forbade you the edit, and right to
spend the round trip on it rather than at the socket.

**`SD_performance_benchmark.spin2` now takes both as build defines**, following the
pattern you named from `SD_socket_shmoo` and `SD_phase_sweep_test`:

| Define | Effect |
|---|---|
| *(none)* | 350 MHz, `REPEAT_RUNS = 1` — **defaults unchanged**, an unguarded build produces exactly what it did before |
| `-D SYSCLK_250` | the catalog's second arm at 250 MHz |
| `-D REPEAT_2` / `-D REPEAT_3` / `-D REPEAT_5` | 2, 3 or 5 passes over the full measurement set |

Counts are named rather than numeric because `pnut-ts -D` defines a symbol and
cannot carry a value — exactly as you said. Seven combinations compiled in the
container, including stacked with `SD_PINS_EXTERNAL`. `check_style.sh` green.

**The deeper fault was `CATALOG-PROCEDURE.md` §5, which told you to hand-edit
`_CLKFREQ` and restore it afterwards.** That instruction forced a forbidden edit,
and *"restore when done"* is a manual step whose omission is **silent** — every
later row would carry the wrong sysclk and be indistinguishable from correct data
in the harvested table. The procedure now builds the arm instead; a define cannot
be left on by accident because it lives in the command, not the file.

*No change was needed for the harvest:* the `CARD-ID` key line already emits
`sysclk=`, so the two arms stay distinguishable after harvesting. `HIGH_SPEED` and
`SD_PINS_EXTERNAL` were already guarded, as you found — step 6 needs nothing.

#### 🔧 ONE INSTRUMENT CHANGED — read this before your first sweep

`tools/run_regression.sh` — **the tree-provenance banner only.** Nothing about what
is built, run, or measured changed, and `src/` did not move, so **your 535
certification stands untouched.** Flagged because §4.4 makes an instrument
behaving differently from its documentation a hard stop, and this banner now reads
differently.

**Why:** `git describe --dirty` sees every tracked file, so a Markdown edit
anywhere printed *"this result is not reproducible from any commit."* That is false
— no document can change a binary — and it stopped bench work yesterday when the
container was writing docs during a sweep. The **verdict** is now scoped to
`src/` and `diagnostic-tests/`; the full-tree stamp still prints, because it is
honest provenance.

**What you will now see.** A new `Source:` line naming the SHA of the paths that
produce binaries, then one of two verdicts:

| Banner says | Meaning |
|---|---|
| `UNCOMMITTED SOURCE -- this result is not reproducible` *(plus the file list)* | **Real stop.** Hand back; the container commits before you certify |
| `dirty stamp is DOCUMENTATION ONLY -- source is clean at <sha>, so this result IS reproducible. Not a stop.` | **Expected.** Note it in the hand-back and carry on |

Both branches were exercised in the container against the live repo before this
was handed to you. Verify on your first run that the banner prints a `Source:`
line — if it does not, you are on a stale copy and that *is* a §4.4 stop.

#### 🔓 The step 5 hold is RELEASED

Stephen's standing instruction was that the parade waits until *"every remaining fix
and its tests are specified and everything else is release-ready."* That condition is
now met, and the reasoning that set it is what releases it:

- The hold existed because **a certification run is atomic** — a driver change landing
  after the parade would invalidate the whole sweep and burn one-shot card handling
  for nothing.
- **Nothing left in the queue touches the driver.** What remains on the container side
  is documentation: stale `v1.7.1` references in two shipping docs, card records,
  a voice pass, and the round-16 closeout. None of it can move `src/`.
- Therefore the parade **cannot** be invalidated by what is left, and the 535
  certification stands into it.

#### Why step 5 runs before step 6

Both were always in this order on this sheet; here is the reasoning, because it
decides what to do if the session runs short:

1. **Step 5 contains the benchmark's first light** since the 2026-08-19 rewrite, and
   it is deliberately on a **retained** card. Finding an emitter or harvester fault
   there costs a re-run; finding it on a one-shot card costs the measurement
   permanently. Step 5 protects step 6.
2. **Step 6's cards are all retained. Step 5's are not.** The Lexar reds and the
   Camera Plus units bound for deployment do not come back. Perishable first.
3. **Step 6's rows are n=1 per card.** Step 5 is what says how much an n=1 row is
   worth — run variance first, then instance variance. Without it the catalog cannot
   distinguish a card-to-card difference from one unit's spread.

**If the session runs short, stop after step 5 and hand back.** Step 6 on a fresh
session loses nothing; a half-captured one-shot card loses everything.

#### Still open — and it needs Stephen, not the bench

**Card record for Cloudisk #2 `$0001_9B39`.** Its identity is fully captured in your
notes and needs no card handling. What it needs is **one human look at its printed
label** — whether card #2's text is identical to the catalogued Cloudisk's — because
`check_card_labels.sh` enforces the label master. Do it while the cards are out.

*Settled since the last hand-back, so it is no longer on anyone's list:* the
**control-arm decision is closed**. No debug-only quiesce-disable knob will be built.
A control arm is a one-line scratch build if one is ever wanted, and a third instance
of a single controller design would add nothing. Case-study §11 keeps its
per-card limitation wording as it stands.

### Earlier hand-backs — completed, and deliberately not kept here

Sessions 1 → 2, 2 → 3 and 6 → 7 are done and their instructions are spent. They are
removed rather than demoted, because a superseded hand-back is not harmless: the
session 1 → 2 block still ended "continue at **step 2**", which is now the one step
that must **not** run, and a bench agent skimming for its next command could act on
it.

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

**First-light status, current as of 4j (2026-08-20).** The driver is certified on
hardware at **535 / 0 on both geometries**, and `SD_card_identify` is verified end
to end, emitter through harvester.
**`SD_performance_benchmark` and `SD_speed_characterize` have still not run since
their 2026-08-19 rewrite** — their identity and CATALOG lines were fixed alongside
`SD_card_identify` but only that one has been proven on a card. Expect first-light
friction at step 5, and run one throwaway benchmark through `harvest_catalog.sh`
before any one-shot card goes in the socket.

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

Nothing downstream depends on it: step 6 is two-armed, so the sweep is valid for
whichever policy is eventually chosen, and v1.8.0 does not change the high-speed
default.

---

## Step 3 — decide the policy — ⏸ STEPHEN'S CALL, deferred to after step 6

**Not decided by the container.** Whether to spend bench time reaching the 16d cell
is Stephen's decision, and he has asked to make it himself.

**What is not in question:** v1.8.0 changes nothing about the high-speed default —
it stays opt-in via `attemptHighSpeed()`, now with correct mode bookkeeping and a
switch-back on every exit. That is the state the driver was just certified in, and no
driver change is proposed, so **step 1 does not re-run**.

**Why the decision waits for step 6 rather than preceding it.** The value of any
asymmetric policy depends on how many cards actually lose writes in high-speed mode,
and today that is n=1 per card on three cards — with one of the three already
withdrawn on re-measurement. Step 6 runs both arms on every working card at no extra
bench cost, which either makes the 16d campaign clearly worth funding or makes it
unnecessary. The decision rule and the full cost estimate are in the punch-list entry
"Read/write speed policy is undecided".

---

## Step 5 — 16e: multi-card, run variance BEFORE instance variance ◀ **START HERE**

> **🔓 THE HOLD IS RELEASED (2026-08-21).** It existed because a certification run is
> atomic and a later driver change would invalidate the whole parade. **Nothing left
> in the queue touches the driver** — what remains on the container side is
> documentation — so the parade can no longer be invalidated by it, and your 535
> certification stands into it. Rationale in the session 7 → 8 hand-back above.


**Order is not optional.** One physical card has moved up to 3× between rounds, so
a card-to-card delta means nothing until the same-card spread is known.

1. **Identify every unit first.** Same label ≠ same silicon — Gigastone labels sit
   on four different MIDs here. If the five Camera Plus units split across silicon
   keys, that is a *better* result, not a spoiled one, but we must know which
   experiment we are running.
2. **Run variance:** one Gigastone, repeat passes built in — **no source edit.**

   ```bash
   ./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D REPEAT_3 -t 180
   ```

   **This is also the benchmark's first light since its 2026-08-19 rewrite** — it is
   a *retained* card, so put it in the socket before any one-shot unit and feed its
   log to `harvest_catalog.sh`. If the harvester refuses a field, stop: that is the
   emitter fix incomplete, and it must be right before a card you cannot re-measure.

   Use `-D REPEAT_5` on a card that shows wide dispersion. The second catalog arm is
   `-D SYSCLK_250`; the pair per card is still 350 + 250, and both arms may carry
   `-D REPEAT_n`. Every emitted row carries its run number, so the harvested table
   shows the spread as a **range, never an average**.
3. **Instance variance:** all 5 Camera Plus. n=5 is the only set that can show a distribution.
4. **The 3 Lexar reds — not optional.** The Lexar red is one of the three H2 cards
   and the clean-win case (+47% reads, +44% writes). Every H2 conclusion is **n=1
   per card** and is about to inform a shipped default. This says whether that
   +44% belongs to the product or to one unit.
5. **The 2 SanDisk Extremes.** Cannot show a distribution; will catch a gross
   outlier cheaply. Lowest priority.

**THE DEPLOYMENT-BOUND UNITS ARE A ONE-SHOT.** Only the retained cards stay — the
rest are deployed and do not come back. Capture *everything* while they are in the
socket: identity, both speed arms, the full benchmark. A gap found at write-up time
cannot be filled, and the n=5 / n=3 findings are unrepeatable by construction.

Working stock gets **no card record** — its numbers go in this round's run notes.

---

## Step 6 — 16c: the catalog sweep 🔴 RELEASE GATE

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
- [~] Step 3 — policy decision waits for step 6; no default change in v1.8.0 either way

**Outstanding**

- [ ] ▶ **Step 5** — run variance measured before instance variance; one-shot cards fully captured
- [ ] **Step 6** — catalog tables harvested, single driver-version banner 🔴 **RELEASE GATE**
- [ ] Card records for the two uncatalogued retained Gigastones (`$0000_0E2F`, `$0000_01C7`), plus `$0001_9B39` — that last one needs **one human look at its printed label**

**Then and only then** the v1.8.0 release gate is satisfied.
