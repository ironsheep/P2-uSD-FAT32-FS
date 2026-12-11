# SD Card Driver — Theory of Operations

*micro_sd_fat32_fs.spin2*

## Overview

The SD card driver provides full FAT32 filesystem access for the Parallax Propeller 2 (P2). It runs a dedicated worker cog that owns the SPI hardware. Each calling cog has its own mailbox slot and joins a first-come, first-served arrival queue; the worker serves the queue one request at a time and publishes each answer into the asking cog's own slot.

Key architectural features:
- **Smart pin SPI** with streamer DMA for hardware-accelerated sector transfers
- **Multi-file handle system** supporting simultaneous file and directory handles (default 6, user-configurable)
- **Per-cog current working directory** for safe multi-cog filesystem navigation
- **Single-writer policy** preventing concurrent write corruption
- **Hardware-accelerated CRC-16** using the P2's `GETCRC` instruction
- **Exported STRUCT types** for named access to SD card registers and FAT32 on-disk structures
- **Conditional compilation** with 8 feature flags for minimal or full builds
- **Next-fit cluster allocation** with wrap-around for efficient free-space reuse
- **Auto-flush on idle** -- worker cog flushes dirty handles after 200ms without commands
- **Defragmentation** -- query fragmentation, compact existing files, create contiguous files
- **Non-blocking file I/O** -- async read/write with poll-based completion

## Architecture

```
  ┌──────────────────────────────────────────────────────────┐
  │  Calling Cog(s) (up to 8)                                │
  │  ┌──────────┐ ┌──────────┐ ┌──────────┐                  │
  │  │ Cog 0    │ │ Cog 1    │ │ Cog N    │                  │
  │  │ CWD: /   │ │ CWD: /A  │ │ CWD: /B  │                  │
  │  └────┬─────┘ └────┬─────┘ └────┬─────┘                  │
  │       │            │            │                         │
  │       └────────────┼────────────┘                         │
  │                    │ send_command()                        │
  │              ┌─────▼─────┐                                │
  │              │ Per-cog   │  slots: cog_cmd, cog_p0..2,    │
  │              │ slots and │  cog_status, cog_result ...    │
  │              │ arrival   │  fifo_ring, fifo_head/tail     │
  │              │ queue     │  (queue lock, alive lock)      │
  │              └─────┬─────┘                                │
  │                    │                                      │
  │              ┌─────▼─────────────────┐                    │
  │              │ Worker Cog (fs_worker) │                    │
  │              │ - Owns SPI pins       │                    │
  │              │ - Command dispatch    │                    │
  │              │ - FAT32 operations    │                    │
  │              └─────┬─────────────────┘                    │
  │                    │                                      │
  │              ┌─────▼─────┐                                │
  │              │ Smart Pin │  P_TRANSITION (SCK)            │
  │              │ SPI + DMA │  P_SYNC_TX (MOSI)             │
  │              │           │  P_SYNC_RX (MISO)             │
  │              └─────┬─────┘                                │
  │                    │                                      │
  └────────────────────┼──────────────────────────────────────┘
                       │
                 ┌─────▼─────┐
                 │  SD Card  │
                 └───────────┘
```

## Driver Modes

The driver operates in three modes:

| Mode | Value | Set By | Allowed Operations |
|------|-------|--------|--------------------|
| `MODE_NONE` | 0 | Initial state | Only `mount()` or `initCardOnly()` |
| `MODE_RAW` | 1 | `initCardOnly()` | Raw sector read/write only |
| `MODE_FILESYSTEM` | 2 | `mount()` | Full filesystem + raw access |

Filesystem commands are rejected with `E_NOT_MOUNTED` when not in `MODE_FILESYSTEM`.

### Mount Validation

`mount()` validates the volume's structure before accepting it, first failure wins: the MBR partition-type byte must name a FAT32 partition (`E_NOT_FAT32`), the VBR's bytes-per-sector must be 512 (`E_BAD_SECTOR_SIZE`), sectors-per-cluster must be a power of two and **nonzero** (`E_NOT_FAT32` -- zero is rejected rather than dividing by zero in the worker), the FAT count must be 2 (`E_NOT_FAT32`), the volume's total sector count must fit inside its MBR partition (`E_NOT_FAT32`), the sector counts must describe a real data region (`E_NOT_FAT32`), and the root directory's first cluster must be a cluster of the volume whose FAT entry holds a link or an end-of-chain mark (`E_NOT_FAT32`). The data-region check is where the volume's **cluster count** is worked out: the sectors left after the reserved area and both FATs, divided into whole clusters, refused when there is no data region, when the FAT is larger than a 28-bit cell number can fill, or when the count is more than the FAT has cells for or more than FAT32 can number. The allocator, `freeSpace()` and every chain walk stay inside that count. A structurally corrupt card therefore fails the mount with a specific code instead of hanging. A bad FSInfo sector is deliberately **tolerated** at mount -- the driver has no free count then, and never writes that sector, so it never surfaces as `E_BAD_FSINFO`. That code is for a sector that passed the mount and whose signatures were changed afterwards (a raw write, for one): the update at sync/unmount time reads it back and refuses to write. A free count from a volume that was not closed cleanly is treated as unknown too, and a completed scan (`freeSpaceExact()`, or `freeSpace()` while the count is unknown) replaces an unknown count with the one it counts. Such a volume stays flagged until fsck repairs it, so every later session mounts with an unknown count until a scan has run.

### Where the Root Directory Is

The FAT32 specification makes the boot sector's root-cluster field (`BPB_RootClus`) "usually 2 but not required to be 2", and a utility that moves the root off a bad cluster 2 sets it to another cluster. So mount keeps two things apart:

| Value | What it is | Used for |
|-------|-----------|----------|
| Data region start | The first sector after both FATs, which is cluster 2's first sector | Every cluster-to-sector conversion, and the floor below which no file data is ever written |
| Root cluster and sector | The cluster the boot sector names, and its first sector | Opening `/`, the volume-label scan, and resolving a `..` entry |

The two are the same sector only when the root is cluster 2. A first-level directory's `..` entry holds cluster 0 for the root on FAT32 as on the older FATs, so `changeDirectory("..")` from such a directory goes to the root's first sector, wherever it is. The root's own FAT entry must be a link or an end-of-chain mark: a root cluster the FAT called free would be handed to the next file written, over the root's entries, so such a volume is refused at mount instead.

## Card Presence Detection

The P2 Edge Module microSD socket has no card-detect pin, and the SD specification defines no software-only detection method for SPI mode. The driver uses a behavioral approach: probe the card with CMD0 and analyze the MISO line response.

### How It Works

Before the CMD0 probe, the driver enables a P2 internal 15K pull-up resistor on the MISO pin:

```spin2
wrpin(miso, P_HIGH_15K)       ' Enable 15K pull-up on MISO
pinf(miso)                    ' Float pin (input with pull-up active)
waitus(10)                    ' Let pull-up settle
```

This creates a definitive electrical signal:

| Scenario | MISO Behavior | cmd() Result |
|----------|---------------|-------------|
| Card present | Card drives MISO, responds within 0-8 bytes | Non-zero (typically $01) |
| No card | Pull-up holds MISO high, every byte is $FF | 0 (timeout) |

The driver sends CMD0 up to 5 times, tracking whether any attempt received a non-timeout response. After the retry loop:

- **All timeouts** (no reply to any CMD0): `E_NO_CARD` -- no card, or a card that does not respond: if a card is inserted, power-cycle it. An empty socket reads this way, and so does a card that stopped answering for another reason, including one left busy before this session; the P2 Edge's socket has no card-detect line (its chip-select pin, P60, is also the on-board flash's clock), so the two cannot be told apart. The one exception is a driver whose card state is `CST_NEEDS_POWER_CYCLE` (a busy line outlasted its ceiling, a recovery failed, or a command's recovery budget ran out, and no full initialisation has succeeded since): the result is `E_CARD_NEEDS_POWER_CYCLE` (see the Error Handling Guide for what to do). Presence is never read off a pin
- **At least one response but not $01**: `E_BAD_RESPONSE` -- card present but not initializing. The power-cycle exception applies here too: with the card state `CST_NEEDS_POWER_CYCLE` and no full initialisation since, this is `E_CARD_NEEDS_POWER_CYCLE`. A `mount()` or `initCardOnly()` in that state takes no line sample and runs the full initialisation, so a card that has just been power-cycled is initialised, and the initialisation's success lowers the state
- **Got $01**: card is present and idle, initialization continues

The pull-up is automatically cleared when the SPI smart pins are configured for normal operation.

### Why P2 Internal Pull-Ups

Every P2 I/O pin has configurable internal pull resistors. The 15K pull-up (`P_HIGH_15K`) is ideal: strong enough for reliable $FF reads with no card, weak enough that any SD card (output impedance under 100 ohms) easily overpowers it. This makes detection self-contained -- no external pull-up resistors are needed on any board design.

The full electrical analysis and the SD specification research behind this are in the project's source repository (`DOCs/Reference/CARD-PRESENCE-DETECTION.md`), which this release does not include.

## Conditional Compilation

The driver uses `#ifdef` / `#endif` blocks to exclude optional features from minimal builds. The core driver compiles to ~24 KB with no flags defined.

### Feature Flags

| Flag | Features Included |
|------|-------------------|
| `SD_INCLUDE_ASYNC` | Non-blocking file I/O: `startReadHandle()`, `startWriteHandle()`, `isComplete()`, `getResult()`, `cancelAsync()` |
| `SD_INCLUDE_DEFRAG` | Defragmentation: `fileFragments()`, `compactFile()`, `createFileContiguous()` |
| `SD_INCLUDE_RAW` | Raw sector read/write, `initCardOnly()`, multi-block (CMD18/CMD25), `readVBRRaw()`, `readCardStatusRaw()` |
| `SD_INCLUDE_REGISTERS` | CID, CSD, SCR, SD Status register access, OCR, and the card facts read from the CSD and CID: `getReadTimeout()`, `getWriteTimeout()`, `getCardMaxSpeed()`, `getManufacturerID()`, `eraseBlockSectors()` |
| `SD_INCLUDE_SPEED` | CMD6 high-speed mode query and switch (50 MHz), `setSPISpeed()`, `getSPIFrequency()`, `isHighSpeedActive()`. Requires `SD_INCLUDE_REGISTERS` |
| `SD_INCLUDE_HEALTH` | Card- and transfer-health readings a shipped program may report: CRC counters, busy timing (poll count and `GETCT` bracket), the wait records and recovery counts, command forensics |
| `SD_INCLUDE_ADVANCED` | Bounded controls that make an uncooperative or out-of-spec card cooperate, shippable: `setBusyCeiling()` / `getBusyCeiling()`, `setCommandCRCChecking()` / `commandCRCChecking()`, `setCRCValidation()` / `crcValidation()`. Every value they accept is bounded and documented, the default is the safe one, and a setting that gives up a safeguard says what it gives up (a CRC check turned off lets a block damaged on the wire through) |
| `SD_INCLUDE_DEBUG` | Observe-only debug getters, CRC diagnostic methods, display utilities, and the CMD12/CMD13 pre-captures (`getLastCMD12PreCapture()`, `getLastCMD13PreCapture()`, which exist only in this tier). Implies `SD_INCLUDE_HEALTH` |
| `SD_INCLUDE_INSTRUMENT` | Characterization knobs that change driver behaviour, where a wrong value can corrupt a sector without an error. Implies `SD_INCLUDE_DEBUG` |
| `SD_INCLUDE_TEST_HOOKS` | Fault injection: `setTestFailSector()`, `setTestFailWriteAfter()`, the CRC error-injection hooks, `clearTestErrors()`, and the destructive card operations |
| `SD_INCLUDE_STACK_CHECK` | Worker stack measurement: a worker-side end-mark check before each command; `reportStackDepth()` reads the stack from hub with no command |
| `SD_INCLUDE_ALL` | Enables exactly nine: `ASYNC`, `DEFRAG`, `RAW`, `REGISTERS`, `SPEED`, `DEBUG`, `HEALTH`, `ADVANCED`, `INSTRUMENT`. Not `TEST_HOOKS`, `STACK_CHECK` or `STACK_REPORT` |

#### Compatibility policy for the `SD_INCLUDE_DEBUG` API

The methods behind `SD_INCLUDE_DEBUG` are diagnostic instruments. A debug build only observes,
so a product may ship it to bring field data back from a card that misbehaves, and the methods
sit **outside this project's semantic-versioning
compatibility promise**. They may be renamed, changed, or removed in a patch
release when their name or documentation is found to misdescribe what they do —
correcting a misleading diagnostic is worth more than preserving its spelling.

Every other public method is covered by the usual promise: a rename or signature
change is a breaking change and forces at least a minor bump.

*Established in v1.6.1, when `debugClearRootDir()` was renamed
`debugZeroRootSector()` because the old name asserted the opposite of the code's
actual behavior. That rename shipped in a patch release under this policy.*

### Pin-Selection Flag

`SD_PINS_EXTERNAL` is a *build* define (`-D SD_PINS_EXTERNAL`), not an
`exportdef` feature flag. It selects an external SD header (base pins 16–21)
instead of the P2 Edge onboard slot. `tools/run_test.sh` and
`tools/run_regression.sh` pass it through with `--external`.

### Enabling Flags

Flags are exported from the top-level file using `#pragma exportdef` before the `OBJ` declaration:

```spin2
#pragma exportdef SD_INCLUDE_RAW
#pragma exportdef SD_INCLUDE_REGISTERS

OBJ
  sd : "micro_sd_fat32_fs"
```

Or enable everything:

```spin2
#pragma exportdef SD_INCLUDE_ALL

OBJ
  sd : "micro_sd_fat32_fs"
```

### Build Sizes

The size of a build is read from the compiler's listing for that build: each flag adds its own
code and no table here is kept in step with it. The core driver, with no flags, is about 24 KB.

## Worker Cog and Command Protocol

### Per-Cog Mailboxes

Every cog that calls the driver has its own mailbox slot: one long of each array below,
indexed by its cog id. No other cog writes in a slot, except that whoever answers a request
writes its three answer fields.

| Field | Written by | Purpose |
|-------|------------|---------|
| `cog_cmd`, `cog_p0..2` | the cog, before it queues; fixed while in flight | Command opcode and parameters |
| `cog_req` | the cog, under the queue lock, just before it queues | Request counter (0..255) |
| `cog_status`, `cog_result`, `cog_done` | the answerer, in that order | The answer: status, data result (handle, count, pointer), and the counter, written last |
| `cog_async` | the cog | 1 while an async operation is outstanding |
| `cog_has_state`, `cog_appending` | the cog; cleared for a stopped cog | The driver keeps state for this cog; this cog may be about to use the queue lock |

A slot is **idle** when `cog_req == cog_done` and `cog_async == 0`, **in flight** while
`cog_req <> cog_done`, and holds an **uncollected** async result while the two are equal and
`cog_async == 1`.

### The Arrival Queue

`fifo_ring` holds up to 8 cog ids, in the order the cogs asked; `fifo_head` is the place the
worker takes next and `fifo_tail` the place the next caller fills (the queue is empty when they
are equal). With at most 7 callers the ring never fills. `serving_cog` and `serving_cmd` name
the request the worker is running. `workerQueue()` (`SD_INCLUDE_STACK_CHECK`) gives the address
of `fifo_head`, `fifo_tail`, `serving_cog` and `serving_cmd`, four contiguous longs.

### Command Flow

1. Caller checks its own slot: a cog whose own request is in flight, or whose async result is
   not collected, is refused `E_ASYNC_BUSY` at once and the slot is untouched. With no session
   open (or when called on the worker itself) the call is refused `E_NOT_MOUNTED`.
2. Caller writes the command and parameters into its slot, then takes the **queue lock** for a
   few statements: it re-checks that the session is open, not closed and its worker alive,
   advances `cog_req`, writes its cog id at `fifo_ring[fifo_tail]` and advances `fifo_tail`
   (that write is its arrival), and releases the lock.
3. Caller waits in slices of about a millisecond (`SETQ` + `WAITATN` with a deadline computed
   just before it), until its `cog_done` equals its `cog_req`. Each slice it reads the **alive
   lock** first, then the counter: if the worker is gone it answers its own slot
   `E_NOT_MOUNTED`. The wait consumes the cog's attention flag.
4. Worker takes the cog at `fifo_head`, copies its request, and, if that cog has stopped,
   answers it `E_NOT_MOUNTED` without running it. Otherwise it runs the command against that
   cog's state (its working directory, its copy of a directory entry), publishes the answer into
   the cog's slot (status, data, then `cog_done`), and wakes it with `COGATN`.
5. Caller reads its own slot's status and data, then checks the worker stack guard.

The worker serves the queue strictly in arrival order, so a call waits only for the calls other
cogs made before it: at most six, plus one background step (an idle-flush handle sync, a sweep
of stopped cogs or an orphan check). That is a count, not a time.

### The Session and Its Two Locks

A **session** is one worker's life, numbered by `drv_session`. `start()` allocates two hardware
locks into locals, writes them to `queue_lock` and `alive_lock` only once both are good
(advancing `drv_session` first), resets the queue, and launches the worker:

- The **queue lock** is held only for short, bounded sections: an append, the worker's close and
  its idle orphan check, a recovery, and the pair return. Never across a command or a wait.
- The **alive lock** is taken by the worker as its first act (bounded, and re-checked against
  its number and its session) and released with `LOCKREL` as its last act. It therefore reads
  held exactly while a driver worker runs, whatever stops it: a `COGSTOP` or a `COGINIT` over the
  cog frees it at once (a measured property of the P2: the hub frees a lock whose owner cog stops;
  the study is in the project's source repository, `DOCs/Reference/P2-LOCK-SEMANTICS.md`, which this
  release does not include).

`start()` waits up to 100 ms for its worker to take the alive lock, then publishes it in
`cog_id`. The worker touches the pins, the queue and the card only once published; an
unpublished worker leaves by itself within 500 ms.

**`stop()`** is a queued command (`CMD_STOP`). When its turn comes the worker unmounts, restores
the card's CRC mode, hands the card back idle, floats the pins, closes the queue
(`fifo_closed := 1`) under the queue lock together with an orphan check, answers every cog still
queued (`E_NOT_MOUNTED`; another `stop()` gets `STOP_DRAINED`), ends the session
(`cog_id := -1`), answers the stopper (`STOP_SERVED`), releases its alive lock, writes
`worker_done` and returns. Every `stop()` that took part then calls **`returnPair()`**, which:

1. waits (bounded) for the alive lock to read free and for `worker_done` to name the session;
2. waits (bounded, per cog) for every appender's `cog_appending` flag to clear, so that no cog
   still holds the queue-lock number it read;
3. takes the queue lock, re-checks that no session is open and that the session number and both
   lock variables are the ones it read, clears both variables, and only then `LOCKREL`s and
   `LOCKRET`s both numbers.

At most one call returns a given pair, and none returns another program's lock. Whenever
`stop()` returns after the driver has stopped, both locks have been returned and the worker's
cog has stopped (`stackFree()` waits for it before any later `start()` reuses `cog_stack`).

**A worker stopped some other way** leaves the alive lock free while `cog_id` still names it.
Each waiting cog answers itself within about a slice. The next `stop()` or `start()` runs the
recovery (`reclaimDeadSession()`): under the queue lock it answers every in-flight slot
`E_NOT_MOUNTED`, clears the async flag of every stopped cog, resets the mode and the serving
fields and ends the session; then it returns the pair. `mount()` and `initCardOnly()` decide
whether to start a worker with `driverReady()` (a session is published, its queue is open and
its worker holds the alive lock), so a dead session never reports `SUCCESS` and its pins never
block a restart. When `start()`'s bounded wait runs out it returns `E_DRIVER_BUSY` (`mount()` and `initCardOnly()` return it through `start()`); `stop()` never does.

**The orphan check.** A cog stopped between its `cog_req` write and its tail write leaves a slot
in flight with no queue entry. The idle worker, in its timed duties about once a second (`IDLE_WAKE_MS`), and the close at
`CMD_STOP` answer such a slot under the queue lock, reading the tail only once the lock is held.

**The launch section.** `start()`, a first `mount()` and `initCardOnly()` all reach one launch
section (`startSection()`), and the steps of `stop()` that end a session run in it too. One cog at
a time enters it, guarded by Lamport's bakery algorithm in hub memory (`bakeryEnter()` and
`bakeryLeave()`: a choosing flag and a ticket for each cog, 16 longs in all, and no hardware lock,
because a lock belongs to a session and the guard must work before one exists). Any cog may
therefore start the driver, and several may at once: the first cog through launches the worker,
and each cog after it finds the worker running and gets its cog. A `start()` never reports a
stopping worker as started: while a `stop()` is under way (`stopPosted()`: a `CMD_STOP` in
flight in some running cog's slot, or being served by the worker; or the queue is closed,
`fifo_closed`), it waits for the session to end, up to `STOP_TAIL_MS` (100 ms), then starts a new
worker if the stop has ended, or returns `E_DRIVER_BUSY` and starts nothing. A stop with a final
unmount and a card hand-back to run (a line sample or the end-the-card step, the busy wait,
CMD59, CMD0), or queued behind a long
command, usually outlasts the bound. A
`mount()` or `initCardOnly()` meeting a posted `stop()` takes the same path, because
`driverReady()` is FALSE from the post. The wait to enter the section has no time bound
(a bound could let two cogs in when the holder's own bounded waits run past it). A cog that is
stopped inside the section leaves its ticket behind, and a waiting cog passes over the ticket of
a cog that is no longer running.

### Command Opcodes

**Core Filesystem Commands:**

| Command | Value | Parameters | Returns |
|---------|-------|------------|---------|
| `CMD_MOUNT` | 1 | (pins via DAT) | status |
| `CMD_UNMOUNT` | 2 | -- | status |
| *(3–8 unused)* | 3–8 | *(reserved gaps from removed V1 API)* | -- |
| `CMD_NEWDIR` | 9 | param0=dirname | status |
| `CMD_DELETE` | 10 | param0=filename | status |
| `CMD_RENAME` | 11 | param0=old, param1=new | status |
| `CMD_CHDIR` | 12 | param0=path | status |
| `CMD_READDIR` | 13 | param0=entry index | data0=entry ptr |
| `CMD_FILESIZE` | 14 | -- | data0=file size (unused -- no public caller after V1 removal) |
| `CMD_FREESPACE` | 15 | -- | data0=free sectors |
| `CMD_SYNC` | 16 | -- | status |
| `CMD_MOVEFILE` | 17 | param0=name, param1=dest | status |

**Handle-Based File Commands:**

| Command | Value | Parameters | Returns |
|---------|-------|------------|---------|
| `CMD_OPEN_READ` | 30 | param0=path | data0=handle |
| `CMD_OPEN_WRITE` | 31 | param0=path | data0=handle |
| `CMD_CREATE` | 32 | param0=path | data0=handle |
| `CMD_CLOSE_H` | 33 | param0=handle | status |
| `CMD_READ_H` | 34 | param0=handle, param1=buf, param2=count | data0=bytes |
| `CMD_WRITE_H` | 35 | param0=handle, param1=buf, param2=count | data0=bytes |
| `CMD_SEEK_H` | 36 | param0=handle, param1=position | status |
| `CMD_TELL_H` | 37 | param0=handle | data0=position |
| `CMD_FILESIZE_H` | 38 | param0=handle | data0=size |
| `CMD_SYNC_H` | 39 | param0=handle | status |
| `CMD_SYNC_ALL` | 40 | -- | status |
| `CMD_EOF_H` | 41 | param0=handle | data0=bool |

**Directory Handle Commands:**

| Command | Value | Parameters | Returns |
|---------|-------|------------|---------|
| `CMD_OPEN_DIR` | 43 | param0=path | data0=handle |
| `CMD_READ_DIR_H` | 44 | param0=handle | data0=entry ptr |
| `CMD_CLOSE_DIR_H` | 45 | param0=handle | status |

**Other Core Commands:**

| Command | Value | Parameters | Returns |
|---------|-------|------------|---------|
| `CMD_SET_VOL_LABEL` | 46 | param0=label string | status |
| `CMD_STOP` | 89 | -- | status (the final unmount's); accepted in every mode |
| `CMD_SET_DATE` | 90 | param0=days since 1980-01-01, param1=seconds of the day, param2=the caller's `GETCT()` at its call | status; accepted in every mode |

**Conditional Commands:**

| Command | Value | Guard | Purpose |
|---------|-------|-------|---------|
| `CMD_READ_SECTORS` | 18 | `SD_INCLUDE_RAW` | Multi-block read (CMD18) |
| `CMD_WRITE_SECTORS` | 19 | `SD_INCLUDE_RAW` | Multi-block write (CMD25) |
| `CMD_READ_SECTOR_RAW` | 20 | `SD_INCLUDE_RAW` | Single sector read |
| `CMD_WRITE_SECTOR_RAW` | 21 | `SD_INCLUDE_RAW` | Single sector write |
| `CMD_INIT_CARD_ONLY` | 22 | `SD_INCLUDE_RAW` | Raw mode init (no FS) |
| `CMD_GET_CARD_SIZE` | 23 | `SD_INCLUDE_RAW` | Card capacity in sectors |
| `CMD_READ_SCR` | 24 | `SD_INCLUDE_REGISTERS` | Read SCR register |
| `CMD_DEBUG_SLOW_READ` | 25 | `SD_INCLUDE_DEBUG` | Byte-by-byte sector read |
| `CMD_DEBUG_ZERO_ROOT_SEC` | 26 | `SD_INCLUDE_TEST_HOOKS` | Zero the first root-directory sector only |
| `CMD_READ_CID` | 27 | `SD_INCLUDE_REGISTERS` | Read CID register |
| `CMD_READ_CSD` | 28 | `SD_INCLUDE_REGISTERS` | Read CSD register |
| `CMD_READ_SD_STATUS` | 29 | `SD_INCLUDE_REGISTERS` | Read SD Status (ACMD13) |
| `CMD_CREATE_CONTIGUOUS` | 47 | `SD_INCLUDE_DEFRAG` | Create file with contiguous chain |
| `CMD_COMPACT_FILE` | 48 | `SD_INCLUDE_DEFRAG` | Defragment existing file |
| `CMD_FILE_FRAGMENTS` | 49 | `SD_INCLUDE_DEFRAG` | Count file fragmentation |

## Handle System

### Unified Handle Pool

File handles and directory handles share a single pool of `MAX_OPEN_FILES` slots (default 6, user-configurable, at most 256). Each slot can hold either a file or a directory enumeration handle.

### Handle Tokens

The value an open returns is not the slot number. It is a token:

```
handle = (generation << 8) | slot      bits 0-7 slot, bits 8-30 generation, bit 31 clear
```

`h_gen[slot]` holds each slot's generation. `freeHandle()` advances it on every release, and nothing else ever writes it: not `initHandleTable()`, mount, unmount, `stop()` or `start()`. Only program load zeroes it. Every handle command is decoded once, in the worker's dispatcher, by `validateHandle()`: the token must be non-negative, its slot below `MAX_OPEN_FILES` and in use, and its generation equal to `h_gen[slot]`. The `do_*_h` workers receive the slot only. The open commands return a slot, and the dispatcher turns it into the token with `handleToken()`. `handleError()` runs in the caller's cog and uses the same `validateHandle()`.

The reason is a closed handle whose slot has been reused. With bare slot numbers, a stale copy of a closed handle, in this cog or any other, names whichever file next takes the slot, and a write or close through it acts on that file. With tokens it fails the generation check and is refused with `E_INVALID_HANDLE`. The generation wraps within 23 bits, so a token value recurs only after 8,388,608 releases of one slot. Bit 31 is always clear, so a token can never be mistaken for an error code. Callers must treat a handle as opaque; only its sign means anything.

### Handle Flags

| Flag | Value | Meaning |
|------|-------|---------|
| `HF_FREE` | 0 | Slot available |
| `HF_READ` | 1 | Open for reading |
| `HF_WRITE` | 2 | Open for writing |
| `HF_DIR` | 4 | Directory enumeration handle |
| `HF_DIRTY` | $80 | Buffer has pending writes (OR'd with mode) |

### Per-Handle State

Each handle slot contains:

| Array | Type | File Use | Directory Use |
|-------|------|----------|---------------|
| `h_gen` | LONG | Slot generation (upper field of the token); never cleared | Same |
| `h_flags` | BYTE | HF_READ or HF_WRITE | HF_DIR |
| `h_attr` | BYTE | FAT attributes byte | Directory attributes |
| `h_start_clus` | LONG | First cluster of file | First cluster of directory |
| `h_cluster` | LONG | Current cluster in chain | Current cluster during enum |
| `h_sector` | LONG | Current data sector | Current directory sector |
| `h_position` | LONG | Byte offset in file | Entry index (0-based) |
| `h_size` | LONG | File size in bytes | 0 (unused) |
| `h_dir_sector` | LONG | Sector of directory entry | 0 (unused) |
| `h_dir_offset` | WORD | Offset within dir sector | 0 (unused) |
| `h_dir_hops` | LONG | 0 (unused) | Cluster hops `readDirectoryHandle()` has taken since the open (bounds a cyclic chain across calls) |
| `h_error` | LONG | Outcome of the last read/write on the handle | Same |
| `h_first_error` | LONG | First failure since the open (sticky) | Same |
| `h_buf[512]` | BYTE | Per-handle data buffer | Per-handle sector cache |
| `h_buf_sector` | LONG | Sector in buffer (-1=none) | Sector in buffer (-1=none) |
| `h_prealloc_end` | LONG | Last pre-allocated cluster (defrag only, 0=normal) | 0 (unused) |

### Handle Lifecycle

```
allocateHandle()     Find lowest free slot (h_flags == HF_FREE)
       |
       v
  Populate state     Caller sets h_flags, h_start_clus, h_sector, etc.
       |
       v
  handleToken()      Dispatcher returns (h_gen[slot] << 8) | slot to the caller
       |
       v
  Use handle          readHandle / writeHandle / readDirectoryHandle
                      (validateHandle() decodes the token to the slot)
       |
       v
  closeFileHandle()   Flush dirty buffer, update dir entry when it is owed (HF_DIRSTALE),
  or closeDirectoryHandle()  freeHandle() if what it wrote landed (a failed close keeps the handle open);
  or unmount()        initHandleTable() releases every handle after the last flush
       |
       v
  freeHandle()        Advance h_gen[slot], clear all other state, h_flags := HF_FREE
```

### Handle Type Guards

File operations reject directory handles and vice versa, with the same code both ways, `E_WRONG_HANDLE_KIND` (-93; the former name `E_NOT_A_DIR_HANDLE` is kept as an alias). The handle stays open in every case:

- `readHandle()`, `writeHandle()`, `seekHandle()`, `tellHandle()`, `fileSizeHandle()`, `eofHandle()`, `syncHandle()` and `closeFileHandle()` check `h_flags[handle] & HF_DIR` and return `E_WRONG_HANDLE_KIND` if set
- `readDirectoryHandle()` and `closeDirectoryHandle()` check that `HF_DIR` is set and return `E_WRONG_HANDLE_KIND` for a file handle
- `writeHandle()` on a live read handle returns `E_WRONG_HANDLE_KIND` too: a read handle is the wrong kind of handle for a write
- `E_INVALID_HANDLE` (-91) means exactly one thing: the value is not a live handle (out of range, never issued, closed, or stale)

A refusal (the wrong kind of handle, a write on a read handle, or a negative count, `E_INVALID_PARAM`) is the call's own return. It sets the handle's last-operation error, `handleError()`, but not the first-error latch that `closeFileHandle()` and `unmount()` report, because nothing was attempted.

### Readers and a Writer on One File

A read handle takes its size from the directory entry at open. When a write handle on the same entry syncs or closes, `do_sync_h` writes the entry and then gives every read handle on that entry the published size; a reader's position is never moved. The bytes follow the same rule: once `writeSector()` has written a sector, every clean handle buffer that holds that sector is given the bytes written and keeps its tag, so a reader serves what the writer flushed. (A write that fails drops those tags instead, and the reader reads the card.) The buffer is refreshed rather than dropped because a reader that has just finished a sector keeps it tagged, and that tag is what tells its next read to move on to the following sector. A reader therefore sees what the writer has synced or closed, and nothing it has not.

`deleteFile()`, `rename()` and `moveFile()` refuse a file that any read or write handle has open, with `E_FILE_OPEN`: each would leave the handle naming a directory entry that no longer holds its file. `deleteFile()` and `rename()` also refuse a directory that a directory handle has open, and `deleteFile()` refuses a directory that is the current directory of a running cog (the calling cog's included), with the same code. The order is fixed: `E_FILE_OPEN` for an open file handle, an open directory handle or a working directory is checked before `E_DIR_NOT_EMPTY`, so an open or working directory returns `E_FILE_OPEN` even when it is empty; a directory that merely *contains* a cog's working directory is not empty and returns `E_DIR_NOT_EMPTY`. A cog's working directory is kept until that cog changes directory or the card is unmounted, but only while the cog runs: `deleteFile()` does not count a stopped cog's working directory and puts that cog's slot back at the root. An unclosed directory handle of a stopped cog still blocks the delete until it is closed or the card is unmounted.

### Single-Writer Policy

The driver prevents two handles from writing the same file simultaneously:

1. Each file is uniquely identified by its `(dir_sector, dir_offset)` pair
2. `isFileOpenForWrite()` scans all handles for a matching pair with `HF_WRITE` set
3. `openFileWrite()` and write operations call this check before proceeding
4. Multiple read handles to the same file are allowed
5. Violation returns `E_FILE_ALREADY_OPEN` (-92)

## Per-Cog Current Working Directory

Each P2 cog maintains its own current working directory:

```spin2
DAT
  cog_dir_sec   LONG    0[8]    ' Per-cog CWD sector (one per P2 cog)
```

- Indexed by `serving_cog`, the id of the cog whose request the worker is running
- Initialized to `root_sec` for all 8 cogs at mount time
- `changeDirectory()` only modifies `cog_dir_sec[serving_cog]`
- `searchDirectory()` reads `cog_dir_sec[serving_cog]` as its starting point
- `readDirectory()` enumerates from `cog_dir_sec[serving_cog]`
- Put back at `root_sec` for every cog that is not running (`COGCHK`), with the rest of the state the driver keeps for that cog (its entry copy, its error slot, its raw sector count, its async flag), by the dispatcher before each command, by the idle worker about once a millisecond, and again by `deleteFile()`'s working-directory check. The answer fields of its slot are never touched by this release

This ensures Cog A can `cd /FOLDER1` while Cog B does `cd /FOLDER2` without interference. The state a cog has ends when the cog stops, but the driver sees only whether a cog id is running, never a cog start: a task started on a cog id while the worker has been busy without a break since the previous task on that id stopped (one command after another, or one long command) still finds that task's state. `changeDirectory()`'s documentation says so.

## Buffer Management

### Shared Buffers

Three 512-byte shared buffers serve the worker cog's internal operations:

| Buffer | Cache Variable | Purpose |
|--------|---------------|---------|
| `buf` (512 bytes) | `sec_in_buf` | General data sector I/O, including the sectors `readDirectoryHandle()` lists (each is read through `buf` and copied into the directory handle's own buffer) |
| `dir_buf` (512 bytes) | `dir_sec_in_buf` | Directory sector reads: name lookups, `readDirectory()`, and the directory-entry updates |
| `fat_buf` (512 bytes) | `fat_sec_in_buf` | FAT table reads/writes |

Additionally, `entry_buffer` (32 bytes) holds the directory entry the worker's current command found, staged or copied. It is the worker's own: a successful listing, open or create copies it into the caller's 32-byte slot of `cog_entry` before the caller is woken, and `fileName()`, `fileSize()`, `attributes()` and the pointer `readDirectoryHandle()` and `readDirectory()` return all name that slot, so no other cog's command can change an entry a cog was handed.

### Per-Handle Buffers

Each handle has its own 512-byte sector buffer:

```spin2
h_buf           BYTE    0[512 * MAX_OPEN_FILES]   ' 512 bytes per handle
h_buf_sector    LONG    0[MAX_OPEN_FILES]          ' Which sector is cached (-1 = none)
```

Per-handle buffers eliminate thrashing when alternating between multiple open files. The pointer to a handle's buffer is `@h_buf + (handle * 512)`.

### Memory Cost

| Component | Size |
|-----------|------|
| Shared buffers (buf + dir_buf + fat_buf) | 1,536 bytes |
| Entry buffer | 32 bytes |
| Per-handle state (48 bytes x 6; 52 with `SD_INCLUDE_DEFRAG`) | 288 bytes |
| Per-handle buffers (512 bytes x 6) | 3,072 bytes |
| Per-cog CWD (8 LONGs) | 32 bytes |
| Per-cog entry copies (`cog_entry`, 8 x 32 bytes) | 256 bytes |
| Per-cog command results (`cog_result`, 8 LONGs) | 32 bytes |
| Per-cog mailbox slots (`cog_cmd`, `cog_p0..2`, `cog_req`, `cog_status`, `cog_done`, `cog_async`, `cog_has_state`, `cog_appending`: 10 x 8 LONGs) | 320 bytes |
| Arrival queue and session (`fifo_ring` 8 LONGs; `fifo_head`, `fifo_tail`, `serving_cog`, `serving_cmd`, `fifo_closed`; `cog_id`, `queue_lock`, `alive_lock`, `drv_session`, `worker_done`, `stack_cog`; `wk_status`, `wk_data`, `wk_req`; the two idle-sweep timers) | 96 bytes |
| Worker cog stack and its guard (`STACK_SIZE` 272 longs + 4 guard longs) | 1,104 bytes |
| **Total (6 handles, default)** | **6,768 bytes** |

`SD_INCLUDE_RAW` adds 28 bytes more: `lastRawSectorCount()` keeps one LONG per cog. Two `ALIGNL`
directives (before the slot arrays and before the session block) add up to 6 bytes of padding.
The figures are counted from the declarations; a build's `.map` file is authoritative.

### Choosing the Handle Count

The default `MAX_OPEN_FILES = 6` was established after directory handles were unified into the file handle pool. With the unified pool now serving both file and directory operations, the right count depends on how many cogs will perform file I/O concurrently and what each cog does.

**Per-cog handle demand.** A cog consumes one handle for each file or directory it has open at the same time. Handles represent reserved state (position, buffer, cluster chain) — the worker cog still serializes actual I/O, so handles don't create parallelism, they create *concurrency of open resources*.

| Usage Pattern | Handles Needed |
|---------------|----------------|
| Read or write a single file | 1 |
| Copy operation (read source + write destination) | 2 |
| Single file + directory enumeration | 2 |
| File copy + directory browsing | 3 |

**Sizing formula.** Count the cogs that will have files or directories open simultaneously (*N*), estimate each cog's peak handle demand, and add headroom for transient opens (e.g., a cog briefly opening a config file):

```
MAX_OPEN_FILES = (N × peak_handles_per_cog) + headroom
```

**Example scenarios** for 2–3 active cogs in an 8-cog system (1 cog reserved for the SD worker):

| Scenario | Cogs | Per-Cog | Headroom | Total |
|----------|------|---------|----------|-------|
| 2 cogs, each reads one file | 2 | 1 | +1 | 3 |
| 2 cogs, each does file copy | 2 | 2 | +1 | 5 |
| 2 cogs copying + dir scan | 2 | 3 | +1 | 7 |
| 3 cogs, single file + dir each | 3 | 2 | +1 | 7 |
| 3 cogs, each does file copy | 3 | 2 | +2 | 8 |

**Incremental memory cost** for additional handles (560 bytes each: 48 bytes state + 512 bytes buffer; 564 with `SD_INCLUDE_DEFRAG`):

| MAX_OPEN_FILES | Handle Memory | Delta from 4 |
|----------------|---------------|--------------|
| 4 (old default) | 2,240 bytes | — |
| 6 (recommended) | 3,360 bytes | +1,120 |
| 8 | 4,480 bytes | +2,240 |
| 10 | 5,600 bytes | +3,360 |

**Recommended default: 6.** This covers the common case of 2–3 cogs with mixed file and directory operations, providing 2 handles per active cog plus room for a directory enumeration or transient open. The cost is 1,120 bytes above the previous default — a modest investment from the P2's 512KB hub RAM that avoids `E_TOO_MANY_FILES` errors during normal multi-cog operation. Applications with a single file-using cog can reduce to 2 or 3; applications where every cog does file I/O should size to their actual peak demand.

The value may be at most 256, the size of a handle token's slot field; a larger one fails the build with a divide-by-zero error at the driver's `_HANDLE_SLOTS_FIT` constant.

To override, set `MAX_OPEN_FILES` on the OBJ declaration. A constant of the same name in your own CON block does
not reach the driver; Spin2 passes a child's constant only through the declaration's override list:

```spin2
OBJ
  sd : "micro_sd_fat32_fs" | MAX_OPEN_FILES = 8     ' 3 cogs doing file copy + headroom
```

The driver is a singleton, so every declaration of it in the program must give the same value. A declaration with a
different value builds a second, independent copy of the driver's state, and nothing reports it.

## Card Compatibility Handling

Some cards deviate from the SD spec in ways that would otherwise make them
unusable. The driver probes for these at init and records what it found in an
advisory bitmask readable via `cardWarnings()`. Nothing here is a workaround for
a driver defect — each is a documented property of the card in the socket.

| Flag | Meaning | Driver response |
|------|---------|-----------------|
| `CW_CMD13_UNRELIABLE` ($01) | CMD13 probe failed at init | Runtime status checks disabled for this card. A transfer that skipped its check still returns what the transfer returned, and `lastStatusUnverified()` names the kinds of transfer (`SU_*` bits) whose latest call did so |
| `CC_CMD23_SUPPORTED` ($02) | CMD23 (SET_BLOCK_COUNT) accepted in SPI mode: advertised in the SCR and answered R1 $00 at init | Used for multi-block reads; cleared until the next init if the card overruns a counted read |
| `CW_NO_DATA_CRC` ($04) | Card returns a placeholder data-block CRC | Read-side CRC validation disabled **for this card only**, and the card's own CRC checking is left off at mount |
| `CC_CRC_SUPPORTED` ($08) | Card rejected a deliberately wrong command CRC-7 | Mount leaves the card's CRC checking **on** (commands and write data), unless `CW_NO_CMD_CRC` or `CW_NO_DATA_CRC` is also set |
| `CW_NO_CMD_CRC` ($10) | Card failed a known-good frame under CMD59(1), or did not take the probe's CMD59(0) or failed a frame after it | Checking left off at mount, and `setCommandCRCChecking(TRUE)` refused for this card |
| `CW_SPI_UNVALIDATED` ($20) | A `CW_NO_DATA_CRC` card whose SCK ceiling probe found no rate it could validate (no start token for its reference read, or every rate rejected) | SCK is held at the 400 kHz identification rate instead of a rate nothing vouched for: `attemptHighSpeed()` declines (`ERROR()` stays `SUCCESS`, no command sent), `setSPISpeed()` is limited to 400 kHz |

The `CC_*` half is read with `cardCapabilities()` and the `CW_*` half with
`cardWarnings()`; the two share one internal store and one bit assignment, so no
value collides and a flag cannot be misread as the other kind.

**Dummy data CRCs.** Some counterfeit and marginal SDSC units return a constant
placeholder instead of a real data-block CRC. Under strict validation every
streamer read fails. The driver detects this at init, sets `CW_NO_DATA_CRC`, and
skips read-side CRC validation for that card — cards with real CRCs keep strict
validation. Because such cards are also often timing-marginal, a per-card SCK
ceiling probe (`probeSpiCeiling`, `PROBE_SCK_SAMPLES` clean reads required per
candidate half-period, derating on the first mismatch) picks a safe clock rate.
How to recognise such cards, and the known examples, are in
`DOCs/cards/COUNTERFEIT-CARDS.md` in the source repository (github.com/ironsheep/P2-uSD-FAT32-FS), which the
release package does not carry.

**SDSC block length (CMD16).** SDHC/SDXC hardwire a 512-byte block; SDSC does
not, and a macOS-formatted SDSC card may arrive with a different block length.
Init step 7.5 issues CMD16 to pin SDSC cards to 512 bytes, distinguishing
accepted / stale-R1 / no-response / rejected outcomes rather than assuming
success. The audit and fsck utilities additionally accept macOS filesystem
conventions (removable-media byte, media-derived `FAT[0]`, zero hidden sectors,
archive-bit volume label), so such cards mount and audit cleanly.

## SPI Implementation

### Smart Pin Configuration

The driver uses three smart pin modes for SPI mode 0 (CPOL=0, CPHA=0):

| Pin | Smart Pin Mode | Purpose |
|-----|---------------|---------|
| SCK | `P_TRANSITION | P_OE` | Clock generation, idle LOW |
| MOSI | `P_SYNC_TX | P_OE | P_PLUS2_B` | Synchronized transmit, clocked by SCK |
| MISO | `P_SYNC_RX | P_PLUS3_B` | Synchronized receive, clocked by SCK |

The `P_PLUS2_B` and `P_PLUS3_B` selectors route the SCK signal to the TX and RX pins respectively, based on the pin assignments (MISO, MOSI, CS, SCK are consecutive pins).

### Frequency Control

`setSPISpeed(freq)` calculates the SCK half-period using ceiling division to ensure the actual frequency never exceeds the target:

```
half_period = ceil(clkfreq / (freq * 2))
            = (clkfreq + (freq * 2) - 1) / (freq * 2)
```

The half-period is clamped to a minimum of 4 system clocks (the hardware minimum for reliable smart pin transitions). This means the maximum achievable SPI frequency depends on `clkfreq`:

- At 320 MHz: max SPI = 320/(4*2) = 40 MHz, but SD spec caps at 25 MHz
- At 200 MHz: half_period=4 yields exactly 25 MHz
- Below 200 MHz: SPI drops below 25 MHz (e.g., 160 MHz -> 20 MHz)

Because the half-period is an integer, the clock the card actually sees is usually *below*
the 25 MHz target, and it is the SCK on the pin -- not the sysclk -- that a card
reacts to. A 25 MHz target lands exactly on 25.00 MHz only at sysclks that are multiples
of 50 MHz (200, 250, 300); in between, the half-period rounds up:

| sysclk | half-period | actual SCK |
|---|---|---|
| 340 MHz | 7 | 24.29 MHz |
| 320 MHz | 7 | 22.86 MHz |
| 300 MHz | 6 | 25.00 MHz |
| 270 MHz | 6 | 22.50 MHz |
| 250 MHz | 5 | 25.00 MHz |
| 200 MHz | 4 | 25.00 MHz |

So 320 MHz drives a card *slower* than 300 MHz, and a marginal card can fail at 300 or
340 MHz while reading cleanly at 270 or 320 MHz because its bus is genuinely being
clocked faster there.

Formal driver support is up to 320 MHz (Parallax's documented PLL maximum): the driver
runs at any system clock that supports the 25 MHz SPI rate, up to that ceiling. The
project's internal testing goes up to 340 MHz, tested clean on two P2 boards; at 350 MHz one of the two boards' hub RAM
returned wrong bits, so 350 MHz is not supported. Where the clock lands exactly on the target there is no rounding
margin, which is why the dummy-CRC clock probe starts one step slower in that case (see
*Card Compatibility Handling*).

The driver starts at 400 kHz for card initialization (SD specification requirement), then `setOptimalSpeed()` switches to the card's maximum speed (up to 25 MHz) after init.

### Card Initialisation Starts by Quiescing the Card (v2.0.0)

`initCard()` issues **CMD12 (STOP_TRANSMISSION) before CMD0**, unconditionally, on
every driver start.

**Why: the driver is not the only bus master.** On the P2 Edge the microSD socket
shares P58-P61 with the boot flash, and the two pin roles do not line up:

| Pin | Flash role | microSD role |
|---|---|---|
| P58 | DO | MISO |
| P59 | DI | MOSI |
| **P60** | **CLK** | **DAT3/CS** |
| **P61** | **CS** | **CLK** |

CLK and CS are swapped. So while the boot sequence touches flash, the card sees
**its own chip-select toggling at flash clock rate** with traffic on its data
lines — on every reset, at RCFAST, before a single user instruction executes.

**A card left mid-transfer by that is streaming, not listening.** CMD0 sent into
the stream is data rather than a command, so initialisation sees five silent
retries and reports `E_NO_CARD` for a card that is present and healthy. Nothing
downstream recovers it: a multiple-block read continues until told to stop, so
additional clocking only feeds it, and waiting does not help — both measured, at
102,400 clocks in each CS polarity and at 120 seconds of powered idle. Only
removing power cleared it.

CMD12 is what the SD specification designates for this (Part 1 Physical Layer
§4.3): *"All data read commands can be aborted any time by the stop command
(CMD12). The data transfer will terminate and the card will return to the Transfer
State."*

**It is safe to run unconditionally.** On an idle card CMD12 has nothing to stop
and returns an error bit the driver ignores; there is no state to get wrong. The
cost is one command plus a short settle delay, once per start. Because the init does
not act on the reply, it waits for it only 17 bytes after the frame (`INIT_CMD12_R1_POLLS`:
one data byte a card still streaming can send before it stops, then twice NCR, the 8
bytes the full specification's SPI timing table lets a card take to reply; the Simplified
Specification leaves that table out), not the 1 s every other command sent through `cmd()`
waits. A card that gives no reply costs those bytes rather than a second of the mount. How long the CMD12 took is in `getInitCmd12Us()`
(`SD_INCLUDE_HEALTH`).

**A card still programming is waited for, with the card selected.** A card that was
writing when the reset came holds MISO low (`$00`) while it is selected and busy.
When the init's first CMD0 draws `$00`, the init selects the card and, while the
line reads `$00`, keeps clocking `$FF` and waiting, up to 500 ms
(`INIT_BUSY_CEILING_MS`, the write-busy ceiling of an SDXC card in Physical Layer
4.6.2.2; the card's class is not known before the init). Only `$00` is waited on: a
card left in a read's data state sends data bytes, not a held-low line, and the
init's CMD12 is what stops it, so a wait for `$FF` would hold exactly that card to
the ceiling. The check never runs before CMD0, because a cold card is still in SD
mode then and the line reads 0 with CS low whether or not a card is there. The time
waited is in `getLastInitProbe()` (`SD_INCLUDE_HEALTH`).

**Scope of the original defect:** it required a card that had been used before the
reset, and appeared most readily on marginal or counterfeit silicon. Mainstream
cards were not observed to wedge — but the exposure is a property of the board's
pin sharing, not of any particular card.

**The production speed bound (v2.0.0).** User `setSPISpeed()` requests are clamped
at the card's declared `TRAN_SPEED`, itself capped at the SD SPI-mode 25 MHz — and
lifted to 50 MHz only while verified CMD6 high-speed mode is active. Internal speed
changes (the 400 kHz init, `setOptimalSpeed()`, the high-speed path) are unaffected.

The bound exists because above-spec operation was measured to produce **silent
whole-sector write corruption** where the fixed write-path phase pad meets
above-spec frequencies (see `SPI-PHASE-MARGIN-API.md`). The returned `actual_hz`
reports the clamped truth rather than the request. Characterization tools lift the
bound through `debugSetOverspeedAllowed()`.

**High-speed mode does not reach 50 MHz.** The SPI clock is `clkfreq / (2 * hp)`
with integer `hp`, so at 320 MHz sysclk a 50 MHz request resolves to hp=4 and an
actual **40 MHz**. `isHighSpeedActive()` therefore reports the card's *mode*, not
a clock threshold — a frequency comparison would answer FALSE at this project's own
sysclk while high-speed mode was genuinely active. Use `getSPIFrequency()` for the
clock and `isHighSpeedActive()` for the mode; they answer different questions.

**The high-speed read delay is chosen at entry.** Cards launch their read data at one of
two times after the clock edge, a property of the controller that no register shows. So
`attemptHighSpeed()` does not use the default-speed `align_delay` rule: after the switch it
computes three candidate delays from the system clock (`hsReadDelay()`: a fixed part in
system clocks plus 16 ns, for cards that launch early, cards that launch about half a bit
later, and one between the two), verifies the boot sector read at each candidate and at the
delay one system clock either side of it, and keeps the first candidate whose three reads
all pass, for as long as high speed stays active (`hs_read_delay`). The baseline sector is
read first, at the default-mode delay, because the card is still in default mode then. The
verify sector is the volume's boot sector, not a root-directory sector that might be one
repeated value (which reads the same at every alignment); a baseline of one repeated byte
is refused and nothing is switched. A candidate fails on a CRC failure or a mismatch and the
next is tried; any other failure of a verify read (no start token, an error token, the
card's status) ends the selection with that read's status. When no candidate passes, the card
is switched back and stays at the default clock.

**Leaving high-speed mode is explicit.** The CMD6 switch is sticky at the card: a
host that drops its clock without switching the card back strands the link, and
every subsequent transfer fails until re-init. All four exits — the three
verification-failure paths, a user `setSPISpeed()`, and `unmount()` — route through
the same switch-back.

**The switch back is confirmed, and a card that does not confirm it is re-initialised.**
The switch-back's own reply is not taken as proof by itself: with the host clock at the
default-mode rate, the driver asks the card which function it has selected (a CMD6 mode 0
query, which changes nothing). A reply naming the default function confirms it. So does a reply
naming high speed when the switch back's own reply named the default function: some cards go on
reporting high speed to this query until the next CMD0, while a logic analyzer shows their output
already at default-mode timing, the same as a card never switched. Any other reply, and
a query that cannot be read, leaves a card that may still be timing its data for high speed
while the host samples it for default speed, so the driver re-initialises the card: CMD0
returns a card to the default function (Physical Layer 4.3.10). There is one confirmation and
one re-initialisation, and the confirmation is not repeated. The re-initialisation is the
whole card initialization of a mount and takes as long. It keeps the mounted volume,
the open handles, the working directories and the driver's mode, puts command-CRC checking
back as the session had set it, and keeps the `lastStatusUnverified()` bits; what any
initialisation resets (the card warnings and probe results, the per-card counters, the
reply-fault record) starts again. A failed attempt still reports its own failure in `ERROR()`;
only a re-initialisation that itself fails replaces it, with the init's code, and that session
then needs `unmount()` and `mount()`. An `unmount()` whose re-initialisation fails returns that
code when nothing before it failed.

### Sharing the Bus with Another Device

The driver does not arbitrate the bus: the worker cog configures SCK, MOSI, MISO and CS
for itself at start-up (CS and MOSI high, SCK low, SPI mode 0) and owns them until
`stop()`. A second SPI device on the same SCK/MOSI/MISO lines needs at least the
following, all of which follow from how an SD card behaves in SPI mode:

- **Its own chip select**, with only one device selected at a time.
- **SPI mode 0**, the mode this driver uses.
- **A deselected SD card ignores SCK and MOSI and releases MISO**, which is what lets
  another device use the lines. One exception is observed: a card that is still
  programming can hold MISO low even when deselected (the driver does not rely on this: it
  judges the line only by a byte clocked with CS low), so the other device should not run while a driver call, including a background flush or
  an async operation, is in flight.
The driver offers no bus-release call and does not re-establish its pin configuration on
behalf of another user of the lines, so treat any sharing as a design to prove on your
own board.

The boot flash on the P2 Edge is the case where this is not under your control: it shares
the card's pins with the roles of CLK and CS exchanged, which is why `initCard()` begins
with a CMD12 (see above).

### Streamer DMA

Sector transfers use the P2's streamer engine for hardware-accelerated bulk data movement. The streamer moves data between hub RAM and the SPI pins at the full SPI clock rate with no per-byte cog intervention, which is where the driver's 4–5x throughput advantage over a byte loop comes from.

**Read (512 bytes from card) — `readSector()`:**
```
wrfast  #0, p_buf                ' Prime FIFO for hub writes (before DIR-rise)
setxfrq xfrq                     ' Streamer NCO rate (before DIR-rise)
fltl    _sck                     ' Reset SCK smart pin
dirh    _sck                     ' DIR=1 -- base-period counter starts cycling at hp
wypin   clk_count, _sck          ' Y written 2 sysclks after DIRH, inside the first hp
waitx   align_delay              ' Phase pad: sample point vs SCK edge
xinit   stream_mode, init_phase  ' Start RX streamer
waitxfi                          ' Wait for 512 bytes received
```

The read path's ordering constraint is not the same as the write path's. `WYPIN` must
execute **before the first base-period boundary after DIR-rise**, or the first SCK
transition slips by a full half-period when hp <= 6 — so `WYPIN` immediately follows
`DIRH` with no instruction between it and the DIR-rise, and the phase pad is applied
after. `readSectors()` uses `DIRL`+`DRVL` in place of `FLTL`+`DIRH` but keeps the same
`WYPIN`-then-`WAITX`-then-`XINIT` order.

**Write (512 bytes to card):**
```
setxfrq xfrq                     ' Streamer bit rate (before SCK reset)
rdfast  #0, p_buf                ' Prime FIFO -- variable hub wait lands HERE
dirl    _sck                     ' Reset SCK base-period counter
drvl    _sck                     ' Re-enable, counter restarts fresh
waitx   tx_align_delay           ' Phase pad: data bitstream vs SCK edge
xinit   stream_mode, #0          ' Start TX streamer
wypin   clk_count, _sck          ' Start clock
waitxfi                          ' Wait for completion
```

The ordering of those two blocks is not stylistic. It is the subject of the next section.

### Why the FIFO is primed before the clock is reset

This is the most important invariant in the driver's PASM2, and it was learned the hard way in v1.7.0.

**The mechanism.** `DIRL`/`DRVL` on the SCK pin resets the `P_TRANSITION` smart pin's base-period counter, and every SCK edge thereafter lands on a grid anchored at that DIR-rise. `XINIT` starts the streamer, whose NCO ramps from zero at the instant it executes. So the phase between the outgoing data bitstream and the clock edges that latch it is determined entirely by **how many sysclks elapse between the `DRVL` and the `XINIT`**.

Every instruction in that window must therefore take a *fixed, known* number of clocks. Cog ops like `WAITX`, `XINIT` and `WYPIN` do — two clocks each. **`RDFAST` does not.** It blocks while the FIFO fills, and P2KB documents that as `WRFAST finish + 10...17` sysclks — a variable latency, not a fixed instruction count.

What *drives* that variability is not established. P2KB describes a hub operation as completing "in 2-9 clocks depending on when the COG's slot arrives" — a property of issue time — while its hub-slicing section can be read as making it a property of the address requested. The invariant below holds either way, and does not depend on resolving it.

**The consequence, before the fix.** With `RDFAST` sitting between the SCK reset and `XINIT`, the data-to-clock phase was not a compile-time constant. Phases that fell outside the passing window **stored every sector one bit late at the card** — silently. The failure tracked the build: enabling `SD_INCLUDE_SPEED`, which shifts the driver's DAT by 36 bytes, was sufficient to turn a passing configuration into a failing one. That correlation is measured; the causal path from a DAT shift to a phase change is not, and the invariant does not require it.

**Why nothing caught it.** Two independent mechanisms that look like they should have:

- **The card's data-response token said the write was fine.** In SPI mode, write-CRC checking is off unless the host enables it with CMD59, and at the time this driver never sent CMD59. So `dresp = $05` ("data accepted") only ever proved the *packet framing* was well-formed — never that the payload bits were the ones the caller supplied. A card with CRC checking on would have refused these writes outright — which is measured, not inferred: a card in the rig stored a block sent with a wrong CRC when checking was off and refused it when checking was on. Since then the driver leaves checking on at mount for every card that proves it enforces it, and re-sends a refused block (see *Asking the card to check it — CMD59* below).
- **Reading the sector back matched.** The shifted bytes were genuinely what the card had stored, so a read returned them faithfully and a byte-compare against the card's contents agreed with itself. The comparison was tautological. The read path was hardened in an earlier phase and was never affected, which is exactly why the defect presented as "writes are fine, some builds just fail" rather than as a phase problem.

**The fix.** `SETXFRQ` and `RDFAST` (and `WRFAST` on the read side) are hoisted **above** the SCK reset, so the variable latency is spent before the phase-critical window opens. From `DRVL` onward every instruction is a fixed-two-clock cog op, `XINIT` sits at a compile-time-constant offset from the reset, and the phase becomes a build-independent constant.

**Then, and only then, is a single tuned default meaningful.** `tx_align_delay` pads the window to center that constant phase. Its value was measured on hardware: pad-to-phase is a sawtooth of period hp, so only hp distinct phases exist however far the pad is swept. At hp=7 exactly one loses — `pad ≡ 1 (mod 7)`, observed failing at pads 8, 15, 22 and 29 across three runs — and the shipped default of 4 is the centre of the measured passing band `2..7`.

Invariance is not merely argued — it was **measured**: sweeping the streamer's hub buffer through all eight long-aligned positions, on both the write and read paths, returned correct data at every point. See `DOCs/DRIVER-EVOLUTION-v1.6.0-to-v1.7.0.md` §4.7 and `DOCs/SPI-PHASE-MARGIN-API.md`.

**The general lesson, which outlives this bug.** When a smart pin's timing is anchored by an instruction you execute, every instruction between that anchor and the dependent event is part of the timing contract. A hub-touching instruction in that window silently converts a timing constant into something that is not one. What *else* it then depends on can be genuinely hard to pin down — in this driver's case it was never identified, and the fault was observed exactly once despite the ordering being present in eighteen releases. The remedy does not require knowing: move the variable-latency instruction out of the window and the question stops mattering.

### How a Write Block Begins and a Transaction Ends

**A write's start token follows a gap byte.** ChaN's *How to Use MMC/SDC* (its write-timing figure) leaves at least one byte between CMD24's R1 and the data packet. The driver clocks exactly one `$FF` with CS low after the R1, then the token: R1, `$FF`, `$FE` for a single block, and R1, `$FF`, `$FC` for the first block of a `CMD25` (and of each `CMD25` sent again to resume a multi-block write after a refused block). The blocks after the first in one `CMD25` need no gap byte of their own: each follows the busy wait that ended the block before it, which has read at least one `$FF`. The data response, the busy wait and the `$FD` stop follow as the SD specification gives them.

**A transaction ends with CS raised and one `$FF` clocked.** The card releases DataOut in step with SCLK, so the byte lets it let go before the next command begins; the same source says the dummy byte tends to resolve compatibility problems on some cards. Every end of a card transaction takes this one byte: a read or write's success, the refusal and give-up exits, the register reads, the erase, the CMD13 status transaction and the tail of a command that releases CS itself, CMD0 included. Four things are deliberately different: the deselect between CMD55 and its ACMD (`cmd()` leaves CS low for a command that follows), the stop frames sent with CS low inside a stream, the two clock bytes with CS high that open the CMD13 transaction, and the recovery paths (the CS-high clock helper, the card release, init's power-up and recovery clocks), each of which clocks what it needs. Every command also opens with one byte clocked with CS high and one with CS low (the preselect byte) before its frame. A single-block write that gets no data response, whose busy wait runs out, or whose burst expires is ended as a multi-block write's failure is, by the end-the-card step (*The card state and recovery*, below).

**What it costs.** One byte is 8 SPI clocks, about 0.35 µs at 22.9 MHz. A single-block write gains three (its gap, its end and the end of its `CMD13` status check), a single-block read and each other command one; on the wire that is under 1% of the roughly 4,150 clocks of a sector transfer, and each byte is also one short call. A multi-block write gains one gap byte per `CMD25`, not per block.

### Receive Alignment and Socket Timing

The read path's `align_delay` (the `WAITX` phase pad in the streamer read block above, computed as `hp` plus an offset that defaults to **+5** since v2.0.0) has the same character as `tx_align_delay`: it selects where, within the bit cell, the streamer samples MISO. Its passing band has been measured directly on hardware, with three results a reader of this driver should know.

**The requirement rises with SPI frequency and with wiring delay.** The passing band's lower edge follows `align_delay ≥ hp + k`, where k grows as the SPI clock rises, because the card's clock-to-output delay (t_ODLY) plus the round-trip wire time consumes a growing fraction of the shrinking bit cell. When `align_delay` falls below the band, the streamer captures each bit one position early and the entire 512-byte payload arrives as a **one-bit right shift** — confirmed byte-for-byte on hardware (`$C1` stored, `$E0` received, uniformly across a whole sector). Slow-launching silicon (measured on a counterfeit-class SDSC card) exits the band at lower frequencies than mainstream cards; every card measured to date is inside the band at the production 25 MHz default.

**The default now sits at the band's centre.** Through v1.7.0 the shipped
`align_delay = hp + 0` sat at the band's *lower edge*. Five independent passing-band
sweeps — two card families, both sockets, three frequencies — all centred on **+5**,
and a later survey across four further controller families (SanDisk, Samsung,
Longsys, Phison) found every one of them centred there too. The offset default moved
to +5 in v2.0.0. One exception is carried: at hp=4 in default speed the positive offset is withheld
(`align_delay = hp`), because +5 exceeds the whole bit period there. In verified high-speed
mode the offset does not apply at all: the delay is the one chosen at entry (see the
high-speed read delay above).

**Two physical sockets on the same board differ measurably.** On the reference setup (P2 Edge module), the module's onboard microSD socket and an external header-wired adapter socket were characterized against each other with cards swapped between them to separate card effects from socket effects. The adapter's extra wiring consumes one additional alignment tick at 350 MHz sysclk — as a physical quantity, **between 0 and ~5.7 ns of additional round-trip delay, most likely ~3 ns** (the method quantizes to one 2.857 ns sysclk tick; state this number in nanoseconds, since the tick count it costs depends on sysclk). The same extra delay lowers the adapter's command-response ceiling: R1 responses arrive bit-slipped above ~37 MHz on the adapter (out-of-spec territory — production 25 MHz carries wide margin), while the onboard socket is clean at every frequency the driver can generate at 350 MHz sysclk.

**CRC does not referee this failure on every card.** Cards in the dummy-data-CRC quirk class (`CW_NO_DATA_CRC`) return a constant in the CRC position, so a one-bit-shifted payload from such a card raises no CRC error — the corruption is silent. Detecting misalignment on these cards requires comparing a streamer read against a byte-by-byte smart-pin read of the same sector, which is how the characterization instruments (`SD_socket_shmoo.spin2` and `SD_phase_sweep_test.spin2`, in the `diagnostic-tests` folder of the source repository github.com/ironsheep/P2-uSD-FAT32-FS, not in the release package) score them. This is why any alignment mitigation must be proactive (measure the band, sit inside it) rather than reactive to CRC errors.

Measurement conditions for all numbers above: 350 MHz sysclk except where noted, sector reads scored by CRC compare and byte-compare against a low-speed reference, ±1 sysclk tick resolution. The full account, including the method and its limits, is in [Socket Timing Characterization](Research/SD-SOCKET-TIMING-CASE-STUDY.md).

## Card Identification and Adaptive Timing

After card initialization completes (CMD0/CMD8/ACMD41/CMD58), the driver reads two card registers to configure itself for the specific card inserted:

### What the Driver Reads

**CID register** (16 bytes, via CMD10): Contains manufacturer identity. The driver extracts the manufacturer ID byte (byte 0) to identify the card brand.

**CSD register** (16 bytes, via CMD9): Contains the card's electrical and timing characteristics. The driver extracts three fields:

| CSD Field | Location | What It Tells Us |
|-----------|----------|-----------------|
| TRAN_SPEED | Byte 3 | Maximum SPI clock frequency the card supports |
| TAAC (+ NSAC) | Bytes 1-2 | Read access time (how long a read operation may take). Only TAAC sets a timeout; NSAC is read for diagnostics |
| R2W_FACTOR | Byte 12, bits [4:2] | Write-to-read timeout ratio (writes take longer than reads). Read for diagnostics; no timeout uses it |

### How the Driver Uses This Data

**SPI clock speed** (`card_max_speed_hz`): TRAN_SPEED is a two-part encoded field -- a time value multiplier (bits [6:3]) and a rate unit (bits [2:0]). The driver decodes this to get the card's maximum transfer rate in Hz. Most SDHC/SDXC cards report 25 MHz. The SPI clock is set to the lesser of the card's reported maximum and 25 MHz (the SD SPI mode ceiling).

**Read timeouts** (`card_read_timeout_ms`): Used by `readSector()` and the multi-block read's start-token waits when waiting for the card to deliver data. If the card doesn't respond within this window, the operation returns `E_TIMEOUT`.

- SDHC/SDXC (CSD v2.0): Fixed at 100ms per specification
- SDSC (CSD v1.0): 100 times TAAC, clamped to 100 ms - 5 s. NSAC is not used

**A read given up after its command went out is stopped before the card is deselected.** A
card that took a read command and has not finished sending its block is still in the read's
data state: deselected there, it answers later commands as illegal, or goes on sending under
the next one. So every exit that gives a data read up with the block possibly still coming
sends CMD12 with chip select still low, waits out its busy, and only then deselects (a stop
that cannot be confirmed leaves the card state `CST_UNCONFIRMED`, and the driver recovers the
card and repeats the call once): a single-block read whose start token never came, whose
token byte was neither idle, a start token nor a data error token, or whose burst the
streamer did not finish; a multi-block read whose R1 was lost; a register read (CSD, CID,
SCR, SD Status, the CMD6 block) that got no R1 or no start token, and an SD Status read whose
status byte was not zero; and the init's own probe reads that got no start token. The stop
changes neither the status the call returns nor its retry behaviour; a stop whose busy reaches
the busy ceiling leaves the card in `CST_NEEDS_POWER_CYCLE`. Several exits send none, because
there is no read to stop or no way to send one: a read command the card never answered (the
command's own timeout has already deselected the card), a read command the card refused (an R1
with an error bit: the card did not execute it, so no data block follows, and the transaction
is simply ended), a read that met a data error token (the card "will not transmit any data",
Physical Layer 7.2.3), and a single-block or register read that met a line held low (`$00`
where a token was due), which is not a byte the card sent.

**Write timeouts** (the busy ceiling, `getBusyCeiling()`): Used by `writeSector()` and the busy waits when waiting for the card to finish programming flash. Write timeouts are longer than read timeouts because flash programming is inherently slower than reading.

- Every card class: one ceiling, 2000 ms by default (`BUSY_CEILING_MS`), set between 2000 and 60000 ms with `setBusyCeiling()`. It is four times the 500 ms an SDXC card may stay busy (Physical Layer 4.6.2.2), so a compliant card is never declared dead, and it is bounded on purpose: an SDSC card's R2W_FACTOR-derived timeout could reach 30 s, and the worker would sit that long on one command. A busy that outlasts it leaves the card in `CST_NEEDS_POWER_CYCLE`; the waits and the ceiling are described in *The card state and recovery*, below.

**The SDSC timeouts are conservative.** The specification (Physical Layer 4.6.2.1, 4.6.2.2) gives an SDSC card's read timeout as 100 times its read access time (TAAC plus NSAC), or 100 ms, whichever is lower, and its write timeout as 100 times its typical program time (the read access time times R2W_FACTOR), or 250 ms, whichever is lower. Both ceilings are therefore never above 100 ms and 250 ms. The driver's read timeout is never below 100 ms (a start-token wait is never shorter than 400 ms) and its write timeout is the busy ceiling, 2000 ms by default, so neither is ever shorter than the specification allows, for any CSD a card can carry. TAAC has 16 time values (the value 0 is reserved) and 8 units, 128 codes in all. The read timeout the driver applies to each, in milliseconds (100 times TAAC, clamped to 100 ms - 5 s; the reserved value 0 reads as 0 and so as 100):

| TAAC unit \ time value | 0 (reserved) | 1.0 | 1.2 | 1.3 | 1.5 | 2.0 | 2.5 | 3.0 | 3.5 | 4.0 | 4.5 | 5.0 | 5.5 | 6.0 | 7.0 | 8.0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 ns | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 10 ns | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 100 ns | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 1 µs | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 10 µs | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 100 µs | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 1 ms | 100 | 100 | 120 | 130 | 150 | 200 | 250 | 300 | 350 | 400 | 450 | 500 | 550 | 600 | 700 | 800 |
| 10 ms | 100 | 1000 | 1200 | 1300 | 1500 | 2000 | 2500 | 3000 | 3500 | 4000 | 4500 | 5000 | 5000 | 5000 | 5000 | 5000 |

The smallest of the 128 values is 100 ms. The write timeout `getWriteTimeout()` reports for an SDSC card is 100 times TAAC in whole milliseconds, before the 100 ms floor and the 5 s cap above and taken as at least 1 ms, shifted left by R2W_FACTOR (at most 5) and capped at 250 ms, the specification's SDSC write figure (4.6.2.2); for SDHC it is 250 ms and for SDXC 500 ms. No wait uses it: the write busy wait is bounded by the busy ceiling. A real SDSC card's CSD has not been measured on the bench (the SDSC-sized cards the project holds are counterfeits that report SDHC constants), so this table is what the arithmetic gives for every CSD the specification can encode, not a measurement of a card.

Both are measured on the worker as differences of the counter's lower long, never with `GETMS()` (see the Clock section, *the card deadlines*).

### Fallback Defaults

If CID or CSD reads fail (rare but possible on marginal cards), the driver uses safe defaults:

| Parameter | Default | Rationale |
|-----------|---------|-----------|
| `card_max_speed_hz` | 25 MHz | SD SPI mode maximum |
| `card_read_timeout_ms` | 100 ms | SDHC spec value |
| `card_write_timeout_ms` | 250 ms | The SDHC and SDSC write figure in the specification (4.6.2.2) |

## Multi-Sector Operations

### CMD18 (READ_MULTIPLE_BLOCK)

`readSectors(start_sector, count, p_buffer)` reads consecutive sectors in a single command:

1. Send CMD18 with starting sector address
2. For each sector: wait for `$FE` token, streamer-receive 512 bytes, validate CRC
3. On a CRC mismatch, stop reading. The sector is **not** counted, `last_cmd18_fail`
   becomes 7, and the caller gets a count short of what it asked for. A CMD18 stream
   cannot be asked to resend one block, so there is no per-sector retry here the way
   there is in `readSector()` -- the caller retries the range, or falls back to
   single-block reads, which do retry.
4. Send CMD12 (STOP_TRANSMISSION) to end the transfer. On this path the last block's
   CRC is checked after CMD12 has gone out and CS has risen, not before: the card has
   nothing more to send by then, so the check no longer holds the stop back. The outcome
   is the one step 3 describes -- a last block that fails is not counted, path 7.
5. Verify card status with CMD13

#### Stopping a multi-block read: CMD12 and the read-ahead race

Some fast cards read ahead. SPI is full duplex -- every byte the host sends returns a
byte from the card -- so while the host clocks out the seven bytes of CMD12 the card
may already be sending the *next* block. A capture of the bytes returned during CMD12
on two 64 GB cards (Silicon Power Elite, Lexar) showed `$FF $FF $FE $CC $CC $CC $FF`:
the `$FE` data token of the next block arrives two byte-times after the previous block's
CRC, and block data is streaming before the stop takes effect. On cards with an empty
pipeline the same capture is all `$FF`.

Most of the time the card's R1 still arrives intact (`$00`). On the Silicon Power Elite
it occasionally arrives displaced, with residual data in front of it -- `$E0`, bit 7
set, which is not a valid R1.

**Why the driver cannot find R1 by scanning.** As for every command (see *Finding R1*
below), `sendStopTransmission()` takes the first byte after the stuff byte that is not
`$FF` as CMD12's reply. Scanning on to a later byte that looks valid would not help:
during a stream a *data* byte can have any value, including one with bit 7 clear, so no
byte-level rule can tell data from a response. SPI has no framing; position is the only
evidence, and the displaced R1 destroys position. The bytes the card sends *during* this
frame are not recorded, as they are for every other command: they are the stream's own data.

**What it does instead.** CMD12's R1 is judged exactly, by the one judging rule (*The card
state and recovery*, below): `$00` is a stop that was taken, and `$04` (illegal command) is a
card that had nothing to stop; any other value, no R1 in the window or a short capture means
the end is **not confirmed**. The card state is raised to `CST_UNCONFIRMED` and nothing more is
sent to a card that may still be streaming (no status command either: a command sent while the
card may still be sending data can disturb the transfer, Physical Layer §7.2.8). The garbled
stop reply is recorded (`getLastReplyFault()`, `RF_READ_STOP`), and so is the status check the
read skipped (`lastStatusUnverified()` reports `SU_READ_SECTORS`, on any card). Then:

- If every requested sector had already arrived and matched its own CRC-16, the read still
  **does not stand as a success** on a stop that cannot be confirmed: it fails on path 3
  (`getLastCMD18FailPath()`, under `SD_INCLUDE_HEALTH`) with the count of sectors that
  arrived. The driver then recovers the card (re-initialises it and proves it with a status
  check and a read of a known sector) and reads the range once more; the call returns that
  second read's status, and `getRecoveryCounts()` shows the recovery and the repeat.
- If sectors were missing, the call fails and `lastRawSectorCount()` names the sectors that did
  validate. The failure keeps the cause that cut the stream short -- a data CRC
  mismatch (path 7, `E_CRC_ERROR`) or a data token that did not come or was an error token
  (path 2) -- and only a short stream with no cause of its own is reported as the stop's (path
  3, `E_IO_ERROR`). The card is recovered, and the read repeated, in the same way.

A card that answers CMD12 cleanly never reaches this code.

**A stop reply that begins off the byte grid is found by its first 0 bit.** A card may send
the stop's R1 a few bits after a byte boundary, the line idling high until then. Captured
bytes `$84 $7F` are `1000_0100 0111_1111`: one idle bit, then the R1 `0000_1000` (`$08`), then
the line high again. `$E1 $1F` is the same reply three bits late. The Linux MMC SPI driver
(`mmc_spi_response_get()`) meets the same cards: it notes that the byte after a stop "may
include two data bits", and it realigns a response whose first byte has bit 7 set, shifting
it left past its leading 1 bits. `sendStopTransmission()` does this for the stop's reply and
for no other reply. When a byte `b1` from `$80` to `$F7` (bit 7 set and one to four leading 1
bits) arrives in the reply wait, it reads the next byte `b2` and counts the leading 1 bits of
`b1` as `k`. The pair is a shifted R1 exactly when `b2` is not `$FF` and the low `8 - k` bits
of `b2` are all 1, which says the line returned to idle after the reply; the R1 is then
`((b1 << 8 | b2) << k) >> 8`, whose bit 7 is clear by construction, and it is judged as an R1
on the grid is. A `b2` of `$FF` would make a reply ending in 1 bits, which no confirming R1
does. A shift of five or more is not taken: it leaves three or fewer bits of `b2` to show the
idle line, too few to tell a late reply from a start token one bit early (`$FC`) followed by
data. Any other pair is read as before: `b1` is passed over and `b2` is judged as the next
byte (`$C3 $00` is no shifted reply, so its R1 is the `$00`). The stuff byte's slot does not
begin a pair. The raw bytes stay in the capture
(`getLastCMD12Capture()`), and a HEALTH build counts the stops read this way and keeps the last
`k` (`getStopReplyShifts()`). Realigning changes what is read, not how the stop is judged: a
realigned `$08` is still not an R1 that confirms the stop, so the end stays unconfirmed and
the read is recovered and repeated.

#### No status check after a single-sector read

A single-sector read sends no CMD13. A read that fails sends a data error token in place of
the block, and the four low bits of that token are the same error bits as the R2 status
(Physical Layer 7.3.3.3), so a block whose start token arrived and whose CRC-16 passed (or
whose check the card's dummy CRC made unavailable) is a complete read. The status check the
specification asks for after a write (7.2.4) is for errors the card finds only while
programming, and a read has no counterpart. The CMD13 after a multi-sector read stays: it is
half of the stop's confirmation, and the stop's R1 alone cannot be trusted. Because a
single-sector read has no check to skip, `lastStatusUnverified()` has no bit for it.

**CMD23 would remove the race, and cards cannot be trusted to offer it.** CMD23
(SET_BLOCK_COUNT) tells the card how many blocks to send, so it stops by itself and no
CMD12 is needed. Both cards in the original survey that advertised CMD23 in the SCR
`CMD_SUPPORT` field refused it in SPI mode with R1 `$04` (illegal command), so the
driver does not believe the SCR: `probeCmd23()` sends a real CMD23 at init and sets
`CC_CMD23_SUPPORTED` only if the card accepts it. If a card that passed the probe later
sends a byte after its count, the driver records it (`RF_CMD23_STRAY`), stops the stream
with CMD12, clears the flag, and falls back to CMD12 for the rest of the session.

#### Finding R1: skip bytes with bit 7 set, and record them

A valid R1 always has bit 7 clear (Physical Layer §7.3.2.1). After a completed operation the
bus can still carry residue -- a data token, CRC bytes, settling noise -- and much of it has
bit 7 set. The driver's R1 scan (`cmd()`, the CMD13 transaction and the register reads)
therefore passes over any byte with bit 7 set and latches the first byte with it clear.
Taking the first byte that is not `$FF` instead is wrong: on an older 16 GB card (MID `$1D`)
it reads a leftover `$C1` as R1, then the real R1 as the status byte, and reports a healthy
card as failing every CMD13 with `STATUS=$3F` -- six error bits at once, which cannot happen.
The card was never at fault. The CMD13 reliability probe (`CW_CMD13_UNRELIABLE`) remains as a
safety net for a card that is still inconsistent after the correct scan.

**What is recorded, and what is not acted on.** Every byte passed over that is not `$FF` is
recorded (`getLastReplyFault()`, `SD_INCLUDE_HEALTH`: `RF_OFF_GRID`, the command, the byte,
and a count). The record is how the question "does this card send a byte before its R1, and
on which commands" is answered by measurement; it changes nothing the driver does. The same
record holds the garbled stop of a read that stands (`RF_READ_STOP`, above) and a CMD23 read's
stray byte (`RF_CMD23_STRAY`, above); none of them changes a call's result.

**The byte before a command.** The byte clocked with CS low before a command frame is looked
at: `$00`, or a busy that ends partway through the byte, is a card still busy, and the command
waits for it (bounded, 500 ms, `PRESELECT_BUSY_MS`; a selected busy card rejects every command,
§7.2.4), then goes out; any other value is not a busy, and the command goes out at once. The
waits are counted (`getLastReplyFault()`'s `preselectWaits`). CMD0, the reset, and the CMD12
that stops a read stream or opens init are not looked at, because they are sent precisely when
the line may carry anything.

The bit-7 rule and the stop of a read stream (above) are complementary: the first finds R1
on an idle or settling bus, the second terminates an active stream so the bus becomes
idle.

### CMD25 (WRITE_MULTIPLE_BLOCK)

`writeSectors(start_sector, count, p_buffer)` writes consecutive sectors:

1. Send CMD25 with starting sector address
2. For each sector: send `$FC` token, streamer-transmit 512 bytes + CRC, wait for card busy
3. Send `$FD` stop token, wait for final programming
4. Verify card status with CMD13

Multi-sector operations are significantly faster than single-sector loops because they eliminate per-sector command overhead and allow the card's internal controller to optimize flash writes for sequential access.

#### Stopping a multi-block write: `$FD` normally, CMD12 after a refused block

Step 3 above is the **normal** termination. (A block the card refuses on its CRC is
stopped with CMD12 and then written again; see *A multi-block write sends a refused block
again* under the CRC section.) The error path is different, and the
specification's wording around it is easy to misread, so the reasoning is recorded here.

Three passages appear to be in tension:

| passage | what it actually governs |
|---|---|
| §7.2.4 — *"the stop transmission will be done by sending 'Stop Tran' token…"* | **normal** termination. Its *next* sentence handles the error case and names ACMD22 |
| Table 7-4 note 2 — *"…whether the pre-erase (ACMD23) feature is used or not"* | the **pre-erase feature**. It is a note on the ACMD23 row and says nothing about errors |
| §7.3.3.1 — *"In case of any error (CRC or Write Error)… the host **shall** stop the data transmission using CMD12"* | the **error** case |

**The "whether…or not" clause is the trap.** Read as "regardless of error" it manufactures
a contradiction between §7.2.4 and §7.3.3.1. It qualifies pre-erase. Read that way the
text is consistent on paper: Stop Tran terminates a normal multi-block write, and CMD12
terminates one that failed.

**The driver does what the two passages say, and listens to which one the card heard.**
`writeSectors()` classifies its exits into four paths:

| path | situation | what the driver sends |
|---|---|---|
| 0 | every block accepted | `$FD` Stop Tran, then busy wait, then CMD13. A CMD13 that reports a fault leaves the count full and still fails the write (`E_IO_ERROR`), with one exception after a write that ends on the card's last sector (below) |
| 1 | a block's streamer burst, its `$FC` token or a CRC byte expired | no ordinary stop: the end-the-card step finishes the block with a deliberately wrong CRC (the card refuses it instead of programming what the next command's bytes would make of it), waits its busy, then `$FD` Stop Tran and its busy (or CMD12 and its busy when the card refused that block with `$0B` or `$0D`), then CMD13; the call fails (`E_TIMEOUT`; an expired burst is recorded as `getLastCMD25FailPath()` 10), and the driver sends the range again once the card is confirmed idle |
| 5 | no data response arrived after a whole block, or the busy wait showed a stream | the block and its CRC went out whole, so no filler follows them: the end-the-card step waits the busy, then the status check (CMD13) confirms; the call fails and the driver sends the range again once the card is confirmed idle |
| 2 | a block rejected by its data-response token: `$0D` (write error); a `$0B` (CRC) whose busy ended is path 4 (next row) | wait for the card to release busy, then CMD12, its R1 and its busy (below), CMD13 |
| 4 | a block refused with `$0B` (CRC) whose busy ended: the loop stops and resumes the transfer itself, so the stop after the loop sends nothing | CMD12, its R1 and its busy, CMD13, then the refused block through the single-block write and a new `CMD25` for the rest. The call returns `SUCCESS` when the block lands; otherwise the refusal stays recorded as path 4 and the call returns `E_CRC_ERROR` (a failed resumed `CMD25` returns its own code) |
| 2 | a block answered with a token that is none of the three defined | wait for the card to release busy, then `$FD` Stop Tran, its busy, CMD13 -- the stop that always worked for these |
| 3 | card stuck busy past the busy ceiling | no stop (a stop against a busy card is undefined): the card state goes to `CST_NEEDS_POWER_CYCLE`, only the closing byte is clocked, and the call returns `E_CARD_NEEDS_POWER_CYCLE` |

`getTestCmd12StopCount()` (`SD_INCLUDE_TEST_HOOKS`) counts the CMD12 stops sent, the write's
among them.

**The one status report after path 0 that does not fail the write.** One card has so far been
seen to end every CMD25 whose last block is the card's last sector the same way: every
block answered `$E5` (accepted), the `$FD` stop and its busy complete, and then CMD13 answers R1
`$40` (parameter error) and status `$80` (out of range), no other bit. The same card answers
`$00 $00` after a CMD24 to the last sector, after a CMD25 that ends one sector short of it, and
after a CMD18 read that ends on it. `writeSectors()` takes that exact pair, after that exact
run, as no fault (`lastWriteBlockOutOfRange()`): the write returns `SUCCESS` with every sector
counted, no failure path is recorded, and the card stays ready. **That is a reading, not a
fact.** The driver reads the pair as the card's address counter stepping past the card's end
once the last block is taken -- the condition §4.3.3 tells the host to ignore after a CMD18
read of the last block. The specification allows another reading: §7.2.4 says *"Some errors
(e.g. address out of range, write protect violation etc.) are detected during programming
only"*, read with CMD13 once programming completes, and §4.20.3 (p190) says an address or
range error may show in the R1 of the next command, CMD12 or CMD13. Together those could mean
the last block's programming failed. §4.3.3's ignore rule is for reads only, and nothing in the
specification tells the host to ignore a range error after a write. So the call's `SUCCESS`
here means the card accepted every block, not that the last one is proven programmed, and the
rule holds only while a write of new content ending on the card's last sector reads back as
written. Any other status error, or the same pair after a write that ends anywhere else, is
still path 7 and `E_IO_ERROR`. The bit in the status byte is *"out of range | csd overwrite"*
(§7.3.2.3, Figure 7-10). The specification ties CSD overwrite to programming the CSD (CMD27,
PROGRAM_CSD), and on that basis the driver takes the bit, after a data write, as out of range. `getLastCMD13()` still reads `$4080`.

**Path 2 sends CMD12 for a refused block, and the card's answer says which kind of card it is.** The
specification does not say whether a card stays in the write's data phase after it has
refused a block, and cards differ. Both kinds have been measured on hardware:

- **A card that stays in the data phase** finds tokens by scanning bit by bit. The idle byte
  before CMD12 and CMD12's first byte (`$FF $4C`) hold `$FD` two bits into the `$4C`, so the
  card takes the frame's leading bits as the Stop Tran token -- in the place §7.2.4 puts it,
  "instead of 'Start Block' token at the beginning of the next block" -- goes busy inside
  the frame, as after a real `$FD`, and lets the rest of the frame fall into its busy.
- **A card that leaves the data phase by itself** after the refusal starts a command at any 0
  bit. To it a `$FD` is the start of a command: the token is lost, its replies come off the
  byte grid, and its write stays open until CMD12 or CMD0. The first data command it is sent
  while the write is open leaves it unreachable until its power is cycled. CMD12 is the
  command it closes the write with, and it answers with an R1 on the grid.

So CMD12 stops both, where `$FD` stops only the first. The driver takes CMD12 as the R1b
command it is (§7.3.2.1): the first byte with bit 7 clear in the 16 bytes after the frame
(`CMD12_R1_POLLS`) is its R1, and the busy after it is waited out with CS still low. The bytes
are kept (`getLastCMD12Capture()`, and `getLastCMD12Result()` says whether an R1 came and
whether the busy ended). The stop is sent once. When no R1 comes, or the busy does not end,
no second stop follows: the end-the-card step waits the busy and its status check (CMD13)
confirms the end, a busy that reaches the ceiling is sent only the closing byte, and the write
returns the refused block's error (for a `$0B` that means the block is not written again).

**Path 2 waits for busy before the CMD12.** The next block begins only after the current
block's busy period, and the card holds DataOut low while it programs. A stop sent into
that period is lost. The wait also means the byte before the frame is idle on both kinds of
card. A busy that outlasts the ceiling turns path 2 into path 3.

**The count is exact.** A block is counted only after its data response was "accepted" and
its busy period completed, so `lastRawSectorCount()` is the number of blocks that landed.
The driver does not issue ACMD22 (SEND_NUM_WR_BLOCKS), which §7.2.4 says the host shall
use after a write error to fetch that number from the card; its own count is the figure
available. A caller that retries after a failure may therefore rewrite blocks the card had
already programmed, which is harmless for idempotent data.

**Where the reading and the card disagree, the card wins.** Readings of those passages
produced different answers, and the cards themselves differ; what settled the question was
running it on cards of both kinds. The driver follows §7.2.4 on the normal end and §7.3.3.1
on the error stop, and it hears from the card which of the two the card took.

## CRC-16 Validation

The driver validates data integrity using CRC-16-CCITT on every sector transfer:

```spin2
PRI calcDataCRC(pData, len) : crc | raw
  raw := GETCRC(pData, CRC_POLY_REFLECTED, len)
  crc := ((raw ^ CRC_BASE_512) REV 31) >> 16
```

- Uses the P2's hardware `GETCRC` instruction (no lookup table needed)
- `CRC_POLY_REFLECTED` ($8408) is the CRC-16-CCITT polynomial in LSB-first form
- `CRC_BASE_512` ($2C68) compensates for `GETCRC` initialization differences
- The `REV 31` + `>> 16` converts from reflected to standard bit order
- CRC validation is enabled by default (`diag_crc_enabled` = 1)
- **Reads:** Card sends CRC after 512 data bytes; driver calculates CRC from received data and compares
- **Writes:** Driver calculates CRC from data and sends it after the 512 data bytes

The match/mismatch counters are available via `SD_INCLUDE_HEALTH`, and the `setCRCValidation()` toggle with its `crcValidation()` reading via `SD_INCLUDE_ADVANCED` (see Conditional Compilation).

## CMD6 switch-status CRC — a divergence we take deliberately

The specification carries exactly one instruction to a host about what to *do* after a
CRC error, and it is not the one you would expect. §4.3.10, Switch Function Command:

> If CRC error occurs on the status data, the host **should** issue a power cycle.

§7.2.13 carries §4.3.10 into SPI mode with two named exceptions — the command is valid
in the not-idle state, and the switching period is 8 clocks after the R1 end bit —
**neither of which is the CRC rule**. So it applies to us.

**What the driver does instead.** The CMD6 switch status is read through
`fetchDataRegister()`, which retries `MAX_REG_CRC_ATTEMPTS` (2) times and then reports
`E_CRC_ERROR`. No power cycle is attempted, because the driver has no control over card
power and cannot attempt one.

**Why this is a considered divergence and not a gap.** The power-cycle advice exists
because a host that cannot trust the switch status has no other way to learn what mode
the card is now in — a corrupt status leaves the host guessing whether the switch took
effect, and guessing wrong means running the bus at a rate the card is not in.

**We do not guess. We measure.** `do_attempt_high_speed()` never trusts the switch status
as evidence that the card switched. It re-reads a real sector at the new rate and compares
it long-by-long against a baseline captured at a safe rate. On any mismatch it drops back
to 25 MHz, returns the card to default speed mode, reports `E_IO_ERROR` rather than the
"card said no" that a mere absence of the feature would give, and invalidates the buffer
holding the suspect-speed bytes. `hs_mode_active` is set at that one verified point and
nowhere else.

So the state the power cycle exists to recover from — a card in an unknown mode — is a
state this driver does not enter. The obligation is also *should*, not *shall*.

**What we are NOT claiming.** This is not a demonstration that a power cycle is
unnecessary in general; it is that our recovery covers the case the advice is aimed at.
A host without an empirical verification step should follow the specification.

This is a deliberate divergence from the specification's advice, recorded here rather
than left implicit, because a divergence nobody wrote down is indistinguishable from one
nobody noticed.

⛔ **THIS DESIGN IS SETTLED: DO NOT REPLACE THE VERIFICATION WITH A BLIND RESET.** The
obvious objection is that a corrupt switch status leaves the card in a mode the host cannot
know. **That objection is answered three paragraphs above:** the driver never trusts the
switch status — it re-reads a sector and compares. Empirical verification is stronger than
a blind reset.

One fact is worth keeping, because it corrects a premise this section
might otherwise leave unstated: §4.3.10 says all functions return to default *"after a power cycle, CMD6 (Mode 1
operation with Function 0…) **or CMD0**"*, so a host **can** honour the advice's intent
without controlling card power. **We do not need to, because we measure instead** — but "the
driver cannot perform a power cycle" is not the reason, and should not be offered as one.

## Command CRC-7

Every command frame ends with a byte carrying a 7-bit CRC over the five bytes
before it — `[$40 | op]` and the 32-bit argument — shifted up one place with the
frame's end bit in bit 0. The polynomial is x⁷ + x³ + 1, MSB-first, initial value
zero, no final inversion.

`calcCommandCRC(op, arg)` computes it, in inline PASM2, and **the general frame
builders call it** — `cmd()` and `fetchDataRegisterOnce()`. There is deliberately
no table of per-command literals. Half the commands the driver issues carry an
argument that changes on every call (CMD17, CMD18, CMD23, CMD24, CMD25, CMD32,
CMD33), so no table could cover them, and those are the commands that carry the
traffic. A table would save work only on the initialization path, where it is not
needed, while leaving a seam between the table and the frame builders on the path
where it is.

The two exceptions are the hand-built frames of CMD12 (`sendStopTransmission()`)
and CMD13 (`sendCmd13Transaction()`). Each is sent with argument 0, and each runs
after data transfers — CMD13 after every write and every multi-block read, CMD12 at the
end of every multi-block read — so computing the byte there cost about 2,500
sysclks every time. A single-sector read sends no CMD13 (see *No status check after a
single-sector read*, below). Each sends a named constant, `CMD12_CRC` (`$61`) and `CMD13_CRC`
(`$0D`), as the last transfer of its own frame. `tools/test_cmd_crc.py` holds each
constant to the decoder's byte and to the byte `calcCommandCRC()` computes for the
same frame, and pins each to its own command's frame, so the seam is checked rather
than trusted.

That seam is not hypothetical. A driver that sent `CRC_CMD8 = $87` — the correct byte
for CMD8 with argument `$1AA` and for no other frame — as the CRC byte of every command
except CMD0 would work, because the wrong byte is not observable by a card that is not
checking.

**Sending the wrong byte is legal, and no card can observe it.** In SPI mode
the command CRC is a don't-care unless the host enables checking with CMD59; the two
frames the spec makes mandatory (CMD0 and CMD8) must always be correct. Because every
frame now carries a correct CRC-7, the field carries information: a bus capture decoded
with `tools/cap_decode.py` verifies CRC-7 independently, so `crc7_ok=False` on a command
frame is evidence rather than the expected reading. And the byte can be checked by the
card — see below.

The routine costs 8 ALU instructions per bit at 2 clocks each plus a 4-clock
taken branch — 20 clocks a bit, 800 clocks for the frame, 2.5 µs at 320 MHz —
against roughly 179 µs of payload for a 512-byte transfer at 22.857 MHz SCK.

`tools/test_cmd_crc.py` extracts the shipped PASM2 block and runs it against an
independently written CRC-7 in Python over every command the driver can issue;
`debugCalcCommandCRC()` (under `SD_INCLUDE_DEBUG`) is what pins the same vectors
on real silicon in `SD_RT_crc_validation_tests`.

### Asking the card to check it — CMD59

Computing a correct CRC-7 protects nothing by itself. Physical Layer 7.2.2 makes
CMD59 (`CRC_ON_OFF`) the only CRC switch in SPI mode, states that the interface
powers up with checking **off**, and says a CRC error is reported in R1
"regardless of command index". `setCommandCRCChecking(enabled)` sends it.

**It covers write data, not only commands — measured, not read.** The spec text
names only the command CRC bits. A block was written to the RED Lexar
(`$3354_9024`) with its CRC-16 deliberately inverted (`SD_RT_crc_validation_tests`;
the measurement was made with that suite, and its record is in the project's source repository):

| card CRC checking | data-response token | what the card did |
|---|---|---|
| off | `$05` (accepted) | **stored** the corrupt block |
| on | `$0B` (CRC error) | **discarded** it; the sector kept its old content |

So with checking off, a bit flipped on MOSI during a write is stored, and every later
read returns it under a CRC that matches — invisible to the read path's own check.

**The default: on for a card that proves it enforces, off for every other card.**
The rationale is the table above: a card with checking on discards a corrupt block, and one with
it off stores it. The
last step of every init sends `CMD59(1)` when the probe below earned
`CC_CRC_SUPPORTED` and the card carries neither `CW_NO_CMD_CRC` (it broke under
CMD59, or did not come back from the probe's CMD59(0)) nor `CW_NO_DATA_CRC` (it fabricates the CRC it sends on reads, so whether it
computes the one it receives is unknown). Every card, in every build, is sent the real
CRC-16 of each block it is written. The cost is one CMD59 frame per
mount. It is sent last rather than before ACMD41, as 7.2.2 suggests, because the rule
needs two findings that exist only after initialization — the probe's wrong-CRC limb
and the sector-0 read that sets `CW_NO_DATA_CRC`. `setCommandCRCChecking(FALSE)` turns
it off until the next mount.

**A refused block is sent again.** `writeSector()` re-sends a block the card answers
with `$0B`, after the card's busy period, up to `MAX_WRITE_CRC_RETRIES` (3) attempts in
all — the mirror of the read path's retry. Between the refusal's busy wait and the re-send
only the transaction's end is sent (CS high, one byte clocked): the specification names no step there (7.3.3.1 names `CMD13` only for a
write error). A re-send is an attempt like the first: when its own answer is a failure — no
data response, a token whose status the spec does not define, a write error — the write
returns that attempt's error, and no other recovery is tried. A `CMD24` the card refuses on its own CRC-7
(R1 bit 3 — the sector address arrived damaged, and the card wrote nothing) is re-sent
the same way, after a deselect and recovery clocks, exactly as the read path re-sends a
refused `CMD17`. Those two CRC events are the only retries: a write error (`$0D`) is the
card reporting a fault of its own. A write refused on every attempt returns
`E_WRITE_REJECTED`. `getWriteCRCRetryCount()` (`SD_INCLUDE_HEALTH`) counts the
re-sends of both kinds.

**A multi-block write sends a refused block again.** A block that a `CMD25` transfer sends and the
card answers with `$0B` is a wire error, as it is for a single block. The driver (1) stops the
transfer with `CMD12` (Physical Layer 7.3.3.1), taken as the R1b command it is: its R1 is the
first byte with bit 7 clear after the frame, and the busy after it is waited out; (2) writes the
refused block again through `writeSector()`, with its three attempts and its busy waits, as above;
and (3) starts `CMD25` again at the next block, so the rest of the range goes in a new
multi-block transfer. The call returns `SUCCESS` when the block lands, `lastRawSectorCount()`
counts the block once however many sends it took, and `getWriteCRCRetryCount()` counts each
re-send of that single-block write, and counts the re-send of the refused block itself only
when it lands. When the block cannot be written again, or the stop or the status check after
it fails, the call returns `E_CRC_ERROR` (the refusal stays recorded as failure path 4) and
`lastRawSectorCount()` stops before that block. Only a resumed `CMD25` that fails returns its
own code: `E_TIMEOUT` when its R1 never arrives, `E_WRITE_REJECTED` when the card refuses it;
the count then includes the block that landed. A block answered `$0D` (a write error, the card's own fault) is never sent
again: the transfer ends and the call returns `E_WRITE_REJECTED`. The stop after a block
answered `$0B` or `$0D` is `CMD12`, and after any other end of the transfer is the `$FD` Stop
Tran token, because a card that leaves a write's data phase by itself after refusing a block
reads the `$FD` as the start of a command and its write stays open.

What the command half is worth: a command frame carries the opcode and a 32-bit
argument, and on a read or a write that argument is the LBA. With checking off, a
bit flipped in it on the wire is a valid command addressing the wrong sector, and
nothing anywhere notices. This is the mechanism the spec provides to separate "the
host computed a bad address" from "the address was corrupted in transit" — the two
hypotheses left standing by the coherent FAT sector once found written to LBA 0 on a
live card.

**A card that tolerates CMD59 is not a card that checks.** `probeCommandCrc()` runs
in every init, beside the CMD13 and CMD23 probes, and it does not stop at "the card
accepted the enable and kept working". It sends a known-good control frame with
checking off, turns checking on, repeats the control frame, and then sends the same
frame with **one CRC bit deliberately flipped** — the end bit left set, so the only
thing wrong with it is the thing the card was just told to check. A card that
rejects it with R1 bit 3 earns `CC_CRC_SUPPORTED`. A card that answers it cleanly
is recorded as `CRCP_NO_ENFORCE`, which is a different finding and is never folded
into the first: without that step, a card that ignores CMD59 is indistinguishable
from one that enforces, and a fallback would end up built for the wrong card.
`getCommandCRCProbe()` (`SD_INCLUDE_HEALTH`) reports which of the outcomes was
reached.

**The fallback.** A card that accepts CMD59 and then fails the known-good frame, or that
does not take the probe's closing `CMD59(0)` or fails the frame after it, is
flagged `CW_NO_CMD_CRC`: checking is not turned on at mount, and
`setCommandCRCChecking(TRUE)` is refused on it with `E_NOT_SUPPORTED` rather than
repeating what broke it — the same shape as `CW_NO_DATA_CRC`, which disables
read-CRC validation on cards that do not compute one.

**The probe also establishes a known state.** 7.2.2 says checking follows the CMD59
setting "after the card is put into SPI mode ... including CMD0", and says nothing
about a soft CMD0 clearing it, so a card left enabled by a bootloader or by a
previous run — including this driver's own, if it ended in a P2 reset rather than
`stop()` — arrives in a state a host would otherwise inherit blind. The probe's closing
`CMD59(0)` is that normalization on every arm that reaches it (each but `NO_BASELINE` and
a `CMD59(1)` refused without its CRC bit, or not answered, which send no `CMD59(0)`: the
card is as it arrived, or, after a lost R1, possibly checking); the init's last step then turns checking back on
for an eligible card. A second, earlier normalization before ACMD41 — the mirror of
the spec's own advice — was considered and deliberately not added: every frame the
driver sends now carries its own correct CRC, so an inherited enabled state is benign
rather than fatal, and a card that mishandles CMD59 would be broken in a window where
the failure is indistinguishable from a dead card.

**Handing the card back.** The card keeps its CMD59 setting until it loses power, so
the driver returns it the way it found it: `stop()`, after its final unmount and before
the worker cog stops, sends `CMD59(0)` when checking is on or the card's mode is not known,
after the hand-back's busy wait and never before it (a command frame sent into a line the card
holds low is not a command). A `CMD59(0)` that fails is the hand-back's status and fails
`stop()` when the final unmount succeeded; `commandCRCChecking()` then reads `FALSE` only if
the card took it with an R1 of exactly `$00`, and stays `TRUE` if it did not. `unmount()` does not do this — the card is still the
driver's, and the next `mount()` re-probes it. A P2 reset or power loss **without**
`stop()` leaves the card in CRC ON until power-off. On the cards measured, `CMD0` alone
returned the card to CRC OFF, but the spec does not promise it (it says only that checking
follows `CMD59` after SPI entry, `CMD0` included), so firmware that runs next and sends
placeholder command CRCs may have its commands refused on another card; this driver's own
next mount is unaffected.

**Handing the card back idle.** The CRC restore is part of a hand-back
(`do_release_card()`, run by the `CMD_STOP` command in the same worker command sequence, after
the final unmount and before the worker cog stops). One user reported, with a different driver, that
some cards would not boot the P2 after a reset until the card had been put idle (CMD0,
deselect, 16 clocks) at dismount; this driver used to leave the card as its last command left
it, with no clock after the last chip-select rise, and now does the same. The cause of that
report is not established here; the specification asks the host to keep clocking after the
last transaction (§4.4). Before the hand-back the worker recovers a card the final unmount left
unconfirmed, so the hand-back meets a card that is `CST_READY` or `CST_NEEDS_POWER_CYCLE`. The
hand-back runs with its own frames let through the entry gate and with no recovery allowed; it
calls no sector read or write. The worker, which still owns the pins:

1. in `CST_NEEDS_POWER_CYCLE`, takes **one line sample**: one `$FF` clocked with CS low, then CS
   high and one byte. A card that answers `$FF` has released its line; anything else means it
   still holds it, and only removing power clears it, so **nothing more is sent** and the
   hand-back's status is `E_CARD_NEEDS_POWER_CYCLE`. (`$FF` carries no command start bit and no
   data, so a card in any state ignores it; this is no traffic to the card);
2. ends what the card may still be doing, when its state is not `CST_READY` (the end-the-card
   step, *The card state and recovery*, below: it waits the busy and lets a status check
   confirm, and sends no `$FD` and no CMD12);
3. selects the card and waits for any busy to end, with the wait every write ends with
   (§7.2.4: a deselected card cannot show busy), to at most the busy ceiling in its own wait
   class, then raises CS and clocks one byte before any frame. The busy getters are saved and
   restored around it;
4. sends `CMD59(0)` when checking is on or its mode is unknown, after the busy and never
   before it (a frame sent into a held line is not a command), and not at all when the busy
   reached its ceiling;
5. sends `CMD0` through `cmd()`, the primitive init uses, which raises CS after the frame. It
   is **not sent when a busy wait reached its ceiling**: §7.2.4 says CMD0 "will terminate any
   pending or active programming operation" and "may destroy the data formats on the card",
   and leaves it to the host to prevent that, so a card still programming past the ceiling is
   sent nothing more, is left to its power cycle, and that is reported (below). On a card that
   is not stuck busy, §7.2.7: the card enters the idle state on CMD0; in
   SPI mode it does not leave SPI mode (§7.2.1). An `R1` of exactly `$01` clears
   `hs_mode_active`, since an idle card is in default speed. `cmd_crc_on` stays as the
   `CMD59(0)` before it left it: §7.2.2 says checking follows CMD59, whether CMD0 clears it is
   not stated, and it is not measured;
6. clocks two bytes of `$FF` through the smart pins with CS high, MOSI high (16 clocks);
7. clears the smart-pin modes of SCK, MOSI and MISO.

Then the worker floats all four pins and stops (its `CMD_STOP` arm returns, and the cog ends). A
stopped cog's OUT and DIR no longer reach a pin (P2 Knowledge Base, `COGSTOP`), so **after
`stop()` all four pins, chip select included, are high-Z.** The card stays deselected through the pull-up on its CD/DAT3 pin, which is
connected at power-up (§3.7.1, pin table note 3) and is disconnected only by ACMD42, which
this driver never sends (§7.3.1.3 command table), or through a pull-up on the board. A P2
reset re-initialises every pin anyway, so what a boot ROM meets is the card's state, not the
pin state between `stop()` and the reset; that is why the card is idled. Whether the pins
were driven after `COGSTOP` before this step is not something the Knowledge Base text
establishes for the modes used here.

**On the P2 Edge, the next P2 reset is where the hand-back matters.** The microSD socket
shares P58 to P61 with the boot flash, with clock and chip select swapped: P60 is the flash's
clock and the card's chip select, P61 the flash's chip select and the card's clock. The boot
sequence therefore toggles the card's chip select at the flash clock rate, with traffic on its
data lines, before any user instruction runs. A card left in a data state (streaming a read,
inside a write block, or programming) meets that traffic as data, and is what init's CMD12 then
has to stop. The end-the-card step, the busy wait and CMD0 are what put the card in the idle
state before that happens. A P2 reset or a power loss without `stop()` skips all of it: the
card is left in whatever state the last command put it in, and the next init's CMD12 and CMD0
are what meet it.

A line sample that does not read `$FF` skips steps 2 to 6 (step 7 still runs); otherwise steps
3 to 7 run whatever step 2 came to, except that a busy that reached its ceiling skips steps 4
and 5. A card that does not answer (pulled, or still held busy) costs the busy ceiling
plus the 1 s `R1` timeout. **The outcome is returned.** The first failing step's code, or
`SUCCESS`, is the hand-back's status: `lastHandBackStatus()` reads it after the worker is gone
(`HAND_BACK_NOT_RUN` before a session's first stop), and `stop()` returns the final unmount's
failure if there was one and otherwise this status, so a card that was not left idle is
`E_CARD_NEEDS_POWER_CYCLE` from `stop()`. A busy that reaches its ceiling raises the
card state to `CST_NEEDS_POWER_CYCLE` with the reason `CSRN_HANDBACK_RESET`: the card is still
programming, is sent no `CMD0`, and is left to its power cycle. The hand-back never lowers the card state: a card handed back idle
from `CST_NEEDS_POWER_CYCLE` still reads that state through `cardState()`, and the next
`mount()`'s full initialisation is what lowers it. `start()` keeps the state across the stop. All of it runs on the
worker as one queued command, `CMD_STOP`, so it starts only once the commands other cogs queued
before it have finished, and never inside one. It does not wait for an async result another cog
has not collected: that result was answered before `CMD_STOP`'s turn and stays collectable. The
`CMD59(0)` and the hand-back are bounded by their own card timeouts; the final unmount keeps the
wait of every unmount. Both are sent only to a card that has
answered this worker (`card_answered`); a worker that never heard from the card sends nothing.
`unmount()` does not do this for the same reason it does not send `CMD59(0)`: the card stays
the driver's and the next `mount()` re-initializes it. A P2 reset without `stop()` skips the
hand-back. The lifecycle suite sees only that a CMD0 reached the card: the first reply the
next init draws (CMD12's R1) carries the idle bit (§7.3.2.1). The clocks and the pin clear
leave no trace in any reply; the bus recorder is the instrument for them.

## The Card State and Recovery

The driver keeps one record of whether it knows the card to be idle, and owns the recovery
behind the interface: a failure that leaves the card not idle is ended, the card is
re-initialised and proven, and the call is run once more, all inside the call. A caller
sees a card that needs a power cycle only when that cannot be done.

### The card state

`cardState()` returns `state, reason` (the `CST_*` and `CSRN_*` constants). There are three
states, and they form a lattice, `CST_READY` < `CST_UNCONFIRMED` < `CST_NEEDS_POWER_CYCLE`:

| state | meaning | what the bus may carry |
|---|---|---|
| `CST_READY` | the last transaction ended and its end was confirmed | anything |
| `CST_UNCONFIRMED` | an end-the-card step could not confirm that the card is idle | only the end-the-card step and a recovery |
| `CST_NEEDS_POWER_CYCLE` | a recovery failed, a busy line outlasted its ceiling, the retry after a recovery failed again, or the command's recovery budget ran out | one line sample per call, or the full initialisation of a mount; nothing else |

The state is only ever **raised** by the code that finds a fault, and the first reason that
reached a level is kept. Only two things lower it, and only to `CST_READY`: a recovery whose
proof passed, and an `initCard()` that fully succeeded (every step passed and none asked for a
raise). A CMD0 that reads idle clears nothing by itself. `CST_UNCONFIRMED` never outlives the
command that set it: at the end of every command the state is `CST_READY` or
`CST_NEEDS_POWER_CYCLE`. Every path that raises the state ends with CS high and one byte
clocked, because a byte clocked with CS high is no traffic to the card.

`start()` keeps the state across sessions (a `CST_UNCONFIRMED` left by a worker stopped in the
middle of a command is raised to `CST_NEEDS_POWER_CYCLE`), so the new session's first card
action meets it. `stop()`'s hand-back never lowers it.

The reasons (`CSRN_*`): a stop that was not confirmed, a data phase left in an unknown place
(an expired burst, no data response, a CMD13 or preselect or busy wait that showed a stream), a
busy wait that reached its ceiling, a step of a re-initialisation that failed, a proof that
failed, a retry that failed, an R1 of `$01` mid-session (the card was reset under the driver),
a hand-back that met a busy at its ceiling, and a spent recovery budget.

### The wait classes and the ceiling

Every busy wait belongs to a class, each with a **mark** (the specification's longest time for
it) and a **ceiling** (the time at which the driver stops waiting). Passing the mark does not
end a wait; it is counted. Reaching the ceiling with the line still held ends the wait, sends
nothing more, raises `CST_NEEDS_POWER_CYCLE` and returns `E_CARD_NEEDS_POWER_CYCLE`.

| class | the wait | mark | ceiling |
|---|---|---|---|
| `WC_READ_TOKEN` | a read's start token | 100 ms | the card's read timeout, never under 400 ms |
| `WC_WRITE_BUSY` | a write's busy (single block, block gap, the last busy after the stop token) | 250 ms, 500 ms on SDXC | the busy ceiling |
| `WC_STOP_BUSY` | the R1b busy after CMD12 | 250 ms, 500 ms on SDXC | the busy ceiling |
| `WC_PRESELECT` | a line held before a command frame | 500 ms | the busy ceiling |
| `WC_INIT_READY` | the ACMD41 loop | 1000 ms | 4000 ms |
| `WC_HANDBACK` | the busy `stop()` waits out before CMD0 | 500 ms | the busy ceiling |

The busy ceiling is 2000 ms by default (`getBusyCeiling()`), four times the 500 ms an SDXC
card may stay busy, so a compliant card is never declared dead. `setBusyCeiling()` (with
`getBusyCeiling()`, an `SD_INCLUDE_ADVANCED` method) takes 2000
to 60000 ms and `start()` returns it to the default. The wait records below are written, and
read, in an `SD_INCLUDE_HEALTH` build. A busy that is a mark overrun but ends
before the ceiling is a slow card, not a failed one: `getOverSpecCount(waitClass)` returns how
many waits ran past the mark and how many reached the ceiling, `getLongestWaitMs()` and
`getLastWaitMs()` the longest and latest wait of a class in milliseconds, and
`clearWaitRecords()` zeroes them and the recovery counts so that a long run can read a window.
Init's busy check (after a first CMD0 reply of `$00`) uses the busy ceiling too but raises
nothing. Waits are counted in whole milliseconds from the clock's lower long, never `GETMS()`,
so a ceiling of 60 s is exact.

A line that is held low is told from a card that is sending: a wait or a preselect byte that
is neither a busy level nor `$FF` is a stream (the card is sending data, not holding busy),
which raises `CST_UNCONFIRMED` and sends no frame; a frame is never sent into a held line.

### The end-the-card step and the one judging rule

`endCard(phase)` is the one bounded step that ends what the card may still be doing. It is
used at every failure site that may leave the card not idle, at the hand-back and as the first
step of a recovery. The phase says what the card may be in: no data phase, a read that was
accepted and the card sends nothing, a read whose block the card may be sending (a stream), a
single-block write, a multi-block write that is open, one whose last block was refused, only a
write's programming, or unknown. An unknown phase is one where the place cannot be told and no
read can be in progress (a lost R1 of a write command, a write whose data response never came
after a whole block): the busy is waited as for a write's programming, nothing is sent, and the
status check confirms; a write ended there is owed one more attempt, because whether its block
landed is not known. A read whose block the card may be sending is stopped with one CMD12 sent
straight into the stream, with no chip-select pulse before it, so the stop skips the stuff
byte's slot (in the idle form a streaming card's data byte with bit 7 clear would be taken as
the stop's R1). A stop that drew no R1 is not repeated: the status check judges it.

A block that a write may have partly clocked is finished with a **deliberately wrong CRC**
(`(!crc & $3F3F) | $8080`, never a token and never the true CRC), so a card waiting for its CRC
refuses the block rather than programming whatever the next command's bytes would make of it.
A multi-block write is ended with the `$FD` stop token and its busy (Physical Layer 7.2.4), and
no CMD12 follows it; a block the card refused (`$0B` or `$0D`) is stopped with CMD12 after its
busy, because the token does not stop that write (*Stopping a multi-block write*, above). The
status check confirms every end.

**One rule judges every phase.** The end is confirmed when both hold:
- the stop's R1, where the phase sends one, is exactly `$00`, or exactly `$04` (illegal
  command: the card had nothing to stop); any other value, a window that expires, or a short
  capture is not confirmed;
- a CMD13 sent after it answers in frame with R1 exactly `$00` (or, after a multi-block write
  that ended exactly on the card's last sector with every block accepted, R1 `$40` with status
  `$80`). A card whose CMD13 is unreliable skips this check, which is counted.

The CMD13's STATUS byte is request-level and is never a reason to call the end unconfirmed: a
`$0D` stays `E_WRITE_REJECTED` with the card confirmed idle. An end that cannot be confirmed
raises `CST_UNCONFIRMED` and returns `E_TIMEOUT`; a busy that reaches its ceiling inside it
raises `CST_NEEDS_POWER_CYCLE` and nothing more is sent but the closing byte. A step inside
the end never runs a nested end.

### Recover and retry

The four sector primitives each have a wrapper that the rest of the driver calls. A wrapper
refuses at once, with no wire traffic, in `CST_NEEDS_POWER_CYCLE`. Otherwise it runs the
transfer once; when the card was left `CST_UNCONFIRMED` it recovers the card and runs the
transfer **once more**; and a write that was ended with a block possibly finished with filler is
run once more even with the card confirmed, because the sector's content is unknown until it
is. A second attempt that leaves the card unconfirmed again is `CST_NEEDS_POWER_CYCLE`
(`CSRN_RETRY_FAILED`). An operation the card left confirmed idle whose failure concerns the
request (out of range, a CRC error after the existing CRC retries, a CMD13 status with error
bits) is not retried and keeps its code. `getRecoveryCounts()` returns the recoveries proven,
the recoveries that failed and the operations repeated; `getRecoveryDetail()` the finer counts
and `getLastRecovery()` the reason that called for the last recovery, the step it ended at and
its status, readable after the state is `CST_READY` again.

**A recovery** re-uses init's start-up sequence and does not run the whole `initCard()` (which
would reset the handles, the caches and the probes): it ends the card, drops to the
identification clock, runs CMD0, CMD8, ACMD41, CMD58 (and CMD16 on a standard-capacity card),
restores the host clock, sends CMD59 in the mode held before, restores high speed when it was
active (a failure there continues at default speed and is counted, not failed; the card is
switched back first, since a switch can take even when its answer fails), and then
**proves** the card: a CMD13 that reads `$00` exactly and a read of sector 0 into a buffer of
its own that matches the CRC held for it. Only that proof lowers the state. The mount, the
handles and the caches survive it.

A command that no wrapper reaches (a register read, the CMD6 queries, the CRC setter, the
diagnostics) meets a **catch-all** at the end of the command that recovers a card left
`CST_UNCONFIRMED` and runs the command once more; an unmount, a stop, the idle flush and a mount
are recovered and not run again.

**The entry gate.** A command that may talk to the card, taken by the worker while the state is
`CST_NEEDS_POWER_CYCLE`, takes **one line sample** (one `$FF` clocked with CS low). A card that
answers `$FF` has released its line: a recovery is tried, and the command goes on when it is
proven. Any other byte refuses the command with `E_CARD_NEEDS_POWER_CYCLE` and no frame sent.
`mount()` and `initCardOnly()` take no sample: a card that has just been power-cycled is still
in SD mode until CMD0 and a sample cannot tell it from a busy one, so they run the full
`initCard()`, whose first CMD0 and busy check are the check, and whose full success lowers the
state. An `unmount()` in the state runs in a no-traffic form: it discards every handle's
unwritten data, drops the caches and clears the volume, sends nothing, and returns
`E_CARD_NEEDS_POWER_CYCLE`, because data was lost and the call says so.

### The recovery budget

A failure episode is bounded as a whole, so a wait near its ceiling early in the episode
shortens the ones after it. The budget is `2 * busy ceiling + 12 s` (16 s at the default
ceiling, up to 132 s at 60 s), counted per top-level call (or per idle-flush pass) in whole
milliseconds. Every end-the-card step and recovery of the call, the gate's included, draws on
it, and each wait inside them is clipped to what is left. A primary command's own transfer is
never shortened. When the budget runs out the state goes to `CST_NEEDS_POWER_CYCLE`
(`CSRN_EPISODE_DEADLINE`). A call runs at most one recovery of its own (a second need goes
straight to `CST_NEEDS_POWER_CYCLE`) plus the gate's.

### The pins after stop()

See *Handing the card back idle*, above: after `stop()` all four pins are high-Z, and the
card sees chip select at its own CD/DAT3 pull-up.

## Where the Driver Departs from the SD Specification

Every place the driver does something other than what the Physical Layer Simplified
Specification (v9.10) says, and the reason. Each is a decision, not an oversight; the
detail lives in the section named.

| Topic | The specification | The driver | Why |
|---|---|---|---|
| **CMD6 switch-status CRC error** (§4.3.10, carried into SPI by §7.2.13) | The host **should** issue a power cycle | Retries the read twice, then returns `E_CRC_ERROR` | It never trusts the status: it re-reads a real sector at the new speed and compares. See *CMD6 switch-status CRC* |
| **Learning how many blocks landed after a write error** (§7.2.4) | The host **shall** use ACMD22 | Uses its own count of acknowledged blocks | The count is exact for blocks the driver saw accepted and finished. See *Stopping a multi-block write* |
| **Enabling CRC checking** (§7.2.2) | The host **should** enable it before ACMD41 | Enables it last in init, and only on a card that proved it enforces | The decision needs evidence that exists only after init. See *Asking the card to check it — CMD59* |
| **Checking the CRC-16 on read data** | No requirement. The card cannot report a bad read CRC -- the data error token (§7.3.3.3) has no CRC bit | Validates every read, with retries | A host-chosen safety net beyond the specification |
| **CRC-7 inside the CID/CSD registers** | The host recomputes it only when *writing* a CSD (CMD27) | Not validated on read; the CRC-16 that travels with the register block is | The specification imposes no read-side duty. The CID struct documents the field as unchecked |

Three things in this area are easy to get wrong from the SD-mode chapters alone, and
the driver is written to the SPI-mode rules:

- **A command that fails its CRC check in SPI mode is rejected but still answered.** The
  card reports it as R1 bit 3 ("communication CRC error", §7.2.8 and §7.3.2.1). SD mode
  (§4.6.1) says the card stays silent. A rejected command was not executed.
- **CMD0 is not a permanent CRC-exempt command.** Only the mode-switching CMD0 needs the
  fixed `$95`; once the card is in SPI mode, CMD59 governs every command including CMD0.
  CMD8's CRC is always checked.
- **The specification is silent** on whether a later CMD0 clears the CMD59 setting, on
  using chip-select deassert plus clocks as an abort, and on retry counts or clock counts.
  The end-the-card step's CS-high clocks work inside that silence, and `stop()` returns the
  card to its power-up CRC mode before its `CMD0` rather than assume the reset would.

## Cluster Allocation

### Next-Fit Strategy

The driver uses a next-fit allocator rather than first-fit. After each allocation, `fsi_nxt_free` records the next cluster number to try, so sequential file writes don't re-scan from the beginning of the FAT. This reduces FAT sector reads from O(N) to O(1) for typical sequential writes.

### Allocation Flow

1. Choose starting scan position:
   - If extending an existing chain: start after the previous cluster
   - If starting a new chain: use the `fsi_nxt_free` hint from FSInfo
   - Fallback: cluster 2 (first data cluster)
2. Scan forward through the FAT looking for a zero (free) entry
3. If the scan reaches the volume's last cluster without finding a free one, wrap to cluster 2 and continue. The FAT is padded out to whole sectors, and formatters often give it more room than the volume has clusters; those spare cells read as free but are not clusters, so the scan never takes one
4. If the scan returns to the starting position after wrapping, the disk is full (`E_DISK_FULL`)
5. When a free cluster is found: mark it as EOC (`$0FFFFFFF`), link the previous cluster if extending, write both FAT copies, update `fsi_nxt_free` and `fsi_free_count`

### FSInfo Tracking

The driver maintains `fsi_free_count` and `fsi_nxt_free` incrementally during operation (rather than scanning the entire FAT). Both are persisted to the FSInfo sector at unmount, by `sync()`, and by the idle flush. The idle flush runs after every command once the worker has been idle for the flush period, whether or not a handle was dirty; it syncs the dirty handles first and then offers the FSInfo update (see *Auto-Flush on Idle*). **The sector is written only when the count or the hint differs from what the card holds**, that is, from what the mount read or the driver last wrote there: a session that allocates nothing and frees nothing writes no FSInfo sector. Nothing else writes it: `syncHandle()`, `syncAllHandles()` and `closeFileHandle()` write the file's data and directory entry and no FSInfo sector.

The count is a hint and the mount trusts it only when it can. A count above the volume's cluster count, a count from a volume whose FAT[1] says it was not closed cleanly or recorded a disk error, and the count of an FSInfo sector that failed the mount (a wrong signature, unreadable) are all treated as unknown (`$FFFF_FFFF`), and while the count is unknown the driver writes no FSInfo sector, except the `$FFFF_FFFF` a session writes when its own FAT changes took a known count out of range (the card's in-range count is then wrong). A raw write whose range includes the FSInfo sector makes the next update write it from the driver's count and hint. `freeSpace()` returns the driver's count when it holds one, reading no FAT sector, so it is a hint: it follows this driver's allocations and releases exactly and cannot know that another system changed the volume; a FAT1 write that fails makes the count unknown (the write may have landed), written to the card as `$FFFF_FFFF` like an out-of-range count. `freeSpaceExact()` always counts the FAT, and `freeSpace()` falls back to the same scan while the count is unknown. A complete scan counts the FAT; when the FSInfo sector passed the mount, the exact count it found replaces the driver's count, known or not, and the next FSInfo update writes it only if the number changed. On a `CW_NO_DATA_CRC` card, whose FAT reads are not validated, a scan only fills in an unknown count and never replaces a known one. A hint that names no cluster of the volume is written as `$FFFF_FFFF` (unknown).

## Write Path — Follow or Allocate

All file data is written by `do_write_h` (the sole file-data write path; both `writeHandle()` and the async `startWriteHandle()` dispatch to it). It writes a sector at a time out of the per-handle buffer, advancing position as it goes. Three rules govern what happens at the edges — and each rule exists because getting it wrong corrupts data:

### Crossing a cluster boundary: follow the chain, allocate only at end-of-chain

When a write fills the last sector of a cluster and more data remains, the handle must move to the next cluster. There are two distinct cases, and the driver must tell them apart:

- **Overwrite (the cluster already links forward).** When a file is reopened and written over existing content, the current cluster's FAT entry already points to the next cluster in the file's chain. The driver must **follow** that link.
- **Growth (the cluster is end-of-chain).** When the write extends past the file's current allocation, the current cluster's FAT entry is an EOC marker (`>= $0FFF_FFF8`). Only then does the driver **allocate** a fresh cluster and link it on.

`writeAdvanceCluster()` decides between the two by reading the current cluster's FAT entry (mirroring the read path's chain-follow logic exactly): if the entry is `+>= FAT32_EOC_MIN` it grows via `allocateCluster()`, otherwise it follows the existing link. Unconditionally allocating here — the historical Bug A — overwrites a live FAT link during an in-place overwrite, orphaning the remainder of the chain and silently truncating the file on the next read. On a healthy card this loss is *data-level* and does not necessarily trip a structural FAT/VBR audit.

> **DEFRAG note.** With `SD_INCLUDE_DEFRAG`, a pre-allocated contiguous file (`h_prealloc_end > 0`) takes a fast path that advances to `h_cluster + 1` without reading the FAT. This is safe by construction: `allocateContiguousChain()` has already written the sequential FAT links for the whole reserved run, so `h_cluster + 1` *is* the chain's next cluster — the fast path follows the same link `writeAdvanceCluster` would, just without the read. It never allocates across a boundary, so Bug A cannot occur on it.

### Mid-sector writes: load the existing sector, do not zero-fill

Before modifying a sector's buffer, the driver decides whether to read the existing on-disk sector or start from a zero-filled buffer. The test is **whether the sector's first byte lies within the file**, not whether the write position does:

```spin2
if (h_position & !SECTOR_OFFSET_MASK) < h_size    ' sector-aligned base position
```

Appending at a position that is mid-sector (for example, a 100-byte file reopened and extended) leaves `h_position == h_size`, both inside the same sector. Testing `h_position < h_size` directly (the historical Bug B) reports "past end of file" and zero-fills the buffer, wiping the file's existing leading bytes. Sector-aligning the position first makes the test ask the correct question, so the existing bytes are loaded and preserved.

### Which cluster links the driver follows

Every walk of a cluster chain -- reading, seeking, writing, scanning a directory, freeing a chain, the contiguous and compaction operations -- judges each link by the same rule. A link is followed only when it names a cluster of the volume: clusters 2 through the volume's last. An end-of-chain mark ends the walk. Anything else is refused with `E_BAD_CHAIN`: a link of 0 (a free cell), 1 (reserved), the bad-cluster mark `$0FFF_FFF7`, or a number past the volume's last cluster. Following such a link would serve a FAT, reserved or foreign sector as file data, or free another file's clusters.

The same rule covers the first cluster a directory entry names. A file whose entry names an invalid first cluster is refused at `openFileRead()` and `openFileWrite()` with `E_BAD_CHAIN`, and a directory whose entry does is refused by every call that looks it up, including `changeDirectory()`, `openDirectory()`, `deleteFile()` and `rename()`, because the search would otherwise go on into a sector computed from the bad number. A corrupt *file* entry can still be deleted or renamed. Deleting it removes the entry; when its first cluster is past the volume's last, `deleteFile()` also reports `E_BAD_CHAIN` for the chain it could not free.

### Metadata-region guard

At the top of the write loop the driver refuses to write any sector below `data_sec`:

```spin2
if h_sector[handle] +< data_sec
  ' REFUSING metadata-region write -> report E_BAD_CHAIN
```

File data always lives at or after `data_sec`, the first sector of cluster 2. (That is not `root_sec` when the root directory is not cluster 2: a file's clusters may then lie below the root directory's.) A target below `data_sec` means the chain walk has gone wrong and landed in the FAT, VBR, or reserved region. This is a correct-by-construction backstop: it must **never** fire during a passing run, and if it does it stops before corrupting filesystem metadata. It reports `E_BAD_CHAIN` — as the return value if nothing had been accepted yet, otherwise as the bytes written so far with the reason in `handleError()`. Its firing is treated as a real defect, not a recoverable condition.

### Why a zero-byte return is reserved for "nothing to do"

Both `do_read_h` and `do_write_h` return a byte **count**, and every stopping point records its reason in the per-handle `h_error` slot. Once any byte has moved, a failure returns the partial count: the caller must be able to tell how much of the file is valid, and an error code would destroy that information. `handleError()` supplies the reason.

A failure that moves **no** bytes is the one case where that reasoning inverts. There is no partial count worth preserving, and zero is the value every read loop is written to stop on — `repeat while n > 0`, `repeat until n == 0`. Returning zero there makes a failing card indistinguishable from a finished file, and the driver's own dispatcher compounds it: `wk_status := wk_data < 0 ? wk_data : SUCCESS` means a zero return also drives `ERROR()` to report `SUCCESS`, and `getResult()` inherits the same value on the async path.

So every zero-byte failure exit returns its error code instead. `readHandle()` returning `0` therefore means a genuine end of file and nothing else, and both loop idioms stop for the right reason. `do_read_h` implements this as a single guard at its tail rather than at each stopping point, so a future early-exit cannot forget it.

## Auto-Flush on Idle

The worker cog monitors idle time between commands. When no command arrives for 200ms (`IDLE_FLUSH_MS`), the worker scans all handle slots for a dirty buffer or a directory entry that is out of date, and syncs each one it finds:

1. Worker tests the arrival queue (`fifo_tail <> head`) at the top of every idle pass, then sleeps until an append's wake or its earliest deadline
2. While a flush is owed, the flush deadline is one of the deadlines the sleep ends at (`idleDelta()`), so the worker wakes for it
3. If `(getct() - idle_timer) >= idle_flush_clocks` and no command pending:
   - If `clkfreq` changed since the SPI half-period was derived, derive it again from the same target rate first (`spiFollowClock()`), so the flush never clocks the card above the rate it was set to
   - Scan all handles for the `HF_DIRTY` or `HF_DIRSTALE` flag (a pending sector buffer, or a directory entry that still owes an update: every write that accepts a byte sets `HF_DIRSTALE`, and so do a failed entry update and an open whose empty entry names a cluster)
   - For each such handle (`do_sync_h`): write the sector buffer to disk if dirty, then, for a write handle whose entry is owed, update the directory entry with the current size, start cluster and modification time and set the archive bit; clear `HF_DIRTY` and `HF_DIRSTALE`. The same rule holds at `syncHandle()`, `sync()`, the close and the unmount: a write handle with nothing written since its entry last landed writes no directory sector, so its stamp does not move
   - A command arriving between handles, or during the last one, cuts the scan short
   - If the scan was not cut short, offer the cached free-cluster count and next-free hint to `updateFSInfo()`, which writes the FSInfo sector only when either differs from what the card holds (nothing is read or written otherwise)
4. Reset the idle timer after flush or after any command completes

This ensures data reaches the card even if the application forgets to call `syncHandle()` or `closeFileHandle()`. The 200ms threshold is short enough for data safety but long enough that it doesn't interfere with normal write bursts.

### Reporting a failed background flush

The flush is started by the worker itself, so unlike every other write path there is no calling cog to return a status to — and no cog error slot that would be the right place to put one, since the failure belongs to no cog's operation. The worker therefore records the **first** failure in `flush_error`, which `lastFlushError()` exposes:

- Each `do_sync_h()` that returns non-`SUCCESS` is recorded.
- `updateFSInfo()`'s outcome is read from its `fsinfo_error` companion, not from its boolean return — a `FALSE` there also means "there was nothing to update".
- A flush **cut short by an arriving command records nothing**. That abort is by design: the handles stay dirty and the next idle window retries.

The field is sticky on the first failure and is cleared only by `clearFlushError()`. Flushes run on a timer, so a later clean one would otherwise erase the report before the application ever polled for it. A failed flush leaves the handle `HF_DIRTY`, so the data is still in the driver's buffer and a later `syncHandle()` or `closeFileHandle()` can still land it.

## Clock

Nothing counts time. The clock that stamps new and changed directory entries is an **anchor**: a date (a day number since 1980-01-01, the seconds of that day, and a sub-second phase in clocks, `clk_frac`), the worker's **true 64-bit counter** at that instant (`clk_a_hi`, `clk_a_lo`), and the `clkfreq` then (`clk_hz`). The time at any instant is the anchor's date plus the clocks since the anchor, divided at that rate (`clockAt()`): the worker reads its counter and computes it, for a stamp it writes and for every `getDate()` it serves. `setDate()` sets the anchor; a `clkfreq` change re-anchors at the next reading. So a command of any length loses no time, no worker loop carries clock code, and the idle worker can sleep. The calendar walk runs only when the day changes. Past 2107-12-31 the clock reads 2107-12-31 23:59:58: FAT's 7-bit year field has no later year.

**The clock state, and `getDate()`.** The anchor and the worker's last reading of the counter (`tb_lo`, `tb_hi`, made true) are DAT longs written only by the worker, and the worker is the only cog that computes a time from them. `getDate()` is a queued request (`CMD_GET_DATE`): the worker reads its counter when it serves it, computes the time exactly as it computes a directory entry's stamp (`stampNow()`), and answers with the packed stamp. So every time the driver hands out is a reading of the worker's counter made true by the same rules, in any cog layout and whatever cog calls; a `getDate()` waits behind the calls queued before it and the command the worker is running, and returns the time of the moment it was served. A cog with its own async operation outstanding is refused, as every blocking call is (all six values 0, `ERROR()` `E_ASYNC_BUSY`). Outside a session no worker answers, and `getDate()` returns the mount default. Each stamp a command writes carries the instant it was written.

**Erratum E3, and how the design meets it.** In a cog whose group of four had no running cog at a wrap of the counter's lower long, `GETCT WC` reads the **upper** long short by one per missed wrap until the group's next wrap in which a cog of the group is executing. It is never ahead of the true value, and the lower long is never affected. A cog stalled in a timed `WAITATN` or `WAITX` counts as running (measured on silicon), so the idle worker's sleep does not make its group stale. The design meets the erratum with **readings**, not waiting:

- **The larger reading.** `start()` reads its own 64-bit counter just before its `COGSPIN` and passes it to the worker, which reads its own as its second act. `tbStart()` carries the starter's reading to the worker's instant by their lower longs and keeps the larger. Both are at most the true value, so the estimate is the true value less a whole number of wraps, which is zero whenever either reading was true. From reset only cog 0 runs and the main code runs there, so group 0-3 has a running cog at every rollover and the expected case needs no wait.
- **The settle rule.** The worker is **settled** at its first raw reading whose upper long differs from the one at its start: the upper long changes only at a rollover, and when it changes it is true. Before settle the worker keeps the carried value (its last reading plus the lower long's advance), in the start's frame; at the settling reading it measures the shift between the frames (`hi - carried`, whole wraps, for any lag) and moves a date set before settle by it.
- **The chain.** Before settle, consecutive worker readings must stay under a counter wrap apart. The dispatch reads once a quarter wrap (`TB_CHAIN_CLOCKS`) has passed since the last reading; the card commands (`cmdWithCRC()`), each block of a multi-block transfer and each millisecond of a test hold carry the chain check (`tbKeep()`), which costs one hub read after settle. The longest stretch between two sites is about 6.4 s, so readings are at most about 9.8 s apart at 320 MHz against a 13.42 s wrap.
- **The straddle.** An idle worker that is unsettled wakes one wait slice (about 1 ms) before the lower long's rollover, runs through it and reads, which settles the clock at the first rollover.
- **The per-reading check.** After settle the worker keeps `max(raw, carried)` at every reading. Neither is ahead of the truth, so the maximum is never ahead and is true whenever the interval since the previous reading is under a wrap (every idle wake) or the raw value is true. A raw upper long found behind the carried one is counted (`debugClockStaleSeen()`) and the carried value kept.

- **The card deadlines.** No card deadline reads the upper long. `GETMS()` divides the whole 64-bit counter, so on a worker in a stale group it runs whole wraps short and jumps forward at the group's closing rollover: a deadline armed before that rollover and tested after it would expire at once, and a healthy card would return `E_TIMEOUT`, once per worker start. Every worker-side card wait is therefore a difference of lower-long `GETCT()` readings, `(GETCT() - start) +>= span`, with `span` (`clkfreq / 1000 * ms`) computed once, or where it is tested. The difference is exact for any interval under one wrap (13.42 s at 320 MHz, shorter at a higher clock), in any cog layout; every such wait is at most 5 s (the R1 poll 1 s, the register waits 1 s each, the data-response and CMD12/CMD13 waits 100 ms, the start-token waits `card_read_timeout_ms`, at most 5 s, the ACMD41 loop 2 s), and `span` fits 32 bits for those lengths up to about 859 MHz. The busy waits are the one ceiling that can be longer than a wrap (the busy ceiling is settable up to `BUSY_CEILING_MAX_MS`, 60 s, with `setBusyCeiling()` in a build with `SD_INCLUDE_ADVANCED`), so it counts whole milliseconds from lower-long differences, adding the milliseconds that have passed since the last one at each poll (a poll is at most `RX_POLL_LIMIT` passes of 8 clocks: 100 ms at 320 MHz, longer at a lower clock, 400 ms at 80 MHz, and always far under one wrap): the count, and so the ceiling, is exact however long. The ceiling is reached when the count equals it, so a wait ends at its stated length, up to 1 ms sooner than the millisecond-clock test it replaces (which fired between the length and a millisecond after it). The same count is `last_busy_ms` (whole elapsed milliseconds; after a forced busy timeout it reads the ceiling; `last_busy_ticks` is -1 when it exceeds `GETCT_SAFE_SYSCLKS / (clkfreq / 1000)`, which only an instrumented build's raised ceiling reaches), and `cmd_r1_ms` is the R1 poll's lower-long difference in whole milliseconds. At a low system clock nothing overflows: a wrap is longer, and `span` is smaller. The `GETMS()` that remains on the worker is a test hook's length (`testLongScan()`), never a card deadline.

**A clock change.** The driver cannot see the `clkset()` itself. At the next reading after it (every dispatch, and the idle worker's timed duties) the worker re-anchors: the date at that reading is computed with the clocks since the anchor counted at the rate they ran at (`clk_hz`), becomes the anchor's date, and the sub-second remainder is converted to the new rate with `MULDIV64` so nothing is truncated. The clocks from the change to its detection are counted at the old rate, an error of `t × (f_new / f_old − 1)`: with a driver call right after the change `t` is microseconds; while a command runs it is the rest of that command; with **no** call it is the idle worker's sleep in progress, which was counted in clocks of the old rate, so `t` is up to `IDLE_WAKE_MS × f_old / f_new`. A decrease is the bad case: 320 to 100 MHz is detected within 3.2 s and leaves the clock up to 2.2 s slow; 320 to 20 MHz within 16 s, up to 15 s slow. An increase is always under `IDLE_WAKE_MS` fast (100 to 320 MHz up to 0.69 s, 20 to 320 MHz up to 0.94 s). So `clkfreq` is changed only between `unmount()` and `mount()`, with no driver call in between (`setDate()`'s documentation gives the order).

**The bus follows a clock change too.** The SPI half-period is a count of system clocks, so a half-period derived at one `clkfreq` runs the bus at another rate after a change (25 MHz set at 200 MHz is a half-period of 4, which is 40 MHz at 320 MHz). At every dispatch, after the re-anchor and before the command, and as the idle flush starts, the worker compares `clkfreq` with the clock the half-period was derived at (`spi_clk_hz`) and, when they differ, derives it again from the same target rate (`spiFollowClock()`, through `applySPISpeed()`), so no exchange that begins after the change runs above that rate. It keeps its own record rather than reading `clk_hz`, because the time base also re-anchors inside a command (a stamp), where the bus is not changed. A worker that has set no rate yet (`spi_clk_hz` 0, its pins not set up) is left alone. The streamer's NCO rate and its phase pads are derived from `spi_period` at each burst, so they follow with it.

**`setDate()` is exact whatever it waits.** It is a queued command (`CMD_SET_DATE`). The caller takes `GETCT()` at its call and, while it waits, publishes how many times its elapsed count has wrapped and the top bit of its last sample (`cog_age_w`). The worker turns that into the wait in clocks, `{lagWraps, lagCt}`, adds one wrap if the caller's last sample was in the upper half of a wrap and the worker's reading is in the lower half, and anchors the date at its own counter minus that lag: the call instant, on the worker's counter. The caller-side measurement is kept rather than a 64-bit reading on the caller: the caller's own upper long could be whole wraps behind if the caller is in its E3 window, and the wrap count reads only lower longs, which are exact on any cog.

**The clock is driver-session state.** A session is one worker's life. `tbStart()` at worker entry begins it with no date; `mount()` sets the default, 2009-01-27 07:00:00, only when the session has none, so `unmount()` and `mount()` keep a running clock. Outside a session no worker answers `getDate()`, so it reads the default, and the next worker's `tbStart()` begins its session with no date. A date does not survive `stop()` and `start()`: the next session starts at the default unless `setDate()` is called in it.

**Documented limits.** A debugger halt of a waiting `setDate()` caller for more than 2^31 clocks; a `clkfreq` change during the wait for `CMD_SET_DATE`, and the clock-change error above; the chain's residuals inside a session's first wrap (a write ceiling raised above about 8.5 s at 320 MHz by the instrumentation, a byte-by-byte receive on a pin that dies in the middle of a block, an interactive debugger halt). The clock is not battery-backed.

## Worker idle

The idle worker **sleeps**. With nothing queued it runs the timed duties that are due and then stalls in `waitAttention()` (`SETQ` + `WAITATN`) until an appender's `COGATN` (every append wakes the worker) or the earliest deadline:

| Duty | Served by |
|---|---|
| a request | the appender's `COGATN`; the queue test comes first in the pass |
| the idle flush, `IDLE_FLUSH_MS` after the last command | its own deadline in `idleDelta()`, only while a flush is owed |
| the clock's reading and a `clkfreq` change | `idleDuties()`, every `IDLE_WAKE_MS` (1 s) |
| the sweep of stopped cogs and the orphan check | `idleDuties()` |
| the rollover straddle (unsettled clock only) | its own deadline, one slice before the rollover |

**No lost wake-up.** An append that lands after the pass's queue test and before its wait sets the worker's attention flag; the flag is latched until the next `WAITATN`, `POLLATN`, `JATN` or `JNATN`, and the worker's only such instruction is that wait, so the wait returns at once and the next pass dispatches the request. The debug interrupt neither sets nor clears the flag.

**What an idle hour costs.** With nothing dirty and the clock settled the worker wakes 3 600 times, once a second, each wake running one counter reading, the clock-record publish, the sweep, the orphan check and the deadline arithmetic: a hundred bytecodes or so, roughly 15-30 µs at 320 MHz. The worker executes about 0.003 % of the hour and is stalled in `WAITATN` for the rest. These figures are estimates from the statement counts.

**The windows `IDLE_WAKE_MS` sets.** The reused-id window of the sweep (a program started on a stopped cog's id within about a second finds the stopped program's state), the time a reused id stays refused after an append death, and the time an unannounced `clkset()` is counted at the old rate.

## Defragmentation

*Requires `SD_INCLUDE_DEFRAG`.*

FAT32 allocates clusters on demand, so files written over time may end up with clusters scattered across the disk. The defragmentation API provides three operations: query fragmentation, compact existing files, and create pre-allocated contiguous files.

### Fragment Counting

`fileFragments(path)` walks a file's FAT chain and counts transitions where `next_cluster != current_cluster + 1`. A contiguous file has fragment count 1. An empty file returns 0. The chain is first checked the way `deleteFile()` checks it: a link to a cluster the volume does not have, or back to a cluster already visited (a cycle), returns `E_BAD_CHAIN` instead of a count, and `compactFile()`, which counts fragments first, refuses the same chain.

### Compacting an Existing File (compactFile)

`compactFile(path)` relocates a fragmented file's clusters into a contiguous chain using a copy-then-free strategy. The file must be closed (no open handles). The process:

1. **Find** the file and verify it is not open (`isFileOpenAny`)
2. **Skip** if empty or already contiguous (fragment count = 1)
3. **Count** total clusters by walking the FAT chain
4. **Find** a contiguous run of N free clusters via `findContiguousRun()` -- linear scan from cluster 2
5. **Copy** each cluster from old location to new contiguous location (`copyClusterData`)
6. **Verify** read-back of every copied cluster, byte-by-byte comparison (`verifyClusterCopy`). If any mismatch is found, the operation aborts with `E_VERIFY_FAILED` -- the original data is still intact
7. **Build** new FAT chain: sequential links (3->4->5->...->EOC) via `allocateContiguousChain`
8. **Update** directory entry to point to new first cluster
9. **Free** old cluster chain
10. **Invalidate** all sector caches

If the read of the directory entry's sector fails, nothing was written, and the new run is given back. If the write of
the entry fails, the driver reads the sector back: the card showing the old entry gives the new run back; the card
showing the new entry means the update landed, and the compaction goes on to free the old chain; a failed read-back,
or one showing neither, keeps both chains (fsck reclaims the unnamed one). That relies on a card not serving a read of a sector whose write is still pending, which the SD
specification rules out; a card that did would be outside this driver's guarantee.

The copy-then-free ordering ensures the original data is always intact until verification succeeds. If power is lost during compaction, the original chain is still valid (the new chain is not linked from the directory until step 8).

### Creating a Contiguous File (createFileContiguous)

`createFileContiguous(path, file_size)` creates a new empty file with a pre-allocated contiguous cluster chain. This is useful for data logging and streaming where fragmentation must be avoided:

1. Calculate clusters needed: `ceil(file_size / bytes_per_cluster)`
2. Find a contiguous run via `findContiguousRun()`
3. Allocate the chain via `allocateContiguousChain()`
4. Create the directory entry with the first cluster set
5. Return a write handle with `h_prealloc_end` set to the last pre-allocated cluster

When `h_prealloc_end` is non-zero, `writeHandle()` skips the normal `allocateCluster()` path at cluster boundaries. Instead, it simply advances to the next sequential cluster (which is already allocated). This eliminates FAT reads/writes during the write path, improving write throughput. If writes exceed the pre-allocated space, the write reports `E_NO_CONTIGUOUS_SPACE` — as the return value when the reservation ran out before any byte of that call was accepted, and via `handleError()` when it ran out part-way through and a partial count is returned instead.

### Shared Helpers

`compactFile` and `createFileContiguous` share two low-level helpers:

- **`findContiguousRun(count)`** -- linear scan from cluster 2 looking for N consecutive free FAT entries. Returns the first cluster of the run or `E_NO_CONTIGUOUS_SPACE`.
- **`allocateContiguousChain(first, count)`** -- marks a sequential run of clusters as a linked chain in both FAT copies, with the last entry set to EOC.

## Non-Blocking File I/O

*Requires `SD_INCLUDE_ASYNC`.*

The standard `readHandle()` and `writeHandle()` make the caller wait until the worker has answered. For applications where the calling cog must keep running (sensor polling, control loops, display updates), the async API provides non-blocking alternatives.

### How It Works

The async API reuses the per-cog request protocol but skips the wait:

1. **`startReadHandle()` / `startWriteHandle()`** -- posts the request in the calling cog's own slot and queues the cog, exactly as a blocking call does, sets that cog's `cog_async`, then returns immediately with `PENDING` (1). No lock is held: other cogs' calls are served in their turn meanwhile.
2. **`isComplete()`** -- reads the calling cog's own slot: TRUE once `cog_done` equals `cog_req` (the worker has answered), or once the worker is gone (the alive lock reads free). Returns without blocking.
3. **`getResult()`** -- waits if needed, reads the answer from the cog's own slot (`cog_status`, `cog_result`), and clears `cog_async`. After this call, this cog's other calls are accepted again. Runs the same worker stack-guard check as the blocking path: a violation reports `E_STACK_OVERFLOW`, overriding even a successful result.
4. **`cancelAsync()`** -- waits for the worker to finish (cannot interrupt SPI mid-transfer), discards the count, and clears `cog_async`; a negative status is still returned. Cancel discards the *result*, not the operation: the handle's position has moved by the bytes transferred, and a write's data landed. It runs the same stack-guard check as `getResult()`.

### Constraints

- One async operation per cog; several cogs may each have one outstanding at the same time, and one cog's operation never blocks another cog's calls
- Every other call from the cog that owns an outstanding operation (`readHandle()`, `closeFileHandle()`, `unmount()`, a second start, ...) returns `E_ASYNC_BUSY` at once, without touching the pending result, except `isComplete()`, `getResult()`, `cancelAsync()` and `stop()` (which cancels it first); collect or cancel first
- An operation answered before another cog's `stop()` stays collectable after it; one queued behind a `stop()`, or whose worker was stopped some other way, is answered `E_NOT_MOUNTED`
- Only the cog that started the operation may collect or cancel it (`E_NO_ASYNC_OP` for any other cog)
- The caller must not modify the data buffer while the async write is in progress
- `SD_INCLUDE_ALL` includes `SD_INCLUDE_ASYNC`; a build that wants async without the rest defines `SD_INCLUDE_ASYNC` alone

## Exported STRUCT Types

The driver defines and exports packed struct types (requires `{Spin2_v45}`) for named access to SD card registers and FAT32 on-disk structures. Consumer objects access them via the `sd.` prefix (e.g., `sd.cid_t`, `sd.dir_entry_t`).

### SD Card Register Structs

| Struct | Size | Purpose |
|--------|------|---------|
| `cid_t` | 16 bytes | CID register: manufacturer ID, product name, serial number, manufacturing date |
| `csd_t` | 16 bytes | CSD register: card capacity, speed class, timing parameters |
| `scr_t` | 8 bytes | SCR register: SD spec version, bus widths, security features |

### FAT32 On-Disk Structure Structs

| Struct | Size | Purpose |
|--------|------|---------|
| `dir_entry_t` | 32 bytes | Directory entry: name, ext, attributes, timestamps, cluster, file size |
| `mbr_partition_t` | 16 bytes | MBR partition table entry: boot flag, type, LBA start/size |
| `vbr_t` | 512 bytes | Volume Boot Record (BPB): bytes/sector, clusters, FAT layout, volume label |
| `fsinfo_t` | 512 bytes | FSInfo sector: free cluster count, next free hint, signatures |

### Usage Pattern

Structs are overlaid onto buffers via typed pointers:

```spin2
OBJ
  sd : "micro_sd_fat32_fs"

PRI parseCID(p_buf)
  ' Overlay struct onto raw buffer
  sd.cid_t pCid := @p_buf
  debug("Manufacturer: ", uhex_byte_(pCid.mid))
  debug("Product: ", lstr_(@pCid.pnm, 5))
```

All structs are packed (Spin2 default) with offsets matching their respective hardware or on-disk layouts exactly. SD card register structs are big-endian (as received from card); FAT32 structs are little-endian (native P2 byte order).

## Error Codes

| Error | Value | Meaning |
|-------|-------|---------|
| `E_TIMEOUT` | -1 | Card didn't respond in time |
| `E_NO_RESPONSE` | -2 | RESERVED -- never produced; a card that does not answer reports `E_TIMEOUT` or `E_BAD_RESPONSE` |
| `E_BAD_RESPONSE` | -3 | Unexpected response from card |
| `E_CRC_ERROR` | -4 | A CRC check failed: a data block's CRC-16, or a command the card refused on its CRC-7 |
| `E_WRITE_REJECTED` | -5 | Card rejected write operation |
| `E_CARD_BUSY` | -6 | **Reserved -- never returned.** A busy that outlasts its ceiling is `E_CARD_NEEDS_POWER_CYCLE`; the code and its value stand |
| `E_IO_ERROR` | -7 | General I/O error |
| `E_NO_CARD` | -8 | No card, or a card that does not respond: if a card is inserted, power-cycle it. The card did not answer CMD0 and the driver's card state is not `CST_NEEDS_POWER_CYCLE` (an empty socket reads this way, and so does a card left busy before this session or in a way it did not witness; the Edge socket has no card-detect line to tell them apart) |
| `E_CARD_NEEDS_POWER_CYCLE` | -11 | The card could not be returned to a known state: a busy outlasted its ceiling, a recovery failed, the retry after one failed again, or a command's recovery budget ran out. Read from the driver's card state (`cardState()`), never a pin level. Call `unmount()` (it sends the card nothing in this state), remove power from the card (reseating alone does not help), then `mount()` or `initCardOnly()` again, and check the volume. `E_CARD_WEDGED` is its former name, the same value |
| `E_NOT_MOUNTED` | -20 | Filesystem not mounted |
| `E_DIR_FULL` | -49 | Directory full and at its size limit (65,536 entries), so it cannot grow. The path IS valid. A full directory below the limit grows when a create needs room. |
| `E_INIT_FAILED` | -21 | **Reserved — never returned.** Superseded by specific init causes (`E_NO_CARD`, `E_CARD_NEEDS_POWER_CYCLE`, `E_BAD_RESPONSE`, `E_TIMEOUT`, `E_IO_ERROR`). |
| `E_NOT_FAT32` | -22 | Card not formatted as FAT32, or its boot sector describes a volume the driver will not mount (see Mount Validation) |
| `E_BAD_SECTOR_SIZE` | -23 | Sector size not 512 bytes |
| `E_BAD_FSINFO` | -24 | FSInfo sector signatures invalid (free-space hint cannot be updated) |
| `E_BAD_CHAIN` | -25 | Cluster chain disagrees with the directory entry, a directory's chain is cyclic, or a chain or directory entry names a cluster the volume cannot have (see Which cluster links the driver follows) |
| `E_STACK_OVERFLOW` | -26 | Worker cog wrote past its stack -- nothing it reports can be trusted |
| `E_METADATA_PROTECTED` | -27 | Raw write below the mounted volume's boot sector refused -- the mount holds geometry derived from that region |
| `E_FILE_NOT_FOUND` | -40 | File doesn't exist |
| `E_FILE_EXISTS` | -41 | File already exists |
| `E_NOT_A_FILE` | -42 | Expected file, found directory |
| `E_NOT_A_DIR` | -43 | Expected directory, found file |
| `E_DIR_NOT_EMPTY` | -44 | Directory still contains entries (this includes a directory that holds another cog's current directory); `deleteFile()` refused. Empty it first. Checked after `E_FILE_OPEN` |
| `E_FILE_NOT_OPEN` | -45 | RESERVED -- never produced; a closed handle reports `E_INVALID_HANDLE` |
| `E_END_OF_FILE` | -46 | Read past end of file |
| `E_FILE_OPEN` | -47 | File has an open handle, or a directory has a directory handle open or is a running cog's current directory (`deleteFile()` only); `deleteFile()`, `rename()` or `moveFile()` refused. Close it, or change directory, first. Checked before `E_DIR_NOT_EMPTY` |
| `E_FILE_TOO_LARGE` | -50 | The file would pass `MAX_FILE_SIZE` (4 GB − 256): a write stopped at the cap, an entry above the cap was refused at open, or `createFileContiguous()` was asked for more |
| `E_DISK_FULL` | -60 | No free clusters available: a write or a new directory needs one, or a full directory needs one to grow into. Freeing space cures it. |
| `E_NO_CONTIGUOUS_SPACE` | -61 | No contiguous run of sufficient length (defrag) |
| `E_FILE_OPEN_FOR_COMPACT` | -62 | File is open, cannot compact (defrag) |
| `E_VERIFY_FAILED` | -63 | Read-back verification failed after compact (defrag) |
| `E_NO_LOCK` | -64 | Could not allocate a hardware lock (the driver needs two) |
| `E_NO_COG` | -65 | No free cog to run the worker (all eight in use), or the worker launched did not start |
| `E_DRIVER_BUSY` | -66 | `start()` found a stop or a recovery still under way when its wait ran out (`mount()` and `initCardOnly()` return it through `start()`); retry. `stop()` never returns it |
| `E_TOO_MANY_FILES` | -90 | All handle slots in use |
| `E_INVALID_HANDLE` | -91 | Not a live handle: out of range, never issued, or closed (even after its slot is reused) |
| `E_FILE_ALREADY_OPEN` | -92 | File already open for writing |
| `E_WRONG_HANDLE_KIND` | -93 | A live handle of the wrong kind for this operation: a directory handle given to a file method, a file handle given to a directory method, or `writeHandle()` on a handle opened for reading. `E_NOT_A_DIR_HANDLE` is the former name, kept as an alias |
| `E_INVALID_PARAM` | -94 | A parameter out of range, such as a negative `readHandle()` or `writeHandle()` count |
| `E_ASYNC_BUSY` | -95 | This cog already has a request outstanding (its own async operation in flight or not yet collected) -- returned to any call from that cog except `isComplete()`, `getResult()`, `cancelAsync()` and `stop()`. Per cog, and defined in every build |
| `E_NO_ASYNC_OP` | -96 | No async operation to get result from |

## Public API Summary

### Core API (always compiled)

**Lifecycle:**

| Method | Description |
|--------|-------------|
| `mount(cs, mosi, miso, sck)` | Initialize card and mount filesystem |
| `unmount()` | Flush all handles, update FSInfo, release every handle, unmount |
| `stop()` | Queued like any call (the commands other cogs queued before it finish first): final unmount, card handed back idle (line sample or end-the-card step, busy wait, CMD59(0), CMD0, 16 clocks, pin modes cleared), cogs queued behind it answered `E_NOT_MOUNTED`, worker cog stopped, both hardware locks returned; returns the final unmount's failure if it failed, otherwise the hand-back's status (`SUCCESS`, or `E_CARD_NEEDS_POWER_CYCLE` when the card was not left idle); `lastHandBackStatus()` reads that status afterwards |
| `error()` | Last error code for calling cog |
| `handleError(handle)` | Why the last read/write on this handle came up short |
| `lastFlushError()` | First failure of an automatic background flush (sticky) |
| `clearFlushError()` | Clear the automatic-flush error report |
| `checkStackGuard() : bIntact` | Verify worker cog stack guard is intact |

**Handle-Based File Operations:**

| Method | Description |
|--------|-------------|
| `openFileRead(pPath) : handle` | Open existing file for reading |
| `openFileWrite(pPath) : handle` | Open existing file for append writing |
| `createFileNew(pPath) : handle` | Create new file for writing |
| `readHandle(handle, pBuf, count) : bytes` | Read bytes from file (short count: see `handleError()`) |
| `writeHandle(handle, pBuf, count) : bytes` | Write bytes to file (short count: see `handleError()`) |
| `seekHandle(handle, position) : result` | Seek to byte position |
| `tellHandle(handle) : position` | Get current byte position |
| `eofHandle(handle) : bool` | Check if at end of file (TRUE if the query failed too -- see `error()`) |
| `fileSizeHandle(handle) : size` | Get file size in bytes |
| `syncHandle(handle) : result` | Flush pending writes |
| `syncAllHandles() : result` | Flush all open handles |
| `closeFileHandle(handle) : result` | Close handle, flush writes |

**File Management:**

| Method | Description |
|--------|-------------|
| `deleteFile(pName) : result` | Delete file or empty directory |
| `rename(pOld, pNew) : result` | Rename file or directory |
| `moveFile(pName, pDest) : result` | Move file to directory |

**Directory Operations:**

| Method | Description |
|--------|-------------|
| `changeDirectory(pPath) : result` | Change calling cog's CWD |
| `newDirectory(pName) : result` | Create new directory |
| `readDirectory(entry) : pEntry` | Enumerate CWD by index |
| `openDirectory(pPath) : handle` | Open directory for handle-based enumeration |
| `readDirectoryHandle(handle) : pEntry` | Read next directory entry |
| `closeDirectoryHandle(handle)` | Close directory handle, returns status |

**Information:**

| Method | Description |
|--------|-------------|
| `freeSpace() : sectors` | Free space in 512-byte sectors, from the driver's maintained count (a hint; counts the FAT only while the count is unknown) |
| `freeSpaceExact() : sectors` | Free space in 512-byte sectors, counted from the whole FAT |
| `sectorsPerCluster() : count` | Sectors per cluster (power of 2: 1..128), 0 if not mounted |
| `volumeLabel() : pStr` | Pointer to volume label string |
| `setVolumeLabel(pLabel) : result` | Set volume label |
| `fileName() : pStr` | Name from the calling cog's own copy of the entry its last listing, open or create returned |
| `fileSize() : size` | File size from that entry |
| `attributes() : attr` | Attributes from that entry |
| `setDate(y,m,d,h,mi,s)` | Set the clock new and changed files are stamped with, for this driver session (a queued command, exact however long it waits) |
| `cardWarnings() : flags` | `CW_*` bitmask -- what this card cannot do properly |
| `lastStatusUnverified() : sites` | `SU_*` bitmask -- which transfer kinds last ended without the card's status being checked (on a card with `CW_CMD13_UNRELIABLE`; and, on any card, `SU_READ_SECTORS` after a multi-block read that stood on a CMD12 stop the card did not confirm; a single-sector read sends no CMD13 and has no bit) |
| `cardCapabilities() : flags` | `CC_*` bitmask -- what this card was proved to do |
| `cardState() : state, reason` | The driver's own record of the card's state (`CST_*`) and why (`CSRN_*`) |
| `getDate() : y, m, d, h, mi, s` | Get current clock (measured from the system counter since the last `setDate()`; the mount default outside a session) |
| `driverVersion() : major, minor, patch` | This driver's version as three numbers |
| `driverVersionString() : pStr` | This driver's version as printable text, e.g. `"2.0.0"` |

**Utilities:**

| Method | Description |
|--------|-------------|
| `syncDirCache()` | Invalidate directory sector cache |
| `sync() : result` | Flush all pending writes |

### SD_INCLUDE_RAW

| Method | Description |
|--------|-------------|
| `initCardOnly(cs, mosi, miso, sck)` | Initialize card without mounting filesystem |
| `cardSizeSectors() : sectors` | Total 512-byte sectors on card |
| `readSectorRaw(sector, pBuf) : result` | Read sector at absolute LBA |
| `writeSectorRaw(sector, pBuf) : result` | Write sector at absolute LBA |
| `readSectorsRaw(start, count, pBuf) : status` | Multi-block read (CMD18); SUCCESS (0) or negative error -- see `lastRawSectorCount()` |
| `writeSectorsRaw(start, count, pBuf) : status` | Multi-block write (CMD25); SUCCESS (0) or negative error -- see `lastRawSectorCount()` |
| `lastRawSectorCount() : sectors` | Sectors validated/written by the last `readSectorsRaw()`/`writeSectorsRaw()` call |
| `readCardStatusRaw() : r2` | Send CMD13, return raw R2 response |
| `readVBRRaw(pBuf) : result` | Read 512-byte Volume Boot Record |

### SD_INCLUDE_REGISTERS

| Method | Description |
|--------|-------------|
| `readCIDRaw(pBuf) : result` | Read 16-byte CID register |
| `readCSDRaw(pBuf) : result` | Read 16-byte CSD register |
| `readSCRRaw(pBuf) : result` | Read 8-byte SCR register |
| `readSDStatusRaw(pBuf) : result` | Read 64-byte SD Status register (ACMD13) |
| `getOCR() : ocr` | Get cached OCR value |
| `getCardMaxSpeed() : hz` | Card's reported max speed from CSD |
| `getManufacturerID() : mid` | Card manufacturer ID byte |
| `getReadTimeout() : ms` | Read timeout from CSD |
| `getWriteTimeout() : ms` | The card's write timeout from its CSD (Physical Layer 4.6.2.2): 250 ms SDHC, 500 ms SDXC, and for SDSC 100 times the typical program time or 250 ms, the lower. The driver's own write wait is the busy ceiling, `getBusyCeiling()` |
| `eraseBlockSectors() : sectors` | Erase block size from CSD (32=SDSC, 128=SDHC/SDXC typical) |

### SD_INCLUDE_SPEED

| Method | Description |
|--------|-------------|
| `setSPISpeed(freq)` | Set SPI clock frequency in Hz |
| `getSPIFrequency() : hz` | Current SPI clock frequency |
| `isHighSpeedActive() : bool` | True while the CARD is in CMD6 high-speed mode (a mode, not a clock threshold -- at 320 MHz sysclk high speed is 40 MHz) |
| `attemptHighSpeed() : bool` | Switch to 50 MHz, verified READ-ONLY (see below) |
| `checkCMD6Support() : bool` | Check if card supports CMD6 |
| `checkHighSpeedCapability() : bool` | Query high-speed capability |
| `readSwitchStatusRaw(pBuf) : result` | Read the 64-byte CMD6 status block in check mode (mode 0); switches nothing |
| `readSwitchResultRaw(pBuf) : result` | Ask the CMD6 mode 1 switch to high speed and read the 64-byte block it answers; a card that may have switched is switched back before it returns, and a mode 0 query that changes nothing must then show it in the default access mode, else `E_IO_ERROR`; the SPI clock is not raised |

**How the 50 MHz switch is verified.** `attemptHighSpeed()` captures a baseline
sector at the current known-good speed, performs the CMD6 switch, then re-reads
that same sector at 50 MHz and compares. **Nothing is written to the card at the
unverified speed.** An earlier implementation wrote a sector at 50 MHz and
compared the result against itself, which cannot detect the failure the check
exists to catch; it also risked a bad write to the root sector on a card that
could not sustain the higher rate. On any mismatch the driver falls back.

The first three of these return an **honest boolean**, and `FALSE` is ambiguous on its
own: "the card does not offer high speed" and "the card could not be asked" are
both `FALSE`. `ERROR()` separates them — `SUCCESS` when the card simply declined,
a negative code when the query or the verification failed. Without that split a
card with SPI trouble reports as "high speed not supported" and sends you
diagnosing the wrong thing.

### SD_INCLUDE_HEALTH

| Method | Description |
|--------|-------------|
| `getCRCMatchCount() : count` | CRC match count |
| `getCRCMismatchCount() : count` | CRC mismatch count |
| `getCRCRetryCount() : count` | CRC retry count |
| `getWriteCRCRetryCount() : count` | Single-block write re-sends after the card refused a block's CRC or `CMD24`'s own CRC-7 |
| `getLastReplyFault() : cause, op, value, faults, preselectWaits` | The last thing the driver noted in the card's traffic (`RF_OFF_GRID`: a byte with bit 7 set before an R1; `RF_READ_STOP`: a read's garbled CMD12 stop with every sector arrived; `RF_CMD23_STRAY`: a byte after a CMD23-counted read), the command, the byte, the count since the last init, and the commands that waited for a busy line before they were sent. A note by itself does not change a call's result |
| `getStopReplyShifts() : count, lastShift` | CMD12 stops since the last init whose reply began off the byte grid and was read from its first 0 bit, and how many bits off the last one was (1 to 4; 0 when there has been none). The stop is judged as before |
| `getCommandCRCProbe() : code` | `CRCP_*` -- what the init probe established about command-CRC checking on this card, including `CRCP_NO_ENFORCE` |
| `getWriteDiag() : result_code, r1_resp, data_resp, sector_num` | Last write diagnostic data |
| `getWriteRejectCMD13() : status_check, r2_resp` | The card's CMD13 answer after the last write drew a write-error token |
| `getWriteRefusedCount() : count`, `getWriteRefusedSector() : sector` | Writes the driver refused to send, and the sector of the last one |
| `getStatusChecksSkipped() : count` | Writes that returned SUCCESS without the card's status being checked |
| `getLastBusyMs() : ms`, `getLastBusyPolls() : polls`, `getLastBusyTimedOut() : bTimedOut`, `getLastBusyTicks() : ticks`, `getLastBusyTicksMs() : ms` | The last write's busy period: milliseconds, polls, whether the wait ran to its ceiling, and the same period in sysclks and in milliseconds from them |
| `getLongestWaitMs(class)`, `getLastWaitMs(class)`, `getOverSpecCount(class)`, `getRecoveryCounts()`, `getRecoveryDetail()`, `getLastRecovery()`, `clearWaitRecords()`, `lastHandBackStatus()` | The wait records and the recovery counts, held only in a HEALTH build |

### SD_INCLUDE_ADVANCED

| Method | Description |
|--------|-------------|
| `setBusyCeiling(ms) : status` | Set the ceiling of the write, stop, preselect and hand-back busy waits, 2000 to 60000 ms; `start()` restores the default |
| `getBusyCeiling() : ms` | The ceiling in force |
| `setCommandCRCChecking(enabled) : status` | CMD59. Turn the card's own CRC checking on or off -- of our command frames **and of our write data**. **Default on** for a card that proves it enforces (`CC_CRC_SUPPORTED` without `CW_NO_CMD_CRC`/`CW_NO_DATA_CRC`), off for every other card |
| `commandCRCChecking() : bool` | Whether CMD59(1) is in force right now |
| `setCRCValidation(enabled)` | Enable/disable HOST-side checking of the CRC-16 the card sends with read data. **Not** `setCommandCRCChecking()`, which is the card checking the CRCs we send -- the CRC-7 with a command and the CRC-16 with write data |
| `crcValidation() : bool` | Whether the host checks the CRC-16 of each read block |

### SD_INCLUDE_DEBUG

| Method | Description |
|--------|-------------|
| `getLastCMD13() : r2` | Last CMD13 R2 response word |
| `getLastCMD13Error() : r2` | Last non-zero CMD13 result |
| `getLastReceivedCRC() : crc` | CRC-16 received from card |
| `getLastCalculatedCRC() : crc` | CRC-16 calculated from data |
| `getLastSentCRC() : crc` | CRC-16 sent with last write |
| `debugGetRootSec() : sector` | Root directory sector |
| `debugGetDataSec() : sector` | First sector of the data region (cluster 2) |
| `debugGetDirSec() : sector` | Calling cog's directory sector |
| `debugGetVbrSec() : sector` | VBR sector |
| `debugGetFatSec() : sector` | FAT start sector |
| `debugGetSecPerFat() : count` | Sectors per FAT |
| `debugDumpRootDir()` | Print root entries to debug |
| `debugReadSectorSlow(sector, pBuf) : result` | Byte-by-byte read (no streamer) |
| `debugGetReadSectorDiag(...)` | Last readSector diagnostic data |
| `debugGetReadSectorDiagExt(...)` | Extended diagnostic data |
| `displaySector()` | Hex dump of sector buffer |
| `displayEntry()` | Hex dump of directory entry |
| `displayFAT(cluster)` | Hex dump of FAT sector |

### SD_INCLUDE_TEST_HOOKS

Fault injection, for the regression suites. Enabled only by naming it: not by
`SD_INCLUDE_ALL`, and not by `SD_INCLUDE_DEBUG`, which is a build you may
reasonably ship. An injected failure is indistinguishable to the caller from a
genuine one: same error code, same cache invalidation, same diagnostic counters.

| Method | Description |
|--------|-------------|
| `setTestFailSector(sector, mode)` | Fail one named LBA. `TF_READ`, `TF_WRITE` or `TF_BOTH`, optionally OR'd with `TF_STICKY` |
| `setTestFailWriteAfter(writeIndex)` | Fail the nth subsequent `writeSector()` call (one-shot) |
| `getTestWriteCallCount() : count` | `writeSector()` calls counted since arming |
| `setTestForceReadError(count)` | Inject N forced CRC mismatches on reads of any sector |
| `setTestForceWriteError(count)` | Corrupt the CRC of the next N single-block write attempts on any sector (a re-send is an attempt). With the card's CRC checking on, 1 is refused once and recovered; `MAX_WRITE_CRC_RETRIES` is refused every time |
| `setTestForceCmdCrcR1(r1)` | Substitute the R1 the command-CRC probe sees from its deliberately-wrong frame, so every arm of the verdict is reachable from any card. Arm before `mount()` |
| `setTestMaxClusters(max)` | Set artificial cluster limit (disk-full testing) |
| `setTestMaxDirEntries(max)` | Set artificial directory size limit in entries (directory-limit testing) |
| `getTestErrorCount() : count` | Count of injected test errors triggered |
| `clearTestErrors()` | Reset all injection state, leaving no residue |

**Destructive card operations.** Same flag, and for the same reason. These two do not
make an operation fail -- they succeed, and the card's contents go with them. They were
behind `SD_INCLUDE_DEBUG` until v2.0.0.

| Method | Description |
|--------|-------------|
| `debugZeroRootSector() : result` | Zero the FIRST root sector only; leaks the erased entries' chains (destructive) |
| `debugEraseBlock(start_sector) : result` | Erase one erase-block region via CMD32/33/38; refused with `E_NOT_MOUNTED` unless a filesystem is mounted |

### SD_INCLUDE_DEFRAG

| Method | Description |
|--------|-------------|
| `fileFragments(pPath) : count` | Count non-contiguous fragments (1 = contiguous, 0 = empty) |
| `isFileContiguous(pPath) : bool` | TRUE only if the count was obtained AND equals 1 (see `error()`) |
| `createFileContiguous(pPath, size) : handle` | Create new file with pre-allocated contiguous chain |
| `compactFile(pPath) : result` | Relocate file clusters into contiguous chain (file must be closed) |

### SD_INCLUDE_ASYNC

| Method | Description |
|--------|-------------|
| `startReadHandle(handle, pBuf, count) : status` | Begin non-blocking read, returns PENDING |
| `startWriteHandle(handle, pBuf, count) : status` | Begin non-blocking write, returns PENDING |
| `isComplete() : bool` | Poll whether async operation has finished |
| `getResult() : result` | Get the result (bytes read/written or error) and end the calling cog's operation |
| `cancelAsync() : result` | Wait for completion, discard the result and end the calling cog's operation |

---

*Part of the [P2 microSD Filesystem](../README.md) project - Iron Sheep Productions*
