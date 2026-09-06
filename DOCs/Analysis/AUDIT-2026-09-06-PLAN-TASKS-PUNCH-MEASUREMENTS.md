# The 100 % audit — plan, tasks, punch list, measurements

**Performed 2026-09-06 against `HEAD = d5c0a43`.** Specification:
`PLAN-TASK-DRIFT-FINDINGS-2026-09-06.md` §12, written before the work so its scope could not drift.
⛔ Not re-scoped. All seven required coverage questions are answered below.

**Bench state: SHUT DOWN by Stephen and unchanged by this audit.** Nothing here flips the baton,
asks for a session, or authors a run sheet. No hardware was touched.

---

## 0. How it was done, and what that is worth

Five read-only survey agents were fanned out — plan completion, task sync, punch list, measurements,
instrument inventory — under Stephen's authorisation (*"You can sick multiple agents against this…
This is all study"*). ⚠ **A dispatched agent's output is a report, not a verification.** Every claim
below that carries a verdict was **re-run against the tree by the arbiter** before entering this
document. Where an agent's claim did not survive that check, the correction is recorded rather than
the claim (F-A10, F-A12, F-A14) — and one of the corrections is to the arbiter's own work (F-A17).

**Precedence throughout: tree -> governing document -> task record -> context key -> memory.**

---

## 1. ⭐⭐⭐ WHERE WE ARE — the verdict, up front

**We are simultaneously AHEAD OF THE ROSTER and BEHIND THE PLAN, and the two must not be netted
against each other.** That is row (d) of this audit's own outcome table, and it is what fired.

- **Ahead of the roster.** Of eight open tasks, **four are already satisfied in whole or part**
  (`#137`, `#138`, `#140`, `#144`), **six of eight carry at least one false or stale factual
  claim**, and 23 of 26 pre-registered measurement rows are **already answered by captures sitting
  on disk**. The 2026-09-06 finding — that we do not know what we have already accomplished —
  reproduces exactly.
- **Behind the plan.** The instrument's **export path is broken, 0 for 2** (F-A11); the test
  framework's own failure control **has never been run** (F-A15); **six of nine** capture gates were
  never run while the release itemisation calls the instrument *"built and certified"* (F-A8); and
  two closed tasks left named limbs that **no open task carries** (F-A13).
- **Unknown, and kept unknown.** Whether the A0 eradication broke the driver — the question A0.4
  exists to answer — is **not established** (F-A14), and the cheap check for it failed (F-A17).

### Against the three standing goals

| goal | verdict |
|---|---|
| **1 · Understand the driver** | **Strongest.** B5's decomposition (`t_entry = 1_056 + hp`, `t_exit = 1_134 + 4·hp`) is real physics, and it produced a live driver question — `t_exit`'s `4·hp` term has no explicit source term. ⚠ The result is banked in run notes and appears in **no research document**. |
| **2 · Build the instrument** | **Built broadly, certified narrowly.** Five artefacts in the whole tree demonstrably measured their own negative limb. 15 of 19 static gates have no live control. The export seam is down. |
| **3 · Measure, then change the driver** | **Barely begun, and not because of the bench.** One measurement has the intended shape end-to-end (B1.1's tooth map, which vindicated the driver's pad rule and required no change). **22 user-affecting punch items are open**; 8 are closable in the container with no hardware at all. |

⭐ **The binding constraint is not bench time.** It is that results do not land, and that the
instrument cannot currently bank one.

---

## 2. The seven coverage questions

### Q1 · How much of the plan is complete?

**DONE 15 · PARTIAL 6 · NOT-STARTED 8 · UNKNOWN 1 · SUPERSEDED 2**, read from the tree and the
measurement records. Element A (build and certify the ability to measure) is complete except A2's
certification, which is overstated (F-A8) and A0.4, which is UNKNOWN (F-A14). Element B (the
campaigns) is **a little over half**: B1.1 and B5 banked, B2/B3/B4/B6 partial, **B7 and B8 wholly
unrun**. Steps 2.4 (Tier-3a driver fixes), 2.5 (re-establish the five-suite baseline), 4 (the Tier 3
batch), 5 (seal) and 6 (certify) are **not started**.

### Q2 · The purpose of each plan item

Element A builds the ability to prove behaviour by measurement rather than by argument. Element B
spends it on the driver as it stands — **these are the *before* limb**, which is why A0.4 was
correctly ruled *not* to be a driver freeze: a capture is evidence stamped with its SHA, so measuring
a driver that later changes costs nothing. Steps 2.4–6 change the driver on that evidence and then
certify the sealed result. ⭐ **The plan's shape is sound and this audit found no reason to alter
it.** What has drifted is execution bookkeeping, not design.

### Q3 · How well are we working against that purpose?

**Mixed, and the honest split matters.** The measurement work itself is of high quality: departures
are flagged rather than smoothed (R6, R12, W4 all still open as departures), a floor is published as
a floor (W12), and rows that cannot be measured are given reasoned NOT-MEASURABLE verdicts (R7, R8)
instead of stubs. **The discipline at the point of measurement is excellent.**

⛔ **The discipline at the point of *closure* is absent.** Four independent instances (§4) show
results produced and the commissioning question never retired. This is the audit's central finding.

### Q4 · Which tasks are out of sync, and how?

**Six of eight carry at least one false or stale claim.** Worst first:

| task | defect | disposition |
|---|---|---|
| **`#138`** | ⛔ its **abort gate is falsified on the card it names** — pre-registers M1 = 10.000, zero spread; three measurements over four days read **12, three bins**. Run as written it discards a 5-hour, 5-seating session on card one. | **re-register against this rig** (F-A7) |
| `#144` | its blocker is misdiagnosed as arm-structure rework; it is a **hardware conflict** — P62 is `DEBUG_PIN_TX`, so no printing arm can hold that counter | **re-specify at 3 channels** (F-A10) |
| `#140` | item (1)'s premise is the negative of what the brief decided on 2026-08-27; its run-sheet citation is the wrong line and subject | **premise false** (F-A9) |
| `#137` | five of six harvest cells already measured in duplicate; the sixth (W13) is unreachable by any arm | **close; carry W13 as a decision** |
| `#172` | exported text is the round-71 version, superseded five ways | **needs re-derivation** |
| `#139` | two cells already measured against; its wedge arm is unauthorised | **needs re-derivation** |
| `#167`, `#169` | ✅ **in sync** | keep |

### Q5 · Which tasks are still in sync?

**Two: `#167` and `#169`.** ⭐ Both are in sync for the same identifiable reason, and it is the
2026-09-06 control (`#135`) reproducing: **they are written as determinations with their outcomes
enumerated, not as assertions of fact.** `#169` states both possible readings of the W4 fixture in
advance and calls both results; `#167` is a parked ledger with explicit re-entry conditions. **The
task form already adopted is the one that survives — this audit is its second confirmation.**

### Q6 · The punch list — what is genuinely open?

**160 items · 104 open · 50 done · 3 parked · 3 declined**, counted independently by the arbiter and
matching the survey exactly (F-A12).

⭐⭐ **THE RELEASE GATE IS 22 ITEMS** — `STATUS: OPEN | user-affecting: yes`. Each must be **fixed**
or **accepted by Stephen in writing with the reason recorded on the item** before v1.8.0 ships.
Split: **8 closable in the container · 11 need the bench · 3 need a ruling.**

⭐ **And the punch list is the best-maintained record in this project.** 11 of 11 claimed-DONE items
verified present in the tree; **zero** not-done-when-done; **zero** claimed resolutions with no code
behind them. Every other record examined today was stale. ⭐ It is also the only one that is *read
at a gate* — which is precisely the trigger §6 says the others lack.

### Q7 · What has actually been measured?

**26 registered edge rows: 19 MEASURED · 1 FLOOR-ONLY (W12) · 2 NOT-MEASURABLE-BY-CONSTRUCTION
(R7, R8) · 1 NO-DATA-BY-CONSTRUCTION (W13) · 2 EXCLUDED-BY-DESIGN (W10/W11, moved to a driver
counter) · 3 DEPARTURES still live (R6, R12, W4).** Eight `.cap` files on disk, **all consumed** —
the "captures sitting unmeasured" trap that closed `#135` for free does **not** currently apply
again. **13 pre-registrations outstanding. 7 measurements taken and not yet turned into a finding.**

⛔ **No capture exists after 2026-09-03.** Rounds 77 and 78 ran and banked nothing, because
`EXPORT_CAP` is broken (F-A11).

---

## 3. ⛔ The findings this audit generated

Seventeen, recorded with evidence in the working notes. The ones that change what we do:

| id | finding |
|---|---|
| **F-A7** | `#138`'s continuity gate is falsified on its own control card; the task aborts itself on card one |
| **F-A11** | **`EXPORT_CAP` is 0 for 2** — the instrument cannot bank a durable measurement. Not a timeout, and one failure touched no SD hardware |
| **F-A15** | `RT_framework_selftest.spin2` — written to *"prove the false-green hardening CAN fail"* — has **never run**, across 8 910 logs. Every "all tests green" claim rests on an unverified reporter. Needs **no card** |
| **F-A4** | the run sheet's **live** order commissions W12/W13, both settled; round 78 ran it and advanced neither. A cold bench would run it a third time |
| **F-A16** | three `-D` flags asserted by live documents exist in **no** source file — one of them as copy-pasteable command lines in a run brief |
| **F-A8** | the itemisation calls the instrument *"certified"*; its own record says **six of nine gates never ran**, including **G3 (mirror ≡ direct), closed by argument** |
| **F-A2 / F-A5** | two gates render verdicts their inputs cannot support — one of which **found real drift and exited 0**, fooling this audit's own sweep |
| **F-A1** | the findings document and the handoff key both say the driver was unchanged all session; `66bfde5` changed it (+132 lines) at 03:11 |
| **F-A13** | `#133` and `#134` closed correctly on their primary halves and named secondary limbs **no open task carries** |
| **F-A14** | **UNKNOWN** — whether the A0 eradication broke the driver is not established either way |

---

## 4. ⭐⭐⭐ THE STRUCTURAL FINDING — and it is not the one from 2026-09-06

Four instances, found by four different routes, are one mechanism:

| a result was produced | the question that commissioned it was never retired |
|---|---|
| round 78 ran crossing 27, advanced nothing | the block is still the file's **live order** |
| the campaign answered the bit-centring brief's central row | the brief is untouched since **2026-08-27** |
| B5 banked `t_entry`/`t_exit` and hp=6 | appears in **no research document** |
| `#133`/`#134` answered their primary halves | each named a limb **no task carries** |

⛔ The 2026-09-06 diagnosis was that **task text goes stale**. True, and the outcome-table reform
already adopted fixes it.

⭐⭐ **This is the other half: we have a mechanism for TAKING readings and none for RETIRING the
question that commissioned them.** Same root as §6 — *the rule exists, the trigger does not* — but a
different repair, and **only one of the two is currently designed.**

⭐ **And the second one is why the first keeps firing.** A task goes stale *because* the answer that
falsified it landed where the task's reader never looks. `#137`'s W12 claim, `#138`'s abort gate,
`#140`'s item (1) — all three were falsified by documents that already knew.
**Closing the result loop would have prevented four of the five 2026-09-06 failures at source.**

---

## 5. ⛔ The refutation ledger

Carried forward **verbatim** in the audit working notes (survey A2 §9, eleven subsections) before
anything is rewritten. It covers `#172`'s elimination list, the `MOUNT-BLOCKER-COG-DEPENDENCE.md`
additions the task text never carried, `#167`'s whole parked ledger including **two corrections to
the record and one explicitly failed explanation not to be retried**, and `#144`'s observer rules.
⛔ **Nothing in the new plan may be written until this is transcribed into it.** This project has been
bitten twice by re-adopting `H-CodeLayout`.

⭐ **This audit adds three refutations of its own:** the P62 standing gate is impossible on this
board, not merely blocked (F-A10); M1 = 10.000 is a property of the **archived rig topology**, not of
the card (F-A7); and `check_plan_progress`'s "OFF PLAN" measures trailer discipline, not plan
advancement (F-A2).

---

## 6. How we move forward — the shape

⛔ **The goals do not change**, and this audit found no reason to change them.

**The ordering principle, from what was measured:** *nothing goes to the bench until the instrument
can bank what the bench produces, and nothing is commissioned that a document already answers.*

1. **Repair the seam, container-side, before anything else.** `EXPORT_CAP` (F-A11) — no campaign can
   produce a durable result until it works. Its two failures already exclude the card, the bus and
   throughput.
2. **Retire the stale commissions**, so the bench cannot be sent at spent work: mark crossing 27
   spent (F-A4), re-register `#138`'s continuity control against this rig (F-A7), re-specify `#144`
   at three channels (F-A10), close `#137`, delete the three phantom `-D` flags from live documents
   (F-A16).
3. **Land the results we already hold**: B5's decomposition into a research document, the
   bit-centring brief's answered row, `#133`/`#134`'s secondary limbs re-tasked.
4. **The 8 container-closable user-affecting punch items** — real release-gate progress with no
   hardware.
5. **Then the bench returns, and its first run is `RT_framework_selftest`** (F-A15) — one download,
   no card, and it certifies the reporter every later pass/fail depends on.

⭐ **Every task in the new plan carries an outcome table whose first row is *"the premise is already
false / the work is already done"*,** and the plan adds the missing half: **a result is not banked
until the document that commissioned it records that it was answered.**

⛔ **Two items are Stephen's and are not decided here:** the 22-item release gate (fix or accept, in
writing, per item), and punch item **(x)**, whose test deliberately wedges a card — the bench
declined to propose it and the container declined to commission it.
