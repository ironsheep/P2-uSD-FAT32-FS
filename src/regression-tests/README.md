# SD Card Driver Regression Tests

Automated regression test suite for the P2 SD Card Driver. All tests execute on real Propeller 2 hardware with a physical SD card.

> **What belongs here:** automated **pass/fail** suites that assert via `isp_rt_utilities` and run under `tools/run_regression.sh`. Not user tools (those go in [`src/UTILS/`](../UTILS/)) and not ad-hoc developer probes (those go in [`diagnostic-tests/`](../../diagnostic-tests/)). A program that only *displays* results without asserting is a diagnostic, not a regression test.

## Test Summary

### Core Test Suites (verified 2026-04-01)

| Test Suite | Description | Tests |
|------------|-------------|-------|
| **Mount Tests** | Card initialization, mounting, unmounting, pre/post-mount errors, double-mount, structural corruption (raw-patched MBR/VBR/FSInfo), a root directory moved off cluster 2, pin validation, the RAW to filesystem upgrade and the RAW-mode gate, high-speed negotiation at mount, `stop()` returning its final unmount's status | 45 |
| **File Operations** | Create, open, close, delete, rename, filename edge cases, cluster-0 lazy-allocation fixtures (V3 handle API) | 35 |
| **Read/Write Tests** | Data integrity, sector/cluster boundaries, constant patterns, tellHandle/EOF, multi-cluster, large files | 49 |
| **Directory Tests** | Directory listing, navigation, deep nesting, boundaries, many-file stress, stale cluster, cluster-0 chdir rejection | 33 |
| **Seek Tests** | Random access, cross-sector seeks, seek boundaries | 38 |
| **Multicog Tests** | Singleton pattern, concurrent access, the first-come, first-served arrival queue, the lock pair returned by `stop()` | 15 |
| **Multihandle Tests** | Multiple simultaneous file handles, use-after-close, pool recycling | 22 |
| **Multiblock Tests** | Multi-sector streamer DMA transfers (CMD18/CMD25) | 7 |
| **Raw Sector Tests** | Direct sector read/write, large LBA addressing | 14 |
| **Format Tests** | The formatter and the structure it writes: MBR, boot sector, backup boot sector, FSInfo, FAT and root directory verification; layout vectors from the SD Association formatter; a volume of a chosen size; whole-card format with a label, synchronous and asynchronous; label normalization; the formatter's refusals and failures | 57 |
| **Core Total** | | **333** |

### Additional Test Suites

| Test Suite | Description | Tests |
|------------|-------------|-------|
| **Directory Handle Tests** | V3 directory handle enumeration, pool interaction, E_NOT_A_DIR_HANDLE | 25 |
| **Volume Tests** | Volume label, label protection from file operations, VBR access, syncAll, sync, setDate, disk full, auto-flush | 38 |
| **Register Tests** | Getters before any card init, CSD, CID, SCR, SD Status and OCR register access, timeout values, capacity cross-check, register read failure limbs (corrupt and placeholder CRCs, a refused CMD55, forced R1), cached getters with the worker stopped | 17 |
| **Speed Tests** | SPI frequency, CMD6, high-speed mode and its exits, speed boundaries, the reported rate kept at every rung visited (the TX phase-cliff rungs among them), the CMD6 status block and the switch asked of any card, the HS_NEVER setting | 21 |
| **Error Handling Tests** | ERROR() across the tiers: what a read of it leaves, a success of a file, directory, volume or timestamp call clearing a stored failure, the pure accessors leaving it alone, and the handle, file and already-exists codes reaching it | 19 |
| **Error Injection Tests** | Targeted fault injection turned on the driver: failure paths (primitive reporting, Tier-1 corruption, search failure, short counts); background flush reporting (slow: waits out idle windows); sync/freeSpace/move/stop status propagation; directory-extend true error codes; the sticky first failure reaching close; a single-block read handed a byte that is no start token; what the driver notes in the card's traffic; the card left as found | 36 |
| **CRC Validation Tests** | The init's verdicts against the card table, CRC match/mismatch/retry counters on a healthy card (before any fault is armed), forced read CRC errors (single, exhaustive, recovery), multi-block CRC mismatch reporting, the sector path's CRC-16 on reads and writes against an independent routine, the CMD59 command-CRC probe and setter, a CMD24 or CMD17 refused on its CRC and re-sent or retried, an aborted CMD18 that does not demote CMD23, and a re-init after a write whose busy wait ran out | 20 |
| **Recovery Tests** | Recovery across calls: a seek and read after an exhaustive CRC read failure, a close whose flush was refused and its retry, a remount after an exhaustive CRC read failure, the cluster a delete frees reused under a cluster cap, and card-state recovery (a write held busy past the mark and past the ceiling, the idle flush and an unmount in CST_NEEDS_POWER_CYCLE, a read whose start token never comes), each judged raw | 9 |
| **FIFO Tests** | String FIFO (isp_string_fifo) on one cog: capacity, wrap, order, the 127-character cut, `putWithin()` and the formatted puts | 21 |
| **Cog CWD Tests** | Per-cog working directory isolation, multi-cog CWD independence | 5 |
| **Stress Tests** | Concurrent reader/writer integrity, rapid open/close under contention | 4 |
| **Timestamp Tests** | The date and time stamps the driver writes into directory entries, each read raw from the card: the mount default a new file carries, the creation and write stamps of a new file and of a new directory (and its `.` and `..` entries), the stamp setDate() gives an entry, the write stamp taken at the close, at `syncHandle()` and at `sync()` with the creation stamp kept, a re-open for append, an odd second truncated to the even one below it, two files made seconds apart, and the clean-up that leaves the volume as found | 8 |
| **Clock Start Tests** (`SD_RT_clock_start_tests`) | The clock alone: setDate() and getDate() and their refusals (out-of-range fields, an async operation outstanding, no session), the calendar carries and the clamp at 2107, the clock as session state across `stop()` and a remount, date requests behind holds (getDate() and three setDate() waits, counted to the worker's own lag), a getDate() made while setDate() writes the clock, and, on real silicon, getDate() from a cog newly started in cogs 4-7 whose group sat idle across a rollover (erratum E3). It reads no directory entry and writes no file | - |
| **Clock Rate Tests** (`SD_RT_clock_rate_tests`) | The clock and the bus rate across a clkfreq change the suite makes and declares (`declareClockChange()`): followed at the next driver call, at the idle worker's timed wake within setDate()'s bounds, and not followed with the clock's follow hook off; the build's clock set back before it scores. It writes no sector | - |
| **Idle Worker Tests** (`SD_RT_idle_worker_tests`) | The sleeping idle worker: its wake rate and idle-flush wake, wake latency, no lost wake-up, a COGATN that only wakes it early, and a card deadline held across the closing rollover of an idle cog group of four (worker in cogs 4-7) | - |
| **Smoke Tests** (`SD_RT_smoke_tests`) | What every build of the driver must do, whatever feature flags it carries: a three-sector file written and read back through the handle API and compared with the run's nonce pattern, a remount and a read of the last sector, a delete. With the raw tier in the build it also reads the file raw through its own FAT chain, and judges the delete raw (the slot deleted, every cell of the chain free in both FATs). It names no `SD_INCLUDE_*` flag; `run_regression.sh --flags <set>` builds it with the set's flag | - |
| **High-Speed Integrity Tests** (`SD_RT_hs_integrity_tests`) | Data integrity in verified high-speed mode: raw single- and multi-block writes and reads, a file across clusters, four files at once, async I/O and three cogs at once, each proven at the default rate by raw reads; a known answer opens and closes the window (`-D HSI_MUTATE` must print "instrument BROKEN"); NOT RUN on a card the card table does not know to switch to high speed | - |
| **Write/Read/Seek Tests** (`SD_RT_write_read_seek_tests`, tier 2) | One handle with calls of more than one silo interleaved on it, judged by the handle's answers and by raw reads: a cross-boundary in-place overwrite follows the chain, writes, seeks and reads interleaved across sector and cluster boundaries, a seek to the size of a one-cluster file then an append, a refused write that leaves the handle sound, an unsynced write written at a cross-sector seek, and the free count read raw before and after; the suite writes nothing raw | - |
| **Mount Interaction Tests** (`SD_RT_mount_interaction_tests`, tier 2) | What a mount does to an open session: high speed across unmount and mount (off afterwards, the SPI clock where it was, the card usable), an open handle and the working directory across a second mount() of a mounted volume, and a root directory away from cluster 2 (listing, file and directory operations, then the card restored) | - |
| **Lifecycle Tests** (`SD_RT_lifecycle_tests`) | The driver's lifecycle and identity, the lowest suite in the sweep: the version and feature reports, `start()` refusing each bad pin geometry, an empty lock pool and a chip with no free cog, `start()` on a stopped and a running driver, `stop()` with nothing started and after a raw session, a CMD0 reaching the card at `stop()`, `unmount()` in RAW mode, the session's lock pair and worker, `setCommandCRCChecking()` with no worker, the hand-back of `stop()` with the card's line held, and the demo serial object's lock held for as long as any start is outstanding | - |
| **File Write Tests** (`SD_RT_file_write_tests`) | The file-write silo: `createFileNew()`, `openFileWrite()`, `writeHandle()`, `syncHandle()`, `syncAllHandles()` and `closeFileHandle()`, each judged by raw reads alone through the file-map oracle (directory entry, both FAT chains, the data, nothing else changed, FSInfo) and the idle flush; no driver read call is made | - |
| **Session Tests** (`SD_RT_session_tests`) | The driver session: `stop()` with other cogs queued behind it or racing it, a worker stopped by COGSTOP or over-written by a COGINIT, a stopper that stops itself after its answer, a caller on a stopped worker's id, `start()` and `mount()` while a `stop()` is posted, and the return of the session's two hardware locks. Needs the test hooks | - |
| **Test Hooks Tests** (`SD_RT_test_hooks_tests`) | The driver's test hooks that other suites use as fixtures: each does what its documentation says, read back raw, counted by the driver's transfer counters, or through the file-map oracle (the cluster limit and the directory-entry limit, `setTestFailSector()` on reads, sticky and one-shot, and the card-state, wait-class and busy-line hooks) | - |
| **Fsck Tests** (`SD_RT_fsck_tests`, `--include-format`) | See the paragraph below the table | - |
| **Fsck Guards Tests** (`SD_RT_fsck_guards_tests`, erases the card) | The guards of the audit and fsck utility, each over a 512 MB volume the suite formats with one fault planted at a time, raw, and put back: repair writes the card rejects (the driver's test hook for one sector), FAT1 against FAT2, the FSInfo and backup boot sector guards, the limits and stops of the directory walk, long names and the boot records it refuses. The suite formats the whole card again at its end | - |
| **Fsck Windows Tests** (`SD_RT_fsck_windows_tests`, erases the card) | The windowed directory walk fsck takes over a volume of more than 2,097,152 clusters: a volume of one-sector clusters written raw over the card's start, a file whose chain crosses the boundary between the two bitmap windows, and a lost chain in each window freed only after every window has been walked. The suite formats the whole card again at its end | - |
| **Identify Tests** (`SD_RT_identify_tests`, read-only) | What the card-identify program stands on: the register CRC-7 routine against known check bytes and the register accept rule on registers built by the suite, the vendor table, the boot-record readers on sectors built by the suite, the program's line forms through its formatter, the register reads on the card in the socket against the driver's own reads and the capacity the CSD claims, and that its sequence of driver calls makes no single-sector write and leaves sector 0 and partition 1's start sector as they were; and the init and register reads against forged card replies (a failed CSD or CID read read once more, a lost CMD13 probe reply, a placeholder register CRC, a data error token, the OCR window bits, a refused CMD55, the CMD16 answers). It writes nothing to the card and may run on any card | - |
| **Coherence Tests** (`SD_RT_coherence_tests`, tier 2) | A directory sector changed behind a listing or a lookup, by a create, a delete or a raw rewrite (one block, or two with the entry's sector first or second), and the file layer's next call sees it; judged by name against the raw sector, never by a count | - |
| **Async I/O Tests** | Non-blocking read/write, isComplete polling, cancelAsync, multi-cog interleave, per-cog ownership, same-cog busy guard, failure paths (injected read failure, partial count, collect-time errors) | 13 |
| **Defrag Tests** | The defrag group's silo, judged raw: fileFragments and isFileContiguous (empty, damaged, directory and three-fragment entries), createFileContiguous (sizes, rounding, the over-maximum refusal, first-fit placement), compactFile (a mid-cluster tail, a bystander chain, a fragmented open file, the read-only refusal, and five injected failures), next-fit allocation past a hole | 14 |
| **FAT Chain Tests** | Cross-boundary overwrite follows the FAT chain; mid-sector append preserves leading bytes | 2 |
| **Write Integrity Tests** | Content written is content stored: byte-level verification against an independently generated pattern across sector boundaries (511/512/513, 1023/1024/1025), cluster boundaries derived from `clusterBytes()` at run time, three files written interleaved, and a raw multi-block round-trip that bypasses the file layer. Classifies a mismatch as SHIFTED-LATE / SHIFTED-EARLY / OTHER so a write-phase fault is named on sight | 13 |
| **v2.0.0 Contract Tests** | API contract surface introduced in v2.0.0 | 17 |
| **Guard Limb Tests** | The failing limb of the raw-write path's safety guard, storeSector()'s metadata-region floor, provoked through its real path: writes below the boot sector refused whole and reading back unchanged, the floor lifted after the last unmount, and the writes the floor must let through (the boot sector's own bytes, a file delete, a write to a PC-written cluster-0 empty file) with the refused count unmoved | 31 |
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

**Each driver suite also carries one card-probe check** (see *The suite template*), scored only on failure and
outside every count: no row above and no total includes it, because it is neither a test nor a check.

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
* Test #19: getWriteRefusedCount() counts a refused write
* PREMISE: test #19 build=SD_INCLUDE_HEALTH
   -> NOT RUN: the build has no SD_INCLUDE_HEALTH, the tier of getWriteRefusedCount()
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
    utils.declareSuite(2, 2, @cardDependentTests)   ' tests, checks in the tests not card-dependent, that list; counted from a transcript (see THEORY-OF-OPERATIONS.md, 2.4)
    utils.declareScores(1, 0)                       ' single evaluate*() calls and the suite's own recordPass()/recordFail() calls in the tests that are not card-dependent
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
#ifdef SD_INCLUDE_TEST_HOOKS
    utils.declareCardProbe(@sd.probeCardIdle)   ' the card is checked on the wire as each test opens
#else
    utils.declareCardProbe(0)               ' a build with no hooks has no probe, and says so
#endif
    runTests()
    bWorkerRuns := utils.workerRunning() <> 0        ' unmount() is E_NOT_MOUNTED exactly when no worker runs (a mount refused before a worker started leaves none)
    status := sd.unmount()                  ' ends any session runTests() left mounted, early return included
    utils.startTest(@"unmount() and stop() return what the driver documents")
    utils.setCheckCountPerTest(2)
    utils.evaluateSubValue(status, @"unmount()", bWorkerRuns ? sd.SUCCESS : sd.E_NOT_MOUNTED)
    bWorkerNow := utils.workerRunning() <> 0         ' read again, just before stop(): a worker that ran before unmount() and is gone now was stopped some other way
    status := sd.stop()
    utils.evaluateSubValue(status, @"stop()", (bWorkerRuns AND NOT bWorkerNow) ? sd.E_NOT_MOUNTED : sd.SUCCESS)   ' SUCCESS with no worker running before unmount() and for the stop that ran; E_NOT_MOUNTED only for a worker that was running before unmount() and is gone by stop()
    utils.showSubTestResults()
    suite_done := 1                         ' set here so an early return from runTests() still reaches it

PRI runTests() | status, pLabel
    utils.markCogsBeforeWorker()            ' the cogs running now: the one the mount starts is the worker's
    status := sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK)
    utils.recordWorkerCog()                 ' records the one cog that appeared, even when the mount was refused after the worker started; bracket every later restart the same way
    ifnot utils.requireSetup(status == sd.SUCCESS, @"SETUP: mount SD card")   ' the one score a refused mount gets
        return

    ifnot utils.requireSetup(sd.start(SD_CS, SD_MOSI, SD_MISO, SD_SCK) == utils.workerCog(), @"SETUP: driver worker runs on its mapped cog")
        return

    utils.startTestGroup(@"Group Name")

    utils.startTest(@"Test description")
    pLabel := sd.volumeLabel()
    utils.evaluateRange(strsize(pLabel), @"volumeLabel() length", 0, 11)   ' a FAT label is at most 11 characters; a pointer to a buffer is never zero, so a check of the pointer cannot fail
```

**Setup steps are not tests.** A suite's count holds tests of the driver. A setup step is a check of the run itself:
that the suite's apparatus is sound, and that the card is left as the suite found it. It scores nothing while its
condition holds and opens one named failing test when it does not, so a failed step fails the run.
`utils.requireSetup(condition, pLabel)` is the one call for every setup step, and it returns TRUE when the condition
held. The condition is TRUE or FALSE, never a bare status: `status == sd.SUCCESS` (`SUCCESS` is 0, and a bare status
would fail exactly when the call succeeded). A step that holds has no test number and the suite's declaration counts
none of it; one that fails takes the next number. A step is never NOT RUN.

What a check is for decides which it is. A check made to show that the driver does what its contract says is a test.
A check made to show that an instrument gives its known answers, that a fixture is in place, or that what the suite
changed is put back is a step, and it is a step when it calls the driver to find out: what the driver returns is then
one of the step's conditions, and it fails the run as a test would. Where what a check is for cannot be told, it is a
test.

A step has one of two shapes, by what its caller does with the result:
- **A gate.** Later work depends on it, and the caller skips that work: `ifnot utils.requireSetup(...)` with `return`
  under it, as the template's mount step and worker-cog step have it, or the result kept in a variable and tested
  before the work. On that path too, `runSuiteBody()` unmounts and stops the worker.
- **A stand-alone step.** Nothing later depends on it, and the result is not used: a clean-up that puts back what the
  suite changed and reads it back, or an instrument's known answers read again after the tests that leaned on them.

No failed step skips a restore that can be made, or the closing test. A gate's `return` passes over tests and never
over a clean-up, and a failed check inside a clean-up does not stop the restores after it. A restore runs when its
save ran, and the save is a step of its own. See `restoreFound()` in `SD_RT_mount_interaction_tests.spin2`.

The label of a stand-alone step that reports on putting the card back begins `CLEANUP:`; every other step's begins
`SETUP:`. The rest of the label names what the step makes true. A step with several conditions requires each of them,
with every value read into a variable before a call that changes it. The closing test is not a setup step and stands
in for none: the closing `unmount()` and scored `stop()` stay a test, as the template's `runSuiteBody()` has them.

A test that runs several records of the same checks (a loop) calls `utils.setCheckRecordCount(n)` after
`setCheckCountPerTest()`, so the declared total is records times checks. The declaration's numbers are counted from a
transcript and corrected the way `THEORY-OF-OPERATIONS.md` (section 2.4) describes; the `2, 2` above are the template's
own: its two tests (the label and the closing test; the mount and worker-cog setup steps count as none) and the closing
test's two checks. `declareScores(asserts, bare)` declares the other two kinds of score: the `1, 0` above are the label
test's `evaluateRange()`, and no `recordPass()` or `recordFail()`. A test that closes several records calls
`utils.endCheckRecord()` after each one.

**The card probe.** Every suite that declares the driver calls `utils.declareCardProbe()` once, before its second test
opens, as the template's `runSuiteBody()` does. From then on `startTest()` of test n (n of 2 or more) makes the driver
check the card on the wire for test n-1: one CMD13 whose R1 and STATUS must both be `$00`, then one byte that must read
`$FF` (`probeCardIdle()`; a card left in the state that needs a power cycle takes one line sample and no frame). A test
that leaves the card in that state on purpose calls `utils.expectCardProbe(sd.E_CARD_NEEDS_POWER_CYCLE)` before it
closes, and the next probe must answer that code. A probe that finds no session (no worker running, nothing mounted and
no raw session) counts as not probed. The probe is no test and no check: the totals print `* CARD PROBE: <p> probed, <f>
failed (first after test #<n>: <status> <detail>)` and a failed probe adds one failure to the totals line, so no suite's
declared counts move. A build without `SD_INCLUDE_TEST_HOOKS` has no probe and prints `* CARD PROBE: none
build=SD_INCLUDE_TEST_HOOKS`, which the host fails when the build's `-D` set holds the symbol.
`tools/check_declared_counts.py` fails a driver suite that does not make the call exactly once.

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
| 2 | Driver worker in a plain build: `COG_WORKER`, started by `mount()` or `initCardOnly()` (the cog it is on in any build is `utils.workerCog()`, see *Where the worker lands*). While the driver is stopped a suite may launch its own cog here too, behind `cogFreeForLaunch()` and on a `workerStack()` stack (the idle_worker suite parks one, the session suite starts a spinner on the stopped worker's id, the mount and lifecycle suites occupy cogs 2 to 7) |
| 3-7 | The suite's helpers and callers, from `COG_HELPER_BASE`: the multicog and session suites start callers on cogs 3 to 7, the async suite on 3 to 6. Every guarded launch from cog 2 to cog 7 is the suite's own and is paired with the registered stack it runs on. One `prepWorkerStacks()` array holds at most `HELPER_SLOTS` (5) stacks, so a suite whose own cogs span cogs 2 to 7 registers two arrays |
| 6 | Also the write watch's cog in an `RT_WATCH` build, and the cog-0 witness's in an `RT_MEM_WATCH` build; a worker started while it runs with only cogs 0 and 1 besides goes to cog 7 (see the note below) |
| 7 | Reserved for the bus monitor: `COG_BUS_MONITOR`, compiled idle into every suite; only the clock-rate suite arms it (one test), so any other suite's caller may use it; never in `DEBUG_COGS` |

A suite that starts helpers launches helper `idx` with
`cogspin(utils.COG_HELPER_BASE + idx, ...)` behind `cogFreeForLaunch()`.

**Where the worker lands.** The driver starts its worker with NEWCOG, which takes a free cog whose
even/odd partner is running (the lowest such), and otherwise the lowest free cog. With cogs 0 and 1
running that is cog 2, `COG_WORKER`. A cog a build starts by number before the worker can move it:
the bus monitor armed on cog 7 moves it to cog 6 (the multihandle suite's recorder build, which
starts the recorder on cog 7, finds the worker by observation), and a cog on 6 with only 0 and 1 besides moves it to cog 7; any set with cog 3 running
keeps it on cog 2. So no test reads `COG_WORKER` as the worker's cog, with two exceptions that read it as
a cog number and not as a claim: a suite that launches its own cog onto cog 2 while the driver is stopped, and the
multicog suite's start-race test, whose five callers hold cogs 3 to 7 so that cog 2 is the only cog the worker can
take. A suite calls `utils.markCogsBeforeWorker()` on the line before a `mount()`, `initCardOnly()` or `start()` that
starts the worker, and `utils.recordWorkerCog()` on the line after it; each pair records afresh, so the latest start wins,
and every restart after a `stop()` that a later check depends on is bracketed the same way. The one cog that appeared is the
worker's, and `utils.workerCog()` reads it (-1 when none appeared and no recorded worker still runs, or several appeared,
after a `WORKER COG: not identified` line, which fails every check of the worker's cog). The mark waits, for at most 2 s,
until cog 0 has started the cog-0 witness of an `RT_MEM_WATCH` build, so the witness does not appear as a second cog.
`utils.workerRunning()` is `cogchk()` of the recorded cog, 0 when none is recorded, and the hang signature's `worker_cog=`
reads it too (`running`, `stopped` or `unknown`). To show that a refused call started no worker, mark before it and read
`utils.cogsStartedSinceMark()` after it: the mask of cogs that appeared, 0 when none did. `utils.stopStartedWorker(mask)`
settles such a call: TRUE for 0, else a line and each cog of the mask stopped by its number.

**Why `stop()` is required and scored.** `unmount()` releases the filesystem, but only `stop()`
stops the worker cog, returns the driver's two hardware locks and hands the card back idle with
its pins floated. It returns the final unmount's failure when there is one, else the hand-back's
status (`lastHandBackStatus()` reads the same value afterwards). It is the last chance buffered
data has to reach the card. A suite that never calls it leaves the worker running and the locks
allocated.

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
`unmount()` returns E_NOT_MOUNTED exactly when no worker is running, so the body reads `utils.workerRunning()`
just before the closing `unmount()` and expects SUCCESS when a worker runs and E_NOT_MOUNTED when none does (a mount
refused before a worker started leaves none). `stop()` is expected to return SUCCESS on nearly every path: the driver's
`stop()` documentation gives SUCCESS when no driver was running and, for the stop that ran, the final unmount's
failure or else the hand-back's status, which is SUCCESS once the closing `unmount()` has run and the card is handed
back idle. (The lifecycle suite holds `lastHandBackStatus()` against the status `stop()` returned; the standard
closing test does not read it.) It gives E_NOT_MOUNTED only for a worker that was
running before the closing `unmount()` and is gone by the time `stop()` is called (stopped some other way, a COGSTOP or
a COGINIT over its cog). So the body reads `bWorkerNow := utils.workerRunning() <> 0` immediately before `stop()`
and expects `(bWorkerRuns AND NOT bWorkerNow) ? sd.E_NOT_MOUNTED : sd.SUCCESS`: a worker that ran before `unmount()`
and is still there stops cleanly, and one that never ran leaves nothing to stop. The expected value never comes from
the status under test. Both checks are made on every path, so the refused mount is scored once, by `requireSetup()`. A
worker that died mid-run is caught here, as the E_NOT_MOUNTED it earns, only when it was running before the closing
`unmount()`; the suite's own tests and the worker-cog check catch it earlier. A suite that stops the driver mid-run for
its own purposes starts it again (`mount()` or `initCardOnly()`) before `runTests()` returns.

**Key Functions:**
| Function | Purpose |
|----------|---------|
| `markCogsBeforeWorker()` | Read the cogs running, on the line before a `mount()`, `initCardOnly()` or `start()` that may start the worker; in an `RT_MEM_WATCH` build it first waits (at most 2 s) for cog 0's witness launch |
| `recordWorkerCog()` | On the line after that call: record the one cog that appeared as the worker's (the latest pair wins); -1 and a `WORKER COG: not identified` line when none or several appeared and no recorded worker runs |
| `workerCog()`, `workerRunning()`, `workerStopped()` | The recorded worker cog (-1 when none); `cogchk()` of it, for a check that expects the worker running (0 when none is recorded); and TRUE only when a cog is recorded and stopped, for a check that expects it stopped (with none recorded it prints a line and returns FALSE, so that check fails) |
| `noWorkerRunning()` | TRUE when no cog runs outside the cogs running at the run's first `markCogsBeforeWorker()` and the cogs the suite registered through `cogFreeForLaunch()`; it sees a worker that was already running before a mark, which `cogsStartedSinceMark()` cannot. It gates the raw writes of the no-worker tests |
| `cogsStartedSinceMark()`, `stopStartedWorker(mask)` | The mask of cogs that appeared since the mark (0 = none), for showing a refused call started no worker; and the settle of such a call: TRUE for 0, else each cog of the mask is stopped by its number |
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
| `requireSetup(condition, pLabel)` | Require a setup step: on FALSE it records one named failing test and returns FALSE, and a gate's caller skips the work that depends on it. The condition is TRUE or FALSE, never a bare status. A setup that failed is a failure, never a NOT RUN |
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

**Worker Stack Guard Helpers (v2.0.0+):**
| Function | Purpose |
|----------|---------|
| `prepWorkerStacks(pStacks, nWorkers, nLongs)` | Fill each launched-worker stack with the measurement sentinel and write the guard long that follows it; call once, before the first launch |
| `workerStack(pStacks, idx, nLongs)` | The guarded base address for worker `idx`'s stack, to pass as `cogspin()`'s stack argument. It is also how the framework pairs a launch with its stack: every cog from cog 2 up cleared by `cogFreeForLaunch()` must be started on a base handed out here, from a registered array, or the totals fail with `HELPER STACKS NOT REGISTERED`. A launch that skips the guard is in no stack check; it is caught only if it is still running at the totals, or scores |
| `reportWorkerStacks(pStacks, nWorkers, nLongs)` | One line per launched-worker stack -- high-water depth and guard verdict; call before `ShowTestEndCounts()`, after the last worker has been reaped or joined |
| `noteLeftRunning(cogNum)` | Record that a worker which timed out inside a driver call is being left running; while the cog still runs, a later `cogFreeForLaunch()` onto it is refused and reported as a consequence of that timeout, not scored at the refusal. Call it beside the score of the timeout, before or after it. The record stays until the totals, whatever the cog does after it: there the cog is named, and is not scored only when the run has scored a failure; in a run that scored none the record fails the run once, on a `*  COGS STILL RUNNING:` line if the cog still runs at the totals and a `*  COGS LEFT RUNNING:` line if it has stopped by then; a refused launch onto it changes neither |

The worker-launching suites (`SD_RT_multicog_tests`, `SD_RT_stress_tests` and
`SD_RT_cogcwd_tests` among them) lay their worker stacks back to back in one DAT array using this
framework's stride so a worker that overruns hits its own guard before it reaches the next
stack, the buffers, or the launched-cog table (`SD_RT_async_tests` guards its helper stack
the same way). **Reap semantics changed in v2.0.0:** a worker that has timed out while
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

## The SD Bus Instrument: User's Guide

`isp_bus_monitor.spin2` is a bus instrument for the Propeller 2. One dedicated cog (cog 7) watches the wires of an SD card's SPI bus and keeps a record of what the bus carried. This guide is for a P2 developer who has not used it. The object's own header and the two examples, `SD_bus_recorder_example.spin2` and `SD_bus_logger_example.spin2`, are the authority on every name below; if this guide and the code differ, the code is right.

The object has three build modes. You pick one by a build symbol, and a program holds one mode at a time:

| Mode | Build symbols | What it keeps | Best for |
|---|---|---|---|
| Ring recorder | `BUS_INSTRUMENT` | the newest bus activity, sampled at one byte per two system clocks | "What did the wires carry during this call?" Short windows. |
| One-shot | `BUS_INSTRUMENT` and `BUS_ONESHOT` | one window of samples at one per system clock, reduced to edge events | Measuring an edge-to-edge time at the full sample rate |
| Write logger | `BUS_INSTRUMENT` and `BUS_LOGGER` | one 16-byte record per command the host sends; the data blocks are counted, not kept | "Which sectors did this program change?" Long runs. |

Chapters: [1 What it is](#1-what-the-instrument-is) · [2 How it sees the bus](#2-how-it-sees-the-bus-the-edge-socket) · [3 Your own wiring](#3-your-own-wiring) · [4 Declaring and sizing](#4-declaring-and-sizing) · [5 The memory budget](#5-the-memory-budget) · [6 Recording](#6-recording-with-the-ring) · [7 Freezing on time](#7-freezing-on-time) · [8 Reading a capture on the host](#8-reading-a-ring-capture-on-the-host) · [9 Reading it on the P2](#9-reading-the-ring-on-the-p2) · [10 One-shot](#10-one-shot-capture) · [11 The write logger](#11-the-write-logger) · [12 Triggers and extensions](#12-triggers-and-extensions-what-exists-and-what-does-not) · [13 I2C and 1-Wire](#13-using-the-recorder-on-i2c-and-1-wire) · [14 Errors](#14-errors) · [15 Limits](#15-limits) · [16 Examples](#16-examples)

### 1. What the instrument is

The ring recorder records the four SPI wires between the P2 and an SD card (MISO, MOSI, CS, SCK) on cog 7. It samples with the streamer at one sample per two system clocks and writes samples only while the bus is active; idle time costs a 128-byte margin. After the call you are studying returns, you freeze the recording and print it. The host tools `tools/rec_extract.py` and `tools/cap_decode.py` turn the printout into commands, replies and data.

The write logger uses the same cog differently. It decodes the commands the host sends as they go by and writes one 16-byte record for each. A multi-block write is one record, so a long run fits in a small memory. `tools/log_decode.py` reads the records and lists the sectors the card was sent changes to.

The one-shot samples at one per system clock into a buffer, waits for a bus condition fixed at build time, and reduces the window to a list of change events.

The instrument only reads. It configures no bus pin and drives nothing. A program that declares the object and never arms it starts no cog, configures no pin and takes no lock. When armed it needs cog 7 free, one hardware lock, and a debugger setup that keeps cog 7 out of `DEBUG_COGS`.

Every call returns a status: 0, or a negative `E_` code (chapter 14). Readouts return their value and `E_NOT_FROZEN` before `finish()`. Every `E_` code is below -1, so none is taken for a value.

### 2. How it sees the bus: the Edge socket

This chapter is the worked example the pin rules are taught from.

**The problem.** On the P2 Edge module's card socket the bus is MISO P58, MOSI P59, CS P60 and SCK P61. The driver runs MISO, MOSI and SCK as smart pins. On a smart pin, the pin's own input is the smart pin's event flag, not the wire level, so reading P58, P59 or P61 directly would record status flags, not the wire. CS is plain I/O and its own input is its level, so CS is read directly.

**The observer.** A free pin with smart mode off, whose input selector names a bus pin up to 3 pins away, presents that bus pin's level on its own input. It configures and drives nothing (its DIR stays low). The selector reaches -3 to +3 only. Each of MISO, MOSI and SCK therefore needs a free observer pin within 3 pins of its bus pin.

**One group of 8.** The streamer captures eight consecutive pins whose first pin is a multiple of 8. CS is read on P60, so the group is P56..P63, and every observer must lie in it.

**SCK.** Pins in P56..P63 within 3 of P61 and not bus pins are P62 and P63. P62 is the debugger's transmit pin, so SCK is observed from P63. P63 is the debugger's default receive pin, so the program must move the receive pin: `DEBUG_PIN_RX = 54` in its top-level `CON`. P54 must then be free in your design. The object cannot see the debugger's pins and checks neither.

**The result, which is the default of the object:**

| Signal | Bus pin | Observer | Offset (bus - observer) | Lane (sample bit) |
|---|---|---|---|---|
| MOSI | P59 | P56 | +3 | 0 |
| MISO | P58 | P57 | +1 | 1 |
| CS | P60 | P60, read directly | 0 | 4 |
| SCK | P61 | P63 | -2 | 7 |

Bits 2, 3, 5 and 6 are P58, P59, P61 and P62, which are bus pins and the debug transmitter, so they are masked out of the record. The lane mask is `$93`.

Two points follow. First, the observers and the lanes need not be contiguous: P56 and P57 are adjacent, P63 is not, and the lanes are bits 0, 1, 4 and 7. The capture records all eight pins and a lane map in the recording says which bit is which signal; no host command names the wiring. Second, the route sets only the selector and no input filter, so a routed lane adds no clocks against the direct CS lane.

### 3. Your own wiring

You can move any signal to other pins. Which pins are free is your design and your responsibility: the object depends on nothing outside the group of pins it is handed and cannot see what a board wires to a pin or what a program does with it. The procedure:

1. MISO, MOSI and SCK run smart pins in this driver, so each needs an observer. CS is read directly.
2. The capture group is the 8 pins from `CS & !7`.
3. For each of MISO, MOSI and SCK, list the pins in the group within 3 of its bus pin that are not one of the four bus pins and are free. P62 is not free while the debugger transmits on it. P63 is free only with `DEBUG_PIN_RX` moved.
4. Choose three distinct observers. If a signal has no candidate, see below.
5. Write the eight overrides on the `OBJ` line (chapter 4). `MON_CS` equals `BUS_CS`.
6. `arm()` checks the result and returns `E_PINS` for a wiring the model cannot record. `errorText(rec.E_PINS)` then names the rule and the pins.

**Worked case: the external header** (MISO P18, MOSI P19, CS P20, SCK P21). CS on P20 puts the group at P16..P23. Candidates: MISO P16 or P17; MOSI P16, P17 or P22; SCK P22 or P23. Choosing as on the Edge socket gives MOSI from P16 (+3), MISO from P17 (+1), CS on P20 and SCK from P23 (-2): the Edge arrangement 40 pins lower. The debugger's pins are not involved, so `DEBUG_PIN_RX` does not move.

```spin2
rec : "isp_bus_monitor" | BUS_MISO = SD_MISO, MON_MISO = 17, BUS_MOSI = SD_MOSI, MON_MOSI = 16, BUS_CS = SD_CS, MON_CS = SD_CS, BUS_SCK = SD_SCK, MON_SCK = 23
```

**A wiring that does not fit one group of 8.** Take MISO P6, MOSI P7, CS P8, SCK P9. MISO needs an observer in P0..P7 and SCK one in P8..P15, so no single group holds both. `arm()` refuses it with the group rule. Your choices:

- **Move the card's lines** to a wiring that fits.
- **Use the landed-pad layout.** Wire four free pins of one group to the four bus pins and build with `MON_LANDED_PADS` (export it, or `-D MON_LANDED_PADS`). The capture then reads those four pads as plain pins with no route. They are `PAD_MISO`, `PAD_MOSI`, `PAD_CS` and `PAD_SCK`, by default each 8 below its bus pin (P50..P53 for the Edge socket, group P48..P55), and each may be overridden on the `OBJ` line. A pad must not be its own signal's bus pin. The pad wires touch the bus. This project fitted such wires with series resistors on the Edge socket and found the bus behaviour not acceptable, then moved to the observer model, which touches no bus pin. Whether jumpers, and resistors in them, are usable on your circuit is decided by the circuit you instrument, not by this object.
- **Wait for 16-pin capture,** which is not built (chapter 12).

**The rules, and what `errorText(rec.E_PINS)` says.** `pinCheck()` is public and touches no pin. The first rule broken is the one reported. `%d` below is a pin number or count.

| # | Rule | Text |
|---|---|---|
| 1 | Every bus pin and observer is P0..P63 | `E_PINS: <signal> <bus or observer> pin %d is not P0..P63` |
| 2 | The four bus pins are distinct | `E_PINS: <signal> and <signal> are both on bus pin P%d` |
| 3 | No observer is another signal's bus pin | `E_PINS: <signal> observer P%d is the <signal> bus pin; an observer must be a free pin` |
| 4 | MISO, MOSI, SCK are not read directly | `E_PINS: <signal> is read directly on P%d, but the driver runs it as a smart pin, whose input is not the wire level; give it a free observer within 3 pins` |
| 5 | CS is read directly | `E_PINS: CS observer P%d is not CS bus pin P%d; this version reads CS directly (MON_CS = BUS_CS)` |
| 6 | Each routed observer is within 3 of its bus pin | `E_PINS: <signal> observer P%d is %d pins from its bus pin P%d; an observer reaches 3 pins` |
| 7 | No route crosses P31/P32 | `E_PINS: <signal> observer P%d and bus pin P%d are on opposite sides of P31/P32, which is not supported` |
| 8 | The four observers are distinct | `E_PINS: <signal> and <signal> share observer P%d; each signal needs its own lane` |
| 9 | All four lanes lie in the CS lane's group of 8 | `E_PINS: <signal> observer P%d is outside P%d..P%d, the group of the CS lane; all four lanes must lie in one group of 8` |
| 10 | Landed-pad build only: no pad is its own signal's bus pin | `E_PINS: <signal> pad P%d is the <signal> bus pin itself, which the driver runs as a smart pin; a pad is a different pin, wired to the bus pin` |

A landed-pad build applies rules 1, 2, 3, 10, 8 and 9. The write logger has its own rules 11 to 16 (chapter 11).

**What the object does not check:** that an observer is free, that a pad is wired to the bus, that no observer is a debugger pin, and that the driver runs CS as plain I/O.

### 4. Declaring and sizing

**Two switch lines.** A program that records defines `BUS_INSTRUMENT` and exports it. Both lines are needed: the pragma carries the symbol to the object and does not define it in your file, and the `#define` does not reach the object.

```spin2
#define BUS_INSTRUMENT
#pragma exportdef BUS_INSTRUMENT
```

A build line `-D BUS_INSTRUMENT` does both. With `BUS_INSTRUMENT` alone you get the ring recorder. Add `BUS_ONESHOT` or `BUS_LOGGER` (defined and exported the same way) for the other modes. `BUS_ONESHOT` and `BUS_LOGGER` cannot be combined with each other. `BUS_LOGGER` without `BUS_INSTRUMENT` stops the build. Without `BUS_INSTRUMENT` the object records nothing and is only declared.

**The `OBJ` line.** Declare the object once:

```spin2
OBJ
    rec : "isp_bus_monitor"                          ' Edge socket, default depth
    rec : "isp_bus_monitor" | MON_DEPTH = 131_072    ' a smaller ring
```

The overrides you may give:

| Override | Meaning | Default |
|---|---|---|
| `BUS_MISO`, `BUS_MOSI`, `BUS_CS`, `BUS_SCK` | the bus pins | 58, 59, 60, 61 |
| `MON_MISO`, `MON_MOSI`, `MON_CS`, `MON_SCK` | each signal's observer | 57, 56, 60, 63 |
| `PAD_MISO`, `PAD_MOSI`, `PAD_CS`, `PAD_SCK` | landed-pad observers | 50, 51, 52, 53 |
| `MON_DEPTH` | bytes of ring (ring), samples (one-shot) | 245,760 |
| `MON_CLKFREQ` | the clock the time constants are computed for | 320,000,000 |
| `LOG_PROTOCOL`, `LOG_RX`, `LOG_CLK_PAD`, `LOG_RX_MISO`, `LOG_DEPTH`, `LOG_KEEP` | the write logger (chapter 11) | 1, 56, 55, -1, 65,536, `$FFFF_FFFF` |

**The one rule of an override:** the name on its left must not also be a constant of the declaring program. That is why the bus pins are `BUS_x` and not `SD_x`: a program that uses the driver names its own pins `SD_MISO`, `SD_MOSI`, `SD_CS` and `SD_SCK`, and those go on the right as values. If you break the rule the compiler stops with "Expected a symbol". `rec.SD_CS` and its siblings are constants of the object for you to read; each is its `BUS_` pin and none is an override.

**The normal pattern** is a conditional `OBJ` line with your own pin constants, and every `rec.` call inside `#ifdef BUS_INSTRUMENT`, so one program builds with and without the instrument. `SD_bus_recorder_example.spin2` is the model. A build line `-D EXAMPLE_NO_RECORDER` leaves the instrument out of that example without an edit.

**Declare it once.** The recording memory is DAT, one copy per compiled image. The compiler shares one image between declarations with an identical override set, and builds a second copy, with its own memory, for a declaration that carries an override another lacks. Every override changes the image. If a program needs different overrides in different builds, write the line twice under `#ifdef` and `#else`, so each build has one declaration.

**`MON_CLKFREQ`.** The recorder's times (the 500 microsecond quiet threshold, the init-clock trigger) are counts of system clocks computed for `MON_CLKFREQ`. A program at another clock should set `MON_CLKFREQ = _CLKFREQ` on the declaration; the object cannot read the top file's `_CLKFREQ`. At 200 MHz without it the quiet time is 800 microseconds.

**What your program must also do:**

- Keep cog 7 out of `DEBUG_COGS`. The capture cog takes no debug interrupt.
- Put every cog that prints through `debug()` in `DEBUG_COGS`. A cog outside the mask prints nothing and raises no error. The object holds no `debug()` format string for the transcript; every line goes through the output method you give it. Its engine refusals do print through `debug()`, on the cog that armed it.
- Move `DEBUG_PIN_RX` off any pin used as an observer (chapter 2).
- Arm from one cog. Two cogs that call `arm()` at the same instant are not arbitrated.

### 5. The memory budget

**Rate and capacity (ring).** One byte per two system clocks while the bus is active: 160 MB/s at 320 MHz, 100 MB/s at 200 MHz. The default 245,760-byte ring holds 491,520 system clocks, 1.536 ms at 320 MHz, of active bus. At 320 MHz and 25 MHz-class SPI the driver clocks a bit in 14 system clocks (22.9 MHz), which is 7 ring bytes a bit. A 512-byte sector is 4,096 bits: 28,672 bytes of ring and about 179 microseconds of clocking, not counting the command and the card's wait before its data.

**Idle is skipped, but not free.** A segment closes after 500 microseconds with no edge on CS or SCK (`REC_QUIET_CLKS`, 160,000 system clocks at the default `MON_CLKFREQ`). The streamer runs on through those 500 microseconds, writing 80,000 bytes of idle past the last edge. The next segment opens 128 bytes (`REC_MARGIN`) past that edge, inside the idle. The idle bytes went round the ring as any bytes do and overwrote its oldest bytes. At another `MON_CLKFREQ` the tail is `MON_CLKFREQ / 4_000` bytes.

**The depth rule.**

- The ring is sure to hold `MON_DEPTH` less one tail and one margin of the bus before the newest segment: 165,632 bytes (1.035 ms of active bus) at the defaults.
- To be sure of N bytes from before the newest segment, `MON_DEPTH` is at least `REC_QUIET_CLKS / 2 + REC_MARGIN + N`, rounded up to a multiple of 64.
- N sectors of data need `80,128 + N * 28,672` bytes at 320 MHz: 108,800 for one, 137,472 for two.
- With `MON_DEPTH` at or below the tail (80,000), every close on silence overwrites the whole ring: only the newest segment survives, and only when the freeze closed it. Such a ring still records a window you freeze while the bus is active.
- `MON_DEPTH` is a multiple of 64, at least 192, and at most 16,383 blocks of 64 (1,048,512 bytes). Otherwise `arm()` returns `E_DEPTH`.

**Memory in the image.** The recording memory is the object's own DAT, `rec.MEMORY_BYTES`, so it is part of your program image and its download:

| Mode | `MEMORY_BYTES` | At the default |
|---|---|---|
| Ring | 32,896 + `MON_DEPTH` (16 notes, 16 control longs, the 2,048-entry segment table of 4 longs, the ring) | 278,656 |
| One-shot | 64 + `MON_DEPTH` rounded up to 4 + 81,920 (20,480 event longs) | 327,744 |
| Logger | 136 + `LOG_DEPTH` (16 notes, 18 control longs, the records) | 65,672 |

The compiler refuses a program that cannot hold it. The headroom is about 500,600 less the program's OBJ and VAR as the compiler's listing reports them, not the hub's full size. `arm()` clears all of the memory; nothing relies on its initial zeros. The download costs about 12 microseconds a byte at 2 Mbaud, so the default ring adds roughly three seconds. That figure is an estimate.

**A program with a large VAR cannot record.** The filesystem check's 256 KB cluster bitmap is the example: even the smallest ring build needs 33,088 bytes (192 + 32,896). To see the bus traffic of such a program, write a small targeted test that makes the same traffic and record that instead.

### 6. Recording with the ring

The calls, in the order of a recording. Make every call from the cog that armed the recording: that cog is the owner.

| Call | What it does |
|---|---|
| `setOutput(@emit)` | Where printed lines go: `emit(pLine)` is called once per line with a zero-terminated line that has no line end. A method of your own or another object's (`@serial.str`) will do. Owner, or any cog while no recording has an owner. `arm()` keeps it. |
| `setCogPrefix(bOn)` | `TRUE` makes each line start `Cog<n>  `. An `emit` that prints through `debug()` gets the prefix from the debugger and leaves this off. An `emit` that writes to any other output **must** turn it on before `arm()`, or the host tools find no recording. |
| `arm(rec.TRIG_CALLER, 0)` | Claim the recording, check pins, depth and trigger, clear the memory, launch cog 7, write the lane map. |
| `trigger()` | Recording starts. This is also the window's start stamp. |
| `mark()` | Move the window's start stamp to now. The window is what `freezeUs()`, `callUs()` and the counts are measured from. |
| `freeze()` | Recording stops as the call returns. |
| `freezeAfter(us)` | Or stop `us` microseconds from now, through a helper cog (chapter 7). |
| `cancelTimed()` | Withdraw an outstanding timed freeze. |
| `finish(msLimit)` | Wait up to `msLimit` ms for cog 7 and work out the readings. Runs once. Prints nothing. |
| `printAll(seq, @"key=value")` | Print the label, the readings and the dump for the host. |
| `stop()` | Give back cog 7, its lock, and the watcher cog. Always safe to call. |
| `adopt()` | Take ownership after the owner's cog has stopped (below). |
| `lastError()`, `lastErrorCog()`, `errorText(code)` | The last refused status, the cog it was returned to, and a status's text. |

**The state machine.** `arm()` takes idle (or finished) to armed, `trigger()` to recording, a freeze to frozen, `finish()` to finished, and `stop()` from any state to idle. `finish()` needs a recording that was triggered. An armed recording that was never triggered is refused with `E_NOT_ARMED` and stands.

**Who may call what.**

- The owner calls everything. Other cogs get `E_NOT_OWNER`.
- `freeze()` from another cog is a watcher's freeze. It is taken only while the recording is recording, sets the engine's freeze flag and stamps the time for the owner to read. At most one cog other than the owner may freeze a recording that way. In any other state it returns `E_NOT_ARMED` and writes nothing.
- `adopt()` moves ownership to the calling cog once the owner's cog has stopped, whatever call that cog was in. It returns `E_OWNER_RUNNING` while the owner runs, and `E_NOT_ARMED` when there is no owner. Use it to finish and print a recording whose cog you stopped. A program started since on that cog's number is taken for the owner: `adopt()` answers `E_OWNER_RUNNING` and that cog's own `stop()` is the way out.
- `stop()` with no owner may be called by any cog.
- `arm()` over a finished recording is the owner's alone; it replaces the recording.

**The example, in full.** `SD_bus_recorder_example.spin2` mounts the card, records one sector read and shuts down. Its core:

```spin2
if rec.setOutput(@emit) == 0
    if rec.arm(rec.TRIG_CALLER, 0) == 0
        rec.trigger()
status := sd.readSectorRaw(0, @sectorBuf)    ' the code under study
rec.freeze()                                 ' as the read returns
rec.finish(1_000)
rec.printAll(1, @"id=example win=READ")
rec.stop()                                   ' whatever happened above
```

The real program checks each status, prints one `ERROR:` line for a call that fails, and ends with `SD bus recorder example: ok` or `ERROR: SD bus recorder example: <n> call(s) failed`, so the headless runner reads a failed run as a failure.

### 7. Freezing on time

`freezeAfter(us)` stamps the window's start now and asks a helper cog to freeze the recording `us` microseconds later. Use it when you cannot call `freeze()` at the right moment, for example when the event is a stall.

You start the helper yourself, because the object depends on no framework:

```spin2
DAT
    watchStack  LONG    0[160]

...
    if rec.arm(rec.TRIG_CALLER, 0) == 0
        watchCog := cogspin(NEWCOG, rec.watcherBody(), @watchStack)
        rec.setWatcher(watchCog)
        rec.trigger()
        rec.freezeAfter(2_000)               ' freeze 2 ms from now
        ' ... run the code under study ...
        rec.freeze()                         ' settles who froze it
```

- **Start the watcher after `arm()`.** `NEWCOG` takes the first free cog, which can be cog 7 before the recorder has launched. Or start it on an explicit cog 1 to 6.
- **Stack.** The object states no stack figure for `watcherBody()`. The project's own crc watcher, which has the same loop shape, uses 160 longs. Size yours with your own stack watermark.
- **`finish()` and `stop()` stop the watcher cog,** so a later recording needs it started and named again.
- **The watcher prints nothing** and so needs no place in `DEBUG_COGS`.
- **The delay.** `freezeAfter` refuses (`E_RANGE`) a negative delay and one over 2^30 system clocks: 3,355,443 microseconds at 320 MHz, 5,368,709 at 200 MHz. Nothing is stamped on a refusal. With no watcher set it stamps the start and returns `E_NO_WATCHER`. A request still outstanding is withdrawn first.
- **Who froze it.** Your own `freeze()`, made as the call under study returns, cancels the timed freeze and waits up to 200 ms for the watcher. If the watcher froze first the recording is `BY_WATCHER` with the watcher's stamp. If it stood down, or did not answer (`E_JOIN_TIMEOUT`), the owner freezes now and the recording is `BY_CALLER`. If you never call `freeze()`, `finish()` freezes it and it reads `BY_END`, and `call_us` is then not a call's duration. `frozenBy()` returns `BY_CALLER`, `BY_WATCHER` or `BY_END` after `finish()`.
- **Precision.** The watcher is a Spin2 poll loop, so the delay is good to some microseconds, plus up to about 16 microseconds at 320 MHz of the recorder's freeze-poll latency.

### 8. Reading a ring capture on the host

**Print.** `printAll(seq, @"key=value ...")` is the label, `printReading`, `printHealth` and `dump` in the order the host needs. If you print a software line of your own about the capture, print it before the label, and make the four calls yourself if you record some other way. The words you pass appear on the label (`id`, `row`, `arm`, `rep`, `win`, `dt_us`, `speed`, `hp`...); the host carries them into its report, and a `hp=<half-period>` word sets the half-period it writes into each segment's header.

**Run the tools** from `tools/`:

```
./run_test.sh ../src/regression-tests/SD_bus_recorder_example.spin2
python3 rec_extract.py logs/<the run's log> -o <a directory>
python3 cap_decode.py <a directory>/<one of the .cap files>
```

`rec_extract.py` reads the recording out of the log, unrolls the ring into time-ordered segments, discards the older segments the ring has since overwritten, writes `<stem>.meta.bin`, `<stem>.ring.bin`, `<stem>.rec.json` and one `<stem>.rec.NNNN.cap` for each segment, and decodes each into SD commands, replies and data. Options: `-o DIR`, `--json`, `--bytes` (every decoded byte). It exits 0 when clean, 1 when a row of the dump is missing from the log (a hole, which it never repairs; a segment touching a hole is not decoded) and 2 when it refuses the recording. The lane map travels in the recording, so no command names the wiring. A recording without a lane map is read only if its base is P48 or P56, with the two layouts this project uses.

**The label and the readings.** The printout starts:

```
REC CAPTURE seq=<n> clk=<clkfreq> hp_init=<n> <your words>
REC READING seq=<n> segs=<n> stage=<n> done=<0|1> frozen_by=<caller|watcher|end> freeze_us=<n> call_us=<n> segs_in_call=<n> guard_joined=<0|1> wrapped=<0|1> ring_dump=<n> w_target=<n>
REC HEALTH seq=<n> guard_changed=0 table_changed=<n> cog7_stack=<0|1> guard_on=0
** REC META #$<bytes>:     the notes, the control block and the closed segments' table entries
** REC RING #$<bytes>:     the ring
```

| Field | Meaning |
|---|---|
| `clk` | the system clock at the dump |
| `hp_init` | the half-period of the 400 kHz card-initialisation clock at that system clock |
| `segs` | segments closed |
| `stage` | the capture cog's stage: 8 quiet, 9 segment open, 10 frozen |
| `done` | 1 when cog 7 reported done within `finish()`'s limit |
| `frozen_by` | `caller`, `watcher` or `end` |
| `freeze_us` | microseconds from the window's start to the freeze |
| `call_us` | microseconds from the window's start to the owner's `freeze()`: the call's duration when `frozen_by` is not `end` |
| `segs_in_call` | segments that opened inside the window; `na` when the recording ran 2^31 system clocks or more (6.7 s at 320 MHz) or the table wrapped inside the window |
| `guard_joined` | 1 when the window began inside a segment already open; `na` as above |
| `wrapped` | 1 when the streamer wrote past the ring's end, with samples or with a closing tail of idle, so the oldest bytes are overwritten |
| `ring_dump` | bytes of ring printed: all of it when wrapped, else up to the newest segment's last edge plus margin |
| `w_target` | a caller's own watcher's target segment, or -1 |
| `table_changed` | table longs past the closed segments that no longer hold their fill; 0 when healthy |
| `cog7_stack` | 1 when cog 7's stack sentinels are intact |
| `guard_changed`, `guard_on` | always 0: the recording memory has no guard band |

`printNoCapture(seq, reason, @tail)` prints a capture that holds no ring in the two forms the host grades as unrecorded: a label whose window is `REFUSED` or `NOT_REACHED`, a line saying why, and a reading that says nothing was dumped. `setAnchors` and `dumpHub` add a `REC HUB` block of hub from `$00000` so the host can compare the program as it ran with its binary.

**What a timestamp means.** CT is the low 32 bits of the system counter and wraps every 2^32 clocks (13.4 s at 320 MHz); times the tools report are modulo that.

### 9. Reading the ring on the P2

For a program that decodes on target. After `finish()`:

| Call | Returns |
|---|---|
| `sampleAt(offset)` | One ring byte, 0..255. The offset is taken modulo the ring. |
| `segments()` | Segments closed so far (valid while recording too). |
| `segment(index, pRec)` | Copies one table entry `{startPtr, startCT, lastPtr, lastCT}` (4 longs). `E_RANGE` for a segment not closed or no longer in the table (it keeps the newest 2,048). |
| `newestWindow(pStart, pLen)` | The ring offset of the oldest sample the newest segment still holds, and how many. Sample k is `sampleAt(start + k)`. |
| `ringBase()`, `ringBytes()`, `tableBase()` | Addresses and size inside the object's DAT. |
| `freezeUs()`, `callUs()`, `segsInWindow()`, `guardJoined()`, `wrapped()`, `ringExtent()`, `metaLength()`, `tableChanged()`, `frozenBy()` | The readings of chapter 8. |
| `stage()`, `isFrozen()`, `stackIntact()`, `stackUsed()` | Live state, valid in any state. |

**The channel bits.** Bit `CH_MISO` of a sample byte is MISO, `CH_MOSI` is MOSI, `CH_CS` is CS and `CH_SCK` is SCK (on the Edge socket 1, 0, 4 and 7). Read the constants, not numbers. The mask of live bits is `CH_MASK`. Every other bit is masked out.

A pointer in the table is an address inside the ring. A segment's data runs from `startPtr` to `lastPtr + 128`, wrapping at the ring's end. Sample k of a segment was taken about 2k system clocks after `startCT`.

### 10. One-shot capture

`BUS_INSTRUMENT` with `BUS_ONESHOT` records one window at one sample per system clock into `MON_DEPTH` bytes (default 245,760: 768 microseconds at 320 MHz), then reduces it to events. It is a build choice and has a smaller API:

| Call | What it does |
|---|---|
| `arm(kind, param)` | `kind` is the one trigger kind your build compiled (below). Any other kind, `TRIG_CALLER` included, returns `E_TRIGGER_NOT_BUILT`. |
| `trigger()` | Releases the capture cog to wait for the compiled bus condition. The window opens on that condition. There is no trigger of the caller's. |
| `finish(msLimit)` | Wait for the window and its reduction. The limit must exceed `DONE_BOUND_MS`, the longest arming wait the build can take, by the capture and reduction time, or you read a timeout where the stage would have said why. |
| `stageReached()` | `STAGE_REDUCED` (5) when the window was taken and reduced; otherwise the stage it stopped at. |
| `eventCount()` | Events written, at most 20,480. |
| `event(index)` | One event: `(sample index << 8) | lanes`, the lanes in the bits `CH_MISO`, `CH_MOSI`, `CH_CS` and `CH_SCK`. `E_RANGE` outside the events written. |
| `sampleAt(index)` | One raw sample, 0 to `MON_DEPTH` - 1. |
| `adopt()`, `stop()`, `stage()`, `ringBase()`, `ringBytes()`, `lastError()`, `lastErrorCog()`, `errorText()` | As the ring. |

A one-shot has no `freeze()`; `stop()` ends it only if its window is already taken, otherwise it stops the cog after 100 ms.

**The trigger a build compiles** (the symbols are exported like `BUS_INSTRUMENT`):

| Build symbols | `arm()` takes | Window opens on |
|---|---|---|
| none of the `ARM_` symbols | `TRIG_CS_FALL_N`, param `CS_ARM_NTH` | the first fall of CS (`ARM_CS2`: the second; `ARM_CS3`: the third) |
| `ARM_AT_BUSY_RELEASE` | `TRIG_BUSY_RELEASE`, param 0 | the end of the busy that follows that fall of CS |
| `ARM_AT_INIT_CLOCKS` | `TRIG_INIT_CLOCKS`, param 0 | the clock burst the driver sends with CS high |
| `ARM_AT_BURST`, or both of the two above | no kind | a condition no kind names; `arm()` refuses every kind |

Stage values you may see: 0 idle, 1 triggered, 2 CS never fell, 3 armed on the CS fall, 4 streamed, 5 reduced, 6 no busy seen, 7 no init clocks seen. `SD_RT_clock_rate_tests` measures SCK with a one-shot; `diagnostic-tests/SD_bus_capture.spin2` is the fuller vehicle.

### 11. The write logger

A `BUS_LOGGER` build runs cog 7 as a decoder of the commands the host sends the card. It keeps one 16-byte record for each command, with its argument and CRC byte, how its transaction ended, and for a data command the count of blocks it sent and a fold of their CRC16s. It keeps none of the data. It answers "which blocks did this program change, by which command". What it logs is what the host **sent**: without a MISO receiver, "changed" means "sent in full", not "the card accepted it".

**How it sees the bus.** One smart pin, `LOG_RX`, runs synchronous receive: its A input reads MOSI (`BUS_MOSI`) and its B input reads SCK on `LOG_CLK_PAD`. Each input reaches only 3 pins either way. It delivers each byte the host clocks out. CS is read directly. There is no group-of-8 rule: the logger reads smart pins one by one and samples no group. It configures `LOG_RX` alone and never a bus pin or the pad. The receiver samples just before the clock edge (the register's pre-edge setting). The driver's MOSI changes two system clocks after it registers SCK, so SCK must reach the receiver within about two system clocks of reaching the card. A wire that delays SCK more than that makes the receiver read the next bit.

**Placement rule, for any wiring.**

1. The receiver is a free pin within 3 of the data pin (MOSI) and within 3 of the clock pin it reads. It is not one of the four bus pins.
2. The clock pin it reads is `BUS_SCK` if the receiver reaches it. Otherwise it is a free pin wired to SCK, within 3 of the receiver, named `LOG_CLK_PAD`.
3. CS is read directly.
4. Receiver, pad and a possible MISO receiver are different pins on one side of P31/P32.

**Set-up 1: SD on the P2 Edge socket, with one jumper.**

A receiver for MOSI (P59) and SCK (P61) must lie within 3 of both, which is P58..P62. P58, P59 and P60 are bus pins the driver runs; P61 is SCK; P62 is the debugger's transmit pin. No free receiver pin exists, and a sync-receive input reaches only +-3 pins. So bring SCK to a pin the receiver can reach:

```
   P61 (SCK) --[100 ohm]-- jumper ----------- P55   (LOG_CLK_PAD, a plain input)
                                              P56   (LOG_RX: A = P59, +3; B = P55, -1)
```

- Fit one jumper from SCK P61 to P55, with a 100 ohm resistor at the P61 end. **Fit it with the power off.**
- The receiver is P56: A is P59 (+3), B is P55 (-1).
- Leave P55 as a plain input: smart mode off, DIR low, which is its state after reset. The logger never configures P55.
- P56 and P55 must be free in your design. The receiver drives nothing: in this smart-pin mode with its output mode off, the output is disabled whatever DIR is. The default pins are these, so the declaration names no pin:

```spin2
log : "isp_bus_monitor" | LOG_DEPTH = 65_536
```

- The debugger's pins are not used, so `DEBUG_PIN_RX` stays where it is.
- **The jumper is a stub on the SCK line and touches the bus.** This project has found jumpers on this bus troublesome before. Whether the stub with its resistor is acceptable, and whether it keeps the skew under about two system clocks, is not yet measured on hardware for this logger. If the skew limit is exceeded the receiver reads the wrong bit, the frames fail their CRC7, and the decoder reports LOST records.
- If a jumper is missing, the receiver never sees a clock: the record count stays 0 and `log_decode.py` prints `NO CLOCK SEEN: check the receiver and the clock pad`.
- On the P2-EC32MB module, P56 and P57 are the PSRAM's clock and chip enable, so the Edge defaults do not apply. Use the placement rule with pins your module leaves free.

**Set-up 2: SPI flash on the P2 Edge, no jumper.**

On the Edge the module's SPI flash is wired to CLK P60, DI P59, CS P61. A receiver on P57 reaches the data pin P59 (+2) and the clock P60 (+3) directly, so no pad and no jumper is needed, with CS read directly on P61:

```spin2
log : "isp_bus_monitor" | LOG_PROTOCOL = 2, LOG_RX = 57, LOG_CLK_PAD = 60, BUS_CS = 61, BUS_SCK = 60, BUS_MOSI = 59, BUS_MISO = 58
```

The placement is certified by the flash driver's own testing, not by this project. **This build does not decode flash:** `LOG_PROTOCOL` 2 is reserved, and `arm()` returns `E_PROTOCOL` for any value but 1 until a flash decoder is compiled in. No pin can receive the flash's DO on the stock Edge: the pins within 3 of P58 and P60 are bus pins, P57 (taken) and P56, which reaches P60 only at +4. A MISO receiver is not built either (below).

**Set-up 3: your own wiring.** Apply the placement rule:

1. Pick `LOG_RX`: a free pin within 3 of `BUS_MOSI`. Try each in turn for one that also reaches SCK.
2. If it reaches `BUS_SCK`, set `LOG_CLK_PAD = BUS_SCK` and wire nothing.
3. If not, wire a jumper from SCK to a free pad pin within 3 of `LOG_RX`, and name it `LOG_CLK_PAD`.
4. Override `LOG_RX`, `LOG_CLK_PAD` and, if the card is elsewhere, `BUS_MISO`, `BUS_MOSI`, `BUS_CS`, `BUS_SCK` on the declaration.
5. `arm()` checks them. A wiring the logger cannot use returns `E_PINS`.

For the external header (MISO P18, MOSI P19, CS P20, SCK P21): a receiver on P22 is 3 pins from MOSI (P19) and 1 pin from SCK (P21), so `LOG_RX = 22, LOG_CLK_PAD = 21` (the clock pad is SCK itself) and no jumper is needed. P22 must be free in your design:

```spin2
log : "isp_bus_monitor" | LOG_RX = 22, LOG_CLK_PAD = 21, BUS_MISO = SD_MISO, BUS_MOSI = SD_MOSI, BUS_CS = SD_CS, BUS_SCK = SD_SCK
```

The logger has six pin rules of its own, 11 to 16, after rules 1 and 2 above; a clock pad may be `BUS_SCK` itself or a pin that is no bus signal's:

| # | Rule | Text of `errorText(rec.E_PINS)` |
|---|---|---|
| 1, 2 | As the ring: every pin is P0..P63 (the MISO receiver may be -1); the four bus pins are distinct | as chapter 3 |
| 11 | No receiver is a bus pin; the clock pad is `BUS_SCK` or no bus pin | `E_PINS: receiver P%d is the <signal> bus pin; a receiver must be a free pin` (a pad: `E_PINS: clock pad P%d is the <signal> bus pin; the clock is read on BUS_SCK itself or on a free pin wired to it`) |
| 12 | The receiver is within 3 of its data pin | `E_PINS: <signal> receiver P%d is %d pins from its data pin P%d; a receiver reaches 3 pins` |
| 13 | The receiver is within 3 of the clock pad | `E_PINS: <signal> receiver P%d is %d pins from the clock it reads, P%d; a receiver reaches 3 pins; wire SCK to a free pin within 3 of the receiver and name it LOG_CLK_PAD` |
| 14 | No route crosses P31/P32 | `E_PINS: <signal> receiver P%d and P%d are on opposite sides of P31/P32, which is not supported` |
| 15 | Receivers and pad are different pins | `E_PINS: <name> and <name> are both on P%d` |
| 16 | `LOG_RX_MISO` is -1 | `E_PINS: LOG_RX_MISO is P%d, but this build has no MISO receiver; set LOG_RX_MISO = -1` |

`arm()` checks in this order: `LOG_PROTOCOL` (`E_PROTOCOL`), the pins (`E_PINS`), `LOG_DEPTH` (`E_DEPTH`), the trigger. `logPinCheck()` is public and touches no pin. The logger does not check that the receiver and pad are free, that the pad is really wired to SCK, that no receiver is a debugger pin, or that the driver runs CS as plain I/O.

**Declaring and sizing.** `LOG_DEPTH` is bytes of record memory: a multiple of 64, at least 64, 16 bytes a record. The default 65,536 holds 4,096 records. A CMD25 of any length is one record, so depth counts commands, not data. A full memory stops writing and counts the records it could not keep (`overflow()`). `LOG_KEEP` is one long: bit g keeps the records of opcodes 8g..8g+7. Opcodes 0..63 are commands and 64..127 application commands after CMD55, so bits 0..15 are used and 16..31 are not. A dropped command sets a flag on the next CMD or LOST record. The ring and the one-shot cannot share a build with the logger. Declare it once.

**Logging.** The calls are the ring's `setOutput`, `setCogPrefix`, `arm(rec.TRIG_CALLER, 0)`, `trigger()`, `freeze()`, `finish()`, `printAll`, `stop()`, `adopt()`, plus `note(tag)`, which puts a NOTE record with your tag in its place among the commands (owner only, while logging; `E_JOIN_TIMEOUT` if the cog has not taken it within 200 ms, which happens only while CS is held low that long). There are no `mark`, `freezeAfter`, segment or ring calls. The readings are `records()`, `overflow()`, `runts()`, `losts()`, `record(index, pRec)`, which copies one record's four longs, and `stage()`, where the logger's cog stands: 0 armed and not yet triggered, 8 (`STAGE_LOG_WAIT`) triggered and waiting for CS to be high to start the receiver, 9 (`STAGE_LOG_RUN`) decoding, 10 (`STAGE_LOG_FROZEN`) frozen. The cog is `CAPTURE_COG` (cog 7).

**Checking the set-up before trusting a log.** A log with no records can mean a missing wire, a receiver that saw no clock, or a cog that is not running. Three readings tell them apart, in this order:

1. **The wire.** With the pins in your program's hands and CS high, drive SCK high, low, then high again, and read `LOG_CLK_PAD` after each step (`pinread`). A jumper that conducts reads 1, 0, 1. On the P2 Edge, P61 (SCK) is also the SPI flash's chip select and P60 (CS) its clock: drive P60 high first and do not move it while you move P61, so the flash sees its select fall and rise with no clock, which is no command. `RT_apparatus_logger.spin2`'s `wireCheck()` is this check.
2. **The cog.** A couple of milliseconds after `trigger()`, `stage()` should read 9 with `cogchk(log.CAPTURE_COG)` TRUE. Stage 10 before your program called `freeze()` means the cog stopped logging on its own: report it as a defect of the logger. `RT_apparatus_logger.spin2`'s `showState()` prints both.
3. **The service.** `note()` returns `E_JOIN_TIMEOUT` only while CS is held low for 200 ms or the cog is not decoding; with CS high, read `stage()` at the first failure.

With the wire reading 1, 0, 1 and the cog at stage 9, a record count of 0 means the receiver decoded no frame: check `LOG_RX`, `BUS_MOSI` and `LOG_CLK_PAD` against the placement rule.

```spin2
log.setOutput(@emit)
log.arm(log.TRIG_CALLER, 0)
log.trigger()
sd.writeSectorRaw(sector, @buf)            ' the code under study
log.freeze()
log.finish(1_000)
debug("EXPECT WRITE sector ", udec_(sector), " (1)")
log.printAll(1, @"id=example win=WRITE")
log.stop()
```

`SD_bus_logger_example.spin2` is this program. It starts the card with `initCardOnly()` (no filesystem), reads the card's last sector and writes the same bytes back, so it changes no byte on the card.

**Reading the result.** The logger prints:

```
LOG CAPTURE seq=<n> clk=<clkfreq> proto=SD rx=<n> data=<n> clkpad=<n> cs=<n> rxmiso=<n> depth=<n> <your words>
LOG READING seq=<n> records=<n> overflow=<n> runts=<n> losts=<n> stage=<n> done=<0|1> frozen_by=<caller|watcher|end> epoch=<n>
** LOG META #$<bytes>:      the notes and the control block
** LOG RECORDS #$<bytes>:   the records written
```

`runts` counts falls of CS that completed no byte before CS rose. `losts` counts LOST frames decoded, written or not. `epoch` counts wraps of the system counter's low long since the trigger. `stage` is 10 when frozen.

Run `tools/log_decode.py` on the log:

```
python3 log_decode.py logs/<the run's log>
python3 log_decode.py logs/<the run's log> --changed-only
python3 log_decode.py logs/<the run's log> --byte-addressed --json
```

`--byte-addressed` is for SDSC cards, which are sent byte addresses; it divides by 512. `--no-merge` keeps one WRITE entry per command. `--json` is machine-readable. Exit codes: 0 clean; 1 a hole, an incomplete capture, no clock seen or a suspect entry; 2 refused.

**The records you get.** One line per record, then the lists. The form (values here are illustrative):

```
#0 t=+0.000000ms CMD13 SEND_STATUS arg=$0000_0000 crc7=ok
#1 t=+0.021438ms CMD24 WRITE_BLOCK arg=$0003_A7FF sector 239615 x1 end=SINGLE_DONE fold=$5C2E crc7=ok

CHANGED (complete: overflow=0 losts=0)
  WRITE    sector  239615         (1)    CMD24 #1   crc16=$5C2E
SUSPECT
  (none)
NOT CHANGED
  (none)
```

| Field | Meaning |
|---|---|
| `#n` | the record's number, in write order |
| `t=` | time from the first record, in milliseconds when the label's `clk` is known, otherwise in system clocks |
| `CMDnn`, `ACMDnn` | the command, with its name when known; an application command is one that followed CMD55 |
| `arg=` | the argument as sent |
| `sector n` | on CMD24, CMD25, CMD32, CMD33: the argument as a sector number |
| `xN` | complete data blocks counted (data commands) |
| `end=` | how it ended: `SINGLE_DONE`, `$FD` (the Stop Tran token), `CS_RISE`, `NEXT_CMD`, `FREEZE`; a command that takes no data prints nothing |
| `fold=` | the fold of the blocks' CRC16s: one block's CRC16, or for several blocks each CRC16 folded in by rotating the fold left one bit within 16 bits and XOR-ing |
| `crc7=ok` or `BAD` | the host's check of the frame's CRC7 and end bit |
| `realigned`, `partial`, `unexpected`, `blocklen?`, `align?`, `dropped-before` | flags: the start bit was off the receiver's byte boundary; a block was cut by CS or the freeze and not counted; an unexpected byte where a token was awaited; a CMD24 or CMD25 after a CMD16 whose argument was not 512; CS was already low when the receiver came out of reset; `LOG_KEEP` dropped a command before |
| `NOTE tag=n` | a note you posted |
| `LOST at=OP|ARG|CRC|IDLE n=<bits> bytes=<n> raw=$..` | a frame the cog could not decode, where it was lost, and the last four raw bytes |
| `TIME epoch=n` | written before the first record of a new counter epoch, so each record's time is exact |

The CHANGED list says `complete` only when `overflow` and `losts` are both 0, every record row reached the log, and `LOG_KEEP` dropped no group the list reads. **An INCOMPLETE list means the audit failed**: treat it as a failure, not as a shorter list. The list entries are WRITE (CMD24, CMD25), ERASE (a CMD32, CMD33, CMD38 sequence, with only CMD13 between), POSSIBLY (blocks an ACMD23 named that a stopped CMD25 never received), and CMD27, CMD42 and CMD56 entries. A record is believed only when its CRC7 and end bit check, it was framed, and it carries neither the align-risk nor the block-length flag; anything else is listed SUSPECT. NOT CHANGED lists data commands that no data token followed.

**Auditing with the fold.** To prove the card holds what the log says was sent: read each sector range back, compute the CRC16 of each 512-byte block (the SD data-block CRC16), and fold them with the rule above, from 0, block by block in order. The result should equal the record's `fold`. `fold_crc16s()` in `tools/log_decode.py` is the fold. This project has no command that reads the sectors back for you.

**Limits of the logger, as its header states them.** None of the figures is measured on hardware. They are counted from instruction timings.

- **Byte-time coverage.** A byte must be read before the next byte completes. A byte lasts 16 times the driver's SCK half-period in system clocks, and that half-period is at least 4. That is 112 system clocks at the driver's default at 320 MHz (half-period 7), 102 for 25 MHz SCK at 320 MHz, and 64 at a half-period of 4 (a 200 MHz default or 320 MHz high speed).
  - At 112 and 102, every path the decoder takes fits, with margin 68 at 102.
  - At 64, every path the protocol sends fits with a margin of 21 clocks. One fault sequence overruns: a block's last byte or a CMD16 or CMD55, then at once a byte that is not `$FF`, then the LOST record's write. The byte after the LOST write is lost or read with no margin, and a command that follows at once can go unrecorded.
  - Below 64 system clocks to a byte, only the data, idle and argument bytes fit, and nothing here covers it.
- **Silent overrun inside a data block.** The receiver has no overrun flag, and the decoder cannot tell a lost byte from one never sent. A lost byte inside a data block is absorbed by the block's byte count: the block ends one byte late with no flag, no LOST and no `unexpected`, and the CRC16 fold takes the wrong bytes.
- **Resync limit.** After a LOST record the decoder resynchronises on the first raw `$FF` byte. Inside a write's data block that can be a data byte, and the byte after it is then taken as a frame's start. The frame's transmission bit and end bit must still be 1, and only the host's CRC7 check stops a false CMD record. This needs a LOST record first, and no guard is kept: a run of `$FF` bytes of any length is also ordinary data.
- **Sampling condition.** The jumper's skew and the pad delay between SCK at the sender and at the pad must stay under about two system clocks, or the receiver reads the next bit.
- **CS glitches.** A CS that rises and falls again so quickly that CS is already low when the receiver comes out of its reset at the rise gives `align?` on the next transaction's records. The frame is still found in software. The header gives no figure for how short that gap is.
- **Block length on SDSC.** A CMD42's block is the last CMD16 argument; CMD24 and CMD25 are taken as 512 bytes, and a CMD24 or CMD25 after a CMD16 of another length is flagged `blocklen?`.
- **What it logs.** The host's commands. Whether the card took a block is on MISO, which no build reads.

**Not built.** A MISO receiver (`LOG_RX_MISO` must be -1; any other value is refused by rule 16), a flash decoder, and any protocol but SD.

### 12. Triggers and extensions: what exists and what does not

Each item is marked **AVAILABLE** (the code has it today), **PLANNED** (for 2.0) or **POSSIBLE WITH WORK** (not planned; a sentence on what it would take). A trigger will be described as one record: kind, parameters, count, holdoff, position.

**AVAILABLE**

| Item | Where | Note |
|---|---|---|
| Caller trigger: `arm(TRIG_CALLER, 0)` then `trigger()` | ring, logger | Recording starts when you say so. |
| Mark: `mark()` | ring | Moves the window's start stamp. Records nothing. |
| Caller freeze: `freeze()` | ring, logger | Stops the recording as a call returns. |
| Timed freeze: `freezeAfter(us)` with a watcher cog | ring | Chapter 7. |
| End freeze: `finish()` | ring, logger | Freezes a recording nobody froze; reads `BY_END`. |
| CS fall N (1, 2 or 3 by `ARM_CS2`, `ARM_CS3`) | one-shot | Compiled in. |
| Busy release (`ARM_AT_BUSY_RELEASE`) | one-shot | Compiled in. |
| Init clocks (`ARM_AT_INIT_CLOCKS`) | one-shot | Compiled in. |
| Write logger | logger | Chapter 11. |
| Structural freeze by your own watcher | ring | You freeze on the bus's shape (flush, Nth segment, long segment) using `segments()`, `stage()` and `freeze()` from another cog. |

**PLANNED for 2.0**

| Item | What it takes |
|---|---|
| Burst watcher: Nth burst, a burst open longer than T, the end of a burst longer than T | Counters and a timer in the capture cog's segment loop, which has no spare registers, so it needs the loop re-audited. |
| Idle timeout | A deadline test in the quiet loop, with the same register limit. |
| Trigger position as one "stop D microseconds after the event" setting on every event | One deadline field in the control block that every event uses. Today the timed freeze runs through a watcher cog; a deadline compare inside the capture cog needs registers its loops do not have free. |
| Count and holdoff on every trigger | Counters in the capture cog and the same control-block fields for every kind. |
| A trigger pin and any-cog triggering | A pin event for the trigger and a control-block flag any cog may set. |
| Generic lane naming, with the SD socket as a preset | Lane names and signal roles in the lane map word the host reads, instead of the SPI four. |
| A runtime sample-rate setting | Only if analysis shows the burst bookkeeping (segment margin, quiet threshold, position arithmetic) holds at other rates; the rate is a compiled constant today. |

**POSSIBLE WITH WORK**

| Item | What it would take |
|---|---|
| Pattern match and edge triggers at run time | P2 pin-pattern events set in the one-shot cog at run time instead of compiled in. |
| Pulse width | A width counter in the capture loop and a compare event. |
| Protocol triggers in the logger (command, sector, R1, data response) | Decoder room in the logger's cog image, and the MISO receiver for R1 and the data response. |
| Sequence triggers | A small state machine over the other events. |
| Segmented capture | Several windows in one memory with a table of their starts. |
| 16- or 32-pin capture | A wider streamer mode and a lane-map word for wider samples; halves or quarters the ring's byte rate. |
| Logger protocols for SPI flash | A flash decoder in the cog image and an opcode table in the host decoder; the pin placement is already known (chapter 11). |
| Logger protocol for I2C | The same sync-receive pin clocked by SCL, START and STOP detected by a pin-pattern event, and 9-bit frames. |
| Logger protocol for 1-Wire | Pulse-width timing and no clock, so the sync-receive pin does not apply. |
| Exports, such as VCD for PulseView | A host converter from the `.cap` files and the lane map. Later. |

### 13. Using the recorder on I2C and 1-Wire

The ring recorder samples eight pins of one group regardless of protocol, and it only reads, so observing does not disturb the open-drain pull-ups of an I2C or 1-Wire line. What is specific to SPI today:

| What | Where it shows | What changing it takes |
|---|---|---|
| Signal names (MISO, MOSI, CS, SCK) and four lanes | the `BUS_` and `MON_` overrides, the pin rules and the lane map | Generic lane naming (planned). Until then you give each protocol line to one of the four signals. |
| Sample rate fixed at one per two system clocks (160 MB/s at 320 MHz) | the ring's depth in time | A runtime rate (planned, if analysis allows). While a segment is open the ring fills at the same byte rate whatever the bus speed, so a slow bus gets less time in the ring. |
| Quiet threshold of 500 microseconds | when a segment closes | A compiled constant (`REC_QUIET_CLKS`). A line quiet for longer closes the segment. |
| Segments open only on a CS or SCK edge | which activity is recorded | Edge triggers on any lane (possible with work). |
| Host decoder reads SPI/SD only; the logger is SD only | `cap_decode.py`, `log_decode.py` | A decoder per protocol. The ring's `.ring.bin` and `sampleAt()` give you the raw samples for your own. |

**If you try it anyway.** These notes follow from reading the code and have not been run. Name the lines by role:

- Give the clock line (I2C SCL) to the SCK signal and the data line (SDA) to a routed signal (MOSI). SCL edges then open segments.
- A START or STOP is a data-line edge while the clock is high, with no clock edge ahead of it, so a segment opens only at the next SCL edge and misses the condition. Giving SDA to the CS signal, which the capture reads directly, makes its edges open segments. Then the pin must be one the capture can read directly: plain I/O, not a smart pin.
- The unused signals still need distinct pins and distinct observers inside the group (rules 2, 3 and 8).
- 1-Wire has no clock. Give the data line to the CS signal so its edges open segments, and decode the pulse widths from the raw samples. At 160 MS/s the width resolution is 12.5 nanoseconds. A 1-Wire reset pulse is 480 microseconds or more, close to the 500 microsecond quiet threshold, so a segment can close inside the reset sequence.
- The ring holds 1.5 ms of active bus. At 100 kHz I2C a byte of nine bits is about 90 microseconds, so the default ring holds about 16 bytes.

### 14. Errors

Every code lies below -1. `errorText(code)` returns the text. `lastError()` is the most recent refused status of any call to any cog, and `lastErrorCog()` the cog it was returned to.

| Code | Name | When | Text |
|---|---|---|---|
| -201 | `E_ARMED` | `arm()` while a recording is armed, recording or frozen, the cog is launched, or another cog is arming | `E_ARMED: a recording is already armed, recording or frozen, the capture cog is launched, or another cog is arming` |
| -202 | `E_NOT_ARMED` | a call in the wrong state; `adopt()` with no owner | `E_NOT_ARMED: the recording is not in the state the call needs: trigger() needs an armed one; mark(), freeze() and freezeAfter() one that is recording; finish() one that was triggered` |
| -203 | `E_NOT_FROZEN` | a readout or print before `finish()` | `E_NOT_FROZEN: the readouts and the print calls are valid only after finish()` |
| -204 | `E_NOT_OWNER` | an owner's call from another cog | `E_NOT_OWNER: the call came from a cog that does not own the recording` |
| -205 | `E_OWNER_RUNNING` | `adopt()` while the owner's cog runs | `E_OWNER_RUNNING: adopt() needs the owner's cog to have stopped` |
| -206 | `E_FINISHED` | `finish()` after a finish has begun | `E_FINISHED: finish() has already begun for this recording` |
| -207 | `E_PINS` | the pins break a rule (chapters 3 and 11) | the rule's text, or `E_PINS: the pins break a rule of the pin model` |
| -208 | `E_DEPTH` | the depth is not one the build takes | ring: `E_DEPTH: MON_DEPTH must be a multiple of 64, at least 192 and at most 16_383 blocks of 64`; logger: `E_DEPTH: LOG_DEPTH must be a multiple of 64 and at least 64`; one-shot: `E_DEPTH: MON_DEPTH must be at least 1` |
| -209 | `E_TRIGGER_NOT_BUILT` | `arm()` with a trigger the build did not compile | ring: `...the ring records from trigger() and takes TRIG_CALLER alone`; logger: `...the logger decodes from trigger() and takes TRIG_CALLER alone`; one-shot: `...a one-shot takes only the bus condition its capture cog was built with, and has no TRIG_CALLER` (each begins `E_TRIGGER_NOT_BUILT: this build does not compile the trigger asked for: `) |
| -210 | `E_NO_OUTPUT` | a print with no output method set | `E_NO_OUTPUT: no output method is set (setOutput())` |
| -211 | `E_NO_WATCHER` | `freezeAfter()` with no watcher cog set | `E_NO_WATCHER: no watcher cog is set (setWatcher()); the window's start is stamped, and freeze() freezes as its call returns` |
| -212 | `E_RANGE` | a value out of range: a delay, a segment or record index, an event index | `E_RANGE: a value is outside the range the call takes` |
| -213 | `E_JOIN_TIMEOUT` | the watcher did not answer in 200 ms; or `note()` was not taken in 200 ms | `E_JOIN_TIMEOUT: the watcher did not answer in time, and the owner froze the recording` |
| -214 | `E_ENGINE_REFUSED` | the engine refused the launch: cog 7 busy, no lock free, or a cog that did not take its lock | `E_ENGINE_REFUSED: the engine refused the launch; its own line, printed on the arming cog, says why` |
| -215 | `E_NOT_DONE` | `finish()`: cog 7 did not report done inside the limit; it is stopped and the recording is given up | `E_NOT_DONE: the capture cog did not report done within finish()'s limit; it was stopped, and the recording is given up` |
| -216 | `E_PROTOCOL` | logger only: `LOG_PROTOCOL` is not 1 | `E_PROTOCOL: LOG_PROTOCOL must be 1 (SD) in this build; 2 (flash) has no decoder here` |

A refusal by the pins, the depth or the trigger changes nothing: an owner keeps its finished recording. A refusal inside the engine returns `E_ENGINE_REFUSED` after the memory was cleared and leaves the recording idle with no owner. `finish()` returning `E_NOT_DONE` leaves the same: nothing is presented as a capture.

### 15. Limits

- **One group of 8 pins.** The ring and the one-shot capture one group of 8; 16- and 32-pin capture is not built.
- **CS is read directly.** `MON_CS` must equal `BUS_CS`.
- **Cog 7 and a lock.** One hardware lock per launch; refused with none free. Keep cog 7 out of `DEBUG_COGS`.
- **Segments open only on a CS or SCK edge.** A change on MOSI or MISO alone opens nothing. A card's busy release on MISO with no clock running is recorded only inside an open segment.
- **Blind time at a segment's opening.** The first sample is taken 16 to 29 system clocks after the opening edge, and about 47 on the one pass in 511 that also reads the freeze flag. That is one to two SCK periods at 25 MHz.
- **Blind time at a close.** About 150 system clocks. An edge in that time opens the next segment that much later.
- **The quiet time** is fixed in system clocks (500 microseconds at `MON_CLKFREQ`). Freeze while the bus is busy or soon after it.
- **Segment limits.** The table holds 2,048 segments and keeps the newest. A segment takes at least 128 bytes of ring, so the default ring holds at most 1,920 segments, and a ring above 262,144 bytes can hold more than the table keeps.
- **Windows over 2^31 clocks** (6.7 s at 320 MHz) cannot compare their stamps: the counts print `na` and the ring is taken as wrapped.
- **Memory.** `MEMORY_BYTES` of DAT in the image and the download; a program with a large VAR cannot record.
- **Silent print.** A print from a cog outside `DEBUG_COGS` prints nothing and raises no error.
- **One declaration** per program, or an identical override set everywhere.
- **The write logger's limits** are in chapter 11 and none is measured.

### 16. Examples

| Example | What it shows | Where |
|---|---|---|
| Record one read | arm, trigger, freeze at the call's return, `printAll`; the Edge socket, the external header (`-D SD_PINS_EXTERNAL`), a smaller ring (`-D EXAMPLE_SMALL_DEPTH`), and the same program without the recorder (`-D EXAMPLE_NO_RECORDER`) | `src/regression-tests/SD_bus_recorder_example.spin2` |
| Log one write | the logger on the Edge socket with the jumper to P55; a wiring the logger refuses (`-D EXAMPLE_LOG_RX_52`); a four-record memory (`-D EXAMPLE_SMALL_DEPTH`) | `src/regression-tests/SD_bus_logger_example.spin2` |
| Timed freeze with a helper cog | `freezeAfter`, a watcher, the claim between the two freezes | the crc validation suite's own watcher, which has the same loop shape (`SD_RT_crc_validation_tests.spin2`) |
| One-shot measurement | the one-shot build (`BUS_ONESHOT`, `MON_DEPTH`): arm on CS fall N, `trigger`, `finish`, then SCK measured from `eventCount`/`event` and `CH_SCK`; a refusal printed with `errorText` | `SD_RT_clock_rate_tests.spin2`, `armCapture` and `measureCapture` |
| Bus-triggered one-shot | CS fall N and the `ARM_` triggers, through the engine underneath the instrument: the program checks the engine's own buffers, guard and reducer, so it stays on the engine's calls | `diagnostic-tests/SD_bus_capture.spin2` |
| Jumpered pads | the landed-pad layout | `diagnostic-tests/SD_bus_capture.spin2` and the multi-handle suite's recorded build |

**Wiring cases.**

| Case | Observers | Drawn from |
|---|---|---|
| A: the P2 Edge socket | MOSI P56, MISO P57, CS P60 direct, SCK P63 | the object's defaults; the recorder example |
| B: the project's external header | MOSI P16, MISO P17, CS P20 direct, SCK P23 | the recorder example's `-D SD_PINS_EXTERNAL` build |
| C: jumpered pads | four pads wired to the bus pins, read directly | `MON_LANDED_PADS`, `diagnostic-tests/SD_bus_capture.spin2` |
| D: a wiring that fits no group of 8 | none in one group | illustrative only; no program |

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
