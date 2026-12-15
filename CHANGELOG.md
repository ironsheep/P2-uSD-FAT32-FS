# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.9.1] - 2026-12-14

Cards that stopped responding after a reset now start normally, a card left busy by a write is reported as needing a power cycle, files of 2 GB and over work, and a cog no longer receives another cog's result when several call the driver at once.

### New Features

- `compiledFeatures()` returns a bitmask of `SD_FEAT_*` constants for the features compiled into the build, and `driverVersion()` and `driverVersionString()` report the driver version. All three are in every build.
- `SD_INCLUDE_ADVANCED` holds bounded controls for an out-of-spec card: `setBusyCeiling()` and `getBusyCeiling()` (2000 to 60000 ms), `setCommandCRCChecking()`, `commandCRCChecking()`, `setCRCValidation()` and `crcValidation()`.
- `mount()` turns on CRC checking in a card that proves it enforces it, so a write corrupted on the wire is refused and re-sent, up to three attempts, before `E_WRITE_REJECTED`.
- `cardCapabilities()` reports `CC_CRC_SUPPORTED` for such a card, and `getWriteCRCRetryCount()` (`SD_INCLUDE_HEALTH`) counts re-sent writes. `stop()` turns the card's checking back off.
- `setHighSpeedNegotiation(mode)` (`SD_INCLUDE_SPEED`) sets whether `mount()` negotiates high speed: `HS_AUTO` (default) does not, `HS_ALWAYS` does, and `HS_NEVER` also makes `attemptHighSpeed()` return `FALSE`.
- `lastStatusUnverified()` returns which transfers (`SU_*` bits) skipped their status check on a card with `CW_CMD13_UNRELIABLE`. Those transfers reported plain success.
- `volumeFlagsAtMount()` reports how the volume looked at mount (`VF_NOT_CLEAN`, `VF_DISK_ERROR`, `VF_LABEL_UNREAD`, `VF_FSINFO_UNREAD`) and is in every build.
- `SD_INCLUDE_HEALTH` reads card and link health outside the driver's timed windows, including `getRecoveryCounts()`, `getLongestWaitMs()`, `getLastReplyFault()` and `getLastBusyMs()`.
- `reportStackDepth()` is in every build and returns -2 without `SD_INCLUDE_STACK_CHECK`.
- New error constants: `E_CARD_NEEDS_POWER_CYCLE` (-11), `E_DRIVER_BUSY` (-66), `E_FILE_TOO_LARGE` (-50) and `E_WRONG_HANDLE_KIND` (-93). `E_ASYNC_BUSY` (-95) is defined in every build.
- `formatVolume()` in `isp_format_utility` formats a partition of a given number of sectors and writes nothing after it; a size leaving fewer than 65,541 clusters is refused.
- The `FORMAT_SPC_<n>` build option of the format program sets sectors per cluster (1, 2, 4, 8, 16, 32 or 64) in place of the size-based table.
- `SD_FAT32_fsck` and `SD_FAT32_audit` report a legal volume the driver does not support (one FAT, FAT mirroring disabled, other sector sizes) as `STATUS: UNSUPPORTED` and write nothing.

### Improvements

- A call that leaves the card out of step recovers it and runs once more, keeping the mount and open handles; `getRecoveryCounts()` (`SD_INCLUDE_HEALTH`) counts recoveries.
- `attemptHighSpeed()` chooses its read delay per card: it verifies three candidate delays and keeps the first that passes, or returns `FALSE` and leaves the card at default speed.
- Streamer read alignment sits at the centre of its measured passing band, giving cards with slow clock-to-output timing, and external adapter sockets, margin on both sockets.
- A single-sector read sends no CMD13 once its block arrives with a passing CRC-16, so each is one transaction shorter.
- Card initialisation checks the busy line with the card selected, up to the busy ceiling, rather than clocking with chip select high for up to 1.31 s.
- `sync()`, `unmount()` and the idle flush write the FSInfo sector only when its free count or next-free hint changed; a create refused for lack of a cluster no longer rewrites it.
- `mount()` treats the FSInfo free count of a volume not closed cleanly as unknown, and a completed `freeSpace()` scan writes the exact count back.
- The idle worker cog sleeps instead of polling: each call wakes it, and it wakes about once a second (`IDLE_WAKE_MS`) for housekeeping.

### Bug Fixes

- `stop()` hands the card back idle (`CMD0`, chip select high, 16 clocks) before releasing the pins, so cards that would not start after a reset until put idle start normally.
- `mount()` and `initCardOnly()` send a stop-transmission command before `CMD0`, so a card left streaming by the boot process no longer reports `E_NO_CARD` after a program is re-downloaded.
- A write that leaves the card busy past the busy ceiling makes `mount()` and `initCardOnly()` return `E_CARD_NEEDS_POWER_CYCLE`, not `E_NO_CARD`. Call `unmount()`, remove power from the card, then `mount()`.
- `E_NO_CARD` means no card, or a card that does not respond: a card left busy before the session started also reads it, and needs power removed.
- A healthy card no longer returns a spurious `E_TIMEOUT` once after `start()` when the worker runs in cogs 4 to 7 and the program left cogs 1 to 3 busy.
- A failed `attemptHighSpeed()`, a `setSPISpeed()` out of high speed and `unmount()` switch the card back to default speed and confirm its mode, so later operations no longer fail with `E_IO_ERROR`.
- `attemptHighSpeed()` sets `ERROR()` to `E_IO_ERROR` when the switch succeeds but verification reads wrong data, so that card reads differently from one that declines high speed.
- A card that returns no data CRC and passes no SCK ceiling probe rate mounts at 400 kHz and sets `CW_SPI_UNVALIDATED` in `cardWarnings()`, rather than at a rate nothing validated.
- Cards flagged `CW_NO_DATA_CRC` receive a calculated CRC with every written block, not two idle `$FF` bytes.
- Every command frame carries its own CRC, so a card left with command CRC checking on by a bootloader or another driver no longer rejects each command.
- A command waits out a busy line, up to the busy ceiling, before it is sent, and `getLastReplyFault()` (`SD_INCLUDE_HEALTH`) records unusual card replies.
- A multi-block write whose block the card refuses stops with `CMD12` instead of `$FD`, so some cards no longer stay mid-write and unreachable until power is cycled.
- A block a multi-block write sends and the card refuses on CRC is re-sent through `writeSector()`; `writeSectorsRaw()` returns `E_CRC_ERROR` only when the re-send fails.
- `writeSectorsRaw()` returns `E_IO_ERROR` when the card flags a fault in its status after the last block, and `ERROR()` reports why a run stopped part-way instead of `SUCCESS`.
- A multi-block transfer that times out keeps the card selected through the stop sequence, so the next command no longer meets live data.
- A read the driver abandons with its block possibly still coming (no start token, a cut-short burst, a `CMD18` with no reply) ends with `CMD12` before deselect; return codes are unchanged.
- A read or write past the card's last sector is refused at once (`E_INVALID_PARAM` from raw calls, `E_BAD_CHAIN` from file operations), not after a one-second `E_TIMEOUT`.
- `openFileWrite()` on a file whose size is a multiple of 512 bytes no longer overwrites its last 512 bytes when appending. Appending in the session that wrote the file was unaffected.
- Files of 2 GB and over read, write, seek, append and `createFileContiguous()` correctly up to `MAX_FILE_SIZE` (4 GB - 256); a write past it stops and `handleError()` reports `E_FILE_TOO_LARGE`.
- `compactFile()` no longer treats another file's clusters as free on a card with small clusters, which left that file pointing at unused space.
- A seek within the same 512-byte block, or a retry after a failed step to the next cluster, no longer leaves a handle on a neighbouring sector, possibly another file's.
- `seekHandle()` to a file's exact size succeeds when the size fills whole clusters, and a write there appends.
- A read handle sees a file grow when a writer on it syncs or closes, and keeps its place when the writer rewrites the block it just read.
- `closeFileHandle()` returns a failed directory-entry write even when a later sync landed the entry.
- `createFileContiguous()` writes first cluster 0 for an empty file until its first sync with data, and frees the reservation if the file closes empty.
- A failed FAT write while a directory grows, or while `compactFile()` or `createFileContiguous()` links a run, is undone in both FATs and leaves no unreachable clusters.
- `deleteFile()` and `compactFile()` keep the reserved high 4 bits of FAT cells.
- `deleteFile()` of an empty file frees no clusters, and `fileFragments()` of an empty file returns 0, whatever cluster a damaged entry names.
- Creating into a directory's last free slot no longer cuts off the directory's later clusters when that slot is in a cluster that is not the last.
- On a card over 4 GB, a file or directory created in a directory located past sector 8,388,608 is written, found and deleted at the right sector.
- A volume whose root directory is not at cluster 2 mounts and lists from its own root.
- A directory created beyond its parent's first cluster gets a `..` naming the parent's first cluster, so `changeDirectory("..")` returns to the start of the parent.
- A directory that cannot be read returns the read's own code (`E_CRC_ERROR`, `E_TIMEOUT`) from name lookups, `deleteFile()`, `moveFile()` and file operations, not `E_IO_ERROR` or `E_FILE_NOT_FOUND`.
- `readDirectoryHandle()` keeps returning end of directory once reached, does not skip a sector when retried after a failed read, and ends a cyclic chain with `E_BAD_CHAIN`.
- On a corrupt FAT, a cluster link the volume cannot have returns `E_BAD_CHAIN` from every chain walk, rather than serving or freeing another file's clusters.
- A name starting with byte `$E5` is stored as `$05`, so the file stays in listings, opens, and frees its clusters on delete.
- A name that is not 8.3 finds nothing: `openFileRead("datalogger01.csv")` no longer opens `DATALOGG.ER0`.
- `deleteFile()`, `rename()` and `moveFile()` remove a file's long-name entries with its short entry, and a directory holding only orphaned long-name entries can be deleted.
- `rename()` writes the new short name before removing the old long name, so a failed write leaves the file with both names.
- `rename()`, `moveFile()` and writes set the archive bit, as a create does.
- `moveFile()` moves any name stored on the card and checks the destination for that exact name, including a name with a space.
- A create into a directory's last free slot on a volume with no free cluster still succeeds, and the next create returns `E_DISK_FULL` until space is freed.
- `freeSpace()` and the allocator stop at the volume's last cluster, not the FAT's last cell.
- Sector-cache comparisons are unsigned, so cards of 1 TB or more behave correctly.
- `unmount()`, `sync()` and the idle flush write only the FSInfo sector `BPB_FSInfo` names, and an out-of-range free count or a wrong trail signature is treated as unknown.
- `setVolumeLabel()` finds a label entry with the archive bit set, creates the root's label entry when the root has none, and updates the backup boot sector.
- `setVolumeLabel()` refuses a character FAT forbids, or a leading space before other characters, with `E_INVALID_PARAM`; an empty label removes the label and `volumeLabel()` returns `NO NAME    `.
- `getDate()` and file stamps stay correct through a command that holds the worker for seconds, such as a free-space scan.
- The clock stops at 2107-12-31 23:59:58 instead of wrapping to 1980.
- Several cogs calling the driver at once each get their own results: every cog has its own mailbox slot, `lastRawSectorCount()` and directory-entry copy, and calls are served first come, first served.
- `stop()` is a queued command: earlier calls are answered and later ones get `E_NOT_MOUNTED`. A worker stopped by `COGSTOP` also releases every waiting cog with `E_NOT_MOUNTED`.
- `start()`, the first `mount()` and `initCardOnly()` may be called from any cog at once and launch one worker. A `start()` during a `stop()` waits up to 100 ms, then returns `E_DRIVER_BUSY`.
- Two cogs calling `mount()` at once mount the volume once; the second returns `SUCCESS` and releases no handle.
- A cog stopped inside a driver call, or holding an uncollected async operation, no longer disturbs the next caller or leaves `E_ASYNC_BUSY` for every later async start.
- A stopped cog's working directory is reset to the root within about a second, so a task started later on that cog id does not inherit it.
- `start()` returns `E_NO_COG` at once when every cog is running, and when the worker it launched does not name itself within 100 ms.
- `checkStackGuard()` reports a detected worker-stack overflow in every build, including builds with the debug mask off.
- `SD_FAT32_fsck` and `SD_FAT32_audit` handle files of 2 GB and over and cards of 1 TB or more, and no longer report "Chain too long" for a valid chain near 4 GB.
- `SD_FAT32_fsck` and `SD_FAT32_audit` stop before any pass, writing nothing, on a volume `mount()` would refuse (boot sector sizes, partition type, one FAT, FAT mirroring disabled).
- `SD_FAT32_fsck` and `SD_FAT32_audit` follow `BPB_FSInfo` and `BPB_BkBootSec` instead of fixed sectors 1, 6 and 7, and write no backup FSInfo.
- `SD_FAT32_fsck` and `SD_FAT32_audit` check each subdirectory's `.` and `..` and count a chain that reaches a bad cluster, or ends short of its file, as an error.
- `SD_format_card` writes the whole three-sector boot record and its backup, and a normalised label: upper case, 11 characters, `NO NAME` when empty. A label FAT forbids is refused with nothing written.
- `SD_format_card` aligns the partition and data area to the card's allocation unit and, before writing the layout, refuses a card whose real capacity is smaller than it reports.
- `SD_demo_shell`, `SD_format_card` and `SD_card_identify` print sizes of 2 GB and over correctly, not as negative or too small.

### Breaking Changes

- **BREAKING**: `readSectorsRaw()` and `writeSectorsRaw()` return `SUCCESS` or a negative error code, not a sector count; `lastRawSectorCount()` returns the count. A comparison with the requested count must become a test against `SUCCESS`. A raw write below the boot sector returns `E_METADATA_PROTECTED`. Migration guide sections 1 to 3.
- **BREAKING**: Handles are opaque values that carry a generation count, so a closed or stale handle returns `E_INVALID_HANDLE`. Code using a handle as an array index, or expecting it below `MAX_OPEN_FILES`, must keep its own mapping; `if h < 0` is unchanged. Section 4.
- **BREAKING**: `fileSizeHandle()` and `tellHandle()` return unsigned values up to `MAX_FILE_SIZE`, so a `< 0` error test misreads a file of 2 GB or more. Test with the new `isHandleError(value)`; `< 0` stays correct for `readHandle()` and `writeHandle()`. Section 5.
- **BREAKING**: A failed `closeFileHandle()` keeps the handle open with its data, so a second close can write it; a program that ignores the failure keeps the slot in use. `unmount()` releases every handle, after which `handleError()` returns `E_INVALID_HANDLE`. Section 6.
- **BREAKING**: `E_NOT_A_DIR_HANDLE` is now `E_WRONG_HANDLE_KIND` (-93), the old name kept as an alias. `readDirectoryHandle()` and `closeDirectoryHandle()` on a file handle, and `writeHandle()` on a read handle, return it instead of `E_INVALID_HANDLE`; code testing `E_INVALID_HANDLE` there must test -93. Section 7.
- **BREAKING**: `rename()` and `moveFile()` of a file with an open handle, and `deleteFile()` of a directory that is open or is a running cog's working directory, return `E_FILE_OPEN` (-47). Close the handle, or change directory, first. Section 7.
- **BREAKING**: A negative count to `readHandle()`, `writeHandle()`, `startReadHandle()` or `startWriteHandle()` returns `E_INVALID_PARAM` (-94), not 0, so a read loop no longer takes it for end of file. A count of 0 still returns 0. Section 7.
- **BREAKING**: `mount()` returns `E_NOT_FAT32` for an MBR without `$55`,`$AA`, fewer than 65,525 data clusters, inconsistent boot-sector sizes, an unusable root cluster, or FAT mirroring disabled. Volumes Windows, macOS, Linux and this driver write need no change. Section 8.
- **BREAKING**: `moveFile()` returns `E_NOT_A_DIR` for a destination that is not a directory and `E_FILE_EXISTS` for a name already there, where it returned `E_FILE_NOT_FOUND`. Code that tested `E_FILE_NOT_FOUND` to catch either must test the new codes. Section 13.
- **BREAKING**: `createFileNew()`, `newDirectory()`, `createFileContiguous()` and `rename()` refuse a name longer than 8.3, with a forbidden character, starting with a space or a dot, or ending in `/`, returning `E_INVALID_PARAM` where they shortened it. Code creating 8.3 names needs no change. Section 9.
- **BREAKING**: `createFileNew()` takes no cluster, so it no longer returns `E_DISK_FULL` on a full volume; the first `writeHandle()` does. Code that handled `E_DISK_FULL` from the create must handle it from the write. Section 10.
- **BREAKING**: `openFileWrite()`, `compactFile()`, `rename()` and `moveFile()` return `E_FILE_PROTECTED` for a read-only file, and `deleteFile()`, `rename()` and `moveFile()` of `.` or `..` return `E_INVALID_PARAM`. Code that renamed a read-only file must clear the attribute first. Section 11.
- **BREAKING**: Damaged entries return `E_BAD_CHAIN` instead of reading or freeing other clusters: `openFileRead()` of a size with no cluster, `changeDirectory()` and `openDirectory()` of a non-`..` entry naming cluster 0, `seekHandle()` on a short chain, `openFileWrite()` on a cyclic chain. Sections 12 and 19.
- **BREAKING**: `fileName()` returns a name as stored (`MY FILE.TXT`, a directory's extension kept, no dot without an extension) and no longer stops at the first space. Code that parsed names at the first space must read the whole name. Section 13.
- **BREAKING**: A full directory grows by a cluster when a create needs room, so `E_DIR_FULL` means only the 65,536-entry limit and a volume with no free cluster returns `E_DISK_FULL`. Code that treated `E_DIR_FULL` as "delete entries to make room" must handle `E_DISK_FULL`. Section 16.
- **BREAKING**: `E_CARD_BUSY` is no longer returned: a write whose busy outlasts the busy ceiling (2000 ms by default) returns `E_CARD_NEEDS_POWER_CYCLE` (-11), also named `E_CARD_WEDGED`. Code that tested `E_CARD_BUSY` must test the new code; the constant still compiles. Sections 23 and 25.
- **BREAKING**: `stop()` returns the card hand-back's outcome, `E_CARD_NEEDS_POWER_CYCLE` when the card was not left idle, where it returned the final unmount's status alone. Code that discards the return does not learn that the card needs power removed. Sections 17 and 25.
- **BREAKING**: `readDirectoryHandle()` and `readDirectory()` return the calling cog's own copy of the entry, which `fileName()`, `fileSize()` and `attributes()` read; only a listing, an open or a create sets it. Code that read them after `deleteFile()`, `rename()` or `changeDirectory()` must not. Section 20.
- **BREAKING**: `E_ASYNC_BUSY` is per cog: another cog's async operation never refuses a call or an async start, and `setDate()` and `getDate()` return it from a cog whose own operation is outstanding. Collect or cancel that operation first. Section 20.
- **BREAKING**: The clock belongs to the driver session. `setDate()` before `start()` returns `E_NOT_MOUNTED`, a date does not survive `stop()` and `start()` (the mount default, 2009-01-27 07:00:00, applies), and both date calls are queued. Call `setDate()` after every `start()` or first `mount()`. Section 21.
- **BREAKING**: A `clkfreq` change is followed at the next driver call, or within about a second while the driver is idle, and the clock counts at the old rate until then. Make the change between `unmount()` and `mount()`. Section 21.
- **BREAKING**: `freeSpace()` returns the driver's maintained free count at once, a hint that another system can make wrong; `freeSpaceExact()` counts the FAT, as `freeSpace()` did. Code that needs the measured figure calls `freeSpaceExact()`. Section 22.
- **BREAKING**: `volumeLabel()`, `sectorsPerCluster()` and `clusterBytes()` read empty or 0 after `unmount()`, `stop()` or a refused `mount()`, where `volumeLabel()` kept the departed card's label. Code reading the label after unmount must read it first. Section 18.
- **BREAKING**: `getSPIFrequency()` and `isHighSpeedActive()` need `SD_INCLUDE_SPEED`; `getCardMaxSpeed()`, `getManufacturerID()`, `getReadTimeout()`, `getWriteTimeout()` and `eraseBlockSectors()` need `SD_INCLUDE_REGISTERS`. A program that names its flags adds them; `SD_INCLUDE_ALL` needs no change. Section 26.
- **BREAKING**: `testCMD13()` is now `readCardStatusRaw()` (`SD_INCLUDE_RAW`), and `setCRCValidation()` needs `SD_INCLUDE_ADVANCED`. `getWriteTimeout()` reports the card's own figure from its CSD (250 ms SDHC, 500 ms SDXC), not 500 ms for both. Section 26.
- **BREAKING**: The `debugSet*` tuning methods and `setForceCmd13()` need `SD_INCLUDE_INSTRUMENT`, and `debugSetPreEdgeThreshold()` is removed. `debugZeroRootSector()` and `debugEraseBlock()` need `SD_INCLUDE_TEST_HOOKS`, which `SD_INCLUDE_ALL` does not include.
- **BREAKING**: `setSPISpeed()` returns the clamped frequency: requests above the card's declared maximum (25 MHz, or 50 MHz in verified high speed) run at the bound. Above-spec rates, which corrupted writes on some cards, need `debugSetOverspeedAllowed()` (`SD_INCLUDE_INSTRUMENT`).
- **BREAKING**: `isHighSpeedActive()` reports the card's mode, not a clock of 50 MHz or more. Code that used it to test for a fast clock reads `getSPIFrequency()` instead.
- **BREAKING**: `SD_format_card` aligns the partition and data area to the card's allocation unit, so the reserved area can exceed 32 sectors. Code that assumed a partition at sector 8192 with FATs 32 sectors in must read the MBR and `BPB_RsvdSecCnt`. Section 24.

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
