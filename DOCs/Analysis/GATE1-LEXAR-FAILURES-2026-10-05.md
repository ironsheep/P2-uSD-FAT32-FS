# Gate 1 on the RED Lexar: a single-bit data flip and a stress stall

**Tasks:** «#205» (gate-1 certification, plan §8), «#207» (data integrity), «#208» (multi-cog hang). **Date:** 2026-10-05,
container-side. **Status:** symptom set gathered and hypotheses labelled. **No root cause is named**, and this document does not
claim one.

**Source:** crossing 59 (hand-back `65f6aea`), transcript `tools/logs/sweep_261004-181324.txt`, sealed source `6fd3172`,
`pnut-ts` v1.55.8, first program after a power cycle. Verdict `FAILED SUITES (2)`: 27 suites green, 634 pass / 1 fail,
closing audit 23/23, every reformat OK.

## 1 · Symptom set

| # | what | log |
|---|---|---|
| F1 | **fatchain #1:** after overwriting clusters 0-1 of a 3-cluster file in place, ONE sector read back with `Value mismatch at 14: got $F5 expected $E5`. `$E5` is the cluster-1 overwrite value, so the sector is in cluster 1. XOR `$10`: **one bit**. SETUP passed (every write returned 512). Only the first mismatch per sector is printed, so the rest of that sector is unknown. The file is deleted by the test, so the sector cannot be re-read | `SD_RT_fatchain_tests_261004-182712.log:43-48` |
| F2 | **This is the first single-bit flip in any log.** The census of every `Value mismatch` line on disk (8 lines, 2026-03-16 to today) has no other data-dependent single-bit flip. The March `$10` at offset 512 appeared for both the all-`$00` and the all-`$FF` pattern, so it was structural, not a flip | survey, 2026-10-05 |
| F3 | fatchain #1 has failed before in sweeps 260830, 260903, 260911 and crossing 44, but as SETUP failures or a failed mount. Today's is the only one with SETUP passing and a content flip | sweeps named |
| S1 | **stress #1 "Reader integrity during concurrent write":** cog 3 printed two `MAILBOX DESYNC` lines, `cmd 35 (WRITE_H) sent seq 24 got echo 24` and `sent seq 27 got echo 27`. Their DETAIL lines read `pb_cmd_at_wake 35` and `wakes` one above `atn_sent` (24 vs 23, 27 vs 26). Then 109 s of silence, and **no observer tick after t=5 s** | `SD_RT_stress_tests_261004-183320.log:47-53` |
| S2 | Before the tests, cog 1: `cmd 32 (CREATE) sent seq 5 got echo 4`, `pb_cmd_at_wake 0`, `atn_sent 5 = wakes 5` — the other branch | `…183320.log:36-37` |
| S3 | **Not new.** `MAILBOX DESYNC` with echo = sent − 1 appears on 2026-09-12 in dirhandle (4 lines) and async (2). 16 stress logs end in a timeout, the first on 2026-08-27 | survey |
| P1 | **fatchain and stress fail in the same sweep four times:** 260830-151915, 260903-140711, 260911-233253 and today. fatchain runs 16th, stress 27th | sweeps named |

## 2 · What reading establishes

- **The write direction has no CRC protection in normal use.** `mount()` leaves CMD59 off (`cmd_crc_on` reset at
  `src/micro_sd_fat32_fs.spin2:10971`; `setCommandCRCChecking`'s own doc, `:3088-3091`), so the card ignores the CRC-16 the
  driver sends after each data block (`:12879`, `:12903-12904`). A bit flipped on MOSI during a write burst is stored, and every
  later read returns it with a CRC that matches. **F1 fits that exactly.** The read direction is protected: the host checks
  the card's CRC-16 before the cache tag commits (`:12038-12051`, `:12098-12099`), and `cardWarnings() = $00` on this card.
- **Spec §7.2.2** (`DOCs/Specs/Part1PhysicalLayer.txt:27476-27493`) says the SPI interface starts in CRC OFF and that the
  *"Host should enable CRC verification before issuing ACMD41."* ⚠ The extracted text names only *command* CRC bits as
  "don't care" in CRC OFF. It does not say whether CRC ON makes the card check *data-block* CRCs (the `101` data-response code,
  `:29045`, is not tied to a mode). **That is a property to measure, not to assume.**
- ⚠ **`setCommandCRCChecking()`'s documentation** (`:3087-3125`) says CMD59 governs the CRC-7 on command frames and is silent
  on write data. If the measurement shows CRC ON also makes the card check data CRC-16, that comment omits the most
  important thing the switch does — a user-affecting comment defect (doctrine overlay, D5).
- **Today's fix `6fd3172` touches no hub buffer.** It adds pin-mode statements outside the PASM burst blocks. During a write
  burst it changes MISO from a smart-pin receiver to a plain input; the card drives MISO while selected. No mechanism for a
  single data bit is visible in it, and it is not exonerated by one sample either.
- **S1's arithmetic:** `pb_cmd_at_wake 35` means cog 3 woke while the worker still held its command, and `wakes > atn_sent`
  means that wake had no worker `COGATN` behind it. The caller then reads status and releases `api_lock` while the worker is
  still busy, and the worker's real `COGATN` stays pending and wakes the next `WAITATN` early. That would keep the offset at +1,
  which is what the two lines show.

## 3 · Hypotheses — labelled, none confirmed

**The flip (F1)**
- **H1 — a bit flipped on MOSI during one write burst and was stored, unchecked** (OPEN, leading). Fits the unprotected
  direction, one bit, one sector.
- **H2 — today's pin change shifted something electrically or in time** (OPEN). One sample, no baseline of its own.
- **H3 — the card stored it wrong internally** (OPEN). Indistinguishable from H1 without the CRC-ON reading below.
- **H4 — a flip after the read CRC check, or a stale cache** (OPEN, weakest). Every copy after the check is in the worker cog,
  and no stale-tag path serves one sector with one bad byte.

**The stall (S1-S3)**
- **H5 — a stray attention reaches a caller cog, so its first `WAITATN` returns before the worker answers** (OPEN, leading).
  The lock is then released under a busy worker, which is where a later deadlock or a collision on the bus would come from.
- **H6 — the observer's silence is a whole-chip stall** (OPEN): the parked «#167» shape reads as silence too.

## 4 · The discriminating measurements, cheapest first

1. **Does CRC ON make this card check write data?** Write a block with the driver's CRC-16 deliberately wrong, once with
   CMD59 off and once on. `101` with CRC ON and `010` with it off answers it; `010` both times means the card does not
   protect data even when asked. Needs a TEST_HOOKS arm that corrupts `crc_sent` (container-buildable).
2. **If it does:** fatchain and write_integrity repeated with CRC ON, counting the driver's write-CRC rejections (the
   `DATA_CRC_ERROR` count). A rejection is a wire flip caught: **H1**. Clean runs with mismatches still present: **H3/H4**.
3. **H5:** at each caller cog's start and before its first `send_command`, read `POLLATN`. A pending attention before the cog
   has sent anything names a stray; the next question is its sender. D6: the read sits outside the timed path, at the
   caller's entry.

## 5 · Crossing 60 (hand-back `92d62e8`) — the write direction is unprotected by default, and CMD59 protects it

RED Lexar `$3354_9024`, build `011e90b` (driver `6fd3172`), every run green:

| reading | log |
|---|---|
| **CMD59 OFF** (the mount default): bad-CRC raw write → status `0`, token `$05`, read-back **512 bytes as written: the card STORED the corrupt block** | `SD_RT_crc_validation_tests_261004-204153.log:62` |
| **CMD59 ON:** the same write → status `-5`, token `$0B`, read-back **512 bytes as seeded: the card DISCARDED it** | `…:63` |
| stress with the attention probe: self-test `1 1 0` ×3, every probe `0`, **no desync, no stall** in 3 runs | `SD_RT_stress_tests_261004-204236/204307/204339.log` |
| fatchain 2/2, no mismatch | `SD_RT_fatchain_tests_261004-204417.log` |

- **MEASURED: in every configuration the driver ships, a write's data CRC is not checked by the card.** A bit flipped on the wire
  during a write is stored, and every later read returns it with a matching CRC. **H1 is the only hypothesis for F1 that needs
  nothing new**, but it is not confirmed: no run has caught a flip in the act.
- **MEASURED: CMD59 ON makes this card check write data**, so the spec's CRC ON mode covers data blocks, not only command frames.
  ⛔ `setCommandCRCChecking()`'s documentation (`src/micro_sd_fat32_fs.spin2:3087-3125`) describes it as command-CRC-7 only and
  omits this — a wrong comment in shipping source (doctrine overlay D5), and **its fix goes with whatever default is chosen.**
- **The driver does not retry a CRC-rejected write** (`writeSector`, `DATA_CRC_ERROR` → `E_WRITE_REJECTED`), unlike the read
  path's CRC retry. With CMD59 on, a wire flip becomes a visible `-5` that leaves the old data in place; with a retry it would
  become a recovered write.
- ⚠ **A card flagged `CW_NO_DATA_CRC` is sent `$FFFF` in the write CRC slot** (`:12900-12901`), so CMD59 ON would make it reject
  every write. Any default-on rule must exclude those cards, as `setCommandCRCChecking` already excludes `CW_NO_CMD_CRC`.
- **H5 is unanswered, not answered `0`:** the stall did not reproduce with the probe built in, so no probe reading coincides with
  a desync. Probe-built and default stress differ only in instrumentation outside the timed path.

## 6 · Crossing 61 (gate-1 restart at `b45c340`, CRC on by default) and crossing 62 (position vs CRC mode)

**Crossing 61** (`270b669`, `sweep_261004-221003.txt`): every named CRC reading fired as pre-registered, but **`FAILED SUITES
(4)`, all silent at 121 s** — multicog (worker `-40`, then ~1 KB of raw bytes every 5 s), cogcwd (cog 1 on cmd 35 seq 51, worker
`phase=dispatch cmd=35` frozen, 60 s WEDGE banner), stress (silent at #1), defrag (cut mid-line). Suites 1-23, 26, 28 green. Worker
stack deepest 166/256, unchanged.

**Crossing 62** (`77e60d4`, build `34362c7` with the measurement arm `-D SD_TEST_CRC_DEFAULT_OFF`, power cycle first, each suite
default then CRC-off, alternating; md5s differ):

| suite | default (CRC on) | CRC off |
|---|---|---|
| multicog | 16/16 (0.6 min after the cycle) | 16/16 |
| cogcwd | **WEDGE in #4, 1.6 min after the cycle: cog 1 on cmd 35 seq 125, `phase=dispatch cmd=35 marks=769`, unchanged to the timeout** | 5/5 |
| stress | 5/5 | 5/5 |
| defrag | 14/14 | 14/14 |

- **Position is OUT as the explanation.** The one failure came 1.6 min after the cycle; every later run passed.
- **The CRC-on default is NOT established as the cause.** One wedge against one pass is n=1, and crossing 59's cmd-35 desyncs
  happened with CRC off. CRC-on may change the rate; it is not shown to be necessary.
- **The constant across crossings 59, 61 and 62 is cmd 35 (`CMD_WRITE_H`) under two caller cogs** (stress cog 3; cogcwd cogs 1
  and 3).
- **What the frozen phase means, by reading `fs_worker` (`src/micro_sd_fat32_fs.spin2:6147-6215`):** the worker never sleeps on
  attention. It spins on `pb_cmd`, so a lost wakeup cannot strand it. `WP_DISPATCH` is written when a command is latched, and
  `WP_IDLE` when it is answered. A frozen `dispatch cmd=35` with frozen marks therefore says **the worker took `WRITE_H` and
  reached no later convergence point** — no sector read or write entry, no chain hop, no answer. Either a loop in the
  write-handle path with no phase mark, or a worker that is no longer executing.

**H7 (OPEN, leading) — the worker is stuck inside the `CMD_WRITE_H` path before its first sector operation**, in a loop or wait the
phase instrument cannot see. **Discriminator:** phase marks at the convergence points inside the write-handle path (entry, buffer
copy, cluster allocation, each flush), then cogcwd repeated on the default build.

## 7 · H7 read against the code — the wedged command should take microseconds

Both cogcwd wedges were a SHORT APPEND to a handle `createFileNew` had just returned (c61 #3: 9 bytes; c62 #4: 2 bytes). On that
path `do_write_h` allocates nothing, flushes a clean buffer (no I/O), runs its `repeat while count > 0` once and copies — no sector
operation, so no phase mark between `WP_DISPATCH` and `WP_IDLE`. Every loop and wait on the path is bounded or marks when it does
I/O; there are no worker-side locks, `WAIT`s or unconditional `debug()`s; `checkStack` runs BEFORE `WP_DISPATCH` and prints before
it halts (neither seen). So **H7 as stated is expected to die**: the worker is not in an unmarked loop of the code as written.

**What is left, all OPEN:**
- **H-wild — the worker is executing, but not the code as written** (corrupted control flow, stack or interpreter state; one unaudited
  candidate is state left behind by the previous command's inline PASM).
- **H-halt — the worker cog stopped** (a corrupted return out of `fs_worker` stops a `cogspin`'d cog).
- **H-params — the worker ran `do_write_h` on another caller's parameters** (read after the latch; H5's early wake would release
  `api_lock` under a busy worker). Cannot freeze anything on its own.
- **Stranded caller — the worker answered and the caller never woke** (H5 family).

**The instrument (`isp_rt_utilities` + driver, MAILBOX_CHECK only):** eight new phase codes through the write-handle path —
`wrh-entry` (handle), `wrh-accepted` (count), `wrh-alloc`, `wrh-flush` (buffered sector), `wrh-advance` (cluster), `wrh-loop`
(bytes remaining), `wrh-copied` (position), `wrh-returned` (result) — and a `cog=running|STOPPED` reading of the worker cog on
every WORKER line, the only reading that separates a halted worker from one spinning where no mark is.

## 8 · Crossing 63 (hand-back `75d17ac`, build `05f0e66`) — the instrument is live and the wedge did not come

Six runs on the red Lexar, 3.5-5.2 min (lower bound) after a power cycle: `SD_RT_cogcwd_tests` ×5 (3 default, 2
`-D SD_TEST_CRC_DEFAULT_OFF`) and `SD_RT_stress_tests` ×1. **All six 5/5, `END_SESSION` reached, zero `FAIL`/`WEDGE`/`DESYNC`
lines** — confirmed here against all six logs (`SD_RT_cogcwd_tests_261005-123931`, `-124000`, `-124019`, `-124037`, `-124056`,
`SD_RT_stress_tests_261005-124124`), not taken from the hand-back. Worker stack `guard=intact` on all six (cogcwd depth 65, stress
70, of 128).

**The reading is the pre-registered "no wedge in any run".** Two things it does and does not establish:
- **It establishes the instrument works:** every WORKER line carries the new `cog=running` field, and stress's mid-run tick showed a
  live phase (`read-fat sector=16_427 marks=8_211`). A future wedge on `05f0e66` will print a position, not a silence.
- **It does NOT establish the wedge is gone.** The cogcwd default arm wedged once in c61 and once in c62; here it ran 0 of 3. No fix
  has landed, so by `CLAUDE.md` zero tolerance the defect stays open. Two readings fit equally and this crossing cannot separate them:
  the rate is low, or the +600 B of marks moved a race (a timing-sensitive H-params / stranded-caller shape would do exactly that).
  No run fell inside the first 3.5 min after the cycle, where c62's wedge landed (1.6 min).

## 9 · «#207» re-read: the symptom set is wider than "N·cBytes+1", and nothing since half A has failed

Stephen asked whether «#207» can be **proven** still to need a fix. The census of every failing `SD_RT_write_integrity_tests` log on
disk says the task's framing is narrower than its evidence (doctrine overlay D1, a candidate list is not a symptom set):

| log | failed tests | verdict |
|---|---|---|
| `260830-144414` | #11 | OTHER |
| `260831-140853` | #10, #11 | OTHER |
| `260903-142438` | #9 (+3 more) | OTHER |
| `260912-190623` | #2, #5, #7, #8, #9, #10 | OTHER |
| `260912-233537` | #6, #8, #9, #10, #11 | OTHER |
| `260913-033016` | #8, #9, #10, #11 | OTHER |
| `260922-184829` (violet `$0000_0F14`, `8213362`) | #10, #11 | OTHER |
| `260922-191214` (red Lexar, `8213362`) | #11 | OTHER |

- **Not only N·cBytes+1:** #8 (cBytes−1), #9 (cBytes) and the sector-boundary tests #2/#5/#6/#7 have all failed.
- **Failures concentrate in the LARGEST files.** #8-#11 write 64-128 sectors per file, three files each; the sector-boundary tests
  write one or two. That is the shape of a **per-sector fault rate**, not of a boundary-logic bug.
- **Crossing 60 (§5) measured a mechanism with that shape:** with CMD59 off — the default until `b45c340` — the card STORES a
  bad-CRC write. Every failure above predates `b45c340` and the SCK fix `6fd3172` (task «#209»).
- **Since half A (`b35047f`) the suite is 5 of 5 green, all on the red Lexar** (`260922-213720/213742/213803`, `261004-182648`,
  `261004-222333`); it has not run on `$0000_0F14` since. No failure has ever printed its values.

**Leading reading (OPEN, not confirmed): «#207» was write-direction wire corruption, now covered by CRC-on + retry and/or by
`6fd3172`.** Passes cannot prove it — before either fix the suite also passed about half its runs on `$0000_0F14`.

**The discriminator (crossing 64): three arms of the SAME test file (`5dd5e535…`), alternating, on `$0000_0F14`:**

| arm | build | role |
|---|---|---|
| OLD | `.claude/c64-old/` = `git archive 8213362` + today's test file; driver md5 `0ac1371f…` | **positive control** — must fail ≥1 of 4 or nothing below counts |
| SCK-ONLY | today, `-D SD_TEST_CRC_DEFAULT_OFF` | `6fd3172` alone |
| TODAY | today's default | the shipping build |

Container md5s of the three `write_integrity` binaries differ (`b8fa0707…` / `6efde4e8…` / `cc4e1778…`).

| reading | means |
|---|---|
| OLD fails, TODAY 0/4 | fixed by something between; OLD's printed bytes name the mechanism (flip vs structure); SCK-ONLY says which change |
| OLD fails, SCK-ONLY fails, TODAY 0/4 | CRC-on + retry is what covers it — then the WIRE fault itself is still live and is a named defect of its own |
| TODAY fails | live on the shipping build; its offset/expected/actual is half B's symptom |
| OLD 0/4 | **no control** — the rate fell or the card changed; nothing is concluded, and that is reported |

## 10 · Crossing 64 (hand-back `0acff86`) — neither defect reproduced, and the OLD arm's failure is ours

All 31 transcripts were read here (16 Lexar, 15 violet; OLD logs under `.claude/c64-old/tools/logs/`), not taken from the hand-back.

**«#208» — 0 wedges in 15 cogcwd runs** (12 Lexar, 3 violet), **7 of them started inside 3.5 min of a cycle** (0.3-3.2 min), every
one `cog=running`, `WORKER STACK depth=65 guard=intact`. Tally on the cogcwd default arm: **before the `05f0e66` marks, 2 wedges in 2
default runs** (c61, c62); **after them, 0 in 18** (c63 3, c64 15). The rate before is n=2 and cannot be called a rate, but 0/18 at a
2/2 prior is not what "the rate is merely low" predicts. **Leading reading (OPEN): the +600 B of marks moved a timing-dependent race**
— the shape H-params and the stranded caller (§7) would both have. Discriminator: the same suite on `34362c7` (the c62 build, the
last without the marks) alternating with `05f0e66`, from a cycle.

**«#207» — the positive control did NOT fire.** The OLD arm (driver `8213362`, the build that failed #10/#11 on this card on 09-22)
passed **every content test, #1-#12, 4 of 4**. Its one failure, #13 at `2` where `0` was expected on both the write and the read
status, is **an artifact of how the arm was built, and the error is the container's**: at `8213362` `writeSectorsRaw` and
`readSectorsRaw` returned a **sector count** (`RAW_COUNT = 2`); task 200 made them return a **status**, and today's test asserts
the status. The arm was verified to COMPILE and its binaries to DIFFER — not that the test's contract matched the old driver. So the
pre-registered row that fired is **"OLD 0/4 — no control, nothing concluded"**. SCK-ONLY and TODAY were 13/13 ×4 each on violet;
TODAY 13/13 ×4 on the Lexar.

**What this does establish:** the 09-22 content failure does not reproduce on the driver it occurred on, on the card it occurred on,
with today's test. So the variable that changed is **not the driver**: what is left is the test file and framework (today's vs
`8213362`'s, 131 lines plus `isp_rt_utilities`), the host/harness, or board/card state. **Discriminator: the pure `8213362` tree —
its own test, its own framework — on `$0000_0F14`.** Fails → the test-side changes since then hide it or fixed it (either way a named
difference to read); 0/4 → «#207» is not reproducible by any build, and its remaining evidence is the 09-22 logs alone.

## 11 · Crossing 65 (hand-back `79ce95e`) — gate 1 at `05f0e66` on both cards: the worker cog DIES, at different points

Transcripts `sweep_261005-135153.txt` (Lexar, `FAILED SUITES (4)`, 572/3) and `sweep_261005-143437.txt` (Gigastone 8GB `$0001_B9D5`,
`FAILED SUITES (15)`, 293/1). The hand-back's census is `79ce95e`; the lines below were re-read here from the logs.

**Symptom set (OPEN — gathered, not explained):**

| # | what | log : line |
|---|---|---|
| K1 | **The worker cog is STOPPED, latched on `OPEN_READ`:** `WORKER: phase=dispatch cmd=30 marks=153 … cog=STOPPED`, caller cog 4 seq 46, three caller cogs live, within 5 s of #10's launch; unchanged to `-t` | Lexar `SD_RT_multicog_tests_261005-141329.log:108` |
| K2 | **The worker cog is STOPPED inside a FAT read:** `WORKER: phase=read-fat sector=8_224 marks=222 … cog=STOPPED`, caller cog 1 on `CREATE` (cmd 32) seq 47; preceded 4 s earlier by `Cog3 INIT $0000_0FA8 $0000_1960 jump` (the test's second cog) | 8GB `SD_RT_cogcwd_tests_261005-151928.log:60-63` |
| K3 | **Six cogs (3, 5, 4, 0, 6, 7) print `INIT $0000_0000 $0000_0000 jump` within 91 ms**, then raw bytes on the debug port, at the start of error_injection #20 | 8GB `SD_RT_error_injection_tests_261005-144947.log:162-167` |
| K4 | Further `INIT` lines nobody launched: `Cog4 INIT $0000_0000 $0022_CFE4 jump` (read_write), `Cog0 INIT … load` twice in 48 ms (multihandle) | 8GB read_write `…145813.log:78`; multihandle `…150416.log:112-113` |
| K5 | **Values that cannot be true:** `count=4_294_967_295`; `in-flight cog 8_335 … desyncs so far 15_739`; DESYNC echo `3_675_832_368`; `Pass: 1, Fail: 0` then `-> FAIL`; `Test #0_000_…`; empty `Test Group:` | 8GB cogcwd, multicog, directory, async, directory, read_write |
| K6 | **A content mismatch:** stress #3 *Both cogs read same file simultaneously* `main mismatches 1` — 7 ms after the second reader cog's `INIT` | Lexar `SD_RT_stress_tests_261005-141432.log:62-65` |
| K7 | cogcwd #4/#5 `openFileRead` → `-7` in a CWD where the file was just created (two cogs) | Lexar `SD_RT_cogcwd_tests_261005-141344.log` |
| K8 | read_write: all 49 tests pass, then instead of the totals a binary flood, one line per ~330 ms, to `-t` | Lexar `SD_RT_read_write_tests_261005-140725.log:330-332` |
| K9 | 8GB crc_validation mounts, prints `bDummyCrcCard = 4_256_170_080` (Lexar: `0`), starts no test; worker `idle`, `cog=running` | 8GB `…145202.log:30` |
| K10 | The 8GB is far worse (15 vs 4), its first failure at error_injection; preflight fsck reclaimed lost chains | both transcripts |

**What the set says before any hypothesis:** the worker stops at two DIFFERENT convergence points (dispatch; inside a sector read),
so this is not one code path wedging (§7's H7 is dead; H-halt fired). K3/K4 — cogs restarting with zero or garbage PTRA/PTRB — and
K5 — test-framework DAT values that no code writes — are the signature of **hub RAM being written where nothing should write**, or of
**a cog executing something that is not its program** (a Spin2 interpreter running corrupt bytecode executes `COGINIT`/`COGSTOP` like
any other). Both cards, every failure involving ≥2 driver-calling cogs or an error-path test. Stack guards read intact throughout,
which narrows but does not exclude a stack cause (task «#182», `b119ef9`: a guard on the wrong side reads intact forever).

**Hypotheses (all OPEN):** **HW1** a wild hub write from a DMA or fast-path site — a streamer or `WRFAST` left running or re-armed
with a stale address/count after an expiry or an error return; **HW2** a stack overrun that the guards cannot see (wrong side, or
a cog with no guard); **HW3** a cog stopped by id — a `COGSTOP`/`COGINIT` with a stale, `-1`-derived or reused cog id (test framework or
driver); **HW4** corrupt bytecode/object image (a dedup split or an overwritten method table). **Discriminator: by reading first** —
every `COGSTOP`, `COGINIT`, streamer `XINIT`/`XCONT`, `WRFAST`/`SETQ`-block-write and computed hub write in the driver and in
`isp_rt_utilities`, with what each does on an expiry or error return.

### 11.1 · The reading (survey agent, re-checked here) — no site found that explains K1-K10

- **Driver:** one `cogspin` (`:1994`) and one `COGSTOP(cog_id)` (`:2063`, guarded, `cog_id := -1` after). `fs_worker` is a `repeat`
  with no exit; no `ABORT`, no `cogstop(cogid())`. Every streamer burst (`:12172`, `:12497`, `:13074`, `:13123`, `:13165`, `:13507`) is
  bounded by `POLLXFI`/`DJNZ` and ends in `XSTOP` on expiry — **no path returns with DMA running.** No `SETQ` block write, no
  `WRLONG`/`WRBYTE` through a computed pointer in any inline PASM; the only PASM hub writes are the `WRFAST #0,p_buf` bursts (512 B).
  So **HW1 has no candidate writer in the driver by reading.**
- **Harness:** the timeout path (`SD_RT_multicog_tests.spin2:774-781`) leaves a still-running worker running and clears its roster
  entry; the next launch at that index reuses **the same stack slot** while the old cog may still be on it — **two cogs on one stack.**
  Real, but it needs a prior timeout: **K1's worker died 5 s into #10, with no timeout before it, so this does not explain K1.**
- **Below `cog_stack`** (`:1395`) sit two `BYTE` flags; no bulk buffer adjoins the stack's unguarded bottom end.
- **Not settled by reading:** whether a pending `WRFAST` after an expiry is flushed harmlessly by the interpreter's next `RDFAST`;
  why the worker in multicog (`DEBUG_COGS = %11`) vs every other suite (`$FF`) behaves alike.

**Consequence:** reading has run out of candidates for "who wrote hub RAM / who stopped the cog". The symptom set (cogs STOPPED at
arbitrary points, cogs restarting with zero PTRA, framework DAT holding impossible values) is what corrupted shared hub RAM produces,
and the next step is an instrument that **names the address and the moment** hub RAM changes where nothing should write: a per-1 KB
checksum of the program image (code, bytecode, method tables, the debugger's region) taken by the observer cog at every tick, which
prints the first block whose checksum changed and the tick it changed on. The block's address names the object; the time aligns it
with the suite's own lines; the extent says whether it is a 512 B burst, a stack, or a scattered write.

## Revision history

- 2026-10-05 — created from crossing 59's hand-back (`65f6aea`) and the symptom census of every log on disk.
- 2026-10-05 — §8 added from crossing 63 (`75d17ac`): 6 of 6 green, no wedge, instrument live.
- 2026-10-05 — §9 added: «#207»'s full symptom census and the three-arm discriminator for crossing 64.
- 2026-10-05 — §10 added from crossing 64 (`0acff86`): no wedge in 15; the OLD arm's #13 failure is a count-vs-status artifact.
- 2026-10-05 — §11 added from crossing 65 (`79ce95e`): gate 1 red on both cards; the worker dies (`cog=STOPPED`) at two points.
