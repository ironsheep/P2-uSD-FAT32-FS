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
| Rulings | about 15 user-affecting items recommended for written acceptance (not reproduced at crossing 174, or no card exists to measure); one conflict with the settled rules (Maxell NCard deferral vs one recheck). *Not a conflict, corrected
2026-12-01:* `$0000_0E2F` is the mid-write-busy specimen kept unformatted on purpose as the reproducer for a study
with the bus recorder (Stephen 11-19), placed post-release (11-20); its entry still names the removed recovery
ladder and needs its text brought current; which shipped-configuration rows the 11-28 path dropped | Stephen |

## 3. Proposed order

> **Revised 2026-12-01, crossing 176 (Stephen):** *"I think you're doing things that keep us from learning changes and
> which changes need to be made in the driver before we certify it."* Discovery comes first and certification runs
> once. **The order now:** Phase C becomes discovery on the golden cards (crossing 176's block G is that run). Then
> Phase D, the burn-down, as discovery visits, with block C's configuration builds run overnight as discovery too. Then
> Phase E, one fix set. Then **one certification**: the full regression with the stack report on both golden cards,
> the configurations and the shipped programs, at the final seal, itself cut to what it must certify (Stephen,
> 2026-12-01 evening; how it is cut is on his morning list). Then Phase F and Phase G as below. Below,
> "certify" in C means "discover".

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

**The final certification, as ruled 2026-12-02 (Stephen).** It supersedes Phase C's run list below.
- **What certification is:** *"The certification of the driver is the default build of the driver."* The stack check
  is a gate on stack depth, not the regression: *"stack checking is only used to certify that the code depth is
  appropriate."* The 16 configuration runs are dropped: *"If our regression tests certify every method … running the
  individual builds with different compile flags doesn't seem like it's needed."* Every configuration still compiles
  at the seal.
- **The cards:** *"we certify on the Violet and [SanDisk] Industrial … I also want the normal speed certify on Violet
  as well. It's an extra hour, but it's unattended."* The SanDisk Industrial 16 GB `$93E9C0A1` (catalog 11) is chosen
  because it takes the CMD23 read path that neither golden card exercises. It first needs a card-table row and one
  proving full regression; the Gigastone HE 8 GB is the fallback if that run leaves anything unexplained.
  **This is the standing choice, to be reassessed once the burn-down is complete** (Stephen: *"after we complete all
  of the burn-down activities and we have a better awareness of the cards, then we'll probably reassess before we go
  forward"*). The burn-down's Lexar items, taken to cause on today's driver, feed that reassessment.
- **The runs:**
  1. the stack audit, once at code freeze: the default sweep (stack check on, each suite's own features on) with
     `--stack-report` and `--hs-always`, on violet;
  2. normal-traffic certification: `--user-build` at 25 MHz on the SanDisk Industrial;
  3. normal-traffic certification: `--user-build` at 25 MHz on violet;
  4. high-speed certification: `--user-build --hs-always` on violet; its benchmark gives the published figures;
  5. each shipped program once; the external socket last (Phase G).

  About 65 min each for runs 1–4, measured on the 8 GB's full regression (3,912 s).
- **Desk work this needs:** the SanDisk Industrial's card-table row; the format and fsck suites honouring
  `RT_USER_BUILD`; compiling every configuration build at the seal.

**Phase C — bench visit 1: certify the driver and the utilities (golden cards, mostly unattended).**
The full regression on the 8 GB and on violet with the new tests, run with `--stack-report`; the shipped
configurations and shipped programs (including `SD_FAT32_fsck`); the attended minutes: CMD0 and CRC OFF, one card
pull after an expiry, a byte ≥ $80 into the demo shell, the `\13.5` print. A red here goes back to Phase B before any
burn-down, so the burn-down runs on certified code.

**Phase D — the burn-down, re-scoped (Stephen, 2026-12-01 evening): small, pointed visits, not a pass over the
catalog.** *"We're going to go through smaller, pointed benches … closing out each of the pieces … These big, long
7-hour runs are not warranted till final certification … making it smaller wall clock and making it essential to what
we need to certify."* Each visit carries only the tests of what changed at the desk and the pointed runs that close
named open items, each on the card that closes it, with the least wall clock (operating core item 4). Visit 1 was
crossing 177 (`DOCs/Analysis/CROSSING-177-STUDY-2026-12-01.md`). The scope of the next visit is decided with Stephen
after his rulings («#295»). The list below is the pool such visits draw from, by the item each closes; it is no
longer run whole, and "then every other card" is dropped: a card is seated only when it closes a named item.
*Was:* "bench visits 2 and 3: the burn-down, riskiest first, with the timings. High-Speed cards first …"
The pool: High-Speed cards first (integrity suite, entry and exit, cards 25 and 33 for the switch-back), then the targeted
seatings (red Lexar, PNY 16 GB, MAX Endurance), the off-grid identify card, the rechecks («#289», closed 12-01); for a card seated for an item, our format, an
audit right after it, the benchmark and the closing identify only where the item needs them. The five reformats and the init-count
comparison ride in their cards' seatings; mount time on the saturating cards and the census ride along. The TX pad
rungs run here if the ruling asks for them. The PNY Elite joins when it arrives.

**Phase E — fix what the burn-down found.** Any driver or utility change re-runs Phase C on the golden cards.

**Phase F — the numbers and the review.** Performance tables, footprint, test counts and the release notes from the
final transcripts; Stephen's one review of the voiced docs and changelog.

**Phase G — the external socket, the final check.** Sealed in advance at the final commit; the two golden cards.
Then close-out and the tag.

## 4. Where the remaining items land in the plan

Counted from `CLOSE-OUT-REMAINING-2026-12-01.md` (its section numbers in brackets).

| Phase | Items | What they are |
|---|---|---|
| **A — rulings** | about 25 | 13 acceptance groups for user-affecting items not reproduced or not measurable [7]; the configuration rows the 11-28 path dropped; the stop() CMD59 hand-back, the debug channel after stop(), the compaction entry settle, the preallocated chain; whether restated session #4's one allowed hold is design; the TX pad rungs (rule c167 is the pad map, or run them); the Maxell deferral conflict; owner-close candidates. **Several decide whether a Phase B fix or a Phase C/D measurement exists at all.** |
| **B — desk** | about 45 | Code: 2 now (`RX_POLL_LIMIT` re-survey, wrapping capacity), the demo-shell message, up to 5 more if rulings say fix [1, 2]. Tests: 21 entries — the fsck headroom measurement first, 7 fsck groups, 2 formatter, identify, compactFile, clock-rate write-flush, the raw `$FFFF_FFFF` hook, the re-check hook [3]. Docs: 16 of the 22 doc entries [4]. Tools: 3 (flexspin is a host measurement) [5]. **New:** the `$0000_0E2F` and MAX Endurance log study (Stephen 2026-12-01). |
| **C — bench 1, golden cards** | about 25 | The full regression with the new tests and `--stack-report`, which proves `START-IS-NOT-LOCKED`, the empty-tag and `$FFFF_FFFF` entries and every DONE [8]; shipped configurations and shipped programs [8]; FIXED proofs on any card: the `\13.5` print, the read-only benchmark, the stack sweep, the clock-rate write-flush, the compactFile link failure [6]; attended measurements: CMD0 and CRC OFF, expiry then card pull, a byte ≥ $80, the R1-timeout late answer [6]; the hot-path re-capture and the bus-audit open items on violet [6]; flexspin on the host. |
| **D — burn-down** | about 20 | HS FIXED proofs: baseline delay and verify sector on every HS card, card 25's strand, switch-back on 25 and 33 [6]; off-grid identify (SanDisk Ultra or MAX Endurance); mount time on the eight saturating cards; the census per card (characterize fix, the leading-byte check on every card); red Lexar ×2, PNY 16 GB, SP Elite from cold, MAX Endurance, Lerdisk, the init-note card, the Maxell recheck; the TX pad rungs if ruled; the formatter's AU-larger branch if a card shows it; the sheet card-mark tool first. |
| **E — fixes** | unknown | Whatever C and D find; any code change re-runs C. |
| **F — numbers and review** | 6 | Footprint, performance doc, test counts, release notes and known issues, internal records, the final CHANGELOG [4]. |
| **G — external and tag** | 2 | The external-socket row of the shipped configurations; CHANGELOG "unreleased" → the date. |
| **Not this release** | 13 + 1 | The holdoff group; the `$0000_0E2F` card study itself (post-release, 11-20) — its log review is in B. |

## 5. What Stephen is asked tonight

The order above, and the go to start Phase A's rulings in the morning and Phase B's desk work tonight.
