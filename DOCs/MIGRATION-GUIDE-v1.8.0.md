# Migration Guide -- P2-uSD-FAT32-FS v1.8.0

If you have code written for v1.7.x, this guide covers what changed in v1.8.0 for the raw
multi-sector calls, for file and directory handles, for file sizes and positions of
2 GB and over, for a failed close and an unmount with handles open, and for three handle
refusals: the wrong kind of handle, renaming or moving an open file, and a negative count.

For the full picture of how error reporting now works, see
[ERROR-HANDLING-GUIDE.md](ERROR-HANDLING-GUIDE.md).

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
returned the pool slot itself, 0 to `MAX_OPEN_FILES`-1. In v1.8.0 they return a token: the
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
past 2 GB, and seeks and appends in it went wrong. In v1.8.0 files work up to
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

In v1.8.0 a close that cannot write keeps the handle open: it is still valid, still holds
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
file handle returned `E_INVALID_HANDLE` (-91). In v1.8.0 both directions return -93, renamed
`E_WRONG_HANDLE_KIND`, and the handle stays open. `E_NOT_A_DIR_HANDLE` is kept as an alias
with the same value. `writeHandle()` on a handle opened for reading is the wrong kind of
handle too: it returned -91 in v1.7.x and returns -93 in v1.8.0, and the read handle stays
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
into the directory slot the file had left. In v1.8.0 they return `E_FILE_OPEN` (-47), as
`deleteFile()` always has, when any read or write handle has the file open, and the file
is left as it was. `rename()` also refuses a directory that `openDirectory()` has open.

**A negative count is `E_INVALID_PARAM` (-94).** In v1.7.x `readHandle()` and
`writeHandle()` with a negative count returned 0, which a read loop takes as end of file.
In v1.8.0 they return `E_INVALID_PARAM`, transfer nothing and leave the position unchanged;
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
- Code that passes a count computed by subtraction (`last - first`) can now get -94 where
  it used to get 0. Check the count, or treat -94 as the caller error it is.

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

Everything else about these two methods -- their parameters, and the shape of a partial
transfer -- is unchanged.
