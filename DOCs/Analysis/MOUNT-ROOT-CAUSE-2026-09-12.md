# The mount failure: the first four transfers of initCard never clock

**2026-09-12 · container-side · zero bench time · supersedes `MOUNT-REGRESSION-BISECT-2026-09-12.md`**

That document's suspect ranking rests on one filter — *"spares init, spares writing, hits the
first data-sector READ"*. **The first clause is false, and the sweep's own transcript says so.**
Everything ranked by that filter has to be re-ranked.

---

## 1 · The premise that failed, and how it failed

`MOUNT-REGRESSION-BISECT-2026-09-12.md` §1 tabulates `initCardOnly()` as **works**. In the
transcript it does not:

| | `tools/logs/SD_RT_mount_tests_260911-234009.log` |
|---|---|
| test #37 `initCardOnly for raw fixture access` | `:281` — `initCardOnly(): -3 (expected 0)` → FAIL |
| test #43 `initCardOnly enters RAW mode` | `:367` — `initCardOnly(): -3 (expected 0)` → FAIL |
| test #48 `initCardOnly() while mounted` | `:395` — `initCardOnly(): -3 (expected -20)` → FAIL |

⛔ **`initCardOnly()` reads no data sector at all.** It runs `CMD_INIT_CARD_ONLY` and returns
`last_init_error`. So the `-3` is born in **`initCard()`**, not in `readSector()`'s data-start-token
poll at `:11390`, and not on the first data-sector read.

⭐ **Where the wrong premise came from is worth recording, because it is a repeat of a shape this
project already named.** The bench's hand-back said *"initCardOnly works, mount does not"*. That
was a **report**, and a report is not a verification (central D2). It was carried into an analysis
document as a table row, and the ranking in §6 was then built on top of it without anyone
re-opening the log. One `grep initCardOnly` on the log refutes it.

## 2 · The symptom set, gathered mechanically

From all 29 per-suite logs of `tools/logs/sweep_260911-233253.txt`, not from one.

| | |
|---|---|
| **S1 · one failure, 26 times** | `mount()` → `-3` `E_BAD_RESPONSE`. Suite 1 reached test 12 (25 pass / 23 fail); every other suite died at its own test 1 in 3-4 s |
| **S2 · init is the site** | `initCardOnly()` → `-3` as well. No sector read is involved |
| **S3 · a dead-constant duration** | cold mount **662 ms**, 28 of 29 suites, min 659 / max 672. Repeat mounts within one already-running worker: **~481 ms**, min 480 / max 485 |
| **S4 · the healthy figure** | the same suite at `8c8b30d` (2026-09-03): mount **216 ms**, cycles **200-201 ms**, 48 pass / 0 fail |
| **S5 · the card is exonerated by measurement** | identifies clean before *and* after, `warnings=$00`, CRC enforces, sweep-start fsck clean, 29 of 29 reformats OK |
| **S6 · ⭐⭐ the same driver initialises the same card, in the same sweep, minutes apart** | `SD_card_identify` (`:29` — `psn=$00000F14 sysclk=350000000 spi_hz=25000000`), `SD_FAT32_fsck`, `SD_FAT32_audit`, and `SD_format_card` **29 times**, every one successful, zero `FAIL` across all 29 format logs |
| **S7 · one suite carried the diagnostics** | `SD_RT_recovery_tests_260911-234251.log:30` — `error=-3 rxTimeouts=4 stallOps=$BFBF_BFBF stallSeq=$0403_0201`. **No other suite in the sweep reports a single diagnostic counter** |

⛔ **S3 is not a card being slow.** A card doing post-format housekeeping produces a *variable*
delay. 662 ms across 28 suites with a 13 ms spread is a **deterministic code path**.

⭐ **S6 is the strongest discriminator in the set and it costs nothing.** `SD_card_identify` runs
at the **same `_CLKFREQ = 350_000_000`** as the suites, on the same card, through the same
`initCard()`, seconds away from a failing suite — and succeeds. That eliminates, in one stroke:
the card, the card's post-format state, the socket, the wiring, the sysclk, and the SPI target
speed. **What is left is what differs between those two binaries.**

## 3 · The failure was already named, seventeen times, a week earlier

`DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md`:

- **ROUND 64** (`:28583`) — *"THE FAILURE HAS A NAME: `error=-3 rxTimeouts=4`"*.
- **ROUND 67** (`:28941`) — *"`stallSeq=$0403_0201`. THE FIRST FOUR TRANSFERS OF `initCard`,
  CONSECUTIVE, THEN IT WORKS. 5 FOR 5."* and `:28955` *"THE ORDINALS ARE `$01, $02, $03, $04` —
  THE FIRST FOUR, IN ORDER, WITH NO GAPS."* and `:28964` *"transfers 5 through 10 SUCCEED. The
  stalls do not continue and they do not recur later. `initCard` fails at a command afterwards,
  but the dummy-clock loop finishes."*
- **ROUND 68** (`:29051`) — the `SD_INIT_SETTLE_PROBE` limb **was run**, twice, byte-identical:

  | arm | result |
  |---|---|
  | control | `rxTimeouts=4  stallOps=$BFBF_BFBF  stallSeq=$0403_0201` |
  | `-D SD_INIT_SETTLE_PROBE` (400 ms settle before the first transfer) | `rxTimeouts=1  stallOps=$0000_00BF  stallSeq=$0000_0001` |

  *"The wait fixes 2, 3 and 4. It does not fix 1."*

Reproduced **17 for 17** across crossings 13-16. Timeline in UTC (bench logs are MDT, git is UTC):

| | |
|---|---|
| `8c8b30d` 09-03 19:20 | last green sweep — `SD_RT_mount_tests` **48 pass / 0 fail** |
| `a9647a9` 09-05 03:26 | *"The wait underneath every command gets a bound"* — `RX_POLL_LIMIT` introduced |
| ROUND 64 09-05 03:47 | **`error=-3 rxTimeouts=4` first observed — 21 minutes later** |

⛔⛔ **So the driver has been unable to mount since 2026-09-05, it was measured seventeen times,
and it was read as a property of the test vehicle rather than as a driver regression.** The one
suite that printed the counters — `SD_RT_recovery_tests` — was being used as a carrier for the
export campaign, so *"recovery_tests cannot mount"* was filed as noise around that campaign
rather than as the driver failing. The 2026-09-11 gate was simply the first broad run since.

⭐ **This is the cost of S7 stated as a number: 26 suites reported `-3` and 25 of them could not
say why, because the diagnostic lived in exactly one suite.**

## 4 · What the 662 ms is made of

Every term is a constant in the driver; none is card-dependent.

| term | source | cost |
|---|---|---|
| power-on delay | `POWER_ON_DELAY_MS = 100` (`:945`) | 100 ms |
| recovery flush | `RECOVERY_FLUSH_CLKS = 4096` × (`waitus(10)` × 2) (`:967`, `:10673-10677`) | 81.9 ms |
| smart-pin settle | `SMARTPIN_SETTLE_US = 100` (`:965`) | 0.1 ms |
| **four expired receives** | `rxTimeouts=4` × RX_POLL_LIMIT (~69 ms measured, ROUND 67 `:28990`) | **276 ms** |
| CMD12 quiesce + retry delay | `CMD_RETRY_DELAY_MS = 10` (`:970`) | 10 ms |
| CMD0 retries, command time, CMD8, ACMD41 polls | | remainder |

100 + 82 + 276 + 10 ≈ **468 ms of fixed cost before a single command is judged**, against a
healthy-path total of 216 ms. ROUND 67 reached the same closure independently (`:28990`): *"four
expiries ≈ 276 ms … sits comfortably inside the 661 / 662 ms window ROUND 64 measured to 1 ms."*

⭐ **The arithmetic closes on the observed constant from two directions, so the four stalls are
not a side-effect of the failure — they ARE the 662 ms.**

## 5 · What a stall can and cannot mean

⛔ **A stall cannot be the card.** `p2kbArchSmartPin11101SyncSerialReceive`: SYNC_RX raises IN when
the configured count of **B-input clock edges** has arrived; the A-input data is merely sampled. A
card that is not ready leaves MISO at the pull-up **and IN still rises on schedule**. So
`rxTimeouts` counts transfers in which **SCK did not deliver its edges** — a clock-side fault. The
card is exonerated by mechanism, not merely by the absence of evidence against it.

The transfer is `sp_transfer_8` (`:10338`). Its clock is one instruction: `WYPIN #16, _sck`. **It
never sets SCK's DIR** — it inherits an SCK that `applySPISpeed()` enabled with `pinl(sck)` (DRVL,
`:10195`). `initSPIPins()` deliberately leaves SCK disabled (`:10100`, *"awaiting applySPISpeed"*).

## 6 · The leading candidate, stated as a candidate

⭐ **The worker cog is debug-enabled, and nobody chose that.**

`p2kbArchDebugInterrupt`, authoritative, two halves that matter here:

> *"A debug-enabled cog takes a debug interrupt on every (re)start from a COGINIT exercised upon it."*

> `$1F8..$1FC` — *"saves `$000..$00F` to hub, loads the debugger, JMP #0"*; `$1FD..$1FF` —
> *"restores `$000..$00F` from hub, then RETI0"*. Under limitations: *"Debug ISR hub access
> affects timing."*

`DOCs/Analysis/DEBUG-COG-PARTICIPATION-2026-09-12.md` §3 measured the default: **`DEBUG_COGS`
defaults to `$FF` — all eight cogs debug-enabled** — and `run_test.sh:323` always passes
`pnut-ts -d`. `mount()` calls `start()`, which is a **COGINIT on the worker cog**, and `initCard()`
runs on that cog immediately afterwards. The first transfers of `initCard` are therefore the
transfers that sit closest to a guaranteed debug interrupt.

**Why this fits what was measured, including the part that has resisted explanation:**

- The stalls are the **first four**, consecutive, then recovery — a startup-proximate event, not a
  recurring one.
- A **400 ms wait before the first transfer fixed 2, 3 and 4 but not 1**. A single settle-time
  deficiency would have been fixed for all four or none; an event that must *drain* is fixed for
  everything after it while the transfer that races it is not.
- It is **clock-side**, which §5 requires.
- It is **per-binary, not per-card**, which S6 requires.

⛔ **No mechanism is asserted.** What is established is that a condition nobody chose has been
present in every run, that it is removable by one byte, and that removing it is testable without
disturbing anything else. Whether it *is* the cause is what crossing 39 §B decides.

## 7 · Three defects found by inspection, independent of which one is proximate

Each is real, each is reachable by a user, and each is fixed regardless of the run's verdict.

**D-a · An expiry that impersonates data.** `:10422-10428` — the expiry path does `DIRL _miso`,
then falls through to `.rxdone` and `RDPIN raw_result, _miso`, **reading the pin it has just
disabled**, and returns it as `rxByte` with no marker. Every caller reads a byte. Returning `$FF`
(idle) would let each caller's own deadline expire and report `E_TIMEOUT` honestly.

**D-b · A bound tighter than the deadline it serves.** `RX_POLL_LIMIT` ≈ 69 ms sits underneath
`card_read_timeout_ms` = 100 ms. The outer loop is written to poll the full 100 ms the spec allows
and is never given the chance. The deadlines it can sit under, from the source: SDHC/SDXC read
100 ms (`:14064`), write 1 000 ms (`:549`), and **SDSC read up to 5 000 ms** (`:14117`) — the largest,
~72× the bound. ⭐ **D-a may dissolve D-b:** once an expiry returns `$FF`, each outer wait simply
polls again until its own deadline, and the inner bound becomes a poll slice rather than a deadline.
Whether every caller behaves that way is checked at fix time, not assumed.

**D-c · ⭐ NEW — a teardown with no matching re-enable.** The streamer expiry paths (`:11479`,
`:11743`, `:12234`, `:12282`, `:12302`, `:12595`) do `XSTOP` then `DIRL _sck`, *"stop and RESET the
clock smart pin"*. **Nothing re-enables SCK afterwards**, and `sp_transfer_8` does not set SCK's
DIR — it only issues `WYPIN`. So after any streamer timeout, every subsequent byte transfer runs
with a disabled clock and stalls forever after. The successful streamer paths are self-contained
(`FLTL`/`DIRH` at `:11448`, `DIRL`/`DRVL` at `:12203`); only the **expiry** paths leak the state.
Latent — it needs a streamer timeout to arm, so it is not the mount cause — but it converts one
transient into a permanently dead bus.

## 8 · What closes this — the acceptance criterion, set by Stephen

Stephen, 2026-09-12: *"I want the regression test to pass on two different cards after the mount
problem fix."* And on which cards: *"the 8GB gigastone and the red lexar is fine"*.

The mount work is **not done** until all of these are true, in this order:

1. **Proximate cause named** — crossing 39 decides it; §6's candidate is confirmed or eliminated.
2. **Fixed by root cause**, plus D-a, D-b and D-c from §7, which are fixed regardless of the verdict.
3. **Gate 1 passes 100 % on the red Lexar A1 64GB `$3354_9024`** — the full `run_regression.sh`,
   reformat-before-every-suite, from a fully green transcript.
4. **Gate 1 passes 100 % on the Gigastone 8GB SDHC** — same run, same standard.

⭐ **Why these two are a strong pair:** different manufacturers and controllers (Longsys/Lexar
`MSSD0` SDXC 6.x against Gigastone SDHC 3.x), and different capacity classes. A fault that is
really one card's quirk cannot pass on both, and a fix that only suits one cannot certify.

⛔ **Neither is the `$0000_0E2F` unmarked 64GB Gigastone**, which is never formatted.
Format authority for both: Stephen's 2026-09-12 grant covering every catalog card but that one.

## 9 · Provenance

- All 29 per-suite logs and 29 format logs of `tools/logs/sweep_260911-233253.txt`, read directly.
- `tools/logs/sweep_260903-140711.txt` and `SD_RT_mount_tests_260903-141453.log` for the healthy
  figures.
- `DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md` rounds 23, 64, 67, 68, quoted at the lines cited.
- `p2kbArchDebugInterrupt`, `p2kbArchSmartPin11101SyncSerialReceive`, `p2kbPasm2Djnz` via `p2kb_get`.
- Commit dates from `git log` (UTC) reconciled against bench log timestamps (MDT, UTC-6).
- Nothing reverted, no checkout, no mixed tree, no bench time.
