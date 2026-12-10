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
| `recordPass()` / `recordFail()` | Manual pass/fail for tests that verify implicitly: a bare score, marked `[bare]` and counted (see 2.4) |
| `setCheckCountPerTest(n)` | Configure sub-test grouping divisor, before the test's checks begin |
| `ShowTestEndCounts(stackDepth, stackSizeLongs)` | Print the final summary with pass/fail totals; the two values are the worker's stack watermark and size (0, 0 for a suite with no driver) |
| `declareSuite(tests, fixedChecks, pCardDependent)` | Declare, from `go()`, what the suite runs (see 2.4) |
| `declareScores(asserts, bare)` | Declare, beside `declareSuite()`, the single scores of the tests that are not card-dependent (see 2.4) |
| `setCheckRecordCount(n)` | Declare that the open test runs `n` records of `setCheckCountPerTest()` checks |
| `endCheckRecord()` | Close one record of the open test; a test of more than one record closes each (see 2.4) |
| `declareListedChecks(test, minChecks, maxChecks, asserts, bare)` | Declare, beside `declareSuite()`, the run of one card-dependent test when it runs (see 2.4) |
| `recordNotRunFor(needs, pReason)` / `skipTestFor(pTitle, needs, pReason)` | Mark the open test (or a test opened for it) NOT RUN for one named capability, a `NEEDS_*` value |
| `notePremiseFor(needs, pName, value)` / `skipTestForPremise(pTitle, needs, pName, value, pReason)` | Print `* PREMISE: test #<n> <token>:<name>=<value>`, what the run found, before a NOT RUN for `needs`, one of `volume`, `card-state`, `clock` or `timing`; the line covers that code only, and the host holds the same binding by the token (see 2.4). A refused code prints the token `unnamed` and covers nothing |
| `recordNotRunForBuild(pSymbol, pReason)` / `skipTestForBuild(pTitle, pSymbol, pReason)` | Mark the open test NOT RUN for `build`, naming the `-D` symbol it needs, which the host holds to the build's recorded `-D` set |
| `recordNotRun(pReason)` | The same naming no capability (`NEEDS_UNNAMED`): only in a suite that declares nothing |
| `noteCard(pName, hasMask, lacksMask)` | State what the card in the socket is known to have and lack, from `isp_rt_cards`, as `needsBit()` masks |
| `requireSetup(bOk, pLabel)` | Score a failed setup step as a failing test |

An empty range (a length of 0 or less) is never a match: `evaluateBufferMatch()`, `bytesEqual()`, `bytesAreZero()`, `verifyBufferPattern()`, `verifyBufferValue()` and `verifyBufferNonce()` all report no match for it, and the fills write nothing. Neither is a buffer compared with itself (`evaluateBufferMatch()` and `bytesEqual()` with equal pointers), nor a string match with a zero pointer on either side. `evaluateRange()` compares signed.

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

**The clock chain.** Every program sets `_CLKFREQ` in its own `CON` from at most one `-D SD_TEST_CLK_<MHz>` symbol (200, 201, 250, 251, 300, 301 or 340; none is 320 MHz). The compiler does not take `_CLKFREQ` from an object constant, so the chain cannot live in `isp_rt_utilities`; the framework holds the hand values for the same symbols instead: `RT_CLKFREQ`, `RT_DEFAULT_HP` (the SPI half-period at the default rate, `ceil(RT_CLKFREQ / 50 MHz)`, at least 4), `RT_DEFAULT_HZ` (`RT_CLKFREQ / (2 * RT_DEFAULT_HP)`, rounded up, for a card whose TRAN_SPEED is 25 MHz) and `RT_HS_HZ` (`RT_CLKFREQ / 8`, rounded up: the half-period is 4 at every clock in verified high-speed mode). They are entered from the driver's formulas and never computed from the driver, so a suite can compare the two. `prepWatchedStack()` runs the check first: it prints `* CLOCK: clkfreq=<Hz> RT_CLKFREQ=<Hz> default_hp=<n> default_hz=<Hz> hs_hz=<Hz>` and, when the running clock differs from `RT_CLKFREQ`, prints `*  CLOCK MISMATCH` and fails a test of its own before any test opens. `ShowTestEndCounts()` prints `* CLOCK END: clkfreq=<Hz> RT_CLKFREQ=<Hz>` and checks again before the totals. Both checks take their two clocks from the same `-D` symbols, so neither sees a binary built without the symbol the runner meant to pass; the host does: `run_test.sh` records the clock it built for and the whole `-D` set (`[SYSTEM] run_test.sh BUILD clock_hz=<Hz> defines=<symbol>,...`, appended at the start of a line after the run, so only the last such line counts and a program cannot print one). The clock is the one a clock symbol asked for. With no symbol, it is the clock the compiler's listing (`pnut-ts -l`, its `CLKFREQ:` line) says the program was built for, so a utility that fixes its own clock and is given no symbol is recorded at that clock; a build whose clock cannot be read is refused before the download. `tools/lib_verdict.sh` holds every `clkfreq=` and `RT_CLKFREQ=` the transcript prints, the tick lines' included, to it (*THE CLOCK* there). A log that names its binary (`BINARY md5=`) and carries no BUILD line fails as clock not recorded, and a whole totals line with no `CLOCK END` line before it fails. A program whose default is not 320 MHz gives itself a symbol with an in-file `#define` ahead of its chain (the benchmark takes `SD_TEST_CLK_300`, an exact 25 MHz SCK at half-period 6, unless the build line names a clock).

**Build arms.** `tools/run_regression.sh` builds the suites other ways through symbols the build line carries: `--user-build` (`RT_USER_BUILD`: no `SD_INCLUDE_STACK_CHECK`), `--flags <set>` (the smoke suite with the named flag alone; the set's feature suites with the set's expanded flag list and `RT_FLAGS_FROM_BUILD`, which makes a feature suite drop its own flag block; a feature suite that does not honor the symbol is owed, and an owed suite makes the set exit non-zero), `--max-open-files 1|8` (`RT_MAX_OPEN_FILES_1` or `_8`; `isp_rt_filemap` follows the same symbols, so one driver image is linked), `--debug-channels` (at most two channels per build) and the whole-sweep knobs `--clock <MHz>` (`SD_TEST_CLK_<MHz>`) and `--hs-always` (`SD_TEST_HS_ALWAYS`, which the driver takes to imply `SD_INCLUDE_SPEED` and `SD_INCLUDE_REGISTERS`; the driver starts every mount in `HS_ALWAYS` and resets it there at unmount). An arm builds the suites that honor it, lists the others with the reason and certifies only its own configuration. The options are described in `README.md` (*Build arms*).

**Cog map.** Every suite launches onto fixed cog ids:

| Cog | Role |
|-----|------|
| 0 | Observer: `go()` launches the suite, watches it, reports and emits `END_SESSION`. It touches no SD hardware |
| 1 | Suite body, started with `cogspin(COG_SUITE, runSuiteBody(), ...)` behind `cogFreeForLaunch()`, which refuses a launch onto a running cog and scores the refusal as a failure (a refusal onto a cog recorded with `noteLeftRunning()` and still running is not scored; the record behind it fails the run at the totals when the run has scored no failure; see *Session end*) |
| 2 | Driver worker, asserted to be on cog 2 |
| 3-7 | The suite's own cogs, helpers and callers alike, from `COG_HELPER_BASE`: the multicog and session suites start callers on cogs 3 to 7, the async suite on 3 to 6 |
| 6 | Also the write watch's cog in an `RT_WATCH` build, which a suite arms past its last test that starts a cog there, and the cog-0 witness's in an `RT_MEM_WATCH` build |
| 7 | Reserved for the bus monitor (`isp_bus_monitor`), compiled idle into every suite and never armed by a suite, so a caller may use it |

`DEBUG_COGS` lists only the cogs that print: the observer, the suite and the helpers that suite starts. The worker and the bus monitor are never in it.

**Session end.** `runSuiteBody()` runs the tests, then calls `unmount()` and a scored `stop()`, so every session ends with the worker halted and both hardware locks returned even when the tests returned early. The closing test asks the hardware which value the driver documents: it reads `cogchk(COG_WORKER)` just before the closing `unmount()`, which returns E_NOT_MOUNTED exactly when no worker is running (a mount refused before a worker started leaves none) and SUCCESS otherwise; `stop()` is expected to return SUCCESS, which the driver's `stop()` documentation gives when no driver was running and, for the stop that ran, as the final unmount's failure or else the hand-back's status (SUCCESS once the closing `unmount()` has run and the card is handed back idle). The driver gives E_NOT_MOUNTED only for a worker that was running before the closing `unmount()` and is gone by the time `stop()` is called (stopped some other way, a COGSTOP or a COGINIT over its cog). So the body reads `bWorkerNow := cogchk(COG_WORKER) <> 0` immediately before `stop()` and expects `(bWorkerRuns AND NOT bWorkerNow) ? E_NOT_MOUNTED : SUCCESS`, where `bWorkerRuns` is the read made before `unmount()`; the expected value is never taken from the status under test. A refused mount is scored once, by `requireSetup()`. Cog 0 then prints the end counts. **The framework holds the cog clause of `stop()`'s contract itself**, since a `stop()` that answered SUCCESS with its worker still running would pass the closing score: `ShowTestEndCounts()` reads every cog but the caller's, the suite cog included (it sets its done flag as its last act and then ends, so one still running at the totals is a fault), and each one still running (the driver's worker, on whatever cog it started, the suite cog, or a cog the suite started and never reaped, guarded or not) fails the run once after `*  COGS STILL RUNNING: cogs <mask> at the totals ...`, which the host reads as a failure too. A program that runs its tests on cog 0 with no observer is read the same way: cogs 1 to 7, so the worker `start()` placed on cog 1, the free partner of the running cog 0, is held. The framework's own diagnostic cogs (the write watch, the cog-0 witness) are left out. A cog recorded with `noteLeftRunning()` is held apart and always named, and the record is a fact about the run: nothing clears it before the totals, whatever the cog does after it. It is exempt only when the run has scored a failure, which the suite is to score for the timeout that made it give the cog up (the framework cannot tell which failure it was): it is then named on a `COG MAP:` line and not scored. In a run that scored none, nothing stands behind the record, so it fails the run once per recorded cog, and a run that records a cog never reads green: a recorded cog still running is named on `*  COGS STILL RUNNING: cogs <mask> at the totals were recorded ...`, and one that has stopped since (on its own, stopped by the suite, or freed and launched again) on `*  COGS LEFT RUNNING: cogs <mask> were recorded ...`. A launch `cogFreeForLaunch()` refuses onto a recorded cog still running is printed and not scored at the refusal; it adds nothing of its own at the totals, where the record is judged. Once a later `cogFreeForLaunch()` finds the recorded cog stopped, a launch there is an ordinary one, and the record stays. A recorded cog still running is scored once; a recorded cog freed and launched again, whose new launch is still running at the totals, fails once for each cause, the record (with no failure scored) and the cog still running. When the observer stopped the suite cog before its end, the cogs still running, and the recorded cogs that have stopped, are named on `COG MAP:` lines and not scored, the stop being scored already. No suite carries code for this. The lock clause is not checked centrally. A declared suite whose `go()` never calls `observeSuiteCog()` fails (`*  EXPECT MISMATCH: the suite was never watched ...`).

**The card probe.** Every suite that declares the driver calls `declareCardProbe()` once, at the top of `runSuiteBody()`, before its second test opens (`README.md`, *The card probe*, holds the rule and the template's call). From then on `startTest()` of test n (n of 2 or more) makes the driver check the card on the wire for test n-1: one CMD13 whose R1 and STATUS must both read `$00`, then one byte that must read `$FF` (`probeCardIdle()`; a card left in `CST_NEEDS_POWER_CYCLE` takes one line sample and no frame). The check follows the state the tests assert (`cardState()`, `getRecoveryCounts()`): a test that leaves the card needing a power cycle on purpose names that with `expectCardProbe(E_CARD_NEEDS_POWER_CYCLE)` before it closes, and the next probe must answer that code; any other test must leave the card idle and ready. A test that is NOT RUN or skipped sent nothing, so the probe after it checks what the test before it left. A probe that finds no session counts as not probed, and the closing `unmount()` and `stop()` test is not probed. The probe is no test and no check, so no declared count moves: the totals print `* CARD PROBE: <p> probed, <f> failed (first after test #<n>: <status> <detail>)` and a failed probe adds one failure to the totals line. A build without `SD_INCLUDE_TEST_HOOKS` has no probe and prints `* CARD PROBE: none build=SD_INCLUDE_TEST_HOOKS`, which the host fails when the build's `-D` set holds the symbol.

**Stack observation.** A line is printed every 5 s while the suite runs, carrying the worker's stack depth, end mark and guard and the suite stack's depth. When the observation ends, `STACK VERDICT` lines close the suite: one for the worker and the suite (`worker=<depth> of <size> end=<..> guard=<..> | suite=<depth> of <size> end=<..>`) and one for each helper-stack array the suite registered through `prepWorkerStacks()`, in registration order (`helpers<n>=<depth> <depth> of <size> end=<intact|BROKEN>`, the depths separated by spaces). Up to four arrays of up to five stacks are kept; a second registration is added beside the first, and one that cannot be kept fails the run. Every stack a suite's own cogs run on is registered there and judged by `reportWorkerStacks()`: an array judged that was never registered (`HELPER STACKS NOT REGISTERED`), a registered array never judged (`HELPER STACKS NOT REPORTED`, with each of its stacks' depth and guard printed; registering an array again clears its judged mark, so it is judged as it is now kept), and a suite that starts cogs through `cogFreeForLaunch()` (cog 2 up) with no array registered each add one failure to the totals, as does each registration that cannot be kept (`HELPER STACKS NOT KEPT`: a count outside 1 to 5, or a fifth array). Each guarded launch is paired with its stack: `cogFreeForLaunch()` clears the cog and `workerStack()` hands out the base, in either order, on the cog that launches, and a cog from cog 2 up started on a base that lies at no stack of a registered array, or with no base handed out, adds one failure too (`HELPER STACKS NOT REGISTERED: cogs <mask> ...`). A launch that skips the guard is in no stack check; it is caught only if it is still running at the totals (see *Session end*) or scores (see *One writer*). A broken worker end mark is scored as `WORKER STACK OVERFLOW`, a broken worker byte guard as a failing test of its own, and a worker watermark that has reached its size as a third, from the worker's own state, so a suite that hands `ShowTestEndCounts()` no stack size still has it scored. A suite that finished with its watched stack still holding the sentinel throughout ran on some other stack, and fails (`SUITE STACK UNUSED`). The worker's figures are present only in suites that build the driver with `SD_INCLUDE_STACK_CHECK`; the template exports it unless the build line names `RT_USER_BUILD` (the user-build arm, which gives `observeSuiteCog()` a 0 in place of the worker state). The observer reads the worker's state on every 50 ms poll, before the worker is seen and after (the driver's getter prints a line when the worker's byte guard is broken, so once a poll finds the guard broken only the ticks read it), and once more after the suite ends, so a worker wiped between two ticks, and restored by a later `start()`, is still named (signature C). It also reads the suite cog itself: a cog that has stopped with its done flag clear is reported at once as `* SUITE COG: STOPPED` with the pending sub-checks discarded and a failing test, instead of being waited on until a timeout.

**One writer.** The ledger the counts live in is read and changed without a lock, which is sound only while the observer (cog 0, outside the suite cog's run) and the suite cog (cog 1) are the only cogs that change it, the suite cog only until it sets its done flag. Every call that changes it checks: a score, a sub-check, a check or record count, a declaration, a NOT RUN mark, a card line and a failure marked on the open test. A change from any other cog, from the suite cog after its done flag, or from the observer while the suite cog is still running with its done flag clear, sets that cog's bit, prints `LEDGER WRITER: cog <n> scored`, and adds one failure per such cog to the totals line, after a `LEDGER WRITERS: cogs <mask> scored ...` line. A lock was not used because it would take a hardware lock from the program and still let a helper score.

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
utils.declareScores(<assertions in those tests>, <bare scores in those tests>)
```

The declaration holds four facts, kept apart.

- **The tests** are every number `startTest()` hands out, NOT RUN tests included (a NOT RUN test keeps its number). The totals line must read exactly that many.
- **The fixed checks** are the sub-checks run in every test that is not on the card-dependent list, added up. They must come to exactly the declared number, so a record missing from, or added to, a test that still balances against its own divisor shows.
- **The single scores** of those tests, by kind. A test scores once: by a sub-check record, by an assertion (one `evaluateSingleValue()`, `evaluateBool()`, `evaluateRange()`, `evaluateNotZero()`, `evaluateStringMatch()`, `evaluateBufferMatch()` or a hex form), or by a bare score (the suite's own `recordPass()` or `recordFail()`). Every score line says its kind: `-> pass [assert]`, `-> FAIL [bare]`, and a record's, or a score the framework makes itself, carries no mark. The assertions and the bare scores must each come to the declared number, so an assertion replaced by a bare `recordPass()` moves both and fails. A declared suite that does not call `declareScores()` fails, printing the counts its run made.
- **The card-dependent list** is a zero-ended list of entries, ascending by test number, of the tests whose run depends on the card in the socket. It is the only place a NOT RUN is accepted: a NOT RUN test off the list fails the suite. The list must leave one test that always runs, so a suite that is NOT RUN throughout cannot pass. The checks and single scores of listed tests are not in the fixed totals, because a card changes how many they run; instead **each listed test that may run declares its run** with `declareListedChecks(test, minChecks, maxChecks, asserts, bare)` (printed `* EXPECT: card-dependent test #<n> runs checks=<min>..<max> asserts=<n> bare=<n>`), and a listed test that runs fails when it has none, when its sub-checks fall outside the range, or when its assertions or bare scores differ. **An entry names what its NOT RUN stands for**: it is the test number plus a `NEEDS_*` value (`12 + utils.NEEDS_CMD23`), or two for a test that carries one or the other from call to call (`10 + utils.NEEDS_CMD_CRC + (utils.NEEDS_DATA_CRC << utils.NEEDS_ALT_SHIFT)`, printed `needs=cmd-crc,data-crc`), and the NOT RUN is marked with `recordNotRunFor()` (or `skipTestFor()`) carrying one of them, which prints `NOT RUN NEEDS: test #<n> <token>` under it. A bare test number is refused, and a NOT RUN that carries another value, or none, fails; so does one for a capability the card line says the card has. The card line comes from `noteCard()`, called with the card table's answers (`isp_rt_cards`): `* CARD: name=<name>`, then `* CARD: has=<token>` or `* CARD: lacks=<token>` for each of `card-known`, `cmd-crc`, `data-crc`, `cmd23` and `high-speed` the table states; a call that contradicts an earlier one is refused. A NOT RUN of one of those five in a run that states no card line at all fails on both sides; a card the table does not know is stated with two empty masks, which names it and none of its codes. **A NOT RUN of a token that is not the card's own states its premise first, in the same test**: `build` through `recordNotRunForBuild()`, which prints `* PREMISE: test #<n> build=<symbol>` and is failed by the host when the build's recorded `-D` set holds that symbol (or none is recorded; the set is the `-D` symbols `run_test.sh` passed, so a symbol a suite defines in its own source is not judged); `held-cog` through `recordNotRunForHeldCog(cog, reason)`, which the framework refuses unless its build holds that cog for its own use and the cog is running, and which prints `* PREMISE: test #<n> held-cog=<symbol> cog=<n>`, failed by the host unless the recorded `-D` set holds that symbol (RT_WATCH or RT_MEM_WATCH); `volume`, `card-state`, `clock` and `timing` after `notePremiseFor(needs, pName, value)`, which prints `* PREMISE: test #<n> <token>:<name>=<value>` and covers only the code `needs` names, so a line for the clock stands before no NOT RUN for timing; a test whose NOT RUN may carry either of two codes prints a line for each it may carry. A line for one of the card's own codes is printed as evidence and covers nothing (the card line judges those), and any other value (`build` and `held-cog`, whose premises are their own symbol lines only, two codes at once, no code) is refused with `PREMISE REFUSED`, prints the token `unnamed` and fails the test once. One without its premise line fails, on the board and on the host; one whose premise lines are all for another code fails on both too, because the host matches the line's token to the NOT RUN's code. A NOT RUN of a card token the card line does not state (an unknown card, a column no source fills yet), and every premise-backed one but `build` and `held-cog`, is accepted unjudged: the host counts them per suite (`<n> NOT RUN accepted unjudged`), and the sweep lists them.

A test whose executed checks differ from its declared records times its declared count fails, whether the difference is a shortfall or an excess. **Records are delimited.** A test of more than one record calls `endCheckRecord()` after each, and each closed record must hold exactly its declared checks, so records of 3 and 1 checks cannot pass as two of 2; in a declared suite a test that declared more than one record and did not close each one fails. A suite that never declares is reported `* EXPECT: undeclared`; on the board it is held only to the checks every suite gets (one of which is that a run that opens no test fails), and the host fails it (`RV_UNDECLARED_FAILS` in `tools/lib_verdict.sh`).

**A declaration must not pin a driver fault.** A transcript holds what the driver did, so a count read from it pins whatever the driver returned. Every count a test declares (`setCheckCountPerTest()`, `setCheckRecordCount()`) is a constant of the suite, or follows only from the card table or the build, and is set before the test's checks begin. A test whose count would follow what the driver returned (entries found, a status, a branch the driver's answer chose) is card-dependent until its count is a constant. This is a rule and, for its one mechanical form, a check: a count changed once the test's checks have begun prints `SUB-CHECK COUNT CHANGED LATE: test #<n>, <old> to <new> after <k> check(s)`, and fails the suite unless the test is card-dependent. A count computed from driver data before the first check is not seen by the check, and is held by the rule and by review; it still moves the fixed tests' total, so a driver that answers a different number of entries than the run the declaration was counted from fails there. A fixed test that declares checks (a count above one, more than one record, or a record closed) and runs none is refused when it is flushed, whatever else it scored.

**How a declaration is counted.** Never from the source and never by hand. Run the suite on a card that runs everything, read its transcript, and take the numbers from it: the test count from the totals line, the fixed checks by adding the `exec=` operand of every `Sub-Test Results` line of the tests that are not card-dependent, and the assertions and bare scores by counting the `[assert]` and `[bare]` score lines of those tests (the `EXPECT MET` line, and the mismatch a suite without `declareScores()` prints, give the same counts). The card-dependent tests are the ones that print `NOT RUN` on some card in the set, each with the token its NOT RUN stands for. The numbers are written into the suite's `go()`. The one exception is a suite with no transcript yet: its numbers are counted from the source and pinned as unconfirmed, and the first transcript confirms or corrects them.

**How a declaration is corrected.** The first run on a card prints both numbers when they differ (`*  EXPECT MISMATCH: <n> test(s) opened, <m> declared`, `... <n> sub-check(s) run in the fixed tests, <m> declared`), and that mismatch adds one failure to the totals line. A mismatch after a suite was edited is a declaration to re-count, by the person who edited the suite, from a new transcript of a run that is otherwise clean. A mismatch with no edit is a finding, not a number to move.

The lines the host reads: `* EXPECT: tests=<n> checks=<n> card-dependent=<n>`, one `* EXPECT: card-dependent test #<n> needs=<token>[,<token>]` per listed test, `* EXPECT: asserts=<n> bare=<n>` and one `* EXPECT: card-dependent test #<n> runs ...` per declared run open a declared transcript; `* EXPECT MET: <n> tests, <n> sub-checks in the fixed tests, <n> of <n> card-dependent tests NOT RUN, <n> assertion(s) and <n> bare score(s) in the fixed tests` or one or more `*  EXPECT MISMATCH: ...` lines close it; `* EXPECT: undeclared` stands where a suite declared nothing. Between them the host reads the `NOT RUN NEEDS:`, `* PREMISE:`, `* CARD:`, `SUB-CHECK COUNT CHANGED LATE:` and marked score lines, and recounts every fact from them rather than trusting the closing line. Under a totals line that reads `Fail: 0`, in every suite declared or not, it also holds the line to its own transcript: Pass plus the `* NOT RUN:` count equals the tests, the tests with a `-> NOT RUN:` line are as many as that count, the test headers are as many as the tests, and every header has a score line or a NOT RUN line after it (at least one: a suite may print `-> pass` in its own words, so a second one cannot be told from the framework's, and a score counted twice shows in the sum instead). It charges each score and check to the last test header, or to the test a `SCORES RETURN TO TEST #<n>` line names after a test the framework opened and scored on the spot inside another, as the framework charges it. A refused declaration prints `  SUITE DECLARATION REFUSED:` (or `  SCORE DECLARATION REFUSED:`) and fails a test of its own. `declareSuite()` refuses a test count below 1 or of `ID_TRACK_TESTS` (512) or more, a negative fixed-check count, and a list that is not ascending, names a test past the declared count, holds an entry naming no `NEEDS_*` value, a value that is not one or a second value equal to the first, or leaves no test that always runs. `declareListedChecks()` prints `  CARD-DEPENDENT RUN REFUSED:` and fails the open test (a test of its own when none is open) for a call with no declared suite, a test off the list, a second call for one test, a count below 0, a minimum above its maximum, a maximum above `$FFFF`, an assertion or bare count above `$FF`, or a table already holding `LISTED_MAX` (64) tests.

The other lines a failing run prints, all of which also move the totals line, so the host's pass/fail needs no new reading to catch them: `  SUB-CHECK SHORTFALL: <n> executed, <m> declared`, `  SUB-CHECK EXCESS: ...`, `  SUB-CHECK RECORDS NOT DELIMITED: ...`, `*  LEDGER WRITERS: cogs <mask> scored ...`, `*  HELPER STACKS NOT KEPT: ...`, `*  HELPER STACKS NOT REGISTERED: ...`, `*  HELPER STACKS NOT REPORTED: ...`, `*  COGS STILL RUNNING: cogs <mask> ...`, `*  COGS LEFT RUNNING: cogs <mask> ...`, `*  CLOCK MISMATCH at the end: ...`, `  SUITE STACK UNUSED: ...`, `* SUITE COG: STOPPED after <ms> ms -- the suite cog is no longer running and never set its done flag`, `  WORKER STACK BYTE GUARD BROKEN: ...`, and `*  SCORED NOTHING: test #<ids> and <N> more` where the count check names more tests than it lists, N being the number not listed. Every `Sub-Test Results` line carries `[exec=<checks run> decl=<records times checks>]`, a refused one included (`Sub-Test Results: refused [exec=..]`), so the host adds up the same checks the framework does. The apparatus oracle probe prints `* ORACLE: <n> check methods ran, <n> expectations made, <n> declared` for `selfCheck()` and `* ORACLE LARGE:` in the same shape for `selfCheckLarge()`, for the sweep to record.

### 2.5 How the framework is proven, and what a desk program cannot prove

Each promise has a program in `apparatus/` with an `.expect` for the build that fails on purpose and one for its control twin (`tools/run_apparatus.sh` runs them; every one downloads to the board).

| Program | Builds | What it proves |
|---|---|---|
| `RT_apparatus_scoring` | default, `CONTROL` | every `evaluate*()` passes and fails exactly when it should, with failing inputs that differ in every byte and both ends of the long; range edges one step past |
| `RT_apparatus_expect` | default and the `-D` builds its header lists (`CONTROL`, `EXTRA_RECORD`, `SHORT_RECORD`, `ALL_NOT_RUN`, `ZERO_TESTS`, `UNDECLARED`, `RECORDS`, `RECORDS_REFUSED`, `UNBALANCED_RECORDS`, `LATE_COUNT`, `EMPTY_RECORDS`, `ASSERT_SWAP`, `NEEDS_MISMATCH`, `NEEDS_CARD_HAS`, `NOTECARD_BAD_MASK`, `NOTECARD_CONFLICT`, `PREMISE`, `PREMISE_MISSING`, `BUILD_SYMBOL`, `BUILD_NO_SYMBOL`, `BUILD_SYMBOL_PRESENT`, `BUILD_BY_PREMISE`, `PREMISE_BY_BUILD`, `LISTED_UNDECLARED`, `LISTED_COUNT`, `UNNAMED_ENTRY`, `CLOCK_END`, `ALT_CODE`, `ALT_CODE_OTHER`, `BAD_NEEDS`, `BAD_NEEDS_CODE`, `UNNAMED_NOT_RUN`, `SCORES_NEG`, `SCORES_NEG_BARE`, `LISTED_TWICE`, `LISTED_INVERTED`, `LISTED_ASSERT`, `EXTRA_TEST`, `SKIP_FAMILY`, `PREMISE_WRONG_CODE`, `PREMISE_REFUSED`, `PREMISE_REFUSED_BITS`, `PREMISE_REFUSED_ZERO`, `PREMISE_REFUSED_HIGH`) | the declared test count, fixed checks, records, score kinds, card-dependent runs and NOT RUN list hold a run to them; a NOT RUN is held to its entry (either code of a two-code entry, never a third, never none, never a value that is no `NEEDS_*` value), the card line and its premise; a card line that contradicts itself is refused, and so are a negative score declaration and a second or inverted listed run; a listed test is held to its score kind; a test past the declaration fails; the four `skipTest*` calls open, mark and premise their tests as the direct calls do; the clock is checked again at the end |
| `RT_apparatus_declare` | default, `CONTROL`, `SUITE_ZERO_TESTS`, `SUITE_PAST_TRACK`, `SUITE_CHECKS_NEG`, `SUITE_DESCENDING`, `SUITE_DUPLICATE`, `SUITE_TEST_ZERO`, `SUITE_TEST_PAST`, `SUITE_CODE_ZERO`, `SUITE_CODE_HIGH`, `SUITE_ALT_HIGH`, `SUITE_ALT_SAME`, `LISTED_OFF_LIST`, `LISTED_MIN_NEG`, `LISTED_MAX_HIGH`, `LISTED_ASSERTS_NEG`, `LISTED_ASSERTS_HIGH`, `LISTED_BARE_NEG`, `LISTED_BARE_HIGH`, `LISTED_FULL` | every refusal rule of `declareSuite()` and `declareListedChecks()` fires on its own: each build hands one of the two a declaration that breaks one rule and no other. The default build lists every test, which leaves none that always runs and is refused (accepted, every test would be NOT RUN with its premise and the totals would read `Fail: 0`); the `SUITE_` builds give a test count of 0 or of 512 (`ID_TRACK_TESTS`, past the identity map), a fixed-check count of -1, a list that descends, a list naming one test twice (the ascending rule's boundary), a list naming test 0 (the lower bound of "within the tests"), a list naming a test past the count, an entry naming no first code (its second code set), an entry whose code is above the last `NEEDS_*` value, as its first or its second code, and an entry naming one code twice; each refusal opens a failing test 1 and the probe's tests run after it. The `LISTED_` builds declare a run of a test off the list, a minimum of -1, a maximum of `$1_0000`, the first value past `$FFFF` (a WORD would store it as 0, a run of 2..0 that `checkExpectation()` then rejects), an assertion or bare count of -1 or of `$100`, above `$FF` (each of which a BYTE would wrap to 0, a valid count), and a run past `LISTED_MAX` (64); each refusal fails the test it is made in. A run declared before `declareSuite()` is refused by the off-list rule. `SUITE_CODE_ZERO` is the arm that pins the `code < 1` rule: `RT_apparatus_expect`'s `UNNAMED_ENTRY`, an entry naming no code at all, trips that rule and the second-code-equals-first rule together (0 == 0). A second or inverted listed run are `RT_apparatus_expect`'s `LISTED_TWICE` and `LISTED_INVERTED` |
| `RT_apparatus_clockdecl` | default, `CONTROL`, `DECLARE_BUILD`, `DECLARE_ZERO`, `DECLARE_COG`, `DECLARE_LATE`, `DECLARE_UNSEEN`, `BEFORE_SUITE`, `HELD_FREE`, `HELD_IDLE`, `HELD_OK` | every refusal rule of `declareClockChange()` and `recordNotRunForHeldCog()` fires on its own, and a declared clock change the observer never reads fails the run; the probe sets no clock. Each `declareClockChange()` build breaks one rule and no other: a change to the build's own clock, to 0 Hz, from the probe body's cog instead of the observer's, after `observeSuiteCog()` has returned, and before `declareSuite()`; each refusal opens and fails a framework test of its own, so the run opens a test more than it declared, except the late one, whose refusal re-scores the open test's pass as a failure. The default build declares one change and then a second, to another clock: the second is refused and the first stands, which the run shows by the `CLOCK MISMATCH` line at the totals naming the first clock, where an overwrite would name the second. `DECLARE_UNSEEN` declares a valid change that nothing sets, which fails the run at the totals. The held-cog builds ask for a NOT RUN of cog 6: `HELD_FREE` in a build that holds no cog and `HELD_IDLE` in an `RT_WATCH` build whose watch is never armed are refused, and the bare score the probe makes after each is the failure the refusal marked, so a refusal that lost its mark would score a pass; `HELD_OK` arms the watch as a suite does, so the same call and `skipTestForHeldCog()` are accepted, each with its premise line, and the run passes with both tests NOT RUN |
| `RT_apparatus_helpers` | default, `CONTROL`, `EMPTY_MATCH`, `SELF_MATCH`, `EARLY_SUB`, `NONCE_RERUN` (two arms), `LEFT_ANSWER` | seventeen cases: the seeded pattern's claims, the byte, word, fill, verify and nonce helpers and their empty ranges, `clustersForBytes()`, the card table, the scratch region, note formatting and a line cut inside a final `%s`, and `launchedOn()`; an empty-range buffer match fails, and so does a buffer matched against itself; a sub-check made before any test is reported; the per-run nonce the probe prints differs from one download to the next (`RT_apparatus_helpers.nonce_rerun` against the control build, `RT_apparatus_helpers.nonce_rerun_same` against `nonce_rerun`, the same binary downloaded again), which `run_apparatus.sh` holds through its `nonce_differs_from` key. A launch refused onto a cog recorded with `noteLeftRunning()` is not a case in the control build: a run that records a cog and scores no failure fails at its totals, so no passing control build could hold it. `LEFT_ANSWER` holds the refusal's answer instead: it records a running helper, scores `cogFreeForLaunch()` FALSE for it, and ends with one bare failure so the record is not the run's only one (`3 Tests - Pass: 2, Fail: 1`); `RT_apparatus_cogs` holds how the record is judged at the totals |
| `RT_apparatus_observer` | default, `CONTROL`, `SUITE_DIES`, `LATE_WIPE`, `LATE_WIPE_QUIET`, `FOREIGN`, `LAUNCH_FAIL`, `SUITE_GUARD`, `HELPER_UNREGISTERED`, `HELPER_UNREPORTED`, `HELPER_REREGISTER`, `HELPER_LAUNCH_NO_REG`, `HELPER_LAUNCH_NO_STACK`, `ARRAYS_REFUSED`, `WORKER_SAT`, `WORKER_SAT` with `SAT_NO_SIZE`, `WORKER_OVERFLOW`, `SUITE_FULL`, `SUITE_UNUSED` | a suite cog that dies, a worker wiped in the last tick window for one read only, which only the poll's own latch catches, reading on every poll and latching on the first "never ran" read; a worker wiped after a broken byte guard has ended the per-poll read, with the suite ending inside the same tick window, which only the read after the observer's loop catches; a broken worker byte guard, every helper-stack array named, a failed launch, a broken suite guard, abandoned sub-checks, `reportWorkerStacks()`, a score from a cog that may not score, and each helper-coverage rule: an array judged unregistered, one never judged, one registered again and not judged again, a helper launched on an unregistered stack or on none handed out, and registrations that cannot be kept; a worker watermark at its size scored once although `ShowTestEndCounts()` is handed it too, and scored by the stack verdict alone when `ShowTestEndCounts()` is handed no stack size (`SAT_NO_SIZE`); a worker end mark broken, which ends the observation as an overflow with no card; a suite stack read full; a suite cog run on a stack other than the watched one |
| `RT_apparatus_cogs` | default, `CONTROL`, `HELPER_LEFT`, `LEFT_NOTED`, `LEFT_NOTED_FAILED`, `LEFT_REFUSED`, `LEFT_REFUSED_RUNNING`, `LEFT_REFUSED_FAILED`, `LEFT_ENDED`, `LEFT_RELAUNCHED`, `LEFT_SUITE_STOPPED`, `SUITE_LINGERS`, `NO_OBSERVER` | the end-of-run cog check: a driver worker still running after a closing score that passed, a helper cog the suite never reaped, and a suite cog still running after it set its done flag (`SUITE_LINGERS`) each fail a run whose tests all passed; so does a cog recorded with `noteLeftRunning()` in a run that scored no failure, whether it still runs at the totals, named as recorded and scored once (`LEFT_NOTED`, and `LEFT_REFUSED_RUNNING` with a launch refused onto it, once and not twice), or has stopped, scored once for the record no failure stands behind (`LEFT_REFUSED`, stopped by the suite after a refused launch). A recorded cog that has ended on its own is free to a guarded launch again, and that launch is not a separate fault: `LEFT_ENDED` scores the second guarded launch's answer (`TRUE`) and that its helper ran on cog 3, and a third guarded launch made while that helper runs is refused and, the cog no longer held as left running, scored by the framework as its own failing test (`5 Tests - Pass: 4, Fail: 1`); the record, whose cog has stopped by the totals, follows that failure. `LEFT_RELAUNCHED` leaves the second launch, unrecorded, running to the totals in a run that scored nothing else, so the run fails twice, once for the record and once for the cog still running (`2 Tests - Pass: 2, Fail: 2`). After a scored failure the recorded cog is named on a `COG MAP:` line and not scored, whether it still runs (`LEFT_NOTED_FAILED`) or has stopped (`LEFT_REFUSED_FAILED`), so the run fails once, for that failure; the same holds once the observer has stopped the suite cog, which stops itself with its done flag clear after stopping its recorded helper (`LEFT_SUITE_STOPPED`: the observer fails its own test, and the record is named on the `COG MAP:` line for a suite cog the observer stopped, `3 Tests - Pass: 2, Fail: 1`). A program that runs its tests on cog 0 with no observer is read too: the worker `start()` placed on cog 1 and never stopped fails the run (`NO_OBSERVER`) |
| `RT_apparatus_hang_b` | default, `CONTROL`, `RESUME` | a stall noted at 60 s and judged B at the harness timeout; with `RESUME`, a stall that ends prints `SUITE RESUMED` and the run passes |
| `RT_apparatus_hang_c` | default, `CONTROL` | a wiped worker named C by the observer, which stops the suite cog; the worker still running at the totals is named and not scored again |
| `RT_apparatus_tracking` | default, `CONTROL`, `PAST_MAP` | 520 tests (past the identity map), NOT RUN tests past it, more unscored tests than the count check lists, and a double score past the map |
| `RT_apparatus_oracle` | `RT_ORACLE_DROP_GROUP`, `RT_ORACLE_DROP_EXPECT`, `RT_ORACLE_WRONG_ANSWER`, `CONTROL` | the file-map oracle's self-check fails when a check group is left out of its sequence, when one expectation is left out of a group (`SC_COUNT` alone, `$0008_0000`), and when one known answer is wrong (`SC_FAT` alone, `$0000_0002`); the probe runs `selfCheck()` and then `selfCheckLarge()` (the large volume, files to 4 GiB), and the failing build sets two mask bits (`$000A_0000`: a check method did not run, and the expectations made differ from the number declared) |
| `RT_apparatus_busmon` | default, `CONTROL`, `LOST_AT_LAUNCH`, `LOST_AT_WAIT` | the bus monitor refuses every call made with no launch outstanding (before any launch, after `waitDone()` has reclaimed one, and after a launch refused because another program holds cog 7 while an earlier launch was outstanding) and writes nothing then; its reducer self-test path reduces a known buffer, masked to the SD lanes, to its known events. Test 1 also counts the locks `LOCKNEW` gives before any launch, in the run itself, and returns them: all but the debugger's lock 15, and the baseline the later lock counts are held to. Tests 7 to 11 run in every build, with cog 7 free at their start: a launch whose cog still holds its lock refuses the next and is kept, and `waitDone()` of a short limit stops it (test 7); one marked finished whose cog does not end on its own is given `LAUNCH_WAIT_MS` and then has its cog stopped, by the next launch and, staged again, by `waitDone()`, each timed to take at least `LAUNCH_WAIT_MS`, and the `waitDone()` stop returns P56 and P57 to the default (test 8); one whose cog was stopped from outside is dropped by the next launch (test 9); `waitDone()` of a finished launch whose cog has ended, with another program (a parked PASM loop that holds no lock) then started on cog 7, answers `TRUE`, reclaims the launch and stops nothing, so that program runs on (test 10); and `LOCKNEW` gives as many locks as test 1's baseline, so every earlier launch, reclaimed or dropped, returned its lock, and with all of them taken a launch is refused and starts nothing (test 11). The default build has another program hold cog 7 before test 5, so that launch is refused and test 5 fails; the `LOST_` builds add test 12, a launch whose cog was stopped from outside and then taken by another program, dropped by the next `arm()` (`LOST_AT_LAUNCH`) or by `waitDone()` (`LOST_AT_WAIT`), with the other program's cog left running and `LOCKNEW` giving test 1's baseline again |
| `RT_apparatus_watch` | default, `CONTROL`, `FOREIGN_COG`, `FOREIGN_COG` with `FOREIGN_SUMMARY` | the write watch records a planted write once, with its address, old and new value, and records a stray write in a span that should stay quiet (the default build); when another program holds the watch's cog, `isArmed()` and `stop()` answer FALSE, `stop()` prints `WATCH NOT RUNNING: results void` and leaves that cog running (`FOREIGN_COG`), and `summary()` prints the same line when it is called in `stop()`'s place (`FOREIGN_SUMMARY`) |
| `RT_apparatus_clockprobe` | default, `CONTROL` | a clock-probe judgement made over no readings fails: a sampler run that was never started is refused aloud and empties the log, both judges answer `NO_JUDGEMENT` (-1), never 0, and the caller's count check fails; the judges count a planted log exactly, behind and ahead of the counted time and at the edge of the allowance |
| `RT_apparatus_filemap` | default, `CONTROL`, `STAMP_OFF`, `RESTORE_SKIP` | `isp_rt_filemap` follows the FAT: a file planted raw in three free clusters linked out of numeric order is mapped sector by sector, each sector holding the stamp the plant wrote and the driver's own read agreeing; the default build expects the sectors a mapper that ignored the FAT would give, `STAMP_OFF` stamps one sector wrongly, and `RESTORE_SKIP` runs the restore checks without their writes. It needs a FAT32 card, writes only free clusters, their FAT cells and one root sector, and puts the cells and the sector back |
| `RT_apparatus_guard` | default, `CONTROL` | a broken buffer guard fails the test it breaks in exactly once, whether the test scores after the check, scored a pass before it or already failed, and adds no score of its own |
| `RT_apparatus_hang_kinds` | default (two arms), `CONTROL`, `GUARD_ZERO`, `COG_DEAD_CUT`, `FROZEN` with `RT_MEM_WATCH` | each hang kind the host names from the log, produced on the board: A channel-dead (the observer's ticks stop), the same build stopped by a `--silence` budget as S silence-stop, C worker-wiped from the driver's all-zero end mark, E suite-cog-dead on a run cut before its totals, and D observer-frozen from the cog-0 witness |
| `RT_apparatus_identity` | default, `CONTROL`, `BALANCED` | the count check compares test identities, not only totals: a test that scores nothing and one that scores twice are each named and counted as failures, also when the two balance to the right total (`BALANCED`) |
| `RT_apparatus_notrun` | default, `CONTROL` | `recordNotRun()` marks the open test NOT RUN, which scores neither a pass nor a failure, keeps the count check exact and is listed before the totals; a test that ran, or scores after it was marked, cannot hide behind it |
| `RT_apparatus_require_setup` | default, `CONTROL` | `requireSetup(FALSE)` records exactly one named failing test and the caller skips the dependent test; `requireSetup(TRUE)` records nothing |
| `RT_apparatus_shortfall` | default, `CONTROL` | a test that declares more sub-checks than it runs fails, the declared count resets at the next `startTest()`, and a declared count below 1 is refused and fails its test |
| `RT_apparatus_stack` | default, `CONTROL` | `isp_stack_check` sees a write planted on the guard long after a prepared stack, and answers known values for a stack with a hole, an unprepared stack, a byte guard whole and broken, and lengths of 0 |
| `RT_apparatus_timeout` | default, `CONTROL` | a probe cog that never finishes is stopped when the observer's budget runs out, the interrupted test is named as scoring nothing, the timeout is scored as a failure, and the run still ends with its totals |
| `SD_RT_mount_tests` | plain (the control), `COGMAP_NEG`, `STACK_NEG` | on the mount suite itself: a launch onto a cog the suite already holds is refused and scored as its own failing test (`COGMAP_NEG`), and a worker end mark broken mid-run is stopped and scored as an overflow at the observer's next tick (`STACK_NEG`); both need a FAT32 card |

Every arm is one `.expect` file, and the roster in `tools/run_apparatus.sh` names them all (`./run_apparatus.sh --list` prints the command for each, and runs nothing); an `.expect` the roster does not name, or a roster name with no `.expect`, fails the run. A program built with `-D CONTROL` must pass (the mount suite's arms are built from the suite itself, whose plain build is their control); the default build of every `RT_apparatus_*` program, with no symbol, fails on purpose, except the oracle probe, whose failing build is the one with `RT_ORACLE_DROP_GROUP`, which also runs `selfCheckLarge()` whole and sets the two mask bits `$000A_0000`; the numbers in the helpers, observer and tracking `.expect` files, and in every other `.expect` file whose header says it is derived by reading or has not yet been run on the bench (the cogs and declare arms among them), were worked out from the code, not read from a transcript, and the first bench run confirms or corrects them as a declaration is corrected.

What a desk program does not prove, and why:

- **A suite stack that overflows.** A cog that fills its own live stack overwrites the frames it runs on. The check that a watermark at the stack's size fails is proven without that (`RT_apparatus_observer` `SUITE_FULL` writes the stack's last long directly, which is what the watermark reads), and a write past the end by the guard long (`SUITE_GUARD`).
- **The expectations inside a check group of the file-map oracle, as measured.** The oracle declares how many expectations each self-check makes (579 for `selfCheck()`, 10 for `selfCheckLarge()`) and compares what it made with them (`SC_COUNT`), so a single expectation dropped from inside a method fails, and the `.expect` files pin both numbers. The numbers were worked out from the source, not read from a transcript: they are unconfirmed until the first bench run of the probe, and a different count there is a recount of the check methods, never a number to adopt from the log.
- **The transport under the file-map oracle.** The oracle interprets the card independently of the driver, but reads it through the driver's raw sector read, and every sector the driver wrote went out through the driver's own write: a defect that is the same on the way out and on the way back cancels, and a card with a dummy data CRC removes the card's own check of it. `cardCheck()` narrows this by reading the record sectors through both of the driver's raw read paths, single-block and multi-block, and reporting `CARD_TRANSPORT` when they disagree; a defect shared by both read paths and the write path needs a reader outside the driver. The oracle's single-block read also re-tags the driver's data buffer when it reaches the card, so a driver read judged after such an oracle reading cannot show a stale buffer left before it. The driver refuses a read without sending it in four ways: `E_NOT_MOUNTED` (no session accepts requests) and `E_ASYNC_BUSY` (the calling cog has a request still outstanding) are refused on the caller's cog and leave the buffer and its tag as they were; `E_INVALID_PARAM` (a sector past the card's end) is refused by the worker before it clears the tag and leaves them too. A read answered `E_CARD_NEEDS_POWER_CYCLE` (the card state is `CST_NEEDS_POWER_CYCLE`, and the card gave this read no usable answer) did not complete, and leaves the buffer untagged. The worker's refusal and a read refused for the card state still count as requests it served (`debugServiceLog()`, `debugAnswerCount()`). `E_NOT_MOUNTED` has two other sources: a read still queued when a stop closes the session is answered by the worker's drain and not run (it counts in `debugAnswerCount()`, not in `debugServiceLog()`), and a read whose worker stopped while serving it is answered by the waiting cog or a recovery (not counted in `debugAnswerCount()`), by when the tag may already be dropped or the transfer begun. Every oracle reading that reaches the card is a card read: it meets or uses up a fault armed for the next transfer and adds to a count of commands, and a single-block one (all but `cardCheck()`'s multi-block readings) counts toward a fault armed for the nth read. So a test that arms such a fault or counts commands makes no oracle reading between the arming (or the count's start) and the driver call it judges. Its writes (`writeSlots()`, `restoreFat1()`) each read the seated card's CID and ask the card gate first, and are refused (`ORC_WRITE_REFUSED`) for a card the gate refuses, a CID that cannot be read, or a build without the register tier; the self-check proves the gate's verdict both ways, the CID read only a suite runs. The volume-mark allowance (`addVolumeMarkSectors()`) admits FAT[1] alone: `snapUnexpected()` proves the rest of each FAT's first sector unchanged itself. Cells a caller excuses with `snapExcuseCells()` may change too, and the oracle proves every other byte of the sector against the caller's before-copy, which counts only when it is the table's own first reading; FAT[1] there passes only by that FAT's own mark entry, and FAT[1] left as before needs none. The self-check judges each FAT's first sector, changed in FAT[1] alone and again with an excused cell changed, against each mark entry alone, passes an excused cell with FAT[1] as before under no mark entry, and shows that a mark entry admits no change outside FAT[1] that no excuse names (FAT1's first sector under both entries, FAT2's under its own alone).
- **Cog 0's own stack.** The observer runs on the top-level program's stack, which the compiler places; no size and no overflow check are documented for it (P2 Knowledge Base, application note P2AN006, *top_level_stack*). The sentinel technique needs a buffer of known size with a sentinel long abutting its end, and this stack has neither, so it is not watched.
- **The first-nonce race.** The nonce is taken once, on the cog that first calls the framework: cog 0, in `prepWatchedStack()` (through its clock check), in every program that runs its suite on an observed cog, and the program's own cog in one that does not. That is before the suite cog is launched and before any helper cog can exist, so there is no second caller to race, and every later caller only reads the value; the capture cannot be driven to fail from a program. What a program can show, that two downloads take different nonces, `RT_apparatus_helpers`' `NONCE_RERUN` arms do.
- **The host paths** (the silence stop, truncation, split markers, a pnut exit 0 without `END_SESSION`) are the runners' and are proven by `tools/check_runner_verdicts.sh`.

### 2.6 The write watch, a diagnostic build

`-D RT_WATCH` (with `-D RT_WATCH_PROBE` for a canary write) builds a suite with `isp_rt_watch.spin2`: one PASM cog, on cog 6, that compares a list of hub spans (the suite stack's tail, the worker's stack end mark, the debugger's hub, its own canary and a 32 KB checkerboard) against a baseline copied just before it starts. About one pass in 1.4 ms per 11,549 longs, it records each change with the system counter, the driver's queue block, lock 15 and the running cogs, and the observer prints those as `WATCH #<n>` lines, with `WATCH table full` once the 32-record table fills and `WATCH summary` at the end. It reads hub only and takes no lock, but its DAT is about 80 KB, so the watched binary lays out differently from the unwatched one. It is diagnostic only: nothing in it scores a test, `run_regression.sh` never builds it, and a log that prints `WATCH NOT RUNNING: results void` carries no information about stray writes. `settle()`, `stop()` and `summary()` print that line when the watch is not running; `stop()` stops the watch's cog only when its pass count still moves there, so a cog another program now holds is left running, and the host reads the line as a failure marker. `tools/check_compiles.sh` compiles the mount suite with the watch so it keeps building.

---

## 3. Test Suite Overview

### 3.1 Test Files (574 tests — verified 2026-08-12)

| # | Test File | Tests | Focus Area | Driver API Category |
|---|-----------|:-----:|------------|---------------------|
| 1 | `SD_RT_mount_tests.spin2` | 43 | Mount/unmount lifecycle, card detection, post-unmount error states, double-mount, structural corruption (raw-patched MBR/VBR/FSInfo), RAW-mode gate | Lifecycle |
| 2 | `SD_RT_file_ops_tests.spin2` | 35 | The delete, rename and move silo: what `deleteFile()`, `rename()` and `moveFile()` do to a directory entry, its long-name pieces, its chain and the free count, and the name rules `rename()` holds. Create, open and close belong to the file-write suite | File Operations |
| 3 | `SD_RT_read_write_tests.spin2` | 49 | The file-read silo (§4.3): read data integrity, reads across every sector and cluster boundary, constant patterns, tellHandle/EOF, planted chain links. Large-file writes are not in this suite (§4.11) | Data I/O |
| 4 | `SD_RT_directory_tests.spin2` | 33 | Directory create, navigate, enumerate, nesting, many-file stress, stale cluster, cluster-0 chdir rejection | Directory Operations |
| 5 | `SD_RT_seek_tests.spin2` | 38 | Seek, tell, position tracking, cross-sector seeks | File Positioning |
| 6 | `SD_RT_multicog_tests.spin2` | 15 | Multi-cog singleton, concurrent access, first-come, first-served worker queue | Multi-Cog Safety |
| 7 | `SD_RT_multihandle_tests.spin2` | 22 | Handle API, use-after-close, pool recycling, limits, errors | Multi-Handle |
| 8 | `SD_RT_multiblock_tests.spin2` | 7 | CMD18/CMD25 multi-sector read/write round-trips | Raw Multi-Block |
| 9 | `SD_RT_raw_sector_tests.spin2` | 14 | Raw sector read/write, patterns, address boundaries | Raw Sector I/O |
| 10 | `SD_RT_format_tests.spin2` | 57 | FAT32 format validation, MBR/VBR/FSInfo/FAT structure | Format Utility |
| 11 | `SD_RT_coherence_tests.spin2` | - | A directory sector changed behind a listing or a lookup, by a create, a delete or a raw rewrite, that the file layer's next call must see | Cache Coherence |
| 12 | `SD_RT_dirhandle_tests.spin2` | 25 | Directory handle enumeration, E_NOT_A_DIR_HANDLE, pool interaction | Directory Handle API |
| 13 | `SD_RT_volume_tests.spin2` | 38 | The volume silo: `setVolumeLabel()`, `volumeLabel()`, `normalizeVolumeLabel()`, `freeSpace()`, `sync()`, the FSInfo sector the driver keeps and FAT[1]'s volume bits, judged raw. `readVBRRaw()` is the mount suite's, `syncAllHandles()` the file-write suite's, `setDate()` the timestamp and clock-start suites' | Volume Operations |
| 14 | `SD_RT_register_tests.spin2` | 17 | CSD, CID, SCR, SD Status and OCR access, timeout values, capacity cross-check, RAW-mode repeat | Register Access |
| 15 | `SD_RT_speed_tests.spin2` | 15 | SPI frequency, CMD6, high-speed mode, speed boundaries | Speed/CMD6 API |
| 17 | `SD_RT_error_handling_tests.spin2` | 19 | ERROR() across the tiers: read, cleared by a success, left by the accessors, reached by each tier's codes | Error Handling |
| 18 | `SD_RT_error_injection_tests.spin2` | 36 | Targeted fault injection: named-LBA read/write failure, nth-write failure, one-shot vs sticky, clean disarm; failure paths turned back on the driver; background-flush reporting; sync/freeSpace/stop status propagation; directory-extend true error codes | Fault Injection |
| 19 | `SD_RT_crc_validation_tests.spin2` | 6 | CRC error injection hooks, forced read/write errors, hook state management | CRC Injection |
| 20 | `SD_RT_recovery_tests.spin2` | 7 | Recovery across calls after a read or write failure: seek and read, a retried close, a remount, a freed cluster reused | Recovery Scenarios |
| 21 | `SD_RT_fifo_tests.spin2` | 21 | String FIFO (isp_string_fifo) inter-cog communication | Infrastructure |
| 22 | `SD_RT_cogcwd_tests.spin2` | 5 | Per-cog working directory isolation, multi-cog CWD independence | Multi-Cog Safety |
| 23 | `SD_RT_stress_tests.spin2` | 4 | Concurrent reader/writer integrity, rapid open/close under contention | Multi-Cog Safety |
| 24 | `SD_RT_timestamp_tests.spin2` | 8 | setDate/getDate round-trip, parameter validation bounds, live clock advance, creation/modification stamps | Timestamps |
| 25 | `SD_RT_async_tests.spin2` | 13 | Non-blocking read/write, isComplete polling, cancelAsync, multi-cog interleave, per-cog ownership, same-cog busy guard, failure paths | Async I/O |
| 26 | `SD_RT_defrag_tests.spin2` | 13 | fileFragments, isFileContiguous, compactFile, createFileContiguous, duplicate-create leak witness, next-fit | Defragmentation |
| 27 | `SD_RT_fatchain_tests.spin2` | 2 | Cross-boundary overwrite follows the FAT chain; mid-sector append preserves leading bytes | Write-Path Integrity |
| 28 | `SD_RT_smoke_tests.spin2` | - | What every build must do, whatever flags it carries: a three-sector file written and read back, a remount, a delete; with the raw tier, a raw read through the file's FAT chain and the delete judged raw | Build Arms |
| 29 | `SD_RT_hs_integrity_tests.spin2` | - | Data integrity in verified high-speed mode, judged by raw reads at the default rate; a known answer at the start and at the end of the window | High-Speed Integrity |
| 30 | `SD_RT_write_read_seek_tests.spin2` | - | Tier 2: one handle with write, read and seek calls interleaved, judged by the handle and by raw reads | Write/Read/Seek |
| 31 | `SD_RT_mount_interaction_tests.spin2` | - | Tier 2: what a mount does to an open session, and a root directory away from cluster 2 | Lifecycle |
| 32 | `SD_RT_lifecycle_tests.spin2` | - | start(), stop(), the version and feature reports, bad pin geometry, lock pool and cog refusals, a CMD0 at stop(), RAW-mode unmount; the lowest suite in the sweep | Lifecycle |
| 33 | `SD_RT_file_write_tests.spin2` | - | createFileNew, openFileWrite, writeHandle, syncHandle, syncAllHandles and closeFileHandle, each judged by raw reads through the file-map oracle (entry, both FAT chains, data, nothing else changed, FSInfo) and the idle flush | File Write |
| 34 | `SD_RT_session_tests.spin2` | - | The driver session: stop() racing or queued behind other cogs, a worker stopped by COGSTOP or COGINIT, the return of the two hardware locks | Session |
| 35 | `SD_RT_test_hooks_tests.spin2` | - | Each test hook the other suites use as a fixture does what its documentation says, read back raw or by the driver's transfer counters | Test Hooks |
| 36 | `SD_RT_guard_limb_tests.spin2` | - | The failing limb of the safety guards (metadata-region floor, ROOT_CLUSTER floor, below-ROOT_CLUSTER link and loop cap), each provoked through its real path with a paired disarmed control | Safety Guards |
| 37 | `SD_RT_clock_rate_tests.spin2` | - | The driver's clock and bus rate across a clkfreq change the suite makes and declares: followed at the next call, at the idle worker's timed wake, and not with the follow hook off; the build's clock set back before it scores | Timestamps |
| 38 | `SD_RT_fsck_tests.spin2` | - | The read-only audit and fsck engine over a volume the suite formats for itself and over damaged copies of it; runs only with `--include-format` (erases the card) | Audit and Repair |
| 39 | `SD_RT_clock_start_tests.spin2` | - | The clock-only silo: `setDate()` and `getDate()`, the calendar carries and the clamp at 2107, the clock as session state, `getDate()` as a request the worker serves, the clock's start under simulated and real erratum E3 | Timestamps |
| 40 | `SD_RT_idle_worker_tests.spin2` | - | The idle worker: its sleep and about-once-a-second wake, a call waking it at any phase, a COGATN to its cog only waking it early, and a busy-wait deadline armed before a rollover of an idle cog group not expiring early | Idle Worker |
| 41 | `SD_RT_fsck_guards_tests.spin2` | - | The guards of the audit and fsck engine, each over a 512 MB volume the suite formats with one fault planted at a time (rejected repair writes, FAT1 against FAT2, FSInfo and backup boot sector, walk limits, long names, refused boot records); erases the card | Audit and Repair |
| 42 | `SD_RT_fsck_windows_tests.spin2` | - | The windowed directory walk of fsck over a volume of 2,097,252 one-sector clusters written raw; erases the card | Audit and Repair |
| 43 | `SD_RT_identify_tests.spin2` | - | What the card-identify program stands on: the register CRC-7 and accept rule, the vendor table, the boot-record readers, its line forms, its register reads on the card, and a call sequence that makes no single-sector write; read-only | Card Identify |
| | **Total** | **574** | | |

A count cell of `-` is a suite whose count has not been taken; the total, the verification date and the suite count in this section are those of the sweep named in the heading and move at closeout.

### 3.2 Diagnostic Test Files (in `diagnostic-tests/`)

**Diagnostic tests** (characterization, not regression):

| Test File | Purpose |
|-----------|---------|
| `SD_card_info_tests.spin2` | Struct-based register access certification (CID, SCR, OCR, SD Status) |
| `SD_freq_sweep_tests.spin2` | SPI frequency sweep characterization (15-25 MHz) |
| `SD_spi_limit_test.spin2` | Single SPI frequency probe (used by `run_spi_sweep.sh`) |
| `SD_pad_map.spin2` | The write-streamer pad map and read phase sweep at a fixed set of rungs of the build's clock (not every half-period); each point is judged by the card's CRC-16 refusal and by a CRC-checked read-back, and the two must agree or it prints `instrument BROKEN` (`-D PADMAP_MUTATE` must print it). Writes ten scratch sectors only |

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

**Purpose:** Validate the mount, unmount, stop and `initCardOnly()` contract: the refusals of `start()`, the pin rules, every refusal of a volume the mount reads, the boot-record judge, the high-speed mode at mount, the SPI-rate fallback and the raw-mode calls. The calls that open, create, list and free-space a mounted volume belong to the file, directory, volume and read/write suites; the volume label and the free-space count are the volume suite's (§4.13).

**Why we test this:** The mount sequence is the entry point for all filesystem operations. If mounting fails or produces corrupt state, every subsequent operation is unreliable. The suite proves the driver initializes the SPI bus, identifies the card (CMD0/CMD8/ACMD41/CMD58), reads the MBR and boot sector to locate and judge the FAT32 volume, refuses a volume it cannot represent with the specific code, and tears down cleanly with the worker halted and both hardware locks returned.

**The card is patched and put back.** The structural cases write one field of the MBR, the boot sector or a FAT cell, mount, and write the sector back as found. A run cut short inside a case would leave that sector patched, so before every patch the suite prints the note lines the host needs to restore it: `RESTORE-CARD cid=<32 hex digits>` once (a record is written back only to the card with that CID), then `RESTORE lba=<n> off=<o> bytes=<h>` (one sector as eight lines of 64 bytes) and `RESTORED lba=<n>` once the sector was written back and read back as its last record holds, or when the case that recorded it wrote nothing to it, or when its record is withdrawn because its found bytes may no longer be written back. For every lba the last record or `RESTORED` line decides, and a record printed again for the same lba, with different bytes, replaces the one before it. The sectors found (sector 0, the boot sector and its backup, the FSInfo sector, and the first sector of each FAT) are recorded at the start, and those records stay owed until the closing restore, after the last unmount, has put each back and read it back as its last record holds; only then is its `RESTORED` line printed. The FSInfo sector goes back as found but for its two counts (when it was found with its lead and structure signatures): the free count is a full raw count of FAT1 and the next-free hint is `$FFFFFFFF`, no hint. FAT1 is counted last, only after the boot records, FAT[1] and both FATs' first sectors have been put back and read back, and only when no restore has failed in the run, so that no sector still patched is counted; otherwise, and when FAT1 cannot be counted, both counts are `$FFFFFFFF`, which the driver recounts, and a count that could not be made fails the cleanup. Whenever it is to hold counts other than its last record's, its record is printed again with them first, so a `RESTORED` line closes the record the sector holds, and that record stays owed until the sector reads back as it holds. FAT[1] goes back as found in both FATs on every path, and nothing clears the clean-shutdown bit, so a clean bit stands beside a count of the FAT as put back or an unknown one, never a wrong one. A case that patches one of them prints no record of its own, and its capture must equal the record taken at the start; any other sector a case patches is recorded before the patch and closed once it reads back. A capture that differs from what was found, and every capture after a restore has failed, is refused, and the case writes nothing. The closing restore writes nothing to a card whose CID is not the one the write gate read. The final-unmount test's file-layer session leaves a deleted `FSIPROBE.TMP` entry and its data cluster's bytes behind, and the cells it changed in the FATs' first sectors, which the restores keep as it left them without judging them. A card the card table says is never written, whose CID cannot be read, or whose found sectors cannot all be read runs none of the writing tests.

#### Test Groups

The suite runs its groups in this order.

| Group | What it proves |
|-------|----------------|
| Operations before mount | `freeSpace()` returns 0 with `E_NOT_MOUNTED` in `ERROR()` (the slot is first given another code, so the code read afterward was written by `freeSpace()`); `unmount()` with no worker returns `E_NOT_MOUNTED`; `stop()` with no driver returns `SUCCESS`, leaves `ERROR()` clear and no worker's cog running |
| `start()` refusals reach `mount()` and `initCardOnly()` | Both calls return `E_NO_LOCK` while every lock is held and `E_NO_COG` while every cog is busy (parked occupiers on cogs 2 to 7), launch no worker and keep no lock; after a mount refused for its pins, `unmount()` returns `E_NOT_MOUNTED`, `stop()` returns `SUCCESS` and the free-lock count is what it was before any driver ran |
| Pin offset validation (B-input +/-3 limit) | A MOSI 5 below SCK, MISO 4 below, MOSI 4 above, MISO 4 above and a CS above pin 63 each return `E_BAD_PIN_CONFIG`; a data pin exactly 3 from SCK, below and above, is not refused for its pins |
| Mount SD card | A valid mount succeeds, counts no receive timeout and sets the mount-default clock |
| Unmount, remount, cycles | `unmount()` succeeds; calls after it fail; the volume getters read 0 or empty and `volumeFlagsAtMount()` returns `E_NOT_MOUNTED`; the remount and three unmount/mount cycles succeed |
| Pin validation after a prior mount | Bad geometry is still refused once the worker runs; a valid pin set for a different socket, or differing from the running one in CS, MOSI, MISO or SCK, is refused by `mount()` and `initCardOnly()` rather than ignored; the real pins still mount afterward |
| Double-mount behavior | A second `mount()` returns `SUCCESS` and the volume is still described |
| SPI ceiling probe finds no clean rate | An exhausted probe leaves SCK at the identification rate and says so in `cardWarnings()`. Card-dependent (card-state): the fallback writes a scratch sector |
| Init-time probe CRC | A forced probe-CRC mismatch does not leave sector 0 cached; on a card with a real data CRC the mount that follows succeeds because sector 0 was re-read (card-dependent, data-crc) |
| Worker stopped elsewhere | `stop()` after the worker was stopped some other way returns `E_NOT_MOUNTED`, ends the dead session itself and returns both locks (card-state) |
| A FAT sector that cannot be read fails the mount | The mount fails with the read's own code and describes no volume (card-state) |
| Structural corruption fails the mount | Each case patches one field, proves the patch landed with a re-read, asserts the specific mount code, returns the driver to RAW mode, restores and verifies the restore. Refused-mount session tests (a mount refused after its worker started leaves the worker running and no volume; `unmount()` and `stop()` both say `SUCCESS`); the MBR partition type (only `$0B`/`$0C` mount; `$00`, `$06`, `$0E`, `$07` refuse with `E_NOT_FAT32`); a partition starting at sector 0 (`E_NOT_FAT32`); the MBR boot signature; bytes per sector other than 512 (`E_BAD_SECTOR_SIZE`); a FAT count other than 2; sectors per cluster 0 or not a power of two; root-cluster refusals (a free FAT cell, a bad-cluster mark, no volume left described); total sectors 0 or past the partition; the data-cluster ceiling and floor (65,525), each with the at-limit case that mounts; the boot sector's FAT32-fixed fields and the FAT-mirroring flag; a FAT too small for the clusters the BPB describes. Every case is card-dependent (card-state), and the ones that need a particular volume shape add a second premise (volume) |
| Root directory away from cluster 2 | A root moved to a free cluster mounts, names the moved root's label and counts its free space (card-state and volume) |
| `stop()` returns the status of its final unmount, and a failed one still halts the worker and returns its locks | `stop()` returns the final unmount's failure, writes it to `ERROR()`, still halts the worker, and returns both of the driver's hardware locks (the free-lock count straight after it is the one before any driver ran) (card-state and volume) |
| High-speed negotiation at mount | Under `HS_AUTO` the mount enters no high-speed mode; under `HS_ALWAYS` the mount succeeds whatever the card answers, enters high speed exactly when the card table says the card switches, and `unmount()` leaves it and resets the setting. NOT RUN waiting on high-speed for a card the table holds no answer for |
| RAW mode | `readVBRRaw()` is refused in RAW mode; `bpbRefusals()` passes the card's boot sector and names the rule each changed field breaks; `dataClusterCount()` and `fatClusterCapacity()` give known answers; a repeat `initCardOnly()` returns `SUCCESS`, sends nothing and leaves the clock as set; a CMD0 answered without the idle bit refuses the init (`E_BAD_RESPONSE`); an ACMD41 that never reports ready times the init out (`E_TIMEOUT`); a CMD0 answered `$00` refuses the mount with `E_BAD_RESPONSE`, not `E_NO_CARD`; the init's CMD12 ahead of CMD0, made to draw no R1, waits out its bounded bytes and not a second (`getInitCmd12Us()` from 400 µs to 5 ms), and a plain init's CMD12 also takes under 5 ms; `initCardOnly()` while mounted returns `E_NOT_MOUNTED`; the RAW to FILESYSTEM upgrade mounts the volume the boot sector describes; `readVBRRaw()` succeeds and matches `readSectorRaw()` of the VBR |

The suite's own comparison, restore-record and rate instruments are run on known answers before they are used. Two build arms add tests of their own and declare nothing: `COGMAP_NEG` (the cog-map guard refuses an occupied cog) and `STACK_NEG` (a command after the worker's end mark is broken reports the overflow). The closing test scores that the worker's cog ran at the end of the run (which ends mounted), `unmount()`, `stop()`, that the worker's cog is stopped and that both of the driver's locks are free again.

---

### 4.2 SD_RT_file_ops_tests.spin2

**Purpose:** The delete, rename and move silo: what `deleteFile()`, `rename()` and `moveFile()` do to a directory entry, its long-name pieces, its chain and the free count, plus the name rules `newDirectory()`, `createFileContiguous()` and `rename()` share. Creation (`createFileNew()` and its writes) is the file-write suite's (`SD_RT_file_write_tests.spin2`); `openFileRead()` and its lookups are the read/write suite's; a delete's chain rules are the FAT-chain suite's; a directory's growth by a create is the directory suite's.

**Why we test this:** These calls rewrite directory entries, long-name sets and FAT chains in place. Bugs here show as data loss, phantom or resurrected files, orphaned long-name pieces or a wrong free count.

**How a call is judged.** The call makes the change; the raw-read oracle `isp_rt_filemap` and the driver's raw sector reads then read the card. The verdicts: the entry's 32 bytes before and after (a delete leaves `$E5` in byte 0 and every other byte as it was; a rename the new 11 name bytes and bytes 12 to 31 as they were; a move the source entry byte for byte with the archive bit added in the destination, and the source slot as a delete leaves it); each long-name piece the same way and the oracle's assembly of the set; every chain cell in FAT1 and FAT2, all 32 bits; FSInfo's free count read raw after a `sync()`; and a CRC snapshot of everything else the call may not write. **The fixtures:** every test makes its own in subdirectories A and B of the suite's directory `FOPS` in the root (through the driver, or planted raw through the oracle's builders), reads them back raw before the call (a fixture not as planned scores one failed SETUP check and makes no call), and ends with a CLEAN-UP sub-check. **The signature:** each session sets the driver's clock to a signature date that becomes the creation date of every entry the suite makes; leftovers that carry it are removed at the start and end, and ones that do not are reported and left alone. **The session:** before its first write, in raw mode, the suite plants FAT[1] clean in both FATs and FSInfo valid with a free count the mount trusts, and at the end puts FSInfo and FAT[0]/FAT[1] back as found. The suite needs a volume made by the driver's formatter (FAT32, two FATs, an FSInfo sector of its reserved area).

#### Test Groups

The groups run in this order, after the oracle's known answers (`selfCheck()`) and the worker-cog test.

| Group | What it proves |
|-------|----------------|
| `deleteFile()` | A file with a chain and a long name, and an empty directory; the refusals (`E_FILE_OPEN` for a file handle, a directory handle and a working directory, `E_DIR_NOT_EMPTY`, `E_FILE_PROTECTED` for read-only, hidden and system entries, `E_INVALID_PARAM` for the dot entries and a path ending in `./` or `../`, `E_FILE_NOT_FOUND` for the volume label and for a name longer than 8.3); a stored name with a forbidden character; long-name sets across a sector and a cluster, wholly in the sector before a short entry first in its own, starting two sectors back, sets that are not the file's (another checksum, broken ordinals, one piece more than a name can have), directories of long-name pieces; the long-name step failing after the chain was freed; an emptiness check whose read fails |
| `deleteFile()` and `rename()` in a working directory that is not the root | Delete of an empty directory and of a file with data, and a rename, with a working directory below the root |
| `rename()` | In place with bytes 12 to 31 kept; the archive bit; the bytes another system owns; the last component of the new name; the refusals (not a file name, not found, `E_FILE_EXISTS`, `E_FILE_OPEN`, `E_FILE_PROTECTED`); a directory with a file open in it; long-name pieces and both failure orders (short-entry write, then marking); a name that starts with `$E5` (stored `$05`); upper case; a lookup in any case; an extension rearrangement |
| `moveFile()` | Between directories with the chain kept; by stored name bytes; a duplicate name; into the root; the refusals (same directory, a directory as source, `E_FILE_OPEN`, no destination, a file as destination, `E_DISK_FULL`, `E_DIR_FULL`, a directory read that fails); into a full directory that grows by one zeroed cluster; into the last slot; long-name pieces. After the same-directory refusal the caller's working directory is where it was (a relative `changeDirectory()` of the file's name returns `E_FILE_NOT_FOUND`, not `E_NOT_A_DIR`); the driver's documentation does not state this clause |
| Names are refused whole | The names `newDirectory()`, `createFileContiguous()` and `rename()` refuse: too long, forbidden characters, not a file name |
| `createFileContiguous()` | Into a directory with no free slot, which grows by one zeroed cluster for the entry |

**Card-dependent tests (NEEDS volume).** The tests that need two sectors in a cluster (long-name sets across a sector, a short entry first in its sector, a set of twenty-one pieces, the long-name marking that fails, the emptiness check whose second sector cannot be read, a rename whose write or marking fails, a directory read failing in a move) are NOT RUN on a volume of one sector per cluster, and the twenty-piece set that starts two sectors back needs four; the volume-label test is NOT RUN when the root holds no label entry or a file or directory of the root has the label's stored name. Each premise prints before its NOT RUN and each listed test declares its checks. Not tested, and said so: `E_NOT_MOUNTED` with no volume, a move or rename whose directory chain is cyclic, a hidden or system file as `moveFile()`'s source, and the working directory after `moveFile()`'s other exits.

---

### 4.3 SD_RT_read_write_tests.spin2

**Purpose:** The file-read silo: `openFileRead()`, `readHandle()`, `fileSizeHandle()`, `eofHandle()` and `closeFileHandle()` of a read handle, each judged by what raw sector reads show on the card. What a write puts on the card is the file-write suite's; `tellHandle()` and every seek are the seek suite's; a handle of a directory is the directory-handle suite's; a reader and a writer on one file at once is the multihandle suite's.

**Why we test this:** Data integrity is the most critical property of a storage driver. The P2 driver uses the streamer for bulk transfers, so the timing between the SPI clock smart pin and the streamer data path must be exact; a single-bit error is silent corruption. The suite reads files whose every byte is known and refuses to trust any driver call as the oracle of another.

**How a read is judged.** Every file a read opens is written through the file-write calls (`createFileNew()`, `writeHandle()`, `closeFileHandle()`) with the raw-read oracle's position pattern, keyed by the run's nonce and the file's own salt, so no byte of an earlier run can pass for this one. Before any test reads it, the file is confirmed raw through `isp_rt_filemap`: exactly one live entry of the name holding the size and, for a file with data, a data cluster; the chain in FAT1 as long as the size needs, FAT2 equal to it; every byte below the size the pattern. A read is then judged byte for byte against the bytes the oracle reads raw at the same file offsets through that chain, and `fileSizeHandle()` against the entry's `DIR_FileSize`. **A read writes nothing:** each test takes a CRC snapshot after a `sync()` (FSInfo, each FAT's first sector, every sector of the root's chain and of the chains it reads, and the FAT sectors holding their cells), and no sector may differ after the calls, a damaged chain included.

**Plants.** Some cases plant one field of an entry or one FAT1 cell raw; FAT2 keeps the chain as written. Each plant is read back, put back in the test that made it, and the put-back read back and scored; a failed put-back stops every later plant. Every session starts from FAT[1] planted clean in both FATs, and FAT[1] of both FATs is written back raw after the last unmount, since a session that met `E_BAD_CHAIN` leaves the volume marked for repair. The suite needs a FAT32 card with two FATs and an FSInfo count of known size; a test whose snapshot would not fit the table (a root or directory longer than the formatter's fresh one) is NOT RUN with that reason, and the declaration accepts none, so an unprepared card fails the run. No test is card-dependent.

#### Test Groups

The suite runs in this order.

| Group | What it proves |
|-------|----------------|
| Operations before mount; the worker's cog; the oracle | `openFileRead()` before any mount fails; the worker runs on its mapped cog; the oracle's `selfCheck()` (`instrument ok` / `instrument BROKEN`), the card's records (`cardCheck()`) and the card's identity |
| Opening a file by its name | A name starting `$E5` is opened by that name; a file stored upper case opens by its upper-case and mixed-case spelling |
| The volume marked for repair, one finding per session | Two sessions, each with one `E_BAD_CHAIN` finding planted raw: a read's short count with its handle left open (only the handle's error latch records it, and `unmount()` reports it), and a refused open of an entry naming cluster 1 (only the command dispatcher's latch records it, `unmount()` returns `SUCCESS`); each leaves FAT[1]'s clean-shutdown bit clear in both FATs |
| `readHandle()` of written files | A whole small file (size, bytes, then `eofHandle()` TRUE and a read returning 0, both with no error); a count of 0 (moves nothing); a count past the end (returns what the file holds, writes nothing past it); a negative count (`E_INVALID_PARAM`, moves nothing); one call of 1025 bytes across two sector boundaries; 512-byte calls each starting where the last ended; 300-byte calls across every sector and cluster boundary of a file of two clusters and one byte |
| An empty file | Created and closed with no write (cluster 0, size 0): size 0, `eofHandle()` TRUE, reads return 0, nothing changes |
| `openFileRead()` refusals, and a read-only file | A name the root does not hold, names that are not 8.3 (nine characters, four after the dot, a second dot) and an entry planted as a volume label each return `E_FILE_NOT_FOUND`; a read-only file opens and returns its bytes |
| `openFileRead()` of entries planted raw | A first cluster of 1, past the volume or 2^31 and above, with a size and with none: `E_BAD_CHAIN`, the cluster judged before the size; a size and no first cluster; sizes above `MAX_FILE_SIZE`: `E_FILE_TOO_LARGE`; sizes of 2 GiB and of `MAX_FILE_SIZE` open (size read unsigned); an empty entry naming another file's cluster opens and that cluster is never read |
| `readHandle()` over a first cluster's cell planted in FAT1 | A link of 0, of 1, the bad-cluster mark, past the volume's last cluster and an end mark before the size end the read with the specific error; a link back to itself is followed up to the size |
| `readHandle()` over card read failures | A data sector that cannot be read returns the bytes before it with `handleError()` `E_CRC_ERROR`, then the error with nothing moved, and the next read after disarming goes on; the same for a FAT sector at a cluster boundary; the close reports the error |
| `openFileRead()` of paths | Absolute paths one and two levels deep; a path open leaves the working directory alone; a directory and the dot name return `E_NOT_A_FILE`; a path through a directory entry naming cluster 0 returns `E_BAD_CHAIN`; a directory search meeting an unreadable second sector returns the read's own code |
| Handles | `readHandle()` of a write handle is accepted (0 at the end, -1 `E_INVALID_PARAM`); a closed read handle returns `E_INVALID_HANDLE` on every call, also after another open takes its slot; values that are not handles (-1, the slot count, `POSX`, `NEGX`) return `E_INVALID_HANDLE` |
| End of session | Every file and directory the suite made is gone and FSInfo holds the free count found at the start (less any cluster the root gained); `openFileRead()` with no volume mounted (after `unmount()` and in raw mode) returns `E_NOT_MOUNTED`; FAT[1] after the main session reads marked for repair; FAT[1] is written back as found |

---

### 4.4 SD_RT_directory_tests.spin2

**Purpose:** The directory silo: `newDirectory()`, `changeDirectory()` and directory growth, each judged by what raw sector reads show on the card. Listing a directory is the directory-handle suite's (§4.12) and the suite makes no listing call: every "is it there" is a raw scan of the directory.

**Why we test this:** Directory operations write the FAT32 directory table — 32-byte entries, clusters for new directories, the `.` and `..` self and parent references, and chains that must grow when a directory fills. The working directory is per cog state that every relative path depends on.

**How a call is judged.** The oracle `isp_rt_filemap` reads the card through raw sector reads alone. A new directory: exactly one live entry of the name in the parent, the directory attribute alone, size 0, naming a cluster that read free in both FATs before the call; that cluster ended in both FATs; its first sector starting with `.` naming itself and `..` naming the parent's first cluster (0 for the root); every other byte of the cluster zero in every sector. A working directory: the calling cog's working-directory sector (`debugGetDirSec()`) is the first sector of the cluster the directory's entry names, and a relative create made next lands there. A directory that grows: its chain one cluster longer, FAT1 and FAT2 equal along it, the added cluster free before and zero outside the new entry's slot. Nothing else changed: the FAT window around the clusters a call can take, the parent's sector byte for byte outside the new slot, and a CRC snapshot of the parent directory, both boot records and the data clusters the call can take. FSInfo after `sync()` has the free count lower by the clusters taken and a next-free hint naming a data cluster. A refusal is judged the same way. What a call is expected to do comes from the raw state before it: a directory whose first free slot is the last slot of its last cluster grows before the slot is used, one with no free slot grows on demand, any other takes its first free slot; the clusters a call takes follow the allocator's rule read from the raw FAT.

#### Test Groups

The groups run in this order. The suite needs a volume made by the driver's formatter (the declared counts assume its short root, default label and sequential allocation), a known FSInfo count and enough free clusters. It writes back FAT[1] and, when the past-4-GiB group planted one, FSInfo's next-free hint after the last unmount, and removes its directories and files at the end (an earlier run's leftovers first).

| Group | What it proves |
|-------|----------------|
| Setup | `changeDirectory()` before mount returns an error; the worker's cog; a name longer than 8.3 returns `E_FILE_NOT_FOUND`, not the directory it begins like; the oracle's `selfCheck()` and the card's records |
| `newDirectory()` | In the root, with a lower-case name, in the working directory, by a relative path, by an absolute path, and into a deleted slot before the directory's end mark (which it takes, not the end mark's) |
| `changeDirectory()` | A subdirectory, a nested one, `..`, `/`, absolute and relative paths of several components, `.` alone and `./SUB`, `../..` |
| `changeDirectory()` refusals | Each leaves the working directory where it was: `..` in the root, no such name, a name longer than 8.3, a file, an empty file whose entry names cluster 0, a path through a file or an empty file, the volume label, a directory read that fails (the read's own code); a directory entry other than `..` naming cluster 0 or a cluster past the volume is refused with `E_BAD_CHAIN` by `changeDirectory()` and by `newDirectory()` through it; a path through an empty file is refused by both with `E_FILE_NOT_FOUND` without marking the volume for repair (FAT[1] read raw after the unmount, in a session of its own). The volume-label test is NOT RUN (volume) when the root holds no label entry |
| Nested directories | Five directories nested, each level's dot entries, a create in the fifth level, and the climb back with `..` |
| `newDirectory()` refusals | The name taken by a directory and by a file (`E_FILE_EXISTS`); names that are not file names (`E_INVALID_PARAM`, whole); a missing parent; a full volume (`E_DISK_FULL`); a full parent at its size limit (`E_DIR_FULL`) and on a full volume (`E_DISK_FULL`); a cyclic parent chain (`E_BAD_CHAIN`); and a card failure at each step after the slot is found: the allocation's FAT1 write, the zeroing of the new cluster, the write and the read-back of its `.` and `..`, and the read and the write of the parent's entry sector, each leaving the card as documented |
| `newDirectory()` zeroes the cluster it takes | A cluster written raw with the run's pattern holds `.` and `..` and is zero from there on; a create into a directory whose first sector is full takes the first slot of its second sector (NOT RUN, volume, on a volume of one sector per cluster) |
| Directory growth | A create into the last slot of a directory's last cluster, and into a cluster's last slot that is not the directory's last; a full directory grown on demand by `createFileNew()` and by `newDirectory()`; `newDirectory()` into its parent's last slot; a last cluster whose link is 0, 1, the bad-cluster mark or past the volume, refused with nothing written; a `newDirectory()` whose parent grew and which then failed (its own cluster refused, its entry's write refused), leaving the parent one zeroed cluster longer that the next create uses; a directory made in a root whose first cluster has no free slot (entry past that cluster, `..` 0, `changeDirectory()` in and out); a full volume and the size limit |
| A directory growth that fails is undone | The allocation, the zeroing and the link of a growth failing, each undone and then retried |
| `deleteFile()` of a working directory | Refused with `E_FILE_OPEN` before the emptiness check; once the cog has left it, the same delete returns `E_DIR_NOT_EMPTY` |
| No volume mounted | `newDirectory()` and `changeDirectory()` return `E_NOT_MOUNTED` and change nothing, after `unmount()` and in the raw mode `initCardOnly()` leaves; after the next mount the working directory is the root |
| A directory past 4 GiB | A directory past LBA 8,388,608 and a file's entry in it are written at their own sectors, and the sectors 4 GiB lower do not change |
| Clean-up | Every directory and file is removed and FSInfo holds the count found, less any cluster the root gained; FAT[1] (and, if planted, the hint) is written back as found |

**Card-dependent tests (NEEDS volume).** Four tests are listed: the create into a directory whose first sector is full (a cluster of two sectors or more), the directory past LBA 8,388,608 (a free cluster above 4 GiB), the sectors 4 GiB below it (a lower cluster outside the root's chain) and the hint write-back (the past-4-GiB group planted one); each prints its premise before its NOT RUN and declares its checks. What the rest of the volume holds is not on the list: a volume that is not the formatter's fresh one (a root that cannot be filled and cut back exactly, more than 256 free clusters scattered below the growth) fails the declared run. The root-spanning test fills every free slot of the root's first cluster raw, then restores the root, its chain, its FAT cells and the count. Not tested, and said so: `newDirectory()`'s `E_IO_ERROR` for a read-back that differs from what was written (no proven hook changes the bytes a read returns).

---

### 4.5 SD_RT_seek_tests.spin2

**Purpose:** The seek silo: `seekHandle()` and `tellHandle()`, and `eofHandle()` after a seek, each seek judged by what raw sector reads show on the card at the sought offset. The seek of a directory handle is the directory-handle suite's; a write followed by a seek on one handle is the interleaving suite's (§4.17a); `readHandle()` and `eofHandle()` at open are the read suite's (§4.3).

**Why we test this:** A seek makes the driver locate the cluster and sector of any byte position by following the FAT chain and computing the offset within a sector. An error produces reads from the wrong place — silent data corruption that is hard to diagnose in an application.

**How a seek is judged.** Every file a seek moves through is written through the file-write calls with the raw-read oracle's position pattern, keyed by the run's nonce and the file's own salt: no two positions below 4 GiB hold the same long, so a seek that lands anywhere but the sought offset reads bytes the card does not hold there. Before any test seeks in it the file is confirmed raw through `isp_rt_filemap`. Each seek is judged three ways: its status, `tellHandle()` at the sought position, and the bytes the next `readHandle()` returns, compared byte for byte with the bytes the oracle reads raw at the same file offsets through the chain. A refused seek is judged by its code, by `tellHandle()` still at the old position and, where the test says so, by the next read returning the card's bytes from there. **A seek writes nothing:** each test takes a CRC snapshot after a `sync()` (FSInfo, each FAT's first sector, the root's chain, the chains of the files it seeks in and the FAT sectors holding their cells), and no sector may differ afterward, a damaged chain included. The plants, the FAT[1] clean plant before each session, and the write-back of FAT[1] after the last unmount are as in §4.3. A test whose snapshot would not fit the table is NOT RUN with that reason, and the declaration accepts none.

#### Test Groups

The groups run in this order.

| Group | What it proves |
|-------|----------------|
| Setup | The oracle's `selfCheck()`, the card's records and identity, FAT[1] planted clean before the first mount; files an earlier run left are removed |
| The volume marked for repair by a seek | A session of its own with an early end of chain planted raw, whose only `E_BAD_CHAIN` is a seek's, leaves the clean-shutdown bit clear |
| `seekHandle()` and `tellHandle()` on a read handle | On a file of three clusters and 700 bytes: `tellHandle()` at open and after a read; inside one sector forward and back; to sector boundaries and across sectors; to each cluster's first and last byte forward; backward to a cluster other than the first, to each cluster's first byte and to 0; to where the handle already is; from a read that ended on a sector boundary and back into the sector it finished, which must be read from the card again; a read past the end of the cluster a seek landed on; `eofHandle()` after seeks |
| `seekHandle()` to the size | A size that is not a multiple of 512, a size of whole clusters, and a size of a cluster and a sector; for the last two, the read of the last sector failing, and the handle already holding the last sector, which is not read again. The cluster-and-a-sector case and the two cases built on it are card-dependent (volume): NOT RUN at 512-byte clusters, where a multiple of 512 that is not a cluster multiple does not exist |
| `seekHandle()` and `tellHandle()` refusals | Positions above the size, unsigned, up to `$FFFF_FFFF`; an empty file; a closed handle; values that are not handles |
| `tellHandle()` and `seekHandle()` on a write handle | `tellHandle()` follows writes on a new file; seeks on a write handle that holds nothing unwritten |
| `seekHandle()` over a damaged chain | Planted in FAT1: a link of 0, of 1, the bad-cluster mark and past the volume's last cluster; a chain that ends before the size; a first cluster linked to itself; a size of `MAX_FILE_SIZE` over a cycle of two clusters so that positions of 2 GiB and over are reached and each lands in the cluster its index names (marked NOT RUN, with a volume premise, when the first two clusters' cells lie in different FAT sectors, where every hop would read the card; that test is not on the declaration's list); a FAT sector that cannot be read during the walk |
| End of session | The files are removed and FSInfo's count is back where it started, less any cluster the root gained; FAT[1] is written back as found |

Three tests are listed as card-dependent, all on the volume: the three size cases above, each declaring its checks.

---

### 4.6 SD_RT_multicog_tests.spin2

**Purpose:** Validate multi-cog safety — the singleton driver pattern, the worker's first-come, first-served handling of calls from multiple P2 cogs, concurrent reads and writes from those cogs, per-cog results and per-cog error isolation (including under an injected read failure), one file shared between cogs, and the arrival queue's behaviour around `stop()`.

**Why we test this:** The P2 has 8 cogs that share hub memory. The SD driver uses a single worker cog for all SPI I/O. Each calling cog posts its request in a slot of its own and the worker serves the requests in the order they were queued, answering each cog in its own slot, so one cog's call, result, handle and `error()` are its own and no call waits for another cog's answer. If that fails, concurrent cog access produces crossed results, garbled data, or deadlocks. These tests launch worker cogs (cogs 3 and up) that use the driver simultaneously, and up to five caller cogs for the queue tests. Where a test claims cogs worked at the same time, each cog's span is stamped with `getct()` and the spans must overlap; every staging step is read from the driver's own state and judged.

#### Declaration

**The declaration.** The suite declares every test it opens, in the order of the groups below, the cleanup, the write-back of FAT[1] and the closing test. No test depends on the card. A build with `RT_USER_BUILD` has no worker queue block, so the arrival-queue tests that read the queue block (the ring, a cog that asks again, `stop()` with cogs queued, the answer order) are NOT RUN there for the build (`NEEDS build`, naming `SD_INCLUDE_STACK_CHECK`) and are listed; in any other build they are fixed tests. The suite reads the card's CID raw before it writes (every build carries the register tier), saves FAT[1] of both FATs before its first write and puts it back raw after the last unmount, scoring the write-back, because the injected read failure latches the volume's I/O-failed flag. It records the card's free sectors and the root directory's cluster chain at the start and ends by requiring the free sectors, plus the sectors the root grew by, to equal the start; a worker the wait gave up on is recorded as left running, never stopped, and publishes nothing into a later group.

#### Test Groups

**Group 1: Singleton Pattern Verification**

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| First `start()`, then a second | `start()` | A valid cog ID, then the worker's mapped cog again with `error()` `SUCCESS` (a refused call's failure having been in the slot) | No duplicate cog allocation |
| Driver worker runs on its mapped cog | `start()` | Cog 2 | The cog map holds |

The mount is a setup step, not a test.

**Group 2: Other Cogs Call `start()`**
Once `start()` has returned on one cog, worker cogs call `start()` together: each finds the running worker and returns its cog with `error()` `SUCCESS`, no second worker is launched and no hardware lock is taken. (Two cogs calling `start()` on a stopped driver at the same moment is outside the contract, which has `start()` called from one cog.)

**Group 3: Concurrent Read Operations**
3 worker cogs simultaneously open and read the same file, close it, and their spans overlap. The arrival queue serves every cog, and the test fails on a deadlock, an unserved cog or a failed close.

**Group 4: Stress Test — rapid concurrent open, read and close**
Each of 3 worker cogs performs 10 iterations of open/read/close cycles in a tight loop, checking every call; every worker completes, none crashes and their loops overlap.

**Group 5: Per-Cog Results Under Contention** (and the handles held at once)
Each worker has its own file of its own length; for 200 rounds it asks the size, seeks to a position no other worker uses, asks the position back and reads the whole file, and every answer is checked against that worker's own values. This is a regression guard only: nothing in it forces a window in which one cog's answer could reach another, so the enumeration group below is the one that discriminates.

Every worker holds its handle open until all have opened theirs, and the test then requires the handles to be valid and pairwise different.

**Group 6: Concurrent Directory Enumeration**
Two cogs each list a different directory repeatedly while opening each file they are handed. Every entry a cog receives (the 32 bytes behind the pointer, `fileName()`, `attributes()`, `fileSize()`) must be an entry of its own directory with that file's own size, and every listing returns exactly that directory's entries and ends cleanly. The first cog holds each entry it is handed until the other cog's next open has completed, so the other cog's open falls between the listing call and the reads of the entry; the second keeps listing until the first has finished, and a hold must end that way in each half of the first cog's listings.

**Group 7: Per-Cog Error Storage**

| Test | What We Verify | Why |
|------|----------------|-----|
| `error()` for the calling cog | A refused call, a succeeding call and a refused call, each read back at once, then the same alternation with an async operation between | The slot is the calling cog's own and every operation writes it |
| One cog's call does not disturb another cog's slot | The worker's slot and this cog's slot hold different values (`E_INVALID_HANDLE`, `E_FILE_NOT_FOUND`, `SUCCESS`) in both orders, and each is read after the other cog's call | A shared slot would show the other cog's value whichever cog called last |
| One cog's reads fail under a sticky fault while another cog's calls succeed | The faulting cog's every read returns `E_CRC_ERROR` with `error()` `E_CRC_ERROR`; the healthy cog's every read returns the file's bytes with `error()` `SUCCESS`; this cog's slot is its own; `handleError()` read by this cog and the close return the first failure | Error isolation under load |

**Group 8: Concurrent Writers** — three cogs each create a file of their own and write four sectors of their own pattern, overwriting the source buffer as each write returns; the write loops share an instant, and each file is read raw through its own FAT chain (not through the driver's reads) and holds its writer's pattern.

**Group 9: One File Shared Between Cogs** — a reader on another cog sees only what the writer has published (`syncHandle()`, the close), never an unsynced write; while one cog holds a file open for writing another cog's `openFileWrite()` returns `E_FILE_ALREADY_OPEN` and its `deleteFile()` `E_FILE_OPEN`, a handle works on a cog other than the one that opened it, a closed handle is refused `E_INVALID_HANDLE` on any cog, and another cog may then open the file for writing.

**Group 10: A Second Cog Mounts** — a second cog's `mount()` while the first cog's handle is open mounts nothing: the handle stays valid and the card is read exactly as often as one cog's mount, open, read and close read it.

**Group 11: `stop()` While Another Cog Calls the Driver** — `stop()` waits out another cog's call, every call after the first refusal is refused, and the pair of locks is returned.

**Group 12: The Arrival Queue**

| Test | What We Verify |
|------|----------------|
| A session holds exactly two hardware locks, and none is left after `stop()` | Lock accounting |
| The ring keeps every entry | Ten FIFO rounds (five callers released in descending id order behind a hold, queued together in arrival order, served so) wrap it, and six callers queued at once are served in order |
| A cog that asks again on its answer joins the back of the queue | No cog is served twice ahead of others |
| `stop()` with cogs queued before and after it | Those before are served, those after drained |
| An answer is read only once complete | A drained cog reads `E_NOT_MOUNTED`, not its previous status, with the publish gap shown to have been taken by the clock |
| `stop()` while five cogs call the driver | Each finishes and `stop()` returns the pair of locks |
| Two cogs stop the driver at once | Both return `SUCCESS` with the pair returned |
| A `stop()` that read liveness before another cog's `stop()` finished | Still returns `SUCCESS`; the first `stop()` is read as returned while the second's call is still pending (judged by state, with no time bar) |
| An append that takes the queue lock after the close | Refuses: the queue stays closed to it |
| The orphan check reads the tail under the queue lock | An append made just before it is not answered by it |

**Cleanup.** The suite's files are removed (an entry in its directories that it did not make is emptied out and counted), the card's free sectors plus the root's growth equal the start, the worker still runs, FAT[1] is written back, and the closing test scores the session end.

---

### 4.7 SD_RT_multihandle_tests.spin2

**Purpose:** Validate the V3 multi-file handle API — independent file positions, handle limits, single-writer policy, handle lifecycle, sync, and EOF detection.

**Why we test this:** The V3 API allows up to 6 simultaneously open files, each with its own position, buffer, and state. This is critical for applications that need to read configuration while writing logs, or process multiple data streams. Each handle has a 512-byte per-handle buffer that eliminates cache thrashing — testing verifies these buffers are truly independent.

#### Test Groups

A handle is treated as opaque: its low byte is the pool slot, the only part of a handle value the suite asserts; anything else is checked only for distinctness. The suite returns every cluster it takes (free space at the end equals the start) and writes FAT[1] back as it found it. The fault-injection tests need `SD_INCLUDE_TEST_HOOKS` (`setTestFailWriteAfter()`, `setTestFailSector()`, `setTestFailReadAfter()`, `setTestEntrySize()`, `setTestInvalidateCaches()`, `testInvalidateCacheRange()`) and raw sector access (`SD_INCLUDE_RAW`) locates a file's first sector. No test is card-dependent. A build that overrides the pool (`-D RT_MAX_OPEN_FILES_1` or `RT_MAX_OPEN_FILES_8`) runs only the pool groups (allocation, limits, slot reuse, recycling) and the fixtures around them, so the declaration differs there.

#### Test Groups

The groups run in this order.

| Group | What it proves |
|-------|----------------|
| Handle Allocation | Four opens on an empty pool give distinct handles in slots 0 to 3; with a full pool and slots 3, 1, 4 closed the next three opens take slots 1, 3, 4 |
| Independent Handle Positions | The same file on two handles keeps independent positions |
| Single-Writer Policy | A second write-open returns `E_FILE_ALREADY_OPEN`; a read-open while the file is open for write succeeds, and a write-open while it is open for read; `createFileNew()` on a file open for write returns `E_FILE_EXISTS`; a write-open succeeds again once the writer closed |
| Handle Pool Limits | On a full pool `openFileRead()`, `openFileWrite()`, `createFileNew()` and `openDirectory()` each return `E_TOO_MANY_FILES`, and a refused create leaves no file behind; a handle value of `MAX_OPEN_FILES` is refused by every handle method; `writeHandle(-1)` and `closeFileHandle(-1)` return `E_INVALID_HANDLE` |
| Handle Pool Slot Reuse and Recycling | A closed slot is handed back and the open after is refused; with a file slot and a directory slot closed, a file open takes the file's slot and a directory open the directory's |
| Wrong Kind of Handle | `closeFileHandle()` and the file methods on a directory handle, and `closeDirectoryHandle()` and `readDirectoryHandle()` on a file handle, return `E_NOT_A_DIR_HANDLE` and the handle stays open |
| Transfer Counts | `readHandle()` with a count of 0 returns 0 and leaves the position; with -1 returns `E_INVALID_PARAM` and leaves it |
| `handleError()` | `E_INVALID_HANDLE` on a closed handle and on -1, `MAX_OPEN_FILES` and 99 |
| Invalid Handle Parameters | `readHandle()`, `seekHandle()`, `tellHandle()`, `fileSizeHandle()`, `syncHandle()` of -1 or 99 return `E_INVALID_HANDLE`, `eofHandle(-1)` reports TRUE with it in `ERROR()`, and a double close returns it on the second call |
| Use-After-Close; EOF Detection | Read, seek, tell, size and end-of-file calls fail on a closed handle; `eofHandle()` is correct at the start, after a full read and after a seek back |
| Cross-Handle Cache Coherence | A read handle sees another handle's flushed overwrite |
| Interleaved Writers | Three files written interleaved a sector at a time each hold only their own bytes, read back through fresh handles |
| Cache Range Invalidation Across Sector 2^31 | A range that crosses sector `$8000_0000` clears a tag inside it in all three caches and leaves a tag one sector below and one above alone (sector numbers are unsigned) |
| Files With Open Handles | `deleteFile()`, `rename()` and `moveFile()` of a file with an open handle return `E_FILE_OPEN` |
| Directory Handles And The Pool | `closeDirectoryHandle()` releases its slot; a directory handle shares the pool with file handles; several directory handles at once; a file and a directory handle coexist |
| `syncAllHandles()` | Flushes several write handles, and with a read and write mix |
| Three Files Open At Once; Writer And Reader Open At Once; Reader and Writer on One File | Three files open and each read back with its own data; the same file open for write and read; a reader opened before the writer's sync sees the old size and bytes, and after the sync the new size, not at EOF, with the new bytes |
| Reader on a Sector Boundary (three groups) | A reader that stopped on a sector boundary reads on past it after another handle rewrites the sector that ends there, and a reader that seeks back into that sector reads the new bytes; the same after the other handle's write of that sector fails (the reader reads the bytes the card holds, the sync is retried, and the writer's close reports the first failure latched on it) and after the driver's re-read of the sector fails as well |
| Stale Handles | A closed handle whose slot was reissued is refused by every handle method, and the reissued handle's position, size and file bytes are untouched |
| Seek To The Exact Size | For a one-cluster, a two-cluster and a cluster-plus-sector file, a seek to the size returns `SUCCESS` and a write there appends; after a remount each file keeps every byte and the append follows |
| Seek To A Nearby Position | Forward and back seeks read and write at that position; after a remount the rewritten bytes and size are right |
| A Failed Step To The Next Cluster | A read at the end of a cluster whose FAT read fails returns `E_CRC_ERROR` after that one card read, and the same read made again returns the bytes of the second cluster, not of the sector after the first |
| Unmount With Open Handles | `unmount()` with a dirty write handle, a read handle and a directory handle open returns `SUCCESS`; after it every handle method returns `E_NOT_MOUNTED` and `handleError()` of each handle held across it `E_INVALID_HANDLE`, also after the remount and once their slots are reissued; the dirty write handle's size and bytes read back from the card |
| Unmount Reports Handle Failures | An `unmount()` whose dirty write handle cannot be flushed returns `E_WRITE_REJECTED`, releases the handle and the append that did not land is not there after the remount; `unmount()` returns a failure latched earlier on a handle whose data landed, and the file holds every byte of both writes |
| Files Of 2 GB And Over | `isHandleError()` is TRUE for -1 to -255 and FALSE for every size and position; `createFileContiguous()` above `MAX_FILE_SIZE` returns `E_FILE_TOO_LARGE` and creates nothing; a file of 2 GB + 512 bytes opens with its whole size; seeks to 2 GB and over succeed and a seek past the size is refused; a write across 2 GB leaves the size and reads back after a remount; an entry above `MAX_FILE_SIZE` is refused by `openFileRead()` and one at the cap opens; `deleteFile()` frees the 2 GB chain |
| Free Space Accounting | Free space after the clean-up equals free space at the start |

---

### 4.8 SD_RT_multiblock_tests.spin2

**Purpose:** Validate CMD18 (READ_MULTIPLE_BLOCK) and CMD25 (WRITE_MULTIPLE_BLOCK) multi-sector transfers — the streamer-based bulk I/O path that provides 4-5x throughput over single-sector transfers.

**Why we test this:** Multi-block transfers are the performance-critical path. They use SD commands CMD18/CMD25 which keep the data bus active across sector boundaries, avoiding per-sector command overhead. The streamer handles continuous data flow, and the CRC must be validated for each sector within the multi-block sequence. Any timing misalignment between streamer and SPI clock corrupts all subsequent sectors in the transfer.

#### Test Details

**How the suite is built.** The card is initialized with `initCardOnly()` (RAW mode), so a raw write is not a write of a volume session and nothing is written to FAT[1]. The scratch region is a set of whole clusters of the data area chosen by the scratch gate: the suite writes nothing until it has read the card's boot records and found every sector it will write inside the data area, in clusters the FAT calls free. A card that is never written, or whose gate refuses, skips every test that writes and runs the rest, printing why; that run opens fewer tests than it declares and scores the refused setup, so it fails by construction. Every sector's data is the run's nonce pattern at a position of its own, so no two sectors of the region hold the same bytes and no run's data matches another's; the region ends in a 256-sector range whose sectors differ from one another and from every other sector, which the long writes fill and the long reads read. Every multi-block write into the region is fenced: the sectors just before and just after its range are written first with content of their own and must still hold it afterwards. A buffer a read fills is first filled with the complement of what it must hold, so a byte the read did not write cannot match. Every successful transfer is also judged by its other channels, each first set to a value the call must replace: `lastRawSectorCount()` is the count asked for and `ERROR()` reads `SUCCESS`; a read's failure path reads clear (the helpers still accept 5 only as the old record of a garbled CMD12 reply, which no read sets now and test 36 holds at none; a refused read leaves it at 8 first); a write's failure path reads clear and it sent no CMD12 stop (`getTestCmd12StopCount()` unchanged; a refused write leaves the path at 14 first). The sectors at the card's end are written by the write tests only outside every partition the MBR lists, or only when the driver wrongly accepts a write it must refuse; the read test whose tail has nothing in it to tell a shifted read by also plants the tail when every tail sector is in a cluster free in every FAT or in slack past the volume's last cluster and inside partition 1 (and no other MBR entry reaches it), after printing the tail's original bytes as `RESTORE-CARD` / `RESTORE` lines that `tools/restore_replay.py` reads, and prints `RESTORED` after the proven put-back. Every such write is put back and read back. What the card is known to do comes from the card table (`isp_rt_cards`) keyed by the CID: a limb that needs it is NOT RUN where the table holds no answer, or (the honoured CMD23 path) where the table records that the card lacks it, and a test whose expected outcome needs the card to behave a way the table cannot judge (the content at the card's end) is NOT RUN on a card that does not, after printing the reading that decided it.

**A read stop that is not confirmed is recovered and the read made again, and no read ends on failure path 5.** A multi-block read whose stop the driver could not confirm (the CMD12 reply not exactly `$00` or `$04`, or the status check after it not clean), even when every sector arrived, does not stand as a success: it raises the card state to `CST_UNCONFIRMED`, the call's own recovery ends and proves the card, and the read is made once more; the call returns the second read's status. The recovery and the retry are counted once each (`getRecoveryCounts()`) and the card reads READY afterwards (`cardState()`). A card that cannot be recovered, or whose retried read does not end confirmed, fails the call with the card's state (`E_CARD_NEEDS_POWER_CYCLE`). Failure path 5 is no longer set by any read: test 36 holds that none of the suite's reads recorded it, on any card, and test 35 counts a read that recorded it as one whose status disagrees with its path. Whether a card's own reply is the cause of an unconfirmed stop is the card table's answer, and it decides which tests can be held. On a card the card table records as replying cleanly to the CMD12 that stops a multi-block read (its "CMD12 garbled" column NO), a recovery during an ordinary read is a failure of the check its read is judged by, and a card-dependent test fails a run in which any read the suite made needed one. On a card the table records as garbling that reply (YES), or whose column holds no answer (UNKNOWN, never read as NO), a read of the suite may be recovered and made again by the card's own doing, so the tests whose question such a recovery leaves unanswered are NOT RUN for the card's state, after a premise line naming the column. On a card the table does not hold they are NOT RUN for the card's identity, after a premise line naming the unknown card. That is where the three counterfeit catalog cards fall: they store CID byte 15 as `$00`, so `findCard()` never finds them, and their rows' UNKNOWN column is never read. The column covers the stop of a READ only: Table 7-3 gives CMD12 an R1b reply there, and every row that is not a counterfeit records NO by that table. The reply to the stop of a write is not defined the same way (7.3.3.1), so no column judges it. Every one of these decisions reads the table, never a value the driver under test computed. When the CMD23 path finds the card still sending after the last block, the driver turns CMD23 off and stops the stream with CMD12. If that stop is not confirmed, the driver ends the card, sends no CMD13 into a card that may still be streaming, raises the state and recovers it, and the read is made once more. A forged demotion tests both outcomes (`setTestForceCmd23Demotion()`). On any card the demoted read whose stop and end are forged unconfirmed (test 28) returns SUCCESS with both sectors counted on a clear failure path, one recovery proven and one read retried, the card READY, and records the stop's reply (`RF_READ_STOP` in `getLastReplyFault()`, with the CMD12's R1). A CMD12-path read whose burst expired and whose end's verdict is forged unconfirmed (test 30) is recovered and repeated the same way. Those reads are the hooks', and a recovery they cause is expected; a CMD12-path read the card stopped unconfirmed by itself, before a hook was reached, is a recovery the table judges. A read that a data CRC mismatch cut short, and whose CMD12 stop then fails, is a different case: it fails, and it reports the mismatch, not the stop (`E_CRC_ERROR`, failure path 7, never the 3 of a short read with no cause). Two hooks force it on any card, a forced data CRC mismatch (`setTestFailSector()`) and the CMD12's busy reported run out (`setTestForceBusyTimeout()`), once on a block the stream checks as it arrives and once on the last block, whose check runs after the CMD12, and a single read after each must succeed. Only path 7 is held: the same rule for path 2 (no hook reaches a multi-block data-token wait) and for path 3 is reached by no test, and nor is the clause that a failed call leaves the `SU_READ_SECTORS` bit as it was.

**A refused write's stop is not the card table's.** The CMD12 that stops a refused write block is counted by the driver's stop counter (`getTestCmd12StopCount()`). The refusals are forged on blocks the card accepted, so the card meets that CMD12 still in the write's data phase, where the specification defines no answer, and the test of those stops runs on every card and judges what the driver documents instead: each refused write is stopped with exactly one CMD12.

**The CMD23 limb.** The specification lists CMD23 as reserved in SPI mode, so whether a card accepts it is the card's own. The driver decides at init (`probeCmd23`): the SCR must advertise CMD23 and a real CMD23 must be answered R1 `$00`. The card table records what each card does, and every card it holds records CMD23 NO, so the test of the path a card that honours CMD23 takes is NOT RUN on every one of them, and says so. The driver's own CMD23 branch is reached on any card by forcing it (`setCmd23SupportOverride()`). A read cut short on that path is stopped with exactly one CMD12 and infers nothing about CMD23; the card must confirm that CMD12 where the table records it as replying clean to a read's CMD12, and elsewhere its outcome must be one a read's stop can have. The arm that leaves the CMD23 path is reached on demand by forging the byte after the last block (`setTestForceCmd23Demotion()`). With the CMD12 it then sends left to the card, the card must confirm it, the status check must follow and the next read must succeed; that test needs a card the table records as replying clean and as refusing CMD23, and is NOT RUN for the card's identity or state on any other. With that CMD12 reported not confirmed, on any card, the card is ended, recovered and the read made again, and it returns SUCCESS, as the paragraph above says. A full read with the path forced on and nothing forged asserts what the driver's code decides whatever the card does: CMD23 was sent, the blocks asked for were validated and delivered, the path is kept exactly when the byte clocked after the last block read `$FF`, a CMD12 was sent exactly when it was not kept, and CMD23 is off for the session afterwards exactly then (which, after the forged demotion, shows only that it stays off). The status that read returns on a card that ignores CMD23, and the state the card is left in, depend on that byte, which the card's timing chooses, so they are printed and not asserted.

#### Test Details

The suite runs these in order; the groups are named as the suite prints them.

| Group | Test | What We Verify | Why |
|-------|------|----------------|-----|
| Raw Multi-Block Calls Without a Worker | With no worker running, both calls | `E_NOT_MOUNTED`, count 0, and no buffer touched | The calls refuse before any command |
| Multi-Block Data Integrity | Round-trip 8 sectors | `writeSectorsRaw()` then `readSectorsRaw()` match | Basic multi-block integrity |
| | Multi-write, single-read | 8 sectors by CMD25, each read back alone by `readSectorRaw()` | CMD25 write compatible with CMD17 reads |
| | Single-write, multi-read | 8 single writes, read back by `readSectorsRaw()` | CMD24 writes compatible with CMD18 read |
| | count=1 round trip; count=0; negative count | Count 1 round-trips; count 0 returns `SUCCESS`, reads and writes nothing and counts 0; a negative count returns `E_INVALID_PARAM`, refused before any command, nothing read or written | Edge counts handled gracefully |
| | Large 64-sector transfer (32KB) | Round-trip, with sectors 17, 33, 49 and 64 also read back alone | Continuous transfer |
| | Buffers at offsets 1, 2 and 3 from a long boundary | Written and read back | Buffer alignment is not assumed |
| | Writes of 129 and 256 sectors | Each read back by one multi-block read, the 129th and 256th sectors also read alone, the fences intact | A 7-bit or 8-bit block count, or a limit past 64 blocks, shows |
| CMD25 Mid-Stream Rejection; CMD25 Error-Path Stop | A write whose block the card refuses | The call reports the blocks actually accepted; the write that follows an error-stopped one lands; each refused write was stopped with exactly one CMD12 (the driver's stop counter says so) | A rejected stream stops cleanly and loses nothing |
| CMD18 / CMD25 Post-Transfer Status | A post-transfer CMD13 fault in a read and in a write | The count is kept and the reason reported (the read's is card-dependent, card known or card state: NOT RUN unless the card table records the card as replying clean to a read's CMD12, since after a garbled reply no CMD13 follows) | A late status fault is not a lost transfer |
| Skipped Status Check | Each multi-block site | A skipped status check is reported and fails no transfer (card-dependent, card known or card state: NOT RUN unless the card table records the card as replying clean to a read's CMD12) | The check is observable |
| CMD18 Short Count Without a Cause | A read cut short with no recorded cause | `E_IO_ERROR` (card-dependent, card known or card state: NOT RUN unless the card table records the card as replying clean to a read's CMD12) | A short read is never reported as success |
| The Card's End: Refused Ranges; The Card's End: Writes | A count that is huge or wraps past 2^32; a range crossing the card's end, a read starting at it and one ending one past it; a multi-block write ending on the last sector | The refused ranges are refused whole, before the card is sent anything, and the last sectors read back as they were; the write ending on the last sector lands (card-dependent, card state: NOT RUN when the last sectors lie inside a partition) | No partial transfer at the boundary, and the boundary itself is writable |
| Large Multi-Block Reads | Reads of 65, 128, 255 and 256 sectors | Hold what this run wrote there and what the same sectors hold read alone (card-dependent, card state: NOT RUN when the long range was not written this run) | Long runs are compared with known content and with single reads |
| CMD23 (SET_BLOCK_COUNT) in SPI Mode | A two-sector read of the card's first sectors matches single reads; the init's verdict and the path a read takes are the card table's | The baseline (sectors 0 and 1 must be able to show a shifted read), and the table's answer (card-dependent: NOT RUN waiting on CMD23 for a card the table does not hold or whose CMD23 column is empty) | |
| The Card's End: Reads | A read ending on the card's last sector is an ordinary read; after a read of the last block a CMD13 `OUT_OF_RANGE` alone is ignored, and nowhere else | Card-dependent: the read is NOT RUN (card state) when the card's last sectors cannot be planted; the `OUT_OF_RANGE` test is NOT RUN (card known or card state) unless the card table records the card as replying clean to a read's CMD12 | The end of the card is not an error |
| CMD23 Path | The honoured path; a CMD23 read cut short; a demoted read whose CMD12 is left to the card; the same read with the CMD12 and the end's verdict reported not confirmed; a read on the CMD12 path whose burst expired and whose end's verdict is forged unconfirmed; a read on the CMD12 path that a data CRC mismatch cut short and whose CMD12 then failed; a read with the path forced on and nothing forged | On a card the table records as honouring CMD23 the card stops itself and no CMD12 is sent (NOT RUN, cmd23, on every other card); a cut-short read is stopped with exactly one CMD12, confirmed on a card the table records as replying clean, and the next read succeeds; the demoted read sends one CMD12 the card confirms, the status check follows and the next read succeeds (card known or card state: NOT RUN unless the table records the card as replying clean and refusing CMD23); a stop reported not confirmed, on either arm and on any card, sends no CMD13 after the unconfirmed end, is recovered and the read made again once (`getRecoveryCounts()`: one proven, one retried; `cardState()` READY), and returns SUCCESS on a clear failure path with both sectors counted and delivered, the stop reported (`RF_READ_STOP`); a read cut short by a forced mismatch, in the stream and at the last block, whose stop then fails on any card, returns `E_CRC_ERROR` on failure path 7 with the sectors before the mismatch counted, and a single read after it succeeds; a forced read sends CMD23, delivers its blocks, keeps the path only if the card stopped and sends a CMD12 exactly when it does not | The driver's own CMD23 branch, on every card |
| Multi-Block Read Records | Every multi-block read the suite sent to the card | Each returned what its failure path documents, on any card; none recorded failure path 5, which no read sets (a stop that is not confirmed is recovered and the read made again), on any card | A read that returns SUCCESS with a short count or a path other than 0 does not pass, and nor does path 5 |

---

### 4.9 SD_RT_raw_sector_tests.spin2

**Purpose:** Validate the raw sector read/write API — direct access to card sectors bypassing the filesystem layer. Tests use `initCardOnly()` instead of `mount()`.

**Why we test this:** Raw sector access is the foundation that the filesystem builds on. It exercises the SPI smart pin configuration, streamer data path, and CRC validation without any FAT32 complexity. Testing patterns that stress all 8 data bits (sequential, alternating, all-ones, all-zeros) catches bit-level errors in the SPI/streamer path.

The suite also covers the card-init calls a raw session is built on: what the raw calls answer before any worker runs, `initCardOnly()`'s pin checks and its repeat in RAW mode, the card's size against the capacity its own CSD gives, the single-sector transfers' status-check skips, `readCardStatusRaw()`, the volume's own records where `SD_format_card` lays them out, and the card's own end (its last sector reads, every sector past it is refused).

**Where the test sectors are.** Five consecutive sectors chosen by `utils.scratchRegionRead()` from the card's own boot records: whole clusters in the data area that the FAT calls free. The suite writes nothing until they are chosen and checked, and a card the table never writes, or a gate that refuses, stops only the tests that write: every read-only test runs and the reason the writers were skipped is printed; that run opens fewer tests than it declares and scores the refused setup, so it fails by construction. Before the first write the suite prints how many of the five held anything but zeros; what they held is overwritten and not kept, and the run leaves them zero. **Markers and nonce.** Each sector has a head marker (the sector number's low byte, pattern, `$DEADBEEF` XOR the run's nonce), a fill, and a tail marker (`$CAFEBABE` XOR the nonce); the nonce, a per-run 32-bit value, is stamped through the body in four-byte stamps at every 32-byte block, so a stale sector from another run, or data written to another sector fewer than 128 sectors away, fails at its first stamp. The stamps repeat every 128 sectors and the markers carry only the sector number's low byte, so the alias sweep, not the content, separates farther sectors. Every check of `ERROR()` is armed first (a call before it leaves a code the call under test must replace), and every buffer a test judges is pre-filled with a value the expected content does not hold and followed by a guard zone.

#### Test Groups

The groups run in this order.

| Group | What it proves |
|-------|----------------|
| Raw Calls Before Card Init | The raw calls with no worker running return `E_NOT_MOUNTED`, send the card nothing (the driver's SPI transfer count, `getRxCallCount()`, does not move) and write no buffer |
| Card Init (`initCardOnly`) | Refuses a data pin 4 from SCK on either side, each negative pin and each pin of 64, and starts nothing; re-checks pins while the worker runs; a stale attention does not end a driver call early; a repeat call in RAW mode returns `SUCCESS` and runs no card init |
| CMD13 Answers | `readCardStatusRaw()` on a card the table knows returns a clean R2 (card-dependent, card-known: NOT RUN for a card the table does not hold) and returns the card's R2 with the worker reporting `SUCCESS` for any answer |
| Card Size | `cardSizeSectors()` equals the capacity the card's own CSD gives |
| Pattern Writes with Immediate Read-Back | Patterns A (sequential), B (alternating `$AA`/`$55`), C (all `$FF`), D (all `$00`) and E (sequential plus `$E0`) each written to its sector and read back at once; each catches a different fault (byte offsets and shifts, stuck bits and polarity, spurious zero bits, spurious one bits, an offset other than A's) |
| Later Writes Left Earlier Sectors Alone | Pattern E still in its sector (written last: the control), then D, C, B and A, each proving the later writes did not land on it |
| Skipped Status Checks | A skipped status check is reported by the single-sector write, and fails no transfer; a single-sector read sends no status check, so it counts no skipped check and takes no CMD13 answer armed for it; the check-forced fixture before each returns the write's own status and skips no check, on a card whose CMD13 is unreliable too (its answers are forced clean there) |
| Writes Landed Only Where Addressed | Made after the status-check test's writes: the sectors around and outside the five, read before the first write, are as they were; every sector one address bit away from each of the five, inside the card and outside the five, is read, delivers a sector, holds what it held before the first write and holds none of this run's markers; CMD18 reads the same five. The sweep must name exactly the sectors worked out from the five's own addresses without the sweep's own computation (each set bit's weight subtracted, each clear bit's added: those below the five and those above them), never none: setup refuses the writes unless it does, and this test scores it again as a precondition. The driver forms each command's address at the command's own site (CMD17, CMD18, CMD24 and CMD25), but the sites share the card's address unit (hcs), the command packing and the mailbox that carries the sector, so a fault in what they share that moves the read and the write the same way would otherwise read back perfectly. These reads go through those shared parts too, so they see a fault that sends a write of the five onto a sector one address bit away, a held sector or another of the five (a bit stuck or dropped, an argument cut short, when the sector it lands on is one of those), and not one whose second sector is none of those (one that clears bits 4 and 5 when both are set sends a write two bits away). A permutation of the addresses (a bit flipped in every address, two bits exchanged) confined to one command's site is seen by the pattern read-backs; one common to the read and write sites (the shared hcs, the command packing, the mailbox sector) is missed when it moves the five together and keeps them consecutive, because every read then moves with the writes. A common permutation that reorders sectors within the five (an exchange or flip touching bits 0 to 2, given a scratchBase on a cluster boundary) fails the CMD18 check: CMD18 takes only its start address from the driver and the card's own increment supplies the four sectors after it. The instance is the sector address with bits 3 and 4 exchanged (on an SDHC or SDXC card, the argument itself, in the command packing every site shares) and the five starting 8 above a multiple of 32 |
| Volume Records Where SD_format_card Lays Them Out | Read-only, on every card: the MBR at 0, the boot sector at the partition's start, the FSInfo sector the boot sector names, the backup boot sector at the start + 6 and the FSInfo copy at + 7 hold their signatures and agree (FAT32 partition 1 past sector 0; the boot sector's jump, 512 bytes per sector, hidden sectors equal to the MBR's start, FSInfo at 1 and backup at 6; the FSInfo signatures in both copies; the backup equal to the boot sector). This shows that the volume's records are where `SD_format_card` lays them out, hold what the FAT32 layout says, and agree with each other. It does not show that the address computation is free of a permutation: `SD_format_card` writes the records with CMD24 (it writes only zeros by CMD25: the gap after sector 0, the card's last sectors, and all but the first sector of each FAT and of the root cluster) and the test reads them with CMD17, each forming its own address, so a permutation confined to the CMD24 or the CMD17 site puts a record where the other does not look and is seen (as are the pattern read-backs), and one confined to CMD25 moves only the zero-fills and is not seen here; a permutation common to the read and write sites (the shared hcs, the command packing, the mailbox sector) moves both alike, each record sits where that computation put it and reads back the same way, and it is missed. Only a volume another writer laid out could show it. The run prints the bits the five addresses set and how many of the 496 exchanges of two address bits move one of them, the share a volume laid out by another writer would show. The FSInfo at 1, the backup at 6 and the FSInfo copy at + 7 are the layout `SD_format_card` writes (fatgen103 calls the first two usual or recommended and puts the FSInfo copy in the backup boot record, at the backup's own BPB_FSInfo offset, + 7 here), so a card formatted with a BPB_FSInfo other than 1 or a BPB_BkBootSec other than 6 may differ and fail the test without a fault in the driver |
| Sector Address Boundaries | The card's last sector (`cardSizeSectors()` - 1) reads, twice, with the same content, the same by a one-sector `readSectorsRaw()`, and not the MBR's; `cardSizeSectors()` (a fresh CSD read; the driver refuses against the size it parsed at init) still returns the verified size just before the probes, and at least the first two probes (the verified size and the one after it) must have been sent (a guard in the check that every probe sent is refused, shown with the count; it cannot fail on a card that reaches the test, because the second probe is named for every verified size but $FFFF_FFFF, which no CSD decodes to); a read of each sector past the card's end is refused before the card is sent anything (no read moves the SPI transfer count, counted per read so a reset count cannot cancel: that, not the time the call takes, tells the driver's refusal from the card's), and returns within 5 ms; a write of each is refused the same way and the MBR and the last sector are unchanged (only where the card may be written). The driver documents the refusal as made before any command for the sector is sent |
| Scratch Sectors Zeroed | The five scratch sectors are left zero, and the landing checks are made again after the zeroing writes, with the same precondition and the same limit: the held sectors are as they were, the sweep again names exactly the sectors the five's addresses give and never none, every alias reads, delivers a sector, is as it was and holds none of this run's markers, and CMD18 reads five zeroed sectors |

What this does not show: every re-read happens while the card may still hold the data in its own cache, so the suite shows the card returns what it was given, not that the data is durable; only a power cycle between the write and the read would show that, and the board's power is not under the suite's control. The accepting side of the card's end is shown for reads only: the last sector is written only when it is one of the five scratch sectors, so on most cards a driver that also refused that write would pass the refusal tests (the run prints which). Nor is every fault in the address computation seen: a permutation common to the read and write sites that moves the five together and keeps them consecutive passes both the landing checks and the volume-record test on a volume this driver wrote.

---

### 4.10 SD_RT_format_tests.spin2

**Purpose:** Validate the FAT32 format utility — verify that after formatting, the MBR, VBR, FSInfo, FAT tables, and root directory conform to the FAT32 specification and produce a filesystem that mounts and is usable.

**Why we test this:** The format utility writes the critical on-card structures that define the filesystem. A single byte error in the VBR (e.g., wrong bytes-per-sector, wrong FAT size) makes the card unreadable. This test verifies every field to ensure cross-platform compatibility (the formatted card should be readable by Windows, macOS, and Linux).

**WARNING:** This test erases all data on the card.

#### Test Groups

**Pre-flight: before anything is erased.** The card is initialized raw and measured before a byte is written, so a card below the FAT32 minimum is declined without being erased. **The identity gate:** the card's CID is read raw and checked (`isp_rt_cards` `neverFormat()`) before anything is written; the suite refuses a card the card table marks never-format, a card that resembles one, and a card whose CID cannot be read or fails its CRC-7 (a refused run leaves the worker in RAW mode with nothing written). A correctly read card the table does not know is formatted: every catalog card may be written except the never-format ones. The card table's answers are stated with `noteCard()`. The card must meet the FAT32 64 MB minimum (an unsigned size: a card of 1 TB or more has 2^31 sectors or more). Every sector the format must write, at the places the formatter's documented layout puts them for this card, is then filled with a poison byte, so a sector the format left alone cannot pass for one it wrote and an earlier format's copy of the same volume is gone.

**Group 1: Format Execution** (1 test)
Runs the format utility with the default label and verifies `format()` returns true.

**Group 2: MBR Verification**

| Test | Field | Expected | Why |
|------|-------|----------|-----|
| Boot signature | WORD at $1FE | $AA55 | Universal MBR marker |
| Partition 1 bootable flag | Byte at $1BE | $00 or $80 | Valid bootable indicator |
| Partition 1 CHS fields | Start `82 03 00` (sector 8192 under 255 heads and 63 sectors per track), end `FE FF FF`; partition entries 2-4 zero | The formatter's documented values | Cross-OS tools read the CHS fields |
| Bytes before the partition table | Bytes 0-445 zero except a non-zero disk signature at 440-443 | No boot code; the signature is the volume serial and never 0 | Clean MBR |
| Partition 1 type | Byte at $1C2 | $0C (FAT32 LBA) | Correct partition type for SDHC/SDXC |
| Partition 1 start sector | LONG at $1C6 | 8192 | 4MB-aligned for performance |
| Partition 1 size | LONG at $1CA | The card's sectors past the partition start | The whole-card format's partition runs to the card's last sector |

**Group 3: VBR Verification**
Validates every critical field in the FAT32 Volume Boot Record. The partition start the MBR gives must be non-zero and on the card, or the later groups are skipped with that one reported failure.

| Test | Field | Expected | Why |
|------|-------|----------|-----|
| Boot signature | WORD at $1FE | $AA55 | VBR signature |
| Bytes per sector | WORD at $0B | 512 | Standard sector size |
| Reserved sectors | WORD at $0E | 32 plus the padding that aligns the data area to the cluster size | Aligned data area |
| Number of FATs | Byte at $10 | 2 | Dual FAT for redundancy |
| Root entry count | WORD at $11 | 0 | FAT32 requirement (root is cluster chain) |
| Total sectors 16-bit | WORD at $13 | 0 | FAT32 uses 32-bit field |
| Media type | Byte at $15 | $F8 | Fixed disk media |
| FAT size 16-bit | WORD at $16 | 0 | FAT32 uses 32-bit field |
| Total sectors 32-bit | LONG at $20 | The card's volume sectors | Total filesystem size |
| FAT32 sectors per FAT | LONG at $24 | The count the documented layout gives | FAT computed correctly |
| Root cluster | LONG at $2C | 2 | Root at standard cluster 2 |
| FSInfo sector | WORD at $30 | 1 | FSInfo at partition+1 |
| Backup boot sector | WORD at $32 | 6 | Backup at partition+6 |
| Extended boot sig | Byte at $42 | $29 | Extended signature present |

The jump bytes, OEM name, geometry hints, hidden sectors and file system type label are read by the boot-sector group below. The sectors per cluster, the FAT size and the 65,525-cluster FAT32 floor are checked by the geometry test, which the whole-card volume and each volume of a chosen size run.

**Group 4: Backup VBR Verification**
Byte-for-byte comparison of the backup VBR (sector partition+6) against the primary VBR — they must be identical for recovery; the third sector of the boot record (partition+2) and of the backup (partition+8) are zeros and carry the boot signature.

**Group 5: FSInfo Verification**

| Test | Field | Expected | Why |
|------|-------|----------|-----|
| Lead signature | LONG at $000 | $41615252 (RRaA) | FSInfo identification |
| Structure signature | LONG at $1E4 | $61417272 (rrAa) | Structure marker |
| Trail signature | LONG at $1FC | $AA550000 | End marker |
| Backup FSInfo matches | Sector partition+7 | Identical to primary | Backup integrity |

The free count, next-free hint and reserved areas are read by the boot-sector group below.

**Group 6: FAT Table Verification**

| Test | FAT Entry | Expected | Why |
|------|-----------|----------|-----|
| FAT[0] | Media type | $0FFFFFF8 | Standard media marker |
| FAT[1] | EOC marker | $0FFFFFFF | End of chain |
| FAT[2] | Root dir EOC | $0FFFFFFF | Root directory terminator |
| FAT[3] | First free | $00000000 | Available for allocation |
| FAT[4] to FAT[127] | The rest of FAT1's first sector | All zero | Clean initialization |
| FAT2 mirrors FAT1 | Compare first sectors | Identical | Redundancy validation |
| Every sector of both FATs after the first | Every FAT sector | All $00 | Clean initialization |

**Group 7: Root Directory Verification**
The default volume label is the same 11 bytes in the root entry and in both boot sectors, in an entry the formatter's way; the second entry is the end marker; the rest of the root's first sector and every other sector of the root cluster are zero.

**Group 8: Boot Sector And FSInfo Fields The Formatter Writes**
The boot sector starts `EB 58 90` and names its formatter `P2FMTER`; its geometry hints, hidden sectors, drive number, reserved bytes and file system type hold the formatter's values; FSInfo holds the cluster count less the root's cluster, a next-free hint of 3 and zero in its reserved areas; and the whole-card volume's sectors per cluster follow the formatter's table, with a FAT that has a cell for every cluster (the geometry test).

**Group 9: Format A Volume Of A Chosen Size**
Through `formatVolume()`: a volume below the FAT32 minimum is refused and writes nothing (16 sampled sectors — the MBR, both boot records, each FAT's first and last, the data area's first, cluster 3's first, a midpoint and the card's last two — read back unchanged); a volume of 65,540 clusters is refused and writes nothing, and one of 65,541 clusters (the fewest the formatter makes) is made with an aligned data area and mounts with the free space and the label the format wrote; a volume of 1,048,576 sectors is made with that partition size, a FAT32 cluster count and an aligned data area, uses 8 sectors per cluster, and mounts the same way.

**Group 10: Format Volume Label Normalization**
A lower-case label starting `$E5` is formatted upper case, 11 bytes, `$E5` in the boot sectors and `$05` in the root entry, and the volume mounts with `volumeLabel()` giving the first byte `$E5`; a label with a character a FAT name may not hold is refused and writes nothing; an empty label leaves the root without a label entry and writes `NO NAME` in both boot sectors; a label of spaces only is no label either; a label that starts with a space is refused and writes nothing.

**Group 11: Whole-Card Format With A Label**
`formatWithLabel()` formats the whole card, makes the layout the documentation gives under the label it was given, and the volume mounts with the free space and label its format wrote.

**Group 12: Whole-Card Format Restored, Through The Asynchronous API**
The card is formatted again with the default label through `startFormat()` so it is left holding the volume the first format made: `isDone()` reads FALSE and then TRUE and `getResult()` is TRUE; the partition spans the card again; the default label is in both boot sectors and the root entry.

**The formatter's guards and the capacity check's failure paths.** Started through `startFormat()` with its lines read from the output FIFO: a format while a volume is mounted is refused with `E_NOT_MOUNTED` and one on other pins with `E_BAD_PIN_CONFIG`, each saying nothing was written and leaving the card's first sectors as they were; a format whose own CID read fails every attempt (the card's initialisation read of it is let through) goes on and says the CID could not be read; and the capacity check meets, at its second sector (8,195), a write the card rejects once (the format is refused and says nothing on the card was changed), a write rejected again at its put-back, and a read the card rejects (the format is refused before any single-sector write). The put-back test starts with a marker written to 8,195 and runs three formats of the whole card, each refused before it writes its volume: the first, with every write of 8,195 rejected, says the card's state is unknown and keeps the sector's saved contents (the marker), and a junk pattern is then written to the sector, as a test pattern that landed would be; the second, with the put-back rejected, fails to put the kept sector back before it does anything else, says so and that the state is unknown, and leaves the junk; the third, with every read of 8,195 rejected, puts the kept sector back and says so, is then refused at the capacity check's read saying the check's sectors were put back, and the sector reads the marker, so the put-back wrote the kept copy and neither zeros nor the junk. The sector is written back as the test found it. The next test makes its own kept sector the same way (a marker, then a refused format with every write of 8,195 rejected, then junk) and formats with the card's CID unreadable: the format cannot match the kept sector to the card, is refused saying nothing was written, puts nothing back and leaves the junk; a last format with every read of 8,195 rejected puts the kept sector back, so the tests after it start with no kept sector. Two more tests follow: the MBR's write and the clearing of sector 0 after it are both rejected (a hook armed once the format has put out the line that follows its first write of sector 0), so the format says sector 0 could not be cleared and the card's state is unknown, sector 0 reads zero, and the MBR the test kept is written back; and the SD Status read, which gives the allocation unit, fails every attempt of both its tries, so the format says in its alignment line that the read failed, goes on with the card's class boundary, and is refused at the capacity check (every read of 8,195 rejected) before it writes. The capacity-check tests and the last judge sector 0 and three of the check's sectors by a hash read before and after. The kept-sector test with no CID read and the SD Status test force register CRC errors, which a card that flags a dummy data CRC does not compare, so they are NOT RUN for it, as the test of a failing CID read is; the put-back test forces none and runs on every card.

**Group 13: Mount and Usability**
Mount the freshly formatted card, read the volume label, check the free space reported — confirms the formatted card is immediately usable. The suite lists three card-dependent tests (the failing CID read, the kept sector with no CID read and the failing SD Status read), each NOT RUN for data-crc on a card that flags a dummy data CRC; with `-D RT_WATCH` the test that parks every free cog is listed too and NOT RUN for the cog the watch holds.

---

### 4.11 SD_RT_read_write_tests.spin2 — Large File Multi-Cluster Group (retired)

**Purpose:** This heading describes a large-file group (128KB and 256KB files) that `SD_RT_read_write_tests.spin2` no longer holds: the suite is the file-read silo described in §4.3 and contains no test that writes or deletes a file of that size. Multi-cluster chain traversal is covered there by the 300-byte reads across every sector and cluster boundary of a file of two clusters and one byte, and by the planted-link tests; the seek across a long chain is the seek suite's (§4.5) and the FAT-chain rules of a delete the FAT-chain suite's. The 128KB buffer in the multi-block suite (§4.8) is a read buffer, not a file test.

---

### 4.12 SD_RT_dirhandle_tests.spin2

**Purpose:** The directory-listing silo: `openDirectory()`, `readDirectoryHandle()`, `closeDirectoryHandle()`, `readDirectory()`, and `fileName()`, `attributes()` and `fileSize()` of a listed entry, each listing judged by what raw sector reads show the directory holds. A pool of handles held at once (a full pool, a closed slot reused, two listings interleaved, a file and a directory handle together) is the multihandle suite's (§4.7); the entry buffer one cog's listing changes for another is the multicog suite's (§4.6).

**Why we test this:** The directory handle API is the recommended way to enumerate directory contents. The listing rules (which entries are visible, where a directory ends) are the driver's own and must hold for every shape of directory a card can carry, including damaged ones.

**How a listing is judged.** Every directory a test lists is first read raw through `isp_rt_filemap`: every slot of every sector of every cluster of its chain. The oracle's own visibility rule is the one the listing calls document: deleted entries, long-name pieces, and hidden, system and volume-label entries are skipped, and the end marker (`$00`) ends the directory. Each entry the driver lists is compared with the next entry the raw scan shows, in directory order: its 32 bytes as the card holds them, `fileName()`'s text against the text the oracle builds from the 11 stored bytes, `attributes()` against the attribute byte, and `fileSize()` against `DIR_FileSize`, unsigned. When the raw scan ends, the driver's next call must return 0 with `ERROR()` `E_FILE_NOT_FOUND`, or the code the raw scan ended with (`E_BAD_CHAIN` at a link the volume cannot have). **A listing writes nothing:** each test takes a CRC snapshot after a `sync()` and no sector may differ afterward. The plants, the FAT[1] plant and write-back, and the card's requirements are as in §4.3; a test whose snapshot would not fit is NOT RUN with that reason, and the declaration accepts none.

**The fixtures.** Made through the directory and file-write calls and confirmed raw: `DHTDIR1` (`DH1.TXT`, `DH2.TXT`, `DH3.TXT` and `DHSUB1`, which holds `DHSUB.TXT`), `DHTEMPTY`, and `DHPLANT`, whose two clusters are then planted raw with an entry of every kind the listing rules name: a deleted entry before live ones, a whole long-name set, an orphan long-name piece, hidden, system, label and read-only entries, a stored first byte of `$05`, a space inside a name, a blank extension, a directory with an extension, a size of `$8000_0001`, a maximal 8.3 name, live entries in a later sector and in the last slot of the first cluster, a second cluster linked in both FATs, and live entries after its end marker. `DHTEMPTY` is made after the plant, so the cluster after it is free.

#### Test Groups

The groups run in this order.

| Group | What it proves |
|-------|----------------|
| Setup | The worker's cog; the oracle's `selfCheck()`, the card's records and identity; what an earlier run left is cleared |
| `openDirectory()` paths | `/`, `.` and the empty string at the root and in a working directory; a name; an absolute and a relative nested path; `..`; an empty directory; the open leaves the working directory where it was; a reopen after a partial listing lists from the start |
| `openDirectory()` refusals | A name that is not there (alone and as the first component of a path) returns `E_FILE_NOT_FOUND`; a file returns `E_NOT_A_DIR`; an entry naming cluster 0 or a cluster past the volume returns `E_BAD_CHAIN`; a label's name `E_FILE_NOT_FOUND`; a directory sector that cannot be read returns the read's own code and, once disarmed, the same open lists the directory |
| What a listing serves | `DHPLANT` whole, by handle and by `readDirectory(n)`, every skip rule kept, through a later sector, a cluster's last slot and a second cluster, nothing after `$00`; `fileName()` uses the cog's one buffer; a hidden entry is listed once its bit is cleared and skipped again when it is put back; a create beside an orphan long-name piece takes the deleted slot after it and leaves the piece as planted |
| The end of a directory and its chain | A live entry after a `$00` entry is never listed or found (both listing calls end at the `$00`, the end sticky and reading nothing; `openFileRead()` and `deleteFile()` of it return `E_FILE_NOT_FOUND`); a directory whose one cluster holds no `$00` entry ends at the chain's end (NOT RUN, volume: on one sector per cluster, or when the cluster after `DHTEMPTY`'s is not free); links of 0, 1, the bad-cluster mark and past the volume's last cluster; a cluster linked to itself holding a live entry is served for `maxDirClusters()` + 1 laps, then `E_BAD_CHAIN` |
| A failed read keeps the handle's place | A failed read retried at the step to a later sector (NOT RUN, volume, on one sector per cluster), at the step to the next cluster, and at the FAT read of the link, each keeping the handle's place |
| `closeDirectoryHandle()` and the kind of handle | A closed and a never-issued handle are refused with `E_INVALID_HANDLE`; each file method given a directory handle returns `E_WRONG_HANDLE_KIND` (`readHandle()` writing nothing, `eofHandle()` TRUE with that error) and the handle stays open; `readDirectoryHandle()` and `closeDirectoryHandle()` of a file handle return `E_WRONG_HANDLE_KIND` and the file handle stays open |
| `deleteFile()` of a directory a directory handle has open | `E_FILE_OPEN` before the emptiness check: refused while open with a file in it; closed, `E_DIR_NOT_EMPTY`; emptied and open again, `E_FILE_OPEN` |
| Clean-up | Every fixture removed (`DHPLANT` put back raw), FSInfo's count back where it started less any cluster the root gained, FAT[1] written back |

Two tests are listed as card-dependent (volume): the chain-end test (test 28) and the retry at the step to a later sector (test 34), each declaring its checks. Two tests also assert clauses of earlier groups on the fixture they plant: which slot a create beside an orphan long-name piece takes, and that a lookup and an emptiness check stop at a `$00` entry.

---

### 4.13 SD_RT_volume_tests.spin2

**Purpose:** The volume silo: `setVolumeLabel()`, `volumeLabel()`, `normalizeVolumeLabel()`, `freeSpace()`, `sync()`, the FSInfo sector the driver keeps, and FAT[1]'s volume bits, each judged by what raw sector reads show on the card. The suite no longer tests `readVBRRaw()` (the mount suite's RAW-mode group, §4.1), `syncAllHandles()` (the file-write suite) or `setDate()` (the timestamp suite, §4.18).

**Why we test this:** These calls write the filesystem's metadata layer. `setVolumeLabel()` changes the root's label entry and the boot sector's and backup boot sector's label field, and may grow the root; the FSInfo sector and FAT[1]'s clean-shutdown and hard-error bits are what other systems read to decide whether the volume was closed cleanly. A wrong write here is cross-platform incompatibility or a volume other systems mark dirty.

**How a call is judged.** The API call makes the change; the raw-read oracle `isp_rt_filemap` and the driver's raw sector reads then read the card, and every verdict comes from what they read: the root's label entry (found by the FAT specification's own test, in a scan of every slot of the root's whole chain); the entry's 11 name bytes and every other byte of its sector as before; the label field of the boot sector and of the backup; a CRC snapshot of the reserved area, both FATs' first sectors and every sector of the root's chain, of which only the sectors the call may write change; FSInfo byte for byte or by its count and hint; and FAT[1] read raw from both FATs while mounted and after the unmount. The known answer for `freeSpace()` is a raw count of FAT1's free cells made once in raw mode, and `freeSpace()` is called only where it is the call under test.

**The card.** The card is named by its own CID, read raw, before anything is written; a card the table marks never-format, a near miss of one, an unread buffer and a CID that fails its CRC-7 are refused. Before its first write, in raw mode, the suite reads the boot sector, the backup, FSInfo, both FATs' first sectors and the root sectors holding its label entry and first free slot; at the end, on every exit path, it writes them back (FAT[0] and FAT[1] cell by cell), cuts back a root it grew, reads everything back and mounts the volume to show its label as found. The test hooks the fixtures use (`setTestFailSector()`, `setTestFailWriteAfter()`, `getTestWriteCallCount()`, `setTestMaxClusters()`, `setTestMaxDirEntries()`, `setTestInvalidateCaches()`, `debugFreeLostCluster()`, `clearTestErrors()`) are each proven by the test-hooks suite. A session that changes the FAT for the FSInfo tests frees a lost cluster: planted raw as an end-of-chain cell no chain reaches, freed through the driver's one FAT write path, ending as found.

**Pragmas:** `SD_INCLUDE_RAW`, `SD_INCLUDE_REGISTERS`, `SD_INCLUDE_DEBUG` and `SD_INCLUDE_TEST_HOOKS` (all dropped when the build supplies the flags), plus the worker-stack check.

#### Test Groups

The groups run in this order.

| Group | What it proves |
|-------|----------------|
| `normalizeVolumeLabel()`, before any mount | Pure: with no worker it answers every call and leaves `ERROR()` as it was, refusals included. Every byte `$01` to `$FF` between two letters is accepted or refused with `E_INVALID_PARAM` naming the byte in `badChar` as the documented forbidden list says; the cases: upper-casing and padding, the cut to 11 before judging, empty and all-space as `NO NAME`, a leading space refused with `badChar` 0, the first forbidden byte named with the destination converted, `$E5` kept |
| Setup | The worker runs on its mapped cog; the identity gate; the oracle's `selfCheck()` (an `instrument ok` / `instrument BROKEN` line) and its reading of the card's geometry and records; the card is captured in raw mode |
| No volume mounted | `setVolumeLabel()` and `sync()` return `E_NOT_MOUNTED` and write nothing; `volumeLabel()` is the pointer it was while mounted, to an empty string |
| FSInfo: what the mount trusts, what `freeSpace()` repairs, what `sync()` and the unmount write | A volume found not closed cleanly (or with its hard-error bit clear) mounts with an unknown count, which a session that only reads leaves alone and one that changes the FAT writes as unknown; `freeSpace()` makes an unknown count known (written at the unmount and at `sync()`), writes nothing when the count it finds is the card's with the hint unchanged, and adopts nothing without a valid sector or from a scan that failed; a session that changes nothing writes nothing (`sync()`, the idle flush, the unmount); a raw write onto FSInfo makes the next update write it when the count is known and not when unknown; a hint that names no cluster is written as unknown; `sync()` leaves the volume marked in use and returns a refused FSInfo write, leaving it owed; a trail signature broken while mounted is `E_BAD_FSINFO` at the unmount, nothing written; a read failure outside the volume is not latched; a completed `freeSpaceExact()` replaces a wrong known count; a count one past the volume's clusters, a count of $FFFF_FFFE and a sector whose trail signature is 0 are neither adopted nor written over across a session that changes the FAT; and two backup-FSInfo cases (`BPB_BkBootSec` 0, and 20 with the next sector left alone). The re-seed test is card-dependent (data-crc: a card with no data CRC only fills in an unknown count; volume: no FSInfo sector with valid signatures); on a volume with no FSInfo sector every test of the group is NOT RUN with that reason, and on any other card none is, so an unprepared card fails the run |
| `setVolumeLabel()` and `volumeLabel()` | The entry is rewritten in place and the backup kept in step; the next mount reads the label from the root entry, and from the boot sector's field when the root has none; an attribute-`$28` entry is found and updated; an entry is created where none was; a label starting `$E5` is stored `$05` and returned `$E5`; a boot record without `BS_BootSig $29` has no label field (`NO NAME`, none written); a `BPB_BkBootSec` that names FSInfo, is 0 or equals the reserved count names no backup; a backup not ending `$AA55` is left alone; an empty label, an all-space label, a leading space, a forbidden character, the cut to 11 with lower case upper-cased; `volumeLabel()` leaves `ERROR()` and returns the same pointer each time |
| `setVolumeLabel()`: a read or write that fails | The entry's read and write, the boot sector's, and the backup's, each failed once, and the state each leaves |
| `setVolumeLabel()`: a root with no free slot | The last free slot taken without growing the root; `E_DIR_FULL` at the size limit and `E_DISK_FULL` on a full volume, each writing nothing; growth by one zeroed cluster, the first free after the last, with the entry in its first slot; the next mount finding the label there; a refused entry write and a refused boot-sector write after the growth, each leaving a valid longer chain; then a clean-up that puts the root back as it was |
| FAT[1]'s clean-shutdown and hard-error bits | A volume FAT[1] marks not clean reports `VF_NOT_CLEAN` at mount and stays marked through a written session, FAT2's first sector then equal to FAT1's; an injected read failure clears the hard-error bit at the unmount and not before, and the next mount reports `VF_DISK_ERROR`, with `volumeFlagsAtMount()` leaving `ERROR()` alone; the session's first write marks the volume before it reaches the card, even when the card refuses it; a disk error latched before that first write rides its mark; a negative count to `readSectorsRaw()` or `writeSectorsRaw()` is refused with `E_INVALID_PARAM` and leaves no hard-error mark |
| Clean-up | The boot records, FSInfo, the root sectors and FAT[0]/FAT[1] of both FATs are written back as found and read back so; the volume mounts with its label as the suite found it |

Not tested, and said so in the suite: a FAT[1] mark retried by a later write after a failed FAT[1] write (the hooks are set aside while the driver writes FAT[1]), and a `freeSpace()` count of 2^31 or more.

---

### 4.14 SD_RT_register_tests.spin2

**Purpose:** Validate the card-register API (CSD, CID, SCR, SD Status, OCR), the cached getters that parse those registers, and how a register read handles the CRC-16 the card sends after the register and the R1 it answers with.

**Why we test this:** The CSD controls timing parameters (TRAN_SPEED, read and write timeouts) and reports card capacity; the CID keys the card table. Incorrect parsing produces wrong timeouts (command timeouts) or a wrong capacity (out-of-bounds sector access), and a register read that swallows a bad CRC or a bad R1 hands the caller a register it cannot trust.

**Pragmas:** `SD_INCLUDE_REGISTERS`, `SD_INCLUDE_RAW`; the fault-injection tests need `SD_INCLUDE_TEST_HOOKS` (the `REG_HOOKS` build arm).

**How the suite runs.** The card is initialized raw (`initCardOnly()`), with no volume mounted, because the register commands sit outside the worker's filesystem-mode gate. Straight after the init the CID is read into a buffer of its own and looked up in the card table (`isp_rt_cards`): what a card is known to be (its class, its data-CRC kind, its flags) comes from the table, never from a flag or verdict the driver reports about the card. A limb whose expectation needs the table is NOT RUN for a card `findCard()` does not find (`CARD_UNKNOWN`) or whose value the table records as unknown, and runs against the table's value for any other card. A CID that carries a table card's key but whose byte 15 does not check is taken as that card, misread, and test 12 fails it; a card that clones a table card's whole CID is taken as that card too, which reads as a failure where the two cards differ, never as a pass. Every register is read twice into buffers filled with different bytes, so a byte the read did not deliver stays its fill and the two reads differ. Tests 4, 5, 6, 12, 14, 15, 16 and 17 judge the card against the fields the specification fixes as well as the driver's delivery (CSD_STRUCTURE, the CSD's and the CID's CRC-7 byte, TRAN_SPEED, SCR_STRUCTURE, SD_BUS_WIDTHS, DAT_BUS_WIDTH, SECURED_MODE, SD_CARD_TYPE, SPEED_CLASS, the OCR's voltage window, and an SDHC/SDXC card's SECTOR_SIZE of `7Fh`), so a card that departs from the specification there fails them.

**What the delivered registers decide.** Nothing else in the suite sees the card's registers, so the decisions below read register bytes as the driver under test delivered them; each is held by the checks named with it, and a wrong delivery none of them fails is named there too. A register *starts one byte early* when buffer byte i holds register byte i-1, with the `$FE` start token in byte 0, and *starts one byte late* when buffer byte i holds register byte i+1, with the first CRC-16 byte in byte 15.

- The card table is keyed by the CID read after the init, kept in a buffer of its own. Test 11 holds it equal to its own first read, so a misdelivery confined to the keying read fails there, whether it left a catalog card `CARD_UNKNOWN` or found the card by its key alone, and holds it unequal, in at least one of its 16 bytes, to the CSD read of test 3, since no card's CID equals its CSD. Test 12 judges the keying read's byte 15 by the rules it applies to any register, so a CID found by its key alone, taken as that card misread, fails it there too. Test 12 does not fail four wrong deliveries. Delivered in the keying read alone, each fails test 11's check that the keying read equals test 11's first read; delivered the same way in every read the suite makes, each fails test 11's MID check where the init's own CID read was delivered right and the delivered byte 0 is not its MID. Beyond those:
  - a byte 15 that matches the CRC-7 of bytes 0-14 by chance, about 1 in 128, with the stop bit set: nothing else holds it;
  - an all-`$FF` CID, since fifteen `$FF` bytes give byte 15 `$FF`: test 11's check against the CSD fails it where the CSD read was delivered as the same `$FF` bytes (as test 4 does);
  - a whole register that carries its own CRC-7, which in a CID read is the CSD (CMD9 sent in place of CMD10, or the CSD's bytes copied out): test 11's check against the CSD fails it where the CSD read delivered the CSD. Two reads that exchanged their registers pass that check; test 6 then judges the CID's first product-name byte as TRAN_SPEED, and fails it unless that byte is `$32` ("2");
  - a byte 15 of `$00` on a card `findCard()` does not find, with bytes 0-14 not all one value, which is NOT RUN rather than judged. A CID that starts one byte early carries register byte 14, which holds the year's low nibble and the month (1 to 12), in byte 15, so never that `$00`. One that starts one byte late carries the first CRC-16 byte there, which can be `$00`, and its byte 0 is then the OID's first byte, so the MID check fails it unless that byte equals the MID.
- Tests 5 and 12 are NOT RUN on a card `findCard()` does not find when the delivered byte 15 is `$00` and bytes 0-14 are not all one value. Two CSD deliveries land there on such a card, and on a card `findCard()` finds, test 5 judges both and fails them on the stop bit:
  - a CSD that starts one byte early, since its byte 14 is commonly `$00`. Test 4 fails it on every card, as the `$FE` token lands in byte 0 (CSD_STRUCTURE 3), and test 6 fails it on a version 2.0 CSD, whose NSAC (byte 2) is fixed to `00h` and lands in the TRAN_SPEED byte; a version 1.0 CSD's NSAC is the card's own value;
  - a CSD that starts one byte late, where its first CRC-16 byte is `$00`, which it is on every read of a card that sends the `$0000` placeholder. Its byte 0 is then TAAC, whose bit 7 is reserved, so test 4's 0 to 1 range passes it; test 6 fails it, as its byte 3 is then register byte 4, the high byte of CCC, whose bit 0 is command class 4, which every SD Memory Card supports (Physical Layer 4.7.3), so never `$32`.
- The delivered CSD_STRUCTURE gives test 17 its count, 2 or 1, and tests 9 and 16 their expectations (the read timeout's formula and the CCS bit). Test 4 holds that field to the table's class where `findCard()` finds the card, and to 0 or 1 elsewhere, and test 16 holds it against the OCR's CCS bit (read by the init in a CMD58 reply of its own); the SECTOR_SIZE check runs on either count.
- Tests 7, 8, 9 (on an SDSC CSD) and 17 compute their oracles (the capacity, the rate TRAN_SPEED encodes, 100 x TAAC and SECTOR_SIZE) from the delivered CSD bytes, the same bytes tests 3 to 6 judge.

**The register hooks.** `fetchDataRegisterOnce()` sends CMD9, CMD10, CMD6, ACMD51 and ACMD13 outside the command path the R1 and silent-card hooks sit in, so hooks of their own reach it. `setTestForceRegisterR1()` reports a forged R1's outcome in place of the card's (bit 7 set reads as no answer, `E_TIMEOUT`; any other non-zero value is `E_BAD_RESPONSE`; a read that fails either way is not retried). The card's own transaction still runs to its end, so the next read starts in step with the card, and the CRC hooks do not act on that attempt. A register read that ends without its block (an error R1, no R1, or no start token) is ended with one CMD12 stop before the card is deselected, so each forced attempt adds one to `getTestCmd12StopCount()`, and the forced-R1 tests hold every forced read to exactly one. `setTestForceRegisterCrcError()` corrupts the received CRC, and `setTestForceRegisterCrcValue()` replaces it (`$0000` and `$FFFF` are the placeholders a card that computes no register CRC sends and are accepted; on a card whose data CRC is real any other value is compared and refused after every attempt, and on a card flagged `CW_NO_DATA_CRC` the comparison is skipped). The CMD55 prefix of the SCR and SD Status reads goes through the command path and is covered by `setTestForceR1()` and `setTestForceNoAnswer()`.

**No catalog card runs the dummy-CRC limb.** Test 18's limb for a card that sends a dummy data CRC runs only for a card the table records as sending one, and no row does: the table's dummy-CRC counterfeits are rows that store a CID byte 15 their key does not give, so `findCard()` never finds them, and on them tests 18 to 20 and 27 are NOT RUN with the premise that `findCard()` did not find the card. No driver hook sets `CW_NO_DATA_CRC` on a card that sends a real CRC, so the limb has no forced path either.

#### Test Groups

The suite runs in this order; the numbers are the declaration's.

**Group 1: Getters Before Any Card Init** (test 1) — `getOCR()` is 0 and `eraseBlockSectors()` is its documented default before any card init.

**Group 2: Oracle Known Answers** (test 2) — the suite computes its own CRC-7, CRC-16, TRAN_SPEED decode, capacity and SDSC timeout from register bytes; each is run on an input whose answer is published or worked by hand (command frames CMD0, CMD8, CMD9, CMD10; the CRC-16 check value `$31C3` of the nine bytes "123456789"; TRAN_SPEED `$32` and `$5A`; a version 2.0 and a version 1.0 synthetic CSD; a TAAC), so a drifted oracle fails here and not as a wrong verdict on the driver.

**Group 3: readCSDRaw** (tests 3 to 8)

| Test | What We Verify | Why |
|------|----------------|-----|
| 3 readCSDRaw() twice | Both reads succeed and agree over all 16 bytes | Raw read delivers every byte |
| 4 CSD_STRUCTURE | The table's value for the card's class (0 or 1 for a card `findCard()` does not find) | Card class is read, not assumed |
| 5 CSD byte 15 | Stop bit set and the CRC-7 of bytes 0-14. Card-dependent (card-known): NOT RUN only for a card `findCard()` does not find whose byte 15 is `$00`, the byte the catalog's counterfeits that compute no register CRC-7 store, and whose bytes 0-14 are not all one value; any other byte 15, and a register whose bytes 0-14 are all one value, is judged. An all-`$FF` register passes, since fifteen `$FF` bytes give byte 15 `$FF` | Catches a CSD delivered out of place, unless byte 15 matches by chance (about 1 in 128) or, on a card `findCard()` does not find, the CSD starts one byte early onto a `$00` byte 14 or one byte late onto a `$00` first CRC-16 byte. Test 4 catches the early one (the `$FE` token lands in byte 0), and so does test 6 on a version 2.0 CSD; test 6 catches the late one (CCC's high byte lands in the TRAN_SPEED byte) |
| 6 TRAN_SPEED | `$32` in default speed mode | Spec constant |
| 7 Capacity | `cardSizeSectors()` equals the capacity computed from the CSD, and the cached capacity makes a raw read of the first sector past the end return `E_INVALID_PARAM` with the buffer untouched | Both paths agree and the bound is enforced |
| 8 getCardMaxSpeed() | Equals the rate the CSD's TRAN_SPEED encodes | Parsing consistency. `getCardMaxSpeed()` is 0 before any init; `$32` gives 25 MHz, which is also the driver's fallback when the init's CSD read fails, so on such a card the value is pinned but a parsed CSD is not told from that fallback; test 7's refused read shows the init parsed the CSD |

**Group 4: Timeout Values** (tests 9 and 10) — `getReadTimeout()` is the value for the card's class (a fixed 100 ms for SDHC/SDXC, 100 times TAAC clamped for SDSC; 100 ms is also the driver's value before any CSD is parsed, so on SDHC/SDXC and on an SDSC card that clamps the value is pinned but a parse is not told from the default); `getWriteTimeout()` is the card's own figure for its class, computed from the raw CSD (250 ms SDHC, 500 ms SDXC, and for SDSC 100 times the typical program time or 250 ms, the lower; Physical Layer 4.6.2.2), not the driver's busy ceiling.

**Group 5: CID / SCR / SD Status / OCR** (tests 11 to 17)

| Test | What We Verify | Why |
|------|----------------|-----|
| 11 readCIDRaw() twice | Both reads succeed and agree, and the first equals the CID read that keyed the card table; `getManufacturerID()` equals CID byte 0; the keying read differs from test 3's CSD read in at least one byte (failed when either read failed) | CID delivered whole, and the keying read held to it and held not to be the CSD, which carries its own CRC-7 and so passes test 12 (PNM and MDT are printed, not scored) |
| 12 CID byte 15 | Stop bit and CRC-7 of bytes 0-14, of the CID read that keyed the card table. Card-dependent (card-known), NOT RUN as test 5 is: only for a card `findCard()` does not find whose byte 15 is `$00` and whose bytes 0-14 are not all one value | Catches a CID delivered out of place and a CID found by its key alone; a conforming CID's byte 14 holds the year's low nibble and the month (1 to 12), so it is never `$00` and a CID that starts one byte early is judged. It passes a byte 15 that matches by chance (about 1 in 128), an all-`$FF` CID, and the CSD delivered for the CID, and is NOT RUN, on a card `findCard()` does not find, for a CID that starts one byte late onto a `$00` first CRC-16 byte. Test 11 holds them: its agreement check where its own read was delivered right, its MID check where the init's own CID read was (for the late CID, unless the OID's first byte equals the MID), and its check against the CSD for the CSD, where the CSD read delivered the CSD, and for an all-`$FF` CID where the CSD read was all `$FF` too |
| 13 Flags against the table | `cardWarnings()` and `cardCapabilities()` carry the flags the table records for the card, one check per column the table answers. Card-dependent (cmd-crc): NOT RUN only when the table gives none of the card's command-CRC, data-CRC or CMD23 answers (`findCard()` does not find the card, or all three are recorded as unknown) | The CMD23 column is a baseline |
| 14 readSCRRaw() twice | SCR_STRUCTURE 0, the 1-bit and 4-bit widths listed, the two reads agree, CMD23 listed when the driver found CMD23 working in SPI mode | Register fields the specification fixes |
| 15 readSDStatusRaw() twice | 1-bit bus, not secured, card type, speed class 0-4, the two reads agree over the 25 specified bytes, no byte keeps both fills | Reserved bytes may change, so are not compared. Every field checked may be 0 and the register's CRC is not visible to the suite, so 64 zero bytes delivered with `SUCCESS` would pass |
| 16 getOCR() | Power-up bit set, the voltage window lists every range of 2.7-3.6 V (bits 23:15, `$00FF_8000`), which the specification requires of every High Voltage SD Memory Card, CCS agrees with the CSD version | Cached OCR is coherent; a conforming OCR cached shifted or byte-swapped loses the power-up bit or a window bit |
| 17 eraseBlockSectors() | Equals the CSD's SECTOR_SIZE plus one, and 128 on a version 2.0 CSD. The count, 2 or 1, follows the CSD_STRUCTURE delivered (held by tests 4 and 16); never NOT RUN, though its entry names card-known. 128 is also the default before any CSD is parsed, so on SDHC/SDXC a parse is not told from the default | Documented contract |

**Group 6: Register Read Failure Limbs** (tests 18 to 27). Which outcome is expected for a corrupt CRC is the card's property, so the card table's data-CRC kind decides, never the driver's own `CW_NO_DATA_CRC` verdict. A build without `SD_INCLUDE_TEST_HOOKS` marks tests 18 to 27 NOT RUN for the build, each with its premise line.

| Test | What We Verify | NOT RUN when |
|------|----------------|--------------|
| 18 | Real-CRC card: all four registers report `E_CRC_ERROR` after every attempt, with it in `ERROR()`, and a clean read follows. Dummy-CRC card: a corrupt CRC is not refused (no catalog card reaches this limb) | data-crc: the table states no kind |
| 19 | One corrupt CRC is retried, and all four registers return the register a clean read does | data-crc: no kind or a dummy one |
| 20 | A failed CSD read makes `cardSizeSectors()` return 0 with the CSD's error in `ERROR()` | data-crc: no kind or a dummy one |
| 21 | `readSCRRaw()` and `readSDStatusRaw()` report `E_BAD_RESPONSE` when the CMD55 prefix is refused | build |
| 22 | Each register read leaves the status it returns in `ERROR()` | build |
| 23 | Both application-command registers report `E_TIMEOUT` when the CMD55 prefix gets no R1 (forged: nothing is sent to the card), and a clean read follows | build |
| 24 | R1 forced to `$80` and `$FF`: every register read reports `E_TIMEOUT`, with it in `ERROR()` and one counted substitution, and a clean read follows | build |
| 25 | R1 forced to `$04`: every register read reports `E_BAD_RESPONSE`, with one counted substitution | build |
| 26 | CRC forced to the placeholders `$0000` and `$FFFF`: each read succeeds in one attempt with `SUCCESS` in `ERROR()` and returns the bytes a clean read returns; the forced value is then disarmed. Runs on every card | build |
| 27 | CRC forced to `$0001`, `$FFFE`, `$8000`, `$00FF` and `$FF00` (one bit from each placeholder, the top bit alone, and one byte of each placeholder, which a placeholder rule widened to either byte would accept): `E_CRC_ERROR` after every attempt, for all four registers, then a disarm check | data-crc (real CRC only): the comparison is skipped on a dummy-CRC card |

**Group 7: Cached Getters With The Worker Stopped** (tests 28 and 29)

| Test | What We Verify | Why |
|------|----------------|-----|
| 28 | `stop()` succeeds; with no worker each register read and `cardSizeSectors()` report `E_NOT_MOUNTED`; the cached getters answer what they did and leave `ERROR()` as the last command left it | The getters are pure accessors |
| 29 | `cardWarnings()` and `cardCapabilities()` report only their documented masks, `$35` and `$0A`, which do not overlap | Mask contract |

The suite then initializes the card raw again so the closing test (30), the scored `unmount()` and `stop()`, runs on a live worker. The card-dependent list is tests 5, 12, 13, 17 and 18 to 20 and 27 (and, in a build without the hooks, 21 to 26 as well). With the hooks, each declares its checks with `declareListedChecks()`; without them, tests 5, 12, 13 and 17 do, and tests 18 to 27 are NOT RUN for the build and declare none. The suite declares its assertion count with `declareScores()`.

---

### 4.15 SD_RT_speed_tests.spin2

**Purpose:** Validate the speed control and CMD6 high-speed mode APIs — SPI frequency management, card speed detection, and high-speed mode switching.

**Why we test this:** The speed API controls the SPI clock frequency and enables 50 MHz high-speed mode via CMD6. Incorrect frequency calculation produces communication failures. CMD6 mode switching is a complex protocol that can leave the card in an inconsistent state if not done correctly.

**Pragmas:** `SD_INCLUDE_SPEED`, `SD_INCLUDE_REGISTERS`; the fault-injection tests need `SD_INCLUDE_TEST_HOOKS` and the TX phase-cliff group needs `SD_INCLUDE_INSTRUMENT` (or `SD_INCLUDE_ALL`).

**How the suite runs.** The speed API is tested on a card initialized raw (`initCardOnly()`), with no volume mounted. Every clock is asserted at the value `setSPISpeed()`'s documented rule gives, computed from `clkfreq`: the half-period is the request's, rounded up to whole system clocks and never below 4, and the rate reported for it is `clkfreq / (2 * half-period)` rounded up to the whole Hz, so `setSPISpeed(getSPIFrequency())` keeps the rate in use; the expectations therefore hold at any system clock, and the TX phase-cliff rungs are chosen by half-period rather than frequency. The card's mode is asserted through its CSD. What a card is known to do (its data-CRC kind, whether it switches to high speed) comes from the card table, keyed by the CID: a card the table does not hold, or a value it records as unknown, marks those tests NOT RUN, and for any other card each runs against the table's value. The integrity tests read and write one raw scratch sector; when none can be chosen the setup failure is scored once and only the round trips are skipped.

#### Test Groups

The groups run in this order.

| Group | Test | What We Verify | Why |
|-------|------|----------------|-----|
| Speed Calls With No Worker | `attemptHighSpeed()`, `checkHighSpeedCapability()`, `checkCMD6Support()`, `readSwitchStatusRaw()`, `readSwitchResultRaw()`, `setSPISpeed()` | Each reports `E_NOT_MOUNTED`, after a refused `setHighSpeedNegotiation()` has put another code in the cog's `ERROR()` slot | The call refused, not an answer |
| Always-Available Speed Info | `getSPIFrequency()` after init | The standard 25 MHz rung on a card the table records as sending a real data CRC; any legal rung at or below it on a dummy-CRC card (NOT RUN, data-crc, for a card the table does not hold or records as unknown) | A probe that backed off fails a real-CRC card |
| | The clock after init | A legal rung at or below the standard speed on every card | |
| | `isHighSpeedActive()` | False at the standard clock | |
| | `setSPISpeed()` | Changes the frequency; read/write integrity at 20 MHz | No corruption at a non-default speed |
| CMD6 / High-Speed | `checkCMD6Support()` | Its answer pairs with `ERROR()` and agrees with the SCR's SD_SPEC | Parsing consistency |
| | `checkHighSpeedCapability()` | Its answer pairs with `ERROR()` (card-dependent, high-speed: NOT RUN when the card is unknown and its SCR says SD_SPEC below 1, so there is no CMD6 to ask) | |
| | `attemptHighSpeed()` | Consistent with `isHighSpeedActive()`: 2 checks when it declined, 3 when it switched; never NOT RUN | No inconsistency |
| | The card table | `checkHighSpeedCapability()` and `attemptHighSpeed()` agree with the table (card-dependent, high-speed) | |
| | After the attempt | Data integrity; after the restore HS is inactive at the standard clock | No corruption from the mode switch |
| | Refused CMD55 (hooks) | `attemptHighSpeed()` reports `E_IO_ERROR`, not a decline, when the card cannot be asked | A failure to ask is not a "no" |
| | Corrupted verify (hooks) | `attemptHighSpeed()` reports `E_IO_ERROR` when the high-speed verify read differs from the baseline and puts the card back in default speed mode; the card confirms the switch back, so it is not re-initialised (`getTestSpeedResetCount()` does not move) (card-dependent, high-speed: NOT RUN when the table says the card does not switch) | A switch back the card does not confirm re-initialises it; that case is the mount-interaction suite's |
| | Negotiation setting (hooks) | `setHighSpeedNegotiation()` refuses an unknown mode with `E_INVALID_PARAM` and keeps the setting; an accepted setting leaves `ERROR()` alone and `HS_NEVER` makes `attemptHighSpeed()` decline without asking | |
| Speed Boundaries | `setSPISpeed(400_000)` | The init speed; data integrity after the restore | |
| | `setSPISpeed(25_000_000)` | The standard speed | |
| High-Speed Mode Exits | `setSPISpeed()` exits high-speed mode | Card-dependent, high-speed (a card the table holds a high-speed answer for) | |
| TX Phase-Cliff Rule (instrument) | The effective TX pad clears the measured cliff at every measured half-period; hp 5 moves the pad off the configured default; `debugSetTxPadRuleEnabled()` defeats and restores the rule; the shipped hp 7 configuration is untouched; `setSPISpeed(getSPIFrequency())` keeps the rate and half-period at every rung visited | NOT RUN for the build without `SD_INCLUDE_INSTRUMENT` | |
| The CMD6 status block | `readSwitchStatusRaw()` | Returns the CMD6 status block; its high-speed support bit agrees with `checkHighSpeedCapability()`; `E_BAD_RESPONSE` on an SD_SPEC 0 card (1 check when the SCR could not be read or says SD_SPEC 0, else 6; never NOT RUN, its entry names high-speed) | The status block is the byte-13 oracle for the capability query |
| The CMD6 switch asked of any card | `readSwitchResultRaw()` | Returns `SUCCESS` with a function group 1 result of 1 (switched, and switched back) where the card's check-mode block, read first, offers High-Speed, and `$F` (refused) where it does not; afterwards `isHighSpeedActive()` is false, `getSPIFrequency()` is the clock before the call, and a sector 0 read at that clock succeeds; `E_BAD_RESPONSE` on an SD_SPEC 0 card (1 check when the SCR could not be read or says SD_SPEC 0, else 5; never NOT RUN, its entry names high-speed) | The switch the census asks of a card whose check says no leaves the card in default speed mode at its clock |

The closing test scores `unmount()` and `stop()`. The suite no longer tests `getReadTimeout()` and `getWriteTimeout()`; they belong to the register suite (§4.14, Group 4).

---

### 4.16 CRC counters (now in SD_RT_crc_validation_tests.spin2)

The read-CRC counters (`getCRCMatchCount()`, `getCRCMismatchCount()`, `getCRCRetryCount()`) and the write re-send counter (`getWriteCRCRetryCount()`) are certified by the "CRC Counters on a Healthy Card" group of `SD_RT_crc_validation_tests.spin2`, which runs right after the init verdicts. Its first three tests run before any fault is armed: zero mismatches and retries on a healthy card, and one match counted per validated raw read (the init's matches plus the one read; validation skipped by construction on a card that sends a dummy data CRC). Its last test (test 5) first makes each counter non-zero with a fault of its own kind that counts on every card whatever its data-CRC class: a one-shot targeted read failure of sector 0 (`setTestFailSector(TF_READ)`, which fires on a dummy-CRC card too) moves the mismatch and retry counts, and, where the write gate gives a scratch sector, a CMD24 refused once on its CRC-7 (a forged R1) moves the write re-send count. It then shows each count readable after `unmount()` and back at zero after the next card init, which a kept non-zero count cannot pass, and that the match count restarts. The test is card-dependent only in its count: 17 checks without a scratch sector, 22 with one. The forced single read-CRC mismatch test (test 6) also scores one mismatch and one match on a real-CRC card. The write gate is decided once, just before test 5.

---

### 4.17 SD_RT_coherence_tests.spin2

**Purpose:** Validate that the file layer sees a directory sector that changed behind a listing or a lookup, whether the change was a create, a delete or a raw write of one or two blocks.

**Why we test this:** The driver uses independent sector caches (BUF_DIR, BUF_FAT, BUF_DATA) that can hold the same physical sector. When `createFileNew()` writes a directory entry via BUF_DIR, the BUF_DATA cache may still hold the old copy of that sector. If a directory listing then reads via BUF_DATA, a stale copy hides the new file. A raw `writeSectorsRaw()` of a directory sector is the same hazard from outside the file layer: the contract says a raw write can change any sector and does not yet say that the file layer then sees the change, which the third test asserts.

**How every test is built so that a stale cache can be seen.** The directory is a fresh one, so its first sector holds `.`, `..` and the entries made in it, and the listing and the lookup both read from that sector. The entry's place is found raw (`isp_rt_filemap`) before the call under test is judged, so the test names the sector a stale copy would be served from. What a listing shows is judged by name against what the raw sector holds, never by a count.

#### Test Groups

**Group 1: A listing is current after the directory changes** (2 tests)

`COHDIR` is made in the root and entered; `COHA.TXT` is created in it and its entry is found raw in the directory's first sector. The directory is listed once to prime the cache.

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| Dir-Create-Dir shows new file (cache invalidation) | `createFileNew()`, `openDirectory()` + enumerate | `COHB.TXT`'s entry is in the primed sector (raw); the second listing lists `COHB.TXT` and still lists `COHA.TXT`; the enumeration ends with `E_FILE_NOT_FOUND` | A create must not leave the listing's copy of the sector stale |
| Dir after delete shows correct count | `deleteFile()`, `openDirectory()` + enumerate | `COHA.TXT` has no live entry (raw); the listing no longer lists it and still lists `COHB.TXT` | A delete must show in the next listing |

**Group 2: A raw write of a directory sector is seen by the file layer** (4 tests)

| Test | API Under Test | What We Verify | Why |
|------|---------------|----------------|-----|
| A raw rewrite of a directory entry's sector, in four forms: `writeSectorsRaw()` of one block, `writeSectorRaw()`, and `writeSectorsRaw()` of two blocks with the entry's sector first and with it second | `openFileRead()`, `writeSectorRaw()`, `writeSectorsRaw()` | A priming open finds the file and leaves the entry's sector cached; the sector is rewritten raw with the name changed (the other block of a two-block write is read raw first and written back unchanged, then read back); the new name opens and the old name returns `E_FILE_NOT_FOUND` | A raw write must drop every cached copy of every sector it covers, wherever in the range the cached sector lies; a write that invalidates no cache tier leaves the directory cache serving the pre-rename sector |

The suite deletes everything it made at the start and at the end. Before anything is written the card's identity is read raw (its CID, through `SD_INCLUDE_REGISTERS`) and a card the table marks never-format, a near miss of one, an unread buffer or a CID that fails its CRC-7 is refused; a correctly read unknown card passes. It declares five tests (the worker's cog, the two listing tests, the rewrite and the closing test), scores the worker-cog test by assertion and every other by sub-checks, and has no card-dependent test.

### 4.17a Suites that exist for a build arm or a tier

These suites are named here with what each proves; a count cell in the tables above reads `-` until a transcript supplies it.

**SD_RT_smoke_tests.spin2.** What every build of the driver must do, whatever feature flags it carries. It names no `SD_INCLUDE_*` flag: the build line gives it the flags under test, and a build with none is the core driver. It writes a three-sector file through the handle API and compares every byte of the read-back with the run's nonce pattern, unmounts and mounts, reads the last sector, deletes the file and checks the driver then reports it missing. With the raw tier in the build it also reads the file's sectors raw through its own FAT chain, and after the delete reads the file's directory slot raw (deleted) and every cell of its chain in both FATs (free); that test, those checks and the oracle's declaration are left out of every other build, and the suite declares one test fewer there. It uses no fault injection, so it compiles and runs with `SD_INCLUDE_STACK_CHECK` present or absent. Before the first write, a build that carries a register tier (`SD_INCLUDE_REGISTERS`, `SD_INCLUDE_SPEED` or `SD_INCLUDE_ALL`) reads the card's CID raw through `readCIDRaw()` and refuses a card that must never be written (a CID that cannot be read or fails its CRC-7 is refused too; a correctly read card the table does not know may be written), then states what the card table knows of the card; a build with none has no such call, so the gate is not built: the suite says so, and such a build runs only through `run_regression.sh` (`--only` or `--flags <set>`), whose host card gate reads the card's identity first, never through `run_test.sh` alone.

**SD_RT_hs_integrity_tests.spin2.** Data integrity in verified high-speed mode: raw single- and multi-block writes and reads, one file across several clusters, four files at once (two in a subdirectory), async write and read, three helper cogs writing while the suite cog reads, and async and blocking calls interleaved across cogs. The judge is the default rate: data written at high speed is read back after the card has left high speed, by raw reads and by the file-map oracle; data read at high speed was placed at the default rate and raw-verified there first. Every high-speed test enters high speed with `attemptHighSpeed()` and asserts `isHighSpeedActive()` and `getSPIFrequency() == RT_HS_HZ` before and after its I/O, that the read CRC mismatch, read CRC retry and write CRC re-send counts did not move, and that nothing outside the test's own entries changed (the first FAT sectors of both FATs, the root, the subdirectory, FSInfo and the sectors either side of the scratch region). Test 2 asks the card table, never the driver's own probe, whether the card switches to high speed: on a card that does, a failed negotiation fails the test; on a card that does not, the decline is asserted and tests 4 to 13 are NOT RUN; on a card the table holds no high-speed answer for (an unknown card, or a known one with the column empty), tests 2 and 4 to 13 are NOT RUN. Each of those NOT RUN tests waits on high-speed, and tests 2 and 4 to 13 each declare their checks (`declareListedChecks()`). A known answer opens and closes the window (tests 3 and 14): two seeds differ at every byte, the comparator finds an exact fill and a flipped byte, a scratch sector written with one seed and then another reads back the second, and the clock and the default rate are the ones the build asked for. It prints `instrument ok` or `instrument BROKEN: <first failing check>`; built with `-D HSI_MUTATE` the media check expects the stale seed and must print `instrument BROKEN: media known answer`. It writes a 256-sector scratch region in the volume's highest clusters, which FAT1 must show free first, and the identity gate refuses to write a never-format card, a near miss of one, or a CID that is unread or fails its CRC-7 (each fails setup); a valid CID the table does not know passes and the suite runs.

**SD_RT_write_read_seek_tests.spin2 (tier 2).** What one handle does when calls of more than one silo are interleaved on it, each judged by the handle's own answers and by raw sector reads: a cross-boundary in-place overwrite follows the chain (a three-cluster file with its first two clusters overwritten, so a boundary advance that orphans the tail shows), writes, seeks and reads interleaved across sector and cluster boundaries on one handle, a seek to the size of a file of exactly one cluster followed by an append, a refused write (`E_DISK_FULL` under a cluster cap) that leaves the handle's position and its later reads, seeks and appends sound, a write left unsynced in the handle's buffer written to the card at a cross-sector seek (the sector read raw between the seek and the close) and read back on the same handle, and the free count read raw before the fixtures and after their deletes, so a stray cluster taken anywhere shows. The single-silo versions of the read and seek cases belong to the read/write and seek suites, and `writeHandle()` stopping at a bad link to the file-write suite. Before anything is written the suite reads the card's CID raw (`SD_INCLUDE_REGISTERS`) and refuses a never-format card, a near miss of one, an unread CID or one that fails its CRC-7. It writes nothing raw.

**SD_RT_mount_interaction_tests.spin2 (tier 2).** What a mount does to a session already open: after a high-speed attempt, unmount() and mount() leave high speed off and the card usable; a double mount keeps an open file handle and the working directory, each judged raw as well; and a root directory away from cluster 2 serves listing, file and directory operations, after which the card is restored. The card's identity is read raw from its CID, and the card table says what the high-speed unmount test expects: it is one of the two card-dependent tests, and it declares five checks, six when the table holds an answer for the card, so on a card the table does not know it still runs the checks that need no answer. The other is the unconfirmed switch back, which needs the test hooks (the suite builds with `SD_INCLUDE_TEST_HOOKS`; a build without them records the test NOT RUN for the build) and runs only on a card the table records as switching to high speed: with a volume mounted and a write handle open, a failed attempt whose switch back reads as unconfirmed (`setTestForceHighSpeedMismatch()` with `setTestForceSwitchUnconfirmed()`) re-initialises the card once (`getTestSpeedResetCount()`), returns FALSE with `E_IO_ERROR` in `ERROR()` and high speed off, leaves command-CRC checking as the session set it, and the open handle takes its next write, closes, and the file reads back whole; `setSPISpeed()` and `unmount()` out of high speed, each with its switch back unconfirmed, re-initialise the card once more each and return what they return on a confirmed one. A card that must never be written is refused before anything is written. The suite puts FAT[1] of both FATs and the FSInfo sector back at its end.

---

### 4.18 Supplementary Tests (not in core count)

#### SD_RT_error_handling_tests.spin2

`ERROR()` as one cog's record across calls of every group: it reports the failing operation and does not clear on read; a successful file, directory, volume or timestamp call clears a stored failure to `SUCCESS`; the pure accessors (`handleError()`, `isHandleError()`, `lastFlushError()`, `ERROR()` itself, and `isComplete()` in an async build) leave it alone; and handle-tier, file-tier and already-exists codes reach it. The single-group refusals (an invalid handle, a read past EOF, slot reuse, a directory handle's file calls, a rename onto an existing name) are held by their silos.

The suite declares its tests and fixed checks and has no card-dependent test.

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

**The instrument is proved elsewhere.** The hooks' own behavior (arming, disarming, the counters, the direction of a fail, a one-shot and a sticky fail) is held by the test-hooks suite (`SD_RT_test_hooks_tests.spin2`); `setTestForceReadError()` firing is held by the recovery suite (its count of consumed failures asserted), the forced read errors also by the CRC-validation suite, and the stall of a multi-block transfer also by the multi-block suite. This suite is the hooks turned on the driver: it no longer carries groups that test the injector itself, so a red here that smells of an arm that did not fire is judged against the test-hooks suite first. Several tests print a `CANARY` line when the card's answer contradicts the reading that decided whether a scenario ran.

Its groups, in the order the suite's header lists them:

| Group | What it proves |
|---|---|
| Primitive Failure Reporting | `readSector`/`writeSector` failures surface as specific codes, not as a generic false; a failed FAT read reaches the caller as an error instead of a stale chain walk |
| Tier-1 Silent Corruption Paths | Allocation, delete, directory create, rename and move each check every metadata write (one failed metadata write per test), so a half-completed operation leaves the recoverable on-disk state and says so |
| Search Failure Is Not Not-Found | A failed directory read is distinguishable from a genuine miss, and the create-path existence check fails **closed** rather than writing a second entry |
| Short Count Is Not End Of File | A read or write that stops part-way returns a positive partial count and `handleError()` says why, so 0 from `readHandle()` means end of file and nothing else |
| A Background Flush Failure Reaches Somebody | The idle auto-flush has no caller to return to, so its failure is retained for `lastFlushError()`. These tests are slow by nature: they wait out the driver's 200 ms idle window twice |
| Operations That Could Not Fail, Now Can | `sync()`, `freeSpace()` and `stop()` propagate status; a `stop()` whose final unmount fails returns the failure, stops the worker and returns both locks |
| Directory Extend Reports The True Code | An I/O failure while growing a directory reports `E_IO_ERROR`, not `E_DISK_FULL` |
| A Card That Went Busy Mid-Write And Stopped Answering Needs A Power Cycle | A write's busy reaching the busy ceiling, then silence, is `E_CARD_NEEDS_POWER_CYCLE`; the same silence is `E_NO_CARD` once the card state is ready again |
| What The Driver Notes In The Card's Traffic | `setTestForceR1Lead()` and `setTestForcePreselect()` forge one byte a card out of step sends: a leading byte before an R1 is passed over, recorded (`RF_OFF_GRID`, the command and the byte) and counted, and the read succeeds; a busy line before a command is waited out, the wait is counted (`preselectWaits`) and the read succeeds; a byte before a command that is no busy level is not waited for and the read succeeds |
| Sticky First Failure Reaches Close | A failure the caller walked past on one handle is still reported when the handle closes; a clean file does not inherit it |
| Multi-Block Streamer Stall Stops With A Clean CMD12 | A CMD18 whose first burst is expired sends exactly one CMD12, which gets a clean R1, and the next multi-block read works |
| Single-Block Streamer Stall On A Read; Single-Block Read Handed A Byte That Is No Start Token | A single-block read the driver gives up after its command went out is ended with CMD12 before the card is deselected. A raw read whose burst the streamer cannot finish is bounded, sends exactly one CMD12 and ends `E_TIMEOUT`, and the next read works. A raw read handed a byte where its start token is due (`setTestForceTokenByte()`) ends `E_BAD_RESPONSE` after exactly one CMD12, is not marked as a card giving no answer, and the next read returns the sector: once with a byte that is no token of any kind, handed while the card's block is still to come, and once with a data error token, handed after the card's own block was passed over, whose stop's R1 must be the card's own reply. A read that meets the line held low (`setTestForceNoAnswer(2)`, every byte `$00`) ends `E_BAD_RESPONSE` with no CMD12 sent and the no-answer mark set, and the next read returns the sector once the line is released |
| Multi-Block Misaligned Read, Multi-Block Misaligned Write | A burst the card receives a few bits short: the read stops with one clean CMD12; the write fails with nothing counted, the media is read raw with the second sector kept, a later write lands, and the card is recovered; the write's status, stop and card state depend on the bytes the card sends and are printed, not judged; each group first writes a fixture of its own to the scratch pair. The write first turns the card's CRC checking off, and that CMD59(0) is judged against the setter's contract rather than pinned to SUCCESS: where the card refuses or does not answer it and checking still reads on, the write test is NOT RUN for the card's state (after no answer the card's own state is unknown, so the CMD59(1) is sent unscored, its status is noted, a status other than SUCCESS is noted as leaving the CRC setting unverified for the groups after if the card answers the probe, and the card is probed); so it is when the call returns E_CARD_NEEDS_POWER_CYCLE with ERROR() equal to it, whatever checking then reads (it reads as the last re-init left it, FALSE where that re-init reset the card and ended without a clean R1 to a CMD59(1); no reply came while the card state stood at needing a power cycle, so whether the frame was sent is not known: the command that gives back the mount's choice of checking is sent unscored, its status noted, and the card is probed, as after no answer), and when the mount left checking on on a card carrying CW_NO_CMD_CRC (accepted unjudged: the driver refuses the CMD59(1) that would give the record back, so the test cannot run on that card, and nothing is sent); any other answer, E_NOT_MOUNTED (a fixture fault) among them, fails it; the CMD59(1) that then gives back the mount's choice must return SUCCESS with checking on, and a refusal or no answer fails the test, since later groups would run with checking off; a restore that does not return SUCCESS also probes the card |
| Multi-Block Forced Refusal | A block whose data response is forged `$0B`, with a forged status reply (`debugForceCMD13Response()`, R1 `$04`, status `$00`) armed beside it for the status check after the stop; `getTestErrorCount()` counts each forgery the call took. The first test: the call fails `E_CRC_ERROR` with nothing counted and fail path 4, also when a status check after the stop took the forged reply and failed; one CMD12 stop is counted, or none when the card's busy outlasted the write ceiling before the stop (accepted only when the test's own clock shows a busy past the ceiling; a busy that runs out after the stop leaves the one CMD12 counted); the second sector keeps its pattern (the armed write carries a pair of its own); and the next read succeeds. The second test judges the stop by what the driver documents for it: a CMD12 stop that got no R1, or a busy past the write ceiling, makes no status check, so the call took only the forged token and no status check was skipped (`getStatusChecksSkipped()` unchanged). Any other stop is a CMD12 stop that got its R1 and whose busy ended, whose status check takes the forged reply on a card whose CMD13 is relied on; on a card whose CMD13 is flagged unreliable none is sent and the skipped-check count rises by one. The second test is NOT RUN after a lost card, and when the group's gate keeps the group from running, where the first is NOT RUN too, or scored red when the gate finds a scratch cluster taken in this group |
| Multi-Block Streamer Stall On A Write Recovers; Single-Block Streamer Stall On A Write Recovers | The CMD25 group (the control write read back, the armed write, the recovery read, and a stall whose status check after the stop is forced to fail, on any token the card answers) and the CMD24 group (the first three without the forced status check). The write CRC enforcement is measured first on a plain CMD24 with a forced bad CRC; the reading only says which token to expect, so the seven tests run on every reading it gives, a card whose CMD59 setting and reading disagree included, and an answer that contradicts the reading prints a `CANARY` line. A measurement that gives no reading is a setup failure: the first test is scored red and the other six are NOT RUN. The tests are also NOT RUN after a lost card and when another stall-group setup failure (scored red on the first test) skips the scenarios, the armed and recovery tests when their control failed, and the status-check test on a card whose CMD13 is flagged unreliable. The card's documented answers are asserted once the armed write has run, by the token the card answered: a refused block (`$0B`, `$0D` or any other), a stored block, a block that got no data response, a stop the card did not confirm, and a block still busy past the ceiling; in the status-check test the forged reply is taken exactly when the driver's path makes a status check after the stop. The armed CMD25 writes carry a pair of their own, so a second block that landed shows on the second sector, and the armed CMD24 write is shown not to have been re-sent, both when the card answered the block and when it gave no data response. A fault that was not applied at all, and a block that ended with SCK short, are failed checks. Each stop is proved by a test-hook CMD12 stop counter, and the closing `unmount()` and `stop()` are scored against whether the worker cog runs |
| Card Left As Found | The scratch pair, FAT[1] and the free count are what the suite found; the pair is written back also after a write-stall check found it in doubt, when its clusters read free |

**What a failure in this suite means.** A red here can mean the driver stopped reporting an error, or that a hook did not arm the failure; the armed write-stall tests fail when the injected fault was not applied at all (counted by `getTestErrorCount()`), and a test that cannot run keeps its number and is recorded NOT RUN with its reason before anything is written, or fails when the cause is a setup failure.

**Safety.** The suite's raw writes land on two consecutive scratch sectors in the highest whole clusters of the volume's data area (chosen by `utils.scratchRegion()` from the card's own MBR and boot sector), on the directory-extend fixture's own directory (whose first sector the driver names and the card's own `.`, `..` and root entries confirm before every raw fill and wipe), and on FAT[1], and nowhere else. The FAT cells of every cluster the pair touches are read and must be free before the write-stall tests and before each later group that writes the pair; the pair is read and kept first, read again before the first write to it, and written back and compared at the end; the sectors either side of it must not change. FAT[1] of both copies is read before anything is injected and written back after the last unmount. The suite starts in a raw session (`initCardOnly()`) and mounts the volume only after the write gate and every setup read have passed, because a mounted session's unmount writes FAT[1] after a failed read of the volume, or after a mount that found it damaged, with nothing written by the suite. On a card the suite may not write, or whose CID cannot be read, every test that writes is skipped, the reason is printed, and the tests that only read still run in that raw session: the volume is never mounted and nothing is written to the card. A setup read that fails on a card that may be written ends the run in the raw session too, before anything is written. A card that stops answering ends the suite there with the scratch pair not restored and the cleanup NOT RUN; a scratch cluster a file has taken since setup, or a write-stall check that finds the pair in a state it cannot account for, makes the groups that write the pair after it NOT RUN while the cleanup and the free-count check still run. The suite ends by asserting that the free count is the one it started with, and the run is long (a stalled write waits out the streamer's give-up, and a card still busy up to the driver's write ceiling).

#### SD_RT_cogcwd_tests.spin2

Per-cog working directory isolation: each cog's working directory is its own, no other cog's call moves it (a caller stopped inside a command, a mount while mounted and an unmount and mount included), a stopped cog's working directory is released, and a cog's listings, renames, moves and new directories resolve in its own directory. The driver keeps one working-directory sector for each cog id. The suite runs one worker cog beside the main cog for the two-cog tests and up to five caller cogs (cogs 3 to 7) for the stopped-caller and many-cog tests, all on stacks the framework registers. Where a test claims two cogs worked at once, each cog's span of work is stamped with `getct()` and the spans must overlap, and each cog raises a flag inside its work and waits, bounded, for the other's, so the overlap is held by construction whatever either cog's speed; the staging that precedes each test (the main cog already in its directory, the worker's change to the root returned, the worker then in a different directory, as read back from `debugGetDirSec()`) is judged, never assumed. The run begins by removing what an earlier run left (a directory the suite owns that still holds entries is emptied, and the entries counted) and by recording the card's free sectors and the length of the root directory's cluster chain (read raw); it ends by removing everything and requiring the free sectors, plus the sectors the root grew by, to equal the start. The suite reads the card's CID raw before it writes (a never-format card, a near miss of one, or an unread or CRC-failing CID is refused) in builds that carry the register tier (`SD_INCLUDE_REGISTERS`, `SD_INCLUDE_ALL` or `SD_TEST_HS_ALWAYS`), and has no card-dependent test.

| Group | Test | What We Verify | Why |
|-------|------|----------------|-----|
| Basic CWD Independence | Two cogs in different dirs see different files | Each cog opens its own directory's file by bare name and does not find the other's; counts and bytes judged | Proves per-cog indexing works |
| | Another cog's directory changes leave this cog's working directory | The worker, held at a gate between steps, goes to a directory by name, to `..`, to `/`, to an absolute path and makes one refused change; after each step the main cog's two-sided probe and its own sector are unchanged and the worker's sector says where the step left it | A change to `/` or to a name that reset every cog, or a refused change that moved the caller |
| | Both cogs create files in their own CWD | Each file is in its own directory, absent from the other's and from the root | A create that ignored the directory |
| CWD Persistence Under Load | Each cog's working directory holds while both cogs create and delete files | Ten create, write, close, find-by-absolute-path, delete cycles on each cog, then a marker file per cog found only in its own directory | A drift of the directory, even for one cycle |
| | Every cog is at the root after an unmount and mount, and a mount while mounted changes nothing | A mount of the mounted volume leaves the main cog and the running worker where they were; an unmount and mount puts both at the root | A directory that survives a remount |
| A Cog That Stops | A caller stopped inside a command moves no other cog's directory | Another cog's CWD unchanged | A command abandoned by its caller does not run against a neighbour's directory |
| | A stopped cog's working directory is put back at the root | Release on stop | A new program on that cog id starts at the root |
| A Stopped Caller's Request | A caller stopped while queued: its command is not run and its slot is answered once; a caller that stopped inside its append leaves no stuck slot (a new program on its id is served); a slot left in flight by such a caller is answered by the stop's close | Queue slot hygiene for a caller that disappears | Two tests of the suite read the worker's queue block, so in a build without `SD_INCLUDE_STACK_CHECK` they are NOT RUN for the build (`NEEDS build`, listed with no run declared); in any other build they are fixed tests of 3 checks each |
| Deleting Another Cog's Working Directory | `deleteFile()` of a directory another running cog works in returns `E_FILE_OPEN` and leaves it on the card; once that cog has stopped the same delete succeeds | A working directory is held open for deletion purposes | |
| Six Cogs, Each In Its Own Directory | Six cogs (the main cog and five callers on cogs 3 to 7) each in a directory of their own, the callers moving first | The six sectors are pairwise different, each caller's sector is unchanged by the others' moves and equals the sector the main cog reads on entering the same directory | Cogs beyond the first two holding a directory, and the reverse order of movers |
| Listings, Renames And Moves Resolve In The Caller's Directory | With both cogs working at once: `openDirectory(".")` and `openDirectory("")`, `rename`, `moveFile`, a relative `newDirectory` and a `readDirectory(index)` listing | Each cog sees and changes only its own directory; the card, read by absolute path, agrees; neither cog's directory moved | A path consumer that used a shared directory |
| Cleanup | Every file and directory is removed (strays in the suite's own directories are emptied and counted), the free sectors plus the root's growth equal the start, no close or delete failed, and the volume unmounts | The run leaves the card as found; a worker that died would fail the unmount | A leaked cluster or file |

A stopped caller's test opens the file by its bare name from the main cog's own directory, so a command run under another directory would not find it. In a build without `SD_INCLUDE_STACK_CHECK` the two tests that read the worker's queue block are NOT RUN for the build.

#### SD_RT_stress_tests.spin2

Sustained concurrent load testing. Multiple cogs issue rapid file operations simultaneously to stress the worker's first-come, first-served queue and handle management. In a build that carries the register tier (`SD_INCLUDE_REGISTERS`, `SD_INCLUDE_ALL` or `SD_TEST_HS_ALWAYS`) the card's CID is read raw before the first write and a never-format card, a near miss of one, or an unread or CRC-failing CID is refused. The suite has no card-dependent test.

| Test | What We Verify | Why |
|------|----------------|-----|
| Reader integrity during concurrent writing | The suite cog reads a two-cluster file, whole sectors and stretches inside a sector, while the worker appends to another file across a cluster boundary; every byte is the run's nonce pattern at its position (the position carries the 64 KB block, so no two sectors of a fixture match); seeks and closes succeed; the reads overlapped the writer's run in both halves of it, and some began after the boundary chunk was written | Lock serializes reads and writes correctly, and the chain step and FAT cache work under contention |
| Writer integrity verification post-read | The writer's file has the size written and every chunk of the pattern, through the handle API and, where the build has the raw tier, read raw through the file's own chain; the writer's close landed every byte | No read-side mutation of write buffers; the writer's data reached the card |
| Both cogs reading same file simultaneously | Each cog reads at positions of its own, whole sectors and stretches inside one; no wrong bytes, refused seeks or failed closes; the reads overlapped in both halves of the worker's run | Handle-based API allows concurrent readers, and a handle crossed between cogs reads wrong bytes |
| Rapid open/close cycles under contention | Each cog opens, reads from a position of its own (first and last sector) and closes, every cycle; the cycles overlapped | No handle leak, crossed handle or deadlock; stress test for handle pool and lock release |
| Fixtures' removal | Both fixture files delete with SUCCESS (not run after a worker was left inside a driver call) | The suite leaves the card as it found it |

A worker publishes its result only while its launch is the latest, a worker left inside a driver call by a timeout is recorded as left running, and the tests that follow do not run. The fixtures are sized from the volume's cluster size.

#### SD_RT_timestamp_tests.spin2

The date/time stamps the driver writes into a directory entry, read straight from the card. The clock itself (`getDate()`, `setDate()`, the calendar, the clock as session state, the date requests behind long commands and the clock's start) is in `SD_RT_clock_start_tests.spin2`, the sleeping idle worker is in `SD_RT_idle_worker_tests.spin2`, and this suite reads no more of the clock than the stamps need. The card's CID is read raw before the first write and a never-format card, a near miss of one, or an unread or CRC-failing CID is refused. `getDate()` is a request the worker serves, so every reading is judged against the count taken when the answer came back. The run is long (one counter wrap is 13.42 s at 320 MHz) and its limit is 420 s.

| Group | Test | What We Verify | Why |
|-------|------|----------------|-----|
| The mount default | With no `setDate()` the clock starts at the mount default, 2009-01-27 07:00:00, and a new file carries it | The stamp on the entry | The default a session without a date carries |
| A create stamps the entry | A create writes the creation and write stamps from the clock; `setDate()` timestamp on a new directory | Packed FAT date/time in the entry matches the date set, the write stamp equal to the creation stamp | The clock's packed stamp has the correct bit layout |
| `setDate` / `getDate` | `setDate` sets the correct write date and time | The entry holds the date set | |
| | Mod timestamp updated on close | WrtDate/WrtTime equal the clock set before the close, not the one at create | Close path writes the timestamp to the entry |
| | Timestamps advance over time | File B later than file A (5 s apart) | The clock advances in real time (FAT's 2-second units) |
| Long commands and the stamps | After settle, a worker whose raw upper long reads two wraps behind keeps the carried value | Stamps stay within 2 s for two wraps (simulated erratum E3) | The per-reading check after settle |
| | A hold of more than one counter wrap loses no clock time | A file stamped right after it is within 2 s of this cog's count | A long command does not lose the clock |
| | A FAT scan that holds the worker for more than one counter wrap loses no clock time | The scan made at least one whole-FAT pass; a stamp right after it stays within 2 s | Same, through the scan |

The hold test reads the worker's queue block, so it is NOT RUN for the build (`NEEDS build`) in a build with `RT_USER_BUILD`; in any other build it is a fixed test. Two tests depend on a time window, and each is NOT RUN for timing (`NEEDS timing`), never red, when the window is missed: the mount-default test, when more than 4 s pass from the mount to the close, and the odd-second test, when its set, create and close cross a second twice.

#### SD_RT_clock_start_tests.spin2

The clock-only silo: `setDate()` and `getDate()`, with no directory entry read (the stamps a file's entry carries are `SD_RT_timestamp_tests.spin2`'s). Before the worker starts, `setDate()` is refused with `E_NOT_MOUNTED`, `getDate()` reads 2009-01-27 07:00:00 and `stop()` returns `SUCCESS`; then `setDate()`/`getDate()` round-trip, the clock advances over 5 s, `setDate()` rejects each out-of-range field and accepts the boundary values, the calendar carries (the clamp at 2107-12-31 23:59:58 without a wrap to 1980, 2026-12-31 into 2027, 2028-02-29, 2100 not a leap year, `dateToDay()` at `MAX_FAT_DAY`), the clock belongs to the driver session (`stop()` ends it; `unmount()` and `mount()` keep it), and `getDate()` is a request the worker serves: refused with `E_ASYNC_BUSY` while the caller's own async operation is outstanding, waiting behind a hold of more than one counter wrap, `setDate()`'s exact count of a wait behind a hold of 3 s, one wrap and two wraps, and at the wrap phase, and a `getDate()` made while `setDate()` writes the clock reads a whole date (the old one or the new one, never a mix or the mount default). The four tests that hold the worker are NOT RUN for the build (`NEEDS build`) in a `RT_USER_BUILD` build, which has no worker queue block to read; the two-wrap hold is NOT RUN for the clock (`NEEDS clock`) below 160 MHz; and the wrap-phase test is NOT RUN (`NEEDS timing`) when no age sample lands in the 2 ms before the wrap in five runs. Under simulated erratum E3 it judges the larger of the starter's and the worker's 64-bit readings, the settle rule and its measured shift, and the rollover straddle. One test runs erratum E3 for real: a getDate() from a cog newly started in an idle group. The idle worker (its wake rate, wake latency, lost wake-up and card deadline) is `SD_RT_idle_worker_tests.spin2`'s. Its run is long (a counter wrap is 13.42 s at 320 MHz) and its limit is 1062 s.

#### SD_RT_idle_worker_tests.spin2

The idle worker: the driver's worker cog while no call is made. With no calls it sleeps, waking about once a second (`IDLE_WAKE_MS`) for its housekeeping and at the idle flush's deadline. The suite judges, in order after the clock has settled: the wake rate (a silence of 10 s holds 8 to 13 wakes, where a worker that polled would count millions) and the first wake after a write, which is the flush deadline's, 190 to 260 ms after the write returned; the wake latency (20 rounds at random phases of the sleep, each call served within 20 ms); no lost wake-up (a call that lands after the worker's queue test and before its wait, held open by the gap hook, returns within the gap and 20 ms); a `COGATN` sent to the worker's cog, which only wakes it early (at most 2 wakes within 50 ms, the worker sleeps again and serves the next call); and a card deadline armed before the closing rollover of an idle cog group of four and tested after it, which does not expire early (the worker started alone in cogs 4-7 whose group missed a rollover; erratum E3 on real silicon, up to three tries). The fixture file of the first and the last is created, written and synced with the file calls; those statuses are setup here, the file-write suite's clauses. The clauses the suite does not assert are named in its header: the clock following a `clkfreq` change at the idle worker's next timed wake (a clock clause), a stopped cog's state ending within about a second of an idle worker (`SD_RT_cogcwd_tests.spin2`), a cog waiting inside a call having its attention flag consumed, and no call stalling for a wake period under contention from several cogs (both tier 3, the multicog batch). Its run is long (a counter wrap is 13.42 s at 320 MHz; about 160 s estimated) and its limit is 480 s.

#### SD_RT_async_tests.spin2

Non-blocking file I/O via `SD_INCLUDE_ASYNC` conditional compilation. Tests the two-phase start/getResult protocol: each cog owns one async slot, an operation is collected only by its owner, and every other call of the owner is refused until it is collected.

In a build that carries the register tier (`SD_INCLUDE_REGISTERS`, `SD_INCLUDE_ALL` or `SD_TEST_HS_ALWAYS`) the card's CID is read raw before the first write and a never-format card, a near miss of one, or an unread or CRC-failing CID is refused.

The two tests that arm an injected read failure latch the volume's I/O-failed flag, and the unmount that ends the session then clears the hard-error bit of FAT[1] in both FATs. A build with the raw tier and the register tier saves FAT[1] of both FATs before the first write (`isp_rt_filemap`) and writes it back raw after the last unmount, scoring the write-back; the raw write asks the card gate, which needs the register tier. A build that cannot do that marks those two tests NOT RUN for the build and says which tier is missing, so no build leaves the card's flags changed. The run also records the card's free sectors and the root directory's cluster chain (read raw) at the start, and ends by requiring the free sectors, plus the sectors the root grew by, to equal the start. Every wait on a helper or caller is bounded by the clock, every staging step (an operation queued, in service, answered and uncollected) is read from the driver's own queue and slot state and judged, and a helper that did not report may be waiting inside a driver call, so it is recorded as left running and never stopped; a helper's results carry a launch generation, so one that outlives its test publishes nothing into a later test.

| Group | Test | What We Verify | Why |
|-------|------|----------------|-----|
| Async Read Operations | Async read matches blocking read and the file's own bytes, writing nothing past the count; async write to a scratch file verified by blocking read and deleted | `startReadHandle` + `getResult` equals `readHandle` and the content; `startWriteHandle` data is readable afterward | The async path moves the same bytes as the blocking path |
| Async Lifecycle | `isComplete()` reads TRUE once the read is answered (a bounded poll) and FALSE once collected; `cancelAsync` completes the op, moves the position by the read's own count, lands the bytes (a cancelled write's too) and frees the cog's slot | The result, the bytes, `error()` after the cancel, a later blocking call accepted | Completion detection and release work |
| Multi-Cog Async Interleave | A helper's blocking read of a count of its own while the owner's answered result is uncollected | Helper count and bytes are its own, the owner's operation is still uncollected afterwards, and the owner then collects its own count and bytes | One cog's async operation never blocks another cog |
| Async Error Cases | A second start, and a start of the other kind, return `E_ASYNC_BUSY` and leave the first operation's count and bytes; a second cog cannot collect or cancel another cog's operation, its own `error()` says so and its own async read is accepted; same-cog `readHandle`, `closeFileHandle`, `unmount`, `tellHandle`, `fileSizeHandle`, `eofHandle` and a second start return `E_ASYNC_BUSY`, write nothing, leave `error()` at `E_ASYNC_BUSY` and the operation collectable | | Prevents double submission and cross-cog collection |
| Async Failure Paths | An invalid handle surfaces at collect, not at start, a second collect finds nothing and a cancel returns the failed operation's status; an injected read failure surfaces through `getResult()` with the same code, `error()` and close return as the blocking read; a partial count at the second sector carries its reason in `handleError()` as the blocking read does; an async write to a file reopened for append lands after the existing content; `error()` is `SUCCESS` immediately after a good read start and after a good write start, each after a refused call left a failure there | | A failed async op reports like a blocking one |
| An Owner That Stops | An async operation whose owner stops uncollected ends with it: through the idle sweep, with a helper started again on the same id not the owner, and through `stop()` called after the owner was stopped with its operation uncollected (its slot read as outstanding just before) returning `SUCCESS`, and a new mount, after which the owner's slot reads idle and a handle from before the unmount is accepted at start and refused `E_INVALID_HANDLE` at collect | | A dead owner leaves no stuck slot |
| Every Cog's Own Async Slot | A cog's request is queued at most once (its second start and a blocking call are refused at once); an async owner is refused at once while its operation is queued, served or uncollected and other cogs are not; calls refused while an async read is outstanding leave its result; several cogs each with an async read outstanding collect their own count and bytes; `stop()` does not wait for another cog's uncollected result, which stays collectable; `stop()` with the calling cog's own async read outstanding cancels it; `isComplete()` reads TRUE within 2 ms once the worker has stopped and `getResult()` returns `E_NOT_MOUNTED` | | Each cog owns exactly one async slot |

Five of these tests read the worker's queue block, so in a build without `SD_INCLUDE_STACK_CHECK` they are NOT RUN for the build (`NEEDS build`, listed with no run declared); in any other build they are fixed tests. The two failure-injection tests are NOT RUN for a build that cannot put FAT[1] back, as above. The suite has no card-dependent test.

#### SD_card_info_tests.spin2 *(diagnostic-tests/)*

Certification test for struct-based register access — verifies that `sd.cid_t` and `sd.scr_t` struct fields match raw byte access at the same offsets. Tests both unmounted (`initCardOnly`) and mounted paths. Also tests OCR, card size, SPI frequency, MBR read, and ACMD13 SD Status decode (speed class, UHS grade, video class).

---

### 4.19 Suites that have no section above

These suites were added or reshaped after chapter 4's per-suite sections were written. Each is
named here with what it proves and how it judges; §3.1 is the authority for any count, and no count
is repeated below.

**SD_RT_lifecycle_tests.spin2.** The driver's lifecycle and identity, the lowest suite in the sweep because
every other suite starts and stops the driver. Before any call both session lock variables read -1; the version
and the compiled-feature reports are pure and name exactly what the build compiled; `start()` refuses each
clause of a bad pin geometry (a data pin exactly 3 from SCK is accepted, 4 is refused), a lock pool with no free
lock or only one (the one is given back), and a chip with no free cog, each with its own code and with no
worker launched; a worker that never takes its lock fails `start()` with `E_NO_COG` and leaks no lock; a worker
waits at its publish gate and leaves by itself when `start()` never publishes it; `start()` on a running
driver returns the worker's cog without checking the pins again; `stop()` with nothing started returns
`SUCCESS`, halts the worker, gives its locks back and clears the state, and a raw session's `stop()` does not
return the CMD59(0) result; a CMD0 reaches the card at `stop()` (the first reply after the next init carries
the idle bit, which `unmount()` alone does not give); `unmount()` in RAW mode writes nothing and leaves the
worker running; and the demo's serial object holds one hardware lock for as long as any start is outstanding.

**SD_RT_session_tests.spin2.** The driver session through the paths one cog cannot reach: a `stop()` with other
cogs queued behind it or racing it, a worker stopped by `COGSTOP` or by a `COGINIT` over its cog, a caller that
stops inside its own append, and a caller on a stopped worker's id. Up to five helper cogs each run the one driver call the
suite posts in their slot and record what it returned and when; every wait the suite makes is bounded by its own
clock, so a hang under a broken driver is a failed bound, not a hung suite; a staged situation that never
arrived is a counted miss and a failed check. The test hooks hold each path at the instant a test needs, and
the lock log says what happened, in order. Every test ends with the driver mounted and every hook off. The
suite counts the free hardware locks before anything starts and compares at every end of a session, so a lock
left allocated reads short. FAT[1] of both FATs is saved before the first write and written back after the last
unmount.

**SD_RT_file_write_tests.spin2.** The file-write silo: `createFileNew()`, `openFileWrite()`, `writeHandle()`,
`syncHandle()`, `syncAllHandles()` and `closeFileHandle()` on a written file, judged only by raw reads through
the oracle (no driver read call is made): the directory entry field by field, the chain in both FATs, every
byte against the run's position pattern, nothing else changed (a CRC snapshot of the neighbouring sectors), and
FSInfo's free count and hint after `sync()`. Where the allocator goes next is read from the raw FAT before
each call. The calls under test and the raw reads of what the idle flush could still change follow each other with no
output between them, so the worker's idle flush cannot run first; a gap that long is a failed setup, never a
verdict. The groups cover creates and their refusals (names, paths, a planted volume-label entry, a directory
with no free slot growing by a zeroed cluster or refused with `E_DISK_FULL` or `E_DIR_FULL`), writes across
sector and cluster boundaries, what a write leaves unsynced, `syncHandle()` and `syncAllHandles()`,
`openFileWrite()` and its refusals (including entries planted raw with a field the driver must refuse and
chains that cycle), writes that cannot take a cluster, card failures in a flush, a sync or a close (a failed
close keeps the handle for a retry), the `MAX_FILE_SIZE` cap, and the idle flush publishing a written file by
itself.

**SD_RT_fatchain_tests.spin2.** The FAT-maintenance silo: what `deleteFile()`, the allocator and a directory's
growth do to the FAT and to FSInfo's count and hint, judged by raw reads: a FAT cell in all 32 bits in both
FATs, a chain walked raw with FAT2 equal along it, a CRC snapshot proving nothing else changed, and FSInfo
against what was planted at the mount. Each session plants FAT[1] clean and FSInfo valid, and the fixture file
is written under a hint that puts its chain on a run of four free clusters, crossing from one FAT sector into
the next when the card has such a run. `deleteFile()` refuses, before any write and with `E_BAD_CHAIN`, a chain
with a link of 0, 1, the bad-cluster mark or past the last cluster at its first, a middle or its last cell, a
cycle, and a file entry or an empty directory whose first cluster is one the volume cannot have. The cross-boundary
overwrite and the mid-sector append, which must follow the existing chain and keep the bytes before the append,
are in this suite.

**SD_RT_defrag_tests.spin2.** The defragmentation API judged against the card read raw: `fileFragments()`,
`isFileContiguous()`, `compactFile()` (its result, its failures part-way, its refusals, and its effect on the
bytes, both chains and FATs, the entry, the free count and a neighbouring file), `createFileContiguous()` (its
run, the clusters a size takes, its refusals, the reservation released at close, sync and unmount) and the
placement of sequential creates. A fragmented fixture is four clusters, written as two, a spacer of two and
two more, so it fragments at every cluster size. Not tested, and said so in the suite: `compactFile()`
returning `E_VERIFY_FAILED` (it needs a write that reports success and reads back different) and a failure of
the old chain's free alone.

**SD_RT_guard_limb_tests.spin2.** The failing limb of each safety guard in the driver's write and chain-free
paths, provoked through the guard's own real code path, each paired with a control that runs the identical
operation with the injection disarmed. A guard is not verified until its negative case is measured. The forced
sectors are the ones just below the volume's boot sector (which hold nothing) and one in the reserved area
before FAT1; each refused write is proved to have written nothing by reading the forced sector, and the sector
its FAT2 mirror write would have reached, raw before and after. The guards are the metadata-region floor of
`storeSector()` (reached through the raw write calls and, at the filesystem tier, through a chain-walked sector
computed by `freeClusterChain()`, where every caller must propagate the refusal and not turn it into
`E_IO_ERROR`), its twin in the handle write path (`do_write_h()`'s data-region floor), and `freeClusterChain()`'s
floor below `ROOT_CLUSTER` and its loop cap at the volume's cluster count.

**SD_RT_test_hooks_tests.spin2.** Each test hook the other suites use as a fixture does what its documentation
says, read back raw or judged against the suite's own counter. Its groups prove the oracle's own known answers
first; the debug geometry getters against the boot record; `setTestInvalidateCaches()` (no transfer, each cache
tier read once after the drop, an open handle's buffer untouched); `setTestFailSector()` one-shot and sticky,
read, write and both, and the two disarms; `setTestFailWriteAfter()` and `setTestFailReadAfter()` with their
call counts; `setTestMaxClusters()` and `setTestMaxDirEntries()`; `debugFreeLostCluster()` and `debugEraseBlock()`;
the CMD13-capture and forced-receive-expiry hooks; what `clearTestErrors()` leaves armed (each hook is shown to
act armed alone, then all are armed, cleared and a plain read and write must succeed); and the clock
getters and the date arithmetic. A counter is trusted only where a known answer on both sides holds it to
account: no card read with a sector cached, exactly one once the cache is dropped, and an armed one-shot
read failure at that sector firing exactly then. The tests that count against the cache policy say so in
their titles; the policy is the driver's, not a hook's contract.

**SD_RT_crc_validation_tests.spin2.** The CRC error-injection hooks and the driver's retry and failure behaviour
(the counters' own group is §4.16). It forces N read CRC mismatches (`setTestForceReadError()`), fails one named
LBA on a single- or multi-block read, forces each verdict arm of the command-CRC probe and its control frames,
forges the R1 of an ordinary or init command (CMD59, CMD17, CMD24, CMD58, CMD8), and checks the command CRC-7
routine and the general-length CRC-16 against known answers, including the constant CRC bytes CMD12 and CMD13
are sent with. What a card is known to do (whether it checks command CRC-7, whether its data CRC is real or a
dummy, whether CMD23 works in SPI mode) comes from the card table, keyed by CID; a test whose expectation is the
table's is NOT RUN on a card the table does not find. The data-CRC class is measured on every card from the raw
read of sector 0 straight after the init, and the measurement is checked against the table where the table
has the answer. Every real CMD59 the suite scores is held to the setter's contract.

**SD_RT_recovery_tests.spin2.** What a call of one group finds after a fault met by a call of another, judged
by raw reads through the oracle: a file read that failed with an exhausted CRC retry can be sought back and
read again; a close whose flush is refused keeps the file open (a delete is refused), leaves its entry and FAT
cells as they were, and the retried close lands every byte and releases the handle; a file read that failed
then an unmount and mount, after which the file reads on; and disk full, a delete and a create, where the new
file takes the cluster the delete freed, every cluster of the limit being free again at the clean-up in both FATs
and in FSInfo.

**SD_RT_fsck_tests.spin2.** The FAT32 audit and fsck engine (`isp_fsck_utility`). The suite formats a volume of
a chosen size (512 MB, on a card of at least about 578 MB), runs the read-only audit and fsck over it as it is,
and over copies whose boot sectors, FATs and directories are changed raw and put back, and verifies what each run
reports and writes. A few cases build the volume with the driver (files and directories written, renamed and
deleted) before the audit reads it, and mount a volume fsck repaired. The card is formatted again, whole, at the
end, so the planted clusters of the volume the groups ran on stay in the data area: it erases the card, and
runs only with `--include-format`.

**SD_RT_fsck_guards_tests.spin2.** The guards of the same engine, one fault planted at a time over a 512 MB volume
the suite formats (on a card of at least 1,183,744 sectors), every changed sector put back. Each case names the line
the engine must print, the verdict it must end with, the counts it must report and what a raw read of the card must
find afterwards: repair writes the card rejects (the driver's test hook for one sector, so the suite builds with the
test hooks), FAT1 against FAT2, the FSInfo and backup boot sector guards, the limits and stops of the directory walk,
long names, and the boot records the engine refuses. The card is formatted again, whole, at the end, so it erases
the card.

**SD_RT_fsck_windows_tests.spin2.** The windowed directory walk of the same engine, which a volume of more than
2,097,152 clusters takes. The suite writes, raw and over the card's start, a volume of 2,097,252 clusters of one
sector each (a boot sector and its backup, an FSInfo, both FATs of 16,385 sectors and a root holding one file whose
chain of four clusters crosses the boundary between the two bitmap windows, with an unreached chain in each window).
fsck must say it uses two windows, walk the tree in both, free the two lost chains only after every window has
been walked, leave the file's chain alone and count four repairs. It needs a card of at least 2,138,247 sectors and
erases it: the planted volume is not put back, and the card is formatted again, whole, at the end.

**SD_RT_identify_tests.spin2.** What the card-identify program (`src/UTILS/SD_card_identify`) stands on, since the
program prints with `debug()` and its decoding is private to it, so its output is not read: the register CRC-7
routine of `isp_card_ids` against the check bytes of known commands, and the register accept rule on registers the
suite builds; the vendor table; the boot-record readers behind the LAYOUT line, on sectors built by the suite; the
program's line forms through the formatter it uses (`isp_mem_strings`), with known values; the register reads the
program makes, on the card in the socket, against the driver's own reads, each register's CRC-7 verdict and the
capacity the CSD claims; and that the program's sequence of driver calls makes no single-sector write (the driver
counts those; a multi-block write is not counted) and leaves sector 0 and partition 1's start sector as they were.
It writes nothing to the card, so it may run on any card.

**SD_RT_fifo_tests.spin2.** The string FIFO `isp_string_fifo` and one conversion of `isp_mem_strings`. One cog
drives both ends, so the suite holds the sequential contract: the empty and full states, `init()`, the order and
content of what comes out, the wrap of the head and tail indices, the bounded wait of `putWithin()` on a full
FIFO, the cut at SLOT_SIZE - 1 characters for `put()` and `putFmt0()` to `putFmt3()`, and the arguments those pass
on, a `%s` string pointer among them. The documented sizes (16 slots, 15 usable, 127 characters) are held as
literals, so a changed constant fails a check. The `%x` conversion is asserted in a group of its own; what the
formatter prints for each other conversion is its own and is not asserted. The claims that need a second cog (a
`put()` that waits for a consumer, a `putWithin()` that waits and then succeeds, the head published only after
the copy) are not asserted here.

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
| `syncAllHandles()` | | | | | | | Bulk flush all write handles; judged raw by the file-write suite (`SD_RT_file_write_tests`, §4.19), which is not a column of this table |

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
| `readVBRRaw()` | | | | Volume Boot Record read; held by the mount suite's RAW-mode group (§4.1), which is not a column of this table |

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
| `readSwitchStatusRaw()` | **Y** | | CMD6 check-mode status block |
| `readSwitchResultRaw()` | **Y** | | CMD6 mode 1 switch asked of any card; card left in default speed mode at its clock |
| `getReadTimeout()` | **Y** | **Y** | Timeout from CSD |
| `getWriteTimeout()` | **Y** | **Y** | Timeout from CSD |

### 5.9 State Management

| API Method | vol | Notes |
|------------|:---:|-------|
| `setDate()` | | Timestamp on files and directories; held by the timestamp suite (§4.18) and the clock-start suite, which are not columns of this table |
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
| **syncAllHandles()** | 4 tests: no handles, single write, multiple writes, mixed read/write | `SD_RT_file_write_tests.spin2` |
| **setVolumeLabel()** | 5 tests: set, read back, max length, persist through remount, restore | `SD_RT_volume_tests.spin2` |
| **readCSDRaw()** | 6 tests: raw read, version, TRAN_SPEED, capacity, cross-check, initCardOnly path | `SD_RT_register_tests.spin2` |
| **readVBRRaw()** | 4 tests: read, boot signature, bytes-per-sector, OEM name | `SD_RT_mount_tests.spin2` (RAW-mode group, §4.1) |

### 6.2 Important Gaps — RESOLVED

| Gap | Resolution | Test File |
|-----|-----------|-----------|
| **Speed/CMD6 API** | ~14 tests: frequency get/set, CMD6 query, HS mode, data integrity, boundaries | `SD_RT_speed_tests.spin2` |
| **setDate()** | 5 tests: timestamp on file, epoch boundary, end-of-day, V3 path, directory | `SD_RT_timestamp_tests.spin2` (the stamps) and `SD_RT_clock_start_tests.spin2` (the clock) |
| **sync() (legacy)** | 2 tests: flush legacy write, no file open | `SD_RT_volume_tests.spin2` |
| **CRC diagnostic API** | CRC counters: healthy-card zeros, one match per raw read, readable after stop() | `SD_RT_crc_validation_tests.spin2` |
| **Large file multi-cluster** | 9 tests: 128KB, 256KB, seek across clusters, backward seek, delete reclaims | no suite holds this group now (§4.11) |

### 6.3 v1.4.0 Gaps — RESOLVED

| Gap | Resolution | Test File |
|-----|-----------|-----------|
| **Per-cog CWD isolation** | 5 tests: multi-cog CWD independence, cd isolation, create-in-own-CWD | `SD_RT_cogcwd_tests.spin2` |
| **Concurrent stress** | 4 tests: reader/writer integrity, multi-reader, rapid open/close | `SD_RT_stress_tests.spin2` |
| **Live timestamps** | 6 tests: setDate/getDate round-trip, clock advance, directory entry verification | `SD_RT_clock_start_tests.spin2` (the clock) and `SD_RT_timestamp_tests.spin2` (the entry stamps) |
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
| **Error recovery** | Recovery tests added (`SD_RT_recovery_tests.spin2`) covering a seek, a retried close and a remount after read and write failures | Mostly resolved — could add more forced-error scenarios |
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
./run_test.sh ../src/regression-tests/SD_RT_mount_interaction_tests.spin2 -t 240
./run_test.sh ../src/regression-tests/SD_RT_smoke_tests.spin2 -t 120
./run_test.sh ../src/regression-tests/SD_RT_hs_integrity_tests.spin2 -t 540
./run_test.sh ../src/regression-tests/SD_RT_write_read_seek_tests.spin2 -t 240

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
./run_test.sh ../src/regression-tests/SD_RT_timestamp_tests.spin2 -t 420
./run_test.sh ../src/regression-tests/SD_RT_clock_start_tests.spin2 -t 1062
./run_test.sh ../src/regression-tests/SD_RT_idle_worker_tests.spin2 -t 480
./run_test.sh ../src/regression-tests/SD_RT_async_tests.spin2 -t 120

# Defrag tests
./run_test.sh ../src/regression-tests/SD_RT_defrag_tests.spin2 -t 600

# Format test (WARNING: erases card!)
./run_test.sh ../src/regression-tests/SD_RT_format_tests.spin2 -t 210

# Diagnostic tests (in diagnostic-tests/, not part of regression suite)
./run_test.sh ../diagnostic-tests/SD_card_info_tests.spin2
./run_test.sh ../diagnostic-tests/SD_freq_sweep_tests.spin2
./run_test.sh ../diagnostic-tests/SD_spi_limit_test.spin2
```

The shipped programs (characterizer, benchmark, demo shell and the four examples) are run and judged by markers with `tools/run_shipped_programs.sh` (`--card-is-scratch` for a bench run, which identifies the card and asks `card_gate.py` before every program, each check after the first naming the card the first one named, and ends with exit 20 when the card is refused, cannot be judged or is swapped; `--list`, `--build-only`, `--judge` and `--self-test` need no card, and `--self-test` proves the gate against stubs). The demo shell is built with `-D SHELL_SELFTEST`, which feeds a fixed script to its parser and dispatcher; the serial input path is not exercised.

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
