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

## Revision history

- 2026-10-05 — created from crossing 59's hand-back (`65f6aea`) and the symptom census of every log on disk.
