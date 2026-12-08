# Rework spec, audit round 1 (2026-12-08): findings to fold into DRIVER-BUS-REWORK-SPEC.md

Two independent auditors read the spec:
- **W:** wire and state correctness, 15 findings.
- **C:** completeness and consistency, 25 findings.

The arbiter checked W1, W2, C1 (= W4) and C6 against the source. Each item gives its correction; fold every one. Line
numbers are spec lines unless marked `src`.

## Must fix: recovery would be wrong on a healthy card, or in the card-25 case

1. **W1. The proof read can be a cache hit.** `readSector` skips the card when `sector == LONG[p_cache]` (src 22212).
   Invalidate the scratch tag (set it to -1) **before** R8, or force a miss.
2. **W2. The deliberately wrong CRC can be a token.** `(!calc | $8080)` can produce `$FC`, `$FD` or `$FE`. Use
   `(!calc & $3F3F) | $8080`: every byte is then in `$80..$BF`, never a token, never `$FF`, and never a command start.
   Do not use `badCrc := $FFFF` on an expired burst: compute the CRC from `p_buf` before the drain at every site.
3. **W3. Legal replies at the last sector are judged as failures,** and the retry would repeat them deterministically,
   leading to a power-cycle verdict. Judge every phase by one rule:
   - confirm the end on R1 alone (`$00`, or `$04` when no operation is open);
   - treat STATUS bits as request-level;
   - keep the source's tolerances: `$00 $80` OUT_OF_RANGE on a read ending at the last sector (src 23149–23168); R1
     `$40` with STATUS `$80` after a write's last block (src 24545–24585); an out-of-range error token in the stop slot
     when the read ended on the last sector;
   - carry `lastBlockOutOfRange()` and its write twin into `endCard`.
4. **W12 (with W3).** After `$0D`, STATUS carries the cause bits by design (7.3.3.1, 7.3.4), so "`$04` plus a clean
   CMD13" is unreachable. Use the same single rule as W3, and keep `$0D` request-level (`E_WRITE_REJECTED`).
5. **C1 = W4. No busy wait or drain ahead of init's CMD12.** src 21374–21377, 21326–21329 and 22054–22058 say why: an
   empty socket or a cold card reads 0 before CMD0, and a streaming card shows data. Keep CMD12 unconditional and
   first. Any drain comes after it, and is advisory, with no state change at its end. Init's busy check keeps today's
   rule: it waits only when the first CMD0 reply is `$00`, and at its limit the CMD0 retries follow.
6. **C7. `PH_UNKNOWN` must assume a stream first.** Use the `PH_READ_STREAM` re-alignment and `bIdle=FALSE`, then fall
   back to the idle form. Otherwise a stream's data byte is taken as the stop's R1, which is the card-25 case.
7. **W5. A run of `$FF` proves nothing about a stream.** The spec allows up to 100 ms of `$FF` between blocks, and data
   contains `$FF` runs. Use the run only to end a held-low busy. Base every "the card stopped" decision on CMD12's R1
   plus a clean CMD13. Remove the run as proof from `PH_UNKNOWN`, H3, the init drain and `sampleLine`; `sampleLine`
   only decides whether to try a recovery. Say this in §2.1.
8. **C13 = W8. Keep the preselect's release-shape rule.** Wait out `$00` and `(v & (v+1)) == 0`, the release shapes.
   Only a byte that fails that test is a stream.
9. **C6. `recoverCard` R4 restores 400 kHz.** `applySPISpeed` overwrites `current_spi_target_hz` (src 20366). Save the
   target and the high-speed state before R2.
10. **W6. `drainWriteBlock` stops at the first `RX_EXPIRED`,** leaving the state UNCONFIRMED with no further traffic.
    Use `sp_read_ff` / `sp_poll_ff`, which already stop on an expiry.
11. **W10. Reselect CS before H3.** `endCard` ends with CS high, and a deselected card does not show busy. Also: H3 at
    its limit. Today's code sends CMD0 anyway ("the only reset there is", src 25929–25932). Decide this, and state what
    the next `start()` does with a card left un-reset.
12. **W11. No recursion.** Inside `endCard` and `recoverCard`, a CMD13 anomaly raises the state to UNCONFIRMED and
    returns; it never runs a nested `endCard`.
13. **W14. The state is a lattice:** READY < UNCONFIRMED < NEEDS_POWER_CYCLE. Within a command it may only be raised;
    only `recoverCard`'s proof and `initCard`'s full success lower it. A ceiling path raises CS and clocks a byte before
    it returns. C4 must not accept "assigns `card_state`" as a valid exit. List the transition for a ceiling hit while
    the state is already UNCONFIRMED.
14. **W13. The power-cycle history must survive `start()`.** A new session's first card action is the same
    `sampleLine` gate. Define READY at mid-init: it is set only on `initCard`'s full success.
15. **W9 = C2. The wrappers and `cmdWithCRC()` gate on NEEDS_POWER_CYCLE on entry.** They return
    `E_CARD_NEEDS_POWER_CYCLE` with no wire traffic. Specify UNMOUNT in that state: free the handles, clear the mounted
    flag, send nothing. The same applies to the unwrapped CMD6 switch-back and `setOptimalSpeed` in `do_unmount()`.
16. **C8. The hand-back ends its busy wait with an explicit CS raise and one clocked byte** before CMD59/CMD0. Do not
    rely on `cmdWithCRC()`'s lead byte, which is clocked with CS low if CS is already low.
17. **W7. One deadline per command,** shared by `endCard`, `recoverCard` and the retry. State the worst case per command
    in the spec, and make sure a near-ceiling wait early in a command shortens the later ones.
18. **W15. Define `last_calc_crc`:** where it is stored and who sets it. It does not exist in the source.
19. **W, also.** `initBusyWait` uses a clock span (`clkfreq/1000*ms`, src 22074), which overflows 32 bits past about
    12.6 s at 340 MHz. Any wait re-pointed at the ceiling of up to 60 s must use the millisecond counter.

## Ordering, tests and checkers

20. **C3. Step order:**
    - `E_CARD_NEEDS_POWER_CYCLE` goes in S1.
    - S2 changes the five tests that expect `E_CARD_BUSY` (crc_validation 2768; error_injection 2738, 2813, 2886,
      2901), or keeps the old returns until the fold. Say which.
    - The hooks come before the tests that use them.
    - The stack is measured after the recovery caller and its hooks exist.
    - `crc_mode_known` comes before H4.
    - The `card_wedged` fold is not left in parallel for eight steps.
21. **C4. The I8 end-of-test check must not read the driver's belief.** Use a wire check through a test hook: CMD13
    with the preselect, requiring a clean R1 and STATUS, then `$FF`. Alternatively assert through the recorder.
22. **C5. The framework probe and the declared counts.** There are 41 suites. Per-test check counts are exact, and
    `declareSuite` and `declareScores` come from transcripts. Say how the end-of-test check is declared without
    re-baselining every suite from hardware (for example, one separate score outside the per-test counts). Cover the
    README per-suite table, the totals, the NOT RUN and skipped rule, and the card-dependent range tests.
23. **C9. The recorder API** is `arm(trig, param)`, `trigger()`, `finish(msLimit)`, `dump(seq, suiteDone)`. `arm()`
    clears the previous recording. Dump after each window around #23, #24 and #29, or use one window.
24. **C10. Every §3 change names the test that would fail without it.** Give one row per change: its test and its hook.
    That includes the preselect cases, the CMD13 preselect, `BUSY_DONE_RUN`, `drainWriteBlock`'s CRC refused, the
    multi-block write expiry and no data response, `PH_WRITE_REFUSED` with `$08`/`$04`, H3/H4/H5, `crc_mode_known`,
    and the R1, R2, R3, R4 and R5 rows C10 lists.
25. **C11. `getTestFramesSent()`:** list where it increments, or count at the byte primitive.
26. **C12. Unwrapped commands are retried once after a proven recovery,** as the settled design says. Do not leave this
    as an exception.
27. **C14. Expose every count the state model keeps.** `hs_lost_count` does not exist yet, so define it. Keep the
    reason for the last recovery readable after the state returns to READY.
28. **C15. The raw-upgrade mount test** needs a forced recovery *failure* to reach `initCard()`.
29. **C16. The checkers:**
    - C5's variable set includes `crc_status` and `release_status`, and covers `fs_worker`.
    - C4 requires CS high, not a state assignment.
    - C2 checks that the failure sites call `endCard`.
    - Name where the `.py` checkers run in the gate. The gate globs `check_*.sh`, so wrap them or add them to
      `check_self_tests.sh`.
30. **C17. The `E_CARD_WEDGED` alias.**
    - `isp_format_utility.spin2` 3013 and 3060 have case labels on it, with text at 3014–3017.
    - `isp_fsck_utility.spin2` 754 and 762.
    - `DOCs/Utils/SD-FORMAT-UTILITY-THEORY.md`.

    Update them all, and avoid duplicate case labels.
31. **C18.** Add 6515–6517 to §5.1. The writers of `card_wedged` also include src 23002, 24030, 24041 and 24505–24507.
32. **C19. The idle flush:** clear `recovery_spent` there and apply the end-of-command invariant.
33. **C20. Gate placement:** after the mode enforcement and the "already mounted" early path. No `recoverCard` in
    MODE_NONE.
34. **C21. `setBusyCeiling`:** name its `CMD_` code and its gate treatment. `clearWaitRecords()` runs on the worker,
    not from the caller's cog.
35. **C22.** Reconcile the audit doc's "`stop()` sends nothing" with H1's line sample. The spec stands: a sample is not
    traffic.
36. **C23. A gate recovery should not use up the call's one recovery.** Decide, and say so.
37. **C24. R5-A1, the pins floating onto the boot flash lines.** This is user-affecting. Record a decision: document
    it, or keep CS driven high until a defined point.
38. **C25 / W15. Verify the scratch-cache cleanliness claim** per caller (`storeSector` is entered with HF_DIRTY set,
    src 23215). If unproven, make the proof read use a dedicated buffer.
