# Regression Test Suite — Theory of Operations

*Technical reference for the P2-uSD-FAT32-FS SD card driver regression test suite.*

---

## 1. Executive Summary

The regression test suite validates the `micro_sd_fat32_fs.spin2` — a Propeller 2 SD card driver that uses smart pins for SPI communication, the P2 streamer for bulk data transfer, and a dedicated worker cog for all card I/O. The suite currently contains **27 test files** producing **574 test assertions**. The original 10 core files are joined by 17 additional files covering directory handles, volume operations, register access, speed/CMD6, CRC diagnostics, cache coherence, error handling, targeted fault injection, CRC error injection validation, recovery scenarios, inter-cog FIFO infrastructure, per-cog CWD isolation, concurrent stress testing, live timestamps, non-blocking async I/O, defragmentation, and write-path FAT-chain integrity.

**Verified on hardware (2026-08-12):** All 27 suites totaling **574 tests** — all passing on two cards of deliberately different geometry: SN `$0001_B9D5` (SDHC 7 GB, 8 sectors/cluster = 4 KB) and SN `$0000_0F14` (SDXC 58 GB, 64 sectors/cluster = 32 KB). An 8x cluster-size spread across the SDHC/SDXC boundary, chosen so cluster-boundary arithmetic is exercised at both extremes.

The tests exercise the driver from low-level raw sector I/O through the full FAT32 filesystem stack, including multi-cog concurrent access, multi-handle file operations, and card formatting validation. Every test runs on real hardware (P2 Edge + physical SD card) via the `run_test.sh` headless test runner.

---

## 2. Test Framework Architecture

### 2.1 Shared Framework: isp_rt_utilities.spin2

All core test files use a shared utilities object that provides:

| Method | Purpose |
|--------|---------|
| `startTestGroup(pDesc)` | Begin a named group of related tests |
| `startTest(pDesc)` | Begin a single numbered test; auto-increments count |
| `evaluateSingleValue(result, pMsg, expected)` | Assert exact value match (top-level test) |
| `evaluateSingleValueHex(result, pMsg, expected)` | Assert hex value match (top-level test) |
| `evaluateBool(result, pMsg, expected)` | Assert boolean match (top-level test) |
| `evaluateRange(result, pMsg, min, max)` | Assert value within range (top-level test) |
| `evaluateNotZero(result, pMsg)` | Assert value is non-zero (top-level test) |
| `evaluateStringMatch(pResult, pMsg, pExpected)` | Assert string equality (top-level test) |
| `evaluateBufferMatch(pBuf1, pBuf2, len, pMsg)` | Assert byte-for-byte buffer equality (top-level test) |
| `evaluateSubValue(result, pMsg, expected)` | Assert value within a sub-test series |
| `evaluateSubValueHex(result, pMsg, expected)` | Assert hex value within a sub-test series |
| `evaluateSubBool(result, pMsg, expected)` | Assert boolean within a sub-test series |
| `recordPass()` / `recordFail()` | Manual pass/fail for tests that verify implicitly |
| `setCheckCountPerTest(n)` | Configure sub-test grouping divisor |
| `ShowTestEndCounts(stackDepth, stackSizeLongs)` | Print the final summary with pass/fail totals; the two values are the worker's stack watermark and size (0, 0 for a suite with no driver) |
| `declareSuite(tests, fixedChecks, pCardDependent)` | Declare, from `go()`, what the suite runs (see 2.4) |
| `setCheckRecordCount(n)` | Declare that the open test runs `n` records of `setCheckCountPerTest()` checks |
| `recordNotRun(pReason)` | Mark the open test NOT RUN: the card lacks what it needs |
| `requireSetup(bOk, pLabel)` | Score a failed setup step as a failing test |

An empty range (a length of 0 or less) is never a match: `evaluateBufferMatch()`, `bytesEqual()`, `bytesAreZero()`, `verifyBufferPattern()`, `verifyBufferValue()` and `verifyBufferNonce()` all report no match for it, and the fills write nothing.

**Pattern generation and verification:**

| Method | Purpose |
|--------|---------|
| `fillBufferWithPattern(pBuf, len, start)` | Fill with incrementing byte pattern |
| `fillBufferWithSeededPattern(pBuf, len, seed)` | Fill with the seed plus the index plus a step every 256 bytes, so a window taken 256 bytes along does not read as the pattern; two seeds differ at every byte; the pattern repeats every 65,536 bytes |
| `firstSeededPatternMismatch(pBuf, len, seed)` | Quiet check of a seeded fill: offset of the first differing byte, -1 for a match, -2 for an empty range |
| `fillBufferWithNonce(pBuf, len, pos)` / `verifyBufferNonce(pBuf, len, pos)` | The run's nonce pattern, which tells this run's writes from stale data |
| `fillBufferWithValue(pBuf, len, val)` | Fill with constant value |
| `fillBufferWithRandom(pBuf, len)` | Fill with random bytes (P2 `getrnd()`) |
| `verifyBufferPattern(pBuf, len, start)` | Verify incrementing pattern match |
| `verifyBufferValue(pBuf, len, val)` | Verify constant value match |
| `dbgMemDump(pMsg, pBytes, len)` | Hex dump for debugging |

### 2.2 Test Execution Model

```
run_test.sh (from tools/ directory)
  └─ pnut-ts compile (includes -I paths to src/ for driver)
      └─ pnut-term-ts -r download to P2 RAM
          └─ Headless capture via debug() output
              └─ Parse "END_SESSION" to detect completion
                  └─ Log saved to tools/logs/
```

- All output is via `debug()` statements (P2 debug channel; transmit on pin 62). Every suite sets `DEBUG_PIN_RX = 54`, because the debugger's default receive pin, P63, is the bus monitor's clock lane. P54 must be free on the board
- Tests signal completion with `debug("END_SESSION")`, emitted by cog 0 and never by the suite body
- The test runner captures output until END_SESSION or timeout
- Each test file is self-contained and has the one shape given in the "The suite template" section of `README.md` in this directory (link to it; it is not repeated here)

**The clock chain.** Every program sets `_CLKFREQ` in its own `CON` from at most one `-D SD_TEST_CLK_<MHz>` symbol (200, 201, 250, 251, 300, 301 or 340; none is 320 MHz). The compiler does not take `_CLKFREQ` from an object constant, so the chain cannot live in `isp_rt_utilities`; the framework holds the hand values for the same symbols instead: `RT_CLKFREQ`, `RT_DEFAULT_HP` (the SPI half-period at the default rate, `ceil(RT_CLKFREQ / 50 MHz)`, at least 4), `RT_DEFAULT_HZ` (`RT_CLKFREQ / (2 * RT_DEFAULT_HP)`, rounded up, for a card whose TRAN_SPEED is 25 MHz) and `RT_HS_HZ` (`RT_CLKFREQ / 8`, rounded up: the half-period is 4 at every clock in verified high-speed mode). They are entered from the driver's formulas and never computed from the driver, so a suite can compare the two. `prepWatchedStack()` runs the check first: it prints `* CLOCK: clkfreq=<Hz> RT_CLKFREQ=<Hz> default_hp=<n> default_hz=<Hz> hs_hz=<Hz>` and, when the running clock differs from `RT_CLKFREQ`, prints `*  CLOCK MISMATCH` and fails a test of its own before any test opens. A program whose default is not 320 MHz gives itself a symbol with an in-file `#define` ahead of its chain (the benchmark takes `SD_TEST_CLK_300`, an exact 25 MHz SCK at half-period 6, unless the build line names a clock).

**Build arms.** `tools/run_regression.sh` builds the suites other ways through symbols the build line carries: `--user-build` (`RT_USER_BUILD`: no `SD_INCLUDE_STACK_CHECK`), `--flags <set>` (the smoke suite with the named flag alone; the set's feature suites with the set's expanded flag list and `RT_FLAGS_FROM_BUILD`, which makes a feature suite drop its own flag block; a feature suite that does not honor the symbol is owed, and an owed suite makes the set exit non-zero), `--max-open-files 1|8` (`RT_MAX_OPEN_FILES_1` or `_8`; `isp_rt_filemap` follows the same symbols, so one driver image is linked), `--debug-channels` (at most two channels per build) and the whole-sweep knobs `--clock <MHz>` (`SD_TEST_CLK_<MHz>`) and `--hs-always` (`SD_TEST_HS_ALWAYS`, which the driver takes to imply `SD_INCLUDE_SPEED` and `SD_INCLUDE_REGISTERS`; the driver starts every mount in `HS_ALWAYS` and resets it there at unmount). An arm builds the suites that honor it, lists the others with the reason and certifies only its own configuration. The options are described in `README.md` (*Build arms*).

**Cog map.** Every suite launches onto fixed cog ids:

| Cog | Role |
|-----|------|
| 0 | Observer: `go()` launches the suite, watches it, reports and emits `END_SESSION`. It touches no SD hardware |
| 1 | Suite body, started with `cogspin(COG_SUITE, runSuiteBody(), ...)` behind `cogFreeForLaunch()`, which refuses a launch onto a running cog and scores the refusal as a failure |
| 2 | Driver worker, asserted to be on cog 2 |
| 3-5 | Helper cogs a suite starts |
| 6 | Unassigned |
| 7 | The bus monitor (`isp_bus_monitor`), compiled idle into every suite and never armed by a suite |

`DEBUG_COGS` lists only the cogs that print: the observer, the suite and the helpers that suite starts. The worker and the bus monitor are never in it.

**Session end.** `runSuiteBody()` runs the tests, then calls `unmount()` and a scored `stop()`, so every session ends with the worker halted and both hardware locks returned even when the tests returned early. The closing test asks the hardware which value the driver documents: it reads `cogchk(COG_WORKER)` just before the closing `unmount()`, which returns E_NOT_MOUNTED exactly when no worker is running (a mount refused before a worker started leaves none) and SUCCESS otherwise; `stop()` is expected to return SUCCESS, and also E_NOT_MOUNTED when no worker ran. A refused mount is scored once, by `requireSetup()`. Cog 0 then prints the end counts.

**Stack observation.** A line is printed every 5 s while the suite runs, carrying the worker's stack depth, end mark and guard and the suite stack's depth. When the observation ends, `STACK VERDICT` lines close the suite: one for the worker and the suite (`worker=<depth> of <size> end=<..> guard=<..> | suite=<depth> of <size> end=<..>`) and one for each helper-stack array the suite registered through `prepWorkerStacks()`, in registration order (`helpers<n>=<depth> <depth> of <size> end=<intact|BROKEN>`, the depths separated by spaces). Up to four arrays of up to five stacks are kept; a second registration is added beside the first, and one that cannot be kept fails the run. A broken worker end mark is scored as `WORKER STACK OVERFLOW`, and a broken worker byte guard as a failing test of its own. The worker's figures are present only in suites that build the driver with `SD_INCLUDE_STACK_CHECK`; the template exports it unless the build line names `RT_USER_BUILD` (the user-build arm, which gives `observeSuiteCog()` a 0 in place of the worker state). The observer reads the worker one last time after the suite ends, so a worker wiped inside the last five seconds is still named (signature C). It also reads the suite cog itself: a cog that has stopped with its done flag clear is reported at once as `* SUITE COG: STOPPED` with the pending sub-checks discarded and a failing test, instead of being waited on until a timeout.

**One writer.** The ledger the counts live in is read and changed without a lock, which is sound only while the observer (cog 0, outside the suite cog's run) and the suite cog (cog 1) are the only cogs that score. A score from any other cog sets that cog's bit, prints `LEDGER WRITER: cog <n> scored`, and adds one failure per such cog to the totals line, after a `LEDGER WRITERS: cogs <mask> scored` line. A lock was not used because it would take a hardware lock from the program and still let a helper score.

### 2.3 Test Identification

Each test is identified by:
- **Test number** — auto-incremented by `startTest()` (e.g., `Test #7`)
- **Test name** — descriptive string (e.g., `"seek(0) - beginning of file"`)
- **Test group** — logical grouping (e.g., `"Cross-Sector Seeks"`)
- **Sub-tests** — multiple assertions within one test, aggregated as pass/fail

### 2.4 What a suite declares, and how the declaration is counted and corrected

A run in which tests never opened, an early return after the first test, or a check record that is missing from a test would still read "all passed", because the framework counts only what ran. A suite therefore declares what it runs, from `go()`, before it launches the suite cog:

```
utils.declareSuite(<tests>, <checks in the tests that are not card-dependent>, @cardDependentList)
```

The declaration holds three facts, kept apart.

- **The tests** are every number `startTest()` hands out, NOT RUN tests included (a NOT RUN test keeps its number). The totals line must read exactly that many.
- **The fixed checks** are the sub-checks run in every test that is not on the card-dependent list, added up. They must come to exactly the declared number, so a record missing from, or added to, a test that still balances against its own divisor shows.
- **The card-dependent list** is a zero-ended list of test numbers whose run depends on the card in the socket. It is the only place a NOT RUN is accepted: a NOT RUN test off the list fails the suite. The list must leave one test that always runs, so a suite that is NOT RUN throughout cannot pass. The checks of listed tests are not in the fixed total, because a card changes how many they run, but each listed test is still held to its own declared count (`setCheckCountPerTest()`, and `setCheckRecordCount()` for a test that runs several records) when it runs.

A test whose executed checks differ from its declared records times its declared count fails, whether the difference is a shortfall or an excess. A suite that never declares is reported `* EXPECT: undeclared` and is held only to the checks every suite gets, one of which is that a run that opens no test fails.

**How a declaration is counted.** Never from the source and never by hand. Run the suite on a card that runs everything, read its transcript, and take the numbers from it: the test count from the totals line, and the fixed checks by adding the `exec=` operand of every `Sub-Test Results` line of the tests that are not card-dependent. The card-dependent tests are the ones that print `NOT RUN` on some card in the set. The numbers are written into the suite's `go()`. The one exception is a suite with no transcript yet: its numbers are counted from the source and pinned as unconfirmed, and the first transcript confirms or corrects them.

**How a declaration is corrected.** The first run on a card prints both numbers when they differ (`*  EXPECT MISMATCH: <n> test(s) opened, <m> declared`, `... <n> sub-check(s) run in the fixed tests, <m> declared`), and that mismatch adds one failure to the totals line. A mismatch after a suite was edited is a declaration to re-count, by the person who edited the suite, from a new transcript of a run that is otherwise clean. A mismatch with no edit is a finding, not a number to move.

The lines the host reads: `* EXPECT: tests=<n> checks=<n> card-dependent=<n>` and one `* EXPECT: card-dependent test #<n>` per listed test open a declared transcript; `* EXPECT MET: <n> tests, <n> sub-checks in the fixed tests, <n> of <n> card-dependent tests NOT RUN` or one or more `*  EXPECT MISMATCH: ...` lines close it; `* EXPECT: undeclared` stands where a suite declared nothing. A refused declaration prints `  SUITE DECLARATION REFUSED:` and fails a test of its own.

The other lines a failing run prints, all of which also move the totals line, so the host's pass/fail needs no new reading to catch them: `  SUB-CHECK SHORTFALL: <n> executed, <m> declared`, `  SUB-CHECK EXCESS: ...`, `*  LEDGER WRITERS: cogs <mask> scored ...`, `*  HELPER STACKS NOT KEPT: ...`, `* SUITE COG: STOPPED after <ms> ms -- the suite cog is no longer running and never set its done flag`, `  WORKER STACK BYTE GUARD BROKEN: ...`, and `*  SCORED NOTHING: test #<ids> and <N> more` where the count check names more tests than it lists, N being the number not listed. The apparatus oracle probe prints `* ORACLE: <n> check methods ran, <n> expectations made`, one line, for the sweep to record.

### 2.5 How the framework is proven, and what a desk program cannot prove

Each promise has a program in `apparatus/` with an `.expect` for the build that fails on purpose and one for its control twin (`tools/run_apparatus.sh` runs them on the board; the arbiter cannot run them from the container).

| Program | Builds | What it proves |
|---|---|---|
| `RT_apparatus_scoring` | default, `CONTROL` | every `evaluate*()` passes and fails exactly when it should, with failing inputs that differ in every byte and both ends of the long; range edges one step past |
| `RT_apparatus_expect` | default and six `-D` builds (`CONTROL`, `EXTRA_RECORD`, `SHORT_RECORD`, `ALL_NOT_RUN`, `ZERO_TESTS`, `UNDECLARED`) | the declared test count, fixed checks and NOT RUN list hold a run to them |
| `RT_apparatus_helpers` | default, `CONTROL`, `EMPTY_MATCH`, `EARLY_SUB` | the seeded pattern's claims, the byte, word, fill, verify and nonce helpers and their empty ranges, `safeTestRegionStart()`, the card table, the scratch region, note formatting and a line cut inside a final `%s`, `launchedOn()`, a left-running cog; an empty-range buffer match fails; a sub-check made before any test is reported |
| `RT_apparatus_observer` | default, `CONTROL`, `SUITE_DIES`, `LATE_WIPE`, `FOREIGN`, `LAUNCH_FAIL`, `SUITE_GUARD` | a suite cog that dies, a worker wiped in the last tick window, a broken worker byte guard, every helper-stack array named, a failed launch, a broken suite guard, abandoned sub-checks, `reportWorkerStacks()`, and a score from a cog that may not score |
| `RT_apparatus_tracking` | default, `CONTROL`, `PAST_MAP` | 520 tests (past the identity map), NOT RUN tests past it, more unscored tests than the count check lists, and a double score past the map |
| `RT_apparatus_oracle` | `RT_ORACLE_DROP_GROUP`, `CONTROL` | the file-map oracle's self-check fails when a check group is left out of its sequence |

A program built with `-D CONTROL` must pass; its default build, with no symbol, fails on purpose in the scoring, expect, helpers, observer and tracking programs (the oracle probe's failing build is the one with `RT_ORACLE_DROP_GROUP`); the numbers in the helpers, observer and tracking `.expect` files were worked out from the code, not read from a transcript, and the first bench run confirms or corrects them as a declaration is corrected.

What a desk program does not prove, and why:

- **A suite stack that fills to its size.** The check is one comparison of the watermark with the size. Making it fire needs the cog to fill its own live stack, which overwrites the frames it is running on.
- **The expectations inside a check group of the file-map oracle.** The oracle states how many check methods and expectations it ran and fails when a whole check method is missing; it does not pin the number of expectations, because that number can only be read from a transcript. A single expectation dropped from inside a method still reads clean until the number is pinned.
- **Cog 0's own stack.** The observer runs on the top-level program's stack, which the compiler places; no size and no overflow check are documented for it (P2 Knowledge Base, application note P2AN006, *top_level_stack*). The sentinel technique needs a buffer of known size with a sentinel long abutting its end, and this stack has neither, so it is not watched.
- **The first-nonce race.** The nonce is taken by the cog that opens the run's first test, before any helper cog can exist, so there is no second caller to race; the capture cannot be driven to fail from a program.
- **The host paths** (the silence stop, truncation, split markers, a pnut exit 0 without `END_SESSION`) are the runners' and are proven by `tools/check_runner_verdicts.sh`.

---

## 3. Test Suite Overview

### 3.1 Test Files (574 tests — verified 2026-08-12)

| # | Test File | Tests | Focus Area | Driver API Category |
|---|-----------|:-----:|------------|---------------------|
| 1 | `SD_RT_mount_tests.spin2` | 43 | Mount/unmount lifecycle, card detection, post-unmount error states, double-mount, structural corruption (raw-patched MBR/VBR/FSInfo), RAW-mode gate | Lifecycle |
| 2 | `SD_RT_file_ops_tests.spin2` | 35 | File create, open, close, delete, rename, move, filename edge cases, cluster-0 lazy-allocation fixtures | File Operations |
| 3 | `SD_RT_read_write_tests.spin2` | 49 | Read/write data integrity, boundaries, constant patterns, tellHandle/EOF, large multi-cluster | Data I/O |
| 4 | `SD_RT_directory_tests.spin2` | 33 | Directory create, navigate, enumerate, nesting, many-file stress, stale cluster, cluster-0 chdir rejection | Directory Operations |
| 5 | `SD_RT_seek_tests.spin2` | 38 | Seek, tell, position tracking, cross-sector seeks | File Positioning |
| 6 | `SD_RT_multicog_tests.spin2` | 15 | Multi-cog singleton, concurrent access, first-come, first-served worker queue | Multi-Cog Safety |
| 7 | `SD_RT_multihandle_tests.spin2` | 22 | Handle API, use-after-close, pool recycling, limits, errors | Multi-Handle |
| 8 | `SD_RT_multiblock_tests.spin2` | 7 | CMD18/CMD25 multi-sector read/write round-trips | Raw Multi-Block |
| 9 | `SD_RT_raw_sector_tests.spin2` | 14 | Raw sector read/write, patterns, address boundaries | Raw Sector I/O |
| 10 | `SD_RT_format_tests.spin2` | 57 | FAT32 format validation, MBR/VBR/FSInfo/FAT structure | Format Utility |
| 11 | `SD_RT_coherence_tests.spin2` | - | A directory sector changed behind a listing or a lookup, by a create, a delete or a raw rewrite, that the file layer's next call must see | Cache Coherence |
| 12 | `SD_RT_dirhandle_tests.spin2` | 25 | Directory handle enumeration, E_NOT_A_DIR_HANDLE, pool interaction | Directory Handle API |
| 13 | `SD_RT_volume_tests.spin2` | 38 | Volume label, label protection from file operations, VBR access, syncAll, sync, setDate, disk full, auto-flush | Volume Operations |
| 14 | `SD_RT_register_tests.spin2` | 17 | CSD, CID, SCR, SD Status and OCR access, timeout values, capacity cross-check, RAW-mode repeat | Register Access |
| 15 | `SD_RT_speed_tests.spin2` | 15 | SPI frequency, CMD6, high-speed mode, speed boundaries | Speed/CMD6 API |
| 17 | `SD_RT_error_handling_tests.spin2` | 19 | Error conditions, dir handle type mismatch, invalid handles, rename edge cases | Error Handling |
| 18 | `SD_RT_error_injection_tests.spin2` | 36 | Targeted fault injection: named-LBA read/write failure, nth-write failure, one-shot vs sticky, clean disarm; failure paths turned back on the driver; background-flush reporting; sync/freeSpace/stop status propagation; directory-extend true error codes | Fault Injection |
| 19 | `SD_RT_crc_validation_tests.spin2` | 6 | CRC error injection hooks, forced read/write errors, hook state management | CRC Injection |
| 20 | `SD_RT_recovery_tests.spin2` | 7 | Recovery after read/write errors, CRC counter verification, remount recovery, handle isolation | Recovery Scenarios |
| 21 | `SD_RT_fifo_tests.spin2` | 21 | String FIFO (isp_string_fifo) inter-cog communication | Infrastructure |
| 22 | `SD_RT_cogcwd_tests.spin2` | 5 | Per-cog working directory isolation, multi-cog CWD independence | Multi-Cog Safety |
| 23 | `SD_RT_stress_tests.spin2` | 4 | Concurrent reader/writer integrity, rapid open/close under contention | Multi-Cog Safety |
| 24 | `SD_RT_timestamp_tests.spin2` | 8 | setDate/getDate round-trip, parameter validation bounds, live clock advance, creation/modification stamps | Timestamps |
| 25 | `SD_RT_async_tests.spin2` | 13 | Non-blocking read/write, isComplete polling, cancelAsync, multi-cog interleave, per-cog ownership, same-cog busy guard, failure paths | Async I/O |
| 26 | `SD_RT_defrag_tests.spin2` | 13 | fileFragments, isFileContiguous, compactFile, createFileContiguous, duplicate-create leak witness, next-fit | Defragmentation |
| 27 | `SD_RT_fatchain_tests.spin2` | 2 | Cross-boundary overwrite follows the FAT chain; mid-sector append preserves leading bytes | Write-Path Integrity |
| 28 | `SD_RT_smoke_tests.spin2` | - | What every build must do, whatever flags it carries: a three-sector file written and read back, a remount, a delete; with the raw tier, a raw read through the file's FAT chain | Build Arms |
| 29 | `SD_RT_hs_integrity_tests.spin2` | - | Data integrity in verified high-speed mode, judged by raw reads at the default rate; a known answer at the start and at the end of the window | High-Speed Integrity |
| 30 | `SD_RT_write_read_seek_tests.spin2` | - | Tier 2: one handle with write, read and seek calls interleaved, judged by the handle and by raw reads | Write/Read/Seek |
| 31 | `SD_RT_mount_interaction_tests.spin2` | - | Tier 2: what the card init leaves behind for mount(), and what a mount does to an open session | Lifecycle |
| 32 | `SD_RT_lifecycle_tests.spin2` | - | start(), stop(), the version and feature reports, bad pin geometry, lock pool and cog refusals, a CMD0 at stop(), RAW-mode unmount; the lowest suite in the sweep | Lifecycle |
| 33 | `SD_RT_file_write_tests.spin2` | - | createFileNew, openFileWrite, writeHandle, syncHandle, syncAllHandles and closeFileHandle, each judged by raw reads through the file-map oracle (entry, both FAT chains, data, nothing else changed, FSInfo) and the idle flush | File Write |
| 34 | `SD_RT_session_tests.spin2` | - | The driver session: stop() racing or queued behind other cogs, a worker stopped by COGSTOP or COGINIT, the return of the two hardware locks, the worker's stack | Session |
| 35 | `SD_RT_test_hooks_tests.spin2` | - | Each test hook the other suites use as a fixture does what its documentation says, read back raw or by the driver's transfer counters | Test Hooks |
| 36 | `SD_RT_guard_limb_tests.spin2` | - | The failing limb of the safety guards (metadata-region floor, ROOT_CLUSTER floor, below-ROOT_CLUSTER link and loop cap), each provoked through its real path with a paired disarmed control | Safety Guards |
| 37 | `SD_RT_v180_contract_tests.spin2` | - | API contract surface introduced in v1.8.0 | API Contract |
| 38 | `SD_RT_fsck_tests.spin2` | - | The read-only audit and fsck engine over a volume the suite formats for itself and over damaged copies of it; runs only with `--include-format` (erases the card) | Audit and Repair |
| | **Total** | **574** | | |

A count cell of `-` is a suite whose count has not been taken; the total, the verification date and the suite count in this section are those of the sweep named in the heading and move at closeout.

### 3.2 Diagnostic Test Files (in `diagnostic-tests/`)

**Diagnostic tests** (characterization, not regression):

| Test File | Purpose |
|-----------|---------|
| `SD_card_info_tests.spin2` | Struct-based register access certification (CID, SCR, OCR, SD Status) |
| `SD_freq_sweep_tests.spin2` | SPI frequency sweep characterization (15-25 MHz) |
| `SD_spi_limit_test.spin2` | Single SPI frequency probe (used by `run_spi_sweep.sh`) |
| `SD_pad_map.spin2` | The write-streamer pad map and read phase sweep at every rung the build's clock reaches; each point is judged by the card's CRC-16 refusal and by a CRC-checked read-back, and the two must agree or it prints `instrument BROKEN` (`-D PADMAP_MUTATE` must print it). Writes ten scratch sectors only |

### 3.3 Framework File

| File | Purpose |
|------|---------|
| `isp_rt_utilities.spin2` | Shared test assertion framework, pattern generation, memory dump utilities |
| `isp_rt_clockprobe.spin2` | The toolkit the clock suites probe the driver's clock and date requests with (see below) |

`isp_rt_clockprobe` holds a holder cog that posts a hold of the worker (`startHolder()`, `holdPost()`, `holdCollect()`), a monitor that counts a wait on the holder's cog (`monStart()`, `readMonitor()`), a sampler cog that reads `getDate()` and keeps each reading with the time its answer came back (`startSampler()`), the suite cog's stopwatch, and the waits and queue helpers they share. The suite that declares it declares the driver the same way (no overrides) and defines the test-hook tier, so both declarations resolve to one driver image; the suite owns the helper stacks and the cog map, and each start call is given its cog and stack. Everything it holds is `DAT`, so there is one holder, one sampler and one stopwatch however many times it is declared. It prints failure lines only, and its helper cogs print nothing. Every count is a count of one-millisecond `GETCT()` slices, exact for an interval under one counter wrap; a longer wait is counted by the stopwatch, which the suite keeps polled while the wait is out.

---

## 4. Detailed Theory of Operations

> **Per-suite totals are in §3.1 and are deliberately absent from the headings below.**
> They were carried here as well, drifted five months behind, and were removed on
> 2026-08-12 rather than maintained in a second place. What §4 explains is *what each
> suite proves and why* — that reasoning does not change when a test is added.
>
> The `Group N: … (N tests)` counts *within* a suite describe the groups as authored and
> are reconciled when that suite is next revised. Where a suite has grown since its
> section was written, the group narrative is correct and its arithmetic may lag; §3.1 is
> the authority for any number.

### 4.1 SD_RT_mount_tests.spin2

**Purpose:** Validate the driver lifecycle — initialization, mount, unmount, remount, and error handling for operations attempted without a mounted filesystem.

**Why we test this:** The mount sequence is the entry point for all filesystem operations. If mounting fails or produces corrupt state, every subsequent operation is unreliable. This test file ensures the driver correctly initializes the SPI bus, performs the SD card identification protocol (CMD0/CMD8/ACMD41/CMD58), reads the MBR and VBR to locate the FAT32 partition, and properly tears down on unmount.

#### Test Groups

**Group 1: Pre-Mount Error Handling**
Tests that operations fail gracefully before any card is mounted. This catches null-pointer dereferences, uninitialized state access, and missing guard clauses.

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Operations before mount fail | `openFile()`, `read()`, `newFile()` | Returns false/error | Driver must not crash on pre-mount calls |
| error() returns meaningful code | `error()` | Returns E_NOT_MOUNTED (-20) | Per-cog error system works before mount |

**Group 2: Mount and Card Detection**
Tests the full initialization sequence from `start()` through `mount()`.

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| start() returns valid cog ID | `start(CS, MOSI, MISO, SCK)` | Returns 0-7 | Worker cog launches successfully |
| mount() succeeds | `mount()` | Returns true | Card init + filesystem parse works |
| Card size is reasonable | `cardSizeSectors()` | > 0 | CSD register read and capacity calculation |
| Volume label readable | `volumeLabel()` | Non-null pointer | FAT32 root directory parsed |
| Free space available | `freeSpaceExact()` | > 0 | FAT scanned for free clusters (`freeSpace()` returns the driver's maintained count) |
| SPI frequency correct | `getSPIFrequency()` | ~25 MHz | Smart pin clock configuration |

**Group 3: Unmount and Remount**
Tests that unmount properly flushes state and allows clean remount.

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| unmount() succeeds | `unmount()` | Returns true | Pending writes flushed, state cleared |
| Operations after unmount fail | `openFile()` etc. | Returns false/error | State properly torn down |
| Remount succeeds | `mount()` after unmount | Returns true | Fresh initialization works |
| Data accessible after remount | `openFile()`, `read()` | Correct data | No stale state from prior session |

**Group 4: Singleton Pattern**
Verifies that repeated `start()` calls return the same cog ID, not allocate new cogs.

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Second start() returns same cog | `start()` (repeat call) | Same cog ID | Singleton enforced — prevents cog leak |
| Third start() returns same cog | `start()` (third call) | Same cog ID | Pattern is stable |

---

### 4.2 SD_RT_file_ops_tests.spin2

**Purpose:** Validate file lifecycle operations — create, open, close, delete, rename, and move using both legacy (single-file) and V3 (multi-handle) APIs.

**Why we test this:** File operations are the primary user-facing API. They involve complex interactions between directory entry manipulation, FAT chain allocation, and sector caching. Bugs here manifest as data loss, phantom files, or filesystem corruption.

#### Test Groups

**Group 1: File Creation and Deletion**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| newFile() creates file | `newFile()` | Returns true | Directory entry created, cluster allocated |
| File appears in directory | `readDirectory()` | File listed | Directory entry written to card |
| deleteFile() removes file | `deleteFile()` | Returns true | Entry marked deleted ($E5), clusters freed |
| Deleted file not in directory | `readDirectory()` | File absent | Deletion is visible |
| Delete non-existent file fails | `deleteFile()` | Returns false | Error handling for missing file |

**Group 2: File Open/Close Cycle**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| openFile() existing file | `openFile()` | Returns true | Directory search finds file |
| openFile() non-existent fails | `openFile()` | Returns false | Graceful error on missing file |
| closeFile() succeeds | `closeFile()` | No error | Pending writes flushed, state cleaned |
| File data persists after close | `openFile()` + `read()` | Original data | Write flush completed correctly |

**Group 3: Rename and Move**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| rename() changes name | `rename()` | Returns true | Directory entry name updated |
| Old name gone | `openFile()` old name | Returns false | Old entry invalidated |
| New name works | `openFile()` new name | Returns true | New entry searchable |
| moveFile() to subdirectory | `moveFile()` | Returns true | Cross-directory entry transfer |

**Group 4: V3 Handle-Based Creation**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| createFileNew() returns handle | `createFileNew()` | Handle >= 0 | V3 creation path works |
| createFileNew() existing fails | `createFileNew()` duplicate | E_FILE_EXISTS (-41) | Won't overwrite existing file |
| writeHandle() + closeFileHandle() | `writeHandle()`, `closeFileHandle()` | Data persists | V3 write path to card |

---

### 4.3 SD_RT_read_write_tests.spin2

**Purpose:** Validate data integrity for read and write operations across various sizes, patterns, and boundary conditions.

**Why we test this:** Data integrity is the most critical property of a storage driver. The P2 driver uses the streamer for bulk transfers (4-5x faster than byte loops), which means timing alignment between the SPI clock smart pin and the streamer data path must be exact. A single-bit timing error produces silent data corruption. These tests catch such errors by writing known patterns and verifying every byte on readback.

#### Test Groups

**Group 1: Small Writes and Reads**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Write 1 byte, read back | `write(1)`, `read(1)` | Byte matches | Minimum transfer works |
| Write string, read back | `write("Hello")`, `read(5)` | String matches | Multi-byte short transfer |
| Write 10 bytes, verify | `write(10)`, `read(10)` | All bytes match | Small buffer integrity |

**Group 2: Sector-Boundary Writes**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Write exactly 512 bytes | `write(512)`, `read(512)` | All match | Single sector, no boundary crossing |
| Write 513 bytes (cross boundary) | `write(513)`, `read(513)` | All match | Forces second sector allocation |
| Write 1024 bytes (2 sectors) | `write(1024)`, `read(1024)` | All match | Multi-sector sequential write |

**Group 3: Pattern Verification**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Sequential pattern (0-255) | Write pattern, read all | Every byte correct | Detects byte-swap, offset, or shift errors |
| Alternating AA/55 | Write alternating, verify | Pattern intact | Detects stuck bits or polarity errors |
| All-FF pattern | Write $FF fill, verify | All $FF | Detects spurious zero bits |
| All-00 pattern | Write $00 fill, verify | All $00 | Detects spurious one bits |
| Random pattern | Write random, verify | Exact match | Catches any systematic corruption |

**Group 4: Large File Writes**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Write 2KB (4 sectors) | `write(2048)`, `read(2048)` | All match | Multi-sector sequential integrity |
| Write 4KB (8 sectors) | `write(4096)`, `read(4096)` | All match | Larger sequential transfer |
| Cluster boundary crossing | Write past cluster boundary | Data intact | FAT chain followed during write |

**Group 5: Overwrite and Append**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Overwrite shorter with longer | Write, close, rewrite longer | Longer data | File grows correctly |
| Overwrite longer with shorter | Write, close, rewrite shorter | Shorter data, correct size | File truncation or size update |
| Append via write at EOF | `seek(EOF)`, `write()` | Both parts intact | Append doesn't corrupt existing data |

---

### 4.4 SD_RT_directory_tests.spin2

**Purpose:** Validate directory creation, navigation, enumeration, and cleanup across nested structures up to 5 levels deep.

**Why we test this:** Directory operations modify the FAT32 directory table structure — creating 32-byte entries, allocating clusters for new directories, and maintaining the `.` and `..` self/parent references. Navigation uses per-cog directory context (cog_dir_sec[]), which must be correctly maintained. Deep nesting tests the cluster chain following for directory data.

#### Test Groups

**Group 1: Directory Creation**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| newDirectory() creates dir | `newDirectory()` | Returns true | Directory entry with attribute $10 created |
| Directory appears in listing | `readDirectory()` | Directory listed | Entry visible in parent |
| Duplicate directory fails | `newDirectory()` same name | Returns false | Name collision detected |

**Group 2: Directory Navigation**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| changeDirectory() into subdir | `changeDirectory()` | Returns true | Per-cog directory context updated |
| Files visible inside subdir | `readDirectory()` | Files listed | Context switch to child cluster chain |
| changeDirectory("..") to parent | `changeDirectory(@"..")` | Returns true | Parent navigation via ".." entry |
| changeDirectory("/") to root | `changeDirectory(@"/")` | Returns true | Absolute path reset to root cluster |
| Non-existent directory fails | `changeDirectory()` bad name | Returns false | Missing directory detected |

**Group 3: Directory Enumeration**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Enumerate root contents | `readDirectory()` loop | All files/dirs listed | Sequential entry reading works |
| File count matches | Count entries | Expected count | No phantom or missing entries |
| Attributes correct | `attributes()` | $10 for dirs, $20 for files | Entry type detection |

**Group 4: Deep Nesting (5 levels)**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Create 5-deep directory tree | 5x `newDirectory()` + `changeDirectory()` | All succeed | Deep nesting supported |
| Create file at depth 5 | `newFile()` at level 5 | Returns true | File creation at deep nesting |
| Navigate back via 5x ".." | 5x `changeDirectory(@"..")` | Reach root | Parent chain traversal |

**Group 5: Boundary Conditions**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Empty directory listing | Create empty dir, enumerate | Only "." and ".." entries | FAT32 empty dir convention |
| Max filename length (8.3) | `newFile(@"12345678.123")` | Created successfully | 8.3 name length limit |

**Group 6: Cleanup**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Delete files and directories | `deleteFile()` on tree | All deleted | Recursive cleanup works |

---

### 4.5 SD_RT_seek_tests.spin2

**Purpose:** Validate file position management — seek to absolute positions, cross-sector seeks, random access patterns, and boundary conditions including EOF.

**Why we test this:** Seek operations require the driver to locate the correct cluster and sector for any arbitrary byte position within a file. This involves following the FAT chain (cluster-to-cluster) and calculating the offset within a sector. Errors here produce reads from wrong positions — silent data corruption that's extremely hard to diagnose in applications.

#### Pre-Test Setup
A 2048-byte file (4 sectors) is created with a position-dependent pattern: `byte[i] = i & $FF`. This means position 100 contains value 100, position 256 contains value 0, etc. — making it trivial to verify seek correctness.

#### Test Groups

**Group 1: Basic Seek Operations**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| seek(0) — start of file | `seek(0)` + `read(1)` | Byte = 0 | Seek to beginning works |
| seek(100) — mid-sector | `seek(100)` + `read(1)` | Byte = 100 | Absolute positioning works |
| seek(255) — pattern boundary | `seek(255)` + `read(1)` | Byte = 255 | Near 256-byte pattern wrap |
| seek(256) — pattern wraps | `seek(256)` + `read(1)` | Byte = 0 | Pattern repeats at 256 |

**Group 2: Cross-Sector Seeks**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| seek(511) — last byte, sector 1 | `seek(511)` + `read(1)` | Byte = 255 | Sector boundary - 1 |
| seek(512) — first byte, sector 2 | `seek(512)` + `read(1)` | Byte = 0 | Crosses 512-byte sector boundary |
| seek(1023) — last byte, sector 2 | `seek(1023)` + `read(1)` | Byte = 255 | Second boundary approach |
| seek(1024) — first byte, sector 3 | `seek(1024)` + `read(1)` | Byte = 0 | Second boundary crossing |

**Group 3: Random Access Pattern**
Tests 8 non-sequential positions (1500, 200, 1999, 0, 750, 2000, 512, 1024) to verify that seeking forward and backward works correctly — the driver must re-traverse the FAT chain for backward seeks.

**Group 4: readByte() Direct Access**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| readByte(0), (100), (512), (1000) | `readByte(pos)` | Correct values | Combined seek+read API |

**Group 5: Seek Edge Cases**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| seek() beyond EOF | `seek(size + 100)` | Returns false | Out-of-bounds rejected |
| seek() to exact EOF-1 | `seek(size - 1)` | Returns true, correct byte | Last valid position |
| seek(0) in empty file | Create 0-byte, seek(0) | Succeeds | Empty file handled |
| seek(1) in empty file | Create 0-byte, seek(1) | Fails | Beyond empty EOF |

**Group 6: Sequential vs Seek Consistency**
Verifies that seeking back to position 0 and re-reading produces the same bytes as the initial sequential read — catches stale buffer bugs.

---

### 4.6 SD_RT_multicog_tests.spin2

**Purpose:** Validate multi-cog safety — the singleton driver pattern, the worker's first-come, first-served handling of calls from multiple P2 cogs, concurrent access from those cogs, and per-cog error isolation.

**Why we test this:** The P2 has 8 cogs that share hub memory. The SD driver uses a single worker cog for all SPI I/O, serialized through a hardware lock and a shared parameter block. If the lock mechanism fails, concurrent cog access produces corrupted commands, garbled data, or deadlocks. These tests launch 3 worker cogs that hammer the driver simultaneously.

#### Test Groups

**Group 1: Singleton Verification**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| First start() returns valid cog | `start()` | cog ID 0-7 | Worker cog allocated |
| Second start() returns same | `start()` again | Same cog ID | No duplicate cog allocation |
| Third start() returns same | `start()` again | Same cog ID | Singleton is stable |
| mount() succeeds | `mount()` | Returns true | Filesystem ready for multi-cog |

**Group 2: Worker Cog Singleton Test**
Launches 3 worker cogs via `cogspin()`. Each worker independently calls `start()` and records the returned cog ID.

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Workers launched | `cogspin()` x 3 | All launched | Cogs allocated for workers |
| All workers see same cog ID | Worker results | All match main cog ID | Singleton spans cogs |
| All workers report success | Worker status | All STATUS_PASS | No worker errors |

**Group 3: Concurrent Read Operations**
3 worker cogs simultaneously attempt to open and read the same file. The hardware lock serializes access — at most one cog communicates with the worker at a time.

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Concurrent reads complete | Worker completion | No deadlock | Lock mechanism works under contention |

**Group 4: Stress Test**
Each of 3 worker cogs performs 10 iterations of open/read/close cycles in a tight loop, hammering the lock and parameter block.

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Stress iterations complete | Worker iteration counts | All reach 10 | No crashes under heavy load |
| All workers report success | Worker status | All STATUS_PASS | Sustained reliability |

**Group 5: Per-Cog Error**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| error() returns per-cog value | `error()` | Valid code or 0 | Error isolation between cogs |

---

### 4.7 SD_RT_multihandle_tests.spin2

**Purpose:** Validate the V3 multi-file handle API — independent file positions, handle limits, single-writer policy, handle lifecycle, sync, and EOF detection.

**Why we test this:** The V3 API allows up to 6 simultaneously open files, each with its own position, buffer, and state. This is critical for applications that need to read configuration while writing logs, or process multiple data streams. Each handle has a 512-byte per-handle buffer that eliminates cache thrashing — testing verifies these buffers are truly independent.

#### Test Groups

**Group 1: Multiple Read Handles**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Open 4 files, get unique handles | 4x `openFileRead()` | All valid, all unique | Handle allocation works |
| Read from 4 handles, correct data | 4x `readHandle()` | Each returns its file's data | Independent data streams |

**Group 2: Independent Handle Positions**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Same file, 2 handles | 2x `openFileRead()` same file | Both valid, different handles | Same file can be opened twice |
| Seek one, both maintain position | `seekHandle(h1, 12)`, read both | h1 at offset 12, h2 at offset 0 | Positions are independent |

**Group 3: Single-Writer Policy**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Second write-open returns error | 2x `openFileWrite()` same file | E_FILE_ALREADY_OPEN (-92) | Prevents concurrent write corruption |
| Read allowed while write-open | `openFileWrite()` + `openFileRead()` | Both succeed | Readers don't block writers |

**Group 4: Handle Limit Enforcement**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| 7th file open fails | Open 6, then 7th | E_TOO_MANY_FILES (-90) | Hard limit enforced (MAX_OPEN_FILES=6) |

**Group 5: Handle Reuse**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Close frees slot for reuse | Open 4, close in mixed order, reopen | Valid handle obtained | Handle slots recycled |

**Group 6: Write Persistence**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Write survives close/reopen | Create, write, close, reopen, read | Content matches | Data reaches card |

**Group 7: Sync Operations**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| syncHandle() flushes to card | `syncHandle()` mid-write | Returns success | Dirty buffer written to card |
| Continued writing after sync | Write more after sync | Data intact | Handle still usable |

**Group 8: EOF Detection**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| eofHandle() state transitions | Check at start, after full read, after seek back | Correct at each point | EOF flag tracks position |

**Group 9: Invalid Handle Errors**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| readHandle(-1) | `readHandle(-1, ...)` | E_INVALID_HANDLE (-91) | Negative handle rejected |
| readHandle(99) | `readHandle(99, ...)` | E_INVALID_HANDLE (-91) | Out-of-range rejected |
| writeHandle on closed handle | `writeHandle()` after close | E_INVALID_HANDLE (-91) | Closed handle rejected |
| seekHandle(-1) | `seekHandle(-1, 0)` | E_INVALID_HANDLE (-91) | Seek validates handle |
| Double close | Close, then close again | E_INVALID_HANDLE on 2nd | Idempotent protection |
| tellHandle(-1), fileSizeHandle(-1), syncHandle(-1), eofHandle(-1) | Various(-1) | All E_INVALID_HANDLE | All handle APIs validate |

---

### 4.8 SD_RT_multiblock_tests.spin2

**Purpose:** Validate CMD18 (READ_MULTIPLE_BLOCK) and CMD25 (WRITE_MULTIPLE_BLOCK) multi-sector transfers — the streamer-based bulk I/O path that provides 4-5x throughput over single-sector transfers.

**Why we test this:** Multi-block transfers are the performance-critical path. They use SD commands CMD18/CMD25 which keep the data bus active across sector boundaries, avoiding per-sector command overhead. The streamer handles continuous data flow, and the CRC must be validated for each sector within the multi-block sequence. Any timing misalignment between streamer and SPI clock corrupts all subsequent sectors in the transfer.

#### Test Details

| Test | Sectors | API Under Test | Pattern | What We Verify | Why |
|------|:-------:|----------------|---------|----------------|-----|
| Round-trip 8 sectors | 8 | `writeSectorsRaw()` + `readSectorsRaw()` | `(sector*17 + byte) & $FF` | All 4,096 bytes match | Basic multi-block integrity |
| Multi-write, single-read | 8 | `writeSectorsRaw(8)`, then 8x `readSectorRaw()` | `(i*23 + byte + $A0) & $FF` | Each individual read matches | CMD25 write compatible with CMD17 reads |
| Single-write, multi-read | 8 | 8x `writeSectorRaw()`, then `readSectorsRaw(8)` | `(i*31 + byte + $B0) & $FF` | Multi-read matches individual writes | CMD24 writes compatible with CMD18 read |
| count=1 fallback | 1 | `writeSectorsRaw(1)` + `readSectorsRaw(1)` | — | Both return 1 | Single-sector via multi-block API |
| count=0 edge case | 0 | `writeSectorsRaw(0)` + `readSectorsRaw(0)` | — | Both return 0 | Zero-count handled gracefully |
| Large 64-sector transfer | 64 | `writeSectorsRaw(64)` + `readSectorsRaw(64)` | `(sector + byte) & $FF` | All 32,768 bytes match | Stress: 32KB continuous transfer |

---

### 4.9 SD_RT_raw_sector_tests.spin2

**Purpose:** Validate the raw sector read/write API — direct access to card sectors bypassing the filesystem layer. Tests use `initCardOnly()` instead of `mount()`.

**Why we test this:** Raw sector access is the foundation that the filesystem builds on. It exercises the SPI smart pin configuration, streamer data path, and CRC validation without any FAT32 complexity. Testing patterns that stress all 8 data bits (sequential, alternating, all-ones, all-zeros) catches bit-level errors in the SPI/streamer path.

#### Phase 1: Write 5 Patterns

Each pattern is written to a dedicated sector (100,000-100,004) with boundary markers (head: $DEADBEEF, tail: $CAFEBABE) and immediately read back for verification.

| Test | Sector | Pattern | What It Catches |
|------|:------:|---------|-----------------|
| Pattern A (sequential) | 100,000 | `i & $FF` (0-255 repeating) | Byte offset errors, shift errors |
| Pattern B (alternating) | 100,001 | `$AA/$55` alternating | Stuck bits, polarity inversion |
| Pattern C (all FF) | 100,002 | `$FF` fill | Spurious zero bits |
| Pattern D (all 00) | 100,003 | `$00` fill | Spurious one bits |
| Pattern E (offset) | 100,004 | `(i + $E0) & $FF` | Different offset than Pattern A |

#### Phase 2: Read in Reverse Order
Re-reads all 5 sectors in reverse order (100,004 first) to verify that later writes didn't corrupt earlier sectors — catches sector address aliasing bugs.

#### Phase 3: Full Data Verification
Byte-by-byte verification of all 496 data bytes (excluding markers) for Patterns A and B.

#### Phase 4: Address Boundaries

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Read sector 0 (MBR) | `readSectorRaw(0)` | Signature $55AA at 510-511 | LBA 0 addressing works |
| Read sector 1,000,000 | `readSectorRaw(1_000_000)` | Completes without crash | Large LBA addressing |

---

### 4.10 SD_RT_format_tests.spin2

**Purpose:** Validate the FAT32 format utility — verify that after formatting, the MBR, VBR, FSInfo, FAT tables, and root directory conform to the FAT32 specification and produce a filesystem that mounts and is usable.

**Why we test this:** The format utility writes the critical on-card structures that define the filesystem. A single byte error in the VBR (e.g., wrong bytes-per-sector, wrong FAT size) makes the card unreadable. This test verifies every field to ensure cross-platform compatibility (the formatted card should be readable by Windows, macOS, and Linux).

**WARNING:** This test erases all data on the card.

#### Test Groups

**Group 1: Format Execution** (1 test)
Runs the format utility and verifies it completes successfully.

**Group 2: MBR Verification** (5 tests)

| Test | Field | Expected | Why |
|------|-------|----------|-----|
| Boot signature | WORD at $1FE | $AA55 | Universal MBR marker |
| Partition 1 bootable flag | Byte at $1BE | $00 or $80 | Valid bootable indicator |
| Partition 1 type | Byte at $1C2 | $0C (FAT32 LBA) | Correct partition type for SDHC/SDXC |
| Partition 1 start sector | LONG at $1C6 | 8192 | 4MB-aligned for performance |
| Partition 1 size | LONG at $1CA | > 0 | Partition has data space |

**Group 3: VBR Verification** (19 tests)
Validates every critical field in the FAT32 Volume Boot Record:

| Test | Field | Expected | Why |
|------|-------|----------|-----|
| Jump instruction | Byte at $00 | $EB or $E9 | Required boot jump |
| Boot signature | WORD at $1FE | $AA55 | VBR signature |
| OEM name | Bytes at $03 | Printable ASCII | OEM identification |
| Bytes per sector | WORD at $0B | 512 | Standard sector size |
| Sectors per cluster | Byte at $0D | Power of 2 | Valid cluster size |
| Reserved sectors | WORD at $0E | 32 | Standard FAT32 reserved area |
| Number of FATs | Byte at $10 | 2 | Dual FAT for redundancy |
| Root entry count | WORD at $11 | 0 | FAT32 requirement (root is cluster chain) |
| Total sectors 16-bit | WORD at $13 | 0 | FAT32 uses 32-bit field |
| Media type | Byte at $15 | $F8 | Fixed disk media |
| FAT size 16-bit | WORD at $16 | 0 | FAT32 uses 32-bit field |
| Hidden sectors | LONG at $1C | Partition start | Offset matches MBR |
| Total sectors 32-bit | LONG at $20 | > 0 | Total filesystem size |
| FAT32 sectors per FAT | LONG at $24 | > 0 | FAT computed correctly |
| Root cluster | LONG at $2C | 2 | Root at standard cluster 2 |
| FSInfo sector | WORD at $30 | 1 | FSInfo at partition+1 |
| Backup boot sector | WORD at $32 | 6 | Backup at partition+6 |
| Extended boot sig | Byte at $42 | $29 | Extended signature present |
| FS type label | Bytes at $52 | "FAT32   " | Filesystem identification |

**Group 4: Backup VBR** (1 test)
Byte-for-byte comparison of backup VBR (sector partition+6) against primary VBR — they must be identical for recovery.

**Group 5: FSInfo Verification** (6 tests)

| Test | Field | Expected | Why |
|------|-------|----------|-----|
| Lead signature | LONG at $000 | $41615252 (RRaA) | FSInfo identification |
| Structure signature | LONG at $1E4 | $61417272 (rrAa) | Structure marker |
| Trail signature | LONG at $1FC | $AA550000 | End marker |
| Free cluster count | LONG at $1E8 | Non-zero or $FFFFFFFF | Free space initialized |
| Next free hint | LONG at $1EC | 3 or $FFFFFFFF | First free after root |
| Backup FSInfo matches | Sector partition+7 | Identical to primary | Backup integrity |

**Group 6: FAT Table Verification** (6 tests)

| Test | FAT Entry | Expected | Why |
|------|-----------|----------|-----|
| FAT[0] | Media type | $0FFFFFF8 | Standard media marker |
| FAT[1] | EOC marker | $0FFFFFFF | End of chain |
| FAT[2] | Root dir EOC | $0FFFFFFF | Root directory terminator |
| FAT[3] | First free | $00000000 | Available for allocation |
| FAT2 mirrors FAT1 | Compare sectors | Identical | Redundancy validation |
| Second sectors zeroed | FAT sectors | All $00 | Clean initialization |

**Group 7: Root Directory** (4 tests)
Volume label entry, label name, entry sequence, unused space zeroed.

**Group 8: Mount and Usability** (3 tests)
Mount the freshly formatted card, read volume label, check free space — confirms the formatted card is immediately usable.

---

### 4.11 SD_RT_read_write_tests.spin2 — Large File Multi-Cluster Addition (+9 tests)

**Purpose:** Extend the existing read/write tests with large file verification (128KB and 256KB) that exercises FAT chain traversal across many clusters.

**Why we test this:** The original tests maxed out at 64KB with a single repeated pattern. Real applications create files spanning dozens of clusters. These tests write uniquely-identifiable 2KB chunks (each with a different pattern start value), then verify random access across cluster boundaries — catching FAT chain following bugs, stale cache issues, and backward-seek failures in long chains.

#### Test Group: Large File Multi-Cluster Verification

| Test | File Size | What We Verify | Why |
|------|-----------|----------------|-----|
| Create 128KB file | 128KB (256 sectors, 16 clusters) | Size == 131072, 64 unique chunks written | Multi-cluster write chain allocation |
| Verify first chunk | Read pos 0 | Pattern(0) matches | Start of chain correct |
| Verify middle chunk | Seek to 65536, read | Pattern(256) matches | Mid-chain seek + read |
| Verify last chunk | Seek to 129024, read | Pattern(504) matches | End-of-chain seek + read |
| Sequential read all 128KB | Read 64 chunks | All 64 patterns match | Complete chain traversal |
| Create 256KB file | 256KB (512 sectors, 32 clusters) | Size == 262144 | Longer chain allocation |
| Random access across clusters | 4 seeks: 0, 32768, 131072, 260096 | All patterns match | Non-sequential cluster chain following |
| Backward seek in large file | Read near end, seek to 0, read | Both reads correct | Backward seek re-traverses chain |
| Delete reclaims space | Delete 256KB, check freeSpace | ~512 sectors reclaimed | FAT chain deallocation |

---

### 4.12 SD_RT_dirhandle_tests.spin2

**Purpose:** Validate the V3 directory handle enumeration API — `openDirectory()`, `readDirectoryHandle()`, `closeDirectoryHandle()` — including path handling, error conditions, and handle pool interaction.

**Why we test this:** The directory handle API is the recommended way to enumerate directory contents in the V3 API. Directory handles share the same pool as file handles (MAX_OPEN_FILES=6), so interaction between file and directory handles must be correct. These tests verify enumeration works for root, subdirectories, empty directories, and absolute paths, while also testing error cases like opening a file as a directory.

#### Pre-Test Setup
Creates a test directory structure:
```
/DHTDIR1/DH1.TXT, DH2.TXT, DH3.TXT, DHSUB1/DHSUB.TXT
/DHTEMPTY/   (empty directory)
```

#### Test Groups

**Group 1: Basic Enumeration** (5 tests)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| openDirectory(".") | `openDirectory(@".")` | Handle >= 0, entries found | Current directory enumeration |
| openDirectory("") | `openDirectory(@dhEmpty)` | Handle >= 0, entries found | Empty string = current dir |
| openDirectory("DHTDIR1") | `openDirectory(@dhTestDir)` | >= 4 entries found | Named directory enumeration |
| closeDirectoryHandle releases | Close, reopen | Second open succeeds | Slot recycled |
| Enumerate finds all items | Count files and dirs | 3 files + 1 subdir | Complete enumeration |

**Group 2: Entry Inspection** (4 tests)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| fileName() returns names | `fileName()` per entry | All non-empty | Name extraction works |
| attributes() file vs dir | `attributes()` | Files and dirs distinguished | Attribute byte correct |
| Empty dir has no entries | Enumerate DHTEMPTY | 0 entries (dots skipped) | readDirectoryHandle skips dot entries |
| Subdirectory enumeration | openDirectory("/DHTDIR1/DHSUB1") | Found >= 1 file | Nested path enumeration |

**Group 3: Error Conditions** (5 tests)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Non-existent dir | `openDirectory(@"NXDIR999")` | E_FILE_NOT_FOUND (-40) | Missing directory handled |
| File as directory | `openDirectory(@"DH1.TXT")` | E_NOT_A_DIR (-43) | File/dir type checked |
| Invalid handle | `readDirectoryHandle(-1)` | Returns 0 | Negative handle rejected |
| File handle to readDirHandle | Use file handle with readDirectoryHandle | Returns 0 | Handle type checked |
| closeDirectoryHandle(-1) | Close invalid | No crash | Graceful error handling |

**Group 4: Handle Pool Interaction** (4 tests)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| 5 files + 1 dir = full pool | Open 5 files + 1 dir, try 7th | E_TOO_MANY_FILES (-90) | Dir handles share pool |
| Multiple dir handles | 2 openDirectory() calls | Both valid, different | Concurrent enumeration |
| File + dir coexist | Open file + open dir | Both usable | Mixed handle types |
| Restart requires close+reopen | Partial read, close, reopen | Starts from beginning | No restart API |

**Group 5: Path Handling** (4 tests)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| openDirectory("/") | Root path | Entries found | Root enumeration via path |
| Absolute path | openDirectory("/DHTDIR1") | Entries found | Absolute path works |
| After changeDirectory | Change to subdir, openDirectory(".") | Reflects new CWD | CWD-relative enumeration |
| openDirectory doesn't change CWD | Open DHTDIR1, verify still at root | CWD unchanged | Read-only operation |

---

### 4.13 SD_RT_volume_tests.spin2

**Purpose:** Validate volume-level operations — volume label get/set, VBR raw read, syncAllHandles, legacy sync, and setDate timestamp functionality.

**Why we test this:** These APIs affect the filesystem metadata layer. `setVolumeLabel()` modifies both the BPB and root directory label entry. `readVBRRaw()` exposes the boot sector for diagnostics. `syncAllHandles()` is used for safety checkpoints. `setDate()` controls file/directory timestamps. Bugs here cause cross-platform incompatibility or data loss.

**Pragma:** `#pragma exportdef SD_INCLUDE_REGISTERS` (for readVBRRaw)

#### Test Groups

**Group 1: setVolumeLabel** (5 tests)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Set new label | `setVolumeLabel(@"TESTLABEL")` | Returns true | Label write succeeds |
| Read back new label | `volumeLabel()` | Matches "TESTLABEL" | Label persisted in memory |
| Max length (11 chars) | `setVolumeLabel(@"12345678901")` | Returns true | Full 11-char label works |
| Persists through remount | Unmount, remount, read label | Matches "12345678901" | Written to card, not just cached |
| Restore original | `setVolumeLabel(@origLabel)` | Returns true | Cleanup works |

**Group 2: readVBRRaw** (4 tests)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Returns valid data | `readVBRRaw(@vbrBuf)` | Returns true | VBR sector read works |
| Boot signature $AA55 | WORD at $1FE | == $AA55 | Valid boot sector |
| Bytes per sector == 512 | WORD at $0B | == 512 | Standard sector size |
| OEM name readable | Bytes at $03 | Printable ASCII | Metadata intact |

**Group 3: syncAllHandles** (4 tests)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| No handles open | `syncAllHandles()` | Returns 0 | Safe with empty pool |
| Single write handle | Write, syncAll | Returns 0, file writable after | Flush without close |
| Multiple write handles | 2 write handles, syncAll | Returns 0 | Batch flush works |
| Mixed read+write | 1 read + 1 write, syncAll | Returns 0 | Only write handles flushed |

**Group 4: sync (legacy)** (2 tests)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Flush legacy write | `sync()` after `writeString()` | Returns true | Legacy API works |
| No file open | `sync()` | Returns true | Safe when no file |

**Group 5: setDate** (5 tests)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Timestamp on new file | Set date, create file | wrtDate/wrtTime match, year=46 | Date encoding correct |
| Midnight Jan 1, 2000 | `setDate(2000,1,1,0,0,0)` | year=20, time=0 | Epoch boundary |
| End-of-day Dec 31 | `setDate(2025,12,31,23,59,58)` | year=45, month=12, hour=23 | Date range boundary |
| V3 createFileNew timestamp | Set date, `createFileNew()` | year=46, month=6 | V3 path uses date |
| Timestamp on new directory | Set date, `newDirectory()` | year=46, month=3 | Directories get timestamps |

---

### 4.14 SD_RT_register_tests.spin2

**Purpose:** Validate CSD register access and derived timeout values — ensuring the raw CSD read works, the version and capacity fields are correct, and timeout values are reasonable.

**Why we test this:** The CSD register controls timing parameters (TRAN_SPEED, read/write timeouts) and reports card capacity. Incorrect parsing produces wrong timeout values (causing command timeouts) or wrong capacity (causing out-of-bounds sector access).

**Pragmas:** `SD_INCLUDE_REGISTERS`, `SD_INCLUDE_RAW`, `SD_INCLUDE_SPEED`

#### Test Groups

**Group 1: readCSDRaw** (6 tests)

| Test | What We Verify | Why |
|------|----------------|-----|
| readCSDRaw() returns data | Returns true, buffer filled | Raw read works |
| CSD version valid (0 or 1) | CSD_STRUCTURE bits | SDSC=0, SDHC/SDXC=1 |
| TRAN_SPEED in range ($32-$5A) | Byte 3 of CSD | $32=25MHz, $5A=50MHz |
| Capacity > 0 | `cardSizeSectors()` | Card has space |
| CSD capacity matches cardSizeSectors() | C_SIZE calculation vs API | Both paths agree |
| Works via initCardOnly path | Unmount, initCardOnly, readCSD | Register access without filesystem |

**Group 2: Timeout Values** (4 tests)

| Test | What We Verify | Why |
|------|----------------|-----|
| getReadTimeout() 50-500ms | Reasonable range | Not too fast or slow |
| getWriteTimeout() 100-1000ms | Reasonable range | Write needs more time |
| Write timeout >= read timeout | writeTimeout >= readTimeout | Spec requirement |
| TRAN_SPEED matches getCardMaxSpeed() | Cross-check CSD byte vs API | Parsing consistency |

---

### 4.15 SD_RT_speed_tests.spin2

**Purpose:** Validate the speed control and CMD6 high-speed mode APIs — SPI frequency management, card speed detection, and high-speed mode switching.

**Why we test this:** The speed API controls the SPI clock frequency and enables 50 MHz high-speed mode via CMD6. Incorrect frequency calculation produces communication failures. CMD6 mode switching is a complex protocol that can leave the card in an inconsistent state if not done correctly.

**Pragmas:** `SD_INCLUDE_SPEED`, `SD_INCLUDE_REGISTERS`

#### Test Groups

**Group 1: Always-Available Speed** (5 tests)

| Test | What We Verify | Why |
|------|----------------|-----|
| getSPIFrequency() ~25MHz after mount | 20-30 MHz range | Default speed correct |
| getCardMaxSpeed() 25M-50M | Valid range | CSD TRAN_SPEED parsed |
| isHighSpeedActive() false at 25MHz | Returns false | Not in HS mode yet |
| setSPISpeed() changes frequency | Set 20MHz, verify | Frequency update works |
| Data integrity at 20MHz | Write+read pattern at 20MHz | No corruption at non-default speed |

**Group 2: CMD6/High-Speed** (5 tests)

| Test | What We Verify | Why |
|------|----------------|-----|
| checkCMD6Support() returns boolean | true or false (not error) | API doesn't crash |
| checkHighSpeedCapability() returns boolean | true or false | Card capability query works |
| attemptHighSpeed() consistent with isHighSpeedActive() | State matches result | No inconsistency |
| Data integrity after HS attempt | Write+read pattern | No corruption from mode switch |
| getSPIFrequency() reflects HS state | >25MHz if HS, <=30MHz if not | Frequency matches mode |

**Group 3: Speed Boundaries** (4 tests)

| Test | What We Verify | Why |
|------|----------------|-----|
| setSPISpeed(400_000) init speed | 300-500 kHz range | Low speed for card init |
| setSPISpeed(25_000_000) standard | 20-30 MHz range | Standard speed restore |
| getReadTimeout() reasonable | 50-500 ms | Timeout from CSD valid |
| getWriteTimeout() reasonable | 100-1000 ms | Write timeout valid |

---

### 4.16 CRC counters (now in SD_RT_crc_validation_tests.spin2)

The read-CRC counters (`getCRCMatchCount()`, `getCRCMismatchCount()`, `getCRCRetryCount()`) are certified by the first test group of `SD_RT_crc_validation_tests.spin2`, before any fault is armed: zero mismatches and retries on a healthy card, one match counted per validated raw read, and the counts readable after `stop()` and restarted at the next card init.

---

### 4.17 SD_RT_coherence_tests.spin2

**Purpose:** Validate that the file layer sees a directory sector that changed behind a listing or a lookup, whether the change was a create, a delete or a raw multi-block write.

**Why we test this:** The driver uses independent sector caches (BUF_DIR, BUF_FAT, BUF_DATA) that can hold the same physical sector. When `createFileNew()` writes a directory entry via BUF_DIR, the BUF_DATA cache may still hold the old copy of that sector. If a directory listing then reads via BUF_DATA, a stale copy hides the new file. A raw `writeSectorsRaw()` of a directory sector is the same hazard from outside the file layer: the contract says a raw write can change any sector and does not yet say that the file layer then sees the change, which the third test asserts.

**How every test is built so that a stale cache can be seen.** The directory is a fresh one, so its first sector holds `.`, `..` and the entries made in it, and the listing and the lookup both read from that sector. The entry's place is found raw (`isp_rt_filemap`) before the call under test is judged, so the test names the sector a stale copy would be served from. What a listing shows is judged by name against what the raw sector holds, never by a count.

#### Test Groups

**Group 1: A listing is current after the directory changes** (2 tests)

`COHDIR` is made in the root and entered; `COHA.TXT` is created in it and its entry is found raw in the directory's first sector. The directory is listed once to prime the cache.

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Dir-Create-Dir shows new file (cache invalidation) | `createFileNew()`, `openDirectory()` + enumerate | `COHB.TXT`'s entry is in the primed sector (raw); the second listing lists `COHB.TXT` and still lists `COHA.TXT`; the enumeration ends with `E_FILE_NOT_FOUND` | A create must not leave the listing's copy of the sector stale |
| Dir after delete shows correct count | `deleteFile()`, `openDirectory()` + enumerate | `COHA.TXT` has no live entry (raw); the listing no longer lists it and still lists `COHB.TXT` | A delete must show in the next listing |

**Group 2: Raw multi-block write of a directory sector is seen by the file layer** (1 test)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| CMD25 rewrite of a directory entry's sector: the new name opens and the old name is gone | `openFileRead()`, `writeSectorsRaw()` | A priming open finds the file; the entry's sector is rewritten with the name changed; the new name opens and the old name returns `E_FILE_NOT_FOUND` | A multi-block write that invalidates no cache tier leaves the directory cache serving the pre-rename sector |

The suite deletes everything it made at the start and at the end. It declares five tests (the worker's cog, the two listing tests, the rewrite and the closing test) and no card-dependent test.

### 4.17a Suites that exist for a build arm or a tier

These suites are named here with what each proves; a count cell in the tables above reads `-` until a transcript supplies it.

**SD_RT_smoke_tests.spin2.** What every build of the driver must do, whatever feature flags it carries. It names no `SD_INCLUDE_*` flag: the build line gives it the flags under test, and a build with none is the core driver. It writes a three-sector file through the handle API and compares every byte of the read-back with the run's nonce pattern, unmounts and mounts, reads the last sector, deletes the file and checks the driver then reports it missing. With the raw tier in the build it also reads the file's sectors raw through its own FAT chain; that test and the oracle's declaration are left out of every other build, and the suite declares one test fewer there. It uses no fault injection, so it compiles and runs with `SD_INCLUDE_STACK_CHECK` present or absent. `run_regression.sh --flags <set>` builds it with the set's flag.

**SD_RT_hs_integrity_tests.spin2.** Data integrity in verified high-speed mode: raw single- and multi-block writes and reads, one file across several clusters, four files at once (two in a subdirectory), async write and read, three helper cogs writing while the suite cog reads, and async and blocking calls interleaved across cogs. The judge is the default rate: data written at high speed is read back after the card has left high speed, by raw reads and by the file-map oracle; data read at high speed was placed at the default rate and raw-verified there first. Every high-speed test enters high speed with `attemptHighSpeed()` and asserts `isHighSpeedActive()` and `getSPIFrequency() == RT_HS_HZ` before and after its I/O, that the read CRC mismatch, read CRC retry and write CRC re-send counts did not move, and that nothing outside the test's own entries changed (the first FAT sectors of both FATs, the root, the subdirectory, FSInfo and the sectors either side of the scratch region). Test 2 asks the card table, never the driver's own probe, whether the card switches to high speed: on a card that does, a failed negotiation fails the test; on a card that does not, the decline is asserted and tests 4 to 13 are NOT RUN; on a card the table does not hold, tests 2 and 4 to 13 are NOT RUN. A known answer opens and closes the window (tests 3 and 14): two seeds differ at every byte, the comparator finds an exact fill and a flipped byte, a scratch sector written with one seed and then another reads back the second, and the clock and the default rate are the ones the build asked for. It prints `instrument ok` or `instrument BROKEN: <first failing check>`; built with `-D HSI_MUTATE` the media check expects the stale seed and must print `instrument BROKEN: media known answer`. It writes a 256-sector scratch region in the volume's highest clusters, which FAT1 must show free first, and a never-format card fails its setup and is not written.

**SD_RT_write_read_seek_tests.spin2 (tier 2).** What one handle does when calls of more than one silo are interleaved on it, each judged by the handle's own answers and by raw sector reads: a cross-boundary in-place overwrite follows the chain (a three-cluster file with its first two clusters overwritten, so a boundary advance that orphans the tail shows), `writeHandle()` overwriting in place stops with `E_BAD_CHAIN` at a link of 0, a link of 1, the bad-cluster mark and a link past the volume, each planted in FAT1 raw, and a write left unsynced in the handle's buffer survives a seek to 0 and a read-back on the same handle. The single-silo versions of the read and seek cases belong to the read/write and seek suites.

**SD_RT_mount_interaction_tests.spin2 (tier 2).** What the card init leaves behind that mount() reads, and what a mount does to a session already open: an exhausted SPI-ceiling probe leaves no rejected bytes cached for mount(); after a high-speed attempt, unmount() and mount() leave high speed off and the card usable; a double mount keeps an open file handle and the working directory; FSInfo trust across a session (a count above the volume's clusters and a bad trail signature are unknown and left alone, a count the session takes out of range is written as unknown); and a root directory away from cluster 2 serves listing, file and directory operations, after which the card is restored. The card's identity is read raw from its CID, and the card table says what each card-dependent test expects; for a card it holds no answer for, that test is NOT RUN. The suite puts FAT[1] of both FATs and the FSInfo sector back at its end.

---

### 4.18 Supplementary Tests (not in core count)

#### SD_RT_error_handling_tests.spin2

Focused testing of error conditions and edge cases:
- `readHandle(99)` returns E_INVALID_HANDLE
- Read past EOF returns partial data then 0
- `newDirectory()` on existing directory returns false
- `changeDirectory()` to non-existent directory returns false
- Handle slot reuse after close
- Same file open for write AND read simultaneously
- `writeHandle()` on read-only handle returns E_WRONG_HANDLE_KIND
- `tellHandle()`, `fileSizeHandle()`, `eofHandle()`, `syncHandle()` on dir handle return E_NOT_A_DIR_HANDLE

#### SD_RT_error_injection_tests.spin2

The suite that certifies the v1.7.0 error-reporting work, and the one that needs the
most explanation — because unlike every other suite here, **it makes the driver fail on
purpose.**

**Why it exists.** The v1.7.0 audit found 24 places where the driver detected a failure
and discarded it. Every one of those was, by definition, invisible to a test that only
exercises the success path: the code *ran*, it just threw the answer away. Proving a
fix therefore requires manufacturing the failure. That is what `SD_INCLUDE_TEST_HOOKS`
is for — `setTestFailSector()`, `setTestFailWriteAfter()`, `setTestMaxClusters()`,
`getTestWriteCallCount()`, `clearTestErrors()`. The hooks are enabled by
`SD_INCLUDE_ALL` and deliberately **not** by `SD_INCLUDE_DEBUG`, so a consumer who
wants diagnostics cannot accidentally build fault injection into a shipping product.

**The instrument must be trustworthy before its readings are.** The first four groups
test the injector itself, not the driver:

| Group | What it proves about the harness |
|---|---|
| Disarmed Behavior | With nothing armed, nothing fails — no injector residue leaks into other groups |
| Targeted Read Failure | A named LBA fails on read, and only that LBA |
| Targeted Write Failure | A named LBA fails on write, and only that LBA |
| Arming Precision | `setTestFailWriteAfter(n)` fires on the nth write and not the n±1th; one-shot arms stay one-shot; sticky arms stay sticky; `clearTestErrors()` really disarms |

Only then do the remaining groups turn the injector on the driver:

| Group | The reporting hole it closes |
|---|---|
| Primitive Failure Reporting | `readSector`/`writeSector` failures surface as specific codes, not as a generic false |
| Tier-1 Silent Corruption Paths | The A2–A10 family: allocation, delete, directory create, rename and move each check every metadata write, so a half-completed operation leaves the recoverable state and says so |
| Search Failure Is Not Not-Found | B1 — a failed directory read is distinguishable from a genuine miss, and the create-path existence check fails **closed** rather than writing a second entry |
| Short Count Is Not End Of File | C1/C2 — a read that stops early reports why via `handleError()`, so 0 from `readHandle()` means end of file and nothing else |
| A Background Flush Failure Reaches Somebody | A6 — the idle auto-flush has no caller to return to, so its failure is retained for `lastFlushError()`. These tests are slow by nature: they wait out real 200 ms idle windows |
| Operations That Could Not Fail, Now Can | `sync()`, `freeSpace()` and `stop()` propagate status where they previously could only report success |
| Directory Extend Reports The True Code | S11 — an I/O failure while growing a directory reports `E_IO_ERROR`, not `E_DISK_FULL` |

**What a failure in this suite means.** A red here is ambiguous in a way other suites'
reds are not: it can mean the driver stopped reporting an error, *or* that the injector
failed to arm the failure in the first place. The first four groups exist to
disambiguate — if they are green, the instrument is sound and a later red is the
driver's. Two tests in this suite were themselves defective on their first bench run
(they armed a failure at a point the driver never reaches), which is exactly the trap
this ordering is designed to expose.

#### SD_RT_cogcwd_tests.spin2

Per-cog working directory isolation. The driver maintains `cog_dir_sec[8]` — one CWD sector per cog. These tests launch a second cog and verify that `changeDirectory()` on one cog does not affect another cog's CWD.

| Test | What We Verify | Why |
|------|----------------|-----|
| Two cogs in different directories see different files | CWD array isolation | Proves per-cog indexing works |
| One cog's cd doesn't affect another | Cross-cog independence | Detects M-B3 (wrong index) and M-D3 (wrong init) mutations |
| Both cogs create files in own CWD | Write isolation | Cross-verified by reading from each cog's directory |
| CWD survives repeated file operations | Stability | cog_dir_sec not corrupted by open/close cycles |
| CWD isolation when one cog resets to root | Partial reset | cd "/" on cog A doesn't affect cog B |

#### SD_RT_stress_tests.spin2

Sustained concurrent load testing. Multiple cogs issue rapid file operations simultaneously to stress the worker's first-come, first-served queue and handle management.

| Test | What We Verify | Why |
|------|----------------|-----|
| Reader integrity during concurrent writing | Data not garbled under contention | Lock serializes reads and writes correctly |
| Writer integrity verification post-read | Written data survives concurrent reads | No read-side mutation of write buffers |
| Both cogs reading same file simultaneously | Multi-reader safety | Handle-based API allows concurrent readers |
| Rapid open/close cycles under contention | No handle leak or deadlock | Stress test for handle pool and lock release |

#### SD_RT_timestamp_tests.spin2

Live clock timestamps via setDate/getDate and FAT32 directory entry verification.

| Test | What We Verify | Why |
|------|----------------|-----|
| setDate creates correct timestamp | Packed FAT date/time in directory entry matches | The clock's packed stamp has the correct bit layout |
| Mod timestamp updated on close | WrtDate/WrtTime equal the clock set before the close, not the one at create | Close path writes timestamp to directory entry |
| Timestamps advance over time | File B later than file A (5s apart) | The clock advances in real time (stored in FAT's 2-second units) |
| Timestamp fields are valid ranges | Year/month/day in plausible ranges | No overflow or adjacent-field corruption in the packed stamp |
| getDate round-trip matches setDate | All 6 fields match after set+get | The queued setDate and the packed stamp round-trip correctly |
| getDate advances after 5 seconds | Time-of-day increases by 4 to 6 s | The worker's clock keeps counting between commands |

The timestamp suite also holds the clock tests that need a file system: the calendar carries and the clamp at 2107, the clock as session state, setDate's exact count of a wait behind other commands, the clock across commands that hold the worker for more than a counter wrap, and a getDate() made while setDate() writes the clock.

#### SD_RT_clock_start_tests.spin2

The clock's start and the sleeping idle worker, with no directory entry read. Under simulated erratum E3 it judges the larger of the starter's and the worker's 64-bit readings, the settle rule and its measured shift, and the rollover straddle; for the idle worker it judges the wake rate, the wake latency and the absence of a lost wake-up. Two tests run erratum E3 for real: a getDate() from a cog newly started in an idle group, and a card busy wait held across the closing rollover of an idle cog group of four (the worker started alone in cogs 4-7 whose group missed a rollover). Its run is long (a counter wrap is 13.42 s at 320 MHz) and its limit is 600 s.

#### SD_RT_async_tests.spin2

Non-blocking file I/O via `SD_INCLUDE_ASYNC` conditional compilation. Tests the two-phase start/getResult protocol.

| Test | What We Verify | Why |
|------|----------------|-----|
| Async read matches blocking read | startReadHandle + getResult == readHandle | Async path produces identical data |
| Async write verified by blocking read | startWriteHandle data readable afterward | Write-through correct, lock released properly |
| isComplete transitions FALSE to TRUE | Poll returns FALSE (or TRUE immediately on fast cards), then TRUE | Completion detection works |
| cancelAsync releases lock for next op | Cancel + subsequent blocking read succeeds | Lock properly released by cancelAsync |
| Async + blocking interleave from 2nd cog | Main async + helper blocking both succeed | Lock serializes async and blocking callers |
| Double start returns E_ASYNC_BUSY | Second start without getResult returns -95 | Prevents double-lock acquisition |

#### SD_card_info_tests.spin2 *(diagnostic-tests/)*

Certification test for struct-based register access — verifies that `sd.cid_t` and `sd.scr_t` struct fields match raw byte access at the same offsets. Tests both unmounted (`initCardOnly`) and mounted paths. Also tests OCR, card size, SPI frequency, MBR read, and ACMD13 SD Status decode (speed class, UHS grade, video class).

---

## 5. API Coverage Matrix

This matrix maps every public driver API method to the test file(s) that exercise it.

### 5.1 Lifecycle & Mount

| API Method | mount | file_ops | rw | dir | seek | mcog | mhand | mblk | raw | fmt | coh | Notes |
|------------|:-----:|:--------:|:--:|:---:|:----:|:----:|:-----:|:----:|:---:|:---:|:---:|-------|
| `start()` | **Y** | | | | | **Y** | | | | | **Y** | Singleton verified in mount+mcog |
| `mount()` | **Y** | **Y** | **Y** | **Y** | **Y** | **Y** | **Y** | | | **Y** | **Y** | Every filesystem test |
| `unmount()` | **Y** | | | | | | | | | | | Only mount_tests |
| `initCardOnly()` | | | | | | | | | **Y** | **Y** | | Raw-mode tests |
| `error()` | **Y** | | | | | **Y** | | | | | | Pre-mount + per-cog |

### 5.2 Legacy File Operations

| API Method | mount | file_ops | rw | dir | seek | mcog | mhand | coh | Notes |
|------------|:-----:|:--------:|:--:|:---:|:----:|:----:|:-----:|:---:|-------|
| `openFile()` | **Y** | **Y** | **Y** | | **Y** | **Y** | | | Multiple test files |
| `newFile()` | **Y** | **Y** | **Y** | **Y** | **Y** | | | | File creation path |
| `closeFile()` | | **Y** | **Y** | | **Y** | **Y** | | | Close + flush |
| `read()` | | **Y** | **Y** | | **Y** | **Y** | | | Core read path |
| `write()` | | **Y** | **Y** | | **Y** | | | | Core write path |
| `readByte()` | | | | | **Y** | | | | Direct position read |
| `writeByte()` | | | **Y** | | | | | | Single byte write |
| `writeString()` | | | **Y** | | | | | | String write |
| `seek()` | | | | | **Y** | | | | Core seek path |
| `fileSize()` | | **Y** | **Y** | | **Y** | | | | Size verification |
| `deleteFile()` | | **Y** | | **Y** | | | | **Y** | File removal (incl. subdir) |
| `rename()` | | **Y** | | | | | | | Name change |
| `moveFile()` | | **Y** | | | | | | | Cross-directory move |

### 5.3 V3 Handle-Based Operations

| API Method | file_ops | rw | mhand | err | vol | coh | Notes |
|------------|:--------:|:--:|:-----:|:---:|:---:|:---:|-------|
| `openFileRead()` | | **Y** | **Y** | **Y** | | **Y** | Multiple readers; the lookup after a raw rewrite |
| `openFileWrite()` | | | **Y** | **Y** | | | Single-writer policy |
| `createFileNew()` | **Y** | **Y** | **Y** | **Y** | **Y** | **Y** | V3 creation (incl. in a subdir) |
| `closeFileHandle()` | **Y** | **Y** | **Y** | **Y** | **Y** | **Y** | Handle close + flush |
| `readHandle()` | | **Y** | **Y** | **Y** | | | Handle-based read |
| `writeHandle()` | **Y** | **Y** | **Y** | **Y** | **Y** | **Y** | Handle-based write |
| `seekHandle()` | | **Y** | **Y** | | | | Handle-based seek |
| `tellHandle()` | | | **Y** | | | | Position query |
| `eofHandle()` | | | **Y** | | | | EOF detection |
| `fileSizeHandle()` | | **Y** | **Y** | | | | Size via handle |
| `syncHandle()` | | | **Y** | | | | Flush without close |
| `syncAllHandles()` | | | | | **Y** | | Bulk flush all write handles |

### 5.4 Directory Operations

| API Method | dir | mhand | err | dirh | vol | coh | Notes |
|------------|:---:|:-----:|:---:|:----:|:---:|:---:|-------|
| `newDirectory()` | **Y** | | **Y** | | **Y** | **Y** | Directory creation |
| `changeDirectory()` | **Y** | | **Y** | **Y** | | **Y** | Navigation |
| `readDirectory()` | **Y** | | | | **Y** | | Legacy enumeration |
| `openDirectory()` | | | | **Y** | | **Y** | V3 handle enum (coh: a listing after a create or a delete) |
| `readDirectoryHandle()` | | | | **Y** | | **Y** | V3 entry iteration |
| `closeDirectoryHandle()` | | | | **Y** | | **Y** | V3 handle release |

### 5.5 Card Info

| API Method | mount | card_info | vol | reg | Notes |
|------------|:-----:|:---------:|:---:|:---:|-------|
| `cardSizeSectors()` | **Y** | **Y** | | **Y** | Size in sectors |
| `volumeLabel()` | **Y** | | **Y** | | Label string |
| `setVolumeLabel()` | | | **Y** | | Set volume label |
| `freeSpace()` | **Y** | | | | Free sector count |
| `getSPIFrequency()` | **Y** | **Y** | | | SPI clock readback |
| `getManufacturerID()` | | **Y** | | | CID.MID |
| `getOCR()` | | **Y** | | | OCR register |

### 5.6 Register Access [SD_INCLUDE_REGISTERS]

| API Method | card_info | reg | vol | Notes |
|------------|:---------:|:---:|:---:|-------|
| `readCIDRaw()` | **Y** | | | CID into struct |
| `readCSDRaw()` | | **Y** | | CSD register access |
| `readSCRRaw()` | **Y** | | | SCR into struct |
| `readSDStatusRaw()` | **Y** | | | ACMD13 64-byte status |
| `readVBRRaw()` | | | **Y** | Volume Boot Record read |

### 5.7 Raw Sector Operations [SD_INCLUDE_RAW]

| API Method | mblk | raw | fmt | coh | Notes |
|------------|:----:|:---:|:---:|:---:|-------|
| `readSectorRaw()` | **Y** | **Y** | **Y** | **Y** | Single sector read |
| `writeSectorRaw()` | **Y** | **Y** | | | Single sector write |
| `readSectorsRaw()` | **Y** | | | | Multi-block read (CMD18) |
| `writeSectorsRaw()` | **Y** | | | **Y** | Multi-block write (CMD25) |

### 5.8 Speed & High-Speed Mode [SD_INCLUDE_SPEED]

| API Method | speed | reg | Notes |
|------------|:-----:|:---:|-------|
| `attemptHighSpeed()` | **Y** | | HS mode switch with verification |
| `setSPISpeed()` | **Y** | | Frequency change + data integrity check |
| `getSPIFrequency()` | **Y** | | Tested in mount, card_info, speed |
| `getCardMaxSpeed()` | **Y** | **Y** | CSD TRAN_SPEED cross-check |
| `isHighSpeedActive()` | **Y** | | HS state query |
| `checkCMD6Support()` | **Y** | | CMD6 availability check |
| `checkHighSpeedCapability()` | **Y** | | HS capability query |
| `getReadTimeout()` | **Y** | **Y** | Timeout from CSD |
| `getWriteTimeout()` | **Y** | **Y** | Timeout from CSD |

### 5.9 State Management

| API Method | vol | Notes |
|------------|:---:|-------|
| `setDate()` | **Y** | Timestamp on files and directories |
| `sync()` | **Y** | Legacy flush API |
| `syncDirCache()` | **Y** | Used implicitly in file_ops, dir tests |

### 5.10 Diagnostic Methods [SD_INCLUDE_DEBUG]

| API Method | crc | Notes |
|------------|:---:|-------|
| `getLastCMD13()` | **Y** | R2 status response |
| `getLastCMD13Error()` | **Y** | Last non-zero error |
| `getLastReceivedCRC()` | **Y** | CRC from card |
| `getLastCalculatedCRC()` | **Y** | CRC computed locally |
| `getLastSentCRC()` | **Y** | CRC sent to card |
| `getCRCMatchCount()` | **Y** | Successful matches |
| `getCRCMismatchCount()` | **Y** | Failed matches |
| `getCRCRetryCount()` | **Y** | Retry count |
| `setCRCValidation()` | **Y** | Enable/disable toggle |
| `getWriteDiag()` | | Debug-only; tested manually |
| `debugDumpRootDir()` | | Debug utility — not testable |
| `debugZeroRootSector()` | | `SD_INCLUDE_TEST_HOOKS`; deliberately not called by any suite (zeroes one sector, leaks chains) |

---

## 6. Coverage Gap Analysis

### 6.1 Critical Gaps — RESOLVED

All critical gaps identified in the original analysis have been addressed:

| Gap | Resolution | Test File |
|-----|-----------|-----------|
| **V3 Directory Handle API** | ~22 tests covering enumeration, handle limits, error cases, path handling | `SD_RT_dirhandle_tests.spin2` |
| **syncAllHandles()** | 4 tests: no handles, single write, multiple writes, mixed read/write | `SD_RT_volume_tests.spin2` |
| **setVolumeLabel()** | 5 tests: set, read back, max length, persist through remount, restore | `SD_RT_volume_tests.spin2` |
| **readCSDRaw()** | 6 tests: raw read, version, TRAN_SPEED, capacity, cross-check, initCardOnly path | `SD_RT_register_tests.spin2` |
| **readVBRRaw()** | 4 tests: read, boot signature, bytes-per-sector, OEM name | `SD_RT_volume_tests.spin2` |

### 6.2 Important Gaps — RESOLVED

| Gap | Resolution | Test File |
|-----|-----------|-----------|
| **Speed/CMD6 API** | ~14 tests: frequency get/set, CMD6 query, HS mode, data integrity, boundaries | `SD_RT_speed_tests.spin2` |
| **setDate()** | 5 tests: timestamp on file, epoch boundary, end-of-day, V3 path, directory | `SD_RT_volume_tests.spin2` |
| **sync() (legacy)** | 2 tests: flush legacy write, no file open | `SD_RT_volume_tests.spin2` |
| **CRC diagnostic API** | CRC counters: healthy-card zeros, one match per raw read, readable after stop() | `SD_RT_crc_validation_tests.spin2` |
| **Large file multi-cluster** | 9 tests: 128KB, 256KB, seek across clusters, backward seek, delete reclaims | `SD_RT_read_write_tests.spin2` |

### 6.3 v1.4.0 Gaps — RESOLVED

| Gap | Resolution | Test File |
|-----|-----------|-----------|
| **Per-cog CWD isolation** | 5 tests: multi-cog CWD independence, cd isolation, create-in-own-CWD | `SD_RT_cogcwd_tests.spin2` |
| **Concurrent stress** | 4 tests: reader/writer integrity, multi-reader, rapid open/close | `SD_RT_stress_tests.spin2` |
| **Live timestamps** | 6 tests: setDate/getDate round-trip, clock advance, directory entry verification | `SD_RT_timestamp_tests.spin2` |
| **Non-blocking async I/O** | 6 tests: async read/write, isComplete, cancelAsync, multi-cog interleave, E_ASYNC_BUSY | `SD_RT_async_tests.spin2` |

### 6.4 Remaining Low Priority Gaps

| Gap | Missing Coverage | Notes |
|-----|-----------------|-------|
| **getWriteDiag()** | Write operation diagnostic | Debug-only; tested manually during development |
| **Long Filename (LFN) support** | Driver doesn't support LFN | Not a gap — feature not implemented |
| **File attributes (read-only, hidden)** | `attributes()` partially tested | Low priority — 8.3 FAT32 attributes rarely used on embedded |

### 6.5 Structural Gaps

| Area | Current State | Improvement |
|------|---------------|-------------|
| **Error recovery** | Recovery tests added (`SD_RT_recovery_tests.spin2`) covering remount after CRC errors and handle isolation | Mostly resolved — could add more forced-error scenarios |
| **Concurrent write safety** | Multi-handle tests verify single-writer policy, but don't test what happens if policy is bypassed | Low risk — policy is enforced at API level |
| **Card ejection** | No hot-plug testing | Hardware-dependent; manual test only |
| **Filesystem corruption tolerance** | No tests for mounting a corrupted card | Could add test: write corrupt VBR, verify mount fails gracefully |

---

## 7. Certification Record

**Per-suite counts live in §3.1 and are not repeated here.** They were duplicated in
this section until 2026-08-12, and the copy drifted five months behind the original —
this section now records only what §3.1 cannot: which hardware the suite was certified
against, and when.

### v1.7.0 — certified 2026-08-12

Two full sweeps, 27 suites including format, run by `tools/run_regression.sh
--include-format`, each preceded by a sweep-start `fsck` and closed by a structural
audit. Zero infrastructure retries on either run.

| Card | Serial | Geometry our formatter selects | Result |
|---|---|---|---|
| SharedOEM/Gigastone SDHC 7 GB | `$0001_B9D5` | 8 sectors/cluster (4 KB) | **574 pass / 0 fail**, closing audit 23/23 |
| Gigastone ASTC SDXC 58 GB | `$0000_0F14` | 64 sectors/cluster (32 KB) | **574 pass / 0 fail**, closing audit 23/23 |

**Why this pairing.** The cluster geometry recorded in a card catalog is the *factory*
format, which a regression run destroys on its first reformat. What actually runs is
whatever the formatter's capacity table selects. These two cards run at 8 and 64
sectors per cluster — an 8x cluster-size spread and roughly 4x cluster count, crossing
the SDHC/SDXC boundary and two spec generations. That matters because the suite
exercises cluster-boundary arithmetic: `writeAdvanceCluster`, `readNextSector`'s
boundary advance, `allocateCluster`'s FAT sector math, `freeClusterChain`, and the fsck
chain walk. Large clusters cross boundaries 8x less often against a 4x smaller FAT, so
a defect that hides at one geometry is likely to show at the other. A failure appearing
on one card and not the other is the highest-value signal this pairing can produce and
is diagnosed as geometry-dependent, never retried.

Worker-stack watermark on both sweeps: **122 of 512 longs**, peaking in
`SD_RT_defrag_tests` — identical on both cards, which is what sized the shipped
`STACK_SIZE` of 160.

### Release-configuration confirmation — 2026-08-13

Both sweeps above ran the *measurement* build at `STACK_SIZE = 512`, which is a
different DAT layout from the build that ships at 160. A third sweep therefore ran the
release configuration itself, on the Gigastone 64GB (`$0000_0F14`): **574 pass / 0 fail
across all 27 suites**, closing audit clean, 461 s, zero infrastructure retries.
Transcript `shakedown_SN0000-0F14_260813-release-stack.txt`.

Paired with it, the write-path layout-invariance acceptance test
(`diagnostic-tests/SD_buffer_alignment_sweep.spin2`): the streamer's hub buffer swept
through all eight long-aligned positions on both the write and read paths, **32 of 32
points correct**.

---

## 8. Running the Tests

All tests run from the `tools/` directory:

```bash
cd /path/to/P2-uSD-FAT32-FS/tools

# Core filesystem tests
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_file_ops_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_read_write_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_directory_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_seek_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_multicog_tests.spin2 -t 120
./run_test.sh ../src/regression-tests/SD_RT_multihandle_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_multiblock_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_raw_sector_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_coherence_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_mount_interaction_tests.spin2 -t 360
./run_test.sh ../src/regression-tests/SD_RT_smoke_tests.spin2 -t 120
./run_test.sh ../src/regression-tests/SD_RT_hs_integrity_tests.spin2 -t 540
./run_test.sh ../src/regression-tests/SD_RT_write_read_seek_tests.spin2 -t 120

# Extended coverage tests
./run_test.sh ../src/regression-tests/SD_RT_dirhandle_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_volume_tests.spin2 -t 180
./run_test.sh ../src/regression-tests/SD_RT_register_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_speed_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_error_handling_tests.spin2

# CRC error injection and recovery tests
./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_recovery_tests.spin2

# Infrastructure tests
./run_test.sh ../src/regression-tests/SD_RT_fifo_tests.spin2

# Multi-cog isolation and stress tests
./run_test.sh ../src/regression-tests/SD_RT_cogcwd_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_stress_tests.spin2

# Timestamp and async I/O tests
./run_test.sh ../src/regression-tests/SD_RT_timestamp_tests.spin2 -t 600
./run_test.sh ../src/regression-tests/SD_RT_clock_start_tests.spin2 -t 600
./run_test.sh ../src/regression-tests/SD_RT_async_tests.spin2 -t 120

# Defrag tests
./run_test.sh ../src/regression-tests/SD_RT_defrag_tests.spin2 -t 120

# Format test (WARNING: erases card!)
./run_test.sh ../src/regression-tests/SD_RT_format_tests.spin2 -t 210

# Diagnostic tests (in diagnostic-tests/, not part of regression suite)
./run_test.sh ../diagnostic-tests/SD_card_info_tests.spin2
./run_test.sh ../diagnostic-tests/SD_freq_sweep_tests.spin2
./run_test.sh ../diagnostic-tests/SD_spi_limit_test.spin2
```

The shipped programs (characterizer, benchmark, demo shell and the four examples) are run and judged by markers with `tools/run_shipped_programs.sh` (`--card-is-scratch` for a bench run; `--list`, `--build-only`, `--judge` and `--self-test` need no card). The demo shell is built with `-D SHELL_SELFTEST`, which feeds a fixed script to its parser and dispatcher; the serial input path is not exercised.

**Requirements:**
- P2 Edge board connected via PropPlug USB
- SD card inserted in P2 Edge SD slot
- `pnut-ts` and `pnut-term-ts` installed and on PATH
- Format tests require a disposable card (all data erased)
- Multicog tests need `-t 120` (2-minute timeout for worker cog synchronization)

---

*Document updated: 2026-04-01*
*Based on: micro_sd_fat32_fs.spin2 (100+ public methods, 46 worker cog commands)*
*Test suite: 27 test files, 574 assertions — all verified passing on hardware*
