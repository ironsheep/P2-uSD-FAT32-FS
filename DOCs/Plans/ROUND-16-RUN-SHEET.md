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
| **Source SHA to run** | **`0bf1d47`** — `git log --oneline -1 -- src/ diagnostic-tests/` |
| **PROVE IT IN THREE LINES** | driver → **`00a8d45`** · roster `src/regression-tests/` → **`35ca016`** · buildable → **`0bf1d47`** |
| **What changed** | **Documents only this pass.** The last source change was `0bf1d47` (Finding 7 + `-D READ_ONLY`), which you have not yet re-shaken |
| **What it invalidated** | Nothing new. **The benchmark re-shake from `0bf1d47` is still owed** — that is the sixth, and it is the only one |
| **Roster** | **535 / 0**, both geometries, untouched |
| **Resume at** | ▶ **Re-shake the benchmark at `0bf1d47`** (~45 s), then **unit 4 with the A/B in §5.3ab** |

### Container hand-back, session 13 → 14

**All six fixes are confirmed green on hardware, unit 3 is fully captured, and your
correction about the contaminated hand-back is the most valuable thing in the
document. It is now a rule.**

#### ✅ YOUR PROCESS PROPOSAL — adopted into the skill, not just the overlay

*"The executing agent's hand-back should be written before reading the authoring
agent's response to the previous one."* **Adopted as `dual-agent-handoff` §6**, and
nominated for the central skill set, because it generalises past this project.

The reasoning as written: the observation record is the executing agent's one
irreplaceable contribution — the authoring side can re-read source forever, it can
never re-observe the run — so it is only independent if written independently.
Reading the other side's framing first rarely changes the numbers; **it changes
which observations feel worth pressing, and how they are worded.** The tell is a
hand-back that evaluates the authoring agent's fix instead of recording what
happened.

**The escape hatch is your own repair, generalised:** if the response has already
been read, say so at the top and state the affected observations twice — once as
recorded, once as they would have been written independently. You re-stated the
confound in the same document rather than editing the original, which is exactly
right, and it is now the rule.

#### ✅ THE CONFOUND — accepted as you re-stated it, and it changed the plan

Accepted in the sharper form: **a confound inside the instance-variance experiment**,
not a general remark about old versus new rows. The sweep exists to attribute
differences between units, and a difference in card state between units is precisely
what it cannot tolerate.

**Stephen asked whether to restart the 5-card group. The answer is no**, and the
reasoning is in **§5.3ab** — read it before seating unit 4. The short form:

- **Post-format is the canonical state**, because every new card enters this catalog
  through Branch 2 — arrive exFAT, format, measure. **Unit 1, measured at rest, is
  the odd one out**, not unit 3.
- An "all at rest" restart is not available anyway: units 1 and 3 have both been
  written since arrival and unit 3's as-arrived exFAT state is gone.
- So: **unit 4 carries the A/B** you proposed — raw before format, raw after, same
  card, same session. If they agree the confound is void. If they differ, the fix is
  **re-measure unit 1 post-format** — one retained card — not five cards over again.

**⚠ One dependency, and it is Stephen's to hold: units 3, 4 and 5 stay in hand until
the group closes.** Unit 3 is deployment-*bound*, not deployed, so it is still
re-measurable. Deploying it early is the single action that would force a restart.

#### ✅ 6a — fixed, and you were right that it is the kind of line a reader trusts

`CATALOG-PROCEDURE.md` no longer calls the raw fallback "owed work". It shipped in
`0bf1d47`; the doc landed one commit earlier and said otherwise.

#### 📌 RECORDED FROM YOUR MEASUREMENTS

- **First runs are outliers in both directions** — 3.9x low on one unit, 1.3x high
  on another, both settling by runs 2–3. Now in `CATALOG-PROCEDURE.md` as run-variance
  rule 5, with its consequence: **never publish a write row from a single pass.**
  It is also why §5.3ab compares runs 2–3 only.
- **The write grant covers formatting** — Stephen's wording is recorded verbatim in
  the procedure so it is not asked a third time.
- **Roster state** — slot 2 bound to `$0000_0E83`; slots 3 and 4 bind on identify.

#### 📋 1b's UNEXERCISED PATH — punch-listed with a method, not deferred

You flagged that fsck exercised only the **no-repair** path, so the verified-write
fix has never actually failed a write on hardware. Correct, and it is now a
punch-list item with the method spelled out — **it is testable without going near
`$0000_0E2F`**, because the driver already ships `setTestFailWriteAfter()` and
`setTestFailSector()`. Plant a defect on a roster card, arm the hook, confirm three
things: the failure line appears, `Errors:` is non-zero so the run does not reach
CLEAN, and the failed repair is **not** counted in `Repairs:`.

It needs one small tool that does not exist — a raw write of one corrupted sector —
which is why it is on the list rather than in this commit. **Named here so it is
visible to you rather than living in my summary**, which is the failure mode that
produced Findings 7 and the `mapfile` blocker.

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

### What step 5 is actually for — the question under all three groups

**Every performance number this project has ever published is n=1 per card.** The
catalog says a card does X KB/s; H2 says high speed buys +47 % reads and +44 %
writes. The question step 5 exists to answer is: **when we publish a number for a
card, what is that number a property OF?**

Three possible answers, and they have very different consequences:

| If the number is a property of… | Then a catalog row… |
|---|---|
| **the unit** — this one physical card | generalises to nothing. Every row is an anecdote and the catalog must say so |
| **the product** — all units of that SKU | generalises to anyone buying that SKU. This is what the catalog implicitly claims today |
| **the silicon** — the MID/PNM/PRV key | generalises across SKUs sharing a controller, which is the strongest and least likely |

**The three groups attack that question at three different strengths, and only one
of them can actually answer it:**

- **5 Gigastone Camera Plus, one silicon key.** The only set large enough to show a
  distribution. If five units agree, an n=1 row *is* a product property and the whole
  catalog becomes meaningful. If they scatter, every published row is about the unit
  that was measured, and that has to be stated.
- **3 Lexar reds.** A second product, chosen because it carries the **+44 % write**
  claim that would inform a shipped default (step 3). Tests whether that specific
  claim survives n>1.
- **2 SanDisk Extremes.** A third vendor. **n=2 cannot show a distribution** — it can
  catch a gross outlier and add a third controller family to the question of whether
  spread itself depends on vendor.

**The denominator is already in hand.** 5.2 measured one card against itself: reads
repeat to 0–3 %, writes spread **17–34 %**. Units cannot be said to differ until they
differ by more than that — which sets what this sweep can and cannot detect.

#### What this design can honestly conclude, and what it cannot

- **Can:** whether units of one product differ *a lot* — a difference larger than the
  17–34 % within-unit write spread. That is the question that decides whether catalog
  rows generalise.
- **Cannot:** whether units differ *a little*. The within-unit write spread swamps
  small effects, and no number of units fixes that without many more runs each.
- **Cannot:** compare vendors with any strength. n=3 and n=2 catch outliers; they do
  not measure distributions. **The write-up must not claim otherwise.**

#### ⚠ CORRECTED 2026-08-22 — what the fifth unit is, and what it is not

An earlier version of this block read *"1 unit in 5 of the Camera Plus cannot write
at all"* and called it the sweep's most valuable result. **That phrasing is wrong
and must not reach the write-up.** It asserts a settled terminal state and reads as
a claim about the product as shipped — a batch-quality statement. Stephen supplied
the two facts that retire it:

- **`$0000_0E2F` worked for months before it failed.** It did not arrive faulty; it
  saw real service and subsequently developed the fault.
- **Whether the failure is permanent is NOT determined.** The card is to be studied
  first. The bench measured a *reproducible* failure — that stands — and inferred
  permanence from reproducibility, which does not follow.

**How it reads instead:** *of five Camera Plus units, four measure normally and one
— a card with months of prior service, and one of the two ex-Raspberry-Pi units in
the set — has developed a write failure now under investigation.*

**And it is not an instance-variance result at all.** It is a wear / in-service
failure with its own provenance. **Instance variance on this product is measured
across the four units functioning normally**, and the fifth is reported separately.
Keeping them apart is the difference between a defensible finding and a product
accusation the data does not support.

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

### 5.3 — Instance variance: **5 Camera Plus units, 4 of them measurable** — ▶ 2 of 4 captured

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
units, and the fifth is named with its fault.

**Captured so far:** unit 1 `$0000_0F14` (at rest) and unit 3 `$0000_0E83`
(post-format, all three tiers). They agree. **Unit 2 `$0000_0E2F` is the write-dead
result.** Next is unit 4, carrying the A/B in §5.3ab.

**The ~35 % write-attribution rule is RETIRED as a fleet rule** *(2026-08-22)*. It
was the Gigastone family's own noise floor, and applying it across products would
have dismissed a real effect: the Lexar's floor is **< 0.1 %**, so its +43.4 % write
gain is far outside its own spread. **Each card's spread is measured by `-D REPEAT_3`
and a delta is judged against that card's floor, never against a number carried over
from another family.**

### 5.3ab — Card state: make the units uniform, and measure the effect on two of them

**The question (Stephen, 2026-08-22): units 1 and 3 were measured in different card
states — is it worth starting the 5-card group over?**

**Recommendation: no — a restart is the wrong instrument. What is needed is
uniformity, and it is reachable without one. The reframe first: which measurement
is actually the outlier?**

**Post-format is the canonical state, not the exception.** Every new card entering
this catalog goes through Branch 2 — arrives exFAT, gets formatted, gets measured.
That is the shipping path, so unit 3's post-format rows are the ones taken in the
state that ships. **Unit 1, measured on a volume sitting at rest, is the odd one
out.** A restart aimed at "all at rest" is not available anyway: units 1 and 3 have
both been written since arrival, and unit 3's as-arrived exFAT state is gone
permanently.

So the fix is not five cards over again. It is **make the measurable units uniform,
after finding out whether uniformity even matters.**

#### The canonical measurement state — decide it first, then bring every unit into it

*With no time pressure (Stephen, 2026-08-22), the stronger option is available and
should be taken.* **A null A/B result is a measurement with error bars, not a proof
of equivalence.** Making the units uniform is stronger than showing the difference
is small — so do both, and do not make the uniformity conditional on the outcome.

**Canonical state for every catalog row: formatted by us, `-D REPEAT_3`, publish the
runs 2–3 band.** Post-format because that is the path every new card takes into this
catalog; runs 2–3 because run 1 is a measured outlier in both directions.

#### Step 1 — re-measure unit 1 post-format. Unconditionally.

`$0000_0F14` is retained and freely re-measurable. Format it and re-run the
benchmark, so all four measurable units sit in the canonical state **by
construction** rather than by an argument that the difference is small.

```bash
./run_test.sh ../src/UTILS/SD_format_card.spin2 -t 300
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D REPEAT_3 -t 180
```

Its at-rest rows are kept in the notes — they become the *other* arm of the
card-state question, on a card that can be re-measured freely.

#### Step 2 — the A/B on units 4 **and** 5, not just one

Unit 4 arrives exFAT, so `0bf1d47` makes the pre-format raw tier free:

```bash
./run_test.sh ../src/UTILS/SD_card_identify.spin2                              # binds the roster slot
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D REPEAT_3 -t 180   # ARM A: as arrived (exFAT -> raw tier only)
./run_test.sh ../src/UTILS/SD_format_card.spin2 -t 300                         # format to FAT32
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D REPEAT_3 -t 180   # ARM B: post-format, all tiers
```

**Run the same four steps on unit 5.** The card-state effect is a *methodology*
finding that the catalog will cite, so it deserves better than n=1 — the same
standard this campaign applies to everything else it publishes. Two units is cheap
now and cannot be recovered after deployment.

**Compare arm A raw rows against arm B raw rows, runs 2–3 only.**

*Honest limit of the design:* arm A's own write tests perturb the card before the
format, so A is "as arrived, then written by us", not pristine. Arm A's **raw_read**
rows are the cleanest at-rest figure available and are the ones to weigh hardest.

#### What the two steps produce together

| | Result |
|---|---|
| **The catalog** | Four measurable units, all post-format, all `-D REPEAT_3`, uniform by construction. No caveat needed |
| **A methodology finding** | The size of the card-state effect, measured on **two** units in both directions — worth a section in the write-up, and the answer to "are these rows comparable to the older ones" |
| **Unit 2** | Unaffected. Write-dead is a result; no restart or re-measure recovers it |

#### ⚠ The one thing this plan depends on, and it is Stephen's to hold

**Units 3, 4 and 5 stay in hand until the group closes** — confirmed available for
days as of 2026-08-22, so this is not a constraint today, only the one thing that
would become one. Unit 3 is deployment-*bound*, not deployed, and therefore still
re-measurable. **Deploying it before the group closes is the single action that
would cost us a unit's worth of the experiment.**

Unit 3 is already post-format and needs nothing further unless the A/B shows a
large effect, in which case it is re-seatable like any other card in hand.

### 5.4 — The 3 Lexar reds — not optional

The Lexar red is one of the three H2 cards and the clean-win case (+47 % reads,
**+44 % writes**). Every H2 conclusion is n=1 per card and is about to inform a
shipped default.

**Your 5.2 result bears directly on this:** +44 % is only just outside the write
spread measured on a different product. If the Lexar's own run-to-run spread is
comparable, the +44 % claim does not survive n=1.

**`-D REPEAT_3` on all three Lexars, and format each first** — canonical state, same
as §5.3ab. Not "at least one": the claim under test *is* a write figure, and the
run-variance rule now says never publish a write row from a single pass. Testing an
n=1 write claim with n=1 write measurements would repeat the error being examined.
There is no time pressure to trade against this.

### 5.5 — The 2 SanDisk Extremes

Cannot show a distribution; will catch a gross outlier cheaply. Lowest priority —
but **same canonical state and `-D REPEAT_3`**, because a row published beside the
others has to have been taken like the others. "Lowest priority" sets the order it
runs in, not the standard it is held to.

**THE DEPLOYMENT-BOUND UNITS ARE ONE-SHOT — BUT THE TRIGGER IS RELEASE, NOT
SEATING.** *(Corrected 2026-08-22 on Stephen's instruction: the five Gigastones are
in hand for days; there is no immediate need for them.)*

Only the retained cards stay permanently. The rest are eventually deployed and do
not come back — so **nothing may be left uncaptured when a card is released.** That
is the rule, and it is unchanged.

What is *not* required is compressing an experiment into a single seating. A card
can be seated, measured, set aside and seated again while it is still in hand. **Do
not let a sense of urgency shape the design** — shape it by what has to be
characterized, and re-seat a card when the experiment needs a second pass. The
n=5 / n=3 findings become unrepeatable only at deployment.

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

- [x] **Step 5 — COMPLETE 2026-08-21.** Eleven physical units, every one identified before any write, every perishable unit captured completely before it left the socket. 5.1 / 5.2 / 5.2r / 5.2b / 5.3d ✅, **5.3** 5 Camera Plus ✅ (4 measurable, 1 write-failed), **5.3ab** card-state A/B ✅ (n=2, **confound void**), **5.4** 3 Lexar reds ✅ both arms each, **5.5** 2 SanDisk Extremes ✅ both arms each. Five findings; full account in the run notes
- [ ] **Step 6** — catalog tables harvested, single driver-version banner 🔴 **RELEASE GATE**
- [ ] Card records for the two uncatalogued retained Gigastones (`$0000_0E2F`, `$0000_01C7`), plus `$0001_9B39` — that last one needs **one human look at its printed label**

**Then and only then** the v1.8.0 release gate is satisfied.
