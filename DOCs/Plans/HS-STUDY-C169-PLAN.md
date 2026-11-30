# Crossing 169: the two open High-Speed symptoms, on three cards — plan (2026-11-30)

**What this document is.** The plan for one short bench visit before the High-Speed driver change. It covers task
«#286». It follows crossing 168's return (characterization §8.6). It records what was decided and why, and what each
reading will mean, written before the visit.

**Where the findings live.** `DOCs/Analysis/HIGH-SPEED-TIMING-CHARACTERIZATION.md` owns every reading. Crossing 168's
plan, `DOCs/Plans/HS-STUDY-C168-PLAN.md`, still owns the change that follows (§5 there).

**Stephen's words that decide this plan (2026-11-30):**
- *"We need A on the decision. Bench is down for tonight, so your goal is to do the preparation for Bench A so when
  we wake in the morning, we'll be able to run that right away."* A is: one short visit to work the two open
  symptoms to cause, then every change in one pass, then one certification.
- *"It sounds like we need diagnostics on 25 and 33 as well, so we can understand if they change and when they
  change … I'm wondering if there's an alternative way to be working under spec and asking that question, and maybe
  the card answers well in this other way."*
- On card 34: one failed sector does not rule a card out. If it runs again, its writes go to several free-space
  sectors far apart. **Card 34 is not in this visit.**

---

## 1. What the visit must answer

1. **Why card 25 is stranded after a rejected write** (punch `TX-SWEEP-HEALTH-CHECK-STOPS-CARD-25`). After three
   CRC-rejected sends at pad 2, the next write at pad 4 is accepted, its read-back waits out the 100 ms start-token
   timeout, and every command after it answers R1 = $04 until re-init. Card 5 recovers. A CRC-rejected block can
   happen in ordinary use at any speed, so this is user-affecting until it is explained.
2. **What the switch back from High-Speed leaves the card in** (punch `CMD6-SWITCH-BACK-CONFIRM-RULE-UNMEASURED`).
   Cards 25 and 33 answer function 1 to the confirm query after the driver's switch back. Every exit from High-Speed by
   command goes through that switch back.

## 2. The cards

| card | group | why |
|---|---|---|
| 5 (violet, seated) | A | the control for both questions: it recovers from a rejected write, and no control card has run the switch-back sequence |
| 25 | A | the stranded card; answers function 1 after the switch back |
| 33 | B | answers function 1 after the switch back; the near-twin of 25 in the other group |

Order: 5, 25, 33, then 5 again for the closing identify. Two swaps and the return. Writes go to the scratch sectors
100000 and 100001 only. Nothing is formatted.

## 3. The instruments

### 3.1 The recovery arm, extended (`diagnostic-tests/SD_tx_phase_shmoo.spin2 -D RECOVERY`)

Every crossing-168 step and line stays as it was, so the two visits compare line for line. Added:
- **A detail line after every write and read:** the last command's R1 and opcode, the R1 latency and polls, the byte
  before the command frame, the read's last token, and the last CMD13's word. The raw CMD13 bytes are on the
  card-status lines.
- **Step 6:** a CMD12 (stop transmission) probe, its R1, the card status, and a read of sector B. If the card is
  stuck in the data-sending state of the CMD17 that timed out, CMD12 ends it.
- **Step 7:** re-initialise (CMD0), then read sector B and the card status. A re-init recovered card 25 at
  crossing 168. This step shows it inside the same transcript.
- **Variants** (each its own build):

| knob | what it changes | what it separates |
|---|---|---|
| none | the crossing-168 sequence | the reproduction, with the detail lines |
| `REC_NO_REJECT` | step 1 skipped | does pad 4 then read strand card 25 with no rejection before it? |
| `REC_FORCED_1` | step 1 is one write at pad 4 with its first CRC inverted (the re-send lands) | does ONE rejected send, the ordinary field case, strand it? |
| `REC_FORCED_3` | step 1 is one write at pad 4 with every attempt's CRC inverted | three rejections with a clean wire: is it the rejection, or pad 2's timing? |
| `REC_FORCED_3`, no `TX_HS` | the same at default speed | is it High-Speed only? |
| `REC_CMD13_AFTER_REJECT` | a CMD13 after step 1, before step 2 | does a status read after the rejected write clear it? |
| `REC_RESEND_CMD13` | the driver sends a CMD13 between each rejection and its re-send (only where a re-send follows: not after the last rejection, not to a busy card) | the candidate fix: does a status read before the re-send prevent it? |
| `REC_RESEND_GAP` | the same place as `REC_RESEND_CMD13`, the same 16 bytes of clocks in a CMD13's chip-select pattern (2 deselected, 14 selected) and no command | the control for `REC_RESEND_CMD13`: is it the status read, or only the gap? |
| `REC_STOP_AFTER_TIMEOUT` | a CMD12 straight after a read-back that failed, before any CMD13 | is the card held in the timed-out read's data state? |

The forced-CRC variants use the driver's test-hook tier (`setTestForceWriteError()`), which sends a truly wrong CRC on
the wire, so the card's `$0B` is its own verdict. That tier also compiles hook checks into the command, CMD13 and
register paths, so those builds' timing is not byte-for-byte the other builds'. The comparison between them is by
outcome, not by timing. The hook inverts only the CRC sent, so a card whose init did not turn CRC checking on stores
the block intact, and the step says `INCONCLUSIVE`.

One known limit: a forced build's step 1 writes the bytes plain RC's step 1A writes, so on a card a plain RC left
holding them, step 1's own read-back cannot show a write that was acknowledged and not stored. Steps 2, 3 and 5 can,
since each build's step-2 seed is its own.

Step 6 reads at the card group's model read delay (still in High-Speed on the High-Speed builds), and step 7 at the
shipped settings after the re-init, so a read failure in either is about the card, not about the read delay.
Step 7's re-init is more than a CMD0. `stop()` sends CMD59(0) when CRC checking is on and a CMD0; `initCard()` then
sends a CMD12 and a CMD0. A recovery at step 7 is credited to that sequence, not to CMD0 alone (S9 likewise).

The `RECOVERY ARM` line now ends "see the header for the steps" (crossing 168: "five steps"). Every other
crossing-168 line is unchanged. The new detail and status lines add about 1–2 ms of serial printing per step, which
crossing 168 did not have. A plain RC that does not reproduce card 25's strand is read with that in mind.

### 3.2 The switch-back sequence (`diagnostic-tests/SD_hs_switchback.spin2`, new, read-only)

It writes nothing. At the default clock, after every step it asks the mode-0 query (every group `$F`, which changes
nothing) for the current group-1 function, and reads the card status:
- S0 the control;
- S1 the switch to High-Speed, then S1b the query, which shows whether the switch to High-Speed took effect (no
  crossing-168 instrument asked this);
- S2 an uncached read;
- S3 the switch back exactly as the driver sends it (`$80FFFFF0`), with its own answer printed;
- S4 the query after 100 ms; S5 another uncached read; S6 a second switch back;
- S7 **another way of asking, in spec:** mode 1 with function 0 in every group (`$80000000`; function 0 is every
  group's mandatory default);
- S8 the mode-0 query about function 0 (`$00FFFFF0`);
- S9 a re-init (CMD0, which §4.3.10 guarantees returns every function to default), then the query and a read;
- **`-D SB_NO_READS`** sends nothing on the bus between the switch to High-Speed and the switch back (no S1/S1b
  query or status read, no S2 sector read), and skips the S5 and S9 sector reads. The switch back is then measured
  with no default-clock transaction on a card in High-Speed timing before it (one that strands the card would
  confound everything after it);
- S10 the driver's own path, `readSwitchResultRaw()`, with its control, confirm and the switch back's own answer.

**`-D SB_TAIL_CLOCKS`, the other in-spec way.** Part 1 §4.3.10: *"CMD6 function switching period is within 8 clocks
after the end bit of status data."* The driver raises CS straight after the CRC bytes. This build gives 16 clocks
with the card still selected after every switch and switch back.

### 3.3 The wire (`diagnostic-tests/SD_bus_capture.spin2`, two new knobs)

- **`CAP_AFTER_REJECT`** (cards 25 and 5): in High-Speed at 320 MHz, the recovery arm's step 1 (writes at pad 2 to
  sectors A and B, which the card rejects), then a write of the pattern at pad 4, all uncaptured. A pad 2 that was not
  rejected prints `INCONCLUSIVE`, and with High-Speed not active the pre-writes are skipped. Then the capture:
  - **the read:** the read-back's CMD17, its R1 and what the card sends after it, about 717 µs of it;
  - **with `WRITE_CAPTURE` and `ARM_AT_BUSY_RELEASE`:** the uncaptured pad-2 writes to sectors A and B (rejected), then
    the captured write of the complement at pad 4: the window opens on its busy release and holds the driver's CMD13
    after it.
  - Between the last uncaptured write and the captured transaction there are a few milliseconds of debug printing and
    the capture cog's start, where the recovery arm has none. A card whose state changes with time could differ
    between the two instruments.
- **`CAP_AFTER_SWITCHBACK`** (cards 25, 33 and 5): at default speed, the driver's `readSwitchResultRaw()` (switch,
  switch back, confirm), then a captured read at default speed. The control is the same build with the switch skipped
  (`SB_SKIP_SWITCH`), so both carry the same driver tiers.
  Both read the FAT32 volume boot sector (`PROBE_VBR`), which carries far more MISO transitions than sector 0. The two
  captures are read one at a time (`cap_measure.py` rows R3 and R10 of each), not with `--compare`, which refuses two
  captures whose arms differ. The question is which clock edge MISO changes on, 7 sysclks apart at 320 MHz.
  - **Why it answers the question without asking the card:** in High-Speed the card's output is timed from the
    rising clock edge (valid at most 14 ns after it, held 2.5 ns past the next). At default speed it is timed from
    the falling edge (valid at most 14 ns after it, held 0 ns past the next). Part 1 §6.6.6 and §6.6.7, Figures 6-11
    and 6-13 (PDF pages 307–308; the figures are SD-bus timing, which the SPI mode shares). Group A launches on the
    rise at High-Speed (§3.2 of the study).
  - **So on group-A cards** (25 and 5), the edge MISO changes on after the switch back says which mode the card is
    really in, whatever its CMD6 answer.
  - **On card 33** (group B), the High-Speed launch already follows the fall. So the capture can only compare the
    launch time with the control's.

## 4. Pre-registration: what each reading will mean

**Card 25, the stranding:**
- **`REC_NO_REJECT` strands it:** the rejection is not needed. Pad 4 then read at 320 MHz strands this card on its
  own, and the suspect becomes the accepted write's long busy (3,390 µs) or the read after it.
- **`REC_NO_REJECT` is clean and `REC_FORCED_3` strands:** three rejections strand it on a clean wire. It is the
  driver's re-send sequence or the card's answer to it, not pad 2's timing.
- **`REC_FORCED_1` strands:** one rejected send is enough. This is the field case, and it is user-affecting at any
  speed where it also strands.
- **The default-speed `REC_FORCED_3` strands too:** not a High-Speed symptom, a write-error recovery one (a driver
  defect if the spec names a step the driver omits).
- **`REC_RESEND_CMD13` is clean where the plain sequence strands:** a CMD13 before the re-send prevents it. That is
  the fix candidate, to be checked against Part 1 §7.3.3.1 before it is adopted.
- **`REC_CMD13_AFTER_REJECT` is clean:** a status read after the whole rejected write clears the state.
- **Step 6, CMD12 answers and the next read works:** the card was held in a state a stop ends. CMD12's R1 alone
  decides nothing, because a card outside a transfer may answer it as illegal ($04), as the stranded card answers
  everything. Only the read after it discriminates, and card 5 is the known answer for a healthy card.
- **`REC_STOP_AFTER_TIMEOUT`** sends the CMD12 straight after a read-back that failed, before any CMD13, so it reaches
  the card in exactly the state the timed-out CMD17 left. If the card then reads and writes normally, it was held in
  the data-sending state of that read, and the fix is a stop in the read's timeout path.
- **The read capture:** an R1 of $00 and then only $FF shows a card that took CMD17 and never sent the block. A start
  token at a bit offset shows misframing. Anything on MISO before the token shows what the host missed.
- **`REC_RESEND_GAP` is clean where `REC_RESEND_CMD13` is clean:** the gap and clocks before the re-send are what
  help, not the status read. The gap copies the CMD13's chip-select pattern (2 bytes deselected, 14 selected with no
  command) and both inserts print their duration. A CMD13 that helps where the gap does not points at the command,
  with two limits the instrument cannot remove: the CMD13 path runs longer (Spin2 between its byte calls), and to a
  silent card it polls for up to its timeout. Compare the printed durations before reading it as a command finding.
- **Card 5 is clean in every variant** (predicted: it has never run RNR, the forced, RRC, RRG or RST steps, or steps
  6 and 7, so this visit's card 5 block is their first known answer). If card 5 strands in any variant, that variant's
  reading is about the driver, not about card 25.
- **Card 33 in RF1, RF3 and RF3D:** the field case on a second Lexar controller in the other read group. Clean means
  the stranding is not a property of rejected writes on that family; a strand on card 33 widens the finding to it.

**The switch back:**
- **Card 5 confirms function 0 after S3:** the driver's confirm rule works on a card that behaves, and cards 25 and
  33 are the exception.
- **S1b reads function 0:** the switch to High-Speed itself did not take effect by the query's time. The driver's
  High-Speed entry rests on the clock alone on such a card.
- **S4 reads 0 where S3's query read 1:** the switch finishes late, and the confirm must wait.
- **`SB_TAIL_CLOCKS` reads 0 where the plain build reads 1:** the switching period needs clocks while the card is
  selected. The fix is trailing clocks after every CMD6 switch.
- **S7 reads 0 where S6 read 1:** the card needs every group named (S7 is read against S6, the switch back just
  before it, so a switch that finishes late cannot pose as this).
- **S8 decides nothing.** A mode-0 query naming function 0 returns the function the card would select (0 on any
  compliant card, Table 4-15), whatever mode it is in. It is printed as a check of the card's answers only.
- **S10** repeats the driver's own path (control, switch, switch back, confirm) at the end. `SB_TAIL_CLOCKS` does
  not reach it, since the driver's path gives no tail. Its confirm reading is the crossing-168 census reading,
  repeated on card 5 as the control.
- **S9 reads 0** is expected (spec: CMD0 returns every function to default; S9's re-init also sends CMD59(0), a
  CMD12 and a second CMD0). If it reads 1, the query is not reporting the current function.
- **A read in S2 or S5 that fails** shows what a default-speed read does with the card in High-Speed timing.
- **The capture:** a group-A card whose MISO changes on the rise after the switch back is still in High-Speed,
  whatever it answered.

## 5. Desk work before the seal

1. The instruments (§3), with the default build byte-identical, every arm under the DEBUG cap, and each new line
   traced to its format string on success and failure paths.
2. A fresh audit pair for each changed file (charter §7.4), findings fixed.
3. The sheet, written from the instruments' format strings, sealed, audited (`SHEET_AUDIT_GATE_COMMAND`); the full
   gates; commit; flip in the morning, on Stephen's word.

**Expected size:** three cards, two swaps and the return, under an hour.

## 6. After the return

Analyse every log and stop for Stephen (overlay D8). Then the change as crossing 168's plan §5 lists it, plus each
fix this visit calls for, in one pass; audit and gate; certify with the regression roster and the High-Speed
integrity suite on every High-Speed card.
