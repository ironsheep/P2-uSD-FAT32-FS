# Crossing 167: the High-Speed read and write study — plan (2026-11-29)

**What this document is.** The plan for the next bench visit and the desk work it needs, approved by Stephen on
2026-11-29. Task «#286» (reads), with «#287» (writes) started here. It records what was decided and why, so a session
picking up cold can build the visit without re-deriving it.

**Where the findings live.** `DOCs/Analysis/HIGH-SPEED-TIMING-CHARACTERIZATION.md` owns every reading and the model:
§3 read bands, §4 the controller differences, §5 the write side, §6 banding, §8 the model and the design. This plan
cites it and does not repeat it.

**Stephen's words that decide this plan (2026-11-29):**
- *"I approve this visit and what you're suggesting, and I like the blend of solutions that we're using, as long as
  we stop at the first working solution."*
- *"As long as we're going to the bench … let's start our write study by investigating them on these cards for this
  bench run"*, and *"how would you design the right study to understand if rates are going to work?"*
- *"I think our instrument is stronger when we have a known pattern coming from the sector on a read … are you only
  using checksum?"* Answer given: no known pattern is used today. The sweep compares a default-rate copy of the root
  sector, and the capture measures edges only. The pattern is added (§3).
- **Standing correction:** an engineering choice that measurement decides is mine, made with its reasons
  (`.claude/doctrine-overlay.md`, Instantiates D8).

---

## 1. The design this visit proves (decided)

The design is in characterization doc §8.3. Every delay is computed from the clock as
d = (K + 16 × clk_MHz + 500) / 1000 sysclks, applied only while High-Speed is active.

| delay | K | at 300 / 320 / 340 |
|---|---|---|
| on-time cards, d_A (at least 3) | −1450 | 3 / 4 / 4 |
| late cards, d_B | 3150 | 8 / 8 / 9 |
| fallback, d_S | 850 | 6 / 6 / 6 |

**At entry,** each candidate is tried in order, stopping at the first that works:
- try d_A, with checks at d_A ± 1;
- then d_B, with its ±1 checks;
- then d_S, with its ±1 checks;
- otherwise the card stays at default speed.

**The design rests on three conditions:**
- the verify sector must be able to show a misaligned read;
- a card that sends a dummy read CRC stays at default speed;
- the default-speed hp=4 cell keeps its own rule.

**Not built until this visit returns.** The constants below 300 MHz come from two board-1 cards (August), so this
visit pins them first. The driver change is subject to the void rule: it goes on the HELD fix queue unless Stephen
rules that it lands now.

## 2. The cards (by their 1–35 number only)

The ten cards are chosen as the tightest of each group, plus the reference card.

| card | name, PSN | group | why |
|---|---|---|---|
| 25 | Lexar Red 64 GB `$3189_9471` | A | the tightest late edge; the near-twin of 33 |
| 4 | Gigastone "High Endurance" 16 GB `$0000_03FB` | A | stops at +3 at 320 |
| 9 | Gigastone 32 GB (violet of its pair) `$0000_01C9` | A | stops at +3 at 320 |
| 10 | Gigastone Camera Plus 32 GB (unmarked) `$0000_01C7` | A | stops at +3 at 320 |
| 17 | Kingston 8 GB `$43F6_5DC9` | A | stops at +3 at 320 (never the 2 GB) |
| 5 | violet, Gigastone Camera Plus 64 GB `$0000_0F14` | A | reference across boards and visits |
| 1 | Lexar Silver Plus 128 GB `$300E_D3B0` | B | late |
| 2 | Amazon Basics 64 GB `$3584_1E2E` | B | late; the August clock series |
| 6 | Lexar Silver Plus 128 GB `$300E_D10C` | B | late |
| 33 | Lexar Blue 128 GB `$3449_0F1E` | B | late; the near-twin of 25 |

- **Violet is seated now.** Start with it, and end on it.
- **All ten may be written.** The scratch sectors only, and every catalog card is formattable except `$0000_0E2F`,
  which is not in this visit.
- **Swap requests** name the card by its 1–35 number. Each swap is power off, card out, card in, power on.

## 3. What runs on each card, in this order

The read work comes first, because the write work reads back at the card's proven read delay.

1. **Identify**, the PSN check (the seal's `SD_card_identify`).
2. **The approved low-clock read sweeps,** the same instrument as crossings 165–166 (`SD_hs_align_sweep`, root-sector
   verify): 200 and 250 MHz, forward, plus 250 reverse.
   - Builds `SD_TEST_CLK_200` and `SD_TEST_CLK_250` already exist in the source.
   - **Predictions,** from the model (characterization §8.4):
     - at 250, card 25 passes no later than offset +1 (delay 5);
     - the group-B cards first pass at offset 0 (delay 4) at 250 and at −1 (delay 3) at 200.
3. **Known-pattern setup:** write the `isp_sector_pattern` stream, and an $AA/$55 sector, to the scratch sectors at
   default speed, and read them back to confirm.
4. **The known-pattern read sweep** at 200, 250, 300, 320 and 340 MHz. Each cell enters High-Speed, reads the
   pattern sectors, and compares them with the expected bytes. A failing cell is classified as correct, shifted late
   (one bit), shifted early, or other, using the TX sweep's existing classifier.
   - This removes the weak-verify-sector blind spot seen on cards 19 and 27.
   - It also shows which edge each failure crossed.
5. **One capture** (`SD_bus_capture`) of a pattern-sector read at 320 MHz, at the card's working delay.
   - **Desk analysis:** with the expected bits known, compute for every possible delay which bits would sample
     correctly. That gives the full eye: the band, per-bit margin, and spread.
   - **Also measure the reply path.** Command responses, the start token, the data-response token and busy are read
     by the smart-pin byte primitives, sampled on the SCK edge with no delay knob.
     - Group B's R10 = 7 at hp=4 leaves that path about 1 sysclk of setup, if it samples on the rising edge as its
       comments say.
     - This is a finding to verify, not yet established.
     - The code sites: `transfer()` near `micro_sd_fat32_fs.spin2:24280`; the `miso_wxpin` and
       `sample_mode_override` notes near `:1739`.
6. **The write study**, the TX pad sweep (`diagnostic-tests/SD_tx_phase_shmoo.spin2`, the TX_HS arm), at 200, 250, 300,
   320 and 340 MHz:
   1. Before entry, set the card's working read offset. Otherwise group B cannot enter High-Speed, and every reply
      would be read at a failing delay. **Decided at the desk build (2026-11-29):** the offset is the model's, from
      §1's formula for the card's group at the build's clock (`isp_hs_study.modelOffset()`), not a fixed "group A 0,
      group B +4". Those two values hold only at 300–340, and this study also runs at 200 and 250, where group B's
      centre is +2 and +3. The model's delay is the centre of the group's window at every clock; it is the design
      under test, so the write study's read-back uses the delay the driver change would choose.
   2. Sweep pads 2–9, two full periods of the 4-sysclk sawtooth. At each pad:
      - write pattern A (sequential) and pattern B ($AA/$55) to `SECTOR_A`/`SECTOR_B` (100000, 100001);
      - record the data-response token (accepted, CRC error, write error) and the busy time;
      - read both back at the proven read delay;
      - classify: CORRECT, SHIFTED-LATE, SHIFTED-EARLY, OTHER.
   3. **The existing limit stays:**
      - scratch sectors only;
      - the SCK ceiling checked before every pad;
      - a health check at the safe pad after any failing pad;
      - the sweep stops if that fails.
   4. **Predictions:**
      - the losing pads are 2 and 6 at every clock and on every card, since the cause is host-internal
        (pad ≡ −6 mod hp);
      - a card-side difference would show as extra losing pads next to them;
      - a clock dependence would show as more pads losing at 340.
7. **One capture of a write** at the chosen pad, 320 MHz: MOSI setup and hold against SCK, measured directly.
   **Decided at the desk build (2026-11-29):**
   - **The pad is the driver's shipped pad, the one users run.** The pad the write sweep would choose is not known
     until the bench has run it, and the bench compiles nothing, so no sealed binary can carry it.
   - **The captured write writes the pattern's complement** over the pattern the setup wrote, so a write that was
     acknowledged and never stored cannot read back correct.
   - **A capture at another pad is a later visit's step,** if the sweep picks one that is not the shipped pad.
8. **Cards 25 and 33 only:** read the 64-byte CMD6 status the card returns after the switch, to compare the
   near-twins. A field that separates the groups orders the entry's candidates. It never decides.

**Expected size:** about ten swaps, roughly 1.5–2 hours on the bench.

## 4. Desk work before the seal (each item audited under the certification rule)

1. **`SD_hs_align_sweep`: a known-pattern arm** (define to be named).
   - Writes the pattern at default speed, then compares each High-Speed cell against the expected bytes.
   - Classifies shift direction.
   - Prints the band at the rung that passed, as today.
   - The root-sector arm stays byte-identical, so the 200 and 250 sweeps stay apples to apples.
2. **`SD_tx_phase_shmoo`:**
   - the read offset set before `attemptHighSpeed()`;
   - the data-response token and busy time on each pad's line;
   - pads 2–9;
   - builds at 300, 320 and 340, alongside the existing 200 and 250;
   - **the PSN allowlist extended from the two daily cards to the ten cards in §2.** That is a change to the
     code-enforced limit Stephen ruled ("yes A", 2026-11-28). His 2026-11-29 request to run writes on these cards is
     the authority. Record it on punch `TX-SWEEP-FAILING-PAD-LIMIT`.
3. **`SD_bus_capture`:** a probe of the pattern sector (as `PROBE_VBR` does for the boot sector) and a write-capture
   mode.
4. **`tools/cap_measure.py`:**
   - an offline eye: given the expected bytes, a pass/fail and margin for every candidate delay, and the bit-to-bit
     spread;
   - a reply-path setup figure;
   - its own self-test (`test_cap_measure.py`) with a synthetic known answer (`cap_synth.py`).
5. **The capture's certification gate:** fix `RECORDER-PROOF-UNDECLARED` (give `SD_recorder_window_proof` its test
   count declaration), and widen `check_suite_declarations.sh` to every program that prints a totals line. Without
   this, V2 exits 5 as it did at crossing 165.
6. **Also owed before a sheet:**
   - the crossing-166 retrospective in `DOCs/Analysis/PROCESS-VELOCITY-AUDIT-2026-11-12.md` («#292» notes that the
     sheet check refuses a sheet without one);
   - `CAP-COMPARE-REFUSES-CROSS-CARD` (a `--cross-card` opt-in) if the eye tool needs two cards compared.
7. **The sheet:**
   - numbered by the 1–35 card number only;
   - no stop rule based on a duration of silence (the bench has no clock between turns; candidates file, crossing
     166);
   - the known-pattern and capture steps keyed to V2's PASS.

   Then the seal (`tools/seal_build.sh --sheet … --card <PSN>` for each of the ten), `check_suite_audits.sh --sheet`,
   and the baton flip.

## 5. What the return decides

- **The constants below 300 MHz** (K values, slope). If a prediction in §3.2 fails, refit, and re-check d_A, d_B and
  d_S at every clock before building.
- **Whether a register field orders the entry candidates** (§3.8).
- **The reply-path margin on group B** (§3.5). If it is about 1 sysclk, the byte-primitive sampling needs its own design
  (a sampling-mode change is allowed only with that measured understanding, CLAUDE.md rule 4).
- **The write pad:** is a fixed pad right at every clock and card, or does the pad need the same per-clock treatment?
- **Then:**
  - the driver change, per §1, audited and gated;
  - the High-Speed integrity suite on every High-Speed card at the selected delays;
  - «#287».

## 6. State at the time of writing

- **Tree:** clean, HEAD `085ccc1`. The container holds the baton (`.claude/baton-round-16`). Violet `$0000_0F14` is
  seated and board 2 is powered.
- **Run notes:** fresh; the next hand-back is SESSION 239. The last sheet (crossing 166) is
  `DOCs/Plans/ROUND-16-RUN-SHEET.md`, to be archived to `archive/ROUND-16-RUN-SHEET-C166-20261129.md` when crossing
  167's sheet is written.
- **New punch entry:** *The High-Speed entry check admits a card on a verify sector that cannot detect misalignment*
  (user-affecting; its fix is part of §1).
