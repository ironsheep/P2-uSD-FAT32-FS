SKILL: sprint-plan

# Suite essentials: retire bands 4 and 5, and split the run into three sets

**Status: READY FOR STEPHEN, 2026-12-11.** Sections 1 to 19 are written. No question is open. The Planning Gate
is met: round 1 of its audit returned GATE NOT MET, its findings were resolved, and round 2 returned GATE MET
(the record of both is at the end of the gate). Not started: no test, driver, tool or punch-list file is changed
until Stephen starts the sprint.

## What this sprint is for

Stephen, 2026-12-11, the bar: *"I'd like to keep the testing down to the essential: that's required to certify that
structures on the media and transactions against the media are all correct, and that recovery, when the cards need
and request recovery, is done well."* And the purpose: *"The work now is clearing the way by pruning the testing and
fixing anything we know needs to be fixed, so we can do all this next work"*: certify the driver, sweep all 35 cards,
seal the driver, record performance per card.

The study is `DOCs/Analysis/REGRESSION-SUITE-ESSENTIALS-STUDY-2026-12-11.md`. It sorted the 1,671 tests of the 42
suites into five bands and the utility tests. His ruling on it, 2026-12-11: *"Retire bands 4 and 5, keeping the
carve-outs you recommend."*

**The cut line is drawn by a measure** (his word the same day: the line is engineering, and mine to draw). The
measure is the project's seeded-fault manifest, `tools/seed_fault_expected.json`: 429 deliberate wrong edits of the
driver, each naming the tests that must fail against it. **A band 4 or band 5 test is retired only when it is not
the last known catcher of a seeded fault.**

**Done means:** every suite compiles and passes its declared counts; no seeded fault that has a catcher today loses
its last one, and four that have none gain one (section 16); every card's run tests the whole of its last cluster
(section 15); one command runs each of the three sets; sets A and B run on cards 3, 25 and 11 and set C once on
card 3 (section 12), green but for the four tests that sit under an open root cause of the three-cards plan, whose
evidence the same visit gathers (section 19); the apparatus is green at the new framework digest.

**Not in this sprint:**
- **Any driver change.** The hooks only retired tests use stay in the driver until the next driver change that card
  testing motivates (his hold, 12-11). Section 11 lists them for that change.
- **Band 2 cuts or merges** (100 step-failure tests, 213 caller-error refusals). Nothing measures them as redundant,
  and merging them does not shorten a card's run. The same criterion governs any later cut.
- **The catalog visit** (`tools/catalog_pass.sh`), beyond what the retirement forces on it (section 8.4).
- **Tests that are switched off today.** They stay as they are, with the punch entries that track them (section 2).
- **The README test and suite counts.** They move once, at closeout, from a green certification transcript
  (`CLAUDE.md`, *Zero tolerance*).

**Sequence:** feature complete -> style conformance -> compile -> regression -> hardware.

## 1. The per-test list

**The list is `DOCs/Plans/SUITE-ESSENTIALS-RETIREMENT-LIST.tsv`**, one line per test (suite, test number as the
suites number them today, class, band, `final`, `into`, `why`, run set, hooks, title). It is the authority for
sections 2 to 6; the table below is its summary. `final` is one of:

| Word | Meaning | Tests |
|---|---|---|
| KEEP | stays a scored test | 1,452 |
| RETIRE | the test is removed | 120 |
| SETUP | a harness or self check: it becomes an unscored setup step (section 4) | 84 |
| FOLD | its checks stay, as checks of the test named in `into` (section 3) | 15 |

**How the list was drawn** (scripts and inputs in `DOCs/Analysis/study-320-returns/plan-research/`:
`retire_list.py --catchers all`, `seed_exposure.py`, `seed_cover.py`, `titles.tsv`):

1. Bands 1 to 3 and the utility tests are kept whole (1,233 tests).
2. **Band 4, damaged volume (166): keep 67.**
   - The core, 16: each bad FAT link value (0, 1, the bad-cluster mark, past the last cluster) once on a read path
     (`read_write` 29-32) and on the two write paths that follow a chain (`file_write` 69-72, `fatchain` 3-6); a
     cycle on a delete (`fatchain` 7) and in a directory listing (`dirhandle` 33); a bad first cluster
     (`read_write` 21); a refused delete marks the volume for repair (`fatchain` 18).
   - 27 that plant a state the FAT specification allows or names a check for, or that normal use produces. They
     were never damage: a volume not closed cleanly, a wrong or out-of-range FSInfo count, a bad FSInfo signature,
     no backup boot sector (`volume` 8, 9, 13, 14, 24, 25, 29, 30, 40, 64, 68-70); a read-only file, a file above
     the driver's size limit, a chain longer than its size (`file_write` 47, 53, 58); entries after the `$00` end
     mark and orphan long-name entries (`file_ops` 14, 20, 22; `dirhandle` 27); a volume-label entry and an
     over-limit file (`read_write` 19, 26); unsigned positions in the largest file (`seek` 38); the FSInfo hint's
     range check (`fatchain` 21); a card that is not FAT32, then `unmount()` and `stop()` (`mount` 32, 33, 37).
   - 24 that are the last known catcher of a seeded fault: `defrag` 6; `directory` 33, 64; `fatchain` 12;
     `file_ops` 19, 21, 50; `file_write` 55, 68; `mount` 41, 58, 62, 68, 70; `read_write` 4, 5, 22, 24; `seek` 3,
     33; `volume` 10, 20, 23, 39.
3. **Band 4, recovery entered through a forged trigger (31): keep 19.** One per recovery outcome: `recovery` 8-14,
   16, 18, 19; `mount_interaction` 2; `error_injection` 48; `speed` 36. Last known catchers: `error_injection` 44,
   45; `idle_worker` 7; `lifecycle` 31; `multiblock` 28; `mount` 102.
4. **Band 4, write-address floors (18): 3 tests** (`guard_limb` 12, 20, 27); 14 others fold into them and one, 18, into kept test 19 (section 3).
5. **Band 5, forged cog interleavings (34): keep 30.** `session` 4, 7, 8 (the named proof of the `start()` locking
   fix) and 27 last known catchers: `clock_start` 19, 22-25; `cogcwd` 10, 11; `idle_worker` 4; `lifecycle` 11,
   13-16; `session` 1-3, 5, 6, 9-11, 16, 17, 21-23; `timestamp` 11. Retired: `session` 24-26, `clock_start` 21.
6. **Band 5, the hook facility's suite (91): keep 82.** A calibration stays while a kept test elsewhere arms its
   hook. Retired: `test_hooks` 48-50 (the CMD13 capture offset, armed by no kept test). Setup steps: 1, 2, 43, 58,
   59, 91.
7. **Band 5, harness and self checks (95): 79 become setup steps.** Kept as tests, because on reading they judge
   the driver or a shipped utility, or the manifest names them as catchers: `identify` 1-5; `crc_validation` 12,
   15; `register` 28; `multiblock` 30, 31; `guard_limb` 19, 36; `error_injection` 12, 55. Retired: `mount` 93 (an
   instrument for a hook no kept test arms) and `clock_rate` 5 (a hook whose state no program can reach).
8. **Three tests that run only on a card that honours CMD23 are kept:** `multiblock` 24, 34, 35. The study had them
   as running on no catalog card. They are NOT RUN on cards 3 and 25 and they run and pass on card 11
   (`tools/logs/SD_RT_multiblock_tests_261211-135353.log`). 24 is the healthy CMD23 read; 34 and 35 are the only
   known catchers of two seeded faults.

**What the measure shows for this list.** Of the 429 seeded faults: 380 keep every known catcher, 17 keep at least
one, 32 have none today, and none loses its last one. Against the ruling applied without the measure, 71 faults
lost every known catcher.

**Per suite** (numbers are today's test numbers):

| Suite | Tests now | Retire | Become setup steps | Fold | Tests after |
|---|---|---|---|---|---|
| async | 27 | - | 1, 26 | - | 25 |
| clock_rate | 9 | 5 | 1-2 | - | 6 |
| clock_start | 27 | 21 | 2 | - | 25 |
| cogcwd | 16 | - | 1, 15 | - | 14 |
| coherence | 13 | - | 1-2 | - | 11 |
| defrag | 49 | 22-27 | 1-2, 48 | - | 40 |
| directory | 97 | 34, 47, 65-67 | 2-3, 30, 74, 94-96 | - | 85 |
| dirhandle | 47 | 20, 29-32, 38 | 1-2, 45-46 | - | 37 |
| error_handling | 6 | - | 1 | - | 5 |
| error_injection | 57 | 40-42, 47 | 1, 54 | - | 51 |
| fatchain | 29 | 8-11, 13 | 1-2, 28 | - | 21 |
| file_ops | 69 | 12, 48 | 1-2, 68 | - | 64 |
| file_write | 122 | 48-52, 54, 56-57, 59-67, 73-77, 88-89 | 6-7, 82, 112, 114, 118, 121 | - | 91 |
| guard_limb | 41 | - | 1, 25, 32, 38-40 | 13-16, 18, 21-24, 26, 28-31, 33 | 20 |
| hs_integrity | 15 | - | 1, 3, 14 | - | 12 |
| idle_worker | 9 | - | 1 | - | 8 |
| mount | 110 | 34-36, 40, 42-54, 56-57, 59-61, 64, 66-67, 69, 71-74, 77, 93 | 79, 81, 107, 109 | - | 74 |
| mount_interaction | 8 | 7 | - | - | 7 |
| multiblock | 38 | 13, 25, 27, 29, 36 | - | - | 33 |
| multicog | 33 | - | 3, 32 | - | 31 |
| multihandle | 103 | - | 102 | - | 102 |
| read_write | 50 | 23, 25, 28, 33-34, 40 | 2-3, 47, 49 | - | 40 |
| recovery | 21 | - | 1, 20 | - | 19 |
| register | 29 | - | 2 | - | 28 |
| seek | 43 | 4-7, 32, 34-37 | 1-2, 41-42 | - | 30 |
| session | 31 | 24-26 | 30 | - | 27 |
| smoke | 6 | - | 1 | - | 5 |
| speed | 37 | 33-34 | - | - | 35 |
| stress | 7 | - | 1, 6 | - | 5 |
| test_hooks | 92 | 48-50 | 1-2, 43, 58-59, 91 | - | 83 |
| timestamp | 15 | - | 1 | - | 14 |
| volume | 76 | 12, 19, 31, 41, 62 | 5-6, 63, 73-74 | - | 66 |
| write_read_seek | 10 | - | 1 | - | 9 |

Unchanged: crc_validation 39, fifo 18, format 97, fsck 49, fsck_guards 37, fsck_windows 3, identify 15,
lifecycle 35 (revision R5), raw_sector 36. Total after the retirement: 1,452 tests. Sections 15 and 16 then add
five (raw_sector 37, recovery 21, lifecycle 36, error_injection 52), for 1,457. `error_injection` 41 and 42 are on
the list as RETIRE and are held by section 2 until their reds are at cause; the numbers while they stay are given
there.

**These totals count each test once, and smoke by its larger build (revision R6).** The smoke suite has two
builds: with raw sector access it opens 6 tests (5 after the retirement), and the build the regression roster
runs opens 5 (4 after), because its raw read of the file exists only in the first. So a roster run's sum is one
below every total here: 1,670 today, set A 349 where the table says 350. No gate adds these sums; each suite is
judged against its own declaration.

**Verification of the list itself (before any suite is edited).** Normal: every test number 1..N of every suite
appears once in the TSV, and each title in `titles.tsv` equals the suite's `startTest()` argument. Edge: a family
whose tests share one helper with a per-value call list is checked at the call list, so the kept value is the one
the TSV names. Error: a retired test whose helper also serves a kept test keeps the helper.

**Result, 2026-12-11 («#322»): the list holds, after one row was corrected by its generator.**
- *Numbers:* all 42 suites run 1..N once in the list, and N is each suite's `EXPECT_TESTS` (smoke's being its
  larger build's 6, as above).
- *Titles:* all 1,670 titles in `titles.tsv` are the strings their suites open those tests with, in the order the
  suite runs them (35 suites by a script that walks `runSuiteBody()`, the other 7 by reading).
- *Families:* fatchain 3-6 (`linkCases()`, called at `:809`-`:815`) are all kept; read_write 29-32 are kept and 33,
  the end-mark call, is retired (`linkGroup()`, `:1587-1591`); mount 33-77 are tabled call by call. Sixteen more
  helpers open both kept and retired tests.
- *Helpers:* 130 of the 135 retired or folded tests share a helper or a title label with a kept test, so a
  retirement removes the call and keeps the helper unless the return's table shows no kept user. Five share none:
  test_hooks 48-50, volume 12 and 62.
- *The wrong row:* lifecycle 19 was sorted as a harness check by its title and is a test of `start()` (R5).
- *After the correction:* KEEP 1,452, FOLD 15, SETUP 84, RETIRE 120; of the 429 seeded faults 380 keep every known
  catcher, 17 keep some, 32 have none today, and none loses its last.
- *For the retirement tasks:* error_injection 40 ends by calling 41, which ends by calling 42
  (`testStallRead()`, `testReadBurst()`, `testReadTokenBytes()`), so retiring 40 re-points the call. Register 18
  opens under another title on a card that sends a dummy data CRC (`:1008`). Format opens one more clean-up test
  only when its restore format fails (`:3536`). guard_limb 18's checks run after control test 17 on purpose, so
  they fold into 19 (section 3). `measuredStallMs` is set only inside error_injection 40 (`:2217`) and read only
  inside the switched-off block (`:3480`), whose comment at `:3459` then describes a measurement no live test
  makes: «#335» rewrites that comment, and the variable's own at `:471-473`, when 40 goes. The list's own title column is cut at 110 characters, so it
  joins to `titles.tsv` by suite and number.
- *One unevenness is left as the study drew it.* A suite's end-of-run check that the card's free count is what it
  was at the start is a step in seven suites (cogcwd 15, test_hooks 59, file_write 118, seek 41, directory 94,
  dirhandle 45, read_write 47) and a scored test in four (multicog 31, multihandle 100, error_injection 56,
  guard_limb 37). cogcwd 15 and multicog 31 are the same check sorted two ways. A step requires every
  condition its test asserted (section 4) and fails the run as a test does, so nothing goes unchecked either way;
  the totals differ by a few tests. Sorting them one way is a count question for closeout, not a
  coverage one, and is not taken here.
- *Audited* by a fresh reader after the correction: no wrong number in the list or in any task; its three text
  findings (two stale statements here, the fold of guard_limb 18) are fixed. Tasks changed after it: «#336» (18
  into 19), «#325» (the guides state the every-condition rule), «#335» (the `measuredStallMs` comment), and the
  setup-step check of «#329» to «#335» and «#337», which now reads each step for every condition its test
  asserted. A second reader then checked those fixes against the source: READY, and its three text findings
  (the band 4 line in this section, the variable's own comment in «#335», the census in the bullet above) are
  fixed. Both returns and what was done about each finding:
  `DOCs/Analysis/study-320-returns/t322-list-verification/AUDIT-RETURN.md`.
- *The return, its tables and scripts:* `DOCs/Analysis/study-320-returns/t322-list-verification/`.

## 2. Retire the 120 tests

**Why.** Section 1. **Starting point.** Each retired test is a `utils.startTest()` site and its body, often one
call of a helper that takes the planted value (for example `fatchain` `refusalGroup` at
`SD_RT_fatchain_tests.spin2:808-817`, `read_write` `linkCase` at `SD_RT_read_write_tests.spin2:1594`).

**Target.** For each suite in the table: remove the retired tests' call sites; remove a helper, a title string, a
constant, a fixture file name or a planted fixture that no remaining test uses; leave the kept members of a family
calling the same helper. The suite still leaves the volume as it found it.

**Dead code removed in the same pass** (study F25, counted in no total): the multihandle file names deleted and
never created; `file_ops` `nmDir2`; `multicog` `MCOG2`/`MCOG3.TXT`; `dirhandle`'s unreachable branch (`:1744`).

**Switched-off tests are not dead code and are not touched.** Eight open punch entries track tests that are
commented out until the driver can hold its recovery off for a forged fault (`DISABLED-ERRINJ-REFUSAL-WEDGE-LADDER-TRAFFIC`,
`DISABLED-DEFRAG-MF-IO`, `DISABLED-MULTIBLOCK-REJECTION-STOP-CMD13-TESTS`, `DISABLED-TEST-HOOKS-56-FOUR-ARMS`,
`DISABLED-REGISTER-SILENT-CARD`, `DISABLED-RAW-SECTOR-19-AND-28-LIMBS`, `DISABLED-FORMAT-SILENT-CARD`,
`DISABLED-GUARD-LIMB-GUARDS-2-AND-3`; their route is `TESTS-RECOVERY-SHORT-CIRCUIT` and `TESTS-MEDIA-PREPARATION`).
The study's F25 called two of these blocks dead (`SD_RT_error_injection_tests.spin2:2725-3194`,
`SD_RT_defrag_tests.spin2:731`); that was wrong. The manifest's `uncovered` list holds 16 seeded faults whose
catching tests are switched off, so by this plan's own criterion those tests stay. A retired test that sits beside a switched-off block
(`multiblock` 27 and 29, near `:3292-3299`) is removed without the block.

**A red test is not retired while its red is unexplained.** `error_injection` 41 is red on card 11 and 42 on
cards 25 and 11, under the three-cards plan's open root causes RC3 and RC2
(`THREE-CARDS-GREEN-PLAN-2026-12-11.md`, the table of eight reds, rows 3 and 6 to 8), and either may be a driver
defect. **The list still marks both RETIRE:** it is generated by the measure and is not hand-edited, so this
paragraph is the hold, and the numbers that depend on it are: while both stay, `error_injection` declares 54
tests (52 once they go), set B holds 695 (693), and the suites together 1,459 (1,457). The seeded-fault measure guards known
faults; it says nothing about an open one. So these two are the last to go: they stay, with the three-cards
plan's test-side fix and note lines (section 19), through this sprint's visit. Each is retired only once its red
is at cause and the cause is one no card can produce. If the cause is a driver defect a card can reach, the test
moves to KEEP as that defect's catcher and the counts move by one (named unknown 9). `error_injection` 40 and 47
and the retired `multiblock` tests are green on all three cards and go with the rest.

**Integration.** Sections 5 (counts), 6 (manifest) and 7 (apparatus) follow from this section for the same suite
and land in the same change as it.

**Verify.** Normal: the suite compiles in every build arm it has (`tools/compile_one.sh` per changed file;
`tools/check_compiles.sh` names the variant arms of mount, crc_validation and multihandle). Edge: a suite whose
card-dependent list named a retired test (section 5). Error: a kept test that relied on state a retired test left
(a file, a planted cell, an armed hook) is found by reading each retired test's last lines and the next kept test's
first lines; the `guard_limb` "armed by" chains are the known case and are section 3.

## 3. Fold the write-floor tests (guard_limb)

**Why.** Three armed conditions print as eighteen tests (`guard_limb` 12-18, 20-26, 27-33); the floors guard
against a write below the volume and are their only tests.

**Target.** Three tests, 12, 20 and 27. The checks of 13-16 become checks of 12; 21-24 and 26 of 20; 28-31
and 33 of 27. No assertion is dropped. `guard_limb` 19 and 36 stay tests (the manifest names them). **18's two
checks go to test 19, not to 12** (found by «#322»; the list's `into` still reads 12, since the list is generated):
they are read on purpose after control test 17 has run (`SD_RT_guard_limb_tests.spin2:722-729`: the control's
create writes the FAT sector that holds the lost cluster's cell, so a driver that kept a half-zeroed cache would
show there), test 12's results are closed by then, and a check is counted in the test open when it is evaluated.
Test 19 is the kept test the same helper opens next. The count of 20 does not move.

**Integration.** The manifest names `guard_limb` 16's title twice: those entries are re-pointed to test 12's title
(section 6).

**Verify.** Normal: the three tests' check counts equal the sum of the checks they absorbed. Edge: the aftermath
checks (18, 26, 33) run after the hook is disarmed and stay in that order. Error: with the floor removed from a
scratch copy of the driver, the folded tests still fail. The manifest holds no write-floor mutation today
(revision R1), so this section adds two, because the tests sit behind two floors and a mutation is one edit: the
sector-store floor removed (`must_fail` names folded test 12) and the handle-write floor removed (`must_fail`
names folded tests 20 and 27), run with the visit's seeded runs.

## 4. Harness and self checks become unscored setup steps (84 tests)

**Why.** A total should count tests of the driver. These check our own apparatus: the worker landed on its mapped
cog, the raw oracle's self-check, a clean-up read-back.

**Starting point.** `utils.requireSetup(condition, pLabel)` scores nothing when the condition holds and opens one
named failing test when it does not (`isp_rt_utilities.spin2:2087-2102`), so a failure cannot vanish. Precedents:
the cog-map check in `SD_RT_fsck_tests.spin2:757`, and the clean-up at
`SD_RT_mount_interaction_tests.spin2:1062-1075`.

**Target.**
- **Cog-map test** (25 tests): `ifnot utils.requireSetup(sd.start(...) == utils.workerCog(), @"SETUP: driver worker
  runs on its mapped cog")`, as fsck has it.
- **`selfCheck()` oracle test** (11): `requireSetup(map.selfCheck(@work) == 0, ...)`.
- **Clean-up tests** (38 by title) and the remaining ten (preconditions, instrument self-tests, and four
  clean-ups not titled so: error_injection 54, test_hooks 91, defrag 48, cogcwd 15): the same form, the label
  beginning `CLEANUP:` or `SETUP:`. A clean-up never returns early: its value is not used to skip anything.
- **Every condition is kept.** A test that made several checks becomes a step that requires each of them (one
  `requireSetup()` per condition, or their conjunction under one label), so a step fails a run on exactly what
  its test failed on. Several clean-ups assert driver results as they go (cogcwd 15: `unmount()` SUCCESS and the
  free-sector balance; the suite-end steps that compare FSInfo's free count with the start): those stay asserted.
- **The template** in `src/regression-tests/README.md:714-717` shows the `requireSetup` form of the cog-map check,
  and its text says a suite's count holds tests of the driver. The scored closing `unmount()`/`stop()` test is
  unchanged (`CLAUDE.md`, *Writing Tests*).

**Guides.** `**/*.spin2` conformance row (gate: `STYLE_GATE_COMMAND`); `DOCs/procedures/REGRESSION-TEST-STYLE-GUIDE.md`.

**Verify.** Normal: on a healthy run the step prints and scores nothing and the declared count is met. Edge: a
suite whose first test was the cog-map test still calls `declareCardProbe()` before its second test opens
(`check_declared_counts.py`, rule `probe`). Error: forcing each kind of step false opens exactly one failing test
with the step's label, and the suite's totals line fails. The apparatus already proves this on hardware
(revision R2): `src/regression-tests/apparatus/RT_apparatus_require_setup.spin2` with its two `.expect` files
(as built: one named failing test, the guarded test skipped, totals `Fail: 1`, exit 5; with `-D CONTROL`: all
pass), last run 2026-12-11. Every kind of step goes through that one call, so the pair is the proof and no new
arm is added; each converted step is read at its task for the call and its label.

## 5. Declarations and counts, per edited suite

**Starting point.** Each suite declares `EXPECT_TESTS`, `EXPECT_FIXED_CHECKS`, and in many `EXPECT_ASSERTS` and
`EXPECT_BARE`, as literals per build arm (`SD_RT_mount_tests.spin2:584-591`); a `cardDependentTests` list of test
numbers; `declareListedChecks(N, ...)` by test number; and a header comment holding the arithmetic.
`tools/check_declared_counts.py` recounts them from the source in every arm; `tools/check_suite_declarations.sh`
checks the list numbers. Both are in `BUILD_COMMAND`.

**Target.** For each of the 33 suites the list edits (the other nine are edited by sections 9, 10, 15 and 16, so
all 42 change in this sprint): the new literals in every arm; every later test number on the
card-dependent list and in each `declareListedChecks()` moved down; the header arithmetic and every comment that
names a test by number rewritten (register 66, multiblock 42, hs_integrity 41, raw_sector 33 and crc_validation 30
such comments, by the survey's count; register, raw_sector and crc_validation change by at most one test).
Sections 15 and 16 add to the same declarations: raw_sector one test, recovery two, lifecycle one and
error_injection one. A test added at the end of its group renumbers only what follows it.

**The recount tool does not read every suite.** `check_declared_counts.py` reports 23 suites OK and 19 UNPARSED
today (the baseline run of 2026-12-11; open entry `DECLARED-COUNTS-TOOL-LEAVES-18-SUITES-UNPARSED`), and 15 of the
19 are suites the list edits (directory, dirhandle, error_injection, fatchain, file_write, hs_integrity,
mount, mount_interaction, multihandle, read_write, register, seek, speed, test_hooks and volume); two more,
raw_sector and lifecycle, gain a test from sections 15 and 16. The other two are crc_validation and format, whose
counts do not move.
For those, the desk recount is by hand against the header arithmetic, and the proof of the declaration is the
framework's own `EXPECT MET` line in the section 12 run (`isp_rt_utilities.spin2:826`), which the runner's
verdict reads and refuses a run without (`tools/lib_verdict.sh:311-312`, `:524-526`).

**Verify.** Normal: `check_declared_counts.py` and `check_suite_declarations.sh` pass for the suite, or for an
UNPARSED suite its section 12 run prints `EXPECT MET`. Edge: the
arms (`SD_TEST_HS_ALWAYS`, `RT_USER_BUILD`, `RT_MAX_OPEN_FILES_1`/`_8`, async's and clock_rate's second arm) each
carry their own literals. Error: a comment that still names an old number is found by
`grep -n -E "[Tt]ests? #?[0-9]+|#[0-9]+\)" <suite>` read against the new numbering.

## 6. The seeded-fault manifest

**Starting point.** `tools/seed_fault.py --check` requires every title under a mutation's `suites` to be a live
`startTest()` argument (`seed_fault.py:284-297`); it runs inside `tools/check_self_tests.sh:63`, so inside
`BUILD_COMMAND`. 33 title entries in 18 mutations name a retired test (30 under `must_fail`, 3 under
`also_expected`); 2 name the folded `guard_limb` 16. The count and the list of them are printed by
`python3 -I DOCs/Analysis/study-320-returns/plan-research/manifest_titles.py <the list> <titles.tsv> <the manifest>`.

**Target.** Remove each retired title from its mutation; re-point the two folded entries; every mutation that has a
`must_fail` today still has one. No mutation moves to the `uncovered` list, and that list is not edited. None of
the 33 names `error_injection` 41 or 42, so section 2's hold on those two changes nothing here. Section 16 gives four
mutations a `must_fail`, and one of them a different suite key (`rework-stop-final-unmount-no-gate` moves from
lifecycle to error_injection), which is the suite `tools/seed_campaign.sh` builds for it.

**Verify.** Normal: `python3 -I seed_fault.py --check` reports no MISSING. Edge: re-running `seed_exposure.py` on
the edited manifest and the edited suites' titles shows no mutation whose `suites` are all empty. Error: a title
removed by mistake from a kept test shows as a mutation with fewer catchers than this plan's count for it.

## 7. Apparatus expectations for the mount suite, and the stack-budget calibration

**Starting point.** `src/regression-tests/apparatus/SD_RT_mount_tests.cogmap_neg.expect:12` hard-codes `112 Tests
- Pass: 111, Fail: 1` and its comment says the plain build has 111 tests; the suite declares 110 since `202d3eb0`.
`SD_RT_mount_tests.stack_neg.expect` hard-codes `110 Tests - Pass: 108, Fail: 2` and "after test 108". Crossing
198's apparatus run was red on these two arms for that reason. `tools/check_stack_budget.py:80-85` holds the
measured stack depth of the mount and format suites' `runsuitebody` (134 and 114) and reports a root that computes
below it.

**The cause is taken with the numbers.** This is the third time a change to the mount suite's count has turned
these two arms red (crossings 178 and 198, and it would be this sprint). The open entry
`APPARATUS-NEGATIVE-ARMS-RESTATE-THE-SUITE-COUNT` names the cause, that the arms restate a count the suite's
declaration owns, and its cure: a `totals=declared+N` form beside the `totals=declared` the control arm already
uses (`tools/lib_verdict.sh:1905-1906`; `apparatus/SD_RT_mount_tests.control.expect:13`), with the failed and
scored-nothing test numbers stated relative to the declared count, its case in the verdict self-test, and the two
arms moved onto it. It is taken under *"Test things, we just grab and fix"* (2026-12-11); as a tool change it gets
its own audit pair.

**Target.** Both `.expect` files state their totals, failed test and scored-nothing test relative to the declared
count, and their comments describe the 74-test mount suite. `stack_neg`'s offsets are recomputed when the suite
is cut, because one test after its probe becomes an unscored step (revision R4). Neither negative arm prints a
declaration (`SD_RT_mount_tests.spin2:687-693`), so for them the form reads the declared count from the suite
source the expectation names, not from the run's log as the control arm's does (`tools/lib_verdict.sh:1858-1874`).
If the static depth of the mount suite's root falls below 134, the measured figure is re-taken on the bench with
`--stack-report` in the sprint's visit; the constant is changed only to a measured value.

**Verify.** Normal: `tools/run_apparatus.sh` green at the new framework digest (hardware); at the desk,
`tools/check_runner_verdicts.sh` passes with a fixture for the relative form. Edge: both arms assume a
card that leaves no mount test NOT RUN; a relative expectation whose arithmetic goes below 1 is refused as
malformed. Error: stop and confirm the measurement if `check_stack_budget` reports
BELOW THE MEASURED DEPTH: first confirm which tests held the deepest path, by its own report.

## 8. Three run sets

**Why.** A full run is 3,854 s of suite time on card 3. The 35-card sweep needs only what depends on the card.

**The sets** (suite time measured on card 3, 2026-12-11, before the retirement):

| Set | When | Suites | Tests after | Seconds |
|---|---|---|---|---|
| A | every card | smoke, identify, register, raw_sector, multiblock, crc_validation, speed, hs_integrity, mount, read_write, recovery, coherence | 350 | 321 |
| B | the nominated cards (3, 25 and 11 today) | file_write, file_ops, write_read_seek, seek, directory, dirhandle, fatchain, volume, defrag, multihandle, multicog, async, stress, timestamp, cogcwd, error_injection, mount_interaction | 693 | 2,042 |
| C | once per release, one card | session, lifecycle, idle_worker, clock_start, clock_rate, error_handling, guard_limb, test_hooks, format, fsck, fsck_guards, fsck_windows, fifo | 414 | 1,556 |

The counts include the five tests sections 15 and 16 add (three in set A, one in set B, one in set C), count smoke
by its larger build (a roster run of set A sums to 349; section 1, revision R6), and assume
`error_injection` 41 and 42 retired (section 2 holds them until their reds are at cause; until then set B is 695).

**The times.** The run of 2026-12-11 (`tools/logs/sweep_261211-122337.txt`) took 3,854 s of suite time, and in it
file_write ended at its setup after 7 s (the three-cards plan's red 2), so that run's set B is 1,977 s. The 2,042 s
above puts file_write's last complete run in its place (72 s; `tools/logs/SD_RT_file_write_tests_261207-123350.log`,
122 of 122). The three figures therefore sum to 3,919 s, 65 s more than the run.

### 8.1 The runner

**Starting point.** `tools/run_regression.sh` holds one hand-kept `SUITES` array (`:1786` on) and a separate
`_suite_layer()` lookup (`:2133-2149`); `--layer` and `--only` filter in array order and refuse each other
(`:2286-2290`); format and the fsck suites join only under `--include-format`.

**Target.** A `--set A|B|C` option: a `_suite_set()` lookup beside `_suite_layer()`, every roster suite in exactly
one set; the filter keeps array order; `--set` is refused with `--layer` and with `--only`, and composes with
`--from`, `--clock`, `--hs-always`, `--timeout-scale`, `--seal` and `--manifest`. A suite file in no set refuses
the run, as a suite outside the roster does today (`:2090-2122`). No argument still runs the whole roster.
- **`--set C` needs `--include-format` and is refused without it,** with a message that says set C holds the
  format and fsck suites, which erase the card. The explicit opt-in to an erase stays as it is today (`:438`).
- **A seal covers the sets it was made from.** A seal holds the binaries its invocation would download
  (`tools/seal_build.sh:50`), and a run under `--manifest` already refuses a suite the manifest does not hold. So
  the visit's one seal is made from the whole roster with `--include-format`, and each `--set` run is checked
  against it. `tools/test_seal.sh` gains two cases beside its `--only` ones (`:582-588`): a `--set A` run passes
  the check against a whole-roster manifest, and is refused against a manifest made from `--set B`.

### 8.2 The verdict wording

**Starting point.** Any selection prints "a subset, not a certification" (`run_regression.sh:2377`) and
`Result: SELECTED n OF m SUITES PASSED (...; NOT a full sweep)` (`lib_verdict.sh:2091-2093`).

**Target.** A `--set` run that ran every suite of its set prints `Result: SET <x>: ALL n SUITES PASSED`; with
`--from` it stays a subset. `tools/check_runner_verdicts.sh` gains fixtures for a complete set and a resumed set.
Under a build arm (`--clock` off 320, `--hs-always`, `--user-build`, `--max-open-files`, `--debug-channels`) a set
run also stays a subset, as a whole-roster arm run already does (`run_regression.sh`, the `build arm:` selection
note): the `SET <x>: ALL` line means every suite of the set under no build arm (decided at «#324»'s design
review, 2026-12-11; a clarification, no deliverable moves). The options that change a build without being an arm
(`--external`, `--stack-report`, `--mem-watch`, `--timeout-scale`) leave a set run complete, as they leave a
whole-roster run's `ALL` line: the two lines keep one rule.

### 8.3 The sheet judge

**Starting point.** `tools/check_suite_audits.sh` judges a sheet line that runs `run_regression.sh` without
`--only` as the whole roster (survey: `:1154-1158`, `:1223-1227`; it does not read `--layer`).

**Target.** It reads `--set` and judges the line against that set's suites.

### 8.4 Set A and the catalog pass

**Starting point** (research: `DOCs/Analysis/study-320-returns/plan-research/S4-catalog-pass-fixtures-slow-tests.md`).
The catalog visit is its own instrument: it reads the card's registers, formats, runs the benchmark at both speeds,
the census and the high-speed load arm, and between them eight suites it names itself (`tools/catalog_pass.sh:461`:
crc_validation, register, multiblock, raw_sector, mount, lifecycle, speed, error_injection). It builds 15 binaries
(`:454`), checks them against a 13-row md5 table (`tools/catalog_md5_expected.md`), reads the eight suites'
timeouts out of the roster by name (`:609-611`, `:920-925`), and pins `run_regression.sh` among its judging files
(`:651-653`). `tools/test_catalog_pass.sh` pins the counts 14, 15 and 13 (`:487`, `:2221-2224`).

Measured on card 3: six of set A's twelve suites already run inside a visit (228 s of set A's 321 s); the six a
visit does not run are smoke, identify, hs_integrity, read_write, recovery and coherence (93 s); a visit runs two
suites set A does not, lifecycle (10 s) and error_injection (271 s).

**Target for this sprint: the visit is changed only where the retirement forces it.**
- The eight suites it names all stay in the roster with their quoted timeout entries, so `roster_timeout` still
  finds each.
- All eight change content (sections 2, 4, 15 and 16 between them), so their rows of the md5
  table are regenerated with `catalog_pass.sh --write-md5-table` once the suites are final, and a seal made before
  this sprint no longer matches.
- `test_catalog_pass.sh` passes unchanged (it is in `BUILD_COMMAND` through `check_self_tests.sh`).

**Not decided here, and recorded for the sweep's own plan.** How the 35-card sweep puts a catalog visit and set A
together is that plan's first design question, because three dated rulings bear on it: the charter's step 6 (each
seating runs the visit's suites, lifecycle and error_injection among them, revised 2026-11-21); 2026-12-04 (*"every
card a 3–4 minute pass; unprobed cards add the canary suites and error injection; two cards the full regression"*,
`DOCs/Plans/archive/RELEASE-STATUS-20261206.md:84-85`); and 2026-12-11 (set A on every card). The facts it starts
from are the three measurements above and the nine places the visit hard-codes its suite list (the research file,
*Coupling points*). Running both as they stand repeats 228 s a card.

**Mount is 179 s of set A's 321 s,** and about 120 s of that is six raw counts of the whole FAT (before and inside
test 78, in test 80's session, and in the restores after tests 80 and 108: `SD_RT_mount_tests.spin2:3737`, `:3759`,
`:1893`, `:2053`, `:1628`). Each count is what makes a restore record right for the volume a cut-short run would
leave (`:1603-1616`, `:2027-2040`). They are not reduced here: doing so is a redesign of that suite's restore, and
the visit of section 12 measures set A on three cards first. The open punch entry `ROSTER-INCIDENTAL-SCANS` owns
the question; this research answers its "unclear, to be traced" item for mount.

### 8.5 Order and self-sufficiency inside a set

**Starting point.** No set A suite reads a file or a sector another suite left: each creates what it reads and
removes it (the research file, section 2; `SD_RT_read_write_tests.spin2:16-25` for the suite the roster comment
names). Each needs a FAT32 volume that mounts, and several need free clusters for their scratch region. The roster
comment at `run_regression.sh:1879-1880` ("the file-read silo, whose reads are judged against data the write calls
put on the card") describes a dependency that no longer exists.

**Target.** Each set runs in roster order. The comment is rewritten to say the order is by layer and that no suite
needs another's leavings. `test_hooks` is in set C: a per-card run arms hooks whose calibration ran once for the
release, as a catalog visit already does for the mount suite. Set B's suites were searched, not read whole, for a
cross-suite dependency and none was found; a set B run on a freshly formatted card is its proof (section 12).

**Verify (8.1-8.3).** Normal: `--set A --compile-only`, `--set B --compile-only` and `--set C --include-format
--compile-only` compile 12, 17 and 13 suites (the refusal of a flagless `--set C` holds under `--compile-only`
too, so the set is never listed short), and the three lists together are the 42. Edge: `--set B --from seek` resumes inside
the set; `--set C --include-format --compile-only` lists format and the three fsck suites. Error: `--set A --layer
L0`, `--set A --only mount`, `--set D` and `--set C` without `--include-format` are each refused with a message
naming the rule; a suite added to the roster and to no set
refuses every run.

## 9. A test that cannot run on a card says so

**Why.** Study F17, F19, F31, F32: tests that print nothing on some cards while the declared count stays, so a
catalog sweep reds for a reason that is the test's.

**Target.** Each becomes NOT RUN with its reason and goes on the suite's card-dependent list: `speed` 6, 11, 18
(`SD_RT_speed_tests.spin2:625, :790, :847`); `multihandle` 96-99 (`:3223`), 69-71's third case (`:2654`) and 74,
the remount read behind the same premise (revision R8);
`write_read_seek` 2-7 (`:434`), while 9 is not listed and runs on every volume (R8); `directory` 31, 68-69, 72-73
(74 is their clean-up and becomes a setup step, section 4; it is not listed meanwhile); `seek`
38-39; `speed` 13 in a build with the fault hooks, listed for its check range (R8); `volume` 59 is not listed:
where the growth before it did not land it scores its eight checks failed (R8); `stress` 3-6 after a writer failure stay failures, as a setup failure should; `fsck`, `fsck_guards` and
`fsck_windows` on a card under their size (their card-dependent lists are empty today:
`SD_RT_fsck_tests.spin2:618-620`, `SD_RT_fsck_guards_tests.spin2:381`, `SD_RT_fsck_windows_tests.spin2:238`; the
size each needs is in its header, `SD_RT_fsck_tests.spin2:21`). The 29 tests whose expectation is the per-card table are listed in the
suite README as needing a card-table row; their expectations are not changed here. A NOT RUN is given only for a
premise the run measured and the card, volume or build lacks; an operation that fails stays a failure (R8).

**Verify.** Normal: on card 3 the counts are unchanged. Edge: on a 2 GB card (holder #24) each gated test whose
premise the card lacks prints
NOT RUN with its reason and the suite's EXPECT is met (R8: `multihandle` 96-99 are expected, for the 2 GB
chain's room); the visit runs set A there and, by name, each set B suite
that holds a size-gated test (revision R3). The fsck suites' size gates are read at the desk only: those suites
erase the card, they run once a release on a nominated card, and no sweep card meets them. Error: a NOT RUN for a test not on the list fails the suite,
as the framework already enforces.

## 10. Test-file defects found by the study

`SD_RT_format_tests.spin2:101`: `DEBUG_COGS` is inside a comment. `SD_RT_clock_rate_tests.spin2:320`: the header
says 67 checks, the sum is 68 (rewritten anyway by section 5). `SD_RT_multicog_tests.spin2:627-628`: the comment
contradicts the driver's doc at `micro_sd_fat32_fs.spin2:2746`. Titles that say more than the body checks (each is
found by its title, since numbers move): `volume` 71 ("A session in which readSectorsRaw() and writeSectorsRaw()
were given a negative count…"; its body is near `:3745-3751`), `format` 80, `file_ops` 26 ("deleteFile() on empty
file succeeds"), `fsck` 7 and 13, `fifo` 18, `fsck_guards` 21 and 27, `identify`
1 (`:319`), `session` 22 (`:1500`: the title says "refused at once", the first check expects SUCCESS; the body is
read and the title made to say what it checks). `SD_RT_hs_integrity_tests.spin2:1127`: `attemptHighSpeed()`'s
return is checked. The format suite's header says six formats; it makes seven and aborts three.

**Verify.** Normal: each changed title still matches its manifest entry, or the entry moves with it (section 6).
Error: `DEBUG_COGS` uncommented changes which cogs print; the format suite's log is compared before and after.

## 11. Recorded for the next driver change (not done here)

- **Hooks no kept test arms after this sprint:** `setTestCmd13CaptureOffset`, `setTestInitCmd12Polls`,
  `testFinishOutsideSection`, `testRateFollowOff`, `testStartPauseAfterSessionMs`; with the two no suite arms
  today (`setTestForceR1After`, `setTestForceShortClock`) and the three methods nothing calls
  (`debugGetByteSampleEdge`, `debugGetTxWypinEarly`, `debugLockLogClear`).
- **Shipping-comment defects** (study F27, F29): `diag_last_token`'s reset tier (`:23711-23713`);
  `clearTestErrors()`'s doc; three `@local` blocks with one quote (`:11440`, `:11472`, `:11496`); the SDSC read
  timeout described as the specification's (`:7234`, `:29283`; SD 4.6.2.1 gives the lower of 100 x TAAC and 100 ms).
  The formula is the tolerant direction and stays; the wording is corrected, and `register` 2 and 9 with it.
- **Two reworked behaviours a test cannot reach without a driver change** (section 16): the probe's byte after a
  CMD13 reply (`:14425-14430`; the line-hold hook is spent at the preselect, so nothing can make that byte read
  other than `$FF`), and the proof read's compare (`:22349`; needs a way to change sector 0 behind the driver that
  is not a 128-sector erase).
- These are entered on `RELEASE-STATUS.md`'s *Fix queue* as held driver items when this plan is accepted.

## 12. The bench visit that closes the sprint

One visit, composed with «#319» (three cards green). Each run names what it closes:

| Run | Card | Closes |
|---|---|---|
| `run_apparatus.sh` | 3 | the framework digest after sections 4 and 7; the two mount arms red since crossing 198 |
| `run_regression.sh --set A` | 3, 25, 11 | sections 2, 5, 8 on three behaviours of card; the per-card time of the sweep; on card 11, the CMD23 tests of `multiblock`; the last-cluster test on three cluster sizes (section 15); the proof-read test, the timed token wait and the moved read-backs (sections 16, 17) |
| `run_regression.sh --set B` | 3, 25, 11 | sections 2, 5 for the file-system suites; the `stop()` test of section 16; on card 3, the file_write setup fix (section 19); on cards 11 and 25, `error_injection` 41 and 42 with their note lines |
| `run_regression.sh --set C --include-format` | 3 | sections 2 to 5 for the card-independent suites, the folded floor tests, and the interleaving catchers; the held-line hand-back test of section 16 |
| the evidence builds of section 19 | 11, 25, 3 | RC1, RC2 and RC3 of the three-cards plan: what the wire shows at each open red |

Card 3's set A and set B runs take `--audit-each` (section 19, RC4).
| `run_regression.sh --set A` | holder #24 (2 GB) | section 9's NOT RUN declarations on a small card; the last-cluster test on an SDSC card's cluster size |
| `run_regression.sh --only <the set B suites that hold a size-gated test>` | holder #24 (2 GB) | section 9's NOT RUN declarations in set B (revision R3); the suite names are read from the list at the task |
| the apparatus run, whose `RT_apparatus_require_setup` pair is section 4's failing side | 3 | section 4's error case (revision R2), with the two mount arms of section 7 |
| the seeded runs: the two write-floor faults, the last-cluster test's forced failure, coherence's planted neighbour damage | 3 | sections 3, 15 and 17's error and edge cases (revisions R1, R2), with section 16's seeded faults: `tools/seed_campaign.sh --only <names>` from binaries its `--prebuild` seals |

Before the sheet is sent, `tools/check_suite_audits.sh --sheet` passes it (section 8.3 is what lets it judge a
`--set` line). The ledger does not reopen a suite on a later edit (`check_suite_audits.sh:164`), so each task's
edit is read by its own audit pair before this visit, by the rule of 2026-11-20 that no test runs on the bench
before it is certified.

A red ends its own suite, not the visit. This visit is the three-cards plan's visit 1 (discovery) run on the
reduced suites; its visit 2 (certification, after the driver fixes Stephen picks from the evidence) stays that
plan's. Its exit reads "all 42 suites green on each of cards 3, 25 and 11" (`:40`). In sets, all 42 suites are
sets A, B and C together, and the sets as put to Stephen run C once, on one card (gate aspect 2). So that exit is
restated as sets A and B green on each card and set C green once, and the restatement is flagged for him at this
plan's hand-back, because the three-cards plan was written at his word.

## 13. Punch entries the retirement touches

The whole open list was crossed with the per-test list by a command:
`python3 -I DOCs/Analysis/study-320-returns/plan-research/punch_cross.py DOCs/Plans/PUNCH-LIST.md <the list>`. It
counts 163 open entries (154 under a second-level heading and 9 sub-entries with a status line of their own, which
is why `grep -c "STATUS: OPEN"` gives 164 with the template line), and prints each that names a numbered test of
an edited suite: 22 do. The first cross (`S5-punch-cross.md`) worked from 154 and did not keep its list; it is
superseded by the command. The table below is the author's reading, not the command's 22 one for one: it names
every entry whose numbered test is retired, folded or made a setup step; it adds entries the command cannot see
because they name a test by title or a switched-off block by line (`MULTIBLOCK-RECORDER-BUILD-EXCEEDS-HUB`,
`LEXAR-ERRINJ-FSINFO-STALE`, the `DISABLED-…` entries); and it leaves the nine whose named tests are all kept
and only renumber to the blast radius's line on test numbers.
The retirement itself closes none (sections 7 and 14 to 18 take entries of their own). Each of these is edited in
the same change as the suite it names, and an entry's status moves only with the record its own closing line asks
for.

| Entry | What the retirement does to it | The edit |
|---|---|---|
| `STALL-EXPIRY-DESELECT-MID-BLOCK` (closes by measurement) | its test, `error_injection` 41 ("a streamer stall is bounded…"), stays until its red is at cause (section 2); 40 and 47 are retired; test_hooks' stall control stays | the entry says so, and what its measurement rests on once 41 goes |
| `APPARATUS-NEGATIVE-ARMS-RESTATE-THE-SUITE-COUNT` | its cause is taken (section 7) | closed by section 7's record when the apparatus run is green |
| the "four suites stall on a 4 KB-cluster volume" entry (`:5867`), `CARD-ATTRITION`, sub-entry (x) (`:6806`) | their test numbers are from older suites (`read_write` 34, `seek` 4 and 5 by today's numbering are retired tests the entries do not mean) | each number is marked as of its date; none is re-pointed |
| `COVERAGE-GAPS-HELD-WITHOUT-A-ROUTE` | `session` 26, added 2026-12-01 to fill one of its gaps, is retired as a forged interleaving that is no seeded fault's last catcher | the gap is listed again as held, with this plan's criterion as the reason |
| `MULTIBLOCK-RECORDER-BUILD-EXCEEDS-HUB` | it asks for a wire view of `multiblock` 23, 24 and 29; 29 is retired, 23 and 24 are kept | the entry names the two that remain |
| `C174-CARD-DEPENDENT-TESTS-NOT-RUN` | `multiblock` 25 is retired; 16 becomes 15; the test_hooks number moves | re-pointed by title |
| `REWORK-FIRST-READS-C194-REDS` (user-affecting) | its test numbers are from before `202d3eb0` (it names `multiblock` #42 of a 38-test suite); `error_injection` 41 and 42 stay until their reds are at cause (section 2); it closes on runs of cards 11 and 25 that now are sets A and B | re-pointed by title; its closing runs restated as section 12's |
| `REWORK-BEHAVIOURS-WITH-NO-CATCHING-TEST` | items 8 to 11 name checks in `error_injection` 42 that left with their hook at `202d3eb0` (the manifest marks their faults as expected survivors); 42 itself stays until its red is at cause (section 2) | the entry records both; items 1 to 7 are section 16 |
| `MULTIBLOCK-22-RED-LEXAR-READS-FAIL`, `PNY-16GB-ALIAS-SWEEP-AND-BUSY-FOREVER`, the LBA 0 entry's guard_limb proofs, `LEXAR-ERRINJ-FSINFO-STALE`, `BOARD-ONE-ERA-SYMPTOMS-NEVER-CAUSED` | test numbers move or are already stale | re-pointed by title where the test is kept; a number that names no test today is marked so |
| the eight `DISABLED-…` entries, `TESTS-RECOVERY-SHORT-CIRCUIT`, `TESTS-MEDIA-PREPARATION` | nothing: their blocks are not touched (section 2) | their cited line numbers are refreshed |

**Adjacent, not taken:** the sort of every open test-side entry is section 14.

**Verify.** Normal: every `verify-by` or proof line in an open entry that names a test of an edited suite names a
title that exists, checked by `grep` of each title against the suite. Error: an entry whose number was stale before
this sprint is not silently given a new number; it is marked and left for its owner run.

## 14. The open test-side punch entries, sorted

**Why.** Stephen, 2026-12-11, when the 38 fix-type entries were put to him as take all or none: *"Are any of them
more important than the others? Is there a subset we should pick? Are any of them making our testing stronger? I
don't see any criteria with which I can make this decision other than all go or all not go."*

**The criterion:** does fixing the entry change what a green means, or protect a card, on the suites the 35-card
sweep runs? All 47 open test-side entries were read against it (38 close by a fix, 9 by a measurement or have no
stated close). Research: `DOCs/Analysis/study-320-returns/plan-research/` S6, S7, S8.

| Taken | Section |
|---|---|
| `LAST-CLUSTER-SWEEP-NOT-TESTED` | 15 |
| `REWORK-BEHAVIOURS-WITH-NO-CATCHING-TEST` | 16 |
| `ORACLE-RAW-READ-RETAGS-DRIVER-BUFFER` (its test-side half) | 17 |
| `CRCV-TOTALS-LINE-COUNTS-5-FAILS-AGAINST-3-FAILED-TESTS`, `CRCV-37-PASSES-ON-A-CARD-THAT-DOES-NOT-INITIALISE` | 18 |
| `IN-SUITE-WRITE-GATE-NOT-BUILT` | 18 |

| Left | Entries | Reason |
|---|---|---|
| The card check comes after the mount | `SUITES-MOUNT-BEFORE-CARD-GATE` | Read for this plan: 26 suites mount first. A session that mounts and only reads writes nothing unless a volume read fails or the mount finds damage (`micro_sd_fat32_fs.spin2:20064-20067`), and on the sweep's path `run_regression.sh` refuses the card before any suite runs (`:2972-2973`, exit 20). The entry protects a card only when a suite is run alone through `run_test.sh`; the smoke suite's default build says so itself (`SD_RT_smoke_tests.spin2:367`). It stays with its owner task. |
| Instruments and diagnostics | the recorder, probe, capture, bus-monitor, TX-sweep, tail-probe and test-card entries (13) | they are not the suites that certify the driver |
| Forged-fault machinery | the eight `DISABLED-…` suite entries, `TESTS-RECOVERY-SHORT-CIRCUIT`, `TESTS-MEDIA-PREPARATION`, `TESTS-FAULT-ISOLATION-AND-HOOK-FIDELITY`, `STALL-EXPIRY-DESELECT-MID-BLOCK` | outside the bar; each waits on a driver facility |
| "Full" by a lowered limit | `TESTS-REAL-FULL-VOLUME-PREPARATION` | it would strengthen 21 tests of a real condition; Stephen, 2026-11-28: *"keep"* for the release, the fix after it |
| For the sweep's plan | `HS-INTEGRITY-RUNS-ONLY-ON-TABLE-CARDS` (set A's high-speed tests are NOT RUN on a card the table does not hold), `IDENTIFY-PROGRAM-HAS-NO-REGRESSION-TEST`, `ROSTER-INCIDENTAL-SCANS` | each needs the sweep's own data or design (section 8.4) |
| Bench or freeze | `C174-CARD-DEPENDENT-TESTS-NOT-RUN`, `CERTIFICATION-NEEDS-THE-SHIPPED-BUILD-ON-EVERY-SUITE-AND-A-CMD23-CARD`, `FSCK-SUITE-HUB-AND-STACK-HEADROOM-UNMEASURED`, `SWEEP-PREFLIGHT-69-MINUTES`, `STACK-BUDGET-CANNOT-SIZE-PARKOCCUPIER` | a bench run closes each; the last matters at the freeze's stack measurement |
| Small or mixed | `WATCH-AND-OTHER-COMPILER-ARMS-NEED-THE-STACK-CHECK`, `RUNNER-SWEEP-EXITS-HAVE-NO-STUB-TEST`, `TOKEN-HOOKS-NOT-QUIETED-FOR-THE-FAT1-READ` (driver), `TEST-FRAMEWORK-AND-SUITE-RESIDUES`, `COVERAGE-GAPS-HELD-WITHOUT-A-ROUTE`, `CRCV-WIRE-READINGS-AGE-IS-A-32-BIT-DIFFERENCE` | none changes a green on the sweep's suites; the coverage gaps would mostly add caller-error tests |

## 15. One test of every sector of the volume's last cluster (raw_sector)

**Why.** Stephen, 2026-12-07 (`LAST-CLUSTER-SWEEP-NOT-TESTED`): *"a lightweight test that says every sector within
the last cluster is writable and readable, so we know we don't have an issue with the controllers … I'm wondering
if all of our cards pass that test."* The suite is in set A, so every card answers it.

**Starting point.** `SD_RT_raw_sector_tests.spin2` already writes and puts back the card's first 31 and last 33
sectors (tests 25 to 32; `EDGE_START`, `EDGE_END` at `:522-524`), with each sector read twice before any write, a
`RESTORE-CARD` line and eight `RESTORE lba=` lines a sector printed first, and a `RESTORED lba=` line as each goes
back (`saveEdges()` `:3124`, `printEdgeRecords()` `:3224`, `testEdgeRestore()` `:3840`); the runner replays an owed
record itself. The last cluster is the last whole cluster of the volume. It is the card's last sectors only when
the volume runs to the card's end (as our formatter lays it, `isp_format_utility.spin2:2328`) and the data area is
a whole number of clusters; otherwise up to one cluster's worth of sectors lie after it. Even then the edge group
reaches all of it only where a cluster is 32 sectors or fewer.

**What the edge group can and cannot lend** (read for the audit's finding, 2026-12-11):
- **Cannot:** its slot machinery. `edgeLba()` and `edgeSlot()` (`:3021-3047`) map only the first 31 and last 33
  sectors onto the 64 slots of `edge_saved`, `savedHash` and `edgeWritten`, and `saveEdges()` and
  `testEdgeRestore()` walk those slots. A last-cluster sector outside the spans has no slot.
- **Can:** the helpers that take a sector number and a buffer: `buildRestoreLine(lba, line, pSector)` (`:3940`),
  `printRestoreCard()` (`:3957`), `printRestored(lba)` (`:3969`), `hashBlock(pBuf)` (`:1278`) and
  `readPoisoned(lba, fill)` (`:1251`). The host side takes any sector: `tools/restore_replay.py` decides each lba
  by its last event, and a record set printed again for an lba replaces the one before it (`:25-30`).
- **The geometry is already in the suite's hands.** Its scratch-region setup reads the MBR and the boot sector raw
  and has them checked by `utils.scratchRegionRead()` (`:1310-1323`), which leaves the data area's first sector in
  `utils.scratchDataStart()` (`isp_rt_utilities.spin2:2953`). The suite has no file-map oracle (`OBJ`, `:648-652`)
  and mounts nothing, and neither changes.

**Target.** One test with a one-sector path of its own:
- **Where.** In `testCardEdges()` (`:2867-2899`), after `testEdgeRestore()`, and only when that restore closed
  every record. `testEdgeRestore()` returns nothing today and counts its owed sectors in a local (`nOwed`,
  `:3881-3929`), so it gains a result that says none is owed, and the new test reads it. It shares the group's gate (`:1045-1050`), so a card the group does not write does not run it, and
  a wedged card scores its checks as failed the way the group's parts do (`failWedged()`). No new card dependence.
- **Geometry.** Inside `scratchRegionStart()` (`:1289`), straight after `utils.scratchRegionRead()` accepts the
  boot sector and before the FAT reads that follow reuse its buffer, two values are kept: the volume's sectors per
  cluster and its end (the boot sector's own sector, which the suite already holds as `bootLba`, plus the BPB's
  32-bit sector count; field names and offsets from `DOCs/Specs/MS-FAT32-Spec-fatgen103.pdf` at the task, not
  from recall). The last cluster's first sector is
  `dataStart + ((volumeEnd - dataStart) / sectorsPerCluster - 1) * sectorsPerCluster`, unsigned division, the
  same arithmetic as the oracle's cluster count (`isp_rt_filemap.spin2:833`). The multiblock suite reads its partition
  table the same local way (`SD_RT_multiblock_tests.spin2:2706`). The test checks the cluster lies inside the
  verified card size before it writes.
- **Each sector, in turn:** two poisoned reads that must agree, the first kept in the first block of `edge_saved`
  (free once the group has put its sectors back); its hash taken; its eight `RESTORE` lines printed; a pattern
  that carries the sector's number written from `write_buf`; read back into `read_buf` and compared; the saved
  bytes hashed again and written back; read back and compared; `RESTORED` printed. One sector is owed at most at
  any moment. A sector that is also one of the card's last 33 gets a fresh record here, which the replay tool
  takes as the latest.
- **It writes whether or not the cluster holds data,** because every sector goes back before the next is touched.
- **Counts.** A fixed number of checks whatever the cluster size: the cluster lies inside the card; every sector
  saved by two agreeing reads; every sector read back as written; every sector read back as saved; none owed.
  No new buffer, object or cog.

**Integration.** `EXPECT_TESTS` 36 to 37 (the new test is 33; today's 33 to 36 move up one), the fixed-check sum
and the header arithmetic (`:696-724`); the card-dependent list holds 6 and 29 and neither moves (`:733-734`); the
manifest is not touched. The suite is in set A and is one of the catalog visit's eight, which is where the entry
asks for the test; the visit's raw_sector binary changes (section 8.4). The suite's roster timeout is 120 s
(`run_regression.sh:1788`) against 9 s today on card 3; a 64-sector cluster adds 384 single-block transfers and
about 580 printed lines.

**Guides.** `**/*.spin2` conformance row; `DOCs/procedures/REGRESSION-TEST-STYLE-GUIDE.md`.

**Verify.** Normal: green on cards 3, 25 and 11, the log naming the cluster and its first and last LBA, and a
`RESTORED` line for every sector; the suite compiles with its declared counts met and stays under the debug-data
cap (`tools/check_debug_cap.sh`). Edge: a 64-sector cluster (card 11 or larger) and the 2 GB card's cluster size;
a last cluster that overlaps the card's last 33 sectors (two record sets for one lba in the log, the later one
closed); a last cluster that holds a file's data, read back unchanged by a later mount in the same set. Error: a
run cut after a write leaves one `RESTORE` record the runner replays (shown once at the desk by cutting a saved
log after a write and running `restore_replay.py` on it); a write or read that fails stops the sweep, puts the
one saved sector back and fails the test, with no further write. That last case is a seeded mutation of the suite
(revision R2): one sector's write status forced to a failure, `must_fail` naming this test's title, and the run's
log read for the one `RESTORED` line and no write after it.

## 16. Tests for four rework behaviours no test would miss

**Why.** `REWORK-BEHAVIOURS-WITH-NO-CATCHING-TEST`: seven behaviours of the reworked recovery path whose seeded
faults carry `survivor_check`, so the driver could lose them with every suite green. This is the plan's own
criterion run the other way: a seeded fault with no catcher gets one where the driver need not change.

**Starting point and target, per item** (research S8; the driver is not changed, so only existing hooks are used):

| Item | Seeded fault | Driver | The test | Suite |
|---|---|---|---|---|
| 2. the proof read's own status | `rework-recover-proof-read-not-judged` | `:22344` | sector 0 made to fail its read (`setTestFailSector(0, TF_READ\|TF_STICKY)`, `:9198`) while a recovery runs: the call ends `E_CARD_NEEDS_POWER_CYCLE`, the recovery's step is the proof read and its reason the proof failure | recovery |
| 3. the hand-back refusing a held line | `rework-handback-line-sample-ignored` | `:28322-28326` | the line held past the busy ceiling (`setTestHoldLine()`, `:10168`), then `stop()` before the hold ends: `stop()` returns `E_CARD_NEEDS_POWER_CYCLE` and sends no frame | lifecycle |
| 4. `stop()`'s final unmount taking the entry gate | `rework-stop-final-unmount-no-gate` | `:12033-12035` | a mounted session left needing recovery, the line released, then `stop()`: the gate recovers the card, the unmount runs, `stop()` returns SUCCESS and the volume is found cleanly closed at the next mount | error_injection |
| 6. the read-token wait's 400 ms floor | `rework-read-token-floor-removed` | `:26578-26580`, `:1287` | a read whose token wait is forced to run out (`setTestForceTokenTimeout()`, `:9327`) is timed: it returns `E_TIMEOUT` no sooner than the larger of the card's read timeout and the floor | recovery |

Each new title goes into its fault's `must_fail` in place of `survivor_check`.

**Where each test lives, and why** (the audit's finding on the first draft):
- **Item 4 is not in the lifecycle suite.** That suite never mounts (`SD_RT_lifecycle_tests.spin2` has no
  `sd.mount`), and a raw session has no final unmount to take the gate. `error_injection` has the machinery
  live: its own card gate before any mount (`:738-776`), a mounted session taken to the needs-power-cycle state
  by a held line (`trafficHeldLine()`, `:4397`), and the trusted remount that makes the volume ready again
  (`remountTrusted()`, `:4665`). The new test is that one's sibling: the hold is let run out, and `stop()` is
  called where the sibling calls `unmount()`. The fault's suite key in the manifest moves with it. The
  clean-shutdown evidence is read raw from FAT[1] straight after the `stop()`, before any remount:
  `remountTrusted()` writes the clean bits itself before it mounts (`:4684-4686`) and would erase it.
- **Item 6 is a test of its own in the recovery suite,** not a check added to crc_validation's forced-timeout
  test: that test is red on card 3 under the three-cards plan's RC1, and a new check must not ride on an open
  red. It runs in set A, so every card's own read timeout is held to the floor.
- **Item 3 stays in lifecycle,** a raw session, on the suite's existing held-line hand-back machinery
  (`handBackHeldBelowCeiling`). **The status and the CMD0 reply do not tell the fault from the driver** (round 2
  of the audit): with the sample ignored, the hand-back goes on to end the card (`:28327-28333`), the line is
  still held, the wait runs to its ceiling, and `stop()` returns the same status with no CMD0 sent. What differs
  is what the hand-back did on the way: the refusing driver samples once and waits for nothing, the faulted one
  waits out the ceiling. The test therefore judges the frames the hand-back sent (`getTestFramesSent()`, as the
  suite reads it at `:637-641` and `:699-703`) and the time `stop()` took against the busy ceiling. Its first
  task step shows both drivers' output and fixes which of the two is the check.

**Not written, with the reason recorded on the entry:**
- Item 1, the proof read's compare (`rework-recover-proof-compare-dropped`): the only route that changes sector 0
  without the driver noticing is `debugEraseBlock(0)`, which erases 128 sectors from sector 0. That risk to the
  card is not taken for one check.
- Item 5, the init drain: the code left the driver at `202d3eb0`; nothing remains to test.
- Item 7, the probe's byte after a CMD13 reply (`rework-probe-tail-byte-unchecked`): no existing hook can make
  that one byte read other than `$FF`; it needs a driver change, so it is listed in section 11.
- Items 8 to 11: their checks left with their hook at `202d3eb0` and their faults are expected survivors.

**Integration.** Counts: recovery +2 tests, lifecycle +1, error_injection +1 (section 5 for each); the manifest
(section 6). Items 3, 4 and 6 are verdicts from reading only, so the first task step of each is to show the
driver's answer in that state (item 3: above); for item 4 that `stop()` returns SUCCESS, for item 6 how long the forced read
takes and whether a recovery or retry lengthens it on the seeded fault too.

**Verify.** Normal: each new test passes on today's driver in its set's run of section 12 (recovery and
error_injection on cards 3, 25 and 11; lifecycle on card 3). Error: each fails on a scratch copy of the driver
carrying its seeded fault, built by `tools/seed_fault.py`; a test that passes on its fault is not kept, and its
fault stays an expected survivor. Edge: item 6's bound is the larger of the card's own read timeout and the
floor, so an SDSC card with a long access time does not fail it, and no margin is subtracted from it; items 3
and 4 leave the worker stopped and the lock released and restart it for the tests after them.

## 17. No raw read between an operation and the read that judges it (coherence)

**Why.** `ORACLE-RAW-READ-RETAGS-DRIVER-BUFFER`: a raw single-block read clears and retags the driver's data
buffer (`micro_sd_fat32_fs.spin2:12260-12261`), so a test that judges a driver read made after one cannot see a
stale buffer the call before it left. The oracle's header states the rule (`isp_rt_filemap.spin2:109-113`).

**Starting point.** In `SD_RT_coherence_tests.spin2` no oracle call sits between an operation and its judged read
(research S6, question 2, test by test). Three driver raw reads do: the neighbour read-back of the two-block raw
writes (`:592`, two tests) and the read-back of the restored FAT sector (`:827`), each before the driver read that
judges the test. The manifest already holds the seeded faults that are this rule's proof and names coherence
titles for them (`invalidate-range-keeps-data-tag`, `invalidate-range-keeps-dir-tag`, `write-sector-keeps-caches`).

**Target.** Those three read-backs move after the judged read of their test, so the rule holds for every read and
not only the oracle's. The entry's triage of 2026-12-10 gives two ways to close it: a raw read with a buffer of
its own in the driver, or the suite keeping the rule "with a seeded check that proves it". This is the second;
the driver is not changed.

**Verify.** Normal: the suite's counts and results are unchanged on card 3. Error: the three seeded faults above
still turn their named coherence tests red (scratch copies, `tools/seed_fault.py`). Edge: the neighbour check still
fails when the two-block write damages the other sector: a seeded mutation of the suite that plants the damage,
`must_fail` naming the neighbour test's title (revision R2).

## 18. Three entries closed by a reading and its wording

- **`CRCV-TOTALS-LINE-COUNTS-5-FAILS-AGAINST-3-FAILED-TESTS`: explained** (research S7). The five are three failed
  tests and two broken declarations: a setup failure ended that run early, so it opened 37 tests against 38
  declared and ran 100 checks against 104, and each broken expectation adds one failure by design
  (`isp_rt_utilities.spin2:1329-1333`, `:4768-4776`). **Target:** `src/regression-tests/README.md:384-387` says
  that a failure added at the totals is outside the test count, so Pass plus Fail can exceed it.
- **`CRCV-37-PASSES-ON-A-CARD-THAT-DOES-NOT-INITIALISE`: intended** (research S7). The closing test judges the
  CMD59 setter's contract and the `unmount()` and `stop()` returns; a timeout is an answer that contract allows
  (`SD_RT_crc_validation_tests.spin2:695-702`, `:920`), and the run was red through its tests 34 to 36. **Target:**
  the closing test's header says in one sentence that it proves nothing about whether the card initialises.
- **`IN-SUITE-WRITE-GATE-NOT-BUILT`:** its fix is in and `tools/check_compiles.sh` fails any suite whose default
  image still holds the text. **Target:** the entry records the green check of this sprint's build gate.

Each entry's status moves only with the record its own closing line asks for; none is user-affecting.

**Guides.** The README sentence is user-facing markdown: `central:repo-doc-voicing` (the `CONFORMANCE_GUIDES` row
for hand-written markdown a user reads), as are the README edits of sections 4 and 8.

**Verify.** Normal: `check_doc_claims.sh` and the suite's compile pass after the two wording edits. Edge: the
README's `.release/` twin, if `check_release_readme_pairs.sh` pairs it, carries the same sentence. Error: the
README sentence is checked against a log that shows it (`tools/logs/SD_RT_crc_validation_tests_261204-170424.log:15878-15880`).

## 19. The three-cards reds, in the same visit

**Why.** `DOCs/Plans/THREE-CARDS-GREEN-PLAN-2026-12-11.md` («#319») was written at Stephen's word the same day
(*"What work do we have to do to get these three cards all green? … write this down as what we're currently
doing"*). Its visit 1 and this sprint's visit run the same suites on the same three cards, and both edit
`error_injection`, `multiblock`, `file_write` and the mount apparatus files. Run apart, the same suites would be
edited, audited and benched twice. Its changes are test-side (*"Test things, we just grab and fix"*); the driver
fixes its evidence may call for stay his pick, in that plan.

**Starting point and target, by that plan's table of eight reds:**

| Red | Where | In this sprint |
|---|---|---|
| 1. the two mount apparatus arms | section 7 | fixed there, with the cause |
| 2. file_write's setup on card 3 | `fixturesReady()` (`SD_RT_file_write_tests.spin2:1019-1036`) demands a known FSInfo free count, and FAT32 allows it to be unknown | the setup settles the count first with the calls `error_injection`'s `settledFreeCount()` uses (`:4737-4743`): `freeSpaceExact()`, then `sync()`, then the read. That function settles only after a FAT[1] failure and otherwise treats an unknown count as a setup failure; file_write settles every time, because an unknown count on arrival is legal and is not this suite's subject |
| 3. `error_injection` 41 on card 11 | the armed read's check expects `E_TIMEOUT` only (`:2277`); the driver recovers and its retry succeeds, as designed | the check accepts `E_TIMEOUT`, or SUCCESS with one proven recovery, one retry and the stop-unconfirmed reason; the test stays until RC3 is at cause (section 2) |
| 4, 5. crc_validation 34 and `multiblock` 28 on card 3 (RC1) | both kept tests | evidence only: one note line after `multiblock` 28's write (`:3840`: the stop's R1, whether the stop was unconfirmed, the last recovery), and the recording build crc_validation already has (`-D WIRE_34 -D W34_REFUSED`, `:149`, built by `check_compiles.sh:205`) run on card 3 |
| 6, 7. `error_injection` 42 on cards 25 and 11 (RC2) | the probe loop's bad-recovery count (`:2474-2476`) | note lines naming which probe failed and how, and the init's replies after the first probe |
| 8. card 11's `$08` to our stop (RC3) | the same suite | a recording window around 41's stop and around 42's first expiry probe, built the way crc_validation's is: one build symbol, one window a run, its arms in `check_compiles.sh` |
| RC4 (low): which suite leaves card 3's FSInfo count unknown | the runner's `--audit-each` (`run_regression.sh:23`) | card 3's set A and set B runs take `--audit-each`, which audits the volume after every suite and names the one, at no extra build |

**The same setup in four more suites (revision R7).** directory (`SD_RT_directory_tests.spin2:888`), seek
(`SD_RT_seek_tests.spin2:510`) and read_write (`SD_RT_read_write_tests.spin2:740`) require a known FSInfo count
after `sync()` alone, and test_hooks reads its starting count the same way (`SD_RT_test_hooks_tests.spin2:949-952`)
and later requires a known count in a setup step (`:2317-2318`). The mount treats FSInfo's count as unknown when
it is `$FFFF_FFFF` or above the volume's cluster count, and when FAT[1] says the last session did not end cleanly
or recorded a disk error (`micro_sd_fat32_fs.spin2:15327-15341`); a scan settles each of these. (An FSInfo sector
with a wrong signature also reads as unknown and no scan repairs it, `:15345-15348` and `:4628-4629`; there the
settled setup fails by name, which is right.) seek and read_write plant FAT[1] clean before they mount, so only
FSInfo's own value reaches them; directory and test_hooks mount the volume as found, so FAT[1]'s two bits reach
them too. Each scan reads the whole FAT once, about 10 to 14 s on a 64 GB card
(`tools/run_regression.sh:1899`) and about 27 s on the 8 GB card at 8 sectors per cluster (`:1892-1896`: 164 s
over six scans), and either fits each suite's roster timeout as its comment estimates the suite (read_write about
60 s of 180, seek about 60 s of 240, directory about 120 s and two items of about 5 s of 300, test_hooks 344 s at
worst of 600), so no timeout moves. Each task brings its suite's roster comment to what the setup does: the
sentence "No whole-FAT scan." in read_write's (`:1973`) and seek's (`:1992`) is replaced by one for the scan,
directory's and test_hooks' gain that sentence, and each comment's estimate, and the ratio it states for its
timeout where it states one, are restated with the scan in them. Each gets the settling «#326» gives file_write
(`fixturesReady()`, `SD_RT_file_write_tests.spin2:1020`), in the task that already edits it:
`sd.freeSpaceExact()`, its status read from `sd.ERROR()`, then `sd.sync()`, then the read, with the scan's
SUCCESS joined into the condition, the label naming the scan, and the compared values printed when the step
fails. The method's comment and `@local` lines, and the header's THE CARD paragraph where it states the
requirement (directory `:120`, seek `:94`, read_write `:90`), say what the setup does. Nothing else in a setup
changes: directory still requires FSInfo's count to equal the free cells of FAT1 counted raw. dirhandle,
guard_limb and timestamp already count the FAT first. Verify: `compile_one.sh` on each; the step still fails by
name when the scan fails or the count stays unknown (read in the branch); on hardware, the suites' setups pass on
card 3 in «#346»'s set runs.

**Integration.** The note lines and the window are diagnostics, not scored checks: no declared count moves. The
recording build is its own binary; whether it fits the hub is named unknown 10. The reds' punch entry is
`REWORK-FIRST-READS-C194-REDS` (section 13).

**Guides.** `**/*.spin2` conformance row; `DOCs/procedures/REGRESSION-TEST-STYLE-GUIDE.md`. Each note line is
gated the way the suites' existing notes are, so the debug-data cap holds.

**Verify.** Normal: file_write runs past its setup on card 3 (122 tests before the retirement's count), and
`error_injection` 41 passes on card 11. Edge: the default builds' declared counts and binaries are unchanged by
the recording symbols (`check_compiles.sh`). Error: on a volume whose FSInfo count stays unknown after the
settling, file_write's setup still fails loudly as a setup failure.

**After the visit, at the desk** (the three-cards plan's own step): the captures are read and RC1 to RC3 named
with evidence; the driver fixes they call for go to Stephen as that plan says; `error_injection` 41 and 42 are
then retired or kept by section 2's rule.

## Documentation Blast Radius

`DOC_AUDIT_COMMAND` run 2026-12-11:

```
check_doc_counts.sh    8 drifted count(s): suite count 42 against 30 documented (README.md:33, :171;
                       .release/README.md:60, :190; src/regression-tests/README.md); test total 520 at
                       src/regression-tests/README.md:577; table rows 628 against grand total 635; rows against
                       source 1912 (bound) against 628. Known-stale on purpose; they move at closeout.
check_doc_claims.sh    documented output matches source, nothing duplicated
check_doc_api.sh       every documented method call exists (13 skipped, not bound under src/)
check_doc_contracts.py PASS (62 status-returning methods, 156 documents)
check_release_readme_pairs.sh  PASS (10 recorded divergences)
check_source_scope.sh  PASS
```

Artifacts that describe what this sprint changes:
- **`src/regression-tests/README.md`:** the template (`:590-724`: cog-map check, what a count holds), the runner
  section (`:151-197`: "runs every suite"; the three sets and `--set`), the tier labels on rows, and the note that
  the per-suite counts are stale until closeout. Its `.release/` twin, if `check_release_readme_pairs.sh` pairs it.
- **`src/regression-tests/THEORY-OF-OPERATIONS.md`:** "27 suites totaling 574 tests" (`:11`, `:195`) and its
  per-suite descriptions of the retired groups.
- **`tools/run_regression.sh`** header and `--help` (the option, the examples), and the roster comments that state
  test counts (`:1865`, `:1881`, `:1964`, `:2020`, `:2027`, `:2052`).
- **`DOCs/Plans/V1.8.0-CERTIFICATION-MATRIX.md`:** rows S7-01, S9-01, S9-20, S9-21 name the whole roster or a
  layer; they are restated in sets. **`DOCs/Plans/V1.8.0-RELEASE-CHARTER.md` §7.4-§7.5:** tiers, the catalog pass
  (step 6), the wide sweep (step 7) and the final regression (step 9) say which set each runs.
- **`DOCs/Plans/PUNCH-LIST.md`:** the entries of section 13, and every other line that names a test by number in an
  edited suite (183 lines match the survey's pattern); each is re-pointed to the title, or marked stale.
- **`tools/catalog_md5_expected.md`:** the eight suite rows regenerated (section 8.4).
- **`tools/seed_fault_expected.json`:** 33 title entries removed (section 6); four faults gain a `must_fail`
  and one a new suite key (section 16).
- **`src/regression-tests/apparatus/SD_RT_mount_tests.{cogmap_neg,stack_neg}.expect`** and their comments
  (section 7).
- **`src/regression-tests/README.md:384-387`** (what the totals line counts) and the crc_validation closing test's
  header (section 18); the raw_sector header's test list and edge-group description (section 15).
- **`DOCs/Plans/RELEASE-STATUS.md`** and **`DOCs/Plans/THREE-CARDS-GREEN-PLAN-2026-12-11.md`:** the visit of
  section 12 replaces "all 42 suites" and "13 suites".
- **`DOCs/procedures/REGRESSION-TEST-STYLE-GUIDE.md`** and **`REGRESSION-TESTING-BEST-PRACTICES.md`:** the
  setup-step rule of section 4.
- **`tools/seal_build.sh`** header (`:50`) and **`tools/test_seal.sh`** (`:582-588`): what a seal covers when a
  run names a set (section 8.1). **`tools/seed_campaign.sh`:** it builds the suite each mutation's key names, so
  the one moved key of section 6 is its only change, in the manifest. **`tools/lib_verdict.sh`** header and
  **`tools/check_runner_verdicts.sh`:** the relative totals form (section 7) and the set verdict (section 8.2).
- **`DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md`** and **`DOCs/cards/CATALOG-PROCEDURE.md`:** they name the visit's
  eight suites and the suites' clock (`:725`); the list of eight and the clock do not change, so neither is
  edited, and any test count either states is marked for the closeout.
- **`.github/workflows/release.yml:129`** ("42 suites"): checked, unchanged; the suite count stays 42.
- **`CHANGELOG.md`:** checked, unchanged: the regression suites are not a shipped behaviour, and it cites no test
  count. The release's entry for the smaller suite is written at the build wrap-up from the closeout's counts.
- **Docstrings, sample transcripts, the driver theory and tutorial:** none; no driver or utility output changes.
- **Counts** (`README.md` x3, `.release/README.md` x2, the suite README's table): not edited here, by the
  standing rule; the closeout moves them from the green transcript.

## Sprint start (2026-12-11)

Started at Stephen's word, 2026-12-11: *"If your skills say you've cleared everything else out of the way and
you're ready to start it, then yes, please."* Sprint tag `suite-essentials`.

- **Build number and phase:** 2.0.0, building. An early release, 1.9.1, goes to one user once card 25 is
  certified (Stephen 2026-12-11); it is not this sprint's build and no version text moves here.
- **Tree:** `main` at `202d3eb0`, no tracked file modified. Untracked: this plan, its list
  (`SUITE-ESSENTIALS-RETIREMENT-LIST.tsv`) and `THREE-CARDS-GREEN-PLAN-2026-12-11.md`, committed together as the
  sprint's starting point under his commit grant of the same day.
- **Tracking:** ready. Snapshot `tasks/backups/project_dump_20261211_172714.json`; six completed tasks archived
  (`tasks/archives/archive_20261211_172758.md`); eleven superseded `session_*` keys deleted; nine tasks
  outstanding, none of them this sprint's and none folded in («#319»'s visit 1 rides in section 12 by this plan's
  own design). Record limits: `tools/check_doc_sizes.sh` reports within limits after the cleanup (run notes moved
  aside whole, release status re-cut, the doctrine overlay and its evidence condensed).
- **Entry baseline, build side (2026-12-11):** clean. `BUILD_COMMAND` exit 0 (roster compile, the shipped
  programs under flexspin, the self-tests, declared counts 23 OK, 0 MISMATCH, 19 UNPARSED, the five bus checks
  clean); `STYLE_GATE_COMMAND` exit 0; `DOC_AUDIT_COMMAND` exit 0, its only findings the eight count DRIFT lines
  that are stale on purpose until closeout; the roster check exit 0. No warnings task is created.
- **Entry baseline, hardware side:** crossing 198 at this commit: card 3 1545 pass and 8 fail, card 25 517 and 1,
  card 11 514 and 2, apparatus 167 of 169. Not green, and not carried: sections 7 and 19 are the fixes, proved by
  this sprint's own visit (section 12).
- **Document audit re-run:** done with the baseline above; no artifact in the blast radius has a commit later
  than the plan's recorded run.
- **Punch list:** unchanged since the gate's aspect 3 read it (last written 2026-12-11 12:48, before the gate's
  audit rounds), so there is no item to present that the gate did not disposition.

## Revisions

Each line: the date, what changed, and its one cause code (`sprint-plan` §6).

- **R1, 2026-12-11, cause 2 (research incomplete).** Section 3's error case named a seeded edit the manifest does
  not hold (`grep -n -i floor tools/seed_fault_expected.json`: the mount cluster floor and the read-token floor
  only). The section now adds two write-floor mutations, one per floor. Found at task generation. Sections 3, 6
  and 12.
- **R2, 2026-12-11, cause 2.** Four verify cases said "a scratch copy" or "a scratch run" with no route that runs
  under the visit's one seal. Section 4's failing side is proved by the apparatus pair that already exists
  (`RT_apparatus_require_setup`), which the plan had not found: its premise row said the failing side had not
  run on hardware, and it ran on 2026-12-11. Section 15's forced failure and section 17's planted damage are
  seeded mutations of their suites, whose `must_fail` names a real test title. Found at task generation.
  Sections 4, 6, 12, 15 and 17.
- **R3, 2026-12-11, cause 2.** Section 9's edge named every gated test on the 2 GB card while section 12 ran only
  set A there. The visit now also runs, by name, the set B suites that hold a size-gated test. The fsck suites'
  size gates stay a desk reading, which narrows that edge for three suites; the reason is in section 9. Found at
  task generation. Sections 9 and 12.

- **R4, 2026-12-11, cause 2.** Section 7 said both mount arms, once stated relative to the declared count, need
  only their comments changed when the suite is cut. That holds for `cogmap_neg` and not for `stack_neg`, whose
  values follow the scored tests on each side of its probe (`SD_RT_mount_tests.spin2:1343-1346`): section 4 turns
  test 109, which runs after the probe, into an unscored step, so every `stack_neg` offset moves by one (opened
  declared-1 becomes declared, Pass declared-3 becomes declared-2, and the two test numbers with them). «#330»
  recomputes the four values; nothing else changes. Found by the task-set audit. Section 7.

- **R5, 2026-12-11, cause 2.** The study sorted lifecycle 19 as a harness check, by a title that ends "on its
  mapped cog". It is a test of the driver: `start()` from a stopped driver returns the mapped cog, writes SUCCESS
  to `ERROR()` after a refused start left `E_BAD_PIN_CONFIG` there, and takes exactly two locks
  (`SD_RT_lifecycle_tests.spin2:1374-1405`; the suite's header names it at `:31`). The lock count after a
  successful `start()` is asserted nowhere else (`startAccepted()`, `:999-1003`, asserts the cog, SUCCESS and the running worker for its own
  cases). Its row in `DISPOSITIONS.tsv` is corrected to a kept test and the list regenerated; one row changed.
  SETUP 85 becomes 84 (25 cog-map checks, not 26), KEEP 1,451 becomes 1,452, set C 413 becomes 414, the total
  1,456 becomes 1,457 (1,459 with the hold), the list edits 33 suites and not 34, and lifecycle stays 35 through
  «#337» and is 36 after «#340». Found by «#322», the list's own verification. Sections 1, 2, 4, 5 and 8;
  «#337» and «#340».
- **R6, 2026-12-11, cause 3.** The totals were taken as what a regression run opens. The list counts smoke's
  larger build (6 tests), and the roster builds the smaller (5; `SD_RT_smoke_tests.spin2:207-210`, and the roster
  logs print `tests=5`), so a roster run sums to one fewer than every total here. No row changes; sections 1 and
  8 say so, and «#339»'s line for set A. Found by «#322».
- **R7, 2026-12-12, cause 2.** Section 19 corrected file_write's setup, which required a known FSInfo free count
  without settling it, and did not look for the same setup elsewhere. Four more suites have it: directory, seek,
  read_write and test_hooks. The search: every suite that compares a count with the unknown value
  (`grep -c -E '(<>|==) (FSI_UNKNOWN|\$FFFF_FFFF)'` per `src/regression-tests/SD_RT_*.spin2`), each hit read
  against whether `sd.freeSpaceExact()` runs before it; fatchain's and file_ops' hits are planted states. A card
  that comes to one of the four with the count unknown fails its setup, so one suite's red would red the next.
  They take the same settling in the tasks that already edit them, under the ruling that covers section 10
  (*"Test things, we just grab and fix"*, Stephen 2026-12-11). Found by «#326»'s audit, and test_hooks by the
  set audit of this revision. Section 19; «#327» (directory, seek), «#329» (read_write) and «#337» (test_hooks).
- **R8, 2026-12-12, cause 2.** Section 9 took the study's reading of four gates without reading their bodies.
  (a) `write_read_seek` 9 does not depend on 2-7: its free-count comparison also covers test 8's file, which is
  written whatever the room, so listing it would let a NOT RUN hide a leaked cluster or a baseline that could not
  be read. It is not listed and runs on every volume. (b) `multihandle` 74 reads the same file as the third case
  of 69-71 behind the same premise and printed nothing on the same volumes; it is listed with them. (c) Several
  gates were FALSE both for a premise the card lacks and for an operation that failed (a card size of 0, a free
  count that could not be read, a FAT search that failed, a root that could not be read); each is split, and only
  the measured premise is a NOT RUN. (d) The edge named every gated test on the 2 GB card, and that card lacks
  only the room for the 2 GB chain: the edge is the tests whose premise the card lacks. `directory` 74 stays
  unlisted until it becomes a step («#333», whose text says what its NOT RUN path then does). (e) `volume` 59
  is not listed: on every route where the root did not grow, the growth test before it (58) and the two after
  it (60, 61) fail unlisted, so a NOT RUN for 59 could never give a green run; it printed nothing there, and
  it scores its eight checks failed instead. (f) `speed` 13, in a build with the fault hooks, makes 5 checks
  and 2 more where the scratch sector exists; once a volume with no room for that sector passes the setup, its
  count depends on the volume, so it is listed for the volume with that range and is never NOT RUN there. (g)
  The premise is the oracle's, not the driver's: `write_read_seek` decides its NOT RUN on FAT1's free cells
  counted raw, and a driver count below the need on a volume whose FAT holds the room fails the setup; `seek`'s
  snapshot gate is a NOT RUN only on a measured row count, and a root whose chain cannot be walked is a failed
  check. Found by «#327»'s edit agents, the reading of their returns, and the audit pair. Section 9; «#327»,
  «#333».
- **R9, 2026-12-12, cause 6 (owner ruling on how the sprint is run).** Stephen, shown the measured cost of the
  first ten working hours (a third idle on builds, a fifth idle on agents, over half of what was written being
  records): *"we need to get to a more efficient process, so let's make these process changes now"* and *"I'd
  like your option one"*. No deliverable, verify case or visit changes. (a) Section 12's audit follows the kind
  of change, by his ruling of 2026-11-21: a logic change gets the deep and adversarial pair once, and one confirm
  read of its repairs; a wording-only change (titles, comments) gets one fresh reader; nothing gets a further
  round; task text and plan revisions are checked by the author. Where a task's text says "audit pair" for a
  wording-only edit, this line governs and the task's `CLOSED:` line says which reading ran. (b) After «#329»'s
  two-suite pattern review, the suite edits of «#329»'s second phase and of «#330» to «#337» go out as one wave
  on disjoint files. Each task is still verified, audited, committed and closed alone, in `seq` order, and its
  commit holds only its own files. A pattern defect found after the wave is corrected in every suite that
  carries it before that suite's task closes. (c) An agent's report is its reply, kept short, and is filed as
  returned; a finding for a later task is noted once, and that task's text is corrected when it opens.
  Sections 12 and 19; «#328» to «#337».
- **R10, 2026-12-13, cause 6 (owner ruling on order).** Stephen, after the four reds' causes were read from logs
  the tree already held: *"yes, small visit now for the bench. Gather all the information we can so we can tell
  what we have to do for the driver."* The retirement itself is done («#322» to «#341»). (a) Section 19's
  evidence runs go first, alone, as a small visit on cards 3, 25 and 11 («#346», read by «#348»). (b) Section
  12's other rows (sets A, B and C, the apparatus, the seeded-fault runs, the 2 GB card, the stack report) move
  to the certifying visit of the three-cards plan, after the driver fix set. (c) The style gate, the stale-number
  sweep and the md5 table run once before that visit's seal («#344», which takes in «#345»). (d) The
  documentation and punch-list work follows the small visit («#343», which takes in «#342» and «#347»).
  (e) Carried to the certifying visit's sheet, from the wave's closes:
  - card probes no longer made: mount 48, file_write 88, seek 29, directory 84, dirhandle 36, file_ops 63,
    volume 64, stress 4, cogcwd 13; moved: directory 30, volume 4, 55 and 26, error_injection 50,
    mount_interaction 6, multicog 2;
  - volume's growth clean-up on the refused-writes session; volume no longer remounts between old 61 and 63;
  - seeded mutations new or now must-fail: write-floor-store-sector-removed, write-floor-handle-write-removed,
    raw-sector-last-cluster-write-fails, rework-recover-proof-read-not-judged, rework-read-token-floor-removed,
    rework-handback-line-sample-ignored, rework-stop-final-unmount-no-gate, coherence-neighbour-copy-damaged;
  - clock_start's 40.3 s wait; test_hooks' new failing step; raw_sector test 34 after the sweep; recovery test
    20's note line on card 3; lifecycle test 35 plain and seeded on card 3; error_injection test 51's recovery
    count up by one.
  (f) For «#343»: the theory document lists seek's retired cases; hooks no suite arms:
  setTestCmd13CaptureOffset, testRateFollowOff, testFinishOutsideSection, testStartPauseAfterSessionMs,
  TF_SESSION_WRITTEN. Sections 12 and 19; «#342» to «#348».

R4 and R5 are corrections of fact, and R6 of what a number counts. R7 widens a test-side fix to its class. R8
corrects section 9 from the gates' own bodies. R9 is his ruling on method, and R10 his ruling on order. R1 to R3 were decided by the author as engineering (how a verify case is
proved), by one rule: a named case is
proved on hardware under the seal where a route exists, and the cheapest such route is taken. R3's narrowing for
the fsck suites is shown to Stephen at the hand-back of the task set.

## Planning Gate

**Not met until an audit round returns no blocking finding** (the record is at the end of this section).

### 1. Standing rulings

- **The bar** (2026-12-11): *"I'd like to keep the testing down to the essential: that's required to certify that
  structures on the media and transactions against the media are all correct, and that recovery, when the cards need
  and request recovery, is done well."*
- **The purpose** (2026-12-11): *"The work now is clearing the way by pruning the testing and fixing anything we
  know needs to be fixed, so we can do all this next work."* The next work he named: certify the driver, sweep the
  35-card catalog, seal, performance figures per card in the catalog.
- **The cut** (2026-12-11): *"I think option C is what I want"*, then *"Retire bands 4 and 5, keeping the
  carve-outs you recommend"*. Option C as put to him was option B (the run sets, merging duplicates, ten removals,
  declared card dependence) plus the retirement of bands 4 and 5.
- **Who draws the line** (2026-12-11): *"That seems awfully technical, and you're asking me to draw lines. I'm not
  sure where to draw them. I think you have a better idea."* Doctrine overlay D8, *A cut line is engineering*.
- **Punch entries** (2026-12-11): *"Documentation things, we just grab and fix. Test things, we just grab and fix.
  When it comes to driver behavior, we should determine if it's essential or not, or how critical it is."*
- **Stack depth** (2026-12-11): *"That is actually a measurement, not a regression, in preparation for release."*
  Section 7 changes the stack constant only to a measured value.
- **Driver changes are held** (2026-12-11, `RELEASE-STATUS.md:63`): *"postpone driver changes now until our card
  testing motivates more"*. Section 11.
- **No code before his pick** (2026-12-11, `THREE-CARDS-GREEN-PLAN-2026-12-11.md:9`): *"No code change of any kind
  until Stephen picks."* This plan changes nothing until he starts it.
- **The per-card pass** (2026-12-04, `archive/RELEASE-STATUS-20261206.md:84-85`): *"every card a 3–4 minute pass;
  unprobed cards add the canary suites and error injection; two cards the full regression."* Set A is its
  successor at 321 s on card 3; the hand-back that offered the sets said "roughly six minutes per card".
- **`stop()` is scored** (2026-10-27, `CLAUDE.md`, *Writing Tests*): every suite's closing `unmount()`/`stop()` test
  stays a scored test (section 4).
- **CRC correctness leads** (2026-08-29, memory `project_crc_correctness_is_top_priority`): *"Handling this
  correctly is fundamental to data security, data protection, and data correctness … To me, this is our topmost
  priority in correcting the driver."* What this plan does to CRC tests: crc_validation keeps all 39 and runs on
  every card (set A); the retired tests on a CRC path (`multiblock` 29, `error_injection` 47) reach it through a
  forged burst expiry and are no seeded CRC fault's last catcher; `error_injection` 42 is held (section 2); the
  two kept reds on card 3's refused-CRC write (crc_validation 34, `multiblock` 28) get their evidence in this
  visit (section 19).
- **A red is never dismissed** (`CLAUDE.md`, *Zero tolerance*; operating core 6): section 2 holds the two red
  tests on the retire list until their cause is known.
- **The three-cards plan** (2026-12-11): *"What work do we have to do to get these three cards all green? … write
  this down as what we're currently doing."* Section 19.
- **Counts move at closeout** (`CLAUDE.md`, *Zero tolerance*); **no test runs on the bench before it is certified**
  (2026-11-20; section 12); **switched-off tests are tracked, not deleted** (charter §2.1, the manifest's
  `uncovered_comment`; section 2).

### 2. Intent

Asked and answered in his words above: what it is for (the bar and the purpose), and how to run it (2026-12-11:
*"figure out how we proceed cleanly, please, and much more effectively"*).

**What he chose, as it was put to him.** The study's recommendation 1 read: *"Three run sets instead of one … A,
every card (the catalog sweep) … B, the certification cards … C, once per release on one card: what does not
depend on the card"* (`REGRESSION-SUITE-ESSENTIALS-STUDY-2026-12-11.md:279-290`). Option C was that plus the
retirement, and he said *"I think option C is what I want"*. So "set C once, on one card" is his choice, and it
is what replaces 2026-12-04's "two cards the full regression" for the suites that do not depend on the card.

**Where this plan departs from what he chose, each shown to him and flagged again at the hand-back:**
- **Merging the duplicates** (the study's recommendation 2) is not done: nothing measures which are redundant
  (gate aspect 3, the table's second row).
- **The study's ten removals** (recommendation 3): `multiblock` 24, 34 and 35 are kept, because they run on card
  11; `session` 21, 22, 23 and `lifecycle` 11 are kept as the last known catcher of a seeded fault; `session`
  24, 25 and `clock_rate` 5 are retired.
- **The three-cards plan's exit** is restated in sets (section 12).

*Done* is this plan's *Done means*. It was derived from his goals and is shown to him with this plan; he has not
ruled on its wording, and the hand-back says so.

### 3. Decisions and open items

Decisions made by the author under the cut-line rule, each shown to him on 2026-12-11 with its reverser:

| Decision | Section | Reverser |
|---|---|---|
| A band 4 or 5 test is retired only when it is not the last known catcher of a seeded fault (120 retired, not 184) | 1 | a campaign run showing another kept test catches the fault frees its extra catcher |
| Band 2's duplicates are not merged (a departure from option B's "merge") | scope | the same measure, once a campaign shows which are redundant |
| The harness checks become setup steps that still fail loudly | 4 | none needed: no check is dropped |
| Punch entries are rated with the overlay's existing harm words (high, medium, low) and reach | study §6 | his own wording, whenever he gives it |
| The catalog visit is not reworked here; the sweep's plan owns it | 8.4 | his word that the sweep must be runnable straight after this sprint |
| Mount's whole-FAT counts are not reduced here | 8.4 | section 12's times on three cards |
| Switched-off tests stay | 2 | none: required by their open entries |
| Of 47 open test-side punch entries, six are taken and 41 left, by one criterion | 14 | his word on any entry |
| A red test is not retired while its red is unexplained (`error_injection` 41, 42) | 2 | none: it is the zero-tolerance rule applied to the list |
| The three-cards plan's test-side work rides in this sprint's visit | 19 | his word that the two stay separate |
| The apparatus arms' cause is fixed with their numbers | 7 | his word that it waits |
| `--set C` keeps the explicit erase opt-in | 8.1 | none needed: today's rule, kept |
| Each new test lives where its machinery already is (item 4 in error_injection, item 6 in recovery) | 16 | the first task step of each, if the driver's answer differs from the reading |

Open items and their dispositions:
- **The punch list, 163 open** (154 entries and 9 sub-entries; section 13's command). Put to him on 2026-12-11 as one question (burn down the 38 fix-type test entries,
  or stay). His answer: *"Are any of them more important than the others? Is there a subset we should pick? Are any
  of them making our testing stronger? I don't see any criteria with which I can make this decision other than all
  go or all not go."* The question was withdrawn; the entries were read and sorted (section 14) and the sort shown
  to him the same evening. He has not ruled on an individual entry. The other 116 open entries (driver, card,
  documentation, records, tools) are not this sprint's subject, but for `APPARATUS-NEGATIVE-ARMS-RESTATE-THE-SUITE-COUNT`
  (a tools entry; section 7): the user-affecting ones are rated in the study's
  §6 and go to the release-time list («#295») or the fix queue as that list already says.
- **Told to him as taken and then left:** `SUITES-MOUNT-BEFORE-CARD-GATE`. The read made for this plan showed the
  runner's own card gate covers the sweep's path (section 14).
- **The study's trivially-safe set** (F20 to F25, F30, F32): taken, section 10, under *"Test things, we just grab
  and fix"*. F25's two switched-off blocks are withdrawn from it (section 2).
- **The study's driver findings** (F27, F29, the unused hooks and methods): held for the next driver change,
  section 11, under the driver hold.
- **«#319» three cards green:** its visit 1 is composed into sections 12 and 19; its visit 2 and the pick of
  driver fixes stay with it. Its own open question (two extra cards for three suites, and which) is not asked:
  set A runs `multiblock` and crc_validation on a fourth card here (holder #24) and on every card in the sweep.
  `error_injection` on more cards is the one part that answer does not cover, and it is flagged at the hand-back.

### 4. Premises

| Premise | Command | Result, 2026-12-11 |
|---|---|---|
| The list's counts | `python3 -I DOCs/Analysis/study-320-returns/plan-research/retire_list.py DOCs/Analysis/study-320-returns/DISPOSITIONS.tsv /tmp/out.tsv --catchers all --hooks` | KEEP 1,452, FOLD 15, SETUP 84, RETIRE 120 of 1,671 (re-run 2026-12-11 after R5; 1,451 and 85 before it) |
| No seeded fault loses its last catcher | `python3 -I …/plan-research/seed_exposure.py DOCs/Plans/SUITE-ESSENTIALS-RETIREMENT-LIST.tsv …/plan-research/titles.tsv tools/seed_fault_expected.json --quiet` | 380 all kept, 17 some kept, 32 none today, 0 lost |
| `titles.tsv` holds today's titles | taken from the newest `tools/logs/SD_RT_*_tests_2612*.log` whose test count equals the suite's declared count | 1,670 titles for 1,671 tests: smoke's raw-read test prints only in its `SMOKE_RAW` arm, and the manifest names no smoke test (`grep -c SD_RT_smoke_tests tools/seed_fault_expected.json` gives 0) |
| `multiblock` 24, 34, 35 run on card 11 | `grep -n "NOT RUN:" tools/logs/SD_RT_multiblock_tests_261211-135353.log` | NOT RUN: 1 (test #16); 24, 34, 35 pass |
| `requireSetup()` scores nothing on TRUE and fails loudly on FALSE | `sed -n 2087,2102p src/regression-tests/isp_rt_utilities.spin2` | as stated; its failing side runs on hardware in the apparatus pair `RT_apparatus_require_setup` (`tools/logs/RT_apparatus_require_setup_261211-121328.log` and `-121332.log`), corrected by revision R2 |
| The manifest check goes red on a missing title | `sed -n 284,297p tools/seed_fault.py` | as stated |
| The mount apparatus expectations are stale | `grep -n "Tests - Pass" src/regression-tests/apparatus/SD_RT_mount_tests.*.expect`; `sed -n 584p src/regression-tests/SD_RT_mount_tests.spin2` | 112 and 110 against a declared 110 |
| Set times | `DOCs/Analysis/study-320-returns/times_card3.tsv` (42 rows, no header), from card 3's logs of 2026-12-11, summed per set | A 321 s, B 1,977 s as run (2,042 s with file_write's complete run of 2026-12-07 in place of its 7 s setup stop), C 1,556 s; total 3,854 s as run; measured before the retirement |
| The manifest entries that name a retired test | `python3 -I …/plan-research/manifest_titles.py DOCs/Plans/SUITE-ESSENTIALS-RETIREMENT-LIST.tsv …/plan-research/titles.tsv tools/seed_fault_expected.json` | RETIRE 33 entries in 18 mutations (30 `must_fail`, 3 `also_expected`); FOLD 2 in 2; none names `error_injection` 41 or 42 |
| The open punch entries and what they name | `python3 -I …/plan-research/punch_cross.py DOCs/Plans/PUNCH-LIST.md DOCs/Plans/SUITE-ESSENTIALS-RETIREMENT-LIST.tsv` | 163 open (9 of them sub-entries); 47 test-side; 22 name a numbered test of an edited suite |
| The open reds of the three-cards plan and their test sites | `sed -n 1019,1036p src/regression-tests/SD_RT_file_write_tests.spin2`; `sed -n 2275,2278p` and `2474,2477p src/regression-tests/SD_RT_error_injection_tests.spin2` | as section 19 states |
| The lifecycle suite never mounts | `grep -v "^\s*'" src/regression-tests/SD_RT_lifecycle_tests.spin2 \| grep -c "sd\.mount("` | 0 |
| The raw_sector helpers that take a sector number | `grep -n -E "^PRI (hashBlock\|readPoisoned\|buildRestoreLine\|printRestoreCard\|printRestored\|edgeLba\|edgeSlot)" src/regression-tests/SD_RT_raw_sector_tests.spin2`; `sed -n 25,30p tools/restore_replay.py` | the five lendable helpers and the two slot helpers, as section 15 states; the replay tool decides each lba by its last event |
| The catalog visit's suite list and pins | `sed -n 454,463p tools/catalog_pass.sh`; `sed -n 487p tools/test_catalog_pass.sh` | eight suites; 15 builds; 14 listed |
| No set A suite needs another's leavings | the research file S4, section 2, read from each suite's header and setup | none found; the bodies of six suites were not traced (named unknown 2) |
| A read-only mounted session writes nothing | `sed -n 20064,20067p src/micro_sd_fat32_fs.spin2`; `sed -n 2972,2973p tools/run_regression.sh` | FAT[1] is written only when the session wrote or latched a finding; the runner exits 20 when its card gate does not pass |
| The four rework faults have no catcher, and their driver sites | `grep -n -A8 '"name": "rework-recover-proof-read-not-judged"' tools/seed_fault_expected.json` (and the three others of section 16); `sed -n 22343,22350p`, `28322,28326p`, `12033,12035p`, `26578,26580p src/micro_sd_fat32_fs.spin2` | each carries `survivor_check`; the sites read as section 16 states; the four tests are designed from reading, none has been run |
| The coherence suite's raw reads before a judged read | `sed -n 589,593p` and `824,831p src/regression-tests/SD_RT_coherence_tests.spin2` | three driver raw reads, at `:592` (two tests) and `:827`; no oracle call in that position (research S6) |
| The raw_sector edge group and its counts | `sed -n 522,524p`, `721,724p`, `733,734p src/regression-tests/SD_RT_raw_sector_tests.spin2` | first 31 and last 33 sectors; 36 tests, 286 fixed checks; tests 6 and 29 listed |
| The two CRC-suite readings | `grep -n -E "EXPECT MISMATCH\|Tests - Pass" tools/logs/SD_RT_crc_validation_tests_261204-170424.log`; `sed -n 1329,1333p src/regression-tests/isp_rt_utilities.spin2` | two mismatches and `37 Tests - Pass: 33, Fail: 5`; each broken expectation adds one failure |

No fact about the rig or the cards is new here: the cards are 3, 25, 11 and holder #24, as the three-cards plan and
the catalog already name them.

### 5. Research

- **The class, not the instance.** Every test was sorted (1,671 rows), not a sample; the harness class was re-read
  test by test after the first pass put real tests in it; the damaged-volume class was read row by row (27 moved
  out). The consumers of a test's number or title were surveyed across tools, suites and documents (research S1 to
  S3), the catalog visit and the suites' fixtures in S4, and the whole open punch list in S5. The card-check order
  was read in all 42 suites, not the four first named (S6): that read is what moved the entry from taken to left.
  Every coherence test was read for a read between an operation and its judge (S6), and all 32 seeded faults with
  no catcher were listed, not only the seven the entry names (S8).
- **Risky design, prototyped?** The retirement and the sets design no new mechanism: `requireSetup()` exists with
  two precedents, and `--set` copies `_suite_layer()`. The fold of section 3 is a restructuring; its error case is
  a seeded run. **The new tests are designs, and no code may be written or run before Stephen starts this plan**
  (the standing order of 2026-12-11), so each was taken as far as reading goes: section 15 names the helpers it
  can and cannot use, its buffers, its place in the run and its host-side replay rule, after the first draft
  assumed helpers that do not fit; section 16 names each test's hook, host suite and existing sibling. What
  reading cannot settle is listed as named unknowns 7, 8 and 10, each with the task step that settles it first.
- **Order and resources.** «#317» (fsck settles a FAT difference) also edits the fsck suites that sections 9 and 10
  touch: whichever lands second rebases its counts. The apparatus is red today on the mount arms, so section 7 is
  not optional for the visit. A seal made before this sprint is void after it.
- **`sprint-start` preview, read-only, 2026-12-11.** Tree: `main` at `202d3eb0`; untracked, this plan, its list and
  the three-cards plan; nothing modified. Tracking: 15 tasks, 10 outstanding, «#321» in progress; 34 context keys,
  82 KB. Baseline, 2026-12-11, exit 0 (`cd tools && ./run_regression.sh --compile-only && ./check_compiles.sh &&
  ./check_self_tests.sh && python3 -I check_declared_counts.py`; the log is kept as
  `DOCs/Analysis/study-320-returns/plan-research/baseline_build_2026-12-11.log`): the roster compiles 38 pass,
  0 fail (the four suites behind `--include-format` are not in that list); the arm and shipped-program compiles
  pass; the self-tests are 41 listed, 41 passed; the declared-count check reads 23 suites OK, 0 MISMATCH and 19
  UNPARSED, which is why section 5 says how an UNPARSED suite's recount is proved. No board run is part of the
  preview: the hardware baseline is crossing 198's, as the three-cards plan records it.

### 6. Named unknowns

1. **The mount suite's stack depth after 36 tests leave.** If the checker reports the root below the measured 134,
   the figure is re-measured on the bench (section 7), never edited to fit.
2. **Whether a kept test leans on state a retired test left, or a suite on what another suite left.** The first
   is found by reading at each retirement (section 2); the second was read from each set A suite's header and
   setup, with six bodies not traced (section 8.5). A miss of either shows as a red in section 12, on a card where
   the test was green on 2026-12-11, in a set run on a freshly formatted card.
3. **Set A's time on cards other than card 3,** and how much of it is mount's FAT counts on a larger FAT. Section 12
   measures three cards; the result goes to `ROSTER-INCIDENTAL-SCANS` and the sweep's plan.
4. **"Known catcher" is not "every catcher".** The manifest lists the tests shown to fail; a retired test may have
   been a second, unlisted catcher of a fault that still has a listed one. Accepted: the criterion guards the last
   known one. The seeded campaign after this sprint is what would show a fault that survives.
5. **Card-dependent counts on small cards** (section 9): the 2 GB run is the first evidence; a suite that still
   comes up short there is a section 9 defect, fixed before the sprint closes.
6. **Whether `--write-md5-table` and the visit's pre-flight accept the edited suites** without another change to
   `catalog_pass.sh`. Its self-test is in the build gate; a red there is fixed inside section 8.4.
7. **Whether each of section 16's four tests behaves as read.** None has been run. Items 4 and 6 are the least
   certain: the first step of each shows the unchanged driver's answer. A test that cannot be made to fail on its
   seeded fault is not kept, and its fault stays an expected survivor, recorded on the entry.
8. **The last-cluster test on real cards.** Its helpers and buffers were read, not compiled. If the suite's
   debug-data or hub headroom does not take it, the test's notes are cut before any other suite's are; if a
   card's volume stops short of the card's end or the cluster holds a file, it runs the same way, because every
   sector goes back before the next is touched.
9. **What RC2 and RC3 turn out to be.** If either is a driver defect a card can reach, its test moves from the
   retire list to KEEP and the counts move by one each (set B 694 or 695; the total 1,458 or 1,459).
10. **Whether error_injection's recording build fits the hub** (`MULTIBLOCK-RECORDER-BUILD-EXCEEDS-HUB` is the
    precedent that one did not). If it does not, the window build leaves out the test groups the window does not
    cover, behind its own build symbol, and the default build is untouched.
11. **The 28 seeded faults still with no catcher after section 16** (32 today, four gain one): the eight
    stop-reply faults are expected survivors, two wait on the driver (section 11), and 18 are older than the
    rework. They are the seeded campaign's subject after this sprint.

### The audit

**Round 1, 2026-12-11: GATE NOT MET** (2 BLOCKS-GATE, 9 SHOULD-FIX, 6 MINOR). The auditor re-ran the list's
counts, the seeded-fault exposure and the per-suite table, and they reproduced. Each finding and its resolution:

| # | Finding | Resolution |
|---|---|---|
| 1 (blocks) | Section 15 leaned on helpers that cannot serve the last cluster, an oracle the suite does not have, and a claim true only for some volumes | section 15 rewritten: what the group lends and does not, the geometry from the suite's own checked boot sector, a one-sector path, no new object or buffer; what reading cannot settle is named unknown 8 |
| 2 (blocks) | The punch list was crossed over 154 entries when 163 are open, with no kept list | a command now does the cross over all 163 (section 13; gate aspect 4); three more entries are named in section 13, and one tools entry is taken in section 7 |
| 3 | "33 title entries in 18 mutations" had no command | command recorded (section 6); 33 in 18 holds, 30 under `must_fail` and 3 under `also_expected`, which is where the auditor's 30 in 17 came from |
| 4 | Set B's 2,042 s is not the sum of its rows | explained and footnoted in section 8: 1,977 s as run, with file_write stopped at its setup |
| 5 | Item 4 put a mounted volume into a suite that never mounts | moved to error_injection, where the machinery is live (section 16) |
| 6 | Retiring `error_injection` 41 and 42 would remove two open reds | section 2: a red test is not retired while its red is unexplained; section 19 joins the three-cards plan's visit 1 |
| 7 | Section 9 listed `directory` 74 as NOT RUN; the list makes it a setup step | section 9 says 72-73 |
| 8 | The CRC ruling of 2026-08-29 was not quoted | quoted in gate aspect 1 with what the plan does to CRC tests |
| 9 | Intent partly assumed: Done, the three-cards exit, "two cards the full regression", the merge, the ten removals | gate aspect 2 quotes the sets as put to him and his choice, lists the three departures, and names the two things he has not ruled on; all are flagged at the hand-back |
| 10 | Blast radius missed the release workflow, the seal tools, two catalog documents and the seeded campaign | each added, or recorded as checked and unchanged |
| 11 | No guide named for the README edits | section 18, *Guides* |
| 12 | Section 16's verify named cards its suites do not run on | verify restated by set |
| 13 | `--set C` silently added suites that erase the card | `--set C` is refused without `--include-format` (section 8.1) |
| 14 | "34 edited suites" was low | section 5: 34 by the list, all 42 by the sprint |
| 15 | Four citations pointed at the wrong kind of line | re-cited in sections 9, 10 and 14 |
| 16 | `retire_list.py` prints its hooks list cut short | noted here: section 11's five names were checked against the source by the auditor and hold; the printout is not relied on |
| 17 | The changelog line read "none" | recorded as checked and unchanged, with where the release's entry is written |

Item 6 of section 16 also changed in the same pass, unprompted: its check was to ride on crc_validation's
forced-timeout test, which is red on card 3, so it became a test of its own in the recovery suite.

**Round 2, 2026-12-11: GATE MET** (0 BLOCKS-GATE, 3 SHOULD-FIX, 6 MINOR). A fresh auditor re-ran the four
commands, recomputed every total, set, time and punch count, and read section 15's, 16's and 19's sites in the
source. All 17 round-1 findings: resolved. Its nine findings were text, each checked against the tree and fixed:

| # | Finding | Resolution |
|---|---|---|
| 1 | Section 8's verify compiled a flagless `--set C`, which the section itself refuses | the verify names `--set C --include-format --compile-only`; the refusal holds under `--compile-only` |
| 2 | Section 16 item 3's two observables are the same on the driver and on its seeded fault | the test judges the frames the hand-back sent and the time `stop()` took; its first step shows both |
| 3 | The hold on `error_injection` 41 and 42 was in prose only | sections 1 and 2 state the hold and the numbers while it lasts (54 declared, set B 695, 1,458, which R5 made 1,459); section 13's row corrected; the list is generated and stays as the measure made it |
| 4 | A premise row cited the wrong named unknown | unknown 2 now covers a suite leaning on another suite's leavings |
| 5 | Section 13's table and the command's 22 do not match one for one | section 13 says what the table is; the superseded 58 is gone |
| 6 | "As `settledFreeCount()` does" was half true; red 41 was put on card 25 | section 19 says how file_write differs; section 2 gives each red its cards |
| 7 | Visit 1's `--audit-each` on card 3 (RC4) was not carried | sections 12 and 19 |
| 8 | Section 15's cluster arithmetic was ambiguous, and its "only when the restore closed every record" needs a result `testEdgeRestore()` does not return | the formula is written out; the result is a stated design step; where the boot sector is captured is stated |
| 9 | Section 16 item 4: the trusted remount would erase the evidence | FAT[1] is read raw after `stop()`, before any remount |

Not audited by either round: the band of each single test (the study's own audit covered it), sections 9 and 10
beyond their cited lines, and whether 40 and 47 are green on all three cards (read from the crossing-198 logs by
the author only).

**No questions remain open on the plan.** What Stephen has not ruled on is flagged at the hand-back (gate aspect
2), not asked: each is a departure made by the measure he approved, shown so he can reverse it.

## Task set (generated 2026-12-11)

Twenty-seven tasks, «#322» to «#348», tag `suite-essentials`, created in this order so creation order is the
order (`seq` 24 to 50; none carries a dependency). **Priority: the whole set is in the top band (critical), and
nothing else is**, so the board itself offers the sprint's next task and the tag-filtered list is the sprint
(Stephen, 2026-12-11: *"you could put them in a different priority group and then order them within that group,
and they'd be ahead of the older tasks"*). The reason is recorded here once and not as a `priority:` line in each
body, a stated departure from `plan-to-tasks` §2. The two tasks that were in that band moved to the next one:
«#319», which follows this sprint and now leads it, and the paused «#300».
The full record of the generation passes (order, rework, environment split, green-ordering, dispatch shape, the
anchors re-opened) is filed in `DOCs/Analysis/study-320-returns/plan-research/TASK-SET-DRAFT.md`, where the tasks
are `T1` to `T27` and `T<k>` is «#(321+k)». What execution needs from it:

- **Order.** «#322» proves the list before any suite is edited. «#323» and «#324» build the tool substrate.
  «#325» states the setup-step convention before any task applies it. «#326» to «#328» edit suites by today's
  numbers and move no test number. «#329» to «#337» retire, run set by run set. «#338» to «#341» add or move
  tests after the retirement, so the list's numbers hold while it runs. «#342» closes the CRC wording, «#343»
  documents, «#344» is the style gate, «#345» regenerates the md5 table, «#346» seals and flips. «#347» runs
  during the bench wait and touches no source. «#348» reads the return.
- **Atomic green-units:** none. Every pair was checked; each task ends green on its own. The hardware reds open
  today (RC1 on card 3, RC2 on cards 25 and 11) are made by no task and are predicted red on the sheet.
- **Dispatch shape:** `arbiter-serial`, the project default; nothing differs for the resume key. **Two-phase:**
  «#324» (the `--set` lookup and its refusals; first dispatch returns the design with `--set A` applied) and
  «#329» (the conversion and renumbering pattern; first dispatch returns it applied to coherence and speed).
  **Gates over the sprint's own output:** «#344» after «#323» to «#343»; «#346» after «#323» to «#345»; «#348»
  after the visit.
- **Departures from one task per section,** each for a stated reason in the filed record: the setup-step
  convention is its own early task; section 7 is split into its tools half and its suite half; the documentation
  is split before and after the seal; the roster count comments move with the retirement task that changes the
  count; the line refreshes of the switched-off punch entries move after the seal, when the lines are final.
- **Section 16's first step cannot run in the container** (it needs the board): each new test prints the observed
  values before its checks, the visit runs the unchanged and the seeded driver, and «#348» keeps or drops the
  test. A choice proved wrong there costs a plan revision and another visit.

**Set audit (a fresh `task-audit` agent, 2026-12-11): no blocking finding, 3 SHOULD-FIX, 9 MINOR;** every one of
about 130 sampled anchors was right, the arithmetic chain reproduces (A 350, B 693 or 695 with the hold, C 413; C is 414 since R5),
no task retires `error_injection` 41 or 42, edits the driver or writes a README count. Resolved:

- *«#343» cited a commit «#345» makes later:* «#345» now keeps its own record row and «#343» names the file as
  «#345»'s. Its "16 of the 29" is corrected to 15.
- *`stack_neg`'s offsets move when the suite is cut:* confirmed in the tree; revision R4, and «#330» recomputes.
- *The stale-number search in «#329» to «#337» was the first half of section 5's pattern:* «#344» now makes the
  one complete sweep, with both halves, over every edited suite on the final numbering (numbers move again in
  «#338» to «#340», so the sweep belongs after them).
- *Minor, answered here and not by rewriting a body:* «#335»'s "set B 695" is the figure after «#340» adds its
  test, and at «#335»'s own close set B is 694. The four new mutations are named by their tasks in the manifest
  and «#346» reads the names there. «#336» makes guard_limb's first test a step, so section 4's edge applies to
  it too (`declareCardProbe()` before the second test; the checker's `probe` rule reads guard_limb). «#328»'s
  hs_integrity fixed-check sum is restated nowhere outside the suite. «#325»'s `find` also lists
  `.release/README.md` itself; the suite README still has no twin. «#348»'s stack constant is a measured value,
  not a check's logic, so it takes no fixture. Line anchors cited for «#339» and «#341» move when earlier tasks
  edit those suites; each is also named by function or test.

**Second round (a fresh agent, on the four rewritten bodies, R4 and the board order): SET READY.** It worked out
`stack_neg`'s values independently and they match «#330» and the bench in every value (109, 107, 2, 108, 109
today; 74, 72, 2, 73, 74 after the cut; `cogmap_neg` 75, 74, 1 with failed test 16). It found two things in
«#323», both fixed there: its text read as if the arms' constants never change, and it did not say where the
declared count comes from for an arm that prints no declaration (the control arm's route reads the run's log,
which these arms leave without one). Minor, answered here: «#330»'s header anchor (`:578-583`) is the tail of a
block that runs `:559-583`, and the stale-number sweep cannot see a comment that gives a bare number, so the
mount header, its card-dependent list comment (`:599-622`) and `declareListedRuns()` (`:711` on) are read whole;
its fixed-check sums should move 210 to 194 and 204 to 188; «#345»'s hardest item is that it needs a clean,
committed tree after «#344».

| Plan § | Deliverable | Task | seq |
| ------ | ----------- | ---- | --- |
| §1 | the list verified against today's suites | «#322» | 24 |
| §2 | retire 118 tests (41 and 42 held) | «#329» to «#335», «#337» | 31-37, 39 |
| §3 | guard_limb floor fold, and the two write-floor mutations (R1) | «#336» | 38 |
| §3 | the two floor mutations run and scored | «#346», «#348» | 48, 50 |
| §4 | setup steps: the convention, naming the proof of its failing side | «#325» | 27 |
| §4 | setup steps: 84 conversions, each read for its `requireSetup()` call and label | «#329» to «#337» | 31-39 |
| §4 | failing side: the existing pair `RT_apparatus_require_setup` (R2), run and scored | «#346», «#348» | 48, 50 |
| §5 | declarations and counts | «#329» to «#340» (each for its suites); «#327» and «#328» (fixed checks) | 29-42 |
| §5 | the stale-number sweep, the full pattern on the final numbering | «#344» | 46 |
| §6 | manifest entries | «#328» to «#341» | 30-43 |
| §7 | relative totals (tools half) | «#323» | 25 |
| §7 | mount arms' comments, `stack_neg`'s offsets recomputed (R4), static stack depth (suite half) | «#330» | 32 |
| §7 | measured stack depth, if below | «#346» (row), «#348» (constant) | 48, 50 |
| §8.1-8.3, 8.5 | `--set`, the set verdict, the sheet judge, the roster comment | «#324» | 26 |
| §8.4 | catalog md5 table | «#345» | 47 |
| §9 | NOT RUN declarations; fsck size gates read at the desk (R3) | «#327»; README list in «#343» | 29, 45 |
| §9 | holder 24: set A and the five size-gated set B suites by `--only` (R3) | «#346», «#348» | 48, 50 |
| §10 | test-file defects | «#328»; clock_rate header in «#337» | 30, 39 |
| §11 | held driver items to the fix queue | «#347» | 49 |
| §12 | the visit: sheet, seal, flip | «#346» | 48 |
| §12 | the visit: return | «#348» | 50 |
| §13 | punch entries the retirement touches | «#326», «#329», «#330», «#332», «#333», «#335», «#336», «#337», «#340»; line refreshes «#347» | 28, 31-32, 34-35, 37-39, 42, 49 |
| §14 | the sort (entries taken in 15 to 18; the left entries need no task) | none | - |
| §15 | last-cluster test, and its forced-failure mutation of the suite (R2) | «#338»; run «#346», scored «#348» | 40, 48, 50 |
| §16 | items 2 and 6 (recovery) | «#339» | 41 |
| §16 | items 3 and 4 (lifecycle, error_injection) | «#340» | 42 |
| §17 | coherence read-backs, and the neighbour mutation of the suite (R2) | «#341»; run «#346», scored «#348» | 43, 48, 50 |
| §18 | three CRC entries | «#342» | 44 |
| §19 | three-cards test fixes and evidence builds | «#326» | 28 |
| §19 (R7) | the free count settled in the setups of directory, seek, read_write and test_hooks | «#327», «#329», «#337» | 29, 31, 39 |
| §19 | evidence runs | «#346», «#348» | 48, 50 |
| Blast radius | in-tree documents | «#343» (and «#325») | 45 |
| Blast radius | plan documents, punch list | «#347» | 49 |
| Overlay | style conformance | «#344» | 46 |
