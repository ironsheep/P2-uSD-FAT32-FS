# Driver regression study — v1.7.0 to 745c19f

**2026-09-22 · container-side · task «#191» · method: `study` skill (findings first, fixes later)**

Stephen, 2026-09-22: *"stop all work and everything else... strictly study the driver from the last
release state to the current state... identify where the breakages are in the driver and what we need
to do to fix it to get it back on the air and passing regression tests."* And: *"I wouldn't be surprised
if the fixes lie in both tests and the driver, or even tests only."*

⛔ **Nothing in this study changes the subject.** Findings are recorded with evidence; fixes are the
next plan's, after Stephen has the register (`study` §4, §6).

---

## 1 · Scope — agreed 2026-09-22

**The question.** What changed between v1.7.0 (tagged 2026-08-14, the last release) and `745c19f`
(the study endpoint, committed 2026-09-22 so the surface cannot move under the read) that makes
regression suites stall, go silent, collapse or fail, and what is the smallest set of corrections
that returns gate 1 (`run_regression.sh`, reformat before every suite) to 100 % green?

**The surface.**

| # | what | why it is in |
|---|---|---|
| S-A | `src/micro_sd_fat32_fs.spin2`, all 116 commits since v1.7.0 | the primary object; Stephen's stated suspicion |
| S-B | `src/regression-tests/isp_rt_utilities.spin2` (shared framework, observer, launched cogs, MAILBOX_CHECK) and the 29 suites | shares the chip with the driver; the 09-04..12 regression was here, not in the driver |
| S-C | `src/UTILS/` objects linked into suites (`isp_format_utility`, `isp_fsck_utility`, `SD_format_card`, `SD_card_identify`) | compiled into suite binaries and the reformat step |
| S-D | `tools/run_test.sh`, `tools/run_regression.sh` | decide the `-D` set, stack build, cache, timeouts of every binary the bench runs |
| S-E | the compiler axis: PNut-TS v1.55.5 (`/opt/pnut-ts-1.55.5/`) vs v1.55.8 (installed) | one measured codegen defect already caused one regression; the bench's version per date is unrecorded |
| S-F | evidence on disk: every hardware sweep since v1.7.0, the per-suite logs of every failed run, crossings 44-47 | the symptom set, gathered before any candidate is weighed (`doctrine-overlay` D1) |

**Excluded, with reasons.**

| what | why out |
|---|---|
| `diagnostic-tests/` (179 commits) | not on any suite's include path (`run_test.sh:323`: `-I src -I UTILS -I DEMO -I regression-tests`); the capture instrument is a separate program |
| `DOCs/`, `tools/check_*.sh`, `EXAMPLES/`, `DEMO/` | produce no byte that reaches the P2 in a suite |
| card wear, the board's «#167» state, the host serial link | physical axes reading cannot decide; **named as the axis not drawn** (§7) |

**Clean-room exclusion:** none (`skill-conventions.md`, `CLEAN_ROOM_EXCLUSIONS`).

**Severity scale** (register column): *breaks users* · *wrong but contained* · *latent* · *hygiene*.
A second column, **shape**, says which observed failure shape (§3) the finding could produce, or *none*.

**Done means:** every driver commit's diff read and each hunk classified; the framework, utility and
harness diffs read in full; the compiler binary-diff measured on both limbs; every citation that
enters the register re-opened here; the register handed to Stephen with root-cause groups, the
trivially-safe set and the undetermined rows as questions.

---

## 2 · The record's own timeline — established before reading any code

Built from `tools/logs/sweep_*.txt` (hardware sweeps only; `ok` = suites with 0 fail; `0/0` = timed
out, no tests scored). Card: violet Gigastone 64GB `$0000_0F14` unless stated.

| date | source | tree | suites | ok | failed / timed out |
|---|---|---|---|---|---|
| 08-19 | — | v1.7.0-31 · -43 · -44 · -50 | 27 | 27 | **green** (four sweeps) |
| 08-20 | — | v1.7.0-53 (AmazonBasics 64, HE 8GB) | 27 | 27 | **green on two other cards** |
| 08-23 | b868f7b | v1.7.0-155 · -156 | 28 | 28 | **green** |
| 08-27 | d5ee20b | v1.7.0-423 (stepA-rerun) | 28 | 28 | **green** — arm2 on `$0001_B9D5`: 4 timed out |
| 08-28 | b6deeeb | v1.7.0-554 | 28 | 24 | crc_validation volume cogcwd timestamp · directory dirhandle multicog 0/0 |
| 08-29 | 8163827 | v1.7.0-574 | 28 | 24 | 4 fail · **13 timed out** |
| 08-30 | 57052c1 | v1.7.0-597 ×3 | 28 | 26 · 28 · 26 | cogcwd/stress/multicog 0/0 recurring; third run 10 timed out |
| 08-30 | 715c51a · 91a9769 · 571dc88 | v1.7.0-615 · -617 · -627 | 28 | 28 | -615: file_ops multicog 0/0 · **-617, -627 green** |
| 08-31 | **5bef684** | **v1.7.0-638** | 28 | **28** | ⭐ **the last fully green sweep** (`sweep_260831-123314.txt`; the driver's `STACK_SIZE` comment cites it: "588/0") |
| 08-31 | 8eae661 | v1.7.0-643 · -646 | 28 | 27 · 25 | dirhandle · stress 0/0; then write_integrity dirhandle stress + 4 timed out |
| 09-03 | 8c8b30d | v1.7.0-785 | 29 | 25 | recovery 6/1 · write_integrity 9/4 · fatchain 1/1 · cogcwd 3/2 · crc_validation read_write directory stress 0/0 |
| 09-11 | 7b75380 | v1.7.0-996 | 29 | 3 | the heartbeat/fold regression (`MOUNT-ROOT-CAUSE-2026-09-12.md` §13) |
| 09-13 | 4bead7f | v1.7.0-1021 (crossing 44) | 29 | 27 scored… | 16 failed: error_handling cogcwd + 14 timed out |
| 09-13 | 8c8b30d vs dca12da | crossing 47, A/B pairs | 7+1 | — | A 4/3 stall · B 3/4 stall — **the 09-03 source fails on the 09-13 rig** |

⛔ **Corrections to the record this timeline forces.**
1. The 09-03 sweep called "green" in `REGRESSION-AFTER-MOUNT-FIX-2026-09-13.md` §1 was **8 failed of 29**.
   Its §7.2 already narrowed this to four; the four timed-out suites were also failures.
2. **The true last-green source is `5bef684` (2026-08-31 18:26Z)**, not `8c8b30d`. Between them: 25 driver
   commits, 14 suite commits, 1 utility commit, 2 harness commits.
3. Instability **predates** the last green: 08-28 through 08-30 alternate between green and mass
   timeouts on the same source (`57052c1` ×3: 26, 28, 26 ok). The green sweeps of 08-30/31 may be good
   draws. «#167» (the 98 s chip-wide slowdown, power-cycle restores) was first seen 2026-09-01 and its
   rule — *one good run per power cycle* — is consistent with this alternation.

**Consequence for the read order:** the driver slices are cut at the points where the sweep verdict
changed, so a hunk can be placed on the timeline; and the symptom shapes are gathered from the
08-28..09-03 failed runs as well as crossings 44-47, because the record's shape table only covers the
latter.

---

## 3 · The failure shapes — the symptom set

Filled by survey V-0 (§4) and verified here. Placeholder rows carry what the record already
states (`REGRESSION-AFTER-MOUNT-FIX-2026-09-13.md` §2, §8; run notes SESSION 150).

| id | shape | seen in | evidence |
|---|---|---|---|
| X1 | **98 s stall** — a numeric field cut mid-line, one character ~98.16 s later | crossings 44, 46, 47 (seek #8 twice) | run notes crossing 47 run 7 |
| X2 | **silence** — output stops; cog 0's observer stops with it | multihandle, error_injection, file_ops, read_write, stress | crossing 47 runs 9-12 |
| X3 | **collapse** — `CogN INIT $garbage $0000_0000 load` + binary, then silence | seek (arm A), error_injection (crossing 44) | crossing 47 run 8 |
| X4 | **desync** — `MAILBOX DESYNC … sent seq N got echo N-1`, every later command one behind | dirhandle (crossing 44 only) | `dirhandle_tests_260912-191817.log:40-41` |
| X5 | **wrong values printed** — empty `Created: ` names, `~`/`0_000_…` where numbers belong, reap roster `0 4 5` for cogs 3 4 5 | multihandle B, error_injection, multicog | crossing 47 run 10; crossing 44 §2 |
| X6 | **deterministic content failures** — write_integrity #8-#11 `Value: 3 (expected 0)`, cogcwd setup writes, recovery 6/1, fatchain 1/1, error_handling 19≠18 | 09-03, crossings 44/46/47 | `sweep_260903-140711.txt` |
| X7 | **multicog wedge** — workers reaped, next workers start on the driver's own cog id, cog 1 stuck on cmd 10 seq 14 with the worker never answering | multicog B (crossing 47) | run notes crossing 47 run 3 |
| X8 | **raw binary/control-byte spew** with no `INIT` line first, then silence | directory (08-28), register, multicog (08-30) | `SD_RT_directory_tests_260828-235940.log:34-35`; `..._register_tests_260830-152801.log:52-53` |
| X9 | **a worker cog runs the main cog's end-of-run summary** (`BAD TEST COUNTS`) with garbage counts, then spews binary | cogcwd (08-28) | `SD_RT_cogcwd_tests_260829-000546.log:55-59`: `Cog2 * 1_450_722_844 Tests - Pass: 511_528…` |
| X10 | **spurious `CogN INIT $0000_0000 …` launches** of cogs nobody started, then silence | seek, stress (08-29) | `SD_RT_seek_tests_260829-175742.log:86-89` (Cog2-5) |
| X11 | **test ledger corrupt but the run completes** (`SUB-CHECK SHORTFALL`, `BAD TEST COUNTS`, counts of 4_294_967_295) | fatchain, volume (08-30) | `SD_RT_volume_tests_260830-154353.log:229-235`: `38 Tests - Pass: 39, Fail: 78` |
| X12 | **suite cog stops while the cog-0 observer keeps printing** at constant depth (the reverse of X2) | volume, directory, cogcwd, stress, multicog (08-30 on, observer exists from ce35ff8) | `SD_RT_volume_tests_260830-183855.log:163-184` (depth=82 constant) |

**V-0's census of the 71 failed or timed-out runs in the ten 08-28..09-03 sweeps** (every row cites
`log:line`; the arbiter spot-checked the shape definitions against the record):

| shape | runs | note |
|---|---|---|
| X2 silence | 21 | |
| X6 content | 19 | write_integrity's cluster-boundary `VERDICT: OTHER` is the most repeatable (08-30, 08-31, 09-03) |
| X1 98 s drip | 15 | **98.156 s in every measured instance** (mount B `:111→112`, read_write B, directory B, crc_diag E) |
| X12 suite cog dead, observer alive | 5 | only visible once the observer exists (08-30) |
| X7 multicog wedge | 3 | always tests #8-#13, then X2 or X12 |
| X8 / X9 / X10 / X11 corruption family | 3 / 1 / 2 / 2 | **all eight before 5bef684**, i.e. at `STACK_SIZE` 160 with the deeper call chain (F11); none after the raise to 192 |
| X3 exact form, X4 | 0 | X3 first appears in crossing 44 (09-13); `MAILBOX DESYNC` cannot appear before 548cf0e |

⭐ **X5 (wrong values printed) never occurs alone: it rides on 16 of the 50 stalls.** Empty strings, `~`,
`0_000_…` where numbers belong are the *first* visible symptom of the same event that then stops the cog.

⭐ **Position of the stop.** Of the 50 stalled runs, 31 stopped within 1.1 s of a `freeSpace()`/geometry
FAT scan (most within 0.01-0.6 s), 1 at 2.9 s, and **18 had no scan at all** — every multicog, cogcwd,
subdir, timestamp and async stall. So the scan is a strong co-occurrence, not a precondition.

⭐ **Same suite, same place, different shape.** stress and cogcwd always stop at the moment a worker cog
launches (tests #1/#4, #1-#5); multicog at #8-#13; file_ops at #13/#22/#34/#35; timestamp at #7 in both
runs. The stop point tracks the suite's activity, not the build — the same reading crossing 47 gave.

⛔ **No shape is new after the last green.** Every shape seen after 5bef684 (X1, X2, X5, X6, X12) already
appears in the 08-28..08-30 sweeps. The 8c8b30d and crossing-44/47 failures are the *continuation* of a
condition that began 08-28, not a new regression introduced 09-01..09-13.

**Not recorded anywhere before 09-21:** a compiler version, a driver build stamp, or `--stack-report` in
any log header. Sweeps A-E print `STACK WATERMARK: n/a of 160 longs`; F onward `… of 192` / `of 512`.

---

## 4 · Read order — fixed before reading, ticked as covered

Reading is dispatched on the read-only `task-survey` profile (dispatch contract §1 item 13); the
arbiter edits nothing in the tree while a survey runs. **Every returned `file:line` is a claim and is
re-opened here before it enters §5.**

| # | slice | range | commits | status |
|---|---|---|---|---|
| V-0 | **symptom shapes** from every failed/timed-out per-suite log of the 08-28..09-03 sweeps, classified against X1-X7 | logs | 71 runs | ☑ all 71 read |
| V-1 | driver, **release → last green on 0F14** | `v1.7.0..d5ee20b` | 32 | ☑ all hunks |
| V-2 | driver, **instability begins; last fully green at the end** | `d5ee20b..5bef684` | 34 | ☑ all hunks (001584c/8c8b22a shown net-zero by diff) |
| V-3 | driver, **last green → first unrecovered failure** | `5bef684..8c8b30d` | 25 | ☑ all hunks |
| V-4 | driver, **bounded waits, health tiers, pin ownership** | `8c8b30d..4bead7f` | 23 | ☑ all hunks |
| V-5 | driver, **wake accounting + comment** | `4bead7f..745c19f` | 2 (+1 = 26 in the log) | ☑ |
| V-6 | **framework + harness + utilities**: `isp_rt_utilities`, `run_test.sh`, `run_regression.sh`, suite-side launched cogs/stacks/observer, `-D` sets, the four linked utilities | `v1.7.0..745c19f` | 16 + 26 + 24 | ☑ framework at HEAD + diff; harness; exports/launches of all 29; **the 11 suites' full diffs NOT read** (1708+/573−) |
| V-7 | **X6 deterministic failures**: the four suites' failing tests read against the driver paths they exercise, at `8c8b30d` and `745c19f` | tests + driver | — | ☑ six logs; cogcwd/fatchain values absent from logs |
| V-8 | **what can write `cog_stack_guard`** other than stack growth: layout, every computed-address hub write on the write path, handle validation, the streamer's hub address | driver + write_integrity | — | ☑ Spin2 write path exhausted; inline-PASM pointer writes and the async paths NOT read |
| M-1 | **compiler measurement** (arbiter): identical source compiled on v1.55.5 and v1.55.8, binaries diffed; both limbs (a source known to differ, a source known not to) | container | 3 × 29 suites | ☑ §7.1 |

Within each driver slice the read order is: entry points (`send_command`, the worker dispatch loop,
`initCard`, `mount`) → the data they carry (mailbox, handle table, the three sector buffers, DAT
layout) → shared state and who writes it (stack, guard, lock, `cog_dir_sec`, health counters) →
the paths that leave (bounded waits, expiries, teardown of streamer/smart pins, error returns) →
the configuration that selects between paths (`#ifdef` tiers, `STACK_SIZE`, `DEBUG_COGS`).

Classification each hunk receives: **T** timed path (init, command frame, sector burst, CRC) ·
**W** wait/bound/timeout/retry added or changed · **M** hub write with a computed address or a changed
buffer/DAT size · **C** cog/lock/COGATN/WAITATN/stack handling · **G** conditional-compile gating that
changes what a suite binary contains · **K** comment or debug-string only.

---

## 5 · Findings register

| # | Sev | Shape | Finding | Evidence (`file:line` at 745c19f, commit) | Mark | Root cause | Trivially safe? |
|---|---|---|---|---|---|---|---|
| F1 | latent | none per binary | `SD_INCLUDE_INSTRUMENT` tier split (08-26) moves ~10 DAT longs (`align_delay_offset`, `tx_align_delay`, `tx_wypin_early`, busy/cmd13 knobs) behind `#ifdef INSTRUMENT`, so the DAT layout — every buffer and handle-table address — differs between suites that export `ALL` and those that do not. Does not explain one binary passing and failing. | `micro_sd_fat32_fs.spin2:124-131`, `:1359-1500`; 0c6de31 (V-1) | traced (layout) / inferred (effect) | — | n/a |
| F2 | latent | X5/X6 | readSector's MISO smart-pin restore (`WRPIN`/`WXPIN`/`pinh`) moved to directly after `WAITXFI`; ~10 diagnostic hub writes that used to sit between the burst end and the CRC-byte clocks were gated out of non-DEBUG builds. Shortens the gap; a stall is unlikely from this. | `:11600-11640`; 16a5248 (V-1) | inferred | — | n/a |
| F3 | wrong-contained | X1/X7 (duration only) | `WRITE_TIMEOUT_MS` 500 → 1000 ms for every card class; each failing sector write holds the worker (and the WAITATN caller) 1 s, multiplied across FAT1/FAT2/dir writes and retries. Lengthens a stall; does not cause one. | `:555`, `:13111`; ca56c83 (V-1) | traced | — | n/a |
| F4 | latent | X6 | `countFreeClusters` / `findContiguousRun` now pre-load the FAT sector and return 0 free clusters (later stored to FSInfo at unmount) if that read fails. On the ~10 s `freeSpace()` scan path that co-occurs with X2. | `:9502`, `:9954`; 00a8d45 (V-1) | traced | — | n/a |
| F5 | latent | X5/X6 | Read-streamer sample pad `align_delay_offset` default 0 → 5 at hp ≥ 5 (a1d8b08, 08-19). Ran green through 08-27 on three cards; not a cause on that evidence, but it IS the sample point of every read. | `:14384`, `:14415`; a1d8b08 (V-1) | traced | — | n/a |
| F6 | breaks users → **X6 candidate** | X6 | ~80 call sites stopped flattening a failed read/write to `E_IO_ERROR` and now propagate `readSector`/`writeSector`'s own code (`E_CRC_ERROR`, `E_TIMEOUT`, `E_WRITE_REJECTED`, `E_CARD_BUSY`, `E_BAD_CHAIN`, `E_METADATA_PROTECTED`); `h_first_error` stores `wr_status`. Any test asserting `-7` after an injected fault fails deterministically. Reaches writeHandle/closeFileHandle/sync/create/delete/rename/unmount(FSInfo)/mount/open/seek/freeSpace. | `:7512-7611`, `:7764`, `:9582-9625`; 140cb3d, 8ab6d2a, 96345a7 (V-3) | traced (mechanism); test mapping → V-7 | G-X6? | no (contract change) |
| F7 | breaks users → **X6 candidate** | X6 | `mount()` / `initCardOnly()` now return `E_BAD_PIN_CONFIG` when the worker is already running and the requested pins differ from the stored set. A suite that re-mounts on a second socket without `stop()` went from SUCCESS to -9x. | `:2008`, `:3239` (verified: `if cog_id <> -1 AND pinsDifferFromRunning(...)`); 16c1fa0 (V-3) | traced; cogcwd mapping → V-7 | G-X6? | no |
| F8 | wrong-contained (TEST_HOOKS builds) | X6 carry-over | The cyclic-chain hook (`test_force_cyclic_chain`) loops 100 001 times on one cluster; each iteration zeroes the cached FAT cell and does `fsi_free_count++`; on the `E_BAD_CHAIN` exit nothing reverts, so `fsi_free_count` is left ~100 001 too high (published by `updateFSInfo` at unmount) and a zeroed cell stays cached as valid for the rest of the suite. | `:9546-9569` (verified), `:9612`; dd1f8f6, 260fe38 (V-3) | traced (mechanism) / inferred (which later test it breaks) | G-X6? | no |
| F9 | wrong-contained | X6 | `freeClusterChain`'s loop cap now returns `E_BAD_CHAIN` (-25) where it returned `E_IO_ERROR` (-7). | `:9612`; 260fe38 (V-3) | traced; fatchain mapping → V-7 | G-X6? | no |
| F10 | latent | mount, non-deterministic | CMD8/CMD58: the 32-bit tail is no longer clocked when R1 carries `$04`/`$08`; a single corrupted R1 on CMD8 now takes the v1.x arm (no HCS) or returns `E_BAD_RESPONSE` with an early `return false` that skips initCard's tail. Init only. | `:11340`, `:10978-11014`, `:11077`; 0e092c3, 0670059 (V-3) | traced (mechanism) / inferred (effect) | — | n/a |
| F11 | latent → **explains the 08-29 window** | X3/X5 (then) | `cmd` became a wrapper over `cmdWithCRC` (b6deeeb, 08-29) — one more Spin stack frame under EVERY command — while shipping `STACK_SIZE` was still 160 (set 08-12 from a 122-long peak). `STACK_SIZE` was then raised 160 → 176 (ce35ff8) → 192 (715c51a) on 08-30, and the sweeps went from 13 timed out (08-29) to green (08-30 -617/-627, 08-31). The stack sits in DAT directly before its 4-long guard and the pin variables, so an overflow rewrites the worker's own pin set. | `:803` (192), `:805`, `:1328-1330`; b6deeeb, ce35ff8, 715c51a (V-2) | traced (sizes, order) / inferred (that 160 overflowed) | **G-STACK** | n/a (already raised) |
| F12 | latent | X1-X3 (headroom) | At HEAD the measured worker peak is 166 (crc_validation, crossing 44) against `STACK_SIZE` 192: the driver's own sizing rule (peak + 32) gives 198 > 192. Crossing 47 ran both arms at 512 and still stalled, so the shipping size is not the cause of X1-X3 — but the margin rule is violated. | `:760-803`; `REGRESSION-AFTER-MOUNT-FIX` §7.1 | traced | G-STACK | yes — raise to 224/256 |
| F13 | wrong-contained | X1/X6, non-deterministic | Every mount now runs `probeCommandCrc`: CMD16, CMD59(1), CMD16, a CMD16 with a deliberately wrong CRC, CMD59(0), CMD16, each with its own R1 wait; the verdict depends on how the card treats a stale R1 bit 3, and a reset landing mid-probe leaves the card with CRC checking ON for the next run. | `:13470` (call `:11176`), `:13468`, `:13592`; b6deeeb, 4fb8879 (V-2) | traced (mechanism) / inferred (card-state carry-over) | G-CARD-STATE? | no |
| F14 | wrong-contained | X5/X6 | Single-sector reads and writes now act on R1 bits (fatal bits → `E_IO_ERROR` no retry; bit 3 → 3 retries then `E_CRC_ERROR`; CMD24 bit 3 → `E_WRITE_REJECTED`) where R1 used to be ignored. A bit left over from the previous command or run changes the outcome. | `:11461-11496`, `:12249`; bb62963 (V-2) | traced / effect inferred | G-CARD-STATE? | no |
| F15 | latent | X6 (timing-dependent) | `flushHandleBuffer` failure latches the handle's sticky error, including from the background idle flush; `closeFileHandle` returns the first latched error. Whether a close fails depends on when the idle flush ran. | `:7763`, `:7230`, `:1728`; 715c51a, 10d6de4 (V-2) | traced / inferred | G-X6? | no |
| F16 | latent | X6 | `freeClusterChain` refuses a link below `ROOT_CLUSTER` and `writeSector` refuses any write below `vbr_sec` while mounted (`E_BAD_CHAIN`; `E_METADATA_PROTECTED` for the raw tier since cec651a). Both fire on damage a previous run left on the card. | `:9564`, `:12167`; 410e20e (V-2) | traced | — | n/a |
| F17 | latent | X2 at suite end | `reportStackDepth` is compiled into every build and, under `STACK_CHECK`, calls `send_command` — an unbounded `WAITATN` on a worker that is already wedged, so a wedged suite can never print its watermark or `END_SESSION`. | `:3078-3115`, `:6291`; 2163549, 1528bad (V-2) | traced | — | n/a |
| F18 | fixed in-slice | X1/X2 (08-29 only) | Between d441c73 and 25db225 (08-29) a data-CRC mismatch on the CMD23 path could drop CS with the card still streaming, making the next R1 a data byte. Fixed by 25db225 (CMD12 / recoverToIdle). | `:11942`, `:11989-12003` (V-2) | traced | — | — |
| F19 | wrong-contained → **X5/X6** | X5/X6 | On a `readSectors` / `writeSectors` streamer expiry the driver does `pinh(cs)` and quits, and the post-loop `sendStopTransmission()` then clocks CMD12 **with CS high** — the card can stay mid-CMD18/CMD25 and the next command frame meets a card that is still streaming. | `:11902` → `:11989` → `:13191` (verified: capture begins with `sp_transfer_8` and no `pinl(cs)` precedes it in that routine); 6ec5949 (V-4) | traced (order) / inferred (effect) | G-BOUNDS | no |
| F20 | breaks users (comment) | — | The two bound-sizing comments say 6 sysclks per poll pass ("about 69 ms", "about 0.27 s"); by P2KB instruction timing (poll 2 + untaken branch 2 + DJNZ taken 4 = 8) the slices are ~91 ms and ~0.37 s. The **values** are safe either way (a slice, not a deadline, since 4bead7f); the comments are wrong in shipping source. | `:568-569`, `:598-599` (verified); V-4 | inferred (timing from P2KB, not measured) | G-BOUNDS | yes (comment) |
| F21 | latent | X1-X3 (09-04..09-12 only) | Between 6ec5949 (09-04) and 4bead7f (09-13) a burst expiry left SCK in reset (`DIRL`) and MISO/MOSI without a mode, so every later byte expired at ~91 ms until the next burst re-armed the pins (punch items D-a/D-b/D-c). **All three verified fixed in 4bead7f**: `RX_EXPIRED` returns (`:10518-10519`, `:10623-10624`), `DRVL _sck` at six expiry sites (`:11613`, `:11883`, `:12378`, `:12427`, `:12448`, `:12745`), MISO/MOSI rebuilt before the expiry check. | V-4 §8 | traced | G-BOUNDS (closed) | — |
| F22 | latent | X1 (duration shape, HEAD) | At HEAD every receive expiry is "no byte yet": callers keep polling to their own `GETMS` deadline (1 s R1, 1 s busy, 100 ms data-response/CMD12/CMD13, up to 5 s SDSC token). A stopped clock therefore costs ~1-2 s per command frame instead of hanging. Whether a 98 s stall could be ~50-100 such frames is arithmetic only, and X1 predates every bound (first seen 08-28). | `:10480-10519`, `:10600-10624`, `:13066`, `:13206`, `:13308`; a9647a9, 4bead7f (V-4) | inferred | — | n/a |
| F23 | latent | X3 (stack) | Worker-stack depth grew in this slice through new locals: +7 longs on the deepest byte path in a core build (`readSector`→`cmd`→`cmdWithCRC`→`sp_transfer`→`sp_transfer_32`), +3 more in DEBUG builds; `STACK_SIZE` 192 is certified against a pre-slice peak of 153 and crossing 44 measured 166. Same family as F12. | `:11377`, `:11749`, `:12090`, `:12579` (locals reordered to stay within the 16 inline PASM can reach), `:10428`; 6ec5949, 7d0f219 (V-4) | inferred | G-STACK | see F12 |
| F24 | hygiene | layout per build | `diag_cmd_in_flight` is a 1-byte DAT item in DEBUG builds; every later DAT item — `dir_buf`, `fat_buf`, `buf`, the handle table — shifts by 1 mod 4 in those builds (pnut-ts does not auto-align DAT longs: P2KB `p2kbSpin2AsmLong`, "Longs may not be aligned unless preceded by ALIGNL"). Hub access is legal at any alignment; whether the streamer's hub writes care is NOT CHECKED. | `:1625`; 8d38d2b (V-4); F1 is the same class | traced (layout) / undetermined (effect) | — | yes (ALIGNL or pad) |
| F25 | latent | X6 | `do_unmount` now zeroes 9 geometry fields and `cog_dir_sec[0..7]`; any suite reading geometry or a CWD after unmount changes result. `debugSetSampleMode` discards `send_command`'s status (an `E_ASYNC_BUSY` is silently lost). | `:6912-6921`, `:4567`; 0d0c446, 4bead7f (V-4) | traced / inferred | — | n/a |
| F26 | latent | X4 observed, not caused | Wake accounting (dca12da) adds `++` and `GETMS()` immediately before each `COGATN` and after `WAITATN`, in every suite (`MAILBOX_CHECK` is exported by all 29). It is an instrument inside the handshake it measures. HEAD has exactly two `COGATN` sites and one `WAITATN`, so **the worker cannot wake a caller twice for one command** — X4's second wake does not originate in the driver's handshake code. | `:5818-5822`, `:6127-6131`, `:6291-6301`; dca12da (V-4) | traced | G-HANDOFF | n/a |
| F27 | **breaks tests → X7/X2/X5** | X7, X2, X5 | **The framework architecture changed on 08-30 (eee9d93), inside the instability window:** every suite now runs its body on a launched cog (cog 1) with a 1024-long `suite_stack`, cog 0 runs `observeSuiteCog` (50 ms poll; every 5 s scans up to 1024 stack longs twice and prints two lines), the driver worker lands on cog 2 and test workers from cog 3. At v1.7.0 no suite launched a cog. Multicog/stress/cogcwd launch workers on **128-long stacks, back to back, unguarded, never measured**; worker 2's overflow crosses `worker_buffers`, the guard, the status arrays and `launched_cogs`. A corrupted `launched_cogs` entry fed to `cogstop` kills the observer (0 → X2) or the driver (2 → X7, after which the next launch lands on cog 2 — the exact anomaly of crossing 47 run 3). | `isp_rt_utilities.spin2:894-976`, `:944`, `:949-951`, `:957`; `SD_RT_multicog_tests.spin2:72`, `:213`, `:602`, `:606-612` (verified); eee9d93, dca961a (V-6) | traced (structure) / inferred (overflow) | **G-TESTCOG** | no |
| F28 | breaks tests → X4/X5 | X4, X5 | Reaping a caller that is inside `send_command` (multicog `waitForWorkers`, stress, cogcwd) frees the lock (COGSTOP releases it — measured) while the worker still holds that caller's `pb_caller`/`pb_cmd`; the next caller takes the lock and overwrites both; the finishing worker then clears the new `pb_cmd` and wakes the new caller with the old status. Nothing on the driver side detects a reaped caller (re-adding a guard is explicitly forbidden at `:6241-6245`). `send_command` does not drain a latched attention before `WAITATN()`. | `:6130-6131`, `:6266-6288`, `:6291`, `:6303`; `SD_RT_multicog_tests.spin2:549-603` (V-6) | traced (code) / not observed | G-HANDOFF | no |
| F29 | breaks tests | X6 (09-03 recovery) | recovery #2 expected `E_IO_ERROR` (-7) and got `E_CRC_ERROR` (-4): the driver contract changed deliberately in 8ab6d2a and the test was stale on 09-03. **Already re-pinned at HEAD** (`SD_RT_recovery_tests.spin2:278`, 1c9aab8). | `SD_RT_recovery_tests_260903-142026.log:41-45` (V-7) | traced | G-X6 (closed) | — |
| F30 | **breaks users → X6** | X6 (write_integrity) | **Corrections to the record:** on 09-03 write_integrity #8 PASSED; #9 returned the test-side verdict `V_OTHER` (3 is `V_OTHER`, `SD_RT_write_integrity_tests.spin2:61`, not a driver status); #10/#11 `createFileNew` failed; #12 returned -26 = `E_STACK_OVERFLOW`. **The driver's `cog_stack_guard` was broken during #9** and `send_command` overrides every later status with -26 until `stop()`/`start()` (`:6332-6334` verified; refill only in `start()` `:1889-1897`). The watermark was **135 of 512** (a `--stack-report` build), so the guard was NOT reached by stack growth: **a hub write from elsewhere landed 2 KB past the stack base.** The five suites are byte-identical between 5bef684 and 8c8b30d, so "the test changed" is ruled out. Same shape 08-30 (#11), 08-31 (#10/#11), crossing 47 arm B (#8-#11) — repeatable, not deterministic (arm A passed 13/13 the same night). | `SD_RT_write_integrity_tests_260903-142438.log:61-116`, `:127`; `micro_sd_fat32_fs.spin2:1328-1333` (layout verified: stack · end mark · guard · peak · prepped · pin vars) (V-7) | traced (guard broke, -26 latched) / **writer undetermined** (V-8) | **G-STRAYWRITE** | no |
| F30a | correction | — | **"135 of 512" is a LOWER BOUND, not a peak.** Until bf406bc (09-09) `getStackDepth` scanned *upward* and stopped at the first sentinel, so any frame with an unwritten hole under-reported. Every watermark before 09-09 — including the "peak 153" that certifies `STACK_SIZE` 192 at `:803` — is a lower bound. Stack depth is therefore **not excluded** for the 09-03 guard break by that number. | `src/isp_stack_check.spin2:79-90` (verified: the header states it); bf406bc (V-8) | traced | G-STACK, G-STRAYWRITE | — |
| F30b | constraint | — | **But a contiguous overrun is excluded by a second detector:** in this build the worker calls `stackUtils.checkStack` on every dispatch (`:5791`; 8c8b30d `:5233`), which halts the worker if `cog_stack_end_mark` ≠ `$addee5e5`; commands kept completing through #13, so the end mark (the long *before* the guard) was intact while the guard was broken. The writer skipped one long. Every computed-address hub write on the write path was enumerated and proven bounded to its own buffer, all of which lie AFTER the guard (`do_write_h :7582-7593` masked by `SECTOR_OFFSET_MASK`; FAT writers `:7410`, `:9183`, `:9272-9313`, `:9567`; streamer `WRFAST #0, p_buf` reloaded every burst `:11578`, 512 bytes max, into `dir_buf`/`fat_buf`/`buf` only; handle indices validated at every worker entry `:7208`, `:7270`, `:7452`, `:7655`, `:7779`). Remaining candidates: a stack frame that straddles the end mark with an unwritten slot (needs true depth ≥ 512 in that build — no such path found), or an inline-PASM / FIFO write not in the Spin2 audit. | V-8 §2, §3, §5, §6 | traced (exclusions) / undetermined (writer) | G-STRAYWRITE | — |
| F33 | **breaks users (diagnostic withheld on the failure path)** | X6 → evidence | `checkStackGuard` prints the offset and the BYTE VALUE that broke the guard — the one datum that names the writer — through `DEBUG[CH_API]`, which ships masked (`DEBUG_MASK = 0`). On 09-03 the corruption was detected after every command and the value told to nobody. `doctrine-overlay` D6 mirror: a failure-branch diagnostic executes zero times on the healthy path and is never gated. | `:3072` (verified); the same class the 08-30 escalation to -26 fixed for the *status* but not the *evidence* | traced | G-STRAYWRITE | **yes** — make that one line an unconditional `debug()` |
| F34 | breaks users | X6 masking | `readSectorsRaw` / `writeSectorsRaw` return `pb_data0 #> 0` — the sectors that validated — when status ≠ SUCCESS, with the reason only in `ERROR()`. A caller that compares the count to its request sees a full count and never learns the status was `E_STACK_OVERFLOW` (or any other). write_integrity #13 "passed" this way on 09-03 with the guard broken. | `:3428-3434` (verified), `:3467` (V-8 §4.3) | traced | G-X6 | no (contract) |
| F31 | wrong-contained | X6 (cogcwd, fatchain, error_handling) | cogcwd #4/#5 (`openFileRead` FALSE on both cogs, `unmount() returned -7`) and fatchain #1 SETUP (a `writeHandle` return ≠ 512 or a create/open failure) fail on 09-03 with **no value in the log** to trace; error_handling on crossing 44 is `BAD TEST COUNTS: 19 <> 18` with test #10's line garbled mid-value (4 control bytes sanitised) — a debug-stream anomaly, not a driver value; recovery on crossing 44 printed 0 tests with no SETUP line. **Setup writes did NOT fail on 09-03** (record corrected). | `SD_RT_cogcwd_tests_260903-143027.log:27-29`, `:59-76`; `..._fatchain_tests_260903-142503.log:36-41`; `..._error_handling_tests_260912-185149.log:100-101`, `:158-159` (V-7) | undetermined | G-X6 | n/a |
| F32 | latent | X2 at suite end | Under `STACK_CHECK` (every suite) `reportStackDepth()` calls `send_command` at the end of the run — an unbounded `WAITATN` on a worker that is already wedged, so a wedged suite can never print its watermark or `END_SESSION`. (Same as F17, restated for the framework side.) | `micro_sd_fat32_fs.spin2:3078-3115`; `isp_rt_utilities.spin2` callers (V-2, V-6) | traced | — | n/a |
| A2 | absence | — | **No pin operation exists in `src/regression-tests/` or `src/UTILS/` at HEAD** (one grep per term: pinlow/pinhigh/pintoggle/pinfloat/pinstart/pinclear/pinwrite/pinread/wrpin/wxpin/wypin/drvl/drvh/dirl/dirh/outl/outh/fltl, `--include=*.spin2`; hits are comments and the identifier `dirH`; control: the driver's `pinh(cs)` at `:5748`). The heartbeat is gone. | V-6 §A3 | traced | — | — |
| A3 | absence | — | **The harness adds no `-D` beyond `--stack-report` → `SD_INCLUDE_STACK_REPORT` and `--external` → `SD_PINS_EXTERNAL`**; `MAILBOX_CHECK`/`STACK_CHECK` come from each suite's own pragma (all 29 since e74853b 09-04 / dca961a 08-30). `CLEAN_EACH` (reformat before every suite via a separate `SD_format_card` download) has been the default since 08-30. No power cycle anywhere in the scripts. Per-suite timeouts changed only for mount (120→240) and read_write (90→180). | `tools/run_test.sh:114-134`, `:323`; `tools/run_regression.sh:176`, `:357-364`, `:625-698`, `:1433-1439` (V-6 §B) | traced | — | — |
| A1 | absence | — | **v1.7.0..8c8b30d changes NO `STACK_SIZE`/`STACK_GUARD_LONGS` except F11, NO `COGATN`/`WAITATN` site, NO lock/cogstart/cogstop, NO `hubset`/`clkset`, NO streamer mode/count (`xinit`/`xstop`/`waitxfi`)** — `git log -G` over both slices; controls: `-G` over v1.6.0..v1.7.0 finds 79c66eb/027903b/569f898; HEAD has exactly three `COGATN`/`WAITATN` sites (`:5822`, `:6131`, `:6291`). Consistent with crossing 47: X1-X3 do not come from these commits. | V-1 §5, V-3 §5 | traced | — | — |

Marks: *traced* · *inferred* · *undetermined* (`skill-conventions.md`, `PROVENANCE_LABEL_MAP`).

---

## 6 · Root-cause groups

The register sorts into six groups. Two are closed by the record, one is traced to a mechanism, three are
open with a named next measurement. **The question Stephen asked — "where are the breakages and what
returns the driver to green" — is answered group by group; the plan that follows picks the order.**

### G-STACK · the worker stack was too small for the deeper call chain, and the margin rule is still violated (F11, F12, F23)

*Traced for the 08-28..08-30 window; inferred for the residue.* On 08-29 `cmd` became a wrapper over
`cmdWithCRC` — one more Spin2 frame under every command — while `STACK_SIZE` was 160, sized on 08-12 from a
122-long peak. The 08-28/29 sweeps then produced the whole memory-corruption family (X8 spew, X9 a worker
running the main cog's summary, X10 phantom `COGINIT`s, X11 a corrupt ledger) and X1/X2. The stack was
raised to 192 on 08-30 and **none of X8-X11 has been seen since**; X1/X2/X12 remained at lower frequency.
At HEAD the measured peak is 166 against 192, the driver's own rule says 198, and this slice added 7-10
longs of locals on the deepest byte path. Crossing 47 ran at 512 and still stalled, so the *residue* is not
the stack — but nothing certifies 192 against HEAD's deepest path either. **Disposition: raise `STACK_SIZE`
(trivially safe) and re-measure on the canonical target; do not treat this as the whole answer.**

### G-STRAYWRITE · something writes into the worker stack guard, skipping the end mark before it (F30, F30a, F30b, F33, F34)

*Traced that it happens; writer undetermined after a full audit of the Spin2 write path.* write_integrity's
cluster-boundary loop broke `cog_stack_guard` on 09-03 and every later command returned -26. The "135 of
512" watermark is a lower bound (F30a), so depth is not excluded by it; but the end mark one long before
the guard was intact while the guard was broken (F30b), which excludes any contiguous overrun — stack push,
`bytemove`, or a streamer burst. Every computed-address hub write in the driver's Spin2 was enumerated and
proven bounded to buffers that all lie after the guard; the streamer reloads its hub address every burst
and writes 512 bytes at most. What is left: a frame straddling the end mark with an unwritten slot (needs
true depth ≥ 512 in a `--stack-report` build — no such path found), or a write from inline PASM / the FIFO
that a Spin2 audit cannot see. Repeatable (08-30, 08-31, 09-03, crossing 47 B), not deterministic
(crossing 47 A passed). **The evidence that would name the writer — the byte value in the guard — was
computed and withheld (F33).** **Disposition: un-gate the guard-violation line (trivially safe), print the
end mark and the four guard longs beside it, and run write_integrity once on the canonical target; the
value pattern names the writer class ($FF/data bytes → a burst; a small integer → a counter; an address →
a pointer). Then raise `STACK_SIZE` per G-STACK so the two candidates are separated.**

### G-TESTCOG · the 08-30 framework architecture (launched suite cog, cog-0 observer, unguarded 128-long worker stacks) (F27, F28, F32, F17)

*Traced structure; inferred consequence.* Every suite changed shape on 08-30: the body moved to a launched
cog, an observer took cog 0, `STACK_CHECK`/`MAILBOX_CHECK` went into every build, and the reformat step
became a separate download before every suite. Multicog/stress/cogcwd — the suites that always stop at
the moment a worker launches (V-0) — run their workers on 128-long stacks laid back to back with no guard
and no measurement, directly under `launched_cogs`; a corrupted entry fed to `cogstop` kills the observer
(X2) or the driver (X7 — crossing 47 run 3's "next worker starts on cog 2"). Reaping a caller inside
`send_command` hands the next caller a stale wake (X4/X5). These are **test-side defects that present as
driver failures**, and Stephen's "or even tests only" is at least partly right. **Disposition: guard and
measure the worker stacks (trivially safe), never `cogstop` a cog inside `send_command`, and decide whether
the observer stays on cog 0 for certification runs.**

### G-BOUNDS · the bounded waits (F19, F20, F21, F22)

*Traced.* The bounds added 09-04..09-13 did not cause X1 (first seen 08-28), and their three defects
(D-a/b/c) are verified fixed in 4bead7f. What remains: a multi-block expiry sends CMD12 with CS high
(F19), and two sizing comments are wrong (F20). **Disposition: fix F19 by lowering CS in the stop routine
(small, contained), fix the comments; no revert.**

### G-X6 · deterministic content failures (F6, F7, F8, F9, F29, F31)

*Traced for recovery (closed at HEAD); undetermined for cogcwd/fatchain/error_handling.* ~80 call sites
now return the specific error instead of `E_IO_ERROR`; `mount` rejects a second pin set while running; the
cyclic-chain hook leaves `fsi_free_count` inflated. Each is a contract change a test may not have followed.
The 09-03 logs carry no value for cogcwd/fatchain, so those need the failing call's return printed. 
**Disposition: one instrumented run of the four suites; then either re-pin the test or fix the driver,
per test.**

### G-HANDOFF · the 98 s drip and the second wake (X1, X4; F26, F28)

*Undetermined; one named candidate, one measurement.* X1 is the same 98.156 s in every instance across
every era, chip-wide, and restored by a power cycle («#167»). The driver has exactly two `COGATN` sites and
one `WAITATN`, so the second wake of X4 is not a driver double-wake; F28 (a reaped caller) is the only
traced source. See §8 Q1 for the X1 candidate and the one-line instrument that decides it.

### Closed by the record

- **The compiler** (§7.1): not a variable for 8c8b30d or HEAD; the control fires by exactly the predicted
  3 bytes.
- **The heartbeat + constant-fold regression** (09-04..09-12): fixed, removed, certified.
- **`SD_INCLUDE_INSTRUMENT` tier split, DAT alignment** (F1, F24): real layout differences per build,
  legal on the P2, no link to a failure shape — hygiene only.

---

## 7 · Not read, and the axis not drawn

- `diagnostic-tests/` — excluded by construction (§1).
- The physical axes: card `$0000_0F14` has been reformatted well over 60 times since 09-12 alone;
  the board's «#167» state; the host link. **Crossing 47 says the 09-03 source fails on the 09-13 rig,
  so at least one non-source variable moved.** Reading cannot rank card / board / compiler; M-1 can
  remove or confirm the compiler, and only a two-card run on the bench can remove the card.
- The bench's compiler version on 08-31, 09-03 and 09-13 is **unrecorded** in every per-suite log before
  09-21 (`run_test.sh` prints it to the console since d869f4c 08-25, but it does not reach the log header).
  `REGRESSION-AFTER-MOUNT-FIX` §8 states v1.55.5 for 09-13.

### 7.1 M-1 — the compiler measurement (container, scratchpad, 2026-09-22)

Method: `git archive` of each source snapshot into the scratchpad; every `SD_RT_*_tests.spin2` compiled
from its own `regression-tests/` directory with `pnut-ts -d -D SD_INCLUDE_STACK_REPORT -I ../ -I ../UTILS/
-I ../DEMO/ -I ./` (the harness's exact flag set for a `--stack-report` sweep, no cache) once with
`/opt/pnut-ts-1.55.5/pnut-ts` and once with `/usr/local/bin/pnut-ts` (v1.55.8); the two `.bin` files
compared with `cmp`. Script: `scratchpad/m1/compile_both.sh`; results `result_<sha>.txt`.

| snapshot | result | reading |
|---|---|---|
| 7b75380 (09-11, the heartbeat tree) — **negative control** | every suite DIFFERS by **exactly 3 bytes** | the three folded guards (`A0`→`A1`): the control fires, and it fires by the amount the defect predicts |
| 8c8b30d (09-03) | **IDENTICAL** on every suite compiled | the compiler is NOT a variable for the 09-03 source; crossing 47's arm A ran the same bytes either compiler would produce |
| 745c19f (endpoint) | **IDENTICAL** on all 30 binaries (29 suites + fifo) | the compiler is not a variable at HEAD either |

Tallies: 7b75380 — 30 of 30 differ, every one by exactly 3 bytes · 8c8b30d — 30 of 30 identical ·
745c19f — 30 of 30 identical · no compile failures on either compiler.

---

## 8 · Open questions (undetermined rows)

**Q1 — What makes one debug character take 98.156 s, chip-wide?** *(X1; «#167»)*
The constant is the fact. 8 × 2³² sysclks at 350.000 MHz = **98.1707 s**; measured 98.156-98.175 s over
15 runs here and 11 intervals in «#167». The earlier explanation ("2³² hub-slot ticks") was rejected
because the P2 system counter is 64-bit, and that objection stands — but **`WAITX` and every software
bit-period are 32-bit quantities**, and a serial character is 8 data bits. So the candidate is: *the
debugger's per-bit delay became ~2³² clocks, i.e. its bit-period word (or the `clkfreq` long at hub `$14`
it derives it from) was overwritten with 0 or −1.* That is a **hub-memory corruption** reading, the same
family as G-STRAYWRITE, and it explains every property recorded: chip-wide (every cog's debug ISR reads
the same word), a cog making no driver calls slowed identically, restored by a power cycle (the download
rewrites it), and the numeric field cut mid-line (the first character after the corruption is the slow
one). **Mark: inferred.** It is not asserted; it is the only candidate that fits all four properties.
*The measurement:* the cog-0 observer already prints one line every 5 s — add `LONG[$14]` and `LONG[$18]`
(and the guard bytes) to that line. If the drip begins with `$14` still reading 350_000_000, the candidate
is dead; if `$14` has changed, the writer is in G-STRAYWRITE's list. Zero driver cost, one framework line.
*P2KB was consulted* (`p2kbArchDebugInterrupt`): the debug ISR is per-cog with its image and save area in
the upper 16 KB of hub; whether it reads `$14` per entry is not stated there and is NOT CHECKED.

**Q2 — What wrote into `cog_stack_guard` on 09-03, skipping the end mark?** *(F30-F30b)* Reading has
exhausted the Spin2 write path (V-8). The next step is the instrumented run in G-STRAYWRITE: the guard's
byte values name the writer class. Two reading questions remain open for that run to settle: does Spin2
zero a frame's locals on entry (which decides whether a straddling frame can leave a hole), and does any
inline-PASM block write hub through a pointer other than `p_buf`.

**Q3 — cogcwd #4/#5, fatchain #1, error_handling's lost count, recovery's 0-test exit** *(F31)* — the logs
carry no value; an instrumented run of those four suites prints the failing call's return.

**Q4 — Do the 128-long test-worker stacks overflow?** *(F27)* — never measured; add the same $CC guard and
`getStackDepth` scan the suite stack already has.

**Q5 — Does the bench's compiler version differ across 08-31 / 09-03 / 09-13?** Unrecorded. M-1 says it
would not matter for 8c8b30d or HEAD on v1.55.5 vs v1.55.8, so this is closed unless a third version was
ever installed there.

**Q6 — Is the card `$0000_0F14` itself degraded?** Reformatted well over 60 times since 09-12 alone; the
plan's two-card gate answers it and reading cannot. The study does not rank it.

---

## 9 · The trivially-safe set — one green-light decision

Fixes with no behaviour change beyond the defect, no consumer to enumerate, and a check that would show
them. Stephen may green-light these as a set at the hand-back; until then they are findings like any other.

| # | change | check |
|---|---|---|
| F33 | make `checkStackGuard`'s violation line an unconditional `debug()` and print the end mark + guard longs | the next guard break prints its bytes |
| F12 | raise `STACK_SIZE` 192 → 256 (the 512 measurement build already proves the larger footprint compiles and runs) | `--stack-report` watermark on the canonical target; the headroom rule holds |
| F20 | correct the two bound-sizing comments (8 sysclks per pass: ~91 ms, ~0.37 s) | comment only |
| F24 | pad `diag_cmd_in_flight` to a long (or `ALIGNL`) | layout only; binary size unchanged mod 4 |
| Q1 | add `LONG[$14]`, `LONG[$18]` to the observer's 5 s line | one framework line; decides Q1 on the next drip |
| Q4 | guard and scan the 128-long test-worker stacks the way the suite stack already is | the scan prints a depth |

Everything else — the contract changes (F6, F7, F9, F34), the CS ordering on a multi-block expiry (F19), the
observer's placement, the reap-inside-`send_command` hazard (F28) — is a plan decision.

## Revision history

- 2026-09-22 — created: scope, timeline from the sweep logs, shapes from the record, read order.
