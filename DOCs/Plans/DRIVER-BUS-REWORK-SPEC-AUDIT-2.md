# Rework spec, audit round 2 (2026-12-08): findings and arbiter rulings to fold

This was a fresh reader, after round 1 was folded. It found 9 items. The arbiter checked item 1 against
`tools/check_worker_deadlines.sh`. Every item carries an arbiter ruling (2026-12-08, for Stephen's review); fold each.

1. **No GETMS()/GETSEC() anywhere** (erratum E3, TIM-9; `check_worker_deadlines.sh` fails on any). Every deadline in
   §2.1.1, §2.5.4 and the §7.1 hook becomes a `GETCT()` start plus a clocks span, compared with `+>=`, as
   `probeDataCrc` does (src 26054–26065). A span longer than one counter wrap (13.4 s at 320 MHz; less at 340 MHz) is
   accumulated in whole-millisecond steps from the lower long, as `waitBusyComplete` already does (src 24948–24950).
   State this for the episode budget, whose ceiling setting runs to 60 s.
2. **R6 never calls `initCard()` or `settleDefaultSpeed()`.** If the high-speed restore fails, recovery continues at
   default speed: `hs_lost_count` is incremented, the reason is recorded, and the proof runs at default speed. That is
   bounded, and the state is still lowered only by the proof. State the rule for `do_unmount()`'s own
   `settleDefaultSpeed()` call: it runs in no recovery, and it is reached only when the state is READY.
3. **The budget clip only ever shortens recovery waits** (inside `endCard`/`recoverCard` when run as recovery). It never
   shortens a primary command's class wait. `recovery_spent` and the episode are scoped per top-level API call, or per
   idle-flush pass. They reset at the dispatcher's command start and at the idle flush's start.
4. **One residual bit-7-set byte before an R1 is normal** (CARD-BEHAVIORS B14/D11; today `RF_OFF_GRID`). Only a run of
   more than one non-`$FF` byte, or a bit-7-clear data-like pattern where no R1 can be, is "streaming". Give
   `sendCmd13Transaction()`'s exact two-value return for the new case, and update `do_debug_raw_command()`
   (src 25334–25335) and `debugRawCommand`'s doc.
5. **The hand-back steps run under an internal flag** (`handback_active`). It bypasses the entry gate, cannot call a
   wrapper, and cannot start a recovery. The state and `hand_back_status` are published after the last H-step.
6. **The end-of-command catch-all is called explicitly** at the end of `do_idle_flush()` and in the `CMD_STOP` arm,
   before the hand-back, since neither reaches the dispatcher's finalisation. UNMOUNT is covered.
7. **Step order and discriminating tests.**
   - Reorder §8 so each step's tests depend only on earlier steps.
   - Each test for R1-F7, R2-F13 and R2-F2, and every test that asserts a recovery, also asserts `card_state_reason`
     and a hook count proving that the new path ran.
   - Add the mutation rule: at the step's close, the implementer disables the behaviour (a scratch build only, never
     committed) and confirms that its test fails. This applies only where a test can run, which is on the bench; at
     the desk it is recorded as owed to the instrument reads.
8. **Unlisted callers, tests and documents.** List each, and name the step that changes it:
   - `stop()` callers: `isp_format_utility.spin2` 1855–1859; `SD_card_identify.spin2:309`; `SD_format_card.spin2:115`;
     `SD_performance_benchmark.spin2:653`; `SD_demo_shell.spin2`. Each treats non-SUCCESS as a failure. Under the new
     rule, a hand-back that could not leave the card idle **is** a failure for these programs, and their messages must
     say "the card was not left idle; remove and reinsert it".
   - The `E_CARD_WEDGED` readers: format utility 1463, 3013–3016, 3060 and 3097; `isp_fsck_utility.spin2:762`. Keep
     value -11 as the alias. Rewrite their text to the new meaning. Have no case list both names.
   - `getWriteTimeout()`'s doc (src about 6975–6990) and `SD_RT_register_tests.spin2` 778–780 with
     `WRITE_TIMEOUT_DOC_MS` (line 209): both change with the new write ceiling, in the same step.
   - `seed_fault_expected.json` targets on `card_wedged` text (lines 5279, 5290, 5320, 5350, 5360, 5370): re-target them
     to the new state code in the step that removes `card_wedged`, so the seed-fault gate stays meaningful.
   - The declared counts (`declareSuite`, `EXPECT_FIXED_CHECKS`, `declareScores`) move in the same step as each new
     test.
9. **Smaller items.**
   - **`init_raised`:** a flag, not a state. Define it. The first-CMD0 `$00` path ends as today (`initBusyWait`, then
     the CMD0 retries, then E_NO_CARD or the existing wedge relabel). State each.
   - **CMD55 to its ACMD:** one convention everywhere, one CS-low transaction from CMD55 through the ACMD's reply, as
     init does today. Every exit, the CMD55 error exit included, ends with `endTransaction()`. `sendAppCmdPrefix()`
     loses its bare `pinh(cs)`. Update the `cmd()` comment and the theory doc at 902.
   - **The drain response form:** `drainWriteBlock`'s test checks the response form `xxx0sss1`, not only the status.
   - **The `retry_owed` loop:** at most one retry per recovery; state the bound.
   - **Measure first:** add step S0b before any growth. Record the `.lst` headroom (500,600 − OBJ − VAR), the DEBUG data
     size against the 16 KB cap, and the worker stack depth. Re-measure at the step that adds `recoverCard`'s caller
     and at the close.
   - **`$FD` may be ignored by some cards after a refused block (B5):** no end is confirmed by `$FD` alone; CMD12's R1
     plus CMD13 confirms it.
   - **Checkers C1–C5 each get a seeded-miss self-test,** like `check_worker_deadlines.sh` 51–70, registered in
     `check_self_tests.sh`.
