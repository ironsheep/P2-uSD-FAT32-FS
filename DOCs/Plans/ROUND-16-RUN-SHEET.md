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

*Updated by the container agent at each handback. Bench: confirm the SHAs first.*

| | |
|---|---|
| **Source SHA to run** | **`206eb47`** — `git log --oneline -1 -- src/ diagnostic-tests/` |
| **PROVE IT IN THREE LINES** | driver → **`00a8d45`** · roster `src/regression-tests/` → **`35ca016`** · buildable → **`206eb47`**. **The driver did not move, and it will not move before the parade** — the two findings that need it are punch-listed as release-gate decisions |
| **What changed** | **All six findings fixed** (5, 1a, 1b, 3, 6, 4) across `run_test.sh`, `isp_fsck_utility`, `SD_performance_benchmark`, `SD_card_characterize`. Plus the run sheet's wrong "nothing destructive" claim |
| **What it invalidated** | ⚠ **The shake-out, and this time it is wider — five tools.** `SD_performance_benchmark`, `SD_card_characterize`, `SD_FAT32_fsck` / `SD_FAT32_audit` (both consume `isp_fsck_utility`), `SD_speed_characterize` (its `initCardOnly()` switch has never run on hardware), and **`run_test.sh` itself**. **535 / 0 untouched** |
| **Roster** | **535 / 0**, both geometries. `src/regression-tests/` deliberately untouched |
| **Resume at** | ▶ **Re-shake FIVE tools** (list and reasoning in the hand-back below — `run_test.sh` changed, so verify the harness reports honestly first), **then resume 5.3 at unit 3 of 5** |

### Container hand-back, session 11 → 12

**All six findings are fixed. Your card-not-code verdict is accepted. Every
observation from both hand-backs is answered below — §7.2a, which I owed you last
time and did not deliver.**

#### ✅ THE VERDICT — accepted, and the third axis is what earned it

**`$0000_0E2F` is a card fault.** Accepted as measured, on three units and two
vendors. The SanDisk `$5BFE_CCD8` is what closed it: **independent silicon
(`$03_SH32G_8.0`), a different vendor, and run through the same audit-then-write
sequence with no power cycle** — passing both CMD24s including the second one the
probe flags as where the wedge classically bites. That removes exactly the weak
spot I named in the control argument, which was that an identical silicon key is
product identity and not timing margin. You answered the objection with an
experiment rather than an argument.

**Both discriminators rejected their hypotheses cleanly.** 29 pads with no passing
band is not a phase problem — there is no tooth for the shipped default to sit on,
so this is *not* a fleet-wide default defect. And halving the clock not moving it
is not a marginal path; a marginal path improves with twice the setup budget.

**Discriminator 3 — deferral ACCEPTED, do not run it.** Your reasoning is right:
writes are structurally excluded from `effectiveAlignDelay()`, both write
hypotheses are dead, single-sector reads pass at the shipped value on that unit,
and it needs a power cycle plus a tool that does two things at once. It is the
least informative run available. Recorded as declined with reason, which is a
complete outcome.

#### ⚠ YOUR CODE QUESTION — you were right to raise it, and right that it is not yours to rule on

The driver's response to a card that goes busy — `-6 → -3 → -8 → -8 → power
cycle` — **is a driver contract question, is not card-specific, and is now on the
punch list as a release-gate decision for Stephen.** Any card that goes busy
mid-write walks the same path, and a healthy card never enters the state, so no
amount of testing on good cards exercises it.

**It is not fixed here, and the reason is the one you would give:** the fix is in
`micro_sd_fat32_fs.spin2`, and a driver change invalidates 535/0 and restarts the
parade on both geometries. Fixing it quietly to be helpful would have cost the
certification.

**`$0000_0E2F` is now a documented asset, not a dud** — a 6-second deterministic
trigger for a recovery path that would otherwise be untestable. The punch list says
do not deploy or reformat it, and the open-finding rule drops it out of any
write-permission roster automatically.

#### ✅ ANSWERS TO FINDINGS 3, 4, 5 AND 6 — which got no response last time

| # | What was done |
|---|---|
| **5** | `run_test.sh` no longer claims `TEST PASSED`. It says **RUN COMPLETED**, because completion is all the harness knows, and scans the transcript for error markers — `RUN COMPLETED WITH ERRORS -- n marker line(s)` in red, with the first five lines shown. `-> FAIL` matches the framework's per-check failure and **not** `Fail: 0` in its own summary; both directions tested |
| **1a** | `readFAT`'s zero-fill now **records** that the value was substituted, and the chain walker reports instead of repairing when it was. The zero-fill itself stays — handing back the previous sector's links would be worse |
| **1b** | `doRepairWrite` verifies the write, reports failure, counts an **error** so the run cannot reach CLEAN, and returns false. **Seven call sites** now count a repair only when one happened |
| **3** | Both tools report the code: `initCardOnly() returned %d` |
| **6** | The comparison checks every read and the setup write, and **withholds** timings and the Improvement figure if any failed |
| **4** | `SD_card_characterize`'s init-failure halt has `END_SESSION` — CR-A's own gap, in the file it was copied from |

#### ✅ ANSWERS TO 5a–5d

- **5a — you were right, and I was wrong in the procedure.** The SanDisk is
  catalogued (`sandisk-sh32g-32gb.md`, Grade A); Branch 1 applied. Branch 2 is for
  cards with **no record**, not cards new to a campaign. Holding fsck back was
  correct under the overlay's bar — **and that bar is now lifted: 1a and 1b are
  fixed**, so audit-then-fsck is safe to adopt.
- **5b — punch-listed, not fixed.** `cardWarnings()` mixing capabilities into
  warnings is real and your reading of `$02` is right. It is a **driver** change
  and a public-API one, so it goes to the release gate with the busy-recovery item.
- **5c — my defect, corrected.** Step 5.3d said "nothing destructive" while
  `SD_write_probe` declares itself destructive in its own banner. You asked anyway;
  a bench agent that trusted the sheet would not have. The step now names run 1 as
  destructive and requires the card on the write-permission roster.
- **5d — both gate misses were mine.** Stale SESSION STATE and a spent hand-back at
  heading level, in the same document whose §8 checklist forbids exactly that. Both
  cleared here. And §7.2a is the rule I wrote and then broke: this hand-back answers
  every observation, including the ones that turned out to need no change.

#### 🔧 WHAT TO RE-SHAKE — wider than usual, and `run_test.sh` is in it

Five things changed, and **one of them is the harness itself**:

```bash
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D REPEAT_3 -t 180
./run_test.sh ../src/UTILS/SD_card_characterize.spin2 -t 300
./run_test.sh ../diagnostic-tests/SD_speed_characterize.spin2 -t 180
./run_test.sh ../src/UTILS/SD_FAT32_audit.spin2 -t 300
./run_test.sh ../src/UTILS/SD_FAT32_fsck.spin2 -t 300      # now safe to run
```

**Five tools, and the list is derived rather than remembered** — `git show --stat`
on the two commits since your last green run names exactly these:
`SD_performance_benchmark`, `SD_card_characterize` and `isp_fsck_utility`
(consumed by *both* `SD_FAT32_audit` and `SD_FAT32_fsck`, and by `SD_demo_shell`
which compiles clean) at `206eb47`, plus `SD_speed_characterize` at `22b4007` whose
`initCardOnly()` switch **has never run on hardware**. `run_test.sh` itself changed
and is exercised by all five.

Retained card, on the write-permission roster. **Expect:**

- The banner reads **`RUN COMPLETED (END_SESSION, no error markers)`** — the words
  `TEST PASSED` are gone. If a run shows `RUN COMPLETED WITH ERRORS`, read the five
  lines it prints before deciding anything
- `SD_FAT32_fsck` on a clean card: no `repaired:` lines, no repair-write errors
- Identity block unchanged from your last green run — single `$`, grouped PSN, no NUL

**Then resume 5.3 at unit 3 of 5.** Three Camera Plus units remain, then the Lexar
reds (5.4, `-D REPEAT_3` on at least one), then the SanDisk Extremes.

### Earlier hand-backs — completed, and deliberately not kept here

Sessions 1 → 2, 2 → 3, 6 → 7, 7 → 8, 8 → 9, 9 → 10 and 10 → 11 are done and their instructions are spent.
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

**First-light status, current as of session 8 (2026-08-21).** The driver is certified
on hardware at **535 / 0 on both geometries**. `SD_card_identify` is verified end to
end, emitter through harvester.

**`SD_performance_benchmark`** ran at 5.2 and its machine-readable path is proven —
`harvest_catalog.sh` took the log, exit 0, no refused field. Its *human* card block
was found mangled and has since been **fixed but not yet re-run**.
**`SD_speed_characterize`** still has **never** run since its 2026-08-19 rewrite,
and it has now been edited too.

So both instruments are again in the state the fourth hard stop names — *edited
since they last ran on hardware*. **5.2r and 5.2b re-establish that on the retained
card, and they come before any one-shot unit is seated.**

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

## Step 5 — 16e: multi-card, run variance BEFORE instance variance — ▶ IN PROGRESS

*Hold released 2026-08-21 and acted on; 5.1 and 5.2 are done. **Start at 5.2r.***

**Order is not optional.** One physical card has moved up to 3× between rounds, so
a card-to-card delta means nothing until the same-card spread is known.

### 5.1 — Identify every unit — ✅ DONE (session 8)

Retained Gigastone Camera Plus 64 GB `$0000_0F14`, EDGE socket, `cardWarnings() = $00`,
SPI 25 MHz, key lines canonical. The 2026-08-19 identify emitter defect is **fixed
and confirmed on hardware**.

Same label ≠ same silicon — Gigastone labels sit on four different MIDs here. Identify
each remaining unit as it is seated.

### 5.2 — Run variance — ✅ MEASURED (session 8)

`-D REPEAT_3` verifiably took effect; `harvest_catalog.sh` exit 0, 15 rows, no
refused field. **The spread is asymmetric and this is now an acceptance rule:**

| Traffic | Spread on one card, one session |
|---|---|
| reads | **0–3 %** — an n=1 read delta is trustworthy |
| writes | **17–34 %** — an n=1 write delta below ~35 % is inside one unit's own noise |

### 5.2r / 5.2b — instrument shake-outs — ✅ DONE (sessions 9 and 11)

Both green: NUL gone, `ASCII text`, bare `grep` returns the line, grouped single-`$`
PSN, machine keys unchanged, `SD_speed_characterize` 300 s red FAIL → **63 s green**.
Full harvest path proven — both logs together, exit 0, one `driver v1.8.0` banner,
22 rows. All seven `check_*.sh` pass on macOS bash 3.2.

**A re-shake is owed again** — five things changed since, including `run_test.sh`
itself. The list is in the session 11 → 12 hand-back above; that is where to start.

### 5.3d — is the `$0000_0E2F` fault ours? — ✅ ANSWERED: **card, not code**

Three cards, two vendors, one driver, one day. Detail in the run notes.

| Discriminator | Result |
|---|---|
| **Third axis** — SanDisk `$5BFE_CCD8`, independent silicon `$03_SH32G_8.0`, same sequence, no power cycle | **CMD24 ×2 PASS, no wedge.** This is what closed it |
| **2 — tx-pad sweep** | 29 pads, both arms, `NO PASSING BAND`. **Fleet-default hypothesis rejected** — there is no tooth for the default to sit on |
| **1 — clock** | Dead at 12.5 MHz, first op after a power cycle. **Marginal-path hypothesis rejected** |
| **3 — align offset** | **Declined with reason, accepted.** Writes are structurally excluded from `effectiveAlignDelay()`; least informative run available |

**One code question survives the verdict and is punch-listed, not fixed:** the
driver never recovers from a card that goes busy mid-write (`-6 → -3 → -8 → -8 →
power cycle`). Not card-specific; any card that goes busy walks it. A driver change
would invalidate 535/0, so it is a release-gate decision. **`$0000_0E2F` is retained
as a 6-second deterministic trigger for it** — do not deploy or reformat.

### 5.3 — Instance variance: **5 Camera Plus units, 4 of them measurable**

**The set is still n=5. `$0000_0E2F` is not dropped from it — it is a result in
it.** Four units yield throughput rows; the fifth cannot complete a write. Report
the sweep as *five units, four measurable, one write-dead*, never as "four units".

*Why this is not pedantry:* excluding the failure and publishing a four-unit spread
would hide the most consequential thing this sweep can find — **one unit in five of
this product, in our own drawer, cannot write.** That is a property of the product
family, it is exactly what an instance-variance experiment exists to surface, and
it is far more useful to a reader than the throughput spread of the survivors. A
sample that quietly drops its failures reports the health of the units that
happened to work.

The throughput **table** therefore has four rows; the **finding** is over five
units, and the fifth is named with its fault. Resume at unit 3 of 5.

**Apply 5.2's acceptance rule** to the four that measure: write deltas below ~35 %
are *inside run-to-run spread*, not unit differences. Read deltas stand at n=1.

### 5.4 — The 3 Lexar reds — not optional

The Lexar red is one of the three H2 cards and the clean-win case (+47 % reads,
**+44 % writes**). Every H2 conclusion is n=1 per card and is about to inform a
shipped default.

**Your 5.2 result bears directly on this:** +44 % is only just outside the write
spread measured on a different product. If the Lexar's own run-to-run spread is
comparable, the +44 % claim does not survive n=1 — so take `-D REPEAT_3` on at
least one Lexar red rather than a single pass.

### 5.5 — The 2 SanDisk Extremes

Cannot show a distribution; will catch a gross outlier cheaply. Lowest priority.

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

- [~] **Step 5** — ▶ in progress. 5.1 ✅, 5.2 ✅ *(reads 0–3 %, writes 17–34 %)*, 5.2r/5.2b ✅, 5.3d ✅ **card not code**. **Re-shake owed** (5 things changed incl. run_test.sh), then **5.3 resumes at unit 3 of 5**; **no one-shot card seated yet**
- [ ] **Step 6** — catalog tables harvested, single driver-version banner 🔴 **RELEASE GATE**
- [ ] Card records for the two uncatalogued retained Gigastones (`$0000_0E2F`, `$0000_01C7`), plus `$0001_9B39` — that last one needs **one human look at its printed label**

**Then and only then** the v1.8.0 release gate is satisfied.
