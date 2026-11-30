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
1. **Group B's reply-path margin.** The data token, the data CRC and the data-response token reach the byte
   primitives' rising-edge sample 1 sysclk after they change (cards 1, 2, 6 and 33 at 320 MHz). That figure assumes
   a +0 registration offset that has never been measured.
   - **If the true margin is positive,** the byte primitives stay as they are.
   - **If it is zero or negative,** group B's replies need their own timing design before the change admits group
     B. (Punch `HS-REPLY-PATH-ONE-SYSCLK-ON-GROUP-B`.)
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
   (`BUS-CAPTURE-READ-WINDOW-MISSES-A-SLOW-CARD`).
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
| 17 | A | the read capture |
| 27 | A | the second island and order dependence (sends a dummy CRC) |
| 34 | — | its first band, if it seats cleanly |

Writes go to the scratch sectors 100000 and 100001 only. `$0000_0E2F` is not in this visit; nothing is formatted.

## 3. What runs, by question

1. **Reply-path margin** (cards 1 and 33, with card 5 as the group-A control). This is a new measurement, designed at
   the desk.
   - **The method:** stay inside the spec (SCK ≤ 50 MHz) and step the SCK half-period at a fixed sysclk, with the
     read delay set by the model for the group.
   - **What moves:** the card launches a fixed time after the falling edge, so each step moves the reply's setup by
     about one sysclk against the sampling edge.
   - **The reading:** the step where the token reads begin to fail, together with a capture at the step before it,
     gives the registration offset and the true margin.
   - **What gets recorded per step:** the token, timeout and CRC outcomes separately, so a reply failure cannot be
     confused with a data failure.
2. **Rejected-write recovery** (cards 25 and 5).
   - **First:** the write sweep's health check prints its write status, token, code and resend count, and its read
     status.
   - **Then:** a recovery arm forces one CRC-rejected write at pad 2. It prints the card status that follows, then
     writes at pad 4 and reads back, printing each step.
3. **Pads 2 and 6** (cards 5, 25 and 4): one write capture at pad 2 and one at pad 6, at 320 MHz, each complement-
   written over the pattern, as in crossing 167's write capture. A build knob sets the capture's pad.
4. **Switch back** (cards 25 and 33): the census prints, on every path, the 64-byte switch block and group 1 of the
   confirm query.
5. **Card 27:** the known-pattern sweep at 320 MHz, forward and reverse, and the REINIT arm (re-initialise before every
   cell); then a capture at its second island.
6. **Busy** (cards 5 and 9): the write sweep's default-speed arm next to the High-Speed arm at the same clock, with
   busy times compared pad for pad.
7. **Card 17:** the pattern-read capture with the window placed from the data token (or long enough for its access
   time).
8. **Card 34:** identify, then the known-pattern sweep at 320. If it does not initialise cleanly, ask Stephen first.

Every card block starts with the identify (the PSN check).

## 4. Desk work before the seal (each item audited under the certification rule)

1. The reply-path instrument (§3.1), with its self-test and its pre-registration: the predicted failing step for each
   group if the offset is +0, and what each other outcome would mean.
2. The write sweep's health-check lines, and the recovery arm (§3.2).
3. The capture's pad knob (§3.3) and the read window (§3.7). Check the DEBUG gate for every new arm.
4. The census's switch block and confirm-answer lines (§3.4).
5. The W4 desk reading.
6. **Every planned reading traced to the line its instrument prints on its failure path,** as well as on success
   (the crossing-167 planning gap).
7. Every step's pre-registered prediction, run once at the desk on a fixture where one exists. The sheet's expected
   text is copied from the instrument's format strings, not typed (crossing 167's `lba=100_000`).
8. **The sheet's stop rows:** for an operator-fixable cause, ask Stephen first ("is board 2 powered?"). No flip
   mid-visit except on his word.
9. Sheet, seal, audits, flip.

**Expected size:** nine cards, about eight swaps, under two hours.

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
