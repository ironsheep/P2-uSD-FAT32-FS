# The 17-failure board, enumerated — 2026-08-30

**Container (authoring) agent, session 105.** Written under
`.claude/skills/defect-fixing/project-overlay.md` **Rule 1 — enumerate before attacking:
all symptoms, then all causes, then fixes.**

⛔ **NO MECHANISM IS ADOPTED IN THIS DOCUMENT.** It is a map. Where a candidate is named it
carries what it explains, what it cannot explain, and the run that would discriminate it.

⛔ **`H-CodeLayout` is not re-adopted here** — *"hub address shifts affect cog timing"*, disproven
2026-05-24 (`COUNTERFEIT-ASDFG-SDSC-INVESTIGATION.md:1024`, reasoning at `:884-885`, verified by
hand this session). Neither is the 2026-08-11 buffer-address variant, withdrawn 2026-08-13.

---

## Part 1 — ALL SYMPTOMS

### 1.1 The sweep (STEP 2, `tools/logs/sweep_260829-173641.txt`, driver `8163827`)

**267 pass / 9 fail · 1959 s · 17 failed suites · closing audit `REPAIRS NEEDED` (4).**

**13 of the 17 scored `0 pass, 0 fail`** — they never reported at all:
mount(1), speed(5), read_write(13), write_integrity(14), seek(17), volume(18), subdir_ops(19),
directory(20), multicog(23), timestamp(25), stress(26), async(27), defrag(28).

**4 reported non-zero:** multiblock(3) 6/1 · error_injection(9) 32/4 · crc_validation(10) 27/2 ·
cogcwd(24) 3/2 (retried).

*(Parenthesised numbers are sweep position, from `tools/run_regression.sh:592-652`.)*

### 1.2 The isolation pass — each suite alone, format → run → audit, fixing nothing

| standalone verdict | suites |
|---|---|
| ✅ **control** | `crc_validation` 29/0 — root cause known and fixed (`c8d740f`) |
| ⛔ **FAIL alone** (8) | error_injection, cogcwd, write_integrity, volume, directory, multicog, timestamp, stress |
| ⚠ **PASS alone** (8) | mount, read_write, multiblock, speed, seek, subdir_ops, async, defrag |

### 1.3 The four signature classes

| class | shape | instances |
|---|---|---|
| **A-decimal** | runaway numeric emission, never stops, fixed cut-off | error_injection:188 #27 · volume:81 #11 · mount (in sweep) |
| **A-binary** | raw control bytes to the debug port | multicog:79 #8 — 1450 chars, 1387 control bytes |
| **B** | clean silent stop, last line complete and ordinary | cogcwd:54 #4 · write_integrity:69 #11 · timestamp:43 #4 |
| **C** | frozen **mid-print** — `-> ` emitted, verdict word never | directory:36 #1 · stress:56 #2 (both verified `-> $` with `cat -e`) |

### 1.4 Card damage after a standalone failure

**Damages (6):** error_injection (3 lost clusters) · cogcwd (3 lost + FSInfo) · volume (1 repair) ·
directory (FSInfo) · multicog (1 repair) · timestamp (FSInfo).
**Leaves clean (2):** write_integrity · stress.

### 1.5 Loose observations not yet attached to anything

- **O9** `multicog:78` — `Cog0  INIT $FFF0_1BB6 $0000_0000 load`, a **cog 0 re-INIT at an
  implausible address**, immediately before the A-binary garbage. Undiagnosed.
- **O8** `[SYSTEM] Download completed` appears **mid-stream** in 3 of 8 transcripts
  (error_injection:23, cogcwd:55, write_integrity:57) — *after* tests had already printed.
- `stress` test #1 renders `-> FAIL` from **zero executed sub-checks** — a verdict from an empty
  count. The *check that cannot fail* family.
- `$F40C5004` (stack probe) and `$FFF0_1BB6` (multicog) are both **outside the 512 KB hub range**.

---

## Part 2 — WHAT IS SETTLED, AND MUST NOT BE RE-DERIVED

1. ✅ **The CRC sprint is exonerated for the known hangs.** `455ed87` (pre-sprint) and HEAD behave
   **identically** on directory / dirhandle / multicog. STEP 3, both limbs.
2. ✅ **`8163827` is exonerated in substance.** A driver with *no new logic at all* — 40 bytes of
   never-called code — fails the same way (run C).
3. ✅ **Stack overflow is EXCLUDED** for `crc_validation` on a launched cog: peak **76 longs of
   1024**, `guard=1` at every sample. 13× headroom. *(2026-08-30 hand-back.)*
   ⚠ Scope: one suite, one launched cog. **Not** excluded for cog 0 or for any other suite.
4. ✅ **The 2026-08-12 phase fix is intact and strengthened at HEAD** — all four bulk-transfer sites
   keep the hoist; `effectiveTxAlignDelay()` (`:11733`) adds an hp-aware cliff rule. **No
   unprotected hub-op-in-window site exists in the driver.** *(Surveyed and citations verified this
   session.)*
5. ⛔ **The 2026-08-12 *mechanism* claim was WITHDRAWN 2026-08-13**, while its *fix* stands. The
   source itself forbids re-narrowing it (`micro_sd_fat32_fs.spin2:10118-10125`) and states
   **"WHAT SELECTS THE FAILING PHASE IS NOT IDENTIFIED"** (`:10139-10141`). The "seven layout
   perturbations" proof **was never performed** — `LAYOUT-SENSITIVITY-ROOTCAUSE-ANALYSIS.md:308-317`
   records that it has no transcript and no vehicle, yet was cited in three documents as though it
   had been.
6. ✅ **The layout ladder** — one code state, three layouts, three stop points, two signature
   classes:

   | build | image | code moved | DAT moved | result | stopped | class |
   |---|---|---|---|---|---|---|
   | `25db225` | 62085 | — | — | ✅ 36/0 | — | — |
   | `25db225` + 36 DAT | 62121 | no | yes | ✅ 36/0 | — | — |
   | `25db225` + 2 dead methods | 62125 | **yes** | yes | ⛔ FAIL | #20 | B |
   | `8163827` (HEAD) | 62121 | yes | no | ⛔ fail | #27 | A |
   | `8163827` + 36 DAT | 62157 | yes | yes | ⛔ fail | #15 | B |

---

## Part 3 — NEW THIS SESSION: three findings the board did not have

### ⭐ 3.1 The sweep and a standalone run build the **same binary**

`run_regression.sh:1234` invokes `./run_test.sh "$FILE" -t "$TIMEOUT" $EXTERNAL_FLAG $STACK_FLAG`.
With neither `--external` nor `--stack-report`, that is **byte-identical** to a standalone
invocation; only `-t` differs.

⛔ **So "passes alone, fails in the sweep" is NOT a build or layout difference.** That hypothesis is
dead, and it was the most economical one available.

### ⭐⭐ 3.2 Card-state carryover cannot explain three of the eight sweep-only failures

The sweep formats **once**, before suite 1, and thereafter only around `fatchain`/`format`
(`run_regression.sh:290-307`) — so damage *does* accumulate across a sweep. But the first
card-damaging suite is **error_injection at position 9**, and three of the eight sweep-only
failures run before it:

| suite | position | before the first damaging suite? |
|---|---|---|
| **mount** | **1** | ⛔ **yes — on the freshly-formatted baseline** |
| **multiblock** | **3** | ⛔ **yes** |
| **speed** | **5** | ⛔ **yes** |
| read_write | 13 | no — carryover remains possible |
| seek | 17 | no |
| subdir_ops | 19 | no |
| async | 27 | no |
| defrag | 28 | no |

⛔ **Carryover is excluded for mount, multiblock and speed.** It survives as a candidate for the
other five, and should be tested for them rather than assumed for all eight.

### ⭐⭐ 3.3 The runaway class appears on a **clean card, at suite 1, with the value correct**

`mount` is sweep position 1, on the freshly-formatted baseline. Its test #14 **passed**
(`freeSpace(): 122_134_336`) and *then* the `Card Info:` block ran away. Standalone, `mount` printed
the same value correctly; in the sweep `freeSpace()` **returned the identical correct value**.

Two consequences, both negatives, both useful:

- ⛔ **Accumulated card damage is not a precondition for the runaway** — it happens before any suite
  has damaged anything.
- ⛔ **The runaway is an EMISSION defect, not data corruption.** The value was right; only its
  printing was wrong. So any candidate that corrupts *data* (phase shift, bad read, stack) does not
  explain class A.

---

## Part 4 — ⭐⭐⭐ THE PRECONDITION THAT GATES EVERY CANDIDATE

> **Determinism is UNMEASURED across the entire board. Every cell is n = 1.**

The isolation pass ran each suite **once**. The layout ladder ran each build **once**. Nothing on
this board carries a repeat count.

That matters because `dual-agent-handoff` §4.1 names it directly — *the single most useful thing a
hand-back can carry is whether the failure is deterministic or intermittent, and those route to
different diagnoses.*

**Three independent observations already say the failure set MIGRATES between runs:**

1. **2026-08-06 vs 2026-08-07** — `cogcwd` failed while `speed`/`crc_diag`/`subdir_ops` passed;
   the next sweep gave the reverse. *(Recorded in `LAYOUT-SENSITIVITY-ROOTCAUSE-ANALYSIS.md:300-307`
   as evidence for a marginal phase.)*
2. **Run 4 vs STEP 2, 2026-08-29** — 1006/6 with 7 failed suites, damage confined to positions
   18-25; then 267/9 with 17 failed suites **starting at position 1**. ⭐ **Only `volume` is common
   to both timeout sets.** `dirhandle` and `cogcwd` hung in run 4 and did **not** hang in STEP 2.
3. **The project's own preferred explanation of 2026-08-12** is a **marginal phase one step from a
   cliff**, which predicts exactly this migration without requiring any address-dependent latency.

⛔ **Consequence for the ladder, stated plainly because it is uncomfortable:** if the failure is
intermittent at a meaningful rate, then "40 bytes of dead code breaks a passing driver" rests on one
run of each build, and three pass/two fail across five single runs is not a proof of positional
sensitivity. **The ladder is the most load-bearing artifact on the board and it has no repeat
count.**

⛔ **Consequence for the isolation table:** "8 pass alone / 8 fail alone" may be "8 passed on their
one try / 8 failed on their one try." The 8/8 split is *suspiciously clean*, and a clean result is
the tell.

**Nothing else on this board can be read correctly until this is measured.**

---

## Part 5 — CANDIDATE CAUSES

Each carries what it explains, what it **cannot** explain, and its discriminator.

### CC-0 — Marginal / intermittent behaviour (no single deterministic cause)
- **Explains:** set migration ×3 · the clean 8/8 split · differing stop points · why 13 suites score
  0/0 in one sweep and pass alone.
- **Cannot explain:** by itself, nothing about *what* is marginal.
- **Discriminator:** ⭐ **repeat one build N times.** Below, and it is first.

### CC-1 — SPI phase pad sitting near a cliff
- **Explains:** card damage on 6 of 8 · silent corruption that CRC cannot catch (the readback check
  is tautological for a shifted write) · sensitivity to small systematic offsets.
- ⛔ **Cannot explain:** class A. Part 3.3 shows the value is correct and only the emission is wrong.
- **Status computed this session at the shipping operating point (350 MHz / 25 MHz → hp = 7):**
  - **Write pad:** cliff residue `-6 mod 7 = 1`; `TX_PAD_DEFAULT = 4`; circular distance **3** —
    *maximal*. ✅ Not on the cliff.
  - **Read pad:** `hp + ALIGN_OFFSET_DEFAULT = 12`. ⛔ **There is no cliff model on the read side at
    all** — `effectiveAlignDelay()` (`:11797`) carries only an hp=4 floor rule and per-card *bands*
    measured at hp=4. **Whether a read cliff exists at hp=7, and where, is unmeasured.**
- **Discriminator:** run a failing build at a **different hp** (a different sysclk or SPI ceiling).
  The sawtooth model says the losing phase is a function of hp, so if the failure set moves with hp,
  CC-1 is live; if it is invariant, CC-1 is demoted.
- ⚠ **The asymmetry is the missing axis here:** the write pad has a cliff model fitted to five
  measured rungs; the read pad has none. Six of eight failures damage the card (write-shaped) and
  two leave it clean (read-shaped) — that split has never been tested against the pads.

### CC-2 — DEBUG emission path defect
- **Explains:** all of class A (three distinct payload forms: underscore-grouped digits with a stray
  non-digit, raw control bytes, space-separated zeros) · class C (frozen **mid**-print) · plausibly
  the 0/0 scores, since a suite that cannot emit its summary is scored as a hang.
- ⛔ **Cannot explain:** card damage, on its own.
- **Discriminator:** run a failing build with debug output suppressed and judge the outcome by
  **card state** rather than by transcript. If the suite completes, the defect is in emission.
- ⭐ Supported by Part 3.3 and by the missing `": "` separator: the malformed record is missing the
  literal separator *and* the description, not merely the number.

### CC-3 — Stack / memory overflow
- **Status:** ⛔ **excluded** for `crc_validation` on a launched cog (peak 76/1024). **Not** excluded
  for cog 0, nor for the seven other standalone failures.
- **Discriminator:** the existing probe, pointed at the other arms. Seven breadth arms unrun.

### CC-4 — Hub layout / memory-map boundary
- **Explains:** the ladder, if the ladder survives Part 4.
- **Cannot explain:** anything yet — no boundary has been named.
- **Discriminator:** ⭐ **container-side and free** — diff the compiler's memory map across the five
  ladder builds and find what actually crossed what. Nobody has looked. Note also that the driver
  contains **no `ALIGN`/`ALIGNL`/`ORGH` directive anywhere**, so nothing is pinned to a hub boundary.

### CC-5 — Card-state carryover between suites
- **Explains:** possibly read_write, seek, subdir_ops, async, defrag.
- ⛔ **Excluded** for mount, multiblock, speed (Part 3.2).
- **Discriminator:** `run_regression.sh --clean-each` — the flag already exists.

### CC-6 — Test-harness defects
- **Explains:** already proven twice — tests 28 and 29 were *both* harness defects, not driver
  defects (`c8d740f`). `stress` test #1 renders a verdict from zero sub-checks.
- **Discriminator:** audit each failing suite's assertions before attributing anything to the driver.
- ⚠ **Base rate matters:** of the failures investigated to a proven cause so far, **2 of 2 were in
  the tests, not the driver.**

### CC-7 — Cog 0 re-INIT / mid-run reload
- **Explains:** ⭐ potentially **all four signature classes at once** — a cog 0 reload mid-suite
  produces a silent stop (B), a freeze mid-print (C), a desynchronised serial stream (A-binary) and
  a 0/0 score.
- **Direct evidence:** O9 (`Cog0 INIT $FFF0_1BB6 $0000_0000 load`) and O8 (`[SYSTEM] Download
  completed` mid-stream in 3 of 8).
- **Cannot explain:** card damage, on its own.
- **Discriminator:** determine what emits `INIT ... load` and whether `[SYSTEM] Download completed`
  can be emitted after execution has begun. ⭐ **Partly container-side** — it is a question about
  `run_test.sh`, `pnut-term-ts`, and the P2 DEBUG protocol.

---

## Part 6 — THE AXES WE ARE NOT DRAWING

1. **Repeat count.** Part 4. Nothing has one.
2. **hp / negotiated SPI rate per failing run.** Never recorded alongside a failure, yet every phase
   model is a function of hp.
3. **Read-side cliff.** Modelled on the write side across five rungs; unmodelled on the read side.
4. **Which cog.** Every measurement so far is cog 0 or one launched cog. `multicog` and `cogcwd` —
   both failures — are the two suites that use cogs the others do not.
5. **The emission path itself.** Treated throughout as a transparent window onto the driver. Part 3.3
   shows it is not: it printed a correct value incorrectly.

---

## Part 7 — DERIVED QUEUE, in order, with pre-registered outcomes **and return points**

Per overlay Rule 2, each states whether it changes the whole board or one thread.

**Q1 — REPEAT COUNT. `25db225` + 2 dead methods, run 5×, same build, reformat before each.**
*Whole board.* This is the ladder's most surprising rung; it is the one whose repetition is worth
most.
- **5/5 fail at #20** → deterministic-positional. The ladder stands. Proceed to Q2.
- **Mixed pass/fail, or failures at varying tests** → ⛔ **the ladder is not a proof**, the isolation
  table's 8/8 split is not a fact, and the board is a *marginality* problem. Everything below
  re-scopes.
- **Return point either way:** Q2. Do not branch into whatever Q1's transcript suggests.

**Q2 — hp SENSITIVITY. Same failing build at a different sysclk or SPI ceiling.**
*Whole board.* Discriminates CC-1 against everything else, and the sawtooth model makes it a real
prediction rather than a fishing trip.

**Q3 — EMISSION vs EXECUTION. A failing build with debug output suppressed, judged by card state.**
*Whole board.* Discriminates CC-2 and CC-7 from CC-1.

**Q4 — `--clean-each` sweep.** *Five of sixteen items.* Settles CC-5 for the five suites Part 3.2
leaves open.

**Container-side, no bench needed, can run in parallel with any of the above:**

**Q5 — memory-map diff across the five ladder builds** (CC-4). Nobody has looked.
**Q6 — what emits `INIT ... load`, and can `[SYSTEM] Download completed` appear post-execution**
(CC-7). A question about the harness and the DEBUG protocol, not the driver.
**Q7 — assertion audit of the eight standalone failures** (CC-6), given that 2 of 2 causes proven so
far were harness defects.

---

## What this document deliberately does **not** do

It does not pick a mechanism, and it does not rank CC-1 above the others because the precedent is
vivid. The precedent's *fix* is intact, its *mechanism* was withdrawn, and its most-cited proof was
never performed. Part 4 says why nothing here can be read correctly yet.
