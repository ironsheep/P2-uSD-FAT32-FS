# Ruling packets for Stephen, 2026-12-07

Written for the 65-minute unattended block (crossing 192's REG). Each packet is asked ONE AT A TIME, in prose, and
can be answered from cold. Order: those whose answer could change driver code before the freeze (Q1-Q4); then those
that change a bench step (Q5-Q9); then those that only close entries (Q10-Q12). Q2 is the card-8 packet drafted in
`MORNING-LIST-2026-12-07.md` §3, written out in full. Twelve packets. Line numbers are `PUNCH-LIST.md` unless
stated, read 2026-12-07 at the working tree.

## Re-checked 2026-12-10 against the tree (after the bus rework `340e8a29` and the punch sweep)

Read-only survey, its citations spot-checked. Line numbers below in this file predate both; each packet is re-read
from its punch entry by name before it is asked. **No packet was answered outright by the rework.**

| Q | state on 12-10 | what moved |
|---|---|---|
| Q1 | open, rewrite | a refused or silent CMD59(0) is now stop()'s returned status (driver `:2913-2918`), so keeping one send is no longer silent; the "stale comments" point is mostly gone. Option 2 is still a code change |
| Q2 | open, rewrite | crossing 192 showed card 8 lands every write one late; option (a), a read-back of the next write, would read the previous write. Options now: a guard of a different design; document as a card defect; a re-init after a CRC refusal (not shown on a card) |
| Q3 | open, rewrite | `E_CARD_WEDGED` is now an alias of `E_CARD_NEEDS_POWER_CYCLE`, from the card state; the unwitnessed-wedge limit is unchanged and written (`ERROR-HANDLING-GUIDE.md:541`) |
| Q4 | open, rewrite | place 1's busy after a rejected block now raises the card state (driver `:25900-25902`); "record the busy state" is effectively built |
| Q5 | open as written | no pad map since crossing 167 |
| Q6 | open as written | the clock axis is still unruled |
| Q7 | open, small rewrite | `5997ba26` changed the switch back; the August figures are stale |
| Q8 | open, rewrite | format is already on every matrix roster line; the six suites have not run on the rework (crossing 197's FULL3 runs them) |
| Q9 | open, rewrite | the stall did not recur at crossings 194, 195 or 196: close-on-non-recurrence now has evidence |
| Q10 | open as written | D11 unruled |
| Q11 | open, rewrite | leans on Q3, Q4, Q7; row names moved |
| Q12 | (3) answered | Stephen 12-10 retired the sample-mode knob (punch post-2.0 set, item 3); (1) and (2) stand |

Asked first, because an answer could change driver code before the freeze: Q1, then Q2.

**2026-12-10 evening, before asking:** Q1 is WITHDRAWN, decided by the container as a defect: `do_set_cmd_crc()` is the
one command that does not re-send after a CRC-7 refusal; the fix is on the fix queue (punch entry, *Re-read
2026-12-10*). Q2 is NOT RIPE: what the driver can do depends on two card-8 measurements not yet made (a re-init right
after a refusal; the clocks after `$0B`, the ChaN hypothesis), so it waits on those runs (RELEASE-STATUS open
question 1). Q3 is asked first: **RULED 2026-12-10, the limit accepted**, with the advice that removing the card and
inserting it again is a power cycle (punch `E_NO_CARD is returned for a card that is present`). Q4 WITHDRAWN: place 1
is fixed by the rework (punch *SWALLOWED CONDITIONS*); `(x)` joins Q8. Q5 and Q9 WITHDRAWN: both are measurements,
decided by the container (their punch entries). Q6 is asked next.

**Q6 DIRECTION (Stephen, 2026-12-10):** think in SPI clocks, not system clocks: *"pick a couple of spy clock settings
that make sense to do a one-time audit on one card and make sure all the settings work and that different speeds don't
cause problems. But there's no way, no reason to certify all cards at those speeds, nor is there any reason to certify
all the speeds."* So the clock axis is a one-time, one-card SCK audit, not full rosters at 200/250/300 MHz. The point
set is the container's proposal of the same evening (from `applySPISpeed()`: hp = ceil(clk / 2f), never below 4;
pre-edge sampling at hp <= 5): default rate 25.000 MHz at hp 4, 5 and 6 (sysclk 200, 250, 300), 22.857 MHz at hp 7
(320, every run already); high speed is hp 4 at every clock, so 40.0 MHz (320, already run) and 42.5 MHz (340, the
fastest SCK the driver makes). **Agreed by Stephen the same evening** (*"agreed with this"*); written into the
matrix (note after S7-22).

**Release-time list (12-10, after Stephen's "now why all the questions?"):** Q7's acceptance part, Q8 (with the `(x)`
sweep hang), Q10, Q11 and «#313» kind 3 are asked once, together, at the release gate; nothing before it. Q7's
measurement and Q12 (1)(2) are the container's. The other punch entries that waited on a ruling were triaged the same
night; each now names what closes it.

## A. Already ruled: NOT asked again

| Item | Date, words | Where |
|---|---|---|
| Forced bad-CRC writes are in spec | 12-01: *"yes in-spc can be used for testing error recovery."* | `:1477` |
| D10 out-of-scope list | 12-02: *"Everything's out"*; the three held rows (idle-cog work, `diagnostic-tests/`, board-instability study): *"yes they stay out."* Maxell ruled out (12-01 recheck failed); Samsung 8 GB deferred | charter `:371-372`, `:854-858` |
| D9 aging and heat | 12-02: disclose lightly, park the heat study; *"Don't make it big and glorious"* | `:6728` |
| SDSC path ships unrun | 12-02: *"Accept"* | `:2813` |
| SU01G user report | 12-02: *"There's absolutely nothing we need to do."* | `:797` |
| Singleton declared three times | 12-02: audit; one driver, accepted as is | `:7361` |
| SWALLOWED place 2 | 12-02: *"has to be fixed"*; fixed `b55098a9`. Places 4 and 5 fixed `fd5c66c5`, place 3 `f1b130c` | `:5254`, `:5260` |
| `start()` during a posted `stop()` | 12-02: *"we have to fix that"*; FIXED, awaiting a run | `:565` |
| Capacity check, power-of-two only | 12-02: *"Number 6, your recommendation is good"* (accept plus one doc line); DONE | `:599` |
| Preallocated chain on open-for-write | 12-02: *"5C, yes, your recommendation"* (keep, document); DONE | `:714` |
| Compaction settle on a failing card | 12-02: *"study it"*; studied abnormal-only, documented; DONE | `:730` |
| Debug channel after `stop()` | 12-02: *"fix the harness"*, study found none; closed | `:3817` |
| Card 8 measured on the wire, no analyzer, no flip | 12-02: *"I don't see you telling me we're going to do an instrument reading … That's what I'd expect"*; no flash-switch flip; *"zero, no physical means to probe that socket"* | `:1468`, `:1519` |
| Certification shape | 12-02: *"The certification of the driver is the default build"*; violet 25 MHz and high speed, Industrial 25 MHz, one stack audit; the 16 configuration runs dropped (*"doesn't seem like it's needed"*); every configuration still compiles at the seal | `CLOSE-OUT-PLAN-2026-12-01.md:67-90` |
| Card passes and catalog | 12-04: every card a 3-4 minute pass; unprobed cards add the canary suites and error injection; two cards the full regression; *"Done when every CARD-BEHAVIORS.md row is closed and a drawer pass shows nothing new"*. Industrial #41: dig in | `archive/RELEASE-STATUS-20261206.md:84-86`, `archive/RELEASE-STATUS-20261204-2.md:28` |
| Oversized-file cap (4 GB minus 255 to minus 1) | 11-30, in writing: accepted for 1.8, documentation only (README *Known Limitations*, ERROR-HANDLING-GUIDE). This is the same limit as *Four filesystem-layer findings* item 2, so record that entry accepted and `INTERCHANGE-OVERSIZED-FILE-UNREADABLE` PARKED for v1.9. No question owed | `:1337`, `:2931`, `:2942` |
| Measured, no longer owed | CMD0 alone returns a card to CRC OFF, and expiry-then-card-pull, both measured at crossing 176 (DONE in `archive/PUNCH-LIST-RESOLVED-20261201.md:837-870`). `CLOSE-OUT-REMAINING` §6 still lists them open | |
| D11, in substance | The 12-04 card-pass ruling above makes the catalog a gate de facto. What a failing card does to the tag is not ruled: Q10 | |

## B. Records that disagree

- `RELEASE-STATUS.md:150` says "Open questions to Stephen: None". `MORNING-LIST-2026-12-07.md` §1 says the «#295» packet and card 8 are owed. This file is the packet; RELEASE-STATUS is to be rewritten.
- `CLOSE-OUT-REMAINING-2026-12-01.md` §7 (lines 145-204) predates the 12-02 rulings and the crossing-176 measurements, so most of it is stale. The live list is the one here.
- `PUNCH-LIST.md:786` cites `RELEASE-STATUS.md:97-101` for two "blockers"; the file's blockers are now at `:138-141`.
- The CMD0 entry in `archive/PUNCH-LIST-RESOLVED-20261201.md:840-848` says measured and DONE, then says "Nothing has run on hardware; the entry stays OPEN".
- `stop()`'s doc in `src/micro_sd_fat32_fs.spin2:2654-2658` and `:2706-2708` still says CMD0's effect on CRC is "not measured". It is measured on two cards (crossing 176). A wrong comment in shipping source is user-affecting (Q1).
- `E_NO_CARD` entry (`:5026` against `:5033-5034`): the first paragraph says the Q6c text is written; a later paragraph says it is not written at HEAD. Not re-checked against the tree.
- `MAX-ENDURANCE-ZERO-READ-AFTER-REFUSED-WRITES` is `closes-by: measurement` (`:1445`); the morning list treats it as a ruling. At crossing 177 the card returned an all-zero block; at 179 the refused block with `$00` at bytes 0-3 and 510-511 (`CROSSING-179-READING-2026-12-04.md:82-84`). The card does not always return the same thing.
- Not verified here: whether the six card-25 reps of `WIRE-ITEMS-MEASUREMENT-DESIGN-2026-12-02.md` §6 ever ran. Crossing 180 notes say card 25 was not seated (`:1526`).
- `HS-VERIFIED-MESSAGE-SAYS-50-MHZ-AT-40-MHZ` (`:241`, `closes-by: unknown`, `user-affecting: yes`) is a wording fix. Treated as engineering; not asked.

---

## Q1. stop() sends CMD59(0) once (`STOP-CMD59-HANDBACK-SENT-ONCE`, `:1218`)

At `stop()` the driver turns the card's CRC checking off with CMD59(0), sent once (`micro_sd_fat32_fs.spin2:11306-11310`). If that one frame is refused on its CRC-7, the card stays in CRC ON. Data commands are re-sent after such a refusal; this one is not. A card left checking would refuse the next host's placeholder-CRC commands until power-off.

**New evidence, not in the entry:** the hand-back then sends CMD0 (`do_release_card`, `:11311`), and crossing 176 measured that CMD0 alone returns the card to CRC OFF on both golden cards (`SD_cmd0_crc_probe_261201-102853.log`, `-120958.log`). So a lost CMD59(0) is covered on those two cards by the next step. Not measured on other makers.

- **Keep and document.** Pro: no code, no recertification; the failure needs two events. Con: other makers unmeasured.
- **Re-send CMD59(0) once.** Pro: closes it on every card. Con: a write-path-adjacent change to `stop()`, which the session and lifecycle suites then re-run.

Recommend keep and document, and correct the two stale comments to the measurement. It is the lowest-risk way to match the evidence. Changes: doc text only; or one worker change plus suite re-runs. Closes `STOP-CMD59-HANDBACK-SENT-ONCE`.

## Q2. Card 8 returns a refused block after a CRC refusal (`MAX-ENDURANCE-ZERO-READ-AFTER-REFUSED-WRITES`, `:1444`)

The SanDisk MAX Endurance 32 GB (card 8, PSN `$5BFE_CCD8`). In `crc_validation` #34 a write is refused three times on a forced bad CRC (in spec, 12-01). The next write returns success. A read of that sector then returns a valid start token and valid CRC with the wrong data.

**Evidence.** Crossing 179: the 512 bytes read back are the refused block at 506 of 512 positions (bytes 0-3, 510-511 read `$00`), identical after a power cycle, so it is in flash (`CROSSING-179-READING-2026-12-04.md:77-90`). Crossing 180, wire: the driver sent the correct block (first byte `$95`), the card acked it (`$E5`), and the read returned `$00` at byte 0 (`:1447-1461`). Cause: the card, not the host. Crossing 177 read all zeros. The card goes silent soon after. A read cannot see this; only a read-back of the write can.

- **(a) Read back the next successful write after a call that ended in a CRC refusal.** Pro: catches this card; cost is one CMD17 only on that rare path. Con: new write-path code and an error-code choice (not verified); `crc_validation`, `error_injection` and the multi-handle suites re-run; whether a single in-call refusal then accepted retry also misbehaves is unmeasured.
- **(b) Document it as a card defect** in the card notes and known issues. Pro: no code. Con: silent wrong data stays possible; line noise can cause a refusal.

Recommend (a): CRC correctness is the top driver priority, the evidence is a wire read, and the fix set is open until the freeze. Changes: driver code plus re-runs (or notes only). Closes the entry's decision; its card state stays a catalog item.

## Q3. A wedge the session did not witness reads `E_NO_CARD` (`:5023`, `:5085`)

`E_CARD_WEDGED` (-11) is returned only from the session's own history (a write ended busy past its timeout and the card has not answered since). A card wedged before the session started reads `E_NO_CARD`, as an empty socket does. The text saying so is written in the driver, demo shell, error guide, tutorial and CHANGELOG. A pin-level detector was built and withdrawn: it told an empty socket "wedged" 3 of 3 times and missed a wedged card 8 of 8 (`:5105-5113`). On the Edge socket P60 is both chip select and flash clock, so there is no card-detect line.

- **Accept the limit.** Pro: the only honest position without a detector; users are told to power-cycle. Con: a present-but-wedged card looks like no card.
- **Fund a detector.** Pro: removes the ambiguity. Con: not possible on the Edge socket; only an external or 6-wire socket could; post-release work.

Recommend accept. Changes: the two entries close as accepted; known-issues line. No code, no bench. Closes `E_NO_CARD` and `E_CARD_WEDGED detection was INVERTED`.

## Q4. SWALLOWED place 1 and the 299 s sweep hang (`:5251`, `:6668`)

Place 1: a card still busy after a rejected block is not recorded. The caller still gets the failure, and since `edddbb7` the next failure is named `E_CARD_WEDGED`, so the discriminator exists for the case that matters (`:5274-5277`). Rated low 2026-11-16. The (x) entry rides on it: in September a sweep hung twice for 299 s and one power cycle cleared the card. It was an instrument run, not seen in later runs, and not caused (`:6671-6676`). Places 2-5 are fixed.

- **Accept both as rated.** Pro: no caller is told something false; the hang is not reproduced. Con: (x) is never caused.
- **Record the busy state.** Pro: closes place 1 properly. Con: a new diagnostic in the write path for a case the history already names.

Recommend accept both, with the hang closed as not reproduced at certification (as Q8) and listed in known issues. Changes: entry states and a known-issues line. Closes the SWALLOWED entry and (x).

## Q5. The TX pad rule is a fit to five points (`:6392`, `:4489`)

The rule picks the write pad so the clock-to-data phase avoids a model's losing value (pad = -6 mod half-period). Crossing 167 swept pads 2-9 at high speed on 10 cards at 200-340 MHz (half-period 4 always): only cards 5 and 25 lose, at pads 2 and 6, at every clock (`HIGH-SPEED-TIMING-CHARACTERIZATION.md:501-528`). At default speed card 5 at 320 MHz (half-period 7) loses at pads 8, 15, 22, 29, as modelled (`:1626`). Default-speed half-periods 5 and 6 (250 and 300 MHz) have not been mapped on the current module. At 250 MHz the rule moves the pad from 4 to 6 (matrix S7-03).

- **Rule crossing 167 the pad map.** Pro: no bench. Con: it covers high speed, not the default-speed rungs the shipped user build uses at 250 and 300.
- **Run the pad map at 200, 250 and 300 on card 5.** Pro: closes both entries by measurement. Con: about 3 minutes in the next attended visit. The matrix puts all 8 runs at 7 minutes (`V1.8.0-CERTIFICATION-MATRIX.md:134`).

Recommend running the three. Changes: a bench step; a driver change only if a rung fails. Closes both entries.

## Q6. Which matrix rows the 12-02 ruling left (`SHIPPED-CONFIGURATIONS-NEVER-RUN`, `:809`; `CHARTER-RULINGS-AND-MATRIX-RECONCILIATION`, `:851`)

The 12-02 ruling dropped the configuration runs (flag sets, pool 1 and 8, debug channels; matrix S7-07 to S7-19, S9-03 to S9-05) and kept compile at the seal, shipped programs and the external socket. It said nothing of the clock axis: S7-02 to S7-04, the full roster at 200, 250 and 300 MHz default speed, about 9 hours (`V1.8.0-CERTIFICATION-MATRIX.md:143`), or S7-21, high-speed integrity at five clocks. G4 blocks the tag on an unproven row unless ruled out.

- **Drop the clock axis.** Pro: certification stays as ruled; the pad map (Q5) and crossing 167 cover the risky part. Con: 250 and 300 MHz run only the three-minute pad map and card passes.
- **Owe it.** Pro: certifies the documented range. Con: about 9 unattended hours, and the 12-02 words point the other way.

Recommend drop, with docs stating the certified clock. Changes: matrix and charter rewritten, bench time saved; no code. Closes `SHIPPED-CONFIGURATIONS-NEVER-RUN` and the matrix part of the reconciliation entry.

## Q7. Two high-speed measurements (`:4560`, `:4611`)

*A failed negotiation displaces every later read:* in August, after `attemptHighSpeed()` returned -7, large reads ran 9 to 11% faster and raw reads 12% slower on two cards, writes untouched. Mitigated only by the `arm=` stamp on catalog rows. The negative limb (does a clean decline displace too?) was never measured. Card 11 declines cleanly and sits on the bench; its decline is recorded 28 times (`RELEASE-STATUS.md:46`). *`-7` on a card whose CSD says 25 MHz:* one Lexar Silver Plus, 3 of 3 in August; the proposed fix is withdrawn and the cause is unmeasured.

- **Accept as mitigated and document.** Pro: the effect is throughput only, no data change; `47347fd0` changed the exit path since, so the August figures may be stale. Con: stays unexplained.
- **Measure the negative limb on card 11** (reads before and after a clean decline; no swap). Pro: bounds the effect. Con: needs a small new test, not verified to exist.

Recommend accept and document. Changes: known-issues lines; no bench. Closes both.

## Q8. Close as "not reproduced at certification" (`:776`, `:2961`, `:5737`, `:6841`, `:7028`, `:7443`)

Six entries have no cause and have not recurred: board-one-era symptoms (with the stack-guard false positive, guard intact at crossing 174), `FORMAT-68-WILD-EXECUTION`, the 4 KB-cluster stall, `C79-MULTIHANDLE-SYNC-HANG`, `AUDIT-READS-FAIL-AFTER-RAW-MODE-PROGRAM`, DEFECT 2 (a FAT sector at LBA 0; the metadata floor now refuses it). Charter step 1 says "not seen since" is not a cause. Precedent: the stack-guard false positive closed this way (`charter:276`).

- **Close each when its suite is green in the ruled regressions** and it recurs on none. Pro: matches the precedent. Con: not a cause.
- **Keep them open to release.** Pro: honest. Con: blocks the tag on items nothing can reach.

Recommend closing, with three conditions: format joins the run (`--include-format`, not verified in the ruled command); the four 4 KB suites run once on a 4 KB-cluster volume (the certification cards' cluster size is not verified); the write-floor counter reads 0. Changes: entry states, RELEASE-STATUS blockers corrected, perhaps a run step.

## Q9. The board stalled after card 25's multiblock (`:1516`)

Once (12-01), the P2 stopped answering downloads 0.7 s after card 25's multiblock; a power cycle cleared it. No code path fits; no instrument reaches it (design `WIRE-ITEMS-MEASUREMENT-DESIGN-2026-12-02.md` §6.4, which says it closes only by your ruling). Unpowered boards explain the other logs. Not user-affecting by the entry's own line.

- **Run the designed six reps** (35-45 min on card 25). Pro: the planned record. Con: long; no instrument would reach cause anyway.
- **Do one pointed check at card 25's catalog seat:** multiblock last, a download straight after. Pro: minutes; closes if the board answers. Con: one rep proves little.
- **Close on non-recurrence** across every download since. Pro: no bench. Con: an unexplained rig fault.

Recommend the pointed check. Changes: a few bench minutes. Closes `BOARD-STOPPED-ANSWERING-DOWNLOADS-AFTER-CARD-25-MULTIBLOCK`.

## Q10. D11: does a card that fails its pass block the tag? (`CATALOG-BURN-DOWN-OWED`, `:833`; charter `:965`)

The 12-04 ruling makes a 3-4 minute pass of every card part of certification. It does not say what a red card does to the tag. Today's reds include card 22 (high speed then silence), card 24 (counterfeit; a card limit at 22.86 MHz), card 8 (Q2) and the PNY 16 GB format failure.

- **Strict:** any red blocks. Con: counterfeit and failing cards could never ship.
- **Classified:** every card passed or its red classified with evidence, as driver or card; a driver defect blocks, a card limit is recorded in `CARD-BEHAVIORS.md`. Pro: the release gate's own definition. Con: needs honest classification.
- **Not a gate.** Con: contradicts 12-04.

Recommend classified. Changes: charter D11 and the entry's state; release-notes wording. No code. Closes `CATALOG-BURN-DOWN-OWED` as a ruling; its bench work stays.

## Q11. D12: sign the known-issues table (`:851`; charter `:315-328`)

After Q3, Q4 and Q7 the charter's §4.4 list holds no open question. Rows are already fixed or ruled: `start()` (fix, 12-02), singleton, debug after `stop()`, recovery flush (FIXED `fd5c66c5`). The footprint figures are a fix. The multi-block CMD25 row's entry was not found at HEAD (not verified).

- **Sign the rewritten table in one pass,** each row carrying its ruling and date. Pro: one decision, matches the charter's "one reviewed table". Con: you read a table, not 14 entries.
- **Per-row.** Con: re-asks Q3, Q4, Q7.

Recommend sign. Changes: charter §4.4 rewritten and the known-issues section of the notes seeded. Closes the D12 part of the reconciliation entry.

## Q12. Three spec divergences (`DRIVER-SPEC-DIVERGENCES-WITHOUT-A-RULING`, `:759`, not user-affecting)

(1) A CMD6 switch-status CRC error: the spec says power-cycle; the driver retries and returns `E_CRC_ERROR`. (2) CMD13 cannot tell an R2 of `$0000` from MISO stuck low; the data token and busy wait catch it first. (3) `debugSetSampleMode()` discards its status (instrument tier; its knob is inert, `:3074`).

- **Keep and document all three.** Pro: no code. Con: (3) stays lossy.
- **Fix (3).** Pro: tiny. Con: instrument-tier edit for an inert knob.

Recommend keep and document (1) and (2); park (3) with the inert-knob entry. Changes: a doc line each; closes the entry.

---

Not packeted: `CLOUDISK-1680-MARK-NOT-RECORDED` (you confirm the mark when it is seated), `RESEARCH-AND-INSTRUMENT-QUESTIONS-LEFT-OPEN`, the style-decisions and CHANGELOG-heading entries, `FSCK-NO-ORPHAN-SALVAGE`, `ORACLE-RAW-READ-RETAGS-DRIVER-BUFFER` and the other not-user-affecting ruling entries. Not read whole, so not covered here.
