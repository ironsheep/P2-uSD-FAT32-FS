# A4 — Q7 BENCH RUNS: what has ACTUALLY been measured

Read-only survey, HEAD `d5c0a43`. Every claim cited `path:line`.

---

## 0. HEADLINE

**The measurement bank is larger than the roster believes, and the two documents that are
supposed to say what is banked are both stale in the same direction — they understate it.**

- `DOCs/Research/BENCH-CERTIFICATION-RECORD.md:11` — *"Last updated 2026-09-01."* It says
  *"Buffer guard: `guard=intact` on all five captures held"* (`:33`). **Eight `.cap` files are on
  disk.** Three captures taken since (the de-gated pair and the busy-release capture) are absent
  from the certification table, **and one of them carries a `G5:FAIL` that the record's
  "G5 PASS, four for four" (`:27`) does not cover.**
- `DOCs/Plans/V1.8.0-RELEASE-ITEMISATION.md:344` — *"B1 partial, B4 partial, B5/B6/B7/B8 unrun."*
  **B5 ran in full on 2026-09-06 (round 77) and #136 is recorded closed**
  (`DOCs/Plans/ROUND-16-RUN-SHEET.md:7367` *"«#136» CLOSED"*); B1.1 ran and #132 closed
  (`:7345`); B6's reachable half ran (round 78). Same doc `:374` still says #132
  *"needs a card that negotiates above 25 MHz"* — the premise the drift findings already
  falsified (`DOCs/Analysis/PLAN-TASK-DRIFT-FINDINGS-2026-09-06.md:24`).

**Counts:** 26 registered edge rows — **19 MEASURED**, **1 MEASURED-BUT-A-FLOOR** (W12),
**2 NOT-MEASURABLE-BY-CONSTRUCTION** (R7, R8), **1 NO-DATA-BY-CONSTRUCTION** (W13),
**2 EXCLUDED-BY-DESIGN to a driver-side counter** (W10, W11), **1 UNKNOWN** (see §2 note on the
26 vs 27 arithmetic). Campaign rows: **B1.1, B2 (partial), B3 (partial), B4 (partial), B5
MEASURED; B6 half MEASURED / half unreachable; B7, B8 PRE-REGISTERED-BUT-UNRUN.**

---

## 1. THE MEASUREMENT INVENTORY — read arm (R1..R15)

Values from `DOCs/Research/SD-EDGE-MEASUREMENT-RECORD.md:107-123` (v2 pair) and `:168-191`
(v1 repeatability pair). Artifacts: read `SD_bus_capture_260901-022958.0.cap`, write
`SD_bus_capture_260901-023359.0.cap` (record `:16`).

| row | measures | value | artifact | status |
|---|---|---|---|---|
| R1 | CS-fall → first SCK rise | 1 177 samples (v1 1 193; de-gated −16) | v2 read cap | MEASURED (first reading) |
| R2 | phase cell 1, MOSI/`P_SYNC_TX` | 6.000 samples | v2 read cap | MEASURED (first reading) |
| R3 | phase cell 2, MISO/`P_SYNC_RX` | 12 samples | v2 read cap | MEASURED (first reading) |
| R4 | poll-loop inter-byte gap ratio | 18.500 | v2 read cap | MEASURED, as registered (8.65–34.6) |
| R5 | token → first burst clock | 1 800 samples | v2 read cap | MEASURED (first reading) |
| R6 | last poll clock → first burst clock | 1 785 instrumented / **1 051 de-gated** | v2 read cap; de-gated `260901-192245` | MEASURED — **DEPARTURE, still over band 200–600 after de-gating** (`:253`) |
| R7 | MISO float window | — | — | **NOT MEASURABLE BY CONSTRUCTION** — *"a digital capture records a level, never an impedance"* (`tools/cap_measure.py:266`) |
| R8 | SCK enable → first burst clock | — | — | **NOT MEASURABLE BY CONSTRUCTION** — no wire signature; needs a marker channel (`cap_measure.py:277-285`) |
| R9 | burst index in bits | 0 | v2 read cap | MEASURED, as registered |
| R10 | phase cell 3, MISO/streamer | 12 (bins 11/12/13, n 2 049) | v2 read cap | MEASURED — **DEPARTURE against the ARCHIVE prior only; explained** (`:209-238`) |
| R11 | burst exit skew | 1 sample (v1: 3) | v2 read cap | MEASURED, as registered (at least 1) |
| R12 | post-burst window | 2 044 instrumented / **1 092 de-gated** | v2 read cap; de-gated pair | MEASURED — **DEPARTURE, still over band 320–960** |
| R13 | MISO smart-pin rebuild strays | 0 | v2 read cap | MEASURED, as registered |
| R14 | clocks after block | 16 | v2 read cap | MEASURED, as registered (at least 8) |
| R15 | CS rise → next CS fall | 4 344 samples | v2 read cap | MEASURED (first reading) |

## 1b. Write arm (W1..W13)

| row | measures | value | artifact | status |
|---|---|---|---|---|
| W1 | CS-fall → first SCK rise, write | 1 165 samples | v2 write cap | MEASURED |
| W2 | phase, command frame | 12.000 samples | v2 write cap | MEASURED |
| W3 | phase cell (write cmd MISO) | 6.000 samples | v2 write cap | MEASURED |
| W4 | MOSI low across teardown? | **False** (high 3 036 / 3 339 samples, one transition) | v2 + v1 write caps | MEASURED — **DEPARTURE; registered expectation itself is wrong** (`:287-324`) |
| W5 | bit slip | 0 | v2 write cap | MEASURED, as registered |
| W6 | phase cell 4, MOSI/streamer | 10 samples, **zero spread**, n 2 048 | v2 write cap | MEASURED (first reading) |
| W7 | launch margin sign | 4 samples | v2 write cap | MEASURED (first reading) |
| W8 | gap before data-CRC | 9 191 samples | v2 write cap | MEASURED (first reading) |
| W9 | data-response token | 5 | v2 write cap | MEASURED, as registered |
| W10 | programming time | — | — | **EXCLUDED BY DESIGN** → driver-side `GETCT` counter, task #148 (`:58`) |
| W11 | programming time (card) | — | — | **EXCLUDED BY DESIGN**, same |
| W12 | clocks after CRC status token | ⚠ **"at least 504" — A FLOOR, NOT A COUNT** | v1 + v2 write caps; also **8** from round 78 logs | MEASURED-AS-FLOOR |
| W13 | last SCK rise → CS rise → next CS fall | — | all three write caps + busy-release cap | **NOT MEASURABLE BY ANY ARM WE HAVE** — interval straddles the busy period from both sides (`ROUND-16-RUN-SHEET.md:6670-6676`) |

⚠ **Arithmetic note (UNKNOWN):** the record calls these *"the twenty-six"* (`:42`) but R1–R15 +
W1–W13 is 28 rows, of which W10/W11 are excluded → 26. Consistent, but the document never says
so; recorded as a naming ambiguity, not a gap.

---

## 2. ⭐ FLOORS PRINTED AS VALUES — the audit Stephen asked for

**W12 is the known instance and it is now correctly labelled.** `tools/cap_measure.py:1298-1317`
emits `A FLOOR, NOT A COUNT` plus `truncated_by_capture_end` whenever `txn.envelope.cs_rise is
None`. Direction: the bound runs **upward** (true value ≥ printed). **The verdict survives** only
because W12 registers a lower bound (`at least 8`) — stated at `cap_measure.py:1305-1308` and
`SD-EDGE-MEASUREMENT-RECORD.md:144-150`.

**I looked for others. The other four lower-bound rows are R11, R14, W5 and W12's sanity floors.**
- **R14** (`at least 8`, read 16) counts bytes after the payload and is the structurally similar
  row — *but it is not truncated*, because R15 requires `txn.envelope.cs_rise is not None`
  (`cap_measure.py:1052`) and R15 **returned a value (4 344)**, which proves the read envelope's
  CS rise IS in the artifact. ✅ Not a floor.
- **R11 / W5** are margins and slip counts, not interval counts to a CS edge. ✅ Not floors.
- ⚠ **One residual risk, flagged not asserted:** `m_R14` (`:1035-1047`) has **no truncation guard
  of its own**. It happens to be safe on every capture we hold only because those read envelopes
  close. A read capture that ended with CS asserted would print a floor as a count, silently.
  **That is the same defect class W12 had, still latent, in a different row.**
- ⭐ **A second, non-capture floor:** round 78's W12 reading of **8** is *also* a lower bound, and
  a **weaker** one than 504 — `SOCKET-SHMOO-RUN-NOTES.md:30322` *"That makes 8 a LOWER BOUND on
  clocks-after-token."* The record correctly says it *"confirms rather than advances"*
  (`SD-EDGE-MEASUREMENT-RECORD.md:71`).

---

## 3. THE `.cap` ARTIFACTS ON DISK — all eight, headers read from the files

All eight live in `TEMP-NO-COMMIT/` (untracked). **No `.cap` files exist anywhere else in the
tree.** All eight: `driver=1.8.0`, `samples=229376`, `guard=intact`, `host_tree_clean=no`,
`chanmap=b2=MISO,b3=MOSI,b4=CS,b5=SCK`, **and none carries a compiled-feature-set field.**

| file | arm | hp / spihz / sysclk | gates= (verbatim) | can answer | cannot |
|---|---|---|---|---|---|
| `260831-222538` | `CERT_EXPORT` | hp=0, spihz=0, sector=23130, `fixture=synthetic-lcg` | all `NA` | export-path certification only | no bus in it — zero edge rows |
| `260831-223327` | `EXPORT_CAP+PROBE_STAMPED` (v1 read) | 7 / 25 MHz / 350 | `G1:FAIL,G5:PASS,G6:PASS`, rest NA | R1–R15 (v1 repeatability limb) | W rows; G1 FAIL is the **repaired wrong-scoping**, not a bus fact (`BENCH-CERTIFICATION-RECORD.md:46`) |
| `260831-231218` | `EXPORT_CAP+WRITE_CAPTURE+PATTERN_LBA` (v1 write) | 7 / 25 / 350 | `G1:FAIL,G5:PASS,G6:PASS` | W1–W9, W12 (floor) | W13, R rows |
| **`260901-022958`** | `EXPORT_CAP+PROBE_STAMPED` (**v2 read, the headline**) | 7 / 25 / 350 | **`G1:PASS`**,`G5:PASS,G6:PASS` | all R rows | W rows |
| **`260901-023359`** | `EXPORT_CAP+WRITE_CAPTURE+PATTERN_LBA` (**v2 write**) | 7 / 25 / 350 | **`G1:NOTTESTED`**,`G5:PASS,G6:PASS` | W1–W9, W12 (floor) | W13 |
| `260901-192245` | `EXPORT_CAP+PROBE_STAMPED` (**de-gated read**) | 7 / 25 / 350 | `G1:FAIL,G5:PASS,G6:PASS` | R6/R12 de-gated deltas; the R2/R3/R10 phase-invariance check | — |
| `260901-192419` | `EXPORT_CAP+WRITE_CAPTURE+PATTERN_LBA` (**de-gated write**) | 7 / 25 / 350 | `G1:NOTTESTED,G5:PASS,G6:PASS` | W-side de-gated deltas (W12 reads 576 here — `ROUND-16-RUN-SHEET.md:6696`) | W13 |
| `260903-223454` | `…+ARM_AT_BUSY_RELEASE` | 7 / 25 / 350, `events=300` | ⛔ **`G1:FAIL,G5:FAIL,G6:NOTTESTED`** | the write **teardown** decode (CMD13 → R2 `$00 $00`) | **no framed transaction at all** — all 26 rows `no data` (`ROUND-16-RUN-SHEET.md:6659-6662`) |

### ⭐ "Has any capture been taken and NEVER measured?" — asked again

**No.** All eight have been consumed:
- The v1 and v2 pairs → `SD-EDGE-MEASUREMENT-RECORD.md` §2 and §2a.
- The de-gated pair (`192245`/`192419`) → §3's de-gating table (`:251-254`) and
  `tools/test_cap_attribute.py:78` uses `192245` as its real-file fixture.
- `260903-223454` → analysed host-side 2026-09-04 (`ROUND-16-RUN-SHEET.md:6653-6690`), which is
  what produced **both** the W13 structural finding **and** the W12 floor defect.
  ⚠ **But it is cited by no document under its filename** — I confirmed by grep that
  `260903-223454` appears nowhere in `DOCs/` or `tools/`. Its provenance is reconstructable only
  from its header. That is the documented convention (`:569` *"identify a capture by its
  `[[CAP-H]]` fields … never by filename"`), so it is compliant — but it made this audit's
  "was it ever measured?" question expensive to answer, and it will make the next one expensive
  too.

### ⛔ The captures that DO NOT exist
- **Round 56 (2026-09-03):** the busy-release arm ran, `stage=5`, on-chip capture good — **export
  died at 886/2390 records, no `.cap`** (`SOCKET-SHMOO-RUN-NOTES.md:27775`).
- **Round 78 (crossing 27):** ⛔ **`-D EXPORT_CAP` failed twice, two different failure points,
  no `.cap`** (`:30337-30345`). The W12=8 reading exists **only in a bench log**, not in an
  artifact anyone can re-measure. `cap_extract` refused both, correctly.
- **Round 77 (B5):** seven builds, **zero `.cap` files** — the entire B5 harvest is log-only.

---

## 4. BENCH RUNS THAT ACTUALLY HAPPENED

`tools/logs/` holds 8 910 files. Campaign-window log counts by day (from filenames):
**0901: 75 · 0902: 3 · 0903: 107 · 0904: 42 · 0905: 73 · 0906: 0.**

⚠ **DISCREPANCY, recorded not resolved:** the run sheet dates crossings 25/26/27 *"2026-09-06"*
(`ROUND-16-RUN-SHEET.md:7346,7365,7395`) but their logs are stamped `260905-19xx/20xx`, and
round 78's own rig section quotes identify times `20:01:24Z` / `20:07:16Z`
(`SOCKET-SHMOO-RUN-NOTES.md:30395`) matching `SD_bus_capture_260905-200050.log` and
`SD_card_identify_260905-200717.log`. Round 68–71 headers meanwhile say `2026-09-05T18:03Z …
22:37Z`. **Either the log stamps are local and the hand-back stamps UTC, or the crossing dates are
wrong. Nothing in the tree settles it. UNKNOWN.**

Rounds 68–78 (session 145, crossings 17–27), banked vs not:

| round | plan item | banked result? |
|---|---|---|
| 74 (x23) | tx pad sweep | ⛔ **nothing** — hang at pad=3, twice; later shown **not reproducible** and the confound named as rig state (`:30113`) |
| 75 (x24) | B1.1 run 1 | ⚠ partial — RUN 1 data, control never ran, **card wedged `-8`**; its axis verdict was later **withdrawn** (`:30146`) |
| 76 (x25) | «#132» B1.1 | ⭐ **BANKED** — teeth `4 9 14 19 24 29` at hp=5, safe centre pad 6, shipped pad 4 **on a tooth**, rule relocates 4→6, all 29 pads clean with `RULE_ON`; tooth set **hp-indexed not rate-indexed** |
| 77 (x26) | «#136» B5 | ⭐⭐ **BANKED, and the biggest unconsumed block** — both axes; `R1` sysclk-constant; `t_entry = 1_056 + hp`; `t_exit = 1_134 + 4·hp`; **hp=6 measured for the first time** |
| 78 (x27) | «#137» B6 (reachable half) | ⚠ **partial** — W12 = 8 (a weaker floor, confirms only); ⭐ **new**: the complete write teardown decoded end to end; ⛔ no `.cap`, `EXPORT_CAP` broken |

⛔ **Loader reliability, measured and pooled by the bench itself: `8 of 83 = 10%`**
(`:30390`). That is a rig-health measurement nobody has consumed into a document.

---

## 5. CERTIFICATION STATE — verified against the headers, not the prose

`DOCs/Research/BENCH-CERTIFICATION-RECORD.md` §1, checked row by row against `gates=` in the files:

| gate | record says | header check | verdict |
|---|---|---|---|
| G1 | PASS read / NOTTESTED write, citing `022958` and `023359` | `G1:PASS` and `G1:NOTTESTED` ✅ | **CONFIRMED** |
| G2, G3, G4, G7, G8, G9 | not run | every capture shows `NA` ✅ | **CONFIRMED** |
| G5 | ✅ *"PASS, four for four"* on the four named captures | those four are `G5:PASS` ✅ — **but `260903-223454` is `G5:FAIL`** | **CONFIRMED as scoped; the record's scope is now stale.** The FAIL is explained as inapplicable-by-construction (`:30356-30360`), *and that explanation lives only in the run notes, not in the certification record.* |
| G6 | ✅ *"PASS, four for four"* | those four `G6:PASS`; `260903-223454` is `G6:NOTTESTED` | **CONFIRMED as scoped, scope stale** |
| guard | *"intact on all five captures held"* | intact on **all eight** ✅ | claim true, count wrong |

⛔ **The record's own "NOT certified" list (`:137-147`) is intact and I could not falsify any row
of it:** G2/G3/G4/G7/G8/G9 as capture-time gates; `G1_EXPECTED_RISES` shown wrong by cross-check
(so ⛔ *"Do not compare anything against `G1_EXPECTED_RISES`"*, `:42`); **the rig against a
shippable driver build**; **which build produced a given capture** (confirmed — no such header
field in any of the eight); `debug()` emission throughput (task #145); the archived M1 prior.

⚠ **The certification record therefore certifies a rig that has since taken three more captures,
one of which fails a gate the record reports as four-for-four PASS.** Not wrong; **out of date,
in the direction that reads as more certified than it is.**

---

## 6. ⭐ PRE-REGISTRATIONS STILL OUTSTANDING — the commitments we owe

| # | pre-registration | where | state |
|---|---|---|---|
| 1 | **B7 / B7.1** — per-card M1, W11, R3, phase cells, CSD `PERM_/TMP_WRITE_PROTECT` *"never read on any card"*, `getLastInitProbe()` | `FOUR-WIRE-BUS-DECODER-SPRINT-PLAN.md:1045-1053` | ⛔ **UNRUN** |
| 2 | **B8 / B8.1 / B8.2 / B8.3** — CD/DAT3 mechanism proof, the R1=`$00` defect proof, and a **written detection repair plan** | `…SPRINT-PLAN.md:1104-1181` | ⛔ **UNRUN.** ⚠ And B8.2's fix already shipped ahead of it against a *forged* R1 — *"That is a substitution, not an equivalent"* (`V1.8.0-RELEASE-ITEMISATION.md:~415`) |
| 3 | **B6's unreachable half** — reselect during programming, the `-3` wedge | round 78 §4, `SOCKET-SHMOO-RUN-NOTES.md:30380` | ⛔ **no arm exists**; explicitly left open on «#137» |
| 4 | **W13** — needs a decision, not a run: an arm spanning a write's CS rise *and* the following CS fall, or the W10/W11 driver-counter treatment | `SD-EDGE-MEASUREMENT-RECORD.md:95-97` | ⛔ **OWED, undecided** |
| 5 | **The W4 discriminator fixture** — a stamp whose first payload byte has MSB set; one capture settles it | `:354-359`, task «#169» | ⛔ **UNBUILT.** ⚠ Standing caution: *"W4 must not be cited as support for the B4 handover hypothesis"* |
| 6 | **W4's re-registration** — its expectation and departure text are both wrong as written | `:558`, task «#140» | ⛔ **OWED** |
| 7 | **R6/R12 disposition for a reading OVER the band** — *"Nothing was pre-registered for a reading three times too slow"* | `:283-285`, `:555` | ⛔ **OWED, before the next run** |
| 8 | **The clean-build capture pair** — R2/R3/R10 on de-gated vs shipped, to decide whether the **shipped phase pad tables** were chosen on a build no user runs | `:508-510` | ⛔ **UNRUN, and it is the highest-stakes outstanding item on this list.** ⛔ If it comes back *affected*, *"re-run the sweeps clean" is not an available remedy* (`:512-524`) |
| 9 | **R7** (analogue pass) and **R8** (marker channel) | `:560` | B-campaign scope, unbuilt |
| 10 | **M1's ns-constant launch prediction** | round 77 §3, `:30260` | ⚠ **untested, NOT unmet** — no launch figure on that arm |
| 11 | **G2/G3/G4/G7/G8/G9** as capture-time gates; **#144** source-vs-mirror counters as a standing gate | cert record `:141`, `:74-76` | ⛔ architecturally blocked — `P62_PROBE` is build-exclusive with five capture arms |
| 12 | **Retire the archived M1 prior, or explain our 12** | `:554`, reserved at `ROUND-16-RUN-SHEET.md:2438` | ⛔ **Stephen's decision, still open** |
| 13 | **B7's negative limb** — *"clean decline has never been measured"* | `…SPRINT-PLAN.md` B7 prior row | ⛔ UNRUN |

---

## 7. ⭐ MEASUREMENTS WE HOLD THAT NO DOCUMENT HAS CONSUMED

1. ⭐⭐ **The entire B5 harvest (round 77).** `t_entry = 1_056 + hp`, `t_exit = 1_134 + 4·hp`,
   `R1` classified sysclk-constant, **hp=6 measured for the first time**, and axis B (f_spi
   25 MHz→399 kHz) drawn for the first time in project history. Grep for `1_056 + hp` returns
   **only** the run notes, the run sheet's crossing summary and the drift-findings memo
   (`DOCs/Analysis/PLAN-TASK-DRIFT-FINDINGS-2026-09-06.md:231`). ⛔ **It is in no research
   document, not in `SD-EDGE-MEASUREMENT-RECORD.md`, and not in the certification record.**
   ⭐ And it contains a **new driver finding**: `t_exit`'s `4·hp` has **no explicit term in
   source** (`ROUND-16-RUN-SHEET.md:7383`) — a handover cost nobody has explained.
2. ⭐ **Round 78's complete write teardown decode** — trailing byte → CS rise → `CMD13` →
   `R2 = $00 $00`. `SD-EDGE-MEASUREMENT-RECORD.md:88-93` records it as *"new evidence… even though
   it is neither W12 nor W13"*, **but it has been turned into no finding and no row.**
3. ⭐ **Round 76's failure-MODE difference** — identical teeth at hp=4, but `WRITE-FAIL` at
   25 MHz and `OTHER` at 43.75 MHz (`:30170`). The bench asked whether that distinguishes two
   failure paths (`:30185`); **unanswered.**
4. **The wedge-mechanism table** (`:30149-30157`) — four rows, consistent with "a sweep ending on
   a rejected write wedges the card", n=1 on the positive limb. Consumed nowhere as a punch item.
5. **Loader reliability, `8 of 83 = 10%` pooled over crossings 15–27** — measured, never banked.
6. **The de-gated pair's opposite-direction anomaly** — read down 8 SCK rises, write up 72, on the
   same de-gating (`SD-EDGE-MEASUREMENT-RECORD.md:269-272`). Recorded as open, n=1, **no owner**.
7. **`260903-223454`'s teardown content** beyond the W13/W12 findings it already produced.

---

## 8. WHAT WOULD SETTLE THE UNKNOWNS

- **Log timestamp timezone (§4):** one line in `tools/run_test.sh` showing whether the filename
  stamp is `date` or `date -u`. I did not read it; it is a two-minute check for the next agent.
- **W10/W11's driver-side `GETCT` counter (task #148):** I have no task-roster access. Whether
  that counter exists in `src/micro_sd_fat32_fs.spin2` today is **UNKNOWN** from this survey.
- **Whether the R6/R12 over-band disposition has been written** since 2026-09-06: **UNKNOWN**;
  the record still lists it open at `:555`.
