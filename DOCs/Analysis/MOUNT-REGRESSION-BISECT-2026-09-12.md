# The mount regression: a bounded wait that returns an unmarked byte

**2026-09-12 · container-side · zero bench time · bisect by inspection**

Crossing 37 section A collapsed gate 1 — 26 of 29 suites failed, 49 pass / 48 fail against
508 pass at `8c8b30d` on 2026-09-03. This is the bisect the bench correctly refused to do
(*"bisecting needs checkouts, and the bench never reconstructs a mixed tree"*).

---

## 1 · The signature, and the asymmetry that narrows it

| observed | |
|---|---|
| `mount()` | returns **-3, `E_BAD_RESPONSE`** |
| `readSectorRaw(0)` | **FAILS** |
| `initCardOnly()` | **works** |
| all 29 card reformats | **succeeded** |
| the card | identifies clean before AND after, `warnings=$00`, CRC enforces, fsck clean |

⛔ **The card is not at fault and must not be reported as one.** The bench proved that rather
than assuming it.

⭐ **The asymmetry is the filter: whatever this is spares card init, spares writing, and hits
the first data-sector READ.**

## 1a · ⭐⭐ EVERY FAILURE WAS ON A FRESHLY FORMATTED CARD, AND NOBODY HAD NAMED THAT

Stephen asked the question this section exists to answer: *is this failure after a new
format?* **It is — every one of the 26.**

`tools/run_regression.sh:176` sets `CLEAN_EACH=true` as the **default**, and `:1409` acts on
it by reformatting before **every** suite. That is why 29 suites produced 29 reformats. So
all 26 mount failures share a precondition that appears nowhere in the failure description:

> **the card had been completely rewritten seconds earlier, and the format itself succeeded
> every time** — 29 of 29 OK, 11-13 s each, 356 s total.

### Verified in the transcript, not inferred from the runner

Stephen pushed on exactly the right seam: the runner's source says a format *should* happen,
which is not the same as a log saying it *did*. Checked against
`tools/logs/sweep_260911-233253.txt`:

| | |
|---|---|
| `[reformat] baseline` | 1 |
| `[reformat] before <suite>` | 27 |
| `[reformat] after <suite>` | 1 (after `fatchain`) |
| **total** | **29**, and **every one reported OK** |
| suites executed | **29** |
| suites with a reformat on the immediately preceding line | **29 of 29**, checked mechanically |

⚠ **My first statement of this was right in substance and wrong in its accounting**, and the
difference is not cosmetic. I said "29 reformats, one before each suite." It is
**baseline + 27 before + 1 after**, and three suites have no `before` line at all:
`SD_RT_format_tests` (excluded from gate 1, never ran), `SD_RT_multihandle_tests` (suite
17, covered by the `after fatchain` reformat on the line immediately above it), and —
⭐ **`SD_RT_mount_tests`, which is suite 1/29 and was covered by the BASELINE reformat.**

⭐⭐ **That last one matters, because `SD_RT_mount_tests` is the ONLY suite that reached the
diagnostic** — 25 pass / 23 fail in 14 s, failing at test 12. Every other suite died at its
own test 1 in 3-4 s. So the single richest observation we have came from a card whose
preparation was **fsck (57 s) then baseline format (11 s)**, while suites 2-29 each had a
plain 12-13 s reformat. Both are "immediately after a format"; they are not the same
preparation, and nothing yet says whether that difference matters.

⛔ **We have no observation of `mount()` failing on a settled card.** That is a hole in the
evidence, not a property of the driver.

⛔ **And it means the ranked bisect below may be looking in the wrong place.** The suspect
list in §6 was built from one filter — *spares init, spares writing, hits the first read*.
Format-proximity is a **second, independent** filter that was never applied, and it admits a
suspect set the first one excludes entirely: post-format card state, an internal-busy or
garbage-collection window the driver does not wait out, or whatever the format utility leaves
behind on its way out of its temporary cog.

⭐ **The discriminator is two runs and needs no new code** — `run_test.sh` alone does not
format, so a settled-card mount and a format-then-mount, compared, separate the two readings.
Crossing 38 §A is built on exactly that, and its first draft got this wrong: it called for
`run_test.sh` alone and pre-registered that as *the* regression test, when it is a
**different experiment from the one that failed** and a pass there would have exonerated
nothing.

⚠ **The scope of the bisect was also narrower than the change surface.** §6 ranks the 21
commits to `micro_sd_fat32_fs.spin2`; **58 commits touched `src/`**. The format utility took
one (`604d727`, a comment/tier-name edit) and `SD_RT_mount_tests.spin2` itself took three.
None of those were examined against this failure.

## 2 · Where `-3` is born

`src/micro_sd_fat32_fs.spin2:11390`, inside `readSector()`'s data-start-token poll. `$FE`
ends the wait, `$FF` continues it, and **any other byte sets `status := E_BAD_RESPONSE`**. A
timeout is a *different* path a few lines below returning `E_TIMEOUT`.

So the card is answering with a byte that is neither idle nor the start token. That is a
**misaligned or fabricated byte**, not a silent card.

## 3 · The prime suspect, and it is a reporting defect regardless

Twenty-one driver commits landed since the last green sweep. Ranked by inspection, one is
PRIME: **`a9647a9` — "The wait underneath every command gets a bound"**.

It bounded `sp_transfer_8` / `sp_transfer_32`, whose MISO wait had been an unbounded
`TESTP _miso / if_nz JMP` spin. **Bounding it was right** — an unbounded wait wedged mount
twice at crossing 11, and that is what the commit set out to fix.

⛔ **But the expiry path falls through** (`src/micro_sd_fat32_fs.spin2:10422-10428`):

```
              DIRL      _miso          ' reset the half-run receiver
              MOV       rx_late, #1
.rxdone
              RDPIN     raw_result, _miso     <-- reads the pin DIRL just disabled
              MOV       rxByte, raw_result
              REV       rxByte
              ZEROX     rxByte, #7
```

**The value returned to the caller carries no marker.** `rx_late` is set and
`diag_rx_timeouts` is incremented under `SD_INCLUDE_HEALTH`, but `rxByte` — the thing every
caller actually reads — is whatever `RDPIN` produced from a smart pin that was just reset.

⭐ **So a stalled receive reaches `readSector`'s token poll wearing a bad-response costume,**
and the driver reports `E_BAD_RESPONSE` for a fault that is nothing of the kind. Before
`a9647a9` the same stall hung the worker cog forever — unmistakable, and impossible to
mistake for a card problem.

⚠ **This is a defect in its own right and will be fixed whatever the run says.** An expiry
must not be able to impersonate data. What the run decides is whether it is also the
**proximate cause** of tonight's collapse.

## 4 · What the bound firing would require, stated honestly

`RX_POLL_LIMIT = 4_000_000` DJNZ iterations ≈ **69 ms at 350 MHz**, against a slowest
legitimate byte of ~7,000 sysclks at the 400 kHz init speed. For it to fire, a single byte
must stall for ~69 ms.

⭐ **That is a large number, and it cuts both ways.** If `rxTimeouts > 0` then something is
stalling a byte for 69 ms and *that* is the real fault — the garbage return merely disguised
it. If `rxTimeouts = 0` the bound never fired, `a9647a9` is exonerated as proximate cause,
and the unexpected byte came from somewhere else entirely.

⛔ **I am not asserting which. Labelled OPEN.** The counter already exists, shipped, at HEALTH
tier — `getRxTimeoutCount()`, whose own documentation says *"MUST BE ZERO… it has no benign
reading."* One run reads it.

## 4a · ⭐⭐⭐ THE INNER BOUND IS TIGHTER THAN THE OUTER DEADLINE IT SITS UNDER

This is arithmetic, not a hypothesis, and it is the answer to *why now*.

| | value | where |
|---|---|---|
| outer deadline on the data-start-token wait | **100 ms** | `card_read_timeout_ms`, fixed for SDHC/SDXC, `parseTimeouts` |
| inner bound on a single byte inside that wait | **~69 ms** | `RX_POLL_LIMIT = 4_000_000` DJNZ at 350 MHz |
| worst case measured on a *healthy* card | **40 ms** | session 79, quoted in `parseTimeouts`' own comment |

⛔ **69 ms < 100 ms, so the primitive gives up BEFORE the deadline above it does.** The outer
loop is written to keep polling for the full 100 ms the spec allows, and it is never given
the chance. And because the expiry returns an unmarked byte rather than `$FF`, the outer loop
does not merely stop early — **it stops early and misnames the reason**, reporting
`E_BAD_RESPONSE` for a card that was still legitimately working.

⭐ **The window is real and it is narrow: 69-100 ms.** A healthy card's measured worst was
40 ms, so nothing fires in normal operation — which is exactly why this passed every bench
run until a card got slower than usual. **An SDXC immediately after a full format is the
canonical case of "slower than usual"**: it has just taken heavy writes and is doing internal
housekeeping, and it is entitled to the full 100 ms.

⭐⭐ **And it explains the shape of the whole history.** Before `a9647a9` this same slow card
**hung** — that is crossing 11's mount wedge, 2 for 2, which `a9647a9` was written to fix.
Bounding the wait was right. Bounding it *below the deadline it serves*, and returning data
on expiry, traded a hang for a wrong answer. **The underlying condition is not new; only its
face is.**

⚠ **Still OPEN, and one number settles it:** whether the bound actually fired on the night.
`rxTimeouts > 0` says it did. `rxTimeouts = 0` says the card was not slow and the bad byte
came from somewhere else — in which case this structural defect is still real and still gets
fixed, but is not the proximate cause.

⭐ **The fix follows from the table and does not need the run:** a bound underneath a deadline
must be LOOSER than every deadline above it, and its expiry must return something no caller
can mistake for data — `$FF` (idle) lets the outer 100 ms timeout do exactly the job it was
written to do, and report `E_TIMEOUT` honestly when it expires.

## 5 · Why we could not read it from tonight's logs

`SD_RT_mount_tests` prints `error()`, `lastCMD13`, CRC counts and `recvCRC/calcCRC` on the
mount-failure path — **and not `rxTimeouts`.** The one suite in the tree that reports it is
`SD_RT_recovery_tests`, which never ran tonight.

⛔ That is the failure-path-diagnostic rule being broken in our own suite: *surfacing a status
without its diagnostics is a partial fix — it says something broke and withholds the
evidence.* Added to the mount-failure branch in this change, before **and** after the raw
read, since the raw read is the operation that failed.

## 6 · Ranked suspects

| sha | rank | why |
|---|---|---|
| `a9647a9` | **PRIME** | bounds the primitive under every command byte; expiry returns an unmarked byte indistinguishable from data |
| `6ec5949` | POSSIBLE | same bounded-DJNZ pattern one commit earlier, on the streamer burst — **but its expiry returns a clean `E_TIMEOUT`**, so it cannot produce this signature. It matters as the template `a9647a9` copied without carrying the clean-return across |
| `7d0f219` | UNLIKELY, traced and cleared | gives `sp_transfer_8` a dual `#ifdef SD_INCLUDE_DEBUG` declaration — the structurally suspicious shape. Local-slot count is 12 of the 16 inline-PASM-reachable slots (no aliasing), and the added `TESTP`/`RQPIN` reads execute only on the already-failing branch. Recorded as cleared rather than silently dropped |
| 18 others | EXCLUDED | documentation, comment, rename, tier-bookkeeping and utility changes with no bus-facing code |

⚠ **This ranking is inspection, not measurement.** No commit has been reverted and nothing has
been proven. §4's counter is what converts it.

## 7 · Provenance

- Bench observation: `1f15dbc`, `DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md` session 148.
- Diffs read with `git show <sha> -- src/micro_sd_fat32_fs.spin2` over
  `git log 8c8b30d..7b75380`; the PRIME suspect's expiry path re-read at source before
  this was written.
- Nothing reverted, no checkout, no mixed tree.
