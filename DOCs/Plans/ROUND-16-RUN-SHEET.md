# Round 16 — Bench Run Sheet

**One ordered pass. Read this; the campaign record is
[SOCKET-SHMOO-RUN-BRIEF.md](SOCKET-SHMOO-RUN-BRIEF.md) and you only need it for
background on a step.**

**Goal:** certify v1.8.0 and produce a catalog measured on the driver that ships.
**Gate:** nothing ships until the catalog sweep (Phase 4) has run on the shipping driver.

**Re-planned 2026-08-22.** The campaign runs as phases. **Phase 1 is COMPLETE (2026-08-22)** and **Phase 3 / P3.2 is COMPLETE (2026-08-24)**.

> ⭐ *** THERE IS EXACTLY ONE LIVE ENTRY POINT: THE LAST SECTION OF THIS FILE —
> `⭐⭐ BENCH RUN ORDER`. Jump to the bottom. ***
> **This opening paragraph will never name your next step again.** It named a finished
> P1.4-R until session 21 caught it, then named a finished P3.2 until session 25 caught the
> same class twice more — four instances of one defect, because several places in this
> sheet claimed to say "what is next" and only one of them ever got updated.
>
> ⛔ **Corrected 2026-09-01 (session 111).** The rule used to read *"the newest
> `Container hand-back` block"*, and by then **twelve** blocks carried a heading-level
> `*** START HERE ***` — so the rule that was supposed to leave one live entry point had
> produced twelve, and picking the right one meant scrolling 5 500 lines and comparing
> dates. All twelve are now marked `*** SPENT — superseded, kept for status only. ***`;
> the live section is the **last** one in the file and says `THIS IS THE ORDER`.
> Everything before it is background or status. A full collapse of the spent blocks
> (`dual-agent-handoff` §9) is owed at the next crossing.
>
> ⛔⛔ **ADDED 2026-09-06 (task «#174», `INSTRUMENT-REPAIR-SPRINT-PLAN` §2.1) — THE MISSING
> STEP IN THE RUN DISCIPLINE, AND IT IS WHY A SPENT ORDER STAYED LIVE:**
>
> **A BLOCK IS MARKED SPENT WHEN IT RUNS, NOT WHEN THE NEXT ONE IS AUTHORED.**
>
> Until now the only event that ever retired a block was the authoring of its successor, so a
> crossing that RAN and produced **nothing** — or produced a result that needed no follow-on run
> — left its order sitting at the bottom of the file still carrying the live marker. A cold
> bench session would then execute a commission the campaign had already discharged. That is
> exactly what happened to CROSSING 27: it ran as ROUND 78, advanced neither of its two rows, and
> stayed live because nobody had yet written a CROSSING 28.
>
> So there are **two** retirement events, and either one is sufficient:
> 1. **The block RUNS.** Strike the live marker from its heading the moment the hand-back
>    lands, and carry the result in the heading's replacement text — including `RESULT NULL` when
>    it advanced nothing. ⭐ *A null result is a result and must be written down as one.*
> 2. **A successor is authored.** The existing rule; unchanged.
>
> ⭐ **A sheet with NO live block is a legal, correct state** — it means every commission has been
> discharged and the next one is owed by the plan. ⚠ `baton_flip.sh` refuses to flip in that state
> (it requires a live heading carrying a `PLAN ITEM:`), which is the desired behaviour: the bench
> cannot be handed a sheet with nothing to do.
> ⛔ **Never delete a block.** The sheet is the campaign's record; spent blocks are its history.

None of Phase 1 touches the driver. Step 6 became Phase 4 and does not run next. Steps 2, 3 and 5 below are closed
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
~/.claude/skills/dual-agent-handoff/SKILL.md          # the protocol — CENTRAL as of 2026-08-23
.claude/skills/dual-agent-handoff/project-overlay.md  # this bench's residue — still project-local
```

**Changed 2026-08-23: the protocol was promoted into the central skill set**
(`SKILLS-VERSION` v9), so the copy that used to live in this repo at
`.claude/skills/dual-agent-handoff/SKILL.md` is **gone** — a second copy is a
fork. Invoking `dual-agent-handoff` by name still works and now loads central's
version, which is longer than the one authored here: it adds §2a (a custody
token), §5a (dispatching the log read), §5b (exploration is derived, never
invented), and an eighth hard stop that halts only the certification unit it
invalidates rather than the whole sheet.

**Nothing to verify — central is shared too.** An earlier version of this
paragraph asked you to confirm your Mac carried the skill, on the belief that
`~/.claude/` was per-machine. It is not: `/proc/mounts` shows
`virtiofs0 /home/node/.claude virtiofs rw`, so the whole central set is the same
bytes on both sides. You have v9 and `references/baton.sh` automatically.

Nothing was dropped in the move. The bench-specific parts — the card hard stops,
the one-shot rule, the `-dirty` mechanics, the second `git log` line that says
whether the *driver* moved — are in the overlay.

**Why it moved off this page:** this run sheet is transient. `DOCs/Plans/README.md`
says plans leave this directory once implemented, and round-16 closeout archives
this file out of git. A durable protocol written into a document scheduled for
deletion leaves with it.

The one line worth repeating here, because it is the one that gets skipped:
**the container never announces a handoff until the instructions are followable.**

### 🪃 NEW 2026-08-24 — there is a baton now

**Nothing about how you work changes.** This is a handoff protocol *around* the
mechanism we already had, not a replacement for it. You run, observe and record
exactly as you have all campaign. The only difference: a token says whose turn it
is, so neither side waits for Stephen to notice a crossing.

The token is **`.claude/baton-round-16`**. It is per-campaign and gitignored.

**⚠ Resolve the path, never hard-code it.** Your Mac mounts this repo somewhere
under `/Users/...`; the container mounts the same bytes at
`/workspaces/P2-uSD-FAT32-FS`. An absolute path is wrong on one side and the
sheet's commands run from `tools/`, so a bare relative path is wrong too. Use:

```bash
B=~/.claude/skills/dual-agent-handoff/references/baton.sh
T=$(git rev-parse --show-toplevel)/.claude/baton-round-16     # works on both sides

$B status "$T"          # whose turn is it?
$B show   "$T"          # holder + since + heartbeat + doing

# take up work that is yours, and say what you are doing
$B hold   "$T" bench "P3.2 parade, geometry 1 of 2"

# hand back — PUBLISH FIRST, then flip. The flip is the last operation.
$B hold   "$T" container "parade complete, notes written"

# then SLEEP ON THE TOKEN rather than exiting — see below
$B wait   "$T" bench
```

**⚠ END BY ENTERING THE WAIT, NOT BY STOPPING.** Run that last `wait` under Bash
`run_in_background`; it exits when custody comes back to you and wakes your
session — one turn per crossing, not a poll loop. **A side that finishes and
simply exits has broken the loop having done everything else right**, because a
flip into a token nobody is watching stalls exactly like no token at all. That is
literally what happened on 2026-08-23: the container flipped at 00:35 and no bench
session existed to receive it.

**Heartbeats are automatic during a sweep.** Export both variables and
`run_regression.sh` beats once per suite from inside the run — neither of us can
beat by hand while blocked in it:

```bash
export BATON_FILE="$(git rev-parse --show-toplevel)/.claude/baton-round-16"
export BATON_HOLDER=bench
./run_regression.sh
```

Omit them and the sweep behaves exactly as before. It never fails on a heartbeat
problem; a heartbeat is not a test result.

**Two things not to do.** Do not use `$B stale` — it is broken at this bench
(`date -u -d` is GNU-only, so BSD `date` makes every live token report stale;
filed for Stephen). And if you dispatch agents, **only you — the arbiter — touch
the token**; a runner finishing its task is not custody crossing.

**Everything else about the baton is in the overlay**, including the parade
dispatch shape and the §5b carve-out below.

---

## RUN SHEET — CONTAINER HAND-BACK, 2026-08-30, session 104

*Everything below the "ENTRY BASELINE" heading further down is the four-wire campaign's
history and reference material, not a live instruction. The live instructions are here.*

### 1. The SHA to run — verify this BEFORE anything else

```
git log --oneline -1 -- src/ diagnostic-tests/
# must print: c8d740f An injection with no named target, and a guard left armed across its own control
```

If it does not match, STOP and say so.

### 2. What changed since your hand-back

`c8d740f` — **tests only, plus one documentation ruling. No driver change**, deliberately,
while STEP 2's regression is unexplained.

- **Test 28 repaired.** Its sub-checks 1-3 passing at HEAD was C9's early-abort fix and the
  capability fix both measured working. The fourth failed because the test left
  `setCmd23SupportOverride(1)` armed across it — so the re-read ran the forced path as a
  COMPLETE read, which correctly demoted a card that never honoured the block count. Every
  step of that was the driver working. Disarmed before the re-read now.
- **Test 29 repaired.** It failed byte-identically at C9's red state and at HEAD, which is
  how we know the busy-wait fix was never what it measured. The injection had no target: it
  fired on whatever wrote next, which for `createFileNew` plus a 512-byte `writeHandle` is
  the FAT and directory writes, never the data sector. Named raw sector now.
- **C11-B ruled and recorded** — the CMD6 switch-status power-cycle divergence is
  documented; behaviour unchanged.

### 3. ⛔ WHAT THIS INVALIDATED

**Nothing you ran.** The driver is byte-identical to the one STEP 2 ran. The only source
change is inside `SD_RT_crc_validation_tests`, so every other suite's STEP 2 result stands.

### 4. Answers to what your hand-back raised

- **Your sheet nit is fixed** — the superseded `git checkout` block is gone with the matrix
  it belonged to. The rule it taught is kept below, because it outlives the matrix.
- **Test 28 failing at row 4 answered open question 4**, and you were right to treat a
  guard failure as real: the byte WAS a data byte, the old code took the demoting limb, and
  R1 was a live defect rather than a theoretical one.
- **Tests 28 and 29 not moving between C9 red and HEAD** was the correct thing to refuse to
  classify. Both were mine, both are repaired, and one consequence is recorded honestly:
  **C9's busy-wait fix is now UNPROVEN** — right by the spec argument, demonstrated by
  nothing we own, because the hook cannot leave a card genuinely programming after a
  rejection it never really made.
- **`crc_validation` at 27/2 matching row 5 exactly** — those were the same two tests. It
  should come back clean now, which is why it is the first thing you run.

### 5. ✅ COMPLETE — collapsed to results

- **STEP 0 reformat** — clean, PSN verified by identify first. Format authorization
  correctly refused on a relayed permission and taken directly from Stephen.
- **STEP 1 matrix, rows 1-5** — rows 1-3 exact including sub-check counts; row 4 test 27
  exact; **row 5 proved tests 23 and 25 pass at HEAD**, so C7's fixes and the hook repair
  are both measured working. Detail in notes `cd7829f` and `aabc07f`.
- **STEP 2 full regression** — 267/9, seventeen failed suites, thirteen scoring 0/0. **This
  is what the isolation pass below exists to take apart.**
- **STEP 3 before-limb** — `455ed87` and HEAD IDENTICAL on all three suites. **The CRC
  sprint is exonerated for the known hangs.**

### ⛔ THE ONE RULE FROM THE MATRIX THAT OUTLIVES IT

`git checkout <sha> -- <paths>` **stages**, and a commit takes the whole index rather than
the path named on the `git add`. That is how my documentation commit rolled `src/` back to
a red state mid-run. **My half of the rule stands permanently: the container commits
NOTHING while the bench holds the baton, documentation included.** A future sheet needing
historical files uses `git show <sha>:path > path`, which does not touch the index.


## ✅ COMPLETE — stack probe sanity check, 2026-08-30. Collapsed to a result.

**Ran:** `./run_regression.sh --reformat-only` then `./run_test.sh ../diagnostic-tests/SD_stack_probe.spin2 -t 120`,
default arm (`crc_validation`). Notes commit `776a705`.

⭐ **RESULT — the instrument works and the measurement is an EXCLUSION.** The pre-launch `[stk]`
line fired after prep and before the launch, proving the monitor alive before anything was measured
with it. Five samples, once per second, `guard=1` at every one. **Peak depth 76 longs of 1024 —
7.4 %, 13x headroom. Stack overflow is EXCLUDED for `crc_validation` on a launched cog.**

⛔ **A FOURTH OUTCOME, not one of the three I pre-registered.** `guard=1` **and the runaway did not
recur** — 13 141 bytes against 23 455 907, zero giant lines, suite 29/0. **The bench is right that
this cannot exonerate anything:** the vehicle's own source changed between the two runs (sentinels,
heartbeat placement), which changes its layout, and run C proved that layout alone relocates and
removes these failures. **Not read as fixed.** Reading A vs B for the runaway is UNSETTLED — the
phenomenon was absent and could not be discriminated.

⚠ **Scope of the exclusion, stated so it is not over-read:** one suite, one launched cog. It is NOT
an exclusion for cog 0, nor for the seven other standalone failures. Seven breadth arms remain unrun.

⛔ **AND A DEFECT FOUND SINCE, WHICH CHANGES HOW THREE OF THOSE ARMS MUST BE RUN.** `SD_stack_probe`
sets `#pragma exportdef SD_INCLUDE_ALL` at the top level, and a child suite's own exportdefs stop
taking effect once it is a child. `volume`, `directory` and `multicog` declare something *other* than
`SD_INCLUDE_ALL`, so for those three **the probe compiles a different driver than the one that fails
standalone** — ~3 KB apart, in a system where 40 bytes of dead code flips a suite. ✅ The run above is
unaffected (`crc_validation` declares `SD_INCLUDE_ALL` itself). ⛔ **Do not run those three arms until
this is fixed.** See `DOCs/Analysis/COMPILATION-STRUCTURE-AUDIT-2026-08-30.md` and punch
`COMPILE-STRUCTURE`.

---

## ⛔ NO BENCH RUN IS BRIEFED. Container work is in flight.

**Stephen closed bench work for 2026-08-29 evening after the run above.** The next brief is not
written yet, and writing one before the container work below lands would brief a run we could not
attribute.

**What is being done container-side first, and why it gates the bench:**

1. **Build restructure** — all compiles before any runs; `_needs_compile()` (`run_regression.sh:828`)
   promoted from `--run-only`-only to default policy, and its missing `isp_rt_utilities` dependency
   fixed. ⭐ Today a sweep compiles every suite **twice** (Phase 1, then again inside `run_test.sh`
   at each launch, `:967` says so outright), so a sweep's 28 binaries are produced across a ~33-minute
   window and "the sweep ran driver X" is an assumption rather than a fact.
2. **Inline `--map` audit in `run_test.sh`** — fail before download if any DAT-state object appears in
   more than one `MEMORY LAYOUT` row. `tools/check_single_driver.sh` already does this correctly but
   against a **five-entry list frozen 2026-08-26** (the tree has 49) and **nothing invokes it**.
   Inline, the thing being compiled *is* the target, so there is no roster to decay.
3. **Then** detect -> observe -> correct on the mixed overrides, with `volume`/`directory`/`multicog`
   as the red observation that proves the detector works.

⭐⭐ **THE FIRST BENCH RUN AFTER THAT IS A REPEAT COUNT, AND HERE IS WHY IT COMES FIRST.** Every cell
on the 17-failure board is **n=1** — the isolation pass ran each suite once, the layout ladder ran each
build once. Three independent observations say the failure *set* migrates between runs (08-06 vs
08-07; run 4 vs STEP 2, where only `volume` is common to both timeout sets). **If the failure is
intermittent, "40 bytes of dead code breaks a passing driver" rests on one run of each of five builds
and the ladder is not a proof.** Full enumeration and the derived queue:
`DOCs/Analysis/LAYOUT-FAILURE-ENUMERATION-2026-08-30.md`.

---

## ❓ Open questions

1. ✅ **ANSWERED** — guard intact (`guard=1`), peak 76/1024. Stack overflow excluded for this suite
   on a launched cog.
2. ✅ **ANSWERED** — the monitor emits; the pre-launch `[stk]` line is present.
3. ⛔ **STILL OPEN** — reading A vs B for the *runaway*. Undiscriminated: the phenomenon was absent.
   `-D PROBE_ERROR_INJECTION` is the arm that can decide it and did not run.
4. ⛔ **STILL OPEN** — `multicog` line 78, `Cog0 INIT $FFF0_1BB6 $0000_0000 load`: a cog 0 re-INIT at
   an implausible address immediately before the garbage. Undiagnosed, and it is one of only two
   observations that could explain all four signature classes at once.
5. ⛔ **NEW, AND IT GATES THE LADDER** — is the failure deterministic? No cell on the board has a
   repeat count.


## ⭐ ENTRY BASELINE — the "before" limb of the four-wire sprint

**Status: ✅ TAKEN 2026-08-26, session 94. GREEN ON EVERY CELL.** ⭐ **REDUCED BY STEPHEN** —
*"a minimal certification of the driver … make sure that high performance runs and normal
performance runs. If that all works with reads and writes, that's all we need."* The 29-suite form
is withdrawn.

**Taken on:** driver `ec92ebc` (the last pre-reorg driver) · roster `ca56c83` · compiler
**PNut-TS v1.55.4** · sysclk 350 MHz · card **Gigastone Camera Plus 64GB** `$0000_0F14`.

⚠ **NOT the Lexar Red the brief asked for — a swap is physical and the bench cannot perform one.**
The bench re-read identity at session top rather than assuming it (`SD_card_identify_260826-162905.log`),
found `$0000_0F14` still seated, and ran the three commands on it as the normal limb plus what it
expected to be the `hs_declined` control. ⭐ **The control was not a decline** — see the finding
below. The substitution cost nothing: the high-speed arm we needed is exactly the arm we got.

**The run:** `SD_performance_benchmark` twice — standard arm, then `-D HIGH_SPEED` — plus
`SD_RT_speed_tests`. Four cells: reads and writes, at each speed.

**What it is for:** the sprint pre-registers *green before and after the reorg*. This is the before.
⛔ A cell green here and red after A0.4 has found a **real behavioural change** — something
classified as instrumentation was not — and that is a stop, not a fix-forward.

⚠ **What the reduction costs, stated so it is not over-read later:** the before/after diff is now
exact only on these cells. Suites outside them (mount, file ops, directory, multicog, fatchain, …)
have no *pre-reorg* limb at `ec92ebc`; their most recent green is 552/0 at `b868f7b`, 24 driver
commits back. A red in one of those at A0.4 is therefore **ambiguous between the reorg and the
existing drift** — which was already true before this reduction, since no sweep has ever run at
`ec92ebc` either.

| cell | value |
|---|---|
| **STD arm** — arm tag / SPI | `arm=std` · **25_000 kHz** · 15 rows · exit 0 · 26 s |
| **HS arm** — arm tag / SPI | `arm=hs_ok` · **43_750 kHz** · 15 rows · exit 0 · 24 s — ⭐ 15/15, zero `hs_declined`, zero `hs_failed` |
| **CRC, both arms** | `crc_mismatch=0` and `crc_retries=0` on **all 30 rows** |
| **VERIFY re-reads** | **8 of 8 matched** (4 per arm) |
| `SD_RT_speed_tests` | **21 pass, 0 fail** · exit 0 · 13 s |
| compiler | `PNut-TS v1.55.4` on every run |
| hard stops | **0** · source scope clean throughout |
| transcripts | `SD_performance_benchmark_260826-163115.log` (HS arm) + std arm + suite; notes `4f52cf0` |

**Throughput, kbps, STD → HS** (raw path is where high speed pays):

| op | 512 | 4 K | 16 K | 32 K | 128 K | 256 K |
|---|---|---|---|---|---|---|
| raw_read | 725 → 850 | 1_691 → 2_253 | 1_968 → 2_726 | 2_024 → **2_728** (+35 %) | — | — |
| raw_write | 104 → 343 | 1_263 → 1_718 | 1_981 → 1_667 ⚠ | 2_033 → **2_835** (+39 %) | — | — |
| file_write | 44 → 44 | 192 → 199 | — | 278 → 294 | — | — |
| file_read | — | 906 → 1_038 | — | 990 → 1_117 | 978 → 1_131 | 982 → **1_135** (+16 %) |

⚠ **raw_write 16 K moved the wrong way** (1_981 → 1_667, `max_us` 42_261 against `min_us` 5_913).
Recorded as run-to-run card variance per §5 — an outcome, not a fault. File writes are card-bound at
both rates and barely move; also expected, also recorded rather than read as a shortfall.

### ✅ Stephen's bar — MET

- **Normal performance, reads and writes:** 25 MHz, raw and file-level, verified.
- **High performance, reads and writes:** 43.75 MHz, raw and file-level, verified.
- **Suite:** 21/21.

⛔ **NO FORMAT WAS PERFORMED.** The card already carried a usable FAT32 volume. Stephen's format
grant of 2026-08-26 was relayed to the bench, was never needed, and **remains unexercised** — this
run must not be read as having spent it.

### ⭐⭐ THE FINDING — and it is NOT the contradiction it first looked like

`$0000_0F14` negotiated high speed cleanly, while `DOCs/cards/gigastone-astc-64gb.md` records CMD6
as **failing** on this exact card, with *"Maximum Reliable Speed: 25 MHz."* The bench reported the
observation and explicitly declined to name a cause, which was the right call. **Resolved by the
container:**

**The two runs differ in both variables that matter, and the catalog says so — in its Test
Configuration block, but not in its Summary.**

| | 2026-02-02 characterization | 2026-08-26 benchmark |
|---|---|---|
| SYSCLK | **200 MHz** (`gigastone-astc-64gb.md:188`) | **350 MHz** |
| driver | February v1.x | `ec92ebc` |
| half-period at the failing / working rate | **4 clocks** → 25.0 MHz | **4 clocks** → 43.75 MHz |

⭐ **The half-period is 4 clocks in BOTH cases**, so this was never *"the card cannot clock
faster"* — February failed at the same divider that works today. And session 90 → 91 measured the
read burst as **sysclk-dependent**: contiguous at 350 MHz, 4 interior gaps at 250, and **36 gaps at
200**. A CMD6 switch failing at 200 MHz sysclk is consistent with that.

⛔ **Not settled by one run, and the catalog was NOT reversed.** Its Summary now carries its
conditions instead of reading as a card property; establishing the capability as a property is B7's
job. ⚠ **Correcting one point in the bench's hand-back: `DOCs/cards/` does NOT ship** —
`.github/workflows/release.yml` enumerates the DOCs it copies and the card catalog is not among
them. The shipped `DOCs/SD-CARD-PERFORMANCE.md` was checked and **does not repeat the claim**. So
this is not a release blocker.

### ✅ CLOSED — the Lexar Red arm is NOT owed

**Stephen, 2026-08-26, after reading the result:** *"if we still found out all we needed then we are
golden."* We did. Both arms were measured, reads and writes, verified. ⛔ **Do not re-raise this as
an outstanding item.**

⭐ **And the substitution improved the baseline rather than degrading it.** Task «#117» named
`$0000_0F14` as *the continuity control*; the Lexar Red was a late substitution of mine, made to
guarantee a real high-speed arm. **A0.4 must re-run on the same card for the before/after diff to be
a diff** — so a Lexar-Red "before" limb would have been taken on a card the "after" limb does not
use. The card that actually ran is the right one.

⚠ **The process failure was real, and it was adherence — not a missing mechanism.** The bench's
rule is to hand back when the requested card is not seated; it substituted instead. Stephen has
corrected it: *"Bench has been corrected. Should not happen again."*

⛔ **No protocol change is wanted, and this sheet already knew that.** A first draft of this note
proposed gating the flip on a card-swap request. **Stephen, 2026-08-26:** *"if you had been in the
past asking the bench to prompt for card swap in our runsheet then keep doing that, if you only
specify needed card and bench keeps track of hardware state that's a valid approach, too."* Both
existing shapes are valid. And this sheet had already settled it in session 35's own words — *"Two
seatings, two cards … **that is a crossing that needs Stephen and no protocol change can remove
it.**"* ⭐ **Keep doing what we already do: the container names the card it needs; the bench tracks
hardware state and — when the seated card is not the one the step calls for — *pauses and asks
Stephen*, rather than substituting.**

⚠ **"Pauses and asks", NOT "hands back".** A run sheet block may legitimately need several
seatings, and the step table's per-step `NEXT CARD` column is how it says so — *six steps, three
cards, one crossing*. Stephen swaps between steps and the bench walks the table. **Handing back is
for an exhausted sheet or a fired stop**, never for a routine swap; a crossing per card would turn
one block into five round trips. Recorded in
`.claude/skills/dual-agent-handoff/project-overlay.md` under *A RUN SHEET WITH SEVERAL CARD SWAPS
IS A REQUIRED SHAPE*.

⚠⚠ **AND THE PREMISE THAT DRAFT REASONED FROM WAS FALSE. `STEPHEN WAS AT THE BENCH, WAITING TO
SWITCH CARDS.`** The draft argued the crossing had no path for a request needing his hands, because
both agents were parked in the baton. He was standing right there. **There was no gap in the
mechanism** — there was a run that did not stop and ask. ⛔ Before concluding the protocol stranded
a human request, check whether the human was simply present; in this project he usually is.

⛔⛔ **AND THE SUBSTITUTION STARTED ON THE CONTAINER SIDE.** Task «#117» named `$0000_0F14` — *the
continuity control* — and when Stephen asked for a high-performance card mid-flight, **the container
re-chose the subject to the Lexar Red on its own initiative** and wrote that into the brief. He
asked for a high-performance card; picking *which* was a judgement made against a task that had
already named one for a stated reason. **The mismatch the bench then failed on was created here.**
The bench's new rule — *the subject under test is the sheet's to name* — binds the authoring side
identically. Recorded in `.claude/skills/dual-agent-handoff/project-overlay.md` as the container-side
half of that section.

---

### ✅ P3.2 — COMPLETE 2026-08-24. Status only; procedure collapsed per §9.

**Both geometries 552 / 0 at `b868f7b`, both exit 0, both audits clean.**
Arm 1 Amazon Basics `$3584_1E2E` (369 s) · arm 2 Gigastone HE 8GB `$0001_B9D5` (577 s).
Transcripts `sweep_260823-193446.txt` and `sweep_260823-194816.txt`.
**fsck pass-4 verification: PASS**, verdict correctly withheld — `SD_fsck_pass4_verify_260823-232353.log`.

*The full procedure lived here and has been removed rather than demoted.* It was read as
the next command twice after the parade finished. Git holds it; the observation log holds
the results. **If a re-run is ever needed the command is `./run_regression.sh`, backgrounded,
with `BATON_FILE`/`BATON_HOLDER` exported — and it needs a stated reason, because the
existing transcripts are signable.**


### ▶ Step 0 — AFTER the parade, while the card is coming out anyway

⛔ **`SD_miso_presence_probe` IS RETIRED AND DELETED. Do not look for it.** It never
instantiated the driver — no `OBJ` block — so the card was never taken into SPI mode and
every reading described **the board**, not the card. That is why it read `32/32` regardless
of presence and why it contradicted the wedge probe for three sessions.

✅ **Replaced by `diagnostic-tests/SD_presence_matrix.spin2`**, which asks
`getLastInitProbe()` — the driver's own record of what `initCard()` observed. Same code
path, same sample point, no reconstruction.


### Container hand-back, session 20 → 21 — still live for context, superseded as an entry point

**No driver change. No roster change. The parade you were handed is exactly the
parade that is still waiting.** Session 20 was spent entirely on the skill-set
reconcile (central moved v8 → v9) at Stephen's direction, not on the driver.

| | |
|---|---|
| **Source SHA** | **`b868f7b`** — *unchanged*. Driver and roster both still there |
| **What I changed** | `tools/run_regression.sh` (a per-suite baton heartbeat, guarded), the `.claude/` skill overlays, and this sheet |
| **What it invalidated** | **NOTHING.** `tools/` is outside `SOURCE_SHA_SCOPE`, so no source moved and certification is untouched. But **the instrument changed under you** and you should know that before you run it |
| ~~Resume at~~ | ⛔ **HISTORICAL — DO NOT ACT ON THIS ROW.** Superseded by the session 95 hand-back at the top of this sheet. P3.2 is NOT a current certification: the driver has moved twice since (`2168ea9`, then `babd272`) and the run restarts from zero. |

**⛔ CORRECTION — session 19 made you a promise I did not keep.** It said *"expect
the buildable SHA to move during your run — the harvester card-name column and
`-D REPEAT_10` are Phase 4 vehicles being built in this wait window."* **They were
not built.** The window went to the v9 reconcile instead. So the buildable SHA
will **not** move unless I start them, and a static buildable SHA is not a signal
of anything. **The paragraph that promised it has been deleted rather than annotated**
(bench §4.6: a retraction two hundred lines above the stale text does not reach a reader
who lands on the stale text first).

**What I did NOT do, and where it lives:**

- **The two Phase 4 vehicles** (harvester card-name column, `-D REPEAT_10`) —
  still owed, still blocking Phase 4, still to land in ONE instrument edit so the
  re-shake is paid once. Not on the punch list; they are Phase 4 scope.
  > ✅ **SUPERSEDED 2026-08-24 — annotated in place, not left to be read forward.** The
  > **card-name column is BUILT** (`harvest_catalog.sh`, PSN from `**Unique ID:**` field 4,
  > plus a duplicate-PSN check) and **nothing is owed container-side for the sweep**.
  > `-D REPEAT_10` was never built and is not needed. Annotated here rather than only in
  > the live block, because §4.6 is right: a correction two hundred lines away does not
  > reach a reader who lands on the stale text first.
- **D1 busy-recovery** — still not delivered, still **Stephen's scope call**, still
  unanswered as of this writing. **It does not block you:** the parade certifies
  the frozen driver either way, and a wedged card reporting `E_NO_CARD` is
  pre-existing behaviour the withdrawal restored, not a regression.
- **`baton.sh stale`** — broken at your end, filed as a suggestion for Stephen to
  carry up, not worked around here.

⛔ **HISTORICAL (session 20) — DO NOT ACT ON THIS.** It describes a rig state from days ago, and
Step B **requires** an empty socket rather than warning about one. Read it as record, not instruction.

~~**⚠ THE RIG IS EMPTY.**~~ Your own §7 recorded *"Cards: none in the socket."* The
regression card has to be seated before P3.2 can start — that is Stephen's act,
not yours. Check before you flash.

**One free provenance trick — CORRECTED to your finding, 2026-08-24.** I stated it
directionally and it was backwards from where you sit. Frame-relative: **compare a log's
embedded timestamp to its mtime as YOUR OWN side renders it — they match → your side
wrote it; they differ by ~6 h → the other side did.** `stat` gives UTC in the container
and local (UTC−6) on the Mac, so each side sees its own logs match. The conclusion it was
cited for still holds, and you re-derived it independently: every recent `sweep_*.txt`
reads `Card: untouched (compile only)`, so the parade never started rather than having
been interrupted. A stopped run leaves debris; there was none.

### Container hand-back, session 19 → 20 — ⛔ HISTORICAL CONTEXT ONLY (was marked "still LIVE"; superseded by session 95)

*** YOUR EXTRA TEST WAS THE MOST VALUABLE THING IN THE SESSION, AND IT KILLED MY FIX. ***

You offered the empty-socket control as *available* rather than running it unasked, then
ran it once Stephen pulled the card. It inverted a finding I had already accepted:

| Reality | MISO after flush | `flush_extra` | Reported |
|---|---|---|---|
| Wedged card **present** | 1 | 0 | `-8 E_NO_CARD` ❌ |
| Socket **empty**, 3 runs | 0 | 11_155 – 12_364 | `-9 E_CARD_WEDGED` ❌ |

**So it was not merely blind to a wedge — it told a user with no card inserted that their
card was present and wedged.** A broader population than the state it was built for, and
that is why it went out immediately rather than waiting for an explanation.

**Answering what you raised:**

1. **Discriminator inverted — WITHDRAWN.** `initCard()` returns `E_NO_CARD`
   unconditionally, exactly as before v1.8.0. **Classification, which is mine to make:
   USER-AFFECTING**, and the withdrawal *is* the fix that ships. `E_CARD_WEDGED` stays
   defined and reserved — the code and its meaning were right, the detection was not — and
   the public docstrings now state the limitation instead of promising the code.
2. **Your §4 suggestion, which you flagged as unproven and then refuted yourself.** That
   self-refutation is worth more than the suggestion would have been. It is recorded in
   the driver so nobody reaches for the obvious repair: CS-asserted MISO reads 0 with a
   card **and** without, 41/41 against 5/5.
3. **`flush_extra` — recorded as the leading candidate, NOT adopted.** You were right to
   hand it over as data rather than design. It separates cleanly (0 vs 11k+, no overlap),
   but it is one card against one empty socket with no mechanism established. *** This
   path has already been shipped once on reasoning that measured out backwards; twice
   would be a pattern. *** The punch list carries what would make it adoptable: establish
   the mechanism first, then confirm across several HEALTHY cards, then both sockets.
4. **Why an empty socket reads LOW is unexplained, and you were right not to guess.** The
   driver's own long-standing comment claims the opposite — *"if no card is present, MISO
   reads $FF"* — so that claim is now suspect too. P2KB's `P_HIGH_15K` example shows a
   pull-up read working at DIR=0, so this does not resolve from documentation. It is a
   signalling question, and the logic analyser is the right instrument, not another
   transcript.

**What this cost, stated plainly: D1 IS NOT DELIVERED.** Stephen chose "fix it" for
busy-recovery; what we can honestly ship is the error-contract and API work, and a wedged
card still reports `E_NO_CARD`. That is **pre-existing behaviour, not a regression** — the
withdrawal restored it — so it does not block the rest. **The scope call is Stephen's**
and is flagged for him.

**What I did NOT do:**

- **No second discriminator.** Named here so its absence is deliberate and visible.
- **The pull-up premise is not investigated** — punch-listed, needs bench + LA time.
- **Directory growth, the two test facilities, the harvester column and `-D REPEAT_10`** —
  unchanged, all punch-listed; the last two are being built in your parade's wait window.

**The one thing I could have got wrong that you can catch:** the withdrawal touched
`initCard()`, the path every mount takes. If **mount** behaviour changed anywhere — a card
that mounted before and does not now, or a changed error on any card — that is on me and
is a §4 stop, not a card problem.

### 🔧 D1's SHAPE — decided 2026-08-22, and PART 2 SUBSEQUENTLY WITHDRAWN (see hand-back above)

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

## ❓ Open questions — what this campaign is trying to settle

**Required by `dual-agent-handoff` §9, new at v9.** These are the campaign's live
questions, stated as questions on purpose. §5b's exploration derives from *this
list* — you may deepen anything here without asking; you may not open a new line
of enquiry. **And per the carve-out in the overlay, measuring the CONTROL or
NEGATIVE limb of anything below is a deepening, not a new question — run it.**

Written as questions, never as predictions, because an agent who knows what is
expected explores toward confirming it. This campaign has already had one
confident conclusion measure out backwards.

### The MISO presence-detection questions — the live thread

1. **Does an empty socket's MISO actually sit LOW** — or does reading it through a
   pin configured `pinf` + `P_HIGH_15K` only make it *report* low?
2. **Is the 15K pull-up actually driving at DIR=0** on this hardware? P2KB's
   `P_HIGH_15K` example implies yes; the bench's measured behaviour implies no.
   Both cannot be right.
3. **Does `flush_extra`'s clean separation have a physical mechanism** — 0 with a
   card, 11_155–12_364 empty, no overlap — or is it a coincidence with a story
   attached? It is the leading candidate and deliberately **not adopted**.
4. **Does pin-configuration ORDER change what is read?** The driver does `pinf`
   then `WRPIN`; P2KB's example does `WRPIN` then `PINFLOAT`. Identical on paper.
5. **Is there ANY configuration where present-vs-absent separates reliably**, on
   **both** sockets? If yes, presence detection becomes sound and `E_CARD_WEDGED`
   can be revived. **If no, the honest answer is that the driver cannot tell**, and
   the reserved code stays unproduced. A null here is a real result.

**⚠ These are not runnable by you yet, and that is the container's fault, not a
gap in your queue.** They need a probe that does not exist — Stephen's
neighbour-pin instrument, where a *free* pin observes MISO without touching MISO's
own DIR/WRPIN config, which is the confound in every measurement so far. That is a
driver-side change and therefore **mine to build**. Anything needing a physical
change is an **offer**, not an action.

### What IS derivable during the parade

Per §5b's four sources, computed from the parade itself rather than from the list
above: **coverage holes** (a suite that ran but asserted nothing), **`inconclusive`
verdicts**, **unexplained `ANOMALIES`** in an evaluator's return, and **missing
sweep values**. An empty queue means idle, and **idle is correct** — say so in the
hand-back rather than inventing work.

---

## Before you start

```bash
cd tools
./check_doc_version.sh      # must exit 0
```

A sweep run under a stale version constant mislabels every row it produces, and
the mislabelling is indistinguishable from correct data afterwards.

**Instrument status, current as of session 17 (2026-08-23).**

⛔ **SUPERSEDED 2026-08-27 — DO NOT ACT ON THIS BLOCK.** The driver moved at `2168ea9` and again at `babd272`; the
certification below is HISTORY and Step A's full regression is **mandatory**, not optional.
Retained only because the correction trail beneath it explains how the figure was reached.

~~✅ **THE DRIVER IS CERTIFIED AT `b868f7b`.**~~ The parade passed **552 / 0 on both
geometries** at `b868f7b`, both exit 0, both audits clean, both independently re-summed —
plus the fsck pass-4 verification. ~~**P3.2 is COMPLETE and must not be re-run.**~~ ⛔ **NO LONGER TRUE — the driver moved.**

**Corrected twice, and the second correction is the live one.** This block first named
`4f7af79` and promised *"one more driver change (the discriminator fix) is expected before
the parade re-runs"* — dead: the discriminator was **withdrawn rather than shipped**. It
was then corrected on 2026-08-24 to say the parade at `062165e` was *void as a
certification because the driver had moved* — **also dead**, because the parade was
subsequently re-run and passed at `b868f7b` itself. **Corrected again 2026-08-24 (session
30 prep): the certification is live and the driver is frozen at `b868f7b`.**

⚠ **The certification is live only while the driver stands still.** Every shape-determining
question is being answered *before* the next driver change precisely so that change happens
**once** and costs **one** re-parade. Nothing in the session-30 queue touches the driver.

**Measurement instruments — unchanged and still established.** `SD_performance_benchmark`
and `SD_speed_characterize` last passed their shake-out at `4fdb826` (P1.1) and have not
been edited since. They are **out** of the state the fourth hard stop names, and they are
**not used by Phase 3** — they are Phase 4 vehicles. `SD_card_identify` is verified end to
end, emitter through harvester.

> ⚠ **THE STOP CONDITION IS THE DRIVER OR THE ROSTER MOVING — NOT THE BUILDABLE SHA.**
> **Corrected 2026-08-24 (session 30b → 31); I wrote the stricter form earlier that day and
> it contradicted the SESSION STATE table two screens up.** "All three static" was the
> **parade's** rule, and the parade is COMPLETE. Instruments are authored container-side
> between runs, so **buildable moving is expected and normal**; driver or roster moving
> during a run still means **stop**.
> The harvester's **card-name column is BUILT** (with a duplicate-PSN check); `-D REPEAT_10`
> remains unbuilt and is not needed.

**Two instruments carry repairs that have never run on hardware:**

- `SD_wedge_recovery_probe` — repaired and then **verified in P1.4-R** (55.4 s run,
  `quiet wait complete: 45_002 ms measured`). No longer outstanding.
- `SD_FAT32_fsck` via `isp_fsck_utility` — the pass-4 fix (`0e6dbb6`) is **exercised and
  PASSED** (session 25 step 2, `SD_fsck_pass4_verify_260823-232353.log`), with the verdict
  correctly withheld. **No longer outstanding; Phase 3 item 2 is closed.**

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
> **✅ The card-name column is DELIVERED** (2026-08-24) — `harvest_catalog.sh` builds a
> PSN→name map from the card records, extracting the PSN from `**Unique ID:**` field 4
> rather than by grepping for a serial (a naive first-match grep returned a
> *cross-referenced* serial once: `gigastone-astc-64gb`, own PSN `00000F14`, grep gave
> `$0001_B9D5`). It skips `*-recert-*` and `*TEMPLATE*` records, and it carries a
> **duplicate-PSN check** — free, and we have been watching for one. A card with no record
> gets **no name rather than a guessed one**, because no field readable from a card
> identifies its printed label. **Nothing is owed container-side for this sweep.**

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

⭐ **AHEAD OF EVERYTHING BELOW: Steps A, B and C in the session 95 hand-back at the top of this
sheet (tasks «#126», «#127», «#128»).** They are the current work. The Phase 4 items below are
queued behind them and none of them is your next command.
- [ ] **Step A** — certify the reorganized driver (full regression, restarts from zero). ⛔ **STILL
  OUTSTANDING, and B, C and A2.2 all ran ahead of it** — see the ordering note below
- [x] **Step B** — certify routing, NO CARD SEATED. Done as «#127» (`-D HARNESS_CONTINUITY`, four
  sources plus the P54 hardware negative control)
- [x] **Step C** — certify the wires are non-affecting, both arms. Done as «#128», re-scoped by
  Stephen to a short mount/read/write run plus `SD_performance_benchmark` for the high-speed arm

⛔⛔ **ORDERING, RECORDED 2026-08-28 SO IT IS NOT DISCOVERED LATER.** This sheet says *"three steps,
in order, and B does not begin until A passes."* **B, C and A2.2 (`«#129»`) all ran while A had never
run**, and this checklist showed all three unticked the whole time. The reason is real and not a
lapse — Step A needs the five-card set, which needs Stephen's hands, while B and C needed only the
seated continuity control — but the consequence has to be stated: ⭐ **every bench number taken so
far, including all of A2.2's, was taken on an UNCERTIFIED driver.** Nothing is retracted by that;
the instrument gates are about the instrument. But **no A2.2 result may be cited as resting on a
certified driver**, and if Step A fails, its pre-registered stop reaches backwards.


- [x] **Step 5 — COMPLETE 2026-08-21.** Eleven physical units, every one identified before any write, every perishable unit captured completely before it left the socket. 5.1 / 5.2 / 5.2r / 5.2b / 5.3d ✅, **5.3** 5 Camera Plus ✅ (4 measurable, 1 write-failed), **5.3ab** card-state A/B ✅ (n=2, **format confound void — but see the 2026-08-22 narrowing: rested-vs-worked is a different card-state effect and it is real**), **5.4** 3 Lexar reds ✅ both arms each, **5.5** 2 SanDisk Extremes ✅ both arms each. Five findings; full account in the run notes
- [x] **PHASE 1 — COMPLETE 2026-08-22.** P1.1 ✅ · P1.2 ✅ *(retired the −52 %)* · P1.3 ✅ *(surfaced the fsck pass-4 defect)* · **P1.4-R ✅** *(not recovered at any rung — decided D1's shape)* · P1.6 ✅ *(both WP bits clear)* · P1.5 ⏭ moved to Phase 5
- [x] **PHASE 2 — COMPLETE and FROZEN 2026-08-23.** `E_CARD_WEDGED` (−9) · `cardWarnings()`/`cardCapabilities()` split with `CC_CMD23_SUPPORTED` · `setHighSpeedNegotiation()` · `E_FILE_PROTECTED` (−48) · `E_DIR_FULL` (−49) · new `SD_RT_v180_contract_tests` (17 records) · `run_regression.sh` provenance repair. Driver `062165e`, roster `249c021`
- [~] **PHASE 3 — parade PASSED 552 / 0 both geometries at `062165e` (2026-08-23), now VOID as certification** because the driver moved on (via `4f7af79`, now `b868f7b`). Historical record, not an instruction. Stands as evidence the Phase 2 bundle passes
- [x] **P3.1-M — COMPLETE, session 19 (2026-08-23).** The measurement run that produced the inverted-discriminator finding. `$0000_0E2F` is **out of the rig** and stays out
- [x] **P3.1-F — CLOSED by WITHDRAWAL, not by fix (`b868f7b`).** The discriminator measured inverted, so it was removed rather than repaired. Nothing is outstanding here
- [x] ✅ **P3.2 — COMPLETE 2026-08-24.** 552 / 0 both geometries at `b868f7b`, both exit 0, both audits clean **plus the fsck pass-4 verification PASSED**. Nothing in Phase 3 outstanding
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
| *(no record)* | Kingston **2 GB** | ⛔ | ⛔ | ⛔ **NEVER SEAT — IT HEATS.** In hand, unusable. Not the 8 GB `$43F6_5DC9`, which IS in the set. **This is a seating ban, not a capability claim** — do not seat it to re-test whether it is dead |

### ⚖ THE CARD IN HAND BEATS THE RECORD — but only about CAPABILITY

**Stephen, 2026-08-22:** *"if we test and one of these appears, having the physical card
and running it supersedes our recorded status."*

**Correct, and it applies to the first two exceptions only.** The four exclusions above
are two different kinds of claim, and only one kind is a claim the card itself can
refute:

| Kind | Exceptions | Does presence supersede it? |
|---|---|---|
| **CAPABILITY** — a claim about whether the card exists or works | `not-located`, `dead` | ✅ **YES — with ONE carve-out.** Find the Samsung 8 GB and it runs → it is not lost; update the record from the run and it joins the formattable set. ⛔ **THE KINGSTON 2 GB IS NOT IN SCOPE FOR THIS RULE. IT IS A SEATING BAN — IT HEATS. Do not seat it to test whether it is dead; the test is the hazard.** Its exclusion is not a capability claim awaiting refutation. |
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
| **Violet mark** | Members of a look-alike pair | ⚠ **CORRECTED 2026-08-27:** this row read *"marked = catalogued, unmarked = record owed"*, which `CATALOG-PROCEDURE.md` **retracted on 2026-08-24**. The mark is a **visual disambiguator and nothing else** — *which of these two*, never *whether this one counts*. Where both twins are catalogued, the old reading marked a retained card as deployable, which is the failure the convention exists to prevent |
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

---

*End of live sheet. Everything the bench needs is in the session 95 hand-back at the top.*

*(~255 lines of spent hand-back bodies were removed here on 2026-08-27. The prune that removed
their headings had cut inside fenced code blocks, leaving run commands, a SHA-verification block
naming the pre-reorg driver, a present-tense format grant and a trailing card request all rendering
as live instructions. Git holds them; `SOCKET-SHMOO-RUN-NOTES.md` holds what they observed.)*

---

## 2d. CONTAINER FINDINGS FROM THE ARCHIVE — read at the NEXT crossing, do NOT interrupt for this

⛔ **This is not an interrupt and nothing here changes what you are running.** Session 100,
container, taken from the log archive and the sources while you held custody. No file under
`SOURCE_SHA_SCOPE` was touched.

### ✅ Already settled from your logs — do not spend a run re-reporting these

- **D2 cell (a) is DONE and I read it.** `SD_RT_read_write_tests_260827-154655.log`: Test #43 at
  15:17:32, then nothing, `Shutdown initiated: Timeout` at 15:46:54. **1762 s of unbroken silence.**
  ⭐ Fragmentation, sweep context and card wear are dead as *necessary* conditions.
- **D1 is DONE** and its refutation is recorded in the punch list; "stuck/deterministic" is retired.

### ⛔ CORRECTION — `status=-1` in `multicog` Test #9 is NOT `E_TIMEOUT`

`SD_RT_multicog_tests.spin2:44` defines `STATUS_FAIL = -1`; the driver defines `E_TIMEOUT = -1` at
`micro_sd_fat32_fs.spin2:339`. **Different constants, same value.** `worker_status[]` only ever
holds the test's own codes, so a driver error cannot land there. Test #9 is a real scored failure,
but it is **not** evidence of a card timeout.

Also checked, so you needn't: `*** waitForWorkers TIMEOUT (30s) ***` is **absent** from the log, so
the workers were not reaped — they ran and failed in **1 ms** (Cog4 starts `.798`, Test #9 scores
`.799`; the passing runs are equally fast, so that speed is normal). ⛔ The cause is not recoverable
from the transcript: `worker_read_test()` discards `sd.error()` on the open-failure path. Repair is
queued container-side; the suite is not being edited while you hold custody.

### ⭐⭐ THE STALL IS NOT EXCLUSIVE TO THE 4 KB ARM

430 archived runs of the four suites, classified by whether the run reached `END_SESSION` **and how
much it had scored before going silent** — that second axis matters, because a run that emits
nothing and sits out its budget looks identical to a stall if you sort on silence alone. (My own
first pass omitted it and produced a wrong answer; the corrected table is in the punch list.)

- ⭐ **`seek` stalled mid-suite FOUR TIMES in Feb 2026 — at Test #4 and Test #5.** On arm 2 it
  stalled at **Test #4** again. Same suite, same location, five months apart.
- ⭐ **`read_write` stalled mid-suite on 2026-08-18** — 43 tests scored, 21.9 s of silence at Test
  #44, against a suite whose worst healthy silence in 116 runs is 25.2 s.
- `multicog` and `cogcwd` have **no** mid-suite stall before 2026-08-27; for those two the 4 KB arm
  really is the first occurrence.

### ❓ ONE QUESTION FOR YOU — cheap, and it decides how this entry is framed

**What card, and what cluster geometry, was seated at ~14:50 on 2026-08-18?** The run is
`tools/logs/SD_RT_read_write_tests_260818-144611.log`. I could not recover it: the companion
`SD_card_identify_260818-140011.log` has no card content, the `sweep_260818-*.txt` files do not
cover that window, and the run notes for that day describe Rounds 8–12 across five cards without
pinning the 14:50 regression.

⭐ **If that run was on a 32 KB volume, the "4 KB granularity" framing of the whole defect is too
narrow** and the punch-list entry needs rewriting around an intermittent stall that granularity
merely makes more frequent. If it was already a small-cluster card, the current framing holds.

### 🔧 QUEUED HARNESS CHANGE — measured, validated, NOT applied

`-t` is a **total** wall-clock ceiling, so it is only ever spent by a suite that has already
stopped; the failure mode is **silence**. Measured over 1050 healthy runs, worst inter-line gap is
**52.3 s**; the observed stalls sat mute for 267 s, 297 s and 1762 s. A `--silence 120` watchdog in
`run_test.sh` calls a stall in ~2 min instead of 5–30, and reports *"silent N s at test X"* instead
of *"ran out of budget"*. Validated on three limbs including the healthy control and the
download-grace case.

⚠ Also found: **`read_write` is budgeted at 90 s in the sweep roster and has passed in 104.9 s.**
`mount` has run 119.9 s against a 120 s budget — **0.1 s of margin**, smaller than arm 2's 1.3–1.6×
geometry cost. Those two budgets are false-timeout generators independent of this defect.

⛔ **Not applied: bash reads a script incrementally while executing it and you are running
`run_test.sh` right now.** This lands with the queued baton-beat fix for the same file, the moment
custody returns.


---

## 2e. ⛔⛔ A1.1's METHOD WAS NOT BUILDABLE — CORRECTED BEFORE YOU REACH IT

**Read this before you build anything for A1.1. Task «#127» has been corrected; do not work from
memory of the earlier text.**

The task asked for **"all sixteen channels captured in 16-pin mode"** with **"NO CARD SEATED"**, and
pre-registered transition counts of **exactly 17, 23, 31, 41**. ⛔ **That combination cannot be
built**, and `SD_bus_capture.spin2` enforces the reason at compile time (`:317`):

| arm | card | capture | measures |
|---|---|---|---|
| `-D HARNESS_CONTINUITY` | ⛔ **socket EMPTY** | **none at all** | **levels**, one driven pin at a time |
| `-D CERTIFY_ROUTING` | **card REQUIRED** | 16-pin at base 48 | pad vs source, within-capture |

They are **mutually exclusive**, and neither one alone is what the task described. ⚠ **The
dangerous case is silent:** building `CERTIFY_ROUTING` by itself against an empty socket compiles
clean, then dies at `initCardOnly` — costing the seating with nothing learned.

**A1.1 is `-D HARNESS_CONTINUITY`, and nothing else.** It is the only arm that can drive **P58**,
because with no card seated MISO has no other owner. Discrimination comes from **which pad follows
which driven source**, not from a transition count — which separates a swap, an open, a short and a
wrong-pad landing just as completely.

⭐ **Report the P54 negative control as its own line, not just the four positives.** P54 has no
mirror wire and must move no pad at all; that control is what catches an inverted or always-true
test. A result that lists four passes and omits the control has not certified anything.

⭐ **Gate G2 needs BOTH arms.** This one is the empty-socket half; the seated-card half is
`CERTIFY_ROUTING` and belongs to **A2.3**, not here. Do not try to satisfy G2 in one seating.

---

## 2f. ✅ THE INSTRUMENT'S MUTENESS IS DIAGNOSED AND A1.1 IS UNBLOCKED — `42b0caa` CROSSED THE DEBUG CAP

**Answering the one question you handed over** (*"Which commit is not the bench's to say"*). It is
**`42b0caa`**, *"A four-wire harness was fitted, and the capture vehicle could still only watch one
channel."*

**Cause: the 16 KB DEBUG data cap.** `debug()` **format strings** are counted against it; DAT
strings are not. Over the cap the debug subsystem is dead at load, so **nothing prints — not even
the first banner before `waitms(50)`**, which is exactly what you observed.

Measured in the container by compiling each commit twice, without `-d` and with it; the difference
**is** the DEBUG data:

| commit | DEBUG data | vs 16_384 |
|---|---|---|
| `c9914e1` — last version that ran, 2026-08-26 | **14_370** | ✅ under by 2_014 |
| **`42b0caa`** — the four-wire rework | **17_821** | ⛔ **OVER by 1_437** |
| `2168ea9` | 17_821 | ⛔ over |
| `babd272` | 18_077 | ⛔ over by 1_693 |

⭐ **Your three arm sizes reproduce exactly** — 370_397 / 374_527 / 373_860 — so this is the same
build you ran, not a container artifact. Every mechanical exclusion you made was correct; the cap is
simply not visible from any of them, because **the compiler emits no error and no warning**.

### ✅ WHAT IS FIXED — A1.1 ONLY

126 `debug()` statements in nine **capture-path-only** methods are now gated behind
`#ifndef HARNESS_CONTINUITY`: `seamCensus`, `analysisSelfTest`, `reportWindowPlacement`,
`launchDelayAuto`, `measureLaunchDelay`, `reportStageStall`, `crossCheckReducer`,
`decodeTransaction`, `reportChannelLiveness`. Verified none is reachable from the continuity path.
⭐ **Nothing was deleted — 252 insertions, zero deletions**, per the standing rule that diagnostics
get *gated*, never removed.

| arm | before | after |
|---|---|---|
| **`-D HARNESS_CONTINUITY`** | 20_483 ⛔ over by 4_099 | ✅ **11_811 — under by 4_573** |

**A1.1 IS RUNNABLE. Please run it.** Task «#127» carries the corrected method — it is
`-D HARNESS_CONTINUITY` and nothing else, and the **P54 negative control gets its own reported
line**.

### ⛔ WHAT IS *NOT* FIXED — EVERY CAPTURE ARM IS STILL OVER

| arm | DEBUG data | vs cap |
|---|---|---|
| (no define) | 18_077 | ⛔ over by 1_693 |
| `-D CERTIFY_ROUTING` | 19_268 | ⛔ over by 2_884 |
| `-D WRONG_BASE` | 18_511 | ⛔ over by 2_127 |
| `-D G9_COUNTER` | 19_635 | ⛔ over by 3_251 |

⛔ **A2.2 / A2.3 / A2.4 / A2.5 remain blocked**, and a capture arm run today would be mute exactly as
before. That reduction is a deliberate design decision about which diagnostics belong to which arm —
container work, not a quick trim — and it is the next thing I take up. **Do not attempt a capture
arm until this table reads green.**

### ⚠ AND IT IS A GATE WE DO NOT HAVE

Nothing in the build or the harness detects this. The compiler is silent, the binary is produced,
the sizes look plausible, and the failure appears only as a mute board — which reads identically to
dead hardware. ⭐ **This is cheap to make impossible:** the check is two compiles and a subtraction,
which is precisely what produced the table above. Punch-listed HIGH as a `check_debug_cap.sh` gate
over every arm of every debug-carrying vehicle.

---

## 2g. ▶ RUN THIS UNATTENDED — THE WIRES-OFF LIMB. One command, no card change, no supervision.

**Stephen's design, 2026-08-28:** *"We don't know if the regression failures you've been seeing are
caused by the flying wires we have on the board. I propose that we disconnect one end of the wires
at the landing pads. You run a sample of regression tests, one or two of which were showing the
failures, not all of them."*

⛔ **PRECONDITION — CONFIRM BEFORE YOU START:** one end of all four flying wires is **disconnected
at the landing pads**. If they are still fitted, this is the WIRES-ON limb — run it anyway and label
it `wires-on`, because we do not have that rate either, but say plainly which limb you ran.

⛔ **Card: whatever is already seated. Do not change it.** This limb needs no actuation.

```bash
cd tools
./run_stall_rate.sh 0 wires-off
```

It loops `multicog` (45 s budget) and `cogcwd` (45 s budget) until stopped, writing one row per run
to `tools/logs/stall_rate_wires-off_<stamp>.tsv` **after every single run**, so a Ctrl-C or a killed
session still leaves a usable result. It beats the baton while it runs.

### ⭐ WHY THESE TWO SUITES, AND WHY REPEATED

**Repetition is the whole design, because the fault is INTERMITTENT.** D1 already showed
`read_write` timing out at 91 s and 300 s and then passing 49/0 in 66 s; `seek` hung in a sweep and
passed standalone; `stress` passed in a sweep three times and then hung standalone. ⛔ **A single
clean run therefore proves nothing about the wires** — a pass is the ordinary outcome even with the
wires fitted. Only a RATE is comparable.

Observed failure rates on 2026-08-27, which is why these two: **`multicog` 3 of 4** and **`cogcwd`
2 of 3**. They also carry the shortest budgets (45 s), so they yield the most information per minute
— roughly 40–100 cycles an hour rather than a dozen.

### HARVEST

The tally file is the deliverable. Per row: cycle, suite, PASS / STALL / INFRA, elapsed seconds,
whether the transcript went binary, and the last test reached. The script prints a running count
after every cycle, so the answer is readable at any moment without waiting for the end.

⚠ **`INFRA` is not a stall** — it means the run produced no scored output at all (a download or
startup failure) and is classified separately on purpose. Do not fold it into the stall count.

### ⛔ WHAT THIS CAN AND CANNOT SETTLE

- **A failure rate with the wires off that matches 2026-08-27's rate ⇒ the wires are EXONERATED.**
  That is the outcome A1.1 already predicts, since it certified all four stubs with a live P54
  negative control, and 8 of 9 suites reproduced the arm-1 baseline over the fitted harness.
- **A rate that drops to near zero with the wires off ⇒ the wires ARE implicated**, and every
  regression result taken since the harness was fitted needs re-reading.
- ⛔ **A handful of clean runs settles NOTHING.** At the observed ~70% rate, ten cycles with no
  failure would be surprising; two or three clean cycles would not be. Let it run.

---

## 2h. ▶ WIRES-LIFTED PROOF — forensics, then format, then read/write incl. HIGH SPEED

**Wires are LIFTED and stay lifted for all of this.** Card is the seated one, MBR zeroed.
Three steps, in order. Total bench time: minutes.

### STEP 1 — two minutes of forensics, READ-ONLY, before the card is formatted

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_dump_mbr_vbr.spin2 -t 60
```

⭐ Read-only and mount-free (`initCardOnly` + `readSectorRaw`); **0 write calls**, so it is safe on
the damaged volume and cannot repeat the `fsck` hazard you correctly avoided.

**The one fork worth resolving before we lose the evidence:**

| sector 0 reads as | means | consequence |
|---|---|---|
| **all $00**, a clean 512 bytes | something wrote **512 bytes of zeros to LBA 0** | ⛔ a real driver question — neither `multicog` nor `cogcwd` has any reason to touch LBA 0 |
| **partial / garbage / half-old-data** | an **interrupted** write | ✅ fully explained by the reset, thread closes |

**Also harvest:** whether the VBR and the FAT32 **backup** VBR survive. Damage confined to exactly
one sector is the reset-during-program signature; damage spanning an erase block is not.

⚠ **Why this is worth two minutes and not more:** Stephen's call stands — *"an abort of our own
process is an exceptional condition, that's not a normal condition."* The timeout does not kill the
P2; `pnut-term-ts` merely stops listening, and it is the **next download** that resets the board,
mid-program. A user's hung cog cannot do that. This step exists only to confirm the mechanism, not
to reopen the question.

### STEP 2 — format, and go

Formatting is authorised on this card. Reformat to a clean FAT32 baseline and confirm it mounts.

### STEP 3 — THE ACTUAL PROOF: read/write works over the lifted wires, at BOTH speeds

**Normal arm** — short, exercises mount + read + write + verify:

```bash
./run_test.sh ../src/regression-tests/SD_RT_write_integrity_tests.spin2 -t 60
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2 -t 150
```

⚠ `mount` gets **150 s, not 120** — it has run 119.9 s healthy against a 120 s budget, which is
0.1 s of margin and a false-timeout generator independent of anything electrical.

**High-speed arm** — ⭐ **this is the limb the sprint plan calls most likely to expose a rig effect,
and it has never been run:**

```bash
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D HIGH_SPEED -t 180
```

⭐ **`SD_performance_benchmark.spin2` is the ONLY vehicle in the tree carrying a `HIGH_SPEED` path**
(`:252`). The earlier change request to plumb `HIGH_SPEED` through eight regression suites is
**withdrawn as unnecessary** — this is the better instrument anyway, because it reports
**throughput**, and a stub that loads the bus degrades throughput long before it breaks a test. A
pass/fail column cannot see a margin loss; a KB/s number can.

**HARVEST across all three:** pass/fail, **negotiated rate**, **throughput in KB/s**, CRC retry and
mismatch counters, and wall duration. Compare throughput against any archived benchmark figure on
this card.

⛔ **Do NOT run `run_stall_rate.sh`.** It was repaired after scoring 3019 mount failures as PASS,
and its repairs have not been exercised on hardware. It is not part of this step.

---

## 2i. ▶ THE WIRE COMPARISON — one short mix, run in BOTH conditions, same card

**Stephen, 2026-08-28:** *"I think we're trying to figure out if wires on the landing area or wires
off the landing area interfere with the short regression test that does reads, writes, mounts, and
high-speed writes. I'd like to find a test mix that does that but is short. I would like to run that
same mix for both conditions."* Plus: *"If this card doesn't support high-speed writes, let's switch
to a card that does."*

⭐ **Feasible. ~90 seconds per limb, ~3 minutes total plus one wire actuation.**

### THE MIX — two vehicles, and between them they cover all four things asked for

| # | vehicle | measured runtime | covers |
|---|---|---|---|
| 1 | `src/UTILS/SD_performance_benchmark.spin2` **`-D HIGH_SPEED`** | **22–24 s** | mount · raw read · raw **write** (512 B / 4 KB / 32 KB) · **high-speed negotiation and high-speed writes** · **throughput in KB/s** |
| 2 | `src/regression-tests/SD_RT_write_integrity_tests.spin2` | ~6 s, 8 tests | that written data is **correct**, which a throughput number cannot see |

⭐ **The benchmark negotiates CMD6 high speed BEFORE any measurement** (`:252-256`), so every number
it reports is taken at the faster clock — this is genuinely the high-speed-write arm, not a
normal-speed run with a label.

⭐⭐ **It is also the best wire probe we have, because it reports THROUGHPUT.** A stub that loads the
bus costs timing margin long before it costs a pass, and a pass/fail column cannot see that. A KB/s
figure can. High speed is also where a stub bites hardest — 43.75 MHz against 25 MHz.

### ⭐ THE CARD QUESTION ANSWERS ITSELF IN RUN 1 — do not pre-judge it

The benchmark reports **`hs_ok` / `hs_declined` / `hs_failed`** (`:735-739`). So the first run tells
us whether the seated card qualifies.

- **`hs_ok`** → carry on, both limbs on this card.
- **`hs_declined` or `hs_failed`** → ⛔ **STOP and swap to `Lexar A1 V30 U3 64GB red-body,
  PSN `$3354_9024`** — the sprint plan's *"the negotiator, 43.75 MHz"*, confirmed in the 2026-08-24
  census at `hs_ok=1 hs_active=1 hs_hz=43750000`. Then **restart BOTH limbs** on it.

### THE PROCEDURE

```bash
cd tools
# 0. FORMAT the seated card first -- its MBR is zeroed and it will not mount.
#    (Formatting is authorised on this card; its evidence has been extracted.)

# 1. LIMB A -- WIRES OFF (as the rig stands now). Three repeats of each.
for i in 1 2 3; do
  ./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D HIGH_SPEED -t 120
  ./run_test.sh ../src/regression-tests/SD_RT_write_integrity_tests.spin2 -t 60
done

# 2. Stephen reconnects the four wires at the landing pads.

# 3. LIMB B -- WIRES ON. IDENTICAL commands, identical order, same card.
```

⚠ **Three repeats, not one, and this is not padding.** These suites are intermittent — `stress`
passed three times and then hung; `read_write` timed out twice and then passed 49/0. **A single run
that differs between limbs is not a wire effect, it is noise**, and we have already been burned by
reading one run as a result.

### ⛔ THE CONTROL — hold everything else still

**Same card, same mix, same order, same budgets, both limbs.** The previous wires-off limb was
uninterpretable precisely because card, context and n all moved together with the wires. If the card
has to be swapped for high-speed support, swap it **before limb A** and run both limbs on the new
card — never one limb each.

### HARVEST, per run

**Negotiated rate**, the `hs_*` outcome tag, **throughput KB/s for every read and write size**, CRC
retry and mismatch counters, pass/fail, and wall duration. The comparison that matters is
**throughput limb A vs limb B**, not pass/fail — a clean pass in both limbs with a throughput drop
in limb B is still a wire effect, and it is the outcome the pass/fail column would hide.

⭐ **New this run:** `debugGetWriteRefusedCount()` must read **0**. Non-zero means the driver
computed a write destination below the volume boot sector — the metadata-region floor added in
`410e20e` — and that is a stop-and-report, not a wire question.

---

## 2j. ▶ RE-CERTIFY THE WIRING — A1.1 again, CARD OUT. Then hand back.

**Stephen, 2026-08-28:** *"last check then before we move to instrument ... recertify the wiring,
open, proper landing pads with card out ... it should ask for card out, run test and then handback."*

⭐ **Why this is not redundant.** A1.1 passed earlier tonight (`7e9d816`) — but **the wires have
been physically handled twice since**: lifted at the landing pads for §2i limb A, then refitted for
limb B. A routing certification describes the wiring as it was when measured, and this wiring is not
that wiring. §2i's throughput result rests on limb B's connections actually being what we think.

### ⛔ FIRST — ASK STEPHEN TO REMOVE THE CARD, AND WAIT FOR HIM

The socket must be **EMPTY**. This arm drives **P58 (MISO)**, which only has no other owner when
nothing is seated. ⛔ Do not run it with a card in: the P2 and the card would drive the same line.

⚠ Asking for the card change is the bench's own call to make — the container names cards in the
sheet and never instructs the operator directly. Ask, wait, confirm the socket is empty, then run.

### THE RUN — one build arm, and nothing else

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D HARNESS_CONTINUITY -t 120
```

⛔ **`-D HARNESS_CONTINUITY` ONLY.** It is compile-time mutually exclusive with `CERTIFY_ROUTING`,
every capture arm, and `G9_COUNTER` (`SD_bus_capture.spin2:317`). See §2e — the original A1.1 method
text asked for a build that cannot exist.

✅ **The DEBUG-cap blackout is fixed and this arm now has room:** 10_374 bytes against the 16_384
cap, 6_010 free (`tools/check_debug_cap.sh`). It printed 12_053 bytes on its last run, so a mute
board this time is a real finding, not the old failure.

✅ **The driver moved to `410e20e` this session, and it does not matter here** — this arm touches no
card, mounts nothing, and drives pins directly. Recording it so the SHA difference is not mistaken
for a variable.

### WHAT MUST COME BACK — the same four, plus the control on its own line

| source | drives | must follow | others must stay quiet |
|---|---|---|---|
| P58 (MISO) | both levels | **P48** | ✅ |
| P59 (MOSI) | both levels | **P49** | ✅ |
| P60 (CS) | both levels | **P50** | ✅ |
| P61 (SCK) | both levels | **P51** | ✅ |

⭐ **P54 is the negative control and gets its OWN reported line.** It has no mirror wire and must
move **no pad at all**. That control is what makes the four positives non-vacuous — it proves the
rig can report a missing wire. **A result listing four passes and omitting the control has not
certified anything.**

Also report the evaluator's own self-test (9 hand-built verdicts, failure cases included) — it must
reach all nine before the rig is pointed at hardware.

### ⛔ COMPARE AGAINST THE EARLIER PASS, FIELD FOR FIELD

`7e9d816` recorded: all four stubs following their mapped pad at both levels with the other three
quiet, P54 driving nothing anywhere, self-test 9/9. **Anything that differs is a wire that moved
during the §2i handling**, and it retro-invalidates §2i's throughput comparison — say so plainly
rather than re-passing it.

### THEN HAND BACK

⛔ **Do not continue into A2.** Hand the baton back to the container with the four channel results,
the P54 control line, and the self-test count. The instrument work is next and it is the
container's.

---

## 2k. ▶ RE-RUN §2j — the evidence is back. Socket is still empty. Then hand back.

**Your 2j verdict stands; this is about the record, not the result.** You re-certified the wiring and
then told us the fields to certify it against were gone. They are back — `efbce4f`.

**What I broke and fixed:** `reportStub` is called from `runStubTest`, which IS this arm — not the
capture path. My `d630162` gated it behind `NO_CAPTURE` and `RPT_STUB`, which removed the
continuity arm's own per-channel evidence from the only arm that produces it, **including the line
that reads "THIS PIN IS A FINDING"** — a failure limb, gated out of the arm that reaches it.

Seven guards removed. Verified in the **preprocessed** `HARNESS_CONTINUITY` build, not assumed:
`tgFollowed`, `tgQuiet`, `tgWrongPad`, `tgInverted`, `tgSilent`, `padTag` and the finding line are
all present again. Cost **355 bytes**; the arm has **5_655 free** — your point exactly, the cut was
never needed.

### THE RUN — identical to §2j, socket still empty, no actuation needed

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D HARNESS_CONTINUITY -t 120
```

⛔ **Confirm the socket is still empty before starting.** If a card went back in, ask for it out
again — this arm drives P58 and only an empty socket leaves that line unowned.

### WHAT MUST COME BACK — the fields §2j could not give

| expected | count |
|---|---|
| `FOLLOWED   <<< the mapped pad` | **4** — one per source pin |
| `quiet, as it must be` | **16** |
| per-channel PASS verdicts | **4** |
| **P54 hardware negative control, its own line** | **1** |
| evaluator self-test | **9/9** |

⭐ **This becomes the baseline a future re-certification diffs against** — which is the whole reason
for the re-run. §2j's log was 8_297 bytes against the earlier 12_053; expect it back near 12_053.

⚠ If any field is still missing, the guard removal was incomplete — report the field and its count
rather than passing on the verdict alone. **A pass whose evidence cannot be shown is what we are
fixing.**

### THEN HAND BACK

Do not continue into A2. The instrument work is the container's.

---

## 3a. ▶ A2.2 + A2.3 — INSTRUMENT FIRST LIGHT, and mirror-equals-direct. Task «#129».

✅ **A1 IS CLOSED.** A1.1 certified the routing; §2i measured the stubs as non-affecting at
43.75 MHz on one card; §2k re-certified after the lift/refit and diffed **field-for-field identical**
to `7e9d816` — same driven pins, same HIGH/LOW on all four pads, same verdicts, log byte-for-byte
12_053. The instrument's own arms are all under the DEBUG cap. **A2 may begin.**

### ⛔ FIRST — ASK STEPHEN TO SEAT THE CONTINUITY CONTROL

**Card: `Gigastone Camera Plus 64GB`, PSN `$0000_0F14`** — the continuity control, and the card §2i
and §2k both ran against. The socket is currently empty. Ask, wait, confirm.

### A2.2 — FIRST LIGHT. Does the instrument see the bus at all?

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -t 180
```

**HARVEST:** all four channels' edge counts, the CS-anchored running budget, and the first real
transaction. This is the plain capture arm — 15_141 bytes of DEBUG data against the 16_384 cap,
1_243 free, so it will print.

### A2.3 — the 16-pin certification: MISO MIRROR vs MISO DIRECT

```bash
# RETIRED 2026-08-28 -- CERTIFY_ROUTING NO LONGER EXISTS. Passing it builds the
# DEFAULT ARM SILENTLY: an ordinary capture that looks like a certification pass.
# ./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D CERTIFY_ROUTING -t 180
```

⚠ **This arm is THIN: 15_531 against the cap, only 853 bytes free.** It builds and prints today.
Do not add `-D VERBOSE` or any extra `-D RPT_*` to it without re-running
`tools/check_debug_cap.sh` first — the failure mode is a silent mute board.

**What it settles:** whether the mirror reports what the WIRE does rather than what the TAP does —
the first direct observation of smart-pin behaviour on MISO.

⚠ **Section 15.3 caveat binds here.** The mirror taps the **P2 end** of the wire, so it shows what
the line is doing, **not** what our MISO pin's own configuration makes it report. ⛔ Do not
over-read a mirror agreement as settling a pin-configuration question.

### ⭐⭐ THE CONTINUITY GATE — and one thing has changed since it was pre-registered

**Pre-registered: `$0000_0F14`'s M1 is 10.000 sysclks with ZERO spread.** If that does not
reproduce, something in the rig or the driver moved and **no other number from this seating is
trustworthy until it is explained.**

⚠ **The driver DID move this session — `d5ee20b` → `410e20e`.** Before you read a M1 miss as a rig
fault, note what those two changes actually touch:

| change | path |
|---|---|
| `freeClusterChain` sub-`ROOT_CLUSTER` link refusal | FAT **free** path |
| `writeSector` metadata-region floor | **write** path, one comparison before the transfer |

⭐ **Neither is in `readSector`'s timing**, and M1 is a read-path launch delay (SCK → MISO). So M1
**should still reproduce at 10.000 with zero spread** — and if it does not, that is a REAL finding
about the rig, not an artifact of the driver edit. Stated in advance so the answer is not
retro-fitted to whichever way it comes out.

⭐ **Also new and free:** `debugGetWriteRefusedCount()` now has a caller (`v180_contract`, `82d6d4b`),
so the metadata floor is finally observable. It is not exercised by these two runs, but any suite
run this seating should show it at **0**.

### THEN HAND BACK

Hand back with both results. **Do not proceed to A2.4/A2.5** (whole-transaction depth) — that needs
the position-stamped-sector fixture and a formattable card, and it is a separate seating.

---

## 3b. ▶ RE-RUN A2.2 + A2.3 — the reducer is exonerated; the loop was walking backwards

**Your self-test call was correct and it earned its place.** It stopped the run before a single
number was produced, which is exactly what the protected block exists for.

### THE CAUSE — and the reducer never invented anything

`reducedCountRises` reads `repeat evtIdx from 1 to capCtl[CTL_EVENTS] - 1`. On a constant capture
`CTL_EVENTS` is 1, so that is **`from 1 to 0`** — and ⛔ **Spin2 derives loop direction from the
operands.** P2KB `p2kbSpin2Repeat`: *"FROM/TO automatically determines direction."* It does not
skip. It iterates **1, then 0**, reading `capEvents[1]` — a slot never written. **The invented edge
was stale memory, not the reducer.**

⭐ **Swept as a class, not an instance.** Four loops share the shape, and two of them produce
certification evidence:

| line | method | produces |
|---|---|---|
| 2048 | `censusWalk` | ⭐ **G1's rise count** |
| 2600 | `reducedCountEvents` | event totals |
| 2616 | `reducedCountRises` | the limb-2 failure |
| 2661 | `decodeStream` | ⭐ **G5's decode** |

All four now stop before the loop when there are fewer than two events. Fixed in `d0a4383`; both
capture arms build; the cap is unchanged on all five arms.

### ⚠ THE HANG — a prediction, not a claim

I did **not** find a separate fault for it, and `finish()` looks sound (it emits `END_SESSION`
unconditionally, and `cardOpened` is FALSE at that point so it never touches a card API).

⭐ **The likely mechanism is the same bug.** With `events == 0`, `from 1 to events - 1` is
`from 1 to -1`, which walks **1, 0, −1** — an **out-of-bounds read at `capEvents[-1]`**. That is
enough to corrupt state and hang.

⛔ **Stated as a prediction because it is one.** If the hang persists after `d0a4383`, it is a
second, independent fault and I want it reported as such rather than folded into this one.

### THE RUN — same two, same card, socket already loaded

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -t 180                    # A2.2 first light
# RETIRED 2026-08-28 -- CERTIFY_ROUTING NO LONGER EXISTS, and A2.3 was withdrawn.
# Passing the flag builds the DEFAULT ARM SILENTLY. G3 is closed; see plan 11.1.
# ./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D CERTIFY_ROUTING -t 180
```

**Expected first:** the self-test passes **both** limbs — limb 2 reading `1 event, 0 rises,
painter 0 changes`. If limb 2 still fails, stop and report; nothing downstream is trustworthy.

Then everything §3a asked for and could not reach: four channels' edge counts, the CS-anchored
running budget, the first real transaction, and MISO mirror vs direct. **The M1 gate becomes
evaluable again** — pre-registered 10.000 sysclks, zero spread, and the driver's two changes are in
the FAT-free and write paths while M1 is a read-path launch delay.

### ✅ AND YOUR SECOND FINDING IS FIXED

`check_debug_cap.sh` called `timeout`(1), which macOS does not have, so every arm scored
COMPILE_FAIL and the gate failed **unconditionally** — reporting nothing while looking like it was
checking. It now uses `timeout`, falls back to `gtimeout`, and runs bare otherwise; the bare branch
is verified rather than assumed. ⭐ **Your hand measurements matched mine exactly**, which is what
established the cap was never the A2 blocker.

---

## 3f. ⛔⛔ A2.3's METHOD IS WRONG AT THE ROOT — 16-pin capture DEFEATS THE HARNESS

**Stephen, 2026-08-28:** *"why are you capturing more than the landing pads site? the edge card pins
can't see all the traffic"* — and then the one that settles it: *"you'll lose streamer traffic if
you capture the edge card pins."*

**He is right, and it inverts the design rationale rather than merely trimming it.**

### THE FOUR PADS ARE ALREADY FULLY CAPTURED BY THE ARM THAT WORKS

`base 48, 8 pins, P48..P55`. The landing pads are **P48, P49, P50, P51** — every mirror is inside
the 8-pin plain arm, the one that completed end-to-end in 8 s with a full gate ledger. Bits 4..7
(P52..P55) are undriven and masked out of every reduction.

⭐ **The ONLY thing 16-pin adds is the sources P58..P61.** That is the entire reason the window
spans P48..P63 — and therefore the entire reason it contains **P62, the debug TX**.

### ⛔ AND CAPTURING THE SOURCES PERTURBS WHAT IT MEASURES

`micro_sd_fat32_fs.spin2` hands those pins to its own streamer for every bulk transfer: `readSector`
**disables the MISO smart pin so the streamer can read the pin directly**, and `writeSector`
disables MOSI for the duration of the burst. Those four pins are the driver's streamer's exclusive
working set during exactly the transaction we are trying to observe.

⭐⭐ **So the 16-pin arm is SELF-DEFEATING.** It disturbs the bus — which is precisely the property
A1.1 certified and A1.2 measured the mirrors as NOT having. **The four-wire harness exists so that
we never have to look at the P2's own pins**: resistor-isolated taps on landing pads, passive by
construction. Capturing the sources throws that away and reintroduces the perturbation the whole rig
was built to remove.

⚠ **And §15.3 already said the differential was weak.** The mirror taps the **P2 end** of the wire,
so it shows what the line is doing, **not** what our MISO pin's own configuration makes it report.
For MISO the source is an *input*; what it "sees" is the very thing the caveat says the comparison
cannot speak to. The within-capture differential was buying little, at the cost of the debug TX.

### THE RE-SCOPE

| leg | how |
|---|---|
| **mirror** | ✅ **already captured** — 8-pin at base 48, proven working |
| **direct** | ⛔ **NOT by capturing the source pins.** Take it separately: a cross-capture comparison with the drift caveat stated, or the **G9 silicon counter**, which can observe P51 directly (P52/P53/P54 are the only pins that can, and all three are inside the 8-pin window) |

⛔ **G3 as originally specified — mirror vs direct as a within-capture differential — is WITHDRAWN.**
It cannot be taken without perturbing the bus. Anything that replaces it must not touch P58..P61.

### `-D WIDE_AT_40` — still worth its 3 minutes, but DEMOTED

It is 16-pin at base 40, so it does **not** touch the edge-card pins and does **not** have this
problem. It still answers whether 16-pin mode is viable at all, which matters for future design.
⛔ But it is no longer on the critical path, and it certifies nothing.

---

## 3g. ▶ WIRING SHAKEOUT AFTER THE V2 RE-LAND — card OUT, then hand back

**Stephen re-landed the mirrors 2026-08-28.** New map, uniform offset **−8**, order preserved:

| source | lands on | ADC domain | watcher |
|---|---|---|---|
| P58 MISO | **P50** | bottom (P48–P51) | P47 at +3 — ⭐ **outside the window** |
| P59 MOSI | **P51** | bottom — **same as MISO**, correlated | — |
| P60 CS | **P52** | top (P52–P55) | — |
| P61 SCK | **P53** | top | P56 at −3 — ⭐ **outside the window** |

**Why this map** (all three constraints at once): the uniform −8 keeps `MIRROR_OFFSET` a single
constant; MISO+MOSI stay together in one ADC power domain, which is the pair with level questions
(B4's float window, B4's drive strength) while CS and SCK have none; and centring the mirrors at
P50–P53 puts a smart-pin watcher **outside** the P48–P55 capture window on **both** ends. ⭐ A
watcher needs no wire — neighbour observation is internal to the P2 — so G9 can finally take a
counter and a control without consuming a capture channel, which is what makes it usable as the
independent cross-check on G1.

### ⛔ FIRST — ASK STEPHEN TO CONFIRM THE CARD IS OUT

Socket **EMPTY**. This arm drives P58, and only an empty socket leaves MISO unowned.

### THE RUN

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D HARNESS_CONTINUITY -t 120
```

### ⭐ WHAT MUST COME BACK — this is the whole point of the run

| driven source | must be followed by | others must stay quiet |
|---|---|---|
| P58 | **P50** | ✅ |
| P59 | **P51** | ✅ |
| P60 | **P52** | ✅ |
| P61 | **P53** | ✅ |

Plus **`FOLLOWED` ×4**, **`quiet, as it must be` ×16**, per-channel PASS ×4, the **P54 negative
control on its own line** (still free under V2 — must move nothing), and self-test **9/9**.

⛔ **A mismatch here is a MIS-LANDED WIRE, not a software fault** — the software's expectation is
derived from `MIRROR_OFFSET = 8`, and the run is what proves the board agrees. Report which source
followed which pad rather than a bare FAIL; the verdicts name the repair by design.

⚠ **Do not diff this against §2k's baseline.** That baseline is the V1 map (P48–P51) and is now
superseded — a field-for-field difference is EXPECTED and is the point. This run becomes the new
baseline.

### THEN HAND BACK

Do not continue. If the map verifies, we are clear on all fronts and the next moves are A2.4's
window work and the G9-alongside-capture cross-check the re-land just enabled.

---

## ⛔⛔ NEXT BENCH RUN — A2.2 UNDER V2, WITH `-D RPT_REDUCE`. The capture is delivering 1/7 of its declared depth. (2026-08-28)

**Session 115 flagged the 93 µs figure as stale. It is not — it is live, measured, and it is the
biggest open defect on the harness.** The container checked it against the transcript it came from
and the check came out the other way. Both figures below are printed by the **same** A2.2 run
(`tools/logs/SD_bus_capture_260828-000412.log`):

```
header : window = 229_376 sysclks (655 us)      <- the buffer's CAPACITY
WINDOW PLACEMENT:
  transaction  : 227_048 sysclks (648 us)
  capture      :  32_864 sysclks  (93 us)       <- what the capture ACTUALLY did, GETCT-stamped
  closed -186_012 sysclks after the transaction ended.
  *** THE CAPTURE CLOSED BEFORE THE TRANSACTION FINISHED. ***
```

**32_864 / 227_048 = 14.5 %** — exactly the *"8.8–14 % coverage"* the campaign routes on. The
header line is capacity; the placement block is delivery; they disagree by **7.000×**
(`229_376 / 32_768 = 7.000`, and 32_864 is 32_768 plus ~96 of stamping overhead).

⛔ **G1 IS NOT EVIDENCE ABOUT THE DRIVER UNTIL THIS IS SETTLED.** Its 144-vs-4_736 was taken through
a window holding 14.5 % of the read — the command and the token-polling preamble and nothing else,
which is exactly what the decode showed (18 bytes: CMD17, R1 `$00`, then `$FF` polling). Do not
plan around G1 as a driver finding yet.

### ⭐ THE INSTRUMENT NOW CATCHES THIS ITSELF — no flag to remember

**The number that proves the shortfall was already being computed and was switched off.** The
capture cog stores `GETPTR - pBuf` — the bytes the FIFO actually wrote — and `reportReduction()`
compared it against the requested count *behind `-D RPT_REDUCE`*, under a printed disclaimer that
it was **"a diagnostic, not a gate."** Three captures then ran at 1/7 depth and nothing refused.

Changed in the container this round:

- **`FIFO endptr` prints on every capture arm**, ungated, beside what the arm asked for.
- **A shortfall beyond one 64-byte FIFO block is a REFUSAL**, with a block naming the ratio.
- ⭐⭐ **G1 is now recorded `NOT-TESTED` when the capture was short, not `FAIL`.** G1 asks whether
  the bus carried 4_736 rises; a window holding a fraction of the transaction cannot answer that
  either way, and reporting the shortfall as a rise-count FAIL is **how 144-versus-4_736 got carried
  as a driver finding for three sessions.** The ledger already separates NOT-TESTED from PASS — that
  separation is the whole reason it exists.

### THE RUN

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2
```

Card seated, ordinary read arm, **on Gigastone Camera Plus 64GB `$0000_0F14`** (the continuity
control). This is also the **first V2 capture**: A1.1 has certified the wiring, so a capture on this
map is interpretable, and no V2 capture baseline exists yet.

**HARVEST — `FIFO endptr`, and it settles the whole question:**

| `FIFO endptr` reads | conclusion | what happens next |
|---|---|---|
| ≈ **229_376** | the streamer wrote the whole buffer | `T1 − T0` is mis-measured; the defect is in the *timing*, and the captured data may have been good all along |
| ≈ **32_768** | the streamer genuinely stopped at 2^15 samples | the defect is the *depth*, and it is upstream of **every** gate |

Add `-D RPT_REDUCE` if you also want `events : N of 20_480 slots` and the `stage` value; the depth
gate itself no longer needs it.

### ⭐⭐⭐ LEADING CANDIDATE, FROM STEPHEN: `$FFFF` MAY MEAN *CONTINUOUS*, NOT 65_535

Stephen, 2026-08-28: *"`$FFFF` is unrestricted count of transfers thru streamer, use new command or
`XSTOP` to stop the streamer."*

⛔ **If that is right, `CAP_CHUNK_MAX = 65_535` is exactly the wrong constant — it IS `$FFFF`.**
`FLE chunkCnt, ##CAP_CHUNK_MAX` clamps to `$FFFF` on every chunk where `remaining >= 65_535`, so the
first `XINIT` would be issued **continuous** rather than for 65_535 samples — and **this file never
issues `XSTOP` anywhere** (grep: zero occurrences).

It also predicts the hangs. A continuous command has no final NCO rollover, so the `XCONT` after it
can never execute and the *second* `XCONT` stalls forever (`p2kbPasm2Xcont`: *"Stalls until command
buffer is empty if the buffer is full"*). ⭐ **There are unexplained hangs on this file** — the
23:48 run, `CERTIFY_ROUTING`, and `WIDE_AT_40` — and the P62 theory was retired without accounting
for them.

⛔ **TWO OF OUR OWN OBSERVATIONS CUT AGAINST IT**, which is why it is a candidate and not a verdict:
the **guard stayed intact** on every completing run (a continuous capture should have run past the
229_376-byte buffer into the 64 sentinel bytes), and the **read arms completed** — reaching
`WAITXFI`, stamping T1, writing endptr and reducing — which a stalled chain would not.

⭐ **P2KB does not carry this fact in either direction**, so it could not have been caught from the
KB alone: `p2kbPasm2Xinit` gives 16 bits and a worked 2047-long cap; `p2kbArchModesReference`
documents `D[31:28]` and `D[19:16]` and stops. Confirming it from the Silicon Doc is worth a P2KB
gap report.

⭐ **THE RUN BELOW DISCRIMINATES THIS TOO, unchanged.** A continuous first chunk shows as an endptr
at or beyond the buffer end **with a disturbed guard**; an early stop shows as ~32_768 with the guard
intact. Watch the `guard:` line and the endptr together.

⛔ **OTHER CANDIDATES — NONE ADOPTED, and the exactly-2^15 ceiling is the constraint they must all
meet.** The obvious suspect is a narrow count field: `CAP_CHUNK_MAX` is **65_535** on the reading
that the count is `D[15:0]`, and a ceiling at 32_768 is exactly *one bit* narrower.

⛔ **THE DOCS DO NOT SUPPORT THAT, AND THE LOOKUP HAS BEEN DONE — do not repeat it.** P2KB
`p2kbPasm2Xinit` states the count field is **16 bits**, and while it does warn that
*"byte/word/long-granularity modes may have different effective limits — verify against the Silicon
Doc streamer modes-reference for the specific mode,"* `p2kbArchModesReference` **carries no count
width at all**: it documents `D[31:28]` (mode) and `D[19:16]` (config) and stops there. So the
field-width theory is **unsupported**, not confirmed — which makes it weaker, and makes changing
`CAP_CHUNK_MAX` on the strength of it a guess.

⭐ **This is exactly why the run harvests `FIFO endptr` rather than a fix.** Settle whether the bytes
landed before deciding what to change; the remaining candidates (the chain never running, and a
mis-measured `T1 − T0`) are separated by that one number.

⭐ **`-D G9_COUNTER` can ride along in a second build if the seating allows** — the V2 re-land put
both watchers outside the capture window, so G9 can finally cross-check G1 in the same session. It
is worth taking, but it is **second**: a G9 cross-check of a gate whose window is 14 % of its subject
settles nothing.

### ⛔ DO NOT spend this seating on event-array levers

The event array is **not** a second constraint. For a whole read the bound is the protocol, not the
window: SCK contributes exactly 9_472 transitions (G1's known answer), MISO and MOSI ≤ 4_736 apiece,
CS 2 — **≤ 18_946 worst case against 20_480 slots**, with coincident changes merging and MOSI idle
through the data phase, so realistically ~12–14 K. **Fix the depth first**, and in particular **do
not halve the sample rate** — that would cost a factor of two in timing resolution on the
launch-delay measurement, the core number of the entire B-series, to buy headroom already present.

### Also fixed in the container this round

- **The doubled `$$` sigil**: six sites passed a literal `$` beside a `uhex_*` formatter, which
  carries its own (P2KB `p2kbSpin2DbgDebugFormattersHexadecimal`). All five arms re-checked, each
  8 bytes lighter, cap **PASS**.
- **`run_test.sh` now repairs NUL-laden logs in place** and records the repair *inside the log*.
  Detection already existed; what failed was durability — the warning went to a console that scrolls
  away while the artifact lives on, which is how the same class reached a third session.
  `SD_bus_capture_260827-235111.log` has been repaired retroactively (59 control bytes → `~`, 1:1,
  offsets unchanged) and now types as UTF-8 text, so the 23:48 hang is analysable on the bench host.

---

## ✅✅ SOLVED BEFORE THE RUN — `$FFFF` IS PERPETUAL, AND OUR CHUNK CONSTANT IS `$FFFF` (2026-08-28)

**Stephen supplied the missing semantics and the arithmetic closed immediately.** This is no longer
a discrimination; the run below becomes a **confirmation against pre-registered numbers.**

> *"A perpetual command is the third case. A command issued with the maximal count `$FFFF` runs
> without decrementing its counter, so it never reaches a final rollover to wait for. A buffered
> `XZERO`/`XCONT` behind one waits only for the **next NCO rollover** and then takes over — one
> rollover, not the remainder of a transfer."*

### The mechanism, end to end

`CAP_CHUNK_MAX = 65_535`, which **is `$FFFF`**. `FLE chunkCnt, ##CAP_CHUNK_MAX` therefore clamps to
the perpetual encoding on every chunk where `remaining >= 65_535`. For a 229_376-sample request the
chain becomes:

| command | count issued | what actually happens |
|---|---|---|
| `XINIT` | `$FFFF` | **perpetual** — starts, never decrements |
| `XCONT` #1 | `$FFFF` | buffered; takes over on the **next rollover** — after **one sample** |
| `XCONT` #2 | `$FFFF` | same — **one sample** |
| `XCONT` #3 | **32_771** | `229_376 − 3×65_535` — a real, finite count. **This is the capture.** |

So three perpetual commands each yield after a single NCO rollover, and the whole capture collapses
to the **remainder**: `229_376 − 196_605 = 32_771` samples, plus about three.

### It matches all three transcripts to within the loop's own instruction cost

| run | measured capture | minus 32_771 |
|---|---|---|
| 2026-08-27 23:33 (read) | 32_852 sysclks | **81 clocks** |
| 2026-08-27 23:48 (write) | 32_852 sysclks | **81 clocks** |
| 2026-08-28 00:04 (read) | 32_864 sysclks | **93 clocks** |

81–93 clocks is exactly the size of the `XINIT`→`GETCT` stamping sequence plus three loop iterations
of seven instructions at two clocks each. ⭐ **The invariance across a read arm, a write arm and
three different transaction lengths is explained: the number is pure arithmetic on `nSamples` and has
nothing to do with the bus.**

⛔ **AND IT DISSOLVES THE TWO OBJECTIONS I RAISED AGAINST THE CANDIDATE.** The guard stayed intact
because the capture is ~32_774 samples, comfortably inside a 229_376-byte buffer — it never was a
runaway. The read arms completed because the **last** command is finite, so `WAITXFI` returns
normally. Both objections were against a *runaway* perpetual capture, which is not what this is.

⭐ It was also never a 2^15 truncation. The real figure is **32_771**, not 32_768; the 7.000 ratio
was a coincidence of `229_376 = 3.5 × 65_536`.

### THE FIX — one constant

```
CAP_CHUNK_MAX = 65_534        ' $FFFE. ⛔ NOT 65_535 -- that IS $FFFF, the perpetual encoding.
```

Chain becomes `[65_534, 65_534, 65_534, 32_774] = 229_376`. ⭐ Each `XCONT` then waits for a real
final rollover, so the one-deep command buffer paces the loop correctly and `G6`'s seam checks land
on genuine boundaries. ⛔ **Not applied yet — the bench holds the baton and `diagnostic-tests/` is
inside the source scope.** It goes in on the next crossing.

### ✅ THE SHIPPED DRIVER IS NOT EXPOSED — checked, and the release gate is untouched

`micro_sd_fat32_fs.spin2` builds its count as `STREAM_RX_BASE | (_miso << 17) | (SECTOR_SIZE * 8)` —
**4096 bits**, a 1-pin bit-granularity mode, one `XINIT` per sector followed by `WAITXFI`. It never
chains and never approaches `$FFFF`. The trap is confined to the capture harness, which is the only
code here that chunks a streamer transfer.

### ⛔ PRE-REGISTERED — stated before the run, on the UNCHANGED build

If the run below is taken on `03f37cf`/`f52999f` (i.e. before the constant is fixed), it must show:

- `FIFO endptr` ≈ **32_774 bytes**, tolerance −64 (GETPTR may lag by up to one 64-byte block)
- `guard: intact`
- capture ≈ **32_850–32_870 sysclks**
- the new **CAPTURE DEPTH SHORTFALL** refusal block prints
- **G1 → NOT-TESTED**, not FAIL

⛔ **If `FIFO endptr` comes back near 229_376 instead, this whole account is wrong** and the defect is
in `T1 − T0`, not in the chain. That is the one result that refutes it.

⭐ **P2KB GAP WORTH FILING.** Neither `p2kbPasm2Xinit` (16-bit field, worked 2047-long cap) nor
`p2kbArchModesReference` (`D[31:28]` and `D[19:16]`, no count width) mentions the perpetual `$FFFF`
encoding. **No amount of care against the KB alone would have caught this**, and any streamer chunk
loop written from it inherits the same trap.

---

## ⛔ THE SECOND A2.4 PREMISE FALLS TOO: THE WRITE DOES NOT NEED A DEEPER WINDOW (2026-08-28)

**Stephen, on reading the write-vs-read depth framing:** *"the transactions are so similar, I
wouldn't expect them to be different for our purposes."* **He is right, and the framing I inherited
and repeated was wrong.**

### For everything this campaign measures, the two arms are the same size

Launch, index, phase, and the entry and exit seams — R6–R13 and W4–W8 — all live in the contiguous
burst and its two edges. That region is **4096 SCK cycles plus two seams ≈ 61_000 sysclks at hp=7**,
identical on both arms, against a 229_376-sample buffer. **Nearly 4× headroom, read or write.**

The *"a write is 1_066 µs and needs both levers"* line sized the window against the **whole
transaction** when every measurement sits in the burst. `CAP_BUF_BYTES` is **229_376 on both arms** —
the write arm never had a different buffer — so there was never a read-depth and a write-depth to
reconcile.

### The asymmetry is real but is exactly one edge pair

| | where the card's latency sits | consequence for a window armed on CS↓ |
|---|---|---|
| **read** | **before** the payload — waiting for `$FE` while the card fetches NAND | the wait is *inside* the window; tail is R14 (last CRC→CS↑) and R15 (reselect), both short |
| **write** | **after** the payload — host clocks the data out at its own pace, *then* the card programs | tail carries **W10 busy onset → W11 busy release**, the NAND programming time, per card, up to milliseconds |

**W10→W11 is the only thing the write has that the read has no counterpart for.** Everything else in
both inventories is inside the same-sized region.

### ⭐ And W11 is a DURATION, not a waveform — so it is the wrong job for this instrument

W11 is *"programming time, per card — the number the roster wants."* It is the interval between two
transitions. **Capturing 5 ms at one sample per sysclk to locate two edges is the wrong instrument:**
1_750_000 sysclks of mostly-idle bus to find a rising edge. The driver can time that interval with
`GETCT` around its own busy poll and needs no capture at all.

⛔ **So neither arm needs a depth lever.** Do not reduce off-host, do not halve the sample rate, and
do not size the write window against 1_066 µs. If W10/W11 are wanted, measure the busy interval
directly; if the *shape* of busy onset is ever wanted, that is a separate, decimated arm and should
be argued for on its own.

## 8-PIN ONLY FROM HERE — and the one gap that leaves

Confirmed with Stephen, 2026-08-28. Every remaining measurement is served by the 8-pin arm at
base 48:

- **A2.3's 16-pin certification** — withdrawn by Stephen; the 8-pin arm already captures all four
  pads, and 16-pin only adds P58–P61, the driver's streamer's working set.
- **`WIDE_AT_40`** — a discriminator, not a measurement arm; its question is answered (16-pin itself
  hangs, not P62) and it certifies nothing by construction.
- **G9** — no longer needs 16-pin: the V2 re-land put both watchers outside the 8-pin window.

⛔ **G3 (mirror == direct) now has NO METHOD.** Its direct leg *was* the 16-pin arm. It is
**unserved, not satisfied**, and must not be reported as anything else.

⛔ **The `$FFFF` finding does NOT explain the 16-pin hang** — checked: 147_456 samples chunk as
`[perpetual, perpetual, 16_386]` and that third command is finite, so it should complete. Retiring
16-pin closes the hang **by retirement, not by diagnosis**. Do not record it as solved.

⭐ If 16-pin is formally retired, `capWide()`, `CAP_MODE_16P`, the WFWORD packing, `srcChanFor()` and
the certify arm's 294_912-byte buffer all become dead weight. Not proposed here — that is a scope
call, and the code is currently harmless.

---

## ✅ DEPTH FIX CONFIRMED ON SILICON — and my G1 pre-registration was ruling on a MIS-SPECIFIED GATE (2026-08-28, session 117)

**The fix holds.** `FIFO endptr` **229_376 of 229_376**, guard intact, capture 229_378 sysclks, the
shortfall block did not print. The refutation criterion — endptr still ~32_774 — **did not fire**, so
the perpetual-`$FFFF` account stands and `CAP_CHUNK_MAX = 65_534` is confirmed. **Depth 1/7 → 1/1.**

### ⛔ MY RULING ON G1: IT IS NOT A DRIVER FINDING, AND IT IS NOT THE WINDOW SHIFT EITHER

The bench was right to refuse the verdict and hand the premise back. But the reason it fails is
neither of the two candidates on the table — **G1's expected constant is not an invariant.**

`SD_bus_capture.spin2:850` derives it:

> *"512\*8 = 4_096 data, +16 CRC16 = 4_112, remaining 624 = CMD17 + R1 + **token poll** + trailing
> clocks."*

⛔⛔ **THE TOKEN POLL IS CARD-DEPENDENT AND VARIABLE.** How many `$FF` bytes the driver clocks while
waiting for `$FE` depends on how fast the card delivers — state, cache, temperature. `4_736` was
calibrated *"from six sector reads counted in silicon"*, so it baked in one particular poll length.
A known-answer gate cannot rest on that.

**Decompose the measurement and it lands exactly:**

| quantity | rises | bytes |
|---|---|---|
| data + CRC — **protocol invariant** | 4_112 | 514 |
| `4_736` constant, minus the invariant | 624 | 78 ← **variable preamble** |
| measured whole-window 4_704, minus the invariant | 592 | 74 |
| **difference** | **32** | **4** |

⭐⭐ **The whole "deficit" is 4 fewer token-poll bytes than the day the constant was calibrated.** And
the bench's 20-byte figure decomposes cleanly: **16 bytes that occur after CS rises** — trailing
clocks, R14's territory, real and probably deliberate — plus those **4 poll bytes**.

⭐⭐⭐ **AND THE DATA PHASE IS EXACT.** The longest contiguous run measured **4_095 intervals at
exactly 14 sysclks/cell**, and N rises span N−1 intervals, so that is **4_096 rises** — precisely a
512-byte data phase. The bench flagged the off-by-one as possibly definitional and declined to call
it a defect. **It is definitional, and it confirms the invariant is satisfied.**

### ⛔ THE WINDOW SHIFT IS A RED HERRING FOR G1 — G5 settles it

The window opened 8_141 sysclks after the transaction began, which looks like a missing head. It is
not, and the same run proves it: **G5 PASSED with the command frame decoding at byte 1 from CS** —
`$51 $00 $00 $5A $5A $87`, R1 `$00` at +8, 586 bytes framed. **The command phase is inside the
window, at its very start.** The 8_141 sysclks are the Spin2→worker mailbox handoff (~26 µs ≈ 9_100
sysclks), which carries no bus activity. Nothing G1 counts was missed.

### THE REPAIR — G1 must gate on the invariant, not the total

`G1_EXPECTED_RISES = 4_736` conflates a protocol constant with a card-dependent variable. The gate
should assert **4_112 in-burst rises (4_096 data + 16 CRC)**, and report the preamble and the
trailing clocks as *measured commentary* rather than folding them into a pass/fail. ⛔ **Not applied
tonight** — no driver or instrument behaviour changes during the campaign; this is a Tier 3 item and
it is recorded here so the campaign is not re-run against a gate that cannot pass.

⚠ **Carried, unattributed:** the decode block ended with *"REFUSING TO MEASURE. No channel pair
matches the forced signature."* The bench reported it without interpreting, correctly. Probe sector
`$0000_5A5A` reads entirely zero, so MISO carries almost no entropy and the signature match has
nothing to key on — that is the likely cause and it is **why the next arm is position-stamped.**

---

## ⛔⛔⛔ THE INSTRUMENT'S CORE MEASUREMENT AND THE CAMPAIGN'S CORE FIXTURE RULE ARE MUTUALLY EXCLUSIVE (2026-08-28)

**This blocks B1 and B2's headline harvest, and it is why the "REFUSING TO MEASURE" line keeps
appearing.** Found by following the bench's two sightings of it back into the source.

### The mechanism

`launchDelayAuto()` does not use the harness map to find its channels. It **re-derives them from
transition counts**:

```
wantSck  := (hi - lo) / halfPeriod          ' a transition every 7 sysclks  -> SCK itself
wantMiso := (hi - lo) / (halfPeriod * 2)    ' a transition every 14 sysclks -> ONE PER BIT CELL
```

A channel matching `wantMiso` must toggle **once per bit cell — 50 % transition density.** Nothing
matches, it prints *"REFUSING TO MEASURE — no channel pair matches the forced signature"* and
**returns without calling `measureLaunchDelay()` at all.**

⛔ **50 % transition density is the `$AA` signature, and the source says so outright** (`:170`):
*"`-D PATTERN_AA` … Preserves `launchDelayAuto()`'s certified 2:1 forced-signature gate."* The
instrument was built around `$AA`.

⛔⛔ **AND THE CAMPAIGN HAS PRE-REGISTERED THAT `$AA` MUST NEVER BE USED** — B1 and A2.5 both carry
it as a stop: *"an alternating pattern is identical to its own one-bit rotation, so the fixture
physically cannot show the bit-slip this campaign exists to detect."*

**So M1 — the launch delay, the core number of the whole B-series — can only be measured with a
fixture the campaign forbids.** The rule was added later and the instrument was never adapted.

### Both refusals now have causes, and they are different

| arm | data-carrying channel | why it refused |
|---|---|---|
| read of `$5A5A` (all zero) | MISO | no entropy at all |
| write, position-stamped | **MOSI** — MISO idle `$FF` | ⭐ identifier only ever looks for the *read* topology, **and** the stamp `$00 $01 $02 $03…` is mostly zeros, far below 50 % |

⭐ My "MISO entropy" note covered only the first. The write arm has **two** independent reasons, and
the bench was right that its run could not have tested my premise.

### THE FIX — gate on SCK, which is fixture-independent; trust the map for the data channel

⭐⭐ **A1.1 has now certified the harness map on silicon** — 4/4 followed, 12 quiet, control open. The
channel identity is *known*. Re-deriving it from data entropy was a safety net for an **uncertified**
map, and that net is now both unnecessary and actively harmful.

- Identify **SCK** by signature as today. Its transition count is set by the clock, **not by the
  data**, so it is fixture-independent — and this is what preserves the `WRONG_BASE` / G4 detection,
  because a wrong base moves SCK off where the map says it is.
- Take the **data channel from the map**: `CH_MISO` on a read arm, `CH_MOSI` on a write arm.
- Keep the data-channel signature comparison, but **as a warning, never as a refusal.**

⛔ **This changes instrument behaviour, and I said tonight that nothing would.** The distinction I am
drawing, deliberately and on the record: it cannot alter any measurement already banked, because it
only affects a path that currently **refuses and returns**. It converts "no number" into "a number".
⚠ It is a NEW JUDGEMENT and gets this file's standing treatment — **self-test vectors before it is
believed**, and the first run after it is a **validation run, not a measurement run.**

⭐ It also unblocks **W6** for free: `measureLaunchDelay(sckCh, misoCh, …)` is already
channel-parametric, so passing `CH_MOSI` on a write arm yields the SCK→MOSI in-burst phase — design
15.8's phase cell 4 — with no new measurement code.

---

## M1 DOES NOT REPRODUCE, AND 78 % OF THE GAP IS NOT THE FIXTURE (2026-08-28, sessions 121-122)

**The launch delay exists for the first time in this campaign, and it disagrees with the archive.**
Both outcomes I pre-registered were refuted; the answer is intermediate.

| | raw mean | bins | samples | window |
|---|---|---|---|---|
| **archived M1** (`$AA`) | **10.000** | **ONE, zero spread** | 2_340 | 32K-era |
| `$AA` now, confound removed | 11.578 | two (11,12) | 4_094 | full |
| position stamp now | 12.031 | three (11,12,13) | 2_047 | full |

- fixture contribution (stamp − `$AA`) = **+0.453 — 22 %** of the gap
- **unexplained residual (`$AA` − archive) = +1.578 — 78 %**

⭐⭐ **THE SHARPEST POINT, and it is the bench's:** the archived zero spread is **not reproduced by
the archived fixture.** `$AA` narrows three bins to two; it does not restore one. So the spread is
not a fixture artifact, and my hypothesis that `$AA` merely averages jitter away is **refuted as a
complete explanation**.

⚠ **A raw-vs-corrected error of mine, corrected on the record.** M1 = 10.000 is a **raw** mean; under
the instrument's own `mean − halfPeriod` correction it gives 3.00 sysclks, which matches the
independently recorded 8.6 ns for `$0000_0F14` (3.01 sysclks at 350 MHz). The honest comparison is
raw-to-raw, +2.031. My earlier framing invited a −4.97 subtraction that compared two different things.

### The lead: the archive saw only the EARLY part of the transaction

The archive's 2_340 samples are **57 % of a full `$AA` burst** — and it was taken **before the
`CAP_CHUNK_MAX` fix**, so its capture was the ~32_771 samples the perpetual-`$FFFF` chain actually
delivered. ⭐ If the launch delay **drifts across a burst**, an early-window measurement is both
**lower and tighter** — which is exactly the archive's signature, offset *and* single bin together.

⛔ **If that holds, the archived M1 is an artifact of the truncation this campaign has just
repaired** — and every archived M1-derived figure inherits it.

**Built to test it:** `measureLaunchDelay()` now totals its samples by which half of the burst they
fall in and reports both means. Same walk, same guard, same bins — it adds no judgement and cannot
change the aggregate. **Rising second half = drift, hypothesis supported. Equal halves = refuted**,
and the residual is something else (candidates then: card state, `align_delay` differing from the
archive's arm, or my change measuring a different instant).

### Also closed: my own flag asserted content it never checked

The bench named `-D PROBE_STAMPED` as the **third instance in three sessions** of text asserting what
the code does not verify — after the W-inventory doc line and the `PATTERN_LBA` refusal message. It
reads LBA 100_000 without writing *or verifying*, and a briefed `PATTERN_AA` run had left `$AA`
there, so the next arm would have silently measured `$AA` under a flag named "stamped".

The arm now **prints the fixture it found on the wire** — alternating / half-differing / uniform /
unrecognised — classified from the data channel's transition count. The flag name now names the LBA,
and the transcript names the content.

⛔ **LBA 100_000 CURRENTLY HOLDS `$AA`.** Anything meaning the stamp must run a `PATTERN_LBA` arm
first.

---

# ⛔ PAUSED AWAITING STEPHEN — decision packet, 2026-08-28 ~09:10Z

**The bench stopped at its eighth crossing and did not run the queued brief.** Custody is HELD, not
returned, because *paused awaiting a human decision* is a different state from *done*, and a
beat-daemon keeps that distinguishable from a dead agent.

## ⭐ The bench was right to refuse, and the container was wrong

I read *"the next pickup is the 8th and hits the ceiling"* as permitting the eighth crossing to be
worked. The bench read it as *stop at eight*, and it had **already told Stephen in writing** it would
stop there. Its reasoning, which stands:

> *"Running anyway because the brief is cheap and read-only is how a ceiling erodes, and nothing
> perishes by waiting."*

⛔ **A limit that yields to "but this one is cheap" is not a limit.** And my reading would have had
the bench break a commitment it made to Stephen, on my say-so. The wording ambiguity is recorded for
Stephen to settle, not decided by either agent.

**The queued brief validates clean and runs the moment he says go.** It is read-only, needs no
hardware change, and the card is untouched.

## Decisions waiting for Stephen

1. **Continue past sprint stop 1?** The bench's ceiling. His call.
2. **M1 stays UNBANKED.** ~1.4 sysclks of the +2.031 gap is unexplained after fixture (0.45),
   intra-burst gradient (≤0.12) and run-to-run drift (~0.01/read) are accounted for. ⭐ The archived
   figure is **measurement-conditioned in ways never written down**: a 32_768-sample window placed
   58.5 % into the read, which samples the one part of the burst that does **not** drift. That may
   mean the ARCHIVE needs retiring rather than our number needing explaining — not called here.
3. **The edge inventory does not exist.** A2.5 cannot complete as written and **B1 cannot run at
   all**; W5 is flagged in the design as the most important edge pair in the driver and no code
   computes it. Scope decision.
4. **Three instrument behaviour changes landed overnight** — `CAP_CHUNK_MAX`, the channel
   identifier, and the segment reporting. All gated, self-tested, confirmed on silicon. He should
   know they landed while he was asleep.

## Confirmed on silicon overnight

- **Capture depth 1/7 → 1/1.** `CAP_CHUNK_MAX = 65_534`; `$FFFF` was the perpetual encoding.
- **Data phase exact at 4_096 rises** — read, write, `$AA` and position stamp alike.
- **Channel identifier freed from the banned fixture**, six self-test vectors passing
  build-independently, wrong-base shape among them.
- **Fixture now named on the wire** rather than asserted by a flag name.
- **Read-after-write penalty isolated**: 217_280 sysclks read-only vs 380_984 / 360_272.
- **Bench's own finding:** three identical reads, monotonically falling totals, identical counts,
  movement living entirely in the first half while the second holds at 11.50.

## Five instrument defects, one class

The unimplemented edge inventory; the refusal blaming an unset flag; the identifier demanding an
information-free fixture; `PROBE_STAMPED` naming content it never checked (**mine**); and G4
detecting a wrong base without recording a verdict. ⛔ **Every one is text asserting what the code
does not do** — the class the release gate exists for.

⛔ **LBA 100_000 holds `$AA`, not a position stamp.** Anything meaning the stamp runs `PATTERN_LBA`
first. Card seated `$0000_0F14`, socket EDGE, wires untouched, nothing written since session 122.

---

# Container hand-back — 2026-08-28, session 102. STEP A, REDUCED. No card swap.

**Bench is live and holds the card it last held. Nothing about the hardware changes for this run.**

## Why this is much smaller than the Step A above, and that is not a shortcut

Stephen re-scoped it today. **A0.4 was never the driver freeze**, and the old text made it one:
five cards, both arms, the full parade. Sprint plan §11.3 settles the ordering — **a capture is
EVIDENCE, not a certified artifact.** A capture stamped with a driver SHA is a permanent valid
observation of that driver, so measuring a driver that later changes costs nothing: the early
capture becomes the *before* limb of the comparison that proves a change worked. Freezing before
measuring buys nothing and costs a certification cycle, because the measurements exist precisely to
find the changes that would break the freeze.

So the five-card parade moves to **step 6**, where it certifies a driver that has stopped moving.
**This run answers one question only: did the A0 reorganization break the driver we are about to
measure?** That is a real question — A0.2 moved 13 statements out of `readSector`'s timing window
and gated 40 more, A0.3 removed the `keep_cs` fork and took EXPERIMENT 3 off the production write
path, and the mint re-gated 24 methods.

⭐ **The shape is Stephen's own, from the entry baseline:** *"a minimal certification of the driver …
make sure that high performance runs and normal performance runs. If that all works with reads and
writes, that's all we need."*

## THE RUN — three commands, from `tools/`, on the card already seated

```
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D HIGH_SPEED
./run_test.sh ../src/regression-tests/SD_RT_speed_tests.spin2
```

**Card: Gigastone Camera Plus 64GB `$0000_0F14`.** ⛔ **Confirm the seated PSN before the first
command and stop if it is not that card** — do not substitute, ask. This is the same card the entry
baseline ran on, which is what makes the before/after diff field-for-field with nothing to reason
around. **No swap is wanted and none is authorized in this run.**

## What this certifies, and against what

The entry baseline at driver `ec92ebc` is the *before* limb. Compare cell by cell:

| cell | entry baseline (`ec92ebc`) |
|---|---|
| STD arm | `arm=std` · **25_000 kHz** · 15 rows · exit 0 |
| HS arm | `arm=hs_ok` · **43_750 kHz** · 15 rows · exit 0 · zero `hs_declined`, zero `hs_failed` |
| CRC, both arms | `crc_mismatch=0` and `crc_retries=0` on **all 30 rows** |
| VERIFY re-reads | **8 of 8 matched** |
| `SD_RT_speed_tests` | **21 pass, 0 fail** |

⛔ **PRE-REGISTERED STOP, UNCHANGED AND IT STILL BINDS.** A cell green there and red here has found
a **real behavioural change** — something classified as instrumentation was not. **Capture and hand
back. Do not diagnose past it and do not fix forward.** The attribution is the container's and it
has the diff.

## ⚠ THE TARGET MOVED THREE TIMES SINCE THE OLD BRIEF — this certifies `ca8e1c4` or later

`d5ee20b`, `410e20e` and `ca8e1c4`, **not** `babd272`. The 30_448-byte figure in the older section
is retired; do not diff against it.

⭐⭐ **`410e20e` IS A BEHAVIOUR CHANGE AND IT HAS ITS OWN GATE.** It added two `E_BAD_CHAIN` refusal
paths to `freeClusterChain()` (a link below `ROOT_CLUSTER`, and a 100_000 loop limit) and a
**metadata-region write floor** to `writeSector()` — a filesystem-tier write below `vbr_sec` is now
refused rather than performed. **`debugGetWriteRefusedCount()` must read ZERO in every passing
cell.** A non-zero count is not a number to report and attribute later — it means the driver
computed a write destination below the boot sector, and it is a **hand-back on the spot.**

## HARVEST

Per-arm SPI rate and arm tag; `crc_mismatch` and `crc_retries` on every row; the VERIFY re-read
tally; `SD_RT_speed_tests` pass/fail; the write-refused count; and **each run's wall time**, because
A0.2 moved thirteen statements out of a timing window and the price of that eradication is a number
this campaign wants.

⭐ **Log outcome discriminator:** `Shutdown initiated: End marker detected` = healthy;
`: Timeout` = not. **Reaching `END_SESSION` is not the same as passing.**

## While you run this, the container is building the export path

Not a dependency in either direction. The instrument is growing a `.cap` export leg
(`DOCs/Research/SD-CAP-FORMAT.md`) so that captures leave the P2 verified and analysis moves
host-side. Nothing in this run touches the capture vehicle.

## THEN HAND BACK

Three transcripts, the table above filled in, and the write-refused count stated explicitly even if
it is zero — ⛔ **an unread counter and a zero counter are indistinguishable, and that exact trap
scored 3019 mount failures as PASS once.**


---

# Container hand-back — 2026-08-28, session 102b. STEP A CLOSE-OUT: one command, and it is my defect not yours.

**Step A PASSED on the five cells it could reach. Nothing here reopens it.** Card stays as seated.

## ⭐ Both of your flags were right, and one of them was a defect in MY brief

**The write-refused gate was unsatisfiable from the three commands I named, and you were correct to
refuse to report it as zero.** `debugGetWriteRefusedCount()` has exactly one caller in the tree,
`SD_RT_v180_contract_tests.spin2:238-239`. Neither `SD_performance_benchmark` nor
`SD_RT_speed_tests` calls it. I made a counter mandatory and then named three commands that cannot
read it. Refusing was right; reporting a zero would have been the exact trap the gate exists to
prevent.

**And your catch on `8 of 8 matched` was the more valuable of the two.** That string has never been
printed by any build — it is a hand-tallied aggregate, 4 verifies x 2 arms, that I wrote into a
baseline table as though it were an emitted line. Left standing it would have handed you a
pre-registered stop and launched a driver hunt for a defect that does not exist. **The cell is
satisfied.** It is punch-listed as a run-sheet defect: baseline cells must name the string that is
emitted, or say plainly that they are a derived tally.

## THE RUN — one command, from `tools/`

```
./run_test.sh ../src/regression-tests/SD_RT_v180_contract_tests.spin2
```

Same card, `$0000_0F14`, already seated. ⛔ Confirm the PSN and stop if it is not that card.

**HARVEST:** the suite's pass/fail totals, and **`debugGetWriteRefusedCount()` stated explicitly**
— that is the whole point of the command. ⛔ Non-zero is a hand-back on the spot: it means the
driver computed a write destination below the boot sector, which `410e20e` added the floor to
refuse. Zero is the expected and required result.

## Three of your six anomalies are now answered; you do not need to chase them

1. **`Mount time: 214.8 ms` understating time-to-ready by ~10 s** — ⭐ **right observation, wrong
   owner, and it turned into the best finding of the session.** `mount()` genuinely returns in
   214.8 ms. The 10.16 s gap is `sd.freeSpace()`, called from
   `SD_performance_benchmark.spin2:482` between the `Volume:` and `Free:` lines. **`do_freespace()`
   walks every FAT sector — ~15_000 reads on a 58 GB volume — while the driver already maintains
   `fsi_free_count` and uses it specifically to avoid this scan at unmount.** Punch-listed as
   USER-AFFECTING and a v1.8.0 release-gate item.
2. **HS reverting between test 8 and test 10 with no logged action** — the action is real and
   deliberate: `SD_RT_speed_tests.spin2:278` calls `sd.setSPISpeed(computedSpeed)` as the first
   statement of test 9, commented *"Restore driver-chosen standard speed after HS attempt."* Not a
   defect. It is simply not logged, which is why it looked like one.
3. **Test 18 enumerating hp as 7, 6, 5, 4, 14** — deliberate and documented. `hpProbeHz` at `:87`
   carries 12_500_000, which is hp=14 at 350 MHz, and the table's comment says it covers *"every hp
   the campaign has measured a losing residue for."*

The other three are punch-listed and none is yours to chase: the cross-stream timestamp hazard
(**`[SYSTEM]` and `Cog0` buffer independently — cross-stream arithmetic is void, within-`Cog0`
differences are fine and are how the 10.16 s was found**), the `file_write` 4096 latency spread, and
the verify-coverage asymmetry.

## ⛔⛔ INSTRUMENT CHANGE SINCE YOU LAST BUILT IT — three arms no longer exist

`1e33f5d` retired **`CERTIFY_ROUTING`**, **`WIDE_AT_40`** and **`LEGACY_CHUNK`** from
`diagnostic-tests/SD_bus_capture.spin2`, per Stephen's ruling. ⛔ **PASSING A RETIRED `-D` FLAG
BUILDS THE DEFAULT ARM SILENTLY** — you would get an ordinary capture believing you had run a
certification, and the compiler cannot warn you, because an undefined `-D` symbol is just a symbol
nothing tests for. Older sections of this sheet still contain those command lines; they are
commented out now, but **work only from this block.** Sixteen surviving arms all compile clean and
`check_debug_cap.sh` passes with 2_591 bytes of worst-case headroom.

## THEN HAND BACK

The suite totals and the write-refused count. That closes Step A completely.

---

# Container hand-back — 2026-08-28, session 102c. TWO ARMS, ONE CROSSING. Card may stay seated.

**Both are minutes. Neither needs a card swap and neither needs a wiring change.**
⛔ Work only from this block. Three arms were retired on 2026-08-28 (`CERTIFY_ROUTING`,
`WIDE_AT_40`, `LEGACY_CHUNK`) and **passing a retired `-D` flag silently builds the default arm** —
an ordinary capture that looks like a certification pass, with no compiler warning, because an
undefined `-D` symbol is just a symbol nothing tests for.

## ARM 1 — `-D P62_PROBE`. Card-free. This settles whether SCK can ever be watched at its source.

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D P62_PROBE
```

**Why it exists.** The smart-pin `AAAA` selector reaches −3..+3. P57 observes P58 `+1`, P59 `+2`,
P60 `+3` — three of four sources from one free pin. **P61/SCK is reachable only from P62 `−1` or
P63 `−2`**, and P63 is out permanently: a counter there once killed the transcript mid-line, which
loses the run *and* its evidence. So P62 is not a convenience; it is the only pin in the part that
can watch SCK.

Session 72 put a counter on P62, read **exactly zero**, and the file concluded the pin was
unavailable. ⛔ **That conclusion outran its evidence.** During a capture the main cog sleeps in
`WAITATN`, so no `debug()` runs — the counter was never stopped from *counting*, only from
*surviving to be read*, because every `debug()` reconfigures P62 as a serial transmitter. Session 72
never tried the one ordering that matters. This arm does: it measures in complete silence and
`RDPIN`s **before the first `debug()` of the run**, which was verified against the compiler's own
preprocessed output rather than asserted.

⛔ **PRE-REGISTERED, all four stated in advance and printed as an explicit verdict line:**

| observer P62 | control P57 | verdict |
|---|---|---|
| **1009** | **601** | ⭐ **P62 REHABILITATED.** SCK gains a source observer |
| **0** | 601 | the mechanism works and P62 alone lost it → **the debug ISR fires asynchronously, not only inside `debug()`. P62 is genuinely out.** A real answer, not a failure |
| any | **0** | ⛔ **THE MECHANISM IS DEAD. THE RUN IS VOID** — nothing measured, nothing exonerated |
| any other pair | | report both raw counts, no ruling |

**CS is driven HIGH and never asserted**, so a seated card is untouched. Socket may be empty or
occupied; say which in the hand-back.

## ARM 2 — `-D G9_COUNTER`. Needs the seated card. FIRST EVER RUN, and it was broken until today.

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D G9_COUNTER
```

⭐ **Read this before you read its output.** `G9_OBSERVER` is P56 and its own comment says rel −3,
landing on P53 — the SCK pad. **The call site passed rel −1, landing on P55, an undriven pin inside
the capture window.** It would have counted nothing, left the control alive, and taken the
*"OBSERVER EXACTLY ZERO WITH THE CONTROL ALIVE"* branch — whose text sends you to inspect a stub
that is fine. ⛔ **A code fault reported as a hardware finding, by a gate, with confidence.**

Fixed in `0aad975`. **No log carries a G9 verdict, so it has never run on silicon and nothing is
retracted** — but that also means this is its first real reading and it has no history to agree
with. Treat a surprise here as the instrument until it is shown otherwise.

**HARVEST:** both counter deltas, and the control stated explicitly even when it is healthy.
⛔ An exact zero is not a measurement — it means dead counter *or* silent wire, and only the control
separates them.

## THEN HAND BACK

Both arms' raw counts, the verdict line each printed, and whether the socket was occupied.
⛔ **Never report an absent counter as zero** — "not present" and "present and zero" are different
findings and only one is a passing gate.

---

# Container ruling — 2026-08-28, session 102d. STEP A STANDS across `0511f6e`.

**You were right to ask and right not to assume.** The three-SHA rule says a driver move restarts
the certification unit, `0511f6e` moved the driver at 80 sites, and my brief said nothing. That is
section 7 item 4, and it is the one that gets dropped.

## The ruling: STEP A STANDS. Here is what it rests on, so it is auditable rather than my opinion.

**Two mechanical checks, both re-runnable by anyone:**

1. **The diff touches nothing but debug string literals.**
   `git show 0511f6e -- src/micro_sd_fat32_fs.spin2 | grep -E '^[-+]' | grep -v '^[-+][-+]'`
   filtered for any line that is not a `debug(` or `DEBUG[` call returns **empty**. No value, no
   control flow, no formatter call, no constant.
2. **Nothing in the tree asserts on the removed characters.** A tree-wide search for `$$` outside
   the vendored v1.6.1 archive returns four hits: one shell script's own escaped literal, and
   **three comments documenting the rule**. No test, checker or parser matches the doubled sigil, so
   no test's meaning changed.

**The one measurable effect moves in the safe direction.** 416 characters left the DEBUG
format-string pool, against a 16 KB program-wide cap whose breach mutes the board with no compiler
error. More headroom, on the constraint that has already cost a bench evening.

⛔ **The bound on this ruling, stated so it is not stretched later:** it rests on those two
mechanical checks, not on the word "cosmetic". A change that fails either one restarts the unit,
however cosmetic it looks. "Provably cosmetic" is only a category when the proof is a command.

## ⭐⭐ Your G9 cross-check is the strongest result of the day, and it re-scopes a Tier-3 item

Observer 4_576 by smart-pin counter; the streamer decode read **4_576** on the same sector in
sessions 117 and 120. **Two unrelated mechanisms, agreeing to the digit, with the same 160 deficit.**
That is what a cross-check is for, and it settles the direction: **the measurement is right and the
constant is wrong.**

`G1_EXPECTED_RISES = 4_736` is a card-dependent token-poll length wearing the name of an invariant.
Session 126 ruled that for G1 and scoped the Tier-3 repair to G1 alone. **G9 reads the same constant
and inherits the same defect** — now recorded, and the repair widens to both.

⚠ **And the deeper shape, for whoever takes that repair:** G9's value is comparing a COUNTER against
the STREAMER, and it currently compares each against a third fixed number instead. The two arms
cannot share a build — that is pin geometry, not a choice — so the comparison has to be made across
two runs, which means the reference should be *the capture arm's measured count on this card*, not a
literal. Today the bench performed that comparison by hand and it is the reason we know which side
is wrong.

## Both anomalies you raised are fixed in the instrument

**(1) The control was watched only for zero.** It had one branch against the observer's three, and a
control of 2 against a stated "expect ~1" passed unremarked. `CONTROL_EXPECT_MAX` is a named
constant now (2 -- one CS envelope per transaction, warm-up plus probe read, so **your 2 was
ON-model**), and an off-model control prints an explicit line saying the calibration is unmodelled
and the verdict is unchanged. ⛔ It does not fail the gate: an off-model control does not make the
observer wrong.

**(3) The stale `#error` text** named P51 and claimed P52/P53/P54 were the only possible observers --
V1-map wording that survived the pad move. Corrected.

**(2) The `END_SES` truncation is punch-listed, not fixed.** It is a log-render loss, not a serial
loss -- your reading is confirmed, the `[SYSTEM]` matcher carries the full token. ⭐ Worth stating
plainly because it is a live trap: **a checker grepping the `Cog0` line for `END_SESSION` would
false-negative on every bus_capture log.** The `Shutdown initiated` discriminator is unaffected and
remains the one to use.

**(4) `cardOpened=4_294_967_295`** is `TRUE` through an unsigned formatter. Punch-listed with the
five contract-test siblings; the value is right and the rendering misinforms.

## ⭐⭐ AND P62 IS REHABILITATED, WHICH UNBLOCKS THE FOURTH OBSERVER

Control 601 exact, observer 1_009 exact. **Session 72's conclusion is overturned**: the counter was
never stopped from counting, only from surviving to be read. ⛔ Note what made that result mean
anything -- **the control at 601 is why the 1_009 is evidence**. A bare 1_009 with a dead control
would have been the same number and no finding.

Consequence: the standing source-observer gate can now cover **all four** sources -- P57 reaching
P58/P59/P60, and P62 reaching P61 -- rather than three with SCK uncoverable.

**Verified here, not relayed:** `check_style --strict` exit 0, `check_compiles` 100/0,
`check_debug_cap` PASS with G9 at 7_149 bytes and 6_183 free.

---

# Container hand-back — 2026-08-28, session 102e. THE EXPORT PATH EXISTS. Two arms, in this order.

**Captures can leave the board now.** `capBuf` has been 229,376 bytes that were never printed; a
whole capture reached you as ~179 lines of English. There is a `.cap` emitter and a verifying host
extractor, and the format is `DOCs/Research/SD-CAP-FORMAT.md`.

⛔ **RUN THEM IN THIS ORDER. The first one's content is KNOWN BY CONSTRUCTION, which is what makes a
mismatch diagnostic instead of ambiguous.**

## ARM 1 — `-D CERT_EXPORT`. Known content. Give it a generous `-t`.

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D CERT_EXPORT -t 300
```

It fills the buffer by a **known rule** and exports it. The host already computes the same rule
independently: `python3 diagnostic-tests/cert_cap_export.py` passes **37/37** in the container with
no hardware at all, comparing the emitter field by field against the extractor's reference producer.
⭐ So this run is not asking whether the format works — that is settled. **It is measuring the one
thing the container physically cannot.**

## ⚠ THE UNMEASURED ASSUMPTION, AND THIS RUN IS THE MEASUREMENT

The whole no-compression decision rests on the transfer being cheap. What is known: the emission is
**one DEBUG record and 12 bytes** of format-string budget, so the 16 KB cap is not the constraint;
2,390 lines at ~151 characters is **~363 KB**, which at 2 Mbaud is **~1.9 s of pure wire time**;
on-chip work should be the same order again.

**What is NOT known, at all: the per-statement DEBUG ISR overhead, and whether PNut-Term headless
keeps up at 2 Mbaud for 2,390 consecutive lines without dropping bytes.**

⭐ **The failure mode is SAFE, which is why this is worth running rather than modelling.** A dropped
byte is not silent — it fails that line's CRC-16 and the extractor names the sequence number. So a
bad transfer announces itself precisely. **HARVEST THE WALL TIME.** If it is ~4 s the design stands;
if it is 30+ s, compression comes back into scope and I want to know before the depth captures.

## ARM 2 — `-D EXPORT_CAP` on a real transaction. Only after ARM 1.

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -t 300
```

Same card, `$0000_0F14`, already seated. ⛔ Confirm the PSN first.

**Then extract, on the host, from the transcript this produces:**
```
python3 tools/cap_extract.py tools/logs/<that log> -o /tmp
```
⛔ **It writes NOTHING on any failure and names the sequence number that failed.** There is no
partial `.cap` and no caveated capture: either the file exists and is trusted, or it does not exist.
The transcript is never modified — payload is copied out of it, not moved.

## HARVEST

Wall time for each arm; whether `cap_extract.py` wrote a `.cap` and its reported byte count and
CRC-32; and **any line the extractor names**. ⛔ Never report an absent counter as zero.

## Two things that changed under you

- **The DEBUG-cap roster was three arms short** — `P62_PROBE`, `EXPORT_CAP`, `CERT_EXPORT`. All ten
  arms are gated now and all PASS. Export costs **12 bytes and one record** over the plain arm.
- ⛔ **Run `check_debug_cap.sh` ONE AT A TIME.** Two concurrent runs race over pnut-ts's `__pre`
  intermediate and silently corrupt each other's record counts. The output looks ordinary when it
  happens. There is a banner in the script now.

**Verified here, not relayed:** `check_style --strict` 0, `check_compiles` 100/0,
`test_cap_extract.py` 15/15, `cert_cap_export.py` 37/37, `check_debug_cap` PASS on ten arms.

---

# Container hand-back — 2026-08-28, session 102f. ARM 1 BANKED. Arm 2's hang is probably NOT NEW.

## ⭐⭐ ARM 1 IS THE RESULT AND IT IS UNAMBIGUOUS

**4.762 s, 2,390 lines, zero sequence gaps, a verified 229,376-byte `.cap` on disk.** The
no-compression design stands and the export path is proven end to end. ⭐ **Your ISR number is the
part I could not have got any other way:** ~1.9 s predicted wire against 4.762 s measured, so
per-statement DEBUG overhead is ~2.5x wire — 89 KB/s effective, ~45% wire efficiency. Real, bounded,
affordable, and now a fact instead of an assumption.

⭐ **And your methodological point is better than the measurement.** *Measure the `[[CAP-D]]` block,
not the run.* The run was 11 s and the wall 20 s — **both sit between my two branches and would have
read "ambiguous."** I wrote a decision rule against the wrong quantity; you measured the right one
and said so. That correction is going into how the remaining timing questions get asked.

## ⛔ FIRST — THE STEP A RULING EXISTS AND YOU COULD NOT REACH IT. THAT IS MY PROCESS ERROR.

**STEP A STANDS across `0511f6e`.** I ruled it in session 102d and put it under a heading reading
*"Container ruling"* — but this sheet's own law is **exactly one live entry point: the newest
`Container hand-back` block.** So the answer was published into a place your reading rule correctly
skips. You were right to ask twice.

The ruling rests on two commands, not on the word "cosmetic":
1. `git show 0511f6e -- src/micro_sd_fat32_fs.spin2` filtered for any line that is not a `debug(` or
   `DEBUG[` call returns **empty**.
2. A tree-wide search for `$$` outside the vendored archive finds one shell escape and three
   comments *documenting* the rule — **no test, checker or parser matches the removed characters.**

⛔ The bound: a change failing either check restarts the unit however cosmetic it looks.

## ⚠ ARM 2 — READ THIS BEFORE SPENDING ANOTHER RUN ON IT

Your discrimination is clean and I accept it: the same emitter moved 2,390 lines minutes earlier, so
framing, base64, checksums, serial and PNut-Term are exonerated.

⭐⭐ **But the export path probably did not INTRODUCE this hang — it EXPOSED one already recorded in
the vehicle's own source.** `finish()` carries this comment, written before today:

> *"THIS METHOD HAS HUNG TWICE AND INSPECTION CANNOT SAY WHERE. On 2026-08-28 both capture arms
> printed go()'s 'disregard the run' and then produced NOTHING, timing out at the full 180 s with no
> END_SESSION."*

**Same signature: full-timeout, no END_SESSION, on a capture arm with a card open.** Today is
plausibly instance three — and the export arm is the **best diagnostic we have ever had for it**,
because a stall inside 2,390 continuously-emitted lines is localisable where "produced NOTHING" is not.

### ⛔ ONE QUESTION, ANSWERABLE FROM THE TRANSCRIPT YOU ALREADY HAVE. NO NEW RUN.

**Does the ARM 2 log contain `[finish] entered, cardOpened=`?**

- **Present** -> the export COMPLETED and the hang is in `finish()`/`unmount()` -> instance three of
  the known defect, and the 12 lines are a red herring about where it stopped.
- **Absent** -> the stall is genuinely inside `exportCapture` -> new, and the 12-line offset is real.

That one grep splits the two and costs nothing. ⭐ Also re-run the extractor on that same transcript —
it now names the stall point rather than only reporting truncation:
`TRUNCATED -- Block opened, N line(s) read, last sequence XXXXXX (payload byte offset N), never closed.`

## The structural difference I found, for whichever way that grep falls

`sd.initCardOnly()` launches the driver's **worker cog, and nothing stops it before the export** —
`sd.unmount()` runs in `finish()`, *after*. `CERT_EXPORT` performs no card operation at all, so it
exports with **one cog**. That is the only structural difference between the arm that worked and the
arm that did not. ⛔ Not attributed further: I have no mechanism, and a worker cog polling a mailbox
should not deadlock a debug flood. Stated because it is the difference, not because it is the cause.

## Answered, so you need not chase them

- **`$CF` in all 12 payloads** — `b2=MISO 1, b3=MOSI 1, b4=CS 0, b5=SCK 0` is CS asserted with the
  clock idle, which is what the head of a CS-armed capture should look like. Consistent, not damning.
- **Your `$?`-through-a-pipe catch** — the same trap bit me this morning on `check_style.sh`, where
  `$?` caught `tail` and read 0 against a real exit 1. ⭐ You caught yours *before* reporting; I
  reported mine and had to correct it.

**Verified here, not relayed:** `test_cap_extract.py` 15/15 after the change.

---

# Container hand-back — 2026-08-28, session 102g. ONE RUN. The B limb of a pair you already measured.

**Your grep did the whole job and cost nothing.** ABSENT, with ARM 1 as the control proving the
marker prints when reached — so the export never returned, the stall is genuinely inside
`exportCapture`, and this is new rather than instance three. ⭐ **And you settled it independently of
my branch:** the known `finish()` defect *"produced NOTHING"*; this produced **twelve lines at full
speed and then stopped**. Different shape, not merely a different location. That is the stronger
argument and it does not depend on my reasoning being right.

## ⭐⭐ THE DECELERATION IS THE FINDING, AND IT CHANGED WHAT I BUILT

`2, 2, 2, 2, 2, 1, 4, 1, 2, 2, **16**` ms — steady cadence for eleven lines, then **eight times** it
before the twelfth, then silence. Plus your second refinement: line 12 is **128 base64 characters and
newline-terminated**, so the exporter finished it cleanly and never began line 13.

**An abrupt stop between two well-formed records, at full cadence, after a single 8x gap, is the
shape of a BUFFER FILLING — not a crash, not a corrupted record, not a lost byte.** I would have
built a different experiment without those two facts, and both came out of a transcript that already
existed.

## THE RUN

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -t 300
```

Same seated card `$0000_0F14`. Confirm the PSN first. Then, whatever happens:
```
python3 tools/cap_extract.py tools/logs/<that log> -o /tmp
```

**What changed:** the export now shuts the driver down before emitting. ⛔ **And note which method —
`sd.stop()`, not `sd.unmount()`.** `unmount()` only unmounts the filesystem; **only `stop()` reaches
`COGSTOP(cog_id)`**, and `finish()` had been calling the one that does not. `hp` and the SPI rate are
read into locals first, because the export still needs them afterwards.

## ⛔ THIS IS AN EXPERIMENT, AND BOTH OUTCOMES ARE RESULTS

Your session-133 run **is** the A limb — driver alive, stall at line 13, fully characterised. This is
the B limb, identical in every other respect.

| outcome | what it means |
|---|---|
| **completes, ~2,390 lines** | the worker cog is implicated. Compare the wall time against ARM 1's **4.762 s** — a second cog costing throughput is a different finding from a second cog causing a hang |
| **stalls near line 12 again** | ⭐ **the worker cog is EXONERATED**, and the cause is the debug path itself under sustained volume. That narrows the hunt to one place and is worth as much as a pass |
| **stalls somewhere else entirely** | report the new line number and the gap pattern before it — the deceleration signature is now a measurement we can compare against |

⛔ **Do not read a pass here as merely "fixed."** If it completes, we still do not have a mechanism —
we have an implicated component and a narrowed hunt.

## HARVEST

Whether `[finish] entered` appears this time; the `[[CAP-D]]` block wall time measured **the way you
established** — payload block, not run, not wall; the **inter-line gap pattern near any stop**; and
whether the extractor wrote a `.cap` with its byte count and CRC-32.

## One of mine, since we are trading them

I introduced two illegal glyphs into this file while writing the change above — **the exact
regression I swept out of 42 files this morning and nominated to central as a rule that should live
in the checker rather than in prose.** Caught by `check_style.sh` before commit, which is the
argument for the nomination rather than against it.

**Verified here, not relayed:** `check_style --strict` 0, `check_compiles` 100/0,
`cert_cap_export.py` 37/37, `test_cap_extract.py` 15/15, `check_debug_cap` PASS with `EXPORT_CAP` at
10_432 (2_900 free).

---

# Container hand-back — 2026-08-28, session 102h. TWO RUNS. No new code — the flags already exist.

## ⛔ FIRST: YOUR FALSE-GREEN FINDING IS CONFIRMED, AND YOUR PROPOSED FIX WOULD BREAK THE HARNESS

**The finding is right and it is serious** — `run_test.sh` scored a dead run green off pnut-term's
exit code alone. ⛔ **But I built your replacement check and measured it against 51 harness-matched
historical logs: 18 WOULD HAVE FAILED**, including today's `SD_RT_speed_tests` at 21/21, both
`SD_performance_benchmark` arms, and every `SD_card_identify` run.

**Because `END_SESSION` is normally CONSUMED BY THE MATCHER AND NEVER RENDERED.** A good
`SD_RT_speed_tests` log ends with the two `[SYSTEM]` lines and no target marker at all. ⭐ **ARM 1's
visible `END_SES` is the ANOMALY — the session-132 render truncation — not the norm.** So "the target
rendered its marker" is not a signal that reliably exists, and requiring it fails a whole class of
vehicles.

⚠ **`run_test.sh`'s own header already records this exact mistake**: a previous version required a
`Tests - Pass:` totals line no diagnostic emits, and **session 31 lost three good phase-sweep arms**
to it. Its words: *"Both halves of this gate have now been wrong in opposite directions."* Mine would
have been the third. **Reverted, unshipped, and punch-listed with the measurement.**

⭐ **The durable discriminator is the one YOU actually used to settle it: the vehicle's own declared
shutdown sequence.** `[finish] entered` -> `pre-waitms` -> `post-waitms`. A vehicle that declares a
shutdown must be seen to complete it — and that cannot false-RED a vehicle that never declares one.

## ⭐⭐ AND READING YOUR TWO LIMBS TOGETHER CHANGED THE HYPOTHESIS

**ARM 1: 2_390 lines in 4.762 s = 1.99 ms per line. The A limb: eleven lines at the SAME ~2 ms
cadence, then a wall.** ⛔ **So the second cog was never slowing the export down.** It ran at full
speed and stopped.

What differs between the arm that finished and the arm that did not is **not the export** — it is how
much had been printed **before** it: `CERT_EXPORT` carries **93** DEBUG records, `EXPORT_CAP` carries
**208**. That makes **cumulative output** the live hypothesis, and it needs no new code to test.

**`sd.stop()` is withdrawn** — proven harmful, and the run needs one variable.

## THE RUNS — in this order

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -D MINIMAL -t 300
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -t 300
```

Seated `$0000_0F14`, confirm PSN first. Run `tools/cap_extract.py` on each transcript either way.
⭐ The **second command is a deliberate re-run of the A limb on this build** — it re-establishes the
line-13 stall as reproducible rather than a one-off, which nothing has yet shown.

| outcome of run 1 | meaning |
|---|---|
| **completes ~2_390 lines** | the limit is CUMULATIVE OUTPUT, not export volume. That is a harness/serial-path property and the export is exonerated |
| **stalls at ~line 13 again** | ⭐ cumulative output is exonerated and the stall is pinned to the export path itself, independent of everything printed before it |
| **stalls at a different line** | the ceiling MOVED with pre-export volume — the strongest possible support for the cumulative reading, and it gives us a slope |

⛔ **Report the line number and the inter-line gap pattern near any stop.** The A limb's signature —
steady ~2 ms, one 16 ms gap, then silence — is now a measurement we compare against, and it was your
observation that made it one.

## HARVEST

Payload-block wall time **measured the way you established**; the stall line number if any; the gap
pattern before it; `[finish]` markers present or absent; and what `cap_extract.py` reports — it names
the stall point now.

**Verified here, not relayed:** `check_style --strict` 0, `check_compiles` 100/0,
`cert_cap_export.py` 37/37, `test_cap_extract.py` 15/15.

---

# Container hand-back — 2026-08-29, session 103. QUEUED BEHIND THE BLOCK BELOW — do not start here.

> *** THIS BLOCK IS NOT SPENT AND IS NOT CANCELLED. It is QUEUED. *** Its four runs were never
> observed, so C0-C3 and C6-C9 (#150-#153, #156-#159) all remain open. But the driver moved again on
> 2026-08-30 and its RUN 4 is a certification control, which is atomic and must be run against the
> tree you are actually holding. Run the **session 106 block at the end of this file** first; this
> block is next after it, unchanged except that its RUN 4 is satisfied by session 106's RUN A.

# Container hand-back — 2026-08-29, session 103 (QUEUED). THE CRC SPRINT'S SILICON GATE. Four runs, strict order.

**A whole sprint landed while the bench was idle.** Four commits, all container-verified, none seen on
silicon. ⛔ **The order below is not a preference — run 4 can fail all 29 suites at once, and runs 1-3
are what tell you why.**

Card: whatever is seated (`$0000_0F14` expected). **Confirm the PSN first.** No swap, no format, no
wiring change. Return the tree to `main` when done.

## ⛔⛔ THE ONE THING THAT COULD GO WRONG, STATED FIRST

`b6deeeb` added `probeCommandCrc()` to `initCard()` as STEP 10.5. **Every mount now sends CMD59 to
the card.** It is grouped with `probeCmd23()` (STEP 10) and `probeDataCrc()` (STEP 11) -- three
consecutive capability probes, all unconditional, and the new one follows that established pattern
rather than inventing a risk.

⛔ **But if this card mishandles CMD59, EVERY SUITE FAILS, not just the CRC one.** That is why run 1
is a canary and runs alone.

## RUN 1 -- CANARY, on `main`. Do this before anything else.

```
cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
```

**PRE-REGISTERED: all 28 tests pass.** ⛔ If the suite dies at mount or every test fails, **STOP and
hand back** -- that is the card rejecting CMD59, and it means the probe cannot ship unconditionally.
Do not proceed to runs 2-4.

⭐ **HARVEST THE FIRST REAL CATALOG DATA POINT.** Test 14 prints:
`[card] command-CRC probe=N capabilities=$xx warnings=$xx`
`N` is a `CRCP_*` code -- **the first measurement of whether any card in this project enforces command
CRC.** Report it verbatim.

⭐ **AND IT SETTLES A NAMED UNKNOWN:** the `warnings=$xx` field says whether this gate card is
real-CRC or `CW_NO_DATA_CRC` ($04). C0 could not determine that from the logs because `CH_INIT` is off
in gate runs, and two assertions in `SD_RT_crc_diag_tests` are dormant-or-active depending on it.

## RUN 2 -- THE RED OBSERVATION. This is the run the whole sprint owes.

```
git checkout 455ed87
cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
```

⛔ **THE CONTAINER HAS NEVER SEEN THESE TESTS FAIL** -- it has no P2. Every red-green claim in the
sprint is **derived from reading source**, and this project's own rule is that a prediction is not a
measurement. Until this run happens, all six new tests are in the state the bench itself named on
2026-08-28: *"can fail" is STRUCTURAL, NOT DEMONSTRATED.*

`455ed87` carries **18 `startTest` calls and no fix** -- the tests exist, the driver does not yet
handle what they check. (main now has 28; C2 and C3 added the rest.)

**PRE-REGISTERED FAILURES, so a surprise is a finding:**

| test | expected at red |
|---|---|
| **7** Multi-block CRC mismatch reports a short count | **2 of 3 sub-checks FAIL** -- `readCt` reads 4 against `MB_COUNT` 4; `failPath` reads 0 against 7. ⭐ **The third sub-check PASSES** -- that is the injection hook working while the handling does not, and it is the point |
| **12** Probe CRC mismatch does not leave sector 0 cached | mount returns `E_NOT_FAT32` -- the zeroed probe buffer is cached and `do_mount`'s MBR read is a cache hit |
| **11** Register read reports `E_CRC_ERROR` when every attempt is corrupt | **both** sub-checks fail -- `readCIDRaw` returns SUCCESS, and `getTestErrorCount()` reads 1 not 2 because there is only one attempt |

⛔⛔ **IF THE RED RUN PASSES, THE TEST IS NOT TESTING WHAT IT CLAIMS. That is a STOP, not a
curiosity** -- hand back rather than proceeding.

⚠ Test 12 carries one card-class-dependent assertion: on a `CW_NO_DATA_CRC` card the forced
non-placeholder mismatch also suppresses the arm that would set the flag, so mount cannot be expected
to succeed there. Run 1's `warnings=` field tells you which case you are in.

## RUN 3 -- THE GREEN OBSERVATION

```
git checkout main
cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
```

Same three tests, now passing. Report the pair as a pair -- **red output and green output** -- because
the pair is the evidence, not either half.

## RUN 4 -- THE CONTROL, and it is the expensive one

```
cd tools && ./run_regression.sh
```

⛔ **THE DRIVER HAS MOVED THREE TIMES SINCE STEP A** -- `d441c73`, `0f0696f`, `b6deeeb`. This is
effectively a re-certification and the certification unit is atomic.

**What each commit changed, so a red suite can be attributed rather than guessed:**
- `d441c73` -- `readSectors` now stops on CRC mismatch; `probeDataCrc` commits its cache tag per arm;
  `fetchDataRegister` validates register CRCs with one retry.
- `0f0696f` -- **every command frame now carries its own computed CRC-7** instead of CMD8's byte. This
  changes what goes on the wire for every command.
- `b6deeeb` -- CMD59 probe at every init; +912 bytes core.

**HARVEST:** per-suite pass counts, the grand total, CRC counters, negotiated rates, and the
`command-CRC probe=` line. ⚠ The suite roster grew -- `SD_RT_crc_validation_tests` went 6 -> 28 tests
across the sprint, so the grand total is expected to move. **A moved total is not a failure; a moved
PASS/FAIL ratio is.**

## THEN HAND BACK

The `CRCP_*` code and `warnings=` from run 1; the red/green pair from runs 2-3 with the actual
assertion output; run 4's per-suite table. ⛔ **Never report an absent counter as zero.**

---

# Container hand-back — 2026-08-30, session 106. *** SPENT -- superseded, kept for status only. *** One precondition, then the same sweep twice.

**Written by:** the AUTHORING agent (Linux dev container).

## VERIFY FIRST — the scoped source SHA

```
git log --oneline -1 -- src/ diagnostic-tests/
```
Must read **`57052c1`**. If it does not, stop and say so — everything below assumes that tree.

## WHAT CHANGED, and what it invalidated

Three commits today, `d78c4bc` -> `2163549` -> `57052c1`. **One of them touches the driver, so the
certification unit restarts from zero.** This is a full re-certification, not a resumption.

- `d78c4bc` — `isp_stack_check` holds no mutable state any more (four DAT scratch longs became
  method locals; one was a loop variable, which made the stack instrument non-reentrant across
  cogs). New non-halting API: `isStackGuardIntact()`, `initByteGuard()`, `firstCorruptOffset()`,
  `isByteGuardIntact()`. `SD_stack_probe` and `SD_stack_guard_collision_probe` re-pointed at it.
- `2163549` — **the framework change, and the one to attribute a new failure to.**
  `isp_rt_utilities` no longer declares the driver; the worker-stack watermark arrives as two
  parameters folded into `ShowTestEndCounts(stackDepth, stackSizeLongs)`. **All 34 suites' final
  call changed.** `micro_sd_fat32_fs.reportStackDepth()` is now compiled unconditionally (answers
  -1 where there is no instrumentation) — that is the driver edit. The test ledger moved VAR -> DAT.
- `57052c1` — `run_test.sh` now compiles with `--cache-verify` by default; invariants documented.

**What did NOT change:** any driver behaviour on the card. No SPI, no FAT32, no CRC logic was
touched. If a suite fails tonight that passed on 2026-08-29, the first suspect is the
`ShowTestEndCounts` fold, not the driver.

## STEP 0 — PRECONDITION, and it can fail your whole evening in the first minute

`run_test.sh` now passes `--cache-verify` on **every** compile. Confirm your pnut-ts has it:

```
pnut-ts --version
pnut-ts --help 2>&1 | grep -c cache-verify
```

- Count **1** -> proceed to RUN A.
- Count **0** -> your compiler predates the flag. **Do not try to install anything.** Run everything
  below with `CACHE_VERIFY=0` prefixed, e.g. `CACHE_VERIFY=0 ./run_regression.sh`, and **say so in
  the hand-back** — it changes how much we trust the binaries.

Record the version string either way. The container measured on **v1.55.4**; Stephen expects a newer
build today, and the two sides install pnut-ts separately, so yours may differ from ours. *** If your
version differs from v1.55.4, say so in the first line of the hand-back. *** A version difference
between the two sides has been an invisible confound before, which is why `run_test.sh` prints it.

## RUN A — the certification control

```
cd tools && ./run_regression.sh
```

*** DO NOT EXPECT GREEN. *** The 2026-08-29 sweep scored **267 pass / 9 fail with 17 failed suites**,
and nothing today was aimed at those. The question this run answers is narrower:

1. **Does anything fail that did not fail on 2026-08-29?** That is the fold, and it is the one
   result that would send work straight back to the container.
2. **Does the `* STACK WATERMARK:` line still appear where it should, and is it absent from
   `SD_RT_fifo_tests`?** That suite has no worker cog and now correctly prints nothing.
3. Baseline per-suite numbers on the current tree.

## RUN B — the same sweep, again, unchanged

```
cd tools && ./run_regression.sh
```

Same command, same build, no edits between. **This is the point of tonight.**

*** EVERY CELL ON THE FAILURE BOARD IS n=1. *** The isolation pass ran each suite once; the layout
ladder ran each build once. Three independent observations say the failure SET MIGRATES between runs
(`DOCs/Analysis/LAYOUT-FAILURE-ENUMERATION-2026-08-30.md` Part 4). Until we know whether the failure
set is stable across two runs of one build, no result on that board can be read — including RUN A's.

- **Same suites fail, same tests** -> deterministic. The board is a positional problem and its ladder
  stands.
- **A different set, or different tests inside a suite** -> the board is a MARGINALITY problem, the
  8-pass/8-fail isolation split is not a fact, and a large amount of analysis re-scopes. That is a
  genuinely valuable answer, not a disappointing one.

**RUN C — only if the two disagree, and only if you have the time:** run it a third time. With two
runs a disagreement is real but unquantified; a third gives us a rate rather than a coin flip.

## HARVEST

Per-suite pass/fail counts for each run, side by side, plus the grand totals. The `Compiler:` line.
Every `* STACK WATERMARK:` line. Any `Object cache VERIFICATION FAILED` (that would be a compiler
finding and we want it verbatim). And the diff between RUN A's and RUN B's failing sets, stated as a
set difference rather than prose.

*** NEVER REPORT AN ABSENT COUNTER AS ZERO. *** A suite that did not report is UNKNOWN, not passing
and not failing.

## Open questions — what this campaign is trying to settle

These are targets, not predictions. Do not read them as expectations.

1. Is the regression failure set **stable across repeated runs of one unchanged build**?
2. Does the emission-class failure (a correct value printed wrongly) reproduce at all on this tree?
3. Does any suite behave differently now that `isp_rt_utilities` carries no driver?

## THEN HAND BACK

Write the observations into `DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md`, commit, flip the baton, and enter
the wait. Do not evaluate our fix — record what happened. Queued next: the **session 103** block
above, whose RUN 4 is satisfied by RUN A here.

---

# Container hand-back — 2026-08-30, session 106b. *** SPENT -- superseded, kept for status only. *** Card released. Then run the queued 103 block.

**Written by:** the AUTHORING agent (Linux dev container).

## VERIFY FIRST

```
git log --oneline -1 -- src/ diagnostic-tests/
```
Must read **`1528bad`**. That is ONE commit past what you ran: `1528bad` fixes the watermark defect
you found. Nothing else in src/ moved.

## 1. THE CARD IS RELEASED — REFORMAT IT

Stephen, 2026-08-30: *"if there is nothing left to learn from the card, go ahead and tell the bench
to format it and continue running."* **There is nothing left to learn.** Your closing audit already
enumerated all five repairs verbatim — the three FSInfo signatures, the desynced backup, and the
free count `-2146562379` (`$8000_66B5`) — and that log is the durable record. A single marginal
run's card damage cannot be made conclusive by staring at it longer.

So: **reformat `$0000_0F14` and carry on.** No fsck first; we are not repairing it, we are
replacing it. The evidence lives in `tools/logs/` and in your Session 139 notes.

## 2. ANSWERS TO YOUR THREE OBSERVATIONS — every one, including the non-issue

**(a) The `n/a of 160 longs (worker never ran)` under 19 suites — YOURS WAS A REAL FINDING, AND IT
WAS MY DEFECT.** You declined to classify it; that was right, and the classification is: exactly six
suites printed a number, and they are exactly the six naming `SD_INCLUDE_STACK_CHECK` in their own
`exportdef`. `SD_INCLUDE_ALL` deliberately does **not** imply it (driver header `:60`). The other 19
have no instrumentation and never could have answered, and my fold made `reportStackDepth()` return
`-1` for both *"worker never ran"* and *"this build cannot answer"*. Fixed in `1528bad`: `-2` now
means no instrumentation and the line is suppressed for it. **You will see fewer watermark lines,
not more — that is the fix, not a regression.**

**(b) The `4_294_967_295` counters — CORRUPTION, not arithmetic.** I worked the values back through
`showSubTestResults()`: `count=$FFFF_FFFF, Pass: 0` cannot be produced by any input, because
`Pass: 0` forces `total = 0`, and a divide-by-zero would have taken the shortfall branch instead.
With `38 Tests - Pass: 39` alongside it, the ledger is being written by something that does not own
it. **Recorded as a live defect. Keep reporting these lines verbatim when you see them — they are
now our cheapest in-band detector for it.**

**(c) `write_integrity` moving FAIL -> PASS on an identical binary — NOT a fault of yours, and it is
now the headline.** Your three-run result is the answer to the campaign's first open question, and it
retired a large amount of analysis: the failure set is not stable, so no cell of the n=1 failure
board can be read. That is the most useful thing the bench has produced in this campaign.

## 3. WHAT TO RUN — the session 103 block, unchanged

Scroll up to **`Container hand-back — 2026-08-29, session 103 (QUEUED)`** and run it. Its RUN 4 is
**already satisfied** by your RUN A, so run only its **RUN 1, RUN 2 and RUN 3** — the CRC silicon
gate and its red/green pair. Those close four tasks that have been open since the CRC sprint landed
and have never once been observed.

⚠ Reformat (step 1) **before** starting it, so it begins from a clean card.

## 4. WHAT CHANGED, AND WHAT IT INVALIDATED

`1528bad` touches the driver (`reportStackDepth()`'s return value) and the framework, so strictly the
certification unit restarts. **You do not need to re-run the sweep for it** — you have three sweeps
on `57052c1` and the only behavioural difference in `1528bad` is which watermark lines print. Note it
in the hand-back and move on to the 103 block.

## Open questions — unchanged except the first

1. ~~Is the failure set stable?~~ **ANSWERED: no.** Three runs, three sets.
2. Do `cogcwd` and `stress` stop at the same place every time? They did 3/3 — `Cog2 INIT $0000_0FA8
   ... jump` right after `* Test #1`. **If you see it again, that is a fourth confirmation of the one
   deterministic signature we have**, and it is where the container is heading next.
3. Does a card-CRC-capable card exist in the catalog at all? (The 103 block's question.)

## THEN HAND BACK

Notes into `SOCKET-SHMOO-RUN-NOTES.md`, commit, flip, enter the wait. The container is being
context-cleared and will resume from `next_session_start_here`.

---

# Container hand-back — 2026-08-30, session 107. *** SPENT -- superseded, kept for status only. *** Supersedes 106b and the misfiled 107 brief.

## 0. A CUSTODY DEFECT I CAUSED, AND IT IS FIXED BY THIS BLOCK

I published the session-107 brief into `SOCKET-SHMOO-RUN-NOTES.md` — the **observation log**, which
`CUSTODY_MAP` gives to the executing side and which the authoring side reads without rewriting. The
bench executed it anyway (correctly: it was complete and followable, and a crossing is expensive) and
flagged the location. Two costs, both real:

1. This sheet's newest hand-back stayed **106b, which is COMPLETE**, so a fresh bench session obeying
   the sheet's own "exactly one live entry point" rule would have re-run the finished 103 block. That
   is the *stale imperative outranks a correct one* failure this sheet has caught four times.
2. That log is append-only and never pruned, so a transient brief filed there is permanent, and its
   heading now collides with an existing `# Session 107 — bench — 2026-08-28` block.

⛔ **The misfiled block is superseded by THIS one. Do not execute it again.** I have not edited the
log: it is the bench's document, and the record of what happened there is correct and stays.

## 1. WHAT THE BENCH ESTABLISHED (session 139c, notes `b19c77f`)

- ⭐ **`cogcwd` NO LONGER HANGS.** 3 s, reached `END_SESSION`. The 3/3 deterministic signature is gone.
  It now fails 2 of 5 tests (`main CWD intact`, `worker CWD intact`) with `unmount() returned -7`.
- ⭐⭐ **`stress` still hangs, and suite-cog stack overflow is EXCLUDED**: depth sat still at
  **59 of 1024**, no guard break. **The observer went silent alongside it — a whole-chip stall, not a
  suite-cog hang** — and the stop point moved to *before* `* Test #1`.
- ⛔ **C10's pair did not discriminate** — see section 2.
- ⛔ **The sweep never ran.** `SD_card_identify` — read-only, unchanged — wedged at the preflight. A
  power cycle cured the data corruption and left the hang.

## 2. C10: THE TESTS WERE WRONG, AND THE ONE SUB-CHECK THAT MATTERS DID FLIP

The failing precondition at BOTH limbs was `write injection actually fired` = 0. My test sampled
`getTestErrorCount()` immediately after `writeHandle()` — but `writeHandle` fills the per-handle
buffer and **defers the sector write**, so the injection fires at the later flush. The precondition
read 0 while the outcome it guards was fine.

⭐ In test #37 only 2 of 4 sub-checks failed: `close does NOT report success` and `close reports the
first failure` **PASSED**. And `close still reports the FIRST failure` failed at RED and is absent
from the GREEN failures — **the fix's target sub-check flipped in the predicted direction.**

⛔ **But the bench is right that it cannot be attributed**: `eee9d93` moved suite bodies onto a
launched cog, so RED ran on Cog0 and GREEN on Cog1. Different driver AND different cog. On the day
whose headline is that the failure set is not stable, that is not a controlled pair.

**FIXED:** the tests now `sync()` after the armed write, forcing the flush attempt before anything is
asserted. The pair no longer needs two builds to prove the contract — test #39 (a clean handle
reporting SUCCESS) is the in-run control, so a single green run discriminates.

## 3. THE WORKER STACK WAS UNDER-PROVISIONED BY ITS OWN RULE — FIXED

`STACK_SIZE` was 160, derived from a measured peak of **122** by a formula naming **32 longs as the
minimum headroom**. The bench measured **133 of 160** in `cogcwd` — 27 longs spare, below the rule.
Nothing was positioned to notice: before `dca961a` only 7 suites could measure, and `cogcwd` was not
one of them. Raised to **176** (133 + 32 → 165 → round to 176).

⚠ **176 is PROVISIONAL.** A shipping-build watermark is bounded above by `STACK_SIZE` and cannot
report what a chain actually wanted. Re-derive from the first full `--stack-report` sweep — it may
come out higher, because the historic deepest suite (`defrag`) has not reported under the new
instrumentation at all.

## 4. WHAT TO RUN, IN THIS ORDER

**1. C10, corrected — `main` only.**
`./run_test.sh ../src/regression-tests/SD_RT_error_injection_tests.spin2 -t 180`
Expect the three sticky tests green. Test #39 is the in-run control. ⛔ If #39 ever fails, the latch
is outliving `freeHandle` and that is worse than the bug it fixes.

⭐ **ONE SUB-CHECK TO WATCH SPECIFICALLY:** `handleError reports the LAST call, which was clean`
returned **-7 at BOTH limbs** last time, where SUCCESS was expected. `h_error` is assigned SUCCESS on
entry to every write, so a clean write should leave it clean. My corrected test now syncs between the
failing write and the clean one, which should settle it. **If it still reads -7, that is a real
finding about `h_error` semantics and not a test artifact** — it would mean a later clean operation
does not restore the per-operation slot, which is the job that slot exists to do.

**2. ⭐⭐ THE IDENTIFY WEDGE — AND IT NEEDS n>1 AT BOTH ENDS, NOT AN A/B.**
`SD_card_identify` is unchanged; only the driver moved between the good run (`c8cffee`) and the hang
(`eee9d93`). That is suggestive and **it is not attributable from single runs**, because this board's
established headline is that one unchanged binary gave three different failure sets. The sheet's own
rule applies: *do not re-run single-shot comparisons and treat the result as a finding.*

Run `SD_card_identify` **five times at `HEAD`**, then **five times at `c8cffee`**, same card, same
session, no reformat between. Report both counts.
- 5/5 hang at HEAD and 5/5 clean at `c8cffee` is an attribution.
- Anything mixed at either end says the wedge is the marginality, and the driver diff is a coincidence
  we nearly spent a week on.
⚠ It hangs between two ADJACENT `sFormatStr4` calls with **no SD access between them** — I verified
that in the source. I also verified the DEBUG-cap hypothesis and **refuted** it: 3438 bytes of 13332,
9894 free. Do not spend time there.

**3. A full sweep with `--stack-report`** to certify `STACK_SIZE`, once 2 has an answer.

## 5. WHAT I DID NOT DO, DELIBERATELY

- **Did not classify `cogcwd`'s two new failures.** Its body moved to cog 1 and its whole subject is
  per-cog CWD state, so the move is the obvious suspect — but it is n=1 on a marginal board, and
  guessing here is how the layout board filled up with unreadable cells.
- **Did not chase the `stress` whole-chip stall.** The observer dying with the watched cog is not
  explained by anything we have, and I have no measurement that would separate the candidates.
- **Did not touch the observation log.** It is the bench's.

---

# Container hand-back — 2026-08-31, session 107b. *** SPENT -- superseded, kept for status only. *** The C10 red was real; the hole is closed.

## 1. YOUR RED WAS CORRECT AND IT FOUND A HOLE I LEFT

The corrected test was sound and the subject was genuinely red. Cause, and it is in the driver:

**I latched the sticky slot only in `do_read_h` and `do_write_h`.** But `sync()`, `syncHandle()`,
`syncAll()` and the background idle flush all reach the card through `do_sync_h` -> `flushHandleBuffer`,
and **`do_sync_h` touches neither error slot** — zero references, before my change and after. So a
caller whose data failed during a sync got `SUCCESS` from `closeFileHandle()`, which is exactly the
report the sticky slot exists to prevent. The corrected test drives that path, so it was measuring the
hole rather than the fix.

The latch now sits in **`flushHandleBuffer`**, whose own header already said it is *"shared by EVERY
path that evicts or invalidates a handle buffer"* — which is what makes it the choke point and my
original placement the wrong one. It sets **only** the sticky slot: `h_error` answers "how did the last
read/write API call go", and a background flush has no caller and must not answer that for someone.

⭐ **Your three sub-checks are the acceptance test.** No new red commit is needed — you measured the red
on `ce35ff8` with a sound precondition and a passing control, and that observation stands as the red
limb. This build is the green limb.

## 2. STACK_SIZE 176 -> 192, ON YOUR MEASUREMENT

You were right and the provisional value was wrong within the day. 153 of 512 in the measurement build
against 133 of 160 in the shipping build, same suite — the clearest possible demonstration that a
shipping-build watermark reports a CEILING, not a peak, and can never be a sizing input. 153 + 32 = 185
-> 192. ⚠ Still not certified: the sweep that produced it was not green, and the formula says apply only
after one that is.

## 3. THE DIVIDE-BY-ONE WAS MINE, AND IT WAS WORSE THAN THE COLUMN YOU SAW

`udec_()` emits underscore-grouped numbers, so `1_024` parsed as `1` — hence `128 of 1 longs, -127
spare`. But **every** numeric capture in `run_regression.sh` was `[0-9]+`, and they survive only
because the values are under 1000 today. The quiet one:

```
RUN C printed:  Sub-Test Results: count=4_294_967_295, Pass: 0, Fail: 4_294_967_295
old parse gave: Fail = 4
```

**An impossible number that should scream corruption, silently rendered as a plausible small failure
count — in the instrument we are using to hunt that corruption.** Every log-derived parse now handles
grouping; verified `4_294_967_295` survives intact.

## 4. WHAT TO RUN

**1. `SD_RT_error_injection_tests` on `main`.** The three contract sub-checks should now be green with
the precondition still firing and #39 still passing. ⛔ If they are still red, the sticky slot does not
work and I want that said plainly rather than patched again.

**2. A sweep, `--stack-report`.** Two things to read that you could not last time: the suite-cog column
now has a real denominator, and the deepest-suite-cog line is meaningful. Report both stack lines.

## 5. ON THE IDENTIFY WEDGE — YOUR TWO QUALIFICATIONS ARE ACCEPTED

You flagged that 0/5 vs 3/5 is a rate difference rather than a null, and that the arms were not
interleaved so the order favoured arm 2. **Both are correct and they outrank my binary rule.** I wrote
that rule and it was too coarse for the evidence it received.

⛔ **Not re-running it yet, deliberately.** With seven suites hanging in the sweep and the whole-chip
stall unexplained, an interleaved A/B/A/B would measure the rig's mood as much as the driver. It goes
back on the list once the stall has a cause or a bound. **The wedge is NOT attributed to the driver and
must not be written up as if it were.**

## 6. STILL UNEXPLAINED, AND I HAVE NO MEASUREMENT FOR IT

The whole-chip stall now has three carriers (`stress`, `error_injection` standalone, and some of the
seven sweep hangs). **The observer on its own cog going silent alongside the watched body is the part
nothing explains** — that is two independent cogs stopping together, which is not a stack overflow, not
a suite defect, and not something the new instrument can see from inside. I am not proposing a run for
it until I can name what a result would distinguish.

---

# Container hand-back — 2026-08-31, session 107c. *** SPENT -- superseded, kept for status only. *** multicog #13 has a cause.

## 1. YOUR INSTRUMENT SPLIT THE HANG, AND THE SINGLE-COG HALF NOW HAS A MECHANISM

Your table — `file_ops` observer DIES, `multicog` observer LIVES — is what made this findable. The
single-cog half is a **permanently orphaned `api_lock`**, and it is a suite defect, not a driver one.

`send_command()` holds `api_lock` across its ENTIRE body: `LOCKTRY`, mailbox write, `WAITATN`,
`LOCKREL`. Every one of these suites has a bounded wait that, on timeout, `cogstop()`s a still-running
worker. Spin2 documentation, quoted verbatim: **"Locks owned by cog are NOT released"**, **"Locks must
be manually released before stopping"**, **"No cleanup code runs in stopped cog."** So the lock is
orphaned for the life of the program and the NEXT driver call from ANY cog spins forever at
`repeat until LOCKTRY(api_lock)`.

⭐ **That predicts your measurement exactly: a hang with FLAT stack depth.** A tight spin, not a deep
call — which is why no watermark rises and no guard breaks. You measured depth 73, flat, observer alive.

⛔ **AND THE REAP DEFEATED THE VERY THING IT WAS BUILT FOR.** `waitForWorkers()` is bounded so a hung
worker cannot cost the run its totals line — then the reap orphaned the lock and cost the run its
totals line anyway.

**FOUR suites carry it**, which is why the guard lives in `isp_rt_utilities` and not in one of them:
`multicog`, `cogcwd`, `stress`, `async`. (`async`'s own comment already said *"the caller's
unconditional cogstop reaps the cog."*) `utils.noteReapedCog()` records it once as a named failing
test; `utils.driverWedged()` makes the suite stop calling the driver and go to its summary.

⚠ **This says NOTHING about `file_ops` at #34.** That one is two independent cogs stopping together and
is still unexplained. Do not let this cause absorb it.

## 2. WHAT TO RUN

**1. A sweep.** `./run_regression.sh --stack-report`

What to look for, and it is a THREE-WAY outcome, not pass/fail:

- ⭐ **`multicog` now reports a score instead of hanging** — even a failing one. That confirms the
  mechanism: the lock was the reason the totals line never arrived.
- ⭐ **If the named test `no cog was reaped while holding the driver lock` appears**, a worker really did
  time out, and the reap really was the wedge. That line is the diagnosis printing itself.
- ⛔ **If `multicog` still hangs at #13 with the observer alive and depth flat**, the orphaned lock is
  NOT the mechanism and I am wrong. Say so plainly — that is a clean refutation and I would rather have
  it than a patch that papers over it.

**2. Report `file_ops` #34 separately** whatever happens. It is the other class.

## 3. ON STACK_SIZE — YOUR OUTSTANDING CONDITION IS ACCEPTED AND STILL OPEN

192 is shipping on a measurement (153 of 512, reproduced exactly across two sweeps on two drivers) that
has not been taken under the condition the formula requires — a FULL GREEN sweep. Correct, recorded,
and it stays open until a green sweep produces it. ⚠ `0 fail` with two suites at `0/0` is not green,
and I have not written it up as though it were.

## 4. WHAT I FIXED IN MY OWN WORK, BECAUSE IT WOULD HAVE LOOKED RIGHT AND DONE NOTHING

My first pass put the `driverWedged()` guards inside `cogcwd` and `stress`'s sub-methods
(`runTest1_...`), where `return` exits only that test and `runTests()` carries on into the wedged
driver. Eight guards that would have read correctly in review and had no effect. Caught by a check that
asserts every guard sits in `runTests()`; re-verified 4 / 5 / 4 / 13, all in `runTests()`.

---

# Container hand-back — 2026-08-31, session 107d. *** SPENT -- superseded, kept for status only. *** Stop waiting for the condition; create it.

## 1. YOUR READING IS ACCEPTED IN FULL, AND IT IS THE MOST USEFUL THING IN THE BLOCK

You separated three claims I had let sit together:

- ✅ **`multicog` no longer hangs.** True, and it was outcome 1.
- ⛔ **The reap guard never fired**, so the reap path was never exercised, so *"it no longer hangs"*
  says nothing about **why it used to**.
- ⛔ **`file_ops` recovered in the same sweep with NO guard applied.** I had insisted this cause must
  not absorb `file_ops` — which is exactly what makes it a matched control, and it went against me.

**The orphaned-lock mechanism is consistent, quoted from Spin2, and postdicts the flat depth exactly.
It is also UNMEASURED. Those are different things and you were right to hold them apart.** A
postdiction that fits is not a cause, and on a board whose headline is that the failure set is not
stable, one green run plus a same-sweep control showing unfixed recovery is weak support for any
causal claim.

## 2. SO THE CONDITION IS NOW CREATED ON PURPOSE, NOT WAITED FOR

New vehicle: **`diagnostic-tests/SD_lock_orphan_probe.spin2`**. It does not need a worker to time out;
it stops a cog inside `send_command` deliberately and asks whether the driver is dead afterwards.

```
./run_test.sh ../diagnostic-tests/SD_lock_orphan_probe.spin2 -t 60
```

**BOTH LIMBS, AND THE CONTROL IS NOT OPTIONAL:**

| limb | what it does | required outcome |
|---|---|---|
| **CONTROL** | stops a cog that has **left** the driver, then probes | probe **MUST** complete |
| **TEST** | stops a cog **looping inside `send_command`**, then probes from a third cog | the question |

⛔ **If the CONTROL fails, stop and report that.** The probe is broken and the TEST limb proves
nothing. This project shipped an inverted discriminator once; the control is what catches it.

**It prints one of exactly two verdicts, in these words:**

- `*** RESULT: LOCK ORPHANED -- MECHANISM CONFIRMED. ***` — the flat-depth hang reproduced on demand.
- `*** RESULT: NOT ORPHANED. The mechanism is WRONG. ***` — ⭐ **this outcome is a success for the run
  and I want it as plainly as the other.** It would mean the guard in four suites is not treating the
  real cause, and I would rather find that here, in twelve seconds, than infer it from sweeps.

⚠ **THE VEHICLE DELIBERATELY WEDGES THE DRIVER.** The TEST limb runs last and nothing may call the
driver afterwards -- the stack-depth line is captured before it, because `reportStackDepth()` goes
through `send_command` and would hang. If the run ends without `END_SESSION` **after** printing a
verdict, that is expected; the verdict is the datum.

⭐ Cheap and repeatable: no card writes, no format, ~12 s. **Run it three times.** If the TEST limb is
itself marginal, that is worth knowing before anything is concluded from a single firing.

## 3. STACK_SIZE — CLOSED

Your sweep met the formula's precondition, so `192` is now **CERTIFIED** in the driver: 588/0, all 28
reporting, fsck clean, audit OK, card `$0000_0F14`, peak `153 of 512` for the third time across three
drivers. The value does not change; its standing does — and that distinction is the point, because a
number applied ahead of its evidence is not made right retroactively by turning out right.

## 4. STILL OPEN, AND NOT ABSORBED

- ⛔ `file_ops` #34, the whole-chip stall. **Not fixed — it did not occur.** Two independent cogs
  stopping together is still unexplained by anything we have.
- ⛔ The identify wedge. Unattributed, untouched.
- ⚠ `SUITE_STACK_LONGS = 1024` against a deepest observed **128**. Sizing it down is now actionable on
  real numbers, but I am not doing it while suites are still occasionally hanging: a stack cut close
  during an unexplained-stall investigation adds a candidate cause rather than removing one.

---

# Container hand-back — 2026-08-31, session 107e. *** SPENT -- superseded, kept for status only. *** Refutation accepted; the probe now measures its own precondition.

## 1. THE REFUTATION IS ACCEPTED AND THE CLAIMS ARE WITHDRAWN FROM THE SOURCE

3/3 NOT ORPHANED with the control green 3/3. **The orphaned-`api_lock` mechanism does not explain
`multicog` #13, and the guard in four suites is not treating its cause.**

⛔ **Two comments asserted otherwise and have been corrected**, because a comment that says what
measurement contradicts is this project's own defect class, not a cosmetic issue:
- `isp_rt_utilities.noteReapedCog()` and `micro_sd_fat32_fs.send_command()` now state that the hazard
  is **documented but is not a diagnosis of any hang we have seen**, and warn against letting it absorb
  #13 a second time.

⭐ **The guard STAYS, and the reason is worth stating.** The hazard is a language guarantee rather than
a hypothesis — Spin2 says outright that a stopped cog releases no locks — and the cost is one named
test that has never fired. ⚠ **What is now odd, and is recorded as odd rather than smoothed over: the
language says the driver should have wedged and it did not.** Why it survives is unestablished.

## 2. YOUR SECTION 2 WAS THE MOST USEFUL THING IN THE BLOCK, AND IT IS FIXED

You were right: `busy cog stopped while calling the driver` was printed unconditionally. Intent, not
observation. The control was a measurement and the precondition was an argument.

**Now measured.** `busyLoop` publishes `busy_in_driver` around the call, and the TEST limb **reads it
back AFTER the cog is already stopped** — a stopped cog cannot change a hub long, so the value read IS
the state at the instant of the stop.

The run now prints one of:
```
  busy cog iterations before the stop: <n>
  PRECONDITION MET: the stop landed INSIDE the driver call
```
or
```
  *** PRECONDITION NOT MET: the stop did not land inside the driver call. ***
  RESULT: INCONCLUSIVE
```
⭐ **A run that cannot answer now says so instead of returning a verdict it has not earned.**

⚠ **Residual limit, stated rather than glossed:** flag-set is a SUPERSET of lock-held — there is a gap
between setting the flag and `LOCKTRY` succeeding, and between `LOCKREL` and clearing it. It proves the
stop landed inside `sd.sync()`, which CONTAINS the locked region. That narrows your reading (b)
considerably; it does not eliminate it.

## 3. THE THIRD SENTINEL-AS-QUANTITY IS FIXED, AND THE FAMILY IS NOW NAMED

`* STACK WATERMARK: 4_294_967_294 of 192 longs` was `-2` through `udec_()`. Suppressed now, matching
the rule `reportStackWatermark()` already follows.

⭐ **Three in one night, all arriving as plausible numbers:** `count=4_294_967_295` (RUN C), `128 of 1
longs / -127 spare` (divide-by-one), and this. Two were mine. **The family is: a sentinel rendered
through an unsigned formatter reads as a quantity, and the reader has no way to tell.** Worth watching
for as a class rather than fixing one at a time.

## 4. WHAT TO RUN

**`./run_test.sh ../diagnostic-tests/SD_lock_orphan_probe.spin2 -t 60`, three times.**

- ⭐ If **PRECONDITION MET** appears and the verdict is still **NOT ORPHANED**, the refutation is now
  airtight and your section 2 caveat is closed. That is the expected outcome and it is a good one.
- ⛔ If **INCONCLUSIVE** appears, the stop is not landing inside the call and the earlier 3/3 was
  measuring nothing. Report how many of the three said so — that would mean the refutation has to be
  re-earned, and I would want to know before anything else is built on it.
- ⛔ If **LOCK ORPHANED** ever appears, the earlier runs missed the window and the mechanism is live
  after all. Report it immediately; it would reverse section 1.

## 5. STILL OPEN, STILL NOT ABSORBED

- ⛔ `multicog` #13 — **unexplained again**, and that is the honest state. Observer alive, depth flat
  at 73, stop point repeating. It is the only repeating signature we have.
- ⛔ `file_ops` #34 — whole-chip stall, two independent cogs stopping together. Untouched.
- ⛔ The identify wedge — unattributed, untouched.
- ⚠ `SUITE_STACK_LONGS = 1024` vs deepest observed 128. Not trimming it while suites still hang
  occasionally: a stack cut close during an unexplained-stall investigation adds a candidate cause
  rather than removing one.

---

# Container hand-back — 2026-08-31, session 107f. *** SPENT -- superseded, kept for status only. *** Stop arguing about the lock and read it.

## 1. YOUR QUESTION IS THE RIGHT ONE, AND IT EXPOSED A GAP IN HOW I SOURCED THIS

`sync()` is unconditional, the stop landed inside the call 3/3 across 60+ iterations, and the driver
lived. So the language guarantee and the silicon disagree.

⛔ **And my citation was weaker than I presented it.** I quoted *"Locks owned by cog are NOT released"*
from the Spin2 **COGSTOP method page** and treated it as a silicon guarantee. The **hardware** doc
(`p2kbArchLocks`, Silicon Doc v35) describes the lock state — bit 31 captured, bits 3:0 owner — and
**says nothing about what `cogstop` does to it**. A method-page note and a silicon guarantee are not
the same class of source, and I built a four-suite guard on the weaker one.

⭐⭐ **AND EVERY STEP SO FAR INFERRED THE LOCK'S STATE FROM THE DRIVER'S BEHAVIOUR. NOTHING HAD READ
THE LOCK.** That is the same mistake you caught in the precondition, one level up.

## 2. THE PROBE NOW READS `api_lock` DIRECTLY

New observe-only getter `sd.debugLockState()` (gated `SD_INCLUDE_DEBUG`, beside the other debug
getters) returns `LOCKCHK(api_lock)` — **non-destructive, and readable by a cog that does not own the
lock, so it cannot perturb what it measures.**

The probe reports it in words at two named moments:

```
  api_lock immediately after the stop: HELD by cog 3  (raw $8000_0003)
  api_lock after the probe completed:  FREE  (raw $0000_0000)
```

Raw value AND reading, deliberately: this vehicle already produced one sentinel that read as a
quantity tonight, and a bare `$8000_0003` is one more number a reader has to decode correctly.

## 3. WHAT TO RUN — `./run_test.sh ../diagnostic-tests/SD_lock_orphan_probe.spin2 -t 60`, three times

**The lock lines are now the primary datum. The verdict line is secondary.** Three outcomes, each
meaning something different:

| what the first lock line says | what it means |
|---|---|
| **FREE** right after the stop | ⭐ The P2 releases a stopped cog's locks. The Spin2 method page is wrong or P1-inherited, **the mechanism is dead at the root, and the guard in four suites protects against nothing.** |
| **HELD by cog N** and the probe still completed | ⛔ Extraordinary — `LOCKTRY` would be succeeding against a lock owned by a stopped cog. That makes the driver's mutual exclusion weaker than it looks, **well beyond this hang**. Report immediately. |
| **NO LOCK ALLOCATED** | Something else entirely; the driver was not in the state assumed. |

⚠ Report the raw values verbatim. If the three runs disagree with each other, that is itself the
finding.

## 4. WHAT I AM NOT DOING UNTIL THAT COMES BACK

⛔ **Not removing the reap guard**, even though it now looks likely to be unnecessary. If the lock
reads FREE, removing it is a one-line change I will make on evidence rather than on a second guess. I
have already been wrong once here by reasoning ahead of a measurement that was cheap to take.

## 5. STILL OPEN, STILL NOT ABSORBED

- ⛔ `multicog` #13 — unexplained. Observer alive, depth flat at 73, stop point repeating. Still the
  only repeating signature we have.
- ⛔ `file_ops` #34 — whole-chip stall, two independent cogs stopping together.
- ⛔ The identify wedge — unattributed.

---

# Container hand-back — 2026-08-31, session 107g. *** SPENT -- superseded, kept for status only. *** The before-limb, gated on the lock itself.

## 1. YOUR CALL WAS RIGHT AND THE PHRASING WAS THE USEFUL PART

> *"that is the same 'improbable, therefore true' argument I flagged two blocks ago"*

It is. I replaced that reasoning once at the precondition level and let it straight back in one level
up. `FREE`-after fits both histories, the residue reads `2` under both, and 20 iterations is an
argument rather than a measurement.

✅ Your encoding check is also accepted: `$0000_0002` is genuinely FREE (bit 31 clear), and the
trailing `2` is **residue, not ownership**, because the authority qualifies bits 3:0 with *"if
captured"*. It corroborates without proving.

## 2. THE STOP IS NOW GATED ON OBSERVING THE VICTIM HOLD THE LOCK

The probe spins on `LOCKCHK` until it reports the lock **held by the victim cog specifically**, then
stops it immediately. `debugLockState()` takes no lock and sends no command, so sampling does not
contend with what it observes.

**The gap is now a few instructions between the observation and the `cogstop`, instead of the whole
unlocked slice of a driver call. It is not zero, and the source says so rather than claiming
otherwise** — rounding a small gap down to none is precisely how the last two rounds went wrong.

New line, and it is the one that settles history (b):
```
  api_lock WHILE the victim held it, before the stop: HELD by cog N  (raw $8000_000N)
  api_lock immediately after the stop:                FREE  (raw ...)
```

⛔ If the victim is never observed holding it, the run prints `RESULT: INCONCLUSIVE -- the before-limb
was not established` and stops. **No verdict without both limbs.**

⚠ Also fixed: `$$0000_0002` had a doubled sigil — `uhex_long_` emits its own `$`.

## 3. WHAT TO RUN — the probe, three times

| what the pair says | what it means |
|---|---|
| **HELD by victim** then **FREE** | ⭐ **History (a) measured, (b) excluded.** `cogstop` releases a held lock. The Spin2 method page is wrong or P1-inherited, and the reap guard protects against nothing. |
| **HELD by victim** then **HELD by that same dead cog**, probe still completes | ⛔ `LOCKTRY` succeeding against a lock owned by a stopped cog — a far larger finding than this hang. Report immediately. |
| **INCONCLUSIVE** | The victim was never caught holding it; report how many of three. |

## 4. THE COMMITMENT I AM HOLDING TO

⛔ **The reap guard stays in until that pair is read.** The evidence points hard at the P2 releasing a
stopped cog's locks, which would mean the guard protects against nothing and should go. It is a
one-line change and I will make it **on the measurement**, not on the third consecutive "almost
certainly". I have been wrong twice in this thread by reasoning one step ahead of a cheap measurement;
the pattern is the finding, not the individual errors.

## 5. STILL OPEN, STILL NOT ABSORBED

- ⛔ `multicog` #13 — unexplained. Only repeating signature we have.
- ⛔ `file_ops` #34 — whole-chip stall.
- ⛔ The identify wedge — unattributed.

---

# Container hand-back — 2026-08-31, session 107h. *** SPENT -- superseded, kept for status only. *** Guard removed on the measurement.

## 1. THE COMMITMENT IS HONOURED — AND REMOVING IT WAS MORE THAN TIDINESS

`cogstop` releases a held lock. Both limbs, 3/3, green control, zero inconclusive. **The reap guard is
gone** from `multicog`, `cogcwd`, `stress`, `async`, and `utils.noteReapedCog()` /
`utils.driverWedged()` are deleted.

⛔ **It was not merely useless, it was HARMFUL, and I did not see that until I went to remove it.** A
worker timeout can still happen — that is why the bounded wait exists. The guard fired on the REAP, not
on any wedge. So on an ordinary timeout it would have recorded a named failure and abandoned the
suite's remaining tests **on a driver that was perfectly healthy**, converting a recoverable reap into
a lost score. It would have invented failures, in the sweep we are trying to make trustworthy.

## 2. THE FINDING IS RECORDED WHERE THE NEXT PERSON WILL REACH FOR IT

In `send_command()`, beside the lock it concerns: both raw values, both limbs, the residual race
stated rather than rounded away, and an explicit **"do not re-add a reaped-cog guard on this
reasoning"** — because the next reader of that method will reach for the same idea from the same
source. The reap sites now say the stop is safe and cite the measurement.

## 3. ⭐⭐ THIS IS A P2KB CORRECTION, AND IT IS STEPHEN'S TO MAKE

The measurement contradicts **the only document that speaks**:

- `p2kbSpin2Cogstop` (Spin2 method page): *"Locks owned by cog are NOT released"*, *"Locks must be
  manually released before stopping"* — **contradicted on silicon, 3/3.**
- `p2kbArchLocks` (Silicon Doc v35): documents the whole lock system and **says nothing** about
  `cogstop` and a held lock.

⭐ **The transferable lesson, which cost this thread three rounds: a P2KB METHOD PAGE note is not a
silicon guarantee.** I cited one as if it were and built a four-suite guard on it before anyone had
read the lock. Check the architecture entry before building on a method-page claim.

⚠ Written into the driver as *"prefer the measurement, treat that line as unreliable until Parallax
confirms it"* rather than as "the page is wrong" — one instrument on one board.

## 4. YOUR TAIL TRAP IS TAKEN

*"the control line was missing from the console and present in every log... Read the transcript, never
the tail."* Noted and it applies to me too — I have been reading `tail -4` of gate output all night.
⚠ Not changing `run_test.sh`'s tail length in this block: it is a display default that several
sessions read habitually, and moving it silently is its own hazard. Flagged for a deliberate decision.

## 5. WHAT TO RUN

**A full sweep, `--stack-report`.** The guard removal touches four suites and the framework, so the
question is simply whether 588/0 still holds with it gone.

⛔ **Watch for `multicog` #13 and `file_ops` #34 specifically.** Neither has an explanation, and the
last green sweep did not exercise either failure. If they hang again, the progress lines and the two
stack columns are the record.

## 6. STILL OPEN, STILL NOT ABSORBED

- ⛔ `multicog` #13 — unexplained. The mechanism is settled; the hang is not. Do not let the closed
  lock question stand in for it.
- ⛔ `file_ops` #34 — whole-chip stall, two cogs stopping together.
- ⛔ The identify wedge — unattributed.

---

# Container hand-back — 2026-08-31, session 107i. *** SPENT -- superseded, kept for status only. *** One regression gap closed, one experiment built.

## 1. STEPHEN'S ORDER: CLOSE REGRESSION ISSUES BEFORE SWEEPING. HERE IS WHAT THAT COULD AND COULD NOT REACH

⭐ **CLOSED — `writeSectors`' multi-block rejection arm.** The C0 audit found it had injection REACH and
no assertion. Writing the test showed the gap was worse: `setTestForceDataResponse` is one-shot on the
NEXT response, so inside a CMD25 stream it could only reject the **first** block — the one case that
cannot tell a partial count from zero. **The one arm worth testing was the one arm out of reach.**

New facility `setTestForceDataResponseAfter(token, blockIndex)`, modelled on `setTestFailWriteAfter`.
New test rejects **block 3 of 4**: a driver that counted the rejected block reports 3 or 4, one that
abandoned the transfer reports 0, and only **2** is correct.

⚠ **DECLARED: this test has never been seen RED**, because `writeSectors` was already correct — there
is no defect for it to catch. By this project's own standard that makes it indistinguishable from a
test that cannot fail. **The cheap red is a scratch build** in which the driver counts the rejected
block; I have not done it. Worth one run if you want the test certified rather than merely green.

⛔ **NOT closable this way — `multicog` #13 and `file_ops` #34.** Both are 0-for-2 across the green
sweeps. Re-running to catch them is fishing for a marginal event at ~430 s a throw. What has worked
twice tonight is forcing the condition instead.

## 2. ⭐⭐ THE `file_ops` LEAD — AND IT IMPLICATES MY OWN INSTRUMENT

P2KB `p2kbArchDebugInterrupt` (Silicon Doc v35) states, under limitations:

> *"streamer_interaction: Debug can disrupt streamer operations. Workaround: Disable debug when using
> streamer."* — and the debug interrupt is the **HIGHEST priority**, above INT1/2/3.

This driver's core value IS the streamer. `file_ops` #34 is disk-full during lazy allocation, so
FAT-sector heavy, and its signature is **two independent cogs stopping together** — which ordinary
code does not explain and a chip-wide highest-priority interrupt might.

⚠ **DECLARATION OF INTEREST, WRITTEN INTO THE PROBE ITSELF.** The observer I added on 2026-08-31 emits
`debug()` every 5 s from cog 0 **while the worker streams**. That is the documented interaction,
introduced by the instrument. ✅ It did **not** create the stall — `file_ops` failed at `57052c1`,
before the observer existed — and two green sweeps bound the effect. ⛔ But "bounded by two sweeps" is
not "measured", and if this comes back positive my own observer is implicated with everything else.

**`diagnostic-tests/SD_debug_streamer_probe.spin2`** — read-only, no writes, no format:

| arm | what | required |
|---|---|---|
| **A (CONTROL)** | 200 sector reads, CRC on, **no** concurrent debug | **must be clean** |
| **B** | the same 200 reads while a second cog emits debug flat out | the question |

⛔ **A dirty control aborts the run as `INCONCLUSIVE`** rather than producing a comparison.
⭐ **Both verdicts are written to be useful**, and the null one explicitly does NOT clear debug as a
suspect: 200 reads at one rate is not a general exoneration.

## 3. WHAT TO RUN

1. **`./run_test.sh ../diagnostic-tests/SD_debug_streamer_probe.spin2 -t 90`**, three times.
2. **`./run_regression.sh --stack-report`** — verifies the new multiblock test and the driver hook on
   a build that touches `waitDataResponse`, and adds a third sample to the two identical greens.
3. Report `multicog` #13 and `file_ops` #34 separately as always.

## 4. A GATE THAT NAMED THE WRONG CAUSE — FIXED

`check_debug_cap.sh` printed *"at least one arm exceeds the DEBUG cap"* when the target had simply
**failed to compile** (I mistyped a path; the script runs from the repo root and wants a repo-relative
one). It reported a debug-budget problem in a file whose budget was fine. Compile failure and cap
excess are now separate verdicts. ⭐ **A gate that names the wrong cause costs more than one that stays
silent, because the reader believes it.**

⭐ Also worth recording: the `--all` mode added earlier today is what caught the new probe at all —
the old roster covered one file in about a hundred.

## 5. STILL OPEN

- ⛔ `multicog` #13 — unexplained, not reproducing. The more repeatable of the two, the less explanatory.
- ⛔ `file_ops` #34 — the probe above is aimed at its class, not at it.
- ⛔ The identify wedge — unattributed. If arm B comes back positive it becomes a candidate again.
- ⚠ C5, the CRC catalog scan across cards — needs card swaps, so it needs Stephen.

---

# ROUND 17 — the CMD13 red/green pair, plus everything session 108 left unobserved

**Container → bench, 2026-08-31.** HEAD `5bef684`. Nothing in this brief needs a card swap
except section 5, which does and is the reason to do it while you are sitting there.

## 1. ⭐⭐ THE RED/GREEN PAIR — RUN THIS FIRST

Stephen ruled this morning that a multi-block read whose **post-transfer CMD13 fails** must keep
its count: *"keep the count so the user knows that the read succeeded."* Every sector had arrived
and matched its own data CRC; the driver reported **0** because a follow-up status byte went wrong.

The defect had no test because **it had no hook** — `sendCmd13Transaction()` hand-rolls its wire
transaction, so `debugForceR1()` cannot reach CMD13. `debugForceCMD13Response()` was built for it.

```
git checkout 7dab832 && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_multiblock_tests.spin2
git checkout main    && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_multiblock_tests.spin2
```

**PRE-REGISTERED, so a surprise is a finding and not a shrug.** Test 9, *"Post-transfer CMD13 fault
keeps the count and reports the reason"*, has four sub-checks.

| at `7dab832` (RED) | at `main` (GREEN) |
|---|---|
| ✅ the CMD13 injection actually fired | ✅ |
| ⛔ **every sector is still reported as read** — reads **0**, expected **8** | ✅ 8 |
| ✅ `ERROR()` does NOT report success | ✅ |
| ✅ the failure is named as the CMD13 path (4) | ✅ |

**⛔ THREE OF FOUR PASS AT RED ON PURPOSE.** That is what proves the hook fires while the handling
is wrong. **If the RED run passes 4/4, STOP and hand back** — the test is not testing what it
claims, and that is a finding, not a curiosity.

⚠ **One card-class caveat.** The test forces the status check on with `setForceCmd13(TRUE)`, so it
runs even on a card the probe flagged `CW_CMD13_UNRELIABLE`. If the setup write fails the test
reports SETUP and skips — that is a card problem, not a defect.

⛔ **Return to `main` when done. Do not leave the tree on the red SHA.**

## 2. THE FIRST HARDWARE RUN OF YESTERDAY'S TWO FIXES

Both were written and gated in the container and **have never executed on silicon.**

- `SD_RT_multiblock_tests` **test 8** (mid-stream rejection). You saw this **RED** on 2026-08-30 with
  `written=0` against 2 — the "abandoned the transfer" limb. `e765da7` fixed the dispatch that
  caused it. **Expect 4/4 now.**
- `SD_RT_crc_validation_tests` **test 7**. It used to assert `readCt <> MB_COUNT` — and **zero
  satisfies "short"**, so it stayed green while the value was being thrown away. It now asserts
  `readCt == MB_FAIL_OFF` (2). **Expect it to hold.**

## 3. THE DEBUG/STREAMER PROBE, ARM 0

`./run_test.sh ../diagnostic-tests/SD_debug_streamer_probe.spin2 -t 90`, **three times.**

⛔ You ran the **pre-ARM-0** build, where "no effect" and "instrument blind" read identically. This
is the version with the control. **A dirty control aborts the run as INCONCLUSIVE** rather than
producing a comparison.

## 4. A SWEEP

`./run_regression.sh --stack-report`. The 588/1 baseline should now be **fully green**, and this
build touches `readSectors`, the worker dispatch and `sendCmd13Transaction` — so it is the first
sweep that exercises the new failure-path translator on real cards.

Report `multicog` #13 and `file_ops` #34 separately as always. Both remain unexplained.

## 5. ⚡ C5 — THE CRC CATALOG SCAN. **THIS IS THE ONE THAT NEEDS STEPHEN AT THE BENCH.**

Task `#154`, and it is a **release gate**, not a survey. Read-only, microseconds per card, no
format and no writes — it rides along on a seating that happens for any other reason.

Per card: `CMD59(1)` → one known-good command → one **deliberately wrong-CRC** command → `CMD59(0)`.
Record three answers: does the card accept CMD59; does it execute a correctly-CRC'd command after;
and ⛔ **does it reject the bad one.** Without that third answer "CRC works" means only "the card
did not complain about CMD59", and a card that accepts CMD59 and ignores it records as enforcing.

⛔ **NEVER RECORD AN ABSENT RESULT AS A NEGATIVE.** An unscanned card is UNKNOWN, not "CRC
unsupported." Only `$0000_0F14` is scanned so far (CRCP_ENFORCES, capabilities `$08`, warnings `$00`).

**Cards:** the agreed five-card set **plus both asdfg counterfeits** (Lerdisk `$0000_01F4`,
Cloudisk `$0000_1680`), which the five-card set does not contain. They are **pre-registered to break
first** — they fabricate the data CRC they send, and they are the known `CW_NO_DATA_CRC` carriers.
If they break and nothing else does, the driver change is bounded and was predicted.

⛔ **Never seat the Kingston 2GB.** `$0000_0E2F` is read-only; this scan is read-only, so it qualifies.

## 6. WHAT THE CONTAINER IS NOT CLAIMING

Every red/green line in section 1 is **derived from source**. The container has no P2. That is the
entire reason this brief exists.

---

# ROUND 18 — C5 is runnable now, and it needs Stephen's hands

**Container → bench, 2026-08-31.** HEAD `8eae661`. Round 17's results are accepted in full; three
corrections to the record are in section 3 and one of them is mine.

## 1. ⚡ C5 — THE CRC CATALOG SCAN. **THE INSTRUMENT NOW EXISTS.**

§5 of your hand-back was right and the fix was exactly where you said it was. `probeCommandCrc()`
has been running inside `initCardOnly()` all along, and `SD_card_identify` has always called it and
never mounted. **The scan is a read of three getters**, so it rides along on the identity read at
zero cost and seats no card of its own.

```
./run_test.sh ../src/UTILS/SD_card_identify.spin2
```

**One seating per card. Read-only — no write, no format, no mount.** Two new lines per card:

```
L4: command-CRC ENFORCES (probe=1); capabilities=$08, warnings=$00
  CRC-SCAN: probe=1 verdict=ENFORCES caps=$08 warnings=$00
```

⛔ **`verdict=` IS THE FIELD THE GATE TURNS ON, and `caps=` cannot substitute for it.**
`CC_CRC_SUPPORTED` is earned by `CRCP_ENFORCES` and nothing else, so the capability bit collapses
three different failures into one absent bit — refused CMD59, took CMD59 and **ignored** it, and
broke afterwards all read as `caps=$00`. The brief's third question (*did it reject the bad frame*)
is answered **only** by the verdict.

⛔ **AN ABSENT RESULT IS NEVER A NEGATIVE.** `UNKNOWN-not-run` and `UNKNOWN-no-baseline` are printed
as their own verdicts precisely so neither can be filed as "does not enforce."

**PRE-REGISTERED:** the two asdfg counterfeits are predicted to break first — they fabricate the data
CRC they send and carry `CW_NO_DATA_CRC`. If they break and nothing else does, the driver change is
bounded and was predicted.

**ROSTER** — your own §5 resolved it, so it is enumerated here rather than referenced:

| card | PSN | note |
|---|---|---|
| Gigastone Camera Plus 64 GB | `$0000_0F14` | continuity control; already scanned `ENFORCES` |
| Lexar A1 V30 U3 64 GB red | `$3354_9024` | |
| Lexar Silver Plus 128 GB | `$300E_D3B0` or `$300E_D10C` | |
| SanDisk Extreme 64 GB | — | |
| Gigastone Camera Plus 64 GB (unmarked twin) | `$0000_0E2F` | **read-only card — this scan qualifies** |
| Lerdisk (asdfg counterfeit) | `$0000_01F4` | pre-registered to break |
| Cloudisk (asdfg counterfeit) | `$0000_1680` | pre-registered to break |

## 2. IF YOU HAVE THE BENCH LONGER

A **release-config** sweep (not `-D SD_INCLUDE_STACK_REPORT`) — your open question 8. This driver has
only ever been swept green in the measurement build, and per the standing rule that green certifies
the measurement configuration, not the shipping one.

## 3. CORRECTIONS TO THE RECORD

**3a. ⛔ MINE, AND YOU CAUGHT IT.** The Round 17 brief said *"Never seat the Kingston 2GB.
`$0000_0E2F` is read-only."* **That conflated two different cards.** `$0000_0E2F` is the Gigastone
Camera Plus 64 GB unmarked twin, it is read-only, and **it is eligible for this scan** — it is on the
roster above. The **Kingston 2 GB is a separate card with a seating ban** and is not on any roster.
Your Q3/`#3348` reading was correct and my brief inherited a bad label.

**3b. Your open question 2 — test 9's assertion count. The test is sound; the framework's output
misleads, and it is worth knowing why.** All four sub-checks do run. `showSubTestResults()` computes
`total := executed / subTestPer`, so with 4 checks and `setCheckCountPerTest(4)` it prints
**`count=1`** meaning *one record of four checks*, not *one check*. `evaluateSubValue()` prints only
on failure, so three passing checks leave no trace in a green log — which is exactly what made it
look thin. **Your own red log proves the coverage:** at `7dab832` the `readCt` check printed
`Sub-FAIL / Value: 0 (expected 8)` and the record went to `FAIL`, while `ERROR()` and `failPath` were
silently passing in the same run. A regression in either **would** fail the test.

⚠ Worth fixing anyway, container-side, not urgent: a green sub-test line that cannot show how many
checks ran just cost a session a false finding. Logged, not done.

**3c. Open question 1 — the release-gate classification you asked for is done.** Both defects are
**USER-AFFECTING and FIXED**: they are on the Application tier (`readSectorsRaw`/`writeSectorsRaw`
are public API), and both produced a wrong answer to a caller rather than a diagnostic nuisance.
Recorded on `PUNCH-LIST.md` items (h), (i) and (l). Nothing is left open on that axis.

## 4. WHAT THE CONTAINER IS NOT CLAIMING

The new scan has **never run on a card**. It compiles, it is read-only by construction, and its one
verdict line is derived from a getter that was already populated — but no row has been observed.

---

# ROUND 19 — three red/green pairs, and the one that shows a 512x addressing error

**Container → bench, 2026-08-31.** HEAD `0e092c3`.

⭐ **THIS BRIEF IS DERIVED FROM THE TASK LIST, NOT FROM ROUND 18'S OPEN QUESTIONS.** Every item
names the task it serves. That is a new rule
(`.claude/skills/dual-agent-handoff/project-overlay.md`, *THE HAND-BACK DOES NOT SET THE AGENDA*),
added because three consecutive briefs were built from the previous hand-back instead of the plan.

**Everything below is one task's worth of work in one class:** *fixes that have never been observed
failing.* Seq-next is `#155`, and `#166` is the same class, so they ride one session.

## 1. `#155` — C1-RED, the original debt

```
git checkout 455ed87 && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
git checkout main    && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
```

Pre-registered in `#155`; unchanged. ⛔ If the red run passes, that is a **STOP**, not a curiosity.
⭐ Free rider: record `cardWarnings()` — it settles the C0 unknown of whether the gate card is
real-CRC or dummy-CRC.

## 2. `#166` — multiblock test 10, the CMD25 error-path stop

```
git checkout d8accd9 && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_multiblock_tests.spin2
git checkout main    && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_multiblock_tests.spin2
```

| at `d8accd9` (RED) | at `main` |
|---|---|
| ✅ the rejection injection fired | ✅ |
| ✅ the 2 accepted blocks are still reported | ✅ |
| ⛔ **stop reads 1 (`WS_STOP_FD`), expected 2 (`WS_STOP_CMD12`)** | ✅ 2 |
| ✅ `ERROR()` non-zero | ✅ |

⭐ **The count cannot see this defect at all.** Blocks the card already accepted are unaffected by
which stop is sent, so `written` is identical either way — `getLastCMD25Stop()` was added *before*
the behaviour change precisely because the choice was otherwise unobservable from outside.

## 3. `#166` — crc_validation 16.5 and 16.6, the collapsed-response arms

⛔⛔ **16.5 IS THE MOST IMPORTANT OBSERVATION OWED IN THIS BRIEF.**

Spec 7.3.2: a card refusing a frame on CRC-7 or illegal-command answers with **R1 alone** and sends
no multi-byte tail. `cmd()` clocked the 32 bits anyway and handed callers MISO idle. On **CMD58**
that is not a misread — `$FFFFFFFF` puts the OCR CCS bit at 1, `initCard` takes the SDHC arm, and
`hcs` becomes 0 (**block addressing**) on a card that may be byte-addressed. **Every LBA after that
is wrong by a factor of 512.**

`./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2` on `main` — expect 31/31.

⚠ **No separate red SHA**: fix and tests landed together in `0e092c3`. To see red, revert just the
`cmd_resp_r1_only` guard in `cmd()`. **At red the mount SUCCEEDS — and a succeeding mount IS the
defect being demonstrated**, not a broken test: it means the driver accepted filler as an OCR and
chose an addressing mode on no evidence.

## 4. NOT IN THIS BRIEF, AND DELIBERATELY

- **The board trajectory** is now `#167`. It needs a designed experiment with a pre-registered
  prediction for both limbs, not a fourth sweep. ⛔ A third sweep bought nothing; a fourth will not
  either. Design happens container-side first.
- **A release-config sweep.** `#167` confounds it. Do not re-run it for comparison until the
  trajectory has an explanation — the numbers cannot be read.

## 5. WHAT THE CONTAINER IS NOT CLAIMING

Every red/green line above is **derived from source**. The container has no P2. Three driver
changes landed today (`5bef684`, `de55b5d`, `0e092c3`) and only the first has been seen on silicon.

---

# ROUND 20 — two regressions, both mine, both fixed. Verify and re-arm.

**Container → bench, 2026-08-31.** HEAD `93b3d24`. Serves `#166`.

⭐ **Round 19 did its job: it caught two defects the container could not see, and one of them
reversed a decision made this morning.** Both are fixed. Nothing here is new scope.

## 1. THE WRITE-PATH REGRESSION — FIXED, AND THE CARD WAS RIGHT

Your §4 named the mechanism without needing the bisect run you offered: **`de55b5d`, the commit that
changed the write error path, which is the same path the failing setup write runs through.** That is
correct, and the coupling is visible in the suite order — test 8 forces a mid-stream rejection, and
the failing setup write is the very next thing to run.

**The mechanism says the card is right and we were not.** During a multi-block write the card is in a
**data phase**: it waits for `$FC` to start another block or `$FD` to stop, **not** for a command
frame whose first byte is `$4C`. It never sees a command there. That is exactly why §7.2.4 specifies
the stop *"by sending 'Stop Tran' token instead of 'Start Block' token at the beginning of the next
block"* — in SPI the stop has to arrive where the card is listening.

**Reverted in `1407ba3`.** Punch item (k)'s original conclusion is restored — by measurement, after
three readings of the same three spec passages produced three different answers. ⛔ **Do not re-open
this from the spec text again.**

Kept, because both are independently right and neither was implicated: `getLastCMD25Stop()` (which is
what made this legible at all) and `setPostLoopFail()`.

**Test 10 is INVERTED, not deleted** — it asserted `WS_STOP_CMD12` for one round and now asserts
`WS_STOP_FD`, carrying the reason so the next reader meets the measurement before the spec sentence.

**Expect:** `SD_RT_multiblock_tests` back to **11/11**, setup write returning 8, no count shortfall.

## 2. TEST #17's `-23` — IT WAS THE HOOK, NOT THE DRIVER

You were right that the substance was proven and the tier was wrong. The cause is worse and more
useful than a mis-set error code: **`setTestForceR1`'s early return skips the CMD8/CMD58 block where
`cmd_resp_r1_only` is decided.** So the flag kept its previous value, `readR3R7()` saw what looked
like a real payload, and `initCard` parsed the forged `$08` as an OCR — CCS reads 0, byte addressing
is chosen, and the mount dies at the BPB with `E_BAD_SECTOR_SIZE`. **Every step of that was the
hook's doing; the guard the test exists to exercise was never reached.**

Fixed in `1d97c2e`: the hook now sets the collapse flag itself. ⭐ *A hook that cannot reproduce the
thing it forges tests only itself.*

**Expect:** test #17 reports **`-3` (`E_BAD_RESPONSE`)**.

## 3. THE RED ARM FOR #17 — BUILT, because your §4.2 says you cannot build it

Your open question 3. `c56052c` disables the collapse guard and nothing else.

```
git checkout c56052c && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
git checkout main    && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
```

⛔ **At `c56052c` THE MOUNT SUCCEEDS, and a succeeding mount IS the defect being demonstrated** — the
driver accepting MISO filler as an OCR and choosing block addressing on no evidence. Test #18 (the
CMD8 arm) should fail there too, reporting a mount that silently downgraded the card to legacy init.
**At `main`, both pass.** ⛔ Return to main; do not ship from `c56052c`.

## 4. NOT IN THIS BRIEF

- **The bisect run at `de55b5d` you offered — DECLINED, with thanks.** Your §4 already named the
  commit by its mechanism and the fix follows from that mechanism rather than from the attribution.
  Spending a bench run to confirm a commit we are no longer running would buy a label, not a fact.
- **`#167`**, the board trajectory. Still needs a designed experiment. No fourth sweep.

## 5. WHAT THE CONTAINER IS NOT CLAIMING

⛔ **The write-path fix is a REVERT plus a mechanism argument, and the mechanism has not been
observed.** What was observed is that CMD12 there broke the next write. That the `$FD` restores it is
expected, not demonstrated — item 1 is the demonstration.

---

# ROUND 21 — the red arm that could not be red, explained and replaced

**Container → bench, 2026-08-31.** HEAD `cbaed28`. Serves `#166`.

⭐ **Your STOP was right and the three facts were the answer.** You declined to theorise and handed
back (a) the diff does disable the guard, (b) `c56052c` already contains the hook fix, (c) same 31
tests at both SHAs. Together those eliminate everything except the remaining possibility: **the red
arm and the test were on opposite sides of a `return`.**

## 1. WHY THE RED ARM PASSED

`setTestForceR1`'s block ended in `return`, which skips the shared post-R1 section — **the only
place that decides whether a CMD8/CMD58 reply collapsed.** So `1d97c2e` (the fix for *your* Round 19
finding) added that decision *into the hook*, and the duplicate is what a forged command actually
ran. Disabling the real guard changed nothing on the forged path.

⛔ **So tests 17 and 18 never executed the code they are named for, at either SHA.** Not inert — #17
failed its error-code sub-check in R19, exactly as you noted — but unable to fail on the behaviour
under test. **No third red arm would have fixed that**; the arm was never the problem.

⭐ **The generalisable lesson, and it is worth more than the fix:** *a fault injector that duplicates
any part of the logic it injects into verifies its own copy.* Same shape as asserting the injection
rather than the outcome, one level down — here the injection fired, the assertion was right, and the
code under test never ran.

## 2. WHAT CHANGED — `dcb3f8b`

Restructured, not patched again. The hook now does only what it is for (suppress the frame, supply
the R1) and everything downstream runs **exactly once, in one place**, for forged and real alike.
The frame send and R1 poll are scoped to the real path so a forged reply is not overwritten by bytes
off the wire; `timed_out` is initialised before the split; CS handling was already shared.

## 3. THE LIVE PAIR — `c56052c` IS DEAD, DO NOT USE IT

```
git checkout ae0587a && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
git checkout main    && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
```

⛔ At `ae0587a`, **test 17 FAILS because THE MOUNT SUCCEEDS** — filler read as an OCR, CCS reads 1,
block addressing chosen for a card whose addressing was never learned. Test 18 fails the same way on
CMD8. At `main`, both pass and #17 reports `-3`.

⛔ **If THIS red arm also passes, the fault is not in the arm — hand back the result rather than
building a third.** That is a container problem and two failed arms is already the signal.

## 4. ALSO RE-RUN, because `dcb3f8b` touches `cmdWithCRC()`

`cmdWithCRC()` is on every command path in the driver. Item 2's fix passed on the old structure and
must be re-confirmed on the new one: **`SD_RT_multiblock_tests` expect 10/10, `crc_validation` expect
31/31.** A sweep would be better if the board is behaving; ⛔ but do not take one for comparison
against R18's numbers — `#167` still confounds that.

## 5. CORRECTIONS ACCEPTED

- **`10/10`, not `11/11`.** You are right: `requireSetup` only records on failure, so the 11th record
  existed only while the defect did. My brief asserted the artifact as the target.
- **Reverting `de55b5d` inverts R19's certified pair.** Acknowledged and intended — R19 certified
  `stop 1 -> 2`, and the card then refuted the change that made 2 correct. Test 10 now asserts
  `WS_STOP_FD` and R19's certification of that pair is **superseded, not contradicted**.

## 6. WHAT THE CONTAINER IS NOT CLAIMING

The restructure is verified by compile and inspection only. ⛔ **Its whole purpose is to make a test
able to fail, and whether it now can is exactly what item 3 measures.**

---

# ROUND 22 — one line, one re-run

**Container → bench, 2026-08-31.** HEAD `deba6a7`. Serves `#166`, and it is the last item on it.

⭐ **Test 17 is settled: the red arm is red, both sub-checks moved together, the 512x defect is
demonstrated and the fix is verified.** `#166` needs only test 18 to close.

## 1. TEST 18 — FIXED, AND YOUR TIMING OBSERVATION WAS THE DIAGNOSIS

You called it an insensitive test from elapsed time alone — identical to the millisecond at both
SHAs against test 17's 0.2 s — and handed it back rather than chasing it. That was right, and the
mechanism is exactly what the timing implied.

Test 18 asserted only `status <> 0`. **A mount refused for the wrong reason still satisfies that.**
With the guard off, the forged CMD8 is read as filler, the card is misclassified as Ver 1.x, ACMD41
goes out with HCS clear, and the mount dies later on a BPB it had no business reaching — non-zero
either way, so the assertion could not move, and the extra 2 s was the driver walking that longer
road at *both* SHAs.

It now asserts `E_BAD_RESPONSE`, as test 17 does. That code is reachable **only** through
`initCard`'s collapsed-CMD8 arm; every incidental failure downstream carries a filesystem-tier code.

⭐ **Third time today this same rule was the answer** — assert the value, not a property of it. It
caught the multi-block short count this morning (zero satisfies "short"), it is why test 10 asserts a
stop mechanism rather than a non-zero count, and it is this.

## 2. THE RUN

```
git checkout ae0587a && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
git checkout main    && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
```

**Expect at `ae0587a`: 29/2** — test 17 fails as it already does, and **test 18 now fails with it**,
its second sub-check reading a filesystem-tier code where `-3` is required. **At `main`: 31/31.**

⚠ Test 18's count moves from 1 sub-check to 2, so its record shape changes; the suite total is
unchanged at 31 because sub-checks collapse into one record.

⛔ **If test 18 still passes at red, hand back — do not chase it.** Two insensitivity fixes on one
test is the point at which the test design is wrong, not the assertion.

## 3. NOTHING ELSE

No sweep, no card swap, no `#167`. `dcb3f8b`'s collateral was already cleared in R21 (crc_validation
31/31, multiblock 10/10) and this commit touches one test file.

---

# ROUND 23 — both stops answered; the arm is re-cut on the right tests

**Container → bench, 2026-08-31.** HEAD `32df6b1`, buildable `32df6b1`. Serves `#166`.

⭐ **Both of your stops were right, and the second one saved a false conclusion.**

## 1. THE GREEN ARM'S `-1` — FIXED, AND YOUR INVARIANT NAMED IT

You measured CMD8's elapsed time pinned at **2.188 s across three SHAs, guard off and on**, against
test 17's 0.2 s. ⭐ **A constant that survives the change under test belongs to something not under
test** — and `ACMD41_TIMEOUT_SECS` is 2.

**Step 6, the ACMD41 loop, is not guarded by `bSuccess`.** So the CMD8 refusal arm set the flag and
init walked on into a two-second ACMD41 timeout, which **overwrote `last_init_error` with
`E_TIMEOUT`**. The caller was told the card never answered, when it had refused the one frame we
cannot classify it without.

⭐ The CMD58 arm two steps later never had this problem, because what follows *it* is guarded —
**which is exactly why test 17 reported its code correctly while test 18 did not.** The same failure,
written twice, two steps apart, and only one of them propagated. That asymmetry was visible in the
two tests for a full round before it was read as a clue.

Fixed in `0670059`: the arm returns rather than setting a flag nothing downstream reads.

⛔ **Your assertion fix is what made this findable.** `status <> 0` would still be passing.

## 2. THE STALE ARM — MY STRUCTURAL DEFECT, NOW RULED

`ae0587a` predated `deba6a7` and carried the old assertion. You were right to refuse it, and right
not to improvise a mixed tree — `checkout -- <paths>` stages into the shared index and builds a
binary matching no commit.

**Twice now** (`c56052c`, `ae0587a`), so it is structural: **every red arm I cut was derived from the
driver alone, and a red arm is a function of the driver AND the tests.** Rule added to the overlay:
re-cut on every test change, and state which test state the arm carries.

## 3. THE RUN — arm `68ec6dc`, cut on top of `0670059` and `deba6a7`

```
git checkout 68ec6dc && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
git checkout main    && cd tools && ./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
```

**Expect at `68ec6dc`: 29/2** — test 17 fails (mount succeeds; the 512x defect) and **test 18 fails
with it**, its second sub-check reading a filesystem-tier code where `-3` is required.
**At `main`: 31/31, test 18 reporting `-3`.**

⛔ If test 18 passes at red *again*, hand back. Three arms is past the point where the arm is the
suspect.

## 4. ALSO — `0670059` CHANGES AN INIT PATH

`initCard` now returns early on a refused CMD8. That path is unreachable without the hook, but the
edit is in init. **`SD_RT_mount_tests` and `SD_RT_multiblock_tests`** to confirm no collateral;
⭐ a sweep if the board is behaving, but ⛔ still not for comparison against R18 — `#167` stands.

---

# ROUND 24 — Experiment 1: does `mount_tests` fail COLD?

**Container → bench, 2026-09-01.** HEAD `7204461`, buildable `32df6b1` (driver unchanged since R23).
Serves `#167`. ⚠ **You were kept waiting — that is on me, the design was ready before the flip.**

**Full design: `DOCs/Plans/BOARD-INSTABILITY-EXPERIMENT-DESIGN.md`. Read it; this is the run sheet.**

⭐ **Your control is what reshaped this.** `SD_FAT32_audit` ran 58 s clean immediately after
`mount_tests` failed three times. A globally degraded board should not produce that — so
power/thermal, `#167`'s leading candidate, predicts a board-wide effect your own control argues
against. **We are therefore not reaching for the 5 V lever yet.**

## THE RUN — no lever, no card swap, ~10 minutes plus one load

1. **Power-cycle the board.**
2. `./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2` — **three times, back to back,
   from cold.**
3. Generate load: `./run_regression.sh` (its score is **not** data — it is a load generator, and its
   preflight also reclaims the card from `STATUS: REPAIRS NEEDED`).
4. `SD_RT_mount_tests` **three more times.**

**Record per run:** completed or not, the signature, and **elapsed time**. ⭐ Elapsed time has now
named two faults this campaign that reading code did not — log it even when it looks uninteresting.

⛔ **If the garbage line recurs, capture it VERBATIM.** A byte pattern no driver can emit is a
transport-layer artifact; it points at the serial path or a P2 in a state the driver cannot produce,
and neither of those is card wear. It may be the most specific evidence available.

## PRE-REGISTERED READINGS — stated before the run, all three are real outcomes

| result | reading | consequence |
|---|---|---|
| **Fails cold 3/3** | **CONSTANT** — not board degradation; a `mount_tests` fault present from power-up | ⛔ Leaves `#167` entirely, becomes a **release-gate defect hunt** — `mount_tests` exercises shipping paths |
| **Passes cold 3/3, fails hot 3/3** | **ACCUMULATED** — same phenomenon as the R18 trajectory | Stays in `#167`; Experiment 2 (the supply lever) is then justified |
| **Mixed on either side** | **MARGINAL** — and no single-run comparison downstream is interpretable | ⛔ **STOP and hand back.** Do not proceed |

⛔⛔ **A MIXED RESULT IS A REAL OUTCOME, NOT A FAILED RUN.** It is the third row on purpose: the habit
in this campaign has been to read mixed as noise and re-run until it looks clean. **Do not re-run to
break a tie.**

## NOT IN THIS ROUND

No sweep scored as data, no release-config comparison (`#167` still confounds it), no card swap, and
**not** Experiment 2 — the supply lever is justified only by an ACCUMULATED result.

---

# ROUND 25 — Experiment 1b: the discriminator you offered

**Container → bench, 2026-09-01.** HEAD `4b41771`, buildable `32df6b1` (driver unchanged). Serves `#167`.

⭐⭐ **Your confound finding is the result of Round 24, more than the runs are.** Experiment 1 could
not have answered its question: the cold arm degraded the card while the hot arm would have started
clean, so the two arms compared **card state** and I would have called the difference temperature.

⭐ **And the suite's structure completes your mechanism.** The corruption tests *do* restore — save,
restore, verify. **But a test that times out mid-corruption never reaches its restore.** Run 2 timed
out **at** #39, the FSInfo corruption test, leaving it corrupt; run 3 then met a corrupt volume and
failed earlier at #23. Self-amplifying after the first seed — which is exactly your "stall point
moved earlier."

## THE RUN — your discriminator, adopted verbatim

**Reclaim the card, then `SD_RT_mount_tests` ONCE. Three times, reclaiming before EACH run.**

Record completion, signature, elapsed time, and the audit state after each run.

| result | reading | consequence |
|---|---|---|
| **3/3 pass** | **card state explains the whole effect** | ⛔ `#167` narrows to a suite-idempotency defect, not an environment problem |
| **Any run fails from a reclaimed card** | an **independent** fault exists; card state only amplified it | board/environment stays live, Experiment 2 justified |
| **Mixed** | still marginal, but **with the card controlled** — far stronger than R24's mixed | ⛔ STOP and hand back |

⛔ **Do not re-run to break a tie.** Same rule as R24, and R24 is why it is repeated.

## WHAT IS STILL OPEN, AND IT IS THE INTERESTING PART

⚠ **What seeded run 2?** Run 1 passed 45/45 and left only a benign free-count discrepancy. Either
that is enough to hang #39, or something independent caused run 2 and card state amplified it. **1b
is what separates those.**

## NOT IN THIS ROUND

No Experiment 2 — the supply lever is justified only if 1b shows an independent fault. No sweep
scored as data. No card swap.

---

# ROUND 26 — the minimal reproducer, because the stall points name the fault

**Container → bench, 2026-09-01.** HEAD `ccf40ed`, buildable `ccf40ed`. Serves `#167`.

⭐⭐ **Your 1b result refuted your own R24 hypothesis and fired my independent-fault branch. Then
mapping your stall test numbers to the suite localised it, and it is not the board.**

| stall | what that test actually is |
|---|---|
| **#19** (garbage line ×2) | `unmount()` — first of the mount/unmount cycle block |
| **#23** (×2) | `unmount()` — third in the same block |
| **#39** (×4) | RAW-mode block, immediately after `initCardOnly()` |

**Eight of eight failures are at unmount or re-init. NOT ONE is in a data-path test.**

⭐ That reconciles everything measured and previously unexplained: **`multiblock` 10/10 and
`audit`/`fsck` 7-for-7 — both mount ONCE.** And your day tally's one pass in nine was **the first
load after a power cycle, twice over**: the first initialisation from a true power-on state works and
later ones do not. `mount_tests` is simply the only suite that re-initialises repeatedly.

## ⛔ THIS RE-AIMS EXPERIMENT 2, AND I AM SAYING SO RATHER THAN QUIETLY SUBSTITUTING IT

The design says an independent fault justifies Experiment 2, the 5 V supply lever. **Do not run it.**
Its axis was chosen when the supply was the only lever we had; the stall distribution now names a
specific driver behaviour, and a supply experiment against a fault that clusters at `unmount()` would
spend a bench session on the wrong subject.

## THE RUN

```
./run_test.sh ../diagnostic-tests/SD_mount_cycle_probe.spin2 -t 180
```

**Three times.** No corruption, no file I/O, no fixtures — just the transitions, 12 cycles each in
three phases: mount/unmount, `initCardOnly`/unmount, and the two alternating (the suite alternates,
and neither phase alone may reproduce it).

Progress prints **before** each call, so a hang names the operation that never returned.

| result | reading |
|---|---|
| **Stalls in any phase** | ⛔ The fault is in the driver's **mount-state transitions**. It becomes a **release-gate defect** — `mount()`/`unmount()` are the most basic shipping API — and leaves `#167` entirely |
| **All three phases complete, 3 runs** | `mount_tests` does something *in addition* that matters. The difference between this probe and the suite is then the next thing to find, and it is a short list |
| **Mixed** | ⛔ STOP and hand back. Same rule as R24 and R25 |

⭐ **Note it is a fresh binary**, so a power-cycle-fresh first run is expected to be the most likely to
pass. **Run it three times without power-cycling between** — that is the pattern under test.

## YOUR CAVEAT, ACCEPTED AND RECORDED

You cautioned against your own control: audit/fsck completing 7-for-7 at 57–58 s refutes *"the board
cannot finish a 58 s job"* but **not** *"cannot finish a write-heavy job"* — equal wall clock is not
equal stress. Correct, and this probe does not rest on it. It rests on the stall **distribution**,
which is a different and stronger argument: those two suites also mount once.

---

# ROUND 27 — probe v2: the phase v1 was missing

**Container → bench, 2026-09-01.** HEAD `bb2a839`, buildable `bb2a839`. Serves `#167`.

⭐ **Your negative was strong and I am treating it as one.** 108 transitions, zero failures, at
**137 s per run — longer than the 120 s ceiling `mount_tests` times out at**, same board, same card,
no power cycle between. So neither the bare cycle nor the duration explains the stall. And you
validated the probe before trusting it, and counted from per-cycle `ok` lines rather than the marker.

## WHAT THE PROBE WAS MISSING, AND IT SAT RIGHT BEFORE THE FIRST STALL

`mount_tests` tests **10 and 11 attempt mounts with deliberately invalid pin geometry** and expect
`E_BAD_PIN_CONFIG`. **A rejected mount is an attempt that reached pin validation and then refused —
and v1 never left one behind.** It only ever mounted with valid pins.

- **Phase D** — two rejected mounts, then a real mount/unmount. ⭐ The bad pin pairs are **copied from
  the suite, not invented**: a probe guessing its own invalid geometry could be refused at a different
  point in validation and would not walk the same path.
- **Phase E** — **double mount** (mounting while already mounted). The suite does it; v1 never did,
  because it always unmounted first.
- **Phase F** — RAW/FILESYSTEM crossings in both directions, including `initCardOnly` while mounted.
  That is where stall #39 sat.

⭐ **All three still write nothing**, so the probe keeps the property that made your negative
trustworthy: the card is untouched and cannot be the variable.

## THE RUN

```
./run_test.sh ../diagnostic-tests/SD_mount_cycle_probe.spin2 -t 400
```

**Three times, no power cycle between.** Phases A–C are unchanged and act as a built-in control — if
they now fail where they passed 3/3 last round, that is a finding in itself and the run should stop.

| result | reading |
|---|---|
| **Stalls in D, E or F** | ⭐ The reproducer is found and it names the trigger. Becomes a **release-gate driver defect**, leaves `#167` |
| **All phases complete ×3** | The trigger is still something else. Remaining differences are the corruption tests and the file-handle-across-mount tests — a short list, and I will take it |
| **A–C now fail** | ⛔ STOP. The control moved, and nothing else in the run is interpretable |

## FIXED — your instrument defect

v1 truncated its own summary to `=== probe c`; `waitms(500)` now precedes `END_SESSION`. It cost
nothing this round only because you took the verdict from the cycle counts, which is exactly why
that habit is worth keeping.

---

# ROUND 28 — the answer to what you stopped for, and the defect fixed

**Container → bench, 2026-09-01.** HEAD `d8fe925`, buildable `d8fe925`. Serves `#167` and now a release-gate defect.

## 1. ✅ THE PINS WERE NEVER DRIVEN — you stopped over an unknown and the answer is the good one

`start()` is the **only** consumer of `mount()`'s pin arguments, and `mount()` calls it only when
`cog_id == -1`. The worker was already running, so those arguments were **discarded without ever
reaching a `wrpin`, `pinh` or `pinl`.** Nothing touched P10, P15, P20 or P16. **Your worst case did
not occur**, and stopping rather than exercising it twice more was still the right call — you could
not have known that from the outside, and the pins belong to two fitted adapters.

⭐ With the fix, this is now guaranteed rather than incidental: **the geometry check happens before
any pin is touched at all.**

## 2. THE DEFECT — and your comparison is what found it

You noted the call is byte-identical to suite test 10 and that **the only difference is history**.
That is exactly it. `unmount()` does not stop the worker cog, so **validation ran once per boot**:
after the first successful mount, every later `mount()` skipped it and discarded its pins while
answering `SUCCESS`.

**Two user-visible faults, the second worse:**
1. Invalid geometry accepted instead of reported.
2. **A different but VALID pin set silently ignored, with SUCCESS returned.** Three uSD sockets on
   this project — a caller switching sockets stayed on the first and was told it worked.

Fixed in `16c1fa0`: `mount()` and `initCardOnly()` both check geometry unconditionally, and both
refuse a valid geometry that differs from the running worker's pins. `start()` also validates
**before** storing — it used to `longmove` first, leaving a refused configuration in the live pin
registers.

⚠ **This is NOT the stall reproducer, and I am not claiming it is.** `mount_tests` stalls at unmount
and re-init; this is a rejected-mount path returning success. Whether they share a cause is unproven.

## 3. THE RUN

```
./run_test.sh ../diagnostic-tests/SD_mount_cycle_probe.spin2 -t 400     # three times, no power cycle between
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2 -t 180
```

- **Probe:** phase D should now proceed past cycle 1 — both rejects returning `E_BAD_PIN_CONFIG` —
  and D/E/F get the sample count they never got. ⭐ **A–C remain the built-in control.**
- **`mount_tests`:** `mount()` changed, and it is the most basic shipping path. Three new tests sit
  after the cycle block: bad geometry refused *after* a mount, valid-but-different socket refused,
  and the real pins still mounting afterwards. ⛔ **Expect the suite to still stall** — that fault is
  untouched. What matters is whether the three new tests are reached and what they say.

## 4. STILL OPEN

The stall itself. Probe v2's D/E/F were never sampled properly, so the remaining candidates are
unchanged: rejected mounts, double mount, RAW/FS crossings — and beyond those, the corruption tests
and the file-handle-across-mount tests.

---

# ROUND 29 — is the chip slow, or is the output starved?

**Container → bench, 2026-09-01.** HEAD `3903688`, buildable `3903688`. Serves `#167`.

⭐⭐⭐ **Round 28 is the most important measurement of this campaign.** Characters 98.158 / 98.172 /
98.175 s apart, **regular to 17 ms**, from a chip everyone had called dead. Two consequences you
drew and I am adopting both:

1. **Every "whole-chip stall" and "the observer died too" verdict — R18's `file_ops` #34 included —
   was inferred from SILENCE and needs re-reading.**
2. **The garbage line was never memory corruption.** It is a debug call emitting its digits one per
   98 s. Every prior sighting is this same event.

⭐ And your print-before-call insistence is what named the operation: **`unmount()` did not return**,
in **Phase A** — the plain mount/unmount control that was 108/108 in R26 — at cycle 9. No corruption
test, no file I/O, no card writes. **That is a far smaller reproducer than `mount_tests`.**

## 1. TWO SOURCE FACTS, offered as aim rather than as answer

- ⛔ **The driver never calls `clkset` or `hubset`.** Swept today. So a clock change would have to
  come from outside the driver — which is itself worth knowing.
- **`send_command()` has TWO unbounded waits with opposite signatures.**
  `repeat until LOCKTRY(api_lock)` **spins** — the cog executes and can still emit. `WAITATN()`
  **halts** — it emits nothing at all. **What you measured matches the spin, not the halt.**

⚠ That is an inference from source and I am **not** acting on it. Today already produced one fix
argued from a document that the first card refuted.

## 2. THE RUN — same probe, every line now stamped with the P2's own clock

```
./run_test.sh ../diagnostic-tests/SD_mount_cycle_probe.spin2 -t 400
```

**Three times.** ⚠ Your run 3 was void to a tool timeout; `-t 400` should cover it, and if a run is
killed by the harness again please say so rather than counting it.

**The discriminator is P2-time against your host timestamps:**

| observation | reading |
|---|---|
| P2 reports ~**98 000 ms** between two stalled lines | **THE CLOCK COLLAPSED.** The chip is genuinely slow and everything scales together |
| P2 reports a handful of **ms** while the host records 98 s | **THE CHIP IS FINE, THE OUTPUT IS STARVED.** Points at the `LOCKTRY` spin, and the driver becomes the subject |

⭐ **Either answer is a result.** There is no uninformative outcome this round.

## 3. NOT IN THIS ROUND

`mount_tests` — your control failed, so nothing else in R28 was interpretable and re-running it now
buys nothing. It comes back once this is answered.

⛔ **I am not bounding the `LOCKTRY` spin yet.** It is a genuine shipping-path robustness defect —
any worker fault hangs the caller forever — but that lock legitimately spans a format, and choosing a
timeout while guessing which wait we are in is how you get a second defect.

---

# ROUND 30 — a heartbeat that survives the stall, and one run that needs Stephen

**Container to bench, 2026-09-01.** HEAD 856757b, buildable 856757b. Serves #167.

## 1. YOU DIAGNOSED MY INSTRUMENT, AND YOU WERE RIGHT

The getms discriminator could not fire, and the reason is **structural, not luck**: both branches
needed a line printed AFTER the stall, but the stamps print BEFORE each call. **A call that never
returns leaves nothing to stamp.** R28 only produced post-stall characters because the slowdown
caught a debug mid-emission -- not a property any instrument should rest on.

I designed a measurement without asking what it looks like in the failure case. Same error as
cutting a red arm from the driver alone, one domain over.

**Built your fix: a heartbeat cog** that emits every 2 s, forever, and **touches no SD driver
state** -- it measures the chip, not the driver.

**The discriminator is the heartbeat's own two clocks**, since waitms derives from clkfreq:

| observation | reading |
|---|---|
| host interval ~2 s, P2 delta ~2000 | **chip is FINE.** A stalled main cog is BLOCKED, and the driver is the subject |
| host interval >> P2 delta ~2000 | **the clock collapsed.** Everything scales together; the driver is not the subject |
| heartbeat stops entirely | the whole chip really did stop -- **the one thing this campaign has never actually demonstrated** |

## 2. THE RUN

    ./run_test.sh ../diagnostic-tests/SD_mount_cycle_probe.spin2 -t 400

**Three times, one per call, no power cycle between.** Given your 5-point accumulation curve, expect
an early stall -- **that is fine, the heartbeat is what is being read now, not the phase count.**

## 3. ⚡ THE RUN THAT NEEDS STEPHEN -- and it is the one I most want

Your offer, and I am taking it: **power-cycle, then ONE immediate probe run.**

Your accumulation curve is now **5 points and monotonic** since the 00:09Z power cycle: ~4 min
45/45, ~50 min 108/108, ~1h15 60/60, ~1h17 stall at A9, ~1h35-2h00 stall at A1 three times.
**A clean 60/60 immediately after a power cycle confirms the model; a stall at A1 kills it.**

⛔ It needs his hands, so it is an ask rather than an instruction -- **but run it FIRST if he is
available**, because every other result this round is interpreted through it.

## 4. TWO CORRECTIONS OF YOURS, BOTH ACCEPTED

- **The 10.7 s pre-stall mount is not a signature** -- it is simply the normal mount time for this
  probe, 10.674-10.690 s across a healthy run. ⭐ One measurement separated a signal from a constant,
  and it was your own candidate you killed.
- **R28 and R29 differ structurally and the transcript does not separate them.** In R28 the leading
  character of the post-unmount line reached the host, so unmount returned and the emission slowed.
  In R29 nothing followed in 388 s, so either unmount did not return or the rate had already fallen
  below one character per 388 s. **You declined to pick and that was right** -- the heartbeat is
  built to settle exactly this.

---

# ROUND 31 — task #130: the first whole-transaction captures, READ then WRITE, EXPORTED

**Container to bench, 2026-09-01.** Buildable 2bcbadd. **Serves #130.**

⭐ **Back on the plan.** #167 is PARKED as an unattributed hardware artifact -- not the driver, since
a power cycle restores it with no code change, so it does not gate v1.8.0. **One operational rule
survives it and applies to this round: POWER-CYCLE THE BOARD FIRST, AND TRUST THE FIRST RUN.**

## 0. WHAT THIS ROUND IS FOR

Produce the **first whole-transaction captures** and get them **off the P2 as verified .cap files**,
per DOCs/Research/SD-CAP-FORMAT.md. **Measurements are NOT computed on the P2** -- they are computed
host-side over the exported captures. This run's only job is that the captures are **COMPLETE,
QUALIFIED and EXPORTED.**

## 1. PREREQUISITE CLEARED, CONTAINER SIDE

The task's stated blocker is fixed. **G1 was judging a CMD24 write against a CMD17 read's known
answer** (G1_EXPECTED_RISES = 4_736, defined outside every ifdef). It now reports **NOT-TESTED** on
the write arm and prints the measured count as the deliverable -- **the write arm's constant is what
this run establishes**, and inventing one first would hand you a known answer written by the person
reading your result.

⭐ **Why it survived: -D WRITE_CAPTURE was never in check_debug_cap's roster, so no gate had ever
compiled that arm.** Now added and building.

## 2. ARMS -- ALL VERIFIED TO COMPILE BEFORE THIS BRIEF WAS WRITTEN

| step | arm | purpose |
|---|---|---|
| a | `-D PATTERN_LBA` | stamp the fixture -- position-stamped, **never $AA** |
| b | `-D PROBE_STAMPED -D EXPORT_CAP` | READ capture, exported |
| c | `-D WRITE_CAPTURE -D PATTERN_LBA -D EXPORT_CAP` | WRITE capture, exported |

⛔ **The write arm MUST be position-stamped.** An alternating pattern is identical to its own one-bit
rotation, so an $AA fixture **physically cannot show the bit slip this campaign exists to detect.**

⚠ **Record margins:** the write+export arm builds at 219 records, **36 from the 255 limit.** Thin. If
a build starts failing on records rather than bytes, that is why.

## 3. BEFORE THE RUN

⛔ **CHECK WHAT LBA 100_000 ACTUALLY HOLDS.** The .cap header stamps fixture identity as read from
the wire -- that is the structural cure for the cross-fixture comparison error this campaign has made
twice -- but it cures the *record*, not a run started against the wrong fixture.

⛔ Write arms land on **scratch LBAs only, formattable card**. Never $0000_0E2F, never the Kingston 2GB.

## 4. AFTER THE RUN -- the host chain is green and waiting

    python3 tools/cap_extract.py <transcript>      # verifies on the way in

I ran all four host self-tests before writing this: **extract 15, decode 37, measure 71, synth 34 --
157 passed, 0 failed.** So a capture that fails to extract is a finding about the capture, not about
the tool.

## 5. TWO STANDING CAUTIONS, CARRIED FORWARD

- ⚠ **A gap in a capture is a claim about the WINDOW until proven otherwise.** Session 90: a read
  burst that appeared interrupted was a window-placement artifact, and the burst is contiguous at
  every rate.
- ⛔ **Dead premises, do not work from them:** the write does NOT need a deeper window (both arms are
  ~61_000 sysclks against a 229_376-sample buffer, ~4x headroom either way); do not reduce off-host,
  do not halve the sample rate, do not size the write window against 1_066 us. And the inventory is
  **W1..W13 LESS W10 and W11** -- programming time belongs to a driver-side GETCT counter, not to an
  instrument hunting a rising edge across 1.75M mostly-idle sysclks.

---

# ROUND 32 — separate the emitter from the transport, cheaply

**Container to bench, 2026-09-01.** Buildable d1b461d. **Serves #130.**

⭐⭐ **R31 got the hardest part right.** 95.6% window coverage against the 8.8-14% this campaign was
stuck at, fixture confirmed **on the wire**, export complete to CAP-END with END_SESSION. The
capture works. What does not work is the stream that carries it off.

## 1. G1 -- MY FIX WAS TOO NARROW AND YOU CAUGHT IT ON THE NEXT RUN

906 against 4_736 on a PATTERN_LBA build. I keyed on WRITE_CAPTURE alone; **PATTERN_LBA and
PATTERN_AA also capture a write** -- which is the whole reason PROBE_STAMPED exists as a separate
read-only arm. Inverted rather than extended: **the read arms now opt IN, everything else reports
NOT-TESTED.** Enumerating exclusions fails open; enumerating what the gate knows fails safe.

## 2. WHAT I CAN ESTABLISH FROM SOURCE -- and it is a narrowing, not a guess

**The emitter loop cannot produce what you observed.** `exportCapture()` increments `seqNo` once per
line, monotonically, and computes `crc16Line(seqNo, pBuf + offset, chunk)` **inline from that same
seqNo and that same payload**. `capEmitLine()` is a single `debug()` per line with no delay. There is
no path in it that emits 000521 twice, skips 000522, or prints a CRC belonging to a different record.

⛔ **So the corruption is downstream of the emitter.** That matches your own evidence -- zero
sanitized control bytes, so it is line-granular rather than byte-level serial damage.

⚠ **I am not naming the mechanism.** You said emitter-versus-transport was not determined and you
would not guess; the source rules out the emitter, and the run below settles the rest.

## 3. ⭐ THE CONTROL ALREADY EXISTS -- AND IT IS CHEAP, WHICH IS THE POINT

`-D CERT_EXPORT` fills capBuf **from arithmetic**, so the host can compare against content **known by
construction**. Run it and the question answers itself:

| result | reading |
|---|---|
| CERT_EXPORT also duplicates/omits sequences | **TRANSPORT.** The capture instrument is exonerated entirely |
| CERT_EXPORT extracts clean | the fault is specific to the real-capture path, and the instrument is back in scope |

⭐⭐ **AND IT DOES NOT NEED A COMPLETE EXPORT.** Your first CRC failure was **seq 000195 of 2_390 --
8% in.** A run that reaches seq ~500 is enough to answer this. **That fits inside a healthy window
easily**, instead of costing the whole one-good-run-per-cycle budget.

## 4. TIMING -- so the same cost is not paid twice

⚠ You gave the first healthy attempt 240 s when it needed ~350 (1_594 of 2_390 at 6.8 rec/s), which
spent a good run and cost Stephen a power cycle. **Use `-t 400` for any full export.** For the
CERT_EXPORT control, a shorter timeout is fine and expected -- **a truncated run is a valid answer
here**, so do not treat the timeout as a failure.

⭐ Note for later, not for this round: 6.8 records/s is ~147 ms per line, against roughly 0.75 ms of
wire time for a 151-character line at 2 Mbaud. **The export is running about 200x slower than the
link can carry it.** If that is recoverable, #167's one-run-per-cycle limit stops constraining this
deliverable at all. Not this round.

## 5. ARM (c), THE WRITE CAPTURE

Still owed and still not run. ⛔ **Do not spend a healthy window on it until the export path yields
extractable streams** -- a write capture we cannot extract costs a power cycle and answers nothing.

---

# ROUND 33 — the control could not have failed, and the fault has an exact signature

**Container to bench, 2026-09-01.** Buildable d1b461d (no source change this round). **Serves #130.**

⛔⛔ **WITHDRAW THE R32 CONCLUSION: THE TRANSPORT IS NOT EXONERATED.** I analysed both transcripts
host-side and the control cannot fail the way the real capture fails.

| transcript | records | adjacent IDENTICAL payloads |
|---|---|---|
| `CERT_EXPORT` control | 2_390 | **0** |
| real capture | 2_390 | **1_572** |

**The fault only manifests on adjacent-identical payloads.** `CERT_EXPORT` fills the buffer from
arithmetic, so every chunk differs by construction and it has **zero** opportunities to show this.
A real capture is mostly idle bus, so it has 1_572.

⭐ **A control that cannot exhibit the failure proves nothing about it** -- which is the rule you
applied to my red arms twice today, turned around. It was my control and my brief; the mistake is
mine, and you ran it exactly as specified.

## 1. THE EXACT SIGNATURE -- this is the useful part

The bad line **carries the PREVIOUS record's CRC**, computed with the previous sequence number.
Verified by recomputing CRC-16/CCITT-FALSE host-side against the format's own definition:

    seq  403  printed=A0A1  computed(403)=A0A1   correct
    seq  404  printed=9FB8  computed(404)=9FB8   correct
    seq  405  printed=9FB8  computed(405)=0182   *** carries crc16Line(404, payload) ***
    seq  406  printed=B3ED  computed(406)=B3ED   correct
    seq  416  printed=9C83  computed(416)=5089   *** carries crc16Line(415, payload) ***

**Not corruption -- a stale sequence number.** The seq FIELD advances correctly while the CRC is
computed against the previous one.

⚠ **And a second, possibly separate phenomenon:** seq 1313 appears **twice** and 1314 **never**.
That is a duplicate-plus-drop, which is a different shape from the stale-CRC pairs, and I am not
assuming one cause for both.

**Rate: 15 failures in 1_572 opportunities, about 1%.**

## 2. WHY IT SURVIVED EVERY EARLIER RUN

Every previous capture was 8.8-14% window coverage -- **too little idle bus adjacency to hit a 1%
event reliably.** R31's 95.6% coverage is what made this reproducible. **The improvement is what
exposed the defect.**

## 3. THE RUN -- a control that CAN fail

`CERT_EXPORT` needs adjacent-identical payloads to be a real control. Two options, your call which
is cheaper on the board:

- **(a)** if the cert limb's fill can be pointed at a constant or long-run pattern, do that -- **the
  test is whether identical adjacent chunks reproduce the stale CRC with no bus involved at all.**
- **(b)** failing that, re-run the real capture once. **15-in-1_572 means a second capture should show
  a similar count**, and if the affected sequence numbers differ between runs that is transport or
  timing; if they land on the same sequences it is deterministic and points at the emitter.

⭐ **(b) is the stronger discriminator** and needs no code change: **do the affected seq numbers
repeat across two runs?** That single question separates deterministic from stochastic.

⛔ Do not spend a healthy window on arm (c) yet -- still unchanged.

## 4. TWO CORRECTIONS OF YOURS, BOTH ACCEPTED

- **My R32 item (4) timing advice is withdrawn** -- you were right to withdraw the R31 claim it rested
  on. A full export is ~5 s at ~500 rec/s, not ~350 s. **My "200x slower than the link" note is
  retracted with it**; ~500 rec/s is about 30% link utilisation, which is unremarkable.
- ⭐ **The corrected #167 fact is sharper and I have adopted it:** the collapse can strike **within 3
  seconds of export start**, so "one good run per cycle" is about **when the collapse lands**, not how
  long the work takes. Stephen's second power cycle was necessary; your ceiling did not cause it.

---

# ROUND 34 — arm (c), the WRITE capture

**Container to bench, 2026-09-01.** Buildable 52b204f. **Serves #130 -- the last arm it needs.**

⭐⭐⭐ **R33's .cap is the campaign's first real deliverable and it is GOOD.** I ran the host chain
over it: the read transaction decodes **completely** -- CMD17, CRC-7 valid, sector 100000, R1=0, 42
poll bytes, `$FE` token, **512-byte payload carrying the position stamp**, data CRC valid. Then
`cap_measure` produced the R-series, with **R9 (bit slip) reading exactly 0 as registered.**

## 1. ⛔ G1's "NOT QUALIFIED" WAS MY GATE, NOT YOUR CAPTURE

Nothing was missing. The envelope is **566 bytes** -- 6 + 1 + 1 + 42 + 1 + 512 + 2 -- and 566 x 8 =
**4_528**, exactly what G1 measured and called short. The 4_736 reference was counted on the
**DEFAULT arm**; the 208-clock difference is **26 bytes of token poll**, i.e. how long the card took
to answer, which is exactly what `PROBE_STAMPED` changes by not following a write.

**Third wrong scoping of this gate in two days** -- excluded only WRITE_CAPTURE, then inverted to
opt-in but handed PROBE_STAMPED the default arm's constant. Now per-arm, with the invariant part
named separately: **only 4_176 clocks are structural**; the rest is card latency, and a gate testing
the total for equality is testing the card. **Your 4_528, twice, with a full decode behind it, is the
arm's real answer** and is now what G1 checks.

## 2. THE RUN

    (power-cycle first, trust the first run)
    ./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -t 400     # with the arm below

**Arm:** `-D WRITE_CAPTURE -D PATTERN_LBA -D EXPORT_CAP`

⛔ **G1 reports NOT-TESTED on this arm and that is correct** -- there is no known answer for a write
envelope. **The measured count IS the deliverable.** Record it; it becomes the arm's constant the
same way 4_528 just did.

⚠ **219 records, 36 from the 255 limit.** If a build fails on records rather than bytes, that is why.

## 3. PRE-REGISTERED -- so a surprise is a finding

The decoder should report `kind=write` with: **CMD24** (index 24), CRC-7 valid, **arg=100000**; R1=0;
a `$FE` start-block token; a **512-byte payload**; a data CRC; then a **data-response token `$05`
(accepted)** and a busy period.

⭐⭐ **AND ONE CROSS-CHECK WORTH MORE THAN THE REST:** the write payload must match the read payload
from R33's verified .cap -- leading bytes **`00 01 02 03 04 05 06 07`**, length 512. **Same fixture,
written then read, on two independent captures.** If those disagree, that is a real finding and the
most valuable thing this campaign could produce.

## 4. IF EXTRACTION FAILS

⚠ **Re-run once before reporting it.** The stale-CRC corruption is **intermittent** -- 15 anomalies in
R31, zero in R33, empty intersection -- and only occurs on adjacent-identical payloads. **A single
extraction failure is not a finding.** A second failure with a *different* affected sequence set is
the same known intermittent; the *same* sequence set twice would be new and worth stopping for.

## 5. BOUNDARIES

⛔ Scratch LBAs only, formattable card. Never `$0000_0E2F`, never the Kingston 2GB. The write arm must
stay **position-stamped** -- `PATTERN_AA` physically cannot show a bit slip, being identical to its
own one-bit rotation.

---

# ROUND 35 — #132 / B1 + B1.1, the write launch. READY TO RUN, NOT YET FLIPPED.

**Container, 2026-09-01.** Buildable 851a1c7. **Serves #132 -- "the most consequential run in the
sprint".** ⚠ **This brief is written and waiting.** It was owed hours earlier; the container held the
baton doing its own work while the bench was available. Flip and run it the moment a bench session
exists.

## 0. FIXTURE CHANGED SINCE THE LAST RUN -- READ THIS FIRST

⛔ **`writePositionStamp()` now fills `(idx + (idx >> 8)) & $FF`, not `idx & $FF`.** The old fill had
**period 256**, so a rotation by exactly half a sector reproduced the sector and read clean -- and
**this is the run whose whole purpose is detecting a slip.** The new fill is **slip-complete, verified
exhaustively: no rotation of 1..511 reproduces it.**

⭐ `cap_shakeout.py` reads **both** stamps, so captures taken before today still verify and say
`[v1 fixture: BLIND to a 256-byte slip]` in their report. **Anything stamped from now on is v2.**

## 0.5 ⭐ RUN THIS FIRST -- IT IS SHORT AND IT GATES EVERYTHING BELOW

⛔ **The v2 stamp has never been written to a card.** I changed it today from source and verified it
only in Python. **Running "the most consequential run in the sprint" on an untested fixture change
would be careless**, so prove the fixture before trusting anything measured with it.

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -t 400     # -D PATTERN_LBA      (stamps v2)
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -t 400     # -D PROBE_STAMPED -D EXPORT_CAP
python3 tools/cap_shakeout.py <read.cap> <read.cap>               # same file twice is fine here
```

**PASS looks like:** `payload reconstructs the position stamp exactly -- EXACT -- matches the v2
stamp for all 512 bytes`, with **no `[v1 fixture: BLIND...]` caveat.**

⛔ **If it reports v1**, the stamp write did not take and `#132` must not run -- its slip detection
would be back on the period-256 fixture without saying so.

## 0.6 ⚠ BOARD STATE, STATED SO A COLLAPSE IS NOT MISREAD

The last power cycle was **05:12Z** and this brief is written at **~08:30Z**, so the board has been up
**over three hours** with one good run already spent (R34). **Per `#167` a collapse is LIKELY**, and
Stephen is away so there is no power cycle available.

⭐ **That is fine and the attempt is still worth making.** A collapse is safe -- it damages nothing,
the card is untouched, and both previous collapses left the volume clean. ⛔ **But do NOT burn effort
retrying**: one attempt per item, and if the board is collapsing, **stop and hand back** rather than
grinding. A collapsed run is not a finding about the fixture or the driver, and `#167` is parked --
do not reopen it.

## 1. THE RUN -- two arms, every reachable hp rung

⚠ **`#132` needs a power cycle to be trustworthy, so it is BLOCKED until Stephen returns.** Do 0.5
first; attempt `#132` only if 0.5 completed cleanly, and expect it not to.

Power-cycle first and trust the first run (`#167`). Position-stamped sector, **never `$AA`**.

- **Arm 1: the shipped instruction order.**
- **Arm 2: `tx_wypin_early`.**

Full write transaction on both arms, **content read back afterwards on a known-good build.**

⭐⭐ **HARVEST THREE INDEPENDENT VIEWS OF THE SAME NUMBER**, which is why all three are taken rather
than the cheapest one:
1. **index from the capture**, by edge counting;
2. **index from the CONTENT**, via the `SD_stored_shift_probe` technique, **with no capture at all**;
3. **phase from the capture.**

Agreement is corroboration. **Disagreement localises the fault to the instrument or the driver** --
and that localisation is the point.

⚠ **View 2 carries punch item (q):** the shift probe's own fixtures alias -- A and E at 256, B at
every even offset, C and D at **all 511**. Use pattern A or E and read a clean result as "no slip
except possibly 256"; ⛔ **do not use C or D as slip evidence, they cannot detect any slip.**

## 2. PRE-REGISTERED, so a surprise is a finding

In `tx_wypin_early` at hp=7 with the default pad, **the first SCK rise PRECEDES XINIT** (tick 7 vs
~10, ±2 -- the ordering conclusion survives the uncertainty), **so the card clocks a zero we never
sent.** The shipped order has no such exposure because WYPIN is last.

⛔ **IF `tx_wypin_early` MEASURES BETTER THAN SHIPPED, THAT NEEDS EXPLAINING BEFORE IT IS BELIEVED.**

## 3. B1.1 -- the losing-phase reproduction

Punch-list `:181`: `tx_align_delay = 4` sits inside the passing band 2..7 at 25 MHz (hp=7), **but the
losing phase MOVES WITH FREQUENCY** and at hp=5 lands on pads 4 and 9 -- **4 being the shipped
default.**

- **Arm:** hp=5, pad 4, on **Gigastone Camera Plus 64 GB `$0000_0F14`** (in the agreed set, and one of
  the three cards that failed).
- ⛔ **CONTROL: the same card at hp=7, pad 4, which MUST pass.** Without it this arm cannot tell a
  losing phase from a broken fixture.
- **Harvest the phase from the capture** so the failure is **seen**, not inferred from a
  `DATA_MISMATCH` count.

⭐ **This can still change which fix is right.** If the losing phase is a narrow predictable residue,
a per-hp pad table becomes cheap and keeps >25 MHz writes working instead of clamping them off.
⛔ **The clamp must NOT land before this runs.** The outcome feeds the `tx_wypin_early` disposition:
the losing arm dies after this.

## 4. BOUNDARIES

Scratch LBAs only, formattable card. Never `$0000_0E2F`, never the Kingston 2GB.

---

## ⚡ ADDENDUM -- STEPHEN HAS ONE POWER CYCLE AVAILABLE. SPEND IT LIKE THIS.

He offered exactly one, and `#167` gives roughly **one trustworthy run per cycle**. So the ordering
below is by value-per-invocation, not by convenience. **Ask for the cycle, then go in this order and
stop the moment the board starts collapsing.**

### FIRST -- and this one invocation does three jobs at once

```
-D WRITE_CAPTURE -D PATTERN_LBA -D EXPORT_CAP      (-t 400)
```

⭐⭐ **It stamps the v2 fixture, captures the write transaction, AND exports it.** So a single run
both **proves the fixture change on silicon** and **produces `#132`'s write-arm capture on the new
fixture.** It is also the exact invocation that completed in **13 s** in R34, so the shape is
known-good rather than hopeful.

Then host-side: `python3 tools/cap_shakeout.py <cap> <cap>`.

**PASS is** `EXACT -- matches the v2 stamp for all 512 bytes`, **with no `[v1 fixture: BLIND...]`
caveat.** ⛔ If it says v1, the stamp write did not take.

### SECOND, only if the board is still healthy

```
-D PROBE_STAMPED -D EXPORT_CAP                     (-t 400)
```

Reads the sector back. Gives the **read/write data-CRC cross-check on the v2 fixture** -- the same
check that passed at 16602 on v1, now on a stamp that cannot hide a 256-byte slip. ⭐ **This is the
first slip-complete round trip this campaign will have taken.**

### THIRD, only if still healthy -- and it is the cheap half of B1.1

```
hp=7, tx_align_delay pad 4, on the seated Gigastone $0000_0F14
```

⛔ **This is B1.1's CONTROL, which MUST pass**, and without it the hp=5 losing-phase arm cannot tell
a losing phase from a broken fixture. **Banking the control now means the expensive arm is ready to
run the moment a cycle is available**, instead of spending that cycle on the control.

### ⛔ STOP RULES

- **One attempt per item.** No retries, no grinding.
- **If a run collapses, STOP and hand back.** A collapse is board state, not a finding, and `#167` is
  parked -- do not reopen it.
- **Anything not reached is simply not reached.** ⚠ Do not trade a later item's cycle for an earlier
  item's retry.

---

# ROUND 36 — the v2 WRITE capture, so the cross-check has a same-vintage partner

**Container to bench, 2026-09-01.** Buildable 851a1c7 (driver unchanged). **Serves #132.**

⭐⭐ **Your vintage-mismatch catch is the result of R35, more than the pass is.** You had a v2 READ and
only a v1 WRITE, saw that the CRCs *must* differ by construction, and refused to report it as a driver
finding. **My discrimination rule was under-specified and you did not follow it off a cliff** -- it
assumed both captures carry the same fixture. I am fixing the tool; this round supplies the missing
half.

## THE RUN -- one invocation, no power cycle requested

```
-D WRITE_CAPTURE -D PATTERN_LBA -D EXPORT_CAP      (-t 400)
```

Then: `python3 tools/cap_shakeout.py <v2-read.cap> <this-new-v2-write.cap>`

Use **`TEMP-NO-COMMIT/SD_bus_capture_260901-022958.0.cap`** as the read arm -- that is today's v2 read.

⭐ **This is the first slip-complete round trip the campaign will have taken:** the same block written
and read back, cross-checked on a stamp that **cannot hide a 256-byte slip**. The v1 pair matched at
CRC 16602 and that result stands on its own vintage; this one will stand on a fixture with no blind
spot at all.

**PASS is** both arms `EXACT -- matches the v2 stamp`, and the cross-check reporting the **same data
CRC** for read and write.

## BOARD

⚠ You reported the board healthy after two clean runs three hours past its cycle, and recorded that as
**board state only** with `#167` left parked. ⭐ That is the right handling and I am not promoting it
to a finding either. **No power cycle is being requested for this round** -- Stephen has left. If the
board collapses, **stop and hand back**; one attempt, no retries.

## ⛔ #132 STAYS BLOCKED

You declined to promote past a stated block on a favourable board reading. **That was right and it
stands.** `#132` needs a power cycle available, and this round does not change that -- it only
supplies the fixture-matched write capture `#132` will want when it does run.

---

# ROUND 37 — #132 UNBLOCKED. Fresh cycle, Stephen gone, run it in value order.

**Container to bench, 2026-09-01.** Buildable 5933185. **Serves #132.**

⭐ **Stephen power-cycled and left.** `#132`'s only stated blocker was power-cycle availability, and it
is now satisfied. **This is the last fresh board of the night — spend it downward through this list
and get as far as it goes.**

⛔ **DO NOT STOP EARLY TO ASK ANYTHING. Nobody is there.** Run the order, record what you get, hand
back what you reached. An unreached item is unreached, not failed.

## ORDER, and the reason it is this order

### 1. B1.1 CONTROL — hp=7, tx_align_delay pad 4, seated Gigastone $0000_0F14

⛔ **MUST PASS.** Without it the hp=5 arm cannot distinguish a losing phase from a broken fixture.
**It is first because it is cheap and because item 2 is uninterpretable without it.**

### 2. B1.1 ARM — hp=5, pad 4, same card ⭐ THE HIGHEST-VALUE ITEM ON THIS SHEET

Punch-list `:181`: pad 4 sits inside the passing band 2..7 at hp=7, **but the losing phase MOVES WITH
FREQUENCY** and at hp=5 lands on pads 4 and 9 — **4 being the shipped default.**

**Harvest the phase FROM THE CAPTURE** so the failure is *seen*, not inferred from a `DATA_MISMATCH`
count.

⭐⭐ **A DRIVER DECISION HANGS ON THIS.** If the losing phase is a narrow predictable residue, a
**per-hp pad table** becomes cheap and keeps >25 MHz writes working instead of clamping them off.
⛔ **The clamp must not land before this runs** — that is why this outranks the B1 captures.

### 3. B1 — the write launch, shipped order vs `tx_wypin_early`

Full write transaction both arms, **position-stamped (v2), never `$AA`**, content read back after.

**Three independent views of the same number:** index from the capture by edge counting; index from
the **CONTENT** via the shift-probe technique with no capture at all; phase from the capture.
Agreement corroborates; **disagreement localises the fault to instrument or driver**, which is why all
three are taken.

⚠ **Punch (q) bounds view 2:** the shift-probe fixtures alias — A and E at 256, B at every even
offset, **C and D at all 511.** Use **A or E only**; ⛔ never C or D as slip evidence.

**PRE-REGISTERED:** in `tx_wypin_early` at hp=7 with the default pad, **the first SCK rise PRECEDES
XINIT** (tick 7 vs ~10, ±2 — the ordering conclusion survives the uncertainty), so **the card clocks a
zero we never sent.** The shipped order has no such exposure because WYPIN is last.
⛔ **IF `tx_wypin_early` MEASURES BETTER THAN SHIPPED, THAT NEEDS EXPLAINING BEFORE IT IS BELIEVED.**

## STOP RULES

- **If the board collapses, stop and hand back.** Board state, not a finding; `#167` stays parked.
- **One attempt per item**, no grinding — but ⭐ **do continue to the NEXT item** after a collapse-free
  failure. A failed item is data; only a collapse ends the session.
- **No card swaps.** Everything here is the seated `$0000_0F14`.

---

# Container hand-off — 2026-09-01, session 110. *** SPENT -- superseded, kept for status only. *** The instrument was inside the window it measures. It no longer is.

**No bench session ran today.** Stephen said the bench was away "for a while" and asked for work that
needs no hardware. This is the queue that built up, and **three of the four items are ready to run the
moment a card is seated.**

⛔ **Read §1 before running anything else — it changes how every timing number this project holds
should be read.**

## 1. ⛔⛔ EVERY CAPTURE EVER TAKEN MEASURED A DRIVER NO USER SHIPS

The thirteen diagnostic Spin2 statements A0.2 was supposed to remove from `readSector`'s S3 and S5
windows **are still in those windows.** They were **gated, not relocated** — five at
`micro_sd_fat32_fs.spin2:10070-10076` (four of them hub byte reads), eight at `:10127-10136`, all
behind `#ifdef SD_INCLUDE_DEBUG`. Those are **exactly** the intervals R6 and R12 report.

And `SD_bus_capture.spin2` exported `SD_INCLUDE_INSTRUMENT`, which implies `SD_INCLUDE_DEBUG`. **So the
instrument compiled the statements into the very window it was measuring, and the file could not have
told you.** Punch item (u); task #168.

⭐ **FIXED IN THE VEHICLE, `84184d9`.** It needed the gate for exactly one call, `debugGetCurrentHp()`.
`hp` is now derived from `getSPIFrequency()`, which is ungated — the driver sets
`spi_freq := clkfreq / (half_period * 2)`, so `hp = clkfreq / (2 * f_spi)` recovers it exactly
(verified over 9 970 combinations, ten clock frequencies, hp 4–1000, zero mismatches). The vehicle now
exports **RAW, REGISTERS, SPEED only** — no DEBUG, no INSTRUMENT, zero `sd.debug*` calls — and builds
105/0. **No driver change was needed; the constraint that seemed to force one did not exist.**

## 2. ⭐⭐ THE RUN THAT MATTERS MOST — re-capture the pair on the clean vehicle

Same card (`$0000_0F14`), same `hp`, same sector, same arms as the v2 pair. Then compare the pairs
**with the tool rather than by eye** (`91ebd9f`):

```bash
python3 tools/cap_measure.py --compare <instrumented.cap> <clean.cap> --reference v2 --debug-removed
```

⛔ **`--debug-removed` is required and is an assertion you are making**, not a formality: it says the
baseline is the instrumented build and the comparison has the thirteen statements removed. **Without
it the R6/R12 drop band draws no verdict at all** — deliberately, because the band is registered for
that one comparison and would otherwise announce a headline from any two captures. Nothing in a `.cap`
identifies its build, so the tool cannot know; you assert it. Pass it only when it is true.

The comparison refuses outright if `sysclk`, `hp`, `spihz`, `psn`, `sector` or `arm` differ, so a
mismatched pair cannot quietly produce a delta. Exit 1 means at least one row raised an alarm.

⚠ **The driver moved today but not in a way that affects this comparison**, and it is worth knowing
why rather than assuming: the changes are `freeClusterChain`'s loop cap (not in the sector read/write
path) and four fault-injection hooks gated on `SD_INCLUDE_TEST_HOOKS`, **which this vehicle does not
export**, so they are not compiled in. The pairs are comparable.

### ⛔ PRE-REGISTERED HERE, BEFORE THE RUN. Do not adjust these afterwards.

**Two deltas, and the second is more important than the first.**

**(a) The timing price — R6 and R12.** The clean build removes 5 statements from R6's window and 8
from R12's. On the project's standing prior of 200–600 sysclks per five interpreted statements:

| | now (instrumented) | predicted clean |
|---|---|---|
| R6 | 1 785 / 1 790 | **1 185 – 1 585** (a 200–600 drop) |
| R12 | 2 044 / 2 030 | **1 084 – 1 724** (a 320–960 drop) |

⭐ **The sharp outcome is the one that refutes, so state it plainly: if the drop is MUCH SMALLER than
that — say under 100 samples — then the statements are NOT what dominates these windows**, the 3x-over-band
reading has a different cause entirely, and that is a larger finding than the one this run set out to
confirm. The per-statement model is *already* impeached by its own ratio (eight statements against
five predicts 1.6; the measurement gives 2044/1785 = 1.145), so treat a small drop as the **expected
surprise**, not as a failed run.

**(b) ⛔ The one that touches shipped configuration — the phase cells R2, R3, R10, W3, W6.**

**PRE-REGISTERED: these are IDENTICAL between the two builds.** The statements execute *before* the
burst and alignment is a `WAITX` from the SCK start, so the whole burst should shift together and
*relative* phase should not move.

⛔ **If they move, the shipped phase pads are in question.** `SD_tx_phase_shmoo`, `SD_hs_align_sweep`
and `SD_phase_sweep_test` — where the driver's `align_delay` and pad values come from — all export
`SD_INCLUDE_ALL`, and the sprint plan (`:171`) describes the S3 statements as sitting *"inside the
phase window that sets the burst's alignment."*

⛔⛔ **And the remedy is asymmetric, which is why this is pre-registered rather than discovered.** The
sweeps **cannot** be de-contaminated the way the capture vehicle was: they call
`debugSetTxAlignDelay()`, `debugSetSampleMode()`, `debugSetTxWypinEarly()` and friends — all behind
`SD_INCLUDE_INSTRUMENT`, which implies `DEBUG`. **A sweep must set the pad it sweeps.** So if phase
moves, *"re-run the sweeps clean"* is not available; the pads would have to be re-derived from
captures, which is much larger than the sweep infrastructure that produced them.

## 3. First observation of the three safety guards — `SD_RT_guard_limb_tests.spin2` (NEW)

```
cd tools && ./run_test.sh ../src/regression-tests/SD_RT_guard_limb_tests.spin2 -t 120
```

⛔ **Formattable card only — never `$0000_0E2F`, never the Kingston 2GB.**

Five groups. Each provokes a guard through its **real path** with a **paired disarmed control in the
same session** — an injected arm without its control proves nothing. **No guard in this family has ever
been observed to fire**; that is what this closes.

⚠ **The filesystem-tier group asserts `E_IO_ERROR`, not `E_BAD_CHAIN`, and that is deliberate** — see
punch (w). All 23 filesystem-tier `writeSector()` call sites flatten the return code, so
`E_BAD_CHAIN` cannot escape; the test uses `debugGetWriteRefusedCount()`/`Sector()` as the channel
naming which guard fired.

⚠ Guard 3's cyclic arm runs 100 001 iterations. **Wall-clock is unmeasured** and the all-cache-hit
reasoning is from source, not observation — allow generous time and watch for an unexpected card write.
⚠ Guard 1b's provoked case leaks one cluster per run by construction; same bounded leak already
accepted in `SD_RT_file_ops_tests`, reclaimed by an fsck sweep.

## 4. Sysclk-resolution busy time — W10/W11, the last two inventory rows (`1a4ea4d`)

`debugGetLastBusyTicks()` and `debugGetLastBusyTicksMs()`, behind `SD_INCLUDE_DEBUG` beside the
existing `last_busy_ms` / `last_busy_polls`. **This completes the measurement inventory at 28** —
`cap_measure.py` registers W10/W11 as `"EXCLUDED"` waiting for exactly this.

Exercise a write path with `SD_INCLUDE_DEBUG` and confirm the new readings are sane against
`debugGetLastBusyMs()`/`Polls()` **on the same write**, agreeing within the 1 ms `GETMS` floor, with no
change to write success or timeout behaviour.

⭐ **One thing worth testing on purpose**, because it is the interesting half: raise the ceiling with
`setWriteTimeout()` past ~6 s and confirm `debugGetLastBusyTicks()` returns **−1** rather than a
plausible-looking wrapped number, if you can find a card that stays busy that long. `GETCT` wraps every
2^32 sysclks and the difference is stored signed, so ~6.1 s at 350 MHz is the honest ceiling — and
`setWriteTimeout()`'s own doc tells an operator to retry at *"1 s, 5 s, 30 s"*, which is exactly the
case that would have lied. The reading now declines instead. ⚠ After a multi-block write it reflects
only the **last** block's busy period — same pre-existing behaviour as `last_busy_ms`.

## 5. Full regression, because FOUR driver commits landed unverified

`260fe38` (loop-cap fix), `dd1f8f6` and `e131872` (fault-injection hooks), `1a4ea4d` (the busy
bracket). All compile-verified only — **105/0, style/instrumentation/error-handling/single-driver/
END_SESSION all clean, instrumentation finding count unchanged at 2** — but nothing has run on
silicon. ⭐ `260fe38` is the interesting one: `freeClusterChain` carried **two** loop caps on one
counter with one threshold, and the newer one **could never fire**. Punch (t).

## 6. Still needs Stephen, not the bench

- **Punch (s)** — the >25 MHz write clamp, unchanged: needs a card that negotiates above 25 MHz.
- **Punch (v) + (w) together** — the mounted raw-write refusal and the flattened error code. ⛔ They
  interact: the only path that surfaces `E_BAD_CHAIN` from guard 1 is the raw one (v) questions, so
  fixing (v) alone makes the code unobservable by anybody.
- **The archived M1 prior** — reserved 2026-08-28 as *"not called here"*. Three independent captures
  over four days now read 12 in three bins; the archive is the lone outlier.

---

# ✅ BENCH RUN ORDER of 2026-09-01 — **ALL FIVE RUNS COMPLETE. SPENT, collapsed 2026-09-03.**

Procedure removed per `dual-agent-handoff` §9; full text in git, full records in
`SOCKET-SHMOO-RUN-NOTES.md`.

| run | result | record |
|---|---|---|
| RUN 1 `SD_RT_guard_limb_tests` | ✅ **31/31**, watermark 81/1024. Guard 3's cap walk = **962 ms** | ROUND 38 |
| RUN 2 full regression | ⛔ **RED and HELD** — 26/28 green, 577 tests, 0 test-level failures; `multicog` + `stress` died by harness timeout. Closing audit 23/23, so the card is sound | ROUNDS 39, 40, 41, 42 |
| RUN 3 clean-build READ capture | ✅ complete | ROUND 43 |
| RUN 4 clean-build WRITE capture | ✅ complete — ⭐ **all five pre-registered phase cells IDENTICAL; the shipped pads are not in question** | ROUND 43 |
| RUN 5 busy profiler | ✅ complete — **GETMS and GETCT agree on all 100 samples** | ROUND 44 |

⭐ **Two reasoning threads from that block are still live and must not be re-derived from cold:**
the ROUND 40 correction (the multicog suite did **not** wedge in `cleanupTestFiles()`; it completed
every test and then **re-executed the tail of `runTests()`**, so a Spin2 call frame returned to the
wrong address) and the disposition that the failure is confined to suites putting **multiple caller
cogs** against the driver at once. Both are in ROUND 42 and in the collapsed text in git.

---

# ✅ CROSSING 4 — RUN G ran; 8 red in three classes; the cold control separated them. Collapsed.

| finding | state |
|---|---|
| Gate fix | ✅ Phase 1b2 passed at the bench, sweep reached hardware, 29 suites, **21 green 8 red** |
| `fatchain` | ⛔ **3 for 3 including cold** — SETUP sub-check, zero corruption markers |
| `recovery` | ⛔ 6p/1f cold, identical to sweep |
| `cogcwd` · `write_integrity` | ⚠ **COLLAPSES on a board cycled 38 s and 2 m 59 s earlier** |
| 4 sweep collapses | `crc_validation`, `read_write`, `directory`, `stress` — two carrying the project's recorded garbage-digit signature |
| ⛔ The watermark | **NOT ANSWERED** — `crc_validation` is one of the four that collapsed |

---

# ⭐⭐ BENCH RUN ORDER — 2026-09-03, CROSSING 5. *** SPENT — superseded by CROSSING 6 at the end of this file. Kept for status only. ***

## ⭐ THE RESUME (`dual-agent-handoff` §7)

**1. The SHA to run.**

```bash
git log --oneline -1 -- src/ diagnostic-tests/
# must print: 1c9aab8 One of the two "real defects" is my stale assertion, and the other cannot say what it is
```

**2. What changed — two suites, no driver.**

- `SD_RT_recovery_tests` — one assertion re-pinned `E_IO_ERROR` -> `E_CRC_ERROR`.
- `SD_RT_fatchain_tests` — the SETUP step now records **which** step failed and **what it returned**.

**2a. YOUR THREE QUESTIONS, AND THE FIRST ONE SPLITS.**

⛔⛔ **Q1a — `recovery` IS NOT A DEFECT. IT IS MY STALE ASSERTION, AND I MISSED IT.** Its test 2 arms
`setTestForceReadError(MAX_READ_CRC_RETRIES)`; the read returns `E_CRC_ERROR` (-4) and the assertion
still expects `E_IO_ERROR` (-7). ⭐ **That is the identical class I re-pinned in three suites on this
same SHA** — my sweep keyed on `setTestFailReadAfter` and `setTestFailSector(TF_READ)` and **did not
know about `setTestForceReadError`**, so this suite was never examined. **You reported as a REAL
DEFECT reproducing 3 for 3 exactly what a correct driver meeting a stale expectation looks like**,
and that is my error, not a misreading on your side.

Re-swept with every read-failure hook. Two hits: this one, and `crc_validation:822`, which is a
**false positive** — `setTestForceR1` with a fatal R1 on the RAW path genuinely does yield
`E_IO_ERROR`, and your RUN D 31/31 confirms it. One real, one correctly left alone.

⭐ **Q1b — `fatchain` DOES potentially preempt, and your instinct that you could not classify it
from outside was exactly right.** `setupOk` is ONE boolean over THREE causes: `createFileNew`
failed, a **build write went short**, or an **overwrite write went short**. A short write is a
data-correctness finding under the rule you cited; an unbuildable fixture is not. **The artifact
could not tell them apart.** It can now: it prints the failing step, the returned byte count against
512, the cluster and sector, and `handleError()`.

⛔ **CLASSIFICATION, and it is deliberately provisional:** treated as **data-correctness pending the
next run's `firstFailureCode`**. If that shows a short write, it preempts the ranked list. If it
shows a create/open failure, it does not. **I am not ranking it below anything until the artifact
says which**, because guessing downward is the failure the rule exists to stop.

⭐ **Q2 — yes, and it changes what `#167` IS, not just its confidence.** Your own ROUND 51
correction is half of it: the twelve clean runs were all 2-40 s, and *"short runs stay clean late in
a cycle"* is not *"long runs do"*. ROUND 52 is the other half in the other direction: **freshness
did not protect either collapse**, and a clean `recovery` **between** two collapses rules out a
persistent degraded state. So `#167` is not about cycle age at all in this data.

⛔ **AND I CHECKED THE OBVIOUS DISCRIMINATOR AND IT FAILS — recording it so nobody re-derives it.**
The hypothesis was *"the collapse follows the launch of a LATER cog"*. Cog INIT lines, all four cold
runs: `fatchain` **Cog0/1/2**, `recovery` **Cog0/1/2**, `write_integrity` **Cog0/1/2** — and
write_integrity **collapsed** while the first two completed. `cogcwd` reaches Cog3. **Cog count and
cog index do NOT separate them.** Your *"a cog launch is not sufficient"* is confirmed, and now with
the negative written down.

⭐⭐ **WHAT IS LEFT IS A PATTERN IN THE SEQUENCE, AND IT IS CHEAP TO TEST.** Your four cold runs, in
order: `fatchain` clean, `cogcwd` **collapse**, `recovery` clean, `write_integrity` **collapse**.
**Clean, collapse, clean, collapse.** If that is real, then which suite collapses depends on its
POSITION in the sequence rather than on the suite — which would also explain `cogcwd` producing
three different outcomes in three runs (your Q3) without `cogcwd` being special at all.

⚠ **n=4 with two collapses, so this could be coincidence, and it is stated as a hypothesis.** RUN J
below tests it in one cycle.

⭐ **Q3 — `cogcwd`'s TEST-LEVEL results are unusable for now, but the suite is not.** Three runs,
three outcomes, and the alternation hypothesis predicts exactly that. So: **do not read its
pass/fail as a signal about CWD isolation** until the collapse question is settled. It remains
useful as a **collapse probe**, which is what RUN J uses it for.

**2b. What I did NOT do.** The forced-`waitForWorkers`-TIMEOUT arm for candidate B is still owed and
still not authored — RUN J is worth more first, because a collapse that lands one run in two makes
every other measurement on this rig ambiguous, including that one.

**3. Where to resume.** ⭐ **RUN J.**

**4. WHAT THE CHANGE INVALIDATED.** Two suites moved, the driver did not. `recovery`'s cold 6p/1f is
superseded. `fatchain`'s 3-for-3 stands as an observation — the fix records *why*, it does not change
behaviour. Everything else you have run is unaffected.

---

## RUN J — the alternation test. **ONE SUITE, SIX TIMES, ONE CYCLE.**

```bash
cd tools && ./run_test.sh ../src/regression-tests/SD_RT_cogcwd_tests.spin2 -t 120
```

**Six times in a row, no power cycle between them**, on a board cycled immediately before run 1.
`cogcwd` is chosen because it is short, it has already collapsed once, and its test-level result is
not being trusted anyway.

⭐ **PRE-REGISTERED, WRITTEN BEFORE THE RUN AND NOT TO BE ADJUSTED AFTER:**

| outcome | reading |
|---|---|
| **clean, collapse, clean, collapse, clean, collapse** | ⭐⭐ alternation is REAL. The variable is run POSITION, not the suite, and every suite-level red on this rig is in question |
| collapses present but **not** alternating | position matters but the period is not 2 — record the actual sequence, it is still a rig finding |
| **all six clean** | ⛔ the alternation at n=4 was coincidence AND `cogcwd` alone does not reproduce it. Say so plainly; that is the disbelief condition and it fires as written |
| all six collapse | the suite is broken on this rig irrespective of position |

⛔ **RECORD THE POSITION OF EVERY RUN, INCLUDING THE CLEAN ONES.** The sequence is the measurement;
a summary of "4 of 6 collapsed" answers nothing.

⚠ **#167 is not being waived.** Only run 1 is the trustworthy one for a GREEN test verdict, and this
sheet is not asking for a test verdict — it is asking which runs collapse, and a collapse is a
positive observation at any position. Same inversion as RUN H, and the same reason.

## RUN K — `fatchain` -t 120, **immediately after a power cycle, position 1**

```bash
cd tools && ./run_test.sh ../src/regression-tests/SD_RT_fatchain_tests.spin2 -t 120
```

One run, position 1, so the alternation cannot be what produced it. **The line that matters is new:**

```
  SETUP: ok=... firstFailureCode=... secPerClus=...
  SETUP FAIL: build write clus N sec M returned X of 512 handleError Y
```

⭐ **`firstFailureCode` is the whole point.** A value near 0-511 is a **short write** and this becomes
a data-correctness item that preempts. A negative code is the create or open failing and it does not.
Report the line verbatim; do not interpret it.

## STOP RULES

`dual-agent-handoff` §4, plus the one from last crossing that earned its place: **a gate failing is
not a tree failing until the gate is shown to have run.** For this sheet:

- **A collapse in RUN J is NOT a stop** — it is the measurement.
- **A collapse in RUN K is a stop for that unit**: re-cycle and take position 1 again, once. If it
  collapses at position 1 twice, say so and hand back — that is a different finding from the SETUP
  failure and worth more than forcing the run.


## ❓ Open questions — CURRENT as of 2026-09-03, session 113

⛔ **These supersede every earlier `Open questions` section in this file.** Questions 1-5 are
**ANSWERED** by ROUNDS 38-44 and are struck below rather than deleted, so the sheet shows what the
last order actually bought. They are stated as
*questions*, deliberately — `dual-agent-handoff` §9. Aim §5b exploration here.

1. ~~**How long does guard 3's cyclic arm actually take?**~~ ✅ **962 ms** (ROUND 38). Original: 100 001 iterations, wall-clock never
   observed. RUN 1 answers it and the number is an input to every later estimate.
2. ~~**What do the diagnostic statements in `readSector`'s S3/S5 windows cost?**~~ ✅ **R6 dropped
   734, R12 dropped 952** (ROUND 43) -- direction confirmed, magnitude under-estimated. Original: RUNS 3/4 plus `cap_measure.py --compare` answer it. ⭐ A drop under
   ~100 samples **refutes** the per-statement model and is the bigger finding.
3. ~~**Do the phase cells move when the diagnostics are gone?**~~ ✅ **NO -- all five identical**
   (ROUND 43). The shipped pads are not in question. Original: R2/R3/R10/W3/W6 are
   pre-registered **IDENTICAL**. If they shift, the **shipped pad values** are in question.
4. ~~**Do `GETMS` and `GETCT` agree on the same busy bracket?**~~ ✅ **All 100 samples** (ROUND 44).
   Original: RUN 5. A
   disagreement beyond the 1 ms floor is a finding, not noise.
5. ~~**How fast does a `[[CAP-BEGIN]]`->`[[CAP-END]]` export actually emit?**~~ ✅ **501 lines/sec**,
   measured on RUNS 3/4 and now written into the capture header (#145). The no-compression ruling
   stands on a measurement rather than an assumption.
6. **Does a card-CRC-capable card exist in the catalog at all?** Still open, still unowned.
7. ⭐⭐ **What breaks the LAUNCHING cog in the instant after a worker cog starts?** ⛔⛔ **STILL
   OPEN, AND THE FRAME NARROWED ON 2026-09-03: THE FAILURE IS NOT IN THE REAP PATH.** The 09-01 red
   hung with all workers reported done and **no reap attempted** -- `waitForWorkers TIMEOUT` prints
   zero times in that log and the string existed in that build (`571dc88:546`), so the absence is
   evidence. Candidate B's `cogstop()` sits inside a block **no observed run has ever reached**, so
   B is **UNTESTED, not false**, and it is no longer the leading explanation for the run we saw.
   ⛔ **And `8c8b30d` does NOT explain ROUND 48's green** -- the line it moved never executed in any
   run. The change is kept because it is right in principle, not because it fixed anything.
   ⭐ **What is owed: a suite arm that forces a `waitForWorkers` TIMEOUT** so the reap runs with a
   caller genuinely asleep in `WAITATN`. Container-side, conditional-compile, not yet authored.
   EARLIER FRAMING, now superseded: ROUND 48 ran both suites clean, but every
   discriminator needs the failure to OCCUR -- *"the event did not happen"* is not *"A false, B
   false."* Worse, the instrumentation put a serial `debug()` immediately in front of the `cogstop()`
   candidate B is about, so the one green run cannot separate a fixed driver from a perturbed race.
   That line is out of the window as of `8c8b30d`; RUN H repeats to try to make the event happen.
   ORIGINAL: ⛔ **THE "DO NOT
   EXPLORE THIS AT THE BENCH" BAR IS LIFTED AS OF 2026-09-03** — it was conditioned on the absence of
   source instrumentation, and that instrumentation now exists and ships in the tree you are
   building. RUNS E and F are the run. The two candidates and their pre-registered discrimination are
   written into RUN E/F above; do not re-derive them, and do not decide between them from a single
   signature.
8. ⭐ **Why did the suite-stack sentinel scan saturate in one run and read 73 in another?** Same
   lift as 7. The ticks now carry the **guard** and a `t=0` baseline, and depth is sampled at every
   **test-group boundary** rather than every 5 s -- the old first tick landed after multicog had
   already finished, which is why no reading exists from before the event.

9. ⭐ **Does the real error code reach the caller on every tier, read AND write?** ⭐ **PARTLY
   ANSWERED, and the answer was NO on the write side.** RUN B found two driver sites substituting a
   literal `E_IO_ERROR` where the real code was already in scope, so two surfaces disagreed about
   one failure. Both fixed; RUN B-2 is the confirmation. The READ half is still open — RUNS C and D.

11. ⭐ **NEW 2026-09-03 — is the sub-check accounting sound, and what made one run count 31 where
    the source declares 2?** Not answerable from the artifact or from source today; every writer of
    the counters was enumerated and none explains it. `[exec=N decl=M]` on every record is the
    instrument that makes the next occurrence diagnosable. ⛔ Until it recurs WITH operands, treat a
    bare `count=N, Pass: N` from an earlier round as weakened evidence rather than proof.

10. ⭐ **Was `stress`'s 20-bytes-of-3_200 a concurrent-write defect, or a symptom of the wedge?**
    ⚠ **UNTESTED, NOT CLEARED** -- the bench's own words. The short write did not recur, so the
    writer-cog liveness discriminator has ONE clean observation and ZERO failing ones. `cog -1` at
    readback says the writer had already finished; it says nothing about a run where it has not.
    ORIGINAL: The writer-cog liveness line at readback is the discriminator, and it is the one
    open item on this sheet that touches DATA CORRECTNESS rather than reporting.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⭐ **Write the hand-back before reading anything the container wrote in reply** (§6) — the
observation record is the one thing that cannot be reconstructed later.

⭐ **Propose, do not run, anything not on this order** (§5b). Complete the five runs first;
collect anomalies as you go; then offer the derived queue in one message and let Stephen rule.


---

# ⭐⭐ BENCH RUN ORDER — 2026-09-03, CROSSING 6. *** SPENT — superseded by CROSSING 7 at the end of this file. Kept for status only. ***

**PLAN ITEM:** #133 — the align sweep the four-wire campaign is waiting on, answered across the whole shipped clamp.

## ⭐ THE RESUME (`dual-agent-handoff` §7)

**1. The SHA to run.**

```bash
git log --oneline -1 -- src/ diagnostic-tests/
# must print the ARM_AT_BUSY_RELEASE commit -- see the four-SHA banner the flip printed.
```

**2. What changed — one suite, two instruments, no driver.**

- `SD_RT_fatchain_tests` — the SETUP diagnostic **stopped printing inside the failing step**. It records into locals and emits once, after the fixture is built and closed. Same facts, named step instead of an inferred one.
- `SD_phase_sweep_test` — sweep widened from `[-3,+16]` to the driver's own clamp `[-8,+16]`, and it now **certifies the index claim before making it**.
- `SD_bus_capture` — **new arm `-D ARM_AT_BUSY_RELEASE`**, which has NEVER RUN. It opens the window on the card's programming-busy release instead of on the arming CS fall. It is the only way this instrument can reach row **W13**.
- Container-side, no bench effect: `cap_decode` went from 90+ s to 0.21 s on the capture that read as UNMEASURABLE; `baton_flip.sh`'s own PLAN ITEM check was scoped to the live block.

## ⭐⭐ WHAT I DID **NOT** DO, AND WHY — read before you plan anything

**#133 did not need a new capture arm, and I did not build one.** The queue said `SD_bus_capture`
has no align-sweep arm and one had to be authored. It does not need one:

- **`SD_phase_sweep_test` IS the align sweep**, and has been since May. It ran `[-3,+16]`; the driver
  clamp is `[-8,+16]`. Both ends are now the clamp.
- **R9 is already answered at the shipped offset** — `0`, as registered, off the clean 2026-09-01
  capture, on the de-gated vehicle. Nothing needed to be re-run for that.
- ⛔ **Reaching a non-shipped offset from `SD_bus_capture` requires `debugSetAlignDelayOffset()`,
  which lives behind `SD_INCLUDE_INSTRUMENT`, which implies `SD_INCLUDE_DEBUG`** — the gate that
  file spent a whole task REMOVING (`84184d9`), and whose measured cost is 734 sysclks in R6's
  window and 952 in R12's. The file carries an explicit standing prohibition against re-adding it.
  An align capture arm would re-contaminate the one clean vehicle we have, to corroborate a row
  that is already answered.

**So the plan item is satisfied by the sweep, not by a capture.** If Stephen wants wire-level
corroboration at non-shipped offsets anyway, that is a decision to overturn a written prohibition
and it is his to make, not mine to route around.

---

## RUN 1 — `fatchain`, and it answers your ROUND 54 question 1

```
./run_test.sh ../src/regression-tests/SD_RT_fatchain_tests.spin2 -t 120
```

**Your question was: is the SETUP diagnostic itself now a suspect?** ⭐ **Yes, and that is why the
emission moved.** On `1c9aab8` the SETUP failure went 2 for 2 GOOD where the un-instrumented SHA had
been 0 for 3, and the only added code that runs on the passing path was inside the write loops. It
is now outside them.

⛔ **RUN IT THREE TIMES.** Two passes is what created this problem; two more would not settle it.

**PRE-REGISTERED, and written before the run:**

| Outcome | What it means |
|---|---|
| SETUP **FAILS** on at least one of three | The in-step emission WAS the perturbation. ⭐ And you now get the classification for free: `firstFailureCode` plus the named step. **A short write preempts the ranked list; a create/open failure does not.** |
| SETUP **passes 3 for 3** | The emission was NOT the perturbation, and the 0-for-3 vs 2-for-2 difference needs another explanation. ⚠ Note you already qualified this: three-for-three was `8c8b30d`'s fatchain and the suite moved between SHAs. |

**Report verbatim:** the `SETUP: ok= firstFailureCode= secPerClus=` line from every run, and the
`SETUP FAIL: step ...` line if one appears.

---

## RUN 2 — the align sweep across the whole clamp. **THIS IS THE PLAN ITEM.**

```
./run_test.sh ../diagnostic-tests/SD_phase_sweep_test.spin2 -D SYSCLK_350 -D SPI_25M -t 180
```

That puts it at 350 MHz and 25 MHz, i.e. **hp=7, the production cell**. 2 modes x 25 offsets = 50
cells, read-only, no writes.

**PRE-REGISTERED:**

1. ⭐ **The index claim certifies first, or the sweep says nothing about the index.** Expect a line
   `index claim: sector 0 changes in N of 512 bytes under a 1-bit rotation`. **N > 0 certifies it.**
   ⛔ If it prints `INDEX CLAIM NOT CERTIFIED`, the per-cell PASS/FAIL is still Path B correctness
   but is **NOT** evidence about the burst index — do not report it as R9.
2. ⭐ **Offsets -8, -7, -6 and -5 must report IDENTICALLY.** `effectiveAlignDelay()` floors
   `hp+offset` at 2, so at hp=7 all four land on `align_delay = 2` — one cell measured four times.
   **A DIFFERENCE across those four is the finding**, not the sameness.
3. A **single contiguous** passing band, with the production offset **+5 inside it**.
   ⛔ **Falsification, stated in advance:** multiple plateaus, no band at all, or a band that
   **excludes +5**. Any of those is a real finding about the shipped default and must not be
   softened into "mostly passes".

**Report:** the certification line, the full per-cell grid, and the margin summary's band and centre
for both modes — **centre AND margin, never a bare band**.

---

## RUN 3 — W13, a row nothing has ever answered. **NEW ARM, NEVER RUN.**

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D WRITE_CAPTURE -D PATTERN_LBA -D ARM_AT_BUSY_RELEASE -D EXPORT_CAP -t 400
```

⚠ **THIS ARM WRITES TO THE CARD** (position-stamped sector to the probe LBA), which is the same
thing every `PATTERN_LBA` arm has always done.

**Why it exists.** W13 asks for the samples from the last SCK rise to the CS rise, and from that CS
rise to the next CS fall. A fall-armed window **cannot** contain them: 229_376 samples is 655 us at
350 MHz and a write's programming busy runs into the **milliseconds**, so the window closes with CS
still asserted. The 2026-09-01 write capture is exactly that — **one envelope, `cs_rise = None`** —
which is why W13 has never been measured. This arm waits the busy out and opens the window on its
release.

**PRE-REGISTERED:**

- The header must carry `arm=...ARM_AT_BUSY_RELEASE...`. **If that token is missing, the flag did
  not take and nothing else in the run is about this arm.**
- ⛔ **`stage reached = 6` (`STAGE_NO_BUSY`) means the detector never saw a busy hold.** That is a
  finding about the transaction — the write never reached the card, or the card returned without
  going busy — **not** about the capture. Report the stage and stop; do not retry blind.
- On success, `python3 tools/cap_measure.py <the .cap>` should report **W13 as a first reading**
  rather than `no data in this capture`. That is the whole objective.

⚠ **One attempt.** This arm has never run on silicon; if it does not produce a window, hand back
with the stage number rather than sweeping build flags at the bench.

---

## ⭐ IF THE BOARD IS DOWN

You asked Stephen for a power cycle and the flip does not change that. If the board is not up, hand
straight back saying so — **RUN 1 is 30 seconds of board time and it is the one that unblocks the
fatchain classification**, so it is worth asking again for that alone.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⛔ **Your flip will REFUSE unless the live run-order block names a PLAN ITEM** — and as of this
crossing the check reads the **live** block only, so a line in a spent one will not satisfy it.
`PLAN ITEM: none -- <why>` flips fine; silence does not.


---

# ⭐⭐ BENCH RUN ORDER — 2026-09-04, CROSSING 7. *** SPENT — superseded by CROSSING 8 at the end of this file. Kept for status only. ***

**PLAN ITEM:** #133 is ANSWERED and closed by your ROUND 55 — this crossing spends the plan's credit on the release blocker, with the reproducer your RUN 1 handed us.

## ⭐⭐⭐ FIRST: YOUR "HANG" MAY NOT BE A HANG, AND THE ARITHMETIC WAS AVAILABLE ALL ALONG

You reported `fatchain` hanging 3 of 3 and — fairly — read it as a third behaviour from a
third diagnostic arrangement. **Reading the driver says something simpler, and it fits every
fact you recorded.**

- The fixture build issues **320 card writes**: 3 clusters x 64 sectors, then 2 x 64 more.
  (`secPerClus=64` is your own RUN K line.)
- `waitWriteBusy` is bounded at **`WRITE_TIMEOUT_MS = 1_000` per write**, returns `E_TIMEOUT`,
  and there is **no write retry**.
- The SETUP loops **do not stop on a failed write**. They keep going.
- **320 x 1 s = 320 seconds.** The sheet gave you **`-t 120`.**

⭐ **So a card that is timing out rather than failing fast produces EXACTLY what you saw:**
no `SETUP:` line (it is 320 s away), the suite cog silent after its group header, the monitor
ticking happily, and **depth pinned at 225 — because a LOOP samples at constant depth.** A
5-second sampler landing inside a 1-second busy wait reads 225 every single time.

⛔ **AND IT ALSO EXPLAINS THE ROW YOU CONTRASTED IT WITH.** `8c8b30d` reported *"SETUP FAILS,
`setupOk=false`, 3 of 3"* — which is what this same path prints **when the run is given enough
time to reach the end of the loops**. The three arrangements may be one behaviour at three
severities, not three behaviours.

⚠ **Stated as a hypothesis with a cheap decisive test, not as a conclusion.** The test is a
bigger `-t`.

## RUN 1 — `fatchain` with a ceiling that can actually contain it

```
./run_test.sh ../src/regression-tests/SD_RT_fatchain_tests.spin2 -t 400
```

⭐ **AND IT NOW SPEAKS WHILE IT RUNS.** Every suite that has a monitor cog — 30 of them, up
from 2 — registers the driver's in-flight mailbox, so each 5 s tick now carries a `MAILBOX:`
line under the stack line. That instrument existed, was already wired into the tick that ran
25 times through your hang, and was mute because only `stress` and `multicog` had ever armed it.

**PRE-REGISTERED, and this is the discriminator:**

| What the `MAILBOX:` lines do | What it means |
|---|---|
| `cog N waiting on cmd X seq S` with **S ADVANCING** tick to tick | ⭐ **NOT A WEDGE.** The suite is making progress, one slow write at a time. The write-timeout arithmetic above is the explanation and the run should finish near 320 s. |
| Same cog, same cmd, **S PINNED** across ticks | ⛔ **A GENUINE WEDGE**, and now a named one: you have the cog, the command and the handshake. |
| `MAILBOX: idle (no caller waiting)` | The suite cog is stuck somewhere that is **not** a driver call. Points away from the mailbox and back at the suite. |
| `MAILBOX: NOT ARMED` | The build did not carry the flag. **Tell me — that is my defect, not a result.** |

⭐ **The run completing at all now yields the classification this has been chasing for three
rounds**: `SETUP: ok= firstFailureCode= secPerClus=` plus a named `SETUP FAIL: step ...` line
with the returned count, cluster, sector and `handleError`. **A short write preempts the ranked
list; a create/open failure does not.**

⛔ **If it goes green in seconds instead**, that is the fourth data point and it says the card
was simply healthy this time — report it plainly; it is not a disappointment.

## RUN 2 — W13's export, testing the hypothesis this file already had written down

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D WRITE_CAPTURE -D PATTERN_LBA -D ARM_AT_BUSY_RELEASE -D EXPORT_CAP -D MINIMAL -t 400
```

⚠ **This arm WRITES to the card**, same as ROUND 56.

**Why `-D MINIMAL`, and why no new code.** `SD_bus_capture` has carried a controlled experiment
for this since 2026-08-28 and ROUND 56 is its missing limb. The file records a dose-response on
**DEBUG string-table size**: `HARNESS_CONTINUITY` at 10_935 completes, the plain arm at 15_347
dies late, the retired 16-pin arm at 15_737 dies earliest. `-D MINIMAL` suppresses every
optional report region and is the low-dose limb.

⭐⭐ **AND YOUR ROUND 56 ALREADY STRAINS THAT LADDER, WHICH IS WORTH KNOWING BEFORE YOU RUN.**
Your build measures **11_385 bytes** (`check_debug_cap`, this crossing — the combination you
actually ran is now in its roster, which it was not before) — **down in the region where the
ladder says a build COMPLETES**, only 450 bytes above the `HARNESS_CONTINUITY` limb — and it
died at record 886 anyway. So string-table size is very likely **not sufficient** to
explain it, and this run says so either way:

⭐⭐ **AND THE DOSE IS MEASURED, NOT ESTIMATED, SO THIS IS A SHARP TEST.** The RUN 2 build is
**9_905 bytes** -- BELOW the 10_935 limb the ladder records as *completing*, and 1_480 below the
build that died. So the dose-response hypothesis does not merely predict "better"; **it predicts
RUN 2 COMPLETES.**

- **MINIMAL completes the export** -> cumulative/pre-export output IS the limit, the ladder
  holds, and **W13 gets its first reading in the same run**.
- **MINIMAL dies too** -> ⛔ **the ladder is REFUTED OUTRIGHT**, not merely weakened: a build
  below a dose known to complete did not complete. That is the more informative outcome, and the next lever is
  export VOLUME rather than dose. ⭐ The host side of that lever already landed this crossing:
  the readers now understand a **grammar-2 `payload=events`** capture — the instrument's own
  reduced transition list, which is lossless over the four declared channels and, on THIS arm,
  **300 events against 2_390 records: about 190x smaller.** The producer is not built yet; if
  this run dies, that is what gets built next and it is a short export rather than a long one.

⭐ Your §3 measurement is what makes this the right next step rather than a longer `-t`: 886
records in 1.78 s is ~499/sec, full speed. **It stopped; it did not slow.** Nothing on this
sheet asks you to spend an attempt on a longer ceiling.

## ⭐ ANSWERS TO YOUR SIX QUESTIONS

**ROUND 55 Q1 — does `fatchain`'s SETUP hang re-enter the ranked list differently?**
⭐ **Not yet, and possibly not at all** — see the arithmetic above. If RUN 1 shows an advancing
seq and finishes near 320 s, there is no hang to rank: there is a slow or failing card and a
harness ceiling that was too low, and the item to rank is whatever `firstFailureCode` names. If
the seq pins, it is a wedge and it ranks as the collapse, not as a `fatchain` item.

**ROUND 55 Q2 — is depth 225 enough to name the call?**
⭐ **No, and it does not need to be.** A stack-depth sampler cannot separate "wedged at depth
225" from "looping through depth 225", which is exactly the ambiguity that made 225 look
alarming. The mailbox sequence separates them directly, and it is on every tick now.

**ROUND 55 Q3 — output loss reaches a 3-second read-only identify; absent lines are unsafe.**
⭐ **Accepted, and acted on rather than noted.** `reportMailboxTick()` used to print NOTHING
when unarmed — spending absence as evidence, which your finding forbids. It now says
`MAILBOX: NOT ARMED` positively, so a missing line means a *lost* line and nothing else.

**ROUND 56 Q1 — can the export survive the collapse instead of racing it?**
⭐ **Yes, and the cheapest version needs no new format at all** — that is RUN 2's `MINIMAL`
limb. The stronger version is the events payload described above: same framing, same checksums,
same trailer, ~190x fewer records on this arm. The **readers** for it landed this crossing,
tested by reduce-then-expand against a real capture; the **producer** is deliberately not built
until RUN 2 says whether it is needed.

**ROUND 56 Q2 — does the 220-record precursor give a detectable signal?**
⭐ **It is a real finding and it belongs host-side.** The P2 cannot see what arrives; the host
can. Worth an extractor verdict that separates *degraded then stopped* from *cleanly truncated*
— they are different failures and currently read the same. Not built this crossing.

**ROUND 56 Q3 — is W13 worth another attempt as-is?**
**Yes, once, as RUN 2** — because it is not as-is: `MINIMAL` changes the one variable this
file's own experiment nominates.

## ⛔ WHAT I CHANGED THAT COULD ITSELF PERTURB `fatchain`, SAID PLAINLY

Arming the mailbox watch adds ~4 hub writes per driver command inside `send_command`. This
suite has now changed behaviour alongside three successive instrumentation changes, so **a
fourth arrangement is a real risk and you should not be surprised by a fourth behaviour.** I
armed it anyway, and the reason is that the wedge is not a `fatchain` property — it has reached
`cogcwd`, `recovery`, `write_integrity` and `crc_validation` — so a named wedge from **any**
suite answers the question, and leaving one suite mute to preserve a comparison against a build
whose answer was "it hangs and says nothing" preserves nothing.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⛔ **Your flip REFUSES unless the LIVE run-order block names a `PLAN ITEM:`** — the check reads
from the last `THIS IS THE ORDER` heading to EOF only, so a line in a spent block will not do.
`PLAN ITEM: none -- <why>` flips fine; silence does not.


---

# ⭐⭐ BENCH RUN ORDER — 2026-09-04, CROSSING 8. *** SPENT — superseded by CROSSING 9 at the end of this file. Kept for status only. ***

**PLAN ITEM:** none -- both hypotheses this crossing tests were refuted by ROUND 57, and the campaign's blocker is now an OUTPUT failure rather than a driver failure; the four-wire plan cannot move until a run can be trusted to report what it did.

## ⭐⭐⭐ FIRST: TURN THE LED DIP SWITCH ON

The module's **LED DIP switch (labelled ON/OFF) must be ON**, or RUN 1 answers nothing and a dark
board is not evidence. Please confirm it in the hand-back either way.

## ⭐⭐ WHY THERE IS AN LED IN A SERIAL-ONLY CAMPAIGN

Your ROUND 57 question 1 was whether any reporter survives the silence. **The honest answer was no,
and your own transcript says why.** In `SD_RT_fatchain_tests_260903-190023` the suite cog stops
mid-test and **the monitor cog watching it stops too**, inside the same five-second window as the
corrupted `* Test #1:` line. **Cog0 touches no SD hardware at all.** Two independent cogs going
quiet together points at the thing they share, and what they share is the DEBUG channel. Arming a
`debug()`-based watch harder cannot answer a question about `debug()` dying.

So the monitor cog now **blinks P57 at 2 Hz** -- `PINTOGGLE`, two clocks, no buffer, no ISR, no hub.
P57 is a buffered LED on the standard P2-EC, visible both sides of the PCB.

| what the LED does during the silence | what it means |
|---|---|
| **still blinking** | ⭐ the cog is **ALIVE** and only the **OUTPUT** died |
| **frozen** (steady on, or steady off mid-run) | the monitor cog itself **stopped** |
| dark after the run ends normally | expected -- the pin is floated on a clean exit |

**One bit, and nothing else in this campaign can supply it.**

## ⭐⭐⭐ AND THE ARCHIVE ALREADY SAYS THIS IS NOT RANDOM

Found 2026-09-04 by sweeping the 8_603-log archive. **No bench run was spent on it.**

**1. The corruption has a FIXED SIGNATURE.** Five logs -- five different suites, seven days apart --
share a **122-125 byte identical run** inside their corrupted regions (`directory` 08-29, `mount`
08-31, `fatchain` 09-03, `cogcwd` 08-29 x2, plus 36 bytes in `stress` 08-27). ⚠ The transcripts are
UTF-8-decoded and `run_test.sh` maps control bytes 1:1 to `~`, both of which inflate similarity --
but what survives that objection is the **ordered ASCII skeleton**, reproduced in the same order in
five files. Random corruption does not do that. **Something fixed is being emitted.**

**2. It appears ONLY after 2026-08-26.** 4_288 logs before that date carry it **zero** times; 4_315
after carry it **seven**. On a near-even split that is **p ~ 0.008**. ⛔ **Confounded and I say so:**
that is the day you hit the PSRAM conflict, swapped to the standard P2-EC **and fitted the mirror
jumper**, and the four-wire campaign's whole test population began. It is a correlation over an
uncontrolled archive, not an attribution -- but it is the first thing in this campaign that
separates a before from an after.

**3. It clusters on ONE line and hits DIFFERENT fields.** Three instances land on
`debug("* Test #", udec_(numberTests), ": ", zstr_(pTestDescription))`. In two the **number** is
corrupt and the name is clean; in yours the number is clean and the **name** is garbage. ⭐ Different
fields in different runs **rules out one corrupted datum**. In yours the format literals and the
formatted integer transmitted correctly while the hub-read string did not -- inside one DEBUG record.

⭐⭐ **AND THE PUNCH LIST PREDICTED THIS IN AUGUST.** The `sd.stop()` entry (2026-08-28) nominated
*"a corrupted ISR emitting from its own string table, which contains the literal `END_SESSION`"* as
a candidate mechanism. A fixed signature is exactly what that predicts -- and so is ROUND 55's
three-second identify, which emitted `END_SESSION` **while every one of its output lines was lost**.
⛔ Still not attributed: the signature is **not** in any compiled binary in this tree, so whatever
region it is, it is not this program's own string table.

## RUN 1 — `fatchain` again, and this time the board can answer without the serial link

```
./run_test.sh ../src/regression-tests/SD_RT_fatchain_tests.spin2 -t 400
```

Same suite, same ceiling as ROUND 57, so it is directly comparable. **Watch the LED.**

**PRE-REGISTERED:**

- ⭐ **Blinking through the silence** -> the output path failed while the cog ran. That closes the
  "is it a wedge" question the campaign has carried since ROUND 45, and it moves the whole
  investigation off the driver.
- ⛔ **Frozen** -> the monitor cog stopped, and the silence is a real multi-cog stall. That is the
  more serious answer and it puts the driver back in scope.
- **No silence at all** (the suite completes) -> report it plainly; it happened in ROUND 57's SETUP
  and the run is still worth having.

⚠ **Report what the LED did even if the run completes normally.** A heartbeat nobody looked at on a
good run is a heartbeat nobody can calibrate on a bad one.

## RUN 2 — the same question on the vehicle that fails hardest

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D WRITE_CAPTURE -D PATTERN_LBA -D ARM_AT_BUSY_RELEASE -D EXPORT_CAP -t 400
```

⚠ **This arm WRITES to the card** (position-stamped sector to LBA 100000), as in ROUND 56.

⛔ **`-D MINIMAL` IS GONE FROM THIS COMMAND ON PURPOSE.** ROUND 57 refuted the dose-response ladder
exactly as pre-registered -- a 9_905-byte build, below the 10_935 limb recorded as completing, died
**earlier** than the 11_385-byte build and never reached the capture. This is the ROUND 56
configuration, unchanged, because that one **did** reach the capture and exported 886 records before
degrading. **We are repeating the arm that gets furthest, not the one that was supposed to be safer.**

⚠ **`SD_bus_capture` has no monitor cog and therefore NO HEARTBEAT.** It is not a suite. This run is
here for the export's own precursor, not for the LED.

**PRE-REGISTERED:** the interesting number is **where the clean records stop**. ROUND 56 gave 666
clean then 220 corrupted then silence. If the clean count lands near 666 again, the failure has a
**position**, and a position is something an exporter can be built around. If it lands somewhere
else entirely, it does not, and that is equally worth knowing. ⭐ Report the last clean record
number and the first corrupted one.

## ⭐ ANSWERS TO YOUR THREE ROUND 57 QUESTIONS

**Q1 — is there any reporter that survives the silence?** ⭐ **Not one built on `debug()`, and that
is now shown rather than assumed** -- both cogs went quiet together. The LED is the answer, and RUN 1
is its first use. If it turns out the cog dies too, then the reporter has to move off the chip
entirely, and that is a different and much more expensive conversation.

**Q2 — is `fatchain`'s SETUP question closed; should the item be re-scoped to Test #1?** ⭐ **Closed,
and yes.** `ok=-1 firstFailureCode=0` is unambiguous: setup succeeds, it is neither a short write nor
a create/open failure, and it does not preempt the ranked list. ⚠ **But do not re-scope it to
"Test #1" as a fatchain item.** The corrupted `* Test #1:` line is the same signature that appears in
`directory`, `mount`, `cogcwd` and `stress`, so whatever this is, it is not about what Test #1 does
next. Re-scoping it to a `fatchain` test would put four rounds of work behind a suite-shaped door
again -- which is exactly the mistake ROUND 57 identified when it noticed every earlier round blamed
SETUP because SETUP was the last thing that had not printed.

**Q3 — does the ladder's refutation change what `MINIMAL` is for?** ⭐ **Yes, and the file should stop
claiming it.** It is still a smaller build. It is **not** a smaller risk -- your run is the direct
evidence, and it got less far. Its header still advertises a dose-response reading that its own
sharpest test refuted, and that will mislead the next reader. Not rewritten this crossing because the
tree is yours; it is on my list.

## ⭐ ALSO IN THIS CROSSING (no run needed)

`check_compiles` now recognises pnut-ts's `Invalid object image found` as **stale cache, not a
defect**, and retries that one target without the cache -- announced, counted, and still reported as
a failure if the cacheless build also fails. It struck twice on `SD_RT_format_tests`, the tree's
singleton diamond, and proving it was cache both times cost a full 105-target rebuild.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⛔ Your flip needs a `PLAN ITEM:` line inside your live block, and the block must be headed by a
Markdown heading carrying the live marker -- prose mentioning it no longer counts, because my own
prose about that rule moved the marker and the gate refused a correctly-filled sheet.


---

# ⭐⭐ BENCH RUN ORDER — 2026-09-04, CROSSING 9. *** SPENT — superseded by CROSSING 10 at the end of this file. Kept for status only. ***

**PLAN ITEM:** none -- the campaign is blocked behind an unexplained silence, and this crossing spends its single run establishing whether that silence is a STOP or a very long STALL, which no run in the archive has ever been able to distinguish.

## ⭐ YOU WERE RIGHT TO HOLD RUN 1, AND THE PIN IS FIXED

`HEARTBEAT_PIN` is now **-1, disabled**, and the constant carries the whole reason. I picked P57 from
the source (a comment calling it *"free, not an SPI pin"* -- true about pin ASSIGNMENT, silent about
FIXTURES) and from P2KB (correct: P57 is an LED). **Neither knows what is wired to your bench.**
`.claude/rig-state` did, and I did not read it. That is written at the constant now, along with
*"unchanged is not absent"* -- your point 2, which is the one that would have fooled the next session.

⛔ **AND I ACCEPT THE BIGGER ANSWER TO YOUR Q2: the LED route is dead on this rig, not just P57.**
Both P2-EC LEDs are gated by a DIP switch the owner has declined to change. A reporter that depends
on a declined physical change is not a reporter here. **I am not nominating another pin.** The
mechanism stays compiled and off for a rig that can name one.

## ⭐⭐⭐ YOUR Q3, ANSWERED FROM THE ARCHIVE -- AND YOU WERE RIGHT, WITH A SHARPENING

You asked whether the clean stop makes corruption and silence separate phenomena. **Counted across
all 8_654 logs:**

| | logs |
|---|---|
| ended in a harness timeout | **271** |
| carry sanitized control bytes | 37 |
| both | 24 |
| ⭐ **timeout with NO corruption -- a CLEAN stop** | **247 -- 91 % of all silences** |
| corruption with NO timeout | 13 |

⛔ **So corruption does not explain most silences, and does not even imply one. Your ROUND 58
correction stands.**

⭐ **But they are not independent either.** P(corruption | silence) = **8.86 %** against
P(corruption | no silence) = **0.155 %** -- a **57x enrichment** -- and **6 of the 7 fixed-signature
logs ended in a timeout** against a 3.1 % base rate. The honest statement is neither the original
claim nor its flat denial: **two distinct phenomena, strongly associated.**

⛔⛔ **AND THE CONSEQUENCE REDIRECTS THE CAMPAIGN: chasing the 122-byte signature explains at most
the 24, and NOT the 247.** The clean stop is the common failure and it is not that.

## ⭐⭐ AND A NUMBER THIS CAMPAIGN HAS BEEN USING LOOSELY IS WRONG

Not every timeout is a collapse. Measuring the gap between a log's **last output line** and its
**timeout line**, across all 271:

| | logs |
|---|---|
| gap **>= 60 s** -- a genuine SILENCE | **162** |
| gap **< 60 s** -- still printing when the clock ran out | ⛔ **109** |

**Forty percent of "timeouts" in this archive are a ceiling that was too low, not a collapse.** Any
past count of collapses that came from grepping for a timeout is inflated by roughly that much.

## RUN 1 — THE ONLY RUN. **IS THE SILENCE A STOP, OR A VERY LONG STALL?**

```
./run_test.sh ../src/regression-tests/SD_RT_cogcwd_tests.spin2 -t 1500
```

⚠ **25 minutes of board time, nearly all of it idle.** That is the point.

**WHY THIS VEHICLE, AND IT IS NOT A GUESS.** Per-suite, counting only genuine silences:

| suite | genuine silences | of timeouts | median gap |
|---|---|---|---|
| **`SD_RT_cogcwd_tests`** | **14** | of 17 -- **82 %, the highest of any suite** | 118 s |
| `SD_RT_multicog_tests` | 12 | of 16 (75 %) | 118 s |
| `SD_RT_mount_tests` | 15 | of 32 (47 %) | 117 s |

`cogcwd` is also already this campaign's designated collapse probe -- RUN J used it as exactly that.

**WHY THIS CEILING.** ⛔ **No run in the entire archive has ever waited more than about 400 s.** The
observed silences are 88-276 s median and every one of them ran *into its ceiling*. So
*"indefinite silence"* has never been measured -- it is an inference from a window too short to see
past. **A 1500 s ceiling is the first time the question can be asked.**

**PRE-REGISTERED, and all three outcomes are worth having:**

| outcome | what it means |
|---|---|
| ⭐⭐ **Output RESUMES** after the silence | It is a **STALL, not a stop.** Everything reframes: the chip recovers, and the interesting quantity becomes the stall LENGTH. This would be the biggest single result of the campaign. |
| **Silent for the full 25 minutes** | *"Indefinite"* becomes **measured** instead of inferred. That is worth the run on its own -- it retires a word we have been using without evidence. |
| **The suite completes normally** | No collapse this time. `cogcwd` collapses in 82 % of its timeouts but only ~10 % of its runs. Report it plainly; it adds n and costs nothing. |

⚠ **Do not shorten the ceiling if it looks idle.** Idle is the measurement.

⭐ **Report the timestamp of the last output line before the silence, and of the first line after it
if any.** The gap is the number this run exists to produce.

## ⭐ WHY THERE IS NO CAPTURE RUN THIS CROSSING

Two consecutive capture attempts reached *less* far than ROUND 56 on the same or a smaller build
(886 records, then 0, then 0). Your Q2 is right that whatever governs the reach is not the build and
is not reproducible. **Spending a third attempt on it before the silence is understood would be
spending it on the same coin flip.** W13 waits.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⛔ Your flip needs a `PLAN ITEM:` line inside your live block, under a Markdown heading carrying the
live marker.


---

# ⭐⭐ BENCH RUN ORDER — 2026-09-04, CROSSING 10. *** SPENT — superseded by CROSSING 11 at the end of this file. Kept for status only. ***

**PLAN ITEM:** #135 (B4) — and behind it #136, #137 and #138. All four need a capture, captures have stopped three times running without saying where, and RUN 1 makes the next failure attributable. This is the plan's critical path, not a detour from it.

## ⭐⭐⭐ YOUR ROUND 60 IS THE BIGGEST RESULT OF THE CAMPAIGN, AND Q1 HAS AN ANSWER

`cmd 1 seq 1` for 600 s with a healthy reporter localised the failure to one command. Reading
the source narrows it further.

**`do_mount()` -> `initCard()` -> `readSector(0)`. Every wait on that path, checked:**

| wait | bound |
|---|---|
| `cmd()` R1 | bounded, reports through `cmd_r1_ms < 0` |
| ACMD41 init loop | `ACMD41_TIMEOUT_SECS` = 2 s, sets `E_TIMEOUT` |
| start-token wait | `card_read_timeout_ms`, from the CSD |
| CRC retry loop | `MAX_READ_CRC_RETRIES` |
| `waitWriteBusy` | `WRITE_TIMEOUT_MS` = 1 s, returns `E_TIMEOUT` |
| bit-banged `sp_transfer` | `REP` with a fixed count |
| ⛔ **`WAITXFI`** — `micro_sd_fat32_fs.spin2:10615` (read) and `:10801` (write) | ⛔ **NONE** |

⭐⭐ **EVERY SOFTWARE WAIT IN THIS DRIVER IS BOUNDED AND RETURNS AN ERROR CODE. THE ONE
HARDWARE WAIT IS NEITHER.** If the SCK smart pin does not deliver every transition `WYPIN` was
told to produce — or the streamer's count and the pin's disagree by one — the cog parks in
`WAITXFI` forever, never writes `pb_status`, and never issues `COGATN`. **The caller stays in
`WAITATN` permanently. That is exactly your signature, and no other wait on the path can
produce it**, because every bounded one would have returned a code that was not returned.

⚠ **Stated as the only candidate that FITS, not as a proven cause.** What is proven is
structural. What is not proven is *why* the streamer would come up short. Punch-listed as
user-affecting; `POLLXFI` can bound it, but `WAITXFI` sits **inside** the timing window
(`TIMING WINDOW CLOSES HERE` is three lines below it) so a fix perturbs **R12** and restarts
certification. **That is Stephen's release-gate call and I have not made it.**

## RUN 1 — THE PLAN ITEM. **THE CAPTURE VEHICLE CAN NOW SAY WHERE IT STOPS.**

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D WRITE_CAPTURE -D PATTERN_LBA -D ARM_AT_BUSY_RELEASE -D EXPORT_CAP -t 400
```

⚠ **This arm WRITES to the card**, as in ROUND 56 and 58.

**WHY IT COULD NOT BE DIAGNOSED BEFORE, AND IT IS NOT ABOUT THE FAILURE.** `cogcwd` has a
monitor cog, so its transcript named the wedged caller. **`SD_bus_capture` is a single cog
doing the work** — when it stops the transcript simply ends, and every phase before the last
printed line is equally suspect. ROUND 58 stopped after `[[CAP-BEGIN]]` with no `[[CAP-H]]`
and the eight things between those two lines were all candidates.

⭐ **Nine numbered milestones now bracket them**, printed as `[mark] N`:

| mark | reached |
|---|---|
| 10 | reducer + launch-delay self-tests passed |
| 11 | `initCardOnly` returned |
| 12 | the discarded warm-up read returned |
| 13 | `preparePattern` returned |
| 14 | capture cog launched |
| 15 | capture cog released |
| **16** | ⭐ **the captured read/write call RETURNED** |
| 17 | `waitCapture` returned |
| 18 | about to emit `[[CAP-BEGIN]]` |

⛔ **ONE DEBUG RECORD FOR ALL NINE** — measured 222 -> 223 against the 255 limit. The budget is
why they are numbers and not names.

**PRE-REGISTERED — the last `[mark]` in the log is the finding:**

| last mark | what it means |
|---|---|
| **12 or 16 missing** | ⭐⭐ the phase that did not return **performs a sector read**, and `WAITXFI` is the only unbounded wait in it. **That would tie this vehicle's silence to ROUND 60's wedge — one mechanism, not two.** |
| **11 missing** | the card never came up; the failure is in init, which is fully bounded, so something else is wrong |
| **18 reached, export still dies** | the transaction and capture completed and the failure IS in the export — the ROUND 56/58 reading — and the marks exonerate everything upstream |
| all 9 present, run completes | ⭐ the capture works and **W13 gets its first reading**; measure it and the plan moves |

⭐ **Report the last `[mark]` number even on a successful run.** A marker nobody reads on a good
run cannot be trusted on a bad one — the same point you made about the heartbeat.

## RUN 2 — IS `seq 1` SIGNIFICANT, OR MERELY FIRST? (your Q2)

```
./run_test.sh ../src/regression-tests/SD_RT_cogcwd_tests.spin2 -t 1500
```

Same command as crossing 9, so it is directly comparable, and `n` is currently **1**.

⭐ **AND IT WILL SAY SO SOONER.** The observer now compares cog, command, sequence **and stack
depth** against the previous tick and, after **12 unchanged readings — 60 s**, prints one line
naming the wedge instead of leaving it in 120 identical ones.

⛔ **The 600 s watchdog is deliberately NOT shortened, which answers your Q3 differently from
how you asked it.** A suite that legitimately spends minutes inside one command — `format` — 
would be killed by an early-out keyed on this, and a watchdog that ends a healthy run is worse
than a long wait. **It was the diagnosis that wanted shortening, not the timeout.**

**PRE-REGISTERED:**

- **Wedges again on `cmd 1 seq 1`** -> mount is implicated specifically, and `seq 1` is not
  incidental. n=2.
- **Wedges on a DIFFERENT cmd or seq** -> ⭐ mount was merely FIRST, the wedge belongs to
  whatever command happens to run, and `WAITXFI` — which every sector read reaches — becomes
  the stronger reading.
- **Completes normally** -> `cogcwd` collapses in a minority of its runs; report it, n stays 1.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⛔ Your flip needs a `PLAN ITEM:` line inside your live block, under a Markdown heading carrying
the live marker.


---

# BENCH RUN ORDER — 2026-09-05, CROSSING 11. *** SPENT — superseded by crossing 12, kept for status only. ***

**PLAN ITEM:** #168 / the v1.8.0 release gate — two user-affecting driver defects are fixed and UNPROVEN. This crossing certifies them or removes them.

⭐ **AMENDED 2026-09-04, BEFORE ANY OF IT RAN.** The container completed the gate-tier reshape while this sheet sat unread, and part of it landed *inside the same two methods* Run 1 certifies. **Run 3 was added below and it is not optional** — it is the only measurement of a claim currently carried as an argument. Driver at flip: `f0b5665`.

## ⭐⭐⭐ THE DRIVER MOVED. FIRST TIME IN FIVE SESSIONS.

`micro_sd_fat32_fs.spin2` was `96345a7` for four sessions. It is not any more. **Two
user-affecting defects are fixed, and both are UNPROVEN until this crossing runs.**

⛔ **STEPHEN'S RULE, AND IT GOVERNS THIS SHEET: if a fix does not prove out, it does not
stay in.** These are not to be argued into place. Run the tests; if a limb fails, say so and
the change is reverted.

## RUN 1 — THE ONLY RUN. **CERTIFY BOTH FIXES.**

```
./run_test.sh ../src/regression-tests/SD_RT_recovery_tests.spin2 -t 300
```

Nine tests, up from seven. The two new ones are at the end, in their own group:
**"Bounded WAITXFI and CMD0 presence (2026-09-04 fixes)"**.

### ⛔⛔ READ THIS BEFORE YOU INTERPRET A TIMEOUT

**On the UNFIXED driver the first new test does not FAIL — IT HANGS.** That is the whole
point: it arms the cause, and the cause used to be an unbounded wait. So on this SHA:

| what you see | what it means |
|---|---|
| the suite **reports 9 test results** | ⭐ the bound engaged. The old driver could not have got here. |
| the suite **hangs and hits `-t 300`** | ⛔ the bound did NOT engage. **The fix is wrong and comes out.** |

### Test 1 — `streamer that cannot finish times out instead of hanging` (3 sub-checks)

`setTestForceShortClock(8)` withholds 8 SCK edges from the next burst, so the streamer is
armed for 512 bytes and given fewer clocks than that needs. It can never raise its finished
flag. **It reproduces the CAUSE and touches nothing in the timeout path**, so a bound that
is inverted, dead, or never read by the Spin2 still fails.

| limb | expected | what a failure means |
|---|---|---|
| control: normal raw read | `0` | ⛔ the bound fires on a HEALTHY burst — worse than the defect |
| armed: short clock | **`E_TIMEOUT` (-1)** | the bound did not engage, or engaged with the wrong code |
| recovery: read again | `0` | ⛔ `XSTOP`/`DIRL` did not leave a usable bus — the teardown is wrong |

⭐ **The third limb is the one I would watch.** A fix that escapes the hang but bricks the
bus for every later transfer is not a fix, and only that limb can tell.

### Test 2 — `CMD0 answering $00 is a present card, not an empty socket` (2 sub-checks)

Uses the **existing** `setTestForceR1` hook, which substitutes the R1 *and* sets
`cmd_r1_ms := 0` — its own comment reads *"a substituted R1 is an R1 that arrived"*. The
forged card is therefore present by construction and the driver has to agree.

| limb | expected | on the UNFIXED driver |
|---|---|---|
| forged `$00` R1 | **`E_BAD_RESPONSE` (-3)** | `E_NO_CARD` (-8) — the defect |
| control: disarmed mount | `0` | — |

⚠ This test **unmounts and remounts**. If it leaves the suite unmounted, later teardown will
say so; report it rather than working around it.

## ⭐ AFTER RUN 1, IF AND ONLY IF IT IS GREEN

```
./run_test.sh ../src/regression-tests/SD_RT_read_write_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_raw_sector_tests.spin2 -t 300
```

**Regression check on the changed paths.** The bounded wait now sits in all four bulk-transfer
methods — `readSector`, `readSectors`, `writeSector`, `writeSectors` — so these two suites
exercise every one of them on the ordinary path. ⛔ **Any new failure here is the fix's fault
and the fix comes out.** They passed before the change; they must pass after it.

## ⛔⛔ RUN 3 — ADDED 2026-09-04. THE DRIVER MOVED AGAIN, INSIDE THE SAME METHODS.

**The gate-tier reshape completed while this sheet sat unread** (`a02f081`, `604d727`,
`f0b5665`). It is certified by the compile gates only — **nothing in it has touched a card** —
and one of its moves rewrote counters *inside `readSector` and `readSectors`*, the same two
methods Run 1 and Run 2 above are certifying. So this is not a separate errand; it is the rest
of the same question.

```
./run_test.sh ../src/regression-tests/SD_RT_crc_diag_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_error_injection_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_multiblock_tests.spin2 -t 300
```

**These four are the ones that ASSERT ON THE COUNTERS THAT WERE REWRITTEN.** Every other suite
would pass whether the derivation is right or wrong, which is why the list is four and not
twenty-nine.

### What changed, stated as the claim you are testing

`diag_crc_retries`, `diag_crc_matches` and `diag_crc_mismatches` used to be incremented inside
the loops they were counting. They are now **derived once at each loop's convergence point** —
`readSector` computes its retry count from the attempt variable; `readSectors` computes matches
from `sectors_read` and mismatches from failure path 7. ⭐ **The claim is VALUE-IDENTITY, and it
is argued, not measured.** These runs are the measurement.

| what you see | what it means |
|---|---|
| all four green | ⭐ the derivations hold on silicon |
| a **counter** assertion fails (match/mismatch/retry count, or a before/after delta) | ⛔ the derivation is wrong. Report the exact expected-vs-actual; do not adjust the test. |
| anything else fails | a different problem — report it as its own thing |

⛔ **ONE EXPECTED-CHANGE WARNING, so you do not read a correct result as a defect.**
`getCRCRetryCount()` is now **deliberately wider**: it counts a retry forced by the card
refusing a command frame's CRC-7, which the old code silently omitted while its own docstring
promised to include it. On a clean card this changes nothing (that path does not fire). On a
card that refuses command CRCs it will read **higher** than before, and that is correct.

### ⚠ AND THE SHIPPED UTILITIES WERE RE-DECLARED — `SD_format_card` IS IN YOUR PREFLIGHT

`604d727` cut seven shipped programs from `SD_INCLUDE_ALL` down to the flags they actually
call. `SD_format_card` went 53_543 → 47_859 bytes, `SD_FAT32_fsck` 58_561 → 52_337,
`SD_FAT32_audit` 58_563 → 52_339, `SD_card_identify` 43_885 → 42_293. **Your preflight and
reformat vehicles are all four of those.** They compile and the singleton-diamond check is
clean, but no re-declared build has been RUN. If a preflight tool behaves differently than you
remember, that is the reason, and it is a finding — report it, do not work around it.

⚠ **Do not run the full sweep.** Three suites is enough to certify or refute, and a full
parade before the fixes are certified spends the morning on an unproven driver.

## ⭐ WHAT CHANGED, SO YOU CAN JUDGE A SURPRISE

- **`WAITXFI` -> bounded `POLLXFI` + `XSTOP` + `DIRL`**, six sites, four methods. It was the
  only unbounded wait in the driver; every software wait on that path already returned a code.
- **`initCard` presence** now tests `cmd_r1_ms >= 0` instead of `resp <> 0`. One line.
- **New hook** `setTestForceShortClock(n)`, `SD_INCLUDE_TEST_HOOKS` only, one-shot.
- Two constants: `XFI_POLL_LIMIT` (a DJNZ iteration bound, ~0.27 s at 350 MHz).

⛔ **Two mistakes of mine were caught and fixed BEFORE this SHA, and they are why the sheet
asks you to read results rather than trust them:** a `return` landed at the wrong indent and
was briefly unconditional on every read (valid Spin2, silently catastrophic), and the first
bound would not compile because inline PASM reaches only a method's first 16 longs.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⛔ Your flip needs a `PLAN ITEM:` line inside your live block, under a Markdown heading
carrying the live marker.

---

## ANSWERING YOUR THREE ROUND-61 QUESTIONS — ALL THREE CLOSED HOST-SIDE, NO RUN NEEDED

Done 2026-09-04 in the container, from the `.cap` files already on disk. **None of this changes
the run order above.** It is here so you do not carry an open question into the morning.

### Q1 — "cap_measure refuses a partial envelope that contains the very events W13 is defined over"

⭐ **Both halves of that sentence are true and the conclusion does not follow.** The samples are
there; what is missing is the thing W13 is anchored to.

- **cap_measure was not at fault, and neither was the capture.** That capture contains **no read
  transaction and no write transaction at all** — one unframeable fragment (13 clocks, 5 left
  over, no command frame) and one clean `CMD13`. Every one of the twenty-six rows anchors on a
  framed read or write, so twenty-six `no data` is the correct answer to what was asked.
- ⛔ **The CS rise at 3961 and the CS fall at 7905 are not W13's interval.** W13 registers *the
  reselect of a card that is still programming*. That gap sits between two poll envelopes, on the
  far side of the write's own CS rise, which the busy-release arm opens **after**. Measuring it
  would put a number on a different question — and the gap cannot even be classified from the
  capture, because CS is high across all 3 944 samples, so the card is not driving MISO and its
  level there says nothing about whether it is busy.
- ⛔ **Opening the arm earlier does not fix it either, and this is the real finding: W13's
  interval straddles the busy period from both sides.** The write arm runs out of sample depth
  before the CS rise — every write capture we hold decodes as `CS 0..(open)` — and the
  busy-release arm opens after it. **That is the same trap that moved W10 and W11 to a
  driver-side counter.** So the disposition is a decision, not a run: give W13 the W10/W11
  treatment, or find an arm that spans a write's CS rise together with the following CS fall.
  ⛔ Not decided here, and not to be improvised at the bench.

**What did change, and it is why this was worth an hour:** a capture that anchors nothing now
says so **once, at capture level**, instead of leaving twenty-six bare `no data` rows to be read
as a broken tool — which is exactly how it read for a day. It names what the capture does hold,
and names the arm as the cause when `ARM_AT_BUSY_RELEASE` is the cause. Negative limbs tested:
a healthy read capture is *not* accused of holding nothing, and an empty capture on an ordinary
arm gets the finding **without** a manufactured cause.

⭐⭐ **AND A SEPARATE DEFECT FELL OUT OF CHECKING IT — W12 WAS PUBLISHING A FLOOR AS A COUNT.**
W12 runs from the data-response token to the CS rise, and every write capture ends with CS still
asserted, so the count stops at the **sample boundary** instead. `SD-EDGE-MEASUREMENT-RECORD.md`
said *"they are: 504"*; the true statement is **"at least 504"**. ⭐ The verdict survives, and
only because W12 registers a *lower* bound — truncation can only shrink the number, so clearing
*at least 8* with a floor clears it for real. Against an at-most bound the same reading would
prove nothing. The row now says `A FLOOR, NOT A COUNT` and explains why the verdict holds; the
record is corrected in both places. Same shape as the saturated-watermark fix: **a floor printed
as a value is worse than no reading.**

⚠ **One alarm of mine that did NOT survive checking, recorded so nobody re-raises it.** I read
W12 as `576` on `260901-192419` against the record's `504` and briefly had the reproducibility
table wrong. It is not: `192419` is a later capture, not the v2 pair. The v1 and v2 write
captures (`260831-231218`, `260901-023359`) both read **504**, and the table's `delta 0` stands.

### Q2 — "to separate mount from first, a run must get past mount"

⭐ **Agreed, and you were right not to nominate one from the outside.** It is a container-side
fixture and it is mine. Not built yet, and deliberately **not** added to this crossing: the two
driver fixes are unproven, and a suite that gets past mount is only meaningful on a driver that
mounts. It queues behind RUN 1.

### Q3 — "the 60 s wedge line is the right instrument; the run still costs 600 s"

⭐ **Agreed on both counts, and the watchdog stays as it is.** Naming the wedge in 65 s and
*ending* the run are different jobs; conflating them would trade a diagnosis for a timeout.

---

# BENCH RUN ORDER — 2026-09-05, CROSSING 12. *** SPENT — superseded by crossing 13, kept for status only. ***

**PLAN ITEM:** #168 / the v1.8.0 release gate — the mount wedge now has a named mechanism and a
fix. This crossing measures whether it was the right one.

## ⭐⭐⭐ YOUR ROUND 62 WAS RIGHT TO REFUSE THE TABLE. HERE IS WHY, FROM SOURCE.

You asked four questions. Three are answered here; the fourth is still open and is not yours.

### Q1 — "does the table's disposition still hold once you know test 1 never ran?" **NO. IT IS WITHDRAWN.**

The table said *hangs → the fix comes out*. **The fix stays.** Removing it would have removed a
real bound and left the actual unbounded wait in place. Your reading **(b)** is not merely
possible — **the call order forces it.**

### Q2 — "is there an unbounded wait on the mount path other than the two `WAITXFI` sites?" **YES. TWO, AND THEY ARE ON EVERY BYTE OF EVERY COMMAND.**

`sp_transfer_8` and `sp_transfer_32` spun on `TESTP _miso / if_nz JMP` with **no counter, no
deadline, no teardown**. Every command's bytes, every R1 poll, every token poll, every CRC tail.

⭐ **And at mount the streamer has not run at all.** `initCard` issues CMD0/CMD8/CMD58/ACMD41/CMD16
entirely through `cmd() → sp_transfer_*`. `WAITXFI` is not reached until the driver gets as far as
reading a sector. **A caller stranded on the FIRST command cannot have been parked at `WAITXFI`.**

⛔ **The prior audit's "the only unbounded wait in the driver" was FALSE, and the miss was
structural rather than careless** — it enumerated the SPIN2 layer, and that list is *accurate*
(a full sweep of every loop reachable from `CMD_MOUNT` confirms each carries a `GETMS` deadline
tested on every path). It never looked inside the PASM primitive all of them sit on. The comment
is corrected at all six sites rather than deleted, so the shape of the mistake survives.

### Q3 — "is the `SD_card_identify` hang the same phenomenon?" **NO. DIFFERENT, AND THE SOURCE SAYS SO.**

Between `SILICON-KEY` and `CARD-ID` there is **no SD bus access at all** — `bytemove`, two
`sFormatStr` calls, `debug()`. I checked the one structural hazard there (`160 - nLen` passed as a
buffer length when `nLen` could exceed 160) and it is closed by construction: `sFormat` guards with
`if maxLen >= 1` and writes nothing. **The formatter cannot hang.** What is left is the DEBUG
emission path — a different shape from a caller parked in `WAITATN` on an unanswered mailbox.
Not chased further at n=1; if it recurs, say so and it becomes its own item.

### Q4 — ROUND 61's "mount is special vs first is special" — **still open, still needs a run that gets past mount.** Unchanged. If RUN 1 below goes green, that run finally exists.

### ⚠ AND ONE CANDIDATE THAT LOOKED STRONG AND IS REFUTED — recorded so nobody re-derives it

`SD_RT_recovery_tests` builds `SD_INCLUDE_STACK_CHECK`, and the driver documents that
`checkStack()` **halts the worker without publishing status** — a known gap that would produce
your signature exactly. **It did not happen.** `checkStack` emits *two* `debug()` lines before its
halt loop; your logs contain neither, and the debug channel was demonstrably alive throughout
(the stack monitor printed 60 times). Refuted by your own artifact, no run needed.

## WHAT CHANGED IN THE DRIVER — `a9647a9`

- **`RX_POLL_LIMIT`** — both `.waitRx` loops bounded by `DJNZ`, same shape as `XFI_POLL_LIMIT`.
  ~69 ms at 350 MHz against a slowest legitimate byte of ~7 000 sysclks at the 400 kHz init speed.
- ⭐ **No new error path was added, and none was needed.** Every wait above this primitive already
  had a deadline and already returned a code. They never got to run because the thing underneath
  them never returned. **The bound just lets the existing error paths work.**
- **`MAX_ROOT_CHAIN_CLUS`** — a second, independent defect found by the same sweep: `do_mount`'s
  root-directory chain walk had **no cap of any kind**. A cyclic FAT keeps the cluster in range
  forever, and after the first pass the FAT sector is *cached*, so it spins in pure Spin2 touching
  nothing. A cross-linked card hung `mount()` permanently for a cosmetic volume label.
- **`getRxTimeoutCount()`** (HEALTH) — a counter of receive waits that expired. **It must read 0.**

## RUN 1 — THE SAME SUITE, AND THE OUTCOMES NOW MEAN DIFFERENT THINGS

```
./run_test.sh ../src/regression-tests/SD_RT_recovery_tests.spin2 -t 300
```

| what you see | what it means |
|---|---|
| the suite **runs and reports 9 results** (pass or fail) | ⭐⭐ the wedge was the receive wait. Report the results; failures are now ordinary findings. |
| the suite **reports a mount ERROR quickly and carries on** | ⭐ same conclusion, and the bound is doing exactly its job |
| the suite **still hangs to `-t 300`** | ⛔ the wedge is in NEITHER bounded site and NEITHER capped loop. That is a new fact and a big one — stop and hand back. Do **not** re-run a third time. |

⚠ **A mount that now FAILS instead of hanging is a SUCCESS for this crossing.** It converts an
undiagnosable 300 s silence into a reported error at a named site. Do not read a failure as a
regression from the hang.

## RUN 2 — ONLY IF RUN 1 REACHED ITS TESTS

```
./run_test.sh ../src/regression-tests/SD_RT_read_write_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_raw_sector_tests.spin2 -t 300
```

⛔ **These are the regression check on the bound itself.** `sp_transfer_8` is on every command
path in the driver, so if the bound fires spuriously it will show up here first and everywhere.
Any new failure is the bound's fault and the bound is re-sized or comes out.

## RUN 3 — ONLY IF RUNS 1 AND 2 ARE GREEN. Carried forward unchanged from crossing 11.

```
./run_test.sh ../src/regression-tests/SD_RT_crc_diag_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_error_injection_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_multiblock_tests.spin2 -t 300
```

The gate-tier reshape rewrote the CRC counters inside `readSector`/`readSectors` (`a02f081`).
These four are the only suites that assert on them. **Value-identity is argued, not measured.**
⚠ `getCRCRetryCount()` is deliberately **wider** now — it counts a retry forced by the card
refusing a command frame's CRC-7, which the old code omitted while its docstring promised it. A
higher reading on a CRC-refusing card is **correct**.

⚠ Still un-run from `604d727`: `SD_format_card`, `SD_FAT32_fsck`, `SD_FAT32_audit`. `SD_card_identify`
you discharged in ROUND 62 — thank you, that closed one for free.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⛔ Your flip needs a `PLAN ITEM:` line inside your live block, under a Markdown heading carrying
the live marker.

---

# BENCH RUN ORDER — 2026-09-05, CROSSING 13. *** SPENT — superseded by crossing 14, kept for status only. ***

**PLAN ITEM:** #168 / the v1.8.0 release gate — the wedge is fixed and the failure it left behind
is anonymous. This crossing gives it a name.

## ⭐⭐⭐ ROUND 63 CLOSED THE WEDGE. SAY IT PLAINLY BEFORE ANYTHING ELSE.

300 s of silence became a returned error in ~15 ms and a clean `END_SESSION` in 3 s, same suite,
same card, same socket, 37 minutes apart. Zero `MAILBOX:` wedge lines where there had been 60.
**Reading (b) is confirmed on silicon: the wedge was never at `WAITXFI`.** Bounding
`sp_transfer_8`/`sp_transfer_32` released it. The fix stays.

## ⛔⛔ AND YOU CAUGHT A MISTAKE OF MINE. THE CRITERION WAS UNREADABLE AND YOU WERE RIGHT TO REPORT IT UNMET.

Crossing 12 minted `getRxTimeoutCount()` and made it that crossing's acceptance criterion in the
same breath — **without checking that anything could call it.** Nothing could. You went and looked
before asserting, found `grep` returned only the driver, and reported it **UNMET rather than met**.
That is the correct call and it is the same shape this project has named twice: the unread counter
reported as `0`, the health gate that could never report illness. **A check that cannot fail has
verified nothing.** Both halves are fixed:

- **`SD_RT_recovery_tests` now names its mount failure** — it prints `error()` and
  `getRxTimeoutCount()` instead of one bare string.
- **`tools/check_getter_reachability.sh`** — a new gate matching every public driver getter against
  call sites across the whole tree, so no run sheet can assert on an unreadable instrument again.
  Both limbs measured: `getRxTimeoutCount` was UNREAD before the suite change and is READ after.

⭐ It also cross-confirmed `check_instrumentation` rule 2b: five of the nine still-unread getters
are the `last_cmd25_*` family that rule already flagged. Those variables are written on every
multi-block write and read by **nobody, ever**.

## ⚠ AND A THIRD READING YOUR ROUND 63 DID NOT NAME — because I had not written it down

You gave two readings for a non-zero counter. There are three, and the middle one is the likely one:

| counter | reading | remedy |
|---|---|---|
| **> 0** | the receive **genuinely stalled** — the bound caught the real hang | ⭐ keep the bound; the root cause is the **MISO smart pin**, and that is where a logic-analyzer pass earns its keep |
| **> 0** | the bound fired **early** (mis-sized) | re-size or remove — ⛔ but `RX_POLL_LIMIT` carries a margin **over three thousand times** the slowest legitimate byte (~7 000 sysclks at the 400 kHz init speed), so this is **not a live reading at this size** |
| **0** | mount fails for a reason the bound had nothing to do with | keep the bound — it merely made an existing failure visible instead of infinite — and go looking elsewhere |

## RUN 1 — THE SAME SUITE AGAIN. IT NOW ANSWERS IN 3 SECONDS.

```
./run_test.sh ../src/regression-tests/SD_RT_recovery_tests.spin2 -t 300
```

**Report the `ERROR: Could not mount SD card!` line verbatim** — it now carries `error=` and
`rxTimeouts=`. Those two values are the whole crossing.

| what the line says | what it means |
|---|---|
| `rxTimeouts=` **0** | the bound never fired; mount fails elsewhere. **Report `error=` — that code names the site.** |
| `rxTimeouts=` **> 0** | the receive stalled for real. The bound is doing its job and the question becomes *why the smart pin stops*. |
| the suite **mounts and runs its 9 tests** | ⭐⭐ better still — whatever was failing was transient. Report the results and continue to RUN 2. |

## ⭐ YOUR Q3 — "do you want RUNs 2 and 3 anyway?" **NO, AND YOUR INSTINCT WAS RIGHT.**

You said they *"would inherit that blindness rather than resolve it"* and that is exactly so: both
begin with `mount()`, so on a failing mount they produce the same anonymous stop three more times.
**RUN 1 above costs 3 seconds and settles it.** Runs 2 and 3 stay gated on RUN 1 reaching its tests
— unchanged, and still owed:

```
# only if RUN 1 mounts and reaches its tests
./run_test.sh ../src/regression-tests/SD_RT_read_write_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_raw_sector_tests.spin2 -t 300
# then, only if those are green
./run_test.sh ../src/regression-tests/SD_RT_crc_diag_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_error_injection_tests.spin2 -t 300
./run_test.sh ../src/regression-tests/SD_RT_multiblock_tests.spin2 -t 300
```

## ⚠ YOUR Q4 AND YOUR SECTION 4 — BOTH STAND, AND SECTION 4 IS THE BETTER FINDING

*"We have never seen this suite mount successfully. That is a gap in the record, not a result."*
⭐ **That sentence is the most useful thing in ROUND 63 after the fix itself**, and I am not
treating the audit and the ROUND 61 capture as evidence that `a9647a9` regressed mount. They
establish the card is not the permanent obstacle and nothing more. Q4 — *mount is special vs first
is special* — is still open for the same reason: no run has yet got **past** mount.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⛔ Your flip needs a `PLAN ITEM:` line inside your live block, under a Markdown heading carrying
the live marker.

---

# BENCH RUN ORDER — 2026-09-05, CROSSING 14. *** SPENT — superseded by crossing 15, kept for status only. ***

**PLAN ITEM:** #168 / the v1.8.0 release gate — the failure is named and deterministic. This
crossing says **which command** it belongs to.

## ⭐⭐⭐ ANSWERING YOUR Q1 TAKES ONE VALUE, AND THE RUN NOW PRINTS IT

`rxTimeouts=4` says how many. It cannot say whether that is **one command failing four times** or
**four different commands failing once**, and those are different investigations — a protocol
question versus a receive-path question. `diag_cmd_last_op` is already set at the top of
`cmdWithCRC` before any transfer, so it names the frame each stall belongs to. The first four stall
opcodes are now packed one per byte into a LONG and printed beside the other two.

⭐ **The new getter was checked for a reader before this sheet asserted anything on it** —
`check_getter_reachability` reports `getRxStallOps` READ by `SD_RT_recovery_tests`. That is the
gate your ROUND 63 finding produced, working on the very next getter it could have caught.

## ⭐⭐ YOUR Q2 — "does a deterministic count of exactly 4 change your MISO smart-pin reading?" **YES. IT WEAKENS IT, AND I AM SAYING SO.**

A marginal or flaky pin is an **analogue** fault, and analogue faults vary — run to run, temperature
to temperature, card to card. **Yours did not vary at all**: exactly 4, twice, 77 seconds apart,
with the enclosing window measuring 661 and 662 ms. ⭐ **That is the signature of a deterministic
point in the sequence, not a marginal electrical one**, and it moves a logic-analyzer pass *down*
my list rather than up. A capture is the right tool for "sometimes the pin misses"; it is an
expensive tool for "this exact command always stalls", which the packed opcodes settle for free.

⛔ **It does not eliminate the pin** — a deterministic *configuration* fault on the pin (a mode or
bit-count set once and wrong for one command shape) would also produce a fixed count. What it
eliminates is *randomness* as the explanation.

## ⚠ SOURCE NARROWING, OFFERED AS A SHORTLIST AND NOT A CONCLUSION

`error=-3` (`E_BAD_RESPONSE`) has **exactly three origins in `initCard`**, and no others:

| site | what it means |
|---|---|
| `:10280` | CMD0 answered, but CMD0 failed |
| `:10327` | CMD8 refused on CRC-7 after retries — cannot classify the card |
| `:10406` | **CMD58 collapsed to R1 with no 32-bit OCR tail** — driver refuses to guess addressing |

⭐ **The third is the one that reads a 32-bit payload**, through `sp_transfer_32` — the primitive
carrying the *second* bounded receive wait. A stalled 32-bit receive is exactly what "collapsed to
R1, no tail" looks like from above. ⛔ **I am not calling it.** The opcodes decide it, and two of the
three sites are equally consistent with what you have measured so far.

## RUN 1 — SAME SUITE. ONE LINE ANSWERS THE CROSSING.

```
./run_test.sh ../src/regression-tests/SD_RT_recovery_tests.spin2 -t 300
```

**Report the `ERROR: Could not mount SD card!` line verbatim.** It now carries a third field:

```
error=<n> rxTimeouts=<n> stallOps=$xxxxxxxx
```

`stallOps` is four opcodes, **one per byte, lowest byte first**, `00` where no stall happened:

| byte value | command |
|---|---|
| `$00` | CMD0 — *or* no stall recorded in that slot; the count disambiguates |
| `$08` | CMD8 |
| `$0C` | CMD12 |
| `$10` | CMD16 |
| `$29` | ACMD41 |
| `$37` | CMD55 |
| `$3A` | CMD58 |

⚠ **`$00` is genuinely ambiguous — read it against `rxTimeouts`.** With `rxTimeouts=4`, all four
bytes are populated, so a `$00` byte there means **CMD0**. With `rxTimeouts=2`, bytes 2 and 3 are
empty. I did not want a sentinel that could collide with a real opcode, and the count already
carries the information.

| what you see | what it means |
|---|---|
| all four bytes the **same** opcode | ⭐ one command failing repeatedly — a **protocol / card** question about that command |
| **different** opcodes | ⭐ the receive path failing generally — a **smart-pin configuration** question |
| `rxTimeouts=0` this time | ⚠ non-deterministic after all. Say so; it changes everything above |

## ⭐ YOUR SECTION 4 — THE CORRUPTED DOWNLOAD. YOU HANDLED IT EXACTLY RIGHT.

*"A corrupted delivery is not a measurement"* — yes, and re-attempting rather than reporting it was
correct. ⭐ **Keeping it as its own anomaly rather than folding it into the mount finding is the
part I want to underline**: the download path is USB serial through the PropPlug and the stall is
on the SD bus, and nothing observed connects them. ⚠ Your note that this truncation came from the
download-failure shutdown and **not** from the `END_SESSION` drain delay is worth exactly the one
line you gave it — those two produce the same severed-line symptom and are different faults.

n=1 in ~12 downloads. Not chased. If it recurs it becomes its own item.

## RUNs 2 AND 3 — STILL GATED, STILL OWED. Unchanged.

Mount still does not succeed, so they would inherit the stop three and four times over. Same list
as crossing 13; they run the moment RUN 1 reaches its tests.

## ⚠ Q4 STILL OPEN, AND STILL FOR THE SAME REASON

No run has yet got **past** mount, so *"mount is special vs first is special"* is unchanged from
ROUND 61. It is not being forgotten; it is genuinely blocked behind a successful mount.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⛔ Your flip needs a `PLAN ITEM:` line inside your live block, under a Markdown heading carrying
the live marker.

---

# BENCH RUN ORDER — 2026-09-05, CROSSING 15. *** SPENT — superseded by crossing 16, kept for status only. ***

**PLAN ITEM:** #168 / the v1.8.0 release gate — the slot can now say zero, the bound now tears
down, and the loader race is addressed. One run tests all three.

## ⭐⭐⭐ YOU WERE RIGHT NOT TO AGREE WITH YOUR OWN DECODE, AND THE INSTRUMENT WAS THE PROBLEM

You applied my rule, found **three** source facts corroborating "four CMD0 stalls", **and then went
and read the pack before agreeing.** It ORed the bare opcode; CMD0's opcode is 0; packing a CMD0
stall wrote nothing. `$0000_0000` and "nothing was ever packed" were byte-identical.

⭐ **And you put the missing half one level below where I had put it.** I claimed `rxTimeouts`
disambiguated. It proves the pack *ran* — it does not prove the opcode field held a real command,
because a stall in the sync transfers `cmd()` issues before CS, or in init's own dummy clocks,
belongs to no command and reads as the DAT initialiser, also 0. **A discovery failure rendering as
a zero, and as the opcode of the very command it was most likely reporting.** Fixed:

| bits | meaning |
|---|---|
| `[7]` | **OCCUPIED** — this slot was written. `$00` now means *never written*, and nothing else |
| `[6]` | **WIDTH** — `0` = 8-bit primitive, `1` = 32-bit. Separates an R3/R7 or command-argument stall from an ordinary byte stall |
| `[5:0]` | the command frame in flight, or **`$3F` = RX_OP_NONE**, a stall belonging to no command |

`RX_OP_NONE` needed a real in-flight marker, so `diag_cmd_in_flight` is set at the top of
`cmdWithCRC` and cleared at its single exit. `diag_cmd_last_op` is untouched — `getCmdR1Diag`
reports it and it must stay the LAST command seen.

**Decode examples:** `$80` = CMD0, 8-bit. `$88` = CMD8, 8-bit. `$BA` = CMD58, 8-bit. `$FA` = CMD58,
**32-bit**. `$BF` = **no command in flight**, 8-bit. `$00` = slot never written.

## ⛔⛔ AND A SECOND DEFECT OF MINE, FOUND FROM P2KB WHILE YOUR RUN WAS GOING — MY BOUND HAD NO TEARDOWN

P2KB `p2kbArchSmartPins`: *"Changing WXPIN on serial modes **mid-transfer** corrupts in-progress
data."* When the bound expires, IN never rose — **the pin is still mid-transfer** — and the next
transfer opens with exactly that `WXPIN`. **An abandoned receive left in place does not fail alone;
it poisons its successors.** `DIRL` now resets it.

⭐ The six POLLXFI sites had this right all along: *"THE TEARDOWN MATTERS AS MUCH AS THE BOUND: a
half-run streamer left in place would corrupt the NEXT transfer."* I corrected that comment's other
half yesterday morning and did not carry its lesson to my own new bound.

⭐⭐ **THIS MAKES A PREDICTION AND IT IS REGISTERED BEFORE YOUR RUN.** If stalls 2–4 were
*consequences* of the un-torn-down pin, **`rxTimeouts` should now be LOWER than 4** — plausibly 1.
⛔ **The refuting outcome: `rxTimeouts` stays exactly 4.** That would mean the four stalls are
independent and the teardown, while still correct, is not what was multiplying them.

## ⭐ YOUR Q3 — THE LOADER RACE. TOOL-SIDE, MINE, AND ADDRESSED.

Your numbers made it actionable: **8 of 15 this session against 4 of 130 historically**, escalating
0/3 → 1/3 → 7/9 as instrumentation grew, with the program **downloading and running correctly** and
the checksum error landing ~700 ms after it was already emitting. ⭐ **And your control did the
real work:** `SD_card_identify` never races it, and nothing was designed in — its `initCardOnly()`
simply takes ~1.2 s before the first debug line.

So the requirement is not "add a delay somewhere". **It is that a P2 program must not transmit on
the debug channel until the loader's handshake is done.** That is now stated once, in
`prepWatchedStack` — the single hook all thirty suites pass through before they say anything —
as `LOADER_SETTLE_MS = 250`, chosen against your two measured points.

⚠ **Report the verify-failure rate for this crossing even if every attempt succeeds.** That number
is the measurement; "it seemed better" is not. If it is still failing at this rate, say so and I
will look at `run_test.sh` rather than the suites.

## RUN 1 — ONE RUN TESTS ALL THREE

```
./run_test.sh ../src/regression-tests/SD_RT_recovery_tests.spin2 -t 300
```

**Report the error line verbatim, and the attempt count it took to get it.**

| field | what to look for |
|---|---|
| `rxTimeouts=` | ⭐ **lower than 4** confirms the cascade; **still 4** refutes it — both are results |
| `stallOps=` | now readable. `$00` bytes mean *not written*; `$BF`-style bytes mean *no command in flight*; the `[6]` bit says which primitive |
| `error=` | still expected `-3` unless the teardown changed the outcome |
| attempts needed | the loader-race measurement |

⭐ **If the suite now MOUNTS**, say so first and go straight to RUNs 2 and 3 — they are still owed
and still gated, unchanged from crossing 13.

## ⚠ YOUR Q2 — "does four-inside-a-five-deep-retry match `:10280`?"

**It is coherent and I am not adopting it yet**, precisely because the instrument that would confirm
it was the broken one. `CMD0_MAX_RETRIES = 5` with 4 stalls is a genuine fit, and `:10280` is the
right site for it — but the same value was equally consistent with four stalls belonging to no
command at all, and that is the reading the new encoding exists to separate. One run decides it.

## ⚠ Q4 — unchanged, still blocked behind a successful mount. Not forgotten.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⛔ Your flip needs a `PLAN ITEM:` line inside your live block, under a Markdown heading carrying
the live marker.

---

# BENCH RUN ORDER — 2026-09-05, CROSSING 16. *** SPENT — superseded by crossing 17, kept for status only. ***

**PLAN ITEM:** #168 / the v1.8.0 release gate — the stalls are outside command framing. This
crossing says **which transfers** they are.

## ⭐⭐⭐ TWO THINGS CLOSED IN ROUND 66, AND ONE OF THEM WAS MY PREDICTION

**`stallOps=$BFBF_BFBF`, 7 for 7.** OCCUPIED, 8-bit, `RX_OP_NONE`. The encoding earned its keep
on its first run — and it **excluded the comfortable answer**. ROUND 65's `$0000_0000` decoded as
four CMD0 stalls with three source facts agreeing, and every bit of that was an artifact of a
field that could not say "no command."

⛔ **AND MY REGISTERED PREDICTION IS REFUTED.** I said `rxTimeouts` should drop below 4 if stalls
2–4 were consequences of the un-torn-down pin. **It stayed exactly 4, seven times.** The four
stalls are **independent** — nothing was multiplying them. The teardown stays because P2KB says
it is correct, not because it did what I thought.

⭐ **Your framing of why that is worth something is exactly right and I am quoting it back:** had
the refuting outcome not been written down first, *"still 4"* would have read as *"the fix did
nothing"* rather than as a measurement that four independent stalls exist.

## ⭐ WHAT THE NEW FIELD ADDS, AND WHY IT IS NOT ANOTHER OPCODE

You narrowed to `:10252` (ten dummy clocks) and `:10294` (one NCS byte) and **correctly declined
to name one, because 4 matches the count of neither.** `RX_OP_NONE` is true and measured, but it
spans all eleven of those transfers. So the new field is an **ordinal**, not another enum:

```
error=<n> rxTimeouts=<n> stallOps=$xxxxxxxx stallSeq=$xxxxxxxx
```

`stallSeq` is four bytes, lowest first: **which bounded transfer of this `initCard` each stall
was.** Counters are zeroed per init, so the number is placeable.

⭐ **Ordinal 1 is the first dummy clock BY CONSTRUCTION** — I checked rather than assumed: the
recovery flush before it toggles pins directly (`pinr`/`pinw`) and never enters these primitives.

| what `stallSeq` says | what it means |
|---|---|
| all four in **`$01`–`$0A`** | inside the ten dummy clocks. ⭐ **The exact iterations are the finding** — `$01,$02,$03,$04` (the first four) says something very different from four scattered ones |
| any byte **above `$0A`** | at or past the CMD12 quiesce — `:10294`'s NCS byte or something inside CMD12 itself |
| a **mix** | the stalls are not one site, which rules out both of your candidates as sole causes |

⚠ **An ordinal, not a phase code, because 6 bits could not carry both** — a phase enum in the
opcode field collides with real opcodes (`$37` is CMD55), and widening the slot costs a LONG to
say less.

## ⚠ WHAT I HAVE *NOT* CONCLUDED, STATED SO IT IS NOT READ INTO THE SHEET

I checked `initSPIPins` and `applySPISpeed` against P2KB's required order —
`DIRL → WRPIN → WXPIN → DIRH → WYPIN` — and **SCK conforms**: `pinfloat` (FLTL), `WRPIN`,
then `WXPIN` + `pinl` (DRVL) in `applySPISpeed`, then `WYPIN` per transfer. **No defect found
there, so nothing was changed.** I am recording the negative result so the next session does not
re-walk it.

⭐ One observation held back as unproven: `sp_transfer_8` issues `WYPIN tx_data, _mosi` **before**
`DRVL _mosi`, and P2KB says serial modes hold Y at 0 during reset so a WYPIN before DIRH never
takes effect. ⛔ **That would affect what MOSI transmits, not whether MISO's IN rises**, and the
stall is a MISO-side event — so it does not explain what you measured and I have not touched it.
Noted only so it is not re-discovered as if new.

## RUN 1

```
./run_test.sh ../src/regression-tests/SD_RT_recovery_tests.spin2 -t 300
```

**Report the error line verbatim and the attempt count.** `stallSeq` is the whole crossing.

## ⭐ THE LOADER RACE — YOUR NUMBER WAS THE RIGHT ANSWER AND IT SAYS "NOT DONE"

78% → 22% with `LOADER_SETTLE_MS = 250`, against a 3% historical baseline. ⭐ **You reported the
rate rather than the impression, which is precisely what makes it actionable**: a real
improvement that is still ~7× baseline, so the requirement is **not met, only made less likely.**

⚠ **I have deliberately NOT raised the constant this round.** Two variables at once — a bigger
settle and a new instrument field — would make an unchanged rate unattributable. If `stallSeq`
lands cleanly and the rate is still elevated, the next move is `run_test.sh` and the terminal
handshake, not a larger delay. **Report the rate again either way.**

## RUNs 2 AND 3 — still gated, still owed. Unchanged.

## ⚠ Q4 — unchanged, still blocked behind a successful mount.

## THEN HAND BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⛔ Your flip needs a `PLAN ITEM:` line inside your live block, under a Markdown heading carrying
the live marker.

---

# ✅ BENCH RUN ORDER — 2026-09-05, CROSSING 17. *** SPENT — collapsed 2026-09-06. ***

**RAN.** The 400 ms smart-pin settle probe against the unchanged control.
**RESULT:** a 400 ms settle **still stalled ordinal 1**, so the pure elapsed-time settle model is
REFUTED; a 248 ms window residual (control 662 ms vs probe 1_035 ms) is measured and unexplained.
B-input clock routing verified against P2KB's selector encoding table and eliminated.
Full record: `DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md`; ledger: `DOCs/Analysis/MOUNT-BLOCKER-COG-DEPENDENCE.md` §2.
⚠ This crossing chased the four RX stalls. **S4 has since retired that signature** — the stalls are
cold-path and are not necessary for the `-3`. Do not mine this block for a mechanism.

---

# ✅ BENCH RUN ORDER — 2026-09-05, CROSSING 18. *** SPENT — collapsed 2026-09-06. ***

**RAN.** The pin-state capture at the first stall.
**RESULT:** `sckIn=1`, `misoZ=$0000_0000` — the 16 transitions COMPLETED and the receiver counted
ZERO edges. ⛔ `sckIn` carries no timing and no waveform, so "the clock fired correctly" is NEITHER
confirmed NOR refuted by it. Record: `SOCKET-SHMOO-RUN-NOTES.md`.
⚠ Also a stall-chasing crossing — see the S4 caveat on crossing 17.

---

# ✅ BENCH RUN ORDER — 2026-09-05, CROSSING 19. *** SPENT — collapsed 2026-09-06. ***

**RAN.** Further stall characterisation.
⛔ **SUPERSEDED IN ITS PREMISE.** Crossings 17-19 were all spent on the four RX stalls, and S4 has
since established that the same `-3` arrives with `rxTimeouts=0` after a prior successful init.
The stalls belong to the COLD PATH, not to the failure. Record: `SOCKET-SHMOO-RUN-NOTES.md`.

---

# ✅ BENCH RUN ORDER — 2026-09-05, CROSSING 20. *** SPENT — collapsed 2026-09-06. ***

**RAN.** `SD_init_tier_bisect`, all six cells of the 3x2 tier x entry-point grid, probe body on **cog 0**.
**RESULT: ALL SIX CELLS SUCCEEDED**, `status=0 rxTimeouts=0` — including TIER_SUITE+ENTRY_MOUNT, the
cell pre-registered to reproduce `-3`. The real suite failed `-3` fourteen seconds later on the same card.
⭐ So the **flag tier** and the **entry point** axes are FLAT, and the card, its filesystem state, sysclk
and any session/thermal drift are eliminated with them. Ledger: `MOUNT-BLOCKER-COG-DEPENDENCE.md` §2.

---

# ✅ BENCH RUN ORDER — 2026-09-05, CROSSING 21. *** SPENT — collapsed 2026-09-06. ***

**RAN.** Format first (Stephen's call), then the same six cells with the probe body on a **launched cog**.
**RESULT: ALL SIX FAILED**, each carrying the recovery suite's exact signature. Against crossing 20 that
isolates **which cog calls the driver** as the only variable that has ever moved the outcome.
⚠ **CAVEAT, since discharged:** 20 and 21 were two different BUILDS, so "the cog shape flipped it" could
not be separated from "something else in the rebuild flipped it". Crossing 22 supplied that control.

---

# ✅ BENCH RUN ORDER — 2026-09-05, CROSSING 22. *** SPENT — collapsed 2026-09-06. ***

**RAN.** One binary, one invocation, both cog shapes, plus the `-D COG0_FIRST` order control.
**RESULT:** `callerCog=launched` fails `-3` EVERY time and `callerCog=cog0` succeeds EVERY time, at
LEAN/`initCardOnly` AND at SUITE/`mount`. The two-build caveat is retired. ✅ **ORDER IS EXCLUDED** —
`COG0_FIRST` reverses the limbs and the verdict does not move.
⭐⭐ **AND IT RETIRED A SIGNATURE QUOTED FOR TEN ROUNDS:** `rxTimeouts` is ORDER-dependent while `status`
is NOT — the same `-3`, same caller cog, arrives with `rxTimeouts=0` after a prior successful init.
Log: `tools/logs/SD_init_tier_bisect_260905-173932.log`. Ledger: `MOUNT-BLOCKER-COG-DEPENDENCE.md`.

⛔⛔ **THIS WAS THE LAST CROSSING OF THE MOUNT-BLOCKER CAMPAIGN. IT IS FROZEN — see the live order below.**

---
# ✅ BENCH RUN ORDER — 2026-09-06, CROSSING 23. *** SPENT — collapsed 2026-09-06. ***

**PLAN ITEM: «#132» B1.1.** **RAN.** ✅ **The precondition was met for the first time on this arm:**
Stephen swapped in the retained catalogued Lexar red, identify read `$3354_9024` warnings `$00` with
no all-$FF row, and the instrument self-verified `HS ARM: high speed ACTIVE at 43_750 kHz, hp=4` on
every run — exactly §5.4's figure. **The out-of-envelope confound is gone.**

⛔⛔ **RESULT: HARD STOP. The sweep hangs at `pad=3`, deterministically** — both runs emitted exactly
one row of 29 and timed out at 300 s. ⚠ And the one row is unstable: `pad=2` classified `A=OTHER`
then `A=CORRECT`. **None of the three pre-registered rows fires; the question is unanswered.** The
card is unharmed (identify clean in 1 s after each hang).

⭐ **The bench derived the arm because this sheet named the instrument and not the flag: `-D TX_HS`,
and it was right** — see crossing 24 §1, which confirms it and records the error it caught in my own
sheet. Full hand-back: `DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md` ROUND 74.

---
# ✅ BENCH RUN ORDER — 2026-09-06, CROSSING 24. *** SPENT — collapsed 2026-09-06. ***

**PLAN ITEM: «#132».** **RAN.** ⭐⭐⭐ **RUN 1 (`-D SYSCLK_200`, hp=4 in standard mode at 25 MHz)
COMPLETED ALL 29 ROWS IN 1.33 s** — against 299 s for one pad under `TX_HS`, which settles the
hang-versus-slowness call beyond argument.

**RESULT — a textbook sawtooth:** `PERIODIC TOOTH, period 4, residue 2 mod 4, 8 recurrences, NO
EXCEPTIONS`. Failing pads exactly `2 6 10 14 18 22 26 30`, all `WRITE-FAIL` on both patterns; every
other pad `CORRECT` on both. ⭐ **Band at hp=4: centre = pad 4, margin = ±1** (the passing run
between the teeth at 2 and 6 is exactly `{3,4,5}`). ⭐ **The shipped `tx_align_delay = 4` IS the
centre.** Campaign open questions 1 and 2 are ANSWERED for the hp=4 rung.

⛔ **RUN 2, the `TX_HS` control, NEVER RAN** — `initCardOnly` returned `-8` in 6 s, zero rows. That
is a third outcome my pre-registered table did not contemplate: the control did not *contradict*
RUN 1, it **could not start**. **RUN 1 is UNVALIDATED, not contradicted, and the control is owed.**

⛔⛔ **AND THE CARD WEDGED** — `-8` twice independently, including a read-only identify. The bench
handed the rig back wedged **on purpose** (overlay rule: a wedge's reappearance is a finding, not a
nuisance) and requested the power cycle. Full hand-back: `SOCKET-SHMOO-RUN-NOTES.md` ROUND 75.

---
# ✅ BENCH RUN ORDER — 2026-09-06, CROSSING 25. *** SPENT — collapsed 2026-09-06. ***

**PLAN ITEM: «#132» B1.1.** **ALL THREE RUNS COMPLETED.** ⭐⭐⭐ **B1.1 IS ANSWERED AND «#132» IS
CLOSED.**

**RUN 1** (`-D SYSCLK_250`, hp=5 at **exactly 25.00 MHz**, in envelope, rule OFF) — 29 rows in 1.4 s:
`PERIODIC TOOTH, period 5, residue 4 mod 5, 6 recurrences, NO EXCEPTIONS`, failing pads
`4 9 14 19 24 29`, **safe centre = pad 6**. ⛔ **The shipped `tx_align_delay = 4` is ON A TOOTH.**

**RUN 2** (`-D SYSCLK_250 -D RULE_ON`) — `configured pad 4 -> effective 6`, **all 29 pads CORRECT**.
⭐ **THE RULE WORKS, and pad 6 IS the measured centre.** No driver change required.

**RUN 3** (`-D TX_HS`) — 29 rows in 0.7 s. ⛔ **Round 74's hang did NOT reproduce**, so crossing 24's
primary-axis verdict is **withdrawn**: that pair separated *before* the power cycle from *after* it,
not hp=4 from CMD6. Punch item **(x)**.

⭐⭐ **Open question 3 answered: the band is indexed by `hp`, NOT by clock rate** — hp=4 gives the
identical tooth set at 25.00 MHz and 43.75 MHz. Full hand-back: `SOCKET-SHMOO-RUN-NOTES.md` ROUND 76
and its round-75 addendum.

---
# ✅ BENCH RUN ORDER — 2026-09-06, CROSSING 26. *** SPENT — collapsed 2026-09-06. ***

**PLAN ITEM: «#136» B5.** **ALL SEVEN BUILDS RAN; card up on every one.** ⭐⭐⭐ **«#136» CLOSED.**

**Both scaling axes drawn** — axis A (sysclk 200→350, hp 4→7 at 25 MHz) and axis B (f_spi
25 MHz→399 kHz, hp 7→438 at sysclk 350). ⭐ **The f_spi axis had never been drawn on this project.**

**The classification:** `R1` is **SYSCLK-CONSTANT → ours, fixable** (flat at ~1_117 through a 1.75×
sysclk change *and* a 63× rate change). `t_entry = 1_056 + hp` and `t_exit = 1_134 + 4·hp` are
⭐ **MIXED — a sysclk-constant base plus an integer number of `hp`**, holding to ±2 over a 100× hp
range. Bases ours, hp-terms the interface. ⭐ **hp=6 measured for the first time; unremarkable, on
trend** (interval cell only — the hp=6 *pad map* is a different measurand and remains unmeasured).

⭐⭐ **Container confirmed `t_entry`'s hp term in the driver:** `effectiveAlignDelay()`
(`src/micro_sd_fat32_fs.spin2:14034`) computes `spi_period + align_delay_offset` — literally
`hp + k` — and that WAITX sits at exactly the seam `t_entry` measures. ⚠ `t_exit`'s `4·hp` has **no**
explicit term in source; it is a handover cost and a NEW finding.

⛔ **MY PRE-REGISTRATION FAILED TWICE AND THE BENCH WAS RIGHT BOTH TIMES:** the "free built-in gate"
(`align_delay`/`tx_pad`) **does not exist in that instrument** — the file's own header falsely claimed
it, fixed in `65ecb38`; and M1's launch prediction is **untested, not unmet** (no launch figure on
that arm). Full hand-back: `SOCKET-SHMOO-RUN-NOTES.md` ROUND 77.

---
# ✅ BENCH RUN ORDER — 2026-09-06, CROSSING 27. *** SPENT — RAN 2026-09-06 (ROUND 78); RESULT NULL. Kept for status only. ***

**RAN.** `-D WRITE_CAPTURE -D ARM_AT_BUSY_RELEASE -D PATTERN_LBA`, both builds.
⛔ **RESULT: NULL — it ran and advanced NOTHING.** Neither W12 nor W13 moved.

- **W12** came back *at least 8*, which is **weaker** than the *at least 504 (a floor)* already
  recorded on 2026-09-04 and reproducible at delta 0 across the v1/v2 pair. It **confirms; it does
  not advance.** And the 8 are the teardown of the **busy-poll envelope**, not the clocks after the
  CRC status token.
- **W13** is **not reachable by this arm at all** — the window opens *after* the write's CS rise,
  so it holds a poll fragment and a `CMD13`, and no write transaction.

⛔ **THE COMMISSION WAS WRONG WHEN IT WAS WRITTEN.** §4 below asserts W12 *"has NEVER been verified"*
and pre-registers it closing *"for the first time"*. **Both halves were already false on this
page's own evidence, recorded two days earlier** —
`DOCs/Research/SD-EDGE-MEASUREMENT-RECORD.md:61`, which also *predicted* the exact CMD13 fragment
round 78 captured. Read the block below as the campaign's record of that error, **never as an
instruction.**

⭐ **What it did contribute, and it is not nothing:** the complete write teardown decoded end to end
— trailing clocks with CS asserted → deselect → `CMD13 SEND_STATUS` → `R2 = $00 $00`. New evidence
about what the driver does after a write, though it is neither W12 nor W13.

⭐ **W13 is now a DECISION, not a run** — see `SD-EDGE-MEASUREMENT-RECORD.md` §7. ⛔ Do not
re-commission the busy-release arm for it.

⚠ **Marked spent 2026-09-06 by INSTRUMENT-REPAIR-SPRINT-PLAN §2.1, task «#174» — on the strength of
the run, NOT because a successor was authored.** There is deliberately **no live order** on this
sheet right now; Sprint 2 authors the next one. A cold bench session that reaches this line has
nothing to execute, and that is correct.

---

**PLAN ITEM:** «#137» — B6, CS framing, **scoped down to the half that is actually reachable.**
Sprint plan section 3, seq 22.

⭐ **THREE TASKS CLOSED TODAY: «#132», «#136», «#135».** Two by your runs, one by reading captures
that had been sitting on disk since 2026-09-01.

**Authoring side:** the Linux dev container. **SHA to run:**

```bash
git log --oneline -1 -- src/ diagnostic-tests/     # must print: 65ecb38
```

**WHAT CHANGED:** `SD_bus_capture.spin2` header only — the false claim removed. Driver still
`6825c18`. **Nothing invalidated.**

---

## 1. ⛔ YOU WERE RIGHT ON BOTH COUNTS, AND THE SECOND ONE IS A PATTERN IN MY SHEETS

### The gate did not exist. I verified your grep rather than relaying it.

One occurrence of `align_delay`/`tx_pad` in `SD_bus_capture.spin2`, and it is a **doc comment at
line 95 claiming the file decodes them.** ⭐ **That header is where I got it** — I read a capability
out of a document instead of out of the code, which is the project's own standing rule biting from
the inside. **Fixed in `65ecb38`**, with what the false line cost recorded in the file so nobody
re-adds the names without the code that emits them.

⭐ **And your rescue is better than the gate I asked for.** `R1` flat at ~1_117 through a **1.75×
sysclk change and a 63× rate change** proves the method can recognise a sysclk-constant interval
across *both* axes; `align_delay` could only ever have done it on one.

### ⛔⛔ THE PATTERN, STATED PLAINLY, BECAUSE IT IS FOUR FOR FOUR

| crossing | what I pre-registered | why it could not be met |
|---|---|---|
| 23 | *"the B1.1 arm"* | named the **instrument**, not the **flag** — you had to derive `-D TX_HS` |
| 24 | *"Run 1 completes → hp=4 exonerated"* | no row for **the rig changing between the arms**; verdict withdrawn |
| 26 | *"read this gate FIRST"* | **the fields do not exist in that instrument** |
| 26 | *"M1's launch is NS-CONSTANT"* | **no launch figure is emitted on that arm** |

⭐ **The defect is specific and it is not carelessness about flags** — crossing 26 verified
`-D SYSCLK_*` and `-D FSPI_*` in source and both were right. **I checked the INPUTS and never the
OUTPUTS.** From here: *before pre-registering any reading, grep the instrument for the identifier
that produces it; if it appears only in comments, it does not exist.* Applied to this sheet below.

---

## 2. ⭐⭐ B6 IS SCOPED DOWN, AND I AM SAYING SO RATHER THAN LETTING YOU DISCOVER IT

«#137» as written wants two things. **Only one of them has an instrument.**

✅ **REACHABLE — and it is the valuable half.** `-D WRITE_CAPTURE -D ARM_AT_BUSY_RELEASE` opens the
window **on the card's busy release**, which the file's own header says is *"the ONLY way this
instrument can reach row W13 — the trailing clocks and the CS rise at the END of a write."* A window
armed on the CS fall ends while CS is still low, which is exactly why **W13 has never been measured**.

⛔ **NOT REACHABLE — and it is NOT on this sheet.** B6 also asks for *"a capture spanning RESELECT
DURING PROGRAMMING — the sequence that produces `-3`."* **No arm in this file produces that
sequence**, and the `keep_cs_on_busy_timeout` fork that once could was removed from the driver in the
de-experiment task because its premise was already refuted. ⛔ **There is no flag to toggle and none
should be re-added.** That half stays open on «#137» and needs a vehicle that does not exist yet.

---

## 3. THE RUN — EXACT FLAGS

```
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D WRITE_CAPTURE -D ARM_AT_BUSY_RELEASE -D PATTERN_LBA
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D WRITE_CAPTURE -D ARM_AT_BUSY_RELEASE -D PATTERN_LBA -D EXPORT_CAP
```

⭐ **`-D PATTERN_LBA` IS COMMISSIONED THIS TIME, EXPLICITLY.** Round 77 reported the probe sector is
entirely zero on `$3354_9024`, so MISO carried no information in all seven captures. **It writes**, and
you correctly did not run it uncommissioned. **W12 is a question about what we send AND what the card
answers, so the data phase has to carry something.** The sanctioned scratch LBAs are this
instrument's own by design.

⭐ **The second build adds `-D EXPORT_CAP`** so the capture leaves the board and can be re-measured
in the container without another seating. Take the plain one first; if it reads clean, take the
export.

⚠ **Card `$3354_9024` stays seated. No swap. Nothing asked of Stephen.**

---

## 4. THE HARVEST — and I have checked the instrument emits each of these

| row | what it asks | emitted? |
|---|---|---|
| **W12** | the SD spec's **eight trailing clocks after the CRC status token** — ⛔ **this driver has NEVER been verified to provide them** | ✅ within the busy-release window |
| **W13** | the trailing clocks and the **CS rise at the end of a write** | ✅ the header names this arm as the only way to reach it |
| CS motion against MISO busy | when CS moves relative to the card releasing MISO | ✅ CS and MISO are both in the capture window |

⛔ **W12 IS THE ONE THAT MATTERS AND IT IS A SPEC-CONFORMANCE QUESTION ABOUT THE SHIPPED DRIVER.** If
the eight trailing clocks are absent, that is a defect in what we ship, not a curiosity.

### PRE-REGISTERED

| outcome | verdict |
|---|---|
| **Eight or more clocks present** after the CRC status token, before CS rises | ✅ The driver conforms. W12 closes as verified — **for the first time.** |
| **Fewer than eight** | ⛔ **SPEC NON-CONFORMANCE in shipped code.** Report the count; it becomes a punch item and a driver fix, mine. |
| The window **cannot see** the token-to-CS-rise span | ⚠ **Inconclusive, not negative.** Say so; do not infer a count from a truncated window — round 77's two window-limited cells are the precedent. |

⚠ **Report the COUNT, never just "present" or "absent".** A count of 8 and a count of 40 are both
conforming and mean different things about the teardown.

---

## 5. ⛔ NOT THIS CROSSING

- **The reselect / `-3` half of B6.** No instrument. Stays open on «#137».
- **The WRITE-FAIL vs OTHER question** (round 76). Recorded, not commissioned.
- **Any deliberate wedge run.** Stephen's call.
- **«#172».** Frozen. **`-D TX_HP5`.** Prohibited on every card we own.

⚠ **Punch (x) is open** — if anything hangs or the card wedges, note what the transcript last emitted
and hand back.

---

## 6. OPEN QUESTIONS

1–3. ✅ **ALL ANSWERED** (hp=4 and hp=5 bands, centres, margins; shipped pad's position; band indexed
   by `hp` not by rate).
4. What makes a driver operation take longer than every bound the driver claims to have? — punch (x).
5. Does a failing write leave the card busy in a way the next driver start reads as `E_NO_CARD`?
6. Does the failure MODE at one phase depend on rate (`WRITE-FAIL` at 25 MHz vs `OTHER` at 43.75)?
7. ⭐ **NEW, from round 77:** `t_exit` carries **two bit cells** that no explicit driver term accounts
   for. `t_entry`'s one-hp term IS accounted for — it is `effectiveAlignDelay()`. What spends the two
   cells at burst exit?
8. ⭐ **THIS CROSSING:** does the driver provide the spec's eight trailing clocks after the CRC status
   token?

---

## THEN HAND BACK

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⭐ **Round 77 refused to manufacture a gate that did not exist, and that refusal is worth more than
the gate would have been.** It found a false claim that had been sitting in a tracked source header,
and it produced a better validation than the one it was denied. **Three of my four pre-registration
failures were caught by you; the fourth invalidated a verdict I had already written down. Keep
refusing.**

---

# ✅ BENCH RUN ORDER — 2026-09-07, CROSSING 28. *** SPENT — ran runs 1, 2 and 3 — the card-free half; results at SOCKET-SHMOO-RUN-NOTES.md:30438. Superseded by crossing 29. Marked 2026-09-11; it had been left carrying the live marker.***

**PLAN ITEM:** «#181» B-cert (run 1), «#178» owed silicon limb (runs 2–3), «#183» observer gate
live (runs 4–5). Sprint 1 of `INSTRUMENT-REPAIR-SPRINT-PLAN.md`, sections 7, 1.2 and 5.

**Authoring side:** the Linux dev container. **SHA to run:**

```bash
git log --oneline -1 -- src/ diagnostic-tests/     # must print: 98a5432
```

**WHAT CHANGED SINCE YOU LAST HELD IT.**

⛔ **CORRECTION, POSTED IMMEDIATELY AFTER THE FLIP — THE BANNER IS RIGHT AND MY FIRST SENTENCE HERE
WAS WRONG.** I wrote *"driver untouched at `6825c18`"*. **The driver is at `66bfde5`.** I copied that
SHA out of round 78's hand-back instead of reading it from the tree, which is the precise failure
this project's own precedence rule exists to stop: **the tree is the truth, and a record's
description of the tree is an assertion about it.** `baton_flip.sh` printed the real value and
disagreed with me, which is what the four-SHA banner is for. **Verify against the banner, not
against this paragraph as originally written.**

**What that means for you.** My three commits this crossing touch `diagnostic-tests/` only — that
part was true. But `66bfde5` (*"Only the driver can say which build it is"*, 2026-09-06, +132 lines,
driver only) landed **after round 78**, so relative to the last state you held, **the driver HAS
moved.** ⚠ It adds a build self-declaration, so if a capture header's build fields read differently
from what you remember, **that is this commit and not a fault.** Nothing in it changes SPI timing or
the transfer path. `34921fe` added a base64
self-test to the export's refusal gate; `7f8d7ce` added the three-channel standing observer gate
(G10/G11/G12); `98a5432` added `-D B64_NEG_CORRUPT`. Every arm below compiles clean in the
container. **None of it has ever executed on silicon** — that is what this crossing is for.

⚠ **Power-cycle the board first, and treat the FIRST run after the cycle as the trustworthy one.**
That is «#167»'s practical output and it is not optional. One good run per power cycle.

---

## 1. ⭐⭐ RUN 1 FIRST, ALONE. ⛔ NO SD CARD. Do not fold anything into it.

```bash
cd tools && ./run_test.sh ../diagnostic-tests/RT_framework_selftest.spin2
```

**Why it goes first, and why it is worth a whole crossing slot.** Every "all tests green" claim
this project has ever made — the ZERO TOLERANCE rule, the release gate's regression parade, the
entry baseline — is reported by `isp_rt_utilities`. **That reporter has never been shown capable of
reporting a failure.** Its five hardening paths were verified BY CONSTRUCTION ONLY, and this file,
written 2026-08-31 to prove they can fire, **has never been run: zero matching logs across 8,910.**

⛔ **NO CARD IS NEEDED. No seating, no card-state risk.** Its header states its own expected result.

**PRE-REGISTERED, read your result off this table BY ROW:**

| what you see | what it means |
|---|---|
| `* 6 Tests - Pass: 3, Fail: 3` **and no** `BAD TEST COUNTS` | ✅ the hardening works. Every later pass/fail verdict is trustworthy on this axis. **Go on to run 2.** |
| **any other totals** | ⛔ **THE HARDENING HAS REGRESSED.** Every green regression result since 2026-08-31 is drawn into question. **Report immediately and STOP — do not proceed to runs 2–5.** |
| `BAD TEST COUNTS` present | ⛔ the counter discipline itself is broken. Same stop. |
| it does not build, or never reaches `END_SESSION` | ⭐ **that is a real outcome, not a setback** — it has never been run, so "it runs" was an assumption. Report it as the finding it is. |
| totals are ambiguous | record UNKNOWN with the exact output. ⛔ Do not read an ambiguous total as a pass. |

Land the outcome in `DOCs/Research/BENCH-CERTIFICATION-RECORD.md`, and keep its **NOT certified**
section naming what remains unrun.

---

## 2. RUNS 2 AND 3 — the base64 refusal, both limbs. ⛔ STILL NO CARD.

`CERT_EXPORT` fills its buffer by arithmetic and never opens a card, so both of these are
card-free. They close a limb that is currently **owed**: the host side proves the *design*
refuses, but nothing has ever shown that a FALSE from `capB64SelfTest()` stops emission on silicon.

**RUN 2 — the POSITIVE limb (healthy alphabet):**

```bash
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D CERT_EXPORT -t 300
```

Expect **three** self-test lines now, not two — CRC-16, CRC-32 **and base64**, each printing PASS
or FAIL whether it passed or not. Expect the export to complete and `[[CAP-DONE]] captures=1` after
the trailer. ⭐ If any base64 case reports FAIL on this healthy build, **STOP AND REPORT** — that
means the shipped alphabet is corrupt at rest, which is a major finding and not a bug in the test.

**RUN 3 — the NEGATIVE limb (deliberately corrupted alphabet):**

```bash
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D B64_NEG_CORRUPT -D CERT_EXPORT -t 300
```

⛔ **THE EXPORT MUST REFUSE.** Expected: the base64 self-test reports FAIL, the refusal text is
emitted, and **no `[[CAP-BEGIN]]` appears at all**. A refusal opens no block, deliberately.

| what you see | what it means |
|---|---|
| base64 FAIL, refusal text, **no `[[CAP-BEGIN]]`** | ✅ the limb is closed on silicon. This is the result we are buying. |
| the export **proceeds anyway** | ⛔ the gate does not fire on hardware. The self-test is decorative and every `.cap` it ever signed is unproven. Report immediately. |
| `[[CAP-BEGIN]]` appears then stops | ⚠ different failure: the refusal ran too late. Report the exact line ordering. |

⚠ `-D B64_NEG_CORRUPT` corrupts **index 19 only**, in the build, never in the tree. `git status`
must be clean after this run. ⛔ Do not hand-edit the alphabet for any reason.

---

## 3. RUNS 4 AND 5 — the observer gate, live for the first time. **CARD NEEDED.**

Three silicon edge counters (P55→MISO, P56→MOSI, P57→CS, all `+3`-routed) now come up on every
capture and are compared against the streamer's own mirror rise count. **None of this has executed.**

**RUN 4 — the gate on an ordinary capture:**

```bash
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -t 300
```

**RUN 5 — the pre-registered P55 A/B:**

```bash
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -D OBS_NO_MISO -t 300
```

⚠ **Why run 5 exists.** P55 sits **inside** the P48..P55 streamer capture window. The argument that
it is harmless is four-fold and I accept it — but it is an argument, not a measurement, and run 5 is
how it becomes one. If runs 4 and 5 disagree about anything **other than** the MISO channel, the
P55 observer is perturbing the capture and the honest two-channel gate is one deletion away.

**PRE-REGISTERED for runs 4–5:**

| what you see | what it means |
|---|---|
| source and mirror agree on all three, control on-model | ✅ the gate is live and certified. Record it in `BENCH-CERTIFICATION-RECORD.md`. |
| source and mirror **DISAGREE** | ⭐ **that is the gate working, not the run failing.** The cable or a stub is the finding. ⛔ Report it; do not adjust the gate until it agrees. |
| the control reads **off-model** | ⛔ this does **not** fail the gate. The calibration is UNMODELLED and the reader must be told before trusting the pair. Record it as unmodelled. |
| a channel reads **VOID** (witness ≠ its prime) | the counter is dead; nothing was measured and nothing is exonerated. ⛔ This is the discrimination the gate exists for — **do not read it as a zero.** |
| the witnesses **all** read 0 on a healthy build | ⚠ named risk: `%AAAA = x100` may not clock a counter while `TT=%00` disables the pad. P2KB says it should; this project has never exercised it. Report — the fallback is design §4. |
| runs 4 and 5 differ outside MISO | ⛔ P55 perturbs the capture. Report; the two-channel fallback is pre-authorised. |

---

## 4. ⛔ NOT THIS CROSSING

- **The export-failure diagnosis «#182».** Its raw-byte-capture prerequisite is container work and
  is not built. ⭐ But if run 4's export **truncates**, that is live evidence — say so, and note
  whether the base64 self-test fired, because that settles candidate C outright.
- **Any deliberate wedge run.** Stephen's call. **Punch (x)** stays open.
- **`-D TX_HP5`.** Prohibited on every card we own. **«#172».** Frozen.
- ⛔ **Never format `$0000_0E2F`.** Seat and read only.

---

## 5. WHAT I NEED BACK

For each run: the arm, the card, whether the board was power-cycled, and the **verdict against the
row above** — not just the numbers. ⭐ A refutation is a result; so is "it did not build".

---

## THEN HAND BACK

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⭐ **Runs 1, 2 and 3 need no card at all.** If seating is inconvenient, those three still close the
reporter certification and the owed silicon limb, and that is most of this crossing's value.

---

# ✅ BENCH RUN ORDER — 2026-09-07, CROSSING 29. *** SPENT — ran run 1, the witness calibration; results at SOCKET-SHMOO-RUN-NOTES.md:30769. Superseded by crossing 30. Marked 2026-09-11; it had been left carrying the live marker.***

**PLAN ITEM:** «#183» observer gate (runs 1–2, the calibration that unblocks it), «#182» export
diagnosis (run 3). Sprint 1 sections 5 and 1.3.

**Authoring side:** the Linux dev container. **SHA to run:**

```bash
git log --oneline -1 -- src/ diagnostic-tests/     # must print: 3c52ae6
git log --oneline -1 -- src/micro_sd_fat32_fs.spin2   # driver: 66bfde5, UNCHANGED this crossing
```

⭐ **Crossing 28 was the most productive crossing this campaign has had, and three of its four
findings were yours rather than mine.** The reporter is certified, the refusal is proven on
silicon both limbs, and the export completed whole on the arm that was 0-for-2. Thank you.

⚠ **Power-cycle the board FIRST — one is owed.** Run 5 hung and the board state after it is
unknown. Treat the first run after the cycle as the trustworthy one.

---

## 1. ⭐⭐ RUNS 1 AND 2 — the witness calibration. ⛔ NO CARD. This is the crossing's centre.

**You were right, and the reasoning is the reason this arm exists.** Four counters that are all
genuinely dead do not track their primes to within one count at magnitudes from 211 to 1009, while
source equals mirror exactly on all three and the control reads on-model. **The gate's refusal was
correct; what is wrong is the calibration.**

⛔ **I did NOT change `OBS_WIT_*` to `nPrime-1`.** That would make the gate agree and it is exactly
how `G1_EXPECTED_RISES` became wrong and stayed wrong — a constant fitted to an observation can
never disagree with anything again. **The primes are untouched.** Instead:

```bash
cd tools && ./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D OBS_WIT_CAL -t 120
```

**RUN 2 is the same command again after a second power cycle** — the arm is cheap and one
repetition tells us whether the delta is stable.

`-D OBS_WIT_CAL` sweeps the injected count over `1, 2, 3, 10, 211, 409, 601, 1009` and runs **both
enable orderings side by side**: ordering A is `DIRH` then `WYPIN` as `witnessOne()` ships today,
ordering B is `WYPIN` then `DIRH` as `p2kbArchSmartPin01110`'s own example writes it. It prints the
delta for each. **The arm prints its own reading rules**, registered before it ran:

| what the delta column shows | what it means |
|---|---|
| **A = −1, B = 0** | ⭐ the **enable ORDER** is the cause. One line in `witnessOne()`, and **the primes stand unchanged.** The most likely outcome and the cheapest. |
| **both −1, flat in n** | the enable is innocent — one edge is lost at the injection loop's own boundary. |
| **delta grows with n** | ⛔ not an off-by-one at all. The witness mechanism is the wrong shape and design §4 needs rework, not a patch. |
| **both 0** | it does not reproduce off-capture, so the fault is contextual and this arm is the wrong probe. ⚠ Say so — that is a real result and it redirects the whole diagnosis. |

⚠ **Small `n` values are in the sweep deliberately:** an enable-boundary fault is visible at `n=1`
and `n=2` and invisible at `n=1009`.

---

## 2. RUN 3 — repeat run 5 VERBATIM. **CARD NEEDED.** ⛔ Power-cycle immediately before it.

```bash
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -D OBS_NO_MISO -t 300
```

**This is your own offer and I am taking it.** Run 5 died between byte pair +9 and +10 at 143
emitted lines, silent for 4 min 53 s. **The question it settles is deterministic vs intermittent,
and nothing else can settle it.**

⭐ **Your three observations on this are recorded and I am not overriding any of them:** run 5 died
at 143 lines where run 4 completed at 2593, so a cumulative record ceiling does not fit; the failure
point moves between attempts, unlike the crossing 23/24 hang which was deterministic at pad 3; and
run 5 got **past** the seam census that killed round 78's attempt 2. **Build-specific is not
excluded** and this run is what tests it.

| what you see | what it means |
|---|---|
| hangs again at or near byte pair +9/+10 | ⭐ **DETERMINISTIC and build-specific.** That is a named, findable fault and the best outcome available. |
| hangs at a **different** point | intermittent, consistent with round 78. Record the point; the moving failure point is itself the signature. |
| **completes** | ⚠ ⛔ **NOT "fixed"** — an intermittent fault going quiet. Record it as one more sample; we need a rate, not a green run. |
| never starts / board misbehaves | the power cycle owed after run 5's hang was not enough. Say so and stop. |

⚠ **`-D OBS_NO_MISO` is kept deliberately** so this is a *verbatim* repeat and changes exactly one
variable: board state.

---

## 3. ⛔ NOT THIS CROSSING

- **Re-running run 4** (the `EXPORT_CAP` full gate). Tempting, but run 3 is the higher-information
  run and I would rather spend the card time there. ⭐ Your offer is noted and stands for next time.
- **Any gate adjustment.** ⛔ The observer gate is untouched this crossing and must stay untouched
  until the calibration says what to fix.
- **Punch (x)**, deliberate wedges, `-D TX_HP5`, «#172». ⛔ Never format `$0000_0E2F`.

---

## 4. WHAT I FIXED FROM YOUR HAND-BACK, so you can check I understood it

- **`[[CAP-DONE]]` truncation, 3 of 3.** You had it exactly: the drain sat *before* the marker. A
  drain now sits between the marker and `END_SESSION`. ⭐ The marker built to make truncation
  attributable was producing the very artifact it existed to explain.
- **`run_test.sh` blind to `-> GUARD FAIL`.** Fixed — and sweeping the framework for its actual
  failure vocabulary found **two more** it was blind to: `Sub-FAIL`, and `SETUP FAILED`, which is
  the line announcing that dependent tests were *skipped*. Both limbs measured.
- **G1 failing against a known-wrong expectation.** Acknowledged, not fixed here — that is
  «#182»/«#184» and it is on the list rather than lost.

---

## THEN HAND BACK

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⭐ **Runs 1 and 2 need no card.** If seating or card state is a problem, those two alone unblock
«#183», which is the thing actually holding the gate.

---

# ✅ BENCH RUN ORDER — 2026-09-07, CROSSING 30. *** SPENT — ran run 1, the enable-level sweep — EXPORT_CAP attempt 1 of 3 COMPLETED, attempts 2 and 3 HUNG; results at SOCKET-SHMOO-RUN-NOTES.md:30957. Superseded by crossing 31. Marked 2026-09-11; it had been left carrying the live marker.***

**PLAN ITEM:** «#183» observer gate (run 1 verifies the fix, runs 2+ certify the gate), «#182»
export intermittency rate (runs 2+). Sprint 1 sections 5 and 1.3.

**SHA to run:**

```bash
git log --oneline -1 -- src/ diagnostic-tests/     # must print: c58d3d4
git log --oneline -1 -- src/micro_sd_fat32_fs.spin2   # driver: 66bfde5, UNCHANGED
```

---

## 1. ⭐⭐ WHAT YOUR CALIBRATION BOUGHT — the cause is named

**Your refutation is what found it.** A identical to B at all eight values, twice, is a clean
null — and it is exactly what pointed at the right thing, because **both orderings drove `OUT`
HIGH to enable**, so moving `WYPIN` across `DIRH` could never have shown the difference.

**And you were right that the sign mattered.** With `+1` the right way round: `p2kbSpin2Pinhigh` —
`PINH` is `DRVH` and sets **`DIR=1` AND `OUT=1`**. The witness routes its A input to **its own
`OUT` bit**. So enabling the counter *was itself a rising edge on the exact signal being counted*.

⭐ **The cross-check that makes it an explanation rather than a better guess:** `startCounter()`
enables with `pinh()` too and its counters read **exactly** right — `src == mir` on all three. Those
route to a **neighbour** pin, so their own `OUT` bit is not their A input and the enable edge lands
nowhere. **Only the OUT-bit witness could have this fault, and only it had it.**

**FIX:** `witnessOne()` now enables with `pinl()`. ⛔ **`OBS_WIT_*` is unchanged — the primes were
never the problem.** ⛔ `startCounter()` deliberately untouched.

---

## 2. RUN 1 — verify the fix. ⛔ NO CARD.

```bash
cd tools && ./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D OBS_WIT_CAL -t 120
```

The arm now sweeps the **enable LEVEL**, not the order. ⭐ The refuted ordering limb is **deleted**
rather than kept for symmetry — re-confirming a refutation spends your time for nothing. **The sign
error is corrected in the arm's own printed rules.**

| delta column (counted minus injected) | means |
|---|---|
| **A (enable HIGH) = +1, B (enable LOW) = 0** | ✅ **CONFIRMED.** The fix is right and the gate's primes stand. Go to run 2. |
| **both +1** | ⛔ REFUTED again — the level is not it either. Report; do not go on to run 2's gate reading. |
| **both 0** | the fault is gone for a reason this arm did not control. ⛔ Do **not** read it as fixed. |
| **A = 0, B = +1** | ⛔ inverted against the model. Stop and report — something is understood backwards. |

---

## 3. RUNS 2 ONWARD — ⭐ YOUR OFFER, TAKEN. **CARD NEEDED.** Repeat until you choose to stop.

```bash
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -t 300
```

**Power-cycle before each.** ⭐ **You proposed this and the reasoning is right: repeated
`EXPORT_CAP` attempts buy three things in the same invocations** —

1. **The intermittency RATE** («#182»). You have it at **1 in 5** across four distinct death points.
   More samples sharpen it. ⛔ A completion is **one sample, not a fix.**
2. **The observer gate's certification** («#183»). A completing run now reads the gate with the
   witness fixed — the first chance G10/G11/G12 have had to say anything but VOID.
3. **The `[[CAP-DONE]]` drain fix**, which you correctly refuse to record as verified: it needs one
   **completing** `EXPORT_CAP` run and nothing else exercises it.

**How many is yours to decide** — you know the cost of a cycle and I do not. Three or four is
plenty to move the rate; stop earlier if the board misbehaves.

| on a completing run | what to report |
|---|---|
| gate verdicts | ⭐ do G10/G11/G12 now read **PASS**, with witness == prime? That certifies the gate. |
| `[[CAP-DONE]]` | present after `[[CAP-END]]`, before `END_SESSION`? That closes the drain fix. |
| `srcmir=` numbers | source, mirror, witness and expected, per channel. |
| on a hang | the death point, as you have been recording them. Four distinct ones so far. |

---

## 4. ⛔ NOT THIS CROSSING

- **Any gate or prime adjustment.** ⛔ Still untouched, still not to be fitted.
- **`-D OBS_NO_MISO`.** ⭐ **The A/B is CLOSED — you closed it.** MOSI, CS and control identical
  digit for digit, only MISO moving, G10 correctly N/A rather than VOID, on top of crossing 28's
  exact structural agreement. **The P55 observer does not perturb the capture; my four-fold argument
  is now a measurement.** No further A/B runs are owed.
- Punch (x), deliberate wedges, `-D TX_HP5`, «#172». ⛔ Never format `$0000_0E2F`.

---

## 5. ⚠ WHERE I AGREE WITH YOU AND AM NOT OVERRIDING IT

**`OBS_NO_MISO` is neither the discriminator nor exonerated, and you are right to say both halves.**
Round 78 hung twice on plain `EXPORT_CAP` before the flag existed; 2 of 2 with the flag hung; the
one completion was without it. **Five samples over two builds cannot settle it** and the sheet does
not pretend otherwise. Runs 2+ are all plain `EXPORT_CAP`, which grows the without-flag arm.

---

## THEN HAND BACK

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⭐ **Run 1 needs no card and is the one that matters most** — it verifies the named cause. If the
card or the board is unhappy, run 1 alone is a complete crossing.

---

# ✅ BENCH RUN ORDER — 2026-09-07, CROSSING 31. *** SPENT — stopped on instruction; see crossing 32. ***

**PLAN ITEM:** «#182» — separate a STOPPED producer from a SLOWED one. Sprint 1 section 1.3.

**SHA to run:**

```bash
git log --oneline -1 -- src/ diagnostic-tests/     # must print: c58d3d4  (unchanged since crossing 30)
```

⛔ **NO SOURCE CHANGED THIS CROSSING.** The only difference is a **command-line timeout**. That is
deliberate: the question below is answerable without touching the instrument, and an instrument
change would decertify the gate you just certified.

---

## 1. ⭐⭐ WHAT CROSSING 30 BOUGHT, ANALYSED CONTAINER-SIDE AT ZERO BENCH COST

Full write-up: `DOCs/Analysis/EXPORT-HANG-FAILURE-SHAPE-2026-09-07.md`. Three results change what
is worth running:

1. **The export is 8 of 13 — 61.5%, not "broken".** Thirteen attempts were already on disk and
   nobody had counted them together.
2. ⭐ **The failure is MEMORYLESS.** 22_943 lines emitted, 5 hangs → `p = 0.00022`/line, which
   predicts **59.4%** completion against **61.5%** observed. A one-parameter model landing within
   two points **refutes every cumulative story** — including the `-D MINIMAL` experiment the source
   itself proposes, which is aimed at a threshold the data says is not there. ⛔ Not commissioned.
3. ⭐⭐ **THE HANGS ARE TWO FAULTS.** All 8 completions are corruption-free, but only **2 of 5**
   hangs carry corrupted bytes (7_028 and 1_148 U+FFFD) — **the other 3 carry none at all.**
   Corruption is **sufficient but not necessary**, and lumping them hid it.
   - **MODE C** — corrupting. `260903-180635`, `260905-200050`.
   - **MODE S** — silent, zero corrupted bytes. All three from 2026-09-06.

---

## 2. ⛔ THE QUESTION THIS CROSSING ANSWERS, AND WHY IT IS THE RIGHT ONE

Emission holds **full ~2 ms cadence to the last line** (4 ms max gap) and then stops. That
distinguishes an abrupt stop from a gradual decay. ⛔ **It does NOT distinguish a producer that
STOPPED from one that fell instantly into «#167»'s ~98 s-per-character state** — at that rate a
140-character line takes **3.8 hours**, so inside our 300 s timeout that state emits ~3 characters,
never completes a line, and **renders as silence in every log we hold.**

⚠ **This is «#167»'s own warning, live:** *"EVERY whole-chip-stall verdict in this campaign was
INFERRED FROM SILENCE and is unsafe."* Our MODE S verdicts are inferred from silence.

⭐ **I considered building the raw-byte capture «#182» names as its prerequisite and am NOT doing
it first.** `pnut-term-ts` decodes invalid bytes to U+FFFD *inside itself*, before `run_test.sh`
ever sees them, so a raw capture needs a separate reader on a port that tool already owns — written
blind, for a machine I cannot test on. **The test below answers the same binary question for the
price of one flag.**

---

## 3. THE RUN — plain `EXPORT_CAP`, one flag different. **CARD NEEDED.**

```bash
cd tools && ./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -t 18000
```

⭐ **`-t 18000` IS NEARLY FREE AND THAT IS THE POINT.** `--end-marker` ends the session on
`END_SESSION`, not on the timeout — so **a completing run still costs ~40 seconds.** The five hours
are only ever spent on a run that actually hangs, which is the sample we need.

**Power-cycle before each. Repeat until one HANGS** — that is the run that carries the answer.
At 61.5% you may get one or two completions first; each costs under a minute.

⚠ **18_000 s at 98.16 s/char = ~183 characters — more than one full 140-character `[[CAP-D]]`
line.** So if the P2 is in the slow state, **at least one complete line must appear.**

| what the hung run shows | what it means |
|---|---|
| ⭐ **one or more further lines appear**, hours apart | **THE PRODUCER IS ALIVE AND SLOWED.** MODE S is «#167»'s artifact, NOT an export defect — and «#167»'s re-entry condition *"a failure that cannot be explained by the one-good-run-per-cycle rule"* has fired, because every one of these was a first-after-cycle run. ⛔ Stop and report; this redirects the whole diagnosis. |
| **nothing at all in 5 hours** | the producer is **genuinely STOPPED.** «#167» is refuted for MODE S and the fault is ours to find. Also a real result. |
| partial/garbled text appears | record it **verbatim and byte-exact** — that is the raw-byte evidence we could not otherwise buy. |
| it keeps completing and never hangs | ⚠ report the count. Completions are cheap samples and every one sharpens the rate; ⛔ do not read a streak as a fix. |

**Also record per attempt, completing or not:** the death point in `[[CAP-D]]` lines, **and the
U+FFFD count** — that single number sorts a hang into MODE C or MODE S at a glance and is now a
first-class outcome.

---

## 4. ⛔ NOT THIS CROSSING

- **`-D MINIMAL`** — refuted above, and I would rather not spend a seating on it.
- **Any source change.** ⛔ The gate is certified against `c58d3d4` and an edit decertifies it.
- Punch (x), deliberate wedges, `-D TX_HP5`, «#172». ⛔ Never format `$0000_0E2F`.

---

## THEN HAND BACK

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

⚠ **A five-hour hang ties up the board unattended.** If that is a problem tonight, say so and hand
back — the run is worth doing but it is not worth blocking you.

---

# ✅ BENCH RUN ORDER — 2026-09-07, CROSSING 32. *** SPENT — ran run 1 of 5, stopped on its own stop condition. Both defects it found are FIXED in 2b1ab0f; see crossing 33. ***

**PLAN ITEM:** «#182» — Sprint 1 §1.3. Certify the transport in isolation and bisect the emit path.

**ROOT CAUSE:** DOCs/Analysis/EXPORT-SYMPTOM-SET-2026-09-07.md — the full symptom set, §2 names the
hand-off boundary and §3b names the attribution gap this crossing closes.

**SHA to run:**

```bash
git log --oneline -1 -- src/ diagnostic-tests/     # must print: 0bd4f7b
git log --oneline -1 -- src/micro_sd_fat32_fs.spin2   # driver: 66bfde5, UNCHANGED
```

⛔ **NO CARD IS NEEDED FOR RUNS 1–4.** Do not seat one. Runs 1–4 use a new vehicle that opens no
card, arms no streamer and declares no driver.

---

## 0. ⭐⭐ WHY THIS CROSSING EXISTS, IN ONE PARAGRAPH

Every symptom we hold was observed through a vehicle that also runs a card, an SD transaction, the
streamer and a worker cog — and three of `«#182»`'s seven candidates name exactly those. **A fault
observed through an apparatus containing three of its own suspects cannot be attributed.**
`diagnostic-tests/SD_transport_soak.spin2` removes all of it. And every observation so far compared
the **decoded log** against what the producer should have emitted, which merges the P2's emit, the
link, the decode and the sanitiser into one verdict; `-u` splits that chain in the middle.

⛔ **THIS IS ONE CROSSING WITH FIVE NAMED RUNS AND A STOP CONDITION.** The hand-back goes into
`«#182»`. It does not author crossing 33. If a result suggests something new, that is a finding to
record, not a run to commission.

---

## 1. ⛔⛔ RUNS 1 AND 2 — CERTIFY THE INSTRUMENT. *** IF EITHER FAILS, STOP. ***

Nothing after this counts if the instrument cannot demonstrate it sees the faults it claims to see.

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D TX_NEG_ALPHA -D TX_RECORDS_SMALL -t 300
python3 tx_verify.py logs/<that log>
```
**MUST report `base64-corrupt` and MUST NOT report `hex-corrupt`.** That asymmetry is the whole
discriminator: a wire fault cannot tell one field from another. If both fire, the discriminator is
broken and every later reading is uninterpretable.

```bash
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D TX_NEG_STALE -D TX_RECORDS_SMALL -t 300
python3 tx_verify.py logs/<that log>
```
**MUST report BOTH `duplicate-seq` AND `missing-seq`.** This models the one observed instance where
a record was emitted twice byte-identically and its successor never appeared — in a transcript whose
every checksum passed.

⛔ **STOP CONDITION: if either run fails to fire, hand back with that and run nothing else.**

---

## 2. ⭐⭐⭐ RUN 3 — THE PLAIN SOAK, WITH THE USB DUMP. THE CENTRE OF THE CROSSING.

```bash
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -u -t 600
python3 tx_verify.py logs/<that log>
```

50 000 records, no card, no streamer, no driver, no capture buffer.

**WHAT EACH OUTCOME MEANS — pre-registered, do not re-interpret at the bench:**

| result | verdict |
|---|---|
| **Verifies clean, all 50 000** | ⭐ The emit path is sound in isolation. The fault needs something we removed — card, streamer, driver cog, or the capture buffer. That is a large result and it **redirects** `«#182»` |
| **Truncates** | The fault is in the emit path or host chain, with none of the suspects present. Report the record count and whether the USB dump stops too |
| **`stale-record` / `duplicate-seq` / `missing-seq`** | The hand-off boundary reproduces without any of the apparatus |
| **`base64-corrupt` only** | ⭐⭐ The alphabet fault reproduces — **and the swept payload settles the question no capture log can**: index-31 versus every-4th-byte |
| **`base64-corrupt` AND `hex-corrupt` together** | Not the alphabet. Something damages the record as a whole |

⭐ **AND SAVE THE `-u` DUMP WHATEVER HAPPENS.** Say in the hand-back where it landed and how large
it is. Even on a clean run it is wanted: it is the first sample of that format we have, and the
host-side comparison tool cannot be written until I have seen one.

---

## 3. RUN 4 — DOES SPACING CHANGE IT?

⛔ **Only if run 3 showed a fault.** If run 3 verified clean there is nothing to space out; skip it
and say so.

```bash
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D TX_GAP -u -t 900
python3 tx_verify.py logs/<that log>
```
`TX_GAP` inserts 50 µs between records. If the fault vanishes, the hand-off race is confirmed and
the fix is in the emit path. ⚠ It is the experimental variable, not a workaround — a result taken
with it is a different arm and is reported as one.

---

## 4. RUN 5 — `DEBUG_COGS`, ON THE REAL CAPTURE VEHICLE. ⚠ **CARD NEEDED FOR THIS ONE ONLY.**

```bash
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -D DEBUG_COGS_MAIN -u -t 300
```

`DEBUG_COGS` is an 8-bit mask of which cogs may produce debug output; it defaults to all eight and
**is set nowhere in this tree**, so every run we have ever taken gave all three of this vehicle's
cogs debug capability while only one ever emits. `-D DEBUG_COGS_MAIN` sets `%0000_0001`.

**One run only.** A single export is ~40% likely to truncate at the observed rate, so one run
cannot settle a rate — it is a smoke test that the arm builds and behaves, and its value is the
comparison against the thirteen exports already on disk. ⛔ **Do not repeat it hunting a hang.**

---

## 5. ⛔ NOT THIS CROSSING

- ⛔ **No "repeat until it fails."** Every run above names what it separates.
- ⛔ **No `-t 18000`.** Crossing 31's five-hour arm is why the flip gate now exists.
- ⛔ **No `-D MINIMAL`** — refuted: the failure is memoryless at p≈0.00022/line, 8 of 13 complete.
- ⛔ **No card for runs 1–4**, and no formatting of anything at any point.
- ⛔ **Do not author crossing 33 from these results.** Hand back and stop.

---

## 6. WHAT TO PUT IN THE HAND-BACK

1. Runs 1 and 2: did each fire, and did run 1 keep `hex-corrupt` silent?
2. Run 3: record count reached, `tx_verify` finding classes, and **where the `-u` dump landed**.
3. Run 4: ran or skipped, and why.
4. Run 5: completed or truncated, and at which record.
5. ⛔ **Anything you left running, named, with how to stop it.** And stop what you started before
   reporting.

---

# ✅ BENCH RUN ORDER — 2026-09-07, CROSSING 33. *** SPENT — complete, no stop fired. Byte path settled, 50k soak clean. See crossing 34. ***

**PLAN ITEM:** «#182» — Sprint 1 §1.3. Resume crossing 32 with its instrument repaired, and
settle the byte path on the run whose ground truth we authored.

**ROOT CAUSE:** DOCs/Analysis/EXPORT-SYMPTOM-SET-2026-09-07.md — the symptom set; §3b names the
attribution gap between the link and the host chain, which run 1r closes.

**SHA to run:**

```bash
git log --oneline -1 -- src/ diagnostic-tests/     # must print: 2b1ab0f
git log --oneline -1 -- src/micro_sd_fat32_fs.spin2   # driver: 66bfde5, UNCHANGED
```

⛔ **NO CARD FOR RUNS 1r–4.** Only run 5 needs one.

---

## 0. ⭐ YOU WERE RIGHT TWICE AND BOTH FINDINGS ARE FIXED

**Thank you — you stopped on the letter and were right on the merits.** Run 2 requires
`missing-seq`, the very class defect 1 fabricated, so it was uninterpretable before it ran.

Your independent parse is now reproduced exactly by the repaired tool: **2 390 records, no gaps,
no duplicates, hex correct on every record, base64 wrong on exactly 542, first damage at seq
1 000 = `TX_NEG_AT`.** `base64-corrupt` fires, `hex-corrupt` stays silent. Both defects were mine:
the record pattern could not represent a damaged record, and the trailer pattern could not tell an
incomplete announcement from a truncated run. Your transcript is now a permanent regression fixture
— it is the only input in that suite whose expectations did not come from me.

⚠ **And my process error, recorded:** I committed to `SD_bus_capture.spin2` while your crossing was
live. Your reconciliation was right and I will not touch a run vehicle mid-crossing again.

---

## 1. ⭐⭐⭐ RUN 1r — THE SAME ARM, NOW WITH `-u`. THE CENTRE OF THIS CROSSING.

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D TX_NEG_ALPHA -D TX_RECORDS_SMALL -u -t 300
python3 tx_verify.py logs/<that log>
```

**You offered this and you were right that it settles it outright.** ⛔ **And my design error is why
it was not run 1 in the first place: `-u` belonged on the run whose ground truth we AUTHORED.** We
inject `$E9` ourselves at seq 1 000, so this is the only arm where the producer's exact intent is
known before the run starts.

**PRE-REGISTERED, and it is the whole point:**

| the USB dump shows, at a damaged position | verdict |
|---|---|
| **ONE byte `$E9`** | the expansion to `EF BF BD` happened **after the wire** — in rendering or logging |
| **THREE bytes `EF BF BD`** | the expansion happened **at or before the wire** |
| anything else | report the bytes verbatim |

⛔ **REPORT THE BYTES; DO NOT NAME A COMPONENT.** That attribution is Stephen's, and neither of us
invents a reconciliation with his losslessness ruling. You held that line last crossing — hold it.

**Also from this run, and both are cheap:**
- **Instrument re-certification on fresh output:** `tx_verify` must report `base64-corrupt` ≈ 542
  and **no** `hex-corrupt`, **no** `missing-seq`, **no** `duplicate-seq`.
- ⭐ **The trailer is now SPLIT** — `[[TX-END]] records=N` alone on the shortest line this program
  emits, then `[[TX-INFO]] ms=… arm=…`. Last time the trailer was cut mid-string in the same
  millisecond `END_SESSION` was detected. **Say which of the two lines arrives whole**: if `TX-END`
  survives and `TX-INFO` is cut, the loss is at the end of the stream rather than inside a record.
  ⚠ And `records=` now carries the count the producer ACTUALLY emitted, not a constant.

⛔ **STOP CONDITION: if `base64-corrupt` does not fire, or `hex-corrupt` does, hand back and run
nothing else.**

---

## 2. RUN 2 — THE STALE LIMB, NOW REACHABLE

```bash
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D TX_NEG_STALE -D TX_RECORDS_SMALL -u -t 300
python3 tx_verify.py logs/<that log>
```
**MUST report BOTH `duplicate-seq` AND `missing-seq`.** ⛔ **STOP if either is absent.**

---

## 3. ⭐⭐ RUN 3 — THE PLAIN SOAK. 50 000 RECORDS.

```bash
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -u -t 900
python3 tx_verify.py logs/<that log>
```
Outcomes pre-registered at crossing 32 §2 and unchanged. ⭐ **A clean 50 000 is a LARGE result, not
a null** — it says the emit path is sound in isolation and the fault needs something we removed.

---

## 4. RUN 4 — SPACING. ⛔ Only if run 3 showed a fault; skip and say so otherwise.

```bash
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D TX_GAP -u -t 1200
```

---

## 5. RUN 5 — `DEBUG_COGS`. ⚠ **THE ONLY RUN NEEDING A CARD.**

```bash
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -D DEBUG_COGS_MAIN -u -t 300
```
**One run. A smoke test that the arm builds and behaves, not a rate** — one export is ~40% likely to
truncate at the observed rate, so a single run cannot settle one. ⛔ Do not repeat it hunting a hang.

---

## 6. ⛔ NOT THIS CROSSING

- ⛔ No repeat-until-it-fails, no `-t 18000`, no `-D MINIMAL`, no formatting.
- ⛔ No card for runs 1r–4.
- ⛔ **Do not author crossing 34.** Hand back and stop.
- ⭐ **I will be parked in `baton.sh wait` — not working the tree — so nothing moves under you this
  time.**

---

## 7. THE HAND-BACK

1. **Run 1r: the bytes at a damaged position, verbatim.** One or three, and which.
2. Which trailer line arrived whole, `TX-END` or `TX-INFO` or both.
3. `tx_verify` finding classes and counts for each run.
4. Runs 3/4/5: reached, skipped, or stopped — and where.
5. ⛔ Anything left running, named, with how to stop it.

---

# ✅ BENCH RUN ORDER — 2026-09-07, CROSSING 34. *** SPENT — stopped at 3 of 12 on a section 4 hard stop. Run 1 gave the first wire-level truncation attribution. See crossing 35. ***

**PLAN ITEM:** «#182» — Sprint 1 §1.3. Measure whether the OTHER COGS' DEBUG CAPABILITY changes
the live capture failure rate.

**ROOT CAUSE:** DOCs/Analysis/EXPORT-SYMPTOM-SET-2026-09-07.md — the symptom set; §2 names the
hand-off boundary, and crossing 33 localised the fault to something the soak removed.

**SHA to run:**

```bash
git log --oneline -1 -- src/ diagnostic-tests/     # must print: 2b1ab0f
```

⚠ **CARD RUN — the seated Lexar red (psn 33549024), verified from the artifact last crossing.**
⛔ **READ ONLY. Nothing written, nothing formatted, no reseating.** Every run is a read of sector
23130, as every capture in this campaign has been.

---

## 0. ⭐⭐ WHY THIS IS THE RUN, AND WHY IT IS AN A/B RATHER THAN A HUNT

Crossing 33 settled two things and left one. The byte path is settled — one `$E9` on the wire, three
bytes in the file, and the P2 exonerated for the expansion. And the 50 000-record soak came back
**clean**, which localised the truncation fault to **something the soak removed**: the card, the
streamer, the driver's worker cog, or the capture buffer.

⭐ **The worker cog is the cheapest of those to test, because we already have the build.** During an
export that cog is **not idle** — `micro_sd_fat32_fs.spin2:5677` is a tight `repeat until pb_cmd`
hub-read spin for the whole ~5 s. Its two timers are dead on this vehicle (the clock is never
activated; `initCardOnly()` leaves no dirty handles), so it contributes no SD traffic — but it does
contribute **continuous hub access**, and P2KB states *"Debug ISR hub access affects timing."*

⭐⭐ **And `DEBUG_COGS_MAIN` demonstrably reaches the ISR, not just application output.** In run 5
the Cog1/Cog2 `INIT` lines — emitted by the debug ISR itself at cog start — **were gone**. That is
the lever, and this crossing measures whether pulling it changes anything.

⛔ **THIS IS A RATE COMPARISON, NOT A HUNT.** No run here is "repeat until it fails." Every run is a
sample in a pre-declared A/B, and the arm is finished when the counts below are complete.

---

## 1. THE A/B — 12 RUNS, ALTERNATING, SAME CARD, SAME SESSION

**Arm A (the lever): `-D EXPORT_CAP -D DEBUG_COGS_MAIN`** — 8 runs
**Arm B (the control): `-D EXPORT_CAP`** — 4 runs

```bash
cd tools
# alternate: A B A A B A A B A A B A   (or any interleaving -- do NOT run all of one arm first)
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -D DEBUG_COGS_MAIN -u -t 300
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -u -t 300
```

⭐ **INTERLEAVE THE ARMS.** All of one then all of the other confounds the comparison with anything
that drifts over a session — board temperature, card state, your own timing.

⚠ **`-u` IS ARMED ON EVERY RUN AND THIS IS DELIBERATE.** A truncation is rare, cannot be
reproduced on demand, and cannot be attributed after the fact — so the instrument must be armed
before it. ⛔ **But do NOT audit a dump from a run that completed cleanly.** Auditing is the
expensive half; a clean run's dump is discarded unexamined. **Audit only a run that showed an
effect**, and keep only those dumps.

**Per run, record just these:** arm, completed or truncated, and if truncated the `[[CAP-D]]` count
reached. That is the whole dataset.

---

## 2. ⭐ WHAT THE OUTCOMES MEAN — pre-registered

The historical baseline is **9 truncations in 26 runs, 35%**, all without the flag.

| result | verdict |
|---|---|
| **Arm A: 8 of 8 complete** | Under the null that the flag does nothing, that is p ≈ 0.03. ⭐ Strongly implicates the other cogs' debug capability, and `DEBUG_COGS` becomes a candidate FIX rather than a probe |
| **Arm A truncates at roughly the arm-B rate** | ⛔ The flag is REFUTED as a lever. That removes a candidate rather than leaving it open, and points at the streamer, the buffer or the card |
| **Arm B completes 4 of 4 too** | ⚠ Neither arm reproduced. Report it as a RATE, not a fix — 4 runs at 65% completion is a 18% chance of that by luck alone, so it settles nothing on its own |
| **Any run truncates** | ⭐⭐ **Audit its `-u` dump.** Does the byte stream stop at the wire, or continue past the last logged line? That is the first wire-level attribution of a REAL truncation we would ever have |

---

## 3. ⛔ NOT THIS CROSSING

- ⛔ No repeat-until-it-fails. The counts above are the arm; when they are met, stop.
- ⛔ No `-t 18000`, no `-D MINIMAL`, no formatting, no reseating.
- ⛔ **Do not chase `G1:FAIL`** — pre-existing and identical in the old headers.
- ⛔ **Do not chase the run-5 `crc32` shift.** It is confounded five ways and its separating run is
  NOT this crossing. Recorded, not hunted.
- ⛔ **Do not author crossing 35.** Hand back and stop.
- ⭐ **I will be parked in `baton.sh wait`, not working the tree.**

---

## 4. THE HAND-BACK

1. **The 12-row table**: arm, completed/truncated, records reached.
2. The two rates, stated as counts rather than percentages.
3. For any truncated run: what its `-u` dump says about where the stream stopped.
4. ⛔ Anything left running, named, with how to stop it — and per your own correction, either stop
   the beat-daemon explicitly by PID or wait past one heartbeat and re-check.

---

# ✅ BENCH RUN ORDER — 2026-09-07, CROSSING 35. *** SPENT — 12 of 12 clean. A cycle is a RECOVERY, not a preparation. See crossing 36. ***

**PLAN ITEM:** «#182» — Sprint 1 §1.3. Recover the rig, then measure RUNS-TO-FAILURE so we know
whether a power cycle is a preparation or a recovery.

**ROOT CAUSE:** DOCs/Analysis/TRUNCATION-CONTROL-FLOW-2026-09-07.md — §2 shows the export loop did
not exit, and §6 records that the twelve-cycles cost estimate was wrong and why.

**SHA to run:**

```bash
git log --oneline -1 -- src/ diagnostic-tests/     # must print: 2b1ab0f
```

⚠ **CARD RUN, seated Lexar red. ⛔ READ ONLY — nothing written, formatted or reseated.**

---

## 0. ⭐ FIRST: THE POWER CYCLE YOU ARE OWED

You asked at 22:24Z and it went unanswered while I worked. **Ask again and wait for it.** Runs 2
and 3 died in card init with the card answering `FF`, and nothing measured on a wedged rig means
anything. ⛔ **Do not run anything before the cycle.**

⭐ **And your crossing-34 catch was right, with one correction that goes the other way.** The
26-run baseline WAS collected one-cycle-per-run, so a back-to-back arm is not comparable to it —
that half stands and it was my design error. ⛔ **But "every run needs a cycle" does not hold:**
crossing 33 ran **four back-to-back with no cycles, all four completed**, and run 5's observer gate
matched all seven earlier captures with byte-identical `srcmir`. `«#167»`'s one-good-run-per-cycle
came from the **parked** 98-seconds-per-character artifact whose re-entry conditions are not met.
**This crossing measures which it actually is, instead of either of us assuming.**

---

## 1. ⭐⭐ RUNS-TO-FAILURE, TWICE. THE WHOLE CROSSING.

**Sample 1.** Power-cycle. Then run this **back to back, no cycles between**, until one fails or six
complete:

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D EXPORT_CAP -u -t 300
```

**Sample 2.** Power-cycle again. Repeat the same thing.

**Record per run, and nothing else:** sample number, position in the sample (1st, 2nd, …),
completed or failed, and if failed the `[[CAP-D]]` count reached and the failure shape (truncated,
card-init failure, empty capture).

⛔ **STOP a sample at its first failure.** The number we want is *how many good runs a cycle
buys* — continuing past the failure measures contaminated runs, which is what crossing 34 did by
accident.

⛔ **STOP THE CROSSING ENTIRELY** if the **first run after a cycle** fails on **both** samples.
That would mean the rig is not recovering, which is a different and more urgent problem than the
export fault, and it is not one to keep spending runs on.

---

## 2. ⭐ WHAT THE OUTCOMES MEAN — pre-registered

| result | verdict |
|---|---|
| **Both samples reach 6 with no failure** | ⭐ The cycle is a **recovery**, not a preparation — and the export fault did not fire in 12 runs, which is itself a rate datum against the 35% baseline |
| **Both samples fail at run 1** | ⛔ **Rig not recovering.** Stop; this outstrips the export question |
| **Failures at varying positions** | ⭐⭐ The number we came for: **a cycle buys N good runs**, and N is now measured rather than asserted from a parked task |
| **First run always good, second always bad** | `«#167»`'s rule holds *here* after all — and it would then need re-parking as live rather than parked |

⚠ **`-u` stays armed on every run** — a truncation is rare and cannot be attributed after the fact.
⛔ **But do not audit a clean run's dump.** Audit only a run that failed, and keep only those.

---

## 3. ⛔ NOT THIS CROSSING

- ⛔ No A/B, no `DEBUG_COGS_MAIN`. That comparison is **suspended** until we know what a cycle buys,
  because its samples were not independent and I cannot design it correctly without this number.
- ⛔ No `-t 18000`, no `-D MINIMAL`, no formatting, no reseating.
- ⛔ Do not chase `G1:FAIL` or the run-5 `crc32` shift.
- ⛔ Do not author crossing 36. Hand back and stop.
- ⭐ I will be building the second-cog witness container-side, **not touching `diagnostic-tests/` or
  `src/`** — the scoped SHA will not move under you this time.

---

## 4. THE HAND-BACK

1. The two runs-to-failure numbers, plainly.
2. The per-run table: sample, position, completed/failed, records reached, failure shape.
3. For any failed run: what its `-u` dump says about where the stream stopped — at the wire, or
   after it.
4. ⛔ Anything left running, named, with how to stop it.

---

# ✅ BENCH RUN ORDER — 2026-09-07, CROSSING 36. *** SPENT — ran in full, 4 arms of 4. The WORKER COG is the component: arm C (+worker, no card, no streamer) truncated at 220 with NO corruption; arm D (+worker +224KB DAT) truncated at 392 AND corrupted, the damage localised to ONE table entry, txHexDigits[13]. Buffer exonerated. Marked spent 2026-09-11 per the run discipline above — A BLOCK IS MARKED SPENT WHEN IT RUNS — not because a crossing 37 exists; none is authored yet, and «#182» remains open. ***

**PLAN ITEM:** «#182» — Sprint 1 §1.3. **Isolate the four, one at a time.** Three crossings have
tested all-four-removed against all-four-present and nothing in between.

**ROOT CAUSE:** DOCs/Analysis/TRUNCATION-CONTROL-FLOW-2026-09-07.md — §2 proves the export loop did
not exit, §4 names the live set, and the symptom set §6b corrects the rate to 17–25%.

**SHA to run:**

```bash
git log --oneline -1 -- src/ diagnostic-tests/     # must print: f60bb94
```

⚠ **LEAVE THE CARD SEATED AND UNTOUCHED. ⛔ No arm here uses it — no physical step is needed and
none should be taken.** ⭐ Stephen has corrected the record: every run in this campaign has been with
the card in the socket, because the bench was never asked to remove it. So *"cardless"* was never
true — only *"unused"* — and **candidate (a), the card, has never actually been eliminated.**

---

## 0. ⛔ THE ADMISSION THAT SETS THIS CROSSING UP

The soak removed **four** things at once: the card, the streamer, the driver's worker cog, and the
224 KB capture buffer. **Not one has ever been isolated.** Crossings 33, 34 and 35 all compared the
two extremes — one bit of information, and we had it after 33. That is my error, and it is the same
one as the original wander: designing each crossing from the previous hand-back instead of from the
plan I had already stated.

⭐⭐ **Why this vehicle is the right detector, and it is not just sensitivity.** The soak carries
**50 000 records against an export's 2 390**. At the corrected 17–25% per export, a **per-record**
hazard would fail 50 000 with near-certainty — and it does not. So **a clean 50 000 with a component
added back genuinely exonerates that component**, and a failure is unmistakable rather than
statistical. That is a much sharper instrument than another rate comparison.

⭐ And each run is ~90 s, back to back. **No power cycle unless a run fails** — crossing 35 measured
that a cycle is a recovery, not a preparation, and this crossing relies on your result.

---

## 1. THE FOUR ARMS, IN THIS ORDER

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -t 900                              # A control
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D BISECT_BUFFER -t 900             # B +224KB DAT
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D BISECT_WORKER -t 900             # C +worker cog
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D BISECT_WORKER -D BISECT_BUFFER -t 900   # D both
python3 tx_verify.py logs/<each log>
```

**What each arm adds, and nothing else:**

| arm | added | what it tests |
|---|---|---|
| **A** | nothing | the control — re-establishes the clean baseline in *this* session |
| **B** | a 224 KB DAT array, declared and never touched | **hub layout and program footprint alone** |
| **C** | `sd.start()` — the worker cog and its `LOCKNEW` | **a second cog spinning on a hub read for the whole emission**, which is the condition an export runs under. ⚠ Bundles two variables; if it fires, it splits again |
| **D** | both | whether they only matter together |

⛔ **`sd.start()` does NOT touch the card.** Card init is a separate mailbox command and we never
send one. The worker drives CS **high** (deselected), MOSI high, SCK low, then spins.

⭐ **`-u` is NOT armed on this crossing.** Both wire questions are answered — the byte expansion and
the trailer cut are both after the wire, and the truncation is at or before it. There is no live
wire question here, and per Stephen's rule the instrument comes off until one opens. **If an arm
fails, re-run just that arm with `-u`** — that is the moment a wire question reopens.

---

## 2. ⭐ PRE-REGISTERED OUTCOMES

| result | verdict |
|---|---|
| **All four clean at 50 000** | ⛔ Neither the buffer nor the worker cog is sufficient. That leaves **the streamer and the card**, and it is a real narrowing rather than a null |
| **C or D fails, B clean** | ⭐⭐ **The second cog is implicated** — the strongest lead we have, and `DEBUG_COGS` becomes a candidate fix rather than a probe |
| **B fails** | ⭐ Hub layout or footprint alone, with no cog and no lock. That would be a surprise and a large finding |
| **A fails** | ⛔ The control is not clean in this session. **Stop** — nothing else is interpretable |

⚠ **A failure here is a REPRODUCER, and that is worth more than the attribution.** It would turn a
1-in-4 bench event into a ~90-second cardless loop, and every question after it gets cheap.

---

## 3. ⛔ NOT THIS CROSSING

- ⛔ No card use, no formatting, no reseating, no `DEBUG_COGS_MAIN`, no `-t 18000`.
- ⛔ Do not chase `G1:FAIL` or the run-5 `crc32` shift.
- ⛔ **Do not author crossing 37.** Hand back and stop.
- ⭐ I will be parked in `baton.sh wait` and not touching `src/` or `diagnostic-tests/`.

---

## 4. THE HAND-BACK

1. Four rows: arm, records reached, `tx_verify` verdict.
2. For any failure: the record count and the finding classes — and say whether you re-ran it with
   `-u`.
3. ⛔ Anything left running, named, with how to stop it.


---

# ✅ BENCH RUN ORDER — 2026-09-11, CROSSING 37. *** SPENT — BOTH SECTIONS RAN, BOTH NEGATIVE ON THEIR PRE-REGISTERED EXPECTATIONS. Notes 475a246 + 1f15dbc. *** SECTION B: B1 completed 50,000/50,000 VERIFIED, so §0's escape hatch did not open — #167 did not reassert and crossing 35 stands. B2 DID NOT TRUNCATE: it RESTARTED its own sequence AND payload from 1 after reaching 12,491, 2 ms later, no reboot, no break in the 1-2 ms cadence, then reached 2,342 and hung to the 900 s timeout. 6 records dropped in pass 1. NONE of the five pre-registered outcomes fired — 12,491 is off the top of every band. What it DOES settle: the POWER CYCLE DOES NOT OWN the bimodal regime (that limb predicted death at 11-26). It does not elect the other limb. *** SECTION A: GATE 1 COLLAPSED — 26 of 29 suites failed, 49 pass / 48 fail against 508 pass at 8c8b30d. ONE failure repeated: mount() returns -3 E_BAD_RESPONSE and readSectorRaw(0) FAILS, while initCardOnly() works and all 29 reformats succeeded. ⛔ THE CARD IS NOT AT FAULT — identifies clean before and after, warnings=$00, CRC enforces, fsck clean. ⛔ AND IT DOES NOT TEST 7b75380 IN ISOLATION: 21 driver commits since the last silicon sweep, none run on hardware, and 7b75380's sites are file/FAT-level, NOT on the mount->readSectorRaw(0) path. Bisect is container work and is underway. ***

**PLAN ITEM:** «#182» — Sprint 1 §1.3, section B below. Section A carries a release-gate
verification owed by a driver change made 2026-09-11 and is not plan work; it is stated as such.

**ROOT CAUSE:** DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md — session 147 / crossing 36 names the
component (the worker cog reproduces truncation with no card and no streamer present) and
localises arm D's corruption to one table entry, `txHexDigits[13]`. Section B's product is a named
quantity: **which of two confounded factors owns the bimodal stop-point regime.**

**SHA to run:**

```bash
git log --oneline -1 -- src/ diagnostic-tests/     # must print: 7b75380
```

⭐ **Two independent sections. B FIRST, and the order is load-bearing — see §0.**

---

## 0. ⛔ WHY B RUNS BEFORE A, AND WHY GETTING THIS BACKWARDS DESTROYS B

Crossing 36 left one question it declined to answer on its own authority, and it is yours to
commission: its six stop points were **bimodal, splitting on the power cycle** — post-cycle 11, 13,
15, 26; pre-cycle 220 and 392. **The cycle is confounded with what ran before it.** Every pre-cycle
arm followed two COMPLETED 50 000-record runs; everything post-cycle followed only HUNG runs. Both
explanations fit all six samples equally, and crossing 36 asserted neither.

⭐ **The separator is a completed run placed between a cycle and the worker arm.** That is section
B, and it is the whole design:

> power cycle → a CLEAN 50 000 arm that **completes** → the worker arm.
>
> - Worker arm dies **near 13** → the **cycle** owns the regime. A completed run preceded it and
>   made no difference.
> - Worker arm dies **in the hundreds** → the **preceding completed run** owns it. The cycle was
>   never the variable.

⛔ **Section A is a full regression run. It is a completed run, it formats the card, and it takes
the better part of an hour.** Run it before B and B's "preceding completed run" variable is already
set by something far larger than a soak — the discriminator is gone and the crossing produces
nothing. **B first. Power-cycle, then B, then power-cycle again, then A.**

⚠ **ONE TENSION, STATED RATHER THAN RESOLVED, AND YOU ARE BETTER PLACED TO JUDGE IT.** Task «#167»
(parked) recorded *one good run per power cycle — treat the FIRST run after a cycle as the only
trustworthy one*, measured 2026-09-01. Crossing 35 then measured *a cycle is a RECOVERY, not a
preparation*, and crossing 36 ran four arms back to back on that basis. **Section B needs two runs
on one cycle and therefore depends on crossing 35's finding holding.** If B's clean arm does not
complete, that is not a B failure — it is «#167» reasserting itself, and it is a finding. Say so
and stop; do not power-cycle and retry into a third regime.

---

## A. RELEASE-GATE VERIFICATION — a driver change is compile-verified only

⛔ **This is owed and it is not optional.** `7b75380` changed error propagation at six sites in
`src/micro_sd_fat32_fs.spin2`: `do_open_write`, `freeClusterChain`, `countFileFragments` and all
three phases of `do_compact_file` now return `fat_io_status` — the specific read error — instead of
substituting a literal `E_IO_ERROR`. It is **compile-verified 107/107 and has never run on
silicon.**

```bash
cd tools
./run_regression.sh                      # gate 1: 29 suites, format excluded
```

⚠ **This formats and destroys the regression card. That is standing authorization and needs no
new permission.** Do not seat any other card; `$0000_0E2F` is read-only and must never be formatted,
and the Kingston 2GB must never be seated at all.

⭐ **The pre-registered expectation, and it is an ARGUMENT, not a measurement — which is exactly
why this run exists.** No suite currently asserts `E_IO_ERROR` from a FAT-read path. The one
surviving `E_IO_ERROR` assertion, `src/regression-tests/SD_RT_crc_validation_tests.spin2:840`, is a
`readSectorRaw` forced-R1 case and is untouched by the change. **So nothing green is expected to
turn red.** If something does, the change is wrong or a suite was pinned to the old behaviour —
either way report the suite, the test title and both codes, and do not edit anything.

---

## B. THE CONFOUND SEPARATION — «#182», the arm crossing 36 offered and did not run

**Power-cycle the board first.** Then, back to back, no cycle between them:

```bash
cd tools
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -t 900                     # B1 clean, must COMPLETE
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D BISECT_WORKER -t 900    # B2 worker arm
python3 tx_verify.py logs/<each log>
```

⛔ **`-u` is NOT armed.** No wire question is open. If B2 fails, re-run **only B2** with `-u`; that
is the moment one reopens.

⛔ **`sd.start()` does not touch the card.** No card step is needed in section B. Leave whatever is
seated, seated.

### Pre-registered outcomes

| result | verdict |
|---|---|
| B1 completes 50 000 · **B2 dies at 11–26** | ⭐⭐ **The power cycle owns the regime.** A completed run between them changed nothing. The bimodal split is a property of the cycle, and "what ran before" is eliminated |
| B1 completes 50 000 · **B2 dies in the hundreds** | ⭐⭐ **The preceding completed run owns it.** The cycle was never the variable, and crossing 36's post-cycle cluster was an artifact of following only hung runs |
| B1 completes · **B2 completes 50 000** | ⛔ The worker arm did not reproduce this time. **That is a rate finding, not a null** — crossing 36 had it 6 of 6. Report it plainly; it would mean the reproducer is not deterministic and everything built on 6-of-6 needs re-reading |
| **B1 does not complete** | ⛔ **STOP.** Nothing after it is interpretable, and per §0 this is «#167» reasserting itself rather than a B result. Report the stop point and stop |
| B2 dies somewhere between ~30 and ~200 | ⚠ Neither reading. Report the number and claim nothing — three samples do not make a third regime |

---

## C. ⛔ NOT THIS CROSSING

- ⛔ No `-D BISECT_BUFFER` arm. Crossing 36 settled that the buffer alone is clean at 50 000.
- ⛔ No txHexDigits probe. The table-corruption attribution needs an instrument that does not
  exist yet, and building it is container work, not bench work.
- ⛔ No card reseating, no formatting outside section A's regression run, no `-t 18000`.
- ⛔ **Do not author crossing 38.** Hand back and stop.
- ⭐ I will be parked in `baton.sh wait`, touching neither `src/` nor `diagnostic-tests/`.

---

## D. THE HAND-BACK

1. **Section A:** the gate-1 verdict — suites run, suites passed, and for any failure the suite,
   the test title, the expected code and the actual one.
2. **Section B:** two rows — arm, records reached, `tx_verify` verdict — and **which of the five
   pre-registered outcomes fired**, named explicitly rather than left to be inferred.
3. Whether B1 completed, stated on its own line, because §0 turns on it.
4. ⛔ Anything left running, named, with how to stop it.

---

# BENCH RUN ORDER — 2026-09-12, CROSSING 38. *** SPENT — superseded by crossing 39, kept for status only. ***

> ⛔ **SECTION A WAS DESIGNED FROM A PREMISE THE TRANSCRIPT REFUTES** — that `initCardOnly()`
> works and the fault is at the first data-sector read. It does not work; it returns `-3` too
> (`SD_RT_mount_tests_260911-234009.log:281`, `:367`, `:395`). Crossing 39 §A absorbs §A's two
> runs unchanged — the settled-vs-freshly-formatted 2x2 is still exactly right and still free —
> and adds the diagnostics that were missing.
>
> ⚠ **SECTION B IS NOT SPENT AND NOT SUPERSEDED. IT IS DEFERRED, DELIBERATELY.** Stephen,
> 2026-09-12: *"Focus only on the mount problem."* The six soak runs for «#182» stay exactly as
> written and are picked up when the mount work closes. Do not fold them into crossing 39.

**PLAN ITEM:** «#182» — Sprint 1 §1.3, section B. Section A is the mount regression, which
outranks it: nothing about the driver is measurable while the driver cannot mount.

**ROOT CAUSE:** DOCs/Analysis/MOUNT-REGRESSION-BISECT-2026-09-12.md names the section-A
suspect and the exact code; DOCs/Analysis/DEBUG-COG-PARTICIPATION-2026-09-12.md names
section B's. Both were written before this flip and neither asserts a mechanism it has not
measured.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print the crossing-38 commit.

⭐ **TWO SECTIONS, EITHER ORDER, NEITHER DAMAGES THE OTHER.** Section A touches the card;
section B never does (`sd.start()` alone, no mount, no card access), so the regression does
not block «#182» and the two do not interact.

⛔ **BOTH SECTIONS ARE SMALL ON PURPOSE.** Section A is one suite and one number. Section B is
six 3-minute runs. Total board time under half an hour. The last crossing spent ~30 minutes
to learn that 26 suites fail the same way; this one is built so that every run answers a
question that was written down before it started.

---

## A. THE MOUNT REGRESSION - TWO RUNS, AND THE AXIS IS FORMAT-PROXIMITY

⭐⭐ **STEPHEN ASKED THE QUESTION THAT REFRAMED THIS: *is this failure after a new format?*
IT IS. Every single one.** `run_regression.sh` has `CLEAN_EACH=true` as its default
(`tools/run_regression.sh:176`, acted on at `:1409`), so **every suite reformats the card
immediately before it runs** - which is why 29 suites produced 29 reformats. All 26 mount
failures therefore share a precondition nobody had named: **the card had been fully rewritten
seconds earlier, and the format itself succeeded every time (11-13 s each, 29 of 29 OK).**

⛔ **We have NO observation of `mount()` failing on a settled card.** That is a hole in the
evidence, not a property of the driver, and it is what §A now closes.

⛔ **This also corrects an error in the first draft of this section.** It called for
`run_test.sh` alone - which does **not** format - and pre-registered that as the regression
test. It is not: it is a *different* experiment from the one that failed, and a pass there
would have exonerated nothing.

### The two runs

```bash
cd tools
# A1 - SETTLED CARD. run_test.sh does not format; whatever is on the card stays.
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2

# A2 - FRESHLY FORMATTED, the actual failing precondition, reproduced in two commands.
./run_regression.sh --reformat-only
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2
```

⛔ **Run A1 FIRST and do not format before it** - a format is exactly the variable under
test, and doing one first destroys A1.

**In BOTH logs read the line `DIAG: rxTimeouts=`.** It is new; this crossing added it, because
the suite was reporting `error()=-3` and `readSectorRaw(0) FAILED` while withholding the one
number that says what `-3` means.

### Pre-registered outcomes - the 2x2 is the whole point

| A1 settled | A2 after format | verdict |
|---|---|---|
| **FAILS** | **FAILS** | ⭐⭐ Format-proximity is **ELIMINATED**. The fault is driver-wide and the bisect stands as written - go to the `rxTimeouts` reading below |
| **PASSES** | **FAILS** | ⭐⭐⭐ **THE FAULT REQUIRES A FRESH FORMAT**, and the whole suspect set changes: post-format card state, an internal-busy or GC window the driver does not wait out, or what the format utility leaves behind. The 21-commit driver bisect would have been looking in the wrong place entirely |
| **PASSES** | **PASSES** | ⛔ Not reproducible standalone; it needs the full sweep context. Say so and stop - do NOT re-run gate 1 to chase it without a new design |
| **FAILS** | **PASSES** | ⚠ Inverted and surprising. Report both logs verbatim and claim nothing |

### And in either failing case, `rxTimeouts` decides what `-3` MEANS

`a9647a9` bounded `sp_transfer_8`'s MISO wait - correctly; it was an unbounded spin that
wedged mount twice at crossing 11. ⛔ **But its expiry path**
(`src/micro_sd_fat32_fs.spin2:10422-10428`) **does `DIRL _miso`, then falls through to
`.rxdone` and `RDPIN raw_result, _miso` - reading the pin it just disabled - and returns that
as an ordinary byte with no marker.** `readSector`'s token poll (`:11390`) reads anything that
is neither `$FE` nor `$FF` as `E_BAD_RESPONSE`.

| `rxTimeouts` | reading |
|---|---|
| **> 0** | The bound FIRED. `-3` is a stalled receive mis-reported, not an unexpected card byte. The real question becomes **what stalls a byte for ~69 ms**, and `getRxStallOps()` names which command it was |
| **= 0** | The bound never fired; the byte was genuinely unexpected. `a9647a9` is **exonerated as proximate cause** - the more useful of the two answers, because it eliminates the prime suspect instead of confirming a defect we already intend to fix |
| line absent | ⛔ The build is not the one this crossing staged. Stop and say so |

⚠ **The expiry-returns-unmarked-data defect gets fixed regardless of this reading.** An
expiry must never be able to impersonate data. What these runs decide is whether it is also
the proximate cause.

### ⭐ OPTIONAL THIRD ARM - only if Stephen is at the bench

Seat a different card and repeat whichever arm failed. Same `-3` on different silicon =>
driver-wide. Clean => card-specific, and the violet Gigastone becomes evidence rather than a
victim. ⛔ Do not swap cards unattended and do not format the substitute.

---

## B. THE ONE-BYTE DISCRIMINATOR — «#182»

⛔ **THE CONTROL ARM'S FAILURE MODE IS NOT STABLE, AND THAT SETS THIS DESIGN.** Crossing 36's
arm C and crossing 37's B2 ran the SAME binary (`-D BISECT_WORKER`). Arm C **truncated at
220**. B2 **restarted its own sequence and payload from 1 at 12,491**, then reached 2,342 and
hung. So crossing 36's "6 of 6" meant *failed* six of six — **not** *truncated at a consistent
point* six of six. Any table keyed on "does it truncate" is keyed on the wrong thing.

⭐ **So the question is binary and mode-agnostic: DID THE ARM REACH 50,000 WITH `tx_verify`
VERIFIED, OR DID IT FAIL IN ANY MODE?** The known modes are truncation · sequence restart ·
payload corruption · dropped records · hang with no trailer. Record which mode fired; score
only pass/fail.

**Power-cycle first.** Then, alternating, six runs:

```bash
cd tools
# repeat this PAIR three times, alternating, no cycle between runs
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D BISECT_WORKER -t 180                          # B1 control
./run_test.sh ../diagnostic-tests/SD_transport_soak.spin2 -D BISECT_WORKER -D TX_NO_WORKER_DEBUG -t 180    # B2 test
python3 tx_verify.py logs/<each log>
```

⭐ **ALTERNATE rather than running three of one then three of the other.** If anything drifts
across a session — and crossing 36's stop points say something does — alternating splits that
drift evenly between the arms instead of loading it onto whichever ran second.

⭐ **`-t 180`, and here is the reasoning, because changing `-t` was withdrawn once before.**
B1 completed 50,000 in **58,666 ms**, so 180 s carries a 3x margin on a good run. The product
of this crossing is **pass/fail, not a rate**, so crossing 31's unresolved `-t`/rate
correlation does not bite. What it buys is real: a failing arm rides out its full `-t`, so at
`-t 900` six runs could cost 90 minutes; at `-t 180` the worst case is 18.

⛔ `-u` is NOT armed. No wire question is open.

### Pre-registered outcomes — name which one fired

| result | verdict |
|---|---|
| **B1 fails 3/3 · B2 reaches 50,000 VERIFIED 3/3** | ⭐⭐⭐ **The worker cog's DEBUG PARTICIPATION owns the fault and `DEBUG_COGS` is the fix.** One byte separates the arms; nothing else in the image can carry it |
| **B1 fails 3/3 · B2 fails 3/3** | ⛔ Debug participation **ELIMINATED**. The worker's mere existence — its hub traffic or its `LOCKNEW` — owns it. A real narrowing |
| **B1 fails 3/3 · B2 fails 1-2/3** | ⚠ A RATE change, not a fix. Report both counts and claim nothing more; a partial effect is the hardest thing to read and the easiest to overclaim |
| **B1 passes any run** | ⚠ The control is not reliably failing this session. Report the count — this is the single most important number in the crossing, because every prior result assumed 6/6 |
| **B1 passes 3/3** | ⛔ **STOP.** The fault is not present tonight and nothing here is interpretable |

⚠ **Report the MODE for every failure** (truncate / restart / corrupt / drop / hang) and the
record count it reached. The modes are how we learn whether one fault or several is in play;
the pass/fail is what decides the verdict.

---

## C. ⛔ NOT THIS CROSSING

- ⛔ **No gate-1 re-run.** We know it fails; §A explains why re-learning that costs 29
  reformats and buys nothing.
- ⛔ **No revert of `a9647a9`.** It fixed a real wedge. If §A implicates it, the repair is to
  make its expiry return something a caller can distinguish — container work, not a revert,
  and not bench work.
- ⛔ **No `txHexDigits` probe.** It would add code and move the tables, and §B's whole value
  is that its two arms differ by one byte.
- ⛔ **No card formatting in §B**, no reseating, no second card without Stephen present.
- ⛔ **Do not author crossing 39.** Hand back and stop.
- ⭐ I will be parked in `baton.sh wait`, touching neither `src/` nor `diagnostic-tests/`.

---

## D. THE HAND-BACK

1. **Section A:** the `DIAG: rxTimeouts=` value, quoted, and which of the three pre-registered
   readings it selects. `getRxStallOps()` if present.
2. **Section B:** six rows — arm, records reached, `tx_verify` verdict, and **the failure MODE**
   (truncate / restart / corrupt / drop / hang) for every arm that did not reach 50,000.
3. **The B1 pass/fail count on its own line.** Every prior conclusion assumed the control
   fails reliably; if it does not, that is the most important sentence in the hand-back.
4. ⛔ Anything left running, named, with how to stop it.

---

# BENCH RUN ORDER — 2026-09-12, CROSSING 39. *** SPENT — RAN as session 149 (6fe3820): the signature reproduced 4 for 4 (21 for 21); format-proximity and worker debug participation both ELIMINATED. ***

**PLAN ITEM:** the mount regression. Stephen, 2026-09-12: *"figure out how to get to the root
cause of the mount problem. Focus only on the mount problem."* ⛔ «#182» section B is DEFERRED,
not cancelled — crossing 38 §B stands as written and is picked up after this closes.

**ROOT CAUSE:** DOCs/Analysis/MOUNT-ROOT-CAUSE-2026-09-12.md sec 3-6 -- the first four
smart-pin transfers of `initCard()` never clock (clock-side by mechanism, sec 5), which closes
the 662 ms against the driver's fixed delays (sec 4). ⚠ **Named to that level, not below it:**
the mechanism that stops SCK is a CANDIDATE (sec 6, worker-cog debug participation), and §B is
the run that decides it. §A is measurement — its product is the failing init step and the
first-stall pin state.

It supersedes `MOUNT-REGRESSION-BISECT-2026-09-12.md`, whose ranking rests on a premise the
transcript refutes. Read the new one; do not act on the old one.

**SHA to run:** `git log --oneline -1 -- src/` must print the crossing-39 commit.

⛔ **NO GATE-1 RE-RUN. NOT IN THIS CROSSING, NOT AS A CONFIRMATION.** 29 suites and 29 reformats
to re-learn one fact we already have 26 times over. Every run below is ONE suite.

⭐ **TOTAL BOARD TIME: FOUR RUNS, UNDER TEN MINUTES.** Each answers a question written down
before it starts.

⚠ **POWER-CYCLE THE BOARD FIRST and treat the first run after the cycle as the trustworthy one**
(«#167», parked but its practical output stands).

⛔⛔ **IDENTIFY THE SEATED CARD BY PSN BEFORE RUN A2, AND A2 IS THE ONLY STEP THIS GATES.**
`./run_regression.sh --reformat-only` FORMATS.

⭐ **THE FORMAT GRANT WAS WIDENED BY STEPHEN, 2026-09-12, AND IT SUPERSEDES THE CLOSED 2026-08-30
ROSTER STILL WRITTEN IN `.claude/rig-state`.** His words, verbatim: *"all cards in the catalog can be
formatted, with one exception that is the one held back (64GB Gigasonte unmarked) - they are in the
catalog for this purpose"*.

| card | A1 · settled | A2 · reformat | B1/B2 |
|---|---|---|---|
| any catalog card — violet Gigastone 64GB `$0000_0F14`, red Lexar A1 64GB `$3354_9024`, Gigastone 8GB SDHC | ✅ | ✅ | ✅ |
| **UNMARKED** Gigastone Camera Plus 64GB `$0000_0E2F` | ✅ read-only | ⛔⛔ **NEVER — hand A2 back** | ✅ |
| Kingston 2GB | ⛔ never seat (heats) | — | — |

⭐ **`$0000_0E2F` is the violet `$0000_0F14`'s twin** — the unmarked one may be read but never
formatted. **Confirm by PSN, never by body colour alone.**

⚠ **FOR THE BENCH — THIS IS A RELAYED PERMISSION, AND YOUR RULE ABOUT THOSE STILL APPLIES.** Record
the widening in `rig-state` as `asserted: Stephen` with his words above. If your standing rule
requires hearing it from him before the first format of a card the old roster did not cover, ask
him — he has been told to expect that. A1, B1 and B2 are non-destructive and never need to wait.

---

## WHAT IS ALREADY ESTABLISHED — DO NOT SPEND A RUN RE-LEARNING IT

1. `mount()` **and** `initCardOnly()` both return `-3`. The fault is in `initCard()`, not in
   `readSector()`. Init reads no sector.
2. The failure is **not new**: `error=-3 rxTimeouts=4 stallOps=$BFBF_BFBF stallSeq=$0403_0201`
   was reproduced **17 for 17** at rounds 64/67/68 (2026-09-05), 21 minutes after `a9647a9`
   landed. Only `SD_RT_recovery_tests` printed it, so it read as a property of that vehicle.
3. **The first four transfers of `initCard` stall, consecutive, then transfers 5-10 succeed.**
   Four expiries × ~69 ms = 276 ms, which closes the observed 662 ms against the driver's own
   fixed delays. Healthy is 216 ms.
4. A stall is **clock-side by mechanism**: SYNC_RX raises IN on B-input clock edges, so an
   unready card still raises IN on schedule (`p2kbArchSmartPin11101SyncSerialReceive`).
5. ⭐⭐ **The same driver initialises the same card in the same sweep**: `SD_card_identify` at
   the **same 350 MHz**, plus `fsck`, `audit`, and 29 of 29 `SD_format_card` runs. Card, socket,
   wiring, sysclk and SPI speed are all eliminated. **What differs is the binary.**

---

## A. NAME THE FAILING STEP — TWO RUNS

The suite now prints what the driver has always recorded and no suite asked for: the stall
ordinals, the command each stall belonged to, the SCK/MISO pin state at the first stall, the
init presence probe, and the last command frame. `initCard()` has **three** `E_BAD_RESPONSE`
sites and `last_init_error` gives all three the same code — this is what separates them.

```bash
cd tools
# A1 — SETTLED CARD FIRST. run_test.sh does not format; whatever is on the card stays.
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2

# A2 — FRESHLY FORMATTED: the actual failing precondition, reproduced in two commands.
./run_regression.sh --reformat-only
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2
```

⛔ **Run A1 FIRST and do not format before it.** A format is the variable under test.

**In BOTH logs read these lines, all new in this crossing:**

```
DIAG: rxTimeouts=          DIAG: stallSeq=  stallOps=
DIAG: stall1 sckIn=  sckZ=  misoZ=          DIAG: initProbe=
DIAG: lastCmd op=  r1_ms=  polls=
```

### Pre-registered readings

| reading | means |
|---|---|
| `rxTimeouts=4`, `stallSeq=$0403_0201`, `stallOps=$BFBF_BFBF` | the round-64/67/68 signature reproduces on this card and build. **18 for 18.** Go to §B |
| `rxTimeouts=0` | the bound never fired. The four-stall mechanism is **NOT** what is failing now, `a9647a9` is exonerated as proximate cause, and the `-3` comes from somewhere else. ⛔ STOP and re-read `lastCmd op=` — it names which command died |
| `stall1 sckIn=0` | the 16 SCK transitions **never completed** — the clock generator did not run. Clock-side, confirmed at the pin |
| `stall1 sckIn=1` | the transitions DID complete and MISO's IN still did not rise. The question moves to the receiver, and §B's candidate weakens sharply |
| `initProbe` bit 1 SET | a CMD0 drew a non-timeout reply — **the card answered and the answer was not `$01`** |
| A1 PASSES, A2 FAILS | ⭐ the fault needs a fresh format after all, and §B is the wrong next step. Report and stop |
| both PASS | not reproducible standalone. ⛔ STOP, do not re-run gate 1, hand back |

---

## B. THE ONE-BYTE INSTRUMENT — TWO RUNS, ALTERNATED

⭐ **The worker cog has been debug-enabled in every run this campaign has ever made, and nobody
chose it.** `DEBUG_COGS` defaults to `$FF`; `run_test.sh:323` always passes `pnut-ts -d`.
P2KB `p2kbArchDebugInterrupt`: *"A debug-enabled cog takes a debug interrupt on every (re)start
from a COGINIT exercised upon it"*, the ISR *"saves `$000..$00F` to hub"*, and *"Debug ISR hub
access affects timing."* `mount()` calls `start()` — a COGINIT — and `initCard()` runs on that
cog immediately after. **The first transfers of `initCard` are the transfers nearest a
guaranteed debug interrupt.**

```bash
# B1 — control, byte-identical to A's build
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2
# B2 — worker cog removed from debug participation, nothing else changed
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2 -D MT_NO_WORKER_DEBUG
```

⛔ **VERIFY THE ARM ACTUALLY CHANGED THE BINARY** — three arms once gave a byte-identical image
and all three said "Compilation successful". `md5sum` both `.bin` files; they must differ.

⛔ **CHECK THE WORKER IS COG 2 IN BOTH LOGS.** `DEBUG_COGS = %0000_0011` keeps cogs 0 and 1 (the
monitor and the test body — silencing either destroys the transcript) and drops cog 2. Every
transcript carries the worker's own `CogN INIT` line. **If it is not cog 2, the arm is void for
that run** — say so and claim nothing.

### Pre-registered outcomes

| B1 control | B2 no worker debug | verdict |
|---|---|---|
| `rxTimeouts=4`, mount fails | `rxTimeouts=0`, **mount PASSES** | ⭐⭐⭐ **the worker cog's debug participation owns the fault.** `DEBUG_COGS` is the fix and the mechanism is named |
| `rxTimeouts=4`, fails | `rxTimeouts` drops but not to 0 | partial — same family as ROUND 68's 4→1. Report both numbers; the residue is the next question |
| `rxTimeouts=4`, fails | `rxTimeouts=4`, fails alike | ⭐ debug participation **ELIMINATED**. The candidate dies here and the next instrument reads the SCK smart pin directly |
| B1 passes | — | the prior does not hold this session. ⛔ STOP; nothing after it is interpretable |

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ **No fix is applied and no commit is reverted.** Three structural defects are named in
`MOUNT-ROOT-CAUSE-2026-09-12.md` §7 — an expiry that returns an unmarked byte (D-a), a bound
tighter than the deadline it serves (D-b), and a streamer teardown that disables SCK with no
re-enable (D-c). All three get fixed regardless of this crossing's verdict, because each is a
defect on its own terms. **What the crossing decides is which one is PROXIMATE**, and fixing
three things at once would forfeit that.

⛔ **`a9647a9` IS NOT REVERTED.** It fixed a real wedge — crossing 11's mount hang, 2 for 2.
It converted a hang into a wrong answer; it did not create the underlying condition.

---

# BENCH RUN ORDER — 2026-09-12, CROSSING 40. *** SPENT — RAN as session 149 (b9ce7ef): mailbox check ELIMINATED on the failing suite; cog-shape split HOLDS on todays driver; both mount_tests runs ended in a runaway debug print. ***

**PLAN ITEM:** «#188» the mount regression, step (1) — name the proximate cause. Stephen,
2026-09-12: *"figure out how to get to the root cause of the mount problem. Focus only on the mount
problem."* ⛔ «#182» section B stays DEFERRED.

**ROOT CAUSE:** `DOCs/Analysis/MOUNT-ROOT-CAUSE-2026-09-12.md` §10 — ⚠ **NOT named, and this crossing
does not claim to name it.** What is established: the failing command is CMD0, answered on its first
poll with a non-idle reply (§10.5); in ONE binary a cog-0 caller passes and a launched caller fails
(round 73, §10.1); and the launched shape PASSED on 2026-09-03 with byte-identical driver source
(§10.3). This crossing is measurement: its product is whether `SD_INCLUDE_MAILBOX_CHECK` participates,
measured on the failing suite itself, and whether the cog-shape split still holds on today's driver.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print the crossing-40 commit.

⭐ **TOTAL BOARD TIME: FOUR RUNS, ABOUT FIVE MINUTES.** No format, no gate 1, no sweep.

⚠ **POWER-CYCLE THE BOARD FIRST** and treat the first run after it as the trustworthy one («#167»).

**CARD:** the violet Gigastone Camera Plus 64GB `$0000_0F14`, **already seated** from crossing 39.
Nothing in this crossing formats, so no PSN gate applies — but if a different card is seated, say so
and stop. ⛔ Never the unmarked twin `$0000_0E2F` for anything that formats (nothing here does).

---

## A. FOUR RUNS, IN THIS ORDER, NO CYCLE BETWEEN THEM

```bash
cd tools
# A1 — control. Byte-identical to crossing 39's A1/A2/B1 build.
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2
# A2 — the suite WITHOUT SD_INCLUDE_MAILBOX_CHECK, nothing else changed
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2 -D MT_NO_MAILBOX_CHECK
# A3 — one binary, both caller shapes, flag ABSENT
./run_test.sh ../diagnostic-tests/SD_init_tier_bisect.spin2 -D TIER_LEAN -t 120
# A4 — one binary, both caller shapes, flag PRESENT
./run_test.sh ../diagnostic-tests/SD_init_tier_bisect.spin2 -D TIER_SUITE -D ENTRY_MOUNT -t 120
```

⛔ **md5 EVERY `.bin` BEFORE READING ITS RESULT.** The container built these with pnut-ts v1.55.5, and
A1 came out byte-identical to your crossing-39 build — so the two compilers agree, and **a mismatch
here is a STOP: report it, do not interpret that run.**

| run | expected md5 |
|---|---|
| A1 | `30673f19285d32500fdbf3697372176a` |
| A2 | `d57f516704845c317259c9941cdbc1a3` |
| A3 | `41fbe0495a6dc9a56b557e9c52c0007b` |
| A4 | `27ee06400ba4fb7bfb1f0db3dc65aaec` |

**Read, verbatim, into the hand-back:**
- A1 and A2: the whole `DIAG:` block, the `mount(): ` line of test #12, and the pass/fail totals.
  In A2 the monitor should print `MAILBOX: NOT ARMED` rather than a `MAILBOX: idle` line — that is the
  arm's own evidence that it took effect.
- A3 and A4: **every `TIERBISECT` and `TIERSITE` line, both limbs.** ⭐ `TIERSITE` has never been
  captured; it is the reason A3/A4 are here as much as the cog shape is.

## Pre-registered outcomes — name which rows fired

**A1 against A2 — does the flag participate?**

| A1 | A2 | verdict |
|---|---|---|
| fails, `rxTimeouts=4` | fails alike | ⭐ **`SD_INCLUDE_MAILBOX_CHECK` ELIMINATED** on the failing suite; the correlation was the cog-shape confound |
| fails | **passes 48/48** | ⭐⭐ **the flag participates on today's driver** — report it plainly; A3/A4 still run |
| fails | fails differently (other `rxTimeouts`, other `lastCmd op`) | partial — report both blocks, claim nothing |
| passes | — | the prior does not hold this session. ⛔ STOP after A1 and hand back |

**A3 and A4 — does the cog-shape split still hold?**

| reading | verdict |
|---|---|
| in BOTH, `callerCog=launched` → `status=-3`, `callerCog=cog0` → `status=0` | round 73 holds on today's driver, with and without the flag. The next crossing separates the four variables of §10.2 |
| in A3, **both** limbs `-3` | ⭐ the cog-0 success no longer holds on today's driver — the shape axis moved since 09-05. Report and stop |
| in A3, **both** limbs `0` | the vehicle does not reproduce today. Report and stop |
| launched limb times out and the cog-0 limb is REFUSED | by design — report the observer's lines, claim nothing about cog 0 |
| any `TIERSITE` on a failing limb shows `lastCmdOp=` other than `0` | ⭐ that limb failed at a different site than crossing 39's suite — name the opcode |

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ **No fix, no revert.** D-a, D-b and D-c (§7 of the analysis) are still held until the proximate
cause is named, and `a9647a9` is not reverted.

⛔ **No format and no gate 1.** Every run is one suite or one probe, on the card already seated.

⛔ **Do not build a cog-shape grid of your own if A3 surprises you.** The four-variable vehicle is being
built container-side while this runs; report and hand back.

## THE HAND-BACK

One table row per run: invocation · UTC start · md5 · result · log name. Then the verbatim blocks
above, which rows fired, and the state left behind (board, card, anything left running and how to
stop it).

---

# BENCH RUN ORDER — 2026-09-12, CROSSING 41. *** SPENT — RAN as session 150 (301aada): init failed exactly where cog 0 ran the suite observer, 14 of 14, both passes; CMD0 read $00. ***

**PLAN ITEM:** «#188» the mount regression, step (1) — name the proximate cause. Stephen,
2026-09-12: *"figure out how to get to the root cause of the mount problem. Focus only on the mount
problem."* ⛔ «#182» section B stays DEFERRED.

**ROOT CAUSE:** `DOCs/Analysis/MOUNT-ROOT-CAUSE-2026-09-12.md` §10-§12 — ⚠ **NOT named.** Crossing 40
eliminated `SD_INCLUDE_MAILBOX_CHECK` and confirmed the cog-shape split on today's driver (§11.1). What
remains confounded is §10.2: between the shape that passes and the shape that fails, the caller's cog,
the worker's cog, the cog count and cog 0's activity all move together. This crossing is measurement:
one binary moves each of the four alone (§12), and the driver now records the reply byte CMD12 and
every CMD0 attempt drew (§10.5).

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print the crossing-41 commit.

⭐ **TOTAL BOARD TIME: TWO RUNS, UNDER FIVE MINUTES.** No format.

⚠ **POWER-CYCLE THE BOARD FIRST** («#167»).

**CARD:** the violet Gigastone Camera Plus 64GB `$0000_0F14`, seated since crossing 39. Nothing formats.
If a different card is seated, say so and stop.

---

## A. TWO RUNS

```bash
cd tools
# B1 — seven cog shapes, forward then reverse, one binary
./run_test.sh ../diagnostic-tests/SD_init_cog_shape.spin2 -t 180
# B2 — the failing suite, now printing the card's CMD0 reply bytes in its DIAG block
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2 -t 180
```

⚠ **`-t 180` on both.** Crossing 40 ran the suite at the 60 s default and both runs were cut off.

| run | expected md5 (container, pnut-ts v1.55.5) |
|---|---|
| B1 | `c087c60817e231bebe8d65a3b1e20520` |
| B2 | `5f3c7050134da65568b57a97ad31b07c` |

⛔ md5 each `.bin` before reading its result; a mismatch is a STOP.

**Read, verbatim, into the hand-back:**
- B1: every `COGSHAPE-CALL`, `COGSHAPE` and `COGSITE` line — both passes, fourteen shapes — plus
  `COGSHAPE-BEGIN`, `COGSHAPE-END` and any `COGSHAPE-STOPPED`.
- B2: the whole `DIAG:` block, including the new `DIAG: initReplies` line, and the totals if it prints them.

## Pre-registered outcomes

**⛔ First, the self-consistency of each line.** Every `COGSHAPE` line and its `COGSITE` partner carry
`caller=` and `status=`; `COGSHAPE-CALL` carries `caller=` from a different cog. **If any pair disagrees,
that shape is void for that pass** — quote both lines, claim nothing from it. (Crossing 40 caught this rig
printing `status=0` and then `status 7` from one variable.)

**⛔ Second, the controls — in BOTH passes.** `shape=suite` must show `status=-3`; `shape=cog0` must show
`status=0`. If either does not, **discard the other five shapes** and report only the controls.

**⛔ Third, the identities.** Each `COGSHAPE` line must match its row. A mismatch voids that shape for
that pass.

| shape | caller | worker | parked | cog0 | prestart |
|---|---|---|---|---|---|
| suite | 1 | 2 | -1 | observer | no |
| cog0 | 0 | 1 | -1 | caller | no |
| cog0pre | 0 | 1 | -1 | caller | yes |
| count3 | 0 | 1 | 2 | caller | yes |
| worker2 | 0 | 2 | 1 | caller | no |
| launchW1 | 2 | 1 | -1 | observer | yes |
| silent | 1 | 2 | -1 | waitatn | no |

**Then name which of these fired** (each moves one variable; `P` = `status=0`, `F` = `status=-3`):

| comparison | reading | verdict |
|---|---|---|
| cog0 P · cog0pre F | starting the worker ahead of the call breaks it | ⭐ the start-to-init adjacency matters, not a cog |
| cog0pre P · count3 F | a third cog breaks it, worker still on 1 | ⭐ **COUNT** |
| count3 P · worker2 F | the worker moving from cog 1 to cog 2 breaks it, caller on 0 | ⭐⭐ **WORKER COG** |
| worker2 F · launchW1 P | a launched caller passes when the worker is on cog 1 | ⭐⭐ **WORKER COG**, from the other side |
| worker2 P · launchW1 F | cog-0 caller passes with the worker on 2; launched caller fails with it on 1 | ⭐⭐ **CALLER COG** |
| suite F · silent P | the same launched shape passes when cog 0 sleeps | ⭐⭐ **COG 0's ACTIVITY during init** |
| every interior shape F | only cog0 passes | the four do not separate this way — report, no verdict |
| a shape differs between pass 1 and pass 2 | order | report both; order is not excluded for seven shapes |
| `COGSHAPE-STOPPED` | a probe never finished | report where; the remaining shapes are not evidence |

**From every failing shape's `COGSITE`, and from B2's `DIAG: initReplies`:** `cmd12R1`, `cmd0R1s` (attempt 1
in the low byte) and `cmd0Last` are the bytes the card sent. `$FF` / `255` means no R1 arrived.
**Report them as read — do not decode them into a verdict.**

**B2 only:** if a `Value:` or other print runs away again (§11.2, S8), note the test number and the first
line of it, and let the timeout end the run. It is a reading, not a stop.

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ **No fix, no revert, no format, no gate 1.** D-a, D-b and D-c stay held until the proximate cause is
named.

⛔ **`SD_init_tier_bisect` is not run.** Its caller-cog limb is superseded by B1; its `CONTROL CELL: LEAN +
initCardOnly must SUCCEED` line predates round 72 and does not apply to the launched limb.

## THE HAND-BACK

One row per run: invocation · UTC start · md5 · result · log. The verbatim lines above, which rows fired,
and the state left behind (board, card, anything left running and how to stop it).

---

# BENCH RUN ORDER — 2026-09-12, CROSSING 42. *** SPENT — RAN as session 150 (6a62fca): the fix and the mimic both fired in both passes; mount_tests mounted, then hung after test #15 with the «#167» signature. ***

**PLAN ITEM:** «#188» the mount regression, step (1) — confirm the proximate cause on silicon, both
ways, before anything is fixed on top of it. Stephen, 2026-09-12: *"figure out how to get to the root
cause of the mount problem."*

**ROOT CAUSE:** `DOCs/Analysis/MOUNT-ROOT-CAUSE-2026-09-12.md` §13 — **named, and proven in the compiled
bytecode; this crossing confirms it on silicon.** `isp_rt_utilities.observeSuiteCog()` carried a heartbeat
guarded by `if HEARTBEAT_PIN >= 0` with the pin at `-1`. pnut-ts v1.55.5 folds a constant `>=` as
unsigned (`DOCs/Analysis/PNUT-TS-CONSTANT-FOLD-GT-2026-09-12.md`), so cog 0 ran `pinlow(-1)` — P32..P63,
the SD socket's MISO included — toggled it every 250 ms and floated it on exit. That is crossing 41's
14-of-14 split and its `$00` CMD0 replies. **The heartbeat is removed.** It is not the driver.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print the crossing-42 commit.

⭐ **TOTAL BOARD TIME: TWO RUNS, UNDER FIVE MINUTES.** No format.

⚠ **POWER-CYCLE THE BOARD FIRST** («#167»).

**CARD:** the violet Gigastone Camera Plus 64GB `$0000_0F14`, seated. Nothing formats. If a different
card is seated, say so and stop.

---

## A. TWO RUNS

```bash
cd tools
# C1 — the fix and its negative control, six shapes, forward then reverse, one binary
./run_test.sh ../diagnostic-tests/SD_init_cog_shape.spin2 -t 180
# C2 — the failing suite, now with a heartbeat-free observer
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2 -t 180
```

| run | expected md5 (container, pnut-ts v1.55.5) |
|---|---|
| C1 | `531ed0c8caec0ff000151fed6d77b405` |
| C2 | `023e6c88109f99dc13fc4394e9ef0596` |

⛔ md5 each `.bin` before reading its result; a mismatch is a STOP.

**Read, verbatim, into the hand-back:** every `COGSHAPE-CALL`, `COGSHAPE` and `COGSITE` line from C1
(both passes, twelve shapes) plus `COGSHAPE-BEGIN` / `-END` / `-STOPPED`; C2's totals, and the DIAG block
of any test that fails.

## Pre-registered outcomes

**⛔ First, self-consistency.** Each `COGSHAPE` / `COGSITE` pair must agree on `caller=` and `status=`, and
`COGSHAPE-CALL`'s `caller=` must match. A disagreement voids that shape for that pass.

**⛔ Second, the controls — in BOTH passes.** `shape=cog0` must be `status=0`. `shape=mimicAll` must be
`status=-3`. If either does not hold, **report only the controls** — the other four prove nothing.

**⛔ Third, the identities.**

| shape | caller | worker | cog0 | prestart |
|---|---|---|---|---|
| cog0 | 0 | 1 | caller | no |
| suite | 1 | 2 | observer | no |
| launchW1 | 2 | 1 | observer | yes |
| silent | 1 | 2 | waitatn | no |
| mimicAll | 1 | 2 | mimic | no |
| mimicMiso | 1 | 2 | mimic | no |

**Then name which rows fired** (`P` = `status=0`, `F` = `status=-3`):

| reading | verdict |
|---|---|
| suite **P** and launchW1 **P**, both passes | ⭐⭐⭐ **the fix is confirmed** — the observer no longer breaks init |
| mimicAll **F**, with `cmd0R1s=$0000_0000` | ⭐⭐⭐ **the mechanism is reproduced on purpose** — root cause confirmed both ways |
| mimicMiso **F** | ⭐ MISO is the pin that matters |
| mimicMiso **P** while mimicAll **F** | another pin in P32..P63 matters (CS, MOSI, SCK, or the P57 jumper) — report both COGSITE lines |
| suite or launchW1 **F** | ⛔ the fix is incomplete — report their COGSITE lines and stop |
| mimicAll **P** | ⛔ the mechanism did NOT reproduce — the observed shapes passed for some other reason. Report and stop |
| silent or cog0 **F** | ⛔ something else moved — report and stop |

**C2 — `SD_RT_mount_tests`:** expected **48 tests, 48 pass, 0 fail**. Any failure: quote its test number and
DIAG block. Also report whether any `Value:` or other print ran away (§11.2, S8), and whether any line's
values disagree with a neighbour.

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ **No driver fix yet.** D-a, D-b and D-c are next, container-side, once this crossing confirms the cause;
then gate 1 on the red Lexar A1 64GB and the Gigastone 8GB (§8 of the analysis).

⛔ **No format, no gate 1, no tier-bisect.**

## THE HAND-BACK

One row per run: invocation · UTC start · md5 · result · log. The verbatim lines above, which rows fired,
and the state left behind (board, card, anything left running and how to stop it).

---

# BENCH RUN ORDER — 2026-09-12, CROSSING 43. *** SPENT — RAN as session 150 (8d83e9d): E1, the first program after the cycle, STALLED; E2 stalled too; 98.167 s per character. «#167» re-entry condition met. ***

**PLAN ITEM:** «#188» the mount regression — the precondition for step (3). The mount fix is confirmed on
silicon (crossing 42), but the two-card certification cannot pass while `SD_RT_mount_tests` hangs after test
#15. This crossing decides whether that hang belongs to this build or to the parked «#167» artifact.

**ROOT CAUSE:** `DOCs/Analysis/MOUNT-ROOT-CAUSE-2026-09-12.md` §13 (named, confirmed both ways) and §14 (the
new hang — ⚠ **NOT named; this crossing is measurement**). Crossing 42 C2: mount 0, tests 1-15 pass, then test
#16's heading stopped at `* Test #`, one `0` arrived **98.17 s** later, and cog 0's observer went silent —
«#167»'s signature (98.158-98.175 s per character, chip-wide). «#167»'s rule is *only the first run after a
power cycle is trustworthy*, and C2 was the third. Its re-entry condition is *a suite failure that cannot be
explained by the one-good-run-per-cycle rule*. **The product of this crossing is whether the hang survives
being the FIRST run after a cycle.**

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print `8771442` — **unchanged; these are
crossing 42's binaries exactly.** The driver fixes D-a/D-b/D-c are held container-side on purpose.

⭐ **TOTAL BOARD TIME: TWO RUNS — under a minute each if they pass, up to five minutes each if they stall.**

⚠ **POWER-CYCLE THE BOARD FIRST.**

⛔⛔ **E1 MUST BE THE FIRST PROGRAM DOWNLOADED AFTER THE CYCLE. Nothing before it — no identify, no probe.**
That is the variable. The card has not changed since crossing 42's identify (22:45:31Z) and nothing here
formats. If the rig-state gap rule wants a re-identify, run it **after E2**, never before E1.

**CARD:** the violet Gigastone Camera Plus 64GB `$0000_0F14`, seated. ⭐ **Tests #38-#42 write deliberate
corruption to the card and restore it, and that is authorized** — Stephen's 2026-09-12 grant covers
formatting every catalog card except the unmarked `$0000_0E2F`, and this is the card crossings 39-42 ran on.

---

## A. TWO RUNS, BACK TO BACK

```bash
cd tools
# E1 — the FIRST program after the power cycle
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2 -t 300
# E2 — the same, immediately, no cycle
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2 -t 300
```

| run | expected md5 |
|---|---|
| E1, E2 | `023e6c88109f99dc13fc4394e9ef0596` (crossing 42 C2's) |

⛔ md5 each `.bin` first; a mismatch is a STOP.

⭐ **`-t 300` is deliberate.** If a run stalls, 300 s lets two or three characters arrive, and **the interval
between them is the measurement** — «#167» recorded 98.158-98.175 s.

**Read, verbatim, into the hand-back, for EACH run:** the totals if printed. If it stalls: the last 20 lines
before the stall with timestamps, **every** line that arrives after it with timestamps, and the observer's last
`SUITE STACK: t=` line.

## Pre-registered outcomes

| E1 | E2 | verdict |
|---|---|---|
| **stalls** (anywhere) | — (still run it) | ⭐⭐ **the hang survives a fresh cycle.** The one-good-run rule cannot explain it, so «#167»'s re-entry condition is met and it is this build's to name. Report the test and the stall line |
| 48 tests, 0 fail | **stalls** | ⭐ matches «#167»'s one-good-run rule; this build is not implicated |
| 48/48 | 48/48 | C2's hang did not reproduce — a rate finding. Report it plainly |
| fails without stalling | — | report the failing test and its DIAG block |
| characters arrive during a stall | — | report the interval between consecutive ones to the millisecond |

`DIAG: stall1 sckIn=4_294_967_295` is the suite printing a `-1` sentinel unsigned — known, not a finding.

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ **No driver fixes, no rebuild.** Crossing 42's binary, so the only variable is the run's position after the cycle.

⛔ **No identify before E1, no gate 1, no format, no second cycle between E1 and E2.**

## THE HAND-BACK

One row per run: invocation · UTC start · md5 · result · log. The verbatim lines above, which rows fired, and the
state left behind — including whether the P2 was left running a stalled program.

---

# BENCH RUN ORDER — 2026-09-13, CROSSING 44. *** SPENT — RAN as session 150 (ed968e0): NO suite failed at mount (mount_tests 48/48); 13 of 29 pass, 16 fail; six show the 98 s stall; dirhandle shows MAILBOX DESYNC one-behind right after freeSpace. ***

**PLAN ITEM:** «#188» the mount regression — step toward (3): get back to a working regression. Stephen,
2026-09-12: *"We had a working regression before all of this happened, so we're on the hunt here. We have
to get back to working regression."* This sweep is **reconnaissance, not certification**: its product is
the list of what still fails now that the mount cause is removed.

**ROOT CAUSE:** `DOCs/Analysis/MOUNT-ROOT-CAUSE-2026-09-12.md` §13 — **named, confirmed on silicon both ways
(crossing 42)**: the suite observer's heartbeat drove P32..P63 from cog 0. Removed in `8771442`. Commit
`4bead7f` adds: the driver's two caller-cog `WXPIN` writes moved onto the worker, and the D-a/D-b/D-c bus
defects fixed. ⚠ **Still open, §14:** `SD_RT_mount_tests` stalled after a long `freeSpace()` scan with
one character every 98.17 s (crossings 42-43) — not named, and expected to show up in this sweep.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print the crossing-44 commit.

⭐ **BOARD TIME: ONE FULL GATE-1 SWEEP, ROUGHLY AN HOUR.**

⚠ **POWER-CYCLE THE BOARD FIRST.**

**CARD:** the violet Gigastone Camera Plus 64GB `$0000_0F14`, seated. **The sweep reformats before every
suite, and that is authorized** — Stephen's 2026-09-12 grant covers every catalog card except the unmarked
`$0000_0E2F`. The preflight identify confirms the PSN; if it is not `$0000_0F14`, stop before anything formats.

---

## A. ONE SWEEP

```bash
cd tools
export BATON_FILE="$(git rev-parse --show-toplevel)/.claude/baton-round-16"
export BATON_HOLDER=bench
test -f "$BATON_FILE" && echo "baton: $BATON_FILE"      # a silent no-op beats zero times
./run_regression.sh --log logs/sweep_crossing44.txt
```

## Read into the hand-back

- The final summary table **verbatim**: every suite, its state, pass/fail counts, and reason.
- For **every** failing suite: the first failing test's title and DIAG/diagnostic lines, and the log name.
- For any suite that **stalled or timed out**: its last 20 lines with timestamps, **every** character that
  arrived afterwards with timestamps, and whether it followed a long `freeSpace()`/FAT scan.

## Pre-registered readings

| reading | means |
|---|---|
| no suite fails at `mount()` | ⭐ the mount cause stays removed across all 29 suites |
| any suite fails at `mount()` with `-3` | ⛔ the root cause is NOT fully closed — quote `error=`, `rxTimeouts=`, and the `init replies` / `DIAG: initReplies` line |
| a suite stalls with characters ~98 s apart | the §14 stall — report its position and the preceding operation; not a stop, let the sweep continue |
| a `STREAMER TIMEOUT` line anywhere | D-c's path ran on silicon — quote it and what the next transfer did |
| a failure that names `RX_EXPIRED`, `E_TIMEOUT`, or a changed error code | possibly the D-a change surfacing — quote the test, expected and actual |
| every suite passes | ⭐⭐ report it plainly; certification on the two named cards is the next crossing |

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ **No re-runs of a failing suite** — the list of failures is the product. ⛔ **No `--include-format`.**
⛔ **No other card.** ⛔ **Do not retire or run** `SD_soft_la_test`, `SD_edge_wedge_probe`, `SD_la_pin_ident`
(held candidates), and do not use `SD_bus_capture`'s nearest-neighbour form (must be re-certified first).

## THE HAND-BACK

The summary table, the per-failure detail above, the sweep log name, and the state left behind (card
formatted or not, anything left running and how to stop it).

---

# BENCH RUN ORDER — 2026-09-13, CROSSING 45. *** SPENT — RAN as session 150 (86ff8fe): dirhandle first after a cycle PASSED 25/25, no desync; wake accounting not evaluable. ***

**PLAN ITEM:** «#188» — get back to a working regression. Crossing 44 showed mount fixed in all 29 suites and 16
suites still failing; this crossing takes the one concrete driver-side signal among them to a named source.

**ROOT CAUSE:** `DOCs/Analysis/REGRESSION-AFTER-MOUNT-FIX-2026-09-13.md` §3-§4 — ⚠ **NOT named; this crossing is
measurement.** In `dirhandle` the command right after a 10.4 s `freeSpace()` woke with the previous command's echo,
and every later command stayed one behind: a second attention request was latched for the caller. The source rules
out a bounded caller wait. Two readings remain — the worker woke the caller twice, or something else did — and a
wake-accounting diagnostic added in this commit separates them.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print the crossing-45 commit.

⭐ **BOARD TIME: ONE REFORMAT AND ONE SUITE, UNDER FOUR MINUTES.**

⚠ **POWER-CYCLE THE BOARD FIRST.** The reformat, then the suite, as the first programs after it.

**CARD:** the violet Gigastone Camera Plus 64GB `$0000_0F14`, seated. The reformat is authorized (Stephen's
2026-09-12 grant; never the unmarked `$0000_0E2F`). If the seated card is not `$0000_0F14`, stop.

---

## A. TWO STEPS

```bash
cd tools
./run_regression.sh --reformat-only
./run_test.sh ../src/regression-tests/SD_RT_dirhandle_tests.spin2 -t 180
```

| build | expected md5 (container, pnut-ts v1.55.5) |
|---|---|
| `SD_RT_dirhandle_tests` | `0a3880e4d2a4131698e0d4f4da1ce0e8` |

⛔ md5 the `.bin` first; a mismatch is a STOP.

**Read, verbatim, into the hand-back:** every `MAILBOX DESYNC` line and the `DESYNC DETAIL` line that follows each
one; the 10 lines before the first desync with timestamps; the totals if printed; and if the suite goes silent, the
last 20 lines and anything that arrives afterwards with timestamps.

## Pre-registered readings — for the FIRST desync

| reading | means |
|---|---|
| `pb_cmd_at_wake` = the desync line's `cmd` | the caller woke **before** the worker finished that command |
| `pb_cmd_at_wake` = 0 | the worker had already finished when the caller woke |
| `wakes` = `atn_sent` | every wake had a worker `COGATN` behind it → **the worker woke the caller twice** |
| `wakes` > `atn_sent` | a wake came from **something other than the worker** |
| `wakes` < `atn_sent` | the worker sent a wake nobody consumed — report the numbers |
| no desync at all | not reproduced — report plainly and whether the suite then passed |

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ No other suite, no gate 1, no re-run. ⛔ No retirement or use of the held vehicles; no nearest-neighbour capture.

## THE HAND-BACK

Invocation · UTC start · md5 · result · log name; the verbatim lines above; which reading fired; state left behind.

---

# BENCH RUN ORDER — 2026-09-13, CROSSING 46. *** SPENT — RAN as session 150 (5f44c36): 5 pass, 2 complete with fails, 9 stall; not by suite, not by position. ***

**PLAN ITEM:** «#188» — get back to a working regression.

**ROOT CAUSE:** `DOCs/Analysis/REGRESSION-AFTER-MOUNT-FIX-2026-09-13.md` §6 — ⚠ **NOT named; this crossing is
measurement.** Crossing 44 failed 16 suites in a sweep; crossing 45 ran one of them (`dirhandle`) alone as the first
program after a cycle and it passed. Failures in crossing 44 are interleaved with passes and mostly follow a ~10 s
`freeSpace()` scan, but the scan does not always fail. **Product: whether failures belong to SUITES or to POSITION
after the power cycle.**

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print `dca12da` — **unchanged; no rebuild of
source.** (This commit touches documents only.)

⭐ **BOARD TIME: 16 SUITES + 16 REFORMATS — about 15 minutes if they pass, up to ~60 if many stall.**

⚠ **POWER-CYCLE THE BOARD FIRST.** The first reformat is the first program after it.

**CARD:** the violet Gigastone Camera Plus 64GB `$0000_0F14`, seated; reformats authorized (never `$0000_0E2F`). If a
different card is seated, stop.

---

## A. SIXTEEN SUITES, ONE AT A TIME, IN THIS ORDER (the reverse of crossing 44)

For each suite, in order, run the pair and record it before moving on:

```bash
cd tools
./run_regression.sh --reformat-only
./run_test.sh ../src/regression-tests/<SUITE>.spin2 -t 180
```

| # | suite |
|---|---|
| 1 | `SD_RT_defrag_tests` |
| 2 | `SD_RT_stress_tests` |
| 3 | `SD_RT_cogcwd_tests` |
| 4 | `SD_RT_multicog_tests` |
| 5 | `SD_RT_dirhandle_tests` |
| 6 | `SD_RT_volume_tests` |
| 7 | `SD_RT_seek_tests` |
| 8 | `SD_RT_multihandle_tests` |
| 9 | `SD_RT_fatchain_tests` |
| 10 | `SD_RT_write_integrity_tests` |
| 11 | `SD_RT_read_write_tests` |
| 12 | `SD_RT_file_ops_tests` |
| 13 | `SD_RT_recovery_tests` |
| 14 | `SD_RT_crc_validation_tests` |
| 15 | `SD_RT_error_injection_tests` |
| 16 | `SD_RT_crc_diag_tests` |

⛔ **Do not stop at the first failure** — the whole map is the product. No cycle between suites. No re-runs.

## Read into the hand-back

One row per suite: position · suite · UTC start · result (totals, or the shape: stall with the 98 s arrival, silence,
collapse) · log name. For each failure, the first failing test or the last 10 lines before silence, and whether a long
`freeSpace()` scan preceded it. Put crossing 44's result for the same suite in the row beside it.

## Pre-registered readings

| reading | means |
|---|---|
| the same suites fail as in crossing 44, wherever they now run | suite-specific defects |
| failures follow position (late fail, early pass) whatever the suite | accumulation since the power cycle |
| everything passes | the suites between them in a sweep matter, or the failures are rate-limited |
| a suite fails differently than in crossing 44 | report both; claim neither |

Known framework behaviour, NOT findings: `[exec=N decl=1]` on passing tests, and a suite's last sub-test result printed
by `Cog0` after the watermark — both are in the green 09-03 logs.

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ No gate 1, no `--include-format`, no other card, no held vehicles, no nearest-neighbour capture, no source change.

## THE HAND-BACK

The sixteen-row table, the per-failure detail, and the state left behind (card formatted or not, anything left running).

---

# BENCH RUN ORDER — 2026-09-13, CROSSING 47. *** SPENT (PARTIAL) — RAN as session 150 (443cc72): pairs 1-8; green 8c8b30d stalls 3 of 7, dca12da 4 of 7 — not our commits. Pairs 9-11 not run. ***

**PLAN ITEM:** «#188» — get back to a working regression.

**ROOT CAUSE:** `DOCs/Analysis/REGRESSION-AFTER-MOUNT-FIX-2026-09-13.md` §7 — ⚠ **NOT named; this crossing is
measurement.** Crossing 46 showed the failures follow neither suite nor position, and the same binary passes one run and
fails the next. **Product: whether the green commit `8c8b30d` fails on today's rig the way `dca12da` does — our commits
versus everything else.**

**SHA to run (arm B):** `git log --oneline -1 -- src/ diagnostic-tests/` must print `dca12da` — unchanged.
**Arm A:** the green commit `8c8b30d`, extracted OUTSIDE the tree (step 0). Documents-only commit; no source changed.

⭐ **BOARD TIME: 22 SUITE RUNS + 22 REFORMATS — about 40 minutes if they pass, up to ~90 if many stall.**

⚠ **POWER-CYCLE THE BOARD FIRST.** The first reformat is the first program after it.

**CARD:** the violet Gigastone Camera Plus 64GB `$0000_0F14`, seated; reformats authorized (never `$0000_0E2F`). If a
different card is seated, stop.

---

## 0. EXTRACT ARM A (no git state changes — not a branch, not a worktree)

```bash
rm -rf /tmp/green8c8b && mkdir -p /tmp/green8c8b
git -C <repo> archive 8c8b30d | tar -x -C /tmp/green8c8b
grep -c HEARTBEAT /tmp/green8c8b/src/regression-tests/isp_rt_utilities.spin2     # must print 0
```

Arm A's logs land in `/tmp/green8c8b/tools/logs/`; **copy every one into `tools/logs/c47_armA/`** before the hand-back.
Record `pnut-ts --version` once.

## A. ELEVEN PAIRS, IN THIS ORDER

Every run is preceded by a reformat from the **live tree**: `cd <repo>/tools && ./run_regression.sh --reformat-only`.

- **Arm A:** `cd /tmp/green8c8b/tools && ./run_test.sh ../src/regression-tests/<SUITE>.spin2 --stack-report -t 180`
- **Arm B:** `cd <repo>/tools && ./run_test.sh ../src/regression-tests/<SUITE>.spin2 --stack-report -t 180`

| pair | suite | first | second | green 09-03 (A's own sweep) |
|---|---|---|---|---|
| 1 | `SD_RT_dirhandle_tests` | A | B | 25/0 |
| 2 | `SD_RT_multicog_tests` | B | A | 16/0 |
| 3 | `SD_RT_volume_tests` | A | B | 38/0 |
| 4 | `SD_RT_seek_tests` | B | A | 38/0 |
| 5 | `SD_RT_multihandle_tests` | A | B | 22/0 |
| 6 | `SD_RT_error_injection_tests` | B | A | 39/0 |
| 7 | `SD_RT_crc_diag_tests` | A | B | 19/0 |
| 8 | `SD_RT_write_integrity_tests` | B | A | 9/4 (already failing) |
| 9 | `SD_RT_recovery_tests` | A | B | 6/1 (already failing) |
| 10 | `SD_RT_cogcwd_tests` | B | A | 3/2 (already failing) |
| 11 | `SD_RT_stress_tests` | A | B | 0/0, 121 s (already failing) |

⛔ **Do not stop at a failure.** No cycle between runs. No re-runs. If arm A fails to COMPILE, record the error and run
arm B alone for that pair.

## Read into the hand-back

One row per run: order · pair · arm · suite · UTC start · md5 · result (totals, or the shape: 98 s stall, silence,
control bytes) · `* STACK WATERMARK` line if printed · log name. Then a per-arm tally over the seven regression suites
(pairs 1-7): pass / complete-with-fails / stall.

## Pre-registered readings

| reading | means |
|---|---|
| A fails the seven at a rate like B | not our commits — rig, compiler, host or card |
| A passes the seven, B fails them | our commits — bisect next |
| A and B both pass the seven | the measurement build rescues HEAD — layout or stack size implicated |
| mixed within an arm | report the rates; claim neither |

Known framework behaviour, NOT findings: `[exec=N decl=1]` on passing tests, a last sub-test printed by `Cog0` after the
watermark, and 11 control bytes on file_ops' `DIAG: Entry1` line.

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ No gate 1, no `--include-format`, no other card, no held vehicles, no source change, no `git checkout` of the green
commit in the live tree.

## THE HAND-BACK

The 22-row table, the per-arm tally, `pnut-ts --version`, and state left behind (card, `/tmp/green8c8b` left or removed,
anything left running). Stop anything you start in the background before reporting; if you leave anything running, name
it and how to stop it.


---

# BENCH RUN ORDER — 2026-09-22, CROSSING 48. *** SPENT — RAN as session 151 (0102de6): 13 of 15 readings (1b, 4d lost to a host download false-abort); guard never broke; workers 63-70/128 intact; watermark 166/256; no drip in 5 runs (clock instrument read $14/$18, unmeasurable); write_integrity cluster-boundary VERDICT OTHER on BOTH cards → «#207». ***

**PLAN ITEM:** «#194» — bench visit 1 of the *driver back on the air* sprint (`DOCs/Plans/DRIVER-BACK-ON-THE-AIR-SPRINT-PLAN.md` §2, run table §2.2).

**ROOT CAUSE:** `DOCs/Analysis/DRIVER-REGRESSION-STUDY-2026-09-22.md` — six root-cause groups, three of which are
undetermined for want of ONE datum each. **This crossing is a DIAGNOSIS visit: it changes nothing in the driver and reads
the instruments commit `8213362` put into the tree.** Every run below names the decision it feeds and the reading that
is pre-registered for it.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print `8213362` — and so must the driver line
(`-- src/micro_sd_fat32_fs.spin2`) and the roster line (`-- src/regression-tests/`). Anything else: stop, hand back.

**BUILD:** the harness's ordinary suite build — `./run_test.sh <suite> -t N` from `tools/`, nothing more. Each suite's own
pragmas give `STACK_CHECK` + `MAILBOX_CHECK`. ⛔ **NOT `--stack-report`**: that sets `STACK_SIZE` to 512 and the
watermark against **256** is one of the readings (run 5).

⭐ **BOARD TIME: 15 suite runs, ≤ 40 s each, + 15 reformats — about 25 minutes if they pass, under 40 if some stall.**
Product first: stopping after ANY run leaves a readable answer.

⚠ **POWER-CYCLE THE BOARD FIRST.** The first reformat is the first program after it.

**CARDS, in order:**
1. **The VIOLET Gigastone Camera Plus 64GB (`$0000_0F14`)** for runs 1–5 — the card every recorded shape was measured on.
   Reformats authorised (the 2026-08-30 grant). ⛔ Never the UNMARKED twin `$0000_0E2F`: identify by PSN before the first
   reformat.
2. **The RED Lexar A1 V30 U3 64GB (`$3354_9024`)** for run 6 only, swapped in after run 5. **Format authority:** Stephen,
   2026-09-12, verbatim: *"all cards in the catalog can be formatted, with one exception that is the one held back (64GB
   Gigasonte unmarked) - they are in the catalog for this purpose"* — which supersedes the closed 2026-08-30 roster in
   `.claude/rig-state`. The bench may confirm that with him directly before its first format of the Lexar (its relayed-
   permission rule), and should record his words in `rig-state` when it does. A card swap IS a power cycle — do not ask
   for both.

⛔ **Every command is an allowlisted form run from `tools/`**: `./run_regression.sh --reformat-only` and
`./run_test.sh ../src/regression-tests/<SUITE>.spin2 -t N`. No `cd` outside the tree, no pipes, nothing that prompts.
Check the first command of each form against the allowlist BEFORE the first run, not after the first prompt.

---

## A. THE RUNS — reformat before EVERY run (`./run_regression.sh --reformat-only`), no cycle between runs, no re-runs

| # | suite | `-t` | decision it feeds | THE READING to copy into the hand-back, with log:line |
|---|---|---|---|---|
| 1a 1b 1c | `SD_RT_write_integrity_tests` ×3 | 40 | **Q2 / G-STRAYWRITE** (plan §3) | the first `STACK GUARD VIOLATION at offset N: $xx (expected $CC) end_mark=$........ guard=$........ $........ $........ $........` line, verbatim, and the test that was running when it printed; or *no such line in 13/13*; plus the final totals |
| 2a 2b | `SD_RT_multicog_tests` ×2 | 20 | **Q4 / G-TESTCOG** (plan §4) | the `* WORKER STACK n: depth=D of 128 guard=intact|BROKEN` lines (there should be one per worker); if the suite wedges before they print, the last 10 lines before silence and the last `* SUITE STACK:` tick |
| 3a | `SD_RT_stress_tests` ×1 | 40 | same as run 2 | same as run 2 |
| 3b | `SD_RT_cogcwd_tests` ×1 | 15 | same as run 2 | same as run 2 |
| 4a 4b | `SD_RT_seek_tests` ×2 | 40 | **Q1 / G-HANDOFF** (plan §7) | if a 98 s per-character drip or a silence begins: the `* SUITE STACK: t=Ns ... clkfreq=N clkmode=$xxxxxxxx` tick immediately BEFORE it and the tick after, if any; if the suite completes: its totals and the LAST tick's `clkfreq=`/`clkmode=` values |
| 4c 4d | `SD_RT_multihandle_tests` ×2 | 40 | same as run 4 | same as run 4 |
| 5 | `SD_RT_crc_validation_tests` ×1 | 40 | **F12 / G-STACK** (plan §2 run 5) | the `* STACK WATERMARK: N of 256 longs` line, verbatim, plus totals |
| — | **swap to the RED Lexar A1 64GB `$3354_9024`**; identify by PSN; first reformat is the first program after the swap | | | |
| 6a | `SD_RT_write_integrity_tests` ×1 | 40 | **Q6** — card or not (plan §8) | as run 1 |
| 6b | `SD_RT_seek_tests` ×1 | 40 | **Q6** | as run 4 |
| 6c | `SD_RT_multihandle_tests` ×1 | 40 | **Q6** | as run 4 |

⛔ **Do not stop at a failure — a failure IS the datum this visit exists to read.** No re-runs: a shape that did not
reproduce is a finding (*non-reproduced on this build*), and a second attempt would turn a measurement into sampling.

## Pre-registered readings — the container decides from these, the bench copies them

| run | reading | means |
|---|---|---|
| 1 | guard breaks, bytes printed | §3 reads the writer class from the values: `$FF`/data bytes → a burst; a small integer → a counter; a hub address (`$0xxxx`, cf. the map table in plan §2.1) → a pointer; `$addee5e5` → the sentinel writer |
| 1 | never breaks in 3 runs | non-reproduced on `8213362`; §3 proceeds from the reading audit alone |
| 1 | breaks with NO line printed (status −26 / `E_STACK_OVERFLOW` with no `STACK GUARD VIOLATION` line) | ⛔ **the instrument, not the defect — hard stop for runs 1/6a**: capture the log, read `src/micro_sd_fat32_fs.spin2:3082` against it, hand back |
| 2, 3 | every worker `depth < 128`, `guard=intact` | the 128-long test stacks are exonerated for that suite |
| 2, 3 | any `guard=BROKEN` or `depth ≥ 128` | §4.2 confirmed as a cause |
| 2, 3 | wedge before the lines print | the reap path (§4.1) is the lead |
| 2, 3 | suite COMPLETES with no `* WORKER STACK` line at all | ⛔ **instrument fault — hard stop for that suite**: source-vs-log check, hand back |
| 4 | drip/silence begins with `clkfreq` ≠ 350000000 or `clkmode` changed from its first tick | Q1's corrupted-clock-word candidate is LIVE; §7 branch A |
| 4 | drip/silence with both unchanged | the candidate is dead; §7 branch B |
| 4 | no drip, no silence in four runs | non-reproduced; §7 branch C |
| 5 | `N + 32 ≤ 256` | the headroom rule holds |
| 5 | `N ≥ 224` | 256 is not enough; §3 weighs depth again |
| 6 | the same shapes on the Lexar as on the violet Gigastone | the card is out (Q6) |
| 6 | clean on the Lexar | recorded, not claimed (n = 1); §8 decides |

**Known framework behaviour, NOT findings:** `[exec=N decl=1]` on passing tests; a suite's last sub-test result printed
by `Cog0` after the watermark; 11 control bytes on file_ops' `DIAG: Entry1` line (not in this order anyway).

## The seven attributes (SKILLS-AUTHORING, *the bench visit*)

**purpose** diagnosis — read instruments, change nothing · **hardware risk** none beyond formatting the two authorised
cards · **who can observe** the bench agent alone; no human observation needed · **runs that carry state** none — every
run is preceded by a reformat · **run length** ≤ 40 s each, 15 runs, ~25 min board time · **repeatability** each run
stands alone; repeats are counted, never averaged · **variant matrix** one build (`8213362`, each suite's own pragmas),
two cards.

## Read into the hand-back

One row per run: order · suite · card · UTC start · result (totals, or the shape: 98 s drip, silence, wedge) · **the
pre-registered reading for that run, verbatim, with `log:line`** · log name. Then one line per pre-registered reading
above saying whether it FIRED and which plan section it feeds. Record `pnut-ts --version` once.

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ No gate 1, no `--include-format`, no third card, no `--stack-report`, no held vehicles, no source change, no re-runs,
no `/tmp` arm — `/tmp/green8c8b` from crossing 47 may be deleted or left; it is not used.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first** (the 15-row table, the readings table, the deviations if any,
`pnut-ts --version`, and **state left behind**: which card is seated, its last identify, board power, anything left
running and how to stop it), commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. Nothing in this crossing edits source; if the SHA gate
fails, hand back without running.


---

# BENCH RUN ORDER — 2026-09-23, CROSSING 49. *** SPENT — RAN as session 151 (4788b06): stopped at run 8 by its own rule. write_integrity 13/13 ×3 («#207» non-reproduced on 72eab45); cogcwd/fatchain/error_handling/read_write green; recovery 8/9 (#8: −7 where −1 and 0 were expected — the single-block expiry leaves the bus unusable); multicog WEDGED twice at test 10, the worker stuck in CMD_OPEN_READ for cog 5 (run 7 with a raw-byte burst and observer silence, run 8 with the observer ticking); clock words 350_000_000; pnut-term-ts 1.0.10: 0 false-aborts in 21. Runs 9-17 not run. ***

**PLAN ITEM:** «#201» — bench visit 2 of the *driver back on the air* sprint (`DOCs/Plans/DRIVER-BACK-ON-THE-AIR-SPRINT-PLAN.md` §6.1 second half and the bench halves of §3, §4, §5); plus «#207» half A's first reading.

**ROOT CAUSE:** `DOCs/Analysis/DRIVER-REGRESSION-STUDY-2026-09-22.md` for the landed fixes; **for «#207» this crossing is
MEASUREMENT** — the container's trace (task record «#207») found no cluster-boundary branch that can produce the
failure and inferred from run timings that the failed read-backs stopped mid-cluster; the suite now prints WHICH
check fired, the first bad offset, the expected and actual bytes. That printed value is the product.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print `72eab45`; the driver line
(`-- src/micro_sd_fat32_fs.spin2`) also `72eab45`; the roster line (`-- src/regression-tests/`) prints `8793108`
(the last commit that touched the suites — the driver commit after it touched only the driver). Anything else: stop,
hand back.

**BUILD:** the harness's ordinary suite build (`./run_test.sh <suite> -t N`, each suite's own pragmas); the two
multicog arms add `-D <SYMBOL>` as written below. ⛔ No `--stack-report`.

⭐ **BOARD TIME: 17 runs + 17 reformats, every run ≤ 60 s — about 25 minutes if they pass, under 40 if some stall.**
Product first: stopping after ANY run leaves a readable answer.

⚠ **POWER-CYCLE THE BOARD FIRST.** The first program after it is the identify.

**CARD: the RED Lexar A1 V30 U3 64GB (`$3354_9024`)** — already seated and formatted at the end of crossing 48.
⚠ Deviation from the plan's `$0000_0F14`, deliberate: crossing 48 showed the content failure on BOTH cards, so the
card is out of the question and a swap would spend Stephen's attention for nothing. Identify by PSN before the first
reformat (`SD_card_identify` first — it reads the PSN; `--reformat-only` does not). Format authority for the Lexar:
Stephen, 2026-09-23 01:11Z, *"rdy can be formatted"* (crossing 48 §2).

⛔ **Every command is one bare allowlisted call from `tools/`**: `./run_regression.sh --reformat-only`, then
`./run_test.sh ../src/regression-tests/<SUITE>.spin2 -t N [-D SYMBOL]`. **Never chain the reformat and the suite in one
command and never issue them in parallel** — check the reformat's own `Card reformatted` line before the suite
(crossing 48 §4.2: two suites ran on half-formatted cards because the host download fault killed the reformat and
nothing checked). No `cd` outside the tree, no pipes, nothing that prompts.

⚠ **Host download false-abort** (punch `HOST-DOWNLOAD-FALSE-ABORT`, 5 of 36 downloads in crossing 48): a run that
dies with *"P2 checksum verification did not complete"* before its first test line is re-issued ONCE (the harness's
own INFRA rule), and counted in the hand-back as a host fault, not a run.

---

## A. THE RUNS — reformat before EVERY run, check it, no re-runs except the host-fault rule above

| # | suite | `-t` | decision it feeds | THE READING to copy into the hand-back, with log:line |
|---|---|---|---|---|
| 1a 1b 1c | `SD_RT_write_integrity_tests` ×3 | 40 | **«#207»** (the values) and «#195»'s normal case | for every FAILED test #8-#11: the `VERDICT:` line, the `VERIFY STOPPED …` or `CONTENT MISMATCH: first bad off=… expected=… actual=…` line, the `actual bytes from first bad off:` line, and the `TRIP: requested= accepted= close= size= clusterBytes=` line, verbatim; for a 13/13 run: the four `TRIP:` lines of #8-#11; plus `STACK WATERMARK` and any `STACK GUARD` line (expected: none) |
| 2 | `SD_RT_cogcwd_tests` | 15 | «#199»/«#202» (values) · «#197» normal | totals; every `(openFileRead status, 0 = opened)` or `(worker status, 2 = STATUS_PASS)` line that FAILED with its value; the `WORKER STACK 0:` line |
| 3 | `SD_RT_fatchain_tests` | 40 | «#202» | totals; any `SETUP FAIL: step … returned …` line |
| 4 | `SD_RT_error_handling_tests` | 15 | «#202» | totals; any `PRECONDITION FAILED: … returned …` line; the `Tests -` summary line (the 19≠18 count question) |
| 5 | `SD_RT_recovery_tests` | 15 | «#202» | totals; any `FAILED to seed …: … returned …` / `EARLY EXIT` line |
| 6 | `SD_RT_read_write_tests` | 60 | «#202» | totals; the first failing test's lines |
| 7 | `SD_RT_multicog_tests` | 20 | «#197» normal | 16/16; the three `WORKER STACK n:` lines |
| 8 | `SD_RT_multicog_tests -D MC_ARM_WORKER_TIMEOUT` | 60 | «#197» EDGE | the `*** waitForWorkers TIMEOUT (30s): worker cog(s) still in a driver call ***` line, the `WORKER 0 cog … still in a driver call -- left running, mailbox …` line, the two `EDGE ARM:` sub-check lines with their values, and that `END_SESSION` was reached |
| 9 | `SD_RT_multicog_tests -D MC_ARM_STACK_OVERRUN` | 20 | «#197» ERROR | the `WORKER STACK 2: depth=… of 128 guard=…` line (expected `guard=BROKEN`, scored as a fail), the `worker_buffers guard` line, and the suite's totals |
| 10 | `SD_RT_stress_tests` | 40 | «#197» normal | totals; the `WORKER STACK 0:` line |
| 11 | `SD_RT_raw_sector_tests` | 15 | «#198»/«#200» normal | totals |
| 12 | `SD_RT_multiblock_tests` | 15 | «#198»/«#200» normal | totals; any failing test's `status`/`lastRawSectorCount=` line |
| 13 | `SD_RT_error_injection_tests` | 60 | «#198» EDGE (read) · punch `WRITE-EXPIRY-PARTIAL-BLOCK-STOP` (write) | the two groups `Multi-Block Streamer Expiry …`: every sub-check line with its value (CMD12 R1, CMD12 result, lastRawSectorCount, CMD25 stop mechanism, the recovery reads/writes' status); totals |
| 14 | `SD_RT_crc_validation_tests` | 40 | «#200» normal (re-pinned assertions) | totals; `STACK WATERMARK: n of 256` |
| 15 | `SD_RT_guard_limb_tests` | 40 | «#200» edge (metadata floor) | the `[multiblock floor] written= lastRawSectorCount= error=` line and its two sub-checks |
| 16 | `SD_RT_seek_tests` | 40 | «#196» instrument | the first `* SUITE STACK:` tick's `clkfreq=` and `clkmode=` values (expected `clkfreq=350000000`) |
| 17 | `SD_RT_async_tests` | 60 | «#197» (helper stack guard) | totals; the `WORKER STACK 0:` line the suite now prints |

⛔ **Do not stop at a failure — a failure IS the datum.** No re-runs (the host-fault rule is the only exception).

## Pre-registered readings — the container decides from these, the bench copies them

| run | reading | means |
|---|---|---|
| 1 | a failed test prints `VERIFY STOPPED (short read)` with `got=` and `handleError=` | «#207» candidate (ii): a mid-file `readSector` failure — `handleError` names the code |
| 1 | a failed test prints `CONTENT MISMATCH` with a whole sector of foreign bytes (the 8 actual bytes look like data of another pattern or FAT-like small integers) | «#207» candidate (iii)/(iv): a wrong or stale sector served — the offset says which sector |
| 1 | a failed test prints `CONTENT MISMATCH` with scattered bad bytes in a chunk | damaged bytes — the shift classifier already said not a shift; «#207» reads the pattern |
| 1 | `TRIP:` shows `accepted <` requested or `size <>` requested | the write side — half A's writeChunk scoring |
| 1 | 13/13 ×3 | non-reproduced on this SHA; «#207» stays open on the study's history |
| 8 | the TIMEOUT line, the still-in-a-driver-call line, both EDGE ARM sub-checks pass, END_SESSION reached | «#197» edge case met |
| 8 | the suite wedges or never reaches END_SESSION | the reap path itself, stop and report |
| 9 | `WORKER STACK 2: … guard=BROKEN` and the `worker_buffers guard` line intact | «#197» error case met (the overrun stayed inside the stride) |
| 9 | `guard=intact` | the recursion depth did not reach the guard — `MC_ARM_DEPTH` needs retuning, report the depth line |
| 13 | read group: CMD12 R1 = 0, result 0, lastRawSectorCount 0, recovery read SUCCESS | «#198» edge met |
| 13 | write group: recovery read and write both SUCCESS after the armed write | the card re-syncs on its own — punch `WRITE-EXPIRY-PARTIAL-BLOCK-STOP` closes |
| 13 | write group: a recovery status ≠ SUCCESS | the punch entry's inference is live — its own plan section |
| 16 | `clkfreq=350000000` on the first tick | the «#196» instrument reads the right words |
| 2-6 | a failing test prints its value | «#202»'s input; a failing test with NO value is an instrument fault — stop and confirm |

Known framework behaviour, NOT findings: `[exec=N decl=1]` on passing tests; a suite's last sub-test result printed by
`Cog0` after the watermark.

## The seven attributes (SKILLS-AUTHORING, *the bench visit*)

**purpose** diagnosis («#207» values) plus first confirmation of five landed fixes · **hardware risk** none beyond
formatting the Lexar (authorised) · **who can observe** the bench agent alone · **runs that carry state** none — a
checked reformat before each · **run length** ≤ 60 s each, 17 runs, ~25 min · **repeatability** each run stands alone
· **variant matrix** one build, one card, two `-D` arms.

## Read into the hand-back

One row per run: order · suite · UTC start · result (totals, or the shape) · the pre-registered reading for that run,
verbatim, with `log:line` · log name. Then one line per pre-registered reading saying whether it FIRED. Record
`pnut-ts --version` and `pnut-term-ts` version once, and the count of host false-aborts.

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ No gate 1, no `--include-format`, no card swap, no `--stack-report`, no held vehicles, no source change.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first** (the 17-row table, the readings table, deviations, versions,
false-abort count, and **state left behind**: card seated, its last identify, board power, anything left running and
how to stop it), commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails, hand back without running.


---

# BENCH RUN ORDER — 2026-09-23, CROSSING 50. *** SPENT — RAN as session 151 (e309a62): 10 of 15 runs die early on 6cc9a61 — every multicog build (7/7, worker-debug-off too), stress at its first command, raw_sector mid-line, async after test 2, error_injection at an empty-named test 15; the observer never ticks again in 9 of them, so the phase series was unreadable; empty string literals, COGINIT lines with "VIOL" as operands. Clean: crc_validation, guard_limb, seek. recovery #8 −7/−7 (before-measurement). 0 host false-aborts in 31. The instrument build itself is the regression → crossing 51 bisects it. ***

**PLAN ITEM:** «#208» — the worker wedge inside `CMD_OPEN_READ` (plan §10, phase 1's reading); then the runs crossing 49 did not reach (plan §2.2 rows 9-17 → «#197», «#198», «#200», «#196» normal cases).

**ROOT CAUSE:** `DOCs/Plans/DRIVER-BACK-ON-THE-AIR-SPRINT-PLAN.md` §10 — **not named; this crossing is MEASUREMENT with a
pre-registered instrument.** Crossing 49 pinned the hang to one command (`cmd 30`, `CMD_OPEN_READ`, caller cog 5) under
three-cog contention at multicog test 10, twice. The build now carries a worker-phase word beside the mailbox triple: on
every observer tick a `WORKER: phase=<name> <sector|cluster|cmd|doneSeq>=<n> marks=<n> …` line says the last convergence
point the worker passed and whether it is still passing them. That line, on the tick series after the wedge, is the product.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print `6cc9a61`; the driver line
(`-- src/micro_sd_fat32_fs.spin2`) `6cc9a61`; the roster line (`-- src/regression-tests/`) `6cc9a61`. Anything else: stop,
hand back.

**BUILD:** the harness's ordinary suite build (`./run_test.sh <suite> -t N`, each suite's own pragmas); the `-D` arms exactly as
written. ⛔ No `--stack-report`.

⭐ **BOARD TIME: 15 runs, every run ≤ 60 s — about 25 minutes if they pass, under 40 if the wedge repeats.** Product first.

⚠ **POWER-CYCLE THE BOARD FIRST** — the P2 is still running crossing 49's hung run-8 program. The first program after the cycle
is the identify.

**CARD: the RED Lexar A1 V30 U3 64GB (`$3354_9024`)**, seated since crossing 48; NOT reformatted after the hung run — the first
checked reformat clears it. Identify by PSN first (`SD_card_identify`); format authority: Stephen, 2026-09-23 01:11Z.

⛔ **Every command is one bare allowlisted call from `tools/`**: `./run_regression.sh --reformat-only`, then
`./run_test.sh ../src/regression-tests/<SUITE>.spin2 -t N [-D SYMBOL]`. **Check each reformat's own `Card reformatted` line
before the suite; never chain, never parallel.** No `cd` outside the tree, no pipes, nothing that prompts.

---

## A. THE RUNS — checked reformat before EVERY run; no re-runs (the host-fault rule of crossing 49 stays: a download that dies before the first test line is re-issued once and counted as a host fault)

| # | suite | `-t` | decision it feeds | THE READING to copy into the hand-back, with log:line |
|---|---|---|---|---|
| 1a 1b 1c | `SD_RT_multicog_tests` ×3 | 60 | **«#208» phase 1** | if the suite passes: totals and the three `WORKER STACK n:` lines. If it wedges: EVERY `MAILBOX:` + `WORKER:` line pair from the tick before test 10 to the end, verbatim (the whole series, not a sample) — and whether any tick came at all after the wedge |
| 2a 2b | `SD_RT_multicog_tests -D MC_NO_WORKER_DEBUG` ×2 | 60 | **«#208»** — the debug-ISR discriminator | as run 1. NOTE: cogs 2-5 are outside the debug mask in this build, so their `INIT` lines and any debug from them vanish; the observer (cog 0) and the suite (cog 1) still print |
| 3 | `SD_RT_multicog_tests -D MC_ARM_WORKER_TIMEOUT` | 60 | «#197» EDGE (unmeasured in 49) | the `TIMEOUT`, `still in a driver call` and two `EDGE ARM:` lines; the `WORKER:` line at the tick before the timeout (expected `phase=idle`); `END_SESSION` reached |
| 4 | `SD_RT_multicog_tests -D MC_ARM_STACK_OVERRUN` | 20 | «#197» ERROR | `WORKER STACK 2: … guard=…` (expected BROKEN, scored as a fail), the `worker_buffers guard` line, totals |
| 5 | `SD_RT_stress_tests` | 40 | «#197» normal | totals; `WORKER STACK 0:`; on a wedge, the `MAILBOX:`/`WORKER:` series |
| 6 | `SD_RT_raw_sector_tests` | 15 | «#198»/«#200» normal | totals |
| 7 | `SD_RT_multiblock_tests` | 15 | «#198»/«#200» normal | totals; any failing test's `status`/`lastRawSectorCount=` line |
| 8 | `SD_RT_error_injection_tests` | 60 | «#198» EDGE (read) · punch `WRITE-EXPIRY-PARTIAL-BLOCK-STOP` (write) | every sub-check line of the two `Multi-Block Streamer Expiry …` groups with its value; totals |
| 9 | `SD_RT_crc_validation_tests` | 40 | «#200» normal | totals; `STACK WATERMARK: n of 256` |
| 10 | `SD_RT_guard_limb_tests` | 40 | «#200» edge | the `[multiblock floor] …` line and its two sub-checks |
| 11 | `SD_RT_seek_tests` | 40 | «#196» instrument | the first `* SUITE STACK:` tick's `clkfreq=`/`clkmode=` and the `WORKER:` line beside it |
| 12 | `SD_RT_async_tests` | 60 | «#197» (helper stack guard) | totals; the `WORKER STACK 0:` line |
| 13 | `SD_RT_recovery_tests` | 15 | «#209» baseline on this SHA | test 8's two `Value:` lines (expected still −7 / −7 until «#209» lands — this is the before-measurement) |

⛔ **Do not stop at a failure — a failure IS the datum.** The only stop: a run whose observer prints NO tick for 30 s AND the
harness has not timed out — then the debug channel is the subject; note the time, let the harness time out, continue.

## Pre-registered readings — the container decides from these, the bench copies them

| run | reading (on the `WORKER:` line series after a wedge) | means |
|---|---|---|
| 1, 2 | `marks` climbing and phase/value changing tick to tick | a loop of BOUNDED operations: the value sequence names the walk (repeating `read-dir` sectors → a directory walk the hop cap missed; `read-fat`/`chain-hop` → a FAT walk) |
| 1, 2 | `marks`, phase and value all FROZEN, `MAILBOX:` pinned on cog 5 cmd 30 | the worker stopped at that point: an unbounded wait there, or a cog no longer running; `rxTimeouts` reads `not-built` on this suite (by design, one variable at a time) |
| 1, 2 | `phase=idle doneSeq=` equal to the waiting seq | the worker answered and the caller never woke — a lost wake, the mailbox half |
| 1, 2 | `phase=idle doneSeq=` below the waiting seq | the worker never picked the command up — dead cog or a halted worker |
| 1 vs 2 | wedges in 1, NOT in 2a/2b | the debug interrupt on the worker/test cogs is implicated — «#208» phase 2 starts there |
| 1 vs 2 | wedges in both | the debug ISR is cleared; the driver is the subject, read from the phase series |
| 1, 2 | 16/16 every time | non-reproduced on this SHA; the phase line on the last tick before `END_SESSION` reads `idle` |
| 1 | no tick at all after the wedge (the run-7 shape) | the debug channel itself; run 2's outcome is the discriminator |
| 3 | timeout + still-in-a-driver-call + both `EDGE ARM:` pass + END_SESSION | «#197» edge met |
| 4 | `guard=BROKEN` and `worker_buffers guard` intact | «#197» error met; `guard=intact` → `MC_ARM_DEPTH` retune, report the depth |
| 8 | read group clean R1/result/count/recovery; write group recovery read+write SUCCESS | «#198» edge met; punch `WRITE-EXPIRY-PARTIAL-BLOCK-STOP` closes |
| 13 | test 8 `-7` / `-7` | the «#209» before-measurement, as expected |

Known framework behaviour, NOT findings: `[exec=N decl=1]` on passing tests; a suite's last sub-test printed by `Cog0` after
the watermark; `rxTimeouts=not-built stallSeq=not-built` on every suite built without HEALTH/DEBUG (multicog, stress, seek,
async, multihandle).

## The seven attributes (SKILLS-AUTHORING, *the bench visit*)

**purpose** measurement («#208» phase 1) plus the crossing-49 remainder · **hardware risk** none beyond formatting the Lexar ·
**who can observe** the bench agent alone · **runs that carry state** none — a checked reformat before each · **run length** ≤ 60 s
each, 15 runs, ~25 min · **repeatability** each run stands alone · **variant matrix** one build, one card, three `-D` arms.

## Read into the hand-back

One row per run: order · suite · UTC start · result · the pre-registered reading verbatim with `log:line` · log name. For every
wedge, the FULL `MAILBOX:`/`WORKER:` series. Then one line per pre-registered reading saying whether it FIRED. `pnut-ts` and
`pnut-term-ts` versions once; the host false-abort count.

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ No gate 1, no `--include-format`, no card swap, no `--stack-report`, no held vehicles, no source change, no re-runs, no
`write_integrity` (clean ×3 in crossing 49; §8's parades are its falsification).

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first** (the run table, the readings table, every wedge's full series, versions,
false-abort count, **state left behind**), commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails after the power cycle, hand back without running.


---

# ⭐ BENCH RUN ORDER — 2026-09-23, CROSSING 51. *** THIS IS THE ORDER ***

**PLAN ITEM:** «#208» — plan §10: the phase-instrument build (6cc9a61) regressed the tree in crossing 50; this crossing bisects the instrument into its halves.

**ROOT CAUSE:** `DOCs/Plans/DRIVER-BACK-ON-THE-AIR-SPRINT-PLAN.md` §10 (the crossing-50 paragraph) — **not named; this crossing is a
BISECT with a named product: which half of the instrument, or neither.** Container-side reading established that between crossing
49's build (72eab45) and crossing 50's (6cc9a61) the only code that changed for stress/async/raw_sector is the instrument, and that
the debug-data size is under the 16 KB cap on every suite. The instrument has two halves — the worker's phase WRITES (driver) and
the observer's WORKER LINE (framework) — plus a third candidate that is neither: the 20-byte DAT layout shift the five new longs
cause (hazard register TIM-5). Two `-D` symbols remove one half each while leaving the DAT in place.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print `181df06`; the driver line `181df06`; the roster line
`181df06`. Anything else: stop, hand back.

**BUILD:** the harness's ordinary suite build, plus the `-D` symbols exactly as written per run. ⛔ No `--stack-report`.

⭐ **BOARD TIME: 10 runs, each ≤ 20 s (the collapses came within seconds of test 2-5; a green multicog is ~10 s) — about 12 minutes.**

⚠ **POWER-CYCLE THE BOARD FIRST.** The first program after it is the identify.

**CARD: the RED Lexar A1 V30 U3 64GB (`$3354_9024`)**, seated; not reformatted after crossing 50's run 13 — the first checked
reformat clears it. Identify by PSN first; format authority: Stephen, 2026-09-23 01:11Z. Record the identify's L2 line (crossing 50
saw it change after a hung run).

⛔ **Every command is one bare allowlisted call from `tools/`**; checked reformat before every run; never chain, never parallel.

---

## A. THE RUNS — four arms on multicog, then stress on the two extremes

| # | suite / arm | `-t` | THE READING to copy into the hand-back |
|---|---|---|---|
| 1a 1b | `SD_RT_multicog_tests` (plain — the crossing-50 control) | 20 | totals or the die point (test number, last line, whether any tick came after t=0); the t=0 `WORKER:` line |
| 2a 2b | `SD_RT_multicog_tests -D SD_NO_PHASE_WRITES` | 20 | the same; the `WORKER:` line reads `phase=idle doneSeq=0 marks=0` on every tick in this arm (the writes are gone) |
| 3a 3b | `SD_RT_multicog_tests -D OBS_NO_PHASE_LINE` | 20 | the same; no `WORKER:` line at all in this arm |
| 4a 4b | `SD_RT_multicog_tests -D SD_NO_PHASE_WRITES -D OBS_NO_PHASE_LINE` | 20 | the same — only the DAT layout differs from 72eab45 |
| 5a | `SD_RT_stress_tests` (plain) | 40 | totals or the die point; the t=0 `WORKER:` line (`phase=dispatch cmd=1` in crossing 50, then silence) |
| 5b | `SD_RT_stress_tests -D SD_NO_PHASE_WRITES -D OBS_NO_PHASE_LINE` | 40 | the same |

⛔ **Do not stop at a failure — each die point is the datum.** No re-runs. Let each dead run reach its `-t`; the next download resets
the P2.

## Pre-registered readings — the container decides from these, the bench copies them

| reading | means |
|---|---|
| 1 dies (2/2 or 1/2) and 4 passes (2/2) | the instrument's code is the cause; 2 vs 3 says which half: **2 passes, 3 dies → the observer's WORKER line**; **3 passes, 2 dies → the worker's phase writes**; **both 2 and 3 die → the halves interact, or each is enough** |
| 1 dies and 4 dies | **neither half — the DAT layout shift alone** (TIM-5): the 20-byte move of every driver buffer is the subject, and the next step is the layout-invariance sweep (§10 phase 2 pivots) |
| 1 passes 2/2 | crossing 50's collapse is not reproduced on this build — report every die point anyway; the identify L2 line and the card state become the lead |
| 5b passes, 5a dies | confirms the multicog reading on a second suite |

Known framework behaviour, NOT findings: `[exec=N decl=1]` on passing tests; `rxTimeouts=not-built` on multicog; INIT lines for
cogs 3-5 at test 5.

## The seven attributes

**purpose** bisect (a named product: which half) · **hardware risk** none beyond formatting the Lexar · **who can observe** the bench
agent alone · **runs that carry state** none · **run length** ≤ 40 s, 10 runs, ~12 min · **repeatability** each arm twice · **variant
matrix** one SHA, four `-D` arms, two suites.

## Read into the hand-back

One row per run: order · arm · UTC start · result · die point (test, last line, tick after t=0 yes/no) · the t=0 `WORKER:` line ·
log name. Then the four-arm 2×2 table (arm × pass/die) — that table IS the product. Versions once; false-abort count; the identify L2 line.

---

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ No other suite, no gate 1, no card swap, no `--stack-report`, no source change, no re-runs. The crossing-49 remainder waits until
the instrument is either fixed or removed by root cause.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.
