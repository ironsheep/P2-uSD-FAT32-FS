# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.9.1] - 2026-12-14

**1.9.1 is an early release of 2.0.0, and likely incomplete.** It carries every change listed
below, and the documents describe them as v2.0.0: wherever a guide, the migration guide or a
comment says v2.0.0, that change is in 1.9.1. Read `DOCs/MIGRATION-GUIDE-v2.0.0.md` before
upgrading. Further driver changes are planned before 2.0.0 itself.

A card that stopped responding after a reset now starts normally. Cards that sat at
the edge of the driver's read timing carry full margin, both SD sockets on a board
behave alike, and high-speed mode can be left without stranding the card.

Version 1.8.0 was not released; its changes ship in 1.9.1, and in 2.0.0.

### Bug Fixes

- **A healthy card could return a spurious `E_TIMEOUT` once per driver start when the worker
  landed in cogs 4-7.** Every card wait on the worker (the R1 poll, the start-token and
  data-response waits, the write busy wait, the ACMD41 loop at mount, the register reads) was
  timed with `GETMS()`, which reads the system counter's upper long. On a P2 a cog group of four
  that had no running cog at a counter wrap (every 13.4 s at 320 MHz) reads that long short until
  the group's next wrap, and then it jumps forward in one step (erratum E3). A driver started
  from a program that left cogs 1-3 busy, more than one wrap after boot, put its worker in the
  stale group, and a wait that was running at the closing wrap expired at once. Every such wait is
  now a difference of the counter's lower long, which is exact in any cog layout. The write busy
  wait, whose ceiling an instrumented build can set up to 30 s, counts whole milliseconds from
  those differences, so any ceiling is exact. A wait now ends
  at its stated length exactly, where the millisecond-clock test fired between that length and
  a millisecond after it, so each is up to 1 ms shorter than before. `cmd_r1_ms`
  (`getCmdR1Diag()`) and `last_busy_ms` (`getLastBusyMs()`) now count whole elapsed
  milliseconds from the lower long, up to 1 ms below the true time; after a forced busy timeout
  `last_busy_ms` reads the ceiling; and in an instrumented build whose raised ceiling exceeds
  `GETCT_SAFE_SYSCLKS / (clkfreq / 1000)` milliseconds, `last_busy_ticks`
  (`getLastBusyTicks()`) reads -1.
- **A card that went busy mid-write and stopped answering was reported as an empty socket.**
  It walked `E_CARD_BUSY` → `E_BAD_RESPONSE` → `E_NO_CARD`, and a user seeing `E_NO_CARD` checks
  the socket while the card is present and needs power removed. `E_CARD_WEDGED` (-11), defined
  and never returned until now, is returned by `mount()` and `initCardOnly()` instead of
  `E_NO_CARD` (and of the `E_BAD_RESPONSE` a CMD0 answered with anything but idle gets) when the
  a write ended with the card busy past its timeout and the card has not answered CMD0 with
  idle, or completed a sector transfer, since. It comes from the driver's own session history,
  never from a pin level, so a mount with no such history still returns `E_NO_CARD`. A read or
  write whose card gives no usable answer in that state (the first one often meets the held-low
  line and would have returned `E_BAD_RESPONSE`) returns `E_CARD_WEDGED` instead of `E_TIMEOUT` or
  `E_BAD_RESPONSE`. `unmount()` then `mount()` initialises the card again, and if it persists
  power-cycle the card (not reseat it), then check the volume. A
  card removed during a write reads the same. The specification does not name this state: the card
  behaves as an Inactive card does (it ignores CMD0), and §4.2.1 and §6.4.1.5 of the Physical Layer
  Simplified Specification 9.10, which are SD-bus-mode statements (Inactive State is entered by
  CMD15, which SPI mode does not have) applied here by analogy, give a power cycle as the only
  way to reach such a card. A wedge this session did not witness (a card wedged before the
  session started, or in a way the driver's history does not record) still reads `E_NO_CARD`,
  because the P2 Edge's microSD socket has no card-detect line (its chip-select pin, P60, is
  also the on-board flash's clock) and a pin-level test cannot tell it from an empty socket.
  `E_NO_CARD` is therefore documented as "no card, or a card that does not respond: if a card is
  inserted, power-cycle it", and the demo shell's mount-failure message says the same.
- **A multi-block write stopped by a refused block could leave some cards' write open, and the
  first read after it made the card unreachable until power was cycled.** The stop after a
  refused block or a write error was the `$FD` Stop Tran token. A card that leaves the write's
  data phase by itself after refusing a block reads the `$FD` as the start of a command, its
  replies come off the byte grid, and its write stays open until CMD12 or CMD0. For a block the
  card answered `$0B` or `$0D` that stop is now CMD12 (Physical Layer §7.3.3.1), taken as the
  R1b command it is: its R1 is the first byte with bit 7 clear after the frame, and the busy
  after it is waited out. The write returns the refused block's error. The normal end of a
  multi-block write keeps the `$FD`, and so does the stop after a block answered with anything
  but `$0B` or `$0D`.
- **The driver records three unusual replies, and waits out a busy line before a command.** The
  driver takes a card's replies by the rules it has always used: the first byte with bit 7
  clear is the R1, a data response is the first byte of the form `xxx0sss1`, a busy is a wait
  for `$FF`. It now also records a byte with bit 7 set passed over before an R1, a read's CMD12
  stop that was garbled while every sector arrived, and a byte after a CMD23-counted read.
  `getLastReplyFault()` (`SD_INCLUDE_HEALTH`) reports the last one, its command and byte, and a
  count, so what healthy cards send where the specification is silent can be measured. A busy
  line before a command is waited out (bounded, 500 ms, specification 7.2.4) and the command is
  always sent; `getLastReplyFault()` also counts those waits.
- **`start()` names the worker by the cog the worker reports, not by the launch's return.**
  The worker's first act names its own cog, and `start()` publishes that cog once it holds the
  driver's alive lock; the value the launch returned is no longer stored or acted on, so a
  return that did not name the cog started cannot misdirect the driver. With every cog
  running, `start()` returns `E_NO_COG` at once and launches nothing. A launched worker that has
  not shown itself within 100 ms makes `start()` return `E_NO_COG`; only a cog that named itself
  as the worker is ever stopped, and a worker that never showed leaves by itself, so the next
  `start()` may wait up to 700 ms. That case needs another program to take the last free cog
  during the call.
- **A card with no data CRC could mount at a clock rate nothing had validated.** The SCK
  ceiling probe, which runs only on such cards, left SCK at the unprobed target when its
  reference read found no start token, and at the last rate it had just rejected when every
  rate failed. With no data CRC to catch a bad rate, reads could then return corrupt data as
  success. Both exits now set SCK to the 400 kHz identification rate and set the new
  `CW_SPI_UNVALIDATED` warning, which `cardWarnings()` returns. On such a card
  `attemptHighSpeed()` (and so `HS_ALWAYS` at mount) declines without asking the card,
  and `setSPISpeed()` is limited to 400 kHz.
- **A multi-block write the card flagged in its status returned `SUCCESS`.** After the last
  block `writeSectorsRaw()` asks the card for its status (CMD13), and a fault the card reported
  there left the count full, so the worker answered `SUCCESS` and stored `SUCCESS` in `ERROR()`.
  It now returns `E_IO_ERROR`, with `lastRawSectorCount()` still the full count.
- **Several cogs calling the driver at once each get their own results.** Each of these
  could hand one cog another cog's result, or leave a cog stranded:
  - **The value a call returns** (a handle, a byte count, a size, a position, a free-space or
    sector count) was read from the shared mailbox after the driver's lock had been released,
    so another cog's command could replace it first. Every cog now has its own mailbox slot,
    and the worker publishes each answer into the calling cog's own slot.
    `lastRawSectorCount()` is kept per cog too: it reports the calling cog's last raw
    multi-sector call, never another cog's.
  - **The directory entry a listing returns** was one buffer for the whole driver.
    `readDirectoryHandle()` and `readDirectory()` now return a pointer to the calling cog's own
    copy of the entry, and `fileName()`, `fileSize()` and `attributes()` read that copy. It is
    made before the call returns, by a successful `readDirectoryHandle()`, `readDirectory()`,
    `openFileRead()`, `openFileWrite()`, `createFileNew()` or `createFileContiguous()`, and
    nothing another cog does changes it, so several cogs can enumerate directories at the same
    time, as documented. Other calls no longer change what `fileName()` reports (before, a
    `deleteFile()`, `rename()`, `changeDirectory()`, `newDirectory()`, `moveFile()`,
    `openDirectory()`, `fileFragments()`, `isFileContiguous()` or `compactFile()` left its own
    entry, or an empty one, there); `unmount()` clears every cog's copy.
  - **Calls are served first come, first served.** Each cog writes its request into its own
    slot and joins an arrival queue; the worker serves the queue in order. A call waits only
    for the calls other cogs made before it: at most six, plus one background step (that is a
    count, not a time).
  - **An async operation no longer blocks other cogs.** `E_ASYNC_BUSY` is now per cog: it is
    returned to every call from a cog whose own async operation is outstanding (in flight, or
    answered and not yet collected), except `isComplete()`, `getResult()`, `cancelAsync()` and
    `stop()`, and such a refusal never changes the pending result. Other cogs are never blocked
    by it, and several cogs may have async operations outstanding at once. Before, one cog's
    async operation held the driver's lock until it was collected, so every other cog waited,
    and a second cog's async start was refused.
  - **`stop()` is a queued command.** The calls other cogs made before it are served, and
    their cogs get their answers; then the worker unmounts, hands the card back, answers every
    cog still queued behind it with `E_NOT_MOUNTED`, answers `stop()` and stops. It never stops
    in the middle of a command, and never waits for an async result another cog has not
    collected: that result was answered before `stop()`'s turn and stays collectable after it.
    `stop()` cancels its own cog's async operation first. A second `stop()` made while one is
    under way returns `SUCCESS`. A cog that calls the driver after `stop()` gets
    `E_NOT_MOUNTED` until `start()`, `mount()` or `initCardOnly()` starts the driver again.
    Before, a cog waiting for the lock when `stop()` returned it could go on to take lock 15
    (the debugger's in a DEBUG build) and wait forever.
  - **The driver uses two hardware locks, allocated at `start()` and returned at `stop()`.**
    Whenever `stop()` returns after the driver has stopped, both have been returned (LOCKRET).
    The only exception needs a cog halted by an interactive debugger inside one of the driver's
    few-statement lock windows; the next `stop()` or `start()` then returns them.
  - **A worker stopped some other way releases every waiting cog.** If the worker cog is
    stopped by `COGSTOP` or by a `COGINIT` over it, every cog waiting on it answers itself with
    `E_NOT_MOUNTED` within about a millisecond, and later calls are refused. The next `stop()`
    answers whatever the worker left unanswered, returns the locks and returns `E_NOT_MOUNTED`;
    a later `stop()` returns `SUCCESS`. A `start()`, `mount()` or `initCardOnly()` instead
    recovers the dead session the same way and starts a new worker, on new pins if asked. Before,
    a `mount()` after such a death returned `SUCCESS` with no worker, and its pins blocked a
    restart.
  - **A cog stopped in the middle of a driver call** no longer disturbs the next caller. Its
    queued request is answered without being run if the worker finds the cog stopped when it
    reaches it; a request already running finishes, and its working-directory change lands on
    the stopped cog's own working directory, never on the next caller's. An async operation a
    cog leaves uncollected when it stops ends with it: before, it survived `stop()` and the next
    `mount()`, and every later `startReadHandle()` and `startWriteHandle()` from any cog
    returned `E_ASYNC_BUSY`.
  - **The state the driver keeps for a cog ends when the cog stops.** Its working directory
    goes back to the root, and its copy of a directory entry, its `error()` slot, its
    `lastRawSectorCount()` and its async flag are cleared, at the next command any cog sends or
    within about a second while the worker is idle, whichever comes first. So a task
    started later on that cog id begins at the root rather than in the directory the stopped
    task left. One gap remains: a task started on the id before either comes (the worker busy
    without a break since the stop, one command after another or one long command) still finds
    the stopped task's state, because the driver sees only whether a cog id is running and
    cannot tell the two tasks apart. A task that may start under that load on an id another task
    has just left, and that uses relative paths, calls `changeDirectory(@"/")` first. And a
    request of a cog that has stopped can still run, with the stopped program's buffer pointers,
    when a new program starts on the same id before the worker reaches it (NEWCOG takes the
    lowest free cog, so reuse is likely): never stop a cog that is inside a driver call, or that
    has an async operation outstanding, and then start another program before the driver has
    seen the stop. Until the worker reaches the old request the new program's calls return
    `E_ASYNC_BUSY`.
  - **Two cogs calling `mount()` at once mount the volume once.** Each could find the volume
    unmounted and send the mount, and the second mount re-read the card and released every
    handle the first cog had opened since. The worker now checks again, on the worker, whether
    the volume is mounted: the second call returns `SUCCESS` and changes nothing. A concurrent
    `initCardOnly()` is checked the same way.
  - **Any cog may start the driver, and several may at once.** `start()`, the first `mount()`
    and `initCardOnly()` used to be unserialized, so two cogs starting together could launch two
    workers and corrupt a card command; the rule was to start the driver from one cog. They now
    reach one launch section that one cog enters at a time, guarded by Lamport's bakery
    algorithm in hub memory (a choosing flag and a ticket for each cog, 16 longs, no hardware
    lock). The first cog through starts the worker and every cog after it gets its cog. The steps
    of `stop()` that end a session run in the same section. A `start()` never reports a stopping
    worker as started: made while a `stop()` is under way (posted, running its final unmount and
    card hand-back, or closing its queue), it waits up to 100 ms, then starts a new worker if
    the `stop()` has ended, or returns `E_DRIVER_BUSY` and starts nothing. A `stop()` with an
    unmount and a hand-back to run usually outlasts the bound: call `start()` again once
    `stop()` has returned.
  - **New error code `E_DRIVER_BUSY` (-66).** `start()` returns it, and so do `mount()` and
    `initCardOnly()` through it, when a stop still under way, or the recovery of a worker
    stopped some other way, did not finish within its bound. `stop()` never returns it. Retry:
    it clears by itself.
    `E_ASYNC_BUSY` (-95) is now defined in every build, not only with `SD_INCLUDE_ASYNC`.
  - **While a cog waits inside a driver call, the driver consumes that cog's attention flag**
    (`COGATN` to it), as it did before.
  - **Diagnostic API.** Removed: `debugLockState()` (`SD_INCLUDE_HEALTH`),
    `debugGetAsyncState()` (`SD_INCLUDE_DEBUG`) and `workerMailbox()`
    (`SD_INCLUDE_STACK_CHECK`). Added: `debugQueueState()`, `debugCogSlotState()`,
    `debugQueueEntries()` and `debugPairState()` (`SD_INCLUDE_DEBUG`), and `workerQueue()`
    (`SD_INCLUDE_STACK_CHECK`), the address of the arrival queue's head, tail, serving cog and
    serving command.
- **The clock loses no time during a long command.** The worker advanced the clock by a
  2-second tick it counted only while idle, so a command that held the worker for seconds (a
  free-space scan of a large card, a long multi-block transfer) lost that time, and a gap of a
  counter wrap or more was miscounted. The clock is now an anchor on the P2's 64-bit system
  counter: `setDate()` records the date, the worker's counter at that instant and the clock
  rate, and the time at any later instant is the date plus the clocks since, so no command,
  however long, loses time, and each stamp a command writes carries the instant it was written.
  No worker loop carries clock code. The worker is the one cog that computes a time, from its
  own reading of the counter, for a stamp and for `getDate()` alike, so a single time base is
  right in any cog layout (the counter's upper long can read behind in a cog group that had no
  running cog at a wrap, erratum E3; the driver meets this with readings, not waiting, and
  `mount()` waits for nothing). It follows a change of `clkfreq` at the next driver call, or at
  the idle worker's next timed wake (make the change while the driver is idle, then `unmount()`
  and `mount()`), and the six results of `getDate()` always belong to one instant. Five
  behaviours change (the migration guide, section 21, says what to do for each):
  - **A date no longer survives `stop()` and `start()`.** The clock belongs to the driver
    session: `unmount()` and `mount()` keep it running, `stop()` ends it, and the next session
    starts at the mount default, 2009-01-27 07:00:00. Before, the old date carried into the new
    session. Call `setDate()` after every `start()` (or first `mount()`) that follows a `stop()`.
  - **`setDate()` before `start()` returns `E_NOT_MOUNTED`** and sets nothing. Before, it wrote
    the date straight into the driver. Call `setDate()` after `start()` or `mount()`.
  - **`setDate()` is a queued command.** It can wait behind other cogs' commands, and the time it
    sets is still exactly the time of the call. From a cog whose own async operation is
    outstanding it returns `E_ASYNC_BUSY`; before, it returned at once and never refused.
    Collect or cancel the async operation first.
  - **`getDate()` is a queued request too.** The worker answers it with the time of the moment
    it serves it, so it waits behind other cogs' calls and behind the command the worker is
    running: during a long command it returns when that command ends. From a cog whose own async
    operation is outstanding it is refused (all six values 0, `ERROR()` `E_ASYNC_BUSY`), and it
    now writes `ERROR()` like every request (`E_NOT_MOUNTED` outside a session, where it still
    returns the mount default). Before, it returned at once and left `ERROR()` untouched.
  - **The demo shell's `date` command** sets the clock for the current driver session only.
    `format`, `audit` and `fsck` stop the driver when no volume is mounted (with one mounted they
    unmount, which keeps the session), and `card` and `bench` stop it only when they started it,
    that is, when no volume was mounted on entry. A stop ends the date: the clock then reads the
    mount default until `date` is entered again.
  `getDate()` outside a session (before the first `start()`, after `stop()`) and before the first
  `mount()` or `setDate()` of one reads the mount default; before, it read a zero stamp until the
  first mount. `getDate()` changes its wording (it reads the mount default outside a session)
  and not its range: 1980-01-01 to 2107-12-31, clamped at the top, in 2-second units.
- **The idle worker sleeps.** With no calls the worker cog stalls on its own attention flag
  instead of polling its queue: every call wakes it, and otherwise it wakes about once a second
  (`IDLE_WAKE_MS`) for the clock's reading, a `clkfreq` change made while idle, the sweep of
  stopped cogs and the orphan check, and at the idle flush's deadline while a flush is owed. The
  idle driver now executes about 0.003 % of the time. Three user-visible windows are now about a
  second instead of about a millisecond: a program that stops a cog and starts another on its
  id while the driver is idle can find the stopped program's per-cog state (see
  `changeDirectory()`), a reused id stays refused for that long after a cog died inside its
  append, and an unannounced `clkset()` is counted at the old rate until the worker's next timed
  wake (a lower clock leaves the clock slow by up to `IDLE_WAKE_MS x (f_old / f_new - 1)`: 2.2 s
  for 320 to 100 MHz; a higher clock fast by under a second). The driver consumes the attention
  flag of a cog that waits inside a call, and a `COGATN` sent to the worker only wakes it early.
  Removed (`SD_INCLUDE_DEBUG`): `debugClockMaxGapMs()`, `debugClockGapOverruns()` and
  `debugClockGapReset()`, which bounded the interval between counts of a clock that no longer
  counts.
- **`closeFileHandle()` now reports a failed directory-entry write.** The per-handle record of
  the first failure, which a close returns when nothing in the close itself fails, was kept
  only for the write of a data sector. A failed read or write of the file's directory entry
  during `syncHandle()`, `syncAllHandles()`, `sync()` or the idle flush (a retry of a stale
  entry included) was returned to that call but not kept, so a later sync that landed the entry
  let `closeFileHandle()` return `SUCCESS` to a caller who had ignored the failure. The entry's
  failures are now kept the same way the data's are: the first one stays, a later success does
  not erase it, and the close that releases the handle returns it. The record is cleared only
  when the handle is released, and a close that itself fails leaves it as it was. The
  documentation of `closeFileHandle()`, `syncHandle()` and `handleError()` now states what is
  kept and when it is cleared, and `writeHandle()`, `syncHandle()`, `syncAllHandles()`,
  `closeFileHandle()`, `createFileNew()` and `openFileWrite()` state what each puts on the
  card and what each leaves alone.
- **`stop()` now hands the card back idle.** It left the card as its last command left it,
  with no clock after the last chip-select rise. One user reported, with a different driver,
  that some cards would not boot the P2 after a reset until the card had been put idle at
  dismount (`CMD0`, deselect, 16 clocks); this driver now does the same. After the CRC restore
  and before the worker cog stops, `stop()` has the worker send `CMD0`, raise chip select, clock
  16 times with chip select and MOSI high, and clear the SCK, MOSI and MISO smart-pin modes.
  If the card is still busy at the write ceiling it is sent nothing more, no `CMD0` (the SD
  specification says `CMD0` ends programming), and is left to its power cycle. A card that
  does not answer costs the busy ceiling plus the 1 s command timeout: the `CMD59(0)` and the
  hand-back run on the worker as part of its `stop()` command and are bounded by those card
  timeouts. None of this changes what `stop()` returns. `unmount()` is unchanged. A reset without
  `stop()` still skips this. See the migration guide, section 17.
- **A full directory now grows when a create needs room, instead of refusing every create
  for good.** The driver added a cluster to a directory only when a create took its last
  free slot. If that growth could not happen then (the volume had no free cluster, or the
  directory was at its size limit), or if a PC had filled the directory, every later create,
  `newDirectory()` and `moveFile()` into it returned `E_DIR_FULL` for ever, even after space
  was freed. A create that finds no free slot and the directory's chain at its end now adds
  a zeroed cluster after the last one and places the entry in its first slot; the root
  directory grows the same way, including for the label entry `setVolumeLabel()` creates. `E_DIR_FULL` now means only that the directory is at its
  size limit of 65,536 entries, and a full directory that needs a cluster on a volume that has
  none returns the new answer `E_DISK_FULL`, which freeing space cures. The new cluster is
  allocated unlinked, zeroed, and only then linked from the directory's last cluster, so a
  power loss never leaves a directory chained into a cluster of old data; a failed growth is
  undone where the card allows, and a card error returns its own code. A create that fails after
  the directory grew leaves it one empty cluster longer, with a valid chain. See the migration guide, section 16.
- **A read or write past the card's end is refused at once, on every card.** The driver
  sent such a request to the card and relied on the card to refuse it. Cards do that in
  different ways, and one card we test simply stays silent, so the caller waited up to a
  second and got `E_TIMEOUT`, the same answer a dead card gives. The driver now reads the
  card's size from its CSD at init and refuses any read or write that reaches past the end
  before anything is sent to the card: a raw call returns `E_INVALID_PARAM` (-94), and a
  filesystem operation whose chain or geometry names such a sector returns `E_BAD_CHAIN`. A
  multi-sector range that crosses the end is refused whole, and a refused write does not
  mark the volume in use. A multi-sector read that ends exactly on the card's last sector
  no longer fails when the card flags OUT_OF_RANGE afterwards; the SD specification says
  that flag is to be ignored there.
- **Files of 2 GB and over now work, up to 4 GB − 256 bytes.** FAT32 stores a file's
  size as an unsigned 32-bit number, but the driver compared and divided sizes and
  positions as signed ones, where every value of 2 GB or more is negative. A file of
  2 GB or more read as empty, a write could not grow a file's size past 2 GB, a seek in
  such a file was refused below 2 GB and landed in the file's first cluster at 2 GB and
  over, appending to such a file wrote the new bytes over its first sector, and
  `createFileContiguous()` reserved a single cluster when asked for 2 GB or more. Nothing stopped a file at the FAT32 limit either, so a write could run
  its position past 4 GB and wrap. Every size and position is now unsigned, and a file
  stops at the new `MAX_FILE_SIZE` (`$FFFF_FF00`, 4 GB − 256). A write that would pass it
  writes the bytes that fit and stops, with `handleError()` reporting the new
  `E_FILE_TOO_LARGE` (-50); an open of a file whose entry says it is larger, and a
  `createFileContiguous()` asked for more, are refused with the same code. The top 255
  values are kept for error codes, so a size or position never looks like one; the new
  `isHandleError()` tells them apart (see Breaking Changes).

- **`mount()` refuses a card whose master boot record has no `$55`,`$AA` signature.** It read
  the partition entry from sector 0 whatever the two bytes at 510 and 511 held, and went on to
  the boot sector that entry named. It now checks the signature first and returns
  `E_NOT_FAT32`, the same code it returns for a partition type it does not use. Cards the
  driver's format path writes carry the signature and mount as before.

- **`mount()` refuses a volume with fewer than 65,525 data clusters.** A card formatted FAT32
  whose boot sector describes fewer clusters than that mounted, but other systems decide the
  type from the cluster count alone and read such a volume as FAT16, so they misread what the
  driver wrote. `mount()` now returns `E_NOT_FAT32` for it, and `SD_FAT32_fsck` and
  `SD_FAT32_audit` report it as damage (`STATUS: ERRORS REMAIN`) before any pass and write
  nothing. A card larger than 32.5 MB formatted by a tool that follows the specification's
  cluster-size table is unaffected.

- **Appending to a reopened file no longer overwrites its last 512 bytes.** When a file
  whose size was an exact multiple of 512 bytes was opened with `openFileWrite()` and
  written to, the new bytes were written over the file's last 512 bytes instead of after
  them, while the size still grew as if they had been added. Appending in the same session
  that wrote the file was not affected, which is why the damage could go unnoticed until
  the file was read back. An append now starts after the last byte whatever the size. A
  file whose cluster chain is shorter than its directory entry says is now refused by
  `openFileWrite()` with `E_BAD_CHAIN`, rather than opened for an append that would write
  outside the file.

- **`seekHandle()` to the end of a file that fills whole clusters now succeeds.** Seeking
  to a file's exact size is legal, but on a file whose size was an exact number of clusters
  it returned `E_END_OF_FILE`. It now succeeds, and a write there appends.

- **A short seek no longer leaves a handle reading or writing the wrong sector.** A seek to
  a position in the same 512-byte block as the current one only moved the position. When
  either position fell exactly on a 512-byte boundary, that could leave the handle on the
  neighbouring sector: after reading or writing exactly up to a boundary, a seek a few bytes
  further on read the previous sector's bytes and wrote over them, and a seek back to the
  start of the current sector sent the next read or write to the sector after it. Such
  seeks now place the handle from scratch.

- **Retrying a write or read after a failed step to the next cluster no longer touches
  another file's data.** When a write or read reached the end of a cluster and could not
  move on to the next one, for example because the card was full or the allocation-table
  read failed, the handle was left pointing at the sector just past its cluster, which
  can belong to another file. A later write retried there wrote into that sector, and a
  read returned its bytes. The handle is now left exactly where it was, so a retry tries
  the step again.

- **A close that failed no longer throws away the data it could not write.** When
  `closeFileHandle()` could not write a handle's buffered bytes or its directory entry, it
  returned the error but released the handle anyway, and the unwritten bytes went with it.
  The documentation said a later close could retry; no later close could, because the
  handle was gone. A failed close now keeps the handle open with its data, so closing it
  again once the fault has cleared writes everything (see Breaking Changes).

- **Renaming or moving a file that has an open handle is now refused.** `deleteFile()`
  already refused a file with an open handle, but `rename()` and `moveFile()` went ahead. A
  handle remembers where its file's directory entry is, so after a move the handle's next
  sync or close wrote the file's size into the slot the file had left, and the file's real
  entry kept a stale size. Both now return `E_FILE_OPEN` (-47) when any read or write handle
  has the file open, and leave it unchanged; `rename()` also refuses a directory that
  `openDirectory()` has open (see Breaking Changes).

- **Deleting a directory that is open, or is a cog's working directory, is now refused.**
  `deleteFile()` freed the clusters of an empty directory that a directory handle had open
  or that a cog had made its current directory, so the handle read, and the cog's next
  create wrote an entry into, clusters the FAT called free. It now returns `E_FILE_OPEN`
  (-47) and leaves the directory, before the emptiness check; a directory that holds another
  cog's working directory is not empty and still returns `E_DIR_NOT_EMPTY`. A cog that has
  stopped no longer counts (see Breaking Changes).

- **A reader now sees a writer's file grow.** A read handle took the file's size once, at
  open, and kept it, so a handle reading a file that another handle was appending to never
  saw the new bytes, even after the writer had synced them: it reached end of file at the
  old size. A read handle now takes the size a writer on the same file publishes with
  `syncHandle()`, `sync()`, the background flush or `closeFileHandle()`. It still sees
  nothing the writer has not flushed, and its position never moves on its own.

- **A reader that stopped on a 512-byte boundary no longer reads the same block twice.**
  When a read handle had read exactly up to a multiple of 512 bytes, and another handle
  then rewrote the 512 bytes just before that position, the reader's next read returned
  those bytes again, as if they came after themselves, instead of the bytes that do. A
  reader that stops at the end of what a writer has published, while the writer goes back
  and rewrites, meets exactly this. A handle holding a block that another handle writes now
  takes the new bytes and keeps its place, so its next read continues from where it was.
  When the other handle's write fails instead, the reader reloads that block from the card
  and likewise keeps its place.

- **fsck and audit now handle large files and large cards.** `SD_FAT32_fsck` and
  `SD_FAT32_audit` printed file sizes of 2 GB and over as negative numbers, and would have
  done the same for sector counts on a card of 1 TB or more. They also reported "Chain too
  long" for the valid chain of a file near 4 GB on a card with small clusters (2 KB or
  less), because a chain was capped at two million clusters; the cap is now the volume's own
  cluster count, which no valid chain can exceed. The card and volume arithmetic, and the
  MBR and VBR size checks, are now unsigned, so a volume of 1 TB or more is measured and
  checked correctly. A file whose directory entry names a start cluster outside the volume
  is now reported as an error, as a directory's already was, rather than passed over. The
  string formatter gains a `%u` (unsigned decimal) conversion for these numbers.

- **fsck and audit no longer read past the FAT on a boot sector with corrupt sizes.**
  A boot sector claiming more clusters than its FAT has cells for is now reported as an
  error and measured at the FAT's size. A FAT size larger than any FAT32 table can have is
  reported and ends the check at the boot sector.

- **Directory entries beyond the first 4 GiB of a card are written to the right sector.**
  An entry's position was kept as a byte address, which wraps at 4 GiB (sector 8,388,608).
  On a card over 4 GB, a file or directory created in a directory located past that point
  had its entry written to, and later looked up and deleted at, the wrong sector. An entry
  is now kept as a sector and an offset. Cards of 4 GB or less were unaffected.

- **Creating into the last free slot of a directory cluster no longer cuts off the clusters
  after it.** After deletions, the first free slot can be the last one of a cluster that
  is not the directory's last. The directory was extended from that cluster, so the
  clusters after it, and every entry in them, dropped out of the directory. One test now
  decides whether a directory must grow, for `createFileNew()`, `newDirectory()` and
  `createFileContiguous()` alike. A directory extension whose new cluster cannot be zeroed
  is undone, and the create returns the zeroing's error.

- **A new directory's `..` names its parent's first cluster (0 for the root).** In a
  parent that spans several clusters, a directory created beyond its first cluster got a
  `..` naming the cluster it sat in, so `changeDirectory("..")` landed part-way through the
  parent and showed only some of its entries.

- **A volume whose root directory is not at cluster 2 is read from its own root.** FAT32
  lets the boot sector name any cluster as the root's first, and a utility moving the root
  off a bad cluster 2 does exactly that. The driver read cluster 2 as the root regardless,
  so it listed, created and found files in the wrong place. The root is now taken from the
  boot sector, and such a volume mounts and works like any other. Volumes with the root at
  cluster 2, the usual layout, were unaffected.

- **A directory that cannot be read now reports its own error.** Looking up a name,
  `deleteFile()` checking that a directory is empty, and `moveFile()` returned
  `E_IO_ERROR` or `E_FILE_NOT_FOUND` whatever failed. They now return the read's code,
  such as `E_CRC_ERROR` or `E_TIMEOUT`, and `moveFile()` leaves the file where it was.

- **A cluster link the volume cannot have is refused wherever a chain is followed.** A
  FAT link of 0, 1, the bad-cluster mark, or past the volume's last cluster was followed
  by reads, seeks, writes and deletes. On a corrupt FAT that could serve a FAT or foreign
  sector as file data, or free another file's clusters. Every chain walk now returns
  `E_BAD_CHAIN`. So do `openFileRead()`, `openFileWrite()`, `changeDirectory()` and
  `openDirectory()` on an entry whose first cluster is invalid. A corrupt file entry can
  still be deleted or renamed; a corrupt directory cannot, and is left for fsck.

- **`freeSpace()` and the allocator stay inside the volume.** A FAT usually has more
  cells than the volume has clusters. `freeSpace()` counted the spare cells as free, and
  the allocator could hand one out, naming a sector beyond the volume's data. Mount now
  works out the volume's real cluster count (`debugGetTotalClusters()` reports it), and
  both stop at its last cluster.

- **Sector numbers of 2^31 and above compare correctly.** The comparisons behind the sector
  caches and their invalidation treated sector numbers as signed, so they went wrong on a
  card of 1 TB or more. They are unsigned throughout. Fixed by inspection, not tested on
  a card of 1 TB or more: no card we own reaches sector 2^31, and one test hook,
  `testInvalidateCacheRange()` (`SD_INCLUDE_TEST_HOOKS`), covers the cache comparisons.

- **The demo shell and the utilities print sizes of 2 GB and over correctly.** `dir`,
  `type`, `hexdump`, `copy`, `stats`, `SD_format_card` and `SD_card_identify` printed
  file sizes, byte counts and card sizes of 2 GB and over as negative or too small. The
  shell's `dir` now totals file sizes in kilobytes, since a directory's files can add up
  past 4 GB. The demo shell's formatter gains `%u`, as the string formatter did.

- **A negative count no longer reads as end of file.** `readHandle()` with a negative count
  returned 0, the value a read loop stops on at end of file, and `writeHandle()` returned 0
  as though nothing had been asked for. Both now return `E_INVALID_PARAM` (-94), transfer
  nothing and leave the position unchanged; so do `startReadHandle()` and
  `startWriteHandle()`, at `getResult()`. The refusal is not reported again by a later
  `closeFileHandle()` or `unmount()`. A count of 0 still returns 0.

- **A multi-block raw write that failed part-way reported success.** `writeSectorsRaw()`
  writes a run of sectors in one operation. When the card rejected a sector partway
  through the run, the driver returned a count of zero — and `ERROR()`, the method its
  own documentation names for finding out why a write came up short, reported that the
  operation had succeeded. Sectors earlier in the run had already been written to the
  card, so a program recovering from the failure was told an overwritten range was
  untouched, and told the write was fine. `ERROR()` now reports the reason the run
  stopped, distinguishing a rejected data check from a card-reported write error, a
  card that stopped responding, and a card left busy.

- **Compacting a file no longer damages an unrelated file.** `compactFile()` looks
  for a run of free clusters to move a file into, and that search read the first
  512 entries of the allocation table from stale memory instead of from the card.
  On a card whose clusters are small enough that files span several of them — which
  is typical of cards up to a few gigabytes — it could therefore treat clusters
  belonging to another file as free, move data across them, and leave that other
  file pointing at space the card considers unused. The file's own directory entry
  still looked correct, so the damage was silent until the volume was checked, and
  the same fault made the free-space total reported at unmount unreliable.
  Cards formatted with large clusters were unaffected, because a file that fits in
  one cluster is never compacted.

- **A card that fails high-speed verification now reports why.** `attemptHighSpeed()`
  documents that `ERROR()` distinguishes a card that declined the feature from one
  that could not be asked or failed verification. One path did not follow it: when
  the card switched to high speed but the verification read came back with the wrong
  data, the driver fell back correctly but reported no error — so a card whose link
  corrupts data at high speed looked exactly like a card that simply does not offer
  the feature. `ERROR()` now returns `E_IO_ERROR` on that path, as it already did
  for every other high-speed failure.

- **A card can be left unusable by the boot process, and now recovers on its own.**
  On boards where the microSD socket shares pins with the boot flash — including
  the P2 Edge — the boot sequence drives those pins before any user code runs, and
  the two roles do not line up: the pin the card uses for chip-select is the flash
  clock. A card that was in use before the reset can be left mid-transfer by this,
  after which it is streaming rather than listening, and `mount()` reports
  `E_NO_CARD` on a card that is present and healthy. Only removing power cleared
  it.

  The driver now issues a stop-transmission command at the start of card
  initialisation, which returns such a card to a state where it accepts commands.
  This runs on every start, costs one command, and does nothing on a card that is
  already idle.

  The symptom was intermittent and long-standing: it required a card that had been
  used before the reset, and it appeared most readily on marginal or counterfeit
  cards. If you have seen a card work from a cold power-up and fail after
  re-downloading a program, this was why.

- **A read that fails during a file operation now reports what actually went wrong.**
  Reading a file, opening one for writing, deleting one, compacting one, and asking how
  many fragments a file has all read from the card as they go. When one of those reads
  failed, the operation reported a generic `E_IO_ERROR` whatever the cause, so a card
  returning corrupt data looked the same as a card that had stopped responding or one
  that never acknowledged the command. These operations now return the specific code —
  `E_CRC_ERROR` for a failed data check, `E_TIMEOUT` for a card that went quiet — which
  is the difference between a card worth retrying and a card worth replacing.

- **`rename()` and the create methods refuse a name that is not a file name.** A new
  name of `.` or `..`, an empty name, a name ending in `/`, or a name starting with a dot
  returns `E_INVALID_PARAM` (-94) from `rename()`, `createFileNew()`, `newDirectory()` and
  `createFileContiguous()`, and changes nothing. Each was accepted and wrote a directory
  entry with a blank or dot name that could not be found again. Ordinary names, and `..`
  earlier in a path such as `../X`, were unaffected.

- **A directory that fills its last slot on a full volume still accepts the entry.**
  `moveFile()` into a directory whose only free slot was the last one of its last cluster,
  on a volume with no free cluster, returned `E_DISK_FULL` although the slot was usable.
  The entry now takes the slot. The next create into that directory finds it full and needs
  a cluster: it returns `E_DISK_FULL` while the volume has none, and grows the directory
  once a cluster is free (`E_DIR_FULL` only if the directory is at its size limit).

- **`readDirectoryHandle()` keeps returning the end of the directory once it has returned
  it.** A further call after the end read sectors that belong to other files and could
  return their entries as the directory's. Every later call now returns 0 with
  `E_FILE_NOT_FOUND` and reads nothing.

- **`readDirectoryHandle()` no longer skips a sector when a call is retried after a failed
  read, and a cyclic directory chain ends with `E_BAD_CHAIN` across calls.** A call whose
  sector read failed had already stepped the handle on, so the retry started at the next
  sector and the entries of the failed one were never returned. The handle now stays where
  it was and the retry reads that sector. The cap on cluster hops that stops a cyclic chain
  was counted within one call, so a cycle holding live entries returned them on every call
  and never reached it; the handle now counts the hops across calls, and the step past what
  a directory can hold returns 0 with `E_BAD_CHAIN`.

- **A directory extend whose chain-link write fails is undone.** When the link reached
  the first FAT but not its mirror, the directory was left chaining into a cluster that
  was never zeroed, and the two FATs disagreed. The create returns the write's code and
  both FATs end the chain where it was.

- **A reader stopped on a sector boundary reads on past it when another handle's write of
  that sector fails and the driver's re-read of it fails too.** It read the finished sector
  a second time.

- **`rename()` with a trailing `/` in the new name reads only the name.** It read past the
  end of the string; a path in the new name is reduced to its last component.

- **Deleting a file keeps the reserved high 4 bits of its FAT cells.** FAT32 cells are
  28 bits wide and the top four belong to the formatter, but `deleteFile()` and
  `compactFile()` zeroed the whole cell. A volume whose cells carry a nonzero nibble now
  keeps it through a delete.

- **`unmount()`, `sync()` and the idle flush write the FSInfo sector `BPB_FSInfo` names, and
  no other.** They also wrote a second copy at partition sector 7, which on a volume whose
  `BPB_BkBootSec` is 0 (no backup) or not 6 is an unrelated reserved sector. An FSInfo free
  count above the volume's cluster count, or a trail signature other than `$AA550000`, is
  now treated as an unknown count: the driver does not build on it and does not write that
  sector.

- **`setVolumeLabel()` finds a label entry whose attribute byte carries more than the label
  bit, creates the root's label entry when the root has none, and updates the backup boot
  sector's label.** An entry with the archive bit set (`$28`, as other systems write it) was
  not found, so the call left it and `mount()` fell back to the boot-sector label. A full
  root grows by a cluster to hold a new label entry; a root that cannot grow returns
  `E_DIR_FULL` (at its 65,536-entry size limit) or `E_DISK_FULL` (no free cluster), with
  nothing written.

- **`rename()` and writing to a file set the archive bit** in the file's directory entry, as
  creating one already did. A renamed directory keeps its attribute byte.

- **`SD_FAT32_fsck` and `SD_FAT32_audit` follow the boot sector's `BPB_FSInfo` and
  `BPB_BkBootSec`.** They compared and wrote fixed sectors 1, 6 and 7, and wrote a backup
  FSInfo copy that FAT32 does not keep up to date; they now check the FSInfo and backup
  boot sector where the boot sector says, and write no backup FSInfo. A volume with one FAT
  is refused before any pass and nothing is written (fsck used to run pass 4 over its root
  directory), and so is a volume with FAT mirroring disabled (fsck used to free "lost"
  clusters judged from FAT1 and write FAT1's sectors over the live FAT).
  `SD_FAT32_audit` reports the reserved sector count, the FSInfo and
  backup sector numbers and a media byte of `$F0` or `$F8`-`$FF` without failing them, and
  neither tool calls a `FAT[1]` with its clean-shutdown or no-disk-error bit clear damage.

- **`SD_FAT32_fsck` and `SD_FAT32_audit` refuse a boot sector the driver would not mount.**
  Bytes per sector other than 512, a sectors-per-cluster of 0 or not a power of 2, a
  reserved sector count of 0, a filesystem version other than 0:0, a nonzero root entry
  count, 16-bit total sector count or 16-bit FAT size, and a total sector count beyond the
  partition used to be itemized by the audit and then walked anyway, and fsck went on to
  repair the volume from geometry that named the wrong sectors. Each is now reported as a
  failed structural check and an error, and the run stops before any pass with nothing
  written. A volume whose root entry count is nonzero (FAT12/FAT16) is no longer "repaired".

- **`SD_FAT32_fsck` and `SD_FAT32_audit` check a chain that reaches a bad cluster, and each
  subdirectory's `.` and `..`.** A chain whose cluster holds the bad-cluster mark was
  followed no further without a word; it is now an error naming the file, and fsck ends the
  chain at the cluster before it, leaving the bad cluster marked bad. The `.` and `..` entries
  were skipped; now `.` must name the directory's own first cluster and `..` its parent's
  first cluster (0 when the parent is the root), and a directory entry other than `..` with no
  first cluster is an error. These are reported, not repaired.

- **`SD_format_card` writes the whole FAT32 boot record and a normalized volume label.** The
  boot record is three sectors with a copy at the backup boot sector; the formatter wrote the
  boot sector and the FSInfo and their copies but not the third sector (sector 2) or its copy
  (sector 8), so those held whatever the card had before. Both now carry zeros and the boot
  signature. The label was written as given: it is now upper case, cut or padded to 11
  characters, written to the root entry with a first byte of `$E5` as `$05`, and the same
  11 bytes go to the root entry and both boot sectors. An empty label, or one of spaces
  only, means the volume has no label: the root gets no label entry and both boot sectors
  hold `NO NAME`, the value the specification gives a volume without one. A label with a
  character a FAT name may not hold, or one that starts with a space and has other
  characters after it, is refused with nothing written (`formatWithLabel()`
  returns FALSE). The backup boot sector is now a copy of the boot sector, serial number
  included. The cluster-size and cluster-count arithmetic is unsigned, for a card of 1 TB or
  more (fixed by inspection, not tested on such a card).

- **`setVolumeLabel()` holds a label to the rules the formatter does.** A label with a
  character a FAT name may not hold (a value below a space, or `" * + , . / : ; < = > ? [ \ ] |`)
  is refused with `E_INVALID_PARAM` and nothing is read or written; it used to be written
  as given. So is a label that starts with a space and has other characters after it, which
  a directory entry's name may not do. An empty label, or one of spaces only, removes the
  label: the root's label entry is marked deleted (a root with none is left alone) and both
  boot sectors get `NO NAME` (11 bytes, space padded), the value the specification gives a
  volume with no label; it used to be written as 11 spaces. `volumeLabel()` returns
  `NO NAME    ` for it, as it does for a volume that carries no label. A label longer
  than 11 characters is still cut to 11, in the driver and in `formatWithLabel()` alike.

- **`SD_FAT32_fsck` and `SD_FAT32_audit` refuse the partition types the driver's `mount()`
  refuses.** `mount()` finds the volume only through a first partition of type `$0B` or `$0C`
  and returns `E_NOT_FAT32` for any other; fsck and audit walked (and fsck repaired) a volume
  under another type. They now stop before any pass, report the type, count an error and
  write nothing.

- **`isp_format_utility` gains `formatVolume()`.** It takes the volume's size in sectors (0 for
  the whole card, as before); the partition holds that many sectors and the sectors after it
  are not written. A size that leaves fewer than 65,541 clusters is refused with nothing
  written: the specification advises keeping a volume's cluster count at least 16 clear of
  the 65,525 that divides FAT16 from FAT32. `format()` and `formatWithLabel()` hold the same
  limit.

- **The formatter aligns the data area to the cluster size.** The reserved area was always 32
  sectors, so the first data sector fell wherever the two FATs ended. `BPB_RsvdSecCnt` is how
  the specification has a formatter align the data area, so it is now 32 plus the few sectors
  that make the first data sector, counted from the start of the partition and as a card
  sector, a multiple of the cluster size (the partition starts at sector 8192, which is a
  multiple of every cluster size). Readers of the boot sector need no change; code that
  assumed the FATs start at partition + 32 must read `BPB_RsvdSecCnt`. The final driver pass
  widened this to the card's allocation unit: see the entry "The formatter aligns the partition
  and the data area to the card's allocation unit", under Bug Fixes.

- **`createFileContiguous()` no longer leaves a file of size 0 with a cluster.** The
  specification gives an empty file first cluster 0, but the entry written at the create
  named the reserved cluster, and closing the file empty (or removing the card after a sync)
  left that on the media. The entry is now written with first cluster 0 and the reservation
  is held by the handle; the first sync that finds data writes the first cluster and the size
  into the entry together. A file closed, or a volume unmounted, while the file is still empty
  frees the whole reservation in both FATs. A file that has data keeps the clusters reserved
  beyond its size (a chain may be longer than the size needs). Until the first sync with data,
  a card removed leaves the reserved clusters allocated and reached by no entry, which fsck
  reports as a lost chain.

- **`rename()` and `moveFile()` refuse a read-only file with `E_FILE_PROTECTED`.** The
  specification says a read-only file cannot be modified, and both rewrite its entry;
  `openFileWrite()`, `compactFile()` and `deleteFile()` already refused. Nothing is changed.
  Code that renamed or moved a file it had marked read-only must clear the attribute first.

- **`rename()` writes the new short name before it removes the old long name.** It removed
  the long-name entries first, so a failed write of the short name left the file with its old
  name and no long name. The short entry is now written and verified first. If that write
  fails, the file keeps both names. If the short entry lands and marking the long-name entries
  then fails, the file is renamed and `rename()` returns the failing code; the long-name
  entries stay, but their checksum is the old name's, so every reader ignores them.

- **`SD_FAT32_fsck` and `SD_FAT32_audit` tell damage from a legal volume they do not
  handle, and from a layout that only differs from the formatter's.** The verdict used to
  read the error and repair counts alone, a failed itemized check could stand beside
  `STATUS: CLEAN`, and some legal layouts were called errors. A check the specification
  requires (signatures, the fields FAT32 sets to 0, `FAT[0]`, `FAT[1]`, chains, cross-links,
  a file's chain against its size) is damage: `[FAIL]`, counted as an error, and no
  failed check can end in `STATUS: CLEAN`. A legal feature the driver does not support (one
  FAT, FAT mirroring disabled, 1024, 2048 or 4096 bytes per sector) is refused before any
  pass as before, writes nothing, is shown as `[UNSUPPORTED]`, is not an error, and ends in
  `STATUS: UNSUPPORTED`. A legal value that differs from the formatter's (root cluster other
  than 2, hidden sectors other than 0 or the partition start, a media byte other than `$F8`,
  an extended boot signature absent while the serial number, label and type are zero, a
  type string other than `FAT32`) is a `[NOTE]` and changes nothing. An absent
  extended boot signature while one of those fields is set is damage. `getResults()` is
  unchanged; the new `getUnsupportedCount()` reports the refused features.

- **fsck and audit count a chain shorter than its file as damage.** A chain too short for
  the file's size, and a size of 0 with a first cluster, were a warning that never moved the
  verdict (or nothing). Both are now errors. A chain longer than the size needs, with a size
  above 0, is legal and is a note. Neither is repaired: the two can be made to agree only by
  cutting the size or inventing clusters.

- **`fileName()` returns the name as it is stored.** It stopped at the first space, so a
  file stored as `MY FILE TXT` came back as `MY.TXT`, a directory with an extension lost
  it, and a name with no extension came back with a dot and padding (`NAME.   `). Only the
  padding at the end of the 8-character name and of the 3-character extension is dropped:
  `MY FILE.TXT`, `SUB.EXT` for a directory, and `NAME` with no dot when the extension is
  blank.

- **`moveFile()` moves any name that is on the card, and checks the destination for exactly
  that name.** It turned the source's name into text and back, so a name with a space
  inside it was searched for in the destination under a different name (and moved next to
  an entry that already had its name), and a name that an earlier driver stored with a
  character a create now refuses (`A+B.TXT`) was refused with `E_INVALID_PARAM`. The
  entry is now carried by its 11 stored bytes. The moved entry also has the archive bit
  set, as after a `rename()`.

- **`deleteFile()`, `rename()` and `moveFile()` refuse `.` and `..` with `E_INVALID_PARAM`.**
  `deleteFile("..")` marked a directory's link to its parent deleted, and `rename("..", "X")`
  turned it into an ordinary entry with no cluster. Nothing is changed now. `..` earlier in
  a path (`../NAME.TXT`) is still ordinary navigation.

- **`openFileWrite()` refuses a read-only file.** A file whose directory entry has the
  read-only attribute returns `E_FILE_PROTECTED` and nothing is opened; the FAT
  specification says writes to such a file should fail. `compactFile()` refuses it the
  same way, since it moves the file's clusters and rewrites its entry. `openFileRead()`
  still opens it.

- **`openFileRead()` refuses an entry that has a size and no first cluster.** It read
  sector 0, the partition table, as the file's data. It returns `E_BAD_CHAIN`, as the write
  path already did. An empty file (size 0, cluster 0, what a PC writes) still opens.

- **A directory entry other than `..` that names cluster 0 is no longer taken for the
  root.** `changeDirectory()` put the caller in the root, `openDirectory()` listed the
  root, and a path through such an entry created and found files in the root. They return
  `E_BAD_CHAIN` now; only `..` holds 0 (it means the root), and the real root is
  unaffected.

- **A backup boot sector number that is not a reserved sector is no backup, and a boot
  sector without `BS_BootSig` `$29` has no label field.** `BPB_BkBootSec` outside the
  reserved area, equal to the boot sector or the FSInfo sector, is treated as 0 (none):
  `setVolumeLabel()` would otherwise write a label into whatever sector it names. The
  boot sector's label is read, and written by `setVolumeLabel()`, only when `BS_BootSig` is
  `$29`; otherwise the volume label is `NO NAME` until the root names one.

- **A refused `mount()` leaves no volume described.** `sectorsPerCluster()`,
  `clusterBytes()`, the volume label and the debug geometry getters kept the values read
  from the volume that was refused (a root cluster on a free FAT cell, for one); they read
  0 and empty as before any mount.

- **The clock stops at 2107-12-31 23:59:58.** The FAT timestamp holds the years 1980
  to 2107; the live clock carried out of 2107 and wrapped to 1980. `setDate()` has always
  refused years outside that range and still does.

- **`deleteFile()` of an empty file frees no clusters.** A file entry of size 0 owns no
  chain (a zero-length file has first cluster 0), so one that names a cluster is damaged, and
  the cluster may belong to another file. The delete used to free the chain the entry named,
  and the file it belonged to was left naming free clusters that the next allocation could
  take. The entry is marked deleted and no cluster is freed or walked, whatever cluster it
  names (an empty file's delete no longer returns `E_BAD_CHAIN` for it); fsck reclaims the
  chain. A directory has size 0 in its entry and still has its chain walked and freed.
  `deleteFile()` also now documents the codes it can return after the file is gone (a failure
  to remove its long-name entries, including `E_BAD_CHAIN` for a cyclic directory).

- **`seekHandle()` reports a chain shorter than the size as `E_BAD_CHAIN`.** A seek to a
  position inside the file's size, past the end of a chain that ends early, returned
  `E_END_OF_FILE` and did not mark the volume for repair, where `readHandle()` and
  `openFileWrite()` returned `E_BAD_CHAIN` for the same disagreement. It now returns
  `E_BAD_CHAIN` and the volume is marked for repair at unmount. A position above the size is
  still `E_END_OF_FILE`.

- **`fileFragments()` of an empty file returns 0.** A size-0 entry that named a cluster
  returned that chain's fragment count (1 or more), and `isFileContiguous()` returned TRUE for
  an empty file. The documented 0 is returned whatever cluster the entry names, and
  `isFileContiguous()` is FALSE. A directory's chain is still counted. The size is judged
  before the entry's first cluster, so an empty entry that names a cluster the volume does not
  have returns 0 too, not `E_BAD_CHAIN`.

- **A reader opened on a damaged empty entry never serves the cluster the entry named.** A read
  handle opened on a size-0 entry that named a cluster kept that cluster when a writer on the
  same file published its first bytes, and read another file's data as the new file's. A
  reader whose size is 0 is now placed on the first cluster the writer allocated when the
  writer publishes a non-zero size.

- **A create refused for lack of a cluster no longer changes FSInfo.** Growing a full
  directory moved the next-free-cluster hint before it allocated, and left it there when the
  allocation failed, so a create documented to write nothing made the next `sync()`,
  idle flush or `unmount()` rewrite the FSInfo sector. A growth that fails now puts the hint
  back; the free count follows the FAT writes that landed (it is restored when the undo frees
  the cluster again, and a cluster the undo could not free stays counted as in use).

- **`openFileWrite()` refuses a chain that cycles.** The open walked a cyclic chain without
  noticing and placed the append inside the cycle, over the file's own earlier clusters. It now
  walks the file's whole chain, to its end-of-chain mark, and a chain that links back to a
  cluster it has visited anywhere along its length (in the clusters the size spans or in the
  tail beyond them, whatever the cycle's length) or has more clusters than the volume is
  refused with `E_BAD_CHAIN`. The walk reads one FAT cell for each cluster of the chain: the
  open costs one FAT read more than before (the size's last cluster's own cell, which holds the
  link past the size or the end mark) plus one for each cluster of any reservation or damaged
  tail. A file of one cluster or less now has its cluster's cell read at the open, so a
  bad-cluster mark in a one-cluster file's cell refuses the open with `E_BAD_CHAIN`. A chain longer than its size is legal when it ends (a contiguous
  reservation is one) and an append still goes on into it. `readHandle()` and `seekHandle()`
  are bounded by the size, not by the chain: a
  cyclic damaged file serves the cycle's clusters again as later bytes and nothing is
  corrupted; their documentation says so and names fsck. `readHandle()` now documents
  `E_BAD_CHAIN` (a link the volume cannot have, or a chain that ends before the size).

- **A create into the last slot of a directory's cluster refuses a link the volume cannot
  have.** The decision to grow the directory tested only for an end mark, so a last cluster
  whose link was 0, 1, the bad-cluster mark or past the volume was taken for having a
  successor. It is judged by the rule every other chain walk uses and returns `E_BAD_CHAIN`
  with nothing written.

- **Comments and documentation that misdescribed the code were corrected.**
  `allocateCluster()`'s scan ends at the volume's last cluster, not the FAT's end, and a
  chain-link write whose FAT2 mirror alone failed leaves the cluster reachable, not orphaned;
  `freeClusterChain()` writes a FAT sector each time the walk leaves it, not once;
  `readNextSector()` states where `n_sec` stands on each result; `openFileRead()` states
  which first clusters of an empty file it refuses.

- **A block a multi-block write sends and the card refuses on CRC is written again.** A `$0B`
  data response in a `CMD25` transfer used to end the write with `E_CRC_ERROR`. The driver now
  stops the transfer with `CMD12`, writes that block again through `writeSector()` (its three
  attempts), and carries on with the rest of the range in a new multi-block transfer. The call
  returns `SUCCESS` when the block lands; `lastRawSectorCount()` counts the block once and
  `getWriteCRCRetryCount()` counts each re-send. `E_CRC_ERROR` now means the block could not be
  written again, and `lastRawSectorCount()` stops before it. A block answered `$0D` is never
  sent again (`E_WRITE_REJECTED`).

- **A read that gets no start token stops the card's read.** `readSector()` now sends `CMD12`
  when the start-token wait times out, so a card left in the read's data state, which answers
  every later command as illegal, returns to the transfer state. The call still returns
  `E_TIMEOUT`. Only a stop the card does not answer, or one whose busy never ends, feeds the
  `E_CARD_WEDGED` history.

- **Every read the driver gives up on is stopped before the card is deselected.** A read
  abandoned after its command was sent, with its block possibly still coming, now ends with
  `CMD12` (Physical Layer §4.3): a sector read that met a byte that is neither a start token,
  a data error token nor a line held low, one whose start token never came or whose data
  burst was cut short, a multi-block read whose `CMD18` drew no reply, and a register read
  (`CMD6`, CSD, CID, SCR, SD status) that drew no reply or no data. A read the card refused
  (an R1 with an error bit) or answered with a data error token has no block coming, and ends
  with the card deselected and nothing sent. The error code each call returns is unchanged,
  and none of these stops feeds the `E_CARD_WEDGED` history. A single-block or register read
  that meets a line held low keeps its earlier handling and is not sent a stop.

- **Every exit from high-speed mode confirms the card's mode.** After a failed
  `attemptHighSpeed()`, a `setSPISpeed()` out of high speed, and `unmount()`, the driver asks
  the card which mode it is in. A card that does not confirm the default mode is
  re-initialised once (`CMD0` returns it to the default mode, Physical Layer §4.3.10), so the
  host and the card cannot be left on different timing. The mounted volume and open files
  stay in use. A re-initialisation that fails is reported as the call's error.

- **The init no longer flushes for up to 1.31 seconds.** The extended flush clocked the line
  with chip select high and measured nothing. The init now runs a busy check with the card
  selected, only after its first `CMD0` was answered `$00` (the byte a card still programming
  holds the line at), and ends it when the line releases or at 500 ms, the write-busy ceiling
  of an SDXC card. `getLastInitProbe()` reports the microseconds waited, and a `CMD12` reply
  that comes off the byte grid is recorded in `getInitCmdReplies()` (`INIT_CMD12_OFF_GRID`).

- **A card that gives the init's `CMD12` no reply no longer adds a second to the mount.** The
  init sends `CMD12` ahead of `CMD0` to stop a card left streaming a read, and does not act on
  its reply, but it waited up to 1 s for one. Cards that gave none mounted in about 1.2 s
  instead of about 0.2 s. That wait now ends 17 bytes after the frame: one data byte a
  streaming card can still send, then twice NCR, the 8 bytes the SD specification's SPI
  timing table allows between a command and its reply (a table the Simplified Specification
  leaves out). `getInitCmd12Us()` [`SD_INCLUDE_HEALTH`] reports how long
  the init's `CMD12` took.

- **High-Speed read timing is chosen per card at entry.** Cards launch their read data at one
  of two times after the clock edge. `attemptHighSpeed()` now computes three candidate read
  delays from the system clock, verifies each with the delay one system clock either side of
  it, and keeps the first that passes all three; if none passes the card is switched back and
  the call returns `FALSE`. The verify sector is the volume boot sector, which can show a
  misaligned read, and the baseline is read at the default-speed delay. The default-speed rule
  for a half-period of 4 system clocks is unchanged.

- **A contiguous-chain allocation that fails part-way is taken back.** `compactFile()` and
  `createFileContiguous()` used to leave the part of the new run already linked allocated and
  reached by no entry when a FAT write failed. The driver now frees exactly the cells it marked,
  in both FATs, and gives the free count back; if that take-back also fails, the part stays
  allocated, the volume is marked for repair and fsck reports a lost chain.

- **`volumeFlagsAtMount()` is in every build, and reports two more things.** It was behind
  `SD_INCLUDE_HEALTH`. `VF_LABEL_UNREAD` ($04) says the root directory's scan for the volume
  label failed and `volumeLabel()` reports the boot sector's copy; `VF_FSINFO_UNREAD` ($08)
  says the FSInfo sector could not be read, so the free count and the next-free hint are unknown.

- **`reportStackDepth()` is in every build.** Without `SD_INCLUDE_STACK_CHECK` it returns -2
  (no stack instrumentation); v1.7.0 had it only in a `STACK_CHECK` build. -1 still means the
  worker has not run yet.

- **The formatter aligns the partition and the data area to the card's allocation unit.** Both
  start on a boundary B: the card's allocation unit (its SD Status register's AU_SIZE) when that
  is a multiple of the capacity class's boundary, and the class boundary otherwise (4 MB, sector
  8192, up to 32 GB; 16 MB, sector 32,768, above), by padding the reserved sectors; the reserved
  count and the FAT size are solved together. v1.7.0 aligned the partition start only. The
  formatter's cluster sizes are unchanged (4 KB up to 8 GB, 8 KB up to 16 GB, 16 KB up to
  32 GB, 32 KB above), smaller than the SD Association formatter's 32 KB at 8 GB and 32 GB on
  purpose; the build option `FORMAT_SPC_<n>` (n = 1, 2, 4, 8, 16, 32 or 64 sectors per
  cluster) chooses another, and `FORMAT_SPC_64` gives 32 KB.

- **The formatter proves the card's capacity before it writes the layout.** A card whose real
  capacity is smaller than the one it reports can wrap, so that a high sector reads and writes a
  low one, and a format would lay its FATs over its own data area and report success. The
  formatter now saves sector 3, the sector 3 above each power of two from 8,192 that lies below
  the card's last sector, and the card's last sector, writes each a test pattern, reads each back
  and puts the saved contents back; a mismatch refuses the format. It catches a card that wraps
  at a power-of-two size and proves only the sectors it uses.

### Changes

- **A single-sector read sends no CMD13.** A read that fails sends a data error token in place
  of the block, whose four low bits are the same error bits as the status (Physical Layer
  7.3.3.3), so a block whose start token arrived and whose CRC-16 passed is a complete read.
  The status check the specification asks for after a write (7.2.4) stays after every write,
  and the CMD13 after a multi-sector read stays on both of its paths as half of the stop's
  confirmation. Each single-sector read is one transaction shorter. `lastStatusUnverified()` has
  no bit for a single-sector read (see Breaking Changes), and `getStatusChecksSkipped()` no
  longer counts one.
- **The stop of a read finds its reply by the first 0 bit.** A card may send the CMD12 stop's R1
  a few bits after a byte boundary (`$84 $7F` is the R1 `$08` one bit late, `$E1 $1F` three bits
  late). The driver took the byte after the first for the reply and recorded `$7F` or `$1F`; it
  now reads the R1 from the first 0 bit when the byte after one with bit 7 set ends in ones, as
  the Linux MMC SPI driver does. `getLastCMD12R1()` holds the realigned R1 and the capture keeps
  the raw bytes. `getStopReplyShifts()` (`SD_INCLUDE_HEALTH`) returns how many stops were read
  this way since the last init and the last offset in bits. The stop is judged as before: only an
  R1 of exactly `$00` or `$04`, and a status check after it, confirms it.
- **`sync()` is documented as it behaves: it does not mark the volume clean.** `sync()` makes
  the open files' data and directory entries, both FATs and the FSInfo sector durable. The
  volume stays marked in use (FAT[1]'s clean-shutdown bit stays clear once the session has
  written anything) until `unmount()` or `stop()` sets it, so a card pulled after `sync()`
  holds everything `sync()` flushed and mounts with `VF_NOT_CLEAN`. The earlier text called
  `sync()` the full unmount-grade pass; before power-down or card removal call `unmount()`
  (or `stop()`). The code is unchanged. While the driver does not know the free count no FSInfo
  sector is written, except the `$FFFF_FFFF` a session writes when its own FAT changes took a
  known count out of range or changed the FAT under a count the mount distrusted. `sync()` can also return `E_NOT_MOUNTED` and `E_BAD_FSINFO`.
- **`volumeLabel()` is empty after `unmount()` and `stop()`.** It used to keep returning the
  departed card's label until the next `mount()`. It now reads an empty string with no volume
  mounted, as `sectorsPerCluster()` and `clusterBytes()` read 0.
- **A free count from a volume that was not closed cleanly is not trusted, and `freeSpace()`
  repairs it.** `mount()` treats the FSInfo free count as unknown when FAT[1] says the last
  session did not end cleanly (`VF_NOT_CLEAN`) or recorded a disk error (`VF_DISK_ERROR`), as it
  already did for a count above the volume's cluster count. While the count is unknown the
  driver writes no FSInfo sector, except the `$FFFF_FFFF` a session writes when its own FAT
  changes took a known count out of range, or changed the FAT under a count the mount
  distrusted (the card still holds that count, which those changes make wrong); a session
  that neither changes the FAT nor adopts a count with `freeSpace()` writes no FSInfo sector.
  A `freeSpace()` scan that completes now gives the driver the exact count it found, so the
  next `sync()`, idle flush or `unmount()` writes a correct count (even in a session that
  changed no FAT, unless the sector already holds that count and the same next-free hint); a volume whose FSInfo sector failed the mount (a wrong signature, unreadable)
  is not repaired this way, and is never written (so it never reports `E_BAD_FSINFO`; that
  code is for a sector that passed the mount and was changed afterwards). A volume found
  unclean stays flagged until fsck repairs it, because the unmount sets the clean-shutdown bit
  only when it was set at mount: every later session mounts with an unknown count until its
  `freeSpace()` has run. A raw write whose range includes the FSInfo sector makes the next
  update write that sector from the driver's count and hint. The `mount()` text that called a bad FSInfo "rebuilt lazily" described nothing the
  code did and is corrected.
- **The FSInfo sector is written only when something changed.** It used to be rewritten after
  every command burst by the idle flush, and at every `sync()` and `unmount()`, even in a
  session that only read. It is now written only when the free count or the next-free hint
  differs from what the card holds (what `mount()` read, or the driver last wrote), so a
  session that allocates and frees nothing writes no FSInfo. A hint that names no cluster of
  the volume is written as `$FFFF_FFFF` (unknown), and all three signatures (lead, struct and
  trail) are checked before the write; one that is wrong is `E_BAD_FSINFO`, as the lead and
  struct signatures already were.
- **Documentation corrections in `setVolumeLabel()`, `normalizeVolumeLabel()` and
  `clusterBytes()`.** `setVolumeLabel()` cuts a label to 11 characters before it judges the
  characters, writes the backup boot sector only when `BPB_BkBootSec` names a reserved sector
  that reads, ends in `$AA55` and has `BS_BootSig` `$29`, leaves the new label in the root entry
  when the boot sector or its backup then fails (the call returns the error and `volumeLabel()`
  keeps the old label), and can return `E_NOT_MOUNTED`. `clusterBytes()` is a public method for
  sizing writes and buffers to the volume's allocation unit.

- **The characterization knobs moved to their own feature flag, `SD_INCLUDE_INSTRUMENT`.**
  `SD_INCLUDE_DEBUG` previously carried both the diagnostic getters and the tuning
  controls that change how the driver clocks the card — sample edge, streamer phase,
  busy limits, CMD13 policy, the speed ceiling. They are now split by what they do.
  A build with `SD_INCLUDE_DEBUG` still reports everything it reported before and can
  still be shipped; the knobs that alter behaviour need the new flag, which implies
  `SD_INCLUDE_DEBUG` and is included in `SD_INCLUDE_ALL`. The reason for the split is
  that a mis-set phase knob does not raise an error — it corrupts a sector silently, and
  that capability has no place in a shipped product. A program that calls any of the
  `debugSet*` tuning methods, or `setCRCValidation()` or `setForceCmd13()`, needs to add
  `#pragma exportdef SD_INCLUDE_INSTRUMENT`; a program using `SD_INCLUDE_ALL` needs no
  change. A production build no longer compiles the knobs at all, so it also no longer
  carries the branches that read them.

- **The two destructive debug methods moved to `SD_INCLUDE_TEST_HOOKS`.**
  `debugZeroRootSector()` zeroes the first root-directory sector and `debugEraseBlock()`
  erases a region of the card; both were reachable from `SD_INCLUDE_DEBUG`, which is a
  build you may reasonably ship. They now need `SD_INCLUDE_TEST_HOOKS`, the same flag as
  the fault-injection hooks and for the same reason — a shipped product has no business
  being able to ask for either. A program that calls one of them needs to add
  `#pragma exportdef SD_INCLUDE_TEST_HOOKS`; a program using `SD_INCLUDE_ALL` needs no
  change. `eraseBlockSectors()`, which only reports the card's erase-block size, is
  unaffected and remains available in every build.

- **`debugSetPreEdgeThreshold()` was removed.** The auto-mode threshold it set is now a
  fixed constant with the same value it always defaulted to, so the driver behaves
  identically. `debugSetSampleMode(0)` and `debugSetSampleMode(1)` force the sample edge
  directly and are unchanged.

- **Streamer read alignment moved to the centre of its measured passing band.**
  The phase pad the read path uses to sample MISO previously sat at the band's
  lower edge, which is where cards with slow clock-to-output timing, and sockets
  with longer wiring, ran out of margin first. Cards that were marginal on an
  external adapter socket, or at elevated clocks, now sit in the middle of the
  window on both sockets.

- **`setSPISpeed()` is bounded at the card's declared maximum**, itself capped at
  the SD SPI-mode 25 MHz, and lifted to 50 MHz only while verified high-speed mode
  is active. Requests above the bound return the clamped frequency rather than the
  request. Above-spec operation was measured producing silent whole-sector write
  corruption on some cards, and is now reserved for characterization tools via
  `debugSetOverspeedAllowed()` under `SD_INCLUDE_INSTRUMENT`.

- **Every card now receives a calculated CRC with written data.** Cards that report a
  placeholder data CRC — the ones `cardWarnings()` flags as `CW_NO_DATA_CRC`, chiefly
  older SDSC and counterfeit media — were sent two idle `$FF` bytes in the CRC slot of
  every data block instead of the value computed from that block. They now receive the
  same calculated CRC as every other card. Nothing changes for cards that were not
  flagged, and no application change is needed.

- **`debugSetKeepCsOnBusyTimeout()` and `debugGetKeepCsOnBusyTimeout()` were removed.**
  They chose whether the driver leaves the card selected when a write's busy wait
  reaches its ceiling, instead of deselecting it. Measurement settled that question —
  the next command is rejected either way — so the driver always deselects, which is
  what it did with these methods at their default. A program that called either one
  needs the call deleted; both were available only under `SD_INCLUDE_INSTRUMENT`.

### Bug Fixes

- **Every command now carries its own CRC.** The driver sent one particular
  command's CRC byte — CMD8's — on every command it issued except CMD0. Cards
  ignore that field in SPI mode unless the host turns checking on with CMD59,
  which no release before this one did, so no card has rejected a command because
  of it.
  It matters in one situation: a card left with command CRC checking enabled by
  whatever ran before this driver — a bootloader, or another driver sharing the
  board — rejects every command whose CRC is wrong, and it reports the rejection
  in a status bit the driver treats as stale rather than as an error, so the
  failure would have surfaced as unexplained I/O errors rather than as a CRC
  problem. Each command frame now carries the CRC computed for that command and
  that argument.

- **Leaving high-speed mode no longer strands the card.** The CMD6 high-speed
  switch is sticky at the card: a host that lowered its clock without switching the
  card back left the two running on different timings, and every subsequent
  operation failed with `E_IO_ERROR` until the card was re-initialised. All four
  ways out of high-speed mode — a failed switch, a failed verification, a later
  `setSPISpeed()`, and `unmount()` — now switch the card back.

- **`unmount()` returns the card in default speed mode**, rather than handing the
  next user a card in a mode they never asked for.

- **A multi-block transfer that times out no longer leaves the card mid-stream.** The
  multi-block paths behind `readSectorsRaw()` and `writeSectorsRaw()` deselected the card
  before sending the stop sequence on a streamer expiry, so the stop was clocked with the
  card no longer selected and the card stayed mid-transfer; the next command could then
  meet live data instead of a response. The card is now kept selected through the stop
  sequence, matching the SD specification's own stop procedure.

- **`checkStackGuard()` now always reports a detected overflow.** A worker-stack overflow
  is diagnosed by printing the corrupted bytes, the end marker and the guard values; that
  report was previously gated by the driver's debug mask and, in a shipped build (which
  defaults the mask off), never appeared. The report now always prints on a detected
  violation, in every build.

- **The worker cog's stack headroom was raised**, lowering the chance of a spurious
  `E_STACK_OVERFLOW` under legitimate deep call chains.

- **A name that starts with the byte `$E5` is no longer lost.** It was stored with `$E5` in
  its first byte, which marks a free entry, so the file dropped out of listings, could not be
  opened, and kept its clusters allocated after a delete. The first byte is now stored as
  `$05`, as FAT32 specifies, and `fileName()` returns `$E5` again. A volume label that
  starts with `$E5` is stored the same way, and `volumeLabel()` returns it unchanged.

- **A name that is not an 8.3 name finds nothing, instead of the entry it begins like.**
  `openFileRead("datalogger01.csv")` opened `DATALOGG.ER0`, because the lookup cut the
  name to 12 characters. `openFileRead()`, `openFileWrite()`, `changeDirectory()`,
  `deleteFile()`, `rename()` and `moveFile()` now return `E_FILE_NOT_FOUND` for it. A file an
  earlier release stored under a name with a character FAT32 forbids is still found by that
  name.

- **`deleteFile()`, `rename()` and `moveFile()` remove a file's long-name entries with its
  short entry.** A file written by a PC has long-name entries immediately before its short
  entry; marking only the short entry deleted left them behind as orphans, for a later file
  to be matched with. Entries whose checksum or numbering do not belong to the file are left
  alone. A directory that holds only orphaned long-name entries is empty, and
  `deleteFile()` removes it where it returned `E_DIR_NOT_EMPTY`.

- **A directory stops growing at 65,536 entries (2 MiB).** FAT32 allows no larger
  directory. The create that would add the cluster past that takes the directory's last slot,
  and the next create returns `E_DIR_FULL`. `setTestMaxDirEntries()` lowers the limit under
  `SD_INCLUDE_TEST_HOOKS`.

### Breaking Changes

- **`SU_READ_SECTOR` is gone.** A single-sector read sends no CMD13, so it has no status check to
  skip and `lastStatusUnverified()` has no bit for it; bit `$01` is not used, and `SU_READ_SECTORS`
  and the write bits keep their values. A program that tests `lastStatusUnverified() &
  sd.SU_READ_SECTOR` no longer compiles: delete the test. A program that read `getLastCMD13()` or
  its capture after a single-sector read sends the check itself with `readCardStatusRaw()`.
- **Methods sit behind the flag that matches what they do, and a program that names its flags
  adds one.** `setCommandCRCChecking()` and `commandCRCChecking()` need `SD_INCLUDE_ADVANCED`
  (they were in every build); `getSPIFrequency()` and `isHighSpeedActive()` need
  `SD_INCLUDE_SPEED`; `getCardMaxSpeed()`, `getManufacturerID()`, `getReadTimeout()`,
  `getWriteTimeout()` and `eraseBlockSectors()` need `SD_INCLUDE_REGISTERS`. `testCMD13()` is now
  `readCardStatusRaw()`. The busy and refusal getters lost their `debug` prefix and need
  `SD_INCLUDE_HEALTH`: `getWriteRefusedCount()`, `getWriteRefusedSector()`,
  `getStatusChecksSkipped()`, `getLastBusyMs()`, `getLastBusyPolls()`, `getLastBusyTimedOut()`,
  `getLastBusyTicks()` and `getLastBusyTicksMs()`. `debugSetWriteTimeout()` is removed; the busy
  ceiling covers the write wait up to 60 s. `getWriteTimeout()` reports the card's write
  timeout as the specification gives it from the CSD (250 ms SDHC, 500 ms SDXC, and for SDSC 100
  times the typical program time or 250 ms, the lower), where v1.7.0 reported 500 ms for SDHC
  and SDXC and at least 250 ms for SDSC. A program that exports
  `SD_INCLUDE_ALL` changes nothing. `DOCs/MIGRATION-GUIDE-v2.0.0.md` section 26 lists each move.
- **The wait records and the recovery counts are written only in a `SD_INCLUDE_HEALTH` build.**
  `getLongestWaitMs()`, `getLastWaitMs()`, `getOverSpecCount()`, `getRecoveryCounts()`,
  `getRecoveryDetail()` and `getLastRecovery()` were written in every build and read only in a
  HEALTH build. `cardState()` is in every build.
- **`E_DIR_FULL` now means only "the directory is at its size limit".** `createFileNew()`,
  `newDirectory()`, `moveFile()` and `setVolumeLabel()` into a directory with no free slot used to return it
  whenever the directory's chain had ended; the directory now grows instead. A caller that
  treated `E_DIR_FULL` as "make room by deleting entries" should expect `E_DISK_FULL` (free
  space) when the volume has no free cluster for the directory, and `E_DIR_FULL` only at
  65,536 entries.
- **`mount()` refuses more malformed boot sectors, with `E_NOT_FAT32`.** A reserved sector
  count of 0, a boot signature other than `$55`,`$AA`, a filesystem version other than 0:0, a
  nonzero root entry count, 16-bit total sector count or 16-bit FAT size, and `BPB_ExtFlags`
  bit 7 set (FAT mirroring disabled, one FAT live) all fail the mount. Volumes written by
  `formatCard()`, Windows, macOS and Linux carry none of these, so a program that mounts
  such a card needs no change; one that mounted a damaged or non-standard volume now gets
  the error code.

- **`writeSectorsRaw()` and `readSectorsRaw()` now return a status, not a count.**
  `SUCCESS` (0) means every sector requested was transferred and validated; any other
  return is the negative error code, the same shape `readHandle()` and `writeHandle()`
  use. **If your program compares either return against the number of sectors requested,
  rewrite it to test against `SUCCESS`/0 instead** — that comparison now fails even on a
  full, successful transfer. The count the return used to carry is still available,
  through the new `lastRawSectorCount()`: it reports how many sectors validated (read) or
  were acknowledged by the card (write) before the transfer stopped — the requested count
  on success, a partial count on failure. A raw write below a mounted volume's boot sector
  is now refused rather than allowed through, returning `E_METADATA_PROTECTED`; use
  `initCardOnly()` or `unmount()` first if that write is intentional.

- **A file or directory handle is now an opaque value, and a closed one stays closed.**
  Handles used to be the number of a slot in the driver's handle pool, 0 to 5 with the
  default six, and closing a handle gave its number straight to the next open. A copy of
  a closed handle — kept by mistake, or held by another cog — then named whichever file
  opened next, and a write or a close through it acted on that file without any error.
  Each handle now also carries a count of how many times its slot has been released, so
  a closed handle is refused with `E_INVALID_HANDLE` by every handle method, even after
  its slot has gone to another open, and so is a handle kept across `unmount()` and the
  next `mount()`. A valid handle is still never negative and every error code still is,
  so `if h < 0` and `if h >= 0` work as before. **If your program uses a handle as an
  array index, or expects it to be smaller than `MAX_OPEN_FILES`, keep your own mapping
  instead** — handle values are now large and should be treated as opaque. Only the sign
  is meaningful.

- **A failed `closeFileHandle()` keeps the handle open, and `unmount()` releases every
  handle.** A close that cannot write the handle's data or directory entry now returns the
  error and leaves the handle valid, with its data, position and size, so a second close
  can land it; a retried close that writes everything returns `SUCCESS` unless an earlier
  failure on the handle is still unreported. **A program that ignores a failed close now
  keeps that slot in use** until it closes the handle again or unmounts, so a pool can run
  out (`E_TOO_MANY_FILES`) where it used to recycle. To tell a kept handle from a released
  one after a failure, `handleError(h)` returns `E_INVALID_HANDLE` only for a released one.
  `unmount()`, and `stop()` through it, now writes every write handle's data and then
  releases every handle, including one whose last write failed — that data is discarded,
  because the card may be swapped once unmounted, and the failure is what `unmount()`
  returns. Handles used to stay marked open until the next `mount()`; now `handleError(h)`
  answers `E_INVALID_HANDLE` as soon as the unmount returns. When every unmount step
  succeeds but a handle still holds an earlier failure (a short write nobody checked),
  `unmount()` returns that failure, as `closeFileHandle()` would have.

- **`fileSizeHandle(h) < 0` and `tellHandle(h) < 0` are no longer error tests.** Both
  return an unsigned value up to `MAX_FILE_SIZE` (4 GB − 256), and every size or position
  of 2 GB or more is negative as a signed long, so a sign test calls a large file a
  failure. An error from either is always a value from -1 to -255, a band no size or
  position can take. **Test the result with the new `isHandleError(value)`**, which
  returns TRUE exactly for that band. Counts from `readHandle()` and `writeHandle()` are
  never larger than the count asked for, so `< 0` remains correct for them.

- **-93 is renamed `E_WRONG_HANDLE_KIND` and now means the wrong kind of handle in either
  direction.** A file method given a directory handle returned `E_NOT_A_DIR_HANDLE` (-93),
  but `readDirectoryHandle()` and `closeDirectoryHandle()` given a file handle returned
  `E_INVALID_HANDLE` (-91), the code for a handle that is not open at all. Both directions
  now return -93, under its new name `E_WRONG_HANDLE_KIND`, and the handle stays open.
  `E_NOT_A_DIR_HANDLE` is kept as an alias with the same value, so existing code compiles
  unchanged. **If your program tests a directory method's result for `E_INVALID_HANDLE` to
  catch a file handle, test for `E_WRONG_HANDLE_KIND` instead.** `writeHandle()` on a
  handle opened for reading is the wrong kind of handle too, and now returns -93 where it
  returned -91; the read handle stays open, as before. **If your program tests a write's
  result for `E_INVALID_HANDLE` to catch a read handle, test for `E_WRONG_HANDLE_KIND`
  instead.** -91 now means exactly one thing: a value that is not a live handle (out of
  range, never issued, closed or stale).

- **`rename()` and `moveFile()` refuse a file that has an open handle.** They return
  `E_FILE_OPEN` (-47), as `deleteFile()` does, where they used to succeed. **A program that
  renames or moves a file it still has open must close the handle first.**

- **`deleteFile()` refuses a directory that is open or is a cog's working directory.** It
  returns `E_FILE_OPEN` (-47) where it used to succeed, for a directory that
  `openDirectory()` has open or that a running cog has made its current directory (the
  caller's own included), empty or not, before `E_DIR_NOT_EMPTY` is considered. **A program
  that deletes a directory it has open, or that it is working in, must close the handle or
  `changeDirectory()` elsewhere first.** The working directory of a cog that has stopped
  does not block the delete.

- **`mount()` refuses a volume whose boot sector does not describe a mountable one.**
  It returns `E_NOT_FAT32` where it used to mount: for a root directory cluster that is
  not a cluster of the volume, or whose allocation-table entry is free, marked bad or links
  outside the volume, a
  total sector count larger than the MBR partition holding the volume, or sector counts
  that leave no data cluster or more clusters than the FAT has cells for. Mounted, a free
  root cluster would be handed to the next file written. **A program that mounted a volume
  like that needs the volume repaired or reformatted; call sites need no change.**

- **`moveFile()` returns `E_NOT_A_DIR` and `E_FILE_EXISTS` where it returned
  `E_FILE_NOT_FOUND`.** `E_NOT_A_DIR` is for a destination that exists and is not a
  directory; `E_FILE_EXISTS` is for a file that is already in the destination folder.
  **A program that tested for `E_FILE_NOT_FOUND` to catch either case must test the new
  codes.** A source or destination folder that is really absent still returns
  `E_FILE_NOT_FOUND`.

- **`isHighSpeedActive()` reports the card's mode, not a clock threshold.** It
  previously answered `TRUE` only at 50 MHz or above. The SPI clock is
  `sysclk / (2 x hp)` with integer `hp`, so most system clocks cannot produce
  exactly 50 MHz — at 350 MHz sysclk high-speed mode runs at 43.75 MHz, and the old
  test answered `FALSE` while the mode was genuinely active. Callers that used it
  as a proxy for "is the clock fast" should read `getSPIFrequency()` instead.

- **A name longer than 8.3, or containing an illegal character, is now refused with
  `E_INVALID_PARAM` instead of being shortened.** `createFileNew()`, `newDirectory()`,
  `createFileContiguous()` and `rename()` stored `datalogger01.csv` as `DATALOGG.ER0` and
  wrote forbidden characters as given. They now refuse a base name of more than 8
  characters, an extension of more than 3, a second dot, a character below `$20` or one of
  `" * + , / : ; < = > ? [ \ ] |`, and a name that starts with a space or a dot. Lower case
  is accepted and stored upper case. **A program that creates files under 8.3 names needs
  no change; one that relied on the cut must pass the 8.3 name it wants.**

- **`createFileNew()` takes no cluster.** A new file's entry names first cluster 0 and
  size 0 until the first write allocates a cluster, as FAT32 requires of a file with no
  data. The create no longer fails on a full volume; the first `writeHandle()` returns
  `E_DISK_FULL` instead. **A program that handled `E_DISK_FULL` from the create must handle
  it from the write.**

### New Features

- **`SD_INCLUDE_ADVANCED` holds the bounded controls a product may ship for an out-of-spec
  card.** `setBusyCeiling()` and `getBusyCeiling()` (2000 to 60000 ms), `setCommandCRCChecking()`
  and `commandCRCChecking()`, and `setCRCValidation()` with a new reading, `crcValidation()`.
  Every value they accept is bounded and documented, the default is the safe one, and a setting
  that gives up a safeguard says what it gives up (a CRC check turned off lets a block damaged on
  the wire through), which is the flag's admission test. `SD_INCLUDE_ALL` includes it, so it enables nine flags, and
  `compiledFeatures()` reports it as `SD_FEAT_ADVANCED` (bit 11; bit 10 stays reserved). `tools/run_regression.sh
  --flags advanced` builds the smoke suite with it alone.
- **`freeSpaceExact()` counts the FAT; `freeSpace()` returns at once.** `freeSpace()` read
  every FAT sector on every call, about ten seconds on a 64 GB card, while the driver already
  kept the answer to write back to the volume. It now returns the count the driver maintains
  (taken from the FSInfo sector at mount and moved by each allocation and release), a hint that
  can be wrong if another system changed the volume. A FAT write that fails makes the count
  unknown (the write may have landed), and the next `freeSpace()` counts the FAT. A completed
  scan replaces the driver's count whether or not it held one.
  `freeSpaceExact()` is the old behaviour: it always counts the FAT. `freeSpace()` still counts
  the FAT while the driver holds no trustworthy count (the volume was not closed cleanly, or its
  FSInfo sector is missing or invalid). See the migration guide, section 22.
- **`lastStatusUnverified()` reports a skipped status check.** On a card whose CMD13 is
  unreliable (`CW_CMD13_UNRELIABLE`) the driver sends no CMD13 after a transfer, and that check
  is the only one the specification names for errors found while programming. The check used to
  report `SUCCESS` as though the card had been asked. It now reports that it did not look, and
  the new accessor returns which transfer kinds (`SU_*` bits) last went unverified. No transfer
  fails because of a skip.
- **A program can now ask the driver which build of it is linked.**
  `compiledFeatures()` returns a bitmask of `SD_FEAT_*` constants — one bit per
  optional feature, reporting what was actually compiled in. It is the companion
  to `driverVersion()`, and it exists because the version alone does not identify
  the build: two drivers at the same version can behave very differently in a
  timed operation, because a build with diagnostics compiles extra work inside
  the intervals being timed.

  It is present in every build, including a core-only one. Asking a build that
  has no optional features returns zero, which is a real answer rather than a
  missing one.

  It also cannot be worked out from the calling program's own settings. The
  driver resolves its own feature implications internally — asking for the
  instrumented build brings in the diagnostic and health features with it — and
  those implications are not visible to the program that requested them. The
  mask is built after they are resolved, so it reports what the driver compiled
  rather than what was asked for.

- **Writes are now checked by the card, and a write the card refuses is sent
  again.** Until now nothing verified the data the driver wrote: the card accepted
  each block without checking the CRC sent with it, so a bit disturbed on the wire
  during a write was stored, and every later read returned it as if it were good.
  The same was true of every command, whose 32-bit argument is the sector address —
  a disturbed bit there addressed the wrong sector, and nothing noticed.

  The card can check both, but only when asked. Mounting now asks every card that
  proves it can: the driver sends one command whose CRC is deliberately wrong and
  sees whether the card objects, and on a card that does it leaves the card's CRC
  checking on. On such a card a corrupted write is refused instead of stored, and
  a write command whose sector address arrived damaged is refused instead of
  writing to the wrong sector; either way the driver sends the write again — up
  to three attempts — before reporting `E_WRITE_REJECTED`. Measured on a card in the test rig: with checking off, a
  block sent with a wrong CRC was stored; with checking on, it was refused and the
  sector kept its previous contents.

  `cardCapabilities()` reports `CC_CRC_SUPPORTED` for a card that objected.
  Checking is left off — as the card powers up — on a card that did not object, on
  one that stopped working when asked (flagged `CW_NO_CMD_CRC`, and the request is
  refused on it afterwards), and on one that returns a placeholder read CRC
  (`CW_NO_DATA_CRC`). It costs one command per mount. `stop()` turns the card's
  checking back off, so the card is handed back as it powered up; a reset or power
  loss without `stop()` leaves it on until the card loses power. `commandCRCChecking()`
  reports whether checking is on; `setCommandCRCChecking()` turns it on or off by
  hand until the next mount; and `getWriteCRCRetryCount()` (`SD_INCLUDE_HEALTH`)
  counts the writes that had to be sent again. A multi-block raw write is not
  retried: a refused block stops it, `writeSectorsRaw()` returns `E_CRC_ERROR`, and
  `lastRawSectorCount()` reports how many sectors landed.

- **The driver can now report its own version.** `driverVersion()` returns the
  major, minor and patch numbers; `driverVersionString()` returns them as
  printable text. Both are available in every build, including a core-only one
  with no feature flags set. Performance figures depend on the driver that
  produced them as much as on the card, so a measurement or a log can now name
  the driver it came from.

- **`setHighSpeedNegotiation(mode)` chooses whether `mount()` negotiates CMD6 high-speed
  mode** (`SD_INCLUDE_SPEED`). `HS_AUTO`, the default, attempts nothing at mount.
  `HS_ALWAYS` makes `mount()` call `attemptHighSpeed()`, and a card that declines still
  mounts at the default clock. `HS_NEVER` also makes `attemptHighSpeed()` return `FALSE`
  without asking the card. Call it before `mount()`; `unmount()` resets it to `HS_AUTO`.
  Any other value returns `E_INVALID_PARAM` and changes nothing. `highSpeedNegotiation()`
  returns the current mode.

- **`debugGetTotalClusters()`** (`SD_INCLUDE_DEBUG`) returns the mounted volume's data
  cluster count; valid cluster numbers run from 2 to that count plus 1.

- **`debugSetOverspeedAllowed()`** and **`debugSetAlignFloorRuleEnabled()`**
  (`SD_INCLUDE_INSTRUMENT`) lift the two production guards described above for
  characterization work. Documented in `DOCs/SPI-PHASE-MARGIN-API.md`. Production
  applications should not call either.

### Documentation

- **`setSPISpeed()` rounds the frequency down, never to the nearest value.** The clock's
  half-period is rounded up to whole system clocks, so SCK never runs above the frequency
  asked for: 25 MHz at a 320 MHz system clock runs at 22.857 MHz. `attemptHighSpeed()`
  likewise reaches the highest frequency at or below 50 MHz that the system clock allows.

- **`SD-CARD-PERFORMANCE.md` section 7 stated that CMD6 High Speed mode "fails on
  all tested cards". That was wrong.** Of four modern cards retested, three
  negotiate high speed and hold it at 43.75 MHz. Sequential reads gain up to 47%.
  Write behaviour at that clock varies by card and is under investigation, so the
  driver still does not negotiate high speed on its own — `attemptHighSpeed()`
  remains opt-in.

- **High speed is opt-in.** The driver never chooses it for you: call `attemptHighSpeed()`, or
  `setHighSpeedNegotiation(HS_ALWAYS)` before `mount()`. Its verification proves the data is
  correct at the high clock. Heat and card wear at that clock were not evaluated.

## [1.7.0] - 2026-08-14

Data-losing file operations are fixed, failures the driver detected but discarded are now reported, and files a PC wrote behave correctly.

### New Features

- `handleError(handle)` reports why the last `readHandle()` or `writeHandle()` on a handle came up short. Both return a byte count, and a partial count is positive, so the read loop the tutorial shows ends the same way at end of file and on a card failure part-way through a file.
- The write path reports `E_NO_CONTIGUOUS_SPACE` when a pre-allocated contiguous reservation runs out, and `E_BAD_CHAIN` when a cluster chain walk lands in the metadata region. Both were previously reported as a zero-byte write.
- `lastFlushError()` and `clearFlushError()` report failures of the automatic idle flush. That flush is started by the worker cog, so a failure had no caller to return to: the data did not reach the card and every later call still reported success.
- `SD_INCLUDE_TEST_HOOKS` builds in fault injection — `setTestFailSector()`, `setTestFailWriteAfter()`, `getTestWriteCallCount()`, `setTestMaxClusters()`, `clearTestErrors()`. Enabled by `SD_INCLUDE_ALL`, and deliberately not by `SD_INCLUDE_DEBUG`.
- `debugSetTxAlignDelay()` and `debugGetTxAlignDelay()` measure write timing margin on an unfamiliar board or card socket. Diagnostic only, gated behind `SD_INCLUDE_DEBUG`; the shipped default needs no adjustment. Documented in `DOCs/SPI-PHASE-MARGIN-API.md`.
- `DOCs/ERROR-HANDLING-GUIDE.md` covers detecting and responding to every error the driver reports. `DOCs/MIGRATION-GUIDE-v1.7.0.md` covers moving from v1.6.x.

### Bug Fixes

- Renaming a file to a full 12-character 8.3 name (`DATALOG1.TXT`) keeps the file usable. The last character of the extension was written over the directory entry's attribute byte, which set the directory and system bits; the file then could not be opened and no longer appeared in listings. Names of 11 characters or fewer were unaffected.
- File operations no longer match the volume-label entry. `rename()` on a dot-less label's name silently relabelled the volume; creating that name failed `E_FILE_EXISTS`, and opening it returned an empty file.
- Seeking a write handle to another sector, and reading through a handle that has unwritten data, both flush that data first. Either one previously discarded it, and after a seek every later flush from that handle was addressed to a sector that does not exist.
- An unreadable directory is no longer indistinguishable from a name that is not there, so a create no longer writes a second entry for a file that already exists.
- A metadata write that fails part-way no longer leaves the filesystem in a state that reports success. Cluster allocation, delete, directory creation, rename and move each check every write and leave the recoverable outcome on the card.
- Appending to an empty file created by a PC works; the first write previously failed `E_BAD_CHAIN` and the file could never be appended.
- `createFileContiguous()` on a name that already exists leaves free space unchanged; the rejected call previously stranded its pre-allocated clusters until an fsck.
- `changeDirectory()` onto an empty file returns `E_NOT_A_DIR` instead of succeeding and silently changing to the root directory.
- FAT entries carrying the reserved high bits — legal on volumes written by other systems — no longer send cluster-chain walks and free-space counts to wrong results.
- Multi-block writes and block erases invalidate the cached copies of the sectors they change, as single-sector writes already did. A later read could return the pre-write contents.
- A read that fails part-way no longer leaves a valid cache entry over the incomplete data, and reading past the end of a cluster chain no longer leaves the previous sector's identity attached to a zero-filled buffer.
- `unmount()` clears the cached sectors and cancels the background flush timer. A bare `unmount()` was followed about 200 ms later by the worker reading and writing FSInfo on a card the caller had finished with.
- Closing a file whose final flush failed no longer records the new size and timestamp in the directory. The entry advertised bytes that never reached the card.
- `mount()` on a corrupted card whose boot record claims zero sectors per cluster fails with `E_NOT_FAT32` instead of hanging the worker cog.
- `writeSectorsRaw()` stores the bytes you gave it. A timing fault in the raw multi-block write path could put the outgoing data one bit out of phase with the clock, so the card stored a corrupted sector and reported success. File operations were never affected — they use a different path. See the upgrade note below.
- `error()` describes the operation that just completed rather than the last failure since boot. Every method that issues a command records its outcome on both exit paths; the pure accessors are exempt so a diagnostic call cannot erase the error being diagnosed.
- `sync()` reports failure, and keeps the pending directory entry so a later sync can still write it. It previously discarded the entry whether or not it reached the card.
- `freeSpace()` returns 0 with an error rather than the partial count from an interrupted FAT scan.
- `stop()` returns the status of its final unmount. It halts the worker cog immediately afterward, so nothing else could report it.
- A worker-cog stack-guard violation reaches `error()` instead of only the debug channel, which the driver ships with disabled.
- `getResult()` and `cancelAsync()` refuse a cog that did not start the operation. They release the API lock as their last act, so such a call released a lock the caller never held.
- The card registers, high-speed negotiation and CMD6 paths report the specific failure instead of a single false. A card that lacks high-speed support is reported as lacking it, not as a failed query.
- A create that grows a directory reports the actual failure; `E_IO_ERROR` from a failed FAT write is no longer reported as `E_DISK_FULL`.
- A blocking call from the cog that owns an in-flight async operation returns `E_ASYNC_BUSY` — from every API, info getters included — instead of deadlocking; a losing concurrent `start*()` gets the same answer promptly instead of blocking for the winner's operation.
- `getResult()` and `cancelAsync()` report `E_STACK_OVERFLOW` when the worker's stack guard was violated during the operation, as blocking calls already do.
- `setDate()` rejects every out-of-range date or time field with `E_INVALID_PARAM`; negative values were previously accepted.
- `attemptHighSpeed()` detects a failed 50 MHz switch instead of reporting success. Its previous check compared the card against itself and could not fail. Nothing is written to the card at a speed that has not been verified.
- `SD_FAT32_fsck` recovers directory entries stranded past a spurious end-of-directory marker, rewriting the marker as a deleted-entry tombstone so a conforming scan reaches them. It previously freed their cluster chains and left the entries in place pointing at them.
- `SD_FAT32_audit` and `SD_FAT32_fsck` report a card they cannot read instead of reporting `CLEAN`. A failed read previously went unnoticed and the stale buffer contents were validated as if they were real directory or FAT data.
- `SD_card_identify` names Gigastone OEM cards (manufacturer ID `$12`) instead of reporting `Unknown`. `SD_card_characterize` already named them.
- The read/write example no longer null-terminates its buffer at a negative index when a read fails. The demo shell reports a read that failed part-way through `type` and `hexdump` instead of printing a byte count as if the file were complete, reports a `copy` whose writes were refused or short instead of reporting the source size as copied, and distinguishes a card with no free space from a free-space query that failed.

### Upgrade / recovery note

**Ordinary file operations were not affected.** The write-path fault above could only be reached through `writeSectorsRaw()`, the raw multi-block sector API available under `SD_INCLUDE_RAW`. Everything the filesystem does — reading and writing files, directories, timestamps — goes through a different path that was tested clean on the affected releases.

**If your application never calls `writeSectorsRaw()`, there is nothing to check.**

If it does, and the data matters: open a file and look at it. The corruption is not subtle — it makes text unreadable and binary structures obviously malformed. Rewriting an affected file with a v1.7.0 build is enough; the card does not need reformatting. Note that `SD_FAT32_audit` and `SD_FAT32_fsck` cannot find this, and a `CLEAN` result from either says nothing either way — the filesystem structures stay intact and only the contents of data sectors would be wrong.

Reads were never affected.

### Breaking Changes

**Five changes can affect existing code.** Only the first can break a program that
currently works — the rest surface as a different error code than before.

| If your code… | …then |
|---|---|
| ends a read loop **only** on `n == 0` | it will not terminate on a persistent read failure. Change to `n =< 0`. |
| tests `eofHandle()` or `isFileContiguous()` for a negative value | remove the test; both return a boolean now |
| branches on `E_NOT_A_DIR` to mean "no such directory" | test `E_FILE_NOT_FOUND` instead |
| deletes a directory without emptying it, or a file with a handle still open | close/empty first; the delete now refuses |
| matches `unmount()`'s exact error code on a corrupt card | it is now `E_BAD_FSINFO` (-24) |

Nothing else in this release requires a source change.

- **BREAKING**: `readHandle()` and `writeHandle()` return their error code when nothing at all was transferred, so 0 from `readHandle()` now means end of file and nothing else. A read that failed on its first sector previously returned 0, and a file on a failing card was processed as a complete file. A partial transfer still returns the partial count.
- **BREAKING**: `eofHandle()` and `isFileContiguous()` return a boolean only. They previously returned `TRUE`, `FALSE`, or a negative error code — and `TRUE` is -1 in Spin2 while `E_TIMEOUT` is also -1, so there was no correct way to call either. On a failed query `eofHandle()` reports `TRUE` and `isFileContiguous()` reports `FALSE`; `error()` distinguishes.
- **BREAKING**: `changeDirectory()` on a name with no entry returns `E_FILE_NOT_FOUND` (-40). `E_NOT_A_DIR` (-43) now means the name exists and is not a directory; the two conditions previously shared it.
- **BREAKING**: `deleteFile()` refuses two cases it used to accept, and deletes nothing in either. A directory that still contains entries returns `E_DIR_NOT_EMPTY` (-44) — it previously freed only the directory's own chain, leaving every file inside allocated and unreachable until reformat. A file that any handle still has open returns `E_FILE_OPEN` (-47) — the delete previously succeeded, after which the background flush could write that handle's data into a cluster already given to another file. Empty directories before removing them, children before parents; there is no recursive delete.
- **BREAKING**: `unmount()` on a card with invalid FSInfo signatures reports `E_BAD_FSINFO` (-24) rather than `E_IO_ERROR`.

Additive, listed here because they belong with the above:

- New error constants: `E_BAD_FSINFO` (-24), `E_BAD_CHAIN` (-25), `E_STACK_OVERFLOW` (-26), `E_DIR_NOT_EMPTY` (-44), `E_FILE_OPEN` (-47), `E_NO_COG` (-65). `E_NO_COG` replaces `E_NO_LOCK` when `start()` cannot get a cog. `E_FILE_NOT_OPEN` (-45) is documented as reserved; no code path produces it.
- `stop()` and `closeDirectoryHandle()` return a status where they previously returned nothing. Existing calls compile and behave as before.

## [1.6.1] - 2026-07-27

Utility output and build instructions, and one debug method renamed to match what it does.

### Bug Fixes

- `SD_format_card`, `SD_FAT32_audit` and `SD_FAT32_fsck` build with `pnut-ts -d -I ..`, the command their documentation gives. The other three utilities were unaffected.
- `SD_card_identify` and `SD_card_characterize` print the manufacturing date as a date — `2021/09`, `2021-09` — in a fixed-width field that sorts positionally.
- `SD_FAT32_audit` reports each finding as `needs repair:` and states that the card was not modified. `SD_FAT32_fsck` reports the same findings as `repaired:`.
- `SD_format_card` prints its closing success or failure line in full.
- Error messages in the audit, format and benchmark utilities name the operation that failed.

### Breaking Changes

- **BREAKING**: `debugClearRootDir()` is renamed `debugZeroRootSector()` (`SD_INCLUDE_DEBUG`). It zeroes the first root-directory sector and frees no cluster chains, so entries in later sectors become unreachable and their clusters stay allocated. Treat the card as scratch afterwards; `SD_format_card` returns it to a clean state.

### Known Issues

- Maxell NCard 4GB: `formatCard()` does not produce a mountable filesystem on this card. Other cards in the catalog format normally.

## [1.6.0] - 2026-07-25

**Write-path corruption fixes; broader card compatibility; write-error reliability.**

Two data-corruption defects are fixed, both in **rewriting an existing file**. Files created once and written front to back — including data loggers that only append sector-aligned records — were never affected.

### Bug Fixes

- **Reopening a file and overwriting across a cluster boundary** (`openFileWrite()` + `seekHandle()` back into the file, then `writeHandle()`) now follows the file's existing chain. The data past the rewritten region survives instead of being orphaned.
- **Appending to a file whose length isn't a multiple of 512** (`openFileWrite()` + `writeHandle()`) now preserves the bytes already in that final sector instead of zeroing them.
- **Write failures are no longer silent.** A write that fails — full card, failing card, unresponsive card — returns an error instead of reporting success, and the error says what actually went wrong. This covers writing, closing, syncing, unmounting, and deleting.
- **Bulk reads** use the same clock-timing correction as writes, removing a read-reliability difference at some SPI speeds.
- **Remounting from a different binary** no longer fails with a spurious `E_NO_CARD`.
- **A stray write can no longer damage the filesystem's own structures** — `writeHandle()` refuses to write below the data region.

### Upgrade / recovery note

A card written by an earlier release may carry silent damage — but only if you rewrote existing files as described above.

- Run **`SD_FAT32_audit`** (or `SD_FAT32_fsck` to also repair) to find **lost clusters** left by a cross-boundary overwrite. fsck reclaims the space; it cannot restore the file's lost tail content.
- Zeroed leading bytes from a mid-sector append leave **no filesystem footprint — no tool can detect them.** Verify or restore affected files from backup.

### Changes

- **`SD_FAT32_audit` now does the deep scan, read-only.** It performs the same full check as `SD_FAT32_fsck` — including finding lost clusters — but changes nothing. Use `audit` to look, `fsck` to repair. The separate `SD_FAT32_check` tool is removed; `audit` replaces it.

### New Features

- **Cards that report placeholder data checksums now work.** Some counterfeit and marginal SDSC cards previously failed every read. They are detected at mount, flagged in `cardWarnings()` as `CW_NO_DATA_CRC`, and run at a clock speed probed as safe for that card. Cards with real checksums keep strict validation.
- **macOS-formatted cards mount and audit cleanly**, including small (SDSC) cards.
- **`SD_PINS_EXTERNAL` build flag**: use an external SD header (base pins 16–21) instead of the P2 Edge onboard slot.

## [1.5.3] - 2026-05-07

**Timeout handling on SDSC (≤2 GB) cards.**

SDSC cards could fail every read and write at some system clocks: `mount()` succeeded at the slow init speed, then all traffic afterwards reported a timeout. SDHC and SDXC cards were unaffected.

### Bug Fixes

- **SDSC cards no longer report spurious timeouts.** The condition depended on system clock — a card that failed completely at one `_CLKFREQ` could work at another.
- **SDSC cards that legitimately need long write times are honored.** The driver now allows up to 30 seconds for a write where it previously gave up after 1 second, and caps reads at 5 seconds against cards reporting implausible values.

### Field Reports

Found and diagnosed by @macca on a 1GB SanDisk SU01G, including a confirmed fix. Many thanks.

## [1.5.2] - 2026-05-06

**Write-path timing margin; erase-block size getter.**

### Bug Fixes

- **Bulk writes have more clock-timing margin on cards with tight timing**, completing the read-path work from v1.5.1. Both single-block and multi-block writes are covered.
- **`readCID()` works in `SD_INCLUDE_ALL` builds.** Enabling the debug and register features together could shadow it.

### New Features

- **`eraseBlockSectors()`**: the card's erase block size in sectors. Useful for aligning write batching or log rotation to flash erase boundaries — typically 32 (SDSC) or 128 (SDHC/SDXC).

### Diagnostic API (gated by `SD_INCLUDE_DEBUG`, NOT FOR PRODUCTION USE)

- **`debugEraseBlock(start_sector)`**: erase one erase-block-sized region. For tools distinguishing recoverable card flash from failing flash. Production code must not call this — the card erases internally on normal writes, and misuse risks filesystem corruption.

### Documentation

- Card catalog: SanDisk SU01G 1GB SDSC entry, and a new "E" speed rating (SDSC class, ≤12.5 MHz recommended).

## [1.5.1] - 2026-05-05

**Read-path timing margin for marginal cards.**

Older and slower cards could fail intermittently at certain system clocks. No application changes are needed to get the improved behavior; at high system clocks, behavior is byte-identical to prior releases.

### Bug Fixes

- **Reads are more reliable on slower and older cards.** The driver now adapts how it samples data to the system-clock-to-SCK ratio, giving more margin where the bit cell is narrow.
- **Bulk reads start on schedule at low system clocks.** The first clock pulse could arrive late, so the driver began sampling before the card was driving data.
- **SPI works with any pin layout**, not only the default P2 Edge arrangement.
- **`mount()` and `initCardOnly()` report a specific error** when the worker cog fails to start, instead of a generic one.

### New Features

- **`E_BAD_PIN_CONFIG` (-9)**: `mount()` fails early when SCK is more than ±3 pins from MOSI or MISO.

### Diagnostic API (gated by `SD_INCLUDE_DEBUG`, NOT FOR PRODUCTION USE)

For tooling that characterizes cards that misbehave. Production applications must not call these — the driver picks the right values itself — and they may change without notice: `debugSetSampleMode()`, `debugSetPreEdgeThreshold()`, `debugGetEffectiveSampleMode()`, `debugGetCurrentHp()`, `debugSetAlignDelayOffset()`, `debugGetEffectiveAlignDelay()`, and `debugOnClockChange()` (refresh clock-dependent state after a runtime `clkset()`; production guidance remains `unmount()` → `clkset()` → `mount()`).

## [1.5.0] - 2026-04-02

**Stale directory cluster fix, new API, feature flag reorganization.**

### Bug Fixes

- **`newDirectory()`**: a directory created in a recycled cluster no longer inherits stale data — the cluster is zeroed before use.

### New Features

- **`sectorsPerCluster()`**: public getter for the filesystem's cluster size.
- **`SD_INCLUDE_ASYNC` and `SD_INCLUDE_DEFRAG`**: application-level feature flags, both included by `SD_INCLUDE_ALL`.

## [1.4.2] - 2026-03-26

**Audit fix, allocator wrap-around fix, theory doc updated.**

### Bug Fixes

- Audit: Volume label scan searches all root directory entries (not just offset 0)
- `allocateCluster()`: Next-fit scan wraps correctly when `test_max_clusters` limit is active

### Improvements

- Theory of Operations: New sections for cluster allocation, auto-flush, defragmentation, async I/O
- Theory of Operations: Updated feature flags, command opcodes, error codes, and API tables
- Demo shell: Defrag commands enabled via `SD_INCLUDE_DEFRAG`

## [1.4.1] - 2026-03-25

**Defragmentation support, next-fit allocation, contiguous file creation.**

### New Features

- `SD_INCLUDE_DEFRAG`: `fileFragments()`, `isFileContiguous()`, `compactFile()`, `createFileContiguous()` APIs
- `compactFile()` relocates a file's clusters into a contiguous chain with mandatory read-back verification
- `createFileContiguous()` pre-allocates a contiguous cluster chain for guaranteed non-fragmented writes
- FSCK/Audit reports fragmented file count and total fragments in summary output

### Improvements

- `allocateCluster()`: Next-fit scanning reduces fragmentation on sequential writes
- Allocation locality hint (`fsi_nxt_free`) persisted across mount/unmount cycles

### Bug Fixes

- `readSector()`: CRC match counter no longer incremented when CRC validation is disabled
- Disk-full simulation tests: Cluster cleanup between test phases prevents false failures

## [1.4.0] - 2026-03-17

**Worker loop restructure, live timestamps, auto-flush, non-blocking async I/O.**

### New Features

- `setDate()`, `getDate()`: Live clock with 2-second auto-advance for file timestamps
- Auto-flush dirty handles after 200ms idle (zero cost during active I/O)
- `SD_INCLUDE_ASYNC`: Non-blocking file I/O via `startReadHandle()`, `startWriteHandle()`, `isComplete()`, `getResult()`, `cancelAsync()`
- Demo shell: `date` command to show/set driver clock; directory listings show modification timestamps

### Improvements

- Worker cog loop restructured with dedicated clock tick and idle flush slots
- `run_regression.sh`: `--run-only` flag recompiles only stale .bin files (checks source and driver timestamps)

## [1.3.2] - 2026-03-10

**NCO write alignment fix, selective debug channels, controller-specific code removed.**

### Bug Fixes

- `writeSector()`, `writeSectors()`: Streamer write timing corrected for power-of-2 SPI half-period values (hp=4, hp=8) via NCO frequency adjustment
- Controller-specific SPI speed limiting removed; all cards use reported max speed capped at 25 MHz

### Improvements

- Debug output is selectable by subsystem rather than all-or-nothing. `DEBUG_MASK` replaces `DEBUG_DISABLE` as the single control: 0 for production, or set channel bits to see only the traffic you care about — INIT, MOUNT, FILE, DIR, SECTOR, STATUS, IDENT, HSPEED, API, RECOVER. The driver requires `{Spin2_v46}` or later for channel support.

## [1.3.1] - 2026-03-07

**CMD13 STATUS byte fix, reduced driver footprint, updated memory sizing reference.**

### Bug Fixes

- `checkCardStatus()`: STATUS byte errors now detected correctly (was checking uninitialized return variable instead of R2 response)
- `last_cmd13_status`: Diagnostic field now captures the actual STATUS byte from CMD13

### Improvements

- Driver hub footprint reduced through SPI transaction consolidation

### Documentation

- Memory sizing guide updated with current v1.3.x footprint data across all configurations

## [1.3.0] - 2026-03-07

**R1 response parsing fix, CMD12 tolerance, and CMD23 block-count support.**

### Bug Fixes

- R1 response parsing: skip bytes with bit 7 set per SD spec Section 7.3.2.1 (fixes CMD13 false errors on cards with bus artifacts)
- CMD12 tolerance: multi-block reads recover via CS deassert on cards with aggressive read-ahead pipelines

### New Features

- `cardWarnings()`: Bitmask API for init-time capability discoveries
- CMD23 probing: automatic SET_BLOCK_COUNT detection and use when supported in SPI mode

### Improvements

- `recoverToIdle()`: CS deassert recovery per SD spec Section 7.2.2
- `readSectors()`: CMD23 path with auto-stop verification and fallback to CMD12

## [1.2.9] - 2026-03-06

**Prerelease for v1.3.0.** Diagnostic capture for card status reporting, released for field testing. Everything here also ships in v1.3.0 — use that instead.

## [1.2.1] - 2026-03-05

**Audit severity corrections for conditions that are normal on FAT32 media.**

### Improvements

- Audit: Partition type $0B (FAT32 CHS) accepted as valid alongside $0C (FAT32 LBA)
- Audit: Backup FSInfo mismatch downgraded from error to warning (common on FAT32 media)

## [1.2.0] - 2026-03-03

**Consistent error codes across the entire public API, card presence detection, and transport-layer diagnostics.**

### Breaking Changes

- 17 PUB methods now return `SUCCESS` (0) / negative error code instead of `true`/`false`: `mount`, `unmount`, `sync`, `newDirectory`, `changeDirectory`, `deleteFile`, `rename`, `moveFile`, `setVolumeLabel`, `initCardOnly`, `readSectorRaw`, `writeSectorRaw`, `readVBRRaw`, `readCIDRaw`, `readCSDRaw`, `readSCRRaw`, `readSDStatusRaw`
- Code testing `if sd.mount(...)` (truthy = success) must change to `if sd.mount(...) == sd.SUCCESS` -- see [Migration Guide](DOCs/MIGRATION-GUIDE-v1.2.0.md)

### New Features

- `E_NO_CARD` (-8): `mount()` and `initCardOnly()` now detect missing cards using a P2 internal pull-up on MISO and return a specific error code instead of generic `E_INIT_FAILED`
- `setSPISpeed()`: Public API method for setting SPI clock frequency at runtime
- `SD_INCLUDE_STACK_CHECK`: Conditional feature flag for worker cog stack depth measurement

### Improvements

- Transport layer returns specific error codes (`E_TIMEOUT`, `E_CRC_ERROR`, `E_BAD_RESPONSE`, `E_WRITE_REJECTED`, `E_CARD_BUSY`, `E_IO_ERROR`) instead of bare `-1` across `readSector`, `writeSector`, `allocateCluster`, and all SPI wait/response methods
- `writeSector()`: Returns 0/negative error codes instead of boolean, with specific failure reasons for timeout, CRC reject, card busy, and programming errors

### Documentation

- [Migration Guide](DOCs/MIGRATION-GUIDE-v1.2.0.md) for updating v1.0/v1.1 code to v1.2 error-code patterns
- [Card Presence Detection](DOCs/Reference/CARD-PRESENCE-DETECTION.md) reference with electrical analysis and SD spec research
- [Memory Sizing Guide](DOCs/Reference/MEMORY-SIZING-GUIDE.md) for hub RAM planning
- Theory of Operations expanded: card presence detection, card identification and adaptive timing
- Architecture Decision 13: Card presence detection via P2 internal pull-up

## [1.1.0] - 2026-02-28

**FSCK scales to any card size, CRC error injection for fault testing, V1 legacy API removed.**

### Breaking Changes

- V1 legacy API removed (`readFile()`, `writeFile()`, `readDirectory()`, etc.) -- use handle-based API

### New Features

- CRC error injection hooks for hardware-level fault testing (`setTestForceReadError`, `setTestForceWriteError`)
- `readVBRRaw()` available with `SD_INCLUDE_REGISTERS` alone (no longer requires `SD_INCLUDE_RAW`)

### Improvements

- Volume label scan follows full root directory cluster chain
- FAT chain addressing supports cards up to 2 TB
- FSCK full validation works on cards of any size (windowed bitmap for cards >64 GB)
- Cross-compilation support for Spin Tools IDE and flexspin

## [1.0.0] - 2026-02-25

**Initial release.**

### New Features

- FAT32-compliant SD card filesystem for the Parallax Propeller 2
- Smart pin SPI with streamer DMA for hardware-accelerated transfers
- Dedicated worker cog with hardware lock serialization
- Up to 6 simultaneous file and directory handles (configurable)
- Per-cog current working directory for safe multi-cog navigation
- Handle-based file and directory API: open, read, write, seek, enumerate, close
- Directory operations: create, navigate, delete, rename
- Raw sector read/write and multi-sector bulk transfers (CMD18/CMD25)
- Hardware-accelerated CRC-16 on all data transfers
- SDHC and SDXC cards supported; tested with cards up to 128 GB across 9 manufacturers

### Utilities

- FAT32 format with cross-OS compatibility (Windows, macOS, Linux)
- 4-pass filesystem check and repair (fsck)
- Read-only filesystem audit
- Card characterization, SPI speed testing, and performance benchmark
- Interactive terminal shell with DOS and Unix-style commands

### Documentation

- Driver tutorial, theory of operations, card catalog
- SD card performance guide with ranked comparisons

## [0.9.3] - 2026-02-24

### Improvements

- File handle limit increased from 4 to 6 (default)
- writeSector(): Cross-buffer cache coherence verified across all three sector caches
- File and directory creation validates entry address before writing (prevents MBR corruption)
- rename(): 8.3 extension parsing handles mixed-case filenames
- File and directory lookup uses case-insensitive matching
- Demo shell: Line ending and prompt display corrected

### Documentation

- External SD header guide with 8-pin header group reference table

## [0.9.2] - 2026-02-10

### Improvements

- Demo shell: Help text formatted for 80x25 terminal

## [0.9.1] - 2026-02-09

**Initial testing release** -- driver, utilities, demo shell, and 263+ regression tests.

## [0.9.0] - 2026-02-09

**Packaging-only tag.** Release workflow and user-facing documentation; no driver code.

[1.7.0]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.6.1...v1.7.0
[1.6.1]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.6.0...v1.6.1
[1.6.0]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.5.3...v1.6.0
[1.5.3]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.5.2...v1.5.3
[1.5.2]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.5.1...v1.5.2
[1.5.1]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.5.0...v1.5.1
[1.5.0]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.4.2...v1.5.0
[1.4.2]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.4.1...v1.4.2
[1.4.1]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.4.0...v1.4.1
[1.4.0]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.3.2...v1.4.0
[1.3.2]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.3.1...v1.3.2
[1.3.1]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.3.0...v1.3.1
[1.3.0]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.2.9...v1.3.0
[1.2.9]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.2.1...v1.2.9
[1.2.1]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v0.9.3...v1.0.0
[0.9.3]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v0.9.2...v0.9.3
[0.9.2]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v0.9.1...v0.9.2
[0.9.1]: https://github.com/ironsheep/P2-uSD-FAT32-FS/compare/v0.9.0...v0.9.1
[0.9.0]: https://github.com/ironsheep/P2-uSD-FAT32-FS/releases/tag/v0.9.0
