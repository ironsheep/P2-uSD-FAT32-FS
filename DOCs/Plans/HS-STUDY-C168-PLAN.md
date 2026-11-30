# Crossing 168: the last High-Speed measurement visit, then the change and its certification — plan (2026-11-29)

**What this document is.** The plan for the final High-Speed bench visit and the desk work it needs. It covers task
«#286» (reads) and «#287» (writes). It follows crossing 167's return (characterization §8.5). It records what was
decided and why, so a session picking up cold can build the visit without re-deriving it.

**Where the findings live.** `DOCs/Analysis/HIGH-SPEED-TIMING-CHARACTERIZATION.md` owns every reading and the model.
That document becomes the full High-Speed study across the catalog (§6 below). This plan cites it.

**Stephen's words that decide this plan (2026-11-29):**
- *"we do the final short bench run, then make all the changes, and then certify all the changes. We want to be
  fully informed on making those changes."* The regression roster, with the High-Speed integrity suite on every
  High-Speed card at the selected delays, is the final certification.
- *"All symptoms that affect high speed should be something we're trying to understand as we finish the high speed
  feature."* (`.claude/doctrine-overlay.md`, D5.) So this visit carries every unexplained High-Speed symptom, not only
  the two that decide the change.
- On an attended run, a physical problem is a question to him before any stop rule fires (overlay, D10 attended run).

---

## 1. What the visit must answer

**A. It decides the change** (the driver change cannot be sized without these):
1. **Group B's reply-path margin** (method and predictions in §3.1). The data token, the data CRC and the
   data-response token reach the byte
   primitives' rising-edge sample 1 sysclk after they change (cards 1, 2, 6 and 33 at 320 MHz). That figure assumes
   a +0 registration offset that has never been measured.
   - **If the true margin is at least one sysclk through 320 MHz,** the byte primitives stay as they are.
   - **If it is less,** the byte path's sample moves later, to a point that suits both groups, before the change
     admits group B (the decision rule is in §3.1; punch `HS-REPLY-PATH-ONE-SYSCLK-ON-GROUP-B`).
2. **Card 25 after a CRC-rejected write.** After pad 2's rejected writes, the shipped pad 4 failed its
   store-and-read-back at every clock (punch `TX-SWEEP-HEALTH-CHECK-STOPS-CARD-25`). If the driver's resend or
   recovery strands this card, users can hit it with any pad, because a CRC-rejected write can happen in ordinary
   traffic.

**B. It understands each remaining High-Speed symptom:**
3. **Why pads 2 and 6 lose on cards 5 and 25 only** (punch `TX-PAD-TOOTH-IS-CARD-DEPENDENT`).
4. **The switch back from High-Speed reads unconfirmed on cards 25 and 33** (punch
   `CMD6-SWITCH-BACK-CONFIRM-RULE-UNMEASURED`). This matters to production too: a hand-set clock leaves High-Speed
   through the same switch back.
5. **Card 27's second passing island, one bit late, and its order dependence** (characterization §3.4).
6. **Write busy of 4–5 ms against about 1 ms** (cards 5, 9 and 10 at High-Speed). The desk reading already points to
   card programming: every card's busy is flat from 200 to 340 MHz and groups by family (characterization §5.1).
   The default-speed comparison confirms it.
7. **Card 17's read capture**, missing because the window closed before its data
   (`BUS-CAPTURE-READ-WINDOW-MISSES-A-SLOW-CARD`). Not in this visit (§3.7): an instrument gap, not a High-Speed
   symptom.
8. **Card 34's band**, which has never been read.

**Settled at the desk, not on the bench:**
- **The capture's W4 departure** (MOSI not low before the write burst, on every card). Read the capture against the
  code first; the expectation is the likely error.
- **The old `attemptHighSpeed()` returns −7 entry** is card 1, a group-B card failing the verify at the shipped
  delay. It is explained by the group-B launch, and the change resolves it.

## 2. The cards (by their 1–35 number only)

| card | group | why |
|---|---|---|
| 5 (violet) | A | the reference; pads 2/6 lose; busy comparison. Start and end on it |
| 1 | B | reply-path margin; the −7 card |
| 33 | B | reply-path margin; switch back; the near-twin of 25 |
| 25 | A | the rejected-write question; pads 2/6; switch back |
| 4 | A | a passing card for the pad 2/6 capture comparison |
| 9 | A | busy comparison |
| 27 | A | the second island and order dependence (sends a dummy CRC) |
| 34 | — | its first band, if it seats cleanly |

Writes go to the scratch sectors 100000 and 100001 only. `$0000_0E2F` is not in this visit; nothing is formatted.

## 3. What runs, by question

1. **Reply-path margin** (cards 1 and 33, with card 5 as the group-A control).
   - **Why not the half-period:** the driver floors the half-period at 4 sysclks (`recompute_clock_state()`), and
     every High-Speed clock from 200 to 340 MHz already runs at hp=4. So the half-period cannot be stepped down.
   - **The method, as built:** the byte primitives that read every reply byte can be made to sample one step earlier
     (`debugSetByteSampleEdge(FALSE)`: P_SYNC_RX X[5] = 0, "A sampled just before the B edge was registered", against
     X[5] = 1, "coincident with"). Under that knob:
     - **Reads:** the known-pattern sweep at 200, 250, 300, 320 and 340 MHz (`-D REPLY_PREEDGE`). Each admitted cell's
       two reads sample pre-edge; the entry stays on-edge.
     - **Writes:** the High-Speed write sweep at 320 and 340 MHz (`-D REPLY_PREEDGE`). The walk's R1, data-response
       token, busy poll and read-back sample pre-edge; the entry and the health check stay on-edge.
   - **What moves:** a card launches a fixed time after its SCK edge, so the setup that leaves, in sysclks, shrinks as
     the clock rises.
   - **The comparison:** each card's K320 (on-edge) is run in the same block.
   - **Pre-registration** (written before the visit):
     - **The assumption:** group B launches a fixed time after the SCK **falling** edge, and group A after the
       rising edge. The 320 MHz captures show both (§8.5 of the study): group B's transitions at fall + 3 sysclks,
       group A's at rise + 3.
     - **The inputs:** `--reply-setup` puts group B's reply transitions 1 sysclk before the captured SCK rise, with
       the registration offset c assumed 0. That is a launch about 9.4 ns after the falling edge.
       - On-edge setup is about 2.1, 1.7, 1.2, 1.0 and 0.8 sysclks at 200, 250, 300, 320 and 340 MHz.
       - Pre-edge setup is one sysclk less: about 1.1, 0.7, 0.2, 0.0 and −0.2.
     - **What counts as a fail at a clock:** the pre-edge sweep shows `ENTRY-ADMITTED-READ-FAIL`,
       `ENTRY-ADMITTED-MISREAD` or `PASS-RETRIED` on a cell inside that clock's on-edge band, where the on-edge
       sweep (K320, or crossing 167's band at that clock) was clean.
     - **If c ≈ 0:** group B passes pre-edge at 200 and 250 MHz and fails at 340 (−0.2). At 300 (0.2) and 320 (0.0)
       it may pass or fail cell by cell.
     - **If c ≥ about +0.2 sysclk:** group B passes pre-edge at every clock. That proves on-edge setup of at least
       about 1 sysclk at 340 MHz. It bounds c from below and does not measure it.
     - **Group A (card 5)** passes pre-edge at every clock in either case, with a reply setup of about 5 sysclks.
     - **Neither outcome measures group A's on-edge hold** (no sample later than on-edge exists). That side rests on
       the captures.
   - **What it decides:**
     - **A fail at 300 or 320 MHz:** group B's on-edge reply margin within the formal range is under one sysclk. The
       change moves the byte path's sample later, to a common point that suits both groups. Their windows overlap
       at −1..+3 about the captured rise, centred at +1, so a sample at +1 leaves 2 sysclks to each edge.
     - **A fail at 340 only:** the margin is at least one sysclk to 320 MHz and under one at 340. The byte path stays
       for the formal range, and 340 is decided with Stephen.
     - **A pass at every clock:** the margin is at least one sysclk, and the byte path stays as it is.
2. **Rejected-write recovery** (cards 25 and 5).
   - **First:** the write sweep's health check prints its write status, token, code and resend count, and its read
     status.
   - **Then:** a recovery arm reproduces what the pad walk did before card 25's health check failed:
     - pad 2 writes sector A and sector B with the walk's own seeds;
     - the health check's own write follows, then one more write at the shipped pad, then a read of sector B.
     - After every step it prints the card's status (CMD13) and the write's R1, as well as the token, code and
       re-sends.
   - **Its limit:** the rejection comes from the pad-2 setup violation, not from a forced CRC error. A rejected
     block is a rejected block to the card, and the driver re-sends it the same way, so the result stands for any
     CRC-rejected write. A forced-error control (`setTestForceWriteError`) needs a test-hook build, and is a later
     visit's step if this one shows a stranded card.
3. **Pads 2 and 6** (cards 5, 25 and 4): one write capture at pad 2 and one at pad 6, at 320 MHz, each complement-
   written over the pattern, as in crossing 167's write capture. A build knob sets the capture's pad
   (`-D CAP_TXPAD_<n>`).
   - **Pre-registration:** the host's wire is the same on every card (§5.2 of the study). So the expected result is
     identical timing on cards 4, 5 and 25 at the same pad, and the loss on cards 5 and 25 is then on the card's
     input side.
   - The capture shows the setup and hold each pad leaves. It cannot show the card's internal sampling.
4. **Switch back** (cards 25 and 33): the census prints the switch block even when the switch back is unconfirmed
   (under its own key), and group 1 of the mode-0 query both before the switch (the control) and after the switch
   back (the confirmation).
5. **Card 27:** the known-pattern sweep at 320 MHz, forward and reverse, and the REINIT arm (re-initialise before every
   cell); then a read capture at its model delay.
   - **Why that capture is enough:** `cap_measure.py --eye` computes, from one capture, what a read at every delay
     would return, the +12 island included. No capture at the island itself is needed.
   - **The known-pattern sweep** shows whether the island survives a sector that can show misalignment.
6. **Busy** (cards 5 and 9): the write sweep's default-speed arm at 320 MHz, beside crossing 167's High-Speed busy
   times on the same cards.
7. **Card 17: not in this visit.** Its read eye needs a capture window placed from the data token, which no
   instrument has yet. Two options were considered and dropped:
   - **an extra re-read:** the sector was already read three times before the capture;
   - **the existing late window (`ARM_AT_BURST`):** it opens at an arbitrary bit phase, so the decoded block is
     misframed and the eye cannot be read.

   Card 17's reads and writes pass at every clock (crossing 167), so the missing eye is an instrument gap, not a
   High-Speed symptom. It is recorded on punch `BUS-CAPTURE-READ-WINDOW-MISSES-A-SLOW-CARD`.
8. **Card 34:** identify, then the known-pattern sweep at 320. If it does not initialise cleanly, ask Stephen first.

Every card block starts with the identify (the PSN check).

## 4. Desk work before the seal (each item audited under the certification rule)

1. The reply-path instrument (§3.1), with its self-test and its pre-registration: the predicted failing step for each
   group if the offset is +0, and what each other outcome would mean.
2. The write sweep's health-check lines, and the recovery arm (§3.2).
3. The capture's pad knob (§3.3). Check the DEBUG gate for every new arm.
4. The census's switch block and confirm-answer lines (§3.4).
5. The W4 desk reading.
6. **Every planned reading traced to the line its instrument prints on its failure path,** as well as on success
   (the crossing-167 planning gap).
7. Every step's pre-registered prediction, run once at the desk on a fixture where one exists. The sheet's expected
   text is copied from the instrument's format strings, not typed (crossing 167's `lba=100_000`).
8. **The sheet's stop rows:** for an operator-fixable cause, ask Stephen first ("is board 2 powered?"). No flip
   mid-visit except on his word.
9. Sheet, seal, audits, flip.

**Expected size:** eight cards, seven swaps and the return to card 5, under two hours.

## 5. After the return

1. Analyse every log, and stop for Stephen (overlay D8).
2. Then make every change in one pass:
   - the §8.3 per-group read delay, with the baseline read kept at the default-mode delay
     (`HS-ENTRY-BASELINE-AT-THE-HS-DELAY`);
   - the entry check's verify sector, which must be able to show a misaligned read;
   - any reply-path design that §3.1 calls for;
   - any recovery fix that §3.2 calls for;
   - the write pad confirmed as fixed pad 4 (characterization §5 and §8.5).
3. Audit and gate the change.
4. Certify it: the regression roster, with the High-Speed integrity suite on every High-Speed card at the selected
   delays.

## 6. The High-Speed study document

`DOCs/Analysis/HIGH-SPEED-TIMING-CHARACTERIZATION.md` grows into the full study of High-Speed across the catalog
(Stephen, 2026-11-29). It covers both the read and the write side, in as much detail as each needs:
- what was measured;
- what was found;
- what was decided and what is worked around;
- which cards support High-Speed and why, and which do not;
- how the cards vary in their support and their responses.

It is brought up to date before this visit's seal, and again at its return.
