# Arbiter's own findings — verified directly against the tree, not from any agent report

## F-A1. ⛔ THE AUDIT'S OWN INPUT DOCUMENT CARRIES A FALSE FACTUAL CLAIM

**Claim.** `DOCs/Analysis/PLAN-TASK-DRIFT-FINDINGS-2026-09-06.md` §13 ("State at the pause"):
> "**Driver: `6825c18`, unchanged for the whole session** — no behaviour changed, nothing
> invalidated, no certification restarted."

The handoff context key `next_session_start_here` repeats it: *"Driver = 6825c18 (UNCHANGED all
session)"*.

**What the tree says.** `git log -- src/micro_sd_fat32_fs.spin2`:

| commit | when | change |
|---|---|---|
| `6825c18` | 2026-09-05 21:43 | chain-walk bounding |
| **`66bfde5`** | **2026-09-06 03:11** | **+132 lines, `compiledFeatures()`** |

`66bfde5` is *inside* the 2026-09-06 session (four commits below HEAD `d5c0a43`) and is the
`#168` step-1 deliverable that the same document's §10.1 records as accomplished. **So §13 and
§10.1 contradict each other inside one document**, and §13's stated driver identity is one
commit stale.

**Verdict: FALSE.** The driver at HEAD is `66bfde5`, not `6825c18`.

**Why it is not cosmetic.** The clause "nothing invalidated, no certification restarted" *rests*
on the driver being unchanged. This project has a documented build-layout sensitivity axis
(2026-08-12: a never-executed 42-byte block flipped suites; `H-CodeLayout` has bitten it twice).
A +132-line addition to the driver is exactly the perturbation that axis is about. Whether it in
fact invalidated anything is a separate question — but it cannot be asserted as "nothing" on a
premise that is false. ⭐ **UNKNOWN, and it must be settled, not assumed.**

**What settles it.** Whether any banked capture or certification was taken against `6825c18` or
earlier and is being read as current. The `.cap` files now carry a driver build stamp
(`67a7dcb`, `87aad7e`) — precisely the mechanism that answers this — so the question is
answerable from the artifacts on disk.

**The pattern this instances.** §2 of that document found 5 of 5 *tasks* carrying a false claim.
This is the same defect one level up, in the document written to record that finding, about the
single fact most load-bearing for "nothing was invalidated." It is also the same DIRECTION the
staleness sweeps keep reporting — except inverted: here the record reads *less changed* than
the tree, where tasks read *less done* than the tree. Both are the record trailing the tree.

---

## F-A2. ⛔ A FOURTH INSTANCE OF THE 2026-09-06 DEFECT CLASS IS STILL LIVE — IN A GATE

**Verified by me directly, after agent A1 flagged it. Both halves confirmed.**

`tools/check_plan_progress.sh` exits **1** at HEAD:
> `VERDICT: OFF PLAN for 15 crossings.`  (crossings inspected 16, consecutive without a plan
> item 15, limit 2)

**Half one — the verdict is not supported by its inputs.** The gate's contract (`:21-24`) is that
every crossing commit carries a `Plan-Item:` trailer, and `plan_item_of()` (`:67`) greps
`^Plan-Item:` in the commit body. So what it measures is **trailer discipline**. Crossing 26 is
`38d0f84`, whose subject is literally *"Crossing 26: **#132 closed**, the bench moves to B5…"* and
whose body says *"so #132 is complete — the first task this campaign has closed in two…"*. A plan
item **did** advance; the trailer was simply not written. Crossing 25 (`90d0d84`) is the same shape.
**"OFF PLAN" is a claim about plan advancement that the gate's evidence cannot support.**

⭐ This is exactly the class §9 of the findings document names — *a gate or message asserting
something its inputs cannot support* — of which three instances were found and fixed on 2026-09-06
(`bd65fcc`, `65ecb38`, `b3b9137`). **This is a fourth, and it is still live.** The repair is the same
one `bd65fcc` received: report the fact it can support ("15 crossings without the trailer"), and
refuse to make the claim it cannot.

⚠ **Credit where due:** the gate is otherwise well built for its own failure mode. `:64-71` carry a
self-test that REFUSES if the extractor cannot find a trailer it was handed — a live control,
added `2026-09-03` after a `tr -d '\n'` bug made it report crossings off-plan while the newest one
carried the trailer. The mechanism has a control; the *wording* does not.

**Half two — and this is the worse half — nobody runs it.** `grep -rn check_plan_progress` over the
whole tree returns exactly two hits: the script itself, and a *comment* in
`tools/check_measurement_coverage.sh:24`. It is in **no** hook (`.git/hooks/` holds no non-sample
hook), no CI file, no documented gate list, and no session-start procedure. ⭐ **The counterweight
this project deliberately built against exactly the drift that convened this audit has been sitting
red, unread, for fifteen crossings.**

⭐⭐ That is §6 of the findings document made concrete: *"The rule exists; the trigger does not."*
Here the **detector** exists too. What is missing is still only the trigger.

**Verdict on "all gates green at the last commit"** (findings doc §13): **FALSE as stated.**
16 of 17 container-safe gates pass; `check_plan_progress` exits 1. It was presumably not counted
because it is not part of any list — which is the finding.

---

## F-A3. NOT a defect — `check_instrumentation`'s 2 -> 14 is a new detector, not a regression

Recorded so nobody raises it as an alarm. `#148`'s text says *"check_instrumentation 0 with its
finding count STILL 2 (both pre-existing in writeSector)"*. At HEAD it reports **14**.

The 14 are all in section **2b, "Inverse half-gate: written in every build, readable only in a
gated one"**, which did not exist when that count was taken: `git log -S"Inverse half-gate"` gives
`f0b5665`, **2026-09-04** — *after* `#148`. Every other section reports None, and the size-delta
gate passes both limbs (core 32_908 B vs ALL 40_368 B; DEBUG 35_316 B vs DEBUG+INSTRUMENT
35_952 B). The script is advisory and never gates a build (rc=0).

**Verdict: the count is not comparable across that commit.** The 14 are a real advisory backlog —
ungated writes to `last_cmd*` / `ocr_value` / `cmd12_capture_len` readable only under a gate, which
is a P6 question (cost paid in every build for a reading only some builds can take) — but they are
newly *visible*, not newly *created*.

---

## F-A4. ⛔⛔ THE RUN SHEET'S LIVE ENTRY POINT COMMISSIONS WORK THAT HAS ALREADY RUN AND ALREADY FAILED TO ADVANCE

**The most actionable finding so far. Verified end to end by me.** A1 raised it; every step below
was re-checked against the tree, not relayed.

**The wake rule.** `ROUND-16-RUN-SHEET.md:24` — *"the live section is the **last** one in the file
and says `THIS IS THE ORDER`"* — and `:6111` confirms the search runs *"from the last `THIS IS THE
ORDER` heading to EOF only."* So a bench session waking cold executes exactly one block.

**That block is crossing 27** (`:7395`, commit `b7e199d`, 2026-09-06 01:53), and it is the **only**
live one — `grep` returns three hits, two of which are the rule describing itself. ⭐ **So the
2026-09-06 re-cut worked.** `cf9701a` (00:40) — *"six blocks stop all claiming to be the order"* —
did what §11.3 says it did. **The re-cut mechanism is sound and is not the defect.**

**What the live block commissions.** W12 and W13, asserting at `:7485`:
> *"**W12 IS THE ONE THAT MATTERS** … ⛔ **this driver has NEVER been verified to provide them** …
> W12 closes as verified — **for the first time.**"*

**What is true.** `SD-EDGE-MEASUREMENT-RECORD.md:61`, in the record's own words:
> *"⛔ **ROUND 78 (2026-09-06) RAN THE BUSY-RELEASE ARM FOR W12 AND W13. IT ADVANCED NEITHER, AND
> THIS PAGE SAID SO TWO DAYS EARLIER.**"*

- W12 was verified **2026-09-04** at *"at least 504 clocks (a floor)"* (`:138`), reproducible with
  **delta 0** across the v1/v2 pair (`:191`). Round 78 returned *"at least 8"* — **weaker**.
- W13 is **not reachable by that arm** — established 2026-09-04 and it *predicted exactly* what
  round 78 captured.

**Verdict: the live order is spent, and nothing marks it spent.** It has been run once with a null
result. ⛔ **A bench session waking now would run it a third time.**

**The repair is NOT another re-cut.** The re-cut retires *superseded* blocks when a new one is
authored. What is missing is the other half: **a block is not marked spent when it RUNS.** Crossing
27 ran as round 78, produced nothing, and its heading never changed — because the marking is done
by the *next* authoring act, and there has not been one. ⭐ **The two events are different and only
one of them has a mechanism.**

⚠ **Not urgent, but it gates the bench's return.** Stephen has the bench shut down until a plan
exists, so nothing will read this block before then. The new plan is precisely what brings the bench
back up — so this must be repaired *as part of* that plan, not after it.

**Bonus, same block, same class as F-A1:** `:7412` states *"Driver still `6825c18`. **Nothing
invalidated.**"* True when written at 01:53; falsified by `66bfde5` at 03:11 the same morning. This
is where the findings document's §13 claim came from — **the stale fact propagated document to
document rather than being independently re-derived.**

---

## F-A5. ⛔ A GATE THAT FINDS REAL DRIFT AND EXITS 0 — AND IT FOOLED THIS AUDIT'S OWN SWEEP

**Raised by A3, verified by me, and sharper than reported.**

`tools/check_doc_counts.sh` at HEAD prints **two red `DRIFT` lines** and a yellow summary
*"2 drifted count(s)"* — then **exits 0**. `grep -c 'exit 1' tools/check_doc_counts.sh` returns
**0**: the script has no failing exit path at all. It cannot fail.

The drift is real, not cosmetic:

| check | documented | actual | note |
|---|---|---|---|
| table rows vs grand total | 635 | **660** | 30 per-suite rows summed, `src/regression-tests/README.md` |
| rows vs source | 660 | **derived 684** (a lower bound) | the script's own text: *"A card tally may legitimately exceed it; **it must never fall below it**."* |

So the documented per-suite rows sit **below the derived floor**, which the gate itself declares
forbidden — and reports success anyway.

⭐⭐ **This is the §8.3 defect exactly** — *"a comparison script that found zero rows and printed
`problems = 0`"* — except **worse**: this one found **nonzero** problems and still returned 0.

⚠ **AND IT CAUGHT ME.** My own sweep across 17 gates read exit codes directly from a file, which is
the discipline §8.3 prescribes after that error was made twice. It recorded `check_doc_counts rc=0`
and I would have reported it green. **The discipline was followed correctly and still produced a
false pass, because the exit code is not this script's verdict.** ⭐ The repair to my method is not
"read exit codes more carefully" — it is that **a gate must be judged by a contract it states**, and
this one states none. Compare `check_instrumentation`, which prints *"Advisory: this script never
gates a build"* and is therefore honestly readable at rc=0.

**Third instance of the class, alongside F-A2.** Findings-doc §9 named three on 2026-09-06 and called
them one class. The audit has now found **three more still live**: `check_plan_progress`'s
unsupported verdict, this one's silent pass, and the run-sheet block of F-A4.

---

## F-A6. THE RELEASE GATE'S SOURCE OF TRUTH IS UNTRACKED

`git check-ignore -v DOCs/Plans/PUNCH-LIST.md` -> **`.gitignore:251`**. The punch list is
deliberately gitignored, consistent with the settled `.claude/` + `DOCs/procedures/` policy — ⛔ and
that policy is settled, so this is **not** a request to track it.

But it has a consequence nobody has written down: **the document that decides what ships has no
history.** A claimed resolution cannot be diffed against the commit that made it; it can only be
re-derived from code, which is what A3 had to do for all 11 items it verified. Every other
governing document in this audit was checkable *because* `git log` reaches it.

⭐ **The honest framing: the punch list is a snapshot, not a ledger.** Its accuracy is therefore
maintained only by audits like this one. A3's result says it is currently accurate — **11 of 11
claimed-DONE items verified present in the tree, 0 not-done-when-done** — which is a genuinely good
result and the opposite of the direction every roster sweep has found. It is worth stating plainly
that the punch list is the *best-maintained* record in this project.

---

## F-A7. ⛔⛔⛔ THE HEADLINE. `#138` IS A FIVE-HOUR BENCH TASK WHOSE FIRST GATE IS GUARANTEED TO ABORT IT

**Raised by A2. I re-verified every limb against the tree; the claim holds completely.**

`#138` (B7/B7.1, card characterization, est. 5 h, five card seatings) pre-registers:

> *"PRE-REGISTERED: `$0000_0F14` reproduces **M1 = 10.000 sysclks with ZERO spread**; it is the
> continuity control, so **if it does not reproduce, something in the rig or the driver moved and
> NO OTHER CARD'S NUMBER IN THIS RUN IS TRUSTWORTHY** until that is explained."*

**It does not reproduce, it has not reproduced for nine days, and both facts are already written
down in this repo.**

`ROUND-16-RUN-SHEET.md:2357` — *"**M1 DOES NOT REPRODUCE**, AND 78 % OF THE GAP IS NOT THE FIXTURE
(2026-08-28, sessions 121-122)"* — with this table, reproduced in
`SD-EDGE-MEASUREMENT-RECORD.md:214-222`:

| source | raw mean | bins | samples |
|---|---|---|---|
| archived M1 (`$AA` fixture) | **10.000** | **ONE, zero spread** | 2 340 |
| position stamp, 2026-08-28 | **12.031** | three (11, 12, 13) | 2 047 |
| position stamp, v1 pair, 2026-08-31 | **12** | three (11, 12, 13) | 2 048 |
| position stamp, v2 pair, 2026-09-01 | **12** | three (11, 12, 13) | 2 049 |

**Three independent measurements, two fixtures, four days, the same card — all 12, none 10.000.**

And the discrepancy is **explained**, so it is not even an open question.
`M1-ARCHIVE-PRIMARY-EVIDENCE.md:32-46`: the archived 10.000 was taken on a **different rig
topology** — SCK mirrored through a jumper from P61 while MISO was read **directly** off the card's
own pin. The current rig reads both through **equal-length stubs**. For a *relative* timing
measurement that is a fundamentally different instrument, *"and it has never been controlled for in
any archive comparison."* The document even confirms the **sign** is right: a late-arriving mirrored
SCK against an undelayed MISO measures the interval **short**, which is the direction observed.

### Why this is the worst instance in the roster

⛔ It is not merely a stale fact. **It is an abort gate wired to a falsified premise.** Run as
written, the bench seats card one, reads 12, trips *"no other card's number is trustworthy"*, and
**discards a five-hour five-seating session** — including B7.1, which the task itself marks
`⛔ NOT OPTIONAL` and which requires seating a card the main set does not contain.

⭐ **This is §3.2 in its purest form** — *"the outcome that actually occurred was one the task had
not enumerated"* — with an aggravating factor the 2026-09-06 cases did not have: **the outcome was
already recorded in two governing documents before the task was written.** The precedence rule
(tree -> governing document -> task record) would have caught it in one `grep`.

### What the repair is — and it is NOT "update the number"

The continuity control is a **good idea** and must survive. What is broken is its **reference
value**: it was taken on a different topology. The control has to be re-based on a measurement
from **this** rig — the 2026-09-01 v2 pair reads **12, three bins (11/12/13), n=2 049**, which is
the current instrument's own reading of the continuity card. ⚠ And the re-registration must state
the **tolerance**, because "zero spread" is itself a property of the archived fixture and not of
this one: three bins is the normal behaviour here, so a gate demanding zero spread fails on a
healthy rig.

⛔ **Do not let this be fixed by editing the number in the task.** Per the discipline this project
already runs, a re-registration is authored against the record, not patched into the roster — the
same ruling already made for W4 (`#169` forbids editing W4's pre-registration; it belongs to `#140`
with the measured answer as input).

---

## F-A8. `V1.8.0-RELEASE-ITEMISATION.md` CALLS THE INSTRUMENT CERTIFIED; ITS OWN SUPPORTING RECORD SAYS SIX OF NINE GATES NEVER RAN

**Raised by A1, verified by me by reading both documents.**

`V1.8.0-RELEASE-ITEMISATION.md:333` (§7.1):
> | **A2** | the instrument … | ✅ **built and certified** (shakeout 19/0 against content known by construction) |

and `:339` (§7.2 step 1): *"**Certify the instrument** — the only hard prerequisite | ✅ done"*.

`DOCs/Research/BENCH-CERTIFICATION-RECORD.md` §5 is headed — in its own words —
**"⛔ NOT certified, and named so it cannot be mistaken for certified"**, and lists
`:141`: *"**G2, G3, G4, G7, G8, G9** as capture-time gates | **never run on this rig**"*.
Per-gate at `:24-31`: G2 not run; **G3 not run** (mirror ≡ direct — the core claim that the mirrors
report what the card does, closed by *argument*); G4 not run; **G7 not run** (*"flagged in §15.11 as
most likely to fail"*); G8 not run; G9 not run as a capture-time gate.

**Verdict: the itemisation overstates.** ⭐ The two documents are not in conflict about the *facts* —
`BENCH-CERTIFICATION-RECORD.md` was authored precisely so this could not be misread, and it does its
job. The itemisation simply never absorbed it. **Three of nine gates certified is not "certified";
it is "certified in part, on the limbs that were run."**

⚠ And note which limbs are missing: **G3 is the one that says the mirrors agree with the card.**
Everything measured through the four-mirror rig rests on it, and it is closed by argument rather
than by measurement. That is a P2 violation on the instrument's load-bearing claim — the exact
shape of *"an instrument shown only healthy input has not been verified."*

---

## F-A9. ⭐ A PRE-REGISTRATION FIRED, WAS ANSWERED BY THE CAMPAIGN, AND ITS OWN BRIEF NEVER RECORDED IT

**Found while verifying A2's claim about `#140`. Both of A2's limbs confirmed, and a third thing
fell out that neither the task nor the agent had.**

**A2's two claims, both TRUE:**

1. `#140` item (1) says §9's pre-registrations must be *"RE-REGISTERED against the new rig (they do
   **NOT** carry over)"*. `BIT-CENTERING-RUN-BRIEF.md:318-323` — **they were re-registered
   2026-08-27**, nine days before, and the re-registration reached the *opposite* conclusion with a
   stated reason: *"The readings themselves do not change: every row here predicts an **outcome** (a
   band, a shift in sysclks, a launch-delay direction), **not a rig wiring detail**, so nothing below
   needed rewording."* ⛔ The task asserts the negative of what the document decided.
2. `#140` cites `ROUND-16-RUN-SHEET.md:2438` as reserving the R10 archive decision (*"not called
   here"*). Line 2438 is about whether a cheap read-only brief may be run against a standing
   commitment — **wrong line and wrong subject.**

**⭐ THE THIRD THING — and it is a result we are holding without knowing it.**

`BIT-CENTERING-RUN-BRIEF.md:111` pre-registers, in the brief's own words:
> *"**Constant `hp`, varying rate:** F (25.00), B (31.25), A (43.75) — three rates at `hp=4`.
> **If phase depends on rate, these differ.**"*

The 2026-09-06 campaign result (findings doc §10.2, from `#132`/`#136`):
> *"**The band is indexed by `hp`, NOT by clock rate.** `hp=4` gives the **identical** tooth set
> `2 6 10 14 18 22 26 30` at **both 25.00 MHz and 43.75 MHz**."*

**That is cells F and A of the registered triple, and they came back identical.** The registered
antecedent is satisfied and its conclusion follows: **phase is not a function of rate.** ⚠ Stated
precisely: **two of the three cells** are collected — B (31.25 MHz) was not run, so the reading is
a two-point result, not the three-point one registered. It is a strong answer, not yet the full row.

**And the brief does not know.** `git log -1 -- DOCs/Plans/BIT-CENTERING-RUN-BRIEF.md` ->
`246f594`, **2026-08-27**. The file has not been touched since. It still records only Q3 as answered
(`:33`, session 74, 2026-08-26). ⭐ Meanwhile the document *is* capable of recording an answer — §Q3
shows the exact format — so the mechanism exists and simply was not used.

**Verdict on `#140` item (1): PREMISE FALSE, and the underlying work is further along than either
the task or the brief says.** The real owed work is not "re-register §9" but **"record that §9's
central row has been answered, and note that cell B is uncollected"** — a smaller and different job.

⚠ Consistent with A4's independent finding that **the B5 harvest is orphaned** (`t_entry = 1_056 +
hp`, `t_exit = 1_134 + 4·hp`, hp=6 measured for the first time — appearing in no research document).
**Two campaign results in a row, banked in the run notes and never landed in the document that
governs them.** That is a pattern, not two accidents: ⭐ **we have a mechanism for taking readings
and no mechanism for retiring the question that commissioned them.**

---

## F-A10. ⛔ `#144`'s DELIVERABLE IS NOT BLOCKED — IT IS IMPOSSIBLE AS SPECIFIED, ON HARDWARE GROUNDS

**A2 raised it. I verified it in the source and the source states the mechanism outright.**

`#144` asks for source-side observer counters on **all four** SPI sources, *"folded in as a STANDING
gate"* — running **during** each ordinary capture. Its stated blocker:

> *"-D P62_PROBE IS STRUCTURALLY MUTUALLY EXCLUSIVE WITH CAPTURE TODAY … **that exclusion has to be
> resolved architecturally — this is not 'add a field', it is rework of the arm structure.**"*

**That diagnosis is wrong, and the file says why in the directive's own message**
(`diagnostic-tests/SD_bus_capture.spin2:563`):

> *"P62_PROBE and CAPTURE are mutually exclusive: … A capture arm prints its banner, self-tests and
> build declaration first, **which reconfigures P62 as the DEBUG transmitter and destroys the counter
> before RDPIN reaches it.**"*

Corroborated at `:182` — *"P2KB: `DEBUG_PIN_TX` default = **62**, `DEBUG_PIN_RX` = **63**"* — and at
`:205`: *"Any arm that prints before it reads P62 will report a **zero**, and the zero will not be a
[real reading]."*

⭐ **So this is not arm structure. It is the board.** P62 is the P2's DEBUG serial transmit pin.
A standing per-capture gate requires the counter to survive while a capture runs, and **a capture
necessarily prints** — the export path *is* debug output. No restructuring reconciles those.

**And there is no alternative pin.** `:198`: *"P62 at -1 or P63 at -2, and **P63 is permanently
out**"* (DEBUG RX). The two candidates for observing P61/SCK are exactly those two, and one is
consumed by DEBUG TX, the other by DEBUG RX.

### The determination this forces

| channel | observer | standing per-capture gate? |
|---|---|---|
| MISO P58, MOSI P59, CS P60 | **P57** (rel +1/+2/+3) | ✅ reachable |
| **SCK P61** | **P62** (rel −1) | ⛔ **unreachable while anything prints** |

⭐ **`#144`'s "coverage is FOUR OF FOUR" is true of the *observer capability* and false of the
*standing gate*.** Three of four can stand; the SCK channel is reachable only in a dedicated
no-print probe arm — which is exactly what `P62_PROBE` already is, and it already ran successfully
(`#143`: observer 1_009 exact, control 601 exact).

**Verdict: PREMISE FALSE.** `#144` is not awaiting rework; it is awaiting **re-specification** at
the scope the hardware allows: a three-channel standing gate, plus SCK certified periodically by the
separate probe arm. That is a smaller, buildable task and it should be written as one.

⚠ **Correction to A2's report before it propagates:** A2 states the exclusion set *"has grown from
five `#error`s to nine."* The **five** `P62_PROBE` exclusions `#144` names are all still exactly
five (`:563, 566, 569, 572, 575`, against CAPTURE / WRONG_BASE / WRITE_CAPTURE /
HARNESS_CONTINUITY / G9_COUNTER). What grew is the file's **total** `#error` count across all arms.
`#144`'s only error there is the **line numbers** (`:502-516`, drifted). The count of five is right.

---

## F-A11. ⛔⛔ THE EXPORT PATH IS BROKEN, 0 FOR 2 — THE INSTRUMENT CANNOT CURRENTLY BANK A MEASUREMENT

**A4 reported it; I verified it from the commit that recorded it, `974bd45` (2026-09-06), whose
subject says it outright:** *"Round 78: the trailing clocks are there, eight of them, **and the
export that would prove it is broken**."* Body:

> *"**`EXPORT_CAP` is 0 for 2 and fails at different points** — once **after 259 of 2390 lines**
> with a corrupted line and a **53-second stall**, once **inside the seam census, which touches no SD
> hardware at all**. `cap_extract` refused both and the logs were not hand-read. **Not a timeout:**
> the first attempt was emitting 259 lines in half a second."*

**Corroborated by the artifact count.** The newest `.cap` on disk is
`SD_bus_capture_260903-223454.0.cap` (**2026-09-03**). Rounds 77 and 78 ran on **2026-09-06** and
left **no capture**. Eight `.cap` files exist; none is newer than the export breaking.

### Why this is the most consequential instrument finding in the audit

The three standing goals are *build the instrument* and *use it to measure the driver*. The export
path is the seam where a measurement becomes a **durable, re-measurable artifact** — the property
that let `#135` close for free on 2026-09-06 by re-reading captures taken on 09-01, and the property
`cap_measure --reference` exists to protect.

⛔ **With `EXPORT_CAP` down, every reading taken from now on exists only in a bench log — and
`tools/logs/` is gitignored** (A2 confirmed this and correctly marked log-borne claims UNKNOWN
rather than assuming them). ⭐ **Round 78's `W12 = 8` is already in that state: a result we hold, in
a form we cannot re-measure and cannot diff.**

⭐ **The failure mode also rules out the easy explanations by itself.** One of the two failures was
**inside the seam census, which touches no SD hardware**, and the other was **not a timeout** (259
lines in half a second). So it is not the card, not the bus, and not throughput. That narrows it to
the debug/export channel itself — and note `#145` limb (c) has been carrying exactly the open
question *"`debug()` throughput over ~2 400 lines has never been measured; the no-compression ruling
rests on it."* **That unmeasured assumption and this failure are about the same channel at the same
scale (2 390 lines).** ⚠ Adjacent, not proven identical — worth stating as a lead, not a cause.

**Disposition: this belongs at the front of the next sprint, ahead of every campaign row.** No B
campaign can bank a durable result until it is fixed, and the bench does not come back up until the
plan exists — so the plan should not send the bench anywhere until this is closed.

---

## F-A12. ✅ THE PUNCH LIST'S NUMBERS VERIFY EXACTLY — recorded because a confirmation is a result

A3's counts were re-derived independently by me, by counting the classification lines in
`DOCs/Plans/PUNCH-LIST.md` rather than by reading A3's report:

```
82  STATUS: OPEN     | user-affecting: no
31  STATUS: DONE     | user-affecting: no
22  STATUS: OPEN     | user-affecting: yes      <-- THE RELEASE GATE
19  STATUS: DONE     | user-affecting: yes
 3  STATUS: PARKED   | user-affecting: no
 3  STATUS: DECLINED | user-affecting: no
--- 160 total
```

Every figure matches A3 exactly: 160 items, 104 open, 50 done, 3 parked, 3 declined, **22 open and
user-affecting**.

⭐⭐ **THE RELEASE GATE IS 22 ITEMS.** Each must be **fixed** or **accepted by Stephen in writing,
with the reason recorded on the item**, before v1.8.0 ships. That is the number the gate exists to
put in front of him, and this audit is the act that puts it there.

⭐ **And the direction of this result is worth stating plainly, because it is the opposite of every
other record in this audit.** A3 checked 11 claimed-DONE items against the tree and found **11 of 11
genuinely fixed**, with **zero** not-done-when-done and **zero** claimed-resolutions with no code
behind them. Every other governing record examined today was stale in the understating direction.
**The punch list is the best-maintained record this project has** — and it is the one that is
gitignored and has no history (F-A6). ⭐ That is not a coincidence to explain away: it is maintained
by being *read* at gates, which is precisely the trigger every other record lacks (§6).

⚠ One correction to A3 to carry: its *"10 closable in the container"* figure is **8**. Two items it
counted — `5485` (busy mid-write) and **(x)** — carry `closes-by: fix` while their own bodies say
they are blocked, (x) on a run that deliberately wedges a card, which **the bench declined to
propose and the container declined to commission — it is Stephen's call.** Corrected split:
**8 container · 11 bench · 3 ruling.** The error ran in the direction that makes the backlog look
more actionable than it is.

---

## F-A13. TWO CLOSED TASKS NAME UNFINISHED WORK IN THEIR OWN CLOSING TEXT, AND NOTHING PICKED IT UP

**A1 raised it; verified in the exported roster.** Both are marked `[x]`:

- **`#133`** (B2, read launch and exit) — closed because *"ALL FOUR NAMED HARVEST ROWS ARE ALREADY
  ANSWERED, FROM A CAPTURE TAKEN 2026-09-01 AND NEVER MEASURED. NO BENCH RUN WAS NEEDED."* ⭐ The
  closure is **correct**. But the same text says:
  > *"*** **WHAT ACTUALLY REMAINS, AND IT IS THE SECONDARY HALF:** *** the `align_delay` **SWEEP**
  > across the shipped `[-8,+16]` clamp, so the index question is answered across the range."*

- **`#134`** (B3, byte-regime economics) — primary half answered (18.375 against a registered
  17.3, in band; the 5.5 % bus-efficiency headline survives). Its text then says:
  > *"That needs the **DECODER**, and without it a rate is still just a rate. ⚠ **The second
  > pre-registered question is also still open: IS THE TOKEN POLL WORSE THAN THE CRC PATH.**"*

**No open task covers either.** `#133`'s sweep and `#134`'s decoder-dependent attribution and second
pre-registered question are not in `#137 #138 #139 #140 #144 #167 #169 #172`.

**Verdict: a real plan gap, in the *opposite* direction from the staleness sweeps.** Those always
found *"reads NOT-DONE when it is DONE."* This is **reads DONE when a named limb is not** — and it
arises from an otherwise good act: closing a task the moment its primary question is answered.

---

## ⭐⭐⭐ SYNTHESIS — THE STRUCTURAL FINDING THIS AUDIT ADDS, AND IT IS NOT THE ONE FROM 2026-09-06

Four independent instances, found by four different routes, are one mechanism:

| # | a result was produced | and the thing that commissioned it was never retired |
|---|---|---|
| F-A4 | round 78 ran crossing 27 and advanced nothing | the block is still the file's **live order**; a cold bench runs it a third time |
| F-A9 | the campaign answered §9's central row (`hp`, not rate) | `BIT-CENTERING-RUN-BRIEF.md` untouched since **2026-08-27** |
| A4 | B5 banked `t_entry = 1_056 + hp`, `t_exit = 1_134 + 4·hp`, hp=6 first measured | appears in **no research document** |
| F-A13 | `#133`/`#134` answered their primary halves | each named a secondary half that **no open task carries** |

⛔ **The 2026-09-06 diagnosis was that task text goes stale — facts cached in tasks perish.** That is
true and it is fixed by the outcome-table reform already adopted.

⭐⭐ **This is the other half, and nobody has named it: we have a mechanism for TAKING readings and
no mechanism for RETIRING the question that commissioned them.** A result lands in a run note or a
hand-back and stops there. The governing document that posed the question is never told it was
answered; the run-sheet block that commissioned it is never marked spent; the residue of a
partially-closed task is never re-tasked.

⭐ **The two halves have the same root — §6's "the rule exists; the trigger does not" — but they need
DIFFERENT repairs, and only one of them is currently designed:**

- **Staleness of task text** -> the outcome table. **Adopted 2026-09-06.** ✅
- **Non-landing of results** -> **nothing exists.** ⛔ Unaddressed.

**And the second one is why the first one keeps firing.** A task goes stale *because* the answer that
falsified it landed somewhere the task's reader never looks. `#137`'s W12 claim was false because the
measurement record knew and the task did not. `#138`'s abort gate is falsified because the M1
non-reproduction landed in the run sheet and the measurement record and never reached the task.
⭐ **Closing the result loop would have prevented four of the five 2026-09-06 failures at source,
rather than catching them at execution.**

**This is the finding that should shape the new plan** — alongside carrying the refutation ledger
forward verbatim, which is the reset's other non-negotiable.

---

## F-A14. ⚠ `#126` / A0.4 — "DID THE ERADICATION BREAK THE DRIVER?" IS **UNKNOWN**, AND THIS IS THE CATEGORY WORKING AS INTENDED

A1 reported `#126` as *"marked `[x]` with no completion timestamp and **no run record anywhere in
the tree**."* ⚠ **The second half is overstated and I am not repeating it.** Here is what I verified.

**What `#126` is.** A0.4 REDUCED, re-scoped **2026-08-29 by Stephen**, answering one question:
*"did the eradication break anything?"* — after A0.2 moved **13 statements** out of `readSector`'s
timing window and gated 40 more, A0.3 removed the `keep_cs` fork and took EXPERIMENT 3 off the
production write path, and A0.1's mint re-gated **24 methods**. Prescribed shape, on
`$0000_0F14` already seated: `SD_performance_benchmark` **standard**, then **`-D HIGH_SPEED`**, then
`SD_RT_speed_tests` — *"EXACTLY the entry baseline's shape, on EXACTLY the same card, so the
before/after diff is field-for-field."*

**Evidence found:**

| arm | evidence | verdict |
|---|---|---|
| `SD_RT_speed_tests` | `tools/logs/SD_RT_speed_tests_260903-141612.log` — **`21 Tests - Pass: 21, Fail: 0`**, clean `END_SESSION` | ✅ ran green, **after** the re-scope |
| `SD_performance_benchmark` standard | 99 benchmark logs exist; **newest is `260828-135401`** | ⛔ none after the 2026-08-29 re-scope |
| `SD_performance_benchmark -D HIGH_SPEED` | same | ⛔ none after the re-scope |
| a recorded **verdict** | `grep -i "A0\.4"` over `SOCKET-SHMOO-RUN-NOTES.md` and `V1.8.0-RELEASE-ITEMISATION.md` -> **zero hits** | ⛔ no document says it passed |
| task timing | `(est: 45m)` with **no `(actual: …)` field** — unlike `#160` `(actual: 1470m)` and `#148` `(actual: 0m)` | ⚠ consistent with never having been started |

**Verdict: UNKNOWN.** ⛔ Not "done" — one of three arms has a post-re-scope green run and the two
benchmark arms do not, and nothing records a verdict. ⛔ And **not** "not done" — the speed-tests arm
genuinely ran green on 2026-09-03, and 99 benchmark logs exist whose relationship to the A0 landing
dates I did not establish.

⭐ **This is exactly the case the "UNKNOWN is its own category" rule was written for**, and it is the
one place in this audit where collapsing it either way would have done real damage: collapsed to
*done*, every measurement since rests on an unverified driver; collapsed to *not done*, we would
re-run a 45-minute bench task one third of which already passed.

**What settles it, cheaply and container-side:** compare the commit dates of the A0.1/A0.2/A0.3
landings against `SD_performance_benchmark_260828-135401`. If the eradication landed **before**
2026-08-28, that log *is* the post-eradication benchmark and A0.4 is effectively satisfied by
existing artifacts — the `#135` pattern again. If **after**, two benchmark arms are genuinely owed.
⭐ **No bench time is required to find out**, which is why this belongs in the container batch and
not in the queue for the bench's return.

---

## F-A15. ⛔⛔⛔ THE TEST FRAMEWORK'S OWN NEGATIVE-LIMB CONTROL EXISTS, IS PRECISE, AND HAS NEVER RUN

**A5's sharpest finding. Verified by me in the file and against `tools/logs/`.**

`diagnostic-tests/RT_framework_selftest.spin2` (dated 2026-08-31), header verbatim:

> *"**Purpose.... Prove the `isp_rt_utilities` false-green hardening CAN fail** (v1.7.0 section 2).
> Runs the framework alone (**no SD card needed**) and deliberately trips each new failure path …
> **EXPECTED… `"* 6 Tests - Pass: 3, Fail: 3"` and NO `"BAD TEST COUNTS"` line. Any other totals mean
> the framework hardening has regressed.**"*

`ls tools/logs/ | grep -c RT_framework_selftest` -> **0**. Across **8 910** logs. **It has never
been run.**

⭐⭐ **This is a P2 violation at the base of the pyramid.** Every "635 tests, all green" claim in this
project — the ZERO TOLERANCE rule, the release gate's regression parade, the entry baseline — is
reported by `isp_rt_utilities`. **That reporter has never been shown capable of reporting a
failure.** Its five failure paths (sub-check shortfall, guard-byte poke, `requireSetup(FALSE)`,
`subTestPer` reset, `perRunNonce` stability) were verified **by construction only**.

⭐ **And the control is already written, to this project's own best standard** — a named expected
result (`Pass: 3, Fail: 3`), an explicit "any other totals mean regression" clause, and a stated
independence from the SD card. **Someone did the hard part and the run never happened.**

**Cost to close: one download, no card, no seating, no card-state risk.** ⭐ It is the cheapest
high-value item found anywhere in this audit and it should be **the first thing the bench does when
it comes back up** — before any campaign, because every campaign's pass/fail reporting depends on it.

---

## F-A16. THREE `-D` IDENTIFIERS ASSERTED BY LIVE DOCUMENTS DO NOT EXIST IN ANY SOURCE FILE

**A5 found them; I re-ran the grep.** `grep -rl <id> --include=*.spin2 .` returns **0 files** for
all three:

| identifier | asserted where | asserted as |
|---|---|---|
| `-D DUP_CAND0` | `PUNCH-LIST.md:3560` (a **live** item) | **built** |
| `-D RT_NO_HEARTBEAT` | `SOCKET-SHMOO-RUN-NOTES.md:27989` | **exists** |
| `-D SD_INIT_QUIESCE` | `SOCKET-SHMOO-RUN-BRIEF.md:1534-5` | two literal, copy-pasteable command lines |

⭐ **This is repair #1 of §8.1 — adopted 2026-09-06 — applied for the first time, and it fires three
times immediately.** *"Before pre-registering any reading, `grep` the instrument for the identifier
that produces it. If it appears only in comments, it does not exist."*

⚠ `SD_INIT_QUIESCE` is the dangerous one: it appears as **runnable command lines in a run brief**.
A bench session handed that brief would build a binary in which the flag silently does nothing —
and `pnut-ts` does not error on an unreferenced `-D`. **The arm would appear to run and would
measure the unmodified default**, which is the "discovery failure renders as a value" trap in its
worst form: not a zero, but a *plausible wrong reading*.

---

## F-A17. ⚠ CORRECTION TO MY OWN F-A14 — the cheap settling step did NOT settle it

I proposed dating the A0.1/A0.2/A0.3 landings against the newest benchmark log. I ran it:
`git log --grep="A0\.1\|A0\.2\|A0\.3" -i -- src/micro_sd_fat32_fs.spin2` returns **one** commit
(`1a4ea4d`, 09-01, and it is the `#148` busy-ticks work, not an A0 landing). **The A0 eradication
commits are not labelled by their A0 numbers**, so the date comparison cannot be made that way.

**`#126` / A0.4 therefore remains UNKNOWN**, and settling it needs the harder method: identify the
A0.2 commit by its *content* (the 13 statements moved out of `readSector`'s timing window) and
compare that date against `SD_performance_benchmark_260828-135401`. Still container-side, still no
bench — but not the one-liner I implied. ⭐ Recorded rather than quietly dropped, because "the cheap
check did not work" is exactly the kind of result that otherwise disappears.
