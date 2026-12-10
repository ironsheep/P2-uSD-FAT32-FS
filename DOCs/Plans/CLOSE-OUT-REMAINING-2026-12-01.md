# Remaining work in front of v1.8.0 — after the close-out sweep (2026-12-01)

> **A SNAPSHOT, taken the morning of 2026-12-01, before the overnight close-out and crossing 177.** Many lines here
> have since closed (the §1 `RX_POLL_LIMIT` re-survey and the `calcDataCRC` check, the §2 demo-shell message, most of
> the §4 doc entries, and most §3 test entries, which now have tests written and await their bench run). **The live
> state of every line is its punch entry:** run `cd tools && ./check_punch_list.sh`, and read the entry. Crossing 177
> added `INIT-CMD12-WAITS-ONE-SECOND-FOR-AN-R1-IT-IGNORES`, `FORMATTER-WEDGED-MESSAGE-SAYS-POWER-CYCLE-UNCONDITIONALLY`,
> `CAPACITY-CHECK-DROPS-ITS-SAVED-SECTORS-AFTER-A-FAILED-PUT-BACK` and `RUN-TEST-BROKEN-PIPE-ON-A-LONG-MARKER-LIST`
> (all fixed at the desk the night of 12-01, unproven on hardware), and the five unexplained wire items (the study's
> §2 four, plus the init CMD12 entry's unexplained note), listed on `MORNING-LIST-2026-12-02.md`. **§7 is superseded** (2026-12-10): its rulings were made on 12-02, carried
into `RULING-PACKETS-2026-12-07.md`, and what is still his is the one release-time list there («#295»).

Every line names its punch entry (`DOCs/Plans/PUNCH-LIST.md`) and whether it is user-affecting (**UA yes** / UA no).
Checker after the close-out audit pass (2026-12-01): 255 items · open 165 · fixed 34 · done 29 · parked 27 · 53 open
user-affecting (19 fix · 21 measurement · 13 ruling · 0 unknown) · 19 user-affecting FIXED entries block the tag until DONE.
(Before the audit pass: 246 · open 156 · fixed 30 · done 33 · 46 open UA, 16/20/10 · 15 UA FIXED.)

**`DOCs/Plans/FINAL-DRIVER-PASS-PLAN.md` is tracked** (checked 2026-12-01) and is the source of the §2 doc deliverables
named on four entries (E_NO_CARD Q6c, the 128-TAAC table, THEORY's E2 retry, the compilation-guide text).

## 1. Driver code fixes (container)

- `RX_POLL_LIMIT` call-site re-survey at `fd5c66c5` (the FIXED entry *⛔ `RX_POLL_LIMIT` is tighter…* names it) — **UA yes**
- One desk check of `calcDataCRC()`'s length trap, then close *Untidy, no wrong result today* — UA no
- `R1-TIMEOUT-LEAVES-A-SLOW-CARD-UNSYNCED` — fix only after its measurement (section 5) — **UA yes**
- `OPEN-WRITE-ON-EMPTY-ENTRY-DROPS-A-PREALLOCATED-CHAIN` — code only if the ruling (section 6) says keep the chain — **UA yes**
- `COMPACT-FAILED-ENTRY-SETTLE-ON-A-FAILING-CARD` — code only if the ruling says change it — **UA yes** (reclassified: Application tier, data correctness)
- `DRIVER-SPEC-DIVERGENCES-WITHOUT-A-RULING` (now three items) — code or doc per ruling — UA no
- `STOP-CMD59-HANDBACK-SENT-ONCE` (NEW, split from the above) — re-send code only if the ruling says change it — **UA yes**

## 2. Utility code fixes (container)

- `FORMAT-TRUSTS-A-WRAPPING-CAPACITY` — last-cluster read-back, or the limit documented — **UA yes**
- Demo shell's mount-failure message per final-pass Q6c ("no card, or a card that does not respond …"), under
  *`E_NO_CARD` is returned for a card that is present…* — **UA yes**

## 3. Tests to write (container; each needs a bench run to count)

- `COMPACTFILE-AND-UNNAMED-CHAIN-CLAUSES-UNTESTED` (NEW): six non-holdoff tests — compactFile() old-chain free fails,
  verify read fails, releaseUnnamedChain() limbs (a)-(e); only `E_VERIFY_FAILED` (a dropped write) is holdoff — **UA yes**
- `COMPACT-PARTIAL-LINK-LEAKS-ON-FAT-FAILURE` (DONE → FIXED): a compactFile() link-failure test (the #39 pattern on
  compactFile), or Stephen accepts the shared-helper argument — **UA yes**
- `FORMAT-DATA-AREA-NOT-AU-ALIGNED` (DONE → FIXED): verify-by is `FORMAT-TESTS-LAYOUT-BRANCHES`' AU-larger test — **UA yes**
- `SPI-RATE-STALE-AFTER-CLKFREQ-CHANGE` (FIXED): the verify case "a write flushed between the change and the remount" does not exist in clock_rate — **UA yes**
- `RAW-READ-OF-SECTOR-FFFFFFFF-IS-A-CACHE-HIT` (FIXED): the named test hook (zero the learned size, read $FFFF_FFFF) does not exist — **UA yes** (or ruling: accept the desk read)
- `FSCK-SUITE-HUB-AND-STACK-HEADROOM-UNMEASURED` — first: a fresh map and stack reading, before any fsck test below — UA no
- `FSCK-TESTS-REPAIR-WRITE-FAILURES` — UA no (holdoff narrowed: `writeFAT()`'s re-read is in-spec and owed here; only the dropped-write read-back is held)
- `FSCK-TESTS-FAT1-FAT2-CONSISTENCY` — UA no
- `FSCK-TESTS-FSINFO-AND-BACKUP-GUARDS` — UA no
- `FSCK-TESTS-WALK-LIMITS-AND-STOPS` (includes the five held clauses' four non-holdoff limbs and the pass-3 seed) — UA no
- `FSCK-TESTS-WINDOWED-WALK-ON-LARGE-VOLUMES` — UA no
- `FSCK-TESTS-LONG-NAMES` — UA no
- `FSCK-TESTS-BOOT-RECORD-REFUSALS` — UA no
- `FORMAT-TESTS-LAYOUT-BRANCHES` — UA no
- `FORMAT-TESTS-GUARDS-AND-FAILURE-PATHS` — UA no
- `IDENTIFY-PROGRAM-HAS-NO-REGRESSION-TEST` — UA no
- `COVERAGE-GAPS-HELD-WITHOUT-A-ROUTE` — UA no
- `TEST-FRAMEWORK-AND-SUITE-RESIDUES` (+ stale-count after test 64, format's no third attempt, idleAbort 4-of-4 race: reasons to record) — UA no
- `SECTION-MASKS-RETURNPAIR-RECHECK` (the test hook; + owner judges the restated #4's one allowed S2 hold expiry) — UA no

## 4. Docs to correct (container)

- `SHIPPED-DOCS-CARRY-DRAFT-BLOCKS` (NEW: tutorial HS note, compilation-guide flexspin claim, migration-guide v1.6.1
  block; CHANGELOG "unreleased" at the tag) — **UA yes**
- `MIGRATION-GUIDE-V180-NOT-SHIPPED-OR-LINKED` (NEW: release.yml copy line, both READMEs) — **UA yes**
- `COMPACTFILE-DOC-DESCRIBES-THE-OLD-LOST-CHAIN` (NEW: `micro_sd_fat32_fs.spin2:4586-4587`) — **UA yes**
- `ASYNC-DOCS-DESCRIBE-A-BUS-LOCK` — **UA yes**
- `DRIVER-GUIDES-CONTRADICT-THE-FINAL-PASS` (CMD25 re-send, start from one cog, volumeFlagsAtMount; + THEORY's E2 retry
  as an explicit deliverable) — **UA yes**
- `CHANGELOG-LACKS-THE-FINAL-DRIVER-PASS` (+ migration guide, reportStackDepth −2) — **UA yes**
- `FORMATTER-DOCS-CONTRADICT-AU-ALIGNMENT` (+ cluster-size trade, FORMAT_SPC_<n>) — **UA yes**
- `SOCKET-TIMING-CASE-STUDY-PREDATES-THE-HS-READ-DELAY` — **UA yes**
- `MULTI-COG-PATTERN-DOC-DESCRIBES-THE-RETIRED-MAILBOX` (+ ARCHITECTURE-DECISIONS :154/:205/:216 api_lock flow, :406 stale cite) — **UA yes**
- `SHIPPED-COMMENT-AND-GUIDE-GAPS-FROM-THE-SWEEP` (nine items, incl. the prose read of the demo shell and mem_strings, and
  createFileNew()'s E_FILE_EXISTS wording vs a volume-label entry) — **UA yes**
- `RELEASE-DOCS-POINT-TO-UNSHIPPED-FORMAT-THEORY` (+ THEORY :121/:255 → DOCs/Reference; README.md:52; driver cite now :12297) — **UA yes**
- `THEORY-OUTSIDE-CHAPTER-4-DESCRIBES-OLD-SUITES` — **UA yes**
- *`E_NO_CARD` is returned for a card that is present…* and *`E_CARD_WEDGED` detection was INVERTED…*: the Q6c doc text
  and demo-shell message (now an explicit deliverable on the E_NO_CARD entry, whose stale recovery-ladder text was
  rewritten), then close both — **UA yes**
- *⛔ The singleton driver is declared twice…*: the compilation-guide text (6f triple declaration + A1 tier move, now an
  explicit deliverable; plus the ruling, section 7) — **UA yes**
- `SDSC-TIMEOUTS-UNEXERCISED`: the final-pass §2 128-TAAC table text (now an explicit deliverable; plus the ruling) — **UA yes**
- *Four different driver footprint figures…*: measured from the sealed build — **UA yes**
- `PERFORMANCE-DOC-LISTS-UNRUNNABLE-AND-MISLABELLED-CARDS` (rows and the 350/250 MHz, "15 cards" methodology text): after the burn-down — **UA yes**
- *The regression-test counts in three READMEs…*: once, at closeout, from the green transcript — **UA yes**
- `RELEASE-NOTES-QUALITY-TREND-AND-KNOWN-ISSUES`: at closeout, after the acceptances — **UA yes**
- `INTERNAL-RECORDS-STALE-AT-CLOSE-OUT` (RELEASE-STATUS blockers, hypothesis ledger, TD-009, archives, coverage report;
  + BUS-AUDIT-DRIVER-CHANGE :3-5 contradiction, GATE-TIER-RESHAPE and FOUR-MIRROR statuses, COVERAGE-GAPS row 12 closed
  by multicog's "The Arrival Queue") — UA no
- `CARD-BEHAVIORS-POINTS-AT-CLOSED-ENTRIES` (NEW: B5, B10, B17, B25, B27, B28; not shipped) — UA no
- `USER-REPORTS-FOLDER-NEVER-RECONCILED` (NEW: upstream defects and the label report closed by code; the Earl report's
  per-item disposition owed) — UA no

## 5. Tools (container)

- `FLEXSPIN-COMPILE-NEVER-CHECKED` — now closes-by **measurement** (flexspin is not in the container): a compile where it
  is installed, or drop the claim — **UA yes**
- `SHEET-CARD-LINES-WITHOUT-THEIR-MARK` — before the burn-down swaps look-alike cards — UA no
- `CATALOG-LABELS-HARDENING-HELD-FOR-THE-FREEZE` — before the seal, or deferred by ruling — UA no
- `TOOLS-RESIDUES-FROM-THE-SWEEP` (check_doc_sizes row first) — UA no

## 6. Bench measurements owed

FIXED entries whose verify-by is a bench run (each **UA yes** blocks the tag until DONE):
- `HS-ENTRY-BASELINE-AT-THE-HS-DELAY` and *The High-Speed entry check admits a card on a verify sector…*: HS integrity on each High-Speed card — UA no / **UA yes**
- `TX-SWEEP-HEALTH-CHECK-STOPS-CARD-25`: the forced-CRC strand on card 25 — **UA yes**
- `CMD6-SWITCH-BACK-CONFIRM-RULE-UNMEASURED`: HS entry and exit on cards 25 and 33 — **UA yes**
- `INIT-CMD12-R1-RECORDS-THE-MISFRAMED-BYTE`: identify on an off-grid card (SanDisk Ultra or MAX Endurance) — **UA yes**
- *The recovery flush costs 1.31 s…*: mount time on the eight saturating cards — **UA yes**
- `MEM-STRINGS-NUMERIC-ESCAPE-SWALLOWS-PERIOD`: one print of `\13.5` — **UA yes**
- *⛔ Shipping worker `STACK_SIZE`…*: the full `--stack-report` sweep at the frozen driver — **UA yes**
- `BENCHMARK-READ-ONLY-BUILD-WRITES-THE-CARD`: READ_ONLY build, raw compare of the test sectors — **UA yes**
- `CHARACTERIZE-CMD-SUPPORT-WRONG-BYTE`: census per card — **UA yes**
- `CSD-SIZE-DECODER-TAKES-ANY-STRUCTURE-AS-V2`, `FORMAT-DIAG-LINE-NAMES-THE-WRONG-WRITE`: desk reads named as verify-by — **UA yes** (no bench)
- `START-IS-NOT-LOCKED` (DONE → FIXED): SD_RT_session_tests green on both golden cards at `e9f55f73` or later, plus multicog
  #20 (green at c174) — **UA yes**
- `T2-LEADING-BYTE-ON-EVERY-CARD` (DONE → FIXED, original verify-by "$00 on every card"): `$04`/`$24` on the asdfg SDSC
  cards, `$01` on two CID-unreadable runs — owner judges whether those meet the intent — **UA yes**
- `COMPACT-PARTIAL-LINK-LEAKS-ON-FAT-FAILURE`, `FORMAT-DATA-AREA-NOT-AU-ALIGNED` (DONE → FIXED): their verify-by is a test
  to write first (section 3), then a bench run — **UA yes**
- Non-UA FIXED runs: `RECORDER-PROOF-UNDECLARED`, `STACK-PROBE-FALSE-HEALTHY`, `G1_EXPECTED_RISES`, `STAMP-CHECKER-STALE-SINCE-851A1C7`,
  `CAP-WINDOW-SHORTER-THAN-CARD-LATENCY`, the cluster-size override, the loader checksum race (countable from c174's logs),
  the instrument edit, `ERRINJ-66-UNREAD-SECTOR-REPORTED-AS-DIFFERING`, `BUS-MONITOR-CAPTURE-STACK-UNDER-BUDGET` (blocked by `STACK-BUDGET-CANNOT-SIZE-PARKOCCUPIER`) — UA no

OPEN measurements:
- *Whether CMD0 alone returns a card to CRC OFF is unmeasured* — **UA yes**
- *An expiry followed by card removal…* (Stephen pulls a card) — **UA yes**
- *THE TX PAD RULE IS A FIT TO FIVE POINTS…* and *The streamer phase pads are characterised at ONE sysclk…*: roster and pad map at 200/250/300 MHz (or a ruling that c167 is the pad map) — **UA yes**
- *A failed high-speed negotiation…* and *`attemptHighSpeed()` returns -7…* — **UA yes**
- `MULTIBLOCK-22-RED-LEXAR-READS-FAIL` and `LEXAR-ERRINJ-FSINFO-STALE`: step-8 targeted red Lexar seating — **UA yes**
- `PNY-16GB-ALIAS-SWEEP-AND-BUSY-FOREVER` (reclassified yes): step-8 PNY seating — **UA yes**
- `SERIAL-RX-BIT31-MAY-CARRY-C`: one byte ≥ $80 into the demo shell — **UA yes**
- `R1-TIMEOUT-LEAVES-A-SLOW-CARD-UNSYNCED` — **UA yes**
- `USER-REPORT-SU01G-SDSC-MOUNT-FAILS` (needs a genuine SDSC card; or the ruling in section 7) — **UA yes**
- `C174-CARD-DEPENDENT-TESTS-NOT-RUN` — UA no
- `SP-ELITE-64GB-NO-CMD0-ANSWER` — "owner may close" withdrawn: step-8 seating of card 28 from a cold power-up, reading
  CID, SCR and sector 0 — UA no
- `HOT-PATH-RECAPTURE-AT-THE-FINAL-DRIVER` (NEW, moved out of the research entry): recorder pass over E1/E2/I1/H1-H3 on
  violet — UA no
- `BUS-AUDIT-OPEN-ITEMS-O3-O4-O6-O7` (NEW; O6 judged not UA: a capture-coverage gap, the functional paths owned elsewhere) — UA no
- *Maxell NCard 4GB…*: the one format recheck («#289») — UA no
- Catalog/rig measurements already on the list (`LERDISK-…-C168`, `INIT-NOTE-CMD12-C1-AFTER-FORMAT`, `CARD-ATTRITION`,
  `STACK-CALIBRATION-*`, `SWEEP-PREFLIGHT-69-MINUTES`, the CW_NO_DATA_CRC census, …) — UA no

## 7. Rulings Stephen must make

**Filtered 2026-12-01 against every standing decision** (doctrine overlay *Only two kinds reach him*; the charter;
rulings in force; the final-pass answers; written acceptances on the entries). Of 36 items: **15 DECIDED** (an
existing ruling answers them), **12 ENGINEERING** (decided here, reason recorded), **9 STEPHEN**. Stephen's, in order:
1. Charter D10, the out-of-scope list (§6) — adopt as written, Maxell row corrected to the *Settled* recheck.
2. SDSC: ship the SDSC mount path unrun (no genuine SDSC card held) and answer the SU01G user from the code — accept.
3. Card aging and thermal (D9): disclose, not study — the text is written.
4. The singleton shape (final-pass 6f): keep shape and guard, document the dependency.
5. One release-time acceptance packet: SWALLOWED place 2, the compaction entry settle on a failing card, the
   preallocated chain dropped on open-for-write, the debug channel after `stop()`.
6. After certification and the burn-down: close as not reproduced — the 4 KB-cluster stall, C79, AUDIT-READS,
   FORMAT-68, DEFECT 2, the board-1-era symptoms (precedent: the stack-guard false positive closed that way, charter
   :276; if that precedent is taken, this item needs no ruling).
The DECIDED and ENGINEERING items are worked without asking; the original list below is kept for the record.

User-affecting items recommended **ACCEPT** (written acceptance on the entry):
- Not reproduced at certification (crossing 174 green on both golden cards): *⛔⛔ FOUR SUITES STALL INTERMITTENTLY ON A 4 KB-CLUSTER VOLUME…*,
  `C79-MULTIHANDLE-SYNC-HANG`, `AUDIT-READS-FAIL-AFTER-RAW-MODE-PROGRAM` (unless the red-Lexar seating reproduces it),
  `FORMAT-68-WILD-EXECUTION`, *⛔ DEFECT 2 — a complete FAT sector was written to LBA 0…*, *(x) a sweep hung twice for 299 s…* — **UA yes**
- `BOARD-ONE-ERA-SYMPTOMS-NEVER-CAUSED` (accept the S44 attribution; correct RELEASE-STATUS's two "blockers"; + the
  stack-guard false positive, guard intact at c174) — **UA yes**
- *⛔ SWALLOWED CONDITIONS…* places 1 and 2 (3, 4, 5 are fixed) — **UA yes**
- `SDSC-TIMEOUTS-UNEXERCISED` (no genuine SDSC card exists to measure; with the TAAC text written) — **UA yes**
- `USER-REPORT-SU01G-SDSC-MOUNT-FAILS` (answered by the current SDSC path, if no card can be had) — **UA yes**
- *(s) the phase half is ANSWERED…*: the thermal disclosure as final for 1.8 — **UA yes**
- *⛔ The singleton driver is declared twice…*: final-pass 6f, documented, no code change — **UA yes**
- *A failed high-speed negotiation…* / *`attemptHighSpeed()` returns -7…*: accept as mitigated and documented if the bench limb is not run — **UA yes**
- *An expiry followed by card removal…*: accept if no attended step is scheduled — **UA yes**
- The TX pad / streamer pad pair: rule that crossing 167's sweep is the pad map, or schedule the rungs — **UA yes**
- `OPEN-WRITE-ON-EMPTY-ENTRY-DROPS-A-PREALLOCATED-CHAIN`: accept as documented interchange behaviour, or fix — **UA yes**
- `INTERCHANGE-OVERSIZED-FILE-UNREADABLE` and *Four filesystem-layer findings…*: accepted in writing 11-30; record that as the entries' state (DONE as accepted, or PARKED for v1.9) — **UA yes**
- `SERIAL-RX-BIT31-MAY-CARRY-C`: accept if the one bench byte is not run — **UA yes**

Other rulings:
- `CATALOG-BURN-DOWN-OWED`: the burn-down discussion (RELEASE-STATUS's next step), and charter D11 — **UA yes**
- `CHARTER-RULINGS-AND-MATRIX-RECONCILIATION`: D10, D11, the §4.4 list rewritten, the matrix rows dropped or owed — UA no
- `SHIPPED-CONFIGURATIONS-NEVER-RUN`: which matrix rows the 11-28 path dropped — **UA yes**
- `COMPACT-FAILED-ENTRY-SETTLE-ON-A-FAILING-CARD` (now closes-by ruling) — **UA yes**
- `STOP-CMD59-HANDBACK-SENT-ONCE` (NEW) — keep and document, or re-send once — **UA yes**
- *`sd.stop()` KILLS THE DEBUG CHANNEL…* (line reconciled to its body: UA yes, closes-by ruling): accept as a harness
  matter (c174 logs show output after stop() arriving whole) or fund the paced-emission run — **UA yes**
- *`E_NO_CARD` is returned for a card that is present…*: accept the unwitnessed-wedge limit once the Q6c text is in — **UA yes**
- `DRIVER-SPEC-DIVERGENCES-WITHOUT-A-RULING` (three items) — UA no
- `RESEARCH-AND-INSTRUMENT-QUESTIONS-LEFT-OPEN` (closes-by unknown → ruling, as its body says) — UA no
- `SECTION-MASKS-RETURNPAIR-RECHECK`: whether the restated #4's one allowed S2 hold expiry is design or symptom — UA no
- Owner-close candidates found met but not changed here: `STALE-MDT-CANARIES`, `CARD-ATTRITION`,
  `STALL-EXPIRY-DESELECT-MID-BLOCK`, `TX-SWEEP-FAILING-PAD-LIMIT`, *`diagnostic-tests/` is outside every gate*, the test-budget
  entry (duplicate of the run_test.sh silence fix), the stage-4 read band (superseded by H1) — UA no

**Conflicts with the project's settled rules:**
- *Maxell NCard 4GB…*: the charter (§6) lists it as a standing deferral; CLAUDE.md *Settled* gives it one format recheck on the new formatter («#289»).
- ~~*Recovery attempt on Gigastone `$0000_0E2F`*~~ — **not a conflict (corrected 2026-12-01):** the card is the
  mid-write-busy specimen kept unformatted on purpose as the reproducer for a study with the bus recorder (Stephen
  11-19), placed post-release (11-20). Its entry still names the removed recovery ladder; bring the text current. The
  log study Stephen ordered 2026-12-01 (`$0000_0E2F` first, then the MAX Endurance, then the overlap) is a desk item.
- Line-versus-body class disagreements — reconciled by the close-out audit: *`sd.stop()` KILLS THE DEBUG CHANNEL…* → UA
  yes, ruling (body: possibly UA on a public method); the read/write speed policy (PARKED), *Samsung 00000 8GB…* and
  *Maxell NCard…* keep `no`, each body now saying why (a product decision with no v1.8 defect; card-specific, which the
  release gate's definition excludes).

## 8. Bench certification runs owed

- Session suite's restated tests (`40c79442`, `e9f55f73`) on both golden cards — crossing 175 had 2 EXPECT MISMATCH
  (`SECTION-MASKS-RETURNPAIR-RECHECK`); now also the verify-by of `START-IS-NOT-LOCKED` — **UA yes**
- The certification roster at the frozen driver (charter §7.5 step 9): proves `FILE-HANDLE-TAG-EMPTY-EQUALS-SECTOR-FFFFFFFF`,
  *A volume reaching sector $FFFF_FFFF…*, *`effectiveTxAlignDelay()`…* and re-proves every DONE — **UA yes**
- `SHIPPED-CONFIGURATIONS-NEVER-RUN` (user build, flags alone, MAX_OPEN_FILES 1/8, debug channels, external socket) — **UA yes**
- `SHIPPED-PROGRAMS-NEVER-RUN-ON-HARDWARE` (characterize, demo shell, four examples, `SD_FAT32_fsck`) — **UA yes**
- `CATALOG-BURN-DOWN-OWED` (≈30 cards; HS integrity per HS card; targeted red Lexar, PNY, MAX Endurance) — **UA yes**
- The `--stack-report` sweep at the sealed build — **UA yes**

Holdoff group (not this release): 13 punch entries (`TESTS-*` 4, `DISABLED-*` 9) carry every forged-fault item the sweep found.
Record-only changes by the close-out audit (no work owed): `ROSTER-AUDITS-BETWEEN-SUITES` (DONE) cites the closing
audit's own log, `SD_FAT32_audit_261130-223248.log:107`; the clean-shutdown entry (DONE) is retitled "implemented
(`8754ae17`)" with HEAD cites; eleven status lines lost their extra `when:`/`cause:`/`kind:`/`decision:`/`revisit:`
fields to the body's first line.

The close-out audit took back out of holdoff what the in-spec rule allows (forced READ failures and `TF_WRITE` are
in-spec): compactFile()'s old-chain free and verify-read limbs, the five releaseUnnamedChain() limbs, and fsck's
`writeFAT()` re-read. Still held: compactFile() `E_VERIFY_FAILED` and fsck's read-back that differs (a dropped write).
