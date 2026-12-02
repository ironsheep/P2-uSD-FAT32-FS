# Morning list for Stephen — 2026-12-02

Written the night of 2026-12-01 by the desk session working «#299» (the bench was down; nothing was asked overnight).
These are the decisions waiting for you. They are asked **one at a time, in prose**, in the order below. Each is put to
you as a self-contained packet when we start. This list is only the queue; the packets are written when asked, from
the live records.

> **Ruled 2026-12-02 afternoon, grouped, in one message from Stephen (at his request).** Each answer, in his words,
> is on its punch entry. In brief:
> - Accepted: SDSC unrun.
> - Closed with nothing to do: SU01G.
> - Thermal: one plain line, and the heat study is parked.
> - Demo shell: audited, one driver, accepted.
> - Fix: SWALLOWED place 2, and `start()` during a posted `stop()`.
> - Studied, abnormal-only, so one documenting sentence: compaction settle.
> - Studied, choice back to him: the preallocated chain.
> - Closed, no harness defect: debug after `stop()`.
> - Asked back by him: the capacity check's cost and why the case exists.
> - D10: all out, with three rows to explain.
> - Wire-items design: no △ flip, no analyzer on the Edge pins, and card 8 measured by capturing the wire on the
>   real path. Revision 3 applies these.
>
> **Still open from this list:** his answers to the capacity-check question, the preallocated-chain choice and the
> three D10 explanations; item 3 (the next bench's scope) and item 4 (the certification cut).

## The queue

1. **The rulings of «#295».** The task's text calls them nine. They are the rulings at the top of
   `CLOSE-OUT-REMAINING-2026-12-01.md` §7, plus two newer ruling entries on the punch list. The packets count them
   exactly when they are written:
   - the charter's D10 out-of-scope list;
   - SDSC unrun;
   - the SU01G answer;
   - the aging and thermal disclosure (D9);
   - the singleton shape (6f);
   - one release-time acceptance packet;
   - the not-reproduced closures;
   - `START-DURING-A-POSTED-STOP-RETURNS-SUCCESS`, which is on the punch list and not in §7;
   - `FORMAT-CAPACITY-CHECK-CATCHES-ONLY-A-POWER-OF-TWO-WRAP`, which is on the punch list and not in §7.

   Several of them decide whether a desk fix or a bench measurement exists at all, so they come first.
2. **The five unexplained wire items: DECIDED 2026-12-02 (Stephen) — all five are measured to cause in this
   release.** They came from its own burn-down and catalog runs, so none is left open. Four are measured with the bus
   monitor; the board that stopped answering downloads needs a host-side measurement. They are the core of the earliest
   pointed bench (item 3). The items are the punch entries
   `MAX-ENDURANCE-ZERO-READ-AFTER-REFUSED-WRITES`, `CARD-22-READS-FAIL-AFTER-A-GOOD-FORMAT-THEN-SILENT`,
   `CLOUDISK-1680-UNDEFINED-DATA-RESPONSE-AND-AUDIT-READS`, `BOARD-STOPPED-ANSWERING-DOWNLOADS-AFTER-CARD-25-MULTIBLOCK`,
   and the "unexplained" note on `INIT-CMD12-WAITS-ONE-SECOND-FOR-AN-R1-IT-IGNORES` (why a card gives no R1 in one
   session and answers in another).
3. **The burn-down's pointed scope (Phase D).** Which named items the next small bench closes, on which cards, and in
   what order. The pool is in `CLOSE-OUT-PLAN-2026-12-01.md` Phase D, re-scoped last night to your 12-01 words.
4. **The final certification, cut to essentials.** What the one certification at the final seal must run: which
   suites, which configurations and shipped programs, on which cards, and what is dropped from the full 7-hour shape.

## Added 2026-12-02 evening (from «#300», the wire-items measurement design, revision 2, audited)

Asked one at a time, in this order:
- **A (posted 12-02):** may the bench ask you to flip △ with the board POWERED if the download stall recurs (ladder L4)?
- **B:** may #34's forced token-wait limb (the host sees `$FF` over a real `$FE`; charter §2.1) run as the tail of card
  8's seating? It is designed either way; your ruling decides whether it is built and run.
- **C:** the logic analyzer on P58-P63 and the reset line, attached at the swap into card 25, kept armed for later
  visits if the stall does not recur; which edge pin carries reset, and can the P2 be held in reset for a baseline
  current reading?

## Added overnight: may need your word, depending on the above

- **The init CMD12 bound has one risk only the bench can settle.** The init's CMD12 R1 wait is now 17 bytes, not
  1 s. A card that answers after byte 17 (out of spec) now reads `$FF`, and its late `$01` could reach the CMD0 that
  follows. The measurement is an identify across the cards in their next seatings, comparing each card's `cmd12R1`
  with its earlier logs, plus the Lerdisk/Cloudisk warm-run protocol. This is a measurement, not a ruling. It is
  listed here because it should ride on whichever pointed bench you choose in item 3.
- **The fsck suite's hub headroom (for information, no decision).** It fell to 228 bytes after the night's
  shared-object changes. It was restored to 2,788 bytes overnight by sharing sector buffers that disjoint test cases
  used, with no test moved (`FSCK-SUITE-HUB-AND-STACK-HEADROOM-UNMEASURED`). It is still thin. Nothing yet stops a
  suite from creeping toward the limit; a headroom check over every suite's listing is proposed in the planning-gap
  paragraph of 12-01.

## Candidate first pointed bench (a DRAFT for item 3; not sealed, not flipped)

Every line is drawn from a named punch entry's verify-by from the night's commits. The mount and format entries name
**both golden cards** (8 GB and violet), so they close only when both run. The wall-clock figure for each line is
quoted from its last transcript when the sheet is sealed; none is estimated here.

| Run | Cards | Closes | Why it must run |
|---|---|---|---|
| `SD_RT_mount_tests` | 8 GB, violet | `INIT-CMD12-WAITS-ONE-SECOND-FOR-AN-R1-IT-IGNORES` | test 92, and the changed init path every mount uses |
| identify | each card seated | the same entry's late-R1 risk | compare `cmd12R1` with the card's earlier logs |
| `SD_RT_format_tests` | 8 GB, violet | `CAPACITY-CHECK-DROPS-…`, `FORMAT-TESTS-*` | tests 88, 89, 91 and 92 are new or rebuilt, 90 and 93-97 renumbered; 89 and 92 are NOT RUN on a dummy-data-CRC card |
| `SD_RT_fsck_tests`, `SD_RT_fsck_windows_tests` | 8 GB | `FSCK-SUITE-HUB-…`, `COVERAGE-GAPS-…` | the buffers are shared now; the loop walk's time is measured here for the first time |
| async, lifecycle, session, coherence, register suites | 8 GB | `COVERAGE-GAPS-…` | new tests, which have never run on a card |
| `SD_RT_speed_tests` | card 25 or 33 | `COVERAGE-GAPS-…` (test 32) | needs a card the table records as switching to High-Speed AND sending a real data CRC |

Left out on purpose: the full regression, the catalog, and the configuration builds (Phase D is pointed; certification
runs once at the final seal). Your choice in item 3 can cut this further. An 8 GB-only visit, for example, leaves the
mount and format entries open until violet runs.

## What the night did (for the packets' context)

Its state is in `RELEASE-STATUS.md`, *RESUME HERE*, and in «#299»'s `CLOSED:` line. This file is not that record.
