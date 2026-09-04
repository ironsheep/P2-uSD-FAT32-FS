# Conditional-compile tier reshape — specification

**Status: COMPLETE, 2026-09-04. ALL SIX MOVES LANDED.**

⛔ **What is NOT yet true: none of it is verified on hardware.** Every move below is
certified by the compile gates only. Section 6 item 5 -- the regression suite on a card --
and section 6 item 4 -- the HEALTH-only capture pair against R43's DEBUG deltas -- are both
still owed, and four suites assert directly on the counters section 4.2 rewrote.

| move | state | commit |
|---|---|---|
| §3 `ALL` stops implying `TEST_HOOKS`; `SD_INCLUDE_HEALTH` minted | ✅ done | `f51d415` |
| §4.1 21 getters DEBUG->HEALTH, `debugOnClockChange`->INSTRUMENT, write sites follow | ✅ done | `d2d8d4b` |
| §5 storage follows its tier (32 declarations) | ✅ done | `57f4b14` |
| §4.2 the two derivations | ✅ done | `a02f081` |
| §4.5 the over-declared shipped utilities, ONE coupled edit | ✅ done | see below |
| §6.3 `check_instrumentation` rule 2b, and rule 5's false negative | ✅ done | see below |

⭐⭐ **§6.3 FOUND MORE THAN IT WENT LOOKING FOR, IN BOTH DIRECTIONS.**

**Rule 5's false negative was real and it was hiding a live instance.** The candidate set was
"`diag_`/`test_`-named variables that have an UNGATED WRITE" -- and where a variable is WRITTEN
says nothing about whether production READS it. `diag_crc_enabled` is written at exactly one site,
inside `#ifdef SD_INCLUDE_INSTRUMENT`, so it never entered the set, while `readSector`'s CRC-skip
predicate read it ungated on every sector read. The rule reported *"every diag_-named variable is
genuinely diagnostic-only"* on a driver where that was false. The candidate set is now the **DAT
declarations**. Both limbs measured: the fixed rule names `diag_crc_enabled` before the repair and
reports clean after it. The repair is rule 5's own prescription -- **RENAME, never gate**: it is
now `crc_enabled`, joining `crc_sent`, `crc_calc`, `crc_recv` and `cmd_r1_ms`.

**And rule 2b exposed a flaw in the GATE MODEL ITSELF, which every rule was reading.** Its first
run flagged `cmd13_reliable`, whose only read is in the `#else` arm of `#ifdef
SD_INCLUDE_INSTRUMENT`. That arm is **exactly what production compiles**, so a negated stack
element was being reported as a gate. Both directions were wrong -- a production-visible read
looked invisible, and a production-visible diagnostic write looked covered -- and the driver has
~40 such regions, including the streamer's `!INSTRUMENT` twin block and the `miso_wxpin`
sampling-mode selection. The annotator now drops negated elements: what remains is the conjunction
of symbols that must be **defined** for the line to exist, and an all-negated stack reports NONE.
That fix lands in rules 1, 2, 2b, 3 and 5 at once.

**Rule 2b's own negative limb is measured**, which is what separates it from a rule that merely
agrees with today's tree: run against `d2d8d4b` it reports 18 and names all three `last_busy_*`
variables plus `status_checks_skipped`; against HEAD it reports 14 and those four are gone.

⛔ **The 14 it does report are real and are NOT repaired here.** Mixed tiers (DEBUG, HEALTH,
REGISTERS) interleaved through `readSectors` and `writeSectors` at exactly the granularity §4.2
just removed from those methods; several want **deriving at a convergence point** rather than
gating in place. Punch-listed with both limbs recorded, classified not-user-affecting, triggered
on the next A0 shaping pass.

⛔⛔ **§4.5 CORRECTED ITSELF ON CONTACT WITH THE COMPILER, AND THE CORRECTION IS THE FINDING.**
The table below said `SD_demo_shell` should export `ASYNC RAW REGISTERS DEFRAG`, and the mirror
rule said sibling declarations must resolve to the same override set. Built, that shell failed at
`isp_format_utility:862` on `sd.getWriteDiag()` -- a HEALTH getter, called from a child that
exports HEALTH **itself**. So the real rule is not symmetry between siblings:

> **A child object's own `#pragma exportdef` does NOT reach the shared driver image. Only the
> TOP-LEVEL file's set is built, so the top-level must export the UNION of everything its whole
> subtree calls -- not merely what that file calls itself.**

Measured 2026-09-04 on pnut-ts v1.55.5. It follows from [[reference_pnut_ts_preprocessor_gotchas]]
item 5 -- `exportdef` pushes symbols *down* only -- but the consequence for a diamond had never
been stated. `SD_demo_shell` therefore ships `ASYNC RAW REGISTERS DEFRAG HEALTH`; the union is
recorded in a comment at the declaration site so the next reader does not re-derive it from a
build failure. ⭐ The gate is false-negative-free here: the compiler cannot miss an under-declared
top-level, because the call it cannot resolve is a hard error.

⭐ **A design addition not in the original spec, made during §4.1 and load-bearing:**
**`SD_INCLUDE_DEBUG` now implies `SD_INCLUDE_HEALTH`.** The tiers nest -- HEALTH is what a
product may ship, DEBUG is that plus what only we want, INSTRUMENT is that plus the knobs that
ALTER. Forced by `readSectorSlow`, a DEBUG-only method that writes HEALTH-tier counters; without
the implication a DEBUG-without-HEALTH build references storage that is not there. It kills the
class rather than patching instances, and §5 could not have been done safely without it.

**Status: SPECIFICATION, 2026-09-04.** Step 1 of the four-step job Stephen set: *audit → specify
the new locations → move everything → test the builds → move forward.* The audit is done; this is
the specification the moves execute against.

⛔ **This is phase A0 work — "REORGANIZE AND CERTIFY THE DRIVER" — not §11.3 step 4.** It shapes
the driver so measurement of it is valid, which is what A0 exists for. It happens now.

⛔ **Governing constraint, in Stephen's words: "Make sure we do not damage a working driver. Can't
tell you how important that is."** Every move below states how it is proven safe.

---

## 1. Why this exists — the gating is incoherent and nobody decided it

Six health counters of identical kind are gated four different ways:

| counter | line | current gate |
|---|---|---|
| `diag_crc_matches` / `diag_crc_mismatches` / `diag_crc_retries` | 10784 / 10790 / 10796 | `SD_INCLUDE_DEBUG` |
| `diag_cmd_r1_polls` | 10437 | `SD_INCLUDE_DEBUG` |
| `diag_write_refused_count` / `_sector` | 11209-11210, 11673-11674 | **none** |
| `status_checks_skipped` | 12889 | **none** |
| `last_busy_ms` / `_polls` / `_timed_out` / `_ticks` | 12122-12179 | **none**, but read only through DEBUG-gated getters |

⭐ **And a second defect, found while verifying the first, which outranks it.**
`SD_INCLUDE_ALL` defines `SD_INCLUDE_TEST_HOOKS` (`:94`). `debugZeroRootSector()` (`:5120`) and
`debugEraseBlock()` (`:5152`) live under `#ifdef SD_INCLUDE_TEST_HOOKS` (`:5118`). **Six programs
under `src/UTILS/` and `src/DEMO/` declare `SD_INCLUDE_ALL`** — `SD_format_card`,
`isp_fsck_utility`, `SD_performance_benchmark`, `SD_card_characterize`, `SD_demo_shell`,
`isp_format_utility`.

CLAUDE.md's own table says TEST_HOOKS is *"Fault injection and the destructive card operations —
**never shippable**."* **It is shipping, in six places.** `SD_INCLUDE_ALL` cannot simultaneously
mean "everything" and be safe for a shipped utility, and every over-declaration below is a symptom
of that, not an independent mistake.

---

## 2. The tier taxonomy

Apply in order; **first match wins.**

| tier | gate | test |
|---|---|---|
| **T1 CAPABILITY** | `RAW` `REGISTERS` `SPEED` `ASYNC` `DEFRAG` | A user-facing feature. |
| **T2 TEST HOOKS** | `TEST_HOOKS` | Injects faults, forges responses, or destroys card data. Never shippable. |
| **T3 INSTRUMENT** | `INSTRUMENT` | **Changes driver behaviour** when compiled in. |
| **T4 HEALTH** ⭐ NEW | `HEALTH` | **Read-only** observation a **user** could act on, and **provably non-perturbing.** |
| **T5 DEBUG** | `DEBUG` | Read-only observation meaningful only to us developing the driver. |
| **SELF-CHECK** | `MAILBOX_CHECK` `STACK_CHECK` `STACK_REPORT` | A separate axis — measures the **driver**, not the card. Not on the ladder. |

### 2.1 `SD_INCLUDE_HEALTH` — the contract

**Health is what a user reads to answer "is my card and my wiring healthy?"** Error counters,
retry pressure, card capability verdicts, mount-failure forensics, partial-transfer forensics.

⛔ **THE CONTRACT, AND IT IS THE WHOLE POINT: every item in HEALTH executes outside the driver's
timed windows, or is derived once at a convergence point.** Observability adds code without
affecting performance. An item that cannot meet this **does not enter HEALTH** — it stays DEBUG,
and is named as such below rather than quietly admitted.

- Implies nothing. Implied by `SD_INCLUDE_ALL`.
- ⚠ Storage moves with its tier — see §5.

---

## 3. The `SD_INCLUDE_ALL` restructure

**`SD_INCLUDE_ALL` stops implying `SD_INCLUDE_TEST_HOOKS`.**

⭐ **This is consistent with how `ALL` is already designed, not a new principle.** `ALL` already
deliberately excludes `MAILBOX_CHECK`, `STACK_CHECK` and `STACK_REPORT` for stated reasons. The
never-shippable tier belongs in that same excluded set — it is the strongest case of all.

`ALL` then means: `ASYNC` `DEFRAG` `RAW` `REGISTERS` `SPEED` `DEBUG` `INSTRUMENT` `HEALTH`.

**Blast radius, measured:** 12 files must add an explicit `#pragma exportdef SD_INCLUDE_TEST_HOOKS`
— 6 regression suites (`crc_validation`, `async`, `error_injection`, `multiblock`, `recovery`,
`guard_limb`) and 6 diagnostic tests (`SD_debug_streamer_probe`, `SD_diag_cmd13_capture`,
`SD_fsck_pass4_verify`, `SD_macca_diagnostic`, `SD_macca_diagnostic_v4`,
`SD_zero_root_sector_probe`). Seven suites declaring `ALL` call no hook and need nothing.

⭐ **This is the change that makes the trap impossible rather than merely cleaning up after it.**
Fixing only the six consumers leaves the next utility to make the same mistake.

---

## 4. The moves

### 4.1 Into HEALTH — from DEBUG or from nothing

| item | line | from | note |
|---|---|---|---|
| `diag_write_refused_count` / `_sector` writes | 11209-11210, 11673-11674 | none | the only ungated diagnostic writes in the file |
| `debugGetWriteRefusedCount` / `Sector` | 3892, 3907 | DEBUG | readers follow their writers |
| `status_checks_skipped` write | 12889 | none | |
| `debugGetStatusChecksSkipped` | 3913 | DEBUG | |
| `diag_crc_matches` / `mismatches` | 10784, 10790, 13641, 13643 | DEBUG | single-block + slow path |
| `getCRCMatchCount` / `getCRCMismatchCount` | 3801, 3808 | DEBUG | |
| `diag_crc_retries` | 10796 | DEBUG | ⚠ **derive — see §4.2** |
| `getCRCRetryCount` | 3816 | DEBUG | |
| `last_busy_*` getters (5) | 3933-3992 | DEBUG | writers already ungated and already free |
| `getCmd23Supported`, `getCommandCRCProbe` | 3770, 3506 | DEBUG | card capability verdicts |
| `getLastInitProbe` + its writes | 3524; 9957-9959, 10046 | DEBUG | mount-failure forensics |
| `getWriteDiag` | 3477 | DEBUG | already called by shipped `isp_format_utility` |
| `getLastCMD18FailPath`, `getLastCMD25FailPath`, `getLastCMD18SectorsRead`, `getLastCMD25SectorsWritten`, `getLastCMD25Sector` | 3611, 3644, 3629, 3674, 3685 | DEBUG | partial-transfer forensics |
| `debugLockState` | 4916 | DEBUG | documented non-perturbing (LOCKCHK) |

### 4.2 Derivations required to honour the HEALTH contract

⭐ **These are the moves that make "observability without performance cost" true rather than
asserted.**

- **`diag_crc_retries`** — today one increment per retry inside the loop. The count is already in
  the loop variable. Replace with **one** statement at the convergence point after the `repeat`
  (`:10801`): `diag_crc_retries += (attempt - 1)`. Semantics identical.
- **`diag_crc_matches` / `mismatches` on the CMD18 multi-block path (`:10985`, `:10987`)** — these
  sit **inside the stream, with CS asserted**, unlike their single-block twins. ⛔ **Do not promote
  them by analogy.** Accumulate into a method local and fold once at loop exit. That removes the
  need to measure the site at all.

### 4.3 Staying in DEBUG — named, so the boundary is explicit

- **`diag_cmd_r1_polls`** (`:10437`) — inside the R1 polling loop, one per byte, on **every card
  command**. Needs per-iteration fidelity and is not derivable. `getCmdR1Diag` (`:3493`) stays with
  it.
- **The `readSector` capture blocks** (`:10648-10652`, `:10743-10751`) — five and nine hub writes
  per sector. `debugGetReadSectorDiag` / `Ext` stay with them.

### 4.4 Other rulings

- **`debugOnClockChange` (`:3442`): DEBUG → INSTRUMENT.** It is not read-only — it writes
  `spi_period`, `spi_freq`, `miso_wxpin` and issues live `WXPIN`s. Its own docstring rules out the
  capability tier: *"Production applications must NOT call this… constitutes undefined behavior."*
  Changing behaviour is the definition of INSTRUMENT.
- **`setTestInvalidateCaches` (`:4711`): stays TEST_HOOKS.** It changes behaviour, but it exists
  only to serve tests and is unshippable, and T2 precedes T3 in first-match order.
- **`MAILBOX_CHECK` / `STACK_CHECK` / `STACK_REPORT`: no move.** They are a separate axis and are
  already correctly excluded from `ALL`.
- **The four INSTRUMENT-block getters** (`:4145`, `:4179`, `:4209`) read INSTRUMENT-only variables
  and **must stay** under INSTRUMENT. Noted so a later pass does not "fix" them.

### 4.5 Consumer declarations

| file | from | to |
|---|---|---|
| `src/UTILS/SD_card_characterize.spin2:53-58` | ALL | `RAW` `REGISTERS` |
| `src/UTILS/SD_performance_benchmark.spin2:146-151` | ALL | `RAW` `REGISTERS` `SPEED` `HEALTH` |
| `src/UTILS/isp_fsck_utility.spin2:117-122` | ALL | `RAW` |
| `src/UTILS/isp_format_utility.spin2:97-102` | ALL | `RAW` `HEALTH` |
| `src/UTILS/SD_format_card.spin2:34-39` | ALL | ⚠ **must equal `isp_format_utility` exactly** |
| `src/DEMO/SD_demo_shell.spin2:113-118` | ALL | `ASYNC` `RAW` `REGISTERS` `DEFRAG` — and must satisfy the mirror rule below |
| `src/DEMO/SD_demo_shell.spin2:27` | duplicate `DEFRAG` export | delete |
| `src/UTILS/SD_card_identify.spin2:60-66` | RAW REGISTERS DEBUG | `RAW` `REGISTERS` `HEALTH` — its one DEBUG call, `getCommandCRCProbe`, becomes HEALTH |

⛔ **THE MIRROR CONSTRAINT — these are ONE edit, not seven.** `SD_format_card` and `SD_demo_shell`
instantiate `isp_format_utility` and `isp_fsck_utility`. Under the singleton override rule
(CLAUDE.md, P2KB `p2kbSpin2ObjectImageDedup`) every declaration in one program must resolve to the
**same effective override set**, or the driver image forks into two DAT regions **with no
diagnostic**. Change them together, and verify with `tools/find_singleton_diamonds.py`.

⭐ `src/EXAMPLES/` is the model: all four declare nothing and call nothing gated. Leave them.

---

## 5. The storage question — `diag_*` DAT is unconditional today

`:970-971` and `:1251-1336` declare ~30 diagnostic LONGs **outside every gate**. The DEBUG gate
removes the writes and the getters but never the data, so a core-only build carries the storage for
diagnostics it cannot produce or read.

**Ruling: storage moves with its tier.** A variable owned by HEALTH is declared under
`SD_INCLUDE_HEALTH`; one owned by DEBUG under `SD_INCLUDE_DEBUG`. This is what makes "core-only is
smaller" true, and it is what makes `check_instrumentation.sh`'s size-delta gate meaningful.

---

## 6. How we prove we did not damage a working driver

1. **`check_compiles` 105/105** across every consumer, and `find_singleton_diamonds` clean.
2. **`check_instrumentation.sh --no-build` reports 0 findings in §1** — the four ungated writes are
   the entire §1 finding today, and §4.1 moves all four.
3. **A new §2b in that script**, because the inverse half-gate exists and it does not check for it:
   *variable written ungated, read only through a gated getter* — the `last_busy_*` case.
4. ⭐ **The performance claim gets measured, not asserted.** R43 measured the DEBUG-vs-clean delta
   at **734 sysclks in R6's window and 952 in R12's**. Pre-registered: **a `HEALTH`-only build
   measures R6 and R12 within noise of the clean build.** The before-limb captures are already on
   disk, so this costs one capture pair. A non-zero delta means a site was missed and names which
   window it is in — false-negative-only.
5. **The regression suite, on hardware, after the compile gate.**

---

## 7. What this does NOT do

- It does not change any shipped behaviour. Every move is a gate change; no logic changes except
  the two derivations in §4.2, which are value-identical by construction.
- It does not touch the driver's timed paths except to **remove** statements from them.
- It does not resolve the punch list. Separate work, same release.
