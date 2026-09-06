# A1 — Plan completion, purpose, and progress against purpose

**Agent A1. Read-only. HEAD `d5c0a43`. Audit questions 1, 2, 3.**
Governing docs in precedence order: the tree → `FOUR-WIRE-BUS-DECODER-SPRINT-PLAN.md` →
`V1.8.0-RELEASE-ITEMISATION.md` → `ROUND-16-RUN-SHEET.md` → task roster (evidence only).

---

## 0. Headline

**The plan is roughly two-thirds executed and the roster UNDERSTATES it in one direction and
OVERSTATES it in another, at the same time.**

- **Overstated:** three sprint tasks are closed while their own closing text names an unfinished
  limb, and no successor task exists for any of them (`#133` B2 sweep, `#134` B3 attribution,
  `#126` A0.4 — which has no completion timestamp and no run record anywhere in the tree).
- **Understated:** 23 of the 26 pre-registered edge rows are already answered by captures on
  disk (`tools/check_measurement_coverage.sh`), and the three that are not **cannot** be answered
  by any run of the present instrument.
- ⭐ **Rule 4 fired a sixth time, and this time in a GOVERNING document, not a task.** The run
  sheet's single live entry point — `ROUND-16-RUN-SHEET.md:7395` "*** THIS IS THE ORDER ***" —
  commissions W12 and W13, both of which `SD-EDGE-MEASUREMENT-RECORD.md:61-99` records as
  already settled two days earlier. Round 78 ran it and advanced neither. The block is **still
  unmarked** as spent (`git log -1 -- DOCs/Plans/ROUND-16-RUN-SHEET.md` = `b7e199d`, the crossing
  that wrote it). A cold bench session starting now would repeat round 78.

---

## 1. Q2 — the plan's purpose, restated

The sprint plan is one instrument-building programme with a release attached. Its shape is
Element A (build and certify the ability to measure), Element B (take the measurements),
then a Tier 3 batch of driver changes that ship under the same version number
(`FOUR-WIRE-BUS-DECODER-SPRINT-PLAN.md:1653` — "Tier 3 is INSIDE v1.8.0"). Mapped to
Stephen's three standing goals: Element A serves **goal 2**, Element B serves **goal 1** by
producing the understanding and **goal 3** by producing the change list, and the release
order (§11.3, restated at `V1.8.0-RELEASE-ITEMISATION.md:340`) is goal 3's execution.

---

## 2. Q1 — every plan item, one row each

Status vocabulary: DONE / PARTIAL / NOT-STARTED / UNKNOWN / SUPERSEDED.
"Goal" = which of the three standing goals the item serves.

### 2.1 Element A — Phase A0, reorganize and certify the driver (§2.1)

| item | purpose (my words) | goal | status | evidence |
|---|---|---|---|---|
| **A0.0** | Delete the false "MISO floats high with no card" claims from source | 1 | **DONE** | plan `:290` marks it done at `ec92ebc`; §10 `:1631` "already done, not tasked" |
| **A0.1** passes 1–4 | Build a *script*, not a list, that finds instrumentation which leaks into production; then dispose of every item found | 2 | **DONE (mechanism) / PARTIAL (dispositions)** | `tools/check_instrumentation.sh` exists and runs. Checks 1, 2, 3, 5 report **None**; check 4 size-delta **passes** (core 32_908 B vs ALL 40_368 B; DEBUG vs DEBUG+INSTRUMENT delta 636 B). ⛔ **Check 2b reports 14 findings** — variables written unconditionally in every build, readable only under a gate (`cmd12_capture_len`, `last_cmd12_busy`, `last_cmd13_*`, `last_cmd18_*`, `last_cmd23_*`, `last_cmd25_*`, `ocr_value`). The script's own footer says every finding needs a disposition line; I found no repair-plan section covering the 2b class |
| **A0.1(a)** `«#118»` | Rename 4 load-bearing variables before the gating task can reach them | 2 | **DONE** | task closed; check 5 "*every `diag_`-named variable is genuinely diagnostic-only*" |
| **A0.1 p4** `«#119»` | Mint `SD_INCLUDE_INSTRUMENT`, separating *observe* from *re-tune* | 2 | **DONE** | `src/micro_sd_fat32_fs.spin2:215` `SD_FEAT_INSTRUMENT`; itemisation §5 ✅-verified implication rules |
| **A0.1 p4** `«#120»` | Move destructive card ops off the shippable DEBUG gate | 2 | **DONE** | itemisation §5 "Moved, not gated: `debugEraseBlock()`, `debugZeroRootSector()` DEBUG→TEST_HOOKS", marked ✅ re-measured |
| **A0.2** `«#121»`/`#168` | Get diagnostic writes *out of* the measured window, not merely gated | 2, 6 | **PARTIAL** | Gating limb DONE — check 1 "every diagnostic-only write is behind a gate (167 discriminated)". Relocation limb: `diag_before_b0..b3` still declared `:1521-1524` and consumed `:5431` — the plan itself at `:224` says these "genuinely must precede the burst", so that part is by design. ⛔ **The 14 inverse half-gated writes of check 2b are the residue**: they execute in production builds. Whether any sits on a timed path is **UNKNOWN** from this survey |
| **A0.3 / A0.3.1** `«#122»` | Remove experiment forks from the production shape; reshape EXPERIMENT 3 behind TEST_HOOKS | 1, 2 | **DONE** | check 3 "*None — no production branch selects behaviour on a characterization flag*". `keep_cs_on_busy_timeout` confirmed removed (run sheet `:7455`) |
| **A0.4** `«#126»` | Prove the A0 reorganization broke nothing, on one card, both arms, before measuring | 2 | ⛔ **UNKNOWN — and the roster says DONE** | Task `#126` is marked `[x]` with **no `Completed:` timestamp**, unlike every other closed task. `grep -n 'A0.4\|#126' DOCs/Research/BENCH-CERTIFICATION-RECORD.md DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md` → **zero hits**. `V1.8.0-RELEASE-ITEMISATION.md:172` "⛔ **We do not currently know whether the suite is green**". **What would settle it:** a `run_regression`/benchmark log at or after `ca8e1c4` on `$0000_0F14` with `debugGetWriteRefusedCount()` = 0 |
| **`«#117»` entry baseline** | Capture the irrecoverable "before" limb A0.4 compares against | 2 | **DONE** | task actual 29m, completed 2026-08-26 22:39, at `dabec55` |

### 2.2 Element A — Phase A1, certify the harness (§2.2)

| item | purpose | goal | status | evidence |
|---|---|---|---|---|
| **A1.1** `«#127»` | Prove each of four mirror wires lands where we think, with a hardware negative control that can say "missing" | 2 | **DONE** | `BENCH-CERTIFICATION-RECORD.md` §2 records the P62 observer certified (observer 1_009 exact vs control 601 exact); record created at `cb7aabc` |
| **A1.2** `«#128»` | Confirm the four stubs are non-affecting *under traffic*, harvesting continuous measures not greens | 2 | **DONE** | task completed 2026-08-28 04:50; itemisation §7.1 "A1 ✅ certified on silicon" |

### 2.3 Element A — Phase A2, build and certify the instrument (§2.3)

| item | purpose | goal | status | evidence |
|---|---|---|---|---|
| **A2.1** `«#123»` | Rework `SD_bus_capture.spin2` to the four-mirror map | 2 | **DONE** | file present, 2_500+ lines, arm structure live and exercised through round 78 |
| **A2.2** first light (G1, G2, G9) | Prove the instrument reproduces a known answer with the card in | 2 | **PARTIAL** | G1 **PASS on read / NOT-TESTED on write** (`BENCH-CERTIFICATION-RECORD.md:22`, captures `260901-022958` / `260901-023359`). **G2 and G9 never run** (`:23`, `:31`) |
| **A2.3** 16-pin mirror ≡ direct (G3) | Prove the mirror is the signal, not a story about it | 2 | ⛔ **NOT-STARTED as a capture-time gate** | `BENCH-CERTIFICATION-RECORD.md:24` "G3 not run. Its completeness half is task #144". Plan §11.1 `:1494` calls G3 "CLOSED in two halves" — **by argument and by a smart-pin counter, not by the 16-pin capture the plan specified** |
| **A2.4** read depth (G6) | Whole read transaction, R1–R15 located seam by seam | 2, 1 | **DONE** | G6 PASS four-for-four (`:27`); the R-row inventory is populated (`SD-EDGE-MEASUREMENT-RECORD.md:107-123`) |
| **A2.5** write depth (G7) | Whole write transaction, W1–W13, position-stamped | 2, 1 | **PARTIAL** | write captures exist and W1–W12 are populated (`:125-138`); ⛔ **G7 (mid-chain `SETXFRQ`) never run**, and §15.11 flags it as the gate most likely to fail (`BENCH-CERTIFICATION-RECORD.md:29`) |
| **A2.6** `«#131»` decoder shakeout (G5) | Decoder reproduces bytes known by construction, and can fail | 2 | **DONE** | G5 PASS four-for-four; shakeout 19/0 against content known by construction (`BENCH-CERTIFICATION-RECORD.md` §3) |
| **§7.1/§7.2** `«#141»` | The instrument is a user-facing deliverable, so it ships with a guide | 2 | **DONE** | `DOCs/Research/SD-BUS-INSTRUMENT-GUIDE.md`, 745 lines |

⛔ **The itemisation's "A2 ✅ built and certified" (`V1.8.0-RELEASE-ITEMISATION.md:333`) is
not supportable against the tree.** Six of nine gates never ran, and the one that passes on the
read arm certifies agreement with a constant the same record says is **wrong by cross-check**
(`BENCH-CERTIFICATION-RECORD.md:37` — two independent mechanisms read `4_576`, same 160 deficit;
"that repair is open"). The honest phrase is **built, partly certified, with the certification's
own reference constant under repair.**

### 2.4 Element B — the campaigns (§3)

| item | purpose | goal | status | evidence |
|---|---|---|---|---|
| **B1 / B1.1** `«#132»` | The write launch, and whether the shipped `tx_align_delay` sits on a losing phase | 1, 3 | **DONE, and it produced a driver-relevant answer** | Crossing 25 (`ROUND-16-RUN-SHEET.md:7358`): at hp=5 the shipped pad 4 is **ON A TOOTH**; `-D RULE_ON` maps 4→6 and all 29 pads pass. Band indexed by `hp`, not by rate. Commit `8746eb7` |
| **B2** `«#133»` | Read launch index, exit skew, and the price of the diagnostics inside the seams | 1 | ⛔ **PARTIAL, closed anyway** | Four named rows answered from a capture already on disk (`R6=1_051` DEPARTURE, `R12=1_092` DEPARTURE, `R11=1` as registered, `R13=0` as registered). ⛔ Its own closing text: "*WHAT ACTUALLY REMAINS … the `align_delay` SWEEP across the shipped [-8,+16] clamp*" and "*`SD_bus_capture` HAS NO ALIGN-SWEEP ARM — that is a container source change*". **No open task carries it** |
| **B3** `«#134»` | Turn a rate into an **attribution** — which `t_gap` bytes are our polling and which are the card | 1, 3 | ⛔ **PARTIAL, closed anyway** | `R4 = 18.375`, as registered, confirms the 5.5 % efficiency headline at 350 MHz. ⛔ Its own text: "*WHAT REMAINS IS THE ATTRIBUTION, WHICH IS THE HARD HALF AND THE REASON THIS TASK EXISTS … without it a rate is still just a rate*". **No open task carries it** |
| **B4** `«#135»` | The four phase cells, three of which had never been measured | 1 | **DONE** | Closed 2026-09-06 **by reading two captures taken 2026-09-01** — zero bench time (drift findings §2.1). W4 determined a drive/timing question, not a level question (`SD-EDGE-MEASUREMENT-RECORD.md:326`, commit `4071d1c`) |
| **B5** `«#136»` | Separate what is ours (sysclk-constant) from what is the interface (ns-constant) | 1, 3 | **DONE, and it is the strongest goal-1 result in the set** | Crossing 26 (`:7378`): both axes drawn, f_spi axis drawn for the first time on this project. `R1` sysclk-constant → **ours, fixable**. `t_entry = 1_056 + hp`, `t_exit = 1_134 + 4·hp`, ±2 over a 100× hp range. `t_entry`'s hp term traced to `effectiveAlignDelay()` at `src/micro_sd_fat32_fs.spin2:14034`; **`t_exit`'s 4·hp has no term in source — a new finding** |
| **B6** `«#137»` | CS framing, the trailing clocks, and the first direct look at the wedge | 1, 3 | ⛔ **SPLIT: one half SUPERSEDED, one half INSTRUMENT-LESS** | W12 **already verified 2026-09-04 at "at least 504, a floor"** (`SD-EDGE-MEASUREMENT-RECORD.md:138`), a **stronger** bound than round 78's 8. W13 **unreachable by the arm that was commissioned**, predicted host-side two days earlier and confirmed by the run (`:61-99`, commit `d302a58`). The reselect/`-3` half has **no vehicle at all** (`ROUND-16-RUN-SHEET.md:7452`) and the fork that could produce it was deliberately removed. Remaining real content: R1, R14, R15, W1 — **all four already read** (`:111,122,123,129`) |
| **B7 / B7.1** `«#138»` | Card characterization across the agreed set; decide whether EXPERIMENT 3 is promoted or deleted | 1, 3 | **NOT-STARTED** | no bench run; no card-characterization record for the five-card set at this driver |
| **B8 / B8.1 / B8.2** `«#139»` | Characterize detection, prove the CD/DAT3 mechanism, prove the R1=`$00` defect rather than arguing it | 1 | **NOT-STARTED — and B8.2's premise is partly consumed** | ⛔ The R1=`$00` fix **already landed** in `6ec5949` and is certified against a *forged* R1 from `setTestForceR1`, not against a card. `V1.8.0-RELEASE-ITEMISATION.md:415` names this a **substitution, not an equivalent**, and it is the correct reading |
| **B8.3** | ⭐ The deliverable is a **written detection repair plan**, not readings | 3 | **NOT-STARTED** | no such document in `DOCs/`; `#140` still lists it as owed |

### 2.5 Cross-cutting sections

| item | purpose | goal | status | evidence |
|---|---|---|---|---|
| **§7 pass 1** `«#125»` | Docs coupled to the CODE, updated before the bench runs | — | **DONE** | task closed; `check_doc_*` gates exist and the crossing commits report them clean |
| **§7 pass 2** `«#140»` | Docs that record RESULTS | — | **PARTIAL, 2 of 4** | ✅ `BENCH-CERTIFICATION-RECORD.md` authored (`cb7aabc`); ✅ `FOUR-MIRROR-CAPTURE-DESIGN.md` §15.11 gate table filled. ⛔ Remaining: `BIT-CENTERING-RUN-BRIEF.md` §9 re-registrations (incl. R10 and now W4), and `RESEARCH-HEADS.md` — whose header still reads **"Last updated: 2026-08-19"** (`DOCs/Plans/RESEARCH-HEADS.md:12`) with three patch notes stapled above it |
| **§8** `«#124»` | Style conformance across every `.spin2`, before the certified tree is frozen | — | **DONE (gate exists and is run)** | `tools/check_style.sh --strict` present and reported 0 in every recent crossing commit's gate line |
| **§9 exit gate** | Gate `plan-to-tasks` on §0 being empty | — | **DONE / SUPERSEDED** | §0 empty since 2026-08-26; itemisation §7.5 correctly notes this is an *entry* gate, not the closeout |
| **§11.3 step 2.4** (Tier-3a) | Three fixes that must be in the driver before it is exercised again | 3 | **NOT-STARTED** | `V1.8.0-RELEASE-ITEMISATION.md:343`; no `freeSpaceExact()` in the driver |
| **§11.3 step 2.5** (baseline) | Re-establish a readable before-limb on five suites | 3 | **NOT-STARTED** | last full sweep `tools/logs/sweep_260903-194632.txt` is **`--compile-only`**, 29/29 compile, "Card: untouched" |
| **§11.3 steps 4–7** | The Tier 3 batch, seal, parade, re-measure | 3 | **NOT-STARTED** | no `v1.8.0` tag; 22 open user-affecting punch items (`check_punch_list.sh`) |

---

## 3. Q3 — how well are we working against the purpose

### Goal 1 — understand the driver: **strong, and better than the roster shows.**

This is where the evidence is best. `tools/check_measurement_coverage.sh` reports **23 of 26**
pre-registered rows answered by captures already on disk, with three departures (R6, R10, R12)
that "want reading, not re-running", and three rows (R7, R8, W13) that **no run of this
instrument can produce** — R7 needs an analogue modality, R8 needs a marker channel that is not
in the chanmap, W13 needs a window this arm cannot open. That last set is the most useful thing
in the whole coverage picture, because it converts three apparently-pending bench runs into
either an instrument change or a decision.

Two results are genuinely load-bearing understanding rather than activity: **B5's
decomposition** (`t_entry = 1_056 + hp`, `t_exit = 1_134 + 4·hp`) which splits our cost from the
interface's and left one unexplained term that has no source-side account; and **B1.1's tooth
map**, which found the shipped pad on a losing residue at hp=5 and showed the derived rule moves
it to the measured centre.

⚠ Against that: `#133` and `#134` are closed with their attribution halves undone, and B3's
attribution is *precisely* the step that turns "we measured a rate" into "we understand the
driver". Closing it leaves goal 1 looking more complete than it is.

### Goal 2 — build the instrument: **built, partially certified, and the certification is the weak point.**

The instrument exists, exports, decodes, and reproduces itself: G5 and G6 pass four-for-four and
§4 of the certification record certifies reproducibility. But **six of nine gates have never
run**, G1's reference constant is known wrong, and the two gates the design flagged as most
likely to fail (G7) and most structurally important (G3, mirror ≡ direct) are exactly the two
that were closed by argument or not attempted. A discipline that measures both limbs everywhere
else has, here, accepted an argument in place of the negative limb.

⭐ The instrument's **process** discipline is working better than its gate coverage: the record
names its own not-certified list (`§5`), and `check_measurement_coverage.sh` and
`check_punch_list.sh` render verdicts rather than counts. One of those instruments is itself
mis-calibrated — `check_plan_progress.sh` reports **"OFF PLAN for 15 crossings"** while crossings
25 and 26 closed `#132` and `#136`. `git log -1 --format=%B 38d0f84` confirms no `Plan-Item:`
trailer even though the run sheet block carried a `PLAN ITEM:` line. So the gate measures
**trailer discipline**, not plan advancement, and its verdict is false as stated. That is the
project's own "a discovery failure must never render as a zero" rule biting its own detector.

### Goal 3 — measure, then tune and change the driver for release: **barely begun, and it is the honest bottom line.**

Not one Tier 3 change has landed as a *result* of the campaign. Two step-4 items were pulled
forward into step 2 (`6ec5949`), one of them certified by a forged R1 rather than by the B8.2
measurement that was scoped to prove it. Steps 2.4, 2.5, 4, 5, 6, 7 are all not started, there
is no `v1.8.0` tag, and 22 user-affecting punch items are open against a cap of 10 — of which
**10 are closable in the container right now** with no bench.

The one place goal 3 has real traction is B1.1: a shipped default was shown to sit on a losing
phase and the derived rule was shown to correct it — measured, both limbs, no driver change
needed. That is the shape the whole of goal 3 is supposed to have, and it is the only instance.

---

## 4. Gaps and spurs

### Plan items with NO open task (gaps)

| plan item | why it is uncovered |
|---|---|
| **B2's `align_delay` sweep** | `#133` closed; the arm does not exist in `SD_bus_capture.spin2` and the container source change was never tasked |
| **B3's `t_gap` attribution** | `#134` closed; explicitly named as "the hard half and the reason this task exists" |
| **A0.4 driver certification** | `#126` marked done, no timestamp, no run record. Either it ran and was not recorded, or it did not run |
| **G2, G3, G4, G7, G8, G9 as capture-time gates** | only G3's completeness half is covered (by `#144`, which is itself architecturally blocked) |
| **`G1_EXPECTED_RISES` repair** | named as open in `BENCH-CERTIFICATION-RECORD.md:37`; no task |
| **A0.1 check-2b dispositions** (14 inverse half-gated variables) | the audit script reports them; no repair-plan section covers the class |
| **§11.3 steps 2.4, 2.5, 4, 5, 6, 7** | the entire back half of the release order is untasked by design ("tasked once the measurements say what the fixes are", `:1657`) — correct as policy, but it means the roster cannot show how much is left |
| **B6's reselect/`-3` half** | no vehicle exists and none is being built |

### Open tasks serving NO plan item (spurs)

| task | verdict |
|---|---|
| **`#144`** (observer counters as a standing gate) | ⚠ **serves the plan's G3 completeness half**, so not a spur — but it is tagged `["error"]`, not `["fourwire"]`, and it is the only cover for a §2.3 gate |
| **`#167`** (board instability) | not a plan item; correctly parked, with a stated re-entry condition. Its practical output (power-cycle before every run) is a **campaign enabler**, so it earns its place |
| **`#169`** (W4 discriminator fixture) | ⭐ **not in the plan** — raised by the `#147` measurement run. It is a legitimate instrument change that a plan item (B4/W4) needs, and it is the correct shape: pre-registered before building, both outcomes defined |
| **`#172`** (mount blocker) | not a plan item; blocks step 2.5's filesystem suites. ⛔ Its own text's headline claim ("BLOCKS EVERY FILESYSTEM SUITE") was falsified 2026-09-06 |

### ⭐ Rule-4 sweep: items whose premise is false or whose work is done

1. **`#137` / B6** — W12 verified, at a better bound, before the run that chased it. W13 unreachable. R1/R14/R15/W1 already read. **The task as written has almost nothing left in it.**
2. **`ROUND-16-RUN-SHEET.md:7395`, the LIVE order** — commissions two settled rows and is not marked spent. **Highest-priority correction in this report.**
3. **`BENCH-CERTIFICATION-RECORD.md:143`** — "`[[CAP-H]]` records no compiled feature set" is **stale**: `67a7dcb` added `features=` and `66bfde5` added `compiledFeatures()` (`src/micro_sd_fat32_fs.spin2:1767`).
4. **`RESEARCH-HEADS.md:12`** — "Last updated 2026-08-19" against three 2026-08/09 patch notes above it.
5. **`V1.8.0-RELEASE-ITEMISATION.md:333`** — "A2 ✅ built and certified" contradicted by its own supporting record.
6. **`check_plan_progress.sh`** — verdict false as stated (see §3, goal 2).

---

## 5. Counts

| category | n | items |
|---|---|---|
| **DONE** | 15 | A0.0, A0.1(a), A0.1p4 ×2, A0.3, `#117`, A1.1, A1.2, A2.1, A2.4, A2.6, `#141`, B1/B1.1, B4, B5, §7-pass-1, §8, §9 (counted as the 15 distinct plan rows above) |
| **PARTIAL** | 6 | A0.1 (dispositions), A0.2, A2.2, A2.5, B2, B3, §7-pass-2 |
| **NOT-STARTED** | 8 | A2.3/G3, B7/B7.1, B8/B8.1/B8.2, B8.3, step 2.4, step 2.5, steps 4–7, the six uncertified gates |
| **UNKNOWN** | 1 | A0.4 (`#126`) |
| **SUPERSEDED / moot** | 2 | B6's W12+W13 half; B8.2's premise partly consumed by `6ec5949` |
| **stale claims found in governing docs** | 6 | listed in §4 above |
