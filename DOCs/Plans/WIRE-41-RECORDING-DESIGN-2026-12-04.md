# Test 41 on the Industrial: the recording design (W41), 2026-12-04

**Purpose.** Put the wire of `SD_RT_error_injection_tests` test #41 on a log on card 11 (SanDisk Industrial 16 GB,
`$93E9_C0A1`), and read the recovery read's `-7` back to its cause. Stephen's ruling is in `RELEASE-STATUS.md`
(2026-12-04, ruling 1): capture it, take it to cause, no workaround. This is a design only. It changes no file but
itself. It follows the crc suite's `WIRE_34` build (`SD_RT_crc_validation_tests.spin2`, header lines 149-178;
`V1.8.0-BUS-AUDIT-SCENARIOS.md` §6.8) wherever that build already answers the question, and it says where it departs.

## 1. What is known

**The failure.** It happened once, in `tools/logs/SD_RT_error_injection_tests_261203-223508.log` (crossing 179, the
Industrial's first full regression):

- **The run.** 320 MHz, `default_hp=7`, SPI 22,857,143 Hz (line 22). It was the **user build**: no `SUITE STACK` line
  carries `worker=`, and the cause is `-D RT_USER_BUILD`, which removes `SD_INCLUDE_STACK_CHECK`. The session ran
  22:32:08.5 to 22:35:08.4, **about 181 s**.
- **Test #41** (lines 294-299). The control read passed. The armed read (`setTestForceStreamerStall()`) returned
  `E_TIMEOUT`. **The recovery `readSectorRaw()` returned `-7` (`E_IO_ERROR`).** Tests #42 onward passed, so the card
  recovered on its own.
- **No print between the stall and the recovery.** A passing sub-check prints nothing. Only the failure printed, 0.39
  s after the test's title by host timestamps, which is consistent with one ~400 ms stall. So nothing between the armed
  call's return and the recovery call writes to the debug channel.
- **Test #40** (the CMD18 stall) sent exactly one CMD12 on this card, as it did on the Lexar and the Gigastone (each
  log's `CMD12 stops sent` line).
- **Test 41 passes elsewhere**, on the default build:
  - the Lexar Red 64 GB: `…261203-205214` and `…261201-155114`;
  - the Gigastone High Endurance 8 GB: `…261201-104718`.

  `grep -L "worker="` over the error-injection logs since 2026-11 finds **one** user-build log, the failing one. So
  the card and the build cannot be separated with the logs we have.

**The driver path.** These are code readings of `src/micro_sd_fat32_fs.spin2`, not measurements.

- **The stall hook** (documented near line 8984) substitutes `TEST_STALL_XFRQ = 1` for the streamer's rate. SCK's smart
  pin still makes its 8,192 transitions (4,096 clocks), and the streamer starves. The bounded wait (`XFI_POLL_LIMIT`,
  16,000,000 polls, about 400 ms) then expires.
- **What the expiry does** (burst PASM about 22172-22210, then the Spin2 after it):
  1. `XSTOP`, `DIRL` SCK, `DRVL` SCK.
  2. Rebuild MISO and MOSI into their smart modes, with CS still low and no SCK edge.
  3. `pinh(cs)`, and return `E_TIMEOUT`.

  **No CRC byte is clocked and no clock follows.** Commit `aa86d838` (2026-11-28) removed the older "finish the block"
  branches.
- **The two `E_IO_ERROR` paths in `readSector()`:**
  - the CMD17 R1 carries a bit of `R1_FATAL_MASK` (`$04` illegal command, `$20` address, `$40` parameter; lines
    22018-22022);
  - after a good block, `checkCardStatus()` (CMD13) returns < 0, meaning R1 ≠ 0 or R2 ≠ 0 (lines 25797-25875).
- **How `cmd()` frames a command** (21457-21744):
  1. One byte with CS high, then CS low, then the preselect byte, which `judgePreselect` (21746) waits on if it has the
     busy shape `(v & (v+1)) == 0`.
  2. The 6-byte frame.
  3. The R1, which is **the first byte with bit 7 clear**. A non-`$FF` byte with bit 7 set before it is noted as
     `RF_OFF_GRID`.

  Card 11 has command-CRC checking on, so a damaged frame draws `$08`. That path is retried and ends `E_CRC_ERROR`,
  not `-7`.

**A precedent on another card and an older driver.** `SD_bus_transaction_audit_261118-114326.log`, seq 27, arm HOOKS,
row RV7-R, decoded with `rec_extract.py` and `cap_decode.py --bytes`:

- **Segment #0:** the stalled CMD17 carries 512 bytes after the token and no CRC ("payload truncated … 514 needed").
- **Segment #1** opens 399,825 µs later. It holds 14 SCK clocks with CS low, first MISO byte `$7D`, then the CS rise.

That driver clocked about two bytes after the expiry, and the current one clocks none. Whether `$7D` was that block's
CRC high byte is **not checked** (§13, Q3). The answer is a desk reading that costs no bench time.

## 2. The hypothesis and its alternatives

**H1 (the stated hypothesis, to be tested, not assumed).** All 4,096 data clocks reach the card. Its two CRC-16 bytes
are never clocked, and the card keeps them pending across the deselect. It then sends them on its next selection,
ahead of the recovery CMD17's reply, so the driver's R1 is misread. H1 can show in three places:

- **H1a:** during the CS-high byte (the card drives MISO while deselected);
- **H1b:** in the first 16 clocks with CS low (the preselect byte and frame byte 0);
- **H1c:** after the frame, where the driver polls for its R1.

H1a and H1b give `-7` only if the card *also* rejects the CMD17 (`$04`). Under **H1c the driver itself mistakes a CRC
byte for the R1**: its R1 is the first of the two CRC bytes (Ch, Cl) with bit 7 clear. The result is `-7` exactly when
that byte `& $64` ≠ 0, and a CRC byte before it with bit 7 set is logged as `RF_OFF_GRID`.

**The alternatives** (at least two were required; six are named so that every way to `-7` is covered):

| id | Alternative | Mechanism |
|---|---|---|
| A1 | Card still in the data state, quiet | No CRC on MISO; the card rejects CMD17 with an on-grid `$04` (illegal in its state) |
| A2 | Card still transferring | MISO carries data that is not the CRC (a `$00` run, a fresh `$FE` token, payload); the driver's "R1" is a data byte with a fatal bit |
| A3 | R1 off the byte grid | A real R1 whose start bit is k ≠ 0 bits off the host's grid; the byte the driver reads is a split of it carrying `$04`/`$20`/`$40` |
| A4 | The host's own wire | An SCK edge between the burst's last clock and the CS rise; a CS-high byte that is not 8 clocks; a MOSI frame that is not `$51` + argument + valid CRC-7 + stop; MOSI moving under an SCK edge with CS low |
| A5 | The status path | The recovery reads a whole good block, and CMD13 then reports R1 or R2 ≠ 0 (an error bit left by the abandoned transfer); `-7` comes from `checkCardStatus()` |
| A6 | Timing (a modifier on A1, A2 or A5) | The user build reaches the recovery's first clock sooner after the teardown's CS rise than the default build does (no `checkStack()` in the worker's loop), inside a recovery time this card needs and the Lexar and Gigastone do not |
| A0 | No reproduction | #41 passes under the recorder |

## 3. Instrument limits and the ring arithmetic

**The recorder** (`isp_bus_monitor.spin2`, THE RECORDER, lines 96-175; constants 485-523). It runs on cog 7, one
sample per 2 sysclks.

| Quantity | Value at 320 MHz |
|---|---|
| One sample | 6.25 ns (160 samples per µs) |
| Ring, `REC_RING_BYTES` | 245,760 samples = 1,536 µs |
| Quiet close, `REC_QUIET_CLKS` = `MON_CLKFREQ / 2000` | 80,000 samples = 500 µs |
| Activity a capture can hold before its newest quiet close | 245,760 − 80,000 = **165,760 samples (1,036 µs)** |
| `REC_MARGIN` | 128 samples |
| Blind spot at a segment's start | 16-29 sysclks (one to two SCK periods; header lines 162-169) |

A CS or SCK edge opens a segment, and a MISO edge does not. After a quiet close, the next segment starts 128 samples
past the last activity. `freeze()` closes the open segment at once (header lines 105-109, 145-149, 171-174).

**Kept history.** A capture keeps, before its newest quiet close:

> **kept = 165,760 − max(0, L + 128 − 80,000) samples**, where L is the length of the segment open at the freeze.

The quiet tail of the newest closed segment has already destroyed everything older than 165,760 samples back. The open
segment then reuses that tail, and eats into the history only when it outgrows it.

**Byte times.** The fixed parts and card 8's token wait were measured on the W1 capture,
`tools/logs/SD_RT_crc_validation_tests_261203-214330.log`. The table below is from `bus_audit.py` §5 on that log,
with `cap_decode.py --bytes` on segment 133. Halve the sysclks to get samples.

| Span | sysclks | samples | µs |
|---|---|---|---|
| CMD17 from CS fall to the token, without the token wait (sum of the §5 medians and the frame bytes' wire time) | ~21,700 | ~10,900 | ~68 |
| Token poll cadence | 2,156 | 1,078 | 6.74 |
| Token wait, card 8 (min..max, n=2) | 56,692..124,732 | 28,346..62,366 | 177..390 |
| 512-byte burst (4,096 clocks at hp 7) | 57,344 | 28,672 | 179.2 |
| Payload's end → CRC byte 1 | 2,680 | 1,340 | 8.4 |
| Last SCK → CS rise | 10,016 | 5,008 | 31.3 |
| CMD17 CS-low time T (median) | 184,252 | 92,126 | 575.8 |
| CMD13 T | 13,496 | 6,748 | 42.2 |
| Read plus its CMD13 (sector cycle) | ~201,600 | ~100,800 | 630.0 |

**Card 11's token wait has never been on the wire.** Its benchmark page (`DOCs/cards/sandisk-sa16g-16gb.md`,
2026-02-25, 350 MHz, 25 MHz SPI) gives Raw Read 1x512B per call as min 517, avg 621, max 1,144 µs. Card 8's whole cycle
is 630 µs with a 283 µs token wait, which leaves about 350 µs of fixed cost. On that basis card 11's token wait is
**estimated** at about 170 / 270 / 800 µs, or about 27k / 43k / 128k samples.

**W41 (FULL, frozen as the recovery returns).**

- **The stalled envelope** S, from CS fall to the burst's last clock, is about 10.9k + token wait + 28.7k samples:
  about 67k (min), 83k (avg) and 168k (max) samples.
- **The 400 ms gap** after the burst closes that segment on quiet. The teardown's CS rise opens the next segment, and
  the recovery joins it, because nothing between them prints (§1).
- **If the recovery fails at its R1** (the failing run's shape), L ≈ G + ~10k samples, where G is the gap from the CS
  rise to the recovery's first clock. Nothing is lost while G < ~430 µs. All 165,760 samples before the teardown are
  kept:
  - the whole stalled envelope at avg (83k) and at min;
  - at max, everything but the oldest ~2k (the CS fall);
  - at avg, most of the control read and its CMD13 as well.
- **If the recovery reads whole and runs its CMD13** (A5, or a pass), L ≈ G + 100.8k with card 8's token wait. Kept is
  about 145k, which holds S at avg. With card 11's max wait, L ≈ 183k and kept ≈ 62.6k, which still holds the burst
  (28.7k) and the teardown but not the stalled token.
- **The burst's run and the teardown are lost** only when L > ~217k samples (1.36 ms). **The recovery's own head is
  lost** only when L > 245,632 samples (1.535 ms).

**W41h (TIME, dt = 300 µs after a stamp just before the recovery call).**

- L ≈ 48k samples plus the freeze latency, below 80k, so nothing is lost. W41h always holds the same history as a short
  W41.
- It also holds the recovery's CS-high byte, frame, R1 and about 30 token polls, however long the recovery runs.
- It exists for the one case W41 cannot hold: a recovery longer than ~1.36 ms.

**Fit in hub.**

- The failing build's debugger `INIT` line (log line 20) gives cog 0's stack base as `$0002_5878` (153,720).
- The recorder's notes sit at `REC_NOTE = $37F80`, its ring at `$40000`, and the suite's extent check refuses anything
  above `REC_NOTE − 4096` (`$36F80`).
- That leaves about 70 KB for the recording code and cog 0's stack. The code's size is **not measured** (§12); the
  extent check refuses the build if it does not fit (`win=REFUSED`).

## 4. Windows and build flags

The new build is `-D WIRE_41` with **exactly one** window symbol. It is guarded by an `#error` chain copied from the crc
suite (that file, lines 348-413):

- refused with no window symbol, or with two;
- refused with `SD_PINS_EXTERNAL` (the recorder watches the Edge socket);
- refused with any `SD_TEST_CLK_*` symbol (graded at 320 MHz);
- defines `BUS_RECORDER` and `#pragma exportdef BUS_RECORDER`;
- defines `WIRE_WATCHED` for W41h only.

| Symbol | id | Window | Opened by (cog) | Frozen by (cog) | When |
|---|---|---|---|---|---|
| `W41_RECOVERY` + `RT_USER_BUILD` | W41 | FULL | `wireMark()` on the suite cog (1), as the armed (stalled) call starts | the suite cog (1), `wireFreezeCaller()` | as the recovery `readSectorRaw()` returns |
| `W41_RECOVERY` | W41d | FULL | as W41 | as W41 | as W41, on the default build (A6's comparison) |
| `W41_HEAD` + `RT_USER_BUILD` | W41h | TIME, `dt_us=300` | `wirePost()` on the suite cog (1), just before the recovery call | the watcher (cog 3); the suite cog (1) if the call returns first (`frozen_by=caller`) | 300 µs after the post |

**The recorder runs the whole suite**, as in the crc suite. `wireStart()` arms it (cog 7) at the top of
`runSuiteBody()`, and the window's stamp marks only where the reading starts. No mark is placed between the stalled
call and the recovery call for W41 or W41d (§10).

**⚠ Departure from W34.** `WIRE_34` is refused with `RT_USER_BUILD`, because a W34 capture is graded against the
default build. **W41 allows it, and its primary row requires it**, because the failure was seen on the user build only.
The build is named on the software line (§5), and the grader checks it against the transcript (§6).

**The observer.** `go()` uses `WIRE_OBSERVE_MS = 420_000`, more than twice the measured 181 s run plus the ~7.2 s dump.
The W1 log took 21:43:23.366 to 21:43:30.629 from REC META to END_SESSION. If the suite cog does not finish, cog 0 runs
`wireFinish(0)`: it freezes, dumps and stops the watcher. A hung run still reaches the log inside the host's
`-t 600`.

**The control read's CRC** is read with `getLastReceivedCRC()` after the control call. That is a hub read, outside the
stall-to-recovery gap.

## 5. Printed lines

The REC lines are the crc suite's, unchanged in form (that file, `wirePrintLabel` / `wireDump`), printed after the
closing test, so `rec_extract.py` reads them with no change:

```
REC CAPTURE seq=1 id=W41|W41d|W41h row=W41|W41d|W41h arm=WIRE41|WIRE41D clk=320000000 hp=7 hp_init=… speed=default rep=1 win=FULL|TIME|NOT_REACHED|REFUSED dt_us=0|300 …
REC READING seq=1 …          (as WIRE_34: call_us, segs_in_call, guard_joined, frozen_by, …)
REC HEALTH seq=1 …           (as WIRE_34)
REC META # … / REC RING # …  (utils.dbgMemDump, as WIRE_34)
```

**The software line.** It is printed by the suite cog after the freeze and before the recovery's `evaluateSubValue()`.
**It is built from hub reads only**, so the wire is already frozen when it is assembled:

```
[wire41] seq=<n> build=<user|default> control=<status> ctl_crc=$<4 hex> stall=<status> recovery=<status>
         r1=$<hh> r1_op=<n> r1_polls=<n> presel=$<hh> fault=<cause>/<op>/$<value> faults=<delta> presel_waits=<n>
         token=$<hh> crc=$<4 hex> cmd13=$<4 hex> no_answer=<0|1>
```

| Field | Source |
|---|---|
| `build` | `#ifdef RT_USER_BUILD` |
| `control`, `stall`, `recovery` | the three calls' statuses: `stall` is one assignment to a DAT long as that call returns, the only addition inside the gap on W41 |
| `ctl_crc` | `getLastReceivedCRC()` after the control call |
| `r1`, `r1_op` | `getCmdLastR1()` (line 7196) |
| `r1_polls` | `getCmdR1Diag()` (7152) |
| `presel` | `getCmdPreselectByte()` (7165) |
| `fault`, `faults`, `presel_waits` | `getLastReplyFault()` (7081), `faults` as the delta from a reading taken before the stalled call, so it covers both calls |
| `token` | `debugGetReadSectorDiag()` (10583) |
| `crc` | `getLastReceivedCRC()` after the recovery |
| `cmd13` | `getLastCMD13()` (7336) |
| `no_answer` | `getTestNoAnswer()` (8790) |

The line is one physical line. It is wrapped above for reading only.

## 6. Grading (capture_inventory.py)

**New entries:**

- `WIRE_ARMS`: `("W41", "WIRE41", 320, "6.10")`, `("W41d", "WIRE41D", 320, "6.10")`, `("W41h", "WIRE41", 320, "6.10")`.
- `ARM_GROUPS`: `"WIRE41": ("W41", "W41h")` and `"WIRE41D": ("W41d",)`. This maps an *arm* (the label's `arm=`) to its
  groups.
- **One group per window**, as W34's windows are named: a `WireRule`'s `group` is its own id (`W0`, `W1`, `W2`, `W2b`
  there), and `ALL_GROUPS` is built from those (`capture_inventory.py:1364`). So C3's rules carry the groups `W41`, `W41d`
  and `W41h`, and `--expect-arms` names those. `WIRE41` and `WIRE41D` are arm names and `--expect-arms` rejects them
  (exit 2). Grading W41 therefore does not expect the W41h row, which only an incomplete W41 owes.
- `RE_W41_SOFTWARE`, matched to its capture by `seq`.
- `WireCtx.software_line` today looks for `"[wire34]"` (`capture_inventory.py:920-946`). It takes the tag from the arm
  instead.

| Row | group | arm | by | guard | hp | order rule (integrity) | answer rule |
|---|---|---|---|---|---|---|---|
| W41 | W41 | WIRE41 | caller | False | 7 | in time order: a run of at least 4,000 SCK clocks at the SCK period with CS low (the burst); no SCK edge after the run before CS rises; the CS rise; a CS fall and a frame whose first MOSI byte is `$51`. When the stalled read's frame is held, its argument equals the recovery's | the `[wire41]` line with this capture's `seq` is present; `build=user` and no `SUITE STACK` line carries `worker=`; `r1` equals the byte the wire shows at the driver's R1 position (the first byte with bit 7 clear after the recovery frame, on the host's grid from the CS fall) |
| W41d | W41d | WIRE41D | caller | False | 7 | as W41 | as W41, with `build=default` and `worker=` present |
| W41h | W41h | WIRE41 | either | False | 7 | the burst's run end, the CS rise, and the recovery's CS fall and `$51` frame | the line is present by `seq`, with `build=user`; `r1` is checked only when the wire holds the R1 position |

**Grades:**

- **VALID:** health clean, and the order and answer rules hold, with the burst run held from its first clock.
- **VALID, partial:** as VALID, but the burst run's start (and so its clock count) or the stalled frame is not held.
  The recovery's reading stands; the clock count and the argument match are NOT CHECKED. Nothing is owed: no window
  holds more history.
- **INCOMPLETE:** the recovery's CS fall or frame is not held. **W41h is then owed**, MISSING until it arrives, as W2
  owes W2b (`settle_wire_rows`, `capture_inventory.py:2078-2135`: a VALID W2 reason carrying `W2_PARTIAL` adds W2b to the
  groups present, and to the forced groups when `W2` or `all` is named). W41 → W41h needs the same two additions, and
  `--expect-arms W41` then expects W41h as part of it.
- **WINDOW NOT REACHED** (`cardHealthyBefore()` skipped the test, so no mark) and **WINDOW REFUSED**, as in §6.8.

**The rules judge the capture, not the hypothesis.** They hold whatever the burst count, the R1 and the recovery status
turn out to be. Those are readings (§7).

**The one-log grade.** Crossing 179 §1e found that `--expect-arms` added the whole base table, so a one-arm log graded
about 170 MISSING and exited 1. That is fixed: `--expect-arms G` expects exactly the group named (the base table only
for `base` or `all`), so a one-arm log's exit code is that group's verdict. A named group that no row of the run's
other options belongs to is reported on stderr and exits 2.

## 7. Readings, and the criteria written before the run

**Readings, from each VALID W41 or W41d,** using `rec_extract.py` → `cap_decode.py --bytes` and `bus_audit.py` §11
(the bit grid):

1. **Burst.** The burst's clocks after the token (expected 4,096), and any clock after the last one before the CS
   rise.
2. **The pattern to look for.** The CRC-16 of the burst's 512 MISO bytes: the Ch, Cl that H1 predicts. This is computed
   from the wire and checked against `ctl_crc`.
3. **Stalled payload** against the control payload, where the control read is held.
4. **MISO at the teardown.** MISO at the first sample of the teardown segment (is the card still driving Ch's MSB?) and
   until the recovery.
5. **G.** The gap from the teardown's CS rise to the recovery's first SCK rise, in µs.
6. **MISO during the CS-high byte.**
7. **The recovery on the host's grid.** MISO from the recovery's CS fall: the preselect, frame bytes 0-5, every poll
   byte, and the token and block if any.
8. **The same bits off-grid.** Every position of the 16-bit Ch-Cl pattern, and the first start bit after the frame
   (§11's reply offset).
9. **MOSI.** The frame bytes and the CRC-7.

| id | Confirmed when | Refuted when |
|---|---|---|
| H1 | the Ch-Cl pattern (reading 2) appears on MISO in the recovery before the reply: in the CS-high byte (H1a), in the first 16 clocks with CS low (H1b), or after the frame (H1c); and under H1c the line's `r1` is the first of Ch, Cl with bit 7 clear, with `r1 & $64` ≠ 0 | the pattern appears at no bit position of the recovery's MISO before the R1, with reading 1 = 4,096 and no clock after it |
| A1 | MISO `$FF` from the CS fall to an on-grid R1 `$04` (or `$05`); no CRC pattern | anything on MISO before the R1 |
| A2 | MISO before the driver's R1 holds `$00` runs, a `$FE` token or payload-like bytes that are not the Ch-Cl pattern | MISO `$FF` up to the R1 |
| A3 | §11 reports the reply's start bit off the grid (offset k ≠ 0), and the byte the driver read is the split | the reply on the grid |
| A4 | any of: a clock after the burst before the CS rise; a CS-high run that is not 8 clocks (its first 1-2 clocks may fall in the blind spot, so it is judged by its end); a MOSI frame other than `$51` + the scratch argument + a valid CRC-7 + stop | all four clean |
| A5 | the recovery's token `$FE`, a block whose CRC-16 holds, then a CMD13 whose R1 or R2 ≠ 0 on the wire and `cmd13` ≠ 0 on the line | the recovery never reaches a token |
| A6 | W41's G is shorter than W41d's on card 11 by more than the jitter, and the default build passes where the user build fails | the default build fails the same way, or the G values match |
| A0 | the recovery returns 0 | — |

What a confirmed hypothesis means for the driver is a separate decision for Stephen. This design does not take it.

## 8. Scenario table rows

A new section, `V1.8.0-BUS-AUDIT-SCENARIOS.md` **§6.10 The error-injection suite's recording build (W41, W41d,
W41h)**. Its preamble mirrors §6.8, using this design's §4-§6. The §3 window rows `TIME`, `NOT_REACHED` and `REFUSED`
name "(6.8, 6.10)".

| id | Row | Calls (hook) | Known answer | Expected wire order | Active bus, predicted | Windows | Reading |
|---|---|---|---|---|---|---|---|
| W41 | W41 (test 41) | `-D W41_RECOVERY -D RT_USER_BUILD`: the stamp as the stalled call starts; the suite cog freezes as the recovery `readSectorRaw()` returns | the burst run, no clock after it, the CS rise, a recovery CMD17 frame with the stalled read's argument (design §6, else *incomplete*); the `[wire41]` line by `seq`, `build=user`, its `r1` the wire's byte at the R1 position | the stalled CMD17, its token and a 4,096-clock burst; ~400 ms quiet; the teardown CS rise; the recovery's CS-high byte, CS fall, preselect, `$51` frame, R1 polls (a pass or A5: token, block, CRC, CMD13) | ~83k samples before the teardown at card 11's estimated average token wait, and ~10k (R1 failure) to ~101k (whole read) after it | FULL | design §7: the Ch-Cl pattern ahead of the reply: **H1a/b/c**. MISO `$FF` and an on-grid `$04`: **A1**. Data bytes: **A2**. Reply off the grid: **A3**. Host wire wrong: **A4**. Whole read and CMD13 ≠ 0: **A5** |
| W41d | W41d (test 41) | `-D W41_RECOVERY` (default build): as W41 | as W41, `build=default` | as W41 | as W41 | FULL | as W41; G against W41's: **A6** |
| W41h | W41h (test 41) | `-D W41_HEAD -D RT_USER_BUILD`, W41's follow-on download when W41 is *incomplete*: frozen 300 µs after a stamp just before the recovery call (`dt_us=300`) | the burst run's end, the CS rise, the recovery's CS fall and frame (design §6) | the burst's end; the teardown; the recovery's first 300 µs | ~48k samples after the stamp | TIME | as W41, for the recovery's head |

## 9. check_compiles targets

Three entries are added to `tools/check_compiles.sh`, shaped like the `#w34zero` entries (lines 63-66, 153-168;
comments 88-92). Each builds to `SCRATCH_BIN`:

| Entry | DEFS |
|---|---|
| `SD_RT_error_injection_tests.spin2#w41rec` | `-D NEIGHBOUR_56 -D WIRE_41 -D W41_RECOVERY -D RT_USER_BUILD` |
| `SD_RT_error_injection_tests.spin2#w41recdef` | `-D NEIGHBOUR_56 -D WIRE_41 -D W41_RECOVERY` |
| `SD_RT_error_injection_tests.spin2#w41head` | `-D NEIGHBOUR_56 -D WIRE_41 -D W41_HEAD -D RT_USER_BUILD` |

These builds also catch the 16 KB DEBUG data cap (the new debug strings are inside `#ifdef WIRE_41`) and the hub
fit at compile time. Whether `check_compiles.sh` carries must-refuse entries for the `#error` chain was **not
checked**.

## 10. The sheet step

The next run sheet's card 11 block. Card 11 is seated and powered now (`RELEASE-STATUS.md`). Re-identify it by PSN
before any step that writes.

1. **ID.** The sheet's usual identify step on card 11.
2. **41a, W41 on the user build.** Sealed from:

   `./run_test.sh ../src/regression-tests/SD_RT_error_injection_tests.spin2 -D NEIGHBOUR_56 -D WIRE_41 -D W41_RECOVERY -D RT_USER_BUILD -t 600`

   It runs as:

   `./run_test.sh --download-only logs/seal/<seal>/<NNNN>/SD_RT_error_injection_tests.bin --expect-md5 <md5> --manifest-md5 <manifest md5> -t 600`

   - Use `-D RT_USER_BUILD` here, not run_regression's `--user-build`, so the seal records it (`lib_seal.sh`
     `seal_symbols` reads `-D` words). `run_regression.sh --user-build` is exactly that define (its line 861).
   - **`-t 600`** is 3.2 times the measured 181 s plus the dump. The call timeout is 1200 s, as for the sheet's
     WA-class steps.
3. **Grade 41a:** `python3 capture_inventory.py logs/<41a log> --expect-arms W41` (a group name that does not exist until step C3 adds it; until then the grader exits 2, "no such wire-item group"; `WIRE41` is the arm name and is never a group). Read the W41 row (§6, the
   one-log grade), then decode it with `rec_extract.py` and `cap_decode.py --bytes`, and read `bus_audit.py` §11.
4. **41d, W41d on the default build**, the same command without `-D RT_USER_BUILD`. Graded with `--expect-arms
   W41d` (also a group C3 adds). It runs whatever 41a shows: it is A6's comparison, and the default build is what passed on two other
   cards.
5. **If 41a is INCOMPLETE:** 41h, the same command with `-D W41_HEAD` in place of `-D W41_RECOVERY`.
6. **If 41a does not reproduce (A0):** 41u, the unrecorded user build (`SD_RT_error_injection_tests.spin2
   -D RT_USER_BUILD -t 600`). It separates the instrument's effect from an intermittent fault. Then 41a again.
   **A third recorded non-reproduction goes to Stephen.**

**Attendance.** Steps 1-6 need no swap, so they run unattended once the sheet starts. A Lexar control (Q2) needs a swap,
which is a cold start by Stephen.

**Run order and state.** The whole suite runs as it is, tests 1 to 47, with the recorder armed from the start, so
card 11 reaches #41 in the state the failing run gave it. The window is placed on #41 only. The IND run had the
error-injection suite follow twelve other suites. A standalone run does not reproduce that history: if 41a and 41u
both pass, the run order is the next variable, and Stephen decides it.

## 11. Declared counts

**Unchanged:** `EXPECT_TESTS = 47`, `EXPECT_FIXED_CHECKS = 175`, `EXPECT_ASSERTS = 2`, `EXPECT_BARE = 0`. The
recording block adds no test, no sub-check and no `setCheckCountPerTest()`. No count line sits inside a `WIRE_41`
block, so `check_declared_counts.py` should have nothing new to enumerate (**not checked** against its macro handling).

As in W34, two things are scored failures and not silent:

- a W41h watcher stack that `reportWorkerStacks()` finds damaged;
- cog 3 not free for the watcher.

The watcher's stack is registered (`prepWorkerStacks()`, `workerStack()`, `reportWorkerStacks()`), which is crossing
179 §1a's lesson.

## 12. Timing perturbation and its bounds

| Source | Size | Bound |
|---|---|---|
| The recorder (cog 7) | its streamer writes through its own FIFO in its own hub slots; it never drives a pin | passive by construction; the W34 captures ran the same suite logic beside it |
| Image layout | the recording code moves the suite's and the driver's hub addresses; the driver's bytes are unchanged | `bus_audit.py` treats between-build medians as layout sensitivity. G is measured on the wire in every capture, and 41u (unrecorded) says whether the failure needs the recorder absent |
| Code inside the stall-to-recovery gap | W41/W41d: one status assignment (`stall`); W41h: also the post (a `getct` and a hub write) | well under 1 µs and a few µs; W41h's G against W41's measures the post's cost directly |
| The recorder armed for the whole run | no lock beyond the one `freeLockCount()` (#33) already counts by delta; cog 7 is not used by the suite | the 47 tests and 175 checks must still pass on a healthy card, which a W41d pass on card 11 or a Lexar run shows |
| The observer timeout | 420 s instead of `SUITE_TIMEOUT_MS` | affects only a hung run |
| Recording code size | not measured | the extent check refuses a build that does not fit (`win=REFUSED`); check_compiles catches the DEBUG cap |

**The bound that matters is G.** If W41 reproduces, G is on the wire. If it does not reproduce and 41u does, the
perturbation is the finding: A6 rises, and W41d's G is compared.

## 13. Build plan

Each step is its own commit. The arbiter runs the gates after each step. Every logic step gets a **deep and an
adversarial audit** before any bench run, recorded in `tools/suite_audit_ledger.tsv` as `SCOPED: the WIRE_41 recording
build`, as the WIRE_34 rows are (ledger lines 1313-1314).

| Step | What | Files | Audit |
|---|---|---|---|
| C1 | The recording block (details below) | `src/regression-tests/SD_RT_error_injection_tests.spin2` | deep + adversarial (logic) |
| C2 | The three check_compiles entries and their comment | `tools/check_compiles.sh` | deep (gate configuration) |
| C3 | Inventory rules (`WIRE_ARMS`, `ARM_GROUPS`, `RE_W41_SOFTWARE`, `software_line` by arm tag, the W41/W41d/W41h `WireRule`s and their order and answer functions, the build check, `expected_rows`, W41 → W41h owed). Self-test cases: valid, partial, incomplete → owed W41h, NOT_REACHED, REFUSED, line of a different `seq`, `build` mismatch, `r1` mismatch, a W34 log graded unchanged | `tools/capture_inventory.py`, `tools/test_capture_inventory.py` | deep + adversarial (logic) |
| C4 | bus_audit: the stalled block is **EXPECTED**, not FAIL, on a W41/W41d/W41h capture whose scenario row declares the stall. Fail-closed: exactly 4,096 clocks after the token, no clock after, CS rise next; else FAIL. Self-test cases: expected, 4,095 clocks, one clock after, and an H1c-shaped synthetic recovery (CRC bytes ahead of the R1) to show §11 reports the late reply | `tools/bus_audit.py`, `tools/test_bus_audit.py` | deep + adversarial (logic) |
| C5 | Scenario §6.10 rows and the §3 cross-references; the cog map rows for cogs 3 and 7 name `WIRE_41` | `DOCs/Plans/V1.8.0-BUS-AUDIT-SCENARIOS.md`, `src/regression-tests/README.md` (rows 745, 747) | doc audit |
| C6 | Ledger rows for C1's two audits | `tools/suite_audit_ledger.tsv` and the audit report | doc audit |
| C7 | The sheet steps (§10), the seal, the sheet's preflight pins | the next run sheet | doc audit; `check_suite_audits.sh --sheet` by the arbiter |

**C1 in detail:**

- the header paragraph "THE RECORDING BUILD (-D WIRE_41 …)";
- the `#error` chain;
- the CON/DAT recording block: `WIRE_SEQ`, `WIRE_OBSERVE_MS = 420_000`, the ids, `WIRE_DT_US = 300`, the mailbox and
  the stage longs;
- `go()`'s observer and cog 0's `wireFinish(0)`;
- `runSuiteBody()`'s `wireStart()` and `wireFinish(1)`;
- in `testReadBurst()`, in this order:
  1. the control CRC and the fault count read before the stalled call;
  2. `wireMark()` as the stalled call starts;
  3. the `stall` status saved as it returns;
  4. `wirePost()` before the recovery (W41h only);
  5. `wireFreezeCaller()` as the recovery returns;
  6. the `[wire41]` line.
- The routines are copied from the crc suite (`wireStart` … `wireHeading`, lines 3106-3510), with the tag and ids
  changed (Q1). They carry no task ids in their comments.

C4 can drop out if the arbiter prefers the reader to read the stalled block's two tier-1 rows by hand. The sheet's
reading then says that those rows are the deliberate fault.

## 14. Questions

- **Q1. Copy the wire routines, or move them into a shared object?**
  - **Copy:**
    - *Pro:* W34's routines are audited, and the crc suite stays untouched.
    - *Con:* two copies that can drift apart (D7, one fact one owner).
  - **Extract** (e.g. `isp_wire_recording.spin2` under `#ifdef`):
    - *Pro:* one owner.
    - *Con:* reopens the audited crc suite, doubles C1's audit scope, and risks the DEBUG cap and the
      per-object `DEBUG_MASK`.
  - **Recommended:** copy now, and file the extraction as backlog.
- **Q2. Does a Lexar W41d control capture go on the sheet?** It needs a swap (a cold start by Stephen).
  - *Pro:* it gives the passing card's G and recovery bytes on the same build, the comparison that confirms H1 or A6.
  - *Con:* it costs a swap and a run.
  - **Recommended:** yes, at the Lexar's next seating, not as a swap of its own.
- **Q3. The RV7-R desk reading (§1).** Compute the CRC-16 of segment #0's 512 MISO bytes in
  `SD_bus_transaction_audit_261118-114326.log` seq 27, and compare it with segment #1's first MISO bits (`$7D …`). If
  they match, another card already kept its CRC pending across a stall, and H1's mechanism is shown before the bench.
  That needs a CRC computation, which this agent cannot run under its limits (no `python -c`, no new script).

## 15. Not checked

- The recording code's size, the DEBUG data cap headroom, and the hub fit of the three builds.
- Whether `check_compiles.sh` carries must-refuse entries, and whether `check_declared_counts.py` needs to know the
  `WIRE_41` symbols.
- Whether the error-injection suite's `DEBUG_COGS` must include cog 3 for the watcher.
- Whether `bus_audit.py` §11 already reports an R1 that follows two CRC bytes (C4's synthetic case answers it).
- Card 11's token wait on the wire. The ring figures above use an estimate from its benchmark page.
- The 13 ms by which the host timestamps place the failure line earlier than a full 400 ms stall would.
