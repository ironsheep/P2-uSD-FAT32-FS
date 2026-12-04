# The five wire items: measurement design (2026-12-02, revision 3.1)

**Status: DESIGN. No code is written, and nothing here is sealed or flipped.** Revision 3.1 answers two audits of
revision 3 (Appendix C). Revision 3 applied Stephen's rulings of 2026-12-02 (the block below; Appendix B maps each to
where it is applied). Revision 2 answered two audits of revision 1 (Appendix A).

> **⛔ Stephen's rulings of 2026-12-02 supersede parts of revision 2, and revision 3 owes them:**
> - **No logic analyzer.** *"On the edge socket, we have (read my lips) zero, no physical means to probe that
>   socket."* §1.3, the analyzer rows of §3 and §6, and S2/S3's attach and detach are void. The instrument is the
>   internal nearest-neighbour bus monitor (`-D NEIGHBOUR_56`) only.
> - **No △ flip before release.** Ladder step L4 is void. *"We're not doing that study prior to release"* is read as
>   covering the whole △ comparison (H2c: S6's closing flip and the card-7 △ ON half at the next power-up).
> - **Card 8 is measured by capturing the wire, not by an added experiment.** *"Instrument reading to capture the
>   wire and understand what's really happening … not some experiment."* §2.4's forcing tail is void. The
>   unchanged `SD_RT_crc_validation_tests` run, the one that killed the card at crossing 177, runs with the monitor
>   recording.
> - Each of item 2's and item 5's paths to cause is re-stated in revision 3 without the analyzer.

**Decided since revision 3 (the arbiter, 2026-12-02):** withdrawing revision 2's ST attempts and replay is right; and
C7's recorder-only additions to the suite still count as the unchanged run.

**What this answers.** Morning-list item 2, decided by Stephen on 2026-12-02: all five unexplained wire items are
measured to cause in this release (`MORNING-LIST-2026-12-02.md` item 2). They are the core of the earliest pointed
bench. The bench's scope is still Stephen's call (morning-list item 3); this file proposes one and decides nothing.

**Rules that bind this design:**
- **R1 — no finding of the burn-down stays open** (Stephen, 2026-12-02).
  - Every item has a path to CAUSE.
  - "Not reproduced" is never the planned end. Each item names the follow-on that still reaches cause, and states
    the outcome expected up front. Where the rulings leave no instrument that can reach cause, the item says so and
    names the ruling its closure needs (items 1 and 5, §2.6 and §6.4).
- **R2 — card swaps and card removal happen only with board power OFF** (`.claude/rig-state:114-116`). No step
  removes a card with the board powered.
- **R3 — power cycles are Stephen's only, never requested on their own, attached to a swap wherever possible.**
- **R4 — no logic analyzer, and nothing probed on the module** (Stephen, 2026-12-02). Nothing on the Edge module can
  be probed: not the socket, not P58–P63, not the reset line.
- **R5 — no △ (flash-switch) flip before release, at a power-off swap too (Stephen, 2026-12-02).** O△ (§3.4) is
  out, and H2c stays unanswered this release. His reasons: *"Very seldom do our users ever flip those switches. They
  generally set them once and leave them alone"*; the driver *"has to handle whatever state they're in when we start
  up"*; and every behaviour we have recorded came at one switch setting, never changed during testing, so the switch
  was never a variable in our data. The driver's off-grid handling does not depend on H2c's answer (§3.4).
- **R6 — every seating's first write follows an identify in that seating** (the PSN check), and the first program
  after power-up is read-only, so a cold reading is cold.
- **Charter §2.1:** the host never breaks the SD spec, and a forgery without its media state is disabled
  (`RELEASE-STATUS.md:64-66`). A forced bad-CRC write is in spec (`:67-70`).
- **Bus capture is always the internal form, `-D NEIGHBOUR_56`** (`:71`), and every run line here carries it.
- **Test code is certified before it runs** (`:78-79`): every piece of code in §9 gets its audit pair first.

**Numbers.** Wall-clock figures are **estimates** unless a log is named. Numbers derived from constants show their
arithmetic. **Driver line numbers are HEAD lines** (`ab71421b`); the working tree carries uncommitted driver fixes
that move them. Hub figures are in §11 and are measured only where a file is named.

**"Cold" means the first program after power-up, not a pristine card.** Before it runs:
- the boot ROM has pulsed P59 and run its flash probe on P58–P61, the card's own pins (P2KB
  `p2kbArchBootPatternSelection`);
- the flash program has run (`* Hi! from FLASH *`, `SD_RT_multiblock_tests_261201-155252.log:13-15`);
- pnut-term-ts has reset the board for the download.

None of this is observable here (§1.3): it all happens before our program, and so before the monitor, runs.

---

## 0. Summary

| # | Item | Expected outcome, stated before the run | Program | Card(s) |
|---|---|---|---|---|
| 1 | `MAX-ENDURANCE-ZERO-READ-AFTER-REFUSED-WRITES` | **Expected to reproduce:** this exact suite run produced it on this card at crossing 177. The punch entry also calls crossings 147, 158 and 159 "the same shape" (`PUNCH-LIST.md:980`); which card and suite each was is not re-read here. Expected cause: the card returns an erased block (its SCR says data = 0 after erase). The wire decides ours (H1, H4, H7) against the card's; the read-back after a power cycle decides lost against transient | the **unchanged `SD_RT_crc_validation_tests`**, recording (C7), one window per run: the zero read, then the read in which the card went silent, then the refused writes; and the **read-back arm** (§2) | 8 |
| 2 | `INIT-CMD12-…` "unexplained" note and the late-R1 risk | The cold `$00` is the SD-mode line. The cold first-CMD0 bytes `$7F/$3F/$1F` are the card's output switching on mid-byte. The off-grid reply after our format is a state the format leaves. **No card answers after byte 17.** Whether boot-time traffic adds to the format's state (H2c) **cannot be measured this release** unless Stephen allows O△ (§3.4) | arms **FI** and **FI_LATE** (C6) (§3) | every seating; card 7 for the format comparison |
| 3 | `CLOUDISK-1680-UNDEFINED-DATA-RESPONSE-AND-AUDIT-READS` | `$03` is the card's answer on the asdfg wedge (write #2 of a pair), and the reads after it fail in the card | arm **RO** before and after the format; the format itself recorded (arm **FP**, the formatter's real capacity check); one-shot **OS** (§4) | 24 |
| 4 | `CARD-22-READS-FAIL-AFTER-A-GOOD-FORMAT-THEN-SILENT`, plus the open `AUDIT-READS-FAIL-AFTER-RAW-MODE-PROGRAM` | The host's receive misframes the block by whole bits (crossing 85 saw sector 0 one bit early). The silence is a card fault after CMD6 | **RO** with bounded tries, **OS**, then the existing `AUDIT_HS` arm and **FI** on the silent card (§5) | 22; 25 |
| 5 | `BOARD-STOPPED-ANSWERING-DOWNLOADS-AFTER-CARD-25-MULTIBLOCK` | **Does not recur in the visit** (one occurrence among every download on this module). If it does not recur, **no instrument we have reaches cause**, and its closure needs Stephen's ruling (§6.4). If it recurs, host-side steps separate some hypotheses and not others (§6.3) | host side only: the `pnut-term-ts -n` record, the ladder L0, L2, L3 and L5, current readings (§6) | 25 |

**Visit (§8):** seven seatings (violet, 25, 24, 22, 8, 7, 8 again), six swaps, and **no power cycle that is not a
swap**. Card 8's read-back after a power cycle is in the visit, at its second seating. One step rides on the next
power-up, with no extra cycle and no swap: card 8's third run. An estimated **3 h 25 min to 3 h 55 min**. O△, if
allowed, adds two swaps and about 16 min across the closing power-off and the next power-up.

---

## 1. The instruments

### 1.1 The recorder (`BUS_RECORDER`; the vehicle `diagnostic-tests/SD_bus_transaction_audit.spin2`)

- **Sampling and span.**
  - One sample per 2 sysclks (`isp_bus_monitor.spin2:487`).
  - A ring of 3,840 × 64 = 245,760 bytes, one sample each, at `$40000..$7BFFF` (`:513-515`): **1.536 ms of ring at
    320 MHz, 2.458 ms at 200 MHz** (arithmetic).
  - Resolution: 6.25 ns at 320 MHz, about 7 samples per bit at hp 7.
- **Segments.** It records only while the bus is active. A segment opens on a CS or SCK edge and closes after
  `REC_QUIET_CLKS` of quiet (`:498`). `MON_CLKFREQ` is 320 MHz in every build here (`:352-354`; neither the vehicle nor
  the suite overrides it), so `REC_QUIET_CLKS` = 160,000 sysclks: **500 µs at 320 MHz, 800 µs at 200 MHz**.
- **What a window can actually hold.** A closed segment leaves `REC_QUIET_CLKS / 2` = 80,000 bytes of idle ahead of the
  write position, so the ring holds 245,760 − 80,000 = **165,760 bytes of the most recent activity**, however many
  segments it spans (`:171-174`, `:490-492`). Each closed segment also costs up to `REC_MARGIN` (128 bytes) rounded up to
  64 (`:499`, `:145-149`). Every window below is planned on **165,760 bytes: 1.036 ms at 320 MHz, 1.658 ms at
  200 MHz** (arithmetic: 165,760 × 2 / sysclk).
- **The freeze is the trigger, and it sits after the event.** The ring then holds the newest span of activity.
  - The vehicle's watcher (`watchOnce`, `SD_bus_transaction_audit.spin2:1281-1334`) offers `WM_TIME` (counted from a
    start stamp the program posts in `wGo`), `WM_FLUSH`, `WM_NTH` and `WM_LONG`; or the program cog freezes as the
    call returns (FULL).
  - A freeze "a set time after a stamp" is `WM_TIME` with `wGo` set at the stamp, so revision 3's `WM_STAMP` is not a
    new mode and is dropped. The one new mode is FP's `WM_DIAG_SECTOR` (§4.4, C0).
- **Cogs.** The recorder runs on cog 7 (`:307`). The vehicle's map: observer cog 0, program cog 1, worker cog 2,
  watcher cog 3 (`SD_bus_transaction_audit.spin2:132-134`). The debug receive pin is P54 (`:136-137`).
- **Hub.** The program must end below `REC_NOTE` = `$37F80` = 229,248 (`isp_bus_monitor.spin2:519-522`). The vehicle
  checks its own extent against `GUARD_BASE = $3_0000` at run time (`SD_bus_transaction_audit.spin2:160`, `:585-590`).
- **What cannot carry it.** The shipped audit cannot: its cog-0 stack starts at `$5_4668`, inside the ring
  (`SD_FAT32_audit_261201-162738.log:20`). The suite can, by arithmetic (§11).

### 1.2 The one-shot (`diagnostic-tests/SD_bus_capture.spin2`)

- **Sampling and span.** One sample per sysclk (`isp_bus_monitor.spin2:322`) into `CAP_BUF_BYTES = 229_376`
  (`SD_bus_capture.spin2:2170`). That is 717 µs at 320 MHz, at **3.125 ns resolution**, 14 samples per bit at hp 7. It
  is a one-shot window, so it has no quiet tail.
- **Events.** At most `EVENT_MAX = 20_480` (`isp_bus_monitor.spin2:332`). One 512-byte read is about 12,600 events
  (about 525 bytes: 8,400 SCK transitions plus up to 4,200 MISO transitions; arithmetic), so **one read per
  capture**.
- **Trigger.** The trigger is `trigger()` from the caller, just before the read under study.
- **Its role.** It is the **framing instrument** for H-D (§4–5): it shows a failing read's block on the card's own bit
  grid beside the bytes the driver kept. It is also C7's fallback form if the suite cannot carry the recorder (§9).

### 1.3 What no instrument here sees

- **Nothing on the module can be probed** (R4). The monitor is the only bus instrument, and it records only inside a
  program of ours that has booted, from its launch to its freeze.
- **So these are not observable at all, this release:**
  - the boot ROM's P59 pulse, its flash probe on P58–P61 and its status read;
  - the flash program's traffic;
  - the reset line, and the serial lines P62/P63;
  - any traffic of a download that does not boot (item 5).
- **What the host side does see:** the download log and its timestamps; `pnut-term-ts -n`, which lists whether the
  PropPlug enumerates and does **not** prove the board has power or that its reset and serial paths work
  (`archive/SOCKET-SHMOO-RUN-NOTES-20261107.md:29166`); and Stephen's current readings.
- **Where this costs a path to cause:** item 2's H2c (§3.4) and item 5 (§6). Each says what stays unanswered.

### 1.4 The decode chain

- `tools/rec_extract.py` splits the transcript at each `REC CAPTURE` line and reads the `REC META` and `REC RING`
  blocks after it (the vehicle's `dumpCapture()`, `SD_bus_transaction_audit.spin2:1210-1233`, and its header
  `:95-106`).
- `tools/bus_audit.py` decodes it. Its tier 1 checks whole bytes (`tools/test_bus_audit.py:1-31`).
- `tools/capture_inventory.py` grades every capture against `DOCs/Plans/V1.8.0-BUS-AUDIT-SCENARIOS.md`, and lists a
  row that is not there as unmatched, ungraded (`capture_inventory.py:1-75`).
- **`bus_audit.py` has no off-grid or R1 bit-offset analysis.** A grep for off-grid, bit offset and misframe finds
  only the O2 whole-byte checks (`bus_audit.py:903-922`). So decoder work C5 is **required**, not optional (§9).

### 1.5 The vehicle must be re-certified before it is trusted

- **The warning.** The nearest-neighbour form must be re-certified before use (`PUNCH-LIST.md:2700-2702`, Stephen
  2026-09-12). The one-shot vehicle's header still says `NEIGHBOUR_56` "not yet certified".
- **The module is new.** Every recorder run so far was before it (`SD_bus_transaction_audit_2611{17,18}-*.log`).
- **So S1's first write** is the changed vehicle's **default arm** on violet, after FI and identify (R6). It is a
  known-answer run: its `REC ANSWER` lines carry known CRC-16s (`:101`). It is graded by `capture_inventory.py` against
  the last certified grading, and its last run took 3 min 47 s (`SD_bus_transaction_audit_261118-113405.log`, 11:30:18
  to 11:34:05).
- **This re-run also proves the new arms did not change the default arm's behaviour.**
- **The one-shot gets its own self-test** before its first use. Its reducer self-test (`analysisSelfTest()`) runs at
  the start of every capture download, ahead of the OS limb, and a failure ends the run before any capture. Its export
  path is certified once in S1 by the no-card arm `-D CERT_EXPORT`, checked on the host by
  `diagnostic-tests/cert_cap_export.py`.
- **The suite's recording build (C7) has no known-answer run of its own.** Its captures are trusted on the vehicle's
  re-certification (the same monitor object and flags), and each capture's integrity check (§2.3) counts the frames
  it must hold.

---

## 2. Item 1 — card 8, the zero read after refused writes

### 2.1 What is known

- **The sequence.** crc_validation #34 (`SD_RT_crc_validation_tests.spin2:2427-2482`) runs these steps back to back
  on one sector:
  1. `setTestForceWriteError(3)`, then a write of the refused block R, pattern position `POS_STRAND_REFUSED` = 7,168
     (−5) (`:2434-2436`, `:281`);
  2. a write of P1, pattern position `POS_STRAND_BLOCK` = 7,680 (0) (`:2440-2441`, `:282`);
  3. the **first read** (status 0, its data never checked) (`:2446`);
  4. a `noteValues5` print (`:2448`);
  5. the **second read**, whose data are the zeros (`:2452-2456`);
  6. the forced limb: `setTestInvalidateCaches()`, `setTestForceTokenTimeout()`, the forced read, then the read after
     it (`:2458-2481`).
- **The log.**
  - The test started at 13.304 and the print came at 13.309 (`SD_RT_crc_validation_tests_261201-164854.log:290-291`).
  - The mismatch was reported at 13.310 (`:292`): got `$00`, expected `$AE`, nonce `$6393_91D8`, start position 7,680.
  - The whole sequence up to the second read took **about 6 ms**.
  - The forced limb followed and ran to 13.621 (`:296`): forced read −1 (`E_TIMEOUT`, as the hook intends), CMD12
    stops 1, stop R1 0, read after −1 (`E_TIMEOUT`, `micro_sd_fat32_fs.spin2:519`).
  - The poison was left in the buffer (`$51`, the complement of `$AE`, `:300`).
  - The card was silent from #35 on (`archive/SOCKET-SHMOO-RUN-NOTES-20261201-6.md:282-294`). A power cycle with the
    card in brought it back (`:295-297`).
- **Crossing 177's card-8 order before the suite** (run notes `:241-258`): identify, our format, identify, audit,
  standard benchmark, the 8W block (`tools/logs/c177_8W.log`), then the 8T block, whose first suite was
  crc_validation.
- **The sector** was LBA **62,333,920**, the volume's last cluster, the suite's scratch region (log `:102`).
- **What the hook puts on the wire.** It XORs the data CRC-16 with `$FFFF` on each attempt
  (`micro_sd_fat32_fs.spin2:23327-23335`). After a refusal the driver waits out the busy (`:24326`) and re-sends only
  after a successful wait (`:23376-23434`). The forced limb's hook makes the driver read `$FF` in place of each token
  byte (`:21876-21877`); the card's own traffic is real: a CMD17, its block, idle clocks, then a CMD12.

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
| H8 | The card went silent at or after the forced limb's CMD12 | card, unless the wire shows our frame wrong |

### 2.3 The program: the unchanged suite, recording (C7)

`./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2 -D NEIGHBOUR_56 -D WIRE_34 -D <window> -t <s>`,
320 MHz, the suite's own clock (`:153-169`). The `-t` covers the dump (§9 C7).

- **What the recording build adds, under `WIRE_34` only** (C7 gives the code-level detail):
  - the recorder on cog 7, armed and triggered once at the start of `runSuiteBody()`;
  - for W0 and W2, a watcher on cog 3, registered with the framework's helper-cog accounting;
  - one stamp post inside #34, a hub write that puts nothing on the bus;
  - for W2, one software line after the read after returns (below), hub reads only;
  - after the closing test: the freeze if none came, the recorder's reclaim, the watcher's stop, and the ring's dump.

  The tests, their calls, their order and their bus traffic are crossing 177's. The default build is unchanged, and
  the seal's rebuild confirms it byte-identical.
- **One window per run.** One freeze fills the ring, and a dump between #34's steps would add prints that change its
  timing. Each run carries one window, dumped at the run's end. The windows, in priority order, each planned on
  1.036 ms of ring (§1.1):

| Window | `-D` | Stamp posted | Freeze | What the ring then holds |
|---|---|---|---|---|
| **W1, the zero read** | `W34_ZERO` | — | by the suite cog itself, as the second read returns (after `:2452`), with `mon.freeze()` | read B whole: CMD17, R1, token, data, CRC and the post-read CMD13, about 0.25 ms (an **estimate**). The `noteValues5` gap (about 1 ms at 2 Mbaud) is quiet, closes the segment and is not stored. Before it: read A whole (about 0.25 ms), then about 0.54 ms of what precedes read A, the tail of P1's busy |
| **W2, where the card went silent** | `W34_SILENT` | just before the read after the forced read (`:2472`) | `WM_TIME`, 500 µs after the stamp | the read after's CMD17, its R1 and about 0.45 ms of its token wait. Before it, about 0.54 ms of the forced read's end: its last token-wait polls, the CMD12, its R1 and busy release |
| **W0, the refused writes** | `W34_REFUSED` | just before P1's write (`:2441`, after the fill at `:2440`) | `WM_TIME`, 400 µs after the stamp | P1's CMD24 frame, data, data response and start of busy (P1's data phase is about 190 µs at 22.86 MHz; arithmetic). Before it, about 0.64 ms of the refused write's end: its last attempt's data response and busy release |

- **If a watcher window has not come when its call returns** (the read after delivered in under 500 µs, or P1's
  write finished in under 400 µs), the suite cog freezes at once as the call returns, and the reading names the
  caller as the freezer. The ring then holds the whole call.
- **What W2 can conclude, and what closes its gap.** The read after's token wait runs up to 100 ms
  (`card_read_timeout_ms`, `micro_sd_fat32_fs.spin2:26135`). W2 sees only its first ~0.45 ms, so the absence of a token
  in W2 does not by itself say the card died at the CMD12. Two records close the gap:
  - **the software line** the recording build prints straight after the read after returns: its status,
    `getTestNoAnswer()` (`:8724`; read at once, because the next command clears it) and the CMD12 stop-count delta
    (`getTestCmd12StopCount()`, `:9114`). No R1 at all sets the no-answer mark. An R1 with no token in 100 ms is
    stopped with a CMD12, so the stop count moves. A token with a bad block returns `E_CRC_ERROR`;
  - **the suite's own line** for the forced read (`:2474`): its stop R1.

  "Died at the CMD12" is concluded only from an abnormal CMD12 exchange on the wire (§2.5). A normal CMD12 followed by
  a silent read after reads as "silent after a normal CMD12", and the software line says which kind of silence.
- **Integrity criterion, per window.** The decoded ring holds these, or the capture is *incomplete*, gives no reading,
  and its window is repeated at the next run:
  - W1: two CMD17 frames with argument 62,333,920;
  - W2: the CMD12 frame `$4C 00 00 00 00 xx` and a CMD17 after it. If only the CMD17 is held (a CMD12 busy longer than
    the span), the read after's part is read, and the next reproduction runs **W2b**: the suite cog freezes at once
    as the forced read returns, which holds the CMD12, its R1 and its busy release;
  - W0: a CMD24 frame.
- **If a window's stamp is never posted** (#34 is NOT RUN because `bScratchOk` is false, or the run ends early), the
  closing code freezes the recorder, prints `REC CAPTURE … win=NOT_REACHED` with `ring_dump=0`, and dumps nothing.
  `capture_inventory.py` grades that as "window not reached" (C4), with no reading. The run is then not a
  reproduction attempt.
- **Order of windows across runs.** W1 runs first. Each run that reproduces moves the next run to the next window; a
  run that does not reproduce keeps its window (§2.6). Card 8 likely dies in each reproduction, as at crossing 177,
  so each run needs its own power-up, and each rides on a swap or the visit's closing power-off (§8).
- **If the suite cannot carry the recorder** (its run-time extent check, C7), the same three points carry the one-shot
  form, sized to the headroom (500,600 − OBJ − VAR, from the `.lst`), with `trigger()` at the stamp. It holds one
  transaction: read B for W1, the read after for W2, P1's write for W0.
- **Media state.** The suite writes only its scratch region, as at crossing 177. Our format precedes each run, as in
  crossing 177's order (§2.7).

### 2.4 The read-back arm (`AUDIT_STRAND_READBACK`)

- **What it is.** A read-only vehicle arm. It is the first program after FI in the seating that follows a
  reproduction (§8). It writes nothing.
- **The sector.** It locates the suite's scratch sector as the suite does (its scratch region, log `:102`) and prints
  it, with the card's CID.
- **What may be in that sector: every block the suite writes there, in run order** (`SD_RT_crc_validation_tests.spin2`,
  the positions at `:276-283`; the order from the crossing-177 log):

| Test (log line) | Writes to the scratch sector | Pattern position | Stays only if |
|---|---|---|---|
| #5 (`:104`) | the counter test's write (`:1049-1051`) | 6,656 | nothing later lands |
| #14 (`:167`) | the sent-CRC single write (`:1379-1381`); then the multi-block write's first block (`:1393-1396`; its second block goes to the next sector) | 5,120; then 5,632 | nothing later lands |
| #30 (`:267`) | the seed (`:2149-2150`); the refused-every-time write, refused (`:2153-2156`); the write refused once and re-sent (`:2173-2174`) | 1,024; 1,536 refused; **1,536 stored** | **this is the content before #34**: its read-back verified it at 12.797 (`:269`). #31–#33 only read |
| #34 (`:290`) | R, refused every attempt (`:2434-2436`); P1 (`:2440-2441`) | 7,168 refused; 7,680 | — |
| #35 (`:307`) | the busy-check write (`:2523-2525`) | 8,192 | the card survived #34 |

- **The classes.** It reads the sector once and prints its first 16 bytes and CRC-16. It classifies the block as the
  suite's pattern, all `$00`, all `$FF`, or other. **Corrected at the code's deep audit (2026-12-02): the block cannot
  name its own position.** Moving the position adds one constant to every byte, and the nonce's low byte absorbs it, so a
  pattern block matches at all eight positions, each under a nonce of its own. The arm therefore prints, for each of the
  eight positions (6,656, 5,120, 5,632, 1,024, 1,536, 7,168, 7,680, 8,192), the nonce that position implies (the
  pattern's definition, `isp_rt_utilities.spin2:2041-2044`). The position is the one whose nonce equals the run's, which
  the run's mismatch line prints (log `:292`). Two positions cannot give the same nonce: the shift at position 512k is
  202k mod 256, distinct for the eight k (2, 3, 10, 11, 13, 14, 15, 16). A block left by another run is still classed as the
  pattern, but none of its eight nonces equals the run's, except by a 32-bit coincidence. **No read is added to the run itself**: the classes are a baseline from the
  suite's code, not from a pre-read.
- **What it can and cannot read.** It reads #34's outcome only if #35's write never landed, as at crossing 177. If
  the card survived #34, the sector holds #35's block (8,192), and the reading comes from the forced limb's own check of
  the sector (`SD_RT_crc_validation_tests.spin2:2481`) and the wire.

### 2.5 Criteria, written before the run

**Rows decided by the data** (read A and read B from W1's ring, as the wire carried them and classified against the
table in §2.4; (c) from the read-back):

| Read A (wire) | Read B (wire) | The forced limb's read after | (c) after power cycle | Reading | Changes |
|---|---|---|---|---|---|
| P1 (7,680) | P1 | — | — | not reproduced this run | §2.6 |
| any | zeros, valid token and CRC `$0000` | — | zeros | **H3, write lost** | card classification; user doc note; a driver post-refusal verify is put to Stephen |
| any | zeros | — | P1 | **H5, a read-path fault cleared by a power cycle** | classification; doc |
| any | zeros | P1 | — | **H5, cleared inside the session** | classification; doc |
| P1 | zeros | — | — | H5 inside one session: good, then zeros | as H5 |
| #30's block (1,536) | 1,536 | — | 1,536 | **H2, not stored** | as H3 |
| R (7,168) | any | — | — | **H6, a refused block stored** | classification |
| — | — | — | R | **H6** | classification |
| another pattern of §2.4 | — | — | — | an earlier block resurfaced: a card mapping fault, not a class above | classification; the wire's CMD17 argument rules out H7 first |
| other | other | — | — | not a class: the wire decides H1 against a card answer | per the wire |

No re-init read of #34's sector comes between the run and (c) in the unchanged suite, so "cleared by a re-init" cannot
be told apart from "cleared by a power cycle".

**Rows decided by the wire and the software line:**

| Window | Observation | Reading | Changes |
|---|---|---|---|
| W1 | MISO on the bit grid carries P1 while the driver returned zeros (the mismatch line) | **H1, ours** | driver fix (held queue) |
| W1, W0 | A frame starts while MISO is held low | **H4, ours** | driver fix (held) |
| W1, W0 | A CMD17 or CMD24 argument is not the scratch sector | **H7, ours** | driver fix (held) |
| W0 | P1 draws `$05` and has no busy after it | supports H2/H3 | as H3 |
| W2 or W2b | The CMD12's R1 is not a clean R1, or its busy release is abnormal (long low, off-grid) | **H8: the CMD12 left the card mid-state** | classification; whether the driver's stop path should differ on this card is put to Stephen |
| W2 + software line | A normal CMD12; the read after's CMD17 draws no R1; the no-answer mark is set | **H8: silent after a normal CMD12, before the read after** | classification |
| W2 + software line | A normal CMD12; the read after draws R1 `$00`; no token in W2; the stop count moved | **H8: the card took the read and never sent its block** | classification |
| W2 + software line | A token came and the status is `E_CRC_ERROR` | the card sent a damaged block, not silence | classification; the block is read from the wire if W2 holds it |

### 2.6 If the run does not reproduce (R1)

- **The follow-on is the same run again**, still with W1, at card 8's next seating: S7, then the next power-up (§8).
  Each run is a reproduction attempt on the real path, and a run that does not reproduce still gives a clean W1
  capture of the same path, the baseline for the one that does.
- **Revision 2's reconstructions are withdrawn** (decided): the ST attempts and the replay of #1–#33.
- **Where the ruled method ends.** If three runs (S5, S7 and the next power-up) do not reproduce, the ruled method
  has no further step, and the item cannot be taken to cause by it. It then goes to Stephen with the three runs'
  captures, and its closure needs his ruling (§10 Q2).
- **Expected:** S5's run reproduces, because crossing 177's run of the same suite did.

### 2.7 Seatings

- **S5 (first seating):** FI (cold), identify, our format, FI (after the format; item 2's off-grid sample, in the
  place of crossing 177's identify after the format), audit, standard benchmark, the 8W block, then the suite with
  **W1**. The suite comes last on the card, because it may end the card.
- **S7 (second seating, after card 7):** FI (cold; it also shows whether the card came back), **the read-back arm** if
  S5 reproduced, identify, then crossing 177's order again with the suite and its next window (W2 if S5 reproduced,
  else W1).
- **Next power-up (card 8 still seated):** FI (cold), the read-back arm if S7 reproduced, identify, then the order
  again with the next window.
- Estimate (an **estimate**): 20–25 min a seating. Crossing 177's order from the identify to the suite took about
  5 min (run notes `:241-258`; logs `…164402` to `…164854`); the dump's length is unmeasured.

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
- **The off-grid record is already built.** `INIT_CMD12_OFF_GRID` (`:811`) is set in `diag_init_cmd12_r1`, with the
  last byte passed over and their count, when the CMD12's reply starts off the byte grid (`:20919`).
  `getInitCmdReplies()` returns it (`:7257`, working-tree numbering; HEAD's is near `:7219`), and crossing 177's
  identify printed it: "CMD12 off the byte grid (1 byte(s) passed over, last $C1; then $7F taken)" (run notes
  `:247-250`). So `INIT-CMD12-R1-RECORDS-THE-MISFRAMED-BYTE` is built in the driver, and `FINAL-DRIVER-PASS-PLAN.md:45`
  (I2, "held since crossing 159") is stale (§10 Q6).
- **The readings at crossing 177.** They were taken **with the old 1 s wait**: crossing 177 ran before `4fe3d04a`.
  - **Cold, CMD12** reads `$00`, except `$FF` on card 33 and violet.
  - **Cold, first CMD0** reads **`$7F`, `$3F` or `$1F`, then `$01` on the second try**:
    - card 25 (run notes `:88`), card 8 (`:243`), card 24 (`:182`), card 22 (`:303`) and card 7 (`:334`);
    - violet and card 33 answer `$01` at once (`:388`).
  - **Off-grid only after OUR format:**
    - card 8, at the identify straight after F (`:247-250`);
    - card 7, at its closing identify after F (`:341`);
    - the SanDisk Ultra and the MAX Endurance "from step 2 on" at crossings 158–159 (`PUNCH-LIST.md:1710-1727`).
    - The bytes are `$C1 $7F`: a `$05` starting two bits late against the host's byte grid (`:1722-1723`; the
      punch entry's "two bits early" named the host's grid relative to the card's; the decoder's rule is that
      positive is late).
  - **Warm:** `$05` on 25, 33 and 32; `$01` on 24; `$FF` on 17 (after LA) and violet.
- **What a `$FF` under the 1 s wait means.** No reply in 1 s, about 50,000 bytes. Those sessions had **no late reply
  at all**. The `$05`/`$01` replies came at an unknown byte, which may have been after 17.

### 3.2 Hypotheses and their signatures (CMD12 window, then CMD0)

| H | State at our first contact | Signature |
|---|---|---|
| H2a | SD bus mode (cold) | MISO flat through the 17 polls (low on most cards, high on violet and 33); `getLastInitProbe()` gives the level |
| **H2g** | the card switches to SPI mode at CMD0 and its DO **turns on mid-byte** | **On the wire (FI's window holds try 1 only):** CMD0 try 1's MISO low, then rising inside the first poll byte (`$7F`/`$3F`/`$1F` = 1, 2 or 3 low bits, then high), with no R1 start bit after it in that exchange. **In software:** try 2's reply `$01` in `getInitCmdReplies()`'s replies word (as `$FFFF_013F` at crossing 177, run notes `:243`) |
| H2b | SPI mode, idle | an on-grid R1 (`$05` or `$01`); its byte index is the card's NCR |
| H2c | SPI mode, misframed by SCK edges taken with CS low before our first frame (the boot ROM's flash probe, the flash program) | an R1 off the grid, or no reply. **The edges themselves are not observable** (§1.3), and the △ comparison that would remove them is out unless Stephen allows O△ (R5). Without it, H2c is not separable from H2h (§3.4) |
| **H2h** | SPI mode, **left misframed or mid-command by our format's last traffic** | off-grid on the first init after a format, absent after an identify between them. **Desk audit, 2026-12-02: weakened.** Every format ends in `stop()`'s hand-back (`do_release_card()`): busy wait with CS low, CMD0 judged `$01`, 16 clocks with CS high, pins released. That is the same ending as the identify program, so the bus and command state after a format equals the state after an identify. The recorded bytes `$C1 $7F` decode to `$05 $FF` 2 bits early: `$05` is an *idle* card's answer to CMD12, so the card was idle, as the hand-back left it. What differs is only the reply's bit timing. Inferred, untested: card-internal work after the format's heavy writing (H2i) |
| H2i | SPI mode, idle, **the card's reply timing shifted by internal work after heavy writing** (inferred from the H2h audit) | off-grid after a format, absent after enough time plus an init; the identify-between run (§3.4) cannot separate it from H2h |
| H2d | SPI mode, streaming | data before and through the frame |
| H2e | SPI mode, busy | MISO held low; CMD0 `$00`; the busy wait runs |
| H2f | **answers after byte 17** | FI: all 17 polls `$FF`. FI_LATE: a reply at byte 18–64 in the driver's own byte log and on the wire |

### 3.3 The programs

- **FI** (`-D NEIGHBOUR_56 -D AUDIT_FIRST_INIT -D SD_TEST_CLK_200`, **200 MHz from the start**, `:114-115`). It captures
  **the program's own first init**. The vehicle's existing INIT captures are warm: an init after the program's own
  `stop()` (`:753`, `:852-858`).
  - The recorder and watcher are armed **before** `setup()`'s `initCardOnly()` (`:615`).
  - **Window:** `WM_NTH`, N = 1, dt = **600 µs**, planned on 1.658 ms of ring (§1.1).
    - CMD0 try 1's first 0.6 ms: a CS-high `$FF`, the preselect, the frame and the R1 at NCR ≤ 8, so ≤ 16 bytes,
      0.32 ms on the wire, leaving 0.28 ms for driver gaps (88%; arithmetic).
    - Before it, 1.058 ms of the CMD12 segment's end: the 10 dummies, the CMD12 frame, 17 polls and the trailing `$FF`,
      34 bytes, 0.68 ms on the wire, leaving 0.378 ms for the unmeasured driver gaps (56%; arithmetic).
    - **The window holds try 1 only.** Try 2 comes 10 ms later; its reply is read from the software record (H2g).
  - **Integrity criterion:** the decoded ring holds the CMD12 frame `$4C 00 00 00 00 xx` and CMD0's frame. If not,
    the capture is *incomplete* (no reading), and the next sample uses `WM_FLUSH` plus a separate `WM_NTH`.
  - The arm prints `getInitCmdReplies()`, `getInitCmd12Us()` and `getLastInitProbe()`.
  - **It exports `SD_INCLUDE_HEALTH`, and that is a stated exception to the vehicle's rule** (`:83-85`, which keeps
    HEALTH out because it adds statements to the paths being timed). Those three getters are HEALTH-tier (`:7225-7306`,
    working-tree numbering). The identify utility, which made every crossing-177 reading FI is compared with, exports
    HEALTH too (`src/UTILS/SD_card_identify.spin2`). FI's capture is the init as that driver image runs it. Its
    timing is compared with the identify's, never with the default arm's. The header records the exception (C3x).
- **FI_LATE** (`-D NEIGHBOUR_56 -D AUDIT_FIRST_INIT -D FI_LATE -D SD_TEST_CLK_200`). It **needs C6** (§9; §10 Q1).
  - Before the first init it arms `setTestInitCmd12Polls(64)`. The init's CMD12 then polls 64 bytes, not 17.
    This is in spec: a host may poll longer, and the pre-`4fe3d04a` driver polled for up to 1 s.
  - The driver's own receive logs every poll byte into a 64-byte array under TEST_HOOKS, read with a new getter.
  - **Window:** `WM_FLUSH`, the freeze at the close of the CMD12 segment, planned on 1.658 ms. It must hold the CMD12
    frame, 64 polls and the trailing `$FF`: 71 bytes, 1.42 ms on the wire. That leaves 0.238 ms for driver gaps, a
    **16.8% margin** (about 3.4 µs per byte; arithmetic). Revision 3's 75% did not count the quiet tail.
    **Correction (crossing 179 reading, §1b):** the window may not hold the frame when the wait runs its full length,
    64 or 48: the quiet tail the window waits for is recorded into the ring and takes its space, and a byte of the
    wait takes longer on the wire than assumed here. Whether it did is decided per capture by the grader, from the
    ring's proven overwrite and the capture's byte time. Where the frame is not held, the reading is the driver's
    byte log (`REC INIT LOG`), not the frame.
  - **Fallback if the CMD12 frame falls out** (the integrity check fails): a second FI_LATE run with
    `setTestInitCmd12Polls(48)`. It must hold 55 bytes, 1.10 ms, which leaves a 51% margin; polls 49–64 are then
    covered by the software log only. **Correction (same reading):** this run is not a remedy; the 48-poll wait
    outlasts the ring too, so a full-length wait leaves the frame outside either way, and the byte log is the
    reading (`DOCs/Analysis/CROSSING-179-READING-2026-12-04.md` §1b).
  - The software log covers all 64 bytes whatever the wire holds.
- **Samples.** Each state is sampled **twice**. A comparison is made only after a baseline shows the state
  reproduces.

### 3.4 The comparisons

- **The format state (H2h), on card 7.** Card 7 is all-green and formattable. It is chosen in place of card 8,
  whose seating may end it.
  - Baseline: our format, then FI; twice. Off-grid both times shows the state reproduces.
  - Then our format, identify, then FI: does an init between them clear it?
  - Card 8's own FI after its format (§2.7) is a third sample on a second card.
- **What this settles without △, and what it cannot.**
  - Every FI after a format follows a download, so boot-time traffic always lies between the format and the FI.
    The identify between them adds a second download, and so a second pass of the same boot traffic, on a card that
    is also in SPI mode.
  - **Settled:** whether the format's state reproduces (the baseline); whether an init clears it (the identify
    between); its exact bit offset and the byte it starts at (FI's ring, with C5); and whether a reply ever comes
    after byte 17 right after a format (FI_LATE after a format, S6).
  - **Settled in part:** if format → identify → FI is clean, boot traffic acting alone on an SPI-mode card does not
    produce the off-grid reply, because that FI was also preceded by boot traffic. The format's state is then
    necessary (H2h).
  - **Not settled without O△:** whether H2h alone produces it, or H2h needs boot traffic on top (H2c on top of H2h).
    Both predict off-grid at FI after a format, and both predict that an identify between clears it. The driver's
    handling and its off-grid record (§3.1) do not depend on the answer, because the off-grid byte is read the same
    way whichever cause leaves it. §10 Q4 names a comparison that could separate them without △.
- **O△, a ready optional step, run ONLY if Stephen allows a flip at a power-off swap** (R5):
  - The P59 pull-up switch selects serial-only boot (P2KB `p2kbArchBootPatternSelection`). △ ON still pulses P59 at
    every reset, a level on MOSI with no SCK edge, but removes both the ROM's flash probe and the flash program.
  - **Where it runs:** at the visit's closing power-off, Stephen swaps card 8 → card 7 and sets △ ON. At the next
    power-up, card 7 runs 2 × (format → FI) with △ ON. Then the power-off swap card 7 → card 8 sets △ back OFF, and
    card 8's run follows. That is two swaps and no cycle that is not a swap.
  - **What it can separate:** off-grid gone with △ ON means boot traffic matters (H2c on top of H2h), though not which
    of the two sources. Off-grid still present means H2h alone.
  - **Not planned and not counted** in §8 unless allowed.
- **The late-R1 risk: what closes it.**
  - It is **not** closed by cards that answer within 17 bytes. That shows only that the card answered early in the
    states sampled.
  - **FI_LATE samples these states:** cold (S3, card 24); after an identify (S1, violet); after another program (S2,
    card 25, after RO); right after a format (S6, card 7). Not sampled: the state a suite such as multiblock leaves,
    and a silent card's (S4, S5). In each sampled state it is closed for that card when no byte with bit 7 clear
    appears in polls 18–64, in the driver log and on the wire.
  - It is also closed by **FI**: CMD0's reply on the grid at a normal NCR, which is the risk's consequence absent.
  - The crossing-177 `$FF` readings under the 1 s wait already close it for those sessions.
  - What is left (states not sampled) is written into the punch entry.

### 3.5 Criteria

| Observation | Reading | Changes |
|---|---|---|
| Cold: MISO flat; CMD0 try 1 on the wire a mid-byte rise; try 2 `$01` in the software record | **H2a + H2g** | **Driver (held):** the driver takes a rise (`$7F/$3F/$1F`, an R1 with every error bit) as CMD0's R1 and retries after 10 ms. That costs a retry and records a false R1. A fix candidate goes to the held queue. Doc: the cold reading |
| On-grid R1 ≤ 17 bytes | H2b; NCR recorded | card table |
| Off-grid after format, both baseline samples; cleared by an identify between | **H2h, alone or with boot traffic (H2c); not separable without O△** | the formatter's end is read for the traffic it leaves (desk); the driver's built off-grid record (§3.1) is checked against the wire; the punch entry records the open H2c axis |
| Off-grid after format, and **not** cleared by an identify between | the state survives an init; H2h's "left mid-command" form is out | as above, and the init's handling of the state is read against the wire |
| FI_LATE: a reply at byte 18–64 | **H2f, the late-R1 risk is real** | driver fix (bound or handling), held queue |
| FI: a CMD0 R1 not on the grid at a normal NCR | the late reply reaches CMD0 | as H2f |
| `getInitCmdReplies()` disagrees with the wire | the driver's record is wrong | driver fix to the record |
| The off-grid state does not reproduce on card 7 | follow-on: card 8's own after-format FI (§2.7), then the SanDisk Ultra at its next seating, with the same baseline | — |

### 3.6 Seatings

- **FI (cold)** opens every seating except card 24's (S3), which FI_LATE (cold) opens, and card 7's (S6), which its
  identify opens.
- The H2h work is on card 7.
- Each FI or FI_LATE run is about 1 min (an **estimate**).

---

## 4. Item 3 — card 24 (Cloudisk `$1680`): the `$03` token, and the audit's reads

### 4.1 What is known

- **The card.** Card 24 is SDSC (1,920 MB), so it addresses in bytes. It is `CW_NO_DATA_CRC`: `cardWarnings $04`
  (`micro_sd_fat32_fs.spin2:716`; `SD_card_identify_261201-162711.log:33`).
- **The format at crossing 177** (run notes 20261201-6 `:185-194`):
  - `proveCapacity()` **reads every probe first** (`isp_format_utility.spin2:2472-2479`).
  - It then **writes probe 0 (sector 3), then probe 1 (sector 8,195)** (`:2483-2489`; probes `:2603-2623`,
    `PROBE_LOW_SECTOR = 3`, `PROBE_FIRST_BIT = 13`, `:145-147`).
  - The write to 8,195 failed: −7, `DIAG: result=5 R1=$00 dresp=$03`.
  - It put the probes back (`:2510-2517`), said "Nothing was changed on the card", and `FORMAT FAILED!`. **The volume
    was not written.**
  - **Write #2 of a pair is the asdfg wedge** (`PUNCH-LIST.md:6605-6615`).
- **The audit, straight after that failed format.**
  - The geometry reads (0, then 8192) and `auditMBR`'s read of 0 succeeded (`isp_fsck_utility.spin2:1027`, `:1054`,
    `:1568`).
  - **The 4th read, 8192, failed −3** (`SD_FAT32_audit_261201-162738.log:50`).
  - Every read after that failed, −3 and −7 (`:53-62`).
  - So the failing condition is **reads after the format's capacity check has written and put back its probes**.
    Revision 3 never tested that.
- **What a successful read does next.** It runs a **post-read CMD13**, and its failure returns −7
  (`micro_sd_fat32_fs.spin2:22176-22178`).
- **With `CW_NO_DATA_CRC` the data CRC is skipped** (`:22114-22116`). So a misframed block "succeeds" and fails only
  at the CMD13.

### 4.2 The open entry this folds in: `AUDIT-READS-FAIL-AFTER-RAW-MODE-PROGRAM` (`PUNCH-LIST.md:6468-6529`)

- **The same shape.** The geometry is read, then every read fails. At crossing 85 it followed the card: the red Lexar
  `$3189_9471`, which is **card 25**, failed 11 of 12 audits, against violet's 0 of 6 (`:6516-6517`).
- **The readings.** The failing reads had token `$FE` and R1 `$0`. Sector 0 arrived **one whole bit late** against the
  host's grid (`$D52A` for `$AA55`: the block shifted right by one; earlier records say "early" of the host's grid), and the −7 cascade comes from the post-read CMD13 (`:6518-6521`).
- **Card 25 is not shown to reproduce on this module.** After crossing 177's power cycle it audited clean
  (`PUNCH-LIST.md:1001`). Its crossing-85 failures were on the earlier module. It stays a candidate reproducer (S2), not
  a known one.

### 4.3 Hypotheses (shared with item 4)

| H | Hypothesis | Whose | Signature |
|---|---|---|---|
| H-A | Our burst is short or long by bits | ours | tier 1: SCK rises per CS envelope not a multiple of 8, or a partial byte |
| H-B | The card stalls | card | MISO low in the token wait (−3 byte `$00`), after a clean R1 |
| H-C | The card's replies come off the grid | card | an off-grid R1 or token with tier 1 clean (needs C5) |
| **H-D** | **Our receive frames the block by whole bits off the card's grid** (the SCK count is right, and the host's first sampled bit is not the card's first data bit) | ours | OS: the failing read's data phase, decoded on the card's grid after its token, is the right block, while the driver's bytes are the same bits shifted by n whole bits. **The leading hypothesis:** crossing 85's sector 0 was a uniform one-bit shift of the whole block (`$D52A` for `$AA55`), which is framing, not a per-bit margin |
| H-E | A wrong address (SDSC: bytes) | ours | CMD17 argument ≠ sector × 512 |
| H-F | The capacity check's failed write (#2 of a pair) leaves the card degraded | card | reads clean before the format, failing after it, in one power-up |
| H-G | `$03` is a shifted valid token | either | the token's bits read on the card's grid. **Narrowed at C5's build (2026-12-02), and corrected at its audit:** no 8-bit window that takes any bit of a `$05` (an accepted token with its three free bits 000) reads `$03`, whatever the bits either side. But accepted tokens with other free bits (`$65`, `$85`, `$A5`, `$C5`, `$E5`) can, after enough 0 bits, and so can error tokens. So a shift remains possible; it is not the common `$05` shifted. The card's grid reading on FP's wire decides it |
| **H-H** | **A misframed block passes on a no-CRC card and fails only at the post-read CMD13** | ours (H-A/H-D underneath) | the data phase is off-grid while the driver returned 0 for the data; the CMD13's R2 on the card's grid is `$00 00`, but the driver's byte grid reads a fatal R1 |

Revision 3's per-bit margin test ("MISO edges within about 1 sample of the sample edge") is dropped: nothing calibrates
where inside a sample the smart pin's sampling edge falls, and the evidence is a whole-bit shift.

### 4.4 The programs

**RO** (`-D NEIGHBOUR_56 -D AUDIT_READ_ORDER`, 320 MHz, the audit's clock, `SD_FAT32_audit.spin2:29`). It writes
nothing.

- **No print between reads.** Every read's status and call time are **stored and printed after the freeze**. The
  audit's reads ran a few ms apart, and the failure began at read 3 or 4 (log `:29-50`).
- **Not printed:** the token byte and the CMD13 response. Their getters are `SD_INCLUDE_DEBUG`
  (`debugGetReadSectorDiag` `:10444`, `getLastCMD13` `:7271`), which the vehicle keeps out of timed paths (`:81-85`).
  **The wire gives both.**
- **Geometry, as the audit gets it** (`isp_fsck_utility.spin2:1049-1074`):
  - the partition start P from sector 0's MBR entry;
  - the reserved sectors, FAT count and FAT size from P's boot sector;
  - the first data sector D = P + reserved + 2 × FAT size.

  These first two reads **are** the audit's geometry reads.
- **Order of reads:** 0, P, 0, P, P+res, P, P+res, D, then P+res+1 onward, to 48 reads (the order of the audit's log,
  `:40-62`).
- **What fits a window.** One read is about 0.25 ms of activity (an **estimate**: about 540 bytes at 22.86 MHz is
  189 µs, plus the token wait and the driver's gaps). The ring holds 1.036 ms (§1.1), so about 4.1 reads; **three reads
  a window** leaves a 38% margin (1.036 / 0.75; arithmetic).
- **Phase A, three passes, each from a fresh `initCardOnly()`:**
  - **A1a:** freeze when read 3 returns; holds reads 1–3.
  - **A1b:** freeze when read 6 returns; holds reads 4–6.
  - **A2:** freeze when the **second failing** read returns; holds it and the two reads before it (one −3 and one −7 if
    they alternate, and the read before them).
  - A failing read whose stored call time exceeds 1.0 ms is held only in its last 1.036 ms. Its front is then taken by
    a further pass with `WM_TIME` 600 µs after that read's start (HEAD).
  - The integrity check counts the CMD17 frames each window must hold.
- **Phase C:** A's reads again (A2's window).
- **Phase D:** `stop()`, `initCardOnly()`, then A's reads (A2's window).
- **Its output for OS:** one line, `RO FIRST-FAIL index=<k>` (or `none`), which composes the OS run line (C8).

**FP** (`-D NEIGHBOUR_56 -D AUDIT_FORMAT_PROBE`, 320 MHz). It records **the formatter's own capacity check** during a
real format, and replaces revision 3's phase B, which replicated it.
- It calls the formatter object (`src/UTILS/isp_format_utility.spin2`, unchanged) to format the seated card, after the
  same PSN check our format applies.
- It exports the formatter program's tiers, `SD_INCLUDE_RAW`, `SD_INCLUDE_HEALTH` and `SD_INCLUDE_REGISTERS`
  (`SD_format_card.spin2:77-90`), so the write path is the formatter's own. The vehicle's `SD_INCLUDE_SPEED` comes too
  (§11). HEALTH is the second stated exception to the vehicle's rule (C3x).
- **Window: `WM_DIAG_SECTOR`** (C0). The watcher polls `getWriteDiag()`'s sector (HEALTH, `micro_sd_fat32_fs.spin2:6987`
  working tree). The driver sets that sector at the start of each single-block write, before its CMD24 (`:23041`,
  working tree). When the sector first equals probe 1 (sector 8,195 on this card, computed from the formatter's
  constants), the watcher stamps the moment and freezes **400 µs later**.
  - The ring then holds probe 1's CMD24 (byte argument 4,195,840), its data, the `$03` and what follows for the rest of
    the 400 µs. Before it, about 0.64 ms of probe 0's write: its data response and busy release.
  - Integrity: a CMD24 frame with argument 4,195,840.
- If the capacity check passes, the format goes on to write the volume, unrecorded after the freeze. If it fails as at
  crossing 177, the formatter puts the probes back and refuses, which is the state the audit met.

**OS** (one-shot, `SD_bus_capture.spin2`, new arm `-D NEIGHBOUR_56 -D OS_READ_ORDER`, 320 MHz).
- Init, then the same read order, with `trigger()` just before read k, a fresh init before each capture. The replay
  opens as RO's pass A2 does: the capture is armed straight after the init, nothing is on the bus for one quiet
  period (1 ms, twice RO's recorder quiet period), the throwaway CMD13 is sent, and the reads follow with only the
  trigger between read k-1 and read k and nothing printed from the arm to the end of the reads.
- It captures k = 2 (a good read), and RO's first failing index, which reaches it by build symbols (C8). Each is a
  separate download after the RO run that found it. An index of 2 is refused: it would repeat the first capture, so
  a run whose first failing read was read 2 takes the `OS_FAIL_NONE` line, and its k = 2 capture is the failing read.
- Each header carries the outcome: `kstatus=` (the signed status read k returned) and `first_fail=` (the first read
  from 1 to k that returned an error, or `none`). The inventory grades a failing-index capture whose read k
  succeeded INVALID, "not reproduced", and names an earlier first failure in the reason.
- Each capture holds one read at 3.125 ns: the failing read's block on the card's grid, beside the driver's bytes.
- **This is the H-D instrument, and it runs in the same seating.**

### 4.5 Criteria

| Observation | Reading | Changes |
|---|---|---|
| RO clean before the format; after FP, RO fails | **H-F** (the capacity check's failed write leaves the card degraded); the `$03` read on FP's wire (H-G) | card classification (asdfg); the formatter's message ("Nothing was changed on the card") is checked against what the card did |
| RO fails before any format | not write-related | per the wire rows |
| Tier 1 flags partial bytes | **H-A, ours** | driver fix (held); the burst sites first (CLAUDE.md item 5) |
| OS: the failing block is right on the card's grid, and the driver's bytes are it shifted by whole bits | **H-D, ours: receive framing** | driver fix (held): where the receive starts its byte grid after the token |
| Data phase off-grid while the call returned data, then CMD13 read fatal | **H-H, ours, hidden by no-CRC** | driver fix (held); the no-CRC acceptance is a CRC-correctness item (memory: CRC is top priority) |
| MISO low in the token wait | **H-B, card** | classification |
| Off-grid R1 or token with tier 1 clean, and OS shows the block itself on the grid the token set | **H-C** | classification |
| CMD17 argument ≠ sector × 512 | **H-E, ours** | driver fix |
| FP: probe 1's token, read on the card's grid, is a valid token shifted by n bits | **H-G** | as H-D, if the shift is ours |
| **C fails, D clean** | the state lives in the session's SPI framing (host or card), not the media; it narrows to H-A, H-C, H-D or H-H. **No user remedy is concluded** until the wire row decides | per the wire row |
| **C fails, D fails** (crossing 177: every later read failed; a new program was clean) | the state survives a re-init but not a new download | follow-on: an OS capture of D's first read, compared with a fresh download's first read. The difference between a re-init and a new program (cog restart, pin set-up, boot traffic) is the lead. Boot traffic itself cannot be observed (§1.3); the cog restart and pin set-up can, by the comparison |
| Nothing fails before or after FP; the control audits are clean | not reproduced | follow-on: the same arms on card 25 (S2), though it is not shown to reproduce on this module (§4.2). If card 25 also stays clean, the audit itself runs with `SD_AUDIT_READ_DIAG` (`isp_fsck_utility.spin2:241-249`), a control outside the vehicle, until a failure is caught; OS then runs at that failing index |

### 4.6 Seating (card 24; wedge-last order; R6)

1. FI_LATE (cold), identify.
2. **RO** (A1a, A1b, A2, C, D) on the card as it arrives, then **OS** (k = 2, and the failing index if RO found
   one), then the real audit (control).
3. **FP**: the format, recorded. This is the seating's first write.
4. **RO** again (A1a, A1b, A2, C, D): the post-format read-order record.
5. The real audit after the format: crossing 177's failing condition.
6. **OS** at the post-format RO's first failing index, if any.
7. The closing identify.

- **An attended cycle is budgeted:** if the wedge ends the card, the swap's power-off is the cycle (R3).
- Estimate (an **estimate**): 30–35 min (about ten downloads).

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
- **Card 22 also died at its catalog seating, after error_injection** (`PUNCH-LIST.md:958`).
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

- **Read half: up to 5 tries** of our format, then **RO** (A1a, A1b, A2, C, D), then the real audit (control),
  stopping at the first reproduction.
  - **Why 5:** if the per-try chance is ≥ 0.5, 5 tries miss it with probability ≤ 0.5⁵ = 3%. Zero in 5 bounds the
    chance below 0.45 at 95% confidence (1 − 0.05^(1/5); arithmetic).
  - Our format took 20 s on this card (run notes `:306`).
  - **OS** runs after the first try, at k = 2 and at RO's failing index if there is one (C8).
- **Silent half, last on the card:**
  1. the real standard benchmark (crossing 177's order);
  2. the vehicle's **existing `AUDIT_HS` arm** (`:78-79`), which puts `attemptHighSpeed()`'s CMD6 and its data
     block on the wire. Its HEAD and FULL captures cover the transaction where crossing 177's BH failed;
  3. **FI** on the next download, which captures the silent init. The ring shows whether MISO is held low through
     CMD0 try 1, and the software record gives every try (probe `$07A1_3203`).
  - The swap's power-off clears it.

### 5.4 Criteria

As §4.5, plus:

| Observation | Reading | Changes |
|---|---|---|
| Fails only on the try straight after a format; D clean | **H-F′** | classification; user note (a read just after a format can stall on this card) |
| CMD6 or its block off-grid on the wire, tier 1 or OS showing our framing | **H-S2, ours** | driver fix (held) |
| CMD6 clean on the wire, then the card holds DO low; FI shows MISO low through try 1 and the software record shows every try `$00` | **H-S1, card** | classification; the "card silent until power cycle" note goes into the card table |
| Not reproduced in 5 tries | the bound above | follow-on: RO on card 25 (S2) for the read half. For the silent half, `AUDIT_HS` already ran last, so its capture is the evidence whether or not the card died. If it did not die, `SD_RT_error_injection` (the catalog's silencer) runs last at card 22's next seating, followed by FI |

**Expected:** the read half reproduces within 5 tries. The silent half reproduces at `AUDIT_HS`.

### 5.5 Seating

- **Order:** FI (cold), identify, the tries (the first write follows the identify), OS, then the standard benchmark,
  `AUDIT_HS` and FI (silent), last.
- Estimate (an **estimate**): 35–40 min.

---

## 6. Item 5 — card 25: the board stopped answering downloads

### 6.1 What is known, with the earlier account corrected

- **The episode.**
  - Multiblock passed; `END_SESSION` came at 15:52:52.428 (`SD_RT_multiblock_tests_261201-155252.log:362`).
  - The audit download began 0.8 s later (`SD_FAT32_audit_261201-155257.log:12`).
  - **Nothing at all came from the P2:** no flash-program lines, no `Prop_Ver`. "No Propeller v2 device found"
    came 4.1 s later (`:13`).
  - **The same happened 9 min later** (`…160145.log:12-13`), after a fresh reset by pnut-term-ts for that download.
  - The board was **powered** and drew 0.04 A (Stephen, run notes `:107`). A power cycle with card 25 left in
    cleared it (`:110-117`).
  - `pnut-term-ts -n` still listed the PropPlug during the episode (run notes `:105`).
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

- **The correction.** The crossing-177 episode is the **only** one with a powered board. The punch entry now says so
  (`PUNCH-LIST.md:1003-1006`).

### 6.2 Hypotheses

| H | Hypothesis | What host-side evidence can show |
|---|---|---|
| H5a | **Adapter:** the reset line or serial path is dead while the port enumerates | L3 (USB replug) restores. `-n` alone cannot show it: the port enumerated through the episode |
| H5b′ | **A card state corrupts the ROM's flash status read** (narrowed below) | **Nothing observes it directly:** the P58 level, the status read and any SD-boot traffic happen before our program runs (§1.3). Consistent signs only: the stall recurs after multiblock and not after the control; L3 does not restore it and L5 does |
| H5c | **Supply** | an L2 reading outside the baseline band |
| H5d | **The chip** | none that separates a transient chip state from H5b′. A stall that L5 does not clear sets the module aside |
| H5e | **The program's end state** reaches the boot only through H5b′ | the recurrence pattern: after multiblock, not after the control |

**H5b′, and the evidence against it.** The mechanism proposed: at the ROM's status read ($05) the card is selected
(P60, the flash clock, low between flash clocks) and P61, the card's SCK, is static, so the card's DO is one fixed level
on P58. A level of 1 would make the status `$FF`, so WEL = 1, the ROM would conclude "no SPI memory" and go to SD boot
on our card, which can outlast pnut-term-ts's 4 s handshake. Three facts stand against it:
- **The flash drives P58 during the status read.** It is the flash's DO. A card level can change the bits the ROM
  reads only by contending with the flash's driver, so a card merely holding a level is not enough.
- **Card 8, silent with the bus released, still booted** (`…164932.log:15-17`). A released line read as `$FF` by our
  init did not stop the ROM finding flash.
- **Every suite ends with its card in SPI mode, and the next download works.** An SPI-mode card that is selected drives
  DO high when idle, so "a card driving 1 when selected" is the ordinary end of every run, and it boots.

What survives is a **narrow form:** a card state, reached on card 25 at the end of that one multiblock run, that drives
P58 hard enough to override the flash. Neither the ordinary SPI-mode end nor a released line does that. Nothing here
can observe it. It is listed because R1 forbids dropping a hypothesis the evidence has not excluded, and it is now the
least supported of the five.

**The 0.04 A has three readings:** held in reset, the ROM running at RCFAST, or a ROM shutdown at 20 kHz (P2KB
`p2kbArchBootPatternSelection`, the shutdown clock). The baseline below separates them only if the P2 can be held in
reset for a reading (§10 Q5).

### 6.3 The measurement

**What is recorded at every download in the seating:** the log with its timestamps, `-u` (below), and a
`pnut-term-ts -n` line before the next download.

**`-u`.** `run_test.sh -u` passes pnut-term-ts's USB-level TX/RX byte dump through (`run_test.sh:324-335`). The tree
documents it as a TX/RX **byte** dump (`DOCs/P2-HAZARD-REGISTER.md:212`; `DOCs/Analysis/EXPORT-SYMPTOM-SET-2026-09-07.md:222`).
pnut-term-ts's source is not in this tree and was not reachable, so whether `-u` shows the DTR toggle is
**unknown**. Nothing else here sees the reset line.

**What the monitor can and cannot show.** It records only inside a program that boots. It sees nothing of a
download that stalls, and nothing of the ROM. Item 5's measurement therefore uses no capture.

**Baseline currents (attended, in S1, about 5 min):**
- the P2 **held in reset**, only if Stephen has a way to hold it (§10 Q5);
- just after power-up;
- during a suite;
- 10 s after `END_SESSION`.

**Recurrence (S2, card 25), after RO and FI_LATE have run on the card** (M5: a stall must not end the seating before
the read-order record is taken):
1. **Rep 1, faithful.** Crossing 177's whole card-25 seating, in its order: identify, F, AU, BS, BH, speed and
   hs_integrity, crc_validation and error_injection, multiblock, then the audit with `-u` straight after (run notes
   `:86-104`; that seating took about 8 min). Every swap is a power cycle, so each seating starts from power-up. The
   resets that build up are those of the seating itself, and rep 1 reproduces them.
2. **Reps 2–6:** multiblock, then the audit with `-u`, straight after.
3. **Control ×3:** identify, then the audit with `-u`.

**On a stop, a ladder.** Stop at the first step that restores downloads. Every step is attended, with Stephen's
hands. The ladder has no △ step (R5) and no probe (R4).

**Revision 3's L1 (wait 70 s, then retry) is dropped.** The record already answers it: the second failed download came
9 minutes after the first, after pnut-term-ts had reset the board again (`…160145.log:12-13`). A state that ends by
itself within the ROM's 60 s window would have cleared by then.

| Step | Action | If it restores | If it does not | What it cannot separate |
|---|---|---|---|---|
| L0 | Save the failed download's log and timestamps, and a `pnut-term-ts -n` line | — | — | It separates only a PropPlug that no longer enumerates (the host's USB side) from everything else |
| L2 | Stephen reads the current | (a reading) | — | Outside the baseline band: **H5c**. Inside it: H5a, H5b′ and H5d stay together, because 0.04 A has three readings (§6.2) |
| L3 | Replug the PropPlug's USB, board powered; retry | **H5a** (the adapter's state) | the adapter's USB state is out | The adapter's wiring to the board (reset, TX/RX) against the board side |
| L5 | **The swap's power-off.** The ladder ends there: no extra ON/OFF pair. Crossing 177 already showed that a cycle with card 25 in clears it | the state lives in board power | **H5d**: the module is set aside | H5b′, H5c and a transient H5d. The card leaves in the same act, so the card's part is not separable here; crossing 177's cycle with card 25 left in already says power alone clears it |

**What each result changes:**
- **H5a:** an apparatus note.
- **H5b′:** cannot be confirmed by any instrument here. If the stall follows multiblock only and L3 does not restore
  it, it is a reading the evidence allows, against the three facts above. Any user doc note is put to Stephen as an
  inference, marked as one.
- **H5c:** a supply finding.
- **H5d:** the module is set aside.

### 6.4 If it does not recur (the expected outcome)

- **No instrument we have reaches cause.** The analyzer is ruled out (R4). The monitor runs only inside a program
  that boots (§6.3). The host side sees only enumeration, the absent reply and the current.
- **So R1 cannot be met by measurement on this item.** The entry does not close on non-recurrence. It goes to
  Stephen with all six reps' logs, the three controls, the `-n` lines and the baseline currents, and its closure
  needs his ruling (§10 Q5).
- **No instrument is invented to fill the gap.**

**Seating estimate** (an **estimate**): 35 min, or 45 with a stop.

---

## 7. Common to every capture

- **Command forms** (every one carries `-D NEIGHBOUR_56`):
  - the vehicle: `./run_test.sh ../diagnostic-tests/SD_bus_transaction_audit.spin2 -D NEIGHBOUR_56 [-D <arm> …]
    [-D SD_TEST_CLK_200]`, the arm being none (the default arm), `AUDIT_FIRST_INIT` (+ `FI_LATE`),
    `AUDIT_READ_ORDER`, `AUDIT_FORMAT_PROBE`, `AUDIT_STRAND_READBACK` or `AUDIT_HS`;
  - the one-shot: `./run_test.sh ../diagnostic-tests/SD_bus_capture.spin2 -D NEIGHBOUR_56 -D OS_READ_ORDER
    -D OS_FAIL_TENS_<d> -D OS_FAIL_UNITS_<d>` (C8), and its self-test as its header gives it;
  - the suite's recording build: `./run_test.sh ../src/regression-tests/SD_RT_crc_validation_tests.spin2
    -D NEIGHBOUR_56 -D WIRE_34 -D <W34_ZERO | W34_SILENT | W34_SILENT_B | W34_REFUSED> -t <s>`.
- **Decoding:** `rec_extract.py`, `bus_audit.py` (with C5), and `capture_inventory.py` (with C4).
- **The PSN check** is the seating's identify, and it comes before the seating's first write (R6).
- **A red ends its program, not the visit** (operating core item 4). A card that goes silent ends its seating at the
  next swap.

---

## 8. Revised bench order

Every seating starts at a power-off swap (R2), which is also its power cycle (R3). Each seating's first program is
read-only, and its first write follows its identify (R6). Card-killing steps come **last within each card**. No step
attaches anything to the module (R4), and no △ step is planned (R5).

| Seating | Card | Steps, in order | Attended | Estimate |
|---|---|---|---|---|
| S1 | violet (seated) | power ON; **FI (cold)**; identify; **vehicle default arm** (re-certification, §1.5; the first write); OS self-test; FI_LATE (after identify and the default arm); baseline currents (3, or 4 with a held reset) | power ON, the readings | 20 min |
| S2 | 25 | swap; FI (cold); identify; **RO** (A1a, A1b, A2, C, D: the AUDIT-READS candidate); **FI_LATE** (after RO); then rep 1 (faithful) ending with audit `-u`; reps 2–6; control ×3; on a stop, L0, L2, L3, and L5 is the next swap | swap, the ladder if needed | 35–45 min |
| S3 | 24 | swap; **FI_LATE (cold)**; identify; RO; OS; audit (control); **FP** (the format, recorded; the first write); RO (post-format); audit (after the format); OS (post-format failing index); closing identify | swap | 30–35 min |
| S4 | 22 | swap; FI; identify; ≤ 5 × (format → RO → audit); OS; BS; **AUDIT_HS** (last); FI (silent) | swap | 35–40 min |
| S5 | 8 | swap; FI; identify; our format; FI (after the format); audit; BS; 8W; **the suite, recording W1** (last) | swap | 20–25 min |
| S6 | 7 | swap; identify; 2 × (format → FI); format → identify → FI; format → **FI_LATE** | swap | 25 min |
| S7 | 8 | swap; FI (cold); **read-back arm** (if S5 reproduced); identify; our format; FI; audit; BS; 8W; **the suite, recording its next window** (W2 if S5 reproduced, else W1) (last) | swap | 20–25 min |
| next power-up | 8 (still seated) | FI (cold); read-back arm (if S7 reproduced); identify; crossing 177's order; **the suite, recording its next window** (last) | the closing power-off is the cycle; no swap | 20–25 min |

- **Totals (estimates):** the seatings S1–S7 sum to 185–215 min (20 + 35 + 30 + 35 + 20 + 25 + 20, and
  20 + 45 + 35 + 40 + 25 + 25 + 25). Six swaps at about 3 min each (requested 23:41Z, ready 23:44Z, run notes
  20261201-6 `:241`) add about 18 min. That is **about 3 h 25 min to 3 h 55 min**, with six swaps and **no power
  cycle that is not a swap**. The next power-up adds 20–25 min, with no swap.
- **Against revision 3:** S3 grows by about 5–10 min (FP and the post-format record replace phase B), S6 by about
  5 min (FI_LATE after a format); S2 loses L1.
- **O△, only if allowed (§3.4):** the closing power-off becomes the swap card 8 → card 7 with △ ON. The next power-up
  runs card 7's 2 × (format → FI), about 10 min, then the swap card 7 → card 8 with △ OFF before card 8's run. That
  adds two swaps and about 16 min, and no cycle that is not a swap.
- **If S5's run does not reproduce,** S7 and the next power-up repeat W1 (§2.6), and the seatings' lengths are
  unchanged.

---

## 9. Code to write

Each piece gets a deep and an adversarial audit before any bench run (charter §7.4; `RELEASE-STATUS.md:78-81`).

| ID | What | Where | Notes |
|---|---|---|---|
| C0 | **Watcher modes.** (a) In the suite (C7): the `WM_TIME` part of the vehicle's `watchOnce` (`SD_bus_transaction_audit.spin2:1294-1301`, `:1332-1334`), with `wGo` set at the stamp. (b) In the vehicle, the new **`WM_DIAG_SECTOR`** for FP: poll `sd.getWriteDiag()`'s sector until it equals the target, stamp, then freeze `wDt` later. `getWriteDiag()` only reads hub variables (`micro_sd_fat32_fs.spin2:7018-7021`, working tree), so it is safe to call from the watcher's cog | the suite (a); `SD_bus_transaction_audit.spin2` (b) | `WM_STAMP` is dropped (§1.1). No other mode changes |
| C1 | Arm **`AUDIT_FIRST_INIT`** (FI), and sub-flag **`FI_LATE`** (arms C6's knob, prints its byte log; exports `SD_INCLUDE_TEST_HOOKS`) | `SD_bus_transaction_audit.spin2` | exports `SD_INCLUDE_HEALTH` under this arm, a stated exception (§3.3); 200 MHz by its run line; dt 600 µs |
| C2 | Arm **`AUDIT_READ_ORDER`** (RO): geometry from sectors 0 and P; phases A1a/A1b/A2/C/D, three reads a window; prints `RO FIRST-FAIL index=<k>` | the same file | writes nothing; exports nothing beyond the default arm's (`:270-273`); results stored and printed after each freeze. Revision 3's `READ_ORDER_PROBE_WRITE` (phase B) is withdrawn |
| C3 | Arm **`AUDIT_STRAND_READBACK`** (read-only): locates the suite's scratch sector as the suite does, reads it once, classifies it (pattern, all `$00`, all `$FF`, other), and for a pattern block prints the nonce each of §2.4's eight positions implies | the same file | writes nothing; exports nothing beyond the default arm's |
| C9 | Arm **`AUDIT_FORMAT_PROBE`** (FP): the PSN check, then a format through `isp_format_utility` (unchanged), with C0(b) freezing 400 µs after probe 1's write starts | the same file | exports `SD_INCLUDE_RAW`, `SD_INCLUDE_HEALTH`, `SD_INCLUDE_REGISTERS` as `SD_format_card.spin2:77-90`, a stated exception; probe 1's sector from the formatter's constants (`isp_format_utility.spin2:145-147`) |
| C3x | **Arm exclusivity and the header.** FI, RO, FP and the read-back arm are each exclusive with each other and with `AUDIT_HOOKS` and `AUDIT_HS`, and every sub-flag needs its arm, by `#error` as `:259-268` does. The header's arm list (`:62-85`) gains the four arms. Its tier rule (`:81-85`) gains the two HEALTH exceptions with their reasons (FI §3.3, FP §4.4). **Its "what it writes" note (`:90-93`) is revised:** RO, FI, FI_LATE and the read-back arm write nothing; FP writes what a format writes (the capacity check's probes and, when the check passes, the whole volume), and leaves the card formatted or as the formatter reports | the same file | — |
| C4 | Scenario rows for FI, FI_LATE, RO-A1a/A1b/A2/C/D, FP, the read-back, OS, and the suite's W0, W1, W2 and W2b, each with its graded answer; and a **"window not reached"** grade for a `REC CAPTURE` with `win=NOT_REACHED` | `DOCs/Plans/V1.8.0-BUS-AUDIT-SCENARIOS.md`, `tools/capture_inventory.py` | without them the captures are unmatched |
| C5 | **Required decoder work** in `tools/bus_audit.py`. For every command, find the reply's start bit after the frame and report the byte index and **bit offset** from the host's byte grid; the same for data tokens and the data phase. Flag off-grid. Decode a data phase on the card's grid after its token and report the whole-bit shift against the driver's bytes (H-D). Classify a CMD0 first byte that is a **rise** (low bits, then high, no start bit) apart from an R1. Report the post-read CMD13's R2 on the card's grid | `tools/bus_audit.py`, `tools/capture_inventory.py` | test cases in `tools/test_bus_audit.py`: R1 on the grid at NCR 1 and 8; `$C1 $7F` (a `$05` two bits early, `PUNCH-LIST.md:1722-1723`); the `$3F` rise; a late R1 at byte 20; a block one bit early (`$D52A` for `$AA55`, `:6519`); a token `$03` that is a `$05` off by n bits |
| C6 | **Driver, TEST_HOOKS only:** `setTestInitCmd12Polls(n)`, n ≤ 64, one-shot for the next init. It is read where the bound is set (`micro_sd_fat32_fs.spin2:21481`), with the poll bytes logged in the loop (`:21482-21517`), and a getter for the log, beside `setTestInitCmd12Unheard` (`:9507`). The audit checks that a setter called before `initCardOnly()` reaches the program's first init | `src/micro_sd_fat32_fs.spin2` | **only if §10 Q1 is yes.** It is a driver edit after the frozen pass, so it goes through `FINAL-DRIVER-PASS-PLAN.md` (the held queue). **Sealed digests:** every build exporting `SD_INCLUDE_TEST_HOOKS` (the suites and the vehicle) gets a new binary and digest; shipping builds compile it out and are expected byte-identical, which the seal's rebuild confirms. **Its seal baseline is taken after the in-flight driver fixes are committed**, so C6's digest change is not mixed with theirs |
| C7 | **The suite's recording build** (below) | `src/regression-tests/SD_RT_crc_validation_tests.spin2` | the default build is unchanged and byte-identical (the seal's rebuild confirms it) |
| C8 | Arm **`OS_READ_ORDER`** in the one-shot vehicle: init, the read order, `trigger()` before read k, for k = 2 and the failing index. **The failing index reaches it as build symbols**, the pattern the formatter's bench build uses for its PSN (`tools/compile_one.sh` header): `-D OS_FAIL_TENS_<d> -D OS_FAIL_UNITS_<d>`, decoded by `#ifdef` chains, with an `#error` unless exactly one of each is given or `OS_FAIL_NONE` is. The arbiter composes the run line from RO's `RO FIRST-FAIL` line; each OS run is its own download after that RO run. An index of 2 is refused at compile time and runs as `OS_FAIL_NONE`, whose k = 2 capture is then the failing read. The replay opens like RO's pass A2: the capture is armed straight after the init, one quiet period passes with nothing on the bus, the throwaway CMD13 is sent, then reads 1 to k with only the trigger before read k. Each header carries `kstatus=` (read k's signed status) and `first_fail=` (the first read from 1 to k that returned an error, or `none`). With `OS_FAIL_NONE` it captures k = 2 and prints NOT RUN for the failing capture | `diagnostic-tests/SD_bus_capture.spin2` | its self-test runs first (§1.5) |
| — | Item 5 | no code | `-u`, `pnut-term-ts -n`, the logs' timestamps and Stephen's current readings |

**C7 in detail.** Everything is under `#ifdef WIRE_34`.
- **Flags.** `WIRE_34` needs exactly one of `W34_ZERO`, `W34_SILENT`, `W34_SILENT_B` and `W34_REFUSED`.
  `W34_SILENT_B` is W2b, the follow-on run when a W2 is partial: the suite cog freezes as the forced read returns
  (`win=FULL`), so its own download, not a mode of W2's (settled at the build, 2026-12-03). Each window flag without
  `WIRE_34` is an `#error`, as is `WIRE_34` with none or more than one window flag. So are `WIRE_34` with
  `RT_USER_BUILD` (a recording is of the suite as crossing 177 ran it, the default build with the stack check, and its
  captures are graded against that build only) and with `SD_PINS_EXTERNAL` (the monitor watches the Edge's pins).
  It sets `#define BUS_RECORDER` and `#pragma exportdef BUS_RECORDER`, as the vehicle does (`:273`).
- **Stamp and mailbox** (DAT longs, the vehicle's names, `:296` and `:1247-1269`): `wReq`, `wMode`, `wDt`, `wGo`,
  `wCancel`, `wResult`, `wFrozeCT`, plus `wireFrozenBy` (none, caller, watcher, end) and `wirePosted`.
  - **The handshake.** The suite cog writes `wMode := WM_TIME`, `wDt`, `wGo := getct()` (the stamp), `wCancel := 0`,
    `wResult := W_IDLE`, then `wirePosted := 1`, then **`wReq := 1` last**. The watcher, polling `wReq`, runs the
    window. On time it calls `mon.freeze()`, sets `wFrozeCT` and `wResult := W_FROZE`, and **clears `wReq` last**.
  - After the call returns, the suite cog sets `wCancel := 1` and waits up to 200 ms for `wReq == 0` (the vehicle's
    `finishWatch()`). If the watcher did not freeze, the suite cog calls `mon.freeze()` itself (frozen by caller).
  - W1 posts nothing: the suite cog freezes directly.
  - None of this touches the bus.
- **The watcher's registration** (`isp_rt_utilities.spin2:3091-3198`, `:4615-4715`):
  - a DAT array `wire_watch_stack LONG 0[WATCH_STACK_LONGS + 1]`, registered with
    `utils.prepWorkerStacks(@wire_watch_stack, 1, WATCH_STACK_LONGS)` before the launch;
  - the launch is `utils.cogFreeForLaunch(utils.COG_HELPER_BASE, @"wire watcher")`, then
    `cogspin(utils.COG_HELPER_BASE, wireWatcher(), utils.workerStack(@wire_watch_stack, 0, WATCH_STACK_LONGS))`,
    both on the suite cog, so the framework pairs them;
  - the watcher is stopped (`cogstop`) and judged with
    `utils.reportWorkerStacks(@wire_watch_stack, 1, WATCH_STACK_LONGS)` at the end of `runSuiteBody()`, before
    `suite_done := 1`, so the totals see a registered, judged, ended helper.
  - W1 launches no watcher.
  - The driver's worker still starts on cog 2, the lowest free cog, at every start in the suite.
- **The recorder's cog 7** is launched by `mon.arm()` through the monitor's own COGCHK guard, not
  `cogFreeForLaunch()`. It is reclaimed by `mon.waitDone(1000)` after the freeze and before the totals, so the
  end-of-run cog check (`checkCogsEnded()`, `:4650-4715`) finds it ended.
- **The extent check.** Before arming, the build compares its own extent with `mon.REC_NOTE`, as the vehicle checks its
  own against `GUARD_BASE` (`SD_bus_transaction_audit.spin2:585-590`). If it does not fit, it prints `REC CAPTURE …
  win=REFUSED`, arms nothing, and the suite runs unrecorded.
- **The dump: a copy, not shared code.** The suite carries a copy of the vehicle's `dumpCapture()` and its note layout
  (`SD_bus_transaction_audit.spin2:166-179`, `:1210-1233`): the `REC CAPTURE`, `REC READING` and `REC HEALTH` lines,
  then the `REC META` and `REC RING` blocks through `utils.dbgMemDump()`.
  - **Why a copy.** Sharing it means either a new object both programs declare, which changes the vehicle's image for
    no gain of its own, or code in `isp_rt_utilities`, which changes every suite's binary and digest. The copy is
    compiled only under `WIRE_34`, which only the recording run lines define (no regression-runner build does).
  - **The format's one owner** stays `tools/rec_extract.py`'s header (its SEVERAL CAPTURES IN ONE TRANSCRIPT
    section). The copy's audit checks it against that header, and S5's first capture is graded by
    `capture_inventory.py` before any reading is taken from it.
  - The dump runs after the closing test's `showSubTestResults()` and before `suite_done := 1`, from the suite cog,
    which is in `DEBUG_COGS`. The watcher and the recorder never print, so `DEBUG_COGS` (`:176`) is unchanged; the
    cog-map note (`:174-175`) gains the watcher under the flag.
  - **A suite that does not finish.** The recording build gives the observer a budget of 300 s (`WIRE_OBSERVE_MS`),
    short of the run line's `-t`. When it runs out, the observer stops the suite cog and cog 0 freezes, dumps and
    stops the watcher, unless the suite cog had already begun its own finish; a finish runs once, on whichever cog
    starts it. The dump records which cog it ran on (`NOTE_SUITE_DONE`).
  - **`REFUSED` has three causes**, each named by the suite's note line: the extent check, a recorder that
    `mon.arm()` could not arm, and a recording never started because the suite cog was not launched.
- **The W2 software line**, printed straight after the read after returns (§2.3): `[wire34] seq=%u read after %d,
  no-answer %d, CMD12 stops %u`, where `seq` is the capture's own `seq` (so the inventory pairs the line with the
  capture in the same log; `V1.8.0-BUS-AUDIT-SCENARIOS.md` §6.8). It is hub reads only.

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
   - **Settled 2026-12-02, not his question:** his morning ruling decides it (read cause from the real path, and
     alter it only where the recording cannot reach). C6 is built through the held queue, with its own audit pair.
2. **Item 1, if three runs do not reproduce** (§2.6). The ruled method then has no further step. Does the item close
   on the three clean captures, or does Stephen name a further step? Asked now so the visit's outcome is not left
   without a ruling.
3. **△ at a power-off swap (R5),** being asked by the arbiter. If Stephen allows it, O△ (§3.4) is added to §8 as
   written; if not, H2c stays open (§3.4).
4. **Item 2's open axis (H2c), without △.** One comparison could separate H2h from boot traffic: our format followed
   by a re-init **inside the same program**, with no download between, captured by FI's window. It would need the
   formatter and the recorder in one program (FP already puts them together, so the hub fit is FP's). It is an
   added experiment, so it is not planned here.
5. **Item 5's closure and its baseline** (§6.4). If the stall does not recur, does Stephen accept the six reps and
   the controls as the closing record, or rule otherwise? And is there a way, with his hands, to hold the P2 in
   reset for one current reading (§6.2)? Without it, the 0.04 A's three readings stay together.
6. **Two stale records, the arbiter's to correct:**
   - `PUNCH-LIST.md:1007` still names "logic analyzer on the edge pins" and the intervention ladder as item 5's
     measurement; the entry's ruling (`:994-999`) supersedes it;
   - `FINAL-DRIVER-PASS-PLAN.md:45` (I2) holds `INIT-CMD12-R1-RECORDS-THE-MISFRAMED-BYTE` as "held since crossing
     159", but the driver already records the off-grid reply (§3.1).

## 11. Not checked, and the measured sizes

- **Hardware.** Nothing here has run. The ring figures and windows are arithmetic, and the per-read 0.25 ms is an
  estimate.
- **The driver's time between bytes at the init clock** is unmeasured (`:7262-7263`). The FI and FI_LATE integrity
  checks catch a window that misses, and FI_LATE has a named fallback. **Correction:** the named fallback (the
  48-poll run) is not a remedy; see the correction in §3.3 (crossing 179 reading, §1b). The grader excuses a missing
  frame only on the ring's own evidence (the reading says it wrapped and the flush segment's head was overwritten);
  the reading is then the driver's byte log.
- **What `-u` shows of DTR:** the source is not reachable from this tree.
- **Hub sizes, measured from files on disk:**
  - `SD_RT_crc_validation_tests.bin`: **161,062 bytes** as the arbiter measured it. The file on disk now reads
    161,070 bytes (2026-12-02 13:38, a rebuild against the uncommitted driver). The limit is `REC_NOTE` = `$37F80` =
    229,248, so about 68 KB remain for VAR (32 bytes in the 2026-12-01 `.lst`), cog 0's stack and C7's additions: a
    watcher stack of 161 longs, the mailbox, and the dump code. **Fits by arithmetic.** C7's run-time extent check
    is the guard.
  - The vehicle: `SD_bus_transaction_audit.bin` 107,885 bytes (2026-12-01), against the same 229,248. That leaves
    about 121 KB for the arms. FP brings the formatter object; `SD_format_card.bin` is 72,254 bytes against the
    identify's 62,662 (both 2026-12-02 13:38), so roughly 10 KB of formatter code and its buffers.
    **Fits by arithmetic.**
  - The one-shot: OBJ 405,064 + VAR 20 (`SD_bus_capture.lst`, 2026-11-30) against the 500,600 limit (memory: hub
    limit) leaves 95,516 bytes for `OS_READ_ORDER`.
  - **The RO, FI, FP, read-back and OS arms are not compiled:** they do not exist yet. Their fit is measured at their
    write, with `compile_one.sh` and each arm's `-D` line.
- **Whether `SD_INCLUDE_SPEED` touches the write path** that FP records; the formatter program does not export it.
- **Whether the runner formatted between crossing 177's 8W and 8T blocks** (`tools/logs/c177_8T.log`); S5's order
  follows the run notes, and C7's write reads the log.
- **Whether card 8 dies in every reproduction.** It died at crossing 177 and came back after a power cycle; the
  other instances' outcomes were not re-read.
- **Whether any crc_validation test needs cog 3 free** or counts free cogs; C7's write greps the suite for it.
- **The ~300 pre-November no-device logs** are classified by their burst shape, not read one by one.

---

## Appendix A — revision 1's audit items and where each is answered

| Audit item | Answer |
|---|---|
| B1 the forced limb is not carried through (§0, §2.3, §8, §9 C3, §10) | **Ruling 3:** no added tail. The limb runs as part of the unchanged suite; its wire is W2 (§2.3); §8 S7 |
| B1 Try B order | §2.3: the unchanged suite is the method; read-back rides on card 8's next seating (§2.4, §8 S7) |
| B2 freeze after the wrong read | §2.3 W1: the freeze is after the second read, with #34's own print gap; A and B both classified from the wire |
| B2 a second window on P1 | §2.3 W0, 400 µs after a stamp before P1's write |
| B2 the sector, original content, preconditions, uncovered rows, what (c) reads, replay | §2.1 the sector; §2.4 every block the suite writes there, and what (c) reads and when it cannot; §2.5 rows; the ST preconditions and the replay are withdrawn (decided) |
| B3a C6 not placed; the ring does not fit; wrong location | §3.3 FI_LATE (64 polls, 200 MHz, `WM_FLUSH`, the margin and fallback; **the margin and the fallback are corrected in §3.3**: a full-length wait may leave the frame outside the ring, the grader decides per capture from the ring, and the byte log is then the reading); §8 S1, S2, S3, S6; §9 C6 at `:21481`, `:9507` |
| B3b the cold CMD0 `$7F/$3F/$1F` | §3.1; H2g in §3.2 (wire for try 1, software for try 2); a row in §3.5 |
| B3c off-grid only after format; samples; card 7 | §3.4: card 7, format → FI baseline ×2, an identify between; △ only as O△ |
| B3d what closes the late-R1 risk | §3.4, with the states FI_LATE actually samples |
| B3e FI margin | §3.3: 200 MHz, dt 600 µs, planned on 1.658 ms of ring |
| B3f what a positive △ can and cannot separate | §3.4 O△ |
| B4 `AUDIT-READS-FAIL-AFTER-RAW-MODE-PROGRAM` | §4.2: folded in; card 25 a candidate, not shown to reproduce on this module |
| B4 the −7 by post-read CMD13 and no-CRC | H-H in §4.3, its row in §4.5 |
| B4 printing the CMD13 response; the tier | §4.4: DEBUG tier, so the wire gives it, not a print |
| B4 store and print after; a window from the phase start | §4.4 A1a, A1b, A2, three reads a window |
| B4 H-D in the same visit | §1.2, §4.3 (restated as framing), §4.4 OS, §8 S3 and S4 |
| B4 "C fails, D fails"; the re-mount row | §4.5 |
| B4 the DEBUG token print | dropped (§4.4) |
| B4 the wedge order; B reads every probe | §4.4 FP records the formatter's own capacity check; §4.6 order |
| B4 the silent half | §5.2 H-S1/H-S2; §5.3 `AUDIT_HS` last, then FI |
| B4 tries computed | §5.3 (5 tries; the bound) |
| B4 RO's geometry | §4.4 |
| B5 the other no-device episodes; the :927 mislead | §6.1 table; the punch entry is corrected (`PUNCH-LIST.md:1003-1006`); §10 Q6 |
| B5 H5b contradicted | §6.2: H5b′ narrowed against three counterexamples |
| B5 the reset baseline | §6.3, conditional on §10 Q5 |
| B5 L5 not free | §6.3 L5 = the swap's power-off |
| B5 card 25 ordering | §6.3 rep 1, after RO and FI_LATE |
| B5 the analyzer | void (ruling 1); §1.3; §6.3–6.4 host-side only |
| B5 `-u` | §6.3 (not reachable; the tree documents bytes only) |
| S C5 required | §1.4, §9 C5 with test cases |
| S re-certification | §1.5; §8 S1, the first write |
| S C6 after the frozen pass, digests | §9 C6, with its baseline after the in-flight driver commit |
| S arm exclusivity | §9 C3x |
| S ST writes on card 8 | withdrawn with the ST attempts; the suite writes only its scratch region (§2.3, §2.4) |
| S citations: `:799`, `:753`; hub figures | §3.1 `:799`; §3.3 `:753`; §11 sizes |
| S C6 heading, Q1/Q4 stale | §9 C6; §10 rewritten |
| S "cold" not pristine | the header |
| S S5's standalone cycle | §8: no non-swap cycle; O△ only at swaps |

## Appendix B — Stephen's rulings of 2026-12-02 and where they are applied

| Ruling | Applied in |
|---|---|
| 1. No logic analyzer; nothing on the module is probed (`PUNCH-LIST.md:994-999`) | header (R4; "cold" note); §0 rows 2 and 5; §1.3; §3.2 H2c; §3.5; §4.5 "C fails, D fails"; §6.2–6.4; §8; §9 item-5 row; §10; §11 |
| 2. No △ flip before release (**pending his clarification** whether a power-off-swap flip is also out) | header (R5); §0 row 2; §3.2 H2c; §3.4 (O△ described, not planned); §3.5; §6.3 (no L4); §8 (O△ only if allowed); §10 Q3; Appendix A, B3c and B3f |
| 3. Card 8 by capturing the wire on its real path, not an added experiment (`PUNCH-LIST.md:963-970`) | §0 row 1; §1.1; §2.3 (the unchanged suite, recording W1, W2, W0); §2.4; §2.5; §2.6; §2.7; §8 S5, S7 and the next power-up; §9 C0, C3, C4, C7; §10 Q2 |
| 4. Items 2 and 5 re-stated without the analyzer | §3.4, §3.5 (item 2); §6.2–6.4 (item 5), each with what its steps can and cannot separate |

## Appendix C — the two audits of revision 3 and where each item is answered

| Item | Answer |
|---|---|
| B1 S1 writes before a PSN check; its FI not cold; the rule everywhere | R6 in the header; §8 every seating (S1 opens FI, identify, then the default arm); §7 |
| B2 C0/C7 implementable: stamp variables, handshake, stamp never posted, dump (copy or shared), flag exclusion, helper-cog accounting; `-D NEIGHBOUR_56` on every run line | §9 C0 and "C7 in detail"; §2.3 (never posted, W2b); §7 |
| S1 ring span with the quiet tail; FI_LATE's margin and fallback; "of ring" | §1.1 (165,760 bytes); §3.3 (16.8%, the 48-poll fallback; FI dt 600 µs); §2.3 and §4.4 windows re-planned |
| S2 RO A1/A2 do not fit | §4.4: three reads a window, A1a/A1b/A2, with the arithmetic |
| S3 W2 cannot license "died at the CMD12" | §2.3 (what W2 can conclude; the software line; W2b); §2.5 rows |
| S4 the read-back's H2 has no baseline | §2.4 every block the suite writes to the sector, from its code; no pre-read added |
| S5 item 3 never tests the failing condition | §4.1 (the failed format put its probes back; the volume was not written); §4.4–4.6 (post-format RO and audit) |
| S6 phase B is an added replication | §4.4 FP records the formatter's real capacity check; §9 C9; C3x revises the vehicle's "what it writes" note |
| S7 drop L1 | §6.3 (the second failure came 9 min later after a fresh reset) |
| S8 H-D is framing; the uncalibrated skew test; card 25 not shown on this module | §4.3; §4.5; §4.2 |
| S9 how RO's failing index reaches OS | §9 C8 (build symbols, separate downloads); §4.4 |
| S10 FI_LATE's states; FI cannot show try 2 | §3.4 (the states actually sampled; FI_LATE added cold in S3 and after a format in S6); §3.2 H2g; §3.3 |
| S11 H5b′'s counterexamples | §6.2 |
| S12 △ pending clarification; O△ ready | R5; §3.4 O△; §8; §10 Q3 |
| M1 stale citations; driver cites HEAD; C6 seal baseline | header (HEAD note); §0, §1.5, §4.1, §4.2, §9 C5, C6; RELEASE-STATUS cites |
| M2 the off-grid record is already built | §3.1; §3.5; §10 Q6 |
| M3 FI's HEALTH against the header's rule | §3.3 (justified: the identify's driver image); §9 C1, C3x |
| M4 measured sizes | §11 |
| M5 RO and FI_LATE on card 25 before the reps | §6.3; §8 S2 |
