# A5 — WHAT INSTRUMENT DO WE HAVE, AND WHICH PIECES HAVE EVER BEEN RUN?

Read-only survey at HEAD `d5c0a43`. Every claim below carries a `path:line` or a command I ran.
Where I ran a tool, the output quoted is the output I got, not a document's account of it.

---

## 0 · HEADLINE

**The instrument is large, almost entirely built, largely run — and almost nowhere certified in
the strong sense.**

| layer | pieces | built-and-CERTIFIED (negative limb measured) | built, run, but no negative limb | BUILT-BUT-UNRUN | partial/blocked |
|---|---|---|---|---|---|
| 1 · P2 capture/diagnostic vehicles | 61 `.spin2` in `diagnostic-tests/` | 0 vehicles as wholes | 56 | **5** | — |
| 1b · `SD_bus_capture` compile arms | 22 named arms | — | 8 arms have a run on record | **14 arms never built on silicon** | — |
| 1c · G1–G9 certification gates | 9 | **1** (G1 — see §4) | 2 (G5, G6) | **3** (G2, G4, G9) | **3** (G3 retired, G7 NOT BUILT, G8 not a software gate) |
| 2 · driver getters | 71 public | — | 62 READ somewhere | **9 UNREAD by anything, ever** | — |
| 3 · host tooling | 12 `.py` + 25 `.sh` | 8 py with suites, all green today | — | 4 py with **no suite** | — |
| 4 · static gates | 19 `check_*.sh` | **4** carry a live control | **15 carry none** | — | 2 could not be run here (compile) |
| 5 · pre-registered rows | 26 (R1–R15, W1–W9, W12, W13) | 23 answered from disk | — | **3 never answered by anything** | R7/R8/W13 — see §5 |

⭐ **Strong-sense certification is the rare case, not the norm.** Only four artefacts in the whole
instrument demonstrably measured their own negative limb: `check_gate_tiers.sh`,
`check_shipped_tiers.sh`, `check_instrumentation.sh` (each prints a `discriminates:` count),
`check_plan_progress.sh` (carries an executable `SELFTEST_BODY`), plus `test_cmd_crc_limbs.py`
(a whole suite that exists to drive six negative limbs red). Everything else is an observer shown
only healthy input.

⛔ **And the one piece whose entire purpose is to prove the test framework CAN fail has never been
run on hardware.** See §1.2.

---

## 1 · LAYER 1 — P2-side capture and diagnostic vehicles

### 1.1 Run evidence, by vehicle

Method: `ls tools/logs/ | grep -c "^<basename>_"` (run_test.sh names logs `<testname>_<stamp>.log`).
8,910 files in `tools/logs/`. Counts are transcripts on disk, i.e. **hardware runs**.

| vehicle | logs | verdict |
|---|---|---|
| `SD_bus_capture` | 165 | RUN (see 1.3 — but only 8 of its 22 arms) |
| `SD_tx_phase_shmoo` | 47 | RUN |
| `SD_hs_align_sweep` | 46 | RUN |
| `SD_card_census` | 45 | RUN |
| `SD_phase_sweep_test` | 39 | RUN |
| `SD_prefix_single_probe` | 38 | RUN |
| `SD_frequency_characterize` | 33 | RUN |
| `SD_write_probe` | 23 | RUN |
| `SD_freq_sweep_tests` | 22 | RUN |
| `SD_init_tier_bisect` | 17 | RUN |
| `SD_socket_shmoo` | 14 | RUN |
| `SD_mount_cycle_probe` | 13 | RUN |
| `SD_lock_orphan_probe` | 12 | RUN |
| `SD_mount_diag` 11 · `SD_wedge_recovery_probe` 10 · `SD_dump_mbr_vbr` 9 · `SD_speed_characterize` 8 · `SD_audit_repro` 7 · `SD_diag_busy_profile` 7 · `SD_soft_la_test` 7 · `SD_debug_streamer_probe` 6 · `SD_edge_wedge_probe` 6 · `SD_macca_diagnostic` 5 · `SD_la_streamer_read` 5 · `SD_stack_depth_test` 5 · `SD_tempcog_repro` 5 · `SD_null_predecessor` 4 · `SD_presence_matrix` 4 · `SD_diag_fsck_window_test` 3 · `SD_macca_diagnostic_v2` 3 · `SD_la_pin_ident` 2 · `SD_la_streamer_diag` 2 · `SD_macca_diagnostic_v4` 2 · `SD_stack_probe` 2 · `SD_wedge_predecessor` 2 · `SD_worker_stack_depth_probe` 2 · `SD_zero_root_sector_probe` 2 | 2–11 | RUN |
| 15 further vehicles at exactly 1 log | 1 | RUN, n=1 |

⛔ **BUILT-BUT-UNRUN — zero logs, ever, under any name:**

| vehicle | what it is | last touched |
|---|---|---|
| ⭐ `diagnostic-tests/RT_framework_selftest.spin2` | **"Prove the isp_rt_utilities false-green hardening CAN fail (v1.7.0 section 2)"** — `RT_framework_selftest.spin2:4`. Expects `* 6 Tests - Pass: 3, Fail: 3`. | `2163549` 2026-08-30 |
| `diagnostic-tests/RT_stack_watermark_probe.spin2` | framework stack watermark | `2163549` 2026-08-30 |
| `diagnostic-tests/SD_debug_mask_block_elision_probe.spin2` | DEBUG_MASK block-elision probe (arms `PROBE_ONE/TWO/THREE`, `DBG_CH_A/B`) | `2168ea9` 2026-08-27 |
| `diagnostic-tests/SD_macca_diagnostic_v3.spin2` | superseded by v4 (v4 ran twice) — plausibly deliberately skipped | `2168ea9` 2026-08-27 |
| `diagnostic-tests/SD_spi_limit_test.spin2` | SPI upper-limit probe | `2168ea9` 2026-08-27 |

All five have a `.bin` dated `Sep  6 06:18–06:19` — i.e. they **compile** (`check_compiles.sh`
built them) but have never reached silicon.

`diagnostic-tests/micro_sd_fat32_fs_v161.spin2` is a frozen driver copy, not a vehicle — exclude it.

### 1.2 ⭐ THE SHARPEST SINGLE FINDING IN THIS LAYER

`RT_framework_selftest.spin2` is **the negative-limb certifier for the regression framework
itself** — the thing that proves the 561-test framework can report red. It has never run.
So every "all tests pass" in this project rests on a framework whose failure paths have been
verified by construction and never by execution. Under P2 this is the exact prohibited shape:
*an instrument shown only healthy input has not been verified.*
Cost to close: one `./run_test.sh ../diagnostic-tests/RT_framework_selftest.spin2` — **no card
needed** (`RT_framework_selftest.spin2:5`, "no SD card needed").

### 1.3 `SD_bus_capture.spin2` — the compile arms, and its mutual-exclusion rules

`diagnostic-tests/SD_bus_capture.spin2`, 7,133 lines. **44 `#error` directives** — verified by
`grep -c "#error"`. The task text said "five such directives around P62_PROBE"; that is **correct
for the directives P62_PROBE OWNS** and **undercounts its total involvement**:

- P62_PROBE as the *first* named arm — 5 directives, lines **563, 566, 569, 572, 575** (vs
  `CAPTURE`, `WRONG_BASE`, `WRITE_CAPTURE`, `HARNESS_CONTINUITY`, `G9_COUNTER`).
- P62_PROBE as the *second* named arm — 4 more, lines **637** (`CERT_EXPORT`), **655**
  (`EXPORT_CAP`), **683** (`ARM_AT_BUSY_RELEASE`), **708** (`ARM_AT_INIT_CLOCKS`).
- **Total 9 exclusion rules mention P62_PROBE.** The file itself flags exactly this hazard at
  `:1623` — two exclusion lists that were never reconciled.

The 22 semantic arms (excluding the `SD_INCLUDE_*` and the `SYSCLK_*`/`FSPI_*` clock selectors):

`CAPTURE`, `NO_CAPTURE`, `WRITE_CAPTURE`, `WRONG_BASE`, `PATTERN_LBA`, `PATTERN_AA`,
`PROBE_MBR`, `PROBE_STAMPED`, `NO_WARMUP`, `MINIMAL`, `EXPORT_CAP`, `EXPORT_ARM`, `CERT_EXPORT`,
`DUMP_EVENTS`, `COUNTER_ARM`, `G9_COUNTER`, `P62_PROBE`, `HARNESS_CONTINUITY`,
`ARM_AT_BUSY_RELEASE`, `ARM_AT_INIT_CLOCKS`, `ARM_AT_BURST`, `ARM_CS2`, `ARM_CS3`
— plus the 9 report selectors `RPT_CENSUS/REDUCE/WINDOW/LAUNCH/EFFIC/DECODE/CHANNEL/SECTOR`.

Clock arms: `SYSCLK_200/250/300`, `FSPI_400K/6M25/12M5`.

**Which arms have EVER been built and run?** From `arm=` declarations in transcripts
(`grep -rho "arm=[A-Z0-9_+]*" tools/logs/`) and in the 8 `.cap` files:

| arm combination | runs on record |
|---|---|
| `EXPORT_CAP+PROBE_STAMPED` | 6 |
| `EXPORT_CAP+WRITE_CAPTURE+PATTERN_LBA` | 3 |
| `EXPORT_CAP+WRITE_CAPTURE+PATTERN_LBA+ARM_AT_BUSY_RELEASE` | 3 |
| `CERT_EXPORT` | 2 |
| `EXPORT_CAP+MINIMAL` | 1 |
| `EXPORT_CAP` (alone) | 1 |

⛔ **Distinct arms exercised: 7** (`EXPORT_CAP`, `PROBE_STAMPED`, `WRITE_CAPTURE`, `PATTERN_LBA`,
`ARM_AT_BUSY_RELEASE`, `CERT_EXPORT`, `MINIMAL`).
⛔ **BUILT-BUT-UNRUN arms — no transcript anywhere carries them: `P62_PROBE`, `G9_COUNTER`,
`HARNESS_CONTINUITY`*, `WRONG_BASE`*, `PATTERN_AA`*, `ARM_AT_INIT_CLOCKS`*, `ARM_AT_BURST`,
`ARM_CS2`, `ARM_CS3`, `NO_WARMUP`*, `DUMP_EVENTS`, `COUNTER_ARM`, `EXPORT_ARM`, `PROBE_MBR`*,
and all nine `RPT_*` selectors.**

\* these names appear in log *prose* (a briefing echoed into a transcript) but never in an `arm=`
build declaration — e.g. `HARNESS_CONTINUITY` appears in 77 log files, `PATTERN_AA` in 1.
That is exactly the discovery-failure-as-a-zero hazard inverted: **prose mentions are not run
evidence, and I did not count them as such.** UNKNOWN → resolved to UNRUN only because the
`arm=` field (added in `66bfde5`/`67a7dcb`) is the authoritative build declaration and *no*
capture or transcript carries those tokens in it. ⚠ Caveat: the `arm=` declaration is recent, so
a run predating it would not be visible this way. Evidence that would settle it: a per-arm entry
in a run sheet. I did not find one.

### 1.4 Other multi-arm vehicles (arms enumerated, run-state UNKNOWN per-arm)

Only `SD_bus_capture` stamps its arm into the output. For every other vehicle the per-arm run
state is **UNKNOWN** — the transcript does not say which arm produced it. Arms found:

- `SD_init_tier_bisect`: `TIER_ALL`, `TIER_DEFAULTED`, `TIER_LEAN`, `TIER_SUITE`, `COG0_FIRST`,
  `ENTRY_MOUNT`, `SD_INCLUDE_MAILBOX_CHECK` — **4 `#error` mutual-exclusion rules**.
- `SD_prefix_single_probe`: `PAD_4..PAD_32`, `USE_FIXED_DRIVER`.
- `SD_edge_wedge_probe`: `BAD_PIN_PREFIX`, `FLOAT_BETWEEN`, `FLOAT_CS_HIGH`, `READ_ONLY`,
  `RECOVERY`, `SPEED_400K`.
- `SD_tx_phase_shmoo`: `RULE_ON`, `TX_HP5`, `TX_HS`, `TX_WYPIN_EARLY`, `SYSCLK_200`.
- `SD_hs_align_sweep`: `PIN_PREEDGE`, `REINIT`, `REVERSE`, `STD_SPEED`, `SYSCLK_200`.
- `SD_debug_mask_block_elision_probe`: `PROBE_ONE/TWO/THREE`, `DBG_CH_A/B` — vehicle unrun.
- `SD_speed_characterize`: `OVERSPEED_ARM`, `SD_INCLUDE_INSTRUMENT`.
- `SD_phase_sweep_test`: `SPI_43M`, `SPI_43M_HS`, `SYSCLK_350`.

⭐ **A generalisable gap:** the `arm=` build declaration that makes `SD_bus_capture`'s history
auditable exists in exactly one vehicle. Every other multi-arm vehicle's 165-log archive cannot
answer "which arm produced this."

---

## 2 · LAYER 2 — driver-side instrumentation

`src/micro_sd_fat32_fs.spin2`. Verified by running `tools/check_getter_reachability.sh`:
> `scope: 71 public getter(s) in the driver, 111 vehicle(s) searched` … `62 read by something, 9 unread.`

### 2.1 The gate tiers actually present

⚠ **`SD_INCLUDE_HEALTH` exists in the driver and is NOT in the `CLAUDE.md` flag table.** The tree
is the truth here; the CLAUDE.md table is a stale assertion about it. Confirmed at
`src/micro_sd_fat32_fs.spin2:3767` (`#ifdef SD_INCLUDE_HEALTH` guarding `getWriteDiag()`), and at
:3800, :3818, :3909, :3946, :3980, :4080, :4115.

### 2.2 The families the task named

| family | fields | getter(s) | gate | ever read? |
|---|---|---|---|---|
| `last_busy_*` — `last_busy_ms`, `_polls`, `_timed_out`, `_ticks` | `:1472-1483` | `debugGetLastBusyMs/Polls/TimedOut/Ticks/TicksMs` `:4347-4406` | `SD_INCLUDE_INSTRUMENT` (block ends `:4419`) | **YES** — `SD_diag_busy_profile.spin2` (7 runs), `SD_RT_crc_diag_tests.spin2` |
| `getLastInitProbe()` | writes `diag_init_miso_held/flush_extra/got_response` `:1545-1547` | `:3818` | `SD_INCLUDE_HEALTH` | **YES** — 4 callers |
| CRC counters `diag_crc_matches/mismatches/retries` | `:1535-1548` | `getCRCMatchCount/MismatchCount/RetryCount` `:4115-4130` | `SD_INCLUDE_HEALTH` | **YES** — 3/11/9 callers |
| CRC last-values | — | `getLastReceivedCRC/CalculatedCRC/SentCRC` `:4090-4106` | `SD_INCLUDE_DEBUG` | **YES** |
| `compiledFeatures()` | `:1767` | itself | **core** | **YES** — 2 callers |
| rxTimeout / stall | `diag_rx_timeouts :1549`, `diag_rx_stall_ops :1580`, `diag_rx_stall_seq :1583`, `diag_stall1_sck_in/sck_z/miso_z :1596-1598` | `getRxTimeoutCount :4140`, `getRxStallOps :4155`, `getRxStallSeq :4179`, `getRxStall1Pins :4197` | HEALTH (timeout) / DEBUG (stall detail) | **YES** — `SD_init_tier_bisect`, `SD_RT_recovery_tests` |
| write-refusal floor `diag_write_refused_sector/count` | `:1188-1189` | `debugGetWriteRefusedSector/Count` | INSTRUMENT | **YES** — `SD_RT_guard_limb_tests`, `SD_RT_v180_contract_tests` |

### 2.3 ⛔ NINE GETTERS UNREAD BY ANYTHING, EVER — the BUILT-BUT-UNRUN set

Verbatim from `check_getter_reachability.sh`:

```
UNREAD  debugGetEffectiveSampleMode        no caller anywhere in the tree
UNREAD  debugGetTxWypinEarly               no caller anywhere in the tree
UNREAD  getLastCMD18CMD13Error             no caller anywhere in the tree
UNREAD  getLastCMD25DataResponse           no caller anywhere in the tree
UNREAD  getLastCMD25FailPath               no caller anywhere in the tree
UNREAD  getLastCMD25R1                     no caller anywhere in the tree
UNREAD  getLastCMD25Sector                 no caller anywhere in the tree
UNREAD  getLastCMD25SectorsWritten         no caller anywhere in the tree
UNREAD  getTestReadCallCount               no caller anywhere in the tree
```

⭐ **The whole `last_cmd25_*` family is written on every multi-block write and read by nobody.**
This corroborates `DOCs/Plans/PUNCH-LIST.md:280-286` — **a punch-list claim I re-derived and
found TRUE**, which is worth saying explicitly given rule 2 of the briefing.

⭐ **This is the "assumes exists / cannot fail" trap already realised.** The script says it itself:
*"An acceptance criterion whose instrument has no caller cannot fail, and a check that cannot
fail has verified nothing."* Any run sheet pre-registering a CMD25 fail-path reading today would
be pre-registering a reading nothing produces.

### 2.4 Ungated writes, gated readers — verified, not trusted

I ran `./check_instrumentation.sh --no-build`: **14 findings**, matching `PUNCH-LIST.md:253`'s
count exactly, and naming the same variables (`cmd12_capture_len`, `last_cmd12_busy`,
`last_cmd13_error`, `last_cmd13_r1`, `last_cmd18_r1`, `last_cmd18_sread`, `last_cmd18_token`,
`last_cmd23_r1`, `last_cmd23_verify`, `last_cmd25_r1`, `last_cmd25_sector`, `last_cmd25_stop`,
`last_cmd25_written`, `ocr_value`). Rules 3 and 5 report `None`. Rule 4 (size delta) reports
`SKIPPED (--no-build). The gate is unproven in this run.` — an honest self-report of an
unmeasured limb, which is the right shape.

---

## 3 · LAYER 3 — host-side analysis tooling

### 3.1 Python — I RAN every suite. Actual output:

| tool | purpose (docstring line 1) | suite | result **as run by me today** |
|---|---|---|---|
| `tools/cap_decode.py` (962 L) | Decode a `.cap` bus capture into SPI bytes and SD protocol frames | `test_cap_decode.py` | **40 passed, 0 failed** |
| `tools/cap_extract.py` (364 L) | Extract verified `.cap` captures from a PNut-Term transcript | `test_cap_extract.py` | **15 passed, 0 failed** |
| `tools/cap_measure.py` (1924 L) | The twenty-six edge measurements over a decoded `.cap` | `test_cap_measure.py` | **111 passed, 0 failed** |
| `tools/cap_synth.py` (885 L) | Synthesize a `.cap` for a known, parameterised SPI transaction | `test_cap_synth.py` | **34 passed, 0 failed** |
| `tools/cap_shakeout.py` (163 L) | Drive the decoder over REAL captures and judge what it reconstructs | `test_cap_shakeout.py` | **15 passed, 0 failed** |
| `tools/cap_attribute.py` (160 L) | Where a transaction's time actually goes, named per phase | `test_cap_attribute.py` | **6 passed, 0 failed — but `SKIP  real-capture checks (archive not present)`** ⚠ PARTIAL |
| `tools/derive_test_counts.py` | Count the regression suite's tests from SOURCE, not a document | `test_derive_test_counts.py` | **5 cases, 0 failures** |
| `tools/find_singleton_diamonds.py` | Compute which top-level files reach the driver TWICE | `test_find_singleton_diamonds.py` | **7 cases, 0 failures** |
| `tools/reconcile_test_counts.py` | Turn a GREEN sweep transcript into corrected README rows | `test_reconcile_test_counts.py` | **6 cases, 0 failures** |
| — (tests the driver's CRC routine) | — | `test_cmd_crc.py` | **49 passed, 0 failed** |
| — | — | ⭐ `test_cmd_crc_limbs.py` | **`6 of 6 negative limbs went red as intended.`** |
| `tools/spi_clock_plan.py` | What SPI rate the driver can reach at a given P2 sysclk | **none** | ⛔ NO SUITE |
| `tools/bootstrap_card_records.py` | Write the card records the census made writable | **none** | ⛔ NO SUITE |
| `diagnostic-tests/cert_cap_export.py` | Certify the P2 `.cap` EXPORTER against a host reference producer — no hardware | **none** (it *is* a certifier) | ⛔ NO SUITE OF ITS OWN |

⭐ **`test_cmd_crc_limbs.py` is the only suite in the tree that exists solely to drive negative
limbs red, and it does.** That is what BUILT-AND-CERTIFIED looks like. It is one file out of
eleven.

⚠ **`cap_attribute.py` is PARTIAL-OR-BLOCKED**: its suite's real-capture limb self-skips
(`SKIP  real-capture checks (archive not present)`), so the newest analysis tool (added
`87aad7e`, 2026-09-05) has been exercised only against synthetic input. What blocks it: the
capture archive path it expects is not present in this checkout. The 8 real captures live in
`TEMP-NO-COMMIT/`, which is untracked.

### 3.2 Shell tooling (non-gate)

`run_test.sh` (THE build command), `run_regression.sh`, `run_spi_sweep.sh`, `run_stall_rate.sh`
(unattended overnight stall-rate harness), `run_prefix_single_sweep.sh`, `make_code_probe.sh`,
`make_layout_probe.sh`, `harvest_catalog.sh`, `build_card_state.sh`, `baton_flip.sh`,
`lib_timeout.sh`. **None has a test suite.** Run-state: all except the `make_*_probe.sh` pair
have produced logs in `tools/logs/`; the `make_*` pair's output is a generated driver, so their
run-state is **UNKNOWN** from the tree.

---

## 4 · LAYER 4 — THE GATES

### 4.1 The nine capture gates G1–G9

Definitions at `diagnostic-tests/SD_bus_capture.spin2:438-461`; enum `GATE_G1..G9` at `:1677-1685`.

**I extracted the `gates=` line from all 8 `.cap` files.** This is the strongest single table in
this report because it is the instrument's own verdict, not a document's:

| capture | arm | gates |
|---|---|---|
| `260831-222538` | `CERT_EXPORT` | G1:NA G2:NA G3:NA G4:NA G5:NA G6:NA G7:NA G8:NA G9:NA |
| `260831-223327` | `EXPORT_CAP+PROBE_STAMPED` | G1:**FAIL** G5:PASS G6:PASS, rest NA |
| `260831-231218` | `EXPORT_CAP+WRITE_CAPTURE+PATTERN_LBA` | G1:**FAIL** G5:PASS G6:PASS, rest NA |
| `260901-022958` | `EXPORT_CAP+PROBE_STAMPED` | G1:**PASS** G5:PASS G6:PASS, rest NA |
| `260901-023359` | `EXPORT_CAP+WRITE_CAPTURE+PATTERN_LBA` | G1:**NOTTESTED** G5:PASS G6:PASS, rest NA |
| `260901-192245` | `EXPORT_CAP+PROBE_STAMPED` | G1:**FAIL** G5:PASS G6:PASS, rest NA |
| `260901-192419` | `EXPORT_CAP+WRITE_CAPTURE+PATTERN_LBA` | G1:**NOTTESTED** G5:PASS G6:PASS, rest NA |
| `260903-223454` | `…+ARM_AT_BUSY_RELEASE` | G1:**FAIL** G5:**FAIL** G6:**NOTTESTED**, rest NA |

| gate | what it is | verdict |
|---|---|---|
| **G1** reproduce the known answer (4,736 SCK rises/sector read on P51) | `:438` | ⭐ **BUILT-AND-CERTIFIED** — the only gate observed to render PASS *and* FAIL on real captures. Both limbs measured, on silicon. |
| **G2** stub transparency, `-D HARNESS_CONTINUITY`, no card seated, all four stubs + negative control on P54 | `:440-443` | ⛔ **BUILT-BUT-UNRUN.** NA on all 8 captures; no `arm=` carries `HARNESS_CONTINUITY`. The file says at `:5591` this arm is the only one that can reach G2. |
| **G3** mirror == direct | `:444-452` | **RETIRED — no software form.** Closed outside the instrument by arithmetic. Correctly reports NA everywhere. Not a gap. |
| **G4** wrong base must FAIL, `-D WRONG_BASE` | `:453` | ⛔ **BUILT-BUT-UNRUN.** This is the negative-limb gate for the capture path itself. NA on all 8. |
| **G5** decode round-trip | `:454-455` | **RUN, BOTH LIMBS SEEN** — PASS on six captures, FAIL on `260903-223454`. Effectively certified. |
| **G6** XCONT chain seamlessness | `:456-457` | **RUN** — PASS ×6, NOTTESTED ×1. No FAIL ever observed → negative limb UNMEASURED. |
| **G7** mid-chain `SETXFRQ` | `:458-460` | ⛔ **NOT BUILT.** The source says so verbatim: *"`*** NOT BUILT. ***` … the design registers it as most likely to fail."* PARTIAL-OR-BLOCKED. |
| **G8** four-stub loading | `:461` | **NOT A SOFTWARE GATE** — a bench comparison. Out of scope for the tree; run-state UNKNOWN. |
| **G9** landing-pad neighbour, `-D G9_COUNTER` | `:462` | ⛔ **BUILT-BUT-UNRUN.** The source states it at `:1023-1024`: *"Caught before G9 ever ran on silicon — no log carries a G9 verdict."* Confirmed: `G9_COUNTER` appears in zero transcripts. |

⛔ **G1 HAS NEVER RENDERED A VERDICT ON THE WRITE ARM.** Source, `:1623-1626`:
> *"THE CONSEQUENCE: G1 HAS NEVER RENDERED A VERDICT ON THE WRITE ARM, on any run, ever."*
The capture ledger confirms it independently — every `WRITE_CAPTURE` capture shows
`G1:NOTTESTED` or `G1:FAIL`, never PASS. Tree agrees with the comment; both cited.

**STANDING vs ONE-SHOT for G1–G9:** G1, G5, G6 are STANDING (evaluated on every capture arm).
G2, G4, G9 are ONE-SHOT arms requiring a dedicated build (and no build has ever been made).
G3 retired, G7 not built, G8 external.

⭐ **LIVE CONTROL:** only G2 and G9 are *designed* with an explicit negative control
(G2's "negative control on P54" `:442`; G9's `G9_CONTROL = PAD_CS + 3` with
`CONTROL_EXPECT_MAX = 2` at `:1021-1025`). **Both are unrun.** So the two gates that carry a live
control are exactly the two that have never executed.

### 4.2 The 19 `check_*.sh` static gates — I ran 17 of them

| script | purpose | standing? | live control? | rc + verdict, run today |
|---|---|---|---|---|
| `check_card_labels.sh` | every card record's label reference resolves | standing | none | 0 — "Every label reference resolves…" |
| `check_compiles.sh` | compile EVERY buildable target | standing | none | **NOT RUN** (builds; deferred as slow, not forbidden) |
| `check_debug_cap.sh` | DEBUG-data 16 KB cap | standing | none | **NOT RUN to completion** — it compiles; I aborted it (see DEVIATIONS) |
| `check_doc_api.sh` | documented method calls the driver does not provide | standing | none | 0 — clean; *15 calls skipped, receiver not bound* ⚠ |
| `check_doc_claims.sh` | documented output the code does not produce | standing | none | 0 — clean |
| `check_doc_counts.sh` | documented counts drifted from reality | standing | none | 0 — **"2 drifted count(s)"** in `DOCs/SD-CARD-UTILITIES.md` (advisory, rc 0) |
| `check_doc_version.sh` | version constant vs CHANGELOG vs printable string | standing | none | 0 — consistent at **1.8.0** |
| `check_end_session.sh` | a diagnostic whose `END_SESSION` is unreachable | standing | none | 0 |
| `check_error_handling.sh` | fallible calls whose status is thrown away | standing | none | 0 — 5 sites exempted by explicit comment |
| `check_gate_tiers.sh` | TIER INVERSION: field read at one tier, written at another | standing | ⭐ **YES** — *"discriminates: 218 field(s) …"* | 0 — clean |
| `check_getter_reachability.sh` | is every public getter readable by something | standing | none | 0 — **62 read / 9 unread** |
| `check_instrumentation.sh` | testability code living in production | standing | ⭐ **YES** — `discriminates` + a two-SHA both-limbs proof recorded at `PUNCH-LIST.md:268-271` (18 at `d2d8d4b`, 14 at HEAD) | **14 findings** (advisory) |
| `check_measurement_coverage.sh` | which pre-registered rows the on-disk captures already answer | standing | ⭐ partial — **refuses rather than reporting zero** when no caps are found (`:41-46`: *"Discovering nothing is not the same as nothing being measured."*) | 0 — see §5 |
| `check_plan_progress.sh` | crossings since the plan last advanced | standing | ⭐ **YES** — executable `SELFTEST_BODY` at `check_plan_progress.sh:68-69` | **rc 1 — "OFF PLAN for 15 crossings"** (limit 2) |
| `check_punch_list.sh` | make the punch list countable and say what it means | standing | none | 0 |
| `check_record_coherence.sh` | records claiming OPEN when the tree says closed | standing | none | 0 — **9 item(s) to confirm** (advisory) |
| `check_shipped_tiers.sh` | shipped programs declare only shippable flags | standing | ⭐ **YES** — *"discriminates: 7 program(s) with 19 declaration(s)"* | 0 — clean |
| `check_single_driver.sh` | prove the binary contains exactly ONE driver | standing | none, and it says so: *"this proves the merge HAPPENED, not that it is guaranteed"* | 0 |
| `check_style.sh` | `.spin2` sources vs the central authoring guide | standing | none | 0 |

⛔ **15 of 19 static gates have no live control and no self-test.** `grep -c -i "selftest|self-test|live control|negative control|canary"` returns 0 for all but `check_plan_progress.sh`; the
other three earn their control by printing a **discrimination count** (how many candidates were
examined and passed), which is the weaker but real form — it prevents a discovery failure from
rendering as a clean pass.

⭐ **The exemplar to generalise:** `check_measurement_coverage.sh:41-46` **exits 1 and refuses**
when it discovers no captures, rather than reporting "0 rows outstanding." That is the project's
own rule implemented in code, in exactly one script. `check_gate_tiers.sh`,
`check_shipped_tiers.sh` and `check_instrumentation.sh` implement its sibling (print the
denominator). The other 15 could report a clean pass on an empty scan and nobody would know.

⚠ **A concrete instance of the risk in `check_doc_api.sh`:** it reported clean *and*
"15 call(s) skipped — receiver not bound to an object under src/". Fifteen documented calls were
not checked, and the headline is still green.

---

## 5 · THE 26 PRE-REGISTERED ROWS — measured, not assumed

I ran `./check_measurement_coverage.sh` over the 8 captures in `TEMP-NO-COMMIT/`:

> **23 of 26** pre-registered rows are answered by captures already on disk.
> 3 carry a DEPARTURE and want reading, not re-running: **R6 R10 R12**
> **VERDICT: 3 row(s) have never been answered by any capture.**

| never answered | the tool's own note |
|---|---|
| **R7** | "a digital capture records a level, never an impedance" — ⛔ needs a **different modality**, not another run |
| **R8** | "no seam marker channel is declared in this capture's chanmap" — ⛔ needs an **instrument change** (a chanmap field) |
| **W13** | "no write transaction in this capture; if the arm is ARM_AT_BUSY_RELEASE the window opened AFTER the write's CS rise" — needs a **re-armed run** |

Departures currently outstanding: **R6 (1051), R10 (12), R12 (1092)**, plus **W4 = False against
"registered: exactly true"** and **W5 INCONCLUSIVE** ("the limb that could…").

⭐ **W10 and W11 do not exist as capture rows and never will.** `tools/cap_measure.py:505,513`
declare them `EXCLUDED` — *"W10 and W11 — the busy onset and the programming…"* (`:7`), moved to
**driver-side counters** (`last_busy_ticks`, `:1483`). Anything that asks the capture instrument
for W10/W11 is asking the wrong instrument. `cap_measure.py:1333` records this as precedent.

---

## 6 · ⭐ IDENTIFIERS A DOCUMENT ASSUMES EXIST BUT WHICH ARE NOT IN THE TREE

Method: harvested every `-D <FLAG>` token from `DOCs/Plans/*.md` and `DOCs/Analysis/*.md`
(83 distinct), then grepped every `.spin2` in `src/` and `diagnostic-tests/` for each. **Eight
fail the rule.** Ranked by how live the citing document is:

| identifier | cited at | verdict |
|---|---|---|
| ⛔ **`DUP_CAND0`** | `DOCs/Plans/PUNCH-LIST.md:3560` — *"`-D NO_WARMUP` and `-D DUP_CAND0` are **built** to confirm rather than assume"* | **DOES NOT EXIST.** `grep -rn "DUP_CAND" --include=*.spin2` → nothing. `NO_WARMUP` **does** exist (`SD_bus_capture`). ⭐ **This is the live punch list asserting a capability is BUILT when half of it is not.** |
| ⛔ **`RT_NO_HEARTBEAT`** | `SOCKET-SHMOO-RUN-NOTES.md:27989` — *"`-D RT_NO_HEARTBEAT` **exists** as the fallback"*, repeated `:28092` | **DOES NOT EXIST.** No `RT_NO_HEARTBEAT` anywhere. The real mechanism is the CON `HEARTBEAT_PIN = -1` at `src/regression-tests/isp_rt_utilities.spin2:71`, already disabled — **not** a `-D` flag. A bench asked to "substitute the build" could not have. |
| ⛔ **`SD_INIT_QUIESCE`** | `SOCKET-SHMOO-RUN-BRIEF.md:1534-1535` — two literal `./run_test.sh … -D SD_INIT_QUIESCE` command lines | **DOES NOT EXIST.** `grep -rn QUIESCE --include=*.spin2` → nothing. A run brief carrying an uncompilable command. |
| `SCK_JUMPER`, `BLOCKS_64`, `SKIP_NONE`, `SKIP_SMALL`, `VERBOSE` | `FOUR-MIRROR-CAPTURE-DESIGN.md:1505`, `SOCKET-SHMOO-RUN-NOTES.md:13050,13051,15901,16010,18705` | **DO NOT EXIST** — but all sit in historical run-notes describing retired arms/rigs. Lower severity; note only. |

⚠ The two `EXCLUDED` capture rows **W10/W11** (§5) are the same failure caught early and handled
correctly — worth holding up as the model.

---

## 7 · UNKNOWNS, and what would settle each

1. **Per-arm run history for every vehicle except `SD_bus_capture`.** UNKNOWN. Settled by: the
   `arm=` build declaration (already built once, in `66bfde5`/`67a7dcb`) generalised to the other
   multi-arm vehicles, or a per-run run-sheet entry.
2. **Whether `SD_bus_capture` arms were run BEFORE the `arm=` field existed.** UNKNOWN. Settled
   by: a dated run sheet listing the build flags per crossing. I found none.
3. **`check_debug_cap.sh` and `check_compiles.sh` current state.** UNKNOWN — both compile, and I
   stopped short of a full build sweep. Settled by running them.
4. **G8 (four-stub loading).** UNKNOWN — it is a bench comparison and leaves no tree artefact.
5. **Whether the 5 unrun vehicles were deliberately retired or simply never reached.** UNKNOWN
   for four of the five; `SD_macca_diagnostic_v3` is plausibly superseded by v4 (which ran).
   Settled by: a disposition line in each file's header.

---

## 8 · THE AXIS I AM NOT DRAWING

Everything above measures **existence and execution**. It does not measure **agreement between
two independent instruments**. Every driver-side counter is read by the same code that writes it,
and every capture row is decoded by the one decoder we have. The only cross-instrument check in
the tree is `cert_cap_export.py` (P2 exporter vs a host reference producer) and
`cap_shakeout.py` (decoder vs real captures) — and `cert_cap_export.py` has no suite of its own.
**Nothing in the tree cross-checks a driver-side counter against a bus capture of the same event**
— e.g. `last_busy_ticks` (W10/W11's replacement) against W13's CS-rise-to-release measurement.
That is the axis that would turn "the instrument runs" into "the instrument is right."
