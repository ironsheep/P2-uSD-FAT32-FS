# Plan and task drift — the findings, 2026-09-06

**Status: FINDINGS ONLY. This document is INPUT to the audit, not the audit.** It records what was
discovered on 2026-09-06 and the reasoning Stephen and the container agent worked through, so that
none of it has to be re-derived and so the retrospective has a source. ⛔ Nothing here is a plan and
nothing here authorises a change.

**Written at the point the session was paused for the audit.** The bench is shut down by Stephen's
instruction and does not come back up until a plan exists. The baton is parked container-side.

---

## 1. The trigger

Four tasks were closed on 2026-09-06 — `#132`, `#136`, `#135`, `#168` — after two days in which
**zero** tasks closed. In closing them, every task picked up was found to contain at least one false
factual claim.

Stephen's observation, which opened this: *"a task hung around so long, and it took us so long to get
to it. We made so many changes on our way there that the task became outdated."*

---

## 2. ⛔ THE PRIMARY FINDING — 5 of 5 tasks touched carried aged content

Not a sample. **The population.**

| task | what its text asserted | what was true |
|---|---|---|
| `#172` | "BLOCKS EVERY FILESYSTEM SUITE" | **False.** Zero `sd.mount(` calls in `SD_bus_capture`, `SD_tx_phase_shmoo`, `SD_hs_align_sweep`, `SD_phase_sweep_test`, `SD_card_census` — all five use `initCardOnly()`, which works. It blocks the filesystem suites only. |
| `#132` | "NEEDS A CARD THAT NEGOTIATES ABOVE 25 MHz" | **Unsatisfiable, and always was.** Conflates CMD6 high-speed negotiation with CSD-declared `TRAN_SPEED`. No card in the drawer declares above 25 MHz. The rung was reachable all along via `-D SYSCLK_250` (hp=5 at exactly 25.00 MHz). |
| `#135` | W4's departure may need an analogue pass | **Conflated two pins.** The float-window caveat is about MISO (card releases it — a level question); W4 is about MOSI (we drive it — a timing question). |
| `#137` | W12 "has NEVER BEEN VERIFIED to provide" the trailing clocks | **Verified 2026-09-04**, at "at least 504, a floor" — a *stronger* bound than the run this text commissioned produced. |
| `#168` §4 | `SD_speed_characterize` is contaminated (DEBUG+INSTRUMENT) | **De-gated in `2c8c548`.** The default arm exports RAW/REGISTERS/SPEED/HEALTH only. |

### 2.1 Three of the five were already satisfied, in whole or part

⭐ **This is the fact that most changes the cost of an audit.**

- `#135` closed **entirely by reading** two captures taken 2026-09-01 that had sat unmeasured for
  two days. No bench run was ever needed for any of its four cells.
- `#137`'s W12 was already answered, at a better bound, before the crossing that went after it.
- `#168` §4's instrument was already de-gated.

**We do not know what we have already accomplished.** The gap between what has been measured and
what the roster believes has been measured is large enough to have been hit three times in one day.

---

## 3. ⭐⭐⭐ THE DIAGNOSIS — and Stephen's is sharper than the agent's first one

### 3.1 The agent's first framing (a symptom)

*Tasks cache facts; facts go stale.* A task must contain everything needed to **find** the truth, and
must not contain a **copy** of it.

### 3.2 ⛔ Stephen's framing, which is the actual defect

> *"the tasks were not descriptive enough of the benchwork, and they were not descriptive enough of
> the possible outcomes of the benchwork, so they didn't match any longer. That's a failure to plan,
> and it's a failure to create the correct tasks."*

**In every failing case, the outcome that actually occurred was one the task had not enumerated.**

| task | outcome that occurred | on the task's list? |
|---|---|---|
| `#172` | the blocking claim is narrower than stated | ⛔ no |
| `#132` | no card can satisfy the precondition; the rung is reachable another way | ⛔ no |
| `#137` | W12 already verified, at a stronger bound | ⛔ no |
| `#168` §4 | the instrument is already de-gated | ⛔ no |
| ⭐ `#135` | W4 is a drive question, settleable by reading | ✅ **yes** — the task said *"establish first whether W4's window is a drive question or a level question"* |

### 3.3 ⭐ `#135` IS THE CONTROL, AND IT IS IN THE SAME DAY'S DATA

`#135` **also carried a stale/misleading fact** — it implied the MISO float-window caveat applied to
W4. **But because it also carried the instruction to determine, the bad fact was caught rather than
acted on.** It closed correctly, by reading, with zero bench time and no error.

**Four assertion-style tasks misrouted work. The one determination-style task absorbed its own stale
premise.** That is the mechanism, demonstrated and controlled inside a single day.

### 3.4 The precise defect in how "exhaustive" was read

The task-creation rule says tasks are paragraph-length, standalone, and **exhaustive**.

⛔ **"Exhaustive" was being read as *thorough in prose* — long, detailed, edge cases described.**
⭐ **It has to mean *closed under possible results*: every state the work can end in has a row, and
each row says what it means and what follows.**

A task closed that way **cannot** fall out of alignment, because whatever the bench finds is already
on its list — **including "the premise turns out to be false."** That row was missing four times out
of five, and it is the row that fired.

---

## 4. ⭐ THE INVERSION — why "standalone" made staleness *more* dangerous

A task designed to be executed with **no context** is a task whose reader has **nothing to check it
against**.

So the better a task is made "standalone" in the *assertion* style, the more completely a
context-free executor will be misled. On 2026-09-06 four of the five were caught **only** because the
agent had this session's accumulated context — which means those tasks were **not** in fact
executable in isolation. A cold session would have been misrouted by every one of them.

⭐ **Resolution: "standalone" must mean "contains everything needed to FIND the truth", never
"contains a copy of the truth."** Self-contained *pointers and procedures*, not self-contained
*facts*. This preserves the foundation intact — paragraph-length, exhaustive, edge cases covered,
executable cold — and removes the perishability from the load-bearing part.

---

## 5. ⛔ A PRODUCTIVE BENCH IS AN ACCELERANT, NOT A MITIGATION

The instinct is that aging is fixed by reaching tasks sooner. **It is not.**

On 2026-09-06 the bench produced five rounds (74–78) in a few hours, and **each one invalidated facts
other tasks depended on**. Round 76 alone falsified `#132`'s precondition *and* part of `#137`'s.

**The faster the bench runs, the faster the tail of the roster rots.** So the goal cannot be "reach
tasks sooner". It has to be that task text either cannot perish, or perishes **detectably**.

---

## 6. ⛔ WE HAVE THE PRECEDENCE RULE AND NO TRIGGER FOR IT

The doctrine already states: **tree → governing document → task record → context key → memory.** The
task record is **fourth**.

Every stale claim in §2 was contradicted by a governing document reachable in one `grep`. So this is
not an unsolved problem — **it is an unenforced one.** There is no moment in the workflow at which
that precedence gets applied. The rule exists; the trigger does not.

---

## 7. ⛔ THE SAME DEFECT RECURS AT RUN-SHEET LEVEL, WHERE WE ALREADY PRE-REGISTER

This is the uncomfortable part: the discipline **exists** one level down and the outcome spaces are
**still** incomplete.

| crossing | the outcome that occurred | on the pre-registered table? |
|---|---|---|
| 24 | the **rig changed between the arms** (a power cycle separated them) | ⛔ no — and it invalidated the verdict |
| 27 → round 75 | the control **could not start** (the table contemplated it *completing*) | ⛔ no — the bench named it "a third way" |

**The tell is identical at every level — plan, task, run sheet: the outcome that occurs is the one
not on the table.**

⭐ **The test is mechanical: do the enumerated outcomes PARTITION the space?** If a result can occur
that maps to no row, the table is incomplete. ⭐⭐ **The bench applied that test twice and reported
it correctly both times** — so the detector exists. We are running it at *execution* time instead of
at *authoring* time.

---

## 8. The container agent's own error pattern, recorded for the retrospective

⛔ **Four consecutive crossings each shipped a defect the bench caught.** `defect-fixing` overlay §7
("stopping is a finding") was invoked on this basis.

| crossing | defect |
|---|---|
| 23 | claimed 35 MHz was "comfortably inside" the Lexar's envelope — **false**; and named the **instrument** rather than the **flag**, so the bench had to derive `-D TX_HS` |
| 24 | two-arm discriminator with **no row for the rig changing between the arms**; verdict withdrawn |
| 26 | pre-registered `align_delay`/`tx_pad` as the **read-first gate** — those fields **do not exist** in that instrument; also pre-registered an M1 launch reading that arm does not emit |
| 27 | commissioned W12 and W13 — **both already settled** in the measurement record |

### 8.1 The root of it, stated precisely

⭐ **Not carelessness about flags.** Crossing 26 *did* verify `-D SYSCLK_*` and `-D FSPI_*` in source,
and both were right. **The inputs were checked and the outputs never were.** Half-applied discipline.

Two repairs, both mechanical, adopted:

1. **Before pre-registering any reading, `grep` the instrument for the identifier that produces it.**
   If it appears only in comments, it does not exist.
2. **Before commissioning any row, read that row in its governing document.** A task text is an
   assertion about the tree; the record is closer to the tree.

### 8.2 ⚠ A false claim can originate in a tracked source header, not only in a task

`SD_bus_capture.spin2`'s own header listed `align_delay, tx_pad` among what it decodes. **It never
has.** That line is where crossing 26's bad gate came from. Fixed in `65ecb38` with the cost
recorded in the file. ⭐ *A document is an assertion about the tree* applies to source comments too.

### 8.3 Recurring mechanical errors in the same session

- **Reading the wrong command's exit status — twice, two different ways.** Piping a gate through
  `tail` and reading `tail`'s status; and a `cd tools &&` that failed (already there), short-circuited
  the `&&`, and left `$?` reporting the **`cd`**. Both looked like gate failures.
- **Non-ASCII into `.spin2` — three times.** Caught by `check_style --strict` each time. Baseline is
  54 characters (the deliberately preserved MBR box-drawing).
- **A comparison script that found zero rows and printed `problems = 0`** — a discovery failure
  rendering as a pass, the exact class being fixed elsewhere the same day.
- **Apostrophes inside a single-quoted `awk` program**, closing the string.

---

## 9. ⭐ THE DEFECT CLASS THAT DOMINATED THE DAY'S REPAIRS

Three instrument defects were found by the bench and fixed by the container on 2026-09-06, and they
are **one class**: *a gate or message asserting something its inputs cannot support.*

| fix | what it was saying |
|---|---|
| `bd65fcc` | a `RULE_ON` sweep printed *"This card constrains nothing here"* about a card that had shown **six teeth** minutes earlier. The all-pass was **the rule working**. Now refuses to make any claim about the card and points at the paired rule-off run. |
| `65ecb38` | a header claimed the file decodes `align_delay`/`tx_pad`. It never has. |
| `b3b9137` | `G1` and `G5` called a **relocated window** a FAILURE. `ARM_AT_BUSY_RELEASE` now goes first in both G1 chains; `G5` reports **N/A with the reason**. |

⭐ **N/A is not a softened FAIL.** It is the honest verdict — the gate was not applicable, which is a
coverage fact, where FAIL is a claim about the instrument.

⚠ And `b3b9137`'s own chain had **predicted its arrival in the abstract**: *"a new arm is added and
nobody edits the exclusion list."* `ARM_AT_BUSY_RELEASE` was that new arm.

---

## 10. What was accomplished 2026-09-06 — the ledger the audit starts from

⛔ **This is a session ledger, NOT the audit.** The audit must verify each line against the tree.

### 10.1 Tasks closed (4)

- **`#132`** — B1.1 answered. `-D SYSCLK_250` reaches hp=5 at **exactly 25.00 MHz in envelope**.
  Period-5 sawtooth, residue 4 mod 5, teeth `4 9 14 19 24 29`, **safe centre pad 6**.
  ⛔ **The shipped `tx_align_delay = 4` is ON A TOOTH at hp=5.** ⭐⭐ Rule on: `pad 4 -> effective 6`,
  **all 29 pads CORRECT** — the rule works, and **6 is the measured centre**. **No driver change
  required.** Punch (s)'s phase half is decided; only Stephen's thermal ruling remains.
- **`#136`** — B5 done, **both scaling axes drawn** (the f_spi axis had never been drawn on this
  project). `R1` **sysclk-constant** (flat ~1_117 through a 1.75x sysclk change *and* a 63x rate
  change). `t_entry = 1_056 + hp`; `t_exit = 1_134 + 4*hp` — each a sysclk-constant **base plus an
  integer number of hp**, over a 100x hp range. ⭐ `t_entry`'s hp term confirmed in the driver:
  `effectiveAlignDelay()` = `spi_period + align_delay_offset`, at exactly that seam.
  ⚠ **`t_exit`'s two-bit-cell term has no explicit source term — OPEN.**
  ⭐ **hp=6 measured for the first time** (interval cell only; the hp=6 *pad map* remains unmeasured).
- **`#135`** — B4's four phase cells, closed **by reading**, no bench time. Cross-check passed:
  R2 = 6.000 and W3 = 6.000, **identical**. W4 determined to be a **drive/timing** question;
  dispatched to `#169` (fixture with MSB set) and `#140` (re-registration).
- **`#168`** — all four steps. `compiledFeatures()` added at **core tier**; `features=` in `[[CAP-H]]`
  and in every `CATALOG-ROW`; `harvest_catalog.sh` **refuses** a row claiming `arm=0` while bit 6 says
  DEBUG. Verified on three limbs including the negative one.

### 10.2 ⭐ The campaign-level result

**The band is indexed by `hp`, NOT by clock rate.** hp=4 gives the *identical* tooth set
`2 6 10 14 18 22 26 30` at both 25.00 MHz and 43.75 MHz; hp=5 gives `4 9 14 19 24 29`.
⭐ **So a pad rule indexed by `hp` is indexed by the variable that actually sets the cliff. The
driver's is.**

### 10.3 Punch list

- **(s)** — phase half **decided**, driver rule **vindicated**; `closes-by: ruling` only (Stephen's
  >25 MHz thermal opt-in).
- **(u)** — **CONTAINED**: five routes by which contamination could reach a published number are now
  closed mechanically. ⛔ Stays open: `closes-by: measurement`, and the measurement owed is a **second
  de-gated pair** — both G1 constants are re-based at **n=1** and the two arms moved in **opposite**
  directions with a mechanism explaining only the write.
- **(x)** — **NEW, user-affecting.** A sweep hung twice for 299 s, the card then wedged `-8`, and **one
  power cycle cleared both**. A retry did not; elapsed time did not. ⭐ Every `-8` came from a
  **freshly downloaded binary**, so the latched state **survived a full P2 program reload**.
  ⛔ **NOT `#3240`** (that one is boot-time and fires on the first attempt after a reset; here no reset
  intervened). Leading mechanism is the **mid-write wedge**; *SWALLOWED CONDITIONS* item 1 predicts it
  exactly. **n=1 on the positive limb.** ⛔ The run that would test it deliberately **wedges a card on
  purpose** — the bench declined to propose it and the container declined to commission it.
  **Stephen's call.**

### 10.4 Determinations recorded (not fixes)

- The three phase sweeps (`SD_tx_phase_shmoo`, `SD_hs_align_sweep`, `SD_phase_sweep_test`) **cannot**
  be de-gated and **should not** stamp `features=`: a sweep must **set** the knob it sweeps, every one
  of those knobs is behind `SD_INCLUDE_INSTRUMENT`, which force-defines DEBUG. **The contamination is
  the instrument, not an accident of the build**, so the field would report the same constant on every
  build ever made. **A field that cannot vary is not evidence.** Considered and **rejected** rather
  than added for symmetry.
- **B6's reselect / `-3` half has no instrument.** No arm produces a reselect-during-programming, and
  the `keep_cs_on_busy_timeout` fork that once could was removed because its premise was already
  refuted. **There is no flag to toggle and none should be re-added.**
- **W13 is not reachable by the busy-release arm** — the measurement record established this
  2026-09-04 and **predicted exactly what round 78 captured** (a poll fragment and a `CMD13`, no write
  transaction).

---

## 11. The way forward as agreed in discussion — ⛔ NOT YET A PLAN

### 11.1 Goals are UNCHANGED. Stephen, 2026-09-06

> 1. **Understand the driver**
> 2. **Build the instrument**
> 3. **Use the instrument to measure the driver, then tune and make final changes for release**

> *"The reason this driver release is going to be different is we have instrumentation to prove
> behavior through measurement, and that's going to make a strong driver. That is the core of the
> plan."*

**The audit measures progress against exactly this and nothing else.**

### 11.2 Why "adjust the plan in place" was rejected

⛔ **It is not actually available.** To *adjust* a plan you must know what is done, and §2.1 shows we
do not. Adjust-in-place is therefore the same operation with the audit performed **implicitly, badly,
and without a record** — which is how the current state arose. The real choice is **audit
deliberately or audit accidentally.**

Further against it: incremental adjustment is *precisely* what has been happening (every hand-back
edited a task); it leaves the task **form** unchanged, and outcome-closure is structural rather than
patchable; and it has no defined end — adjusting `#137` surfaced `#168` §4, which surfaced the sweeps
determination.

### 11.3 ⭐ The precedent for a reset, and it is proven one level down

The run sheet is **re-cut** at a campaign boundary, seeded with live state only, *precisely because*
incremental patching rots it. It was re-cut on 2026-09-06: **seven spent blocks, six of which were
still headed "THIS IS THE ORDER"** against a wake rule that reads the last such block. **This is that
same operation one level up.**

### 11.4 ⛔ What a reset most easily loses, and what must be protected

**The refutation ledger.** The current tasks carry expensively-earned "already disproven, do not
re-derive" content. A rewrite that drops it re-opens settled questions — and this project has been
bitten by exactly that **twice** with `H-CodeLayout`, the second time by an agent who read the
warning thirty seconds after repeating the mistake it describes.

⭐ **Every refutation must be carried forward verbatim into the new plan BEFORE anything is
rewritten.**

### 11.5 Adopted unconditionally, independent of the audit's findings

1. **Task form: every task carries an outcome table**, and every table carries the
   **"premise already false / already done"** row. That row was missing 4 of 5 times and is the one
   that fired.
2. **The two pre-registration repairs of §8.1.**
3. **The partition test:** an outcome table is incomplete if a reachable result maps to no row.

---

## 12. The audit to be performed — specification

⛔ **NOT STARTED. This is the specification, written before the work, so its scope cannot drift.**

**Method:** fan out to multiple agents, fan back in, study the returns carefully before writing.
⚠ A dispatched agent's output is a **report, not a verification** — claims must be re-checked against
the tree before they enter the report.

**Required coverage, 100%:**

| # | question | source of truth |
|---|---|---|
| 1 | How much of the plan is complete? | the tree and the run/measurement records, **never** the task roster |
| 2 | What is the **purpose** of each plan item? | the plan, restated in the audit's own words |
| 3 | How well are we working **against that purpose**? | evidence, not activity counts |
| 4 | Which tasks are **out of sync**, and how? | each task's claims vs its governing document |
| 5 | Which remaining tasks are **still in sync**? | same test, applied to every open task |
| 6 | Punch list: what is genuinely open? | `PUNCH-LIST.md` vs the tree |
| 7 | Bench runs: what has actually been measured? | `SOCKET-SHMOO-RUN-NOTES.md`, `SD-EDGE-MEASUREMENT-RECORD.md`, `tools/logs/` |

⭐ **"Unknown" is its own category and must never be collapsed into done or not-done.** That collapse
is the discovery-failure-renders-as-a-zero trap this project already has multiple entries for.

⭐ **Expect the audit to CLOSE work.** Three of five tasks on 2026-09-06 were already satisfied in
whole or part. Whether we are behind the plan or **ahead of the roster** is exactly what the audit
settles.

**Deliverable:** a Markdown report auditing the plan against the code we have run, the bench runs
done, the remaining punch-list items, and the tasks — with a statement of where we are, followed by
how we move forward: a new sprint plan carrying the **same** goals, research before tasking, and a
tasking structure built on experiments and their enumerated outcomes.

---

## 13. State at the pause

- **Bench: SHUT DOWN** by Stephen, and it does not come back up until a plan exists.
- **Baton: CONTAINER.** Nothing is waiting on the bench.
- **Driver: `6825c18`, unchanged for the whole session** — no behaviour changed, nothing invalidated,
  no certification restarted.
- **Scope clean.** All gates green at the last commit.
- **Roster:** `#172` and `#137` paused with reasons recorded; zero tasks in progress.
