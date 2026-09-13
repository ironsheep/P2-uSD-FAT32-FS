# The mount failure: the first four transfers of initCard never clock

**2026-09-12 · container-side · zero bench time · supersedes `MOUNT-REGRESSION-BISECT-2026-09-12.md`**

> ⭐ **CURRENT STATE — ROOT CAUSE NAMED (§13).** It is not the driver. The test harness's
> suite observer ran `pinlow(-1)` on cog 0 — all of P32..P63, including the SD socket's MISO —
> because pnut-ts v1.55.5 folds the constant guard `HEARTBEAT_PIN >= 0` as unsigned. Proven in
> the compiled bytecode and **confirmed on silicon in both directions by crossing 42** (§13.5).
> ⚠ With mount working, `SD_RT_mount_tests` reaches a hang after test #15 that carries «#167»'s
> signature (§14) — not named yet, and it blocks the two-card certification. §2-§12 are the
> investigation that led to §13 and are kept as its record.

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
card that is not ready leaves MISO idle **and IN still rises on schedule**. The card is exonerated
by mechanism, not merely by the absence of evidence against it.

⛔ **And it is not the clock generator either — measured, crossing 39.** At the first stall the
driver reads SCK's own IN flag before tearing anything down: **`stall1 sckIn=1` in all four runs.**
`p2kbArchSmartPin00101TransitionOutput`: IN is raised when the Y transitions complete, and
`initSPIPins()` resets the SCK smart pin immediately before transfer 1, so for the first stall the
reading is not stale. **SCK's 16 transitions finished, and MISO's receiver still did not report a
byte.** The fault is on the P2's receive side of the transfer.

The transfer is `sp_transfer_8` (`:10338`). Its clock is one instruction: `WYPIN #16, _sck`. It
never sets SCK's DIR — it inherits an SCK that `applySPISpeed()` enabled with `pinl(sck)` (DRVL).
The receiver is re-armed on every call with `WXPIN #$27` · `AKPIN` · `DIRH` on MISO.

## 6 · The candidate this section carried — ELIMINATED by crossing 39

⛔ **Worker-cog debug participation is not the cause.** Crossing 39 §B built the suite with the
worker outside `DEBUG_COGS` (a different binary, md5 verified) and it failed identically:
`rxTimeouts=4`, 25 of 48. The reasoning below is kept because it is why the run was made.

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

> ✅ **All three FIXED IN THE TREE, 2026-09-12, after §13 named the proximate cause** — awaiting bench
> certification (gate 1). D-a as corrected below (`RX_EXPIRED`, plus `bExpired` for 32 bits); D-b closed
> by D-a, confirmed against every call site; D-c by re-enabling SCK at all six expiry sites and restoring
> MISO/MOSI before the timeout check. They landed with the fix for the driver's two caller-cog pin writes.

Each is real, each is reachable by a user, and each is fixed regardless of the run's verdict.

**D-a · An expiry that impersonates data.** `:10422-10428` — the expiry path does `DIRL _miso`,
then falls through to `.rxdone` and `RDPIN raw_result, _miso`, **reading the pin it has just
disabled**, and returns it as `rxByte` with no marker. Every caller reads a byte.

⛔ **No in-range value is safe to return instead** — a survey of every call site, 2026-09-12, after §13:
`$FF` is exactly what `waitBusyComplete` waits for, so a stalled receive would read as *"write
finished"*; `$00` has bit 7 clear, so every R1 poll (`cmdWithCRC`, the CMD13 transaction, the register
fetch) would accept it as a clean reply to a command that never answered. The fix returns
`RX_EXPIRED = -1`, outside 0..255, which every waiting caller treats as "no byte yet"; the few that end a
wait on "anything but `$FF`" exclude it by name. `sp_transfer_32` has no spare value, so it reports
expiry as a second result, and `cmdWithCRC` turns an expired CMD8/CMD58 tail into a timeout rather
than an OCR of 0.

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

## 10 · After crossing 39 — what the whole record says, including the part §2-§6 never read

### 10.1 ⛔ This document was written without the cog-shape evidence of 2026-09-05/06

`DOCs/Analysis/MOUNT-BLOCKER-COG-DEPENDENCE.md` and run-notes rounds 71-73 hold the strongest
measurement this campaign has made on this failure, and §2-§6 above do not cite them. **That
document is live evidence and is NOT superseded by this one.** What it measured:

| | |
|---|---|
| **one binary, one invocation** (round 73) | `callerCog=launched` → `-3`, every time · `callerCog=cog0` → `0`, `spiHz=25_000_000`, every time |
| order (`-D COG0_FIRST`) | does not move the verdict — only the stall count |
| ⭐ **warm launched limb** | `-3` with **`rxTimeouts=0`**, twice — **the four stalls are not necessary for the `-3`**; they belong to the cold path |
| flag tier, entry point | flat in both cog shapes (rounds 71-72) |
| `-3` producer | three sites inside `initCard()`; the `TIERSITE` line built to separate them was **never captured** |

### 10.2 ⭐ Four variables move together between the two shapes, not three

The 09-06 document named caller cog id, worker cog id (`cogspin(NEWCOG, fs_worker(), ...)`) and cog
count. **The fourth is what cog 0 is doing while the worker runs `initCard()`:** in the cog-0 shape
cog 0 *is* the caller and sleeps in `WAITATN`; in the launched shape it runs
`isp_rt_utilities.observeSuiteCog()` — a `waitms` poll loop that emits debug lines at t=0 and every
5 s. No run has separated any of the four.

### 10.3 ⭐⭐ The launched shape was NOT sufficient on 2026-09-03, with identical driver source

- `tools/logs/SD_RT_mount_tests_260903-141453.log` — the test body is **`Cog1`** (launched), card
  `$0000_0F14`, **48 pass / 0 fail**, mount 216 ms. Suites have run on a launched cog since `eee9d93`
  (2026-08-30).
- Round 60, the first hang, ran driver `96345a7`. **`git diff 96345a7 8c8b30d -- src/micro_sd_fat32_fs.spin2`
  is empty.** The driver that first failed is the driver that had just passed.
- What changed in `src/` between them: `e74853b` added `SD_INCLUDE_MAILBOX_CHECK` and
  `registerMailboxWatch()` to 27 suites; `isp_rt_utilities` gained a heartbeat compiled **disabled**
  (`HEARTBEAT_PIN = -1`) and one `MAILBOX: NOT ARMED` debug line; fatchain and recovery suites.
  `tools/run_test.sh` did not change.

So a mechanism has to explain **both** a runtime axis inside one binary (10.1) **and** a build axis
at fixed driver source (10.3). Neither alone is the whole account.

### 10.4 The `SD_INCLUDE_MAILBOX_CHECK` correlation — real, and confounded

Every failing `SD_RT` suite exports it; the only one that does not (fifo, cardless) passed; the four
utilities that init the same card fine do not. ⛔ **But every suite calls the driver from a launched
cog and every utility calls it from cog 0**, so the correlation cannot separate the flag from 10.1.
Round 72's `TIER_LEAN` launched limb (no flag) failed and round 73's `TIER_SUITE` cog-0 limb (flag)
passed — on driver `6825c18`, not today's. **Nobody has built the failing suite without the flag.**
Crossing 40 §A does.

### 10.5 ⭐ The failing command is CMD0, and the byte it got back was never recorded

Crossing 39, all four runs: `lastCmd op=0 r1_ms=0 polls=1`, `initProbe` bit 1 set, `flush_extra`
2 180 (`$0008_8402`). The CMD0 frame was sent (the R1 poll loop ran; the forged-R1 path exists only
under `SD_INCLUDE_TEST_HOOKS`, which the suite does not export), a reply with bit 7 clear arrived on
the **first** poll, and it was not `$01` — on every one of the five attempts, because the loop quits
only on `R1_IN_IDLE`. **This is site A.** ⛔ The driver latches no CMD0 reply byte, so the one value
that says what the card thinks it is doing has never been observed.

### 10.6 Eliminated by reading, 2026-09-12

- **The caller cog drives no SD pin.** `start()` and `mount()`/`initCardOnly()` on the caller do
  `LOCKNEW`, `cogspin` and `send_command` only, so per-cog OUT/DIR ORing cannot make the caller's
  identity matter.
- **The observer touches no pin.** Its tick is hub reads and debug output.
- **No `SD_INCLUDE_MAILBOX_CHECK` code runs inside `initCard()`.** Of its 14 blocks, the only one on
  the worker before init is `mb_worker_seq := mb_seq`, one hub copy. What the flag does change is
  image layout: 13 DAT longs and a byte inserted at `:1218`, one local in `send_command`.
- Spin2 locals are zeroed on entry (`p2kbSpin2MethodDefinition`), so `bForged` in `cmdWithCRC` is a
  real `FALSE` in builds without `TEST_HOOKS`.

### 10.7 Standing — the proximate cause is NOT named

Any mechanism must account for all four: **(a)** one binary, cog-0 caller passes and launched caller
fails; **(b)** the launched shape passed on 09-03 with identical driver source; **(c)** CMD0 answered
on its first poll, not idle, five times; **(d)** four cold receive stalls with SCK's transitions
complete. D-a, D-b and D-c (§7) remain held.

## 11 · Crossing 40 — what it decides

Four runs, one card (violet Gigastone 64GB `$0000_0F14`, already seated), nothing formatted.

| run | build | md5 (container, pnut-ts v1.55.5) | decides |
|---|---|---|---|
| A1 | `SD_RT_mount_tests` | `30673f19285d32500fdbf3697372176a` | control — **byte-identical to crossing 39's bench-built A1/A2/B1**, so the two compilers agree |
| A2 | `SD_RT_mount_tests -D MT_NO_MAILBOX_CHECK` | `d57f516704845c317259c9941cdbc1a3` | 10.4 on the failing suite itself |
| A3 | `SD_init_tier_bisect -D TIER_LEAN` | `41fbe0495a6dc9a56b557e9c52c0007b` | whether round 73's cog-shape split still holds on today's driver |
| A4 | `SD_init_tier_bisect -D TIER_SUITE -D ENTRY_MOUNT` | `27ee06400ba4fb7bfb1f0db3dc65aaec` | the flag present with a cog-0 caller; first `TIERSITE` capture |

### 11.1 What crossing 40 measured (run notes SESSION 149 CROSSING 40, `b9ce7ef`) — every md5 matched

- ⭐ **`SD_INCLUDE_MAILBOX_CHECK` is ELIMINATED on the failing suite itself.** A2 (built without it, the
  monitor printing `MAILBOX: NOT ARMED`) produced A1's DIAG block field for field — `rxTimeouts=4`,
  `stallSeq=$0403_0201`, `stall1 sckIn=1`, `lastCmd op=0 r1_ms=0 polls=1` — except `flush_extra`
  (2 138 against 2 180). §10.4's correlation was the cog-shape confound.
- ⭐ **The cog-shape split holds on today's driver, with and without the flag.** A3 (`TIER_LEAN`) and A4
  (`TIER_SUITE`, `mount`): launched caller `status=-3 rxTimeouts=4`; cog-0 caller `status=0`,
  `spiHz=25_000_000`.
- `flush_extra` on the cold launched limb is 2 954 (A3); on the warm cog-0 limb that follows it, 0. The
  suites read 2 138-2 189. Recorded; not yet interpreted.

### 11.2 ⚠ A new symptom — the P2's debug output emitted wrong values, after the mount had failed

| | |
|---|---|
| **S8a** | A1 — the binary crossing 39 B1 ran to completion — printed `Value: 7 0 0 0 0 …` without end at test #42 (`evaluateSubBool`, *"remount green + volume label readable"*), ~65 600-character lines every ~330 ms until the 60 s timeout. Crossing 39 passed that sub-test's print normally. |
| **S8b** | A2 printed `freeSpace(): 0_000_000_000_…` without end at test #25. |
| **S8c** | A4's cog-0 limb printed `TIERBISECT … status=0`, and the very next line, from the same variable, `callerCog=` (empty) `… status 7`. |

All three are on the P2 side: Stephen has ruled that the host chain transfers what it receives without
loss. All three come **after** an init has failed on this rig, and S8a shows the same image behaving
differently on two runs. ⛔ **No mechanism is claimed.** What it does establish for the measurement:
**a single printed value from this rig can be wrong**, so every value that decides a verdict must be
printed twice, from separate lines, before it is read. Crossing 41's vehicle does that.

⚠ Kept in view, not adopted: a value print that never terminates is what a debugger reading corrupted
debug data would produce, and hub memory is only written from outside by the driver's buffers and the
streamer. §7 D-c (a streamer expiry path that leaves SCK disabled) is the nearest named defect in that
family. S8 is a candidate data-integrity defect and is carried with the mount work, not filed apart
from it.

## 12 · Crossing 41 — the four variables, one at a time, in one binary

`diagnostic-tests/SD_init_cog_shape.spin2`. Seven shapes, each one `initCardOnly()` then `sd.stop()`,
run forward and then in reverse:

| shape | caller | worker | cogs | cog 0 during init | worker started | |
|---|---|---|---|---|---|---|
| suite | launched 1 | 2 | 3 | observer | inside the call | control: must FAIL |
| cog0 | cog 0 | 1 | 2 | caller | inside the call | control: must PASS |
| cog0pre | cog 0 | 1 | 2 | caller | before the call | |
| count3 | cog 0 | 1 | 3 (cog 2 parked) | caller | before the call | |
| worker2 | cog 0 | 2 | 3 (cog 1 parked) | caller | inside the call | |
| launchW1 | launched 2 | 1 | 3 | observer | before the call | |
| silent | launched 1 | 2 | 3 | asleep in `WAITATN` | inside the call | |

Identities are measured (`COGID()`, the cog that started during the call, the running-cog mask), not
assumed. Caller and status each print in two lines (S8).

**The driver now records what the card answered.** `getInitCmdReplies()` (HEALTH) returns the R1 byte
CMD12 drew and the byte from each CMD0 attempt, `$FF` for no R1; it is written between commands, never
inside a transfer. `SD_RT_mount_tests` and `SD_RT_recovery_tests` print it in their mount-failure
diagnostics, so §10.5 becomes a reading.

⛔ Still held: D-a, D-b, D-c. `SD_init_tier_bisect` is kept until crossing 41's controls behave; its
caller-cog limb is superseded by this vehicle and it retires then. Its `CONTROL CELL: LEAN +
initCardOnly must SUCCEED` line predates round 72 and is wrong for the launched limb — do not read it.

## 13 · The root cause — the suite observer drove P32..P63 from cog 0

### 13.1 What crossing 41 measured (run notes SESSION 150, `301aada`)

Status identical in both passes, 14 of 14 shapes: **fail exactly where cog 0 ran
`observeSuiteCog()` during init** (`suite`, `launchW1`), pass everywhere else — including `worker2`
(worker on cog 2), `count3` (three cogs) and `silent` (launched caller, cog 0 asleep). ⚠ The brief
labelled the `worker2 P · launchW1 F` row *"CALLER COG"*; that pair moves four variables, and only
`suite F · silent P` moves one. Both fired rows read the same way: cog 0's observer.

The new reply latch named the wire state. Failing: CMD12 and all five CMD0 attempts `$00` on the
first poll, and `initProbe` `$000B_89xx` — MISO still LOW ~2 950 clocks after the recovery flush.
Passing: `flush_extra` 0, CMD0 `$01` on the first try. **The P2 was reading MISO low.**

### 13.2 The mechanism — found in the compiled bytecode, not inferred

`observeSuiteCog()` gained a heartbeat on 2026-09-04, guarded by `if HEARTBEAT_PIN >= 0` with
`HEARTBEAT_PIN = -1`. **pnut-ts v1.55.5 folds a constant `>` / `>=` as unsigned**
(`PNUT-TS-CONSTANT-FOLD-GT-2026-09-12.md`: 96-case truth table, 12 wrong, all `>`/`>=` with a negative
operand). The guard compiled to `A0 13 03 A0 35` — push TRUE, push -1, `PINLOW` — and the same
pattern for `PINTOGGLE` and `PINFLOAT`, **present in every suite binary built on 2026-09-12**.

A pin field of `-1` is base 63 plus 31 pins, wrapping within the group: **P32..P63.** So on cog 0,
for the whole life of every launched-cog suite:

| what cog 0 did | what it produced |
|---|---|
| `pinlow` on entry: DIR high, OUT low on every port-B pin | MISO (P58) became an **output driven low** — nothing else holds its OUT high. CMD12 and CMD0 read `$00` (§13.1, §10.5) |
| `pintoggle` every 250 ms | MISO alternating low and high — the flush saw it release ~60 ms in (`flush_extra` ≈ 2 950); cold and warm runs differ in where init lands in the cycle (§10.1's order-dependent stall count) |
| DIR held high on MISO from another cog | the driver's `DIRL`/`DIRH` on MISO can no longer reset or restart the receive smart pin — **the receive stalls with SCK's transitions complete** (§5, crossing 39) |
| `pinfloat` on exit | the next shape after a failure starts clean (crossing 41, §6 of the hand-back) |

It accounts for every standing fact in §10.7: **(a)** only the launched shapes run the observer;
**(b)** the 09-03 green run had the observer but not the heartbeat, which arrived in `62871fe`, the
first tree to hang; **(c)** CMD0's first poll reads a driven-low MISO; **(d)** the receiver cannot be
reset while another cog holds its DIR. And it explains the gate-1 collapse (26 of 29 suites) and
round 73's one-binary split, since `SD_init_tier_bisect`'s launched limb is observed and its cog-0
limb is not.

⛔ **The driver is not the cause of the regression.** D-a, D-b and D-c (§7) are still real defects
that a user can reach, and are fixed on their own terms before the two-card certification.

### 13.3 What else the observer's pins reached — carried, not yet claimed

P62/P63 are the debug serial pair and P56/P57 the LEDs; P57 carries the bench's 100 Ω jumper to SCK.
Cog 0 held all of them as outputs, toggling at 2 Hz. **S8** (wrong values in debug output, §11.2)
and the export campaign's symptoms from 2026-09-04 onward (`EXPORT-SYMPTOM-SET-2026-09-07.md`) ran
under this condition in any vehicle that used `observeSuiteCog()`. ⚠ Symptoms from before 2026-09-04
(S3 on 08-31, «#167» parked 09-01) cannot be this — the heartbeat did not exist yet. Each is
re-examined against a heartbeat-free run before anything is concluded.

### 13.4 The fix, and how it is verified

- **Removed, not re-guarded.** The heartbeat is deleted from `isp_rt_utilities`; the observer drives
  no pin. Rebuilt `SD_RT_mount_tests` and `SD_RT_recovery_tests` contain **zero** instances of the
  three folded patterns. `check_compiles` green.
- **Tree sweep:** the three heartbeat guards were the only constant `>`/`>=` with a negative operand
  in `src/` or `diagnostic-tests/`. The driver has none.
- **Crossing 42, both directions in one binary:** the observed shapes must now PASS, and a hand-made
  replica of the removed heartbeat on cog 0 (`mimicAll`, runtime pin field `-1`) must FAIL with the
  same signature. `mimicMiso` drives MISO alone, to name the pin. Then `SD_RT_mount_tests` must pass.
- **After that:** D-a/D-b/D-c, then gate 1 on the red Lexar A1 64GB and on the Gigastone 8GB (§8).

### 13.5 Confirmed on silicon, both ways — crossing 42 (run notes SESSION 150 CROSSING 42, `6a62fca`)

Every md5 matched; controls, self-consistency and all 12 identities held; status identical in both passes.

| shape | status | CMD0 replies | reading |
|---|---|---|---|
| `suite`, `launchW1` (observer, heartbeat removed) | **0** | `$01` on the first try | ⭐ **the fix** — the observer no longer breaks init |
| `mimicAll` (the old heartbeat by hand, P32..P63) | **-3** | `$0000_0000`, five tries | ⭐ **the mechanism reproduced on purpose**, crossing 41's signature exactly |
| `mimicMiso` (the same, on MISO alone) | **-8** | no R1 in 42 091 polls, `$FF` | MISO alone breaks init, **with a different signature** |
| `cog0`, `silent` | 0 | `$01` | controls |

⚠ **What `mimicMiso` does and does not say.** Driving MISO alone is enough to break init, but it yields
`E_NO_CARD` with no reply rather than `-3` with `$00` replies — so the exact crossing-41 signature needs
more of the field than MISO. Which other pins take part is **not established**, and it does not change
the root cause: the removed heartbeat drove all of them.

`SD_RT_mount_tests` then **mounted** (`mount(): 0`, CRC match 3, 25 MHz) and passed tests 1-15.

## 14 · A new failure, reachable now that mount works — the suite hangs after test #15

### 14.1 What was measured (crossing 42 C2, `SD_RT_mount_tests_260912-164940.log`, read directly)

- Test #14's `freeSpace()` took 10.4 s — normal for a 59 GB volume (the green 09-03 run took 10.1 s).
- Test #15 `unmount(): 0 -> pass` at 16:46:52.336.
- At 16:46:52.403 cog 1 printed `* Test #` and **the line stopped there**. Test #16's heading is printed
  by `startTest()` *before* its only driver call (`freeSpace()` on an unmounted driver), so the stall
  began inside a debug print, not inside the driver.
- One bare `0` arrived at 16:48:30.572 — **98.17 s later** — then nothing until the 180 s timeout.
- **Cog 0's observer went silent too**: its 5-second `SUITE STACK` line never printed again, and it makes
  no driver calls.

### 14.2 Why this is «#167»'s signature, and why that is not yet a conclusion

«#167» (parked 2026-09-01 by Stephen) recorded a chip-wide slowdown in which the P2 emits **one character
every 98.158-98.175 s**, across unrelated cogs, cured by a power cycle — with the practical rule *only the
first run after a cycle is trustworthy* and the re-entry condition *a suite failure that cannot be
explained by the one-good-run-per-cycle rule*. C2 was the **third** program after its cycle (identify,
C1, C2), so that rule can still explain it. ⛔ Nothing about this build is concluded from the match.

⚠ **One candidate mechanism was checked and does not survive, recorded so it is not retried.**
98.17 s is 8 × 2³² sysclks at 350 MHz, which invites "a bit-timing wait missed its deadline and waited for
the 32-bit counter to wrap". P2KB `p2kbPasm2Waitct1`: the CT event is set when the counter has *passed*
the target (MSB of CT − CT1 is 0), so a missed deadline fires at once rather than after a wrap. The
2³²-hub-slot fit was already rejected in «#167». Neither is raised.

`DIAG: stall1 sckIn=4_294_967_295` beside `sckZ=$FFFF_FFFF` is not corruption: the suite prints the `-1`
"not captured" sentinel with `udec_`. A test-print defect, fixed with the D-a/D-b/D-c batch.

### 14.3 Crossing 43 — does the hang survive being the first run after a cycle?

The same binary as C2 (md5 `023e6c88…`), as the **first program downloaded after a power cycle**, then
once more immediately. First run hangs → the cycle rule cannot explain it, «#167»'s re-entry condition
is met, and it is this build's problem to name. Only the second hangs → it matches «#167», and this build
is not implicated. `-t 300` lets a stall emit two or three characters, whose spacing is the measurement.
The D-a/D-b/D-c fixes are held container-side until it reports, so the comparison is exact.

### 14.4 Crossing 43 — the hang survives a fresh cycle (run notes SESSION 150 CROSSING 43, `8d83e9d`)

**E1, the first program downloaded after a power cycle, stalled** (after test #19); E2 stalled earlier (before
#15, card mounted). Every arriving character came **98.167 s** after the last. So the one-good-run rule
cannot explain it, «#167»'s re-entry condition is met, and this is a defect to name.

**What the whole record now says, 2026-09-01 (rounds 28-30) and 2026-09-12 (crossings 42-43) together:**

| | |
|---|---|
| **trigger** | every sighting follows a **long free-space FAT walk** — the probe's 10.7 s mount-with-free-space (R28-R30) and the suite's 10.4 s `freeSpace()` (C2, E1, E2) — then the next command or print |
| **where it shows** | inside a debug record, at its first formatted value (`* Test #`, `A`, `HB`) |
| **rate** | one character per **98.158-98.175 s**, fourteen intervals, three binaries, two independent cogs |
| **characters** | `0`, `_`, `0` in every run long enough to show three — the same stream in 2026-09-01 and 2026-09-12 |
| **reach** | every cog's **debug output** stops at the same moment |

⛔ **"Chip-wide" is not established.** Round 30's heartbeat cog touched no SD state, but it reported through
`debug()` — so what is measured is *every cog's debug output slows at once*. That cannot separate "the
debug output path is slowed" from "the whole chip is slowed". ⚠ The `0` `_` `0` characters may likewise be the
host's 2 Mbaud receiver decoding very long bit periods, not digits the P2 formatted.

**Mechanisms checked and not established — recorded so they are not re-derived:**
- **A `$CC` guard fill over the debugger's data** (10 × `$CCCC_CCCC` sysclks = 98.1707 s). No `$CC` fill in the
  suite's objects runs at the moment of the stall — the driver's fills at `start()`, the suite's at test #12.
- **A bit-timing wait that misses its target and waits for a counter wrap** (8 × 2³² = 2³⁵ sysclks). P2KB is
  not decisive: `ADDCT1` says the event triggers *on* CT = target, `WAITCT1` that it is set once CT *has passed*.
- **The worker's idle flush** firing at the stall. `IDLE_FLUSH_MS` is 200 ms, and it is disarmed after `unmount`.

⭐ **What decides it is one measurement no debug line can make: the debug TX pin's bit width during a
stall.** Normal is ~0.5 µs at 2 Mbaud; the debug-path readings predict seconds per bit; a chip-wide
slowdown predicts every cog's pin activity slowing alike.

---

## Revision history

- **2026-09-12, after crossing 39.** §5 said the stall was *"clock-side by mechanism"*; crossing 39
  read `sckIn=1` and it is receive-side — corrected in place. §6's candidate eliminated by crossing
  39 §B — marked in place. §10 and §11 added: the cog-shape record of 09-05/06 that the first draft
  did not read, the 09-03 launched-shape pass at identical driver source, the confounded mailbox-check
  correlation, the unrecorded CMD0 reply, and crossing 40.
- **2026-09-12, after crossing 40.** §11.1-§11.2 and §12 added: the mailbox check eliminated, the
  cog-shape split confirmed on today's driver, symptom S8, and the crossing-41 design.
- **2026-09-12, after crossing 41.** Root cause named in §13 and stated at the top of the document:
  the suite observer's heartbeat, compiled live by a pnut-ts constant-fold defect, drove P32..P63
  from cog 0. The crossing-41 brief's *"CALLER COG"* label for the `worker2 P · launchW1 F` row was
  wrong — that pair moves four variables — and is corrected in §13.1.
- **2026-09-12, after crossing 42.** §13.5 added: the fix and the hand-made mechanism both confirmed on
  silicon in both passes; MISO alone breaks init with a different signature. §14 added: with mount
  working, the suite hangs after test #15 with «#167»'s signature — not named — and crossing 43's design.
  §7 D-a corrected in place: returning `$FF` on an expired receive was recorded as safe; a survey of every
  call site showed it would report a stalled write as finished.
- **2026-09-12, after crossing 43.** §14.4 added: the hang survives a fresh power cycle, so «#167»'s
  re-entry condition is met. The 2026-09-01 and 2026-09-12 sightings are consolidated into one symptom
  set, "chip-wide" is marked as not established, and three candidate mechanisms are recorded as checked
  and not established.
