# SD Card Driver — Error Handling Guide

*micro_sd_fat32_fs.spin2*

**How to find out what went wrong, and what to do about it.**

This is the single reference for detecting and responding to errors from the driver. The
tutorial shows the happy path; this document covers everything after it.

---

## Table of Contents

1. [The One Rule](#the-one-rule)
2. [ERROR() — the per-cog outcome slot](#error--the-per-cog-outcome-slot)
3. [Return values that need a second question](#return-values-that-need-a-second-question)
4. [handleError() — why a read or write came up short](#handleerror--why-a-read-or-write-came-up-short)
5. [lastFlushError() — failures with no caller to return to](#lastflusherror--failures-with-no-caller-to-return-to)
6. [Operations that can partially succeed](#operations-that-can-partially-succeed)
7. [If the card is pulled — what is lost, and when](#if-the-card-is-pulled--what-is-lost-and-when)
8. [Booleans and status codes never mix](#booleans-and-status-codes-never-mix)
9. [Async is one operation, owned by one cog](#async-is-one-operation-owned-by-one-cog)
10. [Error code reference](#error-code-reference)
11. [Checklist by program shape](#checklist-by-program-shape)

---

## The One Rule

**Reading never changes state. Operations do.**

Every error accessor in this driver follows it. `ERROR()`, `handleError()` and
`lastFlushError()` can all be read as many times as you like without consuming anything;
each is overwritten only by the next operation that owns it, or — for `lastFlushError()` —
by an explicit clear.

That rule exists because the alternative generates support questions forever. If one
accessor cleared on read and another did not, every program would eventually read the
wrong one twice and get a lie the second time.

---

## ERROR() — the per-cog outcome slot

```spin2
status := sd.ERROR()
```

Each cog has its own slot, so cogs never overwrite each other's results.

**Write-on-exit.** Every method that issues a command records its outcome here on *every*
exit path — success as well as failure. So `ERROR()` describes **the operation you just
performed**, not the last failure since boot:

```spin2
  handle := sd.openFileRead(string("DATA.TXT"))
  if handle < 0
    debug("Open failed: ", sdec(sd.ERROR()))       ' describes THIS open
```

Before write-on-exit, a stale error from twenty operations ago could still be sitting in
the slot, and a program checking `ERROR()` after a successful call would act on it.

**Pure accessors are exempt, by design.** These read state and issue no command, so they
never touch the slot:

`fileName()`, `fileSize()`, `attributes()`, `volumeLabel()`, `sectorsPerCluster()`,
`clusterBytes()`, `isComplete()`, `handleError()`, `lastFlushError()`, and `ERROR()` itself.

`getDate()` is not one of them: it is a request the worker serves, and it writes its outcome
to the slot like every other request (`SUCCESS`; `E_NOT_MOUNTED` outside a session, where it
still returns the mount default; `E_ASYNC_BUSY` from a cog whose own async operation is
outstanding).

Without that carve-out, diagnosing an error would erase it — a `debug(sd.fileName())`
between a failed `openFileRead()` and the `ERROR()` check would store `SUCCESS` over the
thing you were trying to look at.

---

## Return values that need a second question

Most methods return a status directly and need nothing more. A few return a **count** or a
**pointer**, and for those the return value alone cannot always distinguish success from
failure. Each has a designated second question:

| Method | Ambiguous return | Ask |
|---|---|---|
| `readHandle()` | a positive count shorter than requested | `handleError(handle)` |
| `writeHandle()` | a positive count shorter than requested | `handleError(handle)` |
| `readDirectoryHandle()` | `0` — end of directory *or* a failed read (`E_FILE_NOT_FOUND` is the clean end and stays the answer on every later call; anything else is the read's own code or `E_BAD_CHAIN`) | `ERROR()` |
| `readDirectory()` | `0` — no such entry *or* a failed read | `ERROR()` |
| `readSectorsRaw()` | returns a **status**, not a count — see below | `lastRawSectorCount()` |
| `writeSectorsRaw()` | returns a **status**, not a count — see below | `lastRawSectorCount()` |
| `freeSpace()` | `0` — genuinely full *or* an incomplete scan (the scan runs only while the driver holds no count) | `ERROR()` |
| `freeSpaceExact()` | `0` — genuinely full *or* an incomplete scan | `ERROR()` |
| `eofHandle()` | `TRUE` — at EOF *or* the query failed | `ERROR()` |
| `isFileContiguous()` | `FALSE` — fragmented *or* the query failed | `ERROR()` |
| `attemptHighSpeed()` | `FALSE` — card declined *or* could not be asked | `ERROR()` |
| `checkCMD6Support()` | `FALSE` — SD 1.x *or* SCR unreadable | `ERROR()` |
| `checkHighSpeedCapability()` | `FALSE` — no such function *or* unaskable | `ERROR()` |

For the capability queries, a card that genuinely lacks the feature reports `SUCCESS` —
"no" is a real answer, not an error. Only "could not ask" sets an error code.

---

## handleError() — why a read or write came up short

```spin2
status := sd.handleError(handle)
```

`readHandle()` and `writeHandle()` return a byte **count**. A partial count is *positive*,
so this loop — the one the tutorial shows — ends identically at a clean end of file and on
a card failure part-way through:

```spin2
  repeat while (n := sd.readHandle(h, @buf, 512)) > 0
    process(@buf, n)
```

A file truncated 40% in is processed as a complete file. `handleError()` is what tells
them apart:

```spin2
  repeat while (n := sd.readHandle(h, @buf, 512)) > 0
    process(@buf, n)
  if sd.handleError(h) <> 0
    debug("Read failed part-way: ", sdec(sd.handleError(h)))
```

**Attributed to the handle**, so it is unambiguous with several files open, and it is not
disturbed by another cog's work.

**Write-on-exit, same as `ERROR()`.** Every `readHandle()`/`writeHandle()` on that handle
sets it — `SUCCESS` included — so it always describes the most recent one. A genuine end
of file reports `SUCCESS`.

**Read it before you close.** Closing returns the slot to the pool; a closed handle
reports `E_INVALID_HANDLE`, not a misleading `SUCCESS` — and keeps reporting it after the
slot has been given to another open, rather than answering for that file.

### Read and write follow the same rule

| | Nothing transferred | Some bytes transferred, then failure |
|---|---|---|
| `readHandle()` | returns the **negative code** | returns the partial count |
| `writeHandle()` | returns the **negative code** | returns the partial count |

Once any byte has been transferred, both return the count rather than an error — otherwise
the caller loses track of how much of the file is valid, and `handleError()` carries the
reason. When *nothing* was transferred there is no count worth returning, so both return
the error code.

### `readSectorsRaw()` / `writeSectorsRaw()` return a STATUS, not a count (v2.0.0 breaking change)

Before v2.0.0 these two returned a sector count, and a caller comparing that count to the
number requested could not tell a genuine full transfer from a full-looking count sitting
beside a broken worker — `SD_RT_write_integrity_tests #13` passed that way with
the worker guard broken. They no longer return a count at all:

```spin2
  status := sd.readSectorsRaw(lba, 8, @buf)
  if status == SUCCESS
    ' all 8 sectors are in your buffer and validated
  else
    ' fewer than 8 may have validated -- ask lastRawSectorCount() how many
    n := sd.lastRawSectorCount()
```

`SUCCESS` (0) means every sector you asked for arrived and was validated. Anything else is the
negative error code, the same shape `readHandle()`/`writeHandle()` use. The count — how many
sectors actually validated (read) or were acknowledged by the card (write) before the transfer
stopped — is a separate question, answered by `lastRawSectorCount()`, which describes the calling
cog's most recent raw multi-sector call and is overwritten by that cog's every call to either
method, success or failure. Each cog has its own count.

A full validated transfer can still carry a fault: every sector can arrive and match its own
data CRC, and **then** the card reports a fault about *itself* in the status check that follows
the transfer. `lastRawSectorCount()` reads the full count, but `status` is non-zero — the data is
there and is validated, the card is telling you it is unwell. Use the data; treat the card as
suspect.

Two status reports after a transfer that ends exactly on the card's last sector are not taken as
faults, and the call returns `SUCCESS`. After a multi-sector read, out of range alone, which the
SD specification tells the host to ignore there (§4.3.3). After a `writeSectorsRaw()` call, of
any count including one, R1 `$40` (parameter error) with status `$80` (out of range) and no other
bit, once every block was accepted and the stop completed. One card has so far been seen to send
that after every such write ending on its last sector. The driver reads it as the
card's address counter stepping past the card's end; the specification also allows reading it as
a failed programming of the last block, and gives no rule to ignore it on a write. So that
`SUCCESS` means the card accepted every block, not that the last one is proven programmed. A
`writeSectorRaw()` (CMD24) write and any other status error are not affected. `getLastCMD13()` still shows
the bits the card sent.

**This is why `0` is trustworthy.** A zero from `readHandle()` means a genuine end of file
and nothing else; a zero from `writeHandle()` means you asked it to write nothing. Both
`repeat while n > 0` and `repeat until n == 0` therefore stop for the right reason. Before
v1.7.0 a read that failed on its very first sector returned `0`, which made a dying card
indistinguishable from a finished file — see the migration guide.

### The write contract: a short count is never benign

When a write fails part-way, after some bytes were accepted, `writeHandle()` returns the
**partial count** and leaves the reason in `handleError()`. It returns a negative code only
when nothing was accepted. This is the C `fwrite` property, not the POSIX `write(2)` one:
in POSIX a short write is routine and signals nothing, but here **a count shorter than
you asked for always means something failed** — a card fault, a full disk
(`E_DISK_FULL`), a bad cluster chain (`E_BAD_CHAIN`) or a file at its size limit
(`E_FILE_TOO_LARGE`) — and `handleError()` says which. The count alone is a reliable
trigger to ask.

### Sizes and positions are unsigned, up to 4 GB − 256

FAT32 stores a file's size as an unsigned 32-bit value. The driver treats every size and
position the same way, so files of 2 GB and over read, seek, write and append normally.
Both stop at `MAX_FILE_SIZE` (`$FFFF_FF00`, 4 GB − 256):

- A write that would pass it writes the bytes that fit, returns that partial count, and
  `handleError()` reports `E_FILE_TOO_LARGE`. At the cap itself, nothing is accepted and the
  return is `E_FILE_TOO_LARGE`.
- Opening a file whose directory entry gives a size above the cap (only another system can
  write one) is refused with `E_FILE_TOO_LARGE`. FAT32 itself allows 4 GB − 1, so a file a
  desktop wrote at 4 GB − 255 to 4 GB − 1 bytes cannot be read or written here. Tools that
  split large files for FAT32 can cut every piece at exactly 4 GB − 1, so split to a smaller
  size for a card the P2 will read. Such a file still lists, and `deleteFile()`, `rename()`
  and `moveFile()` work on it. To find one while listing a directory, compare `fileSize()`,
  which is unsigned, with the cap: `sd.fileSize() +> sd.MAX_FILE_SIZE`.
- `createFileContiguous()` with a size above the cap is refused with `E_FILE_TOO_LARGE`
  before anything is allocated.
- `seekHandle()` refuses any position above the file's size with `E_END_OF_FILE`, as
  before. No size is above the cap, so no position is either. It also walks the file's
  cluster chain, so a link the volume cannot have returns `E_BAD_CHAIN`, and a chain that
  ends before a position inside the file's size returns `E_BAD_CHAIN` too (the entry and
  the chain disagree); `E_END_OF_FILE` is only for a position above the size.
- `openFileRead()` and `openDirectory()` return `E_BAD_CHAIN` for an entry that names a first
  cluster the volume does not have, and for a path through a directory whose chain is
  cyclic. `openFileRead()` also returns it for a file with a size and no first cluster (an
  empty file may carry cluster 0), and `changeDirectory()`, `openDirectory()` and a path
  through a directory entry other than `..` with a first cluster of 0 return it too: only
  `..` holds 0 (it means the root).
- `openFileWrite()`, `compactFile()`, `rename()` and `moveFile()` of a file with the read-only
  attribute return `E_FILE_PROTECTED`, and nothing is opened or changed (`rename()` also
  refuses a read-only directory).
- `deleteFile()`, `rename()` (the old name) and `moveFile()` return `E_INVALID_PARAM` for a
  path whose last component is `.` or `..`, and change nothing.

**Test a size or a position with `isHandleError()`, not with `< 0`.** `tellHandle()` and
`fileSizeHandle()` return an unsigned value or an error code. A size of 2 GB or more is
negative as a signed long, so `if sd.fileSizeHandle(h) < 0` treats a large file as a
failure. The driver reserves the top 255 values for error codes: every error code lies
from −1 to −255, and no size or position can take one of them. `isHandleError(value)`
returns TRUE exactly for that band.

```spin2
size := sd.fileSizeHandle(h)
if sd.isHandleError(size)
    debug("size query failed: ", sdec(size))
else
    debug("size: ", udec(size))           ' udec: the value is unsigned
```

Counts from `readHandle()` and `writeHandle()` are never larger than the count you asked
for, so `< 0` stays a correct test for them; `isHandleError()` gives the same answer. Compare
sizes and positions in your own code with the unsigned operators `+<`, `+<=`, `+>`, `+>=`
and divide them with `+/`.

Why a partial count rather than a bare error: it tells the caller how much of the file is
valid. (A survey of FAT stacks found the same split: POSIX-style layers, including the
ESP-IDF FAT filesystem layer, return a partial count; FatFs, SdFat and littlefs return a
self-describing value instead. Both are defensible; this driver chose the first and
supplies the second half of the answer through `handleError()`.)

**A failed write is not forgotten.** A sector that fails to reach the card stays marked
dirty in the handle's buffer. The next operation that needs that buffer tries again and,
if it fails again, reports the failure; and the directory entry is **never updated to a
size the card does not hold**. So the failure cannot quietly vanish behind a later
success — the data is either still waiting to be written, or the failure is reported.

**`closeFileHandle()` reports what you walked past.** It latches the *first* failure the
handle saw. If the close itself succeeds but an earlier read or write on that handle
failed, the close returns that earlier code instead of `SUCCESS`; a failure during the
close itself takes precedence, because it describes the state the file is left in. So a
`SUCCESS` from `closeFileHandle()` means every byte handed to the handle reached the card
and the directory entry describes it. The latch is per handle, never per cog, and reading
it does not clear it.

**A failed close keeps the handle open.** When the close cannot write the buffered data or
the directory entry, it returns that error and leaves the handle exactly as it was: still
valid, still holding the unwritten data, at the same position and size. Close it again once
the cause is resolved. A close that then writes everything releases the handle.

A failure return alone does not say whether the handle was kept. Ask `handleError(h)`:
`E_INVALID_HANDLE` means the close released it (the close landed and the status is an
earlier failure on the handle, or the handle was not open to begin with); anything else
means the handle is still open with its data.

```spin2
  status := sd.closeFileHandle(h)
  if status <> sd.SUCCESS and sd.handleError(h) <> sd.E_INVALID_HANDLE
    ' kept: the close itself failed and the data is still buffered.
    ' Resolve the cause, then close again.
    status := sd.closeFileHandle(h)
```

A close's own failure is reported once, by the close that returns it, so it does not stay
in the latch: a retried close that writes every byte returns `SUCCESS`, unless an *earlier*
failure (a short read or write you walked past) is still latched, in which case that is
what the successful close returns. A handle you never retry holds its slot until
`unmount()` or `stop()`, which make one last attempt and then release it.

**Unmount releases every handle.** `unmount()` (and `stop()`, which unmounts) first writes
each write handle's buffered data and directory entry, then releases every handle, file or
directory, including one whose final write failed. Once unmounted the card may be removed
or swapped, so buffered data must never survive to be written to a different card: that
data is discarded, and the failure is what `unmount()` returns. Afterwards every handle
method returns `E_NOT_MOUNTED`, `handleError()` returns `E_INVALID_HANDLE`, and no handle
from before the unmount is accepted after the next `mount()`. `unmount()` returns the first
failure of its own steps; if every step succeeded, it returns instead the first earlier
failure latched on an open handle (a short write the caller walked past), as
`closeFileHandle()` would. Only one such failure is returned: close each handle yourself
first if you want every handle's own report.

---

## lastFlushError() — failures with no caller to return to

```spin2
status := sd.lastFlushError()
sd.clearFlushError()
```

If you write and then simply stop, the driver notices the card has been idle for 200 ms
and flushes your buffers on its own. **For a program that writes without explicit syncs,
that is the path the data actually takes.**

That flush is started by the worker cog itself, so there is no call of yours for it to fail
on. If it fails, nothing you call afterward will tell you: the data never reached the card,
and every later operation still reports success. Polling this is the only way to find out.

```spin2
  repeat idx from 0 to 999
    sd.writeHandle(handle, @data_point, DATA_SIZE)

    if idx // 100 == 99
      if sd.lastFlushError() <> 0
        debug("Background flush failed: ", sdec(sd.lastFlushError()))
        sd.clearFlushError()
        sd.syncHandle(handle)             ' the data is still buffered -- retry explicitly
```

It keeps the **first** failure, not the most recent — flushes run on a timer, so a later
clean one would otherwise erase the report before you looked. Reading does not clear it;
call `clearFlushError()` once handled.

**A failed flush leaves the handle dirty**, so the data is still in the driver's buffer and
a later `syncHandle()` or `closeFileHandle()` can still land it. `unmount()` and `stop()`
are the exception: they make one last attempt and then release the handle.

A flush cut short because one of your commands arrived is **not** a failure and is not
reported — the buffers stay dirty and the next idle window picks them up.

---

## Operations that can partially succeed

These do not complete atomically. Check the return, and understand what state a failure
leaves behind:

| Operation | On failure |
|---|---|
| `writeHandle()` | partial count if any byte was accepted, else the error code; the bytes counted but unflushed stay in the handle buffer |
| `readHandle()` | partial count if any byte moved, else the error code; position advanced only by what was delivered |
| `sync()` | continues through every open write handle, reports the **first** error; failed handles stay dirty, so a later `sync()` retries them |
| `syncHandle()` | the handle stays dirty; the data is still recoverable |
| `closeFileHandle()` | the handle stays open and dirty; close it again to retry |
| `unmount()` / `stop()` | reports the failure; the shutdown still completes, and every handle is released, so data that could not be written is lost |
| `freeSpace()` / `freeSpaceExact()` | a scan that stopped part-way returns 0 rather than a plausible-but-wrong count |
| `deleteFile()` | the file is left **intact** rather than half-deleted |
| `rename()` / `moveFile()` | the original is left in place; the file never exists in two directories |
| `createFileNew()` | the entry names first cluster 0 until the first write allocates one; a first write that cannot allocate leaves it at 0 |
| `deleteFile()` / `moveFile()` and long names | the long-name entries a PC left before the short entry are marked deleted after the short entry; if that fails the file is still deleted or moved, the call returns the failure, and the entries stay behind as orphans |
| `rename()` and long names | the new short entry is written first, then the long-name entries are marked deleted. If the short-entry write fails the call returns the failure and the file keeps its old name and its long name. If marking the long-name entries fails, the file is renamed, the call returns the failure, and the long-name entries stay as orphans (their checksum is the old name's) |
| `createFileContiguous()` | the entry is written with size 0 and first cluster 0 and the handle holds the reservation until the first sync with data; a close or `unmount()` with the file still empty frees the reservation. A card removed before that first sync leaves the reserved clusters allocated and reached by no entry (a lost chain for fsck) |

The governing rule behind the last few: **a leak costs space, a cross-link costs data.** On
any partial failure the driver would rather strand a cluster than hand the same cluster to
two files.

---

## If the card is pulled — what is lost, and when

The microSD socket has no card-detect pin, so the driver learns a card is gone only when
an access to it fails. By then the only question that matters is what had already reached
the card. The driver holds exactly three kinds of not-yet-written state, and one kind it
writes at once.

| State | Where it waits | Reaches the card when |
|---|---|---|
| **Tail of a write handle's data** — the last partial sector, or a final full sector if the write ended exactly on a 512-byte boundary | the handle's 512-byte buffer, marked dirty | the next write moves past that sector, or on `syncHandle()`, `syncAllHandles()`, `sync()`, `closeFileHandle()`, the 200 ms idle flush, or `unmount()`/`stop()` |
| **Directory entry** — the file's size and modification time | RAM only; on the card it still holds the size from the last sync (a newly created file: 0) | `syncHandle()`, `syncAllHandles()`, `sync()`, `closeFileHandle()`, the idle flush, `unmount()`/`stop()` |
| **FSInfo** — the free-cluster count and next-free hint | RAM only | `sync()`, the idle flush, `unmount()`/`stop()`. Not `syncHandle()` or `closeFileHandle()` |
| **FAT (the cluster chain)** — *written at once* | nowhere | both FAT copies are written, synchronously, as each cluster is allocated; the chain on the card always reflects every allocation |

Full sectors are written to the card as the write moves on to the next one, so what is
exposed is the tail, not the whole write.

**What each pull costs**

| Pulled | Result |
|---|---|
| After writes, before any sync or close, and less than 200 ms after the last driver call | The buffered tail is lost. The file shows its **old size** — 0 bytes for a file created this session. Sectors already written are on the card inside the file's cluster chain but beyond the recorded size, so no normal reader sees them |
| 200 ms or more after the last driver call, when the idle flush has run | Nothing lost, provided the flush **succeeded**. It runs on its own, with no caller to return a failure to — poll `lastFlushError()` |
| After `syncHandle()` / `sync()` | Nothing lost for the synced handles |
| After `closeFileHandle()` | The file is complete. Only the FSInfo free-space count may be stale. The next mount finds the volume marked in use (`VF_NOT_CLEAN`) and takes the count as unknown; a scan that completes (`freeSpaceExact()`, or `freeSpace()` while the count is unknown) gives the driver the exact count, and the next `sync()` or `unmount()` writes it. The volume stays flagged until fsck repairs it, so each later session mounts with an unknown count until a scan has run |
| After `unmount()` or `stop()` | Nothing lost, provided it returned `SUCCESS`; the card is released and may be removed or swapped. On a failure, the data that could not be written was discarded with its handle |
| During a sector write | That sector may be partly programmed. No software can prevent this, and the driver has no journal to roll it back |

Two things move the idle flush further away than it looks. **The 200 ms timer restarts on
every command the worker completes** — a read, a directory query or a write on another
handle all count — so a program that keeps the driver busy never reaches an idle flush. And
the flush is cancelled, to be retried at the next idle window, if a command arrives while
it is running.

**What this does and does not protect**

- A failed flush leaves the handle dirty and the data in the driver's buffer, so while the
  card is still present a later `syncHandle()` or `closeFileHandle()` can still land it.
  Once the card is *gone* the buffered bytes exist only in RAM and cannot be saved.
- Creating a file and writing to it is a sequence of independent sector writes, not one
  atomic operation. A pull between them can leave an allocated cluster that no file owns.
  That costs space, not data, and the fsck utility (`SD_FAT32_fsck`) frees it.
- A `closeFileHandle()` whose final flush fails keeps the handle open (see above), so you
  can retry the close. `unmount()` and `stop()` do not keep it: a handle whose last write
  fails there is released, and its buffered bytes are lost.

**The practical rule.** If data must survive an unannounced pull, call `syncHandle()`
(or `sync()`) at your checkpoints: a record is durable once the call returns `SUCCESS`.
A sync costs up to three sector operations per dirty handle — the data sector, then a
read and a write of the directory sector — so sync at the cadence your data needs, not
after every byte. The idle flush is a safety net for the "write, then walk away, then
pull" case, not a substitute for a checkpoint when something must be durable before the
next line of code runs.

---

## Booleans and status codes never mix

**A method returns either a boolean or a status code, never both.**

This is not a style preference. In Spin2 `TRUE` is `-1`, and `E_TIMEOUT` is also `-1` —
the same 32 bits. A method returning "TRUE, FALSE, or a negative error" has no correct
call form: `if sd.eofHandle(h)` treats every error as end-of-file, and
`if sd.eofHandle(h) < 0` treats the normal at-EOF case as an error. Two of the three
encodings collide and no comparison rescues it.

So the boolean methods return an honest boolean and the reason lives in `ERROR()`. Where a
boolean-returning method has an answer *and* a status to report, the answer is the return
value and the status reaches you through `ERROR()`.

`SUCCESS` is `0`, which is also `FALSE`. That is why a status-returning method is tested
with `<> SUCCESS`, never with `NOT`.

---

## Async is one operation per cog, owned by that cog

Each cog has its own mailbox slot, so **each cog may have one async operation outstanding, and
several cogs may have one at once**. One cog's operation never blocks or refuses another cog's
call. `E_ASYNC_BUSY` is per cog, and is defined in every build: it is returned to every call
from a cog whose own async operation is outstanding (in flight, or answered and not yet
collected), and such a refusal never changes the pending result.

So the owning cog gets `E_ASYNC_BUSY` from its own other calls: a second `start*()`,
`readHandle()`, `closeFileHandle()`, `unmount()`, or any other call made while that cog's
async operation is outstanding, except `isComplete()`, `getResult()`, `cancelAsync()` and
`stop()` (which cancels the operation first). Collect with `getResult()` or cancel first. In a
build without `SD_INCLUDE_ASYNC` it is returned only to a cog whose id still carries a request
a stopped program left in flight. Info getters that return a value rather
than a status (`tellHandle()`, `fileSizeHandle()`) return the code itself, which
`isHandleError()` recognises; boolean and
count getters return their safe value (`eofHandle()` TRUE, counts 0) with `ERROR()`
holding `E_ASYNC_BUSY`.

`getResult()` and `cancelAsync()` also run the worker stack-guard check the blocking path
runs after every command: a violation reports `E_STACK_OVERFLOW`, overriding even a
successful result, because nothing a corrupted worker reported can be trusted.

The operation **belongs to the cog that started it**. Only that cog may collect it with
`getResult()` or drop it with `cancelAsync()`; another cog calling either gets
`E_NO_ASYNC_OP` (it has no operation of its own) and changes nothing. `isComplete()` reports
`FALSE` in a cog that has no operation outstanding. `cancelAsync()` returns the operation's own
status when it is negative, as `getResult()` does; only the count is discarded.

An operation the worker never answered, because it was queued behind a `stop()` or the worker
was stopped some other way, is answered `E_NOT_MOUNTED`.

`setDate()` and `getDate()` are queued commands like the others, so the same rules reach them.
From a cog whose own async operation is outstanding, `setDate()` returns `E_ASYNC_BUSY` and sets
nothing, and `getDate()` returns six zeros with `ERROR()` reading `E_ASYNC_BUSY`. With no
driver session running (before `start()`, after `stop()`), `setDate()` returns `E_NOT_MOUNTED`
and sets nothing, and `getDate()` returns the mount default with `ERROR()` reading
`E_NOT_MOUNTED`. An out-of-range `setDate()` field is refused with `E_INVALID_PARAM` before
anything is queued.

## Lifecycle calls that find the driver busy

A `start()` made while a `stop()` is under way (posted and queued, running its final unmount and
card hand-back (a line sample or the end-the-card step, a busy wait, CMD59 and CMD0), or closing
its queue) waits up to 100 ms (`STOP_TAIL_MS`) for the session to end,
and likewise for the recovery of a worker stopped some other way. It never reports a stopping
worker as started. A `stop()` that ends inside the bound is followed by a normal start of a new
worker. A `stop()` with a final unmount and a card hand-back to run, or queued behind another
cog's long command, usually runs longer, so expect `E_DRIVER_BUSY` and start again once `stop()`
has returned. When the wait runs out `start()` returns `E_DRIVER_BUSY` (-66), having
started no worker: retry, the condition clears by itself. `mount()` and `initCardOnly()` return
it too when they start the worker. `stop()` never returns it. Any cog may start the driver, and
several may at once: `start()`, a first `mount()` and `initCardOnly()` go through one guarded
launch section that one cog enters at a time, so concurrent starts launch one worker. In normal use
it takes a cog halted by an interactive debugger to cause `E_DRIVER_BUSY`.

---

## Error code reference

Codes are grouped in tiers so a range test tells you what kind of problem you have.

### Card level (-1 … -11)

| Code | Constant | Meaning |
|---|---|---|
| -1 | `E_TIMEOUT` | Card didn't respond in time |
| -2 | `E_NO_RESPONSE` | **Reserved** — never produced; a card that does not answer reports `E_TIMEOUT` (-1) or `E_BAD_RESPONSE` (-3) |
| -3 | `E_BAD_RESPONSE` | Unexpected response from card |
| -4 | `E_CRC_ERROR` | A CRC check failed: a data block's CRC-16, or a command the card refused on its CRC-7 (`setCommandCRCChecking()`, an `SD_INCLUDE_ADVANCED` method, returns it then, with the checking state unchanged). A single-block read has already been retried before you see it; from `writeSectorsRaw()` it means the card refused a block's CRC and the block could not be written again (see *A multi-block write that meets a refused block stops with CMD12, and a CRC refusal is written again*, below), and `lastRawSectorCount()` says how many landed |
| -5 | `E_WRITE_REJECTED` | Card rejected write operation. A single-block write the card refused for a bad CRC -- on the data block or on the write command itself -- has already been sent again (up to 3 attempts) before you see it |
| -6 | `E_CARD_BUSY` | **Reserved** — never returned. A busy that outlasts its ceiling is `E_CARD_NEEDS_POWER_CYCLE`; the code and its value stand, and nothing produces it, so testing for it will never match |
| -7 | `E_IO_ERROR` | General I/O error during read or write |
| -8 | `E_NO_CARD` | **No card, or a card that does not respond: if a card is inserted, power-cycle it.** The card did not answer any of init's CMD0s, and the driver's card state is not `CST_NEEDS_POWER_CYCLE` (see `E_CARD_NEEDS_POWER_CYCLE`). An empty socket reads this way; so does a card that stopped answering for another reason, including a card left busy before this session started or in a way this session did not witness. The driver cannot tell these apart: on the P2 Edge's microSD socket the chip-select pin (P60) is also the on-board flash's clock, so there is no card-detect line to read, and a pin-level test of the data line reads an empty socket and a card that holds its line alike |
| -9 | `E_BAD_PIN_CONFIG` | A pin number above 63, or SPI pins too far apart: SCK must be within 3 pins of both MOSI and MISO (the smart pins take their inputs from a neighbour up to 3 pins away) |
| -10 | `E_NOT_SUPPORTED` | The card was asked and would not do it: it refused the command, or took it and then misbehaved. Distinct from `E_BAD_RESPONSE`, which means the card answered wrongly rather than declined |
| -11 | `E_CARD_NEEDS_POWER_CYCLE` | The card could not be returned to a known state: a busy line outlasted its ceiling, a recovery failed, the retry after a recovery failed again, or a command's recovery budget ran out. It comes from the driver's own card state (`cardState()` reads `CST_NEEDS_POWER_CYCLE`): `mount()` and `initCardOnly()` return it **instead of** `E_NO_CARD` (and of the `E_BAD_RESPONSE` a CMD0 answered with anything but idle gets), and a read or write whose card gives no answer returns it instead of `E_TIMEOUT` or `E_BAD_RESPONSE`, while the state stands. `stop()` returns it when the card was not left idle. `E_CARD_WEDGED` is its former name, the same value. **What to do, handled once as for a pulled card: `unmount()` (in this state it sends the card nothing), remove power from the card (reseating alone does not help), then `mount()` or `initCardOnly()` again; then treat the volume as possibly inconsistent and check it (the fsck utility)**, because the write that caused it may not have landed. See *When the card needs a power cycle* below |

### Filesystem level (-20 … -26)

| Code | Constant | Meaning |
|---|---|---|
| -20 | `E_NOT_MOUNTED` | Filesystem not mounted; also any queued call made with no driver session running, such as `setDate()` before `start()` or after `stop()` (it sets nothing), or `getDate()` then (it returns the mount default) |
| -49 | `E_DIR_FULL` | Directory has no free entry slot and is at its size limit (65,536 entries), so it cannot grow. A full directory below the limit grows when a create needs room; one that needs a cluster the volume lacks returns `E_DISK_FULL`. **The path is valid** — there is simply nowhere to put the new entry. Distinct from `E_FILE_NOT_FOUND`, which means the path was not found. `setVolumeLabel()` returns it when the root has no label entry and is full at its size limit. |
| -21 | `E_INIT_FAILED` | **Reserved — never returned.** Was the generic init failure; `mount()` and `initCardOnly()` now return the specific cause instead (`E_NO_CARD`, `E_CARD_NEEDS_POWER_CYCLE`, `E_BAD_RESPONSE`, `E_TIMEOUT`, `E_IO_ERROR`). Testing for it will never match. |
| -22 | `E_NOT_FAT32` | Card not formatted as FAT32, or the volume's boot sector describes a geometry the driver cannot mount: a FAT count other than 2, a sectors-per-cluster that is not a nonzero power of 2, **a root directory cluster that is not a cluster of the volume, or whose FAT entry is free, marked bad or links outside the volume** (a root may start at any cluster of the volume, not only 2), an MBR partition entry that starts at sector 0 (the MBR's own sector), a total sector count larger than the MBR partition the volume sits in, or one that leaves no data cluster or describes more clusters than the FAT has cells for, or a boot sector that breaks a FAT32 rule: a reserved sector count of 0, a boot signature other than $55,$AA at bytes 510/511, a filesystem version other than 0:0, a nonzero root entry count, 16-bit total sector count or 16-bit FAT size, or `BPB_ExtFlags` bit 7 set (FAT mirroring disabled, one FAT live) |
| -23 | `E_BAD_SECTOR_SIZE` | Sector size not 512 bytes |
| -24 | `E_BAD_FSINFO` | FSInfo signatures invalid; the free-space hint cannot be updated |
| -25 | `E_BAD_CHAIN` | Cluster chain disagrees with the directory entry, a directory's cluster chain is cyclic, or a chain links to a cluster the volume cannot have (a link of 0 or 1, the bad-cluster mark, or a number past the volume's last cluster), a file with a size and no first cluster, or a directory entry other than `..` whose first cluster is 0, or a filesystem read or write whose computed sector lies past the card's end (refused before anything is sent to the card) |
| -26 | `E_STACK_OVERFLOW` | Worker cog wrote past its stack — nothing it reports can be trusted |
| -27 | `E_METADATA_PROTECTED` | A raw write below the mounted volume's boot sector was refused |

`E_BAD_CHAIN` and `E_STACK_OVERFLOW` both mean *the driver's own state is wrong*, not that
the card failed. Treat them as reasons to stop and investigate, not to retry.

#### When the card needs a power cycle (`E_CARD_NEEDS_POWER_CYCLE`, -11)

`E_CARD_NEEDS_POWER_CYCLE` means the driver could not return the card to a known state. It
comes from the driver's own record of the card (`cardState()`), and it is the one card-level
condition an application handles by changing something outside the driver: power.

**The driver ends and recovers inside the call.** Every wait the driver makes on the card is
bounded: a command's R1, a read's start token, a write's busy, a streamer burst. A call that
meets a fault which leaves the card not idle ends what the card may be doing with one bounded
step (a stop, a busy wait and a status check; a block a write may have partly clocked is
finished with a deliberately wrong CRC), re-initialises the card, proves it with a status
check and a read of a known sector, and runs the call once more. The mount, the handles and the
caches survive it. The caller sees the second attempt's status, and sees an error only when
that attempt fails too. A call that failed for a reason of its own (a CRC error after the
existing CRC retries, a rejected block, a request out of range) keeps its code and is not
retried. `getRecoveryCounts()` shows how many recoveries were proven and how many failed, and
how many operations were repeated; a recovery that worked is otherwise invisible.

**The card states.** `cardState()` returns `state, reason`:

| state | meaning |
|---|---|
| `CST_READY` | the last transaction ended and its end was confirmed |
| `CST_UNCONFIRMED` | an end could not confirm that the card is idle; it lasts only until the call's recovery runs, so an application does not see it between calls |
| `CST_NEEDS_POWER_CYCLE` | a recovery failed, a busy line outlasted its ceiling, the retry after a recovery failed again, or the command's recovery budget ran out |

The reason is one of the `CSRN_*` codes (the stop that was not confirmed, a data phase left in
an unknown place, a busy ceiling, a failed re-initialisation, a failed proof, a failed retry, an
R1 of `$01` mid-session, a hand-back that met a busy at its ceiling, a spent budget); it is `CSRN_NONE`
while the state is `CST_READY`. The state is only raised by a fault and lowered by a proven
recovery or a fully successful initialisation.

**What a call in `CST_NEEDS_POWER_CYCLE` does.** It sends the card no frame. An ordinary call
takes one line sample (one `$FF` clocked with CS low, which no card takes as a command or as data):
if the card has released the line, the driver tries a recovery and the call goes on when it is
proven; if the line is still held, the call returns `E_CARD_NEEDS_POWER_CYCLE` at once.
`mount()` and `initCardOnly()` take no sample and run the full initialisation (a card that has
just been power-cycled is still in SD mode until CMD0, and a sample cannot tell it from a busy
one), so the remedy below works on a card that has just been powered. `unmount()` in the state
frees every handle (data a handle had not written is lost, and the call says so by returning
`E_CARD_NEEDS_POWER_CYCLE`), drops the caches and sends the card nothing.

**What the driver notes in the card's traffic.** The driver takes the replies by the rules it
has always used, and records three unusual ones without changing what the call returns:
- an R1 is the first byte after the command with bit 7 clear. A byte with bit 7 set before it is
  passed over, and recorded when it is not `$FF` (`RF_OFF_GRID`). A card that sends one such byte
  before every R1 is read correctly and needs no flag;
- the CMD12 stop of a multi-block read whose reply was not a clean R1 while every sector arrived
  (`RF_READ_STOP`): the read does not stand on a stop that cannot be confirmed; it fails on its
  path 3, the card is recovered and the read is made once more;
- a byte after a read counted with CMD23 that says the card was still sending: CMD23 is not used
  again in the session (`RF_CMD23_STRAY`).

Before each command the driver also looks at the byte the line gives with CS low: a busy level
is waited out, for up to the busy ceiling (2000 ms by default; specification 7.2.4: a selected
busy card rejects every command), and the command is sent only once the line is released. A
line that stays held to the ceiling leaves the card in `CST_NEEDS_POWER_CYCLE` with no frame sent,
and a byte that shows the card is sending, not holding busy, raises `CST_UNCONFIRMED` and sends no
frame.

`getLastReplyFault()` (`SD_INCLUDE_HEALTH`) reports the last thing noted: which, the command, the
byte, how many since the last init, and how many commands found the line busy and waited.

**A stop reply that begins off the byte grid is read from its first 0 bit.** Some cards send the
R1 of a read's CMD12 stop one to three bits after a byte boundary, so the reply spans two bytes
(`$84 $7F` is the R1 `$08` one bit late, `$E1 $1F` the same three bits late). The driver reads the
stop's reply, and no other reply, from its first 0 bit when a shift of one to four bits is
followed by a byte, not `$FF`, that ends in ones where the line went idle again, and keeps the raw bytes in the capture
(`getLastCMD12Capture()`). `getStopReplyShifts()` (`SD_INCLUDE_HEALTH`) counts the stops read this
way and gives the last offset. The stop is judged as before: only an R1 of exactly `$00` or `$04`
with a status check after it confirms it, so a realigned `$08` still leaves the end unconfirmed and
the read is recovered and made again.

**A single-sector read sends no status check.** A block whose start token arrived and whose CRC-16
passed is a complete read: a read that fails sends a data error token instead of the block, and its
low bits are the same error bits as the status (Physical Layer 7.3.3.3). A write is checked with
CMD13 once its programming ends (7.2.4), and a multi-sector read keeps its CMD13 as half of its
stop's confirmation.

**A multi-block write that meets a refused block stops with CMD12, and a CRC refusal is written
again.** After a block the card answered `$0B` (CRC error) or `$0D` (write error), the driver waits
for the card to let go of the line, sends CMD12, takes the first byte with bit 7 clear in the 16
bytes after it as the R1, and waits out the busy that follows (CMD12 is an R1b command). A block
refused on CRC (`$0B`) is a wire error: the driver then writes that one block again through the
single-block write (up to three attempts, each counted by `getWriteCRCRetryCount()`), starts CMD25
again at the next block and goes on, so the call returns `SUCCESS` when the block lands and
`lastRawSectorCount()` counts it once. When the block cannot be written again, or the stop or
the status check after it fails, the call returns `E_CRC_ERROR` (the failure path stays 4,
as `cmd25FailStatus()` reads it) and `lastRawSectorCount()` stops before that block. Only a
resumed `CMD25` that fails returns its own code (`E_TIMEOUT`, or `E_WRITE_REJECTED` when the
card refuses it), with the count including the block that landed. A block answered `$0D` (a write error, the card's own
fault) is never sent again: the write returns `E_WRITE_REJECTED`. The CMD12 is sent once. When no
R1 comes after it, or its R1 is not `$00` or `$04`, no second stop follows: the driver waits out
the busy and a status check (CMD13) decides whether the end is confirmed, and the card state is
raised when it is not; when the busy does not end by the ceiling the card is left in
`CST_NEEDS_POWER_CYCLE`, and no status check follows. A multi-block write whose every block was accepted ends with the `$FD` stop
token, and so does one that ends on a block the card answered with anything but `$0B` or `$0D`.

**The card state and the busy ceiling.** A card that goes busy in the middle of a write and
never releases is met first by the write's own busy wait. The wait gives up at the busy ceiling
(2000 ms by default; with `SD_INCLUDE_ADVANCED`, `getBusyCeiling()` reads it, `setBusyCeiling()` sets it between 2000 and
60000 ms, and `start()` returns it to the default), the card state goes to
`CST_NEEDS_POWER_CYCLE`, and the call returns `E_CARD_NEEDS_POWER_CYCLE`. A busy that runs past
the specification's figure (250 ms, 500 ms on SDXC) but ends before the ceiling is a slow
card, not a failed one; the driver counts it and goes on.

- **How it is recognized.** From the driver's own card state, never from a pin level (an empty
  socket and a card that holds its line read alike on the MISO line, and a pin-level detector
  measured backwards).
- **What changes.** In that state `mount()` and `initCardOnly()` return
  `E_CARD_NEEDS_POWER_CYCLE` where they would return `E_NO_CARD` (the card silent) or
  `E_BAD_RESPONSE` (a CMD0 reply that was not idle). `error()` agrees. Only a proven recovery or
  an initialisation that fully succeeded lowers the state; a retry that gets no idle answer
  does not. `start()` keeps the state, so a new session meets it at its first call that reaches
  the card, and an empty socket at power-up, with no write behind it, is still `E_NO_CARD`.
- **What to do.** Call `unmount()` (it sends the card nothing in this state), **remove power
  from the card (reseating alone does not help)**, then `mount()` (or `initCardOnly()`) again;
  its full initialisation lowers the state. Then treat the volume as possibly inconsistent and
  check it with the fsck utility, because the write that caused it may not have landed. A call
  that the driver refuses in the state returns `E_CARD_NEEDS_POWER_CYCLE` with nothing sent; the
  application handles it once, as it handles a pulled card.
- **A card removed during a write reads the same**, and the remedy, power, is the same.
- **What the specification says, and does not.** SD Physical Layer Simplified Specification 9.10
  §4.2.1: CMD0 sets a card to Idle State regardless of its current state, but "Cards in Inactive
  State are not affected by this command". §6.4.1.5: "Power cycle is also needed for accessing
  cards that are already in Inactive State". Both are SD-bus-mode statements (Inactive State is
  entered by CMD15, which SPI mode does not have), applied here by analogy. The specification
  does not name this state as Inactive. A card in this state behaves as an Inactive card does: it ignores CMD0, the only software reset the driver has. So the
  specification's only remaining reset is a power cycle. That is our reading, and nothing
  stronger is claimed.
- **A read or write in this state.** While the state stands, a read or write whose card gives no
  usable answer (no R1, start token or data response, or the line held low where one was awaited)
  returns `E_CARD_NEEDS_POWER_CYCLE` instead of `E_TIMEOUT` or `E_BAD_RESPONSE`, and `error()`
  agrees. Only that case changes: with the state `CST_READY` the driver keeps both codes, and a
  failure where the card did answer (a CRC refusal, a rejected block, a real error token) or a
  streamer expiry keeps its own code. `readSectorsRaw()` is not covered for the held-low case: it
  reports it as `E_IO_ERROR`. The same rule applies to a file handle: a `readHandle()` or
  `writeHandle()` the silent card left unanswered latches `E_CARD_NEEDS_POWER_CYCLE` in
  `handleError()` (and in the handle's first-failure record that `closeFileHandle()` reports), and
  a read that transferred nothing returns it. A flush the driver makes on its own, the
  background idle flush included, records the same code for `lastFlushError()` and for the
  handle's close; in the state the idle flush sends nothing and takes no sample.
- **What reaches the state.** A busy wait of any class that reaches its ceiling with the line
  held (a write's, the busy after a stop, a line held before a command, the busy `stop()` waits
  out), a recovery whose re-initialisation or proof failed, a retry that left the card
  unconfirmed again, and a command whose recovery budget (twice the busy ceiling plus 12 s, per
  call) ran out. A card that answers a CMD0 with an R1 of `$01` in the middle of a session was
  reset under the driver: that raises `CST_UNCONFIRMED`, and the call's recovery follows.

**Reading the driver's record of the card.** These are pure accessors: they issue no command,
leave `ERROR()` as it was, and answer with the worker stopped. `cardState()` is in every build,
`getBusyCeiling()` and `setBusyCeiling()` need `SD_INCLUDE_ADVANCED`, and the rest of the table
needs `SD_INCLUDE_HEALTH`.

| call | returns |
|---|---|
| `cardState()` | `state, reason`: the `CST_*` state and the `CSRN_*` reason |
| `getRecoveryCounts()` | recoveries proven, recoveries failed, operations repeated, since `start()` |
| `getRecoveryDetail()` | the finer counts: gate recoveries and refusals, retries that failed, budgets that ran out, status checks skipped, proofs with no reference, recoveries that continued at default speed, initialisations that took a card out of `CST_NEEDS_POWER_CYCLE` |
| `getLastRecovery()` | the reason that called for the last recovery, the step it ended at, its status, and what its high-speed restore returned; readable after the state is `CST_READY` again |
| `getLongestWaitMs(waitClass)`, `getLastWaitMs(waitClass)` | the longest and latest wait of a class (`WC_READ_TOKEN`, `WC_WRITE_BUSY`, `WC_STOP_BUSY`, `WC_PRESELECT`, `WC_INIT_READY`, `WC_HANDBACK`), in whole milliseconds; -1 for a class that does not exist |
| `getOverSpecCount(waitClass)` | waits past the specification's figure (the mark), and waits that reached the ceiling |
| `getStopReplyShifts()` | `count, lastShift`: CMD12 stops since the last init whose reply began off the byte grid and was read from its first 0 bit, and the last one's offset in bits (1 to 4; 0 when none) |
| `clearWaitRecords()` | zeroes the wait records and the recovery counts, so a long run can read a window; a queued command, `SUCCESS` or the usual worker errors |
| `getBusyCeiling()`, `setBusyCeiling(ms)` | the ceiling of the write, stop, preselect and hand-back waits (2000 ms by default; 2000 to 60000 accepted, otherwise `E_INVALID_PARAM`) |
| `lastHandBackStatus()` | what `stop()`'s hand-back ended as: `SUCCESS`, the code of the first step that failed, or `HAND_BACK_NOT_RUN` (1) before the session's first stop; valid after `stop()` returned |

**`stop()` returns the hand-back's outcome.** `stop()` returns the final unmount's failure if
there was one, and otherwise the hand-back's status: `SUCCESS` when the card was left idle,
`E_CARD_NEEDS_POWER_CYCLE` when it was not (the card still held its line, or a busy reached its
ceiling: the card, still programming, is sent no CMD0 and is left to its power cycle). A caller that discards the return does not
learn that the card needs power removed; the demo programs and the utilities check it.
- **What does not start it.** A busy timeout during an erase, or any command that is not a write
  and not one of the waits above, is not this state.

`E_METADATA_PROTECTED` is different from both: **nothing is wrong.** The card is fine, the
driver is fine, and the call you made is a supported one. It means only that a filesystem is
currently mounted, and you asked to overwrite the region the driver read its geometry from.
`vbr_sec`, `fat_sec`, `root_sec` and `sec_per_clus` are derived once at `mount()` and cached;
if that region changed underneath them the mount would go on describing a volume that is no
longer there.

**It is not a retry case and not a card fault — it is a mode question.** If you meant to write
there, you wanted the raw tier without a mount: use `initCardOnly()` instead of `mount()`, or
`unmount()` first. That is what `isp_format_utility` does, which is why formatting a card is
unaffected by this. Both `writeSectorRaw()` and `writeSectorsRaw()` enforce it; on the
multi-sector call the whole transfer is refused before the card is addressed, so the returned
status is the negative `E_METADATA_PROTECTED` and `lastRawSectorCount()` reads 0 — nothing
was written.

### File level (-40 … -65)

| Code | Constant | Meaning |
|---|---|---|
| -40 | `E_FILE_NOT_FOUND` | File doesn't exist |
| -41 | `E_FILE_EXISTS` | File already exists |
| -42 | `E_NOT_A_FILE` | Expected file, found directory |
| -43 | `E_NOT_A_DIR` | Expected directory, found file. `changeDirectory()`, and `moveFile()` for its destination folder, report this only for a name that exists and is not a directory; a missing name (including the volume label, invisible to file APIs) reports `E_FILE_NOT_FOUND` |
| -44 | `E_DIR_NOT_EMPTY` | `deleteFile()` on a directory that still has entries (including one that holds another cog's current directory) — empty it first. Checked after `E_FILE_OPEN` |
| -45 | `E_FILE_NOT_OPEN` | **Reserved** — never produced; a closed handle reports `E_INVALID_HANDLE` |
| -46 | `E_END_OF_FILE` | Read past end of file |
| -47 | `E_FILE_OPEN` | `deleteFile()`, `rename()` or `moveFile()` on a file that still has an open handle (`deleteFile()` and `rename()` also on a directory a directory handle has open, and `deleteFile()` on a directory that is a running cog's current directory) — close the handle, or change directory away, first. Checked before `E_DIR_NOT_EMPTY` |
| -48 | `E_FILE_PROTECTED` | The entry exists and the call is refused: `deleteFile()` of a read-only, hidden or system entry (the volume label is invisible to the name search, so its name reports `E_FILE_NOT_FOUND`); `openFileWrite()`, `compactFile()`, `rename()` and `moveFile()` of a read-only file. Not the same as `E_FILE_NOT_FOUND` |
| -50 | `E_FILE_TOO_LARGE` | The file would pass `MAX_FILE_SIZE` (4 GB − 256). From `handleError()` after a short write: the write stopped at the cap. From `writeHandle()` itself: the position is already at the cap. From an open: the directory entry gives a size above the cap. From `createFileContiguous()`: the size asked for is above the cap |
| -60 | `E_DISK_FULL` | No free clusters. `newDirectory()`, which needs a cluster of its own, and the first `writeHandle()` of a new file report this on a genuinely full disk; `createFileNew()` itself takes no cluster. A directory that needs a cluster to hold the new entry (`createFileNew()`, `newDirectory()`, `moveFile()` or `setVolumeLabel()` into a directory with no free slot) reports this too when the disk has none; freeing space cures it. A create that takes a directory's last free slot on a full disk still succeeds, and the next create into that directory returns `E_DISK_FULL`. A physical failure during an extend reports its own code (e.g. `E_IO_ERROR`) |
| -61 | `E_NO_CONTIGUOUS_SPACE` | No contiguous run of sufficient length |
| -62 | `E_FILE_OPEN_FOR_COMPACT` | File is open; cannot compact |
| -63 | `E_VERIFY_FAILED` | Read-back verification failed after compact |
| -64 | `E_NO_LOCK` | Couldn't allocate a hardware lock (the driver needs two) |
| -65 | `E_NO_COG` | No free cog to run the worker (all eight in use), or the worker launched did not start |
| -66 | `E_DRIVER_BUSY` | `start()` found a stop or a recovery still under way when its wait ran out; `mount()` and `initCardOnly()` return it through `start()`. `stop()` never returns it. Retry, it clears by itself |

### Handle level (-90 … -96)

| Code | Constant | Meaning |
|---|---|---|
| -90 | `E_TOO_MANY_FILES` | All file handles in use |
| -91 | `E_INVALID_HANDLE` | Not a live handle: out of range, never issued, or closed (even if its slot has since been reused) |
| -92 | `E_FILE_ALREADY_OPEN` | File already open for writing (single-writer policy) |
| -93 | `E_WRONG_HANDLE_KIND` | A live handle of the wrong kind for this operation: a directory handle given to a file method, a file handle given to a directory method, or `writeHandle()` on a handle opened for reading. The handle stays open. `E_NOT_A_DIR_HANDLE` is the former name, kept as an alias |
| -94 | `E_INVALID_PARAM` | Parameter value out of range, including a negative `readHandle()` or `writeHandle()` count (nothing moves, and the position is unchanged), a create or rename name that is not a file name, and a `deleteFile()`, `rename()` or `moveFile()` source whose last component is `.` or `..`, and a raw read or write of a sector, or a range, that reaches past the card's last sector (refused before anything is sent to the card) |
| -95 | `E_ASYNC_BUSY` | This cog already has a request outstanding: its own async operation is in flight or not yet collected — from any call by that cog except `isComplete()`, `getResult()`, `cancelAsync()` and `stop()`. Per cog: other cogs are not refused. Defined in every build |
| -96 | `E_NO_ASYNC_OP` | This cog has no async operation outstanding |

---

## Two refusals that mean "do something first", not "this failed"

`E_DIR_NOT_EMPTY` (-44) and `E_FILE_OPEN` (-47) are both returned by `deleteFile()`, and
both are recoverable by the caller. `rename()` and `moveFile()` return `E_FILE_OPEN` too,
for the same reason, and the same close-then-retry step applies. `deleteFile()` also returns
`E_FILE_OPEN` for a directory that a directory handle has open or that is the current
directory of a running cog, whether or not it is empty: close the handle with
`closeDirectoryHandle()` (or `unmount()`), or `changeDirectory()` that cog elsewhere, and
retry. The order is `E_FILE_OPEN` first (an open file handle, an open directory handle or a
working directory), then `E_DIR_NOT_EMPTY`; a directory that holds another cog's working
directory is not empty and returns `E_DIR_NOT_EMPTY`. A cog that has stopped no longer holds
its working directory, but a directory handle it left open still blocks the delete until it is
closed or the card is unmounted. Treating them as ordinary failures produces programs
that give up where they should take one more step.

```spin2
    result := sd.deleteFile(@name)
    if result == sd.E_FILE_OPEN
        sd.closeFileHandle(handle)                  ' the handle you still hold
        result := sd.deleteFile(@name)
    elseif result == sd.E_DIR_NOT_EMPTY
        ' remove the contents first -- children before parents, no recursion in the driver
        result := emptyThenDelete(@name)
    if result <> sd.SUCCESS
        debug("delete failed: ", sdec(result))
```

Both refusals exist because the old permissive behavior corrupted state silently: deleting
a populated directory stranded every child's cluster chain as unreachable space, and
deleting a file with an open handle let a later idle flush write that handle's stale
buffer into a cluster that had already been freed and reallocated. A refusal you can act
on is strictly better than a success that quietly damages the volume.

## Checklist by program shape

**Reading a file to the end.** Stop the loop on `<= 0`, then check `handleError()` after
it. The `<= 0` catches a failure that transferred nothing; `handleError()` catches the
harder case — a failure *part-way* through, which returns a positive count that looks like
a short final chunk.

**Writing a long run without syncing.** Poll `lastFlushError()` periodically. Nothing else
will ever tell you a background flush failed.

**Writing records that must all land.** Compare `writeHandle()`'s return against what you
asked for, not against zero. Check `handleError()` on any shortfall.

**Sizing a write against free space.** `freeSpace()` answers from the driver's maintained
count, which is a hint: a FAT write that failed makes it unknown (the next call counts the
FAT), but it cannot know that another system changed the volume. To be sure of room before filling the card, call `freeSpaceExact()`. When
either one has to count the FAT and cannot finish, it returns 0 with an error rather than a
partial count, so treat 0 as "ask why" rather than "the card is full."

**Enumerating a directory.** Check `ERROR()` after the loop — `0` ends the loop for both
"no more entries" and "could not read the directory."

**Shutting down.** Check `stop()`'s return. It performs the final unmount and then halts
the worker, after which no retry is possible and nothing can report what happened.

**Running on several cogs.** Each cog has its own `ERROR()` slot. Per-handle errors are
attributed to the handle rather than the cog, so they survive another cog's activity.

**Using async.** One operation at a time for the whole driver, owned by the cog that
started it.
