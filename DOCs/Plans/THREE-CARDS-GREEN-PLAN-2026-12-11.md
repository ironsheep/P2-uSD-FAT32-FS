# Three cards green: the plan after crossing 198 (2026-12-11)

**What we are doing now.** Stephen, 2026-12-11, after the container's first reply to crossing 198 offered a menu of
fixes and not a plan: *"What work do we have to do to get these three cards all green? What work is outstanding?
Which issues do we still have to chase to root cause?"* He then said: *"write this down as what we're currently
doing."*

**Standing orders that bind this plan:**
- **No code change of any kind until Stephen picks** (12-11). He chooses which changes go in before the next bench.
- **Driver changes are held until card testing motivates them** (12-11).
- **The correctness bar:** sound transactions in the best order, and fsck cleans up the rest (overlay D5).

**Sources:**
- the crossing 198 reading: `DOCs/Analysis/FRONT-S-SYMPTOM-LEDGER-2026-11-07.md`, *Crossing 198*, S80–S83;
- the hand-back: `SOCKET-SHMOO-RUN-NOTES.md`, SESSION 270.

**Crossing 198 results** (seal `202d3eb`, the reduction):

| card | crossing 197 | crossing 198 |
|---|---|---|
| card 3, all 42 suites | 15 failed checks | 8 failed, in 3 suites; 39 suites green |
| card 25, 13 suites | 2 stale totals | 517/1 |
| card 11, 13 suites | 520/9 | 514/2 |

- APP 167/169.
- Every identify step passed, and both benchmarks passed.
- Bus-bound throughput is within 0.3% of crossing 197.

## Where a resume stands

- **The bench:** shut down at Stephen's word (12-11, about 21:25Z; `.claude/rig-state`). Card 11 is seated and the
  board is powered off. The container holds the baton (crossings 253).
- **Waiting on Stephen:** the plan below was given to him, with one question, unanswered at the exit: *"Should I
  build visit 1 as above, including the two extra cards? If yes, which two?"* The container's suggestion was one card
  from a different maker than 3, 11 and 25, plus the new PNY 32 GB at holder #23, which has no history yet.
- **Next step:** ask that question again at resume. Build nothing until he answers and picks the changes.

## What "all three green" means

One seal; all 42 suites green on each of cards 3, 25 and 11; APP green on the same framework. Today only card 3 has
had a full sweep at `202d3eb`; cards 25 and 11 ran 13 suites. So even with every red fixed, two more full sweeps are
owed, about 70 min each.

## The eight reds and what closes each

| # | card | red | cause | what closes it |
|---|---|---|---|---|
| 1 | — | APP: `apparatus/SD_RT_mount_tests.{cogmap_neg,stack_neg}.expect` | **known**: the container missed them when `202d3eb0` took mount from 111 to 110 tests (planning gap filed) | four numbers (below); the bench re-proves APP (24 min) |
| 2 | 3 | file_write setup (`fixturesReady()`, test :1019, :1035) | **known**: the test demands a known FSInfo free count; FAT32 allows `$FFFFFFFF` | test-side: `sd.freeSpaceExact()` then `sd.sync()` before `map.fsInfo()` (pattern: error_injection `settledFreeCount`, test :4724) |
| 3 | 11 | error_injection #41 | **known**: the stop draws `$08`; the driver recovers, retries, and the retry succeeds (as designed); the test expects E_TIMEOUT | test-side, at test :2277: accept E_TIMEOUT, or SUCCESS with one proven recovery, one retry and last recovery reason CSRN_STOP_UNCONFIRMED |
| 4 | 3 | crc_validation #34 | **open: RC1** | evidence, then a fix |
| 5 | 3 | multiblock #28 | **open: RC1** (same card behaviour) | evidence, then a fix |
| 6 | 25 | error_injection #42 | **open: RC2** (new at `202d3eb`) | evidence, then a fix |
| 7 | 11 | error_injection #42 | **open: RC2** (worse at `202d3eb`) | evidence, then a fix |
| 8 | 11 | #41's `$08` itself | **open: RC3**: is our stop frame intact? | evidence; may be a driver defect |

**Why #8 is separate from #3:** item 3's test fix makes #41 pass, but does not answer why card 11 rejects our CMD12's
CRC. Under the "every transaction is sound" standard, that question is its own item.

**The APP edits** (the bench's "got" values):
- `cogmap_neg.expect:12`: `totals=111 Tests - Pass: 110, Fail: 1` (`failed_tests=16` stays).
- `stack_neg.expect:14`: `totals=109 Tests - Pass: 107, Fail: 2`.
- `stack_neg.expect:16`: `scored_nothing=108`.
- `stack_neg.expect:17`: `failed_tests=109`.

## Root causes still to chase

### RC1: card 3 goes silent after it refuses a write for a bad CRC (reds 4 and 5)

**What we know:**
- In both tests, the command after the `$0B` refusal gets no R1, so the driver recovers the card.
- In crc #34, write result 8 means the re-sent CMD24 drew no R1. The fault hook's count is not cleared by the
  recovery, so the retry is refused again. That gives CSRN_RETRY_FAILED, then NEEDS_POWER_CYCLE, and the suite stops.
- It was identical at crossing 197 (`…162247:300`), so the reduction did not cause it.
- In multiblock #28 the earlier symptom (the drain) is fixed. Only "no recovery ran" fails: the end after the refused
  block was unconfirmed.

**The question:** does the driver send the next command while card 3 is still busy (our defect), or is the card at
fault?

**The evidence:**
- crc_validation already has a recording build for this window, `-D WIRE_34 -D W34_REFUSED`. It records CS, SCK, MOSI
  and MISO at system clock (isp_bus_monitor, capture cog 7) around the write after the refusal. Read it with
  `tools/rec_extract.py`.
- multiblock #28 needs one note line right after the write: `getLastCMD12R1()`, `getLastUnconfirmedStop()` and
  `getLastRecovery()`, to show whether the stop reply or the CMD13 failed. multiblock also has BUS_INSTRUMENT.

**Driver candidates, held:**
- In the PH_WRITE_REFUSED branch of `endCard`, leave a stop that drew no R1 to the CMD13, as PH_READ_STREAM now does
  (`last_cmd12_r1 <> $FF`). Unproven until the note line prints.
- Or a fix to the busy wait before the re-send, if the capture shows the card still busy.

### RC2: a read whose burst expired is not ended cleanly any more (reds 6 and 7)

**What we know:**
- **Card 25:** it was green at crossing 197 with the same 3/1/17 counts. Now 2 forced-expiry probes read the sector
  back wrong.
- **Card 11:** the first expiry probe ends with the recovery's CMD0 failing (reason 4, step 1). The line samples
  afterwards are not `$FF` (`$0035 $0039 $000F`), so the card is still sending when CMD0 lands.
- **The container's own miss:** the independent audit predicted this before the bench ran, as its finding 6. An
  expired burst stops SCK where it is, possibly mid-byte. The removed CS pulse in `endCard(PH_READ_STREAM)`, and the
  removed init drain, were what put the card back on the byte grid afterwards. The container set the finding aside.

**The question:** which removal matters, and on which card.

**The evidence:**
- error_injection has no recorder. Add a recording window around #42's first expiry probe. That is test-side
  instrumentation, like crc's WIRE_34.
- Note lines: which probe failed and how (card 25: `letThrough`, `bForce`, `recoverStatus` and `outcome` at the
  `exBadRecover++` site, test :2476), and the init's replies after the first probe (card 11:
  `getInitCmdReplies()` and `last_init_error`).

**Likely fix, held, and a ruling for Stephen against the spec rule:**
- restore the realignment after an expired burst only; or
- clock out the card's block, as a read, before the init's CMD0 when the line is not `$FF`.

### RC3: card 11 answers our CMD12 after a stall with "command CRC error" (red 8)

**What we know:**
- R1 `$08` is COM_CRC_ERROR (spec, line 28908). It arrives one bit late.
- The same card answers the same stop frame `$00` in 54 of 54 ordinary multi-block stops.
- The stall's SCK teardown (`XSTOP`, `DIRL _sck`, `DRVL _sck`) is the only non-byte-aligned clock event on that path.

**The evidence:** the same error_injection recorder, around #41's stop. MOSI shows whether our frame was intact.
RC3 is probably RC2's mechanism seen from the other side: a frame that starts off the byte grid.

### RC4 (low): which suite leaves card 3's FSInfo free count unknown

It is legal FAT32, and red #2's test fix closes the red without it. Card 3's sweep with `--audit-each` (a FAT32 audit
after every suite) names the suite at no extra build cost. Worth knowing: a suite that leaves the volume dirty may be
hiding an unmount problem.

## Outstanding work that does not block green (needed for the release)

- «#317»: fsck audits both FATs against the directory tree (ruled yes; waits for Stephen's pick).
- «#318»: move writes the destination first, plus fsck's cut-move rule. Held for a motivated driver change.
- W9: the deliberately wrong CMD16 frame at mount, staged as its own change (spec §E5).
- The seeded-fault campaign: 14 seeds lost their catching test with the hooks.
- README test counts: at closeout only.
- Long-name orphans: parked (`PC-LONG-NAME-CLEANUP-LEAVES-AN-ORPHAN-ON-A-CUT`).

## The bench plan: two visits, discovery and then certification

### Visit 1: discovery (about 1 h 40 min, two swaps)

**Its changes are test-side only:**
- the fixes for reds 1, 2 and 3;
- the RC1 note line in multiblock #28;
- the RC2 note lines in error_injection #42;
- a recorder window in error_injection, for #41's stop and #42's first expiry probe.

**The runs:**
- **Card 11:** error_injection in the recording build, once with the #41 window and once with the #42 window (≈4 min
  each), then the 13 suites (15 min) to confirm the test fixes.
- **Card 25:** error_injection with the #42 notes and the #42 window (≈5 min), then the 13 suites (13 min).
- **Card 3:** crc_validation `-D WIRE_34 -D W34_REFUSED` (≈2 min); multiblock with notes (≈1 min); then the full sweep
  with `--audit-each` (≈90 min).
- APP once (24 min).
- **Optional, offered to Stephen:** error_injection, multiblock and crc_validation on two more cards (≈10 min each),
  to see whether card 3's silence and card 11's `$08` are card classes or single cards.

### Between the visits, at the desk

Read the captures and name RC1–RC3 with evidence. Bring Stephen the driver fixes they call for; he chooses which to
accept.

### Visit 2: certification

One seal; APP; full sweeps on cards 3, 25 and 11 (≈4 h with swaps).
