# After a fault, the next command fails: three suites, one candidate family

**Tasks:** «#208» phase 2 (plan §10), «#209» (plan §11), and the multiblock finding from crossing 53. **Date:**
2026-10-03, container-side. **Status:** S5/S6 named (§3a, fixed and verified). S7 and error_injection #41/#42 have a
measured root cause (§8): the read burst clocks MOSI's transmit shifter and never resets it (H5, confirmed); the
write path has the same hole on MISO (H5w, by reading). The fix is specified in §8. The run-4 hang (S9) and
multicog's `-3` (S2) are not named. multicog's `-3` (S2) is not named.

## 1 · Symptom set — every observation, with its log

| # | run | build | what happened | log |
|---|---|---|---|---|
| S1 | c52 1a | control (`72eab45` bytes) | multicog test 8: all three workers' `openFileRead("MCOG1.TXT")` return **`-40` (`E_FILE_NOT_FOUND`) within 1-11 ms**; test 11: 10/10 iterations fail per worker; tests 12-16 pass | `SD_RT_multicog_tests_261002-174710.log:86-88, :109-111` |
| S2 | c52 1b | instrument | multicog test 8: **`-3` (`E_BAD_RESPONSE`)**, then **`-7` (`E_IO_ERROR`)** ×2; test 10: opens served at about 1 per second, each in `read-dir` on **sector 38_072, the root directory's first sector** (FAT2 23_148 + 14_924) | `…_261002-174807.log:87-89, :108-116` |
| S3 | after c52 1b | — | the next program **cannot initialise the card**; a power cycle clears it | `SD_format_card_261002-174826.log:36` |
| S4 | c52 1c/1d, c53 3a/3e/3f | control and instrument | multicog/stress after a fresh cycle: tests 8-11 clean (`read 28 bytes OK`, `10 iterations, 0 errors`) | c52, c53 logs |
| S5 | c53 3c | control | multiblock: #8 (injected mid-stream rejection) passes with `written=-4 lastRawSectorCount=2`; **#9 prints no result; #10's setup write fails; #11's first write returns `-5` (`E_WRITE_REJECTED`) before its injection can fire**. Line-for-line identical to c50 run 7 on the instrument build | `SD_RT_multiblock_tests_261002-193237.log:106-135` |
| S6 | history | — | multiblock #9-#11 (added 2026-08-31, `7dab832`, `d8accd9`) **have failed in every log that carries them**: 08-31 ×2 (9/11), 09-22 (8/11), 10-02 (8/11) | `tools/logs/SD_RT_multiblock_tests_*.log` |
| S7 | 09-12, c49, c50 | several | recovery #8: after a short-clocked single-block read, the armed read returns `-7`, **and the clean read after it returns `-7` too** (plan §11; the short clock misaligns a burst, it does not expire one) | recovery logs 09-12, 09-22 |
| S8 | c53 3e | control | multicog `MC_ARM_STACK_OVERRUN`: a deliberate worker-stack overrun at test 14 → **the observer goes silent after t=0 (the S50 signature)**; no guard line is printed | `SD_RT_multicog_tests_261002-193410.log` |

**What the failing runs carry about the bus: almost nothing.** multicog exports only `SD_INCLUDE_STACK_CHECK` and
`SD_INCLUDE_MAILBOX_CHECK` (`SD_RT_multicog_tests.spin2:106, :113`). So there is no receive-timeout counter, no stall
ordinals, no CRC counter and no R1 at the failure.

## 2 · The shape these share

In S2/S3, S5 and S7, **one operation goes wrong, and every command after it fails until something resets the card**
(a power cycle in S3; the next reformat in S5/S7, which re-runs init). The operation is different each time: a
directory write and close (S2, inferred), an injected mid-stream write rejection (S5), a misaligned read burst (S7).
**What the card is left doing afterwards is the common candidate.** If it is still inside a data transfer (receiving
a block, or still clocking one out), every following command frame lands in the middle of data.

S1 does not fit cleanly: a clean `-40` is a successful read that did not find the entry. A directory write that did
not land (the same event, seen from the read side) would explain it.

## 3 · Hypotheses — labelled, none confirmed

- **H1 — an error-path or teardown exit leaves the card mid-transfer, and nothing re-synchronises it.** *Read
  side (OPEN): plan §11 already records that `readSector`'s expiry branch quits with `pinh(cs)` and no stop. Write
  side (OPEN): the CMD25 rejection path in S5, reached in test 8, must end with the `$FD` stop token and a busy
  wait. Test 11 exists to check exactly that, and has never passed (S6).*
- **H2 — three cogs entering `send_command` together corrupt the handshake or a shared buffer** (OPEN, weakened). It
  fits test 8 being the first concurrent call. It does not explain S5 or S7, which are single-cog, or S3's survival
  across a program reload.
- **H3 — S8 is a test-side defect, not a driver one** (OPEN). The overrun arm's depth estimate is a *lower bound* by
  its own comment (`SD_RT_multicog_tests.spin2`, `MC_ARM_STACK_OVERRUN` block), so the overrun can run past the
  worker stride into the suite's own DAT. The silent observer it produces is the clearest evidence yet that **S50 is
  what memory corruption looks like here**.

## 3a · S5/S6 NAMED BY READING (2026-10-03, «#211»): the `$FD` is sent before the rejected block's busy period ends

*Traced by reading; the bench confirms or refutes it.*

- **The test-side candidate is ruled out.** Test 8 arms `setTestForceDataResponseAfter(DATA_CRC_ERROR, 3)`. The hook is
  one-shot (`src/micro_sd_fat32_fs.spin2` `:13292`, `test_force_dresp := -1`), and `clearTestErrors()` disarms it too
  (`:5492-5493`). Nothing is left armed into test 9.
- **The driver's path 2** (a data response other than ACCEPTED, `writeSectors` `:12990-12997`) quits the block loop at
  once, then sends `TOKEN_STOP_TRAN` (`:13058`) **without first waiting for the card to release DataOut**. The
  success path (`:13000`) and path 3 both wait. The code's own comment at path 3 says *"$FD to busy card is
  undefined"*.
- **Spec §7.2.4** (`DOCs/Specs/Part1PhysicalLayer.txt`): the stop is sent *"by sending 'Stop Tran' token instead of
  'Start Block' token at the beginning of the next block"*. The next block begins after the previous block's busy
  stream, during which *"a continuous stream of busy tokens will be sent to the host (effectively holding the DataOut
  line low)"*.
- **Test 8's injected rejection makes the busy period certain.** The card received block 3 without error, so it is
  programming it. The driver sees a forged CRC rejection and sends `$FD` into that busy period. The stop is lost, so
  the card stays in the multi-block receive state, and every later command frame lands in data. #9 gets no result,
  #10's setup write fails, and #11's first write is refused (`-5`).
- **It is deterministic**, which matches S6: tests 9-11 have failed in every log since they were added.
- **What a real rejection does:** the spec does not say whether a card that rejected a block holds busy. Waiting is
  correct either way. `waitBusyComplete()` returns on the first poll that reads `$FF`, so it costs one byte when the
  card is idle.

**Fix (stage 2, placed before the next bench visit, which runs multiblock):** path 2 waits for busy before `$FD`. If
that wait times out, path 2 falls to path 3's recovery (no stop to a busy card). Verify on the bench: multiblock 11/11,
#8's values unchanged (`written=-4 lastRawSectorCount=2`), and #11 reports `stop=1` (`WS_STOP_FD`).

## 4 · The discriminating measurements — container-buildable, cheapest first

1. **multiblock, single cog, no concurrency (S5/S6).** Read the CMD25 rejection path that test 8 drives, and decide by
   reading whether it leaves the card in receive state. The test already prints the stop mechanism (`stop=`). Then
   one bench run with `SD_INCLUDE_HEALTH` counters printed in #9-#11's failure branches.
2. **multicog: read the fixture back on the suite cog alone** between test 4 and test 5 (open, read 28 bytes, compare,
   close, every status with its value).
   - **Fails:** H1, with no concurrency involved.
   - **Passes, and test 8 still fails:** H2.
   Build multicog with **`SD_INCLUDE_HEALTH`** and print its counters in every worker's open-failure branch.
   `doctrine-overlay` D6: a failure-path diagnostic is permanent and never gated.
3. **recovery #8 (S7):** «#209»'s held patch (`.claude/held/209-phase2-on-6cc9a61.patch`) — the NCO-starving hook and
   the CRC-completing teardown. It lands now that the control arm's job is done.
4. **The overrun arm (S8):** bound the overrun to the guard long itself, instead of recursing to an estimated depth.

## 5 · Crossing 54 (hand-back `be0e178`) — what it settled, and the misframing hypothesis it raised

**Settled:**
- **«#211» verified:** multiblock 10/10 twice. #8 is unchanged at `written=-4 lastRawSectorCount=2`. The `$FD` test
  passes with `stop=1`. §3a's named cause holds.
- **«#212» verified:** `guard=BROKEN`, one scored failure, END_SESSION reached, and `worker_buffers` intact
  (`checkGuard` prints only on a violation).
- **«#209»'s real stall verified for the single-block read:** recovery #8 passes and the mid-block count reads 0.
- **H1 is out for multicog test 8:** the single-cog read-back passed 3 of 3 (`28 of 28 content=match close=0`).

**Not settled — and the shape it shows:**

| run | reading | byte |
|---|---|---|
| recovery #9, armed (short clock, 8 transitions) | `CMD17 R1 = $0F` | a clean `$00` four bits out of step, beside `$FF` filler |
| recovery #9, the clean read after | `CMD17 R1 = $4F`, status `-7` | still out of step |
| error_injection #40, CMD12 after the misaligned CMD18 | `R1 = 240 = $F0` | `$00` four bits out of step the other way |
| error_injection #41/#42 | their **controls** fail `-7` / `-5` | everything after #40 fails |
| after error_injection | the next program **cannot initialise the card** (0.29 s) | — |
| multicog 7b stress, no hook armed | `openFileRead -3` (`E_BAD_RESPONSE`) at iterations 6-7 on all three workers, every counter 0; then `error() = -3`, `unmount() = -3` | not captured — the R1 is not in that build |

- **H4 (OPEN, new) — a half-byte framing slip that persists.** Once a transfer ends 4 SCK transitions short, every later
  R1 the host reads arrives four bits out of step, until the card is re-initialised. Whether the slip lives in the card
  (still owing bits) or in the host's sync-RX/TX smart pins (a bit counter left mid-byte) is undetermined.
  The card refusing to initialise in a *new program*, which reconfigures every pin from reset, points at the card.
- **The discriminator already exists:** recovery's `-D RC_ARM_SHORT_CLOCK_16` withholds a whole byte instead of half.
  - **Recovery succeeds:** the half-byte phase is the mechanism.
  - **It still fails:** the card's transaction state is.
- **7b's spontaneous `-3`** is the case that matters, because no hook was armed. multicog now builds the DEBUG tier and
  prints the last R1 on every failure path. A `$0F`/`$F0` there would put «#208»'s stress failure in the same family.

## 6 · Crossing 55 (hand-back `5050b59`) — the phase is the mechanism; the CMD18 stall is measured

**Settled:**
- **The CMD18 stall group passes**, run first and uncontaminated. «#198»'s CS-before-stop fix and the v1.8.0
  changelog's *"no longer leaves the card mid-stream"* are now **measured**, not just claimed.
- **A whole-byte short clock recovers.** Recovery with `RC_ARM_SHORT_CLOCK_16`: the armed read fails `-4`
  (`E_CRC_ERROR`) with a clean R1 `$00`, and the recovery read succeeds (status 0, R1 `$00`).
- **The misaligned write's armed and `$FD`-stop sub-checks pass now** (they failed in crossing 54). That fits «#211»'s
  busy wait. Its control still fails, but only because the misaligned read before it broke the bus.
- **multicog 16/16 ×3**; no spontaneous `-3`, so no R1 captured yet.

**The arithmetic that makes it a phase (traced by reading, `readSector`).** The short-clock hook shortens every burst of
the armed read; the count is computed once, ahead of the retry loop. `MAX_READ_CRC_RETRIES = 3`.
- **8 transitions:** the first burst slips 4 bits. The retry's CMD17 R1 is then misframed, and the read quits `-7` after
  that one burst. The slip is **4 bits**, and every later R1 is misframed.
- **16 transitions:** each of three attempts slips 8 bits, all three fail their CRC, and the R1s stay clean. The slip is
  **24 bits, whole bytes**, and recovery succeeds.

So H4 is refined to **H4′: persistence follows the slip modulo 8 bits, not its size** (INFERRED; crossing 56 tests it).

**And re-initialisation probably undoes a single-block slip.** In crossing 54, test 10 passed after test 9's 8-transition
misalignment, and the next program's reformat worked. It was the **multi-block** misaligned groups after which the card
would not initialise. That is a second mechanism, still OPEN.

**Crossing 56's discriminators** (recovery arms, no driver change):
- **`_24`** (12 bits, 4 left over): predicted to persist.
- **`_32`** (16 bits, whole bytes): predicted to recover.
- **`RC_ARM_REMOUNT`**: after an 8-transition slip, unmount and mount, then read. If the read succeeds, "re-initialise on
  a misframed R1" is a remedy the driver can take, which is the design question for the fix.

## 7 · Crossing 56 (hand-back `45e0e9d`) — H4′ measured, a remount realigns, the card reformats after error_injection

**Measured** (RED Lexar `$3354_9024`, build `58a783e` / driver `e67c743`, one power cycle, no reformat failed):

| arm | withheld | bits slipped | mod 8 | armed read | recovery read | logs |
|---|---|---|---|---|---|---|
| `_8` (c54) | 8 | 4 | 4 | `-7`, R1 `$0F` | `-7`, R1 `$4F` | c54 |
| `_16` (c55) | 16 | 24 (3 attempts × 8) | 0 | `-4`, R1 `$00` | `0`, R1 `$00` | c55 |
| `_24` | 24 | 12 | 4 | `-7`, R1 `$0F` | `-7`, R1 `$4F` | `SD_RT_recovery_tests_261004-162605.log:98-101` |
| `_32` | 32 | 48 (3 × 16) | 0 | `-4`, R1 `$00` | `0`, R1 `$00` | `…_261004-162639.log:98-102` |
| `REMOUNT` after `_8` | 8 | 4 | 4 | `-7`, R1 `$0F`; unmount `-7`; mount `0` | `0`, R1 `$00` | `…_261004-162711.log:98-101` |

- **H4′ is CONFIRMED on four arms:** persistence follows the slip modulo 8 bits, never its size. 24 withheld (12 bits)
  reproduces the 8-withheld pair `$0F`/`$4F` exactly; 32 withheld recovers exactly as 16 did.
- **WHERE THE SLIP LIVES IS OPEN, and the leading candidate is now the HOST'S MOSI pin, not the card.**
  - **Against the card:** spec §7.2 (`DOCs/Specs/Part1PhysicalLayer.txt:27219-27221`) — *"The card starts to count SPI
    bus clock cycle at the assertion of the CS signal. Every command or data token shall be aligned with 8-clock cycle
    boundary."* Every command raises and re-asserts CS with 8 clocks either side (`cmdWithCRC`, `:11529-11533`), and
    the retry loop raises CS between attempts. A card that obeys §7.2 cannot carry a slip across that.
  - **MISO and SCK are cleared by construction.** `readSector` clears MISO before the burst (`:11856`) and rebuilds it
    with direction low before enabling it (`:11925-11927`); SCK is reset at `:11875` and `:11913`. P2KB
    (`p2kbArchSmartPin11101SyncSerialReceive`, `p2kbSpin2Pinclear`) gives that sequence a fresh receiver.
  - **MOSI is NOT reset around the read burst.** Its `P_SYNC_TX` smart pin takes its clock from SCK
    (`initSPIPins`, `:10413`, `:10441-10444`), so it sees every SCK edge of the 512-byte burst. `sp_transfer_8` never
    resets it either — `WXPIN`, `WYPIN`, `DRVL` on a pin whose DIR is already high (`:10714-10716`). Only
    re-initialisation (`initSPIPins`, `pinfloat` then `WRPIN`/`WXPIN`/`pinh`) and the write paths (`:12630`, `:12808`)
    reset it.
  - **H5 (OPEN) — the read burst leaves MOSI's transmit shifter part-way through a word when the burst's SCK count is
    not a multiple of 8 cycles, and every later command frame goes out that many bits out of step.** It predicts
    everything measured: a normal burst is 4096 cycles (≡ 0 mod 8) and never slips; 8 and 24 withheld transitions
    leave 4 bits; 16 and 32 leave 0; a remount re-runs `initSPIPins` and cures it; and it needs no departure from
    §7.2 by the card. *What it does not yet have:* the `P_SYNC_TX` start-stop rule for SCK edges that arrive with no
    word loaded. P2KB's `%11100` page does not state it, so the discriminator must measure it rather than assume it.
  - **H4′-card (OPEN) — the card keeps its framing across CS, against §7.2.** Still consistent with the data, but it
    needs the card to break the spec, and H5 does not.
  - **Discriminator (container-buildable, one bench arm):** rebuild MOSI after the read burst exactly as MISO is
    rebuilt, and run the 8-transition arm. **Recovery succeeds without a remount → H5.** **Still fails `-7` → the
    card.** ⚠ Either way the arm is a measurement, not the fix: an unreset MOSI clocked through a burst is a pattern
    no design would choose (D5, correct by construction), so the read path's MOSI handling is a fix candidate in
    its own right once the arm has said whether it is THIS defect.
- **A remount realigns the slip.** That is true under both hypotheses, because re-initialisation resets MOSI and
  re-runs CMD0. So it shows a remedy exists; it does not say where the slip lives. The unmount's own `-7` is the slip
  meeting the unmount's commands, not a new symptom.
- **The "card won't initialise after error_injection" shape (S3, c54) did not reproduce**: the closing reformat ran
  straight after error_injection and completed in 11 s. It has not reproduced since c54.
- **error_injection #41/#42 still fail exactly as in c54/c55** (CMD12 R1 `$F0`, recovery `-7` / `-5`). `$F0` is the
  same 4-bit slip in the other direction, so these two are H4′ in the multi-block path and close with the same fix.
- **multicog 16/16 ×3, no `LAST R1` line**: no spontaneous `-3` in 6 runs across two crossings. «#208»'s `-3` is still
  seen once (c54 7b).

**Test defect, not a driver one:** recovery #9's `armed` sub-check expects `-7` on every arm. The §6 arithmetic predicts
`-4` (`E_CRC_ERROR`) for a whole-byte arm, and that is what `_16` and `_32` measured. The expectation must follow the arm.

**What the fix must decide — the design question for «#209»:**
1. **Detection.** The misframed R1s seen are `$0F`, `$4F` and `$F0`. A clean `$00` four bits out of step beside `$FF`
   filler. Bit 7 is clear in `$0F` and `$4F`, so the R1 start-bit test cannot see them; the decode must recognise an
   R1 whose error bits are an impossible combination (D2 overlay: every byte the card returns is a sync check).
2. **Remedy.** Decided by the H5 discriminator above. Under H5 the fix is at the source: the read burst must leave
   MOSI's shifter at a word boundary, and no realignment is needed. Under H4′-card, re-initialisation is the
   measured remedy.
3. **Where the slip can arise outside the hook.** The hook withholds SCK while the streamer runs on its NCO. In
   production the same split needs the streamer and SCK to lose lockstep (`p2kbPasm2StreamerSmartpinControl`,
   *bit_edge_lockstep*). Name the production path before choosing where detection lives.

## 8 · Crossing 57 (hand-back `899ecd5`) — H5 CONFIRMED: the slip is the host's MOSI shifter; the write path has the mirror hole

**Measured** (RED Lexar `$3354_9024`, build `b165fe9`, no power cycle since crossing 56, every md5 pair distinct):

| run | arm | result | log |
|---|---|---|---|
| 1 | recovery `-D RC_ARM_REBUILD_MOSI` (8 withheld) | `marker=1`; armed `-4` R1 `$00`; recovery **`0`** R1 `$00`; **10/10** | `SD_RT_recovery_tests_261004-165216.log:98-101` |
| 2 | recovery `-D RC_ARM_CAPTURE_R1` (same-session control) | armed `-7` R1 `$0F`; recovery `-7` R1 `$4F`; 9/10 | `…_261004-165252.log:98-101` |
| 3 | error_injection `-D SD_TEST_REBUILD_MOSI_AFTER_READ` | **#41 passes** (failed in c54-c56); #42 fails a NEW set; 41/42 | `SD_RT_error_injection_tests_261004-165358.log:281-290` |
| 4 | error_injection, default | **hung after #22**; observer line cut mid-word, 38 s silence, `-t 60` | `…_261004-165528.log:167-169` |

- **H5 is CONFIRMED.** Rebuilding MOSI after the burst, and nothing else, turns the persistent slip into a clean CRC
  failure followed by a clean read, against a control that reproduced the slip in the same session. The card obeys
  §7.2. **H4′-card is REFUTED.** H4′ (persistence follows the slip modulo 8 bits) stands as the *shape*; its mechanism
  is MOSI's transmit shifter, clocked by SCK through a read burst and never reset.
- **#41 (multi-block misaligned read) passes under the same arm**, so the multi-block slip is the same mechanism.
- **H5w (NAMED BY READING, not yet measured) — the write path's mirror image.** `writeSector` / `writeSectors` clear
  and rebuild MOSI around their burst (`:12630`, `:12808`; `:13067`, `:13104`) but never touch MISO, whose
  `P_SYNC_RX` pin is clocked by the same SCK for the whole burst. `sp_transfer_8` re-arms MISO with `WXPIN`/`AKPIN`/
  `DIRH` only (`:10720-10722`), never a reset. So a write burst short by half a byte leaves MISO's receiver 4 bits into
  a word, and every byte read after it — the data-response token, the busy bytes, the next R1 — is misframed. #42's new
  set is exactly that: the armed write returns `-1` (`E_TIMEOUT`, not the predicted `-5`), its stop mechanism reads
  `NONE`, and the CMD18 read after it fails `-7`. Its control write now passes, because the read group before it no
  longer breaks the bus.
- ⭐ **The family, stated once (D5):** *every streamer burst leaves the OTHER data pin's smart pin clocked by SCK and
  un-reset.* Reads: MOSI. Writes: MISO. Four sites: `readSector`, `readSectors`, `writeSector`, `writeSectors`. A
  full-length burst is 4096 SCK cycles (≡ 0 mod 8), which is why no healthy transfer has ever shown it — but a smart
  pin clocked through thousands of edges it was never armed for is a pattern no design would choose, and it is
  removed, not characterised (D5, correct by construction).

**The fix (container):** at each of the four sites, take the other data pin out of smart-pin mode for the burst and
rebuild it after, exactly as each site already does for its own data pin — so no SCK edge of the burst reaches a
shifter it was not armed for. MOSI is held HIGH while out of smart mode (the card expects DataIn high during a read);
MISO floats. The rebuild runs on every exit, before any expiry test, as the existing rebuilds do. The test arms
(`SD_TEST_REBUILD_MOSI_AFTER_READ`, `RC_ARM_REBUILD_MOSI`) are superseded by the fix and are removed in the same
change; recovery #9's default expectation becomes the measured H5 values (armed `-4`, recovery `0`) on every arm.

**The fix as landed (2026-10-04, container gates green, NOT yet bench-verified):** `readSector` / `readSectors` clear
MOSI and drive it high for the burst, then rebuild it with `initSPIPins`' sequence; `writeSector` / `writeSectors`
clear MISO for the burst and rebuild it with `pinfloat` + `readSector`'s MISO sequence. All new statements are Spin2
outside the `ORG…END` burst blocks, so the SCK-reset-to-`XINIT` phase is untouched. The arms are deleted; recovery #9
expects armed `-4`, recovery `0` on every short-clock arm. Predicted for error_injection: #41 passes; #42's armed
write returns `E_WRITE_REJECTED` with stop `WS_STOP_FD`; its recovery limbs depend on whether the card finds a `$FD`
sent off its grid (not derivable by reading). Write-path half (H5w) is inferred and is what crossing 58 measures.

**S9 (OPEN, recorded, not decoded) — run 4 hung in the DEFAULT build after #22**, the suite that completed 40/42 in
35-36 s in crossings 55 and 56 on the same card. It died before #23's header with cog 0's observer line cut mid-word,
then 38 s of silence. #13 walked the FAT for 18 s first, with the phase instrument reading `read-fat` on changing
sectors and `rxTimeouts=0`. It was the ninth program since the last power cycle. It is not the slip: the misaligned
groups (#40-#42) never ran. The cut observer line is the shape of the parked «#167» (a chip-wide slow-down that reads as
silence), but 38 s is shorter than one 98 s character, so the log cannot tell the two apart. ⛔ Not dismissed: it is
re-run, first program after a power cycle, on the fixed build.

## 9 · Crossing 58 (hand-back `93d62ae`) — the fix is VERIFIED on both paths

Build `6fd3172`, RED Lexar `$3354_9024`, one power cycle first, no reformat failed:

| run | result | log |
|---|---|---|
| error_injection (first suite after the cycle) | **42/42**; #41 and #42 pass for the first time | `SD_RT_error_injection_tests_261004-173919.log:280-290` |
| recovery, 8 withheld | **10/10**; armed `-4` R1 `$00`, recovery `0` R1 `$00` | `SD_RT_recovery_tests_261004-173957.log` |
| recovery, 24 withheld | **10/10**; the same two lines | `…_261004-174027.log` |
| multiblock | **10/10**; #8 `written=-4 lastRawSectorCount=2`, #10 `stop=1` (unchanged) | `SD_RT_multiblock_tests_261004-174051.log:107` |
| multicog | **16/16**; no `LAST R1` | `SD_RT_multicog_tests_261004-174125.log` |
| error_injection (repeat) | **42/42** | `…_261004-174220.log` |

- **H5 and H5w are fixed at root.** #42 passing is the measurement of the write-path half, which had been inferred.
- **S9 did not recur** in two runs, the first after a cycle. It stays OPEN as an observation: one hang in crossing 57,
  none in two runs since. Gate 1 measures it again.
- **Not measured:** the second card (carried to «#205»'s two-card certification) and the card-removal error limb
  (punch list, `closes-by: measurement`).

## Revision history

- 2026-10-03 — created after crossing 53's hand-back (`f8c2524`). It supersedes the scratchpad draft written while
  the bench held crossing 53, which covered the multicog half only.
- 2026-10-04 — §7 added from crossing 56's hand-back (`45e0e9d`): H4′ confirmed, remount realigns, S3 not reproduced.
- 2026-10-04 — §7 corrected the same evening: "the slip lives in the card" was inferred without reading spec §7.2,
  which says the card counts from CS assertion, and without checking MOSI, which the read burst clocks and never
  resets. H5 (host MOSI) added with its discriminator.
- 2026-10-04 — §9 added from crossing 58 (`93d62ae`): the fix verified; «#209» closed.
- 2026-10-04 — §8 added from crossing 57 (`899ecd5`): H5 confirmed, H4′-card refuted, H5w named by reading, S9 recorded.
