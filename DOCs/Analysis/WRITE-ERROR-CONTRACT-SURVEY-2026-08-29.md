# The write-error contract — what we do, what the field does, what changes

**Date:** 2026-08-29
**Driver:** `src/micro_sd_fat32_fs.spin2` @ `b6deeeb`
**Trigger:** Stephen, 2026-08-29 — *"is it feasible for you to do a lightweight market survey to see
what file systems do about this and what our response is? Is our response within the realm of
correct, or should we do something else to become more correct relative to other file systems?"*

**The question:** when a write fails part-way through because of a media error — after some bytes are
already committed — `writeHandle()` returns the **partial count** and puts the reason in a per-handle
slot reachable via `handleError()`. It returns a negative code only when zero bytes were written. Is
that defensible?

---

## ⭐ THE ANSWER: YES, AND ON A STRONGER FOOTING THAN IT FIRST APPEARED

⛔ **TWO CLAIMS MADE DURING THIS INVESTIGATION WERE WRONG AND ARE RETRACTED HERE, because the
retraction is the finding.** The first pass concluded that a subsequent successful write would erase
the media error and leave `closeFileHandle()` reporting success — *"every call reported success, the
file is short, the error is gone."* **That cannot happen.** The mechanism was missed:

`flushHandleBuffer` (`:6053-6076`) **clears `HF_DIRTY` only on success.** On failure the data stays
pending in the handle buffer with its identity intact, so a later flush retries it. Therefore:

- A later write to a **different** sector must evict the buffer first — which retries the failed
  flush, fails again, and `do_write_h` propagates it at all three of its flush points (`:5853`,
  `:5900`, `:5947`). The third says so outright: *"The counted bytes did NOT reach the card -- the
  count alone would lie."*
- A later write to the **same** sector leaves the buffer dirty, and `closeFileHandle()` →
  `do_sync_h` (`:6097`) retries the flush and returns its status.

⭐ **THE FACT OF A FAILURE IS NEVER LOST. Only the reason CODE in `h_error` can be overwritten.**

⭐⭐ **AND THE REASON THIS DESIGN IS SOUND IS NOT IN THE SURVEY'S TAXONOMY AT ALL: WE LATCH THE ERROR
AS UNFLUSHED WORK RATHER THAN AS A FLAG, AND WORK-NOT-DONE IS SELF-RESURFACING.** Every peer latches
a *flag* (`fp->err`, `WRITE_ERROR`, `LFS_F_ERRED`); a flag can be read, ignored, or cleared. Pending
dirty data cannot be ignored — the next operation that needs the buffer must deal with it, and a
retry can actually *succeed*, which no flag can.

`do_sync_h` also **refuses to update the directory entry when the flush failed** (`:6101-6103`):
*"writing a dir entry that claims a size whose backing data didn't reach disk would corrupt the
filesystem."* So a failed write cannot publish a size for data that never landed.

---

## The field, surveyed from primary sources

| Library | `write` returns on mid-write media error | Error also latched? | Latch re-reported at close? |
|---|---|---|---|
| **FatFs (ChaN)** | `FR_DISK_ERR` **and** exact partial count in `*bw` | `fp->err`, and **poisons the handle** — re-checked at the top of `f_read`/`f_write`/`f_lseek`/`f_truncate`/`f_expand`/`f_forward` | ❌ no |
| **SdFat (Greiman)** | **0** — partial count deliberately discarded so `write() != count` is exhaustive | `WRITE_ERROR`; **fails safe** (returns true for a closed file) | ❌ no |
| **littlefs** | negative error code; never a partial positive | `LFS_F_ERRED` | ❌ **actively skips the sync** and returns 0 |
| **POSIX `write(2)`** | partial count; `-1` only if nothing written | `errno` | deferred errors *may only ever* appear at `close()` |
| **C stdio `fwrite`** | short count — **only** on error | `ferror()` | ISO C **requires** it; **glibc does not honour it** |
| **ESP-IDF `vfs_fat_write`** | **partial count** + `errno` — our contract, byte for byte | `errno` | ❌ no |
| **FreeRTOS+FAT** | documents our contract, **implements 0-on-error** | task `ff_errno()` | ❌ no |
| **THIS DRIVER** | **partial count** + `handleError()` | ⭐ **the unflushed data itself** | ✅ **yes — by retrying the work** |

**Taxonomy.** Native embedded stacks (FatFs, littlefs, SdFat, FreeRTOS+FAT-as-implemented) all make
the **primary return self-discriminating**; none returns a partial positive on a media error. The
partial-count pattern is POSIX-land plus the POSIX *facades* bolted onto embedded stacks — ESP-IDF's
`vfs_fat_write` is our contract exactly, running on tens of millions of devices.

⭐ **The property that decides whether a count-only return is safe, and we are on the right side of
it.** ISO C guarantees `fwrite` returns short *"only if a write error is encountered"* — so in stdio
a short count IS a reliable error signal. In POSIX `write(2)` a short write is routine and signals
nothing. **`writeHandle()` is the stdio kind:** its contract (`:1619`) says a short count means *"a
card failure, a full disk, or a bad cluster chain"* — **never benign**. The count is a reliable
trigger to call `handleError()`.

**Where peers are stronger:** every one of them makes the error unmissable **in the return value**.
That is why they can afford to skip the close-time report. We reach comparable safety by a different
route (self-resurfacing work), but a caller who ignores the count still learns nothing *at that
moment*.

---

## What changes — approved by Stephen 2026-08-29

Three items, all approved. None changes the return convention.

### 1. A sticky first-failure slot per handle, reported at close

`h_error[handle]` is assigned `SUCCESS` on entry to **every** operation (`:5634`, `:5819` —
*"Write-on-exit: overwritten below if we stop early"*). It is a **per-operation reason**, which is a
coherent and useful thing to be, and it should keep that job. What it cannot also be is the durable
record.

⭐ **WE ALREADY DECIDED THIS, ONE METHOD AWAY.** `lastFlushError()` (`:2329`) is sticky-first-failure
and its docs give the reasoning verbatim: *"The value is sticky and keeps the FIRST failure…
a later clean one could otherwise erase the report before you ever looked."* That argument applies
unchanged here. **Add a second slot; two slots, two jobs** — exactly what FatFs does (`FRESULT` per
call plus a latched `fp->err`). `closeFileHandle()` returns it if set and no newer failure supersedes
it.

⛔ **AND THE `errseq_t` RULE TRAVELS WITH IT: do not clear on read, and keep it strictly per-handle,
never per-cog.** A single shared flag consumed by its first reader converts a detectable failure into
an affirmatively reported success for every other reader — the pre-4.13 Linux writeback bug, and the
cause of PostgreSQL's `fsyncgate`. Two cogs, or a library layer calling `error()` for its own reasons,
would be enough.

### 2. Separate disk-full from media error

FatFs splits them: `FR_OK` + short count = volume full; `FR_DISK_ERR` + short = media failure. The
count never carries the distinction alone. Ours routes card failure, full disk **and** bad cluster
chain through one channel, which makes `handleError()` **mandatory** to tell them apart rather than
merely advisable. Give them distinguishable codes.

### 3. State in the contract that a short count is never benign

Already true; not stated in those words. One sentence in `writeHandle()`'s docstring converts the
count from something a caller might read as routine into a documented trigger to call
`handleError()`. Nearly free, and it is what separates the stdio position from the POSIX one.

### ⭐ Considered and NOT adopted: FatFs-style handle poisoning

FatFs re-checks `fp->err` at the top of six entry points, so a caller who ignores one return gets the
same error forever. It is the strongest anti-miss mechanism in the survey — **and we already have it
in substance**, because the dirty sector will not go away and every buffer-evicting operation
re-attempts it. Adding an explicit poison flag on top would duplicate a guarantee the dirty-buffer
discipline already provides, and would risk diverging from it. Revisit only if the dirty-buffer
invariant is ever weakened.

---

## Confidence

Driver claims: read directly at the cited lines. Survey claims: the agent read actual library source
and standards text (FatFs `ff.c` R0.16, SdFat `FatFile.cpp`, littlefs `lfs.c`, ESP-IDF
`vfs_fat.c`, FreeRTOS+FAT `ff_stdio.c`/`ff_file.c`, glibc `libio/iofclose.c`, ISO C11 n1570, POSIX
pages, kernel `errseq.rst`).

⚠ **Flagged as NOT primary-source verified, and not to be quoted into a spec without re-checking:**
the Linux `write(2)`/`close(2)` man-page wording came through a fetch summariser rather than raw
text; the CERT ERR33-C table likewise; the n1570 mirror is an unofficial transcription of the
*committee draft*, not published ISO; and the specific pre-`errseq_t` mechanism (first-reader-clears)
could **not** be confirmed from LWN or kernel source in this pass — the lesson is solid, that
mechanism detail is not. musl's `fclose` was not retrieved; no claim is made about it.
