# Conditional Compilation Guide

**User's guide to the P2-uSD-FAT32-FS pragma system, feature flags, multi-compiler support, and debug output control.**

---

## Overview

The P2-uSD-FAT32-FS driver uses a conditional compilation system to let you include only the features your application needs. The core driver compiles to ~24 KB with just filesystem operations, and each flag adds its own code on top. The Propeller 2 has 512 KB of hub RAM, so size isn't usually a constraint, but the mechanism keeps the driver well-organized and gives us control over what ships in the binary. The flags are plain code gates: the size of any one build is read from the compiler's listing, not from this guide.

Feature flags are declared in your **top-level application file** (the file that contains `_CLKFREQ` and the `OBJ` declaration for the driver). The flags propagate down to the driver at compile time using `#pragma exportdef` directives.

---

## Feature Flags

### Available Flags

| Flag | What It Enables | Category | Size |
|------|-----------------|----------|------|
| `SD_INCLUDE_ASYNC` | Non-blocking file I/O: `startReadHandle()`, `startWriteHandle()`, `isComplete()`, `getResult()`, `cancelAsync()` | **Application** | ~1 KB |
| `SD_INCLUDE_DEFRAG` | Defragmentation: `fileFragments()`, `isFileContiguous()`, `compactFile()`, `createFileContiguous()` | **Application** | ~1 KB |
| `SD_INCLUDE_RAW` | Raw sector read/write, `initCardOnly()`, multi-block CMD18/CMD25 | Utility | ~2 KB |
| `SD_INCLUDE_SPEED` | High-speed mode switch via CMD6 (up to 50 MHz SPI) | Utility | ~2 KB |
| `SD_INCLUDE_REGISTERS` | Card register access: CID, CSD, SCR, SD Status | Utility | ~3 KB |
| `SD_INCLUDE_HEALTH` | Card- and transfer-health readings a SHIPPED program may report: CRC match/mismatch/retry counts, the command-CRC probe verdict, last-command diagnostics, busy timings — **observation only, and shippable** | Utility | ~2 KB |
| `SD_INCLUDE_ADVANCED` | Bounded controls that make an uncooperative or out-of-spec card cooperate: `setBusyCeiling()` / `getBusyCeiling()`, `setCommandCRCChecking()` / `commandCRCChecking()`, `setCRCValidation()` / `crcValidation()`. **These change what the driver does, every value they accept is bounded and documented, the default is the safe one, and a setting that gives up a safeguard says what it gives up (a CRC check turned off lets a block damaged on the wire through). A product may ship it** | Utility | - |
| `SD_INCLUDE_DEBUG` | Debug/diagnostic methods and CRC error getters — **observation only**. Implies `SD_INCLUDE_HEALTH` | Diagnostic | ~8 KB |
| `SD_INCLUDE_INSTRUMENT` | Characterization knobs: streamer phase, CMD13 policy, speed ceiling. **These change what the driver does, and a wrong value can corrupt a sector without an error** | Diagnostic | ~0.6 KB |
| `SD_INCLUDE_TEST_HOOKS` | Fault injection (make a named sector's read or write fail on purpose) **and the destructive card operations**: `debugZeroRootSector()`, `debugEraseBlock()`, `debugFreeLostCluster()` | Test | ~1 KB |
| `SD_INCLUDE_STACK_CHECK` | Worker cog stack depth measurement: a sentinel fill per `start()` and an end-mark check by the worker before each command. Adds `workerStackState()`, `workerStackEndMark()` and `workerQueue()` (the hub address of the worker's arrival-queue block -- head, tail, serving cog, serving command -- for an outside observer) | Diagnostic | ~1 KB |
| `SD_INCLUDE_STACK_REPORT` | Measurement-build flag, normally given as a compile-line define (`-D SD_INCLUDE_STACK_REPORT`). Implies `SD_INCLUDE_STACK_CHECK` and enlarges the worker stack | Diagnostic | — |
| `SD_WRITE_TRACE` | Test-only measurement arm, given as a compile-line define (or exported by a probe) and never on in a shipped build: records, for each CMD24 attempt of the last single-block write, the raw bytes the driver saw — the byte read with CS high and the byte read after CS fell before the frame, the R1, the CRC sent, the data-response wait's count, last byte and first non-`$FF` bytes, and the busy wait's count, last byte and first bytes — and adds `getWriteTrace()`. It adds work inside the write's timed byte sequences: single hub stores of bytes the code already holds, a compare and an increment of a hub-resident local on every poll of the data-response and busy waits (their frames are larger), one store of a pointer at the write-error path and after the last attempt's busy wait, and the CRC store after the CRC bytes (the burst-expiry path included). Outside those sequences it fills its table twice at the top of a write and works the derived fields out after the post-write status check. The cost is unmeasured, and the build shifts the hub layout, so it is a measurement build, not a bystander. The table reads 0s before any write, can be refilled by the worker's own writes (the idle flush), and persists across `stop()`/`start()` until the next write | Test | — |
| `SD_INCLUDE_ALL` | Convenience: enables exactly nine flags (`ASYNC`, `DEFRAG`, `RAW`, `REGISTERS`, `SPEED`, `DEBUG`, `HEALTH`, `ADVANCED` and `INSTRUMENT`) and nothing else | All | - |

**Application** flags add user-facing capabilities to your program. **Utility** flags support standalone tools (format, benchmark, card characterization) and the bounded controls and readings a product may ship. **Diagnostic** flags are for development and debugging. The **Test** flag is for the regression suites and belongs in no shipped program.

`SD_INCLUDE_ALL` does **not** enable `SD_INCLUDE_TEST_HOOKS`, `SD_INCLUDE_STACK_CHECK` or `SD_INCLUDE_STACK_REPORT`. A program that wants one of them names it alongside `ALL`. The driver's preprocessor preamble (`micro_sd_fat32_fs.spin2`, the block that begins `#ifdef SD_INCLUDE_ALL`) is the source of truth for the list.

`SD_INCLUDE_TEST_HOOKS` is deliberately **not** enabled by `SD_INCLUDE_DEBUG` or by `SD_INCLUDE_ALL`. A debug build is a legitimate thing to ship -- diagnostic getters are how you get field data back from a card that misbehaves in the wild. The test hooks are not: they include methods whose whole purpose is to corrupt the next write, and a shipped product has no business being able to do that on request. Keeping them on their own flag means turning on field diagnostics never turns on fault injection.

The same flag carries the three **destructive card operations**, `debugZeroRootSector()`, `debugEraseBlock()` and `debugFreeLostCluster()`. They do not make an operation fail -- they *succeed*, and take the card's contents with them. The objection is word-for-word the one above, with a strictly larger blast radius, so they answer to the same flag. The first two were behind `SD_INCLUDE_DEBUG` until v2.0.0; a program that calls any of the three needs `#pragma exportdef SD_INCLUDE_TEST_HOOKS`, even if it also exports `SD_INCLUDE_ALL`. `debugFreeLostCluster()` zeroes one cluster's cell in both FAT copies and counts it free, so a regression suite can return a cluster its own injected failure left lost; it does not check that the cluster is really lost, which is why it is destructive.

### Which flag does a method go behind? — the observe / alter / break test

**This is the rule to apply to any new method, and it decides placement by what the method
*does*, never by where it happens to sit in the file.** Flags sit at points on one
axis, and the axis is *what a build carrying this flag is safe to do*:

| flag | the method... | is a build carrying it shippable? |
|---|---|---|
| `SD_INCLUDE_HEALTH` | **observes, and a product may want it** — the readings a shipped program reports about the card in front of it | **Yes.** This is the tier a product ships |
| `SD_INCLUDE_DEBUG` | **observes** — reports state the driver already computes, at a detail only we want | **Yes.** This is how field data comes back from a card misbehaving in the wild |
| `SD_INCLUDE_ADVANCED` | **alters, within bounds**: a control a product may need to make an uncooperative or out-of-spec card cooperate; every value it accepts is bounded and documented, the default is the safe one, and a value that gives up a safeguard (a CRC check off) does so by name and says what it gives up | **Yes.** A product may ship it |
| `SD_INCLUDE_INSTRUMENT` | **alters** — changes what the driver does, or reconfigures hardware | **No.** Characterization only |
| `SD_INCLUDE_TEST_HOOKS` | **breaks** — makes a named operation fail on purpose, *or* destroys card contents on request | **Never.** Regression suites and destructive probes only |

**Apply it as three questions, in order:**

0. **Does the method destroy card contents, or make an operation fail, on request?** Erasing a
   region, zeroing a directory sector, arming an injected read or write failure — all belong to
   a build a product must never be. → `SD_INCLUDE_TEST_HOOKS`.
1. **Does the method change what the driver does?** Setting a knob, reconfiguring a smart pin,
   disabling a production rule, lifting a ceiling — all *alter*. Then ask one more thing: **is it
   a bounded control a product may ship for a card that is out of specification, with every
   value it accepts bounded and documented and none able to corrupt data silently?** The busy
   ceiling (2000 to 60000 ms), the card's CRC checking and the host's read-data CRC check pass.
   → `SD_INCLUDE_ADVANCED`. Otherwise → `SD_INCLUDE_INSTRUMENT`.
2. **If it only observes: does the state it reads exist in a build without the instrument flag?**
   - **Yes** — it reads production state. → `SD_INCLUDE_DEBUG`.
   - **No** — it reads a knob that only exists when the instrument is compiled in, so it
     *cannot* compile without it. → `SD_INCLUDE_INSTRUMENT`, by necessity rather than by category.

**Why the split is drawn at "alters", and not somewhere more convenient.** A debug build is a
legitimate thing to ship, and the reason is stated above for `SD_INCLUDE_TEST_HOOKS`: fault
injection has no place in a product. The instrument flag fails the same test by a quieter
mechanism. `debugSetAlignDelayOffset` moves the streamer phase; a wrong value there does not raise
an error, it produces **silent whole-sector corruption**. (`debugSetSampleMode` sits on the same
flag, but bytes are sampled on-edge whatever it sets; see `SPI-PHASE-MARGIN-API.md`.) Fault injection at least announces itself. A mis-tuned phase does not. So the
capability to alter belongs on a flag a product does not carry — and *observing* stays on the flag
a product may.

**The consequence, and it is deliberate: `SD_INCLUDE_INSTRUMENT` is not simply "the rest of the
debug block."** When the flag was minted, eight read-only getters — `debugGetCurrentHp`,
`debugGetEffectiveSampleMode`, `debugGetEffectiveAlignDelay`, `debugGetEffectiveTxAlignDelay`,
`getStatusChecksSkipped`, `getLastBusyMs`, `getLastBusyPolls`,
`getLastBusyTimedOut` — **stayed on the observing flags even though they sat inside the same
region of the file as the knobs.** Every one reports state a production build genuinely computes,
so every one passes question 2. (The last four are `SD_INCLUDE_HEALTH` readings today, and lost the
`debug` prefix with the move, as did `getWriteRefusedCount()`, `getWriteRefusedSector()`,
`getLastBusyTicks()` and `getLastBusyTicksMs()`; they run outside the timed windows.)
`getStatusChecksSkipped` is the clearest case: it counts
writes that returned SUCCESS *without being verified*, which is a correctness datum a field
diagnosis needs and a characterization run merely happens to use.

Two `debugGet*` methods went the other way for the same reason applied honestly —
`debugGetTxAlignDelay` and `debugGetTxWypinEarly` each read a variable
that only exists in an instrumented build, so question 2 answers *no* and they move.
(Two more were classified here and then removed outright in v2.0.0, each with its setter.
`debugGetKeepCsOnBusyTimeout` went with the busy-timeout CS fork it selected: the proposal that
pair existed to measure was measured and refuted, so the fork had no question left to ask.
`debugGetBusyPollLimit` went with `debugSetBusyPollLimit()` and the busy-wait poll limit, which
gave up on a write the card was still programming. `debugSetWriteTimeout()` went later, with no
caller left: `setBusyCeiling()` covers the write wait up to 60 s, and it is an `SD_INCLUDE_ADVANCED`
control.)

**Why "destroys" is a second entry on the third row and not a fourth flag.** Fault injection
*breaks* — it makes a named operation fail. `debugEraseBlock()` and `debugZeroRootSector()` do the
opposite: they **succeed**, and the card's contents are gone. Read literally, the third row did not
cover them, which is why they sat on `SD_INCLUDE_DEBUG` until v2.0.0. But the axis is not really
*how* the method misbehaves; the shippability column is the axis, and it asks **what a build
carrying this flag is safe to do**. On that question the two are identical: a shipped product has
no business being able to ask for either, and the destructive operations are the larger blast
radius of the two. Minting a fourth symbol needs evidence of a coherent collection to hold — three
methods and their worker-side helpers is not that, and a flag nothing ships is not made safer by
being split in half. So the third row reads *breaks **or** destroys*, and the flag stays one flag. If a genuine
collection of destructive operations ever accumulates, that is the evidence, and this paragraph is
the place the split gets argued.

⛔ **Do not place a method by which `#ifdef` block it currently falls inside.** File position
records where someone once put it; the test above records what it is. Where the two disagree, the
test wins and the block boundary moves.

### ⭐ `SD_INCLUDE_TEST_HOOKS` stands alone — and until v2.0.0 it did not

Every method behind this flag — the twelve fault-injection `setTest*`/`getTest*` methods and the
three destructive operations — compiles from `SD_INCLUDE_TEST_HOOKS` **by itself**, with no other
flag set.

**That was not true before v2.0.0, and the failure is worth recording because nothing could see
it.** The fault-injection block was physically nested inside the `SD_INCLUDE_DEBUG` region while
its own section marker read `[SD_INCLUDE_TEST_HOOKS]`. A `TEST_HOOKS`-only build therefore compiled
**none** of it: the marker named one flag and the enclosing `#ifdef` enforced another. No check
caught it and no build failed, because **every consumer that exports `TEST_HOOKS` also exports
`SD_INCLUDE_ALL`** — so the broken combination was one nobody had ever built.

It surfaced only when the destructive operations were moved here and gated on `TEST_HOOKS` alone:
the two halves of one flag then behaved differently. Measured both ways before and after — a
`TEST_HOOKS`-only top-level calling `setTestForceReadError`, `setTestFailSector`, `clearTestErrors`,
`debugEraseBlock` and `debugZeroRootSector` now compiles, and a `DEBUG`-only build is unchanged.

⛔ **The general lesson, and it applies to every flag here:** a section marker is a comment. The
`#ifdef` that encloses it is the truth. Where a block's marker and its enclosing gate disagree, the
gate wins silently — and a flag combination nobody builds is a flag combination nobody tests.

### Flag Dependencies

`SD_INCLUDE_SPEED` **requires** `SD_INCLUDE_REGISTERS`. The driver enforces this at compile time -- if you enable SPEED without REGISTERS, you get a clear compilation error:

```
SD_INCLUDE_SPEED_REQUIRES_SD_INCLUDE_REGISTERS
```

`SD_INCLUDE_INSTRUMENT` **implies** `SD_INCLUDE_DEBUG` — the driver defines it for you. An
instrument build is a superset of a diagnostic one: the knobs are only useful next to the
getters that read back what they did. It **is** included by `SD_INCLUDE_ALL`.

⛔ **Because the implications run one way only, a field's WRITE sites must be gated at or
below the tier of its lowest-tier READER.** `SD_INCLUDE_DEBUG` implies `SD_INCLUDE_HEALTH`
and not the reverse, so a getter gated at HEALTH whose backing field is written only under
DEBUG still compiles in a HEALTH-only build — with every writer gone. It then returns the
zero-initialised DAT value, and for a diagnostic that zero is a *plausible reading*, not an
obvious null. HEALTH-only is a shipping configuration, so this reaches users. Run
`tools/check_gate_tiers.sh` to detect it; the check derives the implication graph from the
driver's own preprocessor block and cross-checks it against this document.

The rule has one carve-out, and it is about the CODE PATH rather than the flag: a write whose
**enclosing method is itself gated** above the reader is fine, because in the reader's build
that method does not exist and there is nothing for it to record. `diag_crc_matches` is the
example — incremented at HEALTH in the normal read paths, and again inside `readSectorSlow`,
a `PRI` that lives entirely behind `#ifdef SD_INCLUDE_DEBUG`. A HEALTH build has no slow-read
path, so the HEALTH getter still returns a complete count. Contrast `getWriteDiag`: its writes
sit inside `writeSector`, an ungated method every build runs, so the carve-out cannot apply —
and they are gated at `SD_INCLUDE_HEALTH`, the getter's own tier, which is what the rule
requires. Gating them at `SD_INCLUDE_DEBUG` would be the inversion this section forbids.

`SD_INCLUDE_ADVANCED` is independent and implies nothing: it can be enabled alongside any other flags or alone. It **is** included by `SD_INCLUDE_ALL`. A product that needs one of its controls names it, as a program that needs `setBusyCeiling()` for a slow card does; `SD_INCLUDE_INSTRUMENT` does **not** carry it.

`SD_INCLUDE_ASYNC` is independent — it can be enabled alongside any other flags or alone. It **is** included by `SD_INCLUDE_ALL`.

`SD_INCLUDE_DEFRAG` is independent — it can be enabled alongside any other flags or alone. It **is** included by `SD_INCLUDE_ALL`.

`SD_INCLUDE_STACK_CHECK` is independent and is **not** included by `SD_INCLUDE_ALL`. It must be enabled separately when needed. `SD_INCLUDE_STACK_REPORT` implies it.

**What `SD_INCLUDE_STACK_CHECK` costs, and where.** The cost is on the worker cog. Each `start()` folds the previous session's depth into a retained peak, fills the worker stack with a sentinel and writes an end mark one long past it. Before dispatching each command the worker checks that end mark, outside the timed windows, and halts itself without publishing a status if it is broken. `send_command` carries none of it. Reading the depth costs the worker nothing: `reportStackDepth()` scans the stack in hub on the calling cog and sends no command, so it answers while the worker is busy and after it has stopped. It returns the depth in longs, `-1` if the worker has never run, or `-2` in a build without the instrument. `workerStackState()`, `workerStackEndMark()` and `workerQueue()` exist only in `SD_INCLUDE_STACK_CHECK` builds.

**Diagnostics that depend on the build.** These exist only at the tier shown:

| Diagnostic | Present in |
|------------|-----------|
| `getLastCMD12PreCapture()`, `getLastCMD13PreCapture()` and the bytes behind them | `SD_INCLUDE_DEBUG` builds only. Other builds send the same bytes and keep nothing |
| `waitBusyComplete()`'s MISO poll count and `GETCT` bracket, recorded after the busy loop (read back through `getLastBusyPolls()` and `getLastBusyTicks()`, which are `SD_INCLUDE_HEALTH` getters) | Recorded only in `SD_INCLUDE_HEALTH` builds and above |
| The wait records and the recovery counts (`getLongestWaitMs()`, `getLastWaitMs()`, `getOverSpecCount()`, `getRecoveryCounts()`, `getRecoveryDetail()`, `getLastRecovery()`) | Written, and held, only in `SD_INCLUDE_HEALTH` builds and above. `cardState()` is core, and so are the fields the driver's own logic reads (the hand-back status, the busy ceiling and the recovery budget's clock) |
| The multi-block read and write failure statuses, and the sector count `readSectorsRaw()`/`writeSectorsRaw()` report | `SD_INCLUDE_RAW` builds only |

A multi-block write ends with the `$FD` Stop Tran token on the normal path, and with CMD12 after the card refused a block (`$0B`) or reported a write error (`$0D`); the CMD12 getters (`getLastCMD12R1()`, `getLastCMD12Result()`, `getLastCMD12Capture()`, all `SD_INCLUDE_DEBUG`) report a write's CMD12 stop as they report a read's, and `getTestCmd12StopCount()` (`SD_INCLUDE_TEST_HOOKS`) counts the CMD12 stops sent.

### What the Core Driver Includes (No Flags)

With no feature flags, the driver provides all standard filesystem operations:

- `mount()` / `unmount()`
- `createFileNew()` / `openFileRead()` / `openFileWrite()`
- `readHandle()` / `writeHandle()` / `seekHandle()`
- `closeFileHandle()` / `syncHandle()`
- `deleteFile()` / `renameFile()` / `moveFile()`
- `makeDirectory()` / `changeDirectory()` / `readDirectory()`
- `fileSize()` / `freeSpace()` / `freeSpaceExact()` / `sectorsPerCluster()` / `error()`
- `cardWarnings()` / `cardCapabilities()` — what the init-time probes found out about this card
- `lastStatusUnverified()` — which transfers ended without the card's status being checked (core: the sites that skip the check record it in every build)
- `cardState()`: the driver's own record of the card's state (`CST_READY`, `CST_UNCONFIRMED` or `CST_NEEDS_POWER_CYCLE`) and why. Core because every call answers `E_CARD_NEEDS_POWER_CYCLE` from that state, and a program that gets the code needs the state to act on it
- The card's CRC checking is **on** at mount for a card that proves it enforces it, in every build: the capability probe that decides whether the card can be asked runs in every init beside the CMD13 and CMD23 probes, and `cmd()` builds every command frame in every build. The single-block write retry that a refused block triggers is core for the same reason; only its reading, `getWriteCRCRetryCount()`, is `SD_INCLUDE_HEALTH`. The *controls* over it, `setCommandCRCChecking()` and `commandCRCChecking()` (CMD59, the card-side check of the CRC-7 we send with every command **and of the CRC-16 we send with every block of write data**), are `SD_INCLUDE_ADVANCED`
- `volumeFlagsAtMount()` — what the mount found about the volume: `VF_NOT_CLEAN` ($01) and `VF_DISK_ERROR` ($02), the volume's own state flags and the answer to "should my application run fsck on this card?", and `VF_LABEL_UNREAD` ($04) and `VF_FSINFO_UNREAD` ($08), which say a read the mount made failed (the root directory's scan for the volume label; the FSInfo sector). Core rather than `SD_INCLUDE_HEALTH` because what a mount found is part of its outcome, not telemetry about the card: a shipped program that checks for a dirty volume needs it in every build. It returns `E_NOT_MOUNTED` when no volume is mounted
- `reportStackDepth()` — compiled in every build. Without `SD_INCLUDE_STACK_CHECK` it returns `-2` (this build carries no stack instrumentation), where v1.7.0 had it only in a `STACK_CHECK` build; `-1` still means "instrumented, and the worker has not run yet", so the two answers stay different
- `driverVersion()` / `driverVersionString()` — present in every build, including this one, so a core-only driver can still identify itself

This is sufficient for the vast majority of applications. The example programs (`src/EXAMPLES/`) use no feature flags at all.

### SD_INCLUDE_ASYNC — Non-Blocking File I/O

Unlike the other feature flags (which enable diagnostic, debug, or low-level access), `SD_INCLUDE_ASYNC` adds **application-level functionality**: the ability to start a read or write and keep your cog running while the SD card completes the transfer.

This matters for embedded applications where the calling cog has real-time work — sensor polling, control loops, display updates — that can't pause for 5-50ms while the SD card finishes a sector write.

**Enable it:**

```spin2
#pragma exportdef SD_INCLUDE_ASYNC

OBJ
    sd : "micro_sd_fat32_fs"
```

**Use it — async write pattern:**

```spin2
PUB data_logger() | handle, status, bytes
    handle := sd.createFileNew(@"LOG.CSV")
    if handle < 0
        report_error(handle)                ' no file: nothing to log to
        return

    repeat
        acquire_sensor_data()

        ' Start the write — returns immediately; a failed start leaves nothing to wait for
        status := sd.startWriteHandle(handle, @sensor_buf, 512)
        if status < 0
            report_error(status)
            next

        ' Cog keeps running at full 320 MHz while SD card writes
        repeat
            process_control_loop()
            update_display()
        until sd.isComplete()

        ' Collect the result: this ends the operation and frees this cog to call the driver again
        bytes := sd.getResult()
        if bytes < 512
            report_error(bytes)             ' a negative error code, or a short count
```

**The 5 async methods:**

| Method | Purpose |
|--------|---------|
| `startReadHandle(handle, buffer, count)` | Begin async read, returns `PENDING` (1) |
| `startWriteHandle(handle, buffer, count)` | Begin async write, returns `PENDING` (1) |
| `isComplete()` | Non-blocking poll — returns TRUE when done |
| `getResult()` | Get byte count (or error) and end the operation |
| `cancelAsync()` | Discard the result and end the operation |

**Key rule:** Always call `getResult()` or `cancelAsync()` after starting an async operation. The driver holds no lock for it and one cog's operation never blocks another cog's call: each cog has its own slot, so several cogs can have an operation outstanding at once. But the operation belongs to the cog that started it, and until that cog collects or cancels it, every other call *from that cog* (a read, a close, `unmount()`, a second start) returns `E_ASYNC_BUSY` at once; only `isComplete()`, `getResult()`, `cancelAsync()` and `stop()` are exempt. An operation a cog leaves uncollected ends when that cog stops.

### SD_INCLUDE_DEFRAG — File Defragmentation

`SD_INCLUDE_DEFRAG` adds the ability to query, prevent, and repair file fragmentation. This is critical for the P2 boot file (`_BOOT_P2.BIX`) which must be stored in contiguous sectors, and beneficial for any file where multi-block CMD18/CMD25 transfer performance matters.

**Enable it:**

```spin2
#pragma exportdef SD_INCLUDE_DEFRAG

OBJ
    sd : "micro_sd_fat32_fs"
```

**Use it — boot file contiguity check:**

```spin2
PUB ensure_boot_contiguous() | result
    if not sd.isFileContiguous(@"_BOOT_P2.BIX")
        result := sd.compactFile(@"_BOOT_P2.BIX")
        if result < 0
            debug("Compaction failed: ", sdec_(result))
```

**The 4 defrag methods:**

| Method | Purpose |
|--------|---------|
| `fileFragments(p_path)` | Count non-contiguous runs in a file's cluster chain (1 = contiguous) |
| `isFileContiguous(p_path)` | Returns TRUE if fragment count is 1 |
| `compactFile(p_path)` | Relocate file's clusters into a contiguous chain (with read-back verify) |
| `createFileContiguous(p_path, file_size)` | Create a new file with pre-allocated contiguous clusters |

**Key rules:**
- `compactFile()` requires the file to be **closed** (no active handles) — returns `E_FILE_OPEN_FOR_COMPACT` otherwise
- `compactFile()` performs mandatory read-back verification after every cluster copy — a corrupted boot file bricks the device
- `createFileContiguous()` requires knowing the file size upfront — returns `E_NO_CONTIGUOUS_SPACE` if no run of sufficient length exists
- The driver also uses **next-fit allocation** (unconditional, no flag needed) to prevent fragmentation during normal writes

---

## How to Enable Features

### Simple Case (pnut-ts only)

If you only need to compile with pnut-ts (the primary compiler for this project), enabling features is straightforward. Place the `#pragma exportdef` directives **before** your `OBJ` declaration:

```spin2
CON
    _CLKFREQ = 320_000_000
    SD_CS = 60, SD_MOSI = 59, SD_MISO = 58, SD_SCK = 61

' Enable raw sector access and debug diagnostics
#pragma exportdef SD_INCLUDE_RAW
#pragma exportdef SD_INCLUDE_DEBUG

OBJ
    sd : "micro_sd_fat32_fs"
```

Or to enable everything:

```spin2
#pragma exportdef SD_INCLUDE_ALL

OBJ
    sd : "micro_sd_fat32_fs"
```

### When Your File Also Needs the Flag Locally

`#pragma exportdef` propagates a flag to child objects (the driver). It does **not** define the flag in your own file. If your top-level code also has `#ifdef` blocks that check a flag, you need **both** directives:

```spin2
' Make it available locally AND propagate to the driver
#define SD_INCLUDE_STACK_CHECK
#pragma exportdef SD_INCLUDE_STACK_CHECK

OBJ
    sd : "micro_sd_fat32_fs"

PUB go() | depth
    sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK)

    ' This #ifdefneeds the local #defineto work:
#ifdef SD_INCLUDE_STACK_CHECK
    depth := sd.reportStackDepth()
    debug("Stack depth: ", udec(depth))
#endif
```

The rule is simple:

| Directive | Scope | Purpose |
|-----------|-------|---------|
| `#define` | Current file only | Controls `#ifdef` guards in your file |
| `#pragma exportdef` | Child objects (OBJ) | Makes the flag visible to the driver |

If your application code doesn't use `#ifdef` blocks for the flag (the common case), you only need `#pragma exportdef`.

### One Driver, Declared More Than Once

`micro_sd_fat32_fs` is a `DAT` singleton: one arrival queue, two hardware locks, one worker cog and one set of SPI pins. Yet a program that uses the driver *and* a utility object declares it more than once, because each utility declares the driver itself. The demo shell (`src/DEMO/SD_demo_shell.spin2`) is the shipped example: it declares the driver directly, and `isp_fsck_utility` and `isp_format_utility` declare it again, so one binary holds **three** declarations of it.

That shape works only because the compiler **merges byte-identical objects into a single copy**. Two declarations are byte-identical when the object is the same and every constant they override and every feature flag in force are the same. The flags you export with `#pragma exportdef` from the top-level file reach every declaration alike, so the usual case merges. Merging is a property of the compiler, not a guarantee of the language, and when it fails the binary holds **two drivers**: two queues, two sets of locks, two worker cogs, and only one of them can own the pins. That is fatal, and nothing at build time says so.

The rule for a program of your own that declares the driver and a utility together:

- Export your feature flags from the top-level file with `#pragma exportdef`, and the utility's required ones too (the format utility needs `SD_INCLUDE_RAW` and `SD_INCLUDE_HEALTH`; see `SD-CARD-UTILITIES.md`). Do not define a flag in only one of the declaring files.
- Do not override a driver constant (such as `MAX_OPEN_FILES`) on one declaration and not on the others. If you override one, override it identically on every declaration of the driver.
- Check the result in the compiler's map file: in a pnut-ts build, the driver should appear as **one** image in the memory layout's image table, with an instance path for each declaration. Two rows for it is the failure. The project's source repository carries a script that checks this for every top-level program it ships (`tools/check_single_driver.sh`).

The demo shell keeps this shape as it is: the driver's design is one instance per program, and the merge is what lets the utilities declare it beside your own declaration.

---

## Multi-Compiler Support

The project supports three Spin2 compilers. Each handles flag propagation differently, so the codebase uses a three-branch conditional pattern to set flags correctly for whichever compiler is building the code.

### The Three Compilers

| Compiler | Built-in Define | Flag Propagation |
|----------|----------------|------------------|
| **Spin Tools IDE** (not verified for 2.0) | `__SPINTOOLS__` | `#define` is documented to propagate to child objects |
| **flexspin** | `__FLEXSPIN__` | Requires both `#define` and `#pragma exportdef` |
| **pnut-ts** | *(neither defined)* | `#pragma exportdef` alone propagates; add `#define` only if the file itself tests the flag (case insensitive) |

**What v2.0.0 verified.** v2.0.0 is certified on hardware with pnut-ts. flexspin 7.6.1 (build `12c2f78`) is compile-checked, not run on hardware, for the programs a user runs and the driver as they configure it: the demo shell, the four examples and the utilities each build with it in its Nu bytecode mode (`flexspin -2nu`) and fit hub RAM. In flexspin's default native mode (`-2`) the demo shell is larger than the P2's 512 KB of hub RAM and does not fit; the examples and utilities build and fit in either mode. A driver feature that none of those programs selects is not compiled by this check. The regression suites and their test framework are built with pnut-ts only. Spin Tools is not verified for 2.0: it is an IDE and does not run as a command-line compiler, so no scripted check covers it. Everything this guide says about Spin Tools is how the IDE is documented to behave, not something this release exercised.

All three compilers accept lowercase directives. The project uses lowercase throughout for consistency with standard preprocessor conventions.

### Why Three Branches?

The compilers differ in flag propagation semantics:

- **Spin Tools** `#define` is documented to export to child objects automatically (not verified for 2.0). flexspin and pnut-ts require an explicit `#pragma exportdef` to propagate flags.
- **flexspin** requires both `#define` (local) and `#pragma exportdef` (propagation).
- **pnut-ts** directives are case insensitive. Only `#pragma exportdef` is needed (add `#define` if the flag is used locally).

### The Standard Pattern

Here is the three-branch pattern used throughout the project. This example enables `SD_INCLUDE_RAW` and `SD_INCLUDE_DEBUG`:

```spin2
#ifdef __SPINTOOLS__
#define SD_INCLUDE_RAW
#define SD_INCLUDE_DEBUG
#elseifdef __FLEXSPIN__
#define SD_INCLUDE_RAW
#pragma exportdef SD_INCLUDE_RAW
#define SD_INCLUDE_DEBUG
#pragma exportdef SD_INCLUDE_DEBUG
#else
#pragma exportdef SD_INCLUDE_RAW
#pragma exportdef SD_INCLUDE_DEBUG
#endif
```

What each branch does:

- **Spin Tools branch** (`__SPINTOOLS__`): Uses `#define` only. The IDE is documented to propagate defines to child objects, so no explicit export is needed. This branch is not verified for 1.8.

- **flexspin branch** (`__FLEXSPIN__`): Uses `#define` for the local definition plus `#pragma exportdef` to propagate to child objects. Both are required.

- **pnut-ts branch** (`#else`): The fallback. Uses `#pragma exportdef` to propagate to the driver. Adds `#define` only if the current file itself needs to test the flag with `#ifdef`.

### Pattern Variations in the Codebase

**Selective features** (e.g., speed tests need SPEED + REGISTERS):

```spin2
#ifdef __SPINTOOLS__
#define SD_INCLUDE_SPEED
#define SD_INCLUDE_REGISTERS
#elseifdef __FLEXSPIN__
#define SD_INCLUDE_SPEED
#pragma exportdef SD_INCLUDE_SPEED
#define SD_INCLUDE_REGISTERS
#pragma exportdef SD_INCLUDE_REGISTERS
#else
#pragma exportdef SD_INCLUDE_SPEED
#pragma exportdef SD_INCLUDE_REGISTERS
#endif
```

**All features** (e.g., raw sector tests, format tests):

```spin2
#ifdef __SPINTOOLS__
#define SD_INCLUDE_ALL
#elseifdef __FLEXSPIN__
#define SD_INCLUDE_ALL
#pragma exportdef SD_INCLUDE_ALL
#else
#pragma exportdef SD_INCLUDE_ALL
#define SD_INCLUDE_STACK_CHECK
#pragma exportdef SD_INCLUDE_STACK_CHECK
#endif
```

Note: `SD_INCLUDE_STACK_CHECK` is added separately in the pnut-ts branch because `SD_INCLUDE_ALL` does not include it.

**Core only** (e.g., seek tests, directory tests with just stack check):

```spin2
#ifdef __SPINTOOLS__
#elseifdef __FLEXSPIN__
#else
#define SD_INCLUDE_STACK_CHECK
#pragma exportdef SD_INCLUDE_STACK_CHECK
#endif
```

The Spin Tools and flexspin branches are empty -- no optional features are enabled. The pnut-ts branch adds only the stack check diagnostic. The Spin Tools branch is not verified for 1.8.

**No flags at all** (e.g., seek tests): Some test files omit the three-branch block entirely. They compile with the core-only driver, which is all they need.

### If You Only Use One Compiler

If your project only targets one compiler, you can simplify:

**pnut-ts only:**
```spin2
#pragma exportdef SD_INCLUDE_RAW
#pragma exportdef SD_INCLUDE_DEBUG

OBJ
    sd : "micro_sd_fat32_fs"
```

**flexspin only:**
```spin2
#define SD_INCLUDE_RAW
#pragma exportdef SD_INCLUDE_RAW
#define SD_INCLUDE_DEBUG
#pragma exportdef SD_INCLUDE_DEBUG

OBJ
    sd : "micro_sd_fat32_fs"
```

**Spin Tools only:**
```spin2
#define SD_INCLUDE_RAW
#define SD_INCLUDE_DEBUG

OBJ
    sd : "micro_sd_fat32_fs"
```

The three-branch pattern is only needed when the same source must compile under multiple compilers.

---

## How the Driver Uses Feature Flags

Inside the driver (`micro_sd_fat32_fs.spin2`), each optional feature is completely enclosed in `#ifdef` / `#endif` blocks. When a flag is not defined, the compiler removes all related code: public methods, private methods, worker cog command handlers, and command code constants.

### SD_INCLUDE_ALL Expansion

The driver expands `SD_INCLUDE_ALL` into exactly nine individual flags. `SD_INCLUDE_INSTRUMENT` implies `DEBUG` and `DEBUG` implies `HEALTH`, in the lines that follow the expansion:

```spin2
#ifdef SD_INCLUDE_ALL
#ifndef SD_INCLUDE_ASYNC
#define SD_INCLUDE_ASYNC
#endif
#ifndef SD_INCLUDE_DEFRAG
#define SD_INCLUDE_DEFRAG
#endif
#ifndef SD_INCLUDE_RAW
#define SD_INCLUDE_RAW
#endif
#ifndef SD_INCLUDE_REGISTERS
#define SD_INCLUDE_REGISTERS
#endif
#ifndef SD_INCLUDE_SPEED
#define SD_INCLUDE_SPEED
#endif
#ifndef SD_INCLUDE_DEBUG
#define SD_INCLUDE_DEBUG
#endif
#ifndef SD_INCLUDE_HEALTH
#define SD_INCLUDE_HEALTH
#endif
#ifndef SD_INCLUDE_ADVANCED
#define SD_INCLUDE_ADVANCED
#endif
#ifndef SD_INCLUDE_INSTRUMENT
#define SD_INCLUDE_INSTRUMENT
#endif
#endif
```

The `#ifndef` guards prevent double-definition if you happen to enable both `SD_INCLUDE_ALL` and an individual flag.

### Gated Sections

**The driver has no numbered sections.** It is organized into `CON ' ---- <name> ----` marker
blocks and nothing else — 25 of them, greppable with `grep -n "^CON ' ----"
src/micro_sd_fat32_fs.spin2`. Optional features occupy their own marker blocks, keyed below by the
marker text itself rather than by an invented number:

| CON marker | Flag | Public Methods |
|---|---|---|
| `Raw Sector Access [SD_INCLUDE_RAW]` | `SD_INCLUDE_RAW` | `initCardOnly()`, `readSectorsRaw()`, `writeSectorsRaw()`, `cardSizeSectors()`, `readCardStatusRaw()` |
| `Card Registers [SD_INCLUDE_REGISTERS]` | `SD_INCLUDE_REGISTERS` | `readCIDRaw()`, `readCSDRaw()`, `readSCRRaw()`, `readSDStatusRaw()`, and the facts read from the CSD and CID: `getReadTimeout()`, `getWriteTimeout()` (the card's own figure, Physical Layer 4.6.2.2), `getCardMaxSpeed()`, `getManufacturerID()`, `eraseBlockSectors()` |
| `Speed Control [SD_INCLUDE_SPEED] + Card Info` | `SD_INCLUDE_SPEED` | `attemptHighSpeed()`, `checkHighSpeedCapability()`, `readSwitchStatusRaw()`, `readSwitchResultRaw()`, `setSPISpeed()`, `getSPIFrequency()`, `isHighSpeedActive()` |
| `Advanced controls [SD_INCLUDE_ADVANCED]` | `SD_INCLUDE_ADVANCED` | `setBusyCeiling()`, `getBusyCeiling()`, `setCommandCRCChecking()`, `commandCRCChecking()`, `setCRCValidation()`, `crcValidation()` |
| `Debug / Diagnostics [SD_INCLUDE_DEBUG]` | `SD_INCLUDE_DEBUG` for most; **`SD_INCLUDE_HEALTH`** for the field-health getters inside it | `SD_INCLUDE_DEBUG`: `getCmdR1Diag()`, `getCmdPreselectByte()`, `getCmd24PreselectByte()`, `getCmdLastR1()`, `debugReadSectorSlow()` (the last sits after the fault-injection block, under its own `SD_INCLUDE_DEBUG` gate). `SD_INCLUDE_HEALTH`: `getWriteDiag()`, `getWriteRejectCMD13()`, `getLastReplyFault()`, `getCommandCRCProbe()`, the busy readings `getLastBusyMs()`, `getLastBusyPolls()`, `getLastBusyTimedOut()`, `getLastBusyTicks()`, `getLastBusyTicksMs()`, and `getWriteRefusedCount()`, `getWriteRefusedSector()`, `getStatusChecksSkipped()`, `getStopReplyShifts()` -- so a HEALTH-only build, the tier a product ships, has both |
| `Fault injection [SD_INCLUDE_TEST_HOOKS]` | `SD_INCLUDE_TEST_HOOKS` | `setTestFailSector()`, `setTestForceReadError()`, `setTestForceWriteError()`, `setTestForceCmdCrcR1()`, `clearTestErrors()` |
| `Destructive card operations [SD_INCLUDE_TEST_HOOKS]` | `SD_INCLUDE_TEST_HOOKS` | `debugZeroRootSector()`, `debugEraseBlock()`, `debugFreeLostCluster()` |

If a flag is not defined, calling any of its methods causes a **linker error** at compile time. There is no silent failure -- you get a clear "method not found" message pointing you to the missing feature flag.

### Worker Cog Command Dispatch

The worker cog's command handler also uses `#ifdef` blocks around each feature's command cases. Only the command codes for enabled features exist in the dispatch table. Disabled command codes are not compiled, so they cannot be accidentally invoked.

---

## Enabling Debug Output

The P2-uSD-FAT32-FS driver and its associated files use the Spin2 `DEBUG_DISABLE` constant to control whether `debug()` statements produce output. This is a standard Spin2 mechanism -- when `DEBUG_DISABLE = 1`, the compiler removes all `debug()` calls from the binary.

### Driver Debug Is Disabled by Default

The driver uses `DEBUG_MASK = 0` for production:

```spin2
CON ' debug channel assignments for selective debug output
  DEBUG_MASK = 0              ' Production: all debug suppressed
```

With `DEBUG_MASK = 0`, no `debug[CH_xxx]()` statements compile — zero debug code in the binary. To enable debug, set `DEBUG_MASK` to include the channels you need (see "Selective Debug Output with DEBUG_MASK" below).

### Debug in Your Application Code

Your top-level application file has its **own** `DEBUG_DISABLE` setting, independent of the driver's. Most application and test files set `DEBUG_DISABLE = 0` to enable their own debug output:

```spin2
CON
    _CLKFREQ = 320_000_000
    DEBUG_DISABLE = 0              ' Enable debug output in this file

OBJ
    sd : "micro_sd_fat32_fs"      ' Driver still has DEBUG_DISABLE = 1

PUB go()
    debug("Starting application")  ' This WILL appear in debug output
    sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK)
    ' Internal driver debug() calls are still suppressed
```

Each `.spin2` file controls its own debug output independently. Setting `DEBUG_DISABLE = 0` in your file enables debug for **your code only**. The driver's internal debug statements remain suppressed regardless.

### Debug Settings Across the Project

The project files use these settings:

| File | Debug Control | Reason |
|------|--------------|--------|
| `micro_sd_fat32_fs.spin2` (driver) | `DEBUG_MASK = 0` | Channel-based; set non-zero to debug specific subsystems |
| `SD_example_*.spin2` (examples) | `DEBUG_DISABLE = 0` | Show progress/results to user |
| `SD_demo_shell.spin2` (demo) | `DEBUG_DISABLE = 1` | Uses serial terminal instead of debug |
| `isp_fsck_utility.spin2` | `DEBUG_DISABLE = 1` | Uses FIFO strings instead of debug |
| `isp_serial_singleton.spin2` | `DEBUG_DISABLE = 1` | Owns pin 62 for serial TX (conflicts with debug) |
| `SD_RT_*_tests.spin2` (tests) | `DEBUG_DISABLE = 0` (default) | Tests don't set it, so debug is enabled |

### How to See Driver-Internal Debug Output

If you need to see what the driver is doing internally (for deep debugging), set `DEBUG_MASK` to enable the channels you need:

```spin2
' In micro_sd_fat32_fs.spin2:
  DEBUG_MASK = (1 << CH_FILE) | (1 << CH_SECTOR)   ' Debug file I/O
```

**Important caveats:**

1. Enable at most 2-3 channels at a time. Any 3 channels combined stay under the 255 debug record compiler limit.

2. This is a **temporary diagnostic change** -- restore `DEBUG_MASK = 0` before committing.

3. An alternative approach: use the `SD_INCLUDE_HEALTH` feature flag to access the driver's field-diagnostic getters (`getWriteDiag()`, `getWriteRejectCMD13()`, `getLastReplyFault()`, `getCRCMismatchCount()`, `getCRCRetryCount()`, `getWriteCRCRetryCount()`, `getCommandCRCProbe()`). These methods return internal diagnostic state through the normal API, without needing to enable the driver's debug output, and `SD_INCLUDE_HEALTH` is the tier a product may ship. This is the recommended approach for production debugging. `SD_INCLUDE_DEBUG` implies `SD_INCLUDE_HEALTH` and adds the developer getters (`getCmdR1Diag()`, `getCmdLastR1()`, ...).

### SD_INCLUDE_DEBUG vs DEBUG_MASK

These are two different mechanisms that are easily confused:

| Mechanism | What It Controls | Scope |
|-----------|-----------------|-------|
| `SD_INCLUDE_DEBUG` | Whether debug **API methods** are compiled into the driver | Feature flag (compile-time) |
| `DEBUG_MASK` | Which `debug[CH_xxx]()` **print statements** compile | Driver-internal constant |

You can (and typically do) enable `SD_INCLUDE_DEBUG` while leaving `DEBUG_MASK = 0` in the driver. This gives you access to the debug API (diagnostic getters, CRC diagnostic counters) without enabling the driver's hundreds of internal debug print statements. The fault-injection hooks and the destructive card operations are not part of that API -- they live behind `SD_INCLUDE_TEST_HOOKS`.

### Selective Debug Output with DEBUG_MASK (v1.3.2+)

The driver assigns each `debug()` call to one of 10 named channels using `debug[CH_xxx]()` syntax. The `DEBUG_MASK` constant controls which channels compile, allowing you to enable debug output for just the subsystem you are investigating without exceeding the 255 debug record limit.

To enable driver-internal debug, set `DEBUG_MASK` to the channels you need:

```spin2
' In micro_sd_fat32_fs.spin2:
  DEBUG_MASK = (1 << CH_INIT) | (1 << CH_MOUNT)    ' Debug mount failures (~103 records)
```

Available channels:

| Channel | Records | What It Shows |
|---------|---------|---------------|
| `CH_INIT` (0) | 64 | Card initialization, SPI pin setup, speed config |
| `CH_MOUNT` (1) | 39 | Mount/unmount, VBR parsing, FSInfo |
| `CH_FILE` (2) | 59 | File open/close/read/write/seek/sync |
| `CH_DIR` (3) | 49 | Directory search, create, rename, move |
| `CH_SECTOR` (4) | 45 | Sector I/O, FAT chain, cluster allocation |
| `CH_STATUS` (5) | 44 | CMD13/CMD23 probes, card status |
| `CH_IDENT` (6) | 34 | CID/CSD/SCR parsing, card identity |
| `CH_HSPEED` (7) | 24 | CMD6 high-speed mode negotiation |
| `CH_API` (8) | 35 | Public API entry points, worker dispatch |
| `CH_RECOVER` (9) | 9 | Error recovery, CMD12, bus recovery |

Common debug scenarios:

```spin2
  DEBUG_MASK = (1 << CH_FILE) | (1 << CH_SECTOR)   ' File read/write issues (~104 records)
  DEBUG_MASK = (1 << CH_STATUS)                     ' CMD13 investigation (~44 records)
  DEBUG_MASK = (1 << CH_INIT) | (1 << CH_MOUNT) | (1 << CH_IDENT)  ' Full init debug (~137 records)
```

Any 3 channels combined stay under the 255-record limit. Remember to restore `DEBUG_MASK = 0` before committing.

---

## Quick Reference

### Minimal application (core filesystem only)

```spin2
CON
    _CLKFREQ = 320_000_000
    SD_CS = 60, SD_MOSI = 59, SD_MISO = 58, SD_SCK = 61

OBJ
    sd : "micro_sd_fat32_fs"

PUB go() | handle
    sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK)
    handle := sd.createFileNew(@"HELLO.TXT")
    sd.writeHandle(handle, @"Hello, world!", 13)
    sd.closeFileHandle(handle)
    sd.unmount()
```

No feature flags needed.

### Application with raw sector access

```spin2
#pragma exportdef SD_INCLUDE_RAW

OBJ
    sd : "micro_sd_fat32_fs"
```

### Application with all features (multi-compiler)

```spin2
#ifdef __SPINTOOLS__
#define SD_INCLUDE_ALL
#elseifdef __FLEXSPIN__
#define SD_INCLUDE_ALL
#pragma exportdef SD_INCLUDE_ALL
#else
#pragma exportdef SD_INCLUDE_ALL
#endif

OBJ
    sd : "micro_sd_fat32_fs"
```

### Application with debug diagnostics

```spin2
#pragma exportdef SD_INCLUDE_DEBUG

OBJ
    sd : "micro_sd_fat32_fs"

PUB go() | result_code, r1, data_resp, sector
    sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK)
    ' ... perform operations ...
    result_code, r1, data_resp, sector := sd.getWriteDiag()
    debug("Last write: result=", sdec(result_code), " sector=", udec(sector))
```
