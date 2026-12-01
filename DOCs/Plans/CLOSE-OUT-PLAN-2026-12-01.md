# v1.8.0 close-out plan — after the wide sweep (2026-12-01)

**What this is.** Stephen's rule (2026-12-01): no more surprises; close the release out once. Every open item found
anywhere is now on `DOCs/Plans/PUNCH-LIST.md`; every punch entry was evaluated for inclusion and against the fixes
already made. This document is the remaining work and the proposed order. The line-by-line list, each line naming
its punch entry, is `DOCs/Plans/CLOSE-OUT-REMAINING-2026-12-01.md`.

**The punch list now:** 255 entries; 165 open, of which 53 user-affecting (19 fix, 21 bench measurement, 13 ruling);
34 FIXED awaiting a hardware run, of which 19 user-affecting (each blocks the tag until a run proves it); 29 done;
27 parked; 13 in the holdoff group.

## 1. How the sweep was done

- **Eight read-only sweeps:** the release registers and plans; the ledgers, research, user reports and source
  TODOs; all 610 analysis and audit reports (four slices); every open, fixed and parked punch entry; and a
  behaviour-by-behaviour test map of audit, fsck, the formatter and card identify.
- **Consolidation:** 108 distinct items. 38 new punch entries. 10 stale OPEN entries moved to FIXED and 11 to DONE,
  each against code or a crossing-174 log. 46 malformed status lines corrected.
- **An independent adversarial audit of the sweep** found 14 problems (unswept places, dropped rows, four closures
  on weak evidence, misclassifications). All are applied: nine more entries, four DONE back to FIXED, five
  reclassified. One finding was partly wrong (card 28's warm identify did read cleanly) and is recorded as such.
- **The holdoff group stays out:** 13 entries (`DISABLED-*` 9, `TESTS-*` 4) carry every forged-fault item found.

## 2. What remains, by kind

| Kind | What | Bench? |
|---|---|---|
| Driver code | `RX_POLL_LIMIT` call-site re-survey; `R1` timeout leaves a slow card unsynced (after its measurement); a preallocated chain dropped on open-for-write (per ruling); compaction entry settle on a failing card (per ruling) | measurement for one |
| Utility code | formatter trusts a wrapping (counterfeit) capacity; demo shell's no-card message | no |
| Tests | fsck/audit: 60 of 119 behaviours untested, grouped in 7 entries (repair-write failures, FAT1/FAT2 consistency, FSInfo and backup guards, walk limits and stops, the windowed walk on large volumes, long names, boot-record refusals), after a hub/stack measurement and likely a suite split; formatter: 18 of 48 (layout branches; guards and failure paths); card identify: no test at all; `compactFile()` and `releaseUnnamedChain()` limbs; clock-rate write-flush case; raw `$FFFF_FFFF` hook; the returnPair re-check hook | each needs a bench run |
| Docs | shipped guides contradict the final pass (CMD25 retry, start-from-one-cog, AU alignment, async "bus lock", the retired mailbox, the HS read delay); DRAFT/"[Fill in]" blocks in three shipped docs; the v1.8.0 migration guide not shipped or linked; CHANGELOG lacks the final pass; the final-pass doc deliverables (E_NO_CARD text, TAAC table, retry note, compilation guide); stale comments in shipped source; card-behaviours record | no (numbers last) |
| Tools | flexspin compile never checked (or drop the claim); sheet card marks; label tool hardening; residues | flexspin is a host install |
| Bench, FIXED awaiting proof | 15 user-affecting FIXED entries block the tag until a run proves them: HS entry/exit on cards 25 and 33, card 25's strand, off-grid identify, mount time on the saturating cards, the `\13.5` print, the stack-report sweep, the read-only benchmark, the census per card | yes |
| Bench, measurements | CMD0 alone and CRC OFF; expiry then card pull; the TX pad rule at 200/250/300 MHz (or rule c167 is the pad map); red Lexar, PNY 16 GB, MAX Endurance seatings; a byte ≥ $80 into the demo shell; the bus re-capture of the hot paths the final pass changed | yes |
| Bench, never run | shipped configurations (user build, each flag alone, MAX_OPEN_FILES 1 and 8, debug channels); shipped programs (characterize, demo shell, four examples, `SD_FAT32_fsck`) | yes |
| Rulings | about 15 user-affecting items recommended for written acceptance (not reproduced at crossing 174, or no card exists to measure); two conflicts with the settled rules (Maxell NCard deferral vs one recheck; a proposal to format `$0000_0E2F`); which shipped-configuration rows the 11-28 path dropped | Stephen |

## 3. Proposed order

**Principle:** everything that can change code comes before the run that certifies it; the bench never waits on the
desk; each visit's sheet is sealed, gated and DEBUG-checked before Stephen sits down.

**Phase A — rulings first (Stephen, one at a time).** They decide scope: what is accepted, what is fixed, which
configuration rows are owed. About 15 acceptances plus the two conflicts. Nothing in Phase B waits on the doc rulings.

**Phase B — the desk (container), in this order:**
1. Code fixes that need no bench: the wrapping-capacity check, the demo-shell message, the `RX_POLL_LIMIT`
   re-survey, and whatever the rulings make a fix.
2. The tests: fsck suite headroom measured, the split if needed, then the fsck/audit groups; formatter; card identify;
   compactFile; clock-rate; the hooks. Every new or changed test gets its deep and adversarial pair.
3. The two missing desk checks (declared check counts against the tests; the DEBUG-data record before sealing).
4. Docs in review-sized pieces for Stephen, voiced, numbers left as marked slots.
5. Gates, seal.

**Phase C — bench visit 1: certify the driver and the utilities (golden cards, mostly unattended).**
The full regression on the 8 GB and on violet with the new tests, run with `--stack-report`; the shipped
configurations and shipped programs (including `SD_FAT32_fsck`); the attended minutes: CMD0 and CRC OFF, one card
pull after an expiry, a byte ≥ $80 into the demo shell, the `\13.5` print. A red here goes back to Phase B before any
burn-down, so the burn-down runs on certified code.

**Phase D — bench visits 2 and 3: the burn-down, riskiest first, with the timings.**
High-Speed cards first (integrity suite, entry and exit, cards 25 and 33 for the switch-back), then the targeted
seatings (red Lexar, PNY 16 GB, MAX Endurance), the off-grid identify card, the rechecks («#289»), then every other
card: our format, an audit right after it, the benchmark, the closing identify. The five reformats and the init-count
comparison ride in their cards' seatings; mount time on the saturating cards and the census ride along. The TX pad
rungs run here if the ruling asks for them. The PNY Elite joins when it arrives.

**Phase E — fix what the burn-down found.** Any driver or utility change re-runs Phase C on the golden cards.

**Phase F — the numbers and the review.** Performance tables, footprint, test counts and the release notes from the
final transcripts; Stephen's one review of the voiced docs and changelog.

**Phase G — the external socket, the final check.** Sealed in advance at the final commit; the two golden cards.
Then close-out and the tag.

## 4. What Stephen is asked tonight

The order above, and the go to start Phase A's rulings in the morning and Phase B's desk work tonight.
