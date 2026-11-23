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

### `readSectorsRaw()` / `writeSectorsRaw()` return a STATUS, not a count (v1.8.0 breaking change)

Before v1.8.0 these two returned a sector count, and a caller comparing that count to the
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
  write one) is refused with `E_FILE_TOO_LARGE`.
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

`start()` waits, for a bounded time, for a `stop()` still under way or for the recovery of a
worker stopped some other way. When that wait runs out it returns `E_DRIVER_BUSY` (-66), having
started no worker: retry, the condition clears by itself. `mount()` and `initCardOnly()` return
it too when they start the worker. `stop()` never returns it. Within the start/stop rule (start the driver from one cog, and call
none of these while another cog is inside `stop()`) it takes a cog halted by an interactive
debugger to cause it.

---

## Error code reference

Codes are grouped in tiers so a range test tells you what kind of problem you have.

### Card level (-1 … -11)

| Code | Constant | Meaning |
|---|---|---|
| -1 | `E_TIMEOUT` | Card didn't respond in time |
| -2 | `E_NO_RESPONSE` | **Reserved** — never produced; a card that does not answer reports `E_TIMEOUT` (-1) or `E_BAD_RESPONSE` (-3) |
| -3 | `E_BAD_RESPONSE` | Unexpected response from card |
| -4 | `E_CRC_ERROR` | A CRC check failed: a data block's CRC-16, or a command the card refused on its CRC-7 (`setCommandCRCChecking()` returns it then, with the checking state unchanged). A single-block read has already been retried before you see it; from `writeSectorsRaw()` it means the card refused a block's CRC mid-stream, and `lastRawSectorCount()` says how many landed |
| -5 | `E_WRITE_REJECTED` | Card rejected write operation. A single-block write the card refused for a bad CRC -- on the data block or on the write command itself -- has already been sent again (up to 3 attempts) before you see it |
| -6 | `E_CARD_BUSY` | Card busy |
| -7 | `E_IO_ERROR` | General I/O error during read or write |
| -8 | `E_NO_CARD` | The card did not answer CMD0 -- neither init's own CMD0s nor the CMD0 that ends each rung of the recovery ladder init runs before it gives up -- and this driver session has no history of a write that ended with the card busy (see `E_CARD_WEDGED`). An empty socket reads this way; so does a card that stopped answering for any other reason |
| -9 | `E_BAD_PIN_CONFIG` | A pin number above 63, or SPI pins too far apart |
| -10 | `E_NOT_SUPPORTED` | The card was asked and would not do it: it refused the command, or took it and then misbehaved. Distinct from `E_BAD_RESPONSE`, which means the card answered wrongly rather than declined |
| -11 | `E_CARD_WEDGED` | The driver could not bring the card back. **The recovery ladder ran and did not bring the card back:** after a call failed with the card's state in doubt, the next call that may talk to the card runs the driver's recovery ladder first, and when no rung of it brings the card back that call is not run and returns `E_CARD_WEDGED`. It is also returned from the session's history: `mount()` and `initCardOnly()` return it **instead of** `E_NO_CARD` (and of the `E_BAD_RESPONSE` a CMD0 answered with anything but idle gets), and a read or write whose card gives no answer returns it instead of `E_TIMEOUT`, when this driver session had a card that answered (a mount or `initCardOnly()` succeeded), a write then ended with the card still busy past its timeout, and the card has not answered CMD0 with idle, or delivered a sector, since. **What to do: call again -- every later call that talks to the card runs the ladder again, and `unmount()` then `mount()` or `initCardOnly()` initialises the card again, with the ladder in its init -- and if it still returns `E_CARD_WEDGED`, power-cycle the card (not reseat it); then treat the volume as possibly inconsistent and check it (the fsck utility)**, because the write that caused it may not have landed. See *When a card wedges* below |

### Filesystem level (-20 … -26)

| Code | Constant | Meaning |
|---|---|---|
| -20 | `E_NOT_MOUNTED` | Filesystem not mounted; also any queued call made with no driver session running, such as `setDate()` before `start()` or after `stop()` (it sets nothing), or `getDate()` then (it returns the mount default) |
| -49 | `E_DIR_FULL` | Directory has no free entry slot and is at its size limit (65,536 entries), so it cannot grow. A full directory below the limit grows when a create needs room; one that needs a cluster the volume lacks returns `E_DISK_FULL`. **The path is valid** — there is simply nowhere to put the new entry. Distinct from `E_FILE_NOT_FOUND`, which means the path was not found. `setVolumeLabel()` returns it when the root has no label entry and is full at its size limit. |
| -21 | `E_INIT_FAILED` | **Reserved — never returned.** Was the generic init failure; `mount()` and `initCardOnly()` now return the specific cause instead (`E_NO_CARD`, `E_CARD_WEDGED`, `E_BAD_RESPONSE`, `E_TIMEOUT`). Testing for it will never match. |
| -22 | `E_NOT_FAT32` | Card not formatted as FAT32, or the volume's boot sector describes a geometry the driver cannot mount: a FAT count other than 2, a sectors-per-cluster that is not a nonzero power of 2, **a root directory cluster that is not a cluster of the volume, or whose FAT entry is free, marked bad or links outside the volume** (a root may start at any cluster of the volume, not only 2), an MBR partition entry that starts at sector 0 (the MBR's own sector), a total sector count larger than the MBR partition the volume sits in, or one that leaves no data cluster or describes more clusters than the FAT has cells for, or a boot sector that breaks a FAT32 rule: a reserved sector count of 0, a boot signature other than $55,$AA at bytes 510/511, a filesystem version other than 0:0, a nonzero root entry count, 16-bit total sector count or 16-bit FAT size, or `BPB_ExtFlags` bit 7 set (FAT mirroring disabled, one FAT live) |
| -23 | `E_BAD_SECTOR_SIZE` | Sector size not 512 bytes |
| -24 | `E_BAD_FSINFO` | FSInfo signatures invalid; the free-space hint cannot be updated |
| -25 | `E_BAD_CHAIN` | Cluster chain disagrees with the directory entry, a directory's cluster chain is cyclic, or a chain links to a cluster the volume cannot have (a link of 0 or 1, the bad-cluster mark, or a number past the volume's last cluster), a file with a size and no first cluster, or a directory entry other than `..` whose first cluster is 0, or a filesystem read or write whose computed sector lies past the card's end (refused before anything is sent to the card) |
| -26 | `E_STACK_OVERFLOW` | Worker cog wrote past its stack — nothing it reports can be trusted |
| -27 | `E_METADATA_PROTECTED` | A raw write below the mounted volume's boot sector was refused |

`E_BAD_CHAIN` and `E_STACK_OVERFLOW` both mean *the driver's own state is wrong*, not that
the card failed. Treat them as reasons to stop and investigate, not to retry.

#### When a card wedges (`E_CARD_WEDGED`, -11)

`E_CARD_WEDGED` means the driver tried to bring the card back without power and could not. It
comes from two places: the recovery ladder, and the session's history of a write that ended with
the card busy.

**The recovery ladder.** Some faults leave the card in a state the driver cannot see: a write
whose busy wait ran out, a read or write command the card did not answer in time, a transfer
burst that could not be closed, a multi-block read whose stop left it short of its sectors, the
CMD12 stop of a refused multi-block write block that was not confirmed,
a status reply that cannot be true, or a data response the specification does not define (below).
The call that met the fault returns its own error, as it always did. If that call failed, the
driver records the card's state as unknown, and sends that card nothing more on its own (the
background flush waits). A call that met the same fault and still succeeded, because its own
re-send or fallback rescued it, leaves the card ready, and no ladder runs. The next call that may
talk to the card, after a failed one, first
runs the recovery ladder: seven rungs, each a different way of ending what the card may still be
in the middle of (clocks with CS high; a watch of the line, with a busy waited out or a read
stream stopped; the stop token of a multi-block write; CMD12; a deliberately wrong data block,
only to a card that is checking write CRC; commands sent at each of seven bit offsets; the
identification-rate reset). Each rung ends with the same proof: CMD0 answered idle, the card's
SPI-mode bring-up with the session's clock and CRC setting given back, a clean CMD13, and sector 0
read with its CRC checked.

- **When a rung brings the card back**, the call runs as it would have, and the session goes on:
  the mount, the open handles and any data a handle has not yet written are kept. The driver's
  shared sector caches are dropped and read again as needed.
- **When no rung does**, the call is not run and returns `E_CARD_WEDGED`; `error()` agrees, and a
  `readHandle()` or `writeHandle()` also records it in `handleError()`. Every later call that may
  talk to the card runs the ladder again, so a card that comes back is used again without you
  doing anything. `unmount()` and `stop()` are never refused this way: they run the ladder and
  then end the session either way.
- **init runs the same rungs.** `mount()` and `initCardOnly()` put a card that answers none of
  init's CMD0s through the ladder's rungs before they report it, so a card the ladder can reach
  mounts. Init skips only the busy wait described next: before init there is no write of this
  driver's that a card could still be programming. An empty socket still returns `E_NO_CARD`. A card that answers CMD0 with a byte that is
  not idle is reported as it answered (`E_BAD_RESPONSE`) and is not put through the ladder.
- **During a session, before its first CMD0 the ladder waits out a busy.** A card still programming the write that
  timed out is not reset in the middle of it: the ladder selects the card and, while the line
  shows a busy level, waits for it to let go, for up to 500 ms (`LADDER_BUSY_MS`).
- **What the ladder did** is reported by `getCardRecovery()` (`SD_INCLUDE_HEALTH`): the card's
  state (`CS_READY`, `CS_UNKNOWN`, `CS_WEDGED`), the rung it reached, the rung that brought the card
  back (0 for none), how long it took, how many times it has run since the last init, what its
  watch of the line saw, and whether the data-block rung was sent or skipped and why.
- **How long it takes.** Every wait in it is bounded, and the ladder stops starting new steps
  once it has run 25 seconds (`LADDER_BUDGET_MS`). The calling cog waits for it.

**What the driver notes in the card's traffic.** The driver looks at the bytes the card sends
while the driver sends, and at each reply. It takes the replies by the rules it has always
used, and records anything unusual without changing what the call returns:
- the byte before each command: a busy is waited out (up to 500 ms) and the command then sent;
  any other byte that is not idle is recorded, and the command is sent;
- the bytes the card sends while a command or a data token goes out are recorded when they are
  not idle;
- an R1 is the first byte after the command with bit 7 clear. A byte with bit 7 set before it is
  passed over, and recorded when it is not `$FF`. A card that sends one such byte before every R1
  is read correctly and needs no flag;
- an R1 with the idle bit after the card has left idle, or illegal command for a command the
  card already accepted, is taken as it came and recorded.

`getLastReplyFault()` (`SD_INCLUDE_HEALTH`) reports the last thing noted: which, the command, the
byte, and how many since the last init. A note by itself does not change the card's state.

**When a note becomes a doubt, and a doubt becomes "unknown".** A few outcomes put the card's
state in doubt: a data start token that is neither `$FE` nor an error token, a data response that
is none of the three the specification defines (the write fails `E_IO_ERROR`, as an unknown
rejection always did), a stop of a refused multi-block write block that the card did not
confirm, and a status reply that cannot be true. The card's state becomes unknown only when
the call that met the doubt **fails for a reason that names the card**: no answer, an answer
that was not usable, a refusal, a CRC failure, a busy that did not end. A call that fails for a
reason of the filesystem's own (for example `E_DISK_FULL` or `E_FILE_NOT_FOUND`) says nothing
about the card and leaves it ready. So does a call that succeeded, including one its own re-send
rescued; in both cases the recovery ladder does not run.

**A multi-block write that ends on a refused block is stopped with CMD12, and the card must
confirm it.** After a block the card answered `$0B` (CRC error) or `$0D` (write error), the
driver waits for the card to let go of the line, sends CMD12, and listens: a card that took it
as a command answers with an R1 on the byte grid, and a card still waiting for a data token
takes its first bits as the stop token and holds the line busy. Either is the stop confirmed.
Anything else leaves the card's state in doubt, nothing more is sent to it, and the call fails,
so the recovery ladder runs before the next call. The write itself returns its own error either
way. A multi-block write whose every block was accepted ends with the `$FD` stop token, as before,
and so does one that ends on a block the card answered with anything but `$0B` or `$0D`.

**The session's history.** A card that goes busy in the middle of a write and never releases walks
`-6 E_CARD_BUSY` → `-3 E_BAD_RESPONSE` → `-8 E_NO_CARD` → `-8 …`. The driver recognizes that from
its own record of the session and says so, as below.

- **How it is recognized.** From the driver's own session history, never from a pin level (an
  empty socket and a wedged card read alike on the MISO line, and a pin-level detector measured
  backwards): a write ended with the card still busy past its timeout (a write is only possible
  after a `mount()` or `initCardOnly()` succeeded in the session), and the card has not answered
  CMD0 with idle, or completed a sector transfer, since.
- **What changes.** In that state `mount()` and `initCardOnly()` return `E_CARD_WEDGED` where
  they would return `E_NO_CARD` (the card silent) or `E_BAD_RESPONSE` (a CMD0 reply that was not
  idle). `error()` agrees. The state clears when CMD0 is answered idle or a sector transfer
  completes, and nothing else clears it (a retry or a re-init that gets no idle answer does
  not). `stop()` ends it: a new session starts with no history, so an empty socket at power-up
  is never called wedged and a silent card with no write behind it is still `E_NO_CARD`.
- **What to do, whichever place it came from.** First call again: every later call that may talk
  to the card runs the recovery ladder again, and `unmount()` followed by `mount()` (or
  `initCardOnly()`) initialises the card again, with the ladder in its init. If the card still
  returns `E_CARD_WEDGED`, **power-cycle the card (not reseat it)**. Then treat the volume as
  possibly inconsistent and check it with the fsck utility, because the write that caused it may
  not have landed.
- **A card removed during a write reads the same**, and the remedy, power, is the same.
- **What the specification says, and does not.** SD Physical Layer Simplified Specification 9.10
  §4.2.1: CMD0 sets a card to Idle State regardless of its current state, but "Cards in Inactive
  State are not affected by this command". §6.4.1.5: "Power cycle is also needed for accessing
  cards that are already in Inactive State". Both are SD-bus-mode statements (Inactive State is
  entered by CMD15, which SPI mode does not have), applied here by analogy. The specification
  does not name this state as Inactive. A card the recovery ladder cannot bring back behaves as an
  Inactive card does: it ignores CMD0, the only software reset the driver has. So the
  specification's only remaining reset is a power cycle. That is our reading, and nothing
  stronger is claimed.
- **A read or write in this state.** While the state stands, a read or write whose card gives no
  usable answer (no R1, start token or data response, or the line held low where one was awaited)
  returns `E_CARD_WEDGED` instead of `E_TIMEOUT` or `E_BAD_RESPONSE`, and `error()` agrees. The
  first call after the busy timeout is often a read that meets the held-low line and would have
  returned `E_BAD_RESPONSE` (-3). Only that case changes: a session without the history keeps
  both codes, and a failure where the card did answer (a CRC refusal, a rejected block, a real
  error token) or a streamer expiry keeps its own code. `readSectorsRaw()` is not covered for the
  held-low case: it reports it as `E_IO_ERROR`. A completed transfer clears the state. The same rule applies to a file handle: a `readHandle()` or `writeHandle()` the silent
  card left unanswered latches `E_CARD_WEDGED` in `handleError()` (and in the handle's first-failure
  record that `closeFileHandle()` reports), and a read that transferred nothing returns it. A
  flush the driver makes on its own, the background idle flush included, records the same code
  for `lastFlushError()` and for the handle's close.
- **What does not start it.** A busy timeout during a read, an erase, or any command that is not
  a write is not this state.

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
