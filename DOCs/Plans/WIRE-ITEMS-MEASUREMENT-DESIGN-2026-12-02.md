# The five wire items: measurement design (2026-12-02, revision 2)

**Status: DESIGN. No code is written, and nothing here is sealed or flipped.** Revision 2 answers two audits of
revision 1. Appendix A lists every audit item and where it is answered.

**What this answers.** Morning-list item 2, decided by Stephen on 2026-12-02: all five unexplained wire items are
measured to cause in this release (`MORNING-LIST-2026-12-02.md` item 2). They are the core of the earliest pointed
bench. The bench's scope is still Stephen's call (morning-list item 3); this file proposes one and decides nothing.

**Rules that bind this design:**
- **R1 — no finding of the burn-down stays open** (Stephen, 2026-12-02).
  - Every item has a path to CAUSE.
  - "Not reproduced" is never the planned end. Each item names the follow-on that still reaches cause, and states
    the outcome expected up front.
- **R2 — card swaps and card removal happen only with board power OFF** (`.claude/rig-state:114-116`). No step
  removes a card with the board powered.
- **R3 — power cycles are Stephen's only, never requested on their own, attached to a swap wherever possible.**
- **Charter §2.1:** the host never breaks the SD spec, and a forgery without its media state is disabled
  (`RELEASE-STATUS.md:62-64`). A forced bad-CRC write is in spec (`:65-68`).
- **Bus capture is always the internal form, `-D NEIGHBOUR_56`** (`:69`).
- **Test code is certified before it runs** (`:76-79`): every piece of code in §9 gets its audit pair first.

**Numbers.** Wall-clock figures are **estimates** unless a log is named. Numbers derived from constants show their
arithmetic. Hub figures are **unmeasured at HEAD**: the vehicle's `.map` (2026-11-21, 98,364 bytes) and `.bin`
(2026-12-01, 107,885 bytes) both predate `4fe3d04a` (committed 2026-12-01 23:10 −0700, `git log -1 4fe3d04a`).

**"Cold" means the first program after power-up, not a pristine card.** Before it runs:
- the boot ROM has pulsed P59 and run its flash probe on P58–P61, the card's own pins (P2KB
  `p2kbArchBootPatternSelection`);
- the flash program has run (`* Hi! from FLASH *`, `SD_RT_multiblock_tests_261201-155252.log:13-15`);
- pnut-term-ts has reset the board for the download.

---

## 0. Summary

| # | Item | Expected outcome, stated before the run | Program | Card(s) |
|---|---|---|---|---|
| 1 | `MAX-ENDURANCE-ZERO-READ-AFTER-REFUSED-WRITES` | **Reproduces.** The same shape recurred on this card at crossings 147, 158, 159 and 177 (`PUNCH-LIST.md:911`). Expected cause: the card returns an erased block (its SCR says data = 0 after erase), and the media state decides lost against transient | arm **ST**, its read-back build, and the forced-limb tail **if ruled allowed** (§2) | 8 |
| 2 | `INIT-CMD12-…` "unexplained" note and the late-R1 risk | The cold `$00` is the SD-mode line. The cold first-CMD0 bytes `$7F/$3F/$1F` are the card's output switching on mid-byte. The off-grid reply after our format is a state the format leaves. **No card answers after byte 17** | arms **FI** and **FI_LATE** (C6), plus the analyzer's boot-traffic record (§3) | every seating; card 7 for the format and △ comparison |
| 3 | `CLOUDISK-1680-UNDEFINED-DATA-RESPONSE-AND-AUDIT-READS` | `$03` is the card's answer on the asdfg wedge (write #2 of a pair), and the reads after it fail in the card | arm **RO** with its probe phase; one-shot **OS** (§4) | 24 |
| 4 | `CARD-22-READS-FAIL-AFTER-A-GOOD-FORMAT-THEN-SILENT`, plus the open `AUDIT-READS-FAIL-AFTER-RAW-MODE-PROGRAM` | The host's receive misframes: the leading lead is sampling margin at hp 7 (crossing 85 saw sector 0 one bit early). The silence is a card fault after CMD6 | **RO** with bounded tries, **OS**, then the existing `AUDIT_HS` arm and **FI** on the silent card (§5) | 22; 25 (the crossing-85 reproducer) |
| 5 | `BOARD-STOPPED-ANSWERING-DOWNLOADS-AFTER-CARD-25-MULTIBLOCK` | **Does not recur in the visit** (one occurrence among every download on this module). Cause is then reached by the logic analyzer left armed on the module's edge pins | host side, plus **Stephen's logic analyzer** on P58–P63 and reset (§6) | 25 |

**Visit (§8):** six seatings (violet, 25, 24, 22, 8, 7), five swaps, and **no power cycle that is not a swap**. Two
steps ride on the next power-up, with no extra cycle: item 2's △ ON half on card 7, and item 1's read-back after a
power cycle on card 8. An estimated **3 h to 3 h 30 min**.

---

## 1. The instruments

### 1.1 The recorder (`BUS_RECORDER`; the vehicle `diagnostic-tests/SD_bus_transaction_audit.spin2`)

- **Sampling and span.**
  - One sample per 2 sysclks (`isp_bus_monitor.spin2:487`).
  - A ring of 3,840 × 64 = 245,760 samples at `$40000..$7BFFF` (`:513-515`).
  - That is **1.536 ms of active bus at 320 MHz**, 1.638 ms at 300 MHz and **2.458 ms at 200 MHz** (arithmetic).
  - Resolution: 6.25 ns at 320 MHz, about 7 samples per bit at hp 7.
- **Segments.** It records only while the bus is active. A segment opens on a CS or SCK edge and closes after
  `REC_QUIET_CLKS` of quiet: 500 µs at 320 MHz, 800 µs at 200 MHz (`:498`).
- **The freeze is the trigger, and it sits after the event.** The ring then holds the newest span of activity.
  - The watcher (`watchOnce`, `SD_bus_transaction_audit.spin2:1281-1334`) offers these windows: `WM_TIME`,
    `WM_FLUSH`, `WM_NTH` and `WM_LONG`.
  - This design adds **`WM_STAMP`** (§9 C0): a freeze a set time after a stamp the calling cog posts. That lets a
    freeze sit a fixed time into a call that follows a long one, without a print or a guard command in between.
- **Cogs.** The recorder runs on cog 7 (`:307`). The vehicle's map: observer cog 0, program cog 1, worker cog 2,
  watcher cog 3 (`SD_bus_transaction_audit.spin2:132-134`). The debug receive pin is P54 (`:136-137`).
- **Hub.** The program must end below `REC_NOTE` = `$37F80` (`isp_bus_monitor.spin2:519-522`). The vehicle checks
  its own extent against `GUARD_BASE = $3_0000` at run time (`SD_bus_transaction_audit.spin2:160`, `:585-590`).
- **What cannot carry it.**
  - The shipped audit cannot: its cog-0 stack starts at `$5_4668`, inside the ring
    (`SD_FAT32_audit_261201-162738.log:20`).
  - Whether `SD_RT_crc_validation_tests` can is unmeasured (§2.6, C7).

### 1.2 The one-shot (`diagnostic-tests/SD_bus_capture.spin2`)

- **Sampling and span.** One sample per sysclk (`isp_bus_monitor.spin2:322`) into `CAP_BUF_BYTES = 229_376`
  (`SD_bus_capture.spin2:2170`). That is 717 µs at 320 MHz, at **3.125 ns resolution**, 14 samples per bit at hp 7.
- **Events.** At most `EVENT_MAX = 20_480` (`isp_bus_monitor.spin2:332`). One 512-byte read is about 12,600 events
  (about 525 bytes: 8,400 SCK transitions plus up to 4,200 MISO transitions; arithmetic), so **one read per
  capture**.
- **Trigger.** The trigger is `trigger()` from the caller, just before the read under study.
- **Its role.** It is the **margin instrument** for H-D (§4–5), and it is planned in the same visit, not held
  until a result points there.

### 1.3 Stephen's logic analyzer (attended; new in revision 2)

- **What can be probed.** The Edge module's socket cannot be probed (memory: bench probe constraints). But **P58–P63,
  the reset line and 5 V are on the module's edge pins** (the coordinator's word for this revision; the pin header
  itself was not checked here).
- **Its role.** It is the only instrument that sees the bus **before our program runs**: the boot ROM's flash probe,
  the flash program, and the reset line.
- **Settings it needs.**
  - Channels: P58, P59, P60, P61, P62 (P2 TX), P63 (P2 RX), and the reset line.
  - Sampling at ≥ 60 MS/s. The ROM's flash clock is sysclk/2 at RCFAST, 10–15 MHz (P2KB `p2kbArchSpiFlashBoot`).
  - A trigger on reset release, and ≥ 5 s of record after it.
- **Attach and detach only at a swap's power-off** (R2/R3). An attached probe loads the 22.86 MHz bus, so no margin
  reading (H-D) is taken with it attached.

### 1.4 The decode chain

- `tools/rec_extract.py` splits the transcript.
- `tools/bus_audit.py` decodes it. Its tier 1 checks whole bytes (`tools/test_bus_audit.py:1-31`).
- `tools/capture_inventory.py` grades every capture against `DOCs/Plans/V1.8.0-BUS-AUDIT-SCENARIOS.md`, and lists a
  row that is not there as unmatched, ungraded (`capture_inventory.py:1-75`).
- **`bus_audit.py` has no off-grid or R1 bit-offset analysis.** A grep for off-grid, bit offset and misframe finds
  only the O2 whole-byte checks (`bus_audit.py:903-922`). So decoder work C5 is **required**, not optional (§9).

### 1.5 The vehicle must be re-certified before it is trusted

- **The warning.** The nearest-neighbour form carries a re-certification warning
  (`PUNCH-LIST.md:2617-2619`, Stephen 2026-09-12). The one-shot vehicle's header still says `NEIGHBOUR_56` "not yet
  certified".
- **The module is new.** Every recorder run so far was before it (`SD_bus_transaction_audit_2611{17,18}-*.log`).
- **So the visit's first step** is the changed vehicle's **default arm** on violet. It is a known-answer run: its
  `REC ANSWER` lines carry known CRC-16s (`:101`). It is graded by `capture_inventory.py` against the last certified
  grading, and its last run took 3 min 47 s (`SD_bus_transaction_audit_261118-113405.log`, 11:30:18 to 11:34:05).
- **This re-run also proves the new arms did not change the default arm's behaviour.**
- **The one-shot gets its own self-test** before its first use (`SD_bus_capture.spin2:2580-2584`).

---

## 2. Item 1 — card 8, the zero read after refused writes

### 2.1 What is known

- **The sequence.** crc_validation #34 (`SD_RT_crc_validation_tests.spin2:2393-2482`) runs these steps back to back
  on one sector:
  1. `setTestForceWriteError(3)`, then a write (−5) (`:2435-2436`);
  2. a write of P1 (0) (`:2441`);
  3. the **first read** (status 0, its data never checked) (`:2446`);
  4. a `noteValues5` print (`:2448`);
  5. the **second read**, whose data are the zeros (`:2452-2456`).
- **The log.**
  - The test started at 13.304 and the print came at 13.309 (`SD_RT_crc_validation_tests_261201-164854.log:290-291`).
  - The mismatch was reported at 13.310 (`:292`).
  - The whole sequence up to the second read took **about 6 ms**.
  - The forced limb followed and ran to 13.621 (`:296`): forced read −1, read after −1.
  - The poison was left in the buffer (`$51`, the complement of `$AE`, `:300`).
  - The card was silent from #35 on (`archive/SOCKET-SHMOO-RUN-NOTES-20261201-6.md:282-294`).
- **The sector** was LBA **62,333,920**, the volume's last cluster (log `:102`).
- **What the hook puts on the wire.** It XORs the data CRC-16 with `$FFFF` on each attempt
  (`micro_sd_fat32_fs.spin2:23327-23335`). After a refusal the driver waits out the busy (`:24326`) and re-sends only
  after a successful wait (`:23376-23434`).

### 2.2 Hypotheses

| H | Hypothesis | Whose |
|---|---|---|
| H1 | The P2 read the block wrongly | ours |
| H2 | `$05` to P1, and P1 not stored (the old content stays) | card |
| H3 | The block was erased and P1 not programmed (zeros persist) | card |
| H4 | We sent a command into a busy | ours |
| H5 | The read path served erased data for a while (zeros, then P1) | card |
| H6 | A refused block was stored | card |
| H7 | A wrong address on a frame | ours |

### 2.3 The program: vehicle arm ST

`-D NEIGHBOUR_56 -D AUDIT_STRAND`, 320 MHz, exporting `SD_INCLUDE_TEST_HOOKS`.

- **The sector.** The constant `ST_SECTOR = 62_333_920`, #34's sector, chosen for fidelity. The program checks
  that it is below `cardSizeSectors()` and prints the card's CID, so the PSN check sees it. All attempts use the same
  sector, as #34 did.
- **Preconditions** (each prints NOT RUN with its reason if it fails):
  1. `commandCRCChecking()` reads TRUE (`micro_sd_fat32_fs.spin2:5566`). With checking off, the card stores a
     bad-CRC block and nothing is refused.
  2. **The refused write returns −5.** If it returns 0, the card stored a bad-CRC block. That is recorded as a
     finding (H6-class, card), and the sequence stops.
- **Each attempt k (one call, back to back, no guard CMD13 inside):**
  - **Before arming:** read the sector and record its content O_k, its CRC-16 and its first 16 bytes.
    - **Attempt 1 writes no P0.** Its O_1 is the sector's original content: crossing 177's run left it, and it is
      printed.
    - Attempts 2–3 take O_k as whatever the attempt before them left.
  - **The call:**
    1. `setTestForceWriteError(3)`, then write R_k (−5 expected);
    2. write P1_k (0 expected);
    3. read into buffer A (poisoned);
    4. print one line of #34's length (the `noteValues5` gap, about 1 ms at 2 Mbaud);
    5. read into buffer B (poisoned).
  - The program stamps `getct()` before and after every call.
  - **Classes.** A and B are each classified as O_k, R_k, P1_k, all `$00`, all `$FF`, poison (no data) or other.
    The patterns are seeded by position from constants, as the vehicle's `kaRef` is (`:639`), so the read-back
    build can regenerate them.
- **Windows** (one freeze per attempt):
  - **Attempt 1, FULL:** freeze when the second read returns. The ring holds read B (CMD17, R1, token, data, CRC,
    and the post-read CMD13). The print gap is quiet, closes the segment and is not stored. Before it, the ring
    holds read A and the tail of P1's busy.
  - **Attempt 2, CALIBRATED:** `WM_TIME` with dt = attempt 1's stamped start of the P1 write + 400 µs. The ring then
    holds the end of refused attempt 3, its busy release, and P1's CMD24 frame, data, data response and start of
    busy (P1's data phase is about 190 µs at 22.86 MHz; arithmetic). If attempt 1's stamps show P1's busy under
    about 1.1 ms, dt is instead P1's stamped end + 100 µs, which holds P1 whole.
  - **Attempt 3, FULL again:** a second sample of the reproduction.
  - **Stop condition:** attempts stop early only if the card stops answering.
- **In-program read-backs after the attempts:**
  - (a) one more read;
  - (b) `stop()` and `initCardOnly()`, then a read.
- **Read-back (c), after a power cycle.** The build `-D AUDIT_STRAND_READBACK` reads `ST_SECTOR` only, writes
  nothing, and classifies against every attempt's patterns. It is the first program of card 8's next seating; the
  swap's power-off is the cycle (§8). **It reads `ST_SECTOR`, the one sector every attempt wrote.**
- **Media state.** ST writes only `ST_SECTOR`, in the volume's last cluster: cluster 1,946,657, free on our fresh
  format (log `:102`). No reformat is needed for the filesystem's sake. Card 8 gets our format at the start of its
  seating anyway (§8), which is also crossing 177's predecessor.

### 2.4 The forced-limb tail — runs ONLY if Stephen rules it allowed

**Why it is in the design.** At crossing 177 the card died within about 300 ms of the zero read, during #34's forced
limb (log `:291-296`). Leaving the limb out would leave the death unexplained, which R1 forbids. So it is the
**tail of ST, in the same program run, last on card 8**, because it may end the card.

**What it is.** It is exactly #34's forced limb (`SD_RT_crc_validation_tests.spin2:2460-2472`):
- `setTestInvalidateCaches()`;
- `setTestForceTokenTimeout()`, then a read (the forced read);
- the read after it.

The forced read's start-token wait runs `card_read_timeout_ms`, 100 ms for SDHC
(`micro_sd_fat32_fs.spin2:21867-21869`), with SCK running throughout. The driver then sends CMD12 (`:21911-21915`).

**Windows:**
- **Software stamps.** The program stamps `getct()` before the forced read and when it returns. That gives the front
  of the wait, which no ring can hold: 100 ms against 1.536 ms.
- **One freeze, `WM_STAMP` 1.0 ms after the forced read returns.** The program posts the stamp and calls the read
  after it at once. The ring then holds the read-after's CMD17, its R1 and about 0.8 ms of its token wait, where
  the card died. Before that it holds the end of the forced read: the tail of its polls, the CMD12, its R1 and the
  busy release. If the gap between the reads is over 500 µs, the quiet is not stored and the ring reaches further
  back.
- **The silent state after it** is then captured by **FI** in the next download (§3), and by the five dead-card
  identifies as at crossing 177.

**The charter argument (put to Stephen; the step waits on his ruling).**
- **What the hook does.** `setTestForceTokenTimeout()` makes the driver read `$FF` in place of each byte it
  receives in the token wait, `$FE` included (`micro_sd_fat32_fs.spin2:21876-21877`). Only the host's view is
  altered.
- **What the CARD sees is real, in-spec traffic:**
  1. a CMD17;
  2. its own complete block sent;
  3. idle clocks with CS low, the card driving `$FF`;
  4. a CMD12.

  CMD12 is the stop command the spec defines for data reads (Physical Layer 4.3, quoted at `:20882-20885`). With
  nothing to stop, it draws a defined R1. **The init sends the same CMD12 to every card on every start**
  (`:20887-20889`). No write is made on the strength of the altered view, so the media state is unchanged and
  recorded.
- **Against it.** The vehicle disables forced busy timeouts and forced no-answers because "a forced busy timeout
  makes the driver run its recovery against a card that is not stuck" (`SD_bus_transaction_audit.spin2:229-243`).
  The forced token timeout likewise runs the stop path against a card that is not stranded. That is why the step is
  Stephen's to allow.
- **If it is not allowed:** ST runs without the tail. The death stays to be explained by FI on the silent card and
  by Stage 3 (§2.6), which runs the unchanged suite (it contains the limb) **only if Stephen allows the limb**.

### 2.5 Criteria, written before the run

**Rows decided by the reads alone:**

| A | B | (b) after re-init | (c) after power cycle | Reading | Changes |
|---|---|---|---|---|---|
| P1 | P1 | — | — | not reproduced this attempt | next attempt or stage |
| any | 0s | 0s | 0s | **H3, write lost** | card classification; user doc note; a driver post-refusal verify is put to Stephen |
| any | 0s | 0s | P1 | **H5, a read-path fault cleared by a power cycle** | classification; doc |
| any | 0s | P1 | P1 | **H5, cleared by a re-init** | classification; doc |
| P1 | 0s | — | — | H5 inside one session: good, then zeros | as H5 |
| 0s | P1 | — | — | H5, cleared by the next read | as H5 |
| O_k | O_k or 0s | O_k | O_k | **H2, not stored** | as H3 |
| R_k | any | — | — | **H6, a refused block stored** | classification |
| other or poison | — | — | — | not a class: the wire decides H1 against a card answer | per the wire |

**Rows decided by the wire:**

| Observation | Reading | Changes |
|---|---|---|
| MISO on the bit grid is not what the driver returned | **H1, ours** | driver fix (held queue) |
| A frame starts while MISO is held low | **H4, ours** | driver fix (held) |
| A CMD24 or CMD17 argument is not `ST_SECTOR` | **H7, ours** | driver fix (held) |
| Calibrated window: P1 has no busy after `$05` | supports H2/H3 | as H3 |
| Tail: the read-after's CMD17 draws R1 `$00` and no token, MISO high | **the card died at the CMD12** | classification; whether the driver's stop path should differ on this card is put to Stephen |
| Tail: the CMD12's R1 or busy release is abnormal (long low, off-grid) | **the CMD12 left the card mid-state** | as above |

### 2.6 If Stage 1 does not reproduce: the follow-ons (R1)

- **Stage 2 — replay of #34's predecessors (`-D AUDIT_STRAND_REPLAY`).** Before each attempt, ST replays the
  traffic of #1–#33 that the card itself sees. The test titles are in the log (`:77-286`):
  - the CMD59 off/on round trips (#25–#29);
  - forced read-CRC re-reads, which really re-read (#6–#8);
  - a CMD18 stream aborted early by a sticky fail sector, as the vehicle's S2 does (`:949-952`; #9–#11, #33);
  - a CMD25 multi-block write (#14);
  - the init's command-CRC probe, which every init sends (#1, #16).

  **Not replayed,** because they put nothing different on the card: forged refusals (#30, its frames suppressed) and
  host-side CRC computations (#12, #13, #15). Windows and criteria are as in Stage 1.
- **Stage 3 — the unchanged suite, in order, with its forced limb, only if ruled allowed.**
  1. Our format.
  2. `SD_RT_crc_validation_tests`, which reproduced at crossing 177. Its own lines 291–292 print the zero read.
  3. The card likely dies in #34/#35, so the read-back (c) cannot follow at once. It is the first program of card
     8's next seating (§8). The suite's `[strand]` line and its scratch-region line (`:102`) give the sector.

  If Stage 3 reproduces where Stages 1–2 did not, the context matters, and the **wire in the suite itself** is the
  next instrument: C7. It is the recorder in `SD_RT_crc_validation_tests` if the suite's `.lst` shows its end below
  `$37F80`. Otherwise it is the one-shot form with a buffer sized to the headroom (500,600 − OBJ − VAR, from the
  `.lst`), triggered just before #34's second read.
- **Expected:** Stage 1 reproduces. Every recorded instance on this card followed refused writes, and the attempt
  repeats them on #34's own sector.

### 2.7 Seating

- **Order on card 8:** FI (cold), identify, our format, FI (after the format; item 2's off-grid sample), ST Stage 1,
  then Stage 2 if needed, then **the forced tail last, if ruled**.
- The swap's power-off ends the seating. Read-back (c) rides on card 8's next seating.
- Estimate (an **estimate**): 25 min, plus 10 min for Stage 2, plus 5 min for Stage 3.

---

## 3. Item 2 — the init CMD12: why the reply changes, where it sits, and the late-R1 risk

### 3.1 What is known

- **The init sequence:**
  1. 4,096 start-up clocks with CS high, 10 µs per half-cycle, about 82 ms (`micro_sd_fat32_fs.spin2:20819-20823`);
  2. the MISO probe (`:20834-20842`; `getLastInitProbe()`, `:7188`);
  3. 10 `$FF` bytes at 400 kHz (`:20855-20856`);
  4. CMD12 unjudged, its R1 wait cut to `INIT_CMD12_R1_POLLS` = 17 bytes (`:799`; the bound is applied at
     `:21481`);
  5. `pinh(cs)`, one `$FF`, and 10 ms (`:20928-20930`);
  6. CMD0, up to 5 tries (`:20949-20950`).
- **Byte timing is not exactly 20 µs.** The driver's time between bytes is not measured
  (`getInitCmd12Us()` doc, `:7262-7263`).
- **The readings at crossing 177.** They were taken **with the old 1 s wait**: crossing 177 ran before `4fe3d04a`.
  - **Cold, CMD12** reads `$00`, except `$FF` on card 33 and violet.
  - **Cold, first CMD0** reads **`$7F`, `$3F` or `$1F`, then `$01` on the second try**:
    - card 25 (run notes `:88`), card 8 (`:243`), card 24 (`:182`), card 22 (`:303`) and card 7 (`:334`);
    - violet and card 33 answer `$01` at once (`:388`).
  - **Off-grid only after OUR format:**
    - card 8, at the identify straight after F (`:247-250`);
    - card 7, at its closing identify after F (`:341`);
    - the SanDisk Ultra and the MAX Endurance "from step 2 on" at crossings 158–159 (`PUNCH-LIST.md:1630-1648`).
    - The bytes are `$C1 $7F`: a `$05` two bits early (`:1642-1643`).
  - **Warm:** `$05` on 25, 33 and 32; `$01` on 24; `$FF` on 17 (after LA) and violet.
- **What a `$FF` under the 1 s wait means.** No reply in 1 s, about 50,000 bytes. Those sessions had **no late reply
  at all**. The `$05`/`$01` replies came at an unknown byte, which may have been after 17.

### 3.2 Hypotheses and their wire signatures (CMD12 window, then CMD0)

| H | State at our first contact | Wire signature |
|---|---|---|
| H2a | SD bus mode (cold) | MISO flat through the 17 polls (low on most cards, high on violet and 33); `getLastInitProbe()` gives the level |
| **H2g** | the card switches to SPI mode at CMD0 and its DO **turns on mid-byte** | CMD0 try 1: MISO low, then rising inside the first poll byte (`$7F`/`$3F`/`$1F` = 1, 2 or 3 low bits, then high); no R1 start bit after it in that exchange; try 2 a clean `$01` on the grid |
| H2b | SPI mode, idle | an on-grid R1 (`$05` or `$01`); its byte index is the card's NCR |
| H2c | SPI mode, misframed by SCK edges taken with CS low before our first frame | an R1 off the grid, or no reply. The analyzer (§1.3) counts the boot-time edges directly |
| **H2h** | SPI mode, **left misframed or mid-command by our format's last traffic** | off-grid on the first init after a format, absent after an identify between them |
| H2d | SPI mode, streaming | data before and through the frame |
| H2e | SPI mode, busy | MISO held low; CMD0 `$00`; the busy wait runs |
| H2f | **answers after byte 17** | FI: all 17 polls `$FF`. FI_LATE: a reply at byte 18–64 in the driver's own byte log and on the wire |

### 3.3 The programs

- **FI** (`-D AUDIT_FIRST_INIT`, **200 MHz from the start**, `SD_TEST_CLK_200`, `:114-115`). It captures **the
  program's own first init**. The vehicle's existing INIT captures are warm: an init after the program's own
  `stop()` (`:753`, `:852-858`).
  - The recorder and watcher are armed **before** `setup()`'s `initCardOnly()` (`:615`).
  - **Window:** `WM_NTH`, N = 1, dt = **1,000 µs**. The ring (2.458 ms) holds CMD0 try 1's first 1.0 ms: a CS-high
    `$FF`, the preselect, the frame and the R1 at NCR ≤ 8, so ≤ 16 bytes plus driver gaps. Before that it holds
    1.458 ms of the CMD12 segment: 10 dummies, CMD12 and 17 polls, about 35 bytes, 0.7 ms on the wire plus the
    unmeasured driver gaps. That is **a 2× margin** (arithmetic).
  - **Integrity criterion:** the decoded ring holds the CMD12 frame `$4C 00 00 00 00 xx` and CMD0's frame. If not,
    the capture is *incomplete* (no reading), and the next sample uses `WM_FLUSH` plus a separate `WM_NTH`.
  - The arm prints `getInitCmdReplies()`, `getInitCmd12Us()` and `getLastInitProbe()`. It exports
    `SD_INCLUDE_HEALTH`, under this arm only.
- **FI_LATE** (`-D AUDIT_FIRST_INIT -D FI_LATE`, 200 MHz). It **needs C6** (§9; §10 Q1).
  - Before the first init it arms `setTestInitCmd12Polls(64)`. The init's CMD12 then polls 64 bytes, not 17.
    This is in spec: a host may poll longer, and the pre-`4fe3d04a` driver polled for up to 1 s.
  - The driver's own receive logs every poll byte into a 64-byte array under TEST_HOOKS, read with a new getter.
  - **Window:** `WM_FLUSH`, the freeze at the close of the CMD12 segment. The ring (2.458 ms) holds that segment's
    end: the trailing `$FF`, 64 polls (1.28 ms on the wire plus driver gaps), the frame and the preselect. That is
    about 1.4 ms on the wire, so the gaps may add up to 75% before the frame falls out (arithmetic).
  - The software log covers all 64 bytes whatever the wire holds.
- **Samples.** Each state is sampled **twice**. A comparison is made only after a baseline shows the state
  reproduces.

### 3.4 The comparisons

- **The format state (H2h), on card 7.** Card 7 is all-green and formattable. It is chosen in place of card 8,
  whose seating may end it.
  - Baseline: our format, then FI; twice. Off-grid both times shows the state reproduces.
  - Then our format, identify, then FI: does an init between them clear it?
- **The △ comparison (H2c).**
  - The P59 pull-up switch selects serial-only boot (P2KB `p2kbArchBootPatternSelection`).
  - It runs on card 7: format then FI, twice, with △ ON, against the △ OFF baseline above.
  - The flip rides on the visit's closing power-off and the next power-up (§8), so no extra cycle is taken.
  - **What a positive result can separate, and what it cannot.** △ ON still pulses P59 at every reset. That is a
    level on MOSI with no SCK edge, so it cannot shift bits into the card. But △ removes **both** the ROM's flash
    probe **and** the flash program.
    - A positive result (off-grid gone with △ ON) says boot-time traffic matters. It cannot say which of the two.
    - The analyzer record (§1.3) of a normal download separates them: it shows the SCK edges with CS low during the
      probe and during the flash program.
    - A negative result excludes both boot sources and leaves H2h.
- **The late-R1 risk: what closes it.**
  - It is **not** closed by cards that answer within 17 bytes. That shows only that the card answered early in the
    states sampled.
  - It is closed per card and per state sampled by **FI_LATE**: no byte with bit 7 clear in polls 18–64, in the
    driver log and on the wire, in each state class seen (cold, after identify, after the item's program, after a
    format).
  - It is also closed by **FI**: CMD0's reply on the grid at a normal NCR, which is the risk's consequence absent.
  - The crossing-177 `$FF` readings under the 1 s wait already close it for those sessions.
  - What is left (states not sampled) is written into the punch entry.

### 3.5 Criteria

| Observation | Reading | Changes |
|---|---|---|
| Cold: MISO flat, CMD0 try 1 a mid-byte rise, try 2 `$01` | **H2a + H2g** | **Driver (held):** the driver takes a rise (`$7F/$3F/$1F`, an R1 with every error bit) as CMD0's R1 and retries after 10 ms. That costs a retry and records a false R1. A fix candidate goes to the held queue. Doc: the cold reading |
| On-grid R1 ≤ 17 bytes | H2b; NCR recorded | card table |
| Off-grid after format, both baseline samples; cleared by an identify between | **H2h** | the formatter's end is read for the traffic it leaves (desk); the held `INIT-CMD12-R1-RECORDS-THE-MISFRAMED-BYTE` is checked against the wire |
| H2h baseline holds, and △ ON removes it | **H2c on top of H2h:** boot traffic turns the format's state into off-grid | doc: the shared flash pins; the analyzer names the source |
| FI_LATE: a reply at byte 18–64 | **H2f, the late-R1 risk is real** | driver fix (bound or handling), held queue |
| FI: a CMD0 R1 not on the grid at a normal NCR | the late reply reaches CMD0 | as H2f |
| `getInitCmdReplies()` disagrees with the wire | the driver's record is wrong | driver fix to the record |
| The off-grid state does not reproduce on card 7 | follow-on: card 8's own after-format FI (§2.7), then the SanDisk Ultra at its next seating; the analyzer record of the format's end | — |

### 3.6 Seatings

- **FI (cold)** opens every seating.
- **FI_LATE** comes after identify, and after the item's own program.
- The H2h and △ work is on card 7.
- Each FI or FI_LATE run is about 1 min (an **estimate**).

---

## 4. Item 3 — card 24 (Cloudisk `$1680`): the `$03` token, and the audit's reads

### 4.1 What is known

- **The card.** Card 24 is SDSC (1,920 MB), so it addresses in bytes. It is `CW_NO_DATA_CRC`: `cardWarnings $04`
  (`micro_sd_fat32_fs.spin2:716`; `SD_card_identify_261201-162711.log:33`).
- **The format.**
  - `proveCapacity()` **reads every probe first** (`isp_format_utility.spin2:2472-2479`).
  - It then **writes probe 0 (sector 3), then probe 1 (sector 8,195)** (`:2483-2489`; probes `:2603-2623`,
    `PROBE_LOW_SECTOR = 3`, `PROBE_FIRST_BIT = 13`, `:145-147`).
  - The write to 8,195 failed: −7, `dresp=$03`.
  - **That is write #2 of a pair, the asdfg wedge** (`PUNCH-LIST.md:6508-6517`).
- **The audit.**
  - The geometry reads (0, then 8192) and `auditMBR`'s read of 0 succeeded (`isp_fsck_utility.spin2:1027`, `:1054`,
    `:1568`).
  - **The 4th read, 8192, failed −3** (`SD_FAT32_audit_261201-162738.log:50`).
  - Every read after that failed, −3 and −7 (`:53-62`).
- **What a successful read does next.** It runs a **post-read CMD13**, and its failure returns −7
  (`micro_sd_fat32_fs.spin2:22176-22178`).
- **With `CW_NO_DATA_CRC` the data CRC is skipped** (`:22114-22116`). So a misframed block "succeeds" and fails only
  at the CMD13.

### 4.2 The open entry this folds in: `AUDIT-READS-FAIL-AFTER-RAW-MODE-PROGRAM` (`PUNCH-LIST.md:6361-6422`)

- **The same shape.** The geometry is read, then every read fails, and it follows the card: the red Lexar
  `$3189_9471`, which is **card 25**, failed 11 of 12 audits at crossing 85, against violet's 0 of 6 (`:6409-6410`).
- **The readings.** The failing reads had token `$FE` and R1 `$0`. Sector 0 arrived one bit early (`$D52A` for
  `$AA55`). The −7 cascade comes from the post-read CMD13 (`:6411-6414`).
- **Host misframing is its leading candidate.** This design closes it with items 3 and 4: the same arm and criteria,
  with card 25 as the known reproducer (§8, S2).

### 4.3 Hypotheses (shared with item 4)

| H | Hypothesis | Whose | Wire |
|---|---|---|---|
| H-A | Our burst is short or long by bits | ours | tier 1: SCK rises per CS envelope not a multiple of 8, or a partial byte |
| H-B | The card stalls | card | MISO low in the token wait (−3 byte `$00`), after a clean R1 |
| H-C | The card's replies come off the grid | card | an off-grid R1 or token with tier 1 clean (needs C5) |
| **H-D** | **Sampling margin at hp 7, 22.86 MHz: our sample point is too near a MISO edge** | ours | one-shot (3.125 ns): failing bits' MISO edges within about 1 sample of our sampling edge; good reads clear of it. **The likeliest, given crossing 85's one-bit-early sector 0** |
| H-E | A wrong address (SDSC: bytes) | ours | CMD17 argument ≠ sector × 512 |
| H-F | The failed write (#2 of a pair) leaves the card degraded | card | reads clean before the write, failing after it, in one power-up |
| H-G | `$03` is a shifted valid token | either | the token's bits read on the card's grid |
| **H-H** | **A misframed block passes on a no-CRC card and fails only at the post-read CMD13** | ours (H-A/H-D underneath) | the data phase is off-grid while the driver returned 0 for the data; the CMD13's R2 on the card's grid is `$00 00`, but the driver's byte grid reads a fatal R1 |

### 4.4 The programs

**RO** (`-D AUDIT_READ_ORDER`, 320 MHz, the audit's clock, `SD_FAT32_audit.spin2:29`).

- **No print between reads.** Every read's status and call time are **stored and printed after the freeze**. The
  audit's reads ran a few ms apart, and the failure began at read 3 or 4 (log `:29-50`).
- **Not printed:** the token byte and the CMD13 response. Their getters are `SD_INCLUDE_DEBUG`
  (`debugGetReadSectorDiag` `:10444`, `getLastCMD13` `:7271`, in the DEBUG block `:7269-7347`), which the vehicle
  keeps out of timed paths (`:81-84`). **The wire gives both.**
- **Geometry, as the audit gets it** (`isp_fsck_utility.spin2:1049-1074`):
  - the partition start P from sector 0's MBR entry;
  - the reserved sectors, FAT count and FAT size from P's boot sector;
  - the first data sector D = P + reserved + 2 × FAT size.

  These first two reads **are** the audit's geometry reads.
- **Order of reads:** 0, P, 0, P, P+res, P, P+res, D, then P+res+1 onward, to 48 reads (the order of the audit's log,
  `:40-62`).
- **Phase A, two passes from a fresh `initCardOnly()` each:**
  - **A1:** freeze when read 6 returns. Reads 1–6 run back to back, about 0.25 ms active each, so the ring holds
    reads 1–6 (arithmetic; the integrity check counts the CMD17 frames).
  - **A2:** freeze when the **second failing** read returns. That is one −3 and one −7 if they alternate, plus the
    good reads before them.
- **Phase B (`READ_ORDER_PROBE_WRITE`, card 24 only), which replicates `proveCapacity()`:**
  - read **every** probe, about 11 on this card, bits 13–21 (arithmetic from `:2603-2608`);
  - hold their contents;
  - write probe 0 (sector 3), with HEAD (`WM_TIME` 1,200 µs) on a first pass;
  - write probe 1 (8,195), with FULL on the write, holding the frame, data, token (`$03`?) and busy;
  - read back and put back. The put-back status of each sector is printed.
  - The wedge is expected (asdfg class). If the card answers nothing after it, the remaining phases print NOT RUN,
    and the swap's power-off is the cycle.
- **Phase C:** A's reads again (A2's window).
- **Phase D:** `stop()`, `initCardOnly()`, then A's reads (A2's window).

**OS** (one-shot, `SD_bus_capture.spin2`, new arm `-D OS_READ_ORDER`, 320 MHz).
- Init, then the same read order, with `trigger()` just before read k. The arm loops k over 2 (good) and RO's first
  failing index, with a fresh init before each.
- Each capture holds one read at 3.125 ns. That gives the MISO-edge-to-sample distance for a good read and a
  failing read on the same card.
- **This is the H-D instrument, and it runs in the same seating.**

### 4.5 Criteria

| Observation | Reading | Changes |
|---|---|---|
| A clean; after B, C fails | **H-F** (the wedge leaves the card degraded); the `$03` read on the wire (H-G) | card classification (asdfg); the formatter's message is checked against what the card did |
| A fails with no write | not write-related | per the wire rows |
| Tier 1 flags partial bytes | **H-A, ours** | driver fix (held); the burst sites first (CLAUDE.md item 5) |
| OS: MISO edges within about 1 sample of the sample edge on failing bits | **H-D, ours** | driver fix (held): sample point or hp |
| Data phase off-grid while the call returned data, then CMD13 read fatal | **H-H, ours, hidden by no-CRC** | driver fix (held); the no-CRC acceptance is a CRC-correctness item (memory: CRC is top priority) |
| MISO low in the token wait | **H-B, card** | classification |
| Off-grid R1 or token with tier 1 clean | **H-C** | classification, unless OS shows our sample point causes it |
| CMD17 argument ≠ sector × 512 | **H-E, ours** | driver fix |
| **C fails, D clean** | the state lives in the session's SPI framing (host or card), not the media; it narrows to H-A, H-C, H-D or H-H. **No user remedy is concluded** until the wire row decides | per the wire row |
| **C fails, D fails** (crossing 177: every later read failed; a new program was clean) | the state survives a re-init but not a new download | follow-on: an OS capture of D's first read, compared with a fresh download's first read. The difference between a re-init and a new program (cog restart, pin set-up, boot traffic) is the lead |
| Nothing fails in A, C or D; the control audit is clean | not reproduced | follow-on: the same arms on card 25, the crossing-85 reproducer (S2). If card 25 also stays clean, the audit itself runs with `SD_AUDIT_READ_DIAG` (`isp_fsck_utility.spin2:241-249`), a control outside the vehicle, until a failure is caught; OS then runs at that failing index |

### 4.6 Seating (card 24; wedge-last order)

1. FI (cold), identify.
2. **RO A1/A2**, then **OS**, then the real audit (control).
3. **RO B, C, D** (the wedge risk is last).
4. Our format, if the card still answers.
5. The closing identify.

- **An attended cycle is budgeted:** if the wedge ends the card, the swap's power-off is the cycle (R3).
- Estimate (an **estimate**): 25 min.

---

## 5. Item 4 — card 22 (Samsung PRO Endurance 128 GB), and the silent half

### 5.1 What is known

- **The read failures.** Our format reported OK. The audit's geometry reads worked
  (`SD_FAT32_audit_261201-165714.log:32`), then **its 3rd read, sector 0**, failed −3 (`:41`), and then −7
  (`:44-49`). The standard benchmark 4 s later was clean.
- **The silent half.** The High-Speed benchmark's negotiation failed (−1) at 22,857 kHz, every read after it failed,
  the re-format was refused (`answers=0`), and the closing identify was silent: CMD0 `$00` ×5, probe `$07A1_3203`,
  init −3 (run notes `:312-323`).
- **Card 23's silent state is the same signature** (`:434-435`, `…162919.log`), reached from a failed format.
- **Card 22 also died at its catalog seating, after error_injection** (`PUNCH-LIST.md:898`).
- **The silent cards still booted the board.** Each silent identify downloaded with `* Hi! from FLASH *` and
  `Prop_Ver G` (cards 22, 8 and 23: `…165822.log:15-17`, `…164932.log:15-17`, `…162919.log:15-17`).

### 5.2 Hypotheses

- The read failures: as §4.3. With data CRC on, H-H does not apply.
- **H-F′:** the format's bulk writes leave background work that stalls a read soon after.
- The silent half:
  - **H-S1:** a card-internal fault reached after a sequence of errors (CMD6 here, error_injection at the
    catalog); the card then holds DO low.
  - **H-S2:** our CMD6 or its data block is misframed by us, and the card is left mid-transfer.

### 5.3 The programs and bounded tries

- **Read half: up to 5 tries** of our format, then **RO** (A1, A2, C, D), then the real audit (control), stopping at
  the first reproduction.
  - **Why 5:** if the per-try chance is ≥ 0.5, 5 tries miss it with probability ≤ 0.5⁵ = 3%. Zero in 5 bounds the
    chance below 0.45 at 95% confidence (1 − 0.05^(1/5); arithmetic).
  - Our format took 20 s on this card (run notes `:306`).
  - **OS** runs once after the first try, at k = 2 and at the failing index if there is one.
- **Silent half, last on the card:**
  1. the real standard benchmark (crossing 177's order);
  2. the vehicle's **existing `AUDIT_HS` arm** (`:78-79`), which puts `attemptHighSpeed()`'s CMD6 and its data
     block on the wire. Its HEAD and FULL captures cover the transaction where crossing 177's BH failed;
  3. **FI** on the next download, which captures the silent init. The ring shows whether MISO is held low through
     every CMD0 try, and the init's busy wait (probe `$07A1_3203`).
  - The swap's power-off clears it.

### 5.4 Criteria

As §4.5, plus:

| Observation | Reading | Changes |
|---|---|---|
| Fails only on the try straight after a format; D clean | **H-F′** | classification; user note (a read just after a format can stall on this card) |
| CMD6 or its block off-grid on the wire, tier 1 or OS showing our edge | **H-S2, ours** | driver fix (held) |
| CMD6 clean on the wire, then the card holds DO low; FI shows MISO low throughout | **H-S1, card** | classification; the "card silent until power cycle" note goes into the card table |
| Not reproduced in 5 tries | the bound above | follow-on: RO on card 25 (S2) for the read half. For the silent half, `AUDIT_HS` already ran last, so its capture is the evidence whether or not the card died. If it did not die, `SD_RT_error_injection` (the catalog's silencer) runs last at card 22's next seating, followed by FI |

**Expected:** the read half reproduces within 5 tries. The silent half reproduces at `AUDIT_HS`.

### 5.5 Seating

- **Order:** FI (cold), identify, the tries, OS, then the standard benchmark, `AUDIT_HS` and FI (silent), last.
- Estimate (an **estimate**): 35–40 min.

---

## 6. Item 5 — card 25: the board stopped answering downloads

### 6.1 What is known, with the earlier account corrected

- **The episode.**
  - Multiblock passed; `END_SESSION` came at 15:52:52.428 (`SD_RT_multiblock_tests_261201-155252.log:362`).
  - The audit download began 0.8 s later (`SD_FAT32_audit_261201-155257.log:12`).
  - **Nothing at all came from the P2:** no flash-program lines, no `Prop_Ver`. "No Propeller v2 device found"
    came 4.1 s later (`:13`).
  - The same happened 9 min later (`…160145.log:12-13`).
  - The board was **powered** and drew 0.04 A (Stephen, run notes `:107`). A power cycle with card 25 left in
    cleared it (`:110-117`).
- **Every other "No Propeller v2 device found" in `tools/logs` is classified** (search:
  `grep -rl "No Propeller v2 device found" tools/logs`, 351 files):

| When | Logs | Cause |
|---|---|---|
| 2026-12-01 15:52, 16:01 | the audit ×2 (and their `seal/bc07f34/0182` copies) | **this item: board powered, 0.04 A** |
| 2026-12-01 16:40 | identify (`…164028`) | **unpowered:** "missed power on" (run notes 20261201-6 `:230-232`) |
| 2026-12-01 14:45 | the apparatus runs `RT_apparatus_expect_…1445xx` | Stephen swapped mid-run after a misread forecast; four arms exit 2 (run notes `:426-428`) |
| 2026-11-30 16:33 | identify | **unpowered:** "powered now" (run notes 20261130-3 `:127-130`) |
| 2026-11-29 21:06 | identify ×2 | **unpowered:** "it was not powerd on" (run notes 20261129-6 `:241`, `:321`) |
| 2026-11-29 14:28–14:29 | identify ×2 | **unpowered:** "Stephen powered board 2 on" (run notes 20261129-5 `:56-59`, `:72-73`) |
| 2026-11-28 22:58–23:32 | census ×9 | **unpowered after swaps:** "pwr was off" (run notes 20261129-3 `:49`, `:137`, `:232-233`) |
| 2026-11-27 18:56–18:57 | identify ×4 | **unpowered:** "my bad" (run notes 20261128 `:1648-1656`) |
| 2026-11-27 13:26 | identify | **unpowered**, by the power check that followed (run notes 20261128 `:1459-1466`, `:1569-1572`) |
| 2026-02-26 to 2026-09-05 | about 300 logs | Not read one by one. They come in bursts of whole suite lists failing within minutes (for example 05-24 15:35), the shape of a sweep run against an absent or unpowered board, before the current module. **An inference, marked as one** |

- **The correction.** The crossing-177 episode is the **only** one with a powered board. `PUNCH-LIST.md:927` ("the
  same … on other cards and other days") and revision 1 of this file both implied a pattern that is not there. The
  punch line is the arbiter's to correct.

### 6.2 Hypotheses (H5b restated against card states)

**The evidence against the simple form.** A card holding the line low (cards 22 and 23 silent) and a card silent
with the bus released (card 8) all let the board boot from flash (§5.1). So "a card driving P58 breaks the flash
probe" is contradicted as stated.

| H | Hypothesis | Prediction the analyzer checks |
|---|---|---|
| H5a | **Adapter:** the reset line or serial path is dead while the port enumerates | no reset pulse on the reset line at the download, or no bytes on P63 |
| H5b′ | **One card state corrupts the flash status read in a specific way.** At the ROM's status read ($05) the card is selected (P60 low between flash clocks) and P61, its SCK, is static, so the card's DO is one fixed level. A card level of **1 makes the status `$FF`**: WEL = 1, so the ROM concludes "no SPI memory" and goes to **SD boot on our card** (P60 pulled up by the card), which can take far longer than pnut-term-ts's 4 s handshake. A level of 0 gives `$00`: flash ready, matching the silent cards that booted. **A status with BUSY = 1 and WEL = 0** (the ROM waits on BUSY, P2KB `p2kbArchSpiFlashBoot`) needs the flash itself busy, or a DO that changes during the read, so it is the less likely path | P58 high through the status read; no flash read after it; SD-mode traffic (P61 as clock, P60 as CS) for seconds; nothing on P62 within 4 s |
| H5c | **Supply** | current outside the baseline band; nothing on any pin after reset |
| H5d | **The chip** | reset released, and no ROM activity at all on P58–P61 |
| H5e | **The program's end state** reaches the boot only through H5b′ | recurs after multiblock, not after the control |

**The 0.04 A has three readings:** held in reset, the ROM running at RCFAST, or a ROM shutdown at 20 kHz (P2KB
`p2kbArchBootPatternSelection`, the shutdown clock). The baseline below includes **the P2 held in reset**.

### 6.3 The measurement

**Analyzer** (§1.3): attached at the power-off swap into card 25 and detached at the swap out. It records every
download's reset in the seating.
- A normal download's record is the **baseline boot traffic**. It also serves item 2: the SCK edges with CS low that
  the card sees during the probe and during the flash program.
- A stuck download's record is the **cause**.

**`-u`.** `run_test.sh -u` passes pnut-term-ts's USB-level TX/RX byte dump through (`run_test.sh:324-335`). The tree
documents it as a TX/RX **byte** dump (`DOCs/P2-HAZARD-REGISTER.md:212`; `DOCs/Analysis/EXPORT-SYMPTOM-SET-2026-09-07.md:222`).
pnut-term-ts's source is not in this tree and was not reachable, so whether `-u` shows the DTR toggle is
**unknown**. The analyzer's reset channel covers it either way.

**Baseline currents (attended, in S1, about 5 min):**
- the P2 **held in reset**, if the rig gives a way to hold it, such as a held reset button. Whether it has one is not
  checked here;
- just after power-up;
- during a suite;
- 10 s after `END_SESSION`.

**Recurrence (S2, card 25):**
1. **Rep 1, faithful.** Crossing 177's whole card-25 seating, in its order: identify, F, AU, BS, BH, speed and
   hs_integrity, crc_validation and error_injection, multiblock, then the audit with `-u` straight after (run notes
   `:86-104`; that seating took about 8 min). Every swap is a power cycle, so each seating starts from power-up. The
   resets that build up are those of the seating itself, and rep 1 reproduces them.
2. **Reps 2–6:** multiblock, then the audit with `-u`, straight after.
3. **Control ×3:** identify, then the audit with `-u`.

**On a stop, a ladder.** Stop at the first step that restores downloads. Every step is attended, with Stephen's
hands.

| Step | Action | Restores ⇒ |
|---|---|---|
| L0 | Save the analyzer's record of the failed download's reset, the log, and `pnut-term-ts -n` | — (this record is the cause evidence) |
| L1 | Wait 70 s (beyond the ROM's 60 s serial fallback window), then retry once | **H5b′:** the ROM was in a long SD-boot attempt; the analyzer shows it |
| L2 | Stephen reads the current | (a reading) |
| L3 | Replug the PropPlug's USB, board powered; retry | **H5a** |
| L4 | Only with Stephen's word (§10 Q3): △ ON with the board powered; retry; △ back OFF | H5b′ (boot path) |
| L5 | **The swap's power-off.** The ladder ends there: no extra ON/OFF pair. Crossing 177 already showed that a cycle with card 25 in clears it | — |

**What each result changes:**
- **H5a:** an apparatus note.
- **H5b′:** a user doc note (a card in this state, on the Edge's shared pins, stops flash boot until power is
  cycled). The card state is named from the analyzer's P58 level and FI.
- **H5c:** a supply finding.
- **H5d:** the module is set aside.

**If it does not recur (the expected outcome):** cause is still reached, by the analyzer **staying armed on the edge
pins** for every later visit until release.
- It is attached at each visit's first power-off swap, with the same trigger, so the next stall is captured whichever
  card is seated.
- The entry does not close on non-recurrence. It closes on the captured record, or goes to Stephen with all six reps'
  logs and the baseline boot record.

**Seating estimate** (an **estimate**): 35 min, or 45 with a stop.

---

## 7. Common to every capture

- **Command form:** `./run_test.sh ../diagnostic-tests/SD_bus_transaction_audit.spin2 -D NEIGHBOUR_56 -D <arm>`.
- **Decoding:** `rec_extract.py`, `bus_audit.py` (with C5), and `capture_inventory.py` (with C4).
- **The PSN check** runs before any write.
- **A red ends its program, not the visit** (operating core item 4). A card that goes silent ends its seating at the
  next swap.

---

## 8. Revised bench order

Every seating starts at a power-off swap (R2), which is also its power cycle (R3). Card-killing steps come **last
within each card**.

| Seating | Card | Steps, in order | Attended | Estimate |
|---|---|---|---|---|
| S1 | violet (seated) | power ON; **vehicle default arm** (re-certification, §1.5); OS self-test; FI (cold); identify; FI_LATE; baseline currents (4) | power ON, 4 readings | 20 min |
| S2 | 25 | swap; **analyzer attached at this power-off**; FI (cold); rep 1 (faithful) ending with audit `-u`; reps 2–6; control ×3; RO A1/A2 (the AUDIT-READS reproducer; no margin claim with the probes attached); FI_LATE (after multiblock); on a stop, L0–L4 | swap, analyzer on, the ladder if needed | 35–45 min |
| S3 | 24 | swap; **analyzer detached** (stays connected if the stall was not seen and Stephen keeps it, §6.3); FI; identify; RO A1/A2; OS; audit (control); RO B/C/D; our format if answering; closing identify | swap | 25 min |
| S4 | 22 | swap; FI; identify; ≤ 5 × (format → RO → audit); OS; BS; **AUDIT_HS** (last); FI (silent) | swap | 35–40 min |
| S5 | 8 | swap; FI; identify; our format; FI (after the format); ST Stage 1 (2 if needed); **forced tail last, if ruled** | swap | 25–35 min |
| S6 | 7 | swap; identify; 2 × (format → FI); format → identify → FI; FI_LATE; **at the visit's closing power-off, Stephen sets △ ON** | swap, △ flip at power-off | 20 min |
| next power-up | 7, then 8 | card 7 with △ ON: 2 × (format → FI); **swap with △ back OFF**; card 8: ST read-back (c) first, then its own follow-ons if any | the overnight power-off carries the flip; one swap | 15 min |

- **Totals (estimates):** about 3 h to 3 h 35 min this visit; five swaps; **no power cycle that is not a swap**.
  The next power-up adds about 15 min and one swap.
- **If Stephen wants item 1's read-back (c) in this visit:** one extra swap at the end (card 7 → card 8), with no
  extra cycle, and the △ ON half moves to the next visit's start alone.
- **If Stephen rules the forced tail out:** S5 is about 25 min.

---

## 9. Code to write

Each piece gets a deep and an adversarial audit before any bench run (charter §7.4; `RELEASE-STATUS.md:76-79`).

| ID | What | Where | Notes |
|---|---|---|---|
| C0 | Watcher mode **`WM_STAMP`**: freeze a set time after a stamp the program cog posts | `SD_bus_transaction_audit.spin2` (`watchOnce`, `:1281-1334`) | used by ST's tail; no other mode changes |
| C1 | Arm **`AUDIT_FIRST_INIT`** (FI), and sub-flag **`FI_LATE`** (arms C6's knob, prints its byte log; exports `SD_INCLUDE_TEST_HOOKS`) | the same file | exports `SD_INCLUDE_HEALTH` under this arm only; 200 MHz by its run line |
| C2 | Arm **`AUDIT_READ_ORDER`** (RO): geometry from sectors 0 and P; phases A1/A2/C/D; sub-flag **`READ_ORDER_PROBE_WRITE`** (B: every probe read, then probe 0 and probe 1 written, read back and put back) | the same file | exports nothing beyond the default arm's, so its driver image is the default arm's (`:270-273`); results stored and printed after each freeze |
| C3 | Arm **`AUDIT_STRAND`** (ST): `ST_SECTOR`, the preconditions, attempts 1–3 with FULL, CALIBRATED and FULL windows; sub-flags **`AUDIT_STRAND_READBACK`** (read-only), **`AUDIT_STRAND_REPLAY`** (Stage 2) and **`AUDIT_STRAND_TAIL`** (the forced limb, built only once Stephen allows it) | the same file | exports `SD_INCLUDE_TEST_HOOKS` |
| C3x | **Arm exclusivity:** FI, RO and ST are each exclusive with each other and with `AUDIT_HOOKS` and `AUDIT_HS`, and every sub-flag needs its arm, by `#error` as `:259-268` does. The header's arm list (`:62-85`) and the "what it writes" note (`:90-93`, which ST's `ST_SECTOR` widens) are updated | the same file | — |
| C4 | Scenario rows for FI, FI_LATE, RO-A1/A2/B/C/D, ST-1/2/3/tail and OS, each with its graded answer | `DOCs/Plans/V1.8.0-BUS-AUDIT-SCENARIOS.md` | without them the captures are unmatched |
| C5 | **Required decoder work** in `tools/bus_audit.py`. For every command, find the reply's start bit after the frame and report the byte index and **bit offset** from the host's byte grid; the same for data tokens and the data phase. Flag off-grid. Classify a CMD0 first byte that is a **rise** (low bits, then high, no start bit) apart from an R1. Report the post-read CMD13's R2 on the card's grid | `tools/bus_audit.py`, `tools/capture_inventory.py` | test cases in `tools/test_bus_audit.py`: R1 on the grid at NCR 1 and 8; `$C1 $7F` (a `$05` two bits early, `PUNCH-LIST.md:1642`); the `$3F` rise; a late R1 at byte 20; a block one bit early (`$D52A` for `$AA55`, `:6412`); a token `$03` that is a `$05` off by n bits |
| C6 | **Driver, TEST_HOOKS only:** `setTestInitCmd12Polls(n)`, n ≤ 64, one-shot for the next init. It is read where the bound is set (`micro_sd_fat32_fs.spin2:21481`), with the poll bytes logged in the loop (`:21482-21517`), and a getter for the log, beside `setTestInitCmd12Unheard` (`:9507`). The audit checks that a setter called before `initCardOnly()` reaches the program's first init | `src/micro_sd_fat32_fs.spin2` | **only if §10 Q1 is yes.** It is a driver edit after the frozen pass, so it goes through `FINAL-DRIVER-PASS-PLAN.md` (the held queue). **Sealed digests:** every build exporting `SD_INCLUDE_TEST_HOOKS` (the suites and the vehicle) gets a new binary and digest; shipping builds compile it out and are expected byte-identical, which the seal's rebuild confirms |
| C7 | **Conditional:** the wire inside `SD_RT_crc_validation_tests` (the recorder if its `.lst` end is below `$37F80`, else a one-shot sized to the headroom), triggered before #34's second read | the suite | only if Stage 3 reproduces where Stages 1–2 did not (§2.6) |
| C8 | Arm **`OS_READ_ORDER`** in the one-shot vehicle: init, the read order, `trigger()` before read k, for k = 2 and the failing index | `diagnostic-tests/SD_bus_capture.spin2` | its self-test runs first (§1.5) |
| — | Item 5 | no code | the analyzer, `-u`, `pnut-term-ts -n` and the logs' timestamps |

---

## 10. Questions for the arbiter (each to be put to Stephen where it is his)

1. **C6, the late-R1 hook.** It is a driver change, compiled out of shipping builds, and would sit on the held
   queue.
   - Without it, the late-R1 risk can be closed only by the crossing-177 `$FF`-under-1-s sessions and FI's CMD0
     reading (§3.4).
   - The fallback is `debugRawCommand(12, 0)` (`:8280`; a 100 ms wait, 16 bytes, `getLastCMD12Capture()` `:7506`)
     in an `SD_INCLUDE_INSTRUMENT` + `SD_INCLUDE_DEBUG` build (`:133-136`, `:7998-8417`). That measures the card in
     the transfer state, not the state the init meets.
   - **Recommendation: C6.**
2. **#34's forced-limb tail** (§2.4). This ruling is being put to Stephen. The design is complete either way, and
   the tail and Stage 3 are built and run only if he allows them.
3. **△ with the board powered** (ladder L4). It is a physical act he has not been asked about. The S6 flip is made
   at a power-off.
4. **The analyzer.** Does Stephen agree to attach it at the swap into card 25, and to leave it armed on the edge
   pins for later visits if the stall does not recur (§6.3)? Which pin on the edge carries the reset line, and is
   there a way to hold the P2 in reset for the baseline reading?
5. **`PUNCH-LIST.md:927`** misstates the other no-device episodes (§6.1). The correction is the arbiter's to make.

## 11. Not checked

- **Hardware.** Nothing here has run. The ring figures and windows are arithmetic.
- **The driver's time between bytes at the init clock** is unmeasured (`:7262-7263`). The FI and FI_LATE integrity
  checks catch a window that misses.
- **What `-u` shows of DTR:** the source is not reachable from this tree.
- **The rig hardware:** a reset button; which edge pin carries reset; the analyzer's depth.
- **Hub sizes at HEAD:** the vehicle with HEALTH (FI) or TEST_HOOKS (FI_LATE, ST), and the suite for C7.
- **The ~300 pre-November no-device logs** are classified by their burst shape, not read one by one.

---

## Appendix A — the audit items and where each is answered

| Audit item | Answer |
|---|---|
| B1 the forced limb is not carried through (§0, §2.3, §8, §9 C3, §10) | §2.4 (the tail, its windows, stamps and charter argument, marked "only if ruled"); §0; §8 S5; §9 C0, C3; §10 Q2 |
| B1 Try B order | §2.6 Stage 3: the suite runs last; read-back (c) rides on card 8's next seating; C7 is the wire follow-on |
| B2 freeze after the wrong read | §2.3: FULL freezes after the second read with #34's print gap; A and B both classified |
| B2 a second window on P1 | §2.3 attempt 2, CALIBRATED from attempt 1's stamps |
| B2 the sector, original content, preconditions, uncovered rows, what (c) reads, replay | §2.3 `ST_SECTOR` = 62,333,920; attempt 1 writes no P0; both preconditions; §2.5 rows; (c) reads `ST_SECTOR`; §2.6 Stage 2 replay; Stage 3 follow-on, not "later" |
| B3a C6 not placed; the ring does not fit; wrong location | §3.3 FI_LATE (64 polls, 200 MHz, `WM_FLUSH`, the software byte log); §8 S1, S2, S6; §9 C6 at `:21481`, `:9507` |
| B3b the cold CMD0 `$7F/$3F/$1F` | §3.1; H2g in §3.2; a row in §3.5 |
| B3c off-grid only after format; samples; card 7 | §3.4: card 7, format → FI baseline ×2, an identify between, △ ×2 |
| B3d what closes the late-R1 risk | §3.4 |
| B3e FI margin | §3.3: 200 MHz from the start, dt 1,000 µs, the unmeasured driver gaps named |
| B3f what a positive △ can and cannot separate | §3.4 |
| B4 `AUDIT-READS-FAIL-AFTER-RAW-MODE-PROGRAM` | §4.2: folded in, card 25 as reproducer (S2) |
| B4 the −7 by post-read CMD13 and no-CRC | H-H in §4.3, its row in §4.5 |
| B4 printing the CMD13 response; the tier | §4.4: DEBUG tier (`:7269-7347`), so the wire gives it, not a print |
| B4 store and print after; a window from the phase start | §4.4 A1 (reads 1–6) and A2 |
| B4 H-D in the same visit | §1.2, §4.4 OS, §8 S3 and S4 |
| B4 "C fails, D fails"; the re-mount row | §4.5, both rows rewritten |
| B4 the DEBUG token print | dropped (§4.4) |
| B4 the wedge order; B reads every probe | §4.4 phase B; §4.6 order; cycle budgeted at the swap |
| B4 the silent half | §5.2 H-S1/H-S2; §5.3 `AUDIT_HS` last, then FI |
| B4 tries computed | §5.3 (5 tries; the bound) |
| B4 RO's geometry | §4.4 |
| B5 the other no-device episodes; the :927 mislead | §6.1 table; §10 Q5 |
| B5 H5b contradicted | §6.2 restated as H5b′ with predictions |
| B5 the reset baseline | §6.3 |
| B5 L5 not free | §6.3 L5 = the swap's power-off |
| B5 card 25 ordering | §6.3 rep 1 (every seating starts at power-up; the seating's own resets are replicated) |
| B5 the analyzer | §1.3, §6.3, §8 S2 |
| B5 `-u` | §6.3 (not reachable; the tree documents bytes only) |
| S C5 required | §1.4, §9 C5 with test cases |
| S re-certification | §1.5; §8 S1 first step |
| S C6 after the frozen pass, digests | §9 C6 |
| S arm exclusivity | §9 C3x |
| S ST writes on card 8 | §2.3 media state |
| S citations: `:799`, `:753`; hub figures | §3.1 `:799`; §3.3 `:753`; the header marks hub figures unmeasured at HEAD |
| S C6 heading, Q1/Q4 stale | §9 C6; §10 rewritten |
| S "cold" not pristine | the header |
| S S5's standalone cycle | §8: no non-swap cycle; the △ flip rides on the closing power-off |
