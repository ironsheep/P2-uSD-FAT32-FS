# SD Card Driver Regression Tests

Automated regression test suite for the P2 SD Card Driver. All tests execute on real Propeller 2 hardware with a physical SD card.

> **What belongs here:** automated **pass/fail** suites that assert via `isp_rt_utilities` and run under `tools/run_regression.sh`. Not user tools (those go in [`src/UTILS/`](../UTILS/)) and not ad-hoc developer probes (those go in [`diagnostic-tests/`](../../diagnostic-tests/)). A program that only *displays* results without asserting is a diagnostic, not a regression test.

## Test Summary

### Core Test Suites (verified 2026-04-01)

| Test Suite | Description | Tests |
|------------|-------------|-------|
| **Mount Tests** | Card initialization, mounting, unmounting, pre/post-mount errors, double-mount, structural corruption (raw-patched MBR/VBR/FSInfo), a root directory moved off cluster 2, RAW-mode gate, driver identity | 45 |
| **File Operations** | Create, open, close, delete, rename, filename edge cases, cluster-0 lazy-allocation fixtures (V3 handle API) | 35 |
| **Read/Write Tests** | Data integrity, sector/cluster boundaries, constant patterns, tellHandle/EOF, multi-cluster, large files | 49 |
| **Directory Tests** | Directory listing, navigation, deep nesting, boundaries, many-file stress, stale cluster, cluster-0 chdir rejection | 33 |
| **Seek Tests** | Random access, cross-sector seeks, seek boundaries | 38 |
| **Multicog Tests** | Singleton pattern, concurrent access, the first-come, first-served arrival queue, the lock pair returned by `stop()` | 15 |
| **Multihandle Tests** | Multiple simultaneous file handles, use-after-close, pool recycling | 22 |
| **Multiblock Tests** | Multi-sector streamer DMA transfers (CMD18/CMD25) | 7 |
| **Raw Sector Tests** | Direct sector read/write, large LBA addressing | 14 |
| **Format Tests** | FAT32 structure validation, cross-OS compatibility | 57 |
| **Core Total** | | **333** |

### Additional Test Suites

| Test Suite | Description | Tests |
|------------|-------------|-------|
| **Directory Handle Tests** | V3 directory handle enumeration, pool interaction, E_NOT_A_DIR_HANDLE | 25 |
| **Volume Tests** | Volume label, label protection from file operations, VBR access, syncAll, sync, setDate, disk full, auto-flush | 38 |
| **Register Tests** | CSD, CID, SCR, SD Status and OCR register access, timeout values, capacity cross-check, RAW-mode repeat | 17 |
| **Speed Tests** | SPI frequency, CMD6, high-speed mode, speed boundaries, **TX phase-cliff rule (hp-aware write pad)** | 21 |
| **Error Handling Tests** | ERROR() across the tiers: what a read of it leaves, a success of a file, directory, volume or timestamp call clearing a stored failure, the pure accessors leaving it alone, and the handle, file and already-exists codes reaching it | 19 |
| **Error Injection Tests** | Targeted fault injection: named-LBA read/write failure, nth-write failure, one-shot vs sticky, clean disarm; failure paths turned back on the driver (primitive reporting, Tier-1 corruption, search failure, short counts); background flush reporting (slow: waits out idle windows); sync/freeSpace/stop status propagation; directory-extend true error codes | 36 |
| **CRC Validation Tests** | CRC match/mismatch/retry counters on a healthy card (before any fault is armed), CRC error injection hooks, forced read/write CRC errors, hook state management, multi-block CRC mismatch reporting, register CRC validation and retry, init-time probe CRC, command CRC-7 published vectors, CMD59 command-CRC probe (both limbs), the mount's CRC-checking default and the public enable, the card's refusal of a bad write CRC and the driver's re-send | 20 |
| **Recovery Tests** | Recovery across calls: a seek and read after an exhaustive read failure, a close whose flush failed and its retry, a remount after a real read error, and the cluster a delete frees reused under a cluster cap, each judged raw | 9 |
| **FIFO Tests** | String FIFO (isp_string_fifo) on one cog: capacity, wrap, order, the 127-character cut, `putWithin()` and the formatted puts | 21 |
| **Cog CWD Tests** | Per-cog working directory isolation, multi-cog CWD independence | 5 |
| **Stress Tests** | Concurrent reader/writer integrity, rapid open/close under contention | 4 |
| **Timestamp Tests** | setDate/getDate round-trip, parameter validation bounds, live clock advance, the calendar carries and the clamp at 2107, the 64-bit anchor clock across holds and scans longer than a counter wrap, setDate's exact lag, getDate() served by the worker (behind a long command, refused while its own async is outstanding), a reading behind a concurrent setDate, and the write date and time stamped into a file's directory entry | 8 |
| **Clock Start Tests** (`SD_RT_clock_start_tests`) | The clock alone: setDate() and getDate() and their refusals, the clock's start under simulated erratum E3 (larger reading, settle rule, straddle), date requests behind holds, and on real silicon getDate() from a cog newly started in an idle group. It reads no directory entry | - |
| **Clock Rate Tests** (`SD_RT_clock_rate_tests`) | The clock and the bus rate across a clkfreq change the suite makes and declares (`declareClockChange()`): followed at the next driver call, at the idle worker's timed wake within setDate()'s bounds, and not followed with the clock's follow hook off; the build's clock set back before it scores. It writes no sector | - |
| **Idle Worker Tests** (`SD_RT_idle_worker_tests`) | The sleeping idle worker: its wake rate and idle-flush wake, wake latency, no lost wake-up, a COGATN that only wakes it early, and a card deadline held across the closing rollover of an idle cog group of four (worker in cogs 4-7) | - |
| **Smoke Tests** (`SD_RT_smoke_tests`) | What every build of the driver must do, whatever feature flags it carries: a three-sector file written and read back through the handle API and compared with the run's nonce pattern, a remount and a read of the last sector, a delete. With the raw tier in the build it also reads the file raw through its own FAT chain, and judges the delete raw (the slot deleted, every cell of the chain free in both FATs). It names no `SD_INCLUDE_*` flag; `run_regression.sh --flags <set>` builds it with the set's flag | - |
| **High-Speed Integrity Tests** (`SD_RT_hs_integrity_tests`) | Data integrity in verified high-speed mode: raw single- and multi-block writes and reads, a file across clusters, four files at once, async I/O and three cogs at once, each proven at the default rate by raw reads; a known answer opens and closes the window (`-D HSI_MUTATE` must print "instrument BROKEN"); NOT RUN on a card the card table does not know to switch to high speed | - |
| **Write/Read/Seek Tests** (`SD_RT_write_read_seek_tests`, tier 2) | One handle with calls of more than one silo interleaved on it, judged by the handle's answers and by raw reads: a cross-boundary in-place overwrite follows the chain, writes, seeks and reads interleaved across sector and cluster boundaries, a seek to the size of a one-cluster file then an append, a refused write that leaves the handle sound, an unsynced write written at a cross-sector seek, and the free count read raw before and after; the suite writes nothing raw | - |
| **Mount Interaction Tests** (`SD_RT_mount_interaction_tests`, tier 2) | What a mount does to an open session: high speed across unmount and mount, a switch back from high speed the card does not confirm (the card is re-initialised and the mounted volume and its open file go on working), an open handle and the working directory across a remount, and a root directory away from cluster 2 | - |
| **Lifecycle Tests** (`SD_RT_lifecycle_tests`) | The driver's lifecycle and identity, the lowest suite in the sweep: the version and feature reports, `start()` refusing each bad pin geometry, an empty lock pool and a chip with no free cog, `start()` on a stopped and a running driver, `stop()` with nothing started and after a raw session, a CMD0 reaching the card at `stop()`, `unmount()` in RAW mode, and the demo serial object's lock held for as long as any start is outstanding | - |
| **File Write Tests** (`SD_RT_file_write_tests`) | The file-write silo: `createFileNew()`, `openFileWrite()`, `writeHandle()`, `syncHandle()`, `syncAllHandles()` and `closeFileHandle()`, each judged by raw reads alone through the file-map oracle (directory entry, both FAT chains, the data, nothing else changed, FSInfo) and the idle flush; no driver read call is made | - |
| **Session Tests** (`SD_RT_session_tests`) | The driver session: `stop()` with other cogs queued behind it or racing it, a worker stopped by COGSTOP or over-written by a COGINIT, a caller that stops inside its own append, a `start()` that never publishes its worker, and the return of the session's two hardware locks. Needs the test hooks | - |
| **Test Hooks Tests** (`SD_RT_test_hooks_tests`) | The driver's test hooks that other suites use as fixtures: each does what its documentation says, read back raw, counted by the driver's transfer counters, or through the file-map oracle (cache invalidation, named-sector and nth-transfer failures, cluster and directory-entry limits, lost-cluster return, erase block) | - |
| **Fsck Tests** (`SD_RT_fsck_tests`, `--include-format`) | See the paragraph below the table | - |
| **Fsck Guards Tests** (`SD_RT_fsck_guards_tests`, erases the card) | The guards of the audit and fsck utility, each over a 512 MB volume the suite formats with one fault planted at a time, raw, and put back: repair writes the card rejects (the driver's test hook for one sector), FAT1 against FAT2, the FSInfo and backup boot sector guards, the limits and stops of the directory walk, long names and the boot records it refuses. The suite formats the whole card again at its end | - |
| **Fsck Windows Tests** (`SD_RT_fsck_windows_tests`, erases the card) | The windowed directory walk fsck takes over a volume of more than 2,097,152 clusters: a volume of one-sector clusters written raw over the card's start, a file whose chain crosses the boundary between the two bitmap windows, and a lost chain in each window freed only after every window has been walked. The suite formats the whole card again at its end | - |
| **Identify Tests** (`SD_RT_identify_tests`, read-only) | What the card-identify program stands on: the register CRC-7 routine against known check bytes and the register accept rule on registers built by the suite, the vendor table, the boot-record readers on sectors built by the suite, the program's line forms through its formatter, the register reads on the card in the socket against the driver's own reads and the capacity the CSD claims, and that its sequence of driver calls makes no single-sector write and leaves sector 0 and partition 1's start sector as they were. It writes nothing to the card and may run on any card | - |
| **Coherence Tests** (`SD_RT_coherence_tests`, tier 2) | A directory sector changed behind a listing or a lookup, by a create, a delete or a raw rewrite (one block, or two with the entry's sector first or second), and the file layer's next call sees it; judged by name against the raw sector, never by a count | - |
| **Async I/O Tests** | Non-blocking read/write, isComplete polling, cancelAsync, multi-cog interleave, per-cog ownership, same-cog busy guard, failure paths (injected read failure, partial count, collect-time errors) | 13 |
| **Defrag Tests** | The defrag group's silo, judged raw: fileFragments and isFileContiguous (empty, damaged, directory and three-fragment entries), createFileContiguous (sizes, rounding, the over-maximum refusal, first-fit placement), compactFile (a mid-cluster tail, a bystander chain, a fragmented open file, the read-only refusal, and five injected failures), next-fit allocation past a hole | 14 |
| **FAT Chain Tests** | Cross-boundary overwrite follows the FAT chain; mid-sector append preserves leading bytes | 2 |
| **Write Integrity Tests** | Content written is content stored: byte-level verification against an independently generated pattern across sector boundaries (511/512/513, 1023/1024/1025), cluster boundaries derived from `clusterBytes()` at run time, three files written interleaved, and a raw multi-block round-trip that bypasses the file layer. Classifies a mismatch as SHIFTED-LATE / SHIFTED-EARLY / OTHER so a write-phase fault is named on sight | 13 |
| **v1.8.0 Contract Tests** | API contract surface introduced in v1.8.0 | 17 |
| **Guard Limb Tests** | The FAILING limb of three safety guards added in 410e20e, each provoked through its real path with a paired disarmed control: storeSector()'s metadata-region floor (raw tier and filesystem tier), do_write_h()'s ROOT_CLUSTER floor, freeClusterChain()'s below-ROOT_CLUSTER link and its loop cap | 31 |
| | **Additional Total** | **301** |
| | **Grand Total (30 suites)** | **635** |

> ⚠ **635 IS STALE AND KNOWINGLY SO.** (It read 590 until the counts pass that raised it; the
> warning survived the number it was written about, which is why it now names the current one.)
> It predates the `TX Phase-Cliff Rule` group added to the speed suite (4) and every suite
> whose row reads `-`. It is left as a **parseable number**
> rather than replaced with a guess, so `tools/check_doc_counts.sh` keeps reporting the drift
> until a full regression run supplies the real figure — the totals cannot be derived from source
> (see the two corrections above), and substituting one unverified number for another would defeat
> the check that found this. **Update it, and the four copies the checker lists, from the next
> run's `ShowTestEndCounts()`.**

**Fsck Tests** (`SD_RT_fsck_tests`, layer L4, runs only with `--include-format` because it erases the card): the read-only audit and fsck engine run over a 512 MB volume the suite formats for itself, and over copies of it whose boot sectors, FATs and directories are changed raw and put back: corrupt geometry, a root directory away from cluster 2, volumes the FAT specification allows or refuses, planted directory trees and chains, injected read faults. The suite formats the whole card again at its end. Its row in the table above has no count yet: it moves in at closeout with every other count. A row whose count cell reads `-` is a suite whose count has not been taken yet; it moves at closeout too.

**How a test is counted.** One test is one *executed* `utils.startTest()` call — the same
unit the framework prints as `* Test #N`. Every suite, including `SD_RT_multiblock_tests`
and `SD_RT_raw_sector_tests` (converted to the framework in v1.7.0), scores through
`utils.ShowTestEndCounts()`. Sub-tests within a test (`evaluateSubValue()` and friends)
are not counted separately. The numbers above are reproducible from source:

```bash
cd src/regression-tests && grep -c "utils.startTest(" SD_RT_<suite>_tests.spin2
```

Two corrections apply, and together they mean **the grep is a hint, not the number**:

1. **A `startTest()` inside a helper executes once per call** — the mount suite's `corruptCase()`
   helper runs 4 times, so a grep count of 40 executes as 43.
2. ⛔ **A `startTest()` inside a loop executes once per iteration.** A `startTest()` written once
   inside `repeat idx from 0 to 6` opens seven tests, so a grep of the source undercounts by six.

**So the authoritative total is the figure a full regression run reports**, not a static count.
*Recorded 2026-08-26, after the grep disagreed with the per-suite table above and the table turned
out to be right.*

> ⚠ **THE TOTALS BELOW ARE STALE AND ARE DELIBERATELY NOT GUESSED.** The suite count is now **30**
> (`SD_RT_guard_limb_tests` and the suites after it were added after the 28 the rows
> below were written for). The **grand totals need
> the next regression run**, because suites that open tests in helpers or loops cannot be resolved from source.
> Substituting one unverified number for another would defeat the point of the check that caught
> this.
>
> ⛔ **AND "PER-SUITE ROWS THAT ARE STATICALLY DETERMINABLE HAVE BEEN CORRECTED" WAS TRUE WHEN
> WRITTEN AND IS NOT TRUE NOW.** Some rows disagree with
> `tools/derive_test_counts.py`. ⛔ **They are deliberately NOT corrected in place, for the same
> reason the totals are not: a static derivation is a hint, not the number.** Take every figure
> from the next run's `ShowTestEndCounts()`.
>
> ⚠ **The per-suite reconciliation checklist is NOT duplicated here.** A second copy in a shipped
> document is a second thing to go stale — which is the defect the README variants already
> carry. `tools/reconcile_test_counts.py` produces the corrected rows from a green sweep
> transcript. One row is worth
> repeating only because it is the one most likely to be "fixed" wrongly: **`Write Integrity Tests`
> reads 13 against a derived 4 and is CORRECT** (see correction 2 above). A row sitting *above* a
> loop-bounded derivation is the expected shape, not a drift. ⛔ Do not correct 13 down to 4.

⚠ **That last sentence used to say `tools/check_doc_counts.sh` "compares documents to each other
and cannot see drift between a document and the suites on disk". That is no longer true** — the
script now runs `tools/derive_test_counts.py`, which walks each suite's call graph, and reports
`rows vs source` against it. The table above is the output of that comparison. What remains true is
that its derivation is a hint rather than the number, for the two reasons given above.

## Prerequisites

- **pnut-ts** and **pnut-term-ts** - See detailed installation instructions for **[macOS](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-macOS.md#installing-pnut-term-ts-on-macos)**, **[Windows](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-win.md#installing-pnut-term-ts-on-windows)**, and **[Linux/RPi](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-RPi.md#installing-pnut-term-ts-on-rpilinux)**
- Parallax Propeller 2 (P2 Edge or P2 board with microSD add-on) connected via USB
- FAT32-formatted SD card (see [Test Card Requirements](#test-card-requirements))

## Compiling and Running Tests

All tests are run from the `tools/` directory using the test runner script:

```bash
cd tools/
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2
```

The test runner compiles with `pnut-ts`, downloads to P2 hardware, captures debug output in headless mode, and saves logs to `tools/logs/`.

A binary built ahead of time can be run without compiling: `./run_test.sh --download-only <seal>/<NNNN>/<program>.bin --expect-md5 <md5>`
downloads a binary that `tools/seal_build.sh` (or a runner's `--seal`) built into a seal, whose `manifest.tsv` records
each binary's md5, clock, `-D` symbols and source. The md5 is required, and a binary that is not its manifest row's is
refused before the download. `tools/lib_seal.sh` describes the seal.

### Running the Full Suite (the normal path)

Use the regression runner. It runs **every** suite in dependency order in a
single, unattended, end-to-end pass — card identify, baseline format, all suites
(each built at its launch, or with `--manifest <file>` downloaded from a seal),
an audit after each, the closing audit, summary table:

```bash
cd tools/
./run_regression.sh --include-format --log ../DOCs/sweep.txt
```

What it does for you:

- **Card gate** — before anything is written (a sweep, or `--reformat-only`), runs the read-only
  `SD_card_identify` once, takes the card's raw CID from its `REG-CID` line and judges it with
  `tools/card_gate.py`, which applies `neverFormat()`'s rule from the table in `isp_rt_cards.spin2`.
  A never-format card (`$0000_0E2F`), a near miss of one, a CID that was not read or is all zero, or one
  whose byte 15 fails its CRC-7 (unless a `MAY_FORMAT` row holds all 16 of its bytes) refuses the whole
  run (exit 1, nothing written). The in-suite check needs `SD_INCLUDE_REGISTERS`, which the
  single-flag builds (`--flags core`) must not add; this gate holds in every build. There is no bypass.
- **Preflight** — identifies the card (capacity, geometry, SN, warnings), so the
  transcript records which card produced the results. With `--no-reformat` it also
  runs a read-only FAT32 audit of the card's incoming state; otherwise the baseline
  format rewrites what that audit would read.
- **Card as scratch** — the default sweep formats once at the start, always, because a
  card that has been off the bench cannot be assumed clean. It formats again around the
  destructive suites (`fatchain`, `format`, `fsck`) and before the next suite after any
  suite that did not pass, printed as "after a red suite". It does not reformat between
  passing suites: the suites are certified at the desk when they are built. `--clean-each`
  reformats before every suite, for a run that certifies the suites themselves.
  Authorizing a regression run authorizes formatting the card.
- **Runs to the end** — a failing suite is recorded and the sweep *continues*, so
  one pass gives you every suite's result. Use `--stop-on-failure` for forensic
  runs where the on-card damage is the evidence you want to inspect.
- **Rides out serial transients** — a failed download is retried once and, if it
  fails again, reported as `INFRA` (suite never executed), kept distinct from a
  real test failure.
- **Closing audit** — the default sweep audits once, at the end, and that audit proves
  the sweep leaves the card healthy. There is no audit between suites; `--audit-each`
  adds a read-only audit after every suite, for a run that certifies the suites
  themselves. When the audit after the last suite is the last thing that touched the
  card, that audit is the closing one; when the card was reformatted after the last
  suite, it ends as the formatter's fresh volume and the verdict says so.

Exit code 0 means every suite ran, every suite passed, and the card ended clean.
`./run_regression.sh --help` lists all options.

### Build arms

The default sweep builds each suite the way the suite asks: its own feature flags and
`SD_INCLUDE_STACK_CHECK`, which puts a check in front of every worker command. No user build carries
that check. A build arm builds the suites another way, so the build a user ships is run too. An arm is a
subset: it certifies only its own configuration, builds the suites that honor it, prints the ones it left
out and why, and names itself in the verdict. Under `--compile-only` it skips the shipped-consumer compile phase.

| Option | What it builds |
|--------|----------------|
| `--user-build` | Every suite with `-D RT_USER_BUILD`, which takes `SD_INCLUDE_STACK_CHECK` out of the suite's flag block and the worker state out of the observer's call. A test that reads the worker's queue block, which exists only with the check, is opened and marked NOT RUN under this symbol |
| `--flags <set>` | `SD_RT_smoke_tests` with the named flag alone (`speed` carries `REGISTERS` too, which the driver requires), plus the set's feature suites with the set's expanded flag list and `-D RT_FLAGS_FROM_BUILD`, which makes a feature suite drop its own flag block. A feature suite whose flag block does not honor that symbol is listed as owed, and a set with an owed suite exits non-zero. A flag build is a user build and does not combine with the other knobs, `--layer` or `--only`. Sets: `core`, `async`, `defrag`, `raw`, `registers`, `speed`, `health`, `debug`, `instrument`, `test_hooks`, `all`, `demo` |
| `--max-open-files 1\|8` | The handle pool at 1 or 8 slots instead of 6, with `-D RT_MAX_OPEN_FILES_1` or `_8`. A suite honors it with an `#ifdef RT_MAX_OPEN_FILES_` line choosing its driver declaration's override; `isp_rt_filemap` follows the same symbols, so one driver image is linked |
| `--debug-channels <list>` | The L0 suites (unless `--layer` or `--only` chose others) with `-D SD_DBG_<NAME>` for each channel in the list: `init`, `mount`, `file`, `dir`, `sector`, `status`, `ident`, `hspeed`, `api`, `recover`. At most two: with three lit the debug() strings overrun the 16 KB table and the build fails |
| `--clock <MHz>` | Every suite at one system clock: 200, 201, 250, 251, 300, 301, 320 or 340 (anything else exits 64), with `-D SD_TEST_CLK_<MHz>`; 320 passes nothing. It combines with every other knob. The format, identify, audit and fsck vehicles keep their own clocks |
| `--hs-always` | Every mount negotiates high speed: `-D SD_TEST_HS_ALWAYS` alone; the driver takes it to imply `SD_INCLUDE_SPEED` and `SD_INCLUDE_REGISTERS`. The driver starts every mount in `HS_ALWAYS` and resets it to `HS_ALWAYS` at unmount. It does not combine with `--flags` |

`--user-build`, `--max-open-files` and `--debug-channels` combine, and each narrows the roster.

### The write watch (a diagnostic build)

`-D RT_WATCH` builds a suite with `isp_rt_watch.spin2`, a hub write watch, and `-D RT_WATCH_PROBE` adds one write to its canary long so the log shows a write is seen. The suite arms the watch through `armWatch()`, and the observer prints each change as a pair of `WATCH #<n>` lines (when, address, old and new value, then the driver's queue block, lock 15, the running cogs and the pass number), `WATCH armed` and `WATCH span` lines at arm time, one `WATCH table full` line when the record table fills, and `WATCH summary` at the end. A log that shows `WATCH NOT RUNNING: results void` says nothing about stray writes, and the host (`tools/lib_verdict.sh`) reads that one line as a failure marker, so a run whose armed watch was not running does not pass. A suite built with `RT_WATCH` that never calls `armWatch()` started no watch: the observer prints `WATCH not armed: ...` instead and reads nothing, so that build is not failed by the watch. The watch runs on cog 6, which the cog map leaves free, and it adds about 80 KB of DAT that moves later hub addresses, so a watched binary is a different binary. It is diagnostic only: its records are read by eye and never score a test (only the void line above fails a run, and an `armWatch()` that is refused is a scored failing test), and `run_regression.sh` never builds it. `tools/check_compiles.sh` compiles the mount suite with both symbols so the watch does not stop compiling unseen. It cannot be combined with `RT_MEM_WATCH`.

### The shipped programs

`tools/run_shipped_programs.sh` runs each shipped program once on the bench and judges its transcript by
markers: it must reach `END_SESSION`, the generic failure scan must find nothing, every required marker
must appear as often as it must, and no forbidden text may appear. The programs are the card
characterizer, the benchmark, the demo shell and the four examples. The demo shell is built with
`-D SHELL_SELFTEST`, an arm compiled out of the shipped build, which feeds a fixed script to the shell's
own parser and dispatcher; the serial input path is not exercised. A bench run writes the card (every
program but the characterizer, which only reads registers) and needs `--card-is-scratch`. It is gated: before the first
program, and again before each one after it, the card in the socket is identified (`SD_card_identify`) and
`tools/card_gate.py --step1` must permit it, and every check after the first must also name the card the first one
named (`--same-as`). A refusal, an identify that failed or left no log, a missing `python3` or a swapped card ends the
run with **exit 20** and no further program is downloaded. `--list`, `--build-only`, `--judge <program> <log>` and
`--self-test` need no card; `--self-test` breaks every passing fixture on purpose and requires each break to fail,
and runs the gate against stub programs to prove each refusal ends in exit 20 and a permitted card passes.

### Running Individual Suites

For iterating on one suite. `run_test.sh` never reformats the card — the runner
above is the only thing that does.

```bash
cd tools/

# Core functionality tests
./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_file_ops_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_read_write_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_directory_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_seek_tests.spin2

# Multi-cog and multi-handle tests
./run_test.sh ../src/regression-tests/SD_RT_multicog_tests.spin2 -t 120
./run_test.sh ../src/regression-tests/SD_RT_multihandle_tests.spin2

# Low-level transfer tests
./run_test.sh ../src/regression-tests/SD_RT_multiblock_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_raw_sector_tests.spin2

# Cache coherence and mount interaction tests
./run_test.sh ../src/regression-tests/SD_RT_coherence_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_mount_interaction_tests.spin2 -t 240

# Smoke and high-speed integrity tests
./run_test.sh ../src/regression-tests/SD_RT_smoke_tests.spin2 -t 120
./run_test.sh ../src/regression-tests/SD_RT_hs_integrity_tests.spin2 -t 540

# Write, read and seek tests (tier 2)
./run_test.sh ../src/regression-tests/SD_RT_write_read_seek_tests.spin2 -t 240

# CRC error injection and recovery tests
./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_recovery_tests.spin2

# Error handling tests
./run_test.sh ../src/regression-tests/SD_RT_error_handling_tests.spin2

# Multi-cog isolation and stress tests
./run_test.sh ../src/regression-tests/SD_RT_cogcwd_tests.spin2
./run_test.sh ../src/regression-tests/SD_RT_stress_tests.spin2

# Timestamp, clock start, idle worker and async I/O tests
./run_test.sh ../src/regression-tests/SD_RT_timestamp_tests.spin2 -t 420
./run_test.sh ../src/regression-tests/SD_RT_clock_start_tests.spin2 -t 1062
./run_test.sh ../src/regression-tests/SD_RT_clock_rate_tests.spin2 -t 110
./run_test.sh ../src/regression-tests/SD_RT_idle_worker_tests.spin2 -t 480
./run_test.sh ../src/regression-tests/SD_RT_async_tests.spin2 -t 120

# Defrag tests
./run_test.sh ../src/regression-tests/SD_RT_defrag_tests.spin2 -t 600

# Format and fsck tests (WARNING: erase the card!)
./run_test.sh ../src/regression-tests/SD_RT_format_tests.spin2 -t 420
./run_test.sh ../src/regression-tests/SD_RT_fsck_tests.spin2 -t 900
```

**Note:** Format and fsck tests will **erase all data** on the card. The `-t` flag sets timeout in seconds (default 60).

---

## Test Card Requirements

Tests are designed to run on any FAT32-formatted SD card. Some tests (format, raw sector) may **erase data**.

### Recommended Test Card

- 32GB SDHC card (FAT32 formatted)
- Dedicated test card (no critical data)
- See `TestCard/TEST-CARD-SPECIFICATION.md` for detailed requirements

### Test Card Setup

The `TestCard/TESTROOT/` directory contains files that must be copied to the root of your test SD card before running the full test suite. These include test data files for read/write verification, seek testing, and directory navigation.

### Test Card Validation

Compile and run the validation test to verify your card meets requirements:

```bash
cd TestCard/
pnut-ts -d -I ../../src -I .. SD_RT_testcard_validation.spin2
pnut-term-ts -r SD_RT_testcard_validation.bin
```

---

## Interpreting Results

### Successful Test Output

```
==============================================
  SD Card Driver - Mount Tests
==============================================

=== Test Group: Card Initialization ===

* Test #1: Initialize card
   mount() returns true: result = 4_294_967_295
    -> pass [assert]

...

============================================================
* 17 Tests - Pass: 17, Fail: 0
============================================================

* Mount/Unmount Tests Complete
END_SESSION
```

### Failed Test Output

```
* Test #5: Verify file content
   byte at 0: result = 65 (expected 0)
    -> FAIL [assert]
```

The mark after the arrow says which kind of score it is: `[assert]` for a single `evaluate*()` call and
`[bare]` for a suite's own `recordPass()` or `recordFail()`. A sub-check record's score, and a score the
framework makes itself, carries no mark. The host counts the same marked scores against the suite's
`declareScores()`.

### Count Check Output

The count check at the end compares test **identities**, not only totals: a test that scored
twice and another that scored nothing would balance to the right total. Every test number that
scored nothing is listed, and every score beyond one per test is counted, and each one is added
to the failures:

```
*  BAD TEST COUNTS: 81 <> 81 (1 test(s) scored nothing, 1 surplus score(s), first in test #79)
*  SCORED NOTHING: test #80
```

A broken buffer guard (`checkGuard()`) fails the test it happens in exactly once: it adds no score
of its own, so it is not counted a second time by the count check.

### NOT RUN Output

A test that cannot run because **the card** (or the build, the volume or the run) lacks a capability calls
`utils.recordNotRunFor(<NEEDS>, @"<reason>")`, or `utils.skipTestFor(@"<title>", <NEEDS>, @"<reason>")` to open
and mark it in one call. The test scores neither a pass nor a failure; it keeps its number, so the totals
line's test count is Pass + Fail + NOT RUN, and the count check leaves it out of the comparison. Every NOT RUN
test is listed before the totals, and a NOT RUN that names a capability prints a `NOT RUN NEEDS:` line:

```
* CARD: name=Example card
* CARD: has=cmd-crc
* CARD: lacks=cmd23
...
* Test #12: The card takes CMD23 in SPI mode
   -> NOT RUN: the card table says this card does not take CMD23
   NOT RUN NEEDS: test #12 cmd23
...
* NOT RUN: 2 (test #12 15)
* 40 Tests - Pass: 37, Fail: 1
```

**The NEEDS tokens.** Each card-dependent entry of `declareSuite()`'s list is the test number plus one `NEEDS_*`
value (`12 + utils.NEEDS_CMD23`), and the NOT RUN of that test must carry the same value. A test that carries one
of two values from call to call names both, the second shifted by `NEEDS_ALT_SHIFT`:
`10 + utils.NEEDS_CMD_CRC + (utils.NEEDS_DATA_CRC << utils.NEEDS_ALT_SHIFT)`, printed `needs=cmd-crc,data-crc`, and
its NOT RUN may carry either. A declared suite names a value in every entry: `declareSuite()` refuses a bare test
number (`NEEDS_UNNAMED`), and the framework and the host both fail a NOT RUN that names nothing. `recordNotRun()`
names nothing, so it is for a suite that declares nothing.

**The premise.** The card's own tokens (`card-known` through `high-speed`) are judged against the card line. The
others are facts of the build or the run, so the NOT RUN says first, in the same test, what decided it:

```
* Test #19: debugGetWriteRefusedCount() counts a refused write
* PREMISE: test #19 build=SD_INCLUDE_DEBUG
   -> NOT RUN: the build has no SD_INCLUDE_DEBUG, the tier of debugGetWriteRefusedCount()
   NOT RUN NEEDS: test #19 build
* Test #28: the sectors past the cluster belong to the next cluster
* PREMISE: test #28 volume:sectors_per_cluster=1
   -> NOT RUN: one sector per cluster: the two sectors past the cluster are not both in the next cluster
   NOT RUN NEEDS: test #28 volume
```

`utils.recordNotRunForBuild(@"<symbol>", @"<reason>")` (or `skipTestForBuild()`) marks a `build` NOT RUN and names
the `-D` symbol the test needs; `run_test.sh` records the build's whole `-D` set on its `BUILD` line, and the host
fails the NOT RUN when that set holds the symbol, or when no set is recorded. For `volume`, `card-state`, `clock` and
`timing`, `utils.notePremiseFor(utils.NEEDS_<code>, @"<name>", value)` prints the observation and its value, as
`* PREMISE: test #<n> <token>:<name>=<value>`, before `recordNotRunFor()` (or `skipTestForPremise()` does both). The
name is one word.

**One premise line covers one code.** The line's token is the one the `NOT RUN NEEDS:` line prints for the `needs`
it was given, and it covers a NOT RUN for that code only: a line for `clock` stands before no NOT RUN for `timing`.
A NOT RUN of `volume`, `card-state`, `clock` or `timing` with no line for its own code before it, in its test, fails
on the board (the framework) and on the host (`run_test.sh` reads the token). A test whose NOT RUN may carry either
of two codes prints a line for each. `notePremiseFor()` refuses `NEEDS_BUILD` (its premise is the symbol line
above), `NEEDS_UNNAMED` and any value that is not one code: it prints the line with the token `unnamed`, so it
covers nothing, then `PREMISE REFUSED`, and fails the test once.

**What the host could not judge.** A NOT RUN of a card token the card line does not state, and every NOT RUN
resting on a premise the host cannot check, is accepted unjudged: `run_test.sh` prints `<n> NOT RUN accepted
unjudged (test #...)`, the sweep's row carries it, and the sweep's verdict lists it per suite under `NOT RUN
ACCEPTED UNJUDGED`. A row added to the card table moves a card token's NOT RUN into the judged ones.

| Token | `NEEDS_*` | What the test waits on |
|-------|-----------|------------------------|
| `card-known` | `NEEDS_CARD_KNOWN` | the card table knows the card at all |
| `cmd-crc` | `NEEDS_CMD_CRC` | the card checks the command CRC-7 |
| `data-crc` | `NEEDS_DATA_CRC` | the card sends a real data CRC-16 |
| `cmd23` | `NEEDS_CMD23` | the card takes CMD23 in SPI mode |
| `high-speed` | `NEEDS_HIGH_SPEED` | the card switches to high speed |
| `build` | `NEEDS_BUILD` | the build includes the feature the test needs |
| `volume` | `NEEDS_VOLUME` | the volume's layout holds what the test needs |
| `card-state` | `NEEDS_CARD_STATE` | the card did in this run what the test needs |
| `clock` | `NEEDS_CLOCK` | the system clock is one the test can run at |
| `timing` | `NEEDS_TIMING` | a moment the test needs occurred in the run |
| `held-cog` | `NEEDS_HELD_COG` | every cog the test needs is free: the build holds none for the framework (the write watch under `RT_WATCH`, the cog-0 witness under `RT_MEM_WATCH`, both on cog 6) |

`utils.recordNotRunForHeldCog(<cog>, @"<reason>")` (or `skipTestForHeldCog()`) marks a `held-cog` NOT RUN. The
framework, not the suite, says whether its build holds that cog and under which `-D` symbol, and prints
`* PREMISE: test #<n> held-cog=<symbol> cog=<n>`; a cog the build does not hold, or holds and is not running at the
call, is refused and fails the test. The
host fails the NOT RUN when the build's recorded `-D` set does not hold the symbol, or when no set is recorded.

**The `* CARD:` line.** A suite that declares the card table calls `utils.noteCard(pName, hasMask, lacksMask)`
once, after it reads the card, with `needsBit()` of each card code (`card-known` through `high-speed`) built
from `isYes()` and `isNo()`. It prints `* CARD: name=<name>`, then one `* CARD: has=<token>` or
`* CARD: lacks=<token>` per code it states; a code in neither mask is unknown. The run is judged against it: a
NOT RUN for a capability the card line says the card has fails, and so does a NOT RUN carrying a token other
than the ones its entry names. A call whose masks contradict an earlier call (a code stated as had, then as
lacked) is refused. The other tokens (`build` through `held-cog`) are not the card's: they are held to their
premise (above), not to the card line.

**A card-dependent test that runs.** Listing a test takes it out of the fixed totals, so each listed test that may
run declares its run from `go()`, after `declareSuite()`: `utils.declareListedChecks(test, minChecks, maxChecks,
asserts, bare)`, printed `* EXPECT: card-dependent test #<n> runs checks=<min>..<max> asserts=<n> bare=<n>`. A listed
test that runs with no such declaration fails, and so does one whose sub-checks fall outside min..max or whose
assertions or bare scores differ. A range is for a count the card table or the card's own geometry decides, never
one the driver's answer decides.

`run_test.sh` prints `2 not run (test #12, 15)`, the sweep's row carries it, and the sweep's verdict
lists every NOT RUN test by suite and says how many in its result line. NOT RUN never fails a run and
never lets one pass silently. A setup step that failed is not NOT RUN: it is a failure, through
`requireSetup()`. A test that already scored or ran sub-checks cannot be marked NOT RUN, and a test
marked NOT RUN that scores afterwards is a surplus score; each of those fails.

### Hang Output

A suite that hangs is classified by one line, `HANG SIGNATURE: <letter> <name> ...`:

| Signature | Meaning | Who names it |
|-----------|---------|--------------|
| `A channel-dead` | The observer's own tick lines stopped as well: cog 0 fell silent too, so the debug channel (or every printing cog) died | `run_test.sh`, from the log, at the harness timeout |
| `B suite-silent` | The run reached the harness timeout while the observer's ticks kept running | `run_test.sh`, at the harness timeout. The observer only notes a 60 s stall with one `* SUITE STALL:` line (and `* SUITE RESUMED` if the suite moves again), because a long legitimate driver call (a format, a full FAT scan) looks the same from cog 0 |
| `C worker-wiped` | The driver's worker was seen running and its state later read "never ran": the hub holding it was overwritten | The observer, which then ends the run with its totals; `run_test.sh` from the ticks or an all-zero `STACK GUARD VIOLATION` end mark |
| `D observer-frozen` | Cog 0's poll count stopped while it was still running (a memory-watch build only) | The suite cog, in a build with the cog-0 witness |
| `E suite-cog-dead` | The suite cog stopped without setting its done flag | The observer prints `* SUITE COG: STOPPED after <ms>ms`; `run_test.sh` reads it from the cleaned log, also on a complete run |
| `S silence-stop` | The log grew by no byte for the whole silence budget, so the run was stopped | `run_test.sh`, which records the stop in the log; it carries the observer's tick state |

```
Cog0  * SUITE STALL: B? suite-still last_test=23 t=72 silent=60 seen=1 worker=137,256,-1,-1 worker_cog=running
[SYSTEM] run_test.sh HANG SIGNATURE: B suite-silent last_tick=t115s@01:15:49.824 ticks_silent=3s suite_silent=103s ...
[SYSTEM] run_test.sh HANG SIGNATURE: A channel-dead last_tick=t15s@01:00:20.378 ticks_silent=103s suite_silent=102s raw_bytes=0 last_test="#27 Minimum-length filename (1 char)" worker="137 of 256 end=intact guard=intact"
```

The observer's `worker=` field is `workerStackState()`'s four words raw: depth (`-1` never ran),
size in longs, end-mark flag and guard flag (`-1` intact, `0` broken or not read).
`run_regression.sh` carries the letter and the test into the suite's reason and lists every
full line in a `HANG SIGNATURES` block at the end of the sweep.

---

## Test Utilities Framework

All test files use the shared `isp_rt_utilities.spin2` framework.

`isp_bus_monitor.spin2` is the SD-bus capture cog, which runs on fixed cog 7. Every suite declares it, and every suite but one leaves it idle, so the object is compiled into every suite and starts no cog there. `SD_RT_clock_rate_tests` arms it in one test to measure SCK's half-period on the wire (not in a build with `SD_PINS_EXTERNAL`, whose pins it cannot see), and a bench build that arms it is the other path that starts the cog.

### The system clock of a test build

A build picks its clock with at most one `-D SD_TEST_CLK_<MHz>` symbol (200, 201, 250, 251, 300, 301 or
340); no symbol is 320 MHz, the formal ceiling. A symbol is used because pnut-ts takes `-D <symbol>` and
refuses `-D <symbol>=<value>`. `run_regression.sh --clock <MHz>` passes it.

**Every program sets `_CLKFREQ` in its own `CON`, from the same symbols.** The compiler does not take
`_CLKFREQ` from an object constant: `_CLKFREQ = utils.RT_CLKFREQ` compiles and leaves the clock at its
default. The chain is the first thing in a suite's `CON` (see the template). `isp_rt_utilities` holds the
hand values for the same symbols, entered from the driver's formulas and never computed from the driver:

| Constant | Meaning |
|----------|---------|
| `RT_CLKFREQ` | The system clock, in Hz |
| `RT_DEFAULT_HP` | The SPI half-period at the default rate: `ceil(RT_CLKFREQ / 50 MHz)`, at least 4 |
| `RT_DEFAULT_HZ` | `getSPIFrequency()` at the default rate for a card whose TRAN_SPEED is 25 MHz: `RT_CLKFREQ / (2 * RT_DEFAULT_HP)`, rounded up to a whole Hz |
| `RT_HS_HZ` | `getSPIFrequency()` in verified high-speed mode, where the half-period is 4 at every clock: `RT_CLKFREQ / 8`, rounded up |

`prepWatchedStack()` runs a check at the start of every run. It prints
`* CLOCK: clkfreq=<Hz> RT_CLKFREQ=<Hz> default_hp=<n> default_hz=<Hz> hs_hz=<Hz>`, so the transcript names
its own clock, and when the two clocks differ it prints `*  CLOCK MISMATCH` and fails a test of its own
before any test of the suite opens. A program whose own chain has drifted from the framework's fails
there. A program whose default is not 320 MHz sets its own with an in-file `#define` before its chain: the
benchmark gives itself `SD_TEST_CLK_300` when the build line names no clock, because 300 MHz runs the SPI
clock at exactly 25 MHz.

**A suite changes the clock only by declaring it.** The observer reads `clkfreq` on every poll and prints
`* CLOCK CHANGE: t=<s> clkfreq=<Hz>` for each new value. A suite that sets one other clock on purpose and back
calls `utils.declareClockChange(<Hz>)` from `go()`, after `declareSuite()` and before `observeSuiteCog()`, which
prints `* CLOCK CHANGE DECLARED: other_hz=<Hz> build_hz=<Hz>`. At the totals the run fails once, on a `*  CLOCK
MISMATCH during the run` line, for a reading at a clock that is neither the build's nor the declared one, and once
for a declared clock the observer never read. The start and the end are held to the build's clock either way. The
host holds the transcript to the same rule: a tick or CLOCK CHANGE line after the declaration may read the declared
clock, and every other reading is held to the build's. The observer's own time, and the cog-0 witness's, are kept
across a change, since `getms()` jumps when `clkfreq` changes; the observer prints nothing for `CLKSET_QUIET_MS`
(20 ms) after it first reads a new `clkfreq`, which is past CLKSET's switch. **The rule samples.** The observer reads
the hub `clkfreq` once per poll (`POLL_MS`, 50 ms), so a change and its return inside one poll, or a clock set by a
raw `HUBSET` that leaves the hub `clkfreq` alone, is not seen. `SD_RT_clock_rate_tests` is the suite that declares one.

### Proving the framework itself

A suite's verdict means something only if the framework that scores it and the scripts that read its log are
right. Both are proven before any suite counts:

- **The runners.** `tools/check_runner_verdicts.sh` runs the pass/fail logic of `run_test.sh` and
  `run_regression.sh` (one library, `tools/lib_verdict.sh`) over logs cut from real runs, one per outcome. On every
  run it also shows that each check can fail. It needs no board. The host does not trust the framework's totals:
  under a totals line that reads `Fail: 0` it requires Pass plus NOT RUN to equal the tests, as many NOT RUN lines
  as the `* NOT RUN:` line counts, as many test headers as tests, and a score or NOT RUN line under every header.
- **The framework.** Each promise the framework makes is a small probe in `apparatus/`. A probe does one thing on
  purpose and has an `.expect` file stating exactly what its log must show. The things a probe does are: scoring,
  a short sub-check count, a failed setup, a broken buffer guard, a test that scores nothing or twice, a test
  marked NOT RUN (and the misuses of that mark), a stalled suite, a wiped worker (also one wiped inside the last
  tick window), a timeout, mapping a file offset to its sector, the declared test and check counts, a suite cog
  that dies, a launch that fails, a broken worker or suite guard, every helper-stack array and the registrations
  that cannot be kept, a worker watermark at its size scored once, a worker overflow, a suite stack that fills
  or is never used, a stall that resumes, a score from a cog that may not score, a worker or a helper cog left
  running at the totals, a two-code card-dependent entry, a NOT RUN that names nothing or no `NEEDS_*` value,
  refused score and listed-run declarations, a listed test's score kind, a test opened past the declaration,
  the `skipTest*` family, 520 tests, the byte, word, fill, pattern and scratch helpers, the card table, note
  formatting, and the file-map oracle's self-check with a check group left out. Every probe that fails on purpose has a
  control twin, the same source built with `-D CONTROL`, which must pass. `tools/run_apparatus.sh` runs them all on
  the board and checks each log against its `.expect`; `--list` prints every command without running anything. The
  probes sit outside the `SD_RT_*` names, so a probe that fails on purpose never appears as a suite in a sweep.

Data patterns that must tell this run's writes from a stale sector take their bytes from `perRunNonce()`, a 32-bit
value fixed for the run, through `nonceByte()`, `fillBufferWithNonce()` and `verifyBufferNonce()`. Any four
consecutive pattern bytes carry all 32 bits of it. Within a run the pattern has no period shorter than 64 KB: a
`(position >> 8) * 101` term makes the bytes at positions p and p + 256k differ unless k is a multiple of 256, so one
sector's bytes never repeat in the sector beside it. Write and verify with the same helpers and the same start
position; nothing else needs to know the formula.

### The suite template

This is the one full-suite template. Every `SD_RT_*_tests.spin2` suite has this shape; a suite
that needs more adds to it and leaves the skeleton alone.

Two rules hold for what a suite does to the card:
- **It leaves the volume as it found it.** Files and directories it makes are removed, and structure it plants
  (boot sectors, FSInfo, FAT cells, directory entries) is put back from a saved copy. On a fresh format the
  read-only audit after the suite reads clean, with `Dirs: 1  Files: 0` and the fresh format's free count. A suite is
  audited this way once when it is written or changed, not on every roster run.
- **It writes a raw sector only after proving it unused.** A scratch sector's cluster must read free in both FATs
  at the time of the write, after anything the suite allocated before it. A write the driver is expected to refuse
  is no exception. A deliberate write to structure under test is allowed when the suite saves what it overwrites and
  puts it back.

<!-- api-audit: template — runTests() and the test names are the reader's own suite -->
```spin2
{Spin2_v46}                                 ' the file's first line
CON

' The system clock is 320 MHz, or the test clock the build line names (-D SD_TEST_CLK_<MHz>); every suite holds this chain.
#ifdef SD_TEST_CLK_200
     _CLKFREQ        = 200_000_000
#elseifdef SD_TEST_CLK_201
     _CLKFREQ        = 201_000_000
#elseifdef SD_TEST_CLK_250
     _CLKFREQ        = 250_000_000
#elseifdef SD_TEST_CLK_251
     _CLKFREQ        = 251_000_000
#elseifdef SD_TEST_CLK_300
     _CLKFREQ        = 300_000_000
#elseifdef SD_TEST_CLK_301
     _CLKFREQ        = 301_000_000
#elseifdef SD_TEST_CLK_340
     _CLKFREQ        = 340_000_000
#else
     _CLKFREQ        = 320_000_000
#endif

    ' Per-cog debug-INTERRUPT enable, one bit per cog: a cog outside it neither prints nor
    ' takes the debug interrupt. The printing cogs are the observer (cog 0), the suite (cog 1)
    ' and exactly the helper cogs this suite starts. %0000_1011 adds the helper on cog 3.
    ' The driver's worker (cog 2) is never in the mask.
    DEBUG_COGS = %0000_0011

    DEBUG_PIN_RX = 54                       ' off P63, which is the bus monitor's clock lane
    DEBUG_BAUD   = 2_000_000
    DEBUG_MASK   = utils.RT_DEBUG_MASK      ' the channels every suite shares (see "Keeping the DEBUG data under the cap")

    ' The Edge socket, whose pins the bus monitor owns; -D SD_PINS_EXTERNAL selects the external header
#ifdef SD_PINS_EXTERNAL
    SD_CS   = 20
    SD_MOSI = 19
    SD_MISO = 18
    SD_SCK  = 21
#else
    SD_CS   = mon.SD_CS
    SD_MOSI = mon.SD_MOSI
    SD_MISO = mon.SD_MISO
    SD_SCK  = mon.SD_SCK
#endif

    SUITE_STACK_LONGS = 1024

#pragma exportdef SD_INCLUDE_ALL            ' or the specific SD_INCLUDE_* flags the suite needs
#ifndef RT_USER_BUILD                       ' set by run_regression.sh --user-build, the build a user ships
#pragma exportdef SD_INCLUDE_STACK_CHECK    ' every driver suite: the only way it can see a worker-stack overflow
#endif

OBJ
    sd    : "micro_sd_fat32_fs"
    utils : "isp_rt_utilities"
    mon   : "isp_bus_monitor"               ' declared idle: never armed, so cog 7 stays free

DAT
    suite_stack LONG 0[SUITE_STACK_LONGS]
    suite_guard LONG 0                      ' MUST stay immediately after suite_stack
    suite_done  LONG 0

    ' The test numbers whose run depends on the card in the socket, ascending, zero-ended, each with the
    ' NEEDS_* value its NOT RUN stands for (12 + utils.NEEDS_CMD23); each one that may run also gets
    ' utils.declareListedChecks() in go()
    cardDependentTests LONG 0

PUB go() | suiteCog
    ' Cog 0 launches the suite, watches it, reports, and emits END_SESSION. It touches no SD hardware.
    utils.prepWatchedStack(@suite_stack, SUITE_STACK_LONGS)   ' first: it waits out the loader before anything prints
    utils.declareSuite(3, 2, @cardDependentTests)   ' tests, checks in the tests not card-dependent, that list; counted from a transcript (see THEORY-OF-OPERATIONS.md, 2.4)
    utils.declareScores(2, 0)                       ' single evaluate*() calls and the suite's own recordPass()/recordFail() calls in the tests that are not card-dependent
    if utils.cogFreeForLaunch(utils.COG_SUITE, @"suite body")
        suiteCog := utils.launchedOn(utils.COG_SUITE, cogspin(utils.COG_SUITE, runSuiteBody(), @suite_stack))
#ifdef RT_USER_BUILD
        utils.observeSuiteCog(suiteCog, @suite_stack, SUITE_STACK_LONGS, @suite_done, utils.SUITE_TIMEOUT_MS, 0)   ' no STACK_CHECK in this build: no worker state to give
#else
        utils.observeSuiteCog(suiteCog, @suite_stack, SUITE_STACK_LONGS, @suite_done, utils.SUITE_TIMEOUT_MS, @sd.workerStackState)
#endif

    utils.ShowTestEndCounts(sd.reportStackDepth(), sd.STACK_SIZE)   ' the only call to it
    debug(" ")
    debug("END_SESSION")                    ' REQUIRED, and never from the suite body

PRI runSuiteBody() | status, bWorkerRuns, bWorkerNow
    runTests()
    bWorkerRuns := cogchk(utils.COG_WORKER) <> 0     ' unmount() is E_NOT_MOUNTED exactly when no worker runs (a mount refused before a worker started leaves none)
    status := sd.unmount()                  ' ends any session runTests() left mounted, early return included
    utils.startTest(@"unmount() and stop() return what the driver documents")
    utils.setCheckCountPerTest(2)
    utils.evaluateSubValue(status, @"unmount()", bWorkerRuns ? sd.SUCCESS : sd.E_NOT_MOUNTED)
    bWorkerNow := cogchk(utils.COG_WORKER) <> 0      ' read again, just before stop(): a worker that ran before unmount() and is gone now was stopped some other way
    status := sd.stop()
    utils.evaluateSubValue(status, @"stop()", (bWorkerRuns AND NOT bWorkerNow) ? sd.E_NOT_MOUNTED : sd.SUCCESS)   ' SUCCESS with no worker running before unmount() and for the stop that ran; E_NOT_MOUNTED only for a worker that was running before unmount() and is gone by stop()
    utils.showSubTestResults()
    suite_done := 1                         ' set here so an early return from runTests() still reaches it

PRI runTests() | status, pLabel
    status := sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK)
    ifnot utils.requireSetup(status == 0, @"SETUP: mount SD card")   ' the one score a refused mount gets
        return

    utils.startTest(@"Driver worker runs on its mapped cog")
    utils.evaluateSingleValue(sd.start(SD_CS, SD_MOSI, SD_MISO, SD_SCK), @"worker cog", utils.COG_WORKER)

    utils.startTestGroup(@"Group Name")

    utils.startTest(@"Test description")
    pLabel := sd.volumeLabel()
    utils.evaluateRange(strsize(pLabel), @"volumeLabel() length", 0, 11)   ' a FAT label is at most 11 characters; a pointer to a buffer is never zero, so a check of the pointer cannot fail
```

A test that runs several records of the same checks (a loop) calls `utils.setCheckRecordCount(n)` after
`setCheckCountPerTest()`, so the declared total is records times checks. The declaration's numbers are counted from a
transcript and corrected the way `THEORY-OF-OPERATIONS.md` (section 2.4) describes; the `3, 2` above are the template's
own: its three tests (the worker's cog, the label, the closing test) and the closing test's two checks. `declareScores(asserts,
bare)` declares the other two kinds of score: the `2, 0` above are the worker-cog test's `evaluateSingleValue()` and the label
test's `evaluateRange()`, and no `recordPass()` or `recordFail()`. A test that closes several records calls
`utils.endCheckRecord()` after each one.

**The two guards the build arms need.** A suite takes part in `--user-build` when its flag block puts the
`SD_INCLUDE_STACK_CHECK` export behind `#ifndef RT_USER_BUILD` and gives `observeSuiteCog()` no worker state
(`0`) under that symbol, as the template does; without the check in the build, `@sd.workerStackState` does not
exist. A suite takes part in `--flags` when its own flag exports sit behind `#ifndef RT_FLAGS_FROM_BUILD`, so
the build line's flags are the only ones. A suite whose tests read the worker's queue block opens those tests
under `RT_USER_BUILD` and marks them NOT RUN.

**The cog map.** Every suite launches onto the same fixed ids, each launch behind
`utils.cogFreeForLaunch()`, which refuses (a scored failure, nothing launched) when the cog is
already running. A cog the suite deliberately left running after a worker timed out inside a
driver call, recorded with `utils.noteLeftRunning()`, is refused while it still runs, and the
refusal is printed and not scored when it is made: it is a consequence of that timeout, which the
suite is to score. The record is judged at the totals instead: in a run that scored no failure it
fails the run once for that cog, whether the cog still runs then or has ended.

| Cog | Role |
|-----|------|
| 0 | Observer: `go()` |
| 1 | Suite body: `COG_SUITE` |
| 2 | Driver worker: `COG_WORKER`, started by `mount()` or `initCardOnly()`. While the driver is stopped a suite may launch its own cog here too, behind `cogFreeForLaunch()` and on a `workerStack()` stack (the clock_start suite parks one, the session suite starts a spinner on the stopped worker's id, the mount and lifecycle suites occupy cogs 2 to 7) |
| 3-7 | The suite's helpers and callers, from `COG_HELPER_BASE`: the multicog and session suites start callers on cogs 3 to 7, the async suite on 3 to 6. Every guarded launch from cog 2 to cog 7 is the suite's own and is paired with the registered stack it runs on. One `prepWorkerStacks()` array holds at most `HELPER_SLOTS` (5) stacks, so a suite whose own cogs span cogs 2 to 7 registers two arrays |
| 3 | Also the wire watcher's cog in the crc validation suite's `WIRE_34` recording build with `W34_SILENT` or `W34_REFUSED`; it prints nothing and is stopped by `wireFinish()` |
| 6 | Also the write watch's cog in an `RT_WATCH` build, and the cog-0 witness's in an `RT_MEM_WATCH` build; a worker started while it runs with only cogs 0 and 1 besides goes to cog 7 (see the note below) |
| 7 | Reserved for the bus monitor: `COG_BUS_MONITOR`, compiled idle into every suite; only the clock-rate suite arms it (one test), and the crc validation suite's `WIRE_34` recording build arms it for the whole run, so any other suite's caller may use it; never in `DEBUG_COGS` |

A suite that starts helpers launches helper `idx` with
`cogspin(utils.COG_HELPER_BASE + idx, ...)` behind `cogFreeForLaunch()`.

**Where the worker lands.** The driver starts its worker with NEWCOG, which takes a free cog whose
even/odd partner is running (the lowest such), and otherwise the lowest free cog. With cogs 0 and 1
running that is cog 2, `COG_WORKER`. A cog a build starts by number before the worker can move it:
the bus monitor armed on cog 7 moves it to cog 6 (the multihandle suite's recorder build expects
that), and a cog on 6 with only 0 and 1 besides moves it to cog 7; any set with cog 3 running
keeps it on cog 2.

**Why `stop()` is required and scored.** `unmount()` releases the filesystem, but only `stop()`
stops the worker cog, returns the driver's two hardware locks and returns the final unmount's
status, and it is the last chance buffered data has to reach the card. A suite that never calls
it leaves the worker running and the locks allocated.

**By the totals every cog the run started has ended, and the framework checks it.** The closing
test scores the status `stop()` returns, and a `stop()` that answered SUCCESS with its worker still
running would pass that score. So `ShowTestEndCounts()` reads every cog but the one that calls it,
the suite cog included (it has ended once it set its done flag): one still running (the driver's
worker, on whatever cog it started, the suite cog, or a cog the suite started itself and never
reaped) fails the run once, after `*  COGS STILL RUNNING: cogs <mask> ...`, which the host also
reads as a failure. A program that runs its tests on cog 0 with no observer is read the same way, so
the worker the driver started on cog 1 is held too. The framework's own diagnostic cogs are left
out. A cog recorded with `utils.noteLeftRunning()` is always named, and the record stays until the
totals whatever the cog does after it. It is left out only when the run has scored a failure (a
`COG MAP:` line). In a run that scored none the record fails the run once per recorded cog, so a run
that records a cog can never read green: a recorded cog still running on a `*  COGS STILL RUNNING:`
line, like any other cog, and one that has stopped since (on its own, stopped by the suite, or
freed by `cogFreeForLaunch()` and launched again) on a `*  COGS LEFT RUNNING: cogs <mask> ...` line.
A launch refused onto a recorded cog adds nothing of its own at the totals; the record is what is
judged. When the observer stopped the suite cog before its end (a timeout, a dead suite cog, a
worker overflow or a wipe, each scored already) the cogs still running, and the recorded cogs that
have stopped, are named on `COG MAP:` lines and not scored again. A suite needs no code of its own for this. The lock clause of `stop()`'s contract is not
checked centrally: the mount suite counts the free locks after its `stop()`.

**The observer is not optional.** A declared suite whose `go()` never calls `observeSuiteCog()`
fails its totals (`*  EXPECT MISMATCH: the suite was never watched by observeSuiteCog() ...`):
nothing would then judge its stack, its done flag or its worker.

**The closing test asks the hardware which value the driver documents, and a refused mount scores once.**
`unmount()` returns E_NOT_MOUNTED exactly when no worker is running, so the body reads `cogchk(utils.COG_WORKER)`
just before the closing `unmount()` and expects SUCCESS when a worker runs and E_NOT_MOUNTED when none does (a mount
refused before a worker started leaves none). `stop()` is expected to return SUCCESS on nearly every path: the driver's
`stop()` documentation gives SUCCESS when no driver was running and, for the stop that ran, the final unmount's
status, which is SUCCESS once the closing `unmount()` has run. It gives E_NOT_MOUNTED only for a worker that was
running before the closing `unmount()` and is gone by the time `stop()` is called (stopped some other way, a COGSTOP or
a COGINIT over its cog). So the body reads `bWorkerNow := cogchk(utils.COG_WORKER) <> 0` immediately before `stop()`
and expects `(bWorkerRuns AND NOT bWorkerNow) ? sd.E_NOT_MOUNTED : sd.SUCCESS`: a worker that ran before `unmount()`
and is still there stops cleanly, and one that never ran leaves nothing to stop. The expected value never comes from
the status under test. Both checks are made on every path, so the refused mount is scored once, by `requireSetup()`. A
worker that died mid-run is caught here, as the E_NOT_MOUNTED it earns, only when it was running before the closing
`unmount()`; the suite's own tests and the worker-cog check catch it earlier. A suite that stops the driver mid-run for
its own purposes starts it again (`mount()` or `initCardOnly()`) before `runTests()` returns.

**Key Functions:**
| Function | Purpose |
|----------|---------|
| `startTestGroup(pName)` | Begin a logical group of related tests |
| `startTest(pName)` | Begin a single test case |
| `evaluateBool(result, pMsg, expected)` | Check boolean result |
| `evaluateSingleValue(result, pMsg, expected)` | Check numeric value |
| `evaluateSubBool(...)` | Check boolean within multi-check test |
| `evaluateSubValue(...)` | Check value within multi-check test |
| `setCheckCountPerTest(n)` | Set expected sub-checks per record for the current test |
| `setCheckRecordCount(n)` | Set how many records of that many checks the current test runs (1 until called) |
| `endCheckRecord()` | Close one record of a test that declared more than one (`setCheckRecordCount()`): the checks since the test began, or since the record before, must be exactly `setCheckCountPerTest()`'s count |
| `declareSuite(tests, fixedChecks, pCardDependent)` | Declare, from `go()`, the tests the suite opens, the sub-checks of its tests that are not card-dependent, and the zero-ended list of card-dependent entries (a test number plus its `NEEDS_*` value, see *NOT RUN Output*) |
| `declareScores(asserts, bare)` | Declare, from `go()` right after `declareSuite()`, the single `evaluate*()` calls and the suite's own `recordPass()` and `recordFail()` calls in the tests that are not card-dependent; a declared suite that does not call it fails |
| `requireSetup(condition, pLabel)` | Gate a setup step: on FALSE it records one named failing test and returns FALSE, so the caller skips the dependent work. A setup that failed is a failure, never a NOT RUN |
| `declareListedChecks(test, minChecks, maxChecks, asserts, bare)` | Declare, from `go()` after `declareSuite()`, the run of one card-dependent test when the card lets it run; a listed test that runs with none declared fails (see *NOT RUN Output*) |
| `recordNotRun(pReason)` | Mark the open test NOT RUN, naming no capability (`NEEDS_UNNAMED`); for a suite that declares nothing, since a declared suite fails a NOT RUN that names nothing |
| `recordNotRunFor(needs, pReason)` | Mark the open test NOT RUN for a named capability, one of the `NEEDS_*` values; it must be a value the test's declared entry names, and `volume`, `card-state`, `clock` and `timing` need a `notePremiseFor()` line for the same code before it |
| `recordNotRunForBuild(pSymbol, pReason)` | Mark the open test NOT RUN for `NEEDS_BUILD`, naming the `-D` symbol it needs; the host fails it when the build defined that symbol |
| `recordNotRunForHeldCog(cogNum, pReason)`, `skipTestForHeldCog(pTitle, cogNum, pReason)` | Mark the open test (or open one and mark it) NOT RUN for `NEEDS_HELD_COG`: the build holds that cog for the framework. A cog the build does not hold is refused; the host fails it when the build did not define the holding symbol |
| `declareClockChange(otherHz)` | Declare, from `go()` after `declareSuite()` and before `observeSuiteCog()`, the one other system clock the suite sets during the run (see *The system clock of a test build*) |
| `notePremiseFor(needs, pName, value)` | Print `* PREMISE: test #<n> <token>:<name>=<value>`: what the open test found that stops it, before its NOT RUN for `needs`, whose token the line carries (see *One premise line covers one code*) |
| `skipTest(pTitle, pReason, bFail)`, `skipTestFor(pTitle, needs, pReason)`, `skipTestForPremise(pTitle, needs, pName, value, pReason)`, `skipTestForBuild(pTitle, pSymbol, pReason)` | Open a test and mark it NOT RUN (or, with `bFail`, a failed setup) in one call, for a test number the suite must keep; the last two print the premise as well |
| `noteCard(pName, hasMask, lacksMask)`, `needsBit(needs)` | State what the card in the socket is known to have and to lack, from the card table (`isYes()` and `isNo()`), so a NOT RUN for a capability the card has fails; `needsBit()` builds a mask bit from a `NEEDS_*` value. Prints the `* CARD:` lines. A declared run with a NOT RUN for one of the card's own codes and no card line fails; a card the table does not know is stated with two empty masks |
| `ShowTestEndCounts(stackDepth, stackSizeLongs)` | Display the final pass/fail summary; the arguments are the worker's watermark and size from the driver (`sd.reportStackDepth()`, `sd.STACK_SIZE`), or 0, 0 for a suite with no driver. It also fails the run for each cog the run started that is still running (see the closing test above) |

**Scratch region (a run of sectors a raw test may overwrite):**
| Function | Purpose |
|----------|---------|
| `scratchBootSector(pMbr)` | The boot sector to read, from the MBR's partition entry 1 |
| `scratchRegionRead(pMbr, mbrStatus, pBoot, bootLba, bootStatus, cardSectors, sectorCount)` | What a suite calls: `scratchRegion()` on two reads the suite vouches for. A read that did not succeed is `SCRATCH_E_UNREAD`, and a boot sector read from a sector other than the one partition entry 1 names is `SCRATCH_E_PART_LBA`; either refusal is printed and no region is chosen |
| `scratchRegion(pMbr, pBoot, cardSectors, sectorCount)` | The same on the bytes alone: checks the signatures, FAT32 partition type, 512 bytes per sector, the number of FATs read from the BPB, a power-of-two cluster size, the volume inside its partition and the card, and that FAT1 is the live FAT, then returns the first of `sectorCount` sectors in the highest whole clusters of the data area, or a negative `SCRATCH_E_*` status. It prints the region or the refusal. It cannot tell a buffer the read never filled |
| `scratchFatSector()`, `scratchFatTwinSector()` | The FAT1 sector holding every cell of the region, and the same sector of FAT2 (0 when the volume keeps one FAT), to read raw next |
| `scratchClustersFreeRead(pFat, fatLba, fatStatus, pTwin, twinLba, twinStatus)` | What a suite calls: 0 when both reads succeeded from the sectors named, the two agree byte for byte and every cluster of the region reads free; else a printed `SCRATCH_E_*` status. Nothing may be written before it returns 0 |
| `scratchClustersFree(pFatSector)` | The same on the FAT1 bytes alone: it cannot tell a stale buffer, or a FAT1 that is not the live one |
| `scratchStatusText(status)`, `scratchDataStart()` | The words for a status; the data area's first sector, for a report |

The framework declares no driver, so the suite does the raw reads (sector 0, the boot sector, the FAT1
sector and its FAT2 twin) and hands over the bytes with each read's status and sector.

**Card expectations (`isp_rt_cards.spin2`):** what each catalog card is known to support, keyed by its
CID bytes 0-14 (manufacturer, OEM, product name, revision, serial number, manufacturing date). Each entry
holds the card's whole CID, byte 15 as the card stores it; `findCard()` finds an entry only for a CID
whose last byte is the CRC-7 and end bit bytes 0-14 require and that equals the entry in all 16 bytes:
command CRC and data CRC (the specification's answers), CMD23 in SPI mode (measured per card; the
specification lists it as reserved), high speed, card class, whether the card garbles its reply to the
CMD12 that stops a multi-block read (`cmd12Garbled()`: the specification's NO for every compliant card,
UNKNOWN for the counterfeits; the stop of a refused multi-block write is not this column's), and a
never-format column, the record's last byte. A record is the 16 CID bytes and one byte per column, 23
bytes in all (`RECORD_BYTES`). A test compares the driver's own probe result with this table, never uses
the probe to choose what to expect, and marks itself NOT RUN where the table holds no answer (a card it
does not know, or a column no source states yet, the CMD12 column included); call `isYes()` or `isNo()`,
never compare the three-valued answer to one constant, so UNKNOWN is never read as NO. The never-format column means NEVER WRITTEN: no format, raw write, file or erase. Only
the explicit permit `MAY_FORMAT` allows a write. `neverFormat()` answers TRUE (refuse) for a never-format
entry's key, whatever byte 15 is; for a near miss of one (manufacturer ID, OEM ID and product name
equal, the rest not); for a CID buffer left zeroed or unread, or bytes 0-14 all equal; for a CID whose
byte 15 fails its CRC-7 or end bit; and for a manufacturer ID of $00 or $FF. A `MAY_FORMAT` entry equal to
the CID in all 16 bytes clears the CRC-7 rule (a card that stores a byte 15 its key does not give, such
as the three counterfeits that store $00) and the manufacturer ID rule, and never a never-format entry,
a near miss of one or bytes 0-14 all equal. It answers FALSE for a correctly read CID that matches no
never-format entry and is no near miss of one, known or not: every catalog card may be written except
the never-format ones. The zero value of every other column is the safe one.

**Card-Aware Test Helpers (v1.5.2+):**
| Function | Purpose |
|----------|---------|
| `cacheCardProfile(eraseBlk, capacity, readT, writeT, maxSpiHz, mfrId, cardClass)` | Cache card characteristics from driver getters; call once after mount |
| `profileReport()` | Format-print cached profile for test reproducibility |

These helpers record the card's profile so a transcript can be reproduced. A region a raw test may overwrite comes from the scratch region above, never from a fixed sector.

**Worker Stack Guard Helpers (v1.8.0+):**
| Function | Purpose |
|----------|---------|
| `prepWorkerStacks(pStacks, nWorkers, nLongs)` | Fill each launched-worker stack with the measurement sentinel and write the guard long that follows it; call once, before the first launch |
| `workerStack(pStacks, idx, nLongs)` | The guarded base address for worker `idx`'s stack, to pass as `cogspin()`'s stack argument. It is also how the framework pairs a launch with its stack: every cog from cog 2 up cleared by `cogFreeForLaunch()` must be started on a base handed out here, from a registered array, or the totals fail with `HELPER STACKS NOT REGISTERED`. A launch that skips the guard is in no stack check; it is caught only if it is still running at the totals, or scores |
| `reportWorkerStacks(pStacks, nWorkers, nLongs)` | One line per launched-worker stack -- high-water depth and guard verdict; call before `ShowTestEndCounts()`, after the last worker has been reaped or joined |
| `noteLeftRunning(cogNum)` | Record that a worker which timed out inside a driver call is being left running; while the cog still runs, a later `cogFreeForLaunch()` onto it is refused and reported as a consequence of that timeout, not scored at the refusal. Call it beside the score of the timeout, before or after it. The record stays until the totals, whatever the cog does after it: there the cog is named, and is not scored only when the run has scored a failure; in a run that scored none the record fails the run once, on a `*  COGS STILL RUNNING:` line if the cog still runs at the totals and a `*  COGS LEFT RUNNING:` line if it has stopped by then; a refused launch onto it changes neither |

The three worker-launching suites (`SD_RT_multicog_tests`, `SD_RT_stress_tests`,
`SD_RT_cogcwd_tests`) lay their worker stacks back to back in one DAT array using this
framework's stride so a worker that overruns hits its own guard before it reaches the next
stack, the buffers, or the launched-cog table (`SD_RT_async_tests` guards its helper stack
the same way). **Reap semantics changed in v1.8.0:** a worker that has timed out while
still inside a driver call (waiting for its answer) is no longer `cogstop`'d -- its request
may still be queued or running on the driver's worker, with that cog's buffer pointers, and a
later launch on the same cog id would inherit the outstanding request (`E_ASYNC_BUSY`) until
the worker reaches it. The suites instead score the timeout as a failure and leave the cog
running, clearing its slot in the launched-cog roster (`-1`) without stopping it.

### Keeping the DEBUG data under the cap

The P2 debugger holds every `debug()` format string of a program in one 16 KB table, and a
program whose table is too large prints nothing, which looks like a dead board.
`tools/check_debug_cap.sh` holds each suite's **default build to 6,000 bytes** and its
`-D VERBOSE_DIAG` build to the 12,000-byte gate (`--suites`), and `--changed` fails any program a
changed file reaches if its DEBUG data grew against HEAD. A suite stays under the target by, in
this order:

1. **Channels.** `isp_rt_utilities` defines three compile-time channels and the mask every suite
   takes (`DEBUG_MASK = utils.RT_DEBUG_MASK`, with `{Spin2_v46}` as the file's first line):
   `CH_DETAIL` (supplementary values printed beside a check) and `CH_TRACE` (progress and step
   narration). Write `debug[utils.CH_DETAIL](...)`. The default build compiles neither;
   `-D VERBOSE_DIAG` compiles both. What a failure path prints goes through `note`/`noteValueN`,
   never behind a channel, and no driver call that issues a command may sit in a channel
   statement's argument list (the call would vanish from the default build). A clear channel
   costs no record and no byte.
2. **Text in DAT.** `utils.note(@"text")` and `utils.noteValue(@"label %u", v)` to
   `utils.noteValues12(...)` print a line whose text is `@"..."` data at the call site, through one
   shared `debug()` record. Fields: `%d` signed, `%u` unsigned, `%x` a long in hex, `%w` a word,
   `%b` a byte, `%s` a string pointer, `%%` a percent sign.
3. **Plain `debug()`** only for lines a tool parses (keep them byte-identical), banners, totals and
   failure reasons.

---

## Hardware Configuration

The microSD add-on board connects to any 8-pin header group on the P2. Pins are defined as offsets from the base pin of the group:

| Offset | Signal | Description |
|--------|--------|-------------|
| +5 | CLK (SCK) | Serial Clock |
| +4 | CS (DAT3) | Chip Select |
| +3 | MOSI (CMD) | Master Out, Slave In |
| +2 | MISO (DAT0) | Master In, Slave Out |
| +1 | Insert Detect | Active low when card inserted (not used by driver) |

The default configuration uses base pin 56 (P2 Edge Module). Modify the `CON` section in the test files if using a different 8-pin group.

### Board requirements

Every suite sets `DEBUG_PIN_RX = 54`. The debugger's receive pin defaults to P63, which is the bus monitor's SCK lane, so the suites move it to P54. P55 to P63 can observe the SD bus (P58 to P61) through smart-pin input selectors, so P54 is the highest pin outside that reach, and P0 to P53 stay contiguous for users. The debugger also holds the clock frequency on its receive pin between debug interrupts. **P54 must be free (unconnected) on your board.** Nothing in the suites configures or drives P54.

---

## License

MIT License - See LICENSE file for details.

Copyright (c) 2026 Iron Sheep Productions, LLC
