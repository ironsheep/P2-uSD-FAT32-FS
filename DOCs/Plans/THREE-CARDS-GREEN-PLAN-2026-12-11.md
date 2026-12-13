# Three cards green: the plan after crossing 198 (2026-12-11)

**What we are doing now.** Stephen, 2026-12-11, after the container's first reply to crossing 198 offered a menu of
fixes and not a plan: *"What work do we have to do to get these three cards all green? What work is outstanding?
Which issues do we still have to chase to root cause?"* He then said: *"write this down as what we're currently
doing."*

**Standing orders that bind this plan:**
- **A small visit first** (Stephen, 12-13): *"small visit now for the bench. Gather all the information we can so
  we can tell what we have to do for the driver."* Test-side changes for it go ahead.
- **Driver changes are held until card testing motivates them** (12-11). He picks the driver fixes after the small
  visit is read.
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
- **Since crossing 198:** the suite-essentials sprint removed about 210 tests and landed the test-side fixes for reds
  1, 2 and 3 with the note lines and recording windows (`7c84c449`, `e59a960f`). None has run on a card yet.
- **Nothing waits on Stephen.** The question about two extra cards is withdrawn: the small visit runs the three
  cards only.
- **Next step:** the small visit (task 346), then its reading (task 348), then his pick of the driver fixes.

## What "all three green" means

One seal; run sets A and B green on each of cards 3, 25 and 11, and set C green once; APP green on the same
framework. (The sets are the suite-essentials sprint's split of the roster; before it this line read "all 42
suites".)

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

## Root causes: what the logs show

Read from the existing logs on 2026-12-13 by two read-only passes, their key lines checked at the desk. Each
statement is marked traced (shown in code or a log line), inferred, or unknown. Test numbers are the suites' numbers
at crossing 198; the sprint has renumbered some since.

### RC1: card 3 after it refuses a write for a bad CRC (reds 4 and 5)

**crc_validation #34** (log `261211-122515:296-316`):
- **Traced:** the whole failing call takes 17 ms, so the re-send did not wait out a lost reply (that takes a full
  second). The recovery reason is "phase unknown", status 0: the recovery ran and proved the card good.
- **Traced in code, not shown to be what failed here:** the fault hook's count is cleared only by
  `clearTestErrors()`, never by a recovery (driver `:25444`, `:10078`), so a retry after a recovery can be corrupted
  again. The log shows 2 corrupted attempts of 3, which fits the retry dying at its CMD24 with or without one more
  corrupted attempt.
- **Traced:** write result 8 is the retry's CMD24 whose frame was never sent (`:25132`): the byte before it was
  not one the driver sends after.
- **Traced in the log:** the call holds two raises. The first (reason 2) is recovered, status 0. The second, in
  the retry, is the one that fails the call; its own reason is overwritten by reason 6 (retry failed), and the
  final state is "needs power cycle".
- **Unknown, and the small visit's question:** which driver step made each raise. Several steps raise the same
  reason (the busy wait `:26794`, the byte before a command `:23507`, an expired command argument `:23348`, the
  end-of-transaction verdict and its status command), and no record the driver keeps survives the recovery and
  retry to tell them apart. The step is read from the wire: two recordings, one frozen at each raise.
- **Traced:** card 3 answered this re-send differently from the Lexar and SanDisk on 12-01 too (-7 against -5).

**multiblock #28** (log `261211-122446:333-340`):
- **Traced:** the data is good and reads back. The only failing check is "no recovery ran"; one ran.
- **Unknown:** which step triggered the recovery, the stop's reply or the CMD13 after it. The note line that prints
  it landed after that run.
- **A spec reading, not a trace:** after a refused block the card is back in its transfer state, where a stop is not
  a legal command and the reply is undefined. Card 3 answers such a stop with silence (lifecycle log
  `261210-162130:219-224`). So "no recovery ran" may ask more than the spec promises. Relaxing it is Stephen's ruling.
- This test was added on 12-08 and has never passed on card 3.

**When it started:** green on 11-30 and 12-01, not run until 12-10, red since. Five driver commits lie between
(`db5c6872`, `340e8a29`, `0d444148`, `5997ba26`, `ee8a02c2`); not bisected.

### RC2: a read that lost a byte is not recovered any more (reds 6 and 7)

- **Traced:** the hook (`setTestForceRxExpiry`, driver `:10394`) clocks the byte in full and discards it. The clock
  does not stop mid-byte, and the wire stays byte-aligned. The earlier note here described the stall test.
- **Traced by timeline, the cause on card 25:** green on 12-09 and 12-10, red on 12-11 at `202d3eb0`, with nothing
  else changed. Two follow-up reads return the wrong sector (log `261211-134112:314-318`); which two is unknown.
- **What `202d3eb0` removed on this path:** the drain in `initCardStartup`; the "phase unknown" end of the card
  (drain, `$FD`, stop) that recovery called first; the CS pulse and second stop at the end of a read.
- **Card 11** (log `261211-140137:345-570`): the recovery's CMD0 fails, and the line samples are data bytes stepping
  forward probe by probe, so the card is still sending its block. **Inferred:** the removed drain was what finished
  that block before the CMD0.
- The independent audit of the reduction predicted this, as its finding 6, and the container set it aside.

**The fix is a driver change, and it is Stephen's pick.** The spec is silent on what a card does when the host
stops clocking a block, so a drain is not a sanctioned send, yet card 11 needs its block finished before a CMD0.

### Are the injections valid by the spec?

Yes, for the tests behind these four reds: a lost received byte keeps alignment; a read may be aborted at any time
by CMD12 (`Part1PhysicalLayer.txt:6107`); a data-CRC refusal is a defined token (`:29045`), and the forced bad CRC
was ruled in on 12-01. Two narrow parts go past the spec: the crc hook replaying after a recovery, and multiblock's
"no recovery" check.

### RC3: card 11 answers our CMD12 after a stall with "command CRC error" (red 8)

**What we know:**
- R1 `$08` is COM_CRC_ERROR (spec, line 28908). It arrives one bit late.
- The same card answers the same stop frame `$00` in 54 of 54 ordinary multi-block stops.
- The stall's SCK teardown (`XSTOP`, `DIRL _sck`, `DRVL _sck`) is the only non-byte-aligned clock event on that path.

- The `$08` is there on 12-09, 12-10 and 12-11, with and without the removed CS pulse, so the reduction did not
  cause it. It is unexplained.

**The evidence:** the 12-10 stop capture (ledger S60: 62 stops recorded; this stop is `$FF $84 $7F`, 8 of 8, and
the host's clock counts are whole bytes). Read at the desk for whether our stop frame is intact on MOSI.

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

## The bench plan: a small visit, then certification

### The small visit (task 346; two card changes)

The driver is unchanged. The only new edit is test-side, in the crc suite: two recording windows, frozen as the
driver's card state rises the first time and the second time inside the refused write (`-D WIRE_34 -D W34_RAISE`,
`-D W34_RAISE_B`), and a note line with the byte before the last command frame and the call's re-send count. The
visit also carries the framework's proof run, which the sheet check requires of any visit on a changed framework.

- **Card 11 (seated):** error_injection with its notes, and its recording build for the expired-read window
  (RC2). The plain run also confirms the stall-test fix. No new recording of the stall's stop (RC3): the 12-10
  stop capture already holds it, and it is read at the desk for whether our stop frame is intact.
- **Card 25:** error_injection with its notes, to name the two failing reads, and the expired-read recording (RC2).
- **Card 3:** multiblock with its note line (which reply triggered the recovery); crc_validation plain and in the
  state-raise recording build (the byte that made the driver raise the state); file_write (confirms the setup
  fix).

No full sweep, no apparatus run and no seeded-fault run rides along.

### Between the visits, at the desk (task 348)

Name each cause with its evidence. Bring Stephen the driver fixes they call for; he chooses which to accept, and
they land as one set.

### The certifying visit

One seal; APP; sets A and B on cards 3, 25 and 11, set C once. It also carries what the suite-essentials sprint
still owes the bench (that plan's section 12 and revision R10).
