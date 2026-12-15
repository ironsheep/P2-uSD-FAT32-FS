# Migration Guide -- P2-uSD-FAT32-FS v2.0.0

> **Upgrading to 1.9.1?** 1.9.1 is an early release of 2.0.0, and likely incomplete. Every change
> this guide describes as v2.0.0 is already in 1.9.1, so read it whole before moving to 1.9.1.
> Further driver changes are planned before 2.0.0 itself; this guide will cover them.

If you have code written for v1.7.x, this guide covers what changed in v2.0.0 for the raw
multi-sector calls, for file and directory handles, for file sizes and positions of
2 GB and over, for a failed close and an unmount with handles open, and for three handle
refusals: the wrong kind of handle, renaming or moving an open file, and a negative count.
It also covers the volumes and cluster chains the driver now refuses at `mount()`, open and
`moveFile()`, the names a create or rename now refuses, and the cluster a new file no longer
takes. Sections 11 to 15 cover read-only files, the `.` and `..` entries, entries with no
first cluster, the names `moveFile()` and `fileName()` handle, the backup boot sector and
boot-sector label at mount, and the end of the clock. Section 16 covers a full directory
growing when a create needs room. Section 17 covers `stop()` handing the card back idle.
Section 19 covers damaged chains: an empty file's delete, a seek on a short chain, an empty
file's fragment count, and opening a cyclic chain for writing. Section 20 covers several cogs
calling the driver at once. Section 21 covers the clock: measured from the system counter,
owned by the driver session, and set by a queued `setDate()`. Section 24 covers the last driver
changes: starting the driver from several cogs, a refused block in a multi-block write written
again, the formatter's alignment, `volumeFlagsAtMount()` in every build, and the smaller
changes that followed. Section 26 covers the methods that moved to another flag, the new
`SD_INCLUDE_ADVANCED`, and the methods that were renamed or removed. Section 27 covers the
single-sector read that no longer sends a status check, and the stop reply read from its first
0 bit.

For the full picture of how error reporting now works, see
[ERROR-HANDLING-GUIDE.md](ERROR-HANDLING-GUIDE.md).

**Moving from v1.6.1.** v1.7.0 was tagged but never shipped, so code written for v1.6.1 moves straight to v2.0.0.
Read [MIGRATION-GUIDE-v1.7.0.md](MIGRATION-GUIDE-v1.7.0.md) first, which covers v1.6.x to v1.7.0, then this guide.
A "Before" in this guide describes v1.7.x; where v1.6.1 differed, the v1.7.0 guide says so.

- **High speed needs no change.** It stays opt-in: nothing happens unless you call `attemptHighSpeed()` or set
  `setHighSpeedNegotiation(HS_ALWAYS)` before `mount()`. `attemptHighSpeed()` now verifies the switch and returns
  `FALSE` for a card that fails it; v1.6.1's check could not fail (CHANGELOG, v1.7.0). `unmount()` puts the
  negotiation mode back to `HS_AUTO`. What 2.0.0 changes inside it is in section 24.
- **Known issues.** *«TBD: burn-down — the known-issues dispositions of the release, each stated as what a user
  sees and what to do, and any item the certified build changes.»*

---

## 1. `readSectorsRaw()` / `writeSectorsRaw()` now return a STATUS, not a count

**Before:** both methods returned the number of sectors transferred and validated (read) or
written (write), even on failure -- a caller comparing that count against the number
requested could see a full count sitting beside a broken worker and never learn the
transfer had failed. `SD_RT_write_integrity_tests #13` passed that way on 2026-09-03 with
the worker stack guard broken.

**Now:** `SUCCESS` (0) means every sector you asked for was transferred and validated;
anything else is the negative error code, the same shape `readHandle()`/`writeHandle()`
use.

**What to change:** any code that compared the return against the requested count now
always sees a mismatch, even on success, and must be rewritten to test the return against
`SUCCESS`/0:

```spin2
' Before -- worked by comparing the return to the requested count
n := sd.readSectorsRaw(lba, 8, @buf)
if n <> 8
    handle_short_read()

' After -- test the status
status := sd.readSectorsRaw(lba, 8, @buf)
if status <> sd.SUCCESS
    handle_short_read()
```

## 2. The count is still available -- through the new `lastRawSectorCount()`

The sector count the return used to carry is not gone; it moved. `lastRawSectorCount()`
reports how many sectors validated (read) or were acknowledged by the card (write) before
the transfer stopped -- the count you asked for on success, and the partial count on
failure. It describes the most recent raw multi-sector call and is overwritten by every
call to either method, success or failure:

```spin2
status := sd.readSectorsRaw(lba, 8, @buf)
if status <> sd.SUCCESS
    n := sd.lastRawSectorCount()        ' how many of the 8 actually validated
```

A full validated transfer can still carry a fault: every sector can arrive and match its
own data CRC, and the card then reports a fault about itself in the status check that
follows the transfer. In that case `lastRawSectorCount()` reads the full count while
`status` is non-zero -- the data is there and is validated, the card is telling you it is
unwell.

## 3. `writeSectorRaw()` / `writeSectorsRaw()` can return `E_METADATA_PROTECTED` (-27)

A raw write below a mounted volume's boot sector -- the region the driver read its
geometry from at `mount()` -- is now refused rather than allowed through. On the
multi-sector call the whole transfer is refused before the card is addressed: the return
is the negative `E_METADATA_PROTECTED`, and `lastRawSectorCount()` reads 0.

**What to change:** if your code intentionally writes below the boot sector (as
`isp_format_utility` does), use `initCardOnly()` instead of `mount()`, or call
`unmount()` first. That is not a retry case and not a card fault -- it is a mode question.

---

## 4. A handle is an opaque token, not a slot number

In v1.7.x `openFileRead()`, `openFileWrite()`, `createFileNew()` and `openDirectory()`
returned the pool slot itself, 0 to `MAX_OPEN_FILES`-1. In v2.0.0 they return a token: the
slot in the low byte and, above it, a count of how many times that slot has been reused.
The value is still non-negative on success and negative on error, so the usual
`if h < 0` check is unchanged.

Why: in v1.7.x a closed handle's number was handed to the next file opened. A cog still
holding the old number would then read, write or close that other file without any error.
A token for a closed handle is now refused with `E_INVALID_HANDLE` (-91), even after its
slot has been reused.

**What to change:** if your code uses a handle as an array index (`myState[h]`), keep your
own mapping, or index by `h & sd.HANDLE_SLOT_MASK`, which is the slot. Do not compare a
handle against 0..5, and do not store a handle across an `unmount()` and `mount()`: every
handle from before the mount is refused afterwards.

---

## 5. Sizes and positions are unsigned: test them with `isHandleError()`, not `< 0`

In v1.7.x a file of 2 GB or more did not work: it read as empty, its size could not grow
past 2 GB, and seeks and appends in it went wrong. In v2.0.0 files work up to
`MAX_FILE_SIZE` (`$FFFF_FF00`, 4 GB − 256), and every size and position is an unsigned
32-bit value. A size or position of 2 GB or more is negative as a signed long.

So `fileSizeHandle(h) < 0` and `tellHandle(h) < 0` are no longer error tests: each calls a
large file a failure. An error from either method is always a value from -1 to -255, and
the driver never lets a size or position reach that band. `isHandleError(value)` returns
TRUE exactly for it:

```spin2
' Before -- wrong for any file of 2 GB or more
size := sd.fileSizeHandle(h)
if size < 0
    handle_error(size)

' After
size := sd.fileSizeHandle(h)
if sd.isHandleError(size)
    handle_error(size)
```

In your own arithmetic on sizes and positions, use the unsigned operators: `+<`, `+<=`,
`+>`, `+>=` to compare and `+/`, `+//` to divide. Print them with `udec()`, not `sdec()`.

A file now stops at `MAX_FILE_SIZE`. A write that would pass it writes the bytes that fit
and returns that partial count, with `handleError()` reporting the new `E_FILE_TOO_LARGE`
(-50). Opening a file whose directory entry gives a larger size, and
`createFileContiguous()` with a larger size, are refused with the same code.

**What to change:** replace every `< 0` (or `>= 0`) test of a `fileSizeHandle()` or
`tellHandle()` result with `isHandleError()`. Counts from `readHandle()` and
`writeHandle()` are never larger than the count you asked for, so `< 0` stays correct for
them.

---

## 6. A failed close keeps the handle; an unmount releases every handle

In v1.7.x `closeFileHandle()` released the handle whatever happened. When the close could
not write the buffered bytes or the directory entry, it returned the error and dropped the
data with the handle, so nothing could retry it.

In v2.0.0 a close that cannot write keeps the handle open: it is still valid, still holds
the unwritten data, and is at the same position and size. Close it again once the cause is
resolved; a close that then writes everything releases it. A close that writes everything
but finds an earlier failure latched on the handle (a short read or write) still releases
the handle and returns that earlier failure, as before.

`unmount()`, and `stop()` through it, now release every handle. Each write handle's data
is written first, then every handle is released, including one whose last write failed:
that data is discarded, because the card may be removed or swapped once it is unmounted,
and the failure is what `unmount()` returns.

**What to change:**
- Code that ignores a failed close now leaves that slot in use until it closes the handle
  again or unmounts. A program that keeps opening files after failed closes can run out of
  handles (`E_TOO_MANY_FILES`). Retry the close, or unmount:

  ```spin2
  status := sd.closeFileHandle(h)
  if status <> sd.SUCCESS and sd.handleError(h) <> sd.E_INVALID_HANDLE
      ' the handle is still open with its data -- fix the cause, then close it again
      status := sd.closeFileHandle(h)
  ```

- Handles do not survive an unmount. After `unmount()` every handle method returns
  `E_NOT_MOUNTED`, `handleError(h)` returns `E_INVALID_HANDLE`, and after the next
  `mount()` every handle from before is refused. Read `handleError(h)`, or close each
  handle yourself, before you unmount if you want each handle's own report.

---

## 7. Three handle refusals: the wrong kind of handle, an open file, a negative count

**-93 in both directions.** In v1.7.x a file method given a directory handle returned
`E_NOT_A_DIR_HANDLE` (-93), but `readDirectoryHandle()` and `closeDirectoryHandle()` given a
file handle returned `E_INVALID_HANDLE` (-91). In v2.0.0 both directions return -93, renamed
`E_WRONG_HANDLE_KIND`, and the handle stays open. `E_NOT_A_DIR_HANDLE` is kept as an alias
with the same value. `writeHandle()` on a handle opened for reading is the wrong kind of
handle too: it returned -91 in v1.7.x and returns -93 in v2.0.0, and the read handle stays
open, as before. -91 now means exactly one thing: a value that is not a live handle (out of
range, never issued, closed or stale).

```spin2
' Before -- a file handle given to a directory method
if sd.closeDirectoryHandle(h) == sd.E_INVALID_HANDLE
    ...

' After
if sd.closeDirectoryHandle(h) == sd.E_WRONG_HANDLE_KIND
    ...

' Before -- a write on a read handle
if sd.writeHandle(h, @buf, n) == sd.E_INVALID_HANDLE
    ...

' After
if sd.writeHandle(h, @buf, n) == sd.E_WRONG_HANDLE_KIND
    ...
```

**`rename()` and `moveFile()` refuse an open file.** In v1.7.x they renamed or moved a
file that a handle still had open, and the handle's next sync or close then wrote the size
into the directory slot the file had left. In v2.0.0 they return `E_FILE_OPEN` (-47), as
`deleteFile()` always has, when any read or write handle has the file open, and the file
is left as it was. `rename()` also refuses a directory that `openDirectory()` has open.

**`deleteFile()` refuses a directory that is open or is a cog's working directory.** In
v1.7.x it deleted an empty directory that a directory handle had open, or that a cog had
made its current directory with `changeDirectory()`, and the handle then read, and the cog's
next create wrote an entry into, clusters the FAT called free. In v2.0.0 it returns
`E_FILE_OPEN` (-47) and leaves the directory, whether or not it is empty; this is checked
before `E_DIR_NOT_EMPTY`. A directory that holds another cog's working directory is not
empty and still returns `E_DIR_NOT_EMPTY`. The working directory of a cog that has stopped
does not block the delete; a directory handle left open does, until it is closed with
`closeDirectoryHandle()` or the card is unmounted.

**`readDirectoryHandle()` after a failed read, and on a cyclic directory.** A call retried
after a failed read no longer skips the sector it was about to read, and a directory whose
cluster chain is a cycle now ends with `E_BAD_CHAIN` across calls instead of listing for
ever.

**A negative count is `E_INVALID_PARAM` (-94).** In v1.7.x `readHandle()` and
`writeHandle()` with a negative count returned 0, which a read loop takes as end of file.
In v2.0.0 they return `E_INVALID_PARAM`, transfer nothing and leave the position unchanged;
`startReadHandle()` and `startWriteHandle()` give the same code at `getResult()`. A later
`closeFileHandle()` does not report it. A count of 0 still returns 0.

**What to change:**
- Code that tests a directory method's result for `E_INVALID_HANDLE` to catch a file
  handle: test for `E_WRONG_HANDLE_KIND`. Code using the name `E_NOT_A_DIR_HANDLE` needs no
  change.
- Code that tests `writeHandle()`'s result for `E_INVALID_HANDLE` to catch a read handle:
  test for `E_WRONG_HANDLE_KIND`.
- Code that renames or moves a file it has open: close the handle first, then rename or
  move, then reopen if needed.
- Code that deletes a directory it has open, or that is a cog's working directory: close
  the handle or `changeDirectory()` elsewhere first, then delete.
- Code that passes a count computed by subtraction (`last - first`) can now get -94 where
  it used to get 0. Check the count, or treat -94 as the caller error it is.

---

## 8. Volumes and cluster chains the driver now refuses

**`mount()` refuses a volume whose boot sector does not describe a mountable one.** In
v1.7.x it mounted any FAT32 volume whose sector size, FAT count and sectors per cluster
looked right, and read the rest from wherever the boot sector said. In v2.0.0 it returns
`E_NOT_FAT32` (-22) when the sizes disagree with each other, when the boot sector claims
more sectors than the MBR partition holds, when the sector counts leave no data cluster or
more clusters than the FAT has cells for, when the volume has fewer than 65,525 data
clusters (other systems read such a volume as FAT16; a card larger than 32.5 MB formatted
by a tool that follows the specification's cluster-size table is unaffected), or when the root directory's first cluster is
not a cluster of the volume or its FAT entry is free, marked bad or links outside the
volume. Mount also works out the volume's real cluster count, and `freeSpace()` and the
allocator stay inside it.

**`mount()` also returns `E_NOT_FAT32` for a boot sector that breaks a FAT32 rule.** These
are the fields the FAT specification fixes for FAT32: a reserved sector count of 0, a boot
signature other than `$55`,`$AA` at bytes 510 and 511, a filesystem version (`BPB_FSVer`)
other than 0:0, and a nonzero root entry count, 16-bit total sector count or 16-bit FAT
size. It also returns `E_NOT_FAT32` when sector 0 (the master boot record) lacks the `$55`,`$AA`
signature at bytes 510 and 511, before it reads the partition entry. It also refuses a volume whose `BPB_ExtFlags` has bit 7 set: FAT mirroring is
disabled, only one FAT is live, and the driver reads and keeps both identical. A volume
with bit 7 clear mounts whatever the other bits hold. Cards written by `formatCard()`,
Windows, macOS and Linux carry none of these.

**`SD_FAT32_fsck` and `SD_FAT32_audit` refuse those volumes too, before any pass.** In v1.7.x
`SD_FAT32_fsck` walked a boot sector with other than 512 bytes per sector, a sectors-per-cluster
that is not a power of 2, a filesystem version other than 0:0, a FAT12/FAT16 size field, or a
total beyond the partition, and "repaired" the volume from geometry that named the wrong sectors.
With FAT mirroring disabled it repaired lost clusters from FAT1 and wrote FAT1's sectors over the
live FAT. In v2.0.0 both tools print a line for each field the driver's `mount()`
refuses, end with `nothing is checked or repaired`, and write nothing. A field the specification
forbids (a nonzero root entry count, 16-bit total sectors or 16-bit FAT size; a filesystem
version other than 0:0; a bytes-per-sector value that is not 512, 1024, 2048 or 4096; a
sectors-per-cluster that is not a power of 2; a reserved sector count of 0; a total beyond the
partition) is damage: an `ERROR:` line, a failed structural check, an error counted. A legal
volume the driver does not support (one FAT, FAT mirroring disabled, 1024, 2048 or 4096 bytes per
sector) is shown as `[UNSUPPORTED]`, is **not** an error, and the run ends with
`STATUS: UNSUPPORTED` instead of `STATUS: ERRORS REMAIN`. **A script that read "refused" as "damaged"
for those three should look for `STATUS: UNSUPPORTED`.** **If a script treated `SD_FAT32_fsck` as the way to repair a
damaged volume of that kind, repair the boot sector first (or reformat).** `SD_FAT32_fsck` and
`SD_FAT32_audit` also report, without repairing them, a subdirectory whose `.` or `..` entry
names the wrong cluster, a directory other than `..` with no first cluster, and a chain that
reaches a cluster marked bad. They also count as damage a file whose chain is too short for its
size and a file of size 0 with a first cluster, where both used to be a warning or nothing, and
note (without counting) a chain longer than its size needs. A `[FAIL]` line can no longer stand
beside `STATUS: CLEAN`. Values the specification allows that the formatter does not write (root
cluster other than 2, hidden sectors other than 0 or the partition start, an absent extended boot
signature while the serial number, label and type are zero) are `[NOTE]` lines. `getResults()`
is unchanged; `getUnsupportedCount()` reports the refused features.

**`SD_format_card` and `formatWithLabel()` write the full boot record and a normalized label.**
The boot record's third sector (sector 2) and the backup of all three sectors (6, 7, 8) are now
written. The label is stored as `setVolumeLabel()` stores one: upper case, 11 bytes, `$E5` as `$05`
in the root entry. An empty or all-space label means no label: no root label entry is written and
both boot sectors hold `NO NAME`. A label with a character a FAT name may not hold, or one that
starts with a space and has more after it, is refused with nothing written (`formatWithLabel()`
returns FALSE). `formatVolume()` is the same call with a volume size in sectors (0 for the whole
card); it refuses a volume of fewer than 65,541 clusters, 16 more than the FAT16/FAT32 boundary.

**The formatter aligns the partition and the data area to the card's allocation unit.** The
partition starts on a boundary (4 MB, sector 8192, up to 32 GB; 16 MB, sector 32,768, above; or
the card's allocation unit when that is larger), and the reserved area is padded so the data area
starts on the same boundary. The reserved sector count is at least 32 and is no longer always 32.
Code that assumed the FATs start at partition + 32, or the partition at sector 8192, must read
`BPB_RsvdSecCnt` and the MBR (section 24 has the rule).

**`setVolumeLabel()` follows the same rules.** A label with a character a FAT name may not hold,
or one that starts with a space and has more after it, now returns `E_INVALID_PARAM` (-94) with
nothing written. An empty or all-space label removes the label: the root's label entry is marked
deleted and both boot sectors get `NO NAME` (not 11 spaces); `volumeLabel()` then returns
`NO NAME    `. A program that read the empty label back from the root directory must expect no
label entry. A label longer than 11 characters is cut to 11, as before.

**`SD_FAT32_fsck` and `SD_FAT32_audit` refuse a volume under a partition type `mount()` refuses.**
A first MBR partition of a type other than `$0B` or `$0C` stops the run before any pass, with
nothing written, as `mount()` returns `E_NOT_FAT32` for it.

**A free count the volume cannot hold, or a bad trail signature, makes the FSInfo unknown.**
An FSInfo free count above the volume's cluster count, or a trail signature other than
`$AA550000`, is treated like `$FFFF_FFFF`: the driver does not use the count and does not
write that sector at `unmount()` or `sync()`. A sector the driver wrote only to keep a
second copy is no longer written; only the FSInfo `BPB_FSInfo` names is updated.

**A free count the session can no longer trust is written as unknown.** The FSInfo count is
only the last count the previous system knew. When a session's allocations and frees take it
below 0 or above the volume's cluster count, the driver stops tracking it, and `unmount()` or
`sync()` writes `$FFFF_FFFF` to FSInfo, so the next mount does not trust the wrong count.

**An empty file's entry that names a cluster is opened without it.** A file of size 0 has
first cluster 0 (fatgen103). `openFileWrite()` on an empty entry that names a cluster, which
is damage, starts the file with no cluster: the first write allocates a new one, and the
cluster the entry named is neither written nor freed, since it may be another file's.

**`fileFragments()` and `compactFile()` refuse a cyclic chain with `E_BAD_CHAIN`.** A chain
that links back to a cluster it has already visited has no fragment count, so none is
returned.

**A root directory away from cluster 2 now works.** FAT32 lets the boot sector name any
cluster as the root's first (usually 2, but a utility that moves the root off a bad
cluster 2 names another). v1.7.x read cluster 2 as the root whatever the boot sector said;
v2.0.0 reads the root from the cluster the boot sector names, so such a volume mounts and
behaves like any other. Nothing changes for a volume with the root at cluster 2.

**`E_BAD_CHAIN` (-25) for a cluster the volume cannot have.** A FAT link of 0, 1, the
bad-cluster mark or a number past the volume's last cluster used to be followed. Reads,
seeks, writes and deletes now return `E_BAD_CHAIN` at such a link. `openFileRead()`,
`openFileWrite()`, `changeDirectory()` and `openDirectory()` return it for a directory
entry whose first cluster is invalid. A corrupt file can still be deleted or renamed, but
a corrupt directory can no longer be reached, deleted or renamed through the API; run
`SD_FAT32_fsck` on the card.

**`moveFile()` returns more specific codes.** A destination that exists but is not a
directory returns `E_NOT_A_DIR` (-43), and a file already in the destination folder returns
`E_FILE_EXISTS` (-41). In v1.7.x both returned `E_FILE_NOT_FOUND` (-40). A directory that
cannot be read returns the read's own code, such as `E_CRC_ERROR`, instead of
`E_FILE_NOT_FOUND`; so do the name lookups and the emptiness check in `deleteFile()`.

**`freeSpace()` counts only the volume's real clusters.** A FAT usually has spare cells
past the last cluster. They read as free, and v1.7.x counted them, so it reported more
space than the volume has.

**What to change:**
- A volume that mounted under v1.7.x and now returns `E_NOT_FAT32` needs repairing or
  reformatting. Call sites need no change.
- `setVolumeLabel()` can now return `E_INVALID_PARAM` (-94) for a label with a character a FAT
  name may not hold, `E_DIR_FULL` (-49), when the root has no label entry and
  is full at its size limit, and `E_DISK_FULL` when a full root must grow and the volume has no
  free cluster (a full root otherwise grows, section 16); nothing is written then. A program that already handles
  any nonzero return needs no change.
- Code that tests `moveFile()`'s result for `E_FILE_NOT_FOUND` to catch a non-directory
  destination or a file already in place: test for `E_NOT_A_DIR` and `E_FILE_EXISTS`.
- Code that sizes a write from `freeSpace()` may see a smaller number than before. That
  number is the one the volume can hold.

---

## 9. A name that is not an 8.3 name is refused, not shortened

**Before:** `createFileNew()`, `newDirectory()`, `createFileContiguous()` and `rename()` read at
most 12 characters of a name and looked for its dot in the first 9, so a longer name was
stored cut: `datalogger01.csv` became `DATALOGG.ER0`, an extension of more than 3 characters
lost its tail, and a character below `$20` or one that FAT32 forbids in a name (`"` `*` `+` `,`
`:` `;` `<` `=` `>` `?` `[` `\` `]` `|`) was written as given. A lookup of the long name found the
cut entry, so the program that made it appeared to work.

**Now:** a create or a rename returns `E_INVALID_PARAM` (-94), writes nothing, and takes no
space, for a base name of more than 8 characters, an extension of more than 3, a second dot,
a character below `$20`, one of the forbidden characters above, or a first character that is a
space or a dot. Lower case is accepted and stored upper case, and a trailing dot is dropped
(`foo.` is `FOO`). A lookup (`openFileRead()`, `openFileWrite()`, `changeDirectory()`,
`deleteFile()`, `rename()`'s old name, `moveFile()`) of a name that is not an 8.3 name returns
`E_FILE_NOT_FOUND`: it can be on no card. A file a v1.7.x driver stored under a name with a
forbidden character is still found by that name, so existing cards keep working.

**What to change:** pass the 8.3 name you want.

```spin2
' Before -- stored as DATALOGG.ER0, and found again by the same long name
handle := sd.createFileNew(@"datalogger01.csv")

' Now -- refused with E_INVALID_PARAM; name the file in 8.3
handle := sd.createFileNew(@"DATALOG1.CSV")
if handle == sd.E_INVALID_PARAM
    ' the name was not an 8.3 name
```

A program that already created files under 8.3 names needs no change. A file the old driver
stored cut (`DATALOGG.ER0`) is on the card under that name and is opened by it; rename it
with `rename()` if you want the name you meant.

## 10. A new file has no cluster until it is written

**Before:** `createFileNew()` allocated the file's first cluster, so a create on a full volume
returned `E_DISK_FULL`.

**Now:** the entry names first cluster 0 and size 0 until the first `writeHandle()`, which
allocates the cluster, as FAT32 requires of a file with no data. A create takes no space, so
it no longer returns `E_DISK_FULL`; the first write does, and `freeSpace()` does not change
until then.

**What to change:** a program that handled `E_DISK_FULL` from `createFileNew()` handles it from
`writeHandle()` instead.

## 11. Read-only files, and the `.` and `..` entries, are protected

**Before:** `openFileWrite()` opened a file whose entry had the read-only attribute, and
`compactFile()` moved its clusters. `deleteFile("..")` marked a directory's link to its parent
deleted, `rename("..", "X")` turned that link into an ordinary entry named `X` with no cluster,
and `moveFile("..", ...)` moved it.

**Now:** `openFileWrite()` and `compactFile()` of a read-only file return `E_FILE_PROTECTED`
(-48) and nothing is opened or changed; `openFileRead()` still opens it. `rename()` and
`moveFile()` of a read-only file return `E_FILE_PROTECTED` too and change nothing, as
`deleteFile()` already did. `deleteFile()`, `rename()`
(the old name) and `moveFile()` return `E_INVALID_PARAM` (-94) for a path whose last component is
`.` or `..`, and change nothing. `..` earlier in a path (`../NAME.TXT`) is ordinary navigation
and works.

**What to change:** a program that writes to, renames or moves a file another system marked read-only
must clear the attribute first (or handle `E_FILE_PROTECTED`). A program that deleted, renamed or moved `.` or
`..` was damaging its directory; it now gets the error.

**Also changed in these methods.** `rename()` writes the new short entry before it marks the
old long-name entries deleted; if the marking then fails the file is renamed all the same and
`rename()` returns the failing code. `createFileContiguous()` writes the entry with size 0 and
first cluster 0, as the specification requires of an empty file, and keeps the reservation in the
handle: the first `syncHandle()` or close that finds data writes the cluster and size together,
and a close or `unmount()` with the file still empty frees the whole reservation. A program that
created a contiguous file, closed it empty and expected to find its clusters in the entry must
write at least a byte first.

## 12. Entries that do not describe a readable file or directory return `E_BAD_CHAIN`

**Before:** `openFileRead()` of an entry with a size and a first cluster of 0 read sector 0 (the
partition table) as the file's data. A directory entry other than `..` whose first cluster was 0
was taken for the root: `changeDirectory()` entered the root, `openDirectory()` listed it, and a
path through such an entry found and created files in the root.

**Now:** `openFileRead()` of a file with a size and no first cluster returns `E_BAD_CHAIN` (-25),
as the write path already did; an empty file (size 0, cluster 0) opens as before. `changeDirectory()`,
`openDirectory()` and any path through a directory entry other than `..` with a first cluster
below 2 return `E_BAD_CHAIN` and change nothing. Only `..` holds 0 (it means the root), and the
root itself is unaffected.

**What to change:** nothing for a healthy volume. `E_BAD_CHAIN` means the volume is damaged: run
fsck.

## 13. `moveFile()` accepts any name on the card, and `fileName()` returns the stored name

**Before:** `moveFile()` made the source's name into text and back. A name with a space inside it
(`MY FILE TXT` stored) was looked up in the destination as `MY.TXT`, so an entry already there
with the same stored name was not found and the file was moved next to it; a name an earlier
driver stored with a character a create refuses (`A+B.TXT`) returned `E_INVALID_PARAM`; and the
moved entry kept its archive bit as it was. `fileName()` returned `MY.TXT` for `MY FILE TXT`,
dropped a directory's extension, and returned `NAME.   ` for a name with no extension.

**Now:** `moveFile()` carries the entry by its 11 stored bytes: any name on the card moves, the
destination is checked for exactly that name (`E_FILE_EXISTS`), and the moved entry has the
archive bit set, as after `rename()`. `fileName()` drops only the padding at the end of the name
and of the extension: `MY FILE.TXT`, `SUB.EXT` for a directory, `NAME` with no dot.

**What to change:** a program that parsed `fileName()` for the first space, or compared a
directory's listed name without its extension, reads the full name now.

## 14. Mount reads the backup boot sector and the boot-sector label more carefully

**Before:** `BPB_BkBootSec` was used as written, so a value that is not a reserved sector (or that
is the FSInfo sector) made `setVolumeLabel()` write a label into whatever sector it named. The
boot sector's label field was read, and written, whether or not `BS_BootSig` was `$29`. A refused
`mount()` left the geometry it had read (cluster size, cluster count, root sector, label) in the
getters.

**Now:** a `BPB_BkBootSec` outside the reserved area, or equal to the boot sector or the FSInfo
sector, means there is no backup. The boot sector's label is read, and written by
`setVolumeLabel()`, only when `BS_BootSig` is `$29`; without it the volume label is `NO NAME`
until the root names one. After a refused `mount()`, `sectorsPerCluster()`, `clusterBytes()`,
`volumeLabel()` and the debug geometry getters read 0 or empty, as before any mount.

**What to change:** nothing for a normally formatted volume.

## 15. The clock stops at the last year a FAT timestamp holds

**Before:** the live clock carried out of 2107 and wrapped to 1980.

**Now:** it stops at 2107-12-31 23:59:58 and stays there. `setDate()` has always refused a year
outside 1980 to 2107 (`E_INVALID_PARAM`) and still does.

## 16. A full directory grows when a create needs room; `E_DIR_FULL` means the size limit

**Before:** a directory gained a cluster only when a create took its last free slot. If the
volume had no free cluster then, or the directory was at its size limit, or a PC had filled it,
`createFileNew()`, `newDirectory()` and `moveFile()` into it returned `E_DIR_FULL` for ever, even
after space was freed.

**Now:** a create that finds the directory full adds a zeroed cluster after its last one and
places the entry in the new cluster's first slot. This holds for the root directory, for
`newDirectory()` (the parent grows) and for `moveFile()` (the destination grows). Three results:

- `E_DIR_FULL` is returned only when the directory is at its size limit (65,536 entries, 2 MiB).
- `E_DISK_FULL` is returned when the directory needs a cluster and the volume has none. Freeing
  space cures it; the same call then succeeds. A create that takes a directory's last free slot
  on a full volume still succeeds, as before, and it is the next create that returns
  `E_DISK_FULL`.
- A card or FAT error during the growth returns its own code, and the growth is undone where
  the card allows. The cluster is taken unlinked, zeroed, and only then linked from the
  directory's last cluster, so a power loss never leaves a directory chained into a cluster
  of old data. If a step fails the cluster is freed and the directory is as it was. States
  that can remain only when the undo itself also fails: a lost cluster (allocated in the FAT,
  reached by no chain; `fsck` reclaims it), or, when the link reached one FAT copy and not
  the other, two FAT copies that disagree until `fsck` repairs them.

A create refused for a full directory (`E_DIR_FULL`, `E_DISK_FULL`) writes nothing. A create
that fails AFTER the directory grew leaves the directory one empty, zeroed cluster longer; the
chain is valid and the next create there uses the cluster. This applies to `newDirectory()`
when its own cluster cannot be had, `createFileContiguous()` with `E_NO_CONTIGUOUS_SPACE`,
`moveFile()` when a later write fails, and `setVolumeLabel()` when a boot-sector write fails.

`setVolumeLabel()` grows a full root the same way when it must create a label entry, and
returns the same two codes: `E_DIR_FULL` at the size limit, `E_DISK_FULL` with no free cluster.
It no longer refuses to give the root's last free slot to the label: when the root has a free
slot the label takes it, even the last one, and the root is not grown for it. If the root
cannot grow (at its size limit, or the volume has no free cluster), the next create in the
root then returns `E_DIR_FULL` or `E_DISK_FULL`.

**What to change:** code that handled `E_DIR_FULL` by deleting entries should also handle
`E_DISK_FULL` by freeing space. Nothing else.

## 17. `stop()` hands the card back idle

**Before:** `stop()` unmounted, sent `CMD59(0)` if CRC checking was on, and halted the worker.
The card was left as its last command left it, and no clock followed the last chip-select rise.
One user reported, with a different driver, that some cards would not boot the P2 after a reset
until the card had been put idle (`CMD0`, deselect, 16 clocks) at dismount.

**Now:** `stop()` has the worker hand the card back: it takes one line sample when the card
needs a power cycle (and sends nothing more to a card that still holds its line), ends what the
card may still be doing when its state is not ready, waits out the card's busy, sends `CMD59(0)`
when CRC checking is on, then sends `CMD0` (the card enters the idle state) unless a busy reached
its ceiling, raises chip select,
clocks 16 times with chip select and MOSI high, and clears the smart-pin modes of SCK, MOSI and
MISO. Then the worker floats its pins and stops, and a stopped
cog stops driving its pins, so after `stop()` all four SPI pins, chip select included, are
high-Z. The card's own
pull-up on CD/DAT3 (connected at power-up; this driver never sends ACMD42, which would
disconnect it) or a pull-up on your board keeps it deselected. A P2 reset re-initialises every
pin anyway; what the next program or the boot ROM meets is the card, and it is now idle.

- The status `stop()` returns is the final unmount's failure if it failed, and otherwise the
  hand-back's: `SUCCESS` when the card was left idle, `E_CARD_NEEDS_POWER_CYCLE` when it was not
  (section 25). `lastHandBackStatus()` reads the hand-back's status after the worker is gone. A
  card that does not answer `CMD0` costs the busy ceiling (2000 ms by default) plus the 1 s
  command timeout. The `CMD59(0)` and the hand-back run on the worker as part of its `stop()`
  command, bounded by those card timeouts.
- If the card is still busy programming at the busy ceiling, it is sent nothing more, no
  `CMD59(0)` and no `CMD0`: the SD specification says `CMD0` ends any active programming and
  leaves it to the host to prevent that. The card is left to its power cycle, and that is
  reported: `stop()` returns `E_CARD_NEEDS_POWER_CYCLE` and `cardState()` reads
  `CST_NEEDS_POWER_CYCLE` with the reason `CSRN_HANDBACK_RESET`. A normal `stop()` never meets
  this, since every write waits out its busy.
- A worker that never initialised the card sends it nothing.
- After `stop()` the card is idle, so firmware that runs next (or this driver's next `mount()`
  or `initCardOnly()`) meets a card that has been reset. A reset without `stop()` skips this.
- `unmount()` is unchanged: the card stays the driver's after it, and the next `mount()` or
  `initCardOnly()` initializes it.

**What to change:** check `stop()`'s return, which can now be `E_CARD_NEEDS_POWER_CYCLE` (section 25).

## 18. `sync()` does not mark the volume clean; `volumeLabel()` clears at unmount; FSInfo is written only when it changed

**Before:** the `sync()` documentation called it the full unmount-grade pass, to run before
power-down or card removal. `volumeLabel()` kept returning the departed card's label after
`unmount()`. The FSInfo sector was rewritten after every command burst, at every `sync()` and at
every `unmount()`, whether or not anything had changed. The FSInfo free count was trusted
whenever it was in range, even on a volume the last session left marked in use.

**Now:**

- `sync()` makes the data, the directory entries, both FATs and the FSInfo sector durable, and
  nothing more: the volume stays marked in use until `unmount()` (or `stop()`), so a card pulled
  after `sync()` mounts with `VF_NOT_CLEAN` in `volumeFlagsAtMount()`. The code is the same; the
  documentation said more than it did.
- `volumeLabel()` points at an empty string after `unmount()`, `stop()` and a refused `mount()`.
  The pointer is the same each time, so copy the text before you unmount if you keep it.
- `mount()` treats the FSInfo free count as unknown when FAT[1] shows the volume was not closed
  cleanly or recorded a disk error. While the count is unknown no FSInfo sector is written,
  except the `$FFFF_FFFF` a session writes when its own FAT changes took a known count out of
  range, or changed the FAT under a count the mount distrusted (the card still holds that
  count, which those changes make wrong). A session that neither changes the FAT nor adopts a
  count with `freeSpace()` or `freeSpaceExact()` writes no FSInfo sector. A scan that completes
  (`freeSpaceExact()`, or `freeSpace()` while the count is unknown) replaces the unknown count with the exact one it counted, and the next `sync()`, idle flush
  or `unmount()` writes it, even in a session that changed no FAT (nothing is written when the
  sector already holds that count and the same next-free hint). A volume found unclean
  stays flagged until fsck repairs it (the unmount sets the clean-shutdown bit only when it was
  set at mount), so every later session mounts with an unknown count until a scan has
  run. An FSInfo sector that failed the mount is never written and never reports
  `E_BAD_FSINFO`; that code is for a sector that passed the mount and was changed afterwards.
- The FSInfo sector is written only when the free count or the next-free hint changed since the
  card last held them. A session that allocates and frees nothing writes no FSInfo sector, and a
  read-only session no longer causes that card write. A hint that names no cluster of the volume
  is written as `$FFFF_FFFF`; a wrong trail signature is `E_BAD_FSINFO` like a wrong lead or
  struct signature.

**What to change:** call `unmount()` (or `stop()`) before power-down or card removal, as
`sync()` alone does not set the clean-shutdown bit. Copy `volumeLabel()`'s text before an
`unmount()` if you still need it. A program that read the FSInfo sector raw and expected it to
be rewritten after a session that changed nothing, or after a volume that was not closed cleanly,
will find it as it was.

## 19. Damaged chains: an empty file's delete, a short chain's seek, an empty file's fragment count, a cyclic chain's open for writing

**Before:**

- `deleteFile()` of a file whose entry had size 0 and named a cluster freed the chain it named,
  even when that cluster belonged to another file.
- `seekHandle()` to a position inside the size, past the end of a chain that ended early,
  returned `E_END_OF_FILE`.
- `fileFragments()` of a size-0 entry that named a cluster returned that chain's count, and
  `isFileContiguous()` returned TRUE for an empty file.
- A create refused with `E_DISK_FULL` because a full directory could not grow moved the
  next-free-cluster hint, so the next `sync()` or `unmount()` wrote the FSInfo sector.
- `openFileWrite()` of a file whose chain cycled opened it and placed the append inside the
  cycle.

**Now:**

- `deleteFile()` of an empty file (size 0, not a directory) marks the entry deleted and frees
  nothing, whatever cluster the entry names. It does not walk that chain and does not return
  `E_BAD_CHAIN` for it. A chain lost this way is for fsck to reclaim. A directory's chain is
  still walked and freed. If removing the long-name entries fails after the file is deleted,
  `deleteFile()` returns that failure although the file is gone; its documentation lists the
  codes.
- `seekHandle()` returns `E_BAD_CHAIN` (-25) for a chain that ends before a position inside
  the size, as `readHandle()` and `openFileWrite()` do, and the volume is marked for repair at
  unmount. A position above the size is still `E_END_OF_FILE`.
- `fileFragments()` returns 0 for an empty file whatever cluster its entry names (even one the
  volume does not have), and `isFileContiguous()` is FALSE for it. A directory's chain is
  still counted.
- A create or `newDirectory()` refused because the directory could not grow leaves the
  next-free-cluster hint where it was, and writes nothing, FSInfo included.
- `openFileWrite()` walks the file's whole chain to its end-of-chain mark and returns
  `E_BAD_CHAIN` for a chain that links back to a cluster it has visited anywhere along its
  length (in the clusters the size spans or in the tail beyond them), that has more clusters
  than the volume, or that links to a cluster the volume cannot have. The open reads one FAT
  cell for each cluster of the chain: one read more than before (the size's last cluster's own
  cell) plus one for each cluster of any reservation or damaged tail. A file of one cluster or
  less now has its cluster's cell read at the open, so a bad-cluster mark in that cell refuses
  the open with `E_BAD_CHAIN`. A chain longer than its size is legal when it ends, and an
  append still goes on into it.
- A reader opened on an empty entry that names a cluster is moved to the first cluster a
  writer allocates when the writer publishes a non-zero size, and never serves the cluster the
  entry named.
- `readHandle()` and `seekHandle()` are bounded by the size, not by the chain. On a file whose
  chain cycles they serve the cycle's clusters again as later bytes; nothing on the card is
  changed. Run fsck.

**What to change:** nothing in a program that works on a sound volume. Code that deleted empty
files to reclaim the clusters their entries named must let fsck do it; a test for
`E_END_OF_FILE` from `seekHandle()` on a short chain is now a test for `E_BAD_CHAIN`; code that
expected `fileFragments()` to count an empty file's chain gets 0.

## 20. Several cogs at once: one mailbox per cog, served first come, first served; `stop()` is queued

**Before:**

- Every call from every cog went through one shared mailbox under one hardware lock.
- The value a call returned (a handle, a count, a size, a position) was read from the shared
  mailbox after the driver's lock was released, so another cog's command could replace it.
- There was one async operation for the whole driver: while one cog's was outstanding it held
  the lock, every other cog's call waited for it to be collected, and another cog's async start
  returned `E_ASYNC_BUSY`. `E_ASYNC_BUSY` was defined only with `SD_INCLUDE_ASYNC`.
- `readDirectoryHandle()` and `readDirectory()` returned a pointer to one entry buffer for the
  whole driver, and `fileName()`, `fileSize()` and `attributes()` read it: another cog's lookup,
  open or listing could change the entry a cog had just been handed. Almost any call that
  looked up a name (`deleteFile()`, `rename()`, `changeDirectory()`, `newDirectory()`,
  `moveFile()`, `openDirectory()`, `fileFragments()`, `isFileContiguous()`, `compactFile()`)
  also left its own entry, or an empty one, in that buffer.
- `lastRawSectorCount()` was one value for the whole driver.
- `stop()` waited for the lock only for its final unmount, and at most 4 s for each of its last
  two commands; it could halt the worker in the middle of another cog's command, and a cog
  waiting for the lock as `stop()` returned it could take lock 15 instead.
- A stopped cog's working directory stayed until the next unmount or directory delete, and an
  async operation it left uncollected stayed in flight through `stop()` and the next `mount()`:
  every later async start from any cog returned `E_ASYNC_BUSY`.
- Two cogs calling `mount()` at once could both mount: the second re-read the card and released
  the handles the first had opened.
- After the worker cog was stopped some other way than `stop()` (a `COGSTOP`, or a `COGINIT`
  over it), a cog waiting on it waited for ever, `mount()` returned `SUCCESS` with no worker,
  and the dead worker's pins blocked a restart on other pins.

**Now:**

- Each cog has its own mailbox slot. A call writes its request into its own slot and joins an
  arrival queue; the worker serves the queue in order and publishes each answer into the asking
  cog's own slot. A call waits only for the calls other cogs made before it.
- `E_ASYNC_BUSY` is per cog and defined in every build: it is returned to every call from a cog
  whose own async operation is outstanding (in flight, or answered and not yet collected),
  except `isComplete()`, `getResult()`, `cancelAsync()` and `stop()`, and it never changes the
  pending result. Other cogs are never blocked by it, and several cogs may have async
  operations outstanding at once.
- `cancelAsync()` returns the operation's own status when it is negative, as `getResult()`
  does; only the count is discarded.
- Each cog has its own 32-byte copy of a directory entry. A successful `readDirectoryHandle()`,
  `readDirectory()`, `openFileRead()`, `openFileWrite()`, `createFileNew()` or
  `createFileContiguous()` replaces it before it returns; no other call, and no call from
  another cog, changes it; `unmount()` clears it. The pointer the two listing calls return is
  the address of the calling cog's copy.
- `lastRawSectorCount()` reports the calling cog's own last raw multi-sector call.
- `stop()` is a queued command. The calls other cogs made before it are served first and get
  their answers; then the worker unmounts, hands the card back, answers every cog queued behind
  it with `E_NOT_MOUNTED`, answers `stop()` and stops. It never stops in the middle of a
  command, and never waits for an async result another cog has not collected: that result was
  answered before `stop()`'s turn and stays collectable, so the other cog's `getResult()`
  returns it. `stop()` cancels its own cog's async operation first. A `stop()` made while
  another is under way returns `SUCCESS`. On a worker stopped some other way it answers what
  that worker left unanswered and returns `E_NOT_MOUNTED`; with no driver running it returns
  `SUCCESS`. Calls from other cogs after `stop()` return `E_NOT_MOUNTED` until the driver is
  started again.
- The driver uses two hardware locks, allocated at `start()` and returned at `stop()`: whenever
  `stop()` returns after the driver has stopped, both have been returned. After a worker stopped
  some other way, the next `stop()` or `start()` returns them.
- A worker stopped some other way releases every waiting cog within about a millisecond
  (`E_NOT_MOUNTED`), and `start()`, `mount()` or `initCardOnly()` start a new session after it,
  on new pins if asked. If another program has started on the old worker's cog meanwhile, the
  next `start()` or `stop()` can take up to 0.7 s longer.
- A cog stopped in the middle of a driver call no longer disturbs the next cog's call.
- The state the driver keeps for a cog (its working directory, its async operation, its entry
  copy, its `error()` slot, its `lastRawSectorCount()`) ends when the cog stops. It is released
  at the next command any cog sends, or within about a second while the worker is idle. A
  task started on that cog id before either comes can still find the old state, and a request
  the stopped cog left queued can still run, with its buffer pointers.
- Once the worker runs, two cogs calling `mount()` at once mount the volume once; the second
  returns `SUCCESS` and changes nothing.
- Any cog may start the driver, and several may at once. `start()`, a first `mount()` and
  `initCardOnly()` go through one guarded launch section that one cog enters at a time (section
  24), so two cogs that start together launch one worker. v1.7.0 asked you to start the driver
  from one cog and could start two workers otherwise; that rule is gone.
- A new error code, `E_DRIVER_BUSY` (-66): `start()` found a stop or a recovery still under way
  when its bound ran out (`mount()` and `initCardOnly()` return it through `start()`). Retry.
  `stop()` never returns it: a `stop()` failure is the final unmount's status, and it is not
  retried.
- Diagnostic API: `debugLockState()`, `debugGetAsyncState()` and `workerMailbox()` are removed;
  `debugQueueState()`, `debugCogSlotState()`, `debugQueueEntries()`, `debugPairState()`
  (`SD_INCLUDE_DEBUG`) and `workerQueue()` (`SD_INCLUDE_STACK_CHECK`) are added.

**What to change:** code that read `fileName()`, `fileSize()` or `attributes()` after a
`deleteFile()`, `rename()`, `changeDirectory()`, `newDirectory()`, `moveFile()`,
`openDirectory()`, `fileFragments()`, `isFileContiguous()` or `compactFile()` and expected
that call's entry gets the cog's last listed, opened or created entry instead. Code that
expected another cog's async start to return `E_ASYNC_BUSY` while one cog's operation is
outstanding now sees it start. Code that tested `cancelAsync()` for `SUCCESS` after a failed
operation gets the operation's negative status. Code that handles `start()`, `mount()` or
`initCardOnly()` failures should treat `E_DRIVER_BUSY` as "retry". Code that handles a `stop()`
failure does not retry it; `stop()` cannot return `E_DRIVER_BUSY`. Code that used
`debugLockState()`, `debugGetAsyncState()` or `workerMailbox()` uses `debugPairState()`,
`debugCogSlotState()` or `workerQueue()`. A task that uses relative paths on a cog id another
task may have just left calls `changeDirectory(@"/")` first. Nothing else.

## 21. The clock: an anchor on the 64-bit counter, owned by the driver session, set by a queued `setDate()`

**Before:** the worker advanced the clock by a 2-second tick it counted while idle, so a command
that held the worker for seconds lost that time; `setDate()` wrote the date straight into the
driver from the calling cog and returned at once; and the date survived `stop()` and `start()`.

**Now:** the clock is an anchor on the P2's 64-bit system counter: `setDate()` records the date,
the worker's counter at that instant and the clock rate, and the time at any later instant is the
date plus the clocks since. No command, however long, loses time; each stamp carries the instant
it was written, and `getDate()` is a queued request the worker answers with the time of the moment
it serves it. A change of `clkfreq` is followed at the next driver call, or with no call
at the idle worker's next timed wake (about a second later; a lower clock leaves the clock slow
by up to a second times the ratio of the old rate to the new, less one, 2.2 s for 320 to 100 MHz,
and a higher clock fast by under a second). To change `clkfreq`, call `unmount()` first, make
the change with no driver call in between, then call `mount()`, the order `setDate()`'s
documentation gives. The SPI bus rate follows a change by itself, at the next driver call and
as an idle flush starts, and never runs above the rate it was set to. Five behaviours differ
from v1.7.0:

1. **A date no longer survives `stop()` and `start()`.** The clock belongs to the driver
   session: `unmount()` and `mount()` keep it running, `stop()` ends it, and the next session
   starts at the mount default, 2009-01-27 07:00:00. Between a `stop()` and the next
   `start()`, `getDate()` reads that default.
   *What to change:* call `setDate()` after every `start()` (or the first `mount()`) that
   follows a `stop()`.
2. **`setDate()` before `start()` returns `E_NOT_MOUNTED`** and sets nothing. v1.7.0 wrote the
   date straight into the driver.
   *What to change:* call `setDate()` after `start()` or `mount()`.
3. **`setDate()` is a queued command.** It can wait behind other cogs' commands, and the time
   it sets is still exactly the time of the call. From a cog whose own async operation is
   outstanding it returns `E_ASYNC_BUSY` and sets nothing; v1.7.0's returned at once and never
   refused.
   *What to change:* collect or cancel the async operation first.
4. **`getDate()` is a queued request too.** The worker answers it, so it waits behind other
   cogs' calls and behind the command the worker is running: a `getDate()` made during a long
   command (a free-space scan of a large card, a long multi-block transfer) returns when that
   command ends, with the time then. From a cog whose own async operation is outstanding it is
   refused: all six values are 0 and `ERROR()` reads `E_ASYNC_BUSY`. It now writes `ERROR()`
   like every request (`SUCCESS`, or `E_NOT_MOUNTED` outside a session, where it still returns
   the mount default); v1.7.0's left `ERROR()` untouched.
   *What to change:* do not call `getDate()` from a time-critical loop that must not wait;
   collect or cancel this cog's async operation before calling it; read `ERROR()` before
   `getDate()` when you want an earlier call's outcome.
5. **The demo shell's `date` command** (`src/DEMO/SD_demo_shell.spin2`) sets the clock for the
   current driver session only. `format`, `audit` and `fsck` stop the driver when no volume is
   mounted (with one mounted they unmount, which keeps the date), and `card` and `bench` stop it
   only when they started it, that is, when no volume was mounted on entry. A stop ends the
   date, and the clock then reads the mount default until `date` is entered again. The shell's
   help says so.

`getDate()`'s six results always belong to one instant: the worker computes them together. Before
the first `start()` it returns the mount default; before, it returned a zero stamp (year 1980,
month and day 0) until the first mount.

**The idle worker sleeps.** With no calls it wakes about once a second instead of polling, so
three windows that were about a millisecond are now about a second (`IDLE_WAKE_MS`): a new program
started on a stopped cog's id can find the stopped program's per-cog state (working directory,
error slot), a reused id stays refused after a cog died inside its append, and a `clkset()` with
no driver call after it is counted at the old rate until the next wake. *What to change:* a task
that starts on a cog id another task left within a second and uses relative paths calls
`changeDirectory(@"/")` first; `debugClockMaxGapMs()`, `debugClockGapOverruns()` and
`debugClockGapReset()` (`SD_INCLUDE_DEBUG`) are removed, as the interval they bounded no longer
exists.

**Card deadlines no longer read the counter's upper long.** v1.7.0 timed every card wait with
`GETMS()`. On a P2 whose worker cog lands in cogs 4-7 with that group of four having missed a
counter wrap (erratum E3), `GETMS()` runs short and then jumps forward at the group's next wrap,
which expired a wait that was running at that instant, once per driver start, as a false
`E_TIMEOUT` from a healthy card. The waits are now differences of the lower long, exact in any
cog layout. A wait now ends at its stated length exactly, where the old test fired between that
length and a millisecond after it, so each is up to 1 ms shorter. `getCmdR1Diag()`'s `r1_ms` and
`getLastBusyMs()` (`debugGetLastBusyMs()` before section 26) count whole elapsed milliseconds (up to 1 ms below the true time); after a
forced busy timeout `getLastBusyMs()` reads the ceiling; and in a build whose
raised write ceiling exceeds `GETCT_SAFE_SYSCLKS / (clkfreq / 1000)` milliseconds,
`getLastBusyTicks()` reads -1. *What to change:* nothing, unless a test compares those
diagnostics to the millisecond. A program that uses `GETMS()` or `GETSEC()` for its own
deadlines in a cog of a group that may have missed a wrap has the same exposure: time those with
a `GETCT()` difference (exact for under one wrap, 13.4 s at 320 MHz), as
the hazard register (entry TIM-9, `DOCs/P2-HAZARD-REGISTER.md` in the source repository
github.com/ironsheep/P2-uSD-FAT32-FS, not in the release package) says.

---

## 22. Free space: `freeSpace()` is instant, `freeSpaceExact()` counts the FAT; a card status fault fails a multi-block write

**`freeSpace()` no longer reads the FAT when the driver holds a free count.** Before, every
call read every FAT sector (about ten seconds on a 64 GB card). It now returns the count the
driver maintains: the mount takes it from the FSInfo sector, and each allocation and release
moves it. That number is a hint, not a measurement. It follows this driver's own files exactly,
and it can be wrong if another system changed the volume. A FAT write that fails makes the count
unknown, because the write may have landed. When the driver has no trustworthy count (the
volume was not closed cleanly, its hard-error bit was clear, its FSInfo sector is missing or
invalid, or a FAT write failed) `freeSpace()` counts the FAT, as before, and the count it finds
becomes the driver's count. A completed `freeSpaceExact()` does the same, whether or not the
driver held a count.

**`freeSpaceExact()` is new, and it is the old `freeSpace()`.** It always counts every free
cluster of the FAT, with the same return rules: unsigned sectors, 0 with the reason in `ERROR()`
when the scan could not finish.

**What to change:** nothing, if a fast hint is enough. Code that needs the measured figure, such
as a check before filling the card or after a failed write, calls `freeSpaceExact()`.

**A multi-block write that the card flagged in its status now fails.** `writeSectorsRaw()` sends
CMD13 after the last block, and a fault the card reports there used to come back as `SUCCESS`
with a full `lastRawSectorCount()`. It now returns `E_IO_ERROR`, with `ERROR()` set to match and
`lastRawSectorCount()` still the full count (every block reached the card). Code that handled any
nonzero return needs no change.

**A skipped status check is reported.** On a card with `CW_CMD13_UNRELIABLE` the driver sends no
CMD13 after a transfer. The transfer still returns what it returned, but `lastStatusUnverified()`
now names the kinds of transfer (`SU_*` bits) whose latest call went unverified, so an
application that must know can ask. On a card whose CMD13 works it reads `SU_NONE`, except
`SU_READ_SECTORS` after a multi-block read that delivered every sector but whose CMD12 stop
the card did not confirm: that read sends no CMD13 on any card, and fails on its path 3 until the
driver's recovery and second read (section 25) replace it.

---

## 23. `E_CARD_NEEDS_POWER_CYCLE` (-11, formerly `E_CARD_WEDGED`) is returned: a card the driver could not return to a known state

Before, a card that went busy in the middle of a write and never released walked
`E_CARD_BUSY` (-6) → `E_BAD_RESPONSE` (-3) → `E_NO_CARD` (-8) → `E_NO_CARD`, the same code an empty
socket gives. The code at -11 was defined and never returned. It is returned now, by `mount()` and
`initCardOnly()`, **instead of** `E_NO_CARD` (and of the `E_BAD_RESPONSE` a CMD0 answered with
anything but idle gets), in exactly one state: the driver's card state is `CST_NEEDS_POWER_CYCLE`
(a busy line outlasted its ceiling, a recovery failed, the retry after one failed again, or a
command's recovery budget ran out; section 25 describes them). `error()`
agrees. In the same state a read or write whose card gives no usable answer (no R1, start token or
data response, or the line held low where one was awaited) returns `E_CARD_NEEDS_POWER_CYCLE`
instead of `E_TIMEOUT` or `E_BAD_RESPONSE`. With the state `CST_READY` both codes are unchanged.

It is read from the driver's own card state and never from a pin level, so a fresh mount
with the state ready still returns `E_NO_CARD`: an empty socket at power-up is never called a card that
needs a power cycle. Only a proven recovery or a fully successful initialisation lowers the state,
and `start()` keeps it.

See the Error Handling Guide, *When the card needs a power cycle*.

**What to do when you see it: `unmount()` (in this state it sends the card nothing), remove power
from the card (reseating alone does not help), then `mount()` or `initCardOnly()` again, and
treat the volume as possibly inconsistent and check it with the fsck utility**, because the
write that caused it may not have landed. A card removed during a write produces the same report,
and the remedy, power, is the same.

**What the specification says, and does not.** SD Physical Layer Simplified Specification 9.10 §4.2.1:
CMD0 sets every card to Idle State, but "Cards in Inactive State are not affected by this
command"; §6.4.1.5: "Power cycle is also needed for accessing cards that are already in
Inactive State". Both are SD-bus-mode statements (Inactive State is entered by CMD15, which SPI
mode does not have), applied here by analogy. The specification does not name this state as
Inactive. A card in this state behaves as an Inactive card does: it ignores CMD0, the only software
reset the driver has, and its re-init and retries do not clear it. So the specification's only
remaining reset is a power cycle.

**What to change:** code that took `E_NO_CARD` to mean "look at the socket" should, after a failed
write, also handle `E_CARD_NEEDS_POWER_CYCLE` as "unmount, remove power from the card, mount
again". Code that tests `E_CARD_WEDGED` keeps working: it is the same value.

---

### What the driver notes in the card's traffic, and the CMD12 stop after a refused block

**What changed.** The driver records three unusual replies -- a byte with bit 7 set passed over
before an R1, a read's CMD12 stop that was garbled while every sector arrived, a byte after a
CMD23-counted read (Error Handling Guide, *What the driver notes in the card's traffic*) -- and
takes the replies by the rules it has always used. A record does not change what a call
returns. A busy line before a command is waited out, bounded by the busy ceiling, and the command
is sent once the line is released (a line held to the ceiling sends no frame; section 25). A
multi-block write that ends on a block the card answered `$0B` (refused) or `$0D` (write error)
now stops with CMD12 instead of the `$FD` token, taken as an R1b command (its R1, then its busy);
a block answered with anything else keeps the `$FD` stop.

**What you will see.**
- A write whose block is answered with a token the specification does not define keeps its
  result: `E_IO_ERROR` and `getWriteDiag()` code 5.
- A card that sends a leading byte before its R1 needs nothing from you: the driver passes the
  byte over, and `getLastReplyFault()` records it.
- `getLastReplyFault()` (`SD_INCLUDE_HEALTH`) is new.

**What to change:** nothing.

---

## 24. The last driver changes: concurrent starts, a refused block written again, the init, high speed, the formatter, `volumeFlagsAtMount()`

**Several cogs may start the driver at once.** In v1.7.x, and in the sections above, `start()`,
the first `mount()` and `initCardOnly()` were not serialized, and the rule was to start the driver
from one cog. They now go through one launch section that one cog enters at a time, guarded by
Lamport's bakery algorithm in hub memory (16 longs, no hardware lock): the first cog through
starts the worker, and every cog after it finds the worker running and gets its cog. A `start()`
never reports a stopping worker as started: a `start()` made while a `stop()` is under way
(posted, running its final unmount and card hand-back, or closing) waits up to 100 ms, then
starts a new worker if the `stop()` has ended, or returns `E_DRIVER_BUSY` and starts nothing.
A `stop()` with an unmount and a hand-back to run usually outlasts the bound.
*What to change:* you may delete code that kept the start to one cog. After an `E_DRIVER_BUSY`
from `start()`, call it again once `stop()` has returned.

**A multi-block write sends a refused block again.** A block that a `CMD25` transfer sends and the
card answers `$0B` (CRC error) used to end the write with `E_CRC_ERROR`. The driver now stops the
transfer with `CMD12`, writes that block again through `writeSector()` (its three attempts), and
carries on with the rest of the range in a new multi-block transfer. The call returns `SUCCESS`
when the block lands, `lastRawSectorCount()` counts the block once, and `getWriteCRCRetryCount()`
counts each re-send. `E_CRC_ERROR` now means the block could not be written again. A block
answered `$0D` (a write error) is still never sent again (`E_WRITE_REJECTED`).
*What to change:* nothing; code that treated `E_CRC_ERROR` from `writeSectorsRaw()` as "retry the
range" still works, and now sees it less.

**The SPI framing gains two bytes.** A write's first data token now follows one `$FF` gap byte
after the command's R1, and every transaction ends with CS raised and one `$FF` clocked, so the
card lets go of its data-out line before the next command (the timing ChaN's *How to Use
MMC/SDC* gives; the SD Simplified Specification omits SPI timing). A single-block write that gets
no data response, whose busy wait runs out, or whose burst expires is now ended with CS high and
one byte clocked, as a multi-block write already was (the end-the-card step of section 25). The added bytes are one per
command or single-block read and three per single-block write (its gap, its end and its status check's
end); on the wire that is well under 1% of a sector transfer, plus a short call per byte. The
bench speed suite measures the whole cost. *What to change:* nothing. Another SPI device sharing the bus sees the card
release the line at the end of each driver call rather than at the start of the next.

**A read that gets no start token stops the card's read.** When `readSector()` waits out its
start-token timeout, the driver now sends `CMD12`, so a card left in the read's data state (where
it answers every later command as illegal) goes back to the transfer state. The call still returns
`E_TIMEOUT`. Only a stop whose busy reaches the busy ceiling leaves the card in
`CST_NEEDS_POWER_CYCLE`; a stop the card does not answer raises `CST_UNCONFIRMED`, which the
driver's recovery settles inside the call (section 25). *What to change:* nothing.

**The init waits out a busy card instead of flushing for 1.31 seconds.** v1.7.x's init could spend
up to 1.31 s clocking the line with chip select high, which measured nothing. The init now runs a
real busy check, with the card selected, only after its first `CMD0` was answered `$00` (a card
still programming holds the line there), and ends it when the line releases or at the busy
ceiling (2000 ms by default; section 25). `getLastInitProbe()` (`SD_INCLUDE_HEALTH`) reports the
time waited, in whole milliseconds times 1000. A card
whose reply to the init's `CMD12` comes off the byte grid has `INIT_CMD12_OFF_GRID` set in
`getInitCmdReplies()`'s (`SD_INCLUDE_HEALTH`) `cmd12R1`, with the byte passed over and a count of them. *What to change:*
nothing; a mount that waited the full flush now finishes sooner.

**High speed picks its read delay at entry, per card.** A card that switches to high speed
launches its read data at one of two times after the clock edge, which no register shows. At
entry, `attemptHighSpeed()` computes three candidate read delays from the system clock, verifies
each with the delay one system clock either side of it, and keeps the first that passes all
three for as long as high speed stays active; if none passes, the card is switched back to the
default clock and `attemptHighSpeed()` returns `FALSE`. Every switch back (after a failed attempt,
and in a `setSPISpeed()` or an `unmount()` that leaves high speed) is confirmed by asking the card
its mode, and a card that does not confirm default speed is re-initialised once, with the mounted
volume and the open handles kept. The check reads the volume's boot sector
(a sector of one repeated byte value would pass at any alignment, and the entry refuses such a
baseline). The baseline itself is read at the default-speed delay. Opt-in and the call
sequence are unchanged. *What to change:* nothing.

**The formatter aligns the partition and the data area.** See section 8 and `SD-CARD-UTILITIES.md`.
`FORMAT_SPC_<n>` is a new build option for the format program that picks the cluster size (`n`
sectors per cluster) in place of the size-based table.

**The formatter proves the card's capacity first.** Before it writes the layout it saves sector
3, the sector 3 above each power of two from 8,192 that lies below the card's last sector, and the
card's last sector, writes each a test pattern, reads each back and puts the saved contents back.
A mismatch refuses the format. It catches a card that wraps at a power-of-two size (a high sector
reads and writes a low one) and proves only the sectors it uses. *What to change:* nothing.

**`compactFile()` and `createFileContiguous()` take back a failed link.** If a FAT write fails
while the new run is being linked, the driver frees exactly the cells it marked, in both FATs, and
gives the free count back, where v1.7.x left the part already linked allocated and reached by no
entry. If the take-back itself fails, that part stays allocated and the volume is marked for
repair, so fsck reports it as a lost chain. *What to change:* nothing.

**`volumeFlagsAtMount()` is in every build.** It was behind `SD_INCLUDE_HEALTH`. It also gains
`VF_LABEL_UNREAD` ($04, the root directory's scan for the volume label failed and the boot
sector's label is the one `volumeLabel()` reports) and `VF_FSINFO_UNREAD` ($08, the FSInfo sector
could not be read, so the free count and the next-free hint are unknown). Those two mean a read
failed at this mount; the volume is mounted and usable without what that sector holds.
*What to change:* nothing; a program that tested `volumeFlagsAtMount()` against a mask of
`VF_NOT_CLEAN | VF_DISK_ERROR` is unaffected, and one that tested it for equal to zero should now
mask.

**`reportStackDepth()` is in every build.** Without `SD_INCLUDE_STACK_CHECK` it returns -2 (this
build carries no stack instrumentation); with it, -1 still means the worker has not run yet.
*What to change:* nothing, unless you counted a build without `SD_INCLUDE_STACK_CHECK` as having
no such method.

---

## 25. The driver recovers a card inside the call; `stop()` reports the hand-back; the busy ceiling is 2 s and settable

**Before:** a call that left the card out of step (a read stop that went unanswered, a write whose
burst expired, a busy that never ended) returned its own error and left the card as it was; the
driver ran no recovery of its own, and the next call met whatever state the card was in. A busy
wait gave up at 1000 ms for a write. `stop()` discarded the hand-back's outcome, which reached
only debug output. `E_CARD_BUSY` (-6) was returned by a write whose busy outlasted its wait.

**Now:**
- **Recovery inside the call.** A failure that leaves the card not idle is ended with one bounded
  step, the card is re-initialised and proven (a status check and a read of a known sector), and
  the call is run once more, all behind the interface. The mount, the handles and the caches
  survive it. You see the second attempt's status; `getRecoveryCounts()` tells you it happened
  (recoveries proven, recoveries failed, operations repeated), and `getRecoveryDetail()` and
  `getLastRecovery()` give the detail.
- **A card the driver cannot recover** leaves `cardState()` at `CST_NEEDS_POWER_CYCLE`, and every
  call that meets the state returns `E_CARD_NEEDS_POWER_CYCLE` (-11; `E_CARD_WEDGED` is its former
  name, the same value) with nothing sent to the card, after one line sample that may find the
  card released and let a recovery run. Handle it once, as you handle a pulled card: `unmount()`
  (it sends the card nothing in this state), remove power from the card (reseating alone does not
  help), then `mount()` again; the full initialisation of that mount lowers the state, and it
  takes no line sample, so it works on a card that has just been powered. `start()` keeps the
  state across a stop.
- **`E_CARD_BUSY` (-6) is no longer returned.** A busy that outlasts its ceiling is
  `E_CARD_NEEDS_POWER_CYCLE`. The constant stays, so code that tests it compiles and never matches.
- **The busy ceiling is 2000 ms and settable.** `getBusyCeiling()` and `setBusyCeiling(ms)`
  (`SD_INCLUDE_ADVANCED`; 2000
  to 60000; otherwise `E_INVALID_PARAM`; `start()` returns it to the default) govern the write,
  stop, preselect and hand-back waits, and the recovery budget (twice the ceiling plus 12 s per
  call). A wait past the specification's figure (250 ms, 500 ms on SDXC, "the mark") that ends
  before the ceiling is a slow card: it is counted, not failed. `getLongestWaitMs()`,
  `getLastWaitMs()` and `getOverSpecCount()` read the records by wait class, and
  `clearWaitRecords()` zeroes them and the recovery counts.
- **`stop()` returns the hand-back's outcome:** the final unmount's failure if there was one,
  and otherwise `SUCCESS` when the card was left idle or `E_CARD_NEEDS_POWER_CYCLE` when it was
  not (the card still held its line, or a busy reached its ceiling and the card, still
  programming, was sent no `CMD0`). `lastHandBackStatus()` reads it after the worker is gone. A program that discards
  `stop()`'s return does not learn that the card needs power removed.
- **A read whose CMD12 stop is not confirmed no longer stands.** A multi-block read that delivered
  every sector but whose stop reply was not a clean R1 (or whose end could not be confirmed with a
  status check) used to return `SUCCESS` with `getLastCMD18FailPath()` 5; it now fails on path 3,
  and the driver recovers the card and reads the range once more.
- **`probeCardIdle()`** (a test-hook build) checks the card on the wire, whatever the driver
  believes; with the card in `CST_NEEDS_POWER_CYCLE` it takes one line sample and sends no frame.

**What to change:** check `stop()`'s return and handle `E_CARD_NEEDS_POWER_CYCLE` from it as from
any other call. Code that tested `E_CARD_BUSY` should test `E_CARD_NEEDS_POWER_CYCLE`. Code that
used `getWriteTimeout()` as the driver's write wait should read `getBusyCeiling()`, 2000 by
default; `getWriteTimeout()` is the card's own figure from its CSD again (section 26).

---

## 26. Where methods live now: nine flags, and which method is behind which

**Before (v1.7.x):** `getSPIFrequency()`, `isHighSpeedActive()`, `getCardMaxSpeed()`,
`getManufacturerID()`, `getReadTimeout()`, `getWriteTimeout()` and `eraseBlockSectors()` were
in every build; `testCMD13()` was `SD_INCLUDE_RAW`; `setCRCValidation()` was `SD_INCLUDE_DEBUG`.
`setCommandCRCChecking()`, `commandCRCChecking()`, the busy and refusal getters and
`debugSetWriteTimeout()` did not exist in v1.7.0.

**Now:** a new flag, `SD_INCLUDE_ADVANCED`, holds the bounded controls a product may ship to
make an out-of-spec card cooperate, and each method sits behind the flag that matches what it
does (the test is in `CONDITIONAL-COMPILATION-GUIDE.md`). `SD_INCLUDE_ALL` includes it, so a
program that exports `SD_INCLUDE_ALL` changes nothing. A program that names its flags adds the
one in the last column:

| v1.7.x | v2.0.0 | Flag the program now needs |
|---|---|---|
| (not in v1.7.x) | `setCommandCRCChecking()`, `commandCRCChecking()` | `SD_INCLUDE_ADVANCED` |
| `setCRCValidation()` | same name, with a new reading `crcValidation()` | `SD_INCLUDE_ADVANCED` |
| `getSPIFrequency()`, `isHighSpeedActive()` | same names | `SD_INCLUDE_SPEED` (which needs `SD_INCLUDE_REGISTERS`) |
| `getCardMaxSpeed()`, `getManufacturerID()`, `getReadTimeout()`, `getWriteTimeout()`, `eraseBlockSectors()` | same names | `SD_INCLUDE_REGISTERS` |
| `testCMD13()` | `readCardStatusRaw()` | `SD_INCLUDE_RAW` |
| `debugGetWriteRefusedCount()`, `debugGetWriteRefusedSector()`, `debugGetStatusChecksSkipped()` | `getWriteRefusedCount()`, `getWriteRefusedSector()`, `getStatusChecksSkipped()` | `SD_INCLUDE_HEALTH` |
| `debugGetLastBusyMs()`, `debugGetLastBusyPolls()`, `debugGetLastBusyTimedOut()`, `debugGetLastBusyTicks()`, `debugGetLastBusyTicksMs()` | `getLastBusyMs()`, `getLastBusyPolls()`, `getLastBusyTimedOut()`, `getLastBusyTicks()`, `getLastBusyTicksMs()` | `SD_INCLUDE_HEALTH` |
| `debugSetWriteTimeout()` | removed: `setBusyCeiling()` covers the write wait up to 60 s | `SD_INCLUDE_ADVANCED` for `setBusyCeiling()` |

`cardState()` is in every build. `getBusyCeiling()` and `setBusyCeiling()` are new in v2.0.0 and
sit behind `SD_INCLUDE_ADVANCED` as a pair. The wait records and the recovery counts
(`getLongestWaitMs()`, `getRecoveryCounts()` and the rest, section 25) are written and held only
in an `SD_INCLUDE_HEALTH` build, which is also the flag that reads them.

`getWriteTimeout()` reports the card's write timeout as Physical Layer 4.6.2.2 gives it from
the CSD: 250 ms for an SDHC card, 500 ms for an SDXC card, and for an SDSC card 100 times the
typical program time or 250 ms, the lower. v1.7.0 reported 500 ms for every SDHC and SDXC card,
and for an SDSC card at least 250 ms and up to 30 s, so a program that sized a wait from it now
sees 250 ms on an SDHC card. It does not report the driver's busy ceiling,
which `getBusyCeiling()` does. The driver's own write wait ran to the busy ceiling in v1.7.x as
well and still does, for every card class.

**What to change:** add the flag in the last column to the program's `#pragma exportdef` lines
for each method it calls, and rename `testCMD13()` and the `debugGet*` calls in the table. A
program that read `getWriteTimeout()` to learn the driver's wait reads `getBusyCeiling()`.

---

## 27. A single-sector read sends no CMD13; a stop reply off the byte grid is read from its first 0 bit

**Before (v1.7.x):** every single-sector read ended with a CMD13 status check once its CRC-16
passed, and `lastStatusUnverified()` had a bit for it, `SU_READ_SECTOR` (`$01`).

**Now:** a single-sector read sends no CMD13. A read that fails sends a data error token instead
of the block, whose four low bits are the same error bits as the status (Physical Layer 7.3.3.3),
so a block whose start token arrived and whose CRC-16 passed is a complete read. The CMD13 after
a write (7.2.4) and after a multi-sector read stays. `SU_READ_SECTOR` is gone and bit `$01` is not
used; `SU_READ_SECTORS` and the write bits keep their values. On a card with `CW_CMD13_UNRELIABLE`
a single-sector read no longer counts in `getStatusChecksSkipped()`, since it asks for no status.

A CMD12 stop whose reply the card sends a few bits after a byte boundary (`$84 $7F` is the R1
`$08` one bit late) is now read as the R1 it is, where the driver used to record the byte after
the first one. `getLastCMD12R1()` holds the realigned R1, the capture keeps the raw bytes, and
`getStopReplyShifts()` (`SD_INCLUDE_HEALTH`) counts such stops. The stop is judged as before, so
a reply of `$08` still leaves the end unconfirmed and the read is recovered and made again.

**What to change:** a program that tests `lastStatusUnverified() & sd.SU_READ_SECTOR` stops
compiling: delete the test, since a single-sector read has nothing to skip. A program that counted
on a CMD13 after a single-sector read (a CMD13 capture or reply read after one, such as
`getLastCMD13()`) must send the check itself with `readCardStatusRaw()`.

---

## Summary: what actually breaks

1. Any comparison of `readSectorsRaw()`/`writeSectorsRaw()`'s return against the requested
   sector count -- rewrite to compare against `SUCCESS`/0, and read
   `lastRawSectorCount()` for the count.
2. Code that writes raw sectors below a mounted volume's boot sector -- now refused with
   `E_METADATA_PROTECTED`; use `initCardOnly()` or `unmount()` first if that write is
   intentional.
3. Code that uses a file or directory handle as an array index, or expects handles to be
   0 to `MAX_OPEN_FILES`-1. Use `h & sd.HANDLE_SLOT_MASK` or your own mapping.
4. A `fileSizeHandle(h) < 0` or `tellHandle(h) < 0` error test: it is wrong for a file of
   2 GB or more. Use `sd.isHandleError()`.
5. Code that ignores a failed `closeFileHandle()`: the handle now stays open, holding its
   slot, until it is closed again or the card is unmounted. And no handle survives an
   `unmount()`.
6. A test for `E_INVALID_HANDLE` after `readDirectoryHandle()` or `closeDirectoryHandle()`
   on a file handle, or after `writeHandle()` on a read handle: that is now
   `E_WRONG_HANDLE_KIND` (-93). `E_NOT_A_DIR_HANDLE` still compiles, as an alias.
7. `rename()` or `moveFile()` on a file that is still open: now refused with `E_FILE_OPEN`.
   Close the handle first.
8. A negative count to `readHandle()` or `writeHandle()`: now `E_INVALID_PARAM`, not 0.
9. A volume with inconsistent boot-sector sizes, more sectors than its partition, or a root
   directory cluster that the volume does not have or does not hold in use: `mount()` now
   returns `E_NOT_FAT32`.
10. `moveFile()` tests for `E_FILE_NOT_FOUND` that meant "destination is not a directory"
    or "already there": now `E_NOT_A_DIR` and `E_FILE_EXISTS`.
11. A create or rename with a name longer than 8.3 or with a forbidden character: now
    `E_INVALID_PARAM`, where the name used to be cut to fit.
12. A test for `E_DISK_FULL` from `createFileNew()`: the create takes no cluster, so the
    first `writeHandle()` returns it.
13. Writing to, renaming or moving a read-only file: `openFileWrite()`, `compactFile()`,
    `rename()` and `moveFile()` now return `E_FILE_PROTECTED`.
14. `deleteFile()`, `rename()` or `moveFile()` of `.` or `..`: now `E_INVALID_PARAM`.
15. Opening a file with a size and no first cluster, or a directory entry other than `..`
    with no first cluster: now `E_BAD_CHAIN`.
16. Code that parsed `fileName()` at its first space: it now returns the whole stored name,
    with a directory's extension.
17. A raw read or write at or past `cardSizeSectors()`, or a multi-sector range that reaches
    past it: now `E_INVALID_PARAM` at once, with nothing sent to the card. Before, the result
    was whatever the card did: `E_IO_ERROR`, `E_BAD_RESPONSE`, or `E_TIMEOUT` after a wait of
    up to a second on a card that stayed silent.
18. `deleteFile()` of a directory that a directory handle has open, or that is a cog's
    working directory: now `E_FILE_OPEN`, checked before `E_DIR_NOT_EMPTY`. Close the handle
    or change directory first.
19. A `readDirectoryHandle()` loop on a directory with a cyclic cluster chain: it now ends
    with `E_BAD_CHAIN` (check `ERROR()` after the loop) instead of listing for ever; and a
    call retried after a failed read no longer skips a sector.
20. `E_DIR_FULL` from `createFileNew()`, `newDirectory()` or `moveFile()`: a full directory now
    grows, so it is returned only at the 65,536-entry size limit. A full directory on a
    volume with no free cluster returns `E_DISK_FULL`.
21. Nothing breaks, but `stop()` now sends the card `CMD0` and clocks it before halting the
    worker: it can take up to a few seconds longer when the card is pulled or needs a power
    cycle, and the SPI pins are high-Z afterwards (section 17); its return is now the
    hand-back's outcome too (section 25).
22. Code that reads `volumeLabel()` after `unmount()` or `stop()`: it is now an empty string,
    not the departed card's label (section 18). Code that reads the FSInfo sector raw: after a
    session on a volume found unclean it still holds the count the previous session left until
    a scan has completed and the next `sync()` or `unmount()` has written it, and
    after a session that changed neither the count nor the hint it is not rewritten at all.
23. Code that relied on `deleteFile()` of an empty file to free the clusters its entry named
    (it frees none), on `seekHandle()` returning `E_END_OF_FILE` for a short chain (it returns
    `E_BAD_CHAIN`), on `fileFragments()` counting an empty file (it returns 0), or on `openFileWrite()` opening a
    file whose chain cycles (`E_BAD_CHAIN`; section 19).
24. Code that read `fileName()`, `fileSize()` or `attributes()` after a call other than a
    listing, an open or a create (`deleteFile()`, `rename()`, `changeDirectory()`,
    `newDirectory()`, `moveFile()`, `openDirectory()`, `fileFragments()`, `isFileContiguous()`,
    `compactFile()`), that expected one cog's async operation to refuse another cog's async
    start, that tested `cancelAsync()` for `SUCCESS` after a failed operation, that handles
    lifecycle failures without `E_DRIVER_BUSY`, or that used `debugLockState()`,
    `debugGetAsyncState()` or `workerMailbox()`; see section 20.
25. Code that called `setDate()` before `start()`, or once and then relied on the date across a
    `stop()` and `start()`: the date is now set only in a running session and ends with it, so
    call `setDate()` after each `start()` or first `mount()`. A `setDate()` from a cog with its
    own async operation outstanding returns `E_ASYNC_BUSY`; see section 21.
26. Code that called `freeSpace()` expecting the FAT to be counted (a check against the
    volume, a leak test, a timing of the scan): call `freeSpaceExact()`. Code that treated a
    `SUCCESS` from `writeSectorsRaw()` with a full `lastRawSectorCount()` as proof the card
    reported no fault: it can now see `E_IO_ERROR`; see section 22.
27. Code that treated `E_NO_CARD` from `mount()` or `initCardOnly()` as "check the socket":
    after a write that ended with the card busy past its ceiling, in a session whose init had
    succeeded, the same silence now returns `E_CARD_NEEDS_POWER_CYCLE` (formerly
    `E_CARD_WEDGED`, the same value); see sections 23 and 25. Unmount, remove power from the card
    (not reseat it), then mount again. `E_NO_CARD` itself means "no card, or a card that does not
    respond: if a card is inserted, power-cycle it": a card left busy before this session still
    reads `E_NO_CARD`.
28. Code that kept the driver's start to one cog (section 24): that is no longer needed. Code that
    treated `E_CRC_ERROR` from `writeSectorsRaw()` as a block lost: the driver now writes a
    refused block again first. Code that tested `volumeFlagsAtMount()` for exactly zero: mask it
    (two new bits, section 24). A program that assumed the formatter puts the partition at sector
    8192 and the FATs 32 sectors in: read the MBR and `BPB_RsvdSecCnt` (sections 8 and 24).
29. Code that discarded `stop()`'s return, or tested `E_CARD_BUSY` (it is no longer returned; a
    busy that outlasts its ceiling is `E_CARD_NEEDS_POWER_CYCLE`), or assumed a write's busy
    gave up at 1000 ms (the default ceiling is 2000 ms, settable): see section 25.
30. A program that names its flags and calls a method in the table of section 26: add the flag
    that table gives, and use the new names `readCardStatusRaw()`, `getLastBusyMs()` and its
    siblings.
31. A program that tests `lastStatusUnverified() & sd.SU_READ_SECTOR`, or reads
    `getLastCMD13()` after a single-sector read: a single-sector read sends no CMD13 and the bit
    is gone (section 27).

Everything else about these two methods -- their parameters, and the shape of a partial
transfer -- is unchanged.
