# Migration Guide -- P2-uSD-FAT32-FS v1.8.0

If you have code written for v1.7.x, this guide covers what changed in v1.8.0 for the raw
multi-sector calls, for file and directory handles, and for file sizes and positions of
2 GB and over.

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

Everything else about these two methods -- their parameters, and the shape of a partial
transfer -- is unchanged.
