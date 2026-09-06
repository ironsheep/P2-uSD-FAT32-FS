# A3 — Q6: THE PUNCH LIST — what is GENUINELY open?

Source: `DOCs/Plans/PUNCH-LIST.md` (10_211 lines, 160 items) checked against the tree at
HEAD `d5c0a43`.

## 0. Two structural facts that govern how this report was built

1. **The punch list is NOT under version control.** `git check-ignore -v DOCs/Plans/PUNCH-LIST.md`
   → `.gitignore:251`. `git ls-files --error-unmatch` errors. So the release gate's own source of
   truth has **no history**: a claim on it cannot be diffed, only checked against code. Every
   verdict below is therefore read from `src/`, `tools/` or `diagnostic-tests/`, never from the
   entry's own commit trail.
2. **`tools/check_punch_list.sh` is honest and its census matches mine.** It reports
   160 items · open 104 · done 50 · parked 3 · declined 3 · **open+user-affecting = 22** (cap 10),
   split `fix` 10 / `measurement` 10 / `ruling` 2. I re-derived the same 22 by
   `awk`-pairing headings to STATUS lines. The tally is not a floor here — every entry carries a
   legal STATUS word.

## 1. THE RELEASE-GATE TABLE — the items Stephen must fix or accept in writing before v1.8.0

**There are 22.** Every one of them I checked against the tree is genuinely still open — I found
**no item in this set whose fix has quietly landed**. That is the direction of error the brief
warned dominates, and on this list it does not.

| # | line | item | closes-by (claimed) | my verdict + tree evidence |
|---|---|---|---|---|
| 1 | 1048 | `freeSpace()` walks the whole FAT (~10.2 s on 64 GB) while `fsi_free_count` holds the answer | fix | **OPEN.** `do_freespace()` `src/micro_sd_fat32_fs.spin2:8220-8249` still `repeat sec_per_fat`, never reads `fsi_free_count`. No `freeSpaceExact()` anywhere (`grep` = 0 hits). Ruled (a) by Stephen 2026-09-05; unimplemented. |
| 2 | 1628 | `sd.stop()` kills the DEBUG channel mid-word | measurement | **OPEN.** Bench experiment (paced emission) not run; nothing in tree changes `stop()`. |
| 3 | 3297 | Recovery flush costs 1.31 s on every mount for 8/35 cards | measurement | **OPEN.** `RECOVERY_BUSY_TIMEOUT_CLKS = 65536` unchanged at `:968`. |
| 4 | 3329 | Streamer phase pads characterised at ONE sysclk, not the common one | measurement | **OPEN** (bench-only; no tree change possible without the run). |
| 5 | 3944 | `checkCardStatus()` returns SUCCESS when it means "I did not look" | fix | **OPEN.** `:13616-13648`: the `ifnot cmd13_do_check` limb still falls through to `status = 0`; only the HEALTH-gated counter/DEBUG line exist. Five read/write call sites still test `< 0`. Ruled 2026-09-05 (fix vocabulary + probe, no read-back compare); unimplemented. |
| 6 | 4025 | Failed high-speed negotiation displaces every subsequent read | measurement | **OPEN.** |
| 7 | 4074 | `attemptHighSpeed()` returns `-7` on a card whose CSD declared 25 MHz | measurement | **OPEN — but the entry carries a FALSE BLOCKER.** It says *"the instrument that drives them does not exist yet."* It does: `diagnostic-tests/SD_hs_align_sweep.spin2` (header: *"Set the offset, then call attemptHighSpeed(), and the verify happens at that offset"*), committed `2168ea9`. **The designed test is now buildable; only the run is owed.** |
| 8 | 5485 | Driver never recovers from a card that goes busy mid-write | fix | **OPEN**, and **closes-by is wrong**: the entry's own body says the design input (probe rung 3, the 45 s quiet wait) *"never executed"* and is *"the first bench item of the next session"*. That is `measurement`, not `fix`. Stephen already chose OPTION A (fix it) 2026-08-22. |
| 9 | 5857 | `E_NO_CARD` returned for a present card; `E_CARD_WEDGED` approved | fix | **OPEN.** `:503` — *"RESERVED, NOT CURRENTLY PRODUCED"*. |
| 10 | 5933 | `E_CARD_WEDGED` detection was INVERTED, withdrawn; state still undetectable | fix | **OPEN.** Same line 503; no producer in the tree. |
| 11 | 6148 | `initCard()` accepted an all-`$FF` card far enough to parse a CSD | fix | **OPEN.** No all-`$FF` refusal in `initCard()`; the CMD13 probe is still the first objector. |
| 12 | 6314 | `FREE_CHAIN_LOOP_LIMIT = 100_000` cannot catch a cycle and CAN refuse a legitimate large file | **ruling** | **OPEN.** `:813` constant intact, used at `:9434`; `:9424` carries the *"DO NOT RAISE THIS TO maxChainClusters() WITHOUT REWORKING A TEST"* comment. Ruling owed = Stephen picks (a)/(b)/(c). Twin `countFileFragments` already on `maxChainClusters()`. |
| 13 | 6415 | ⛔⛔ `mount()` fails when called from a non-zero cog (`-3`, 23/23) | fix | **OPEN.** Three distinct `E_BAD_RESPONSE` producers in `initCard()` still unseparated; `cogspin(NEWCOG, ...)` at `:1726` still confounds caller-cog with worker-cog. Highest-severity live item on the list. |
| 14 | 6511 | SWALLOWED CONDITIONS — 5 sites (1-3 user-affecting) | fix | **OPEN.** Item 1: `:12299-12300` still `if waitBusyComplete() < 0` → `DEBUG[CH_SECTOR]` only, no field/counter. Item 2: `:12307` `post_status := checkCardStatus(...)` still feeds only a DEBUG line and dies as a local. |
| 15 | 6805 | Regression-test counts in three READMEs have drifted | fix | **OPEN.** `README.md:32,50,153` = 635; `.release/README.md:56,171` = 635; `src/regression-tests/README.md:13,18,20` = Mount 45 / Multicog 15 / Multiblock 7 — all three **below** their derived floor. ⚠ And `tools/check_doc_counts.sh` **exits 0** on this tree, i.e. the gate passes while three rows sit below the floor, exactly as the entry says. |
| 16 | 7093 | Four suites stall intermittently on a 4 KB-cluster volume | measurement | **OPEN** (bench-only). |
| 17 | 7683 | Two data-loss defects on the 2026-08-28 specimen card | measurement | **OPEN** (bench-only). |
| 18 | 8097 | The TX pad rule is a fit to five points, applied at every hp | measurement | **OPEN**; partially informed by (s)/round 76 but the fit itself is unre-measured. |
| 19 | 9383 | **(x)** sweep hung twice 299 s, card wedged `-8`, ONE power cycle cleared both, state survived a full P2 program reload | **fix** | **OPEN**, and **closes-by is wrong**. The body says the mechanism is *"Not distinguished"*, the leading hypothesis is n=1, and *"the run that would test it deliberately wedges a card on purpose; the bench declined to propose it and that judgement stands. Do not commission it without Stephen."* That is `measurement` gated by a `ruling` — **not container-closable**. |
| 20 | 9431 | **(s)** the phase half is answered; only the THERMAL opt-in ruling remains | ruling | **OPEN, correctly classified.** Whose ruling: **Stephen's**, on whether >25 MHz becomes a build-time opt-in permission gate. Input does not exist yet and is **held by design** — he placed it at instrument wrap-up, *"before final release"*. No driver change is owed by the measured half; round 76 vindicated the shipped `4 -> 6` relocation. |
| 21 | 9680 | **(u)** a `SD_INCLUDE_DEBUG` build adds 13 statements inside `readSector`'s timing windows | measurement | **OPEN on the right ground, with a STALE bullet inside it.** What closes it: a **second de-gated G1 pair** (the 2026-09-02 re-basing stands at n=1, arms moved in opposite directions). ⛔ But the bullet *"`SD_speed_characterize` must be de-gated before it is next run. It currently declares RAW/REGISTERS/SPEED/**DEBUG**/HEALTH/**INSTRUMENT** at `:84-109`"* is **FALSE at HEAD**: `diagnostic-tests/SD_speed_characterize.spin2:148-176` declares RAW/REGISTERS/SPEED/HEALTH only, with INSTRUMENT behind `#ifdef OVERSPEED_ARM`. The cited line range 84-109 is CON/pin config, not exportdefs. The entry's own top table already says "✅ de-gated `2c8c548`" — **the item contradicts itself**, and the obligation bullet is the half that is out of date. |
| 22 | 10061 | `STACK-GUARD-FALSE-POSITIVE` — three handle opens returned `-26` on healthy watermarks | measurement | **OPEN.** The first action the entry specifies (report `checkStackGuard()`'s verdict and the worker watermark *together, at the moment the override fires*) has **not** landed: `:2692-2695` and `:2737` still emit a bare DEBUG line and override. |

### What the gate number actually means

The checker says *"Of the 22: 10 closable HERE, 10 need the bench, 2 need a ruling."*
**That is optimistic by at least two.** Item 8 (`5485`) is blocked on an unrun probe rung and
item 19 (`(x)`) is blocked on a run Stephen must authorise. Corrected split:
**8 closable in the container, 11 need the bench, 3 need a ruling (2 of those also need a run).**
Both mis-classified items are marked `fix`, i.e. the error runs in the direction that makes the
backlog look more actionable than it is.

### Closes-by-ruling / closes-by-measurement, named

| item | what closes it | does that input exist? |
|---|---|---|
| 6314 loop caps | Stephen picks (a) document the limit / (b) raise + rework `SD_RT_guard_limb_tests.spin2:478` / (c) take the lower of two bounds | **No** — never posed as a question yet |
| 9431 (s) | Stephen's THERMAL ruling: build-time opt-in permission for automatic >25 MHz escalation | **No, and deliberately held** — he scheduled it at instrument wrap-up |
| 9680 (u) | a second de-gated G1 pair on the bench | **No** — n=1 stands |
| 9383 (x) | a deliberate-wedge run + Stephen's authorisation for it | **No** — bench declined to propose it |
| 5485 | probe rung 3 (45 s quiet wait) on `$0000_0E2F` | **No** — probe fixed 2026-08-22, never re-run |
| 4074 | an align-offset sweep inside a high-speed attempt | **The instrument now EXISTS** (`SD_hs_align_sweep.spin2`); only the run is owed |

## 2. Claimed-RESOLVED items — is the fix actually in the tree?

I verified every DONE item the brief named plus the highest-consequence others. **All confirmed
present at HEAD. I found no DONE claim with no code behind it.**

| item | claim | verified |
|---|---|---|
| (v) `9849` RESOLVED 2026-09-02 | mint `E_METADATA_PROTECTED`, floor on both raw write paths | ✅ `:513` `E_METADATA_PROTECTED = -27`; `:11939` returns it; `:692` `WS_FAIL_METADATA_FLOOR = 9`; `:12427` sets it; `:12774-12775` translates it in `cmd25FailStatus()`; doc-comments `:3311,:3324,:3391` |
| (w) `9960` RESOLVED 2026-09-02 / sibling 09-03 | capture-and-propagate at 30+51 sites, `check_error_handling.sh` rule 5 | ✅ rule 5 at `tools/check_error_handling.sh:272`; `readNextSector` now in `PROPAGATE` at `:124`; **gate runs clean** (5 exempted, "Clean.") |
| `6022` initCard timeout vs R1=`$00` | one-line change to test the timeout marker | ✅ `:10696` `if cmd_r1_ms >= 0` with the comment |
| `6183` TIER INVERSION (`f1cb13b`) | 8 fields' writes moved down to HEALTH | ✅ commit exists; 55 `SD_INCLUDE_HEALTH` sites in the driver |
| `6884` WAITXFI unbounded wait | replaced by bounded POLLXFI | ✅ `:551,:574,:1348,:1360` — bounded pair, per-burst clear |
| `10116` shipped utilities built `SD_INCLUDE_ALL` | de-gated + gated | ✅ `tools/check_shipped_tiers.sh` **clean, 7 programs / 19 declarations examined and passed** |
| `3843` write busy-timeout on the spec ceiling | superseded | ✅ `:549` `WRITE_TIMEOUT_MS = 1_000`; `debugSetWriteTimeout()` at `:4650` |
| `2275` Round 16b (was RELEASE BLOCKER) | driver fix + coverage + handle-leak release, in order | ✅ `SD_RT_seek_tests.spin2:417` `sd.closeFileHandle(handle)` on the success path; defrag bystander test present |
| `515` `deleteFile()` undocumented `E_BAD_CHAIN` | doc corrected | ✅ `@returns` now lists `E_BAD_CHAIN` with a paragraph on orphaned chains |
| `149` twelve FAT chain walks | 6 already bounded, 5 fixed at a convergence point, residue spun out | ✅ `maxChainClusters()` used at 9 sites incl. `:7842`, `:9239`; the two residues are live entries (6314, 6360) — **correctly spun out rather than absorbed** |
| `762` shipped README stale at 589 | superseded | ✅ no `589` anywhere in the three READMEs (it is now 635, which is item 15's problem instead) |

## 3. Classification check (`user-affecting`, by TIER not by `PUB`)

The list's own header states the tier rule correctly and the entries I audited apply it correctly.
Specific checks:

- **`6511` SWALLOWED CONDITIONS** — items 1-3 sit in `writeSector`/`probeSpiCeiling`, **core tier**
  (`:12299`, `:12307` are unguarded code). `user-affecting: yes` is right.
- **`3944` `checkCardStatus()`** — the *function* is core; only the `status_checks_skipped` counter
  and its DEBUG line are `SD_INCLUDE_HEALTH`. Classing the **contract** as user-affecting while
  the *counter* stays HEALTH-gated is the correct split, and the entry says so explicitly.
- **`6271` DIRL/WRPIN comment** — `user-affecting: no` is right (a comment, no behaviour), but note
  the comment is **still in the tree**: `src/micro_sd_fat32_fs.spin2:10281`
  `' Note: wrpin already set from initSPIPins - don't use dirl which clears it!`
  The entry cites `:10051`; the line has drifted to **10281**. The entry's substance stands
  (P2KB: `WRPIN #0` clears configuration; `DIRL` is the canonical reset-before-configure step) and
  the fix — correcting the comment — is a container one-liner that has not been done.
- ⚠ **`553` `E_CARD_WEDGED` and `E_BAD_PIN_CONFIG` are both `-9`** (`:503`, `:504`), classed
  `user-affecting: no`. Correct **only while `E_CARD_WEDGED` is unproducible**. `E_BAD_PIN_CONFIG`
  is returned from public `mount()`/`initCardOnly()` (`:1962`, `:1970`, `:3176`, `:3180`) — core
  tier. **The moment items 9/10 are fixed, this becomes a user-affecting collision**: a user
  seeing `-9` cannot tell "your pins are wrong" from "your card is wedged". Flagging as a
  classification that is time-dependent and will flip silently.
- **`(v)` and `(w)` STATUS lines say `user-affecting: no` while their own bodies say
  `Classification: USER-AFFECTING`.** Both are DONE so nothing escapes the gate, but the
  header/body disagreement is real and would matter if either were ever reopened.

## 4. Defects with tree evidence that are NOT on the punch list

- **`CLAUDE.md` states "561 tests across 29 suites"** while the shipped READMEs say 635/30 and the
  derivation says ~684. Not shipped (gitignored), so not gate-relevant — but it is a **fourth**
  drifted count site and item 15's fix should sweep it.
- **`tools/check_doc_counts.sh` exits 0 on a tree with three README rows below their derived
  floor** (verified: exit=0 at HEAD). The punch list describes the row-vs-total blindness inside
  item 15's prose, but there is **no separate entry for the gate itself passing vacuously**, which
  is the same defect class the list has three other entries for (`gate scope must be computed`).
  I would file it as its own item.
- **The release gate's source of truth is untracked** (§0.1). No entry covers this. It means a
  claimed resolution on the punch list can be edited away with no diff, and the audit that catches
  it must always be a code audit — which is what §2 above had to be.

## 5. Counts

- Items enumerated: **160**
- Genuinely OPEN and genuinely USER-AFFECTING: **22** — the release-gate table in §1
- Claimed-DONE items verified present in the tree: **11 of 11 checked** — 0 hollow resolutions
- Items where the fix had already landed but the item read open: **0**
- Stale/false claims found *inside* open items: **3** — (u)'s de-gating obligation, `4074`'s
  "instrument does not exist", `6271`'s line citation
- Mis-stated `closes-by` (says `fix`, is actually blocked): **2** — `5485`, `(x)`
- UNKNOWN: **0 items entirely**, but 9 of the 22 are bench-blocked and their *outcome* is unknown
  by construction; that is the intended meaning of `closes-by: measurement`, not a discovery failure.
