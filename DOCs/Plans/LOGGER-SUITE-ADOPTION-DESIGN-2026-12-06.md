# Moving the regression suites onto the SD write logger — design (2026-12-06)

> **WITHDRAWN (2026-12-06), as a plan.** Stephen ruled that the logger audits the media and replaces no regression
> technique: there is no roll-out across the suites. The logger is proposed for a suite only where it is more
> efficient than what that suite uses now, or sees what read-back, fsck and audit, and the transaction capture
> cannot. This document's every-suite plan is therefore not built. Its inventory of the suites (what each writes,
> how each checks it, the build budgets) stays as input to that case-by-case evaluation.

**Revision 1 (2026-12-06).** This is a design. Nothing in it has been built, compiled or run. Every claim about existing
code cites a file and line. A claim marked **(inferred)** comes from reasoning, not from something read. Each number
names its source: a listing line, a transcript line, a grep, or the arithmetic shown beside it. §7 lists what was not
checked, and the Appendix gives the commands behind the numbers.

**The owner's goal (Stephen, 2026-12-06):** *"Let's make sure we are now progressing on testing, on moving each of the
test suites to the new instrument as we test it, then move the next one as we test it ... get the new instrument in use
across our driver regression."*

**What this builds on.** The logger as designed (`DOCs/Plans/BUS-WRITE-LOGGER-DESIGN-2026-12-05.md`, "the logger
design") and as built: `src/regression-tests/isp_bus_monitor.spin2` ("the monitor"), its guide chapter
(`src/regression-tests/README.md` §11, lines 1249-1417), the host decoder `tools/log_decode.py`, the example, the card
block `diagnostic-tests/SD_logger_known_writes.spin2` ("known-writes"), and the apparatus probe
`src/regression-tests/apparatus/RT_apparatus_logger.spin2`. The existing pattern for a suite that carries an instrument
build is the multihandle suite's flight-recorder build (`SD_RT_multihandle_tests.spin2:202-232, :388-495, :523-580,
:646-668`).

**Precondition (gate G0).** No suite is migrated on the bench until the logger's own certification has passed: H1-H5 of
the logger design §9.3 (`BUS-WRITE-LOGGER-DESIGN-2026-12-05.md:958-965`). The desk work in §5 can start now. A migrated
suite's first bench run comes only after G0.

---

## 0. The decisions on one page

| # | Decision | Where |
|---|---|---|
| A1 | **"Moved" means three things.** (1) The suite has a `BUS_LOGGER` build. (2) That build logs the whole run, with one NOTE per test that the framework posts. (3) The run fails when the log breaks an invariant (L1-L9) or is incomplete. The verdict comes from a host checker, through the runners' existing exit codes. The suite's own totals do not change. | §1.3, §1.4 |
| A2 | **Staged (option c).** Stage A, for every suite: whole-run invariants, with per-test **allowances** keyed by NOTE windows. Only tests that deliberately break an invariant need an entry. Stage B, only where the suite's subject is write placement or command shape (raw_sector, multiblock, file_write, crc_validation): per-test write classes and exact command lists. The framework posts the windows from day one, so Stage B never edits a suite's skeleton a second time. | §1.2 |
| A3 | **The suite cog owns the log.** It arms the log as the first act of `runSuiteBody()`. Cog 0 calls `adopt()` once the suite cog has stopped, then freezes, finishes, prints and stops the log. The reason: `note()` may be called only by the owner (`isp_bus_monitor.spin2:2640-2642`), and `startTest()` runs on the suite cog. This differs from the recorder pattern, where cog 0 arms before the launch (`SD_RT_multihandle_tests.spin2:523-543`). | §2.3 |
| A4 | **`startTest()` posts the note** through a method pointer that the suite hands to `isp_rt_utilities`, under `#ifdef BUS_LOGGER`. Default builds are not touched. The utilities never declare the monitor. | §2.4 |
| A5 | **Reads are kept out** with `LOG_KEEP = $0000_04B9` (groups 0, 3, 4, 5, 7, 10). That keeps CMD0/CMD6, CMD24/25/27, CMD32/33/38, CMD42, CMD56/58/59 and ACMD22/23. It drops CMD8-18, CMD23, CMD55 and the other ACMDs. All five groups the CHANGED list reads are kept (`log_decode.py:124-126, :582-585`). `LOG_DEPTH` is 131,072 by default (8,192 records), and 262,144 for multihandle's first run. Each suite's first logged run measures its exact need, because the count stays exact even when the memory is full (`BUS-WRITE-LOGGER-DESIGN-2026-12-05.md:687-689`). | §2.8 |
| A6 | **One new host checker, `tools/log_check.py`.** It imports `log_decode` and does not copy it. It splits the log into windows at NOTE records, which `log_decode` does not do today (`log_decode.py:455-456` skips every non-CMD record). It applies L1-L9 and the allowances, and exits 0/1/2. `run_test.sh` runs it when the build defines `BUS_LOGGER`. Its verdict goes into the log as a `[SYSTEM]` line, a new failure marker in `lib_verdict.sh` reads that line, and `check_runner_verdicts.sh` gets canned cases for it. | §2.10, §2.11 |
| A7 | **Under `BUS_LOGGER`, `utils.COG_WORKER` is 6.** NEWCOG gives cog 6 when cogs 0, 1 and 7 run (`isp_rt_utilities.spin2:130-136`). This is one conditional constant, and no call site changes. | §2.5 |
| A8 | **First suite: `SD_RT_multihandle_tests`, not multicog.** Multicog runs its fifth arrival-queue caller on cog 7, the logger's cog (`SD_RT_multicog_tests.spin2:122-128, :3073`). It also asserts the worker on `COG_WORKER` eight times. Multihandle starts no helper cog, already reads the worker's cog from its first mount (`:626-644, :776-790`), and already carries an instrument build. | §3.1 |
| A9 | **Order:** multihandle, identify, raw_sector, register, file_write, multiblock, then the file-system suites. 14 suites are blocked: 6 use cog 7, 2 need cogs 4-7 idle, 1 arms the monitor itself, 1 needs cog 6 for a caller, 3 lack hub room, and fifo makes no card traffic. Each blocked row says what unblocks it. | §3.2, §3.3 |
| A10 | **Certifying a suite takes one bench pair.** The **control** must pass: totals equal to the last plain run, a complete log, all invariants holding. The **wrong twin** must fail for exactly one reason: `-D LOG_PROBE_STRAY` writes the same bytes back to the last reserved sector, a write no read-back can see, and the checker must fail on that one violation. The wrong twin lives in the shared end step, so every suite gets it with no code of its own. | §4 |
| A11 | **Cost.** Shared work done once: about 5 dispatched tasks with their audit pairs, plus part of one bench visit. Each ready suite: one dispatched task with its audit pair and two bench runs. Each blocked suite: 1-2 more tasks, and the owner rules on its test change first. | §5 |

**Three decisions for the owner to confirm (recommendation first):**
1. **Policy.** Once a migrated suite is certified, its sweep build is the logger build, and `--no-logger` gives the plain
   one. *Recommended*, because that is what "in use across our driver regression" means. The plain build stays in every
   compile gate. It is also what the `--user-build` and `--flags` arms run, since they are user builds and never log.
   The alternative is a separate `--logger` arm, which doubles bench time.
2. **Cog-7 suites** (multicog, cogcwd, session, mount, lifecycle, format). In their logger builds they give up cog 7: one
   fewer caller or occupier, with the expected values following. *Recommended* for mount and lifecycle: the logger itself
   becomes the seventh occupier, so the premise "no free cog" still holds. For the arrival-queue suites it is the owner's
   call, because their subject is the six callers the cog budget leaves (`SD_RT_session_tests.spin2:126`).
3. **The fsck suites** are not logged until their hub allows it (§3.3). *Recommended*: do not shrink the fsck bitmap to
   make room.

---

## 1. What "a suite moved to the logger" means

### 1.1 What the logger sees that the suites' read-back checks do not

The suites judge the card by reading it back: the file-map oracle's snapshots (`isp_rt_filemap.spin2:2294-2588`, which
report changed sectors), FAT1 against FAT2 (`fatSectorsAgree`, `:1320`), and restored sectors. A read-back sees end
states. The logger sees the commands (README §11, `:1251`). Things only the logger can see:

- **A write of identical bytes.** No snapshot can see it. Examples: an unmount that rewrites FAT[1] unchanged, or a
  "read-only" session that writes.
- **A write that was later overwritten or restored.** The end state is right, but the card took a write it should not
  have.
- **The CRC7 of every command the driver sends,** checked independently on the host (`log_decode.py:248-251`). A card
  running with CRC off accepts a bad CRC7 silently. CRC correctness is the driver's top priority (memory: crc
  correctness).
- **How each data command ended:** `partial`, `CS_RISE`, `unexpected`, `realigned` (`log_decode.py:105-107`). A burst
  cut short, which is the task-209 class (`CLAUDE.md`, prohibition 5), can be refused by the card and re-sent. The
  read-back then looks fine. The bus shows the cut.
- **Command shape.** `writeSectorsRaw(n)` must be one CMD25 of n blocks. A fallback to n CMD24s reads back identically.
  It is exactly the "regression to simpler implementations" that `CLAUDE.md` forbids, and only the bus shows it.
- **Write amplification.** The number of writes behind one call. A change that doubles the FAT writes reads back the
  same.
- **The FAT mirror's order.** The driver writes FAT1 and then FAT2 inside one call (`commitFatSector`,
  `micro_sd_fat32_fs.spin2:18794-18866`, the FAT2 write at `:18863`). A read-back at the end sees only whether the two
  copies agree.

What it cannot see: whether the card accepted a block. MOSI shows "sent", not "programmed"
(`BUS-WRITE-LOGGER-DESIGN-2026-12-05.md:100-103`; README `:1415`). A byte lost inside a data block is also silent
(README `:1410`).

### 1.2 The three candidates

**(a) Whole-run flight logging with whole-run invariants.** Arm once and log the whole run. The host checks: the log is
complete; every write lies inside the card; no write goes to the MBR, the boot sector or the reserved sectors; FAT1 and
FAT2 writes come in pairs; a read-only suite writes nothing.
- *Pros:* one checker for every suite, with no per-test writing. It catches every cross-cutting item in §1.1 except
  command shape and amplification. Each suite costs little.
- *Cons:* it does not know what a given test should write. A suite whose tests deliberately break an invariant needs
  exceptions: fault injection (an unpaired FAT write when the FAT2 write is failed), raw structure fixtures (the mount
  suite raw-patches MBR, VBR and FSInfo, README `:13`), deliberately bad CRCs (crc_validation, README `:35`). Exceptions
  scoped to the whole suite would blind the check for the rest of that suite. The invariants about the volume need its
  geometry.

**(b) Per-test windows with declared write sets.** Post `note(test)` at each test's start, and give each test its own
declared write set.
- *Pros:* precise. It catches placement, amplification and command shape. Its exact form is already proven: the
  known-writes `EXPECT` lines (`SD_logger_known_writes.spin2:331-334, :375-379`) and the apparatus records split by NOTE
  (`RT_apparatus_logger.spin2:75-80`).
- *Cons:* authoring per test over about 600 tests (README `:64`), and brittle. A legitimate change to the driver's cache
  or flush policy changes many declared sets at once. The window needs the owner to post its notes (§2.3). Test numbers
  are not always fixed in the source, because of helpers and loops (README `:88-93`).

**(c) Staged.** Stage A is (a) for every suite. Stage B adds (b) where the suite's subject is write placement or command
shape.
- *Pros:* the instrument is in use across the whole regression quickly. The precise work goes only where a suite's own
  subject repays it.
- *Cons:* two modes in one checker, and a suite gets two passes. The mitigation is below.

**Recommendation: (c), with one change that removes its main cost.** The framework posts the per-test NOTE from Stage A
onward (A4), so the windows exist in every logged run from day one. That gives Stage A two things:
- **Attribution.** A broken invariant is reported with the test it happened in.
- **Per-test allowances.** An exception is scoped to the window of the one test that needs it, never to the suite.

Stage B then adds declarations only: a write class per test, or an exact command list. No suite needs a second
structural edit.

### 1.3 The definition, checkably

A suite is **moved** when all of these hold:

- **M1** The suite builds with `-D BUS_INSTRUMENT -D BUS_LOGGER`, has a `tools/check_compiles.sh` entry `#log`, and its
  plain build and every existing instrument build still compile.
- **M2** In that build, the suite cog arms and triggers the logger before any driver call, and cog 0 prints the log
  after the observer returns, whether the run passed or timed out.
- **M3** `startTest()` posts `note(<test number>)`. The end step posts `note(LOG_TAG_END)`.
- **M4** Every call to the logger is held to success through `utils.requireSetup()`. It opens a failing test only on
  failure, so a clean run's totals equal the plain build's (the `recHeld` pattern, `SD_RT_multihandle_tests.spin2:655-667`).
- **M5** `run_test.sh` runs `tools/log_check.py` on the log, and a checker failure is exit 5.
- **M6** One bench pair is recorded: the control passes, and the `LOG_PROBE_STRAY` twin fails with exactly its one
  violation (§4).

### 1.4 The invariants (Stage A)

The terms come from `log_decode.py`. A *WRITE* is a believed CMD24/25 with blocks of at least 1; an *ERASE* is a
believed CMD32/33/38 sequence (`log_decode.py:426-527`). The checker takes records one by one and never merges them.
*Geometry* comes from the `LOG VOLUME` line (§2.6).

| # | Invariant | Needs geometry | Allowance that lifts it in one window |
|---|---|---|---|
| L1 | **COMPLETE.** A capture exists. `done=1`; overflow 0; losts 0; no missing rows; the keep mask drops no group the list reads; records > 0 (not `NO CLOCK SEEN`). The NOTE tags are 1..N, in order, with none repeated, where N is the number of `* Test #` lines the framework printed, followed by `LOG_TAG_END`. This is `log_decode`'s `clean()` (`:634-635`) plus the window check. | no | none, ever |
| L2 | **CRC7.** Every CMD record has `crc7=ok`, is framed, and carries no `align?` or `blocklen?` (`log_decode.py:403-418`). | no | `ALLOW_BAD_CRC` |
| L3 | **CLEAN DATA ENDS.** Every CMD24 is `x1 end=SINGLE_DONE`. Every CMD25 is `x>=1 end=$FD` (STOP_TRAN). None is `partial`, `unexpected` or `realigned`, and there is no NOT CHANGED entry. | no | `ALLOW_CUT_TRANSFER` |
| L4 | **BOUNDS.** Every WRITE and ERASE lies inside `[0, card)`. | card size only | none |
| L5 | **STRUCTURE.** No write to sector 0, the boot sector, the backup boot sector, or any reserved sector except FSInfo. | yes | `ALLOW_RAW_STRUCTURE`, `ALLOW_FORMAT` |
| L6 | **VOLUME.** Every write lies in FAT1, FAT2, FSInfo or the data region, below the volume's end. | yes | `ALLOW_OUTSIDE_VOLUME`, `ALLOW_FORMAT` |
| L7 | **FAT PAIRS.** The next WRITE after FAT1 sector k is FAT2 sector k, and every FAT2 write k comes right after FAT1 k. This is commitFatSector's order (`micro_sd_fat32_fs.spin2:18863`), the volume flags' (`:18927-18974`) and allocateContiguousChain's (`:19966, :19987`). | yes | `ALLOW_UNPAIRED_FAT` |
| L8 | **NO ERASE.** No ERASE entry. | no | `ALLOW_ERASE` (test_hooks' erase-block test, README `:51`) |
| L9 | **READ-ONLY SUITE.** A suite declared read-only has no WRITE and no ERASE at all (identify, `SD_RT_identify_tests.spin2:38`; register). | no | none |

**Reported, not judged:** the writes per window and the records in total. The trend shows write amplification without
making a test of it.

**Why L1 never has an allowance.** An incomplete log proves nothing, and the guide says so (README `:1400`: "An
INCOMPLETE list means the audit failed").

**Geometry cross-check (optional at first).** The first write of a mounted session writes FAT[1] to FAT1 and then FAT2
(`micro_sd_fat32_fs.spin2:23260-23265`). The pair should name the same first sectors as `LOG VOLUME`. This checks the
driver's mark and the geometry against each other.

### 1.5 Allowances

A suite lists its exceptions once, in a DAT table shaped like the existing `cardDependentTests`
(`SD_RT_multihandle_tests.spin2:377-380`):
```spin2
logAllowances   LONG    FSINFO_TEST + (utils.ALLOW_UNPAIRED_FAT << 24), 0     ' test number + kind, zero-ended (sketch)
```
`utils.declareLogAllowances(@logAllowances)` prints one `* LOG ALLOW test=<n> <kind>` line per entry when it is
declared. The checker applies an allowance only inside that test's window. **It fails closed:** an allowance whose
window is missing, because its NOTE never arrived, lifts nothing. Test numbers that depend on helpers or loops have the
same caveat they have in the card-dependent list (README `:88-93`).

**Every allowance carries a reason, and each is found by a failing run, not guessed.** The logger design's rule is: "An
extra WRITE the program did not expect fails the check until it is explained. It is never tolerated"
(`BUS-WRITE-LOGGER-DESIGN-2026-12-05.md:925-926`). An unexplained violation is a punch-list finding against the driver,
not an allowance.

---

## 2. The mechanics

### 2.1 The build switch

`-D BUS_INSTRUMENT -D BUS_LOGGER` on the build line. `run_test.sh` passes `-D` through (`run_test.sh:333-340`), and
check_compiles already builds instrument arms that way (`check_compiles.sh:206-231`). The monitor refuses `BUS_LOGGER`
without `BUS_INSTRUMENT` (`isp_bus_monitor.spin2:477-479`), and refuses it with the ring or the one-shot (`:454-469`).
A suite that already has a ring build (multihandle) gets its logger code under `#ifdef BUS_LOGGER` inside the
`#ifdef BUS_INSTRUMENT` block. Its ring-only builds then `#error` when combined with `BUS_LOGGER`, as `MH_WRONG_PINS`
does without `BUS_INSTRUMENT` (`:225-230`). The ring calls `setAnchors`, `mark`, `printHealth` and `dumpHub` do not
exist in a logger build (logger design §7, `:720-722`).

### 2.2 The declaration

Every suite already declares the monitor exactly once (`grep -n 'isp_bus_monitor'` over `SD_RT_*.spin2`: 42 suites;
the multihandle suite at `:213-232`). The logger build changes only that line:
```spin2
#ifdef BUS_LOGGER
    mon   : "isp_bus_monitor" | LOG_DEPTH = SUITE_LOG_DEPTH, LOG_KEEP = SUITE_LOG_KEEP    ' Edge socket + jumper P61->P55: the logger's defaults
#else
    mon   : "isp_bus_monitor"                   ' declared idle: never armed, so cog 7 stays free
#endif
```
`SUITE_LOG_KEEP` is a literal in the suite's CON (`$0000_04B9`). The host owns which groups are required: `keep_gaps()`
(`log_decode.py:582-585`) refuses a mask that drops one. An override that names a constant of another object, such as
`utils.LOG_KEEP_WRITES`, was not checked to compile (§7). `DEBUG_PIN_RX` can stay where each suite has it, because the
logger uses neither P62 nor P63 (README `:1280`). Cog 7 stays out of `DEBUG_COGS` (`isp_rt_utilities.spin2:155`).

### 2.3 Who owns the log: the suite cog arms it, cog 0 adopts it

- `note()` belongs to the owner alone (`isp_bus_monitor.spin2:2629-2655`), and the per-test note is posted from
  `startTest()`, which runs on the suite cog. So the suite cog must own the log while the tests run.
- `setOutput()` may be called by any cog while the log has no owner (`:1859-1873`). Cog 0 sets `@emit` before the launch,
  and the lines are later printed on cog 0.
- `runSuiteBody()`'s first act, before any driver call, is `logStart()`: `arm(TRIG_CALLER, 0)`, `trigger()`,
  `utils.setLogNote(@mon.note)`, `note(0)`. The arm makes the calling cog the owner (`:1486-1491`).
- A suite cog stops when its top method returns (P2KB `p2kbSpin2Cogspin`: "When the top-level method returns ... the
  cog is stopped"). The observer stops it with `cogstop` on a timeout or a hang (`isp_rt_utilities.spin2:3476, :3484`).
  In both cases `adopt()` then succeeds, because the owner's cog reads stopped (`isp_bus_monitor.spin2:1617-1624`).
- After `observeSuiteCog()` returns, cog 0 runs `logFinish()`. It clears the note pointer (`utils.setLogNote(0)`); waits
  a bounded time for `cogchk(COG_SUITE)` to read stopped, since `suite_done := 1` comes just before the return (template
  README `:699`); then calls `adopt()`, `freeze()`, `finish()`, the `EXPECT`-free `printAll()`, and `stop()`. Each status
  is held through `recHeld`. A freeze after an adopt reads `frozen_by=caller`, because cog 0 is then the owner. An
  owner's freeze that never came reads `end` (`:1682-1689`).
- **What this costs against the recorder pattern.** The log starts a few microseconds later: on the suite cog's first
  line instead of before the launch. Cog 0 makes no card traffic before the launch (template README `:672`: "It touches
  no SD hardware"), so no command is missed. The suite cog's stack pays for the arm. The observer's watermark line
  measures that.

### 2.4 The framework's note: the startTest pointer (evaluated)

**Recommended.** `isp_rt_utilities` gets, under `#ifdef BUS_LOGGER`:
- `LONG logNotePtr`;
- `PUB setLogNote(pNote)`;
- one line in `startTest()` after `numberTests++` (`isp_rt_utilities.spin2:1060`):
  `if logNotePtr` then `logNotePtr(numberTests)`.

A method pointer to another object's method is already used across this boundary: `@sd.workerStackState`, passed to
`observeSuiteCog` (`SD_RT_multihandle_tests.spin2:549`) and called as `pWorkerState():4`
(`isp_rt_utilities.spin2:3446`). A `-D` on the build line reaches every object, so default builds see none of this text
and no default binary moves **(inferred**: the same property the ring builds rely on, logger design §12, `:1046-1048`).

- *For it:* written once, so every migrated suite gets windows for free. The tag is the framework's own test number,
  so it agrees with the `* Test #N` lines by construction.
- *Against it:* `note()` waits up to `JOIN_MS` (200 ms, `isp_bus_monitor.spin2:3812`) when CS is held low that long. That
  could happen only while another cog runs a long CMD25 **(inferred)**, and it delays that one test's start. A note
  refused or timed out loses one boundary. L1 catches that, and an allowance keyed to the lost window fails closed.
  `startTest()` calls made by cog 0 (the observer's hang paths, `isp_rt_utilities.spin2:3479-3497`) are not the owner's.
  They return `E_NOT_OWNER` and are ignored. Those runs fail anyway.
- *Rejected alternatives:* (i) letting any cog post notes would change the audited monitor. (ii) Declaring the monitor in
  the utilities would break "declare it once" (README `:1323`).

### 2.5 The worker's cog under the logger

With cog 7 running, NEWCOG gives the driver cog 6 when cogs 0 and 1 run, and cog 2 when cog 3 also runs
(`isp_rt_utilities.spin2:130-136`; memory: NEWCOG prefers a running partner). 41 suites assert on `utils.COG_WORKER`;
multihandle is the one that does not (`grep -c 'utils.COG_WORKER'`, Appendix). **Recommended:** in the utilities' CON,
`#ifdef BUS_LOGGER COG_WORKER = 6 #else COG_WORKER = 2`. No call site changes, and default builds are unchanged.
- *Residue:* a driver restart while a helper runs on cog 3 lands on cog 2. That surfaces in that suite's first logged
  run as a real NEWCOG fact, never as a guess.
- *Conflicts:* a helper on cog 6 now collides with the worker. That is async's fourth caller (`SD_RT_async_tests.spin2:56,
  :101`). Multihandle's own reading (`:626-644`) is the robust form, and it already does it.

### 2.6 The end step: the geometry line and the wrong twin

After the closing `unmount()`/`stop()` test and before `suite_done := 1`, `logEndStep()` runs on the suite cog, which
still owns the log:
1. `note(LOG_TAG_END)`. The end step's own traffic gets a window of its own.
2. **In a build with the raw tier:** `sd.initCardOnly()`, then read the MBR and the boot sector raw, and print:
   `LOG VOLUME card=<sectors> part=<lba> reserved=<n> fsinfo=<rel> backup=<rel> fats=2 spf=<n> total=<n>`. The reads are
   CMD17s, which `LOG_KEEP` drops. A raw session after the closing stop already happens in multihandle (FAT[1] restore,
   `:708-711`) and in known-writes (`:530`). The template's rule that a suite leaves the volume as it found it (README
   `:593`) makes the geometry at the end the geometry of the run. Suites that format are the exception (§3).
3. **`-D LOG_PROBE_STRAY` only:** read sector `fat1 − 1`, the last reserved sector, and write the same 512 bytes back
   with `writeSectorRaw`. Only after the suite's own write gate has passed, or `cards.neverFormat()` is FALSE. Never on
   `$0000_0E2F` (CLAUDE.md, settled list).
4. `sd.stop()`.

**Suites without the raw tier** (grep hint, §7) print `LOG VOLUME card=<sectors>` only. The checker then runs L1-L4, L8
and L9, and prints `L5-L7 NOT CHECKED: no geometry`. Adding `SD_INCLUDE_RAW` only to get the geometry is ruled out: the
smoke suite changes what it tests when the raw tier is present (README `:44`).

### 2.7 The print, and what the P2 itself scores

Cog 0 prints through `emit` (debug, cog 0 is in `DEBUG_COGS`): `LOG CAPTURE`, `LOG READING`, `** LOG META`, `** LOG
RECORDS` (README `:1352-1356`). The label's tail is `id=<suite> win=RUN`. The P2 scores only the logger's calls, through
`recHeld` (`SD_RT_multihandle_tests.spin2:655-667`), which opens a test only on failure. The log's content is judged by
the host alone. This keeps one owner per fact (D7). An arm that is refused prints a label with no records, and L1 fails
it.

**Print time.** The recorder build of multihandle took 28 s from its `REC READING` line to its totals line
(`tools/logs/SD_RT_multihandle_tests_261206-021219.log:660` at 02:11:51, `:47892` at 02:12:19), dumping a 245,760-byte
ring and the hub. A logger dump of 8,192 to 16,384 records (131 to 262 KB) should be of that order **(inferred)**. Each
migrated suite's `-t` gets about +30 s.

### 2.8 LOG_KEEP and LOG_DEPTH

**`LOG_KEEP = $0000_04B9`.** Bit g keeps opcodes 8g..8g+7 (`isp_bus_monitor.spin2:535`; README `:1323`).

| Group (opcodes) | What is in it | Kept? | Why |
|---|---|---|---|
| 0 (0-7) | CMD0, CMD1, CMD6 | yes | session boundaries, the stop's CMD0, the high-speed switch |
| 1 (8-15) | CMD8, CMD9, CMD10, CMD12, CMD13 | no | init, register reads, read-run stops, status polls |
| 2 (16-23) | CMD16, CMD17, CMD18, CMD23 | no | **the reads** |
| 3 (24-31) | CMD24, CMD25, CMD27 | yes | writes (needed by the list) |
| 4 (32-39) | CMD32, CMD33, CMD38 | yes | erase (needed) |
| 5 (40-47) | CMD42 | yes | needed |
| 6 (48-55) | CMD55 | no | precedes every ACMD; init polls |
| 7 (56-63) | CMD56, CMD58, CMD59 | yes | CMD56 needed; CMD59 turns CRC on and off |
| 10 (ACMD16-23) | ACMD22, ACMD23 | yes | ACMD23 needed |
| 8, 9, 11-15 | ACMD13, ACMD41, ACMD51, ... | no | registers, init polls |

**Effects:**
- A dropped command sets `dropped-before` on the next kept record (README `:1395`).
- `log_decode`'s ERASE pairing does not consult that flag (`:462-485`). An erase with a dropped read between CMD32 and
  CMD38 would pair. The shared host task makes such an ERASE SUSPECT.
- The cog still flags `blocklen?` and ACMD from its own state when CMD16 and CMD55 are dropped **(inferred**: the keep test
  decides only whether a record is written, logger design §3.2, `:316`; §7).

**How many records a suite makes.** No suite has been logged yet, so every count below is an estimate. There are two
anchors:
1. **Multihandle makes at least 20,888 bus transactions with the reads included.** Its recorder run closed 20,888 ring
   segments in 72 s (`SD_RT_multihandle_tests_261206-021219.log:660`, `segs=20_888`). A segment closes after 500 µs with
   no edge (`isp_bus_monitor.spin2:836-844`), so each one holds at least one command. Without `LOG_KEEP` the default 4,096
   records would overflow five times over.
2. **Multihandle's 2 GB group alone writes one FAT1/FAT2 pair per FAT sector** for a chain of 2 GB plus one cluster
   (`allocateContiguousChain`, `micro_sd_fat32_fs.spin2:19960-19990`; the group, `SD_RT_multihandle_tests.spin2:171,
   :311`), and frees it the same way. At 32 KB clusters: 65,537 clusters / 128 per sector = 513 sectors, giving about
   1,026 CMD24s to allocate and 1,026 to free. At 16 KB clusters, about 4,100 in all. The cluster size is the card's
   format's **(inferred**, not read for the bench card).

**Each suite's first logged run is its measurement.** When the memory fills, the cog keeps decoding and counts every
record it could not keep (`BUS-WRITE-LOGGER-DESIGN-2026-12-05.md:687-689`). So `records + overflow` is exact, and the
suite's `LOG_DEPTH` is set to about 1.5 times that, rounded up to a multiple of 64. A first run that overflows fails L1,
as it must, and is a sizing run. It does not count as the certification.

**Defaults:** `LOG_DEPTH = 131_072` (8,192 records) wherever the hub allows. Multihandle's first run takes 262,144
(16,384 records); multiblock takes 65,536 (§2.9). Each record costs 16 bytes per command, whatever the data length
(README `:1323`). The download adds about 12.11 µs per byte of image (`BUS-WRITE-LOGGER-DESIGN-2026-12-05.md:681-682`):
about 1.6 s at 131,072 bytes and 3.2 s at 262,144.

### 2.9 The hub budget

Headroom is 500,600 − OBJ − VAR from the listing (memory: hub limit is OBJ+VAR <= 500,600). The logger build adds
`MEMORY_BYTES = LOG_DEPTH + 136` (`isp_bus_monitor.spin2:3701-3702`) plus the logger's code, C. C was not measured. Its
only bound is loose: the whole example program, driver included, is 123,924 − 65,672 = 58,252 bytes outside its memory
(`SD_bus_logger_example.lst:878-879`). A suite needs `headroom >= LOG_DEPTH + 136 + C + 2,048`, the margin below which
memory calls a build unstable. The first logger build measures C, from the multihandle `#log` listing.

For multihandle the logger build replaces the ring: (16 + 16 + 2,048 × 4) × 4 + 245,760 = 278,656 bytes of ring memory
(`isp_bus_monitor.spin2:3700`, `:525`, `:860`, `:868-869`, `:3695`). Its recorder build has a headroom of
500,600 − 461,924 − 4,568 = 34,108 (`SD_RT_multihandle_tests.lst:2203-2204`). So a logger build of depth D has a
headroom of about 34,108 + 278,656 − (D + 136) − ΔC = 312,628 − D − ΔC, where ΔC is the logger's code less the
ring's. At D = 262,144 that is about 50,484 − ΔC. The per-suite table is in §3.2.

**Top-object size.** The recorder build shortens the suite stack and pads DAT, so the top object keeps its stock size
and every image between it and the monitor keeps its address (`SD_RT_multihandle_tests.spin2:388-399, :438-447,
:480-488`; memory: compilation structure is an instability axis). The logger arm does the same with
`LOG_STACK_CUT`/`LOG_PAD_BYTES`, measured from the `#log` listing's first long in each suite's task.

### 2.10 The host check: `tools/log_check.py`

- **Reuse.** It imports `log_decode` (`read_log_blocks`, `parse_records`, `classify`, `completeness`, `keep_gaps`,
  `suspect_reasons`) and copies none of it. One decoder of the record format stays the rule (logger design §8.1,
  `:741-742`).
- **Windows.** It splits the records at each NOTE record. Records before the first NOTE form window `pre`. It reads the
  transcript's `* Test #N` lines, `* LOG ALLOW` lines, `LOG VOLUME` line and `* LOG CLASS` line (Stage B).
- **Output.** One line per violation, naming the window (test number), the record number and the invariant:
  `L7 test=92 #4471 FAT1 sector 9_182 written, next write #4472 is sector 1_000_123, not FAT2 9_182+spf`. Then a summary
  line: `LOG CHECK: PASS` or `LOG CHECK: FAIL L7x1 L5x1`.
- **Exit codes:** 0 pass; 1 a violation, or L1 incomplete; 2 refused (no capture, unreadable). These are `log_decode`'s
  meanings (`:61`).
- **Self-tests:** `tools/test_log_check.py`, in the container. One synthetic transcript per invariant, with a twin that
  passes. An allowance in its own window lifts the violation; the same allowance in another window does not; an
  allowance whose window is missing does not. Window gaps and duplicates. Geometry missing gives `NOT CHECKED`, never
  PASS for L5-L7. This follows the producer-form rule for synthetic logs (logger design §8.4, `:808-809`).

### 2.11 Into the verdict

- **`run_test.sh`.** When the build's `-D` set holds `BUS_LOGGER` (already recorded for the BUILD line, `lib_verdict.sh:864`
  `rv_define_symbols`) and the run reached `END_SESSION`, it runs `python3 -I log_check.py <log>` and appends
  `[SYSTEM] run_test.sh LOG CHECK: <PASS|FAIL ...|NOT RUN ...>` to the log. run_test.sh already writes `[SYSTEM] run_test.sh`
  lines into its logs (`lib_verdict.sh:1320-1322`). This happens before the marker scan.
- **`lib_verdict.sh`.** `LOG CHECK: FAIL` and `LOG CHECK: NOT RUN` join the failure markers (`:227-228`), so the run is
  exit 5 (`:31-33`, `rv_rt_exit` `:1376-1411`). **It fails closed:** a logger build whose log lacks a `LOG CHECK` line,
  for example because python3 was missing, is a failure. `rr_score_suite` gets a reason of its own
  (`logger invariant failed: <first line>`) instead of the generic "run_test.sh found failure markers (exit 5)"
  (`:1664-1667`).
- **`check_runner_verdicts.sh`.** Canned logs for PASS, each FAIL class, NOT RUN and a missing line. Each is pushed
  through the same functions, as for every other exit (`lib_verdict.sh:4-9`).
- **`run_regression.sh`.** A suite is migrated when its source carries the `#ifdef BUS_LOGGER` arm, found the way
  `--max-open-files` finds its `#ifdef` (README `:208`). Under policy decision 1, the sweep builds a migrated suite with
  `-D BUS_INSTRUMENT -D BUS_LOGGER`, `--no-logger` restores the plain build, and the verdict names which suites ran
  logged. The logger build combines with `--clock` but not with `--user-build` or `--flags`: those are user builds
  (README `:206-207`).

### 2.12 The template, and where its text lives

The logger arm is about 40 lines per suite: the declaration branch, `logStart()`, `logEndStep()`, `logFinish()`,
`recHeld()` and `emit()`. Its canonical text goes into the suite template in README `:587-893`, the one template owner
(CLAUDE.md, *Writing Tests*). It is written **after** multihandle's certification, from the certified code, as the guide
chapter was (logger design L7, `:1044`). Until then, multihandle is the reference instance. The sketch, not compiled:
```spin2
PRI runSuiteBody() | status, bWorkerRuns, bWorkerNow
#ifdef BUS_LOGGER
    logStart()                                  ' arm + trigger on this cog (the owner), utils.setLogNote(@mon.note), note(0)
#endif
    runTests()
    ' ... the closing unmount() and stop() test, unchanged ...
#ifdef BUS_LOGGER
    logEndStep()                                ' note(LOG_TAG_END); LOG VOLUME; LOG_PROBE_STRAY's same-bytes write; sd.stop()
#endif
    suite_done := 1
```

---

## 3. The order of suites

### 3.1 The first suite: multihandle, not multicog

| | `SD_RT_multihandle_tests` | `SD_RT_multicog_tests` |
|---|---|---|
| Cog 7 | free: it starts no helper cog (`:83-87`) | **taken**: arrival-queue callers on cogs 3-7 (`:122-128`, launch `:3073`; `isp_rt_utilities.spin2:147-150`) |
| Worker cog under the logger | already read from the first mount (`:626-644, :776-790`) | asserted `== COG_WORKER` 8 times, including the arrival queue's `act_result` (`:574, :585, :647, :885, :2966, :2972`) |
| Instrument skeleton | present: the declaration's `#ifdef` (`:213-232`), arm, end print, `recHeld`, stack cut and pad, four check_compiles entries (`check_compiles.sh:67-70`) | none (`:199`, idle) |
| What it exercises | heavy FAT traffic (the 2 GB group), many handles, unmount with handles open, injected write faults: L5-L7 under load, and the depth sizing | concurrency of callers. Writes are small (four sectors per writer, `:96-98`) |
| Baseline | 103/103 with the recorder, 2026-12-06 (`SD_RT_multihandle_tests_261206-021219.log:47892`). It is one of the two H4 jumper suites (logger design `:962-963`) | none recent in `tools/logs` |
| Hub | about 50 KB − ΔC free at D = 262,144 (§2.9) | about 317 KB (est. from `.bin`) |

**Recommendation: multihandle.** It is ready apart from the arm itself. Multicog needs its cog-7 caller resolved first,
and that changes the subject of its arrival-queue tests: "the six callers the cog budget leaves", the same wording as
`SD_RT_session_tests.spin2:126`. That is an owner's call (§0, decision 2). Multicog's value to the logger (writes made
under contention, each attributed by window) is real, and comes once that is decided.

### 3.2 All 42 suites

Columns:
- **Write sites:** a grep count of driver write calls (Appendix, G2). It is a hint of intensity, not a number of
  commands.
- **Kept records:** an inferred tier with `LOG_KEEP` dropping reads. S under 1,000; M 1,000-4,000; L 4,000-16,000; U
  measure first.
- **Headroom:** 500,600 − OBJ − VAR of the plain build. "lst" means the listing's lines. "12-03" means the recorder
  design's table (`BUS-RECORDER-INSTRUMENT-DESIGN-2026-12-04.md:392-402`). "est" means 500,600 − `.bin` size − VAR,
  where VAR is taken as 4,568 when the suite declares `isp_rt_filemap` and 32 otherwise. The `.bin` overstates OBJ by
  about 10 KB, so "est" is conservative (§7).
- **Blocker:** what stops a logger build today.

| Rank | Suite | Write sites | Kept records | Headroom | Blocker / note |
|---|---|---|---|---|---|
| 1 | multihandle | 177 | L | ~50 KB − ΔC at D=262,144 (recorder lst `:2203-2204`) | none; ring build becomes a sibling |
| 2 | identify | 0 (10 hits are formatter calls) | S | ~381 KB est | none. L9: its own check counts single-sector writes only (`SD_RT_identify_tests.spin2:28-30`); the logger sees CMD25 and erase too. May run on any card (`:38`): the stray twin must refuse a never-format card |
| 3 | raw_sector | 15 | S | ~349 KB est | none; Stage B: exact CMD24/CMD25 shapes |
| 4 | register | 0 | S | 385,368 (lst `:1344-1345`) | none; L9 read-only (to confirm) |
| 5 | file_write | 119 | M | ~238 KB est | none; Stage B: placement per write silo |
| 6 | multiblock | 23 | M | ~103 KB est (VAR 210,292, 12-03 `:401-402`) | `LOG_DEPTH` 65,536; Stage B: one CMD25/CMD18 per call |
| 7 | smoke | 4 | S | ~404 KB est | no raw tier: L5-L7 NOT CHECKED (§2.6); default build only |
| 8 | read_write | 19 | M | ~308 KB est | none |
| 9 | file_ops | 146 | M | ~290 KB est | none |
| 10 | write_read_seek | 45 | S | ~345 KB est | none |
| 11 | seek | 15 | S | ~311 KB est | none |
| 12 | directory | 86 | M | ~253 KB est | none ("many-file stress", README `:16`) |
| 13 | dirhandle | 43 | M | ~297 KB est | none |
| 14 | fatchain | 31 | S | ~315 KB est | destructive (reformat around it, README `:175`) |
| 15 | volume | 53 | M/U | ~237 KB est | "disk full" test: measure first |
| 16 | coherence | 19 | S | ~355 KB est | raw rewrites of directory sectors: inside the volume, allowed by L6 |
| 17 | defrag | 72 | M | 314,384 (lst `:2319-2320`) | five injected failures (README `:58`): expect `ALLOW_UNPAIRED_FAT` |
| 18 | guard_limb | 36 | S | ~340 KB est | guard writes refused before the card (`micro_sd_fat32_fs.spin2:18841-18847`): verify nothing is on the wire |
| 19 | recovery | 18 | S | ~339 KB est | read faults only |
| 20 | timestamp | 25 | S | ~332 KB est | none |
| 21 | stress | 11 | M | 362,672 (12-03) | none |
| 22 | hs_integrity | 23 | M | ~252 KB est | three cogs (README `:45`): confirm none is cog 6 |
| 23 | mount_interaction | 39 | S | 343,696 (lst `:1898-1899`) | none |
| 24 | test_hooks | 96 | M | ~283 KB est | `ALLOW_ERASE` for erase-block |
| 25 | speed | 1 | S | 380,964 (lst `:1435-1436`) | CMD6 switches |
| 26 | error_handling | 5 | S | ~406 KB est | no raw tier: L5-L7 NOT CHECKED |
| 27 | error_injection | 161 | M | 349,844 (lst `:1682-1683`) | many fault allowances; no raw tier |
| 28 | crc_validation | 9 | S | ~339 KB est | forced bad CRCs (README `:35`): `ALLOW_BAD_CRC` per test; Stage B proves each bad CRC actually went on the wire. No raw tier |
| 29 | async | 40 | M | ~312 KB est | **cog 6:** 4 callers on cogs 3-6 (`:56, :101`) collide with the worker |
| 30 | mount | 29 | M | 303,692 (lst `:2452-2453`) | **cog 7:** occupiers on cogs 2-7 (`:142`); raw-patched MBR/VBR/FSInfo (README `:13`): `ALLOW_RAW_STRUCTURE` |
| 31 | multicog | 36 | S | ~317 KB est | **cog 7:** caller 5 (§3.1) |
| 32 | cogcwd | 34 | S | ~324 KB est | **cog 7:** actors on cogs 3-7 (`:97-99`) |
| 33 | session | 8 | S | 328,956 (lst `:2122-2123`) | **cog 7:** callers on cogs 3-7 (`:30, :126`); lock count taken at boot (`:39-41`) |
| 34 | lifecycle | 0 | S | ~368 KB est | **cog 7 and locks:** occupiers on 2-7 (`:145-147`), an empty lock pool (`:22`) |
| 35 | format | 128 | U | 251,248 (12-03) | **cog 7:** `noCogTest()` parks cogs 2-7 (`:99-100`); whole-card formats: `ALLOW_FORMAT` windows; geometry changes during the run |
| 36 | idle_worker | 10 | S | ~374 KB est | **premise:** cogs 4-7 stopped through a rollover (`:39, :587, :607`) |
| 37 | clock_start | 0 | S | ~362 KB est | **premise:** the same (`:13, :439, :1485-1519`) |
| 38 | clock_rate | 4 | S | ~254 KB est | **monitor in use:** arms its own monitor in tests 4 and 7 (`:91, :257`) |
| 39 | fsck_windows | 4 | U | 39,332 (12-03) | **hub** |
| 40 | fsck_guards | 5 | U | 1,856 (lst `:2031-2032`) | **hub** |
| 41 | fsck | 96 | U | 2,176 (12-03) | **hub** |
| 42 | fifo | 8 (formatter calls) | none | ~441 KB est | no card traffic expected **(inferred)**; at most an "L9: no command at all" check |

### 3.3 What unblocks each blocked group

- **Cog 6 (async).** In the logger build: 3 callers, or callers on cogs 3-5. The per-cog group's expected values follow.
  This is a test change, decided at its migration.
- **Cog 7, as an occupier (mount, lifecycle).** In the logger build: occupiers on cogs 2-6. The logger is the seventh
  busy cog, so "a chip with no free cog" still holds. The logger takes one hardware lock (example header,
  `SD_bus_logger_example.spin2:98`), so lifecycle's empty-pool fixture must be read to see whether it counts locks or
  takes until refused **(inferred)**.
- **Cog 7, as a caller (multicog, cogcwd, session).** In the logger build: 4 callers (`ACTOR_COUNT = 4`), with the
  arrival-queue expectations adjusted. Session also counts free locks at boot (`:39-41`), which must be read after
  `logStart()`. Owner's decision 2.
- **Premise: cogs 4-7 idle (idle_worker, clock_start).** Only the tests whose premise is an idle group 4-7 are NOT RUN
  in the logger build, through the held-cog NOT RUN (`recordNotRunForHeldCog`, `isp_rt_utilities.spin2:179`). The rest
  of each suite is logged.
- **Monitor in use (clock_rate).** Tests 4 and 7 measure the bus with the monitor itself. They are NOT RUN in the logger
  build in the same way, and the rest of the suite is logged.
- **Hub (fsck, fsck_guards, fsck_windows).** The cluster bitmap is 256 KB of VAR (recorder design `:401-404`). fsck and
  fsck_guards cannot hold even `LOG_DEPTH = 64`. fsck_windows might hold about 16 KB once C is known. Recommended: stay
  unlogged, the recorder's rule NR (recorder design `:412`), until the hub changes.
- **format.** Its cog-7 test as above. Its windows are `ALLOW_FORMAT`, so L5 and L6 are lifted while the card is being
  formatted. L1-L3 and L7 still hold in its mounted windows.

---

## 4. Certifying a migrated suite

**One bench pair per suite, after G0, on a card from the formattable catalog, jumper fitted.**

**Control** (`-D BUS_INSTRUMENT -D BUS_LOGGER`) must show:
1. The suite's totals line equal to its last plain run on the same card: the same tests, passes, NOT RUNs and declared
   counts. No `recHeld` test is opened.
2. `LOG READING ... overflow=0 losts=0 done=1`. A run that overflows is a sizing run (§2.8), and the pair is repeated.
3. `[SYSTEM] run_test.sh LOG CHECK: PASS`. The NOTE tags run 1..N, then END, where N is the suite's test count.
4. Every allowance the suite declares was **used**: each window it names had the violation it lifts. The checker
   reports unused allowances, so a stale one is visible, never silent.

**Wrong twin** (`-D BUS_INSTRUMENT -D BUS_LOGGER -D LOG_PROBE_STRAY`) must show:
- The same totals line. The probe runs after every scored test.
- `LOG CHECK: FAIL L5x1`, the one violation in window END at sector `fat1 − 1`, and nothing else.

It makes one thing go wrong, and the control is its passing twin, as the apparatus probes do
(`RT_apparatus_logger.spin2:97-100`). It proves four things for this suite's own build:
- the checker ran;
- its verdict reached the exit code;
- the geometry it read is right;
- a write of identical bytes, which no read-back check sees, fails the run.

For a suite with no geometry (§2.6) the twin's violation is L5-equivalent only if the card size is known. For those
suites the twin instead sends one CMD24 to sector 0 with the same bytes, which needs no geometry (sector 0 is the MBR).
That is gated the same way **(inferred** as safe: same bytes, scratch catalog cards).

**Once, on the first suite, the shared wrong arms of the instrument itself:**
- `-D LOG_PROBE_DEPTH` (`LOG_DEPTH = 64`): the run fails L1 INCOMPLETE with an exact overflow count.
- `-D LOG_PROBE_KEEP` (group 3 dropped): it fails L1 on `keep-dropped-groups=3` (`log_decode.py:588-594`).
- A transcript with its `LOG CHECK` line removed, through `--judge`-style replay: it fails closed.

**Desk certification before the bench, for each suite:** M1 compiles (and the plain build is unchanged, by md5 against
the seal manifest); the listing's headroom is at least `LOG_DEPTH + 136 + C + 2,048`; the audit pair.

---

## 5. Cost, in this project's terms

**Shared, once:**

| # | Task | Files | Audit |
|---|---|---|---|
| S1 | The framework pieces, all under `#ifdef BUS_LOGGER`: the note pointer in `startTest()`; `COG_WORKER = 6`; the `ALLOW_*` constants; `declareLogAllowances()`; `LOG_TAG_END` | `isp_rt_utilities.spin2` | logic (framework): proves no default binary moves (md5) |
| S2 | `log_check.py` and its self-tests; the ERASE `dropped-before` change in `log_decode.py` and its test | `tools/` | deep |
| S3 | `run_test.sh` LOG CHECK step; `lib_verdict.sh` marker and reason; `check_runner_verdicts.sh` cases | `tools/` | deep (runner semantics) |
| S4 | `run_regression.sh` roster detection and policy (`--no-logger`, or the `--logger` arm) | `tools/` | deep |
| S5 | After multihandle is certified: the template block in README `:587`, and a "Logging a suite" section in §11 with its `.release/` shadow (memory: release README shadow tree) | docs | doc audit |
| B0 | Bench, in the first visit after G0: multihandle control and stray twin, plus the depth and keep wrong arms | sheet | transcripts against §4 |

That is about 5 desk tasks, plus part of one visit.

**Per ready suite (ranks 1-28):**
- One dispatched task with its audit pair (deep and adversarial, recorded in `tools/suite_audit_ledger.tsv`). The task
  covers the declaration branch, the four helpers from the template, `LOG_DEPTH`, the stack cut and pad measured from
  the `#log` listing, the check_compiles `#log` entry, and the allowance entries the suite's fault tests imply, each
  with its reason.
- Then two bench runs, the control and the twin, each about the suite's run time plus about 30 s of print.
- Multihandle is larger: its ring block is restructured beside the new branch, and its four ring entries must keep
  compiling.
- Suites with fault injection (defrag, error_injection, crc_validation, test_hooks) should plan a second task. Their
  first logged run will find violations that need either an allowance or a driver finding.

**Per blocked suite (ranks 29-38):** 1-2 more tasks for the test change of §3.3, after the owner rules where it changes a
test's subject.

**Calendar.** Container estimates have run about 4 times conservative (memory). The bench visits, which are Stephen's
time, set the pace: the first visit for G0's remainder and B0; later visits about 6-10 ready suites each **(inferred)**,
since a suite pair takes 2-20 minutes (`-t` values, README `:251-292`).

---

## 6. Risks

| Risk | Mitigation |
|---|---|
| A logger defect reads as a driver failure | G0 first. L1's reasons are the instrument's own, kept separate from L2-L9's. The P2 scores only the logger's calls; the host scores the content |
| The worker moves to cog 6 and a suite assumed cog 2 | `COG_WORKER = 6` under `BUS_LOGGER` (§2.5). Residue: a restart while cog 3 runs gives cog 2, which shows in that suite's first run |
| A suite's helpers or premises need cog 6 or 7, or an idle group 4-7 | listed per suite (§3.2). Unblocked by a stated test change or a held-cog NOT RUN, never silently |
| The memory overflows | exact count even when full. A first run that overflows is a sizing run; `LOG_KEEP` drops reads |
| `note()` delays a timing-sensitive test by up to 200 ms | only while CS is held low that long **(inferred** rare). Measured by the control's totals equalling the plain run's |
| An allowance hides a real defect | per test, never per suite. Fails closed on a missing window. Each needs a reason. An unused allowance is reported |
| The geometry is wrong, so L5-L7 misjudge | the stray twin's single violation in its expected sector proves the geometry per suite. The mark-pair cross-check (§1.4) |
| The logger's lock or cog changes a suite's counts (session, lifecycle) | read per suite at migration (§3.3) |
| The hub layout differs from the plain build (memory: compilation structure) | top object kept at stock size (§2.9). The plain build stays in the gates and in `--user-build` and `--flags` |
| A silent byte overrun inside a data block (README `:1410`) | Stage A does not audit folds. L3 catches overruns that misframe the next command, through CRC7 and the end flags |
| The jumper's effect on the bus | the logger design's H4 measures it before anything else (`:962-964`) |
| The multihandle ring builds stop compiling during the edit | the four `#rec*` entries stay in `check_compiles.sh` (`:67-70`), and the gate runs after the task |

---

## 7. Not checked

- **The logger's code size, C.** No build was made. The only bound is the example's 58,252 bytes, which includes the
  driver (§2.9).
- **Every record count.** These are tiers inferred from the source and the two anchors in §2.8. No suite has been
  logged.
- **The cluster size of the card in the socket.** It sets multihandle's 2 GB group between about 2,050 and 8,200 records.
- **Whether `LOG_KEEP` applies to NOTE and TIME records,** and whether the cog keeps its CMD16 and CMD55 state when those
  records are dropped. The keep test is described as per opcode (`BUS-WRITE-LOGGER-DESIGN-2026-12-05.md:316`); the PASM
  was not read.
- **Whether an OBJ override may name another object's constant** (`LOG_KEEP = utils.LOG_KEEP_WRITES`). The design uses a
  literal in the suite instead.
- **Whether a `-D` on the build line leaves default binaries byte-identical** once `isp_rt_utilities` holds
  `#ifdef BUS_LOGGER` text. S1 proves it by md5.
- **Whether injected write failures put a command on the wire.** `micro_sd_fat32_fs.spin2:18846-18847` says an injected
  `E_WRITE_REJECTED` "was sent or may have been". Which tests then show an unpaired FAT write is found at each suite's
  first run.
- **The order of the raw FAT[1] restore** (`map.restoreFat1`): FAT1 then FAT2 was assumed for L7 and not read.
- **Headroom marked "est".** It comes from `.bin` sizes (Dec 5) and an assumed VAR. Only the rows marked lst or 12-03 are
  measured. Several `.lst` files are older than their sources (register, speed and error_injection listings are from
  12-05 16:54).
- **Which suites have the raw tier.** The grep for `exportdef SD_INCLUDE_RAW` misses suites that use `SD_INCLUDE_ALL`
  (raw_sector does, `:619-623`). It is checked per suite at migration.
- **Whether fifo makes any card traffic.**
- **Whether lifecycle's empty-pool fixture and session's boot lock count tolerate the logger's lock.**
- **The print time of a 16,384-record dump.** It was estimated from the recorder's 28 s.

---

## Appendix: the commands behind the numbers

- **G1, suites that declare the monitor.** `grep -rn -i isp_bus_monitor src/regression-tests --include=SD_RT_*.spin2`: 42
  suites, every one idle except clock_rate (armed itself), crc_validation (a WIRE_34 build) and multihandle (ring build).
- **G2, write-call sites.** `grep -c -E "sd\.(writeHandle|writeSectorRaw|writeSectorsRaw|createFileNew|createFile|createFileContiguous|deleteFile|newDirectory|makeDirectory|rename|moveFile|syncHandle|syncAllHandles|compactFile|setVolumeLabel|debugEraseBlock|formatCard|format|writeString|writeByte|writeAsync)\(|fmt\.|map\.(writeSlots|restoreFat1)\("`
  per suite. `fmt.` also matches formatter calls; identify's and fifo's hits are of that kind.
- **G3, worker-cog assertions.** `grep -c "utils.COG_WORKER"` per suite: every suite but multihandle and fifo has at least
  2; lifecycle has 28, mount 11, multicog 8.
- **G4, cog-7 users.** `grep -rn -i -E "cogs? (2|3|4) to 7|cog 7 |on cog 7|COG_BUS_MONITOR" --include=SD_RT_*.spin2`.
- **G5, suites without the filemap oracle.** `grep -L isp_rt_filemap` over the suites: error_handling, clock_rate,
  crc_validation, clock_start, error_injection, identify, fsck_windows, fsck_guards, idle_worker, lifecycle, format, fsck,
  register, fifo, raw_sector, speed.
- **G6, listing sizes.** `grep -n -E "^(OBJ|VAR) bytes" src/regression-tests/*.lst`.
- **Multihandle's transaction count.** `grep -n "REC READING" tools/logs/SD_RT_multihandle_tests_261206-021219.log`
  gives line 660, `segs=20_888 ... freeze_us=72_346_000`. The totals line is at 47892, `103 Tests - Pass: 103, Fail: 0`.
- **The keep mask.** Bits 0, 3, 4, 5, 7 and 10: 1 + 8 + 16 + 32 + 128 + 1,024 = 1,209 = `$04B9`.
- **The ring memory.** (16 + 16 + 2,048 × 4) × 4 + 245,760 = 32,896 + 245,760 = 278,656.
- **The logger-build headroom of multihandle.** 34,108 + 278,656 − 136 − D − ΔC = 312,628 − D − ΔC. At D = 262,144 that
  is 50,484 − ΔC.
