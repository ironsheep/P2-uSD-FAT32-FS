# A2 — TASK SYNC AUDIT (coverage questions 4 and 5)

**Agent A2. Read-only. HEAD `d5c0a43`.** Eight open tasks: `#137 #138 #139 #140 #144 #167 #169 #172`.
Method per BRIEFING: extract factual claims -> check against governing document then the tree ->
verdict per claim -> then the missing question (*premise already false / work already done?*) ->
whole-task classification.

## 0. HEADLINE

⭐⭐⭐ **`#138`'s continuity gate is falsified on the very card it names, and it is an ABORT gate.**
`#138` pre-registers *"$0000_0F14 reproduces M1 = 10.000 sysclks with ZERO spread ... if it does not
reproduce ... NO OTHER CARD'S NUMBER IN THIS RUN IS TRUSTWORTHY."* The measurement record's card is
`$0000_0F14` (`DOCs/Research/SD-EDGE-MEASUREMENT-RECORD.md:18`) and **three independent captures over
four days, three sessions and two fixtures all read 12 in three bins (11/12/13)**, never 10
(`:209-228`). The 10.000 came from a **different rig topology** — capture base 56, SCK through a
jumper mirror, MISO read directly (`DOCs/Analysis/M1-ARCHIVE-PRIMARY-EVIDENCE.md:19-46`) — and the
run sheet lists it as *"the lone outlier"* (`DOCs/Plans/ROUND-16-RUN-SHEET.md:5553-5554`). **Executed
as written, `#138` trips its own abort on card one and discards the entire session.** That is a
seating-count-scale loss and it is purely a task-text defect: the record already says the current-rig
continuity value is **12, bins 11/12/13**.

### Classification summary

| task | classification |
|---|---|
| `#137` | **ALREADY SATISFIED in the measurable half; PREMISE FALSE in the other** — close, carry W13 forward as a decision |
| `#138` | **STALE-BUT-VALID, with a FALSE ABORT GATE and a large already-built fraction** — must not run as written |
| `#139` | **NEEDS RE-DERIVATION** — two cells measured-against, one arm unauthorised, deliverable partly already authored |
| `#140` | **PARTLY ALREADY SATISFIED** — item (1)'s first half already done 2026-08-27; its two citations are both wrong |
| `#144` | **STALE-BUT-VALID; one quarter has a hardware-level premise the text mis-frames** |
| `#167` | ✅ **IN SYNC** — the only clean task of the eight |
| `#169` | ✅ **IN SYNC** — every claim verified, work genuinely not done |
| `#172` | **NEEDS RE-DERIVATION** — the exported text is the round-71 version; rounds 72, 73 and the 2026-09-06 reading pass supersede almost all of it |

**Counts: already-satisfied in whole or part 4 (`#137 #138 #140 #144`) · genuinely not-done and in
sync 2 (`#167 #169`) · needs re-derivation 2 (`#139 #172`) · tasks carrying at least one FALSE or
STALE factual claim 6 of 8 (all but `#167` and `#169`).**

---

# 1. `#137` — B6, CS framing and the wedge

| # | claim | verdict | evidence |
|---|---|---|---|
| 1.1 | "W12 ... WHICH THIS DRIVER HAS NEVER BEEN VERIFIED TO PROVIDE" | **FALSE** | `SD-EDGE-MEASUREMENT-RECORD.md:138` — `W12 | at least 504 clocks (a floor) | at least 8 | as registered`. Verified 2026-09-04. Reproduced across both pairs, delta 0 (`:191`). Round 78 re-measured it as 8, *weaker* (`:69-70`). |
| 1.2 | HARVEST includes R1, R14, R15, W1 | **ALREADY DONE, TWICE** | `:111` R1 = 1 177; `:122` R14 = 16 clocks, *as registered*; `:123` R15 = 4 344; `:127` W1 = 1 165. All reproduced on the v1 pair (`:170-186`). |
| 1.3 | HARVEST includes W13 (the reselect interval) | **TRUE — still unmeasured** | `:95` *"W13's disposition is UNCHANGED and still needs a decision, not a re-run."* |
| 1.4 | W13 is reachable by a capture | **FALSE for every arm we hold** | `:72-75` the busy-release arm *"opens after the write's CS rise has already happened, so it holds a poll fragment and a `CMD13`, and no write transaction at all"* — predicted two days ahead, then confirmed by round 78 (`:77-81`). |
| 1.5 | "-3 reproduces, confirmed twice" | **TRUE but the symptom is composite** | `MOUNT-BLOCKER-COG-DEPENDENCE.md:4b.1` — `E_BAD_RESPONSE` has **three distinct producers** at `micro_sd_fat32_fs.spin2:10620 / :10667 / :10746`. Quoting "-3 reproduces" as one signature is the retired-signature error one level up. |
| 1.6 | "HOLDING CS ASSERTED STILL RETURNS -3 -- that premise is ALREADY REFUTED" | **TRUE** | Corroborated in `PLAN-TASK-DRIFT-FINDINGS-2026-09-06.md:§10.4` and commit `b7e199d`'s message. |
| 1.7 | "the `keep_cs_on_busy_timeout` fork was REMOVED ... no flag to toggle here and none should be re-added" | **TRUE** | `git grep keep_cs_on_busy_timeout` returns nothing in the tree; §10.4 records the same. |

⭐ **Premise/done question:** the LOAD line asks for a capture *"spanning RESELECT DURING PROGRAMMING"*.
**No arm produces one** (§10.4, `b7e199d`). So the reselect half is **PREMISE FALSE — not merely
unrun, unbuildable.** The contrast half (*"ordinary read and write CS envelopes"*) is **already taken,
in duplicate**. Of the six named cells, five are measured and the sixth is unreachable.

**Classification: ALREADY SATISFIED / PREMISE FALSE.** Close it. What survives is one line for a new
roster: *W13 needs a DECISION — either a capture spanning a write's CS rise together with the
following CS fall, or the W10/W11 treatment of moving it to a driver-side counter* (`:95-98`).

---

# 2. `#138` — B7 / B7.1 card characterization

| # | claim | verdict | evidence |
|---|---|---|---|
| 2.1 | ⛔ "$0000_0F14 reproduces M1 = 10.000 sysclks with ZERO spread" (the abort gate) | **FALSE / STALE** | See §0. `SD-EDGE-MEASUREMENT-RECORD.md:218-222`: 12.031 (2026-08-28), 12 (2026-08-31), 12 (2026-09-01), all three bins. `:227` *"R10 is not evidence that anything moved — it IS the continuity result the gate was asking for."* |
| 2.2 | the four phase cells are to be harvested | **ALREADY DONE** on `$0000_0F14` | R2 = 6.000, R3 = 12, W3 = 6.000, W6 = 10 zero-spread (`:112,113,126,129`), each reproduced across the v1/v2 pairs with **delta 0** (`:173-181`). Cross-check R2 ≡ W3 passed (`§10.1` of the findings doc). |
| 2.3 | R3 R1-latency, M1 launch delay | **ALREADY DONE for this card** (R3, and M1 as R10); **UNKNOWN for the other four** | as above. Nothing in the tree carries these for the Lexar, SanDisk or `$0000_0E2F`. |
| 2.4 | "CSD PERM_WRITE_PROTECT and TMP_WRITE_PROTECT (p_buf[14] bits 5 and 4, NEVER READ ON ANY CARD)" | **the instrument EXISTS and already emits them** | `src/UTILS/SD_card_characterize.spin2:570` `csd_perm_write_protect := (csd_buf[14] >> 5) & 1`, `:573` `>> 4`, printed at `:718-719`. And `diagnostic-tests/SD_card_census.spin2:485` emits `perm_wp=%d tmp_wp=%d` **on the CATALOG-ROW**. Whether any *card* has been read is UNKNOWN from the tree (settled by the catalog rows / `tools/logs`, which are gitignored). |
| 2.5 | "getLastInitProbe(); and CRC retry and mismatch counters" to be harvested | **the census ALREADY CO-EMITS ALL OF IT** | `SD_card_census.spin2:490-493` — `op=probe miso_held=%d cmd0_resp=%d flush_extra=%d crc_std=%d/%d crc_hs=%d/%d crc_post=%d/%d`. That is `getLastInitProbe()` in full plus retry/mismatch in **three** regimes. |
| 2.6 | "Co-run the capability census on the same insertions so one seating yields both" | **ALREADY THE CENSUS'S DESIGN** | `SD_card_census.spin2:437` — one `CATALOG-CARD`, a capability row, a probe row, and two `CATALOG-ROW`s per range, all `instr=census`, from one seating. |
| 2.7 | "high-speed negotiation AND which of the four E_IO_ERROR stages fires" | **half built; the second half has an UNNAMED PRECONDITION** | `:484-488` emits `hs_ok/hs_err/hs_active/hs_traced/hs_hz`. But `:458-470`: ⛔ *"hs_active CANNOT IDENTIFY STAGE 4 ... the pair we wanted to key on ... can never occur ... the stage is recovered by the HARVESTER from the trace"* — so the stage answer requires a `-D SD_DBG_HSPEED` build **and** the harvester. `#138` does not say this, and a default-arm run would return `hs_traced=0` = UNKNOWN, not a stage. |
| 2.8 | "$0000_0E2F ... its on-disk state is the only evidence behind D1" | **STALE** | `PUNCH-LIST.md:3913-3940`: D1 *"stops being shape-determining ... D1 shrinks to 'can we improve -8 for wedges we did not witness' — worth answering, no longer blocking."* |
| 2.9 | B7.1 needs a `CW_NO_DATA_CRC` carrier the five-card set lacks | **TRUE** | `CW_NO_DATA_CRC` = `$04`, `micro_sd_fat32_fs.spin2:636`, set by `probeDataCrc` at init (`:11451`); the idle-filler arm is `SD_INCLUDE_TEST_HOOKS`-gated (`:4761`). |

⭐ **Premise/done question:** for the continuity card `$0000_0F14`, **the phase cells, R3 and M1 are
already measured in duplicate**, and the whole non-capture half of the harvest list (probe, CRC
counters, WP bits, high-speed, capabilities, warnings) is **already instrumented and co-emitted by one
census row per seating**. What is genuinely open is the **other four cards** and the **B7.1 write-CRC
arm** (which decides whether EXPERIMENT 3 is promoted or deleted — a real, undone decision).

**Classification: STALE-BUT-VALID, with a FALSE ABORT GATE.** ⛔ Do not run as written. Two mandatory
text repairs before it is executable: (a) re-register continuity as **12 sysclks, bins 11/12/13, n≈2 048
on `$0000_0F14`** with the reason (rig topology change) recorded; (b) name `-D SD_DBG_HSPEED` +
harvester as the precondition for the stage answer, or drop that cell to UNKNOWN honestly.

---

# 3. `#139` — B8/B8.1/B8.2/B8.3 detection

| # | claim | verdict | evidence |
|---|---|---|---|
| 3.1 | "the driver's existing detection is the sound kind: initCard() decides on whether CMD0 was answered, which is PROTOCOL not electrical" | **TRUE** | `DOCs/Reference/CARD-PRESENCE-DETECTION.md:35-44` — the spec prescribes **no** software-only method; *"The only approach available is behavioral."* |
| 3.2 | "the absence of that rule is what shipped the inverted v1.8.0 detection" | **TRUE** | `PUNCH-LIST.md:5933-5954` — *"`E_CARD_WEDGED` detection was INVERTED and is withdrawn"*; wedged-present read `1`, and returned `-8 E_NO_CARD`. |
| 3.3 | ⛔ "P_LOW_15K gives 0.76 V ... P_LOW_150K gives 2.48 V, cleanly HIGH" | **UNKNOWN, and there is measured counter-indication** | `P_LOW_150K` appears **nowhere** in the tree (`grep -rn P_LOW_150K src/ diagnostic-tests/` = 0). The nearest measurement is the **pull-mode sweep already run on both sockets**: `SOCKET-SHMOO-RUN-NOTES.md:8704-8709` — `P_HIGH_150K` read `0/32 -> 0/32`, i.e. the 150 K family **did not hold the line** at all, while `P_HIGH_15K` was the only mode that moved. Different pin (MISO not P60) and opposite polarity, so **not a refutation** — but the arithmetic in `#139` has no measured support and one adjacent measurement pointing the other way. ⭐ Settled by: the P2KB `P_LOW_*` symbol table, plus one sweep cell on P60. |
| 3.4 | "P_HIGH_150K is confirmed, symmetry is assumed not verified" | **TRUE** | `DOCs/Decisions/ARCHITECTURE-DECISIONS.md:841`, `CARD-PRESENCE-DETECTION.md:106`. ⚠ Both call it *"too weak"* / *"weak"*. |
| 3.5 | B8.1 is a new mechanism to characterize | **PARTLY ALREADY RUN AND ALREADY DISPOSED** | `SOCKET-SHMOO-RUN-NOTES.md:8690-8695` — extending the settle window and adding a post-flush arm reproducing `initCard()`'s sample point *"changed NOTHING on the Edge socket ... By the container's own framing, this closes it: D1 becomes a documented limitation."* And `PUNCH-LIST.md:3922-3924`: *"normalised to raw MISO, healthy / wedged / empty are identical on every field `getLastInitProbe()` captures, and `miso_held` reads `0` in all three."* |
| 3.6 | "B8.3 IS THE DELIVERABLE ... A WRITTEN REPAIR PLAN ... disposing of all four states" | **PARTLY ALREADY AUTHORED** | `PUNCH-LIST.md:3926-3936` already carries a chosen repair with its contract: *"Latch the abandonment at busy-timeout and consult it on later failure ... `-9`'s contract becomes 'a write was abandoned mid-program in this driver session and the card has not answered since' — narrow, provable, and structurally incapable of reproducing the v1.8.0 failure"*, plus its stated limits. That covers *present-but-not-answering*. The R1=`$00` ambiguity and *accidental removal* are **not** covered. |
| 3.7 | the R1=`$00` ambiguity is a code-read claim to be measured (B8.2) | **TRUE, and the doc-side reading is corroborated** | `CARD-PRESENCE-DETECTION.md:126-131` — *"cmd() returning 0 can be treated as 'timed out / no card' in the CMD0 context."* |
| 3.8 | ⭐ "THE WEDGE ARM NOW HAS A REPRODUCER: $0000_0E2F ... its write-wedge may be deliberately exercised" | ⛔ **PREMISE FALSE AS STATED, AND UNAUTHORISED** | The card is seated **read-only**; deliberately exercising a *write*-wedge requires a write. The deliberate-wedge run is recorded as **not commissioned**: `PLAN-TASK-DRIFT-FINDINGS-2026-09-06.md:§10.3(x)` — *"the run that would test it deliberately **wedges a card on purpose** — the bench declined to propose it and the container declined to commission it. **Stephen's call.**"* |
| 3.9 | "(D3, the warm cell, was CUT -- the startup wedge is closed)" | **TRUE** | `PUNCH-LIST.md:2534-2548` — #3240 root-caused and fixed 2026-08-19, unconditional CMD12 before CMD0. |

⭐ **Premise/done question:** B8.1's *"present vs empty is separable at init"* premise is **measured
against** on the Edge socket (3.5), B8.3's repair is **partly already written** (3.6), and the wedge
arm is **not authorised** (3.8). The genuinely open, cheap and unmeasured cell is **B8.2** — the
`SD_INCLUDE_TEST_HOOKS` arm forcing CMD0 to answer `$00`.

**Classification: NEEDS RE-DERIVATION.** The valuable residue is small and specific: B8.2, plus
extending the existing punch-list repair to cover the `$00` ambiguity and accidental removal.

---

# 4. `#140` — documentation pass two

| # | claim | verdict | evidence |
|---|---|---|---|
| 4.1 | "BENCH-CERTIFICATION-RECORD.md IS AUTHORED (commit cb7aabc)" | **TRUE** | `cb7aabc` "Two tasks named a certification record to append results to, and it had never been created"; file present, 161 lines, with a named `## 5. ⛔ NOT certified` section at `:137`. |
| 4.2 | "FOUR-MIRROR-CAPTURE-DESIGN.md section 15.11's GATE TABLE IS FILLED IN" | **TRUE** | `:2283-2301`: G1 ⚠ PASS(read)/NOT TESTED(write) with named captures; G5 and G6 ✅ four-for-four with four named captures; G2/G3/G4/G7/G8/G9 still ⛔ *"not yet run on this rig"*, with the plain-language caveat at `:2300-2301`. |
| 4.3 | "G1:PASS is recorded NARROWER than it looks ... that repair is open" | **TRUE** | `:2290` and `BENCH-CERTIFICATION-RECORD.md:37-42`. |
| 4.4 | (1) "BIT-CENTERING-RUN-BRIEF.md -- section 9's pre-registrations RE-REGISTERED against the new rig (they do NOT carry over)" | ⛔ **FALSE / ALREADY DONE** | `DOCs/Plans/BIT-CENTERING-RUN-BRIEF.md:318-323`: *"⚠ **Re-registered against the new rig (2026-08-27).** ... The readings themselves do not change: every row here predicts an *outcome* (a band, a shift in sysclks, a launch-delay direction), not a rig wiring detail, so **nothing below needed rewording**."* The re-registration happened **and reached the opposite conclusion** to the task's parenthetical. |
| 4.5 | (1) "section 4's instrument reference repointed at the reworked capture vehicle" | **ALREADY DONE** | `:150` — §4 is titled *"New instrument — `SD_bus_capture.spin2`, a streamer logic analyser"*, and §9 already refers to *"§4's note above"* for capture base 48. |
| 4.6 | "ROUND-16-RUN-SHEET.md:2438 reserves it [R10]: 'not called here'" | ⛔ **FALSE — wrong line and wrong subject** | Line 2438 is not that text. `"not called here"` occurs at `:2451` (about the **ARCHIVE** needing retiring) and `:5553` — *"**The archived M1 prior** — reserved 2026-08-28 as 'not called here'. Three independent captures over four days now read 12 in three bins; the archive is the lone outlier."* The reservation is over the **M1 archive**, not over R10. ⭐ The two are the same underlying question, so the *intent* survives — but the citation is wrong and the run sheet has since **taken a position** (the archive is the outlier). |
| 4.7 | "(2) RESEARCH-HEADS.md head status after the campaign-disposition section" | **UNKNOWN — the named section does not exist** | `grep -i disposition DOCs/Plans/RESEARCH-HEADS.md` = 0 hits. The file has `## ⟹ NEXT UP`, `H1..H4`, `## Parked heads`, and was last touched for `#168` at `:497`. Whether each head's status is stale needs a per-head pass (out of my scope). |
| 4.8 | "the deliverable names ... record the B8.3 detection repair plan" | **BLOCKED ON `#139`, which itself needs re-derivation** | see §3. |
| 4.9 | "Verify with `./check_doc_counts.sh; ./check_doc_claims.sh; ./check_doc_api.sh`" | **TRUE — all three exist** | `tools/check_doc_api.sh`, `check_doc_claims.sh`, `check_doc_counts.sh` (plus `check_doc_version.sh`, unnamed by the task). |

⭐ **Premise/done question:** **item (1)'s first half is already done** and its second half is already
done; both were done 2026-08-27, i.e. *before* the task's own 2026-09-01 update was written. The only
live content in item (1) is the **R10 / M1-archive re-registration**, and even that has moved: the run
sheet now names the archive as the outlier, so what is owed is Stephen's **retire-the-archive ruling**,
not a re-registration written blind.

**Classification: PARTLY ALREADY SATISFIED, remainder STALE-BUT-VALID.** ⛔ The task is *also* not
bench-blocked in the way it says: nothing in item (1) needs the bench.

---

# 5. `#144` — source-side observer counters, standing gate

| # | claim | verdict | evidence |
|---|---|---|---|
| 5.1 | "P62 IS REHABILITATED ON SILICON: observer 1_009 exact against control 601 exact" | **TRUE as constants; the *result* is UNKNOWN from the tree** | `SD_bus_capture.spin2:1051-1052` — `P62_OBS_RISES = 1009`, `P62_CTL_RISES = 601`, with the two-distinct-primes rationale at `:1048-1050`. The **run** that returned them is in `tools/logs/` (gitignored). `BENCH-CERTIFICATION-RECORD.md` records the P62 rehabilitation with its live control. |
| 5.2 | "coverage is FOUR OF FOUR -- P57 observes P58 at +1, P59 at +2, P60 at +3; P62 observes P61/SCK at -1" | **TRUE as REACHABILITY; FALSE as BUILT** | `:334` states the reach exactly. But **no P57 source-observer arm exists**: P57 appears in the vehicle only as `P62_CTL_OBS` (`:1047`), the control for the P62 probe. Three of the four channels are **unimplemented**, which the task does not say. |
| 5.3 | "diagnostic-tests/SD_bus_capture.spin2:502-516 carries FIVE error directives" | **STALE CITATION, and the count is now NINE** | Now `:561-575` (CAPTURE, WRONG_BASE, WRITE_CAPTURE, HARNESS_CONTINUITY, G9_COUNTER) **plus** `:637` CERT_EXPORT, `:655` EXPORT_CAP, `:683` ARM_AT_BUSY_RELEASE, `:708` ARM_AT_INIT_CLOCKS. The exclusion set **grew** after the task was written. |
| 5.4 | "that exclusion has to be resolved architecturally -- this is not 'add a field', it is rework of the arm structure" | ⛔ **MIS-FRAMED — the cause is a PIN CONFLICT, not arm structure** | `:563` gives the real reason: *"A capture arm prints its banner, self-tests and build declaration first, **which reconfigures P62 as the DEBUG transmitter and destroys the counter** before RDPIN reaches it."* `:1036` — *"P63 is the DEBUG RX pin."* So P62 is the DEBUG **TX**. The constraint is not that the arms are shaped wrongly; it is that **the only pin in the part that can observe SCK is the pin DEBUG transmits on** (`:333-338`: *"P58..P61 ARE the SPI set, P64 does not exist ... That leaves P62 at rel -1 and nothing else"*). A standing per-capture SCK gate therefore requires **zero `debug()` output between counter setup and `RDPIN`** — for a vehicle whose entire export path is thousands of `debug()` lines. ⭐ This is a *far* harder constraint than the task states, and it applies **only to the SCK channel**; P57's three channels have no such conflict and no exclusion at all. |
| 5.5 | "the CAP-H key list (:5900 kvGates) covers G1..G9 only; there is NO source-vs-mirror per-channel verdict key" | **TRUE; line refs stale** | `kvGates` is defined at `:6724` and emitted at `:5973`; `exportGateTokens()` maps only `GATE_G1..GATE_G9` (`:6100-6108`). `DOCs/Research/SD-CAP-FORMAT.md` contains no `mirror` key at all. |
| 5.6 | "DO NOT COMPARE AGAINST G1_EXPECTED_RISES -- session 132 proved that constant wrong" | **TRUE** | `FOUR-MIRROR-CAPTURE-DESIGN.md:2290`; `BENCH-CERTIFICATION-RECORD.md:37-42`. |
| 5.7 | "NOTE the deliverable names DOCs/Research/BENCH-CERTIFICATION-RECORD.md, WHICH DOES NOT EXIST" | ⛔ **FALSE (STALE)** | Created `cb7aabc`, 2026-09-01. The task's own header says `#140` did it; the tail of the same task still says it does not exist. **One task contradicting itself internally.** |

⭐ **Premise/done question:** the work is genuinely **not done**. But the task's shape is wrong in a way
that would misroute it: it presents one blocker where there are **two of different kinds** — a
*tractable* one (P57's three channels: build the counters, mint the header key, run the gate; no
exclusion exists) and a *hard* one (P62/SCK, blocked by the DEBUG TX pin, not by arm structure).

**Classification: STALE-BUT-VALID.** ⭐ Recommendation for the new roster: **split it.** Three-of-four
coverage is available now at low cost; the SCK quarter is a separate problem whose first question is
whether `RDPIN` can precede all output.

---

# 6. `#167` — the ~98.16 s per-character artifact (PARKED)

| # | claim | verdict | evidence |
|---|---|---|---|
| 6.1 | "The driver never calls clkset or hubset (source sweep)" | **TRUE** | `grep -n "clkset\|hubset" src/micro_sd_fat32_fs.spin2` returns `:1329`, `:3733`, `:3738` — **all three are comments** (`'` / `''`). No executable call. |
| 6.2 | "a power cycle restores normal operation with NO CODE CHANGE" / one good run per cycle | **UNKNOWN from the tree — transcript-borne** | Settled only by `tools/logs/` (gitignored) and the bench notes. Consistent with, and independently reinforced by, `PLAN-TASK-DRIFT-FINDINGS-2026-09-06.md:§10.3(x)`: *"one power cycle cleared both. A retry did not; elapsed time did not."* |
| 6.3 | "The v1.8.0 release gate is NOT blocked by this" | **CONSISTENT with the tree** | It appears on no release-gate list I could find in `PUNCH-LIST.md` or `V1.8.0-RELEASE-ITEMISATION.md`. |
| 6.4 | corrections (a) silence-inferred verdicts unsafe, (b) the garbage line was never memory corruption | **INTERNALLY CONSISTENT, unfalsifiable from the tree** | These are re-readings of transcripts; nothing in the tree contradicts them. |
| 6.5 | the "2^32 hub-slot ticks" explanation is rejected numerology | **TRUE as a ruling** (Stephen's, recorded) | — |

⭐ **Premise/done question:** no. Correctly parked, with **explicit re-entry conditions** — the only
task of the eight that already carries something equivalent to an outcome table.

**Classification: ✅ IN SYNC.** ⭐ **This is the form the new roster should copy.** Its "established /
failed explanation / practical output / re-entry conditions" structure is exactly §11.5's adopted
task form, written before the rule existed.

---

# 7. `#169` — the W4 discriminator fixture

| # | claim | verdict | evidence |
|---|---|---|---|
| 7.1 | W4 registers `exactly true`, returned `False`, a DEPARTURE | **TRUE** | `SD-EDGE-MEASUREMENT-RECORD.md:132`. |
| 7.2 | v2 write HIGH 3_036 then LOW 303; v1 write HIGH 3_031 then LOW 303 | **TRUE, verbatim** | `:305-308` — the table reads exactly those figures, with 216.9 / 216.5 / 21.6 bit cells. |
| 7.3 | "it REPRODUCES across both capture pairs" | **TRUE** | `:185` `W4 | False | False | same`. |
| 7.4 | "BOTH v1 and v2 position stamps BEGIN $00 ... a control that cannot exhibit the difference proves nothing" | **TRUE, verified in the tool** | `tools/cap_measure.py:693-696` — `"v1": bytes(i & 0xFF for i in range(SECTOR_SIZE))`, `"v2": bytes((i + (i >> 8)) & 0xFF ...)`. Both index 0 evaluate to `0x00`. |
| 7.5 | the fix is unbuilt | **TRUE** | `STAMPS` has exactly two entries; no MSB-set vintage exists on either side. |
| 7.6 | "the host-side STAMPS table in tools/cap_measure.py, which cap_measure --reference selects BY NAME" | **TRUE** | `:1800-1804` — *"A file argument invites it; a named stamp cannot be mistyped into a"* ... `if name in STAMPS: return STAMPS[name]`. |
| 7.7 | "KEEP THE SLIP-COMPLETENESS PROPERTY ... punch item (p)" | **TRUE** | `cap_measure.py:691-692` — *"v1 (idx & $FF) has PERIOD 256 and is BLIND to a half-sector slip; v2 is slip-complete ... See DOCs/Plans/PUNCH-LIST.md items (p) and (q)."* |
| 7.8 | "the PATTERN_LBA fixture in diagnostic-tests/SD_bus_capture.spin2" | **TRUE** | `:227` *"write a POSITION-STAMPED sector (byte[idx] := idx)"*; written by `preparePattern()` (`:727`, `:2126`); `positionStampShift()` at `:4383` with a signed `-1` sentinel exported at `:5964`. |
| 7.9 | "Do NOT edit W4's pre-registration ... belongs to #140" | **TRUE and confirmed by the governing doc** | `:349` and `:558` both route the re-registration to `#140` and the fixture to `#169`. `:352` — *"W4 must not be cited as support for the B4 handover hypothesis until «#169» has run."* |

⭐ **Premise/done question:** **no** — the premise holds and no part of the work is done. This is a
genuinely open, cheap, fully pre-registered, both-outcomes-defined task.

**Classification: ✅ IN SYNC.** ⭐ Every one of nine factual claims verified against the governing
document *and* the tree. It is also the only task whose pre-registration already **partitions** the
outcome space. **This task and `#167` are the two the drift did not touch — and both were written in
the determination style §3.3 identifies as the control.**

---

# 8. `#172` — the mount blocker

⛔ **The exported text is the ROUND-71 version. Rounds 72 and 73 and the 2026-09-06 reading pass
supersede most of it.** Governing document: `DOCs/Analysis/MOUNT-BLOCKER-COG-DEPENDENCE.md`.

| # | claim | verdict | evidence |
|---|---|---|---|
| 8.1 | ⛔ "THIS BLOCKS EVERY FILESYSTEM SUITE" | **FALSE** (established 2026-09-06; re-confirmed) | `PLAN-TASK-DRIFT-FINDINGS-2026-09-06.md:§2` — five diagnostic vehicles use `initCardOnly()`, which works. It blocks the filesystem suites only. |
| 8.2 | "fails at mount() ... 22 for 22, byte-identical" | **STALE — now 23 for 23** | `MOUNT-BLOCKER-COG-DEPENDENCE.md` S1. |
| 8.3 | ⭐⭐⭐ "THE ROUND-71 RESULT ... IS THE WHOLE STATE OF PLAY" | ⛔ **FALSE — superseded twice over** | Round 72 formatted the card and the suite failed identically 20 s later (§2). Round 73 produced **S4-S7**: one binary, one invocation, `callerCog=launched` fails every time and `callerCog=cog0` succeeds every time (S6). The state of play is now §4b, not §71. |
| 8.4 | the signature is "error=-3 rxTimeouts=4" | ⛔ **RETIRED BY MEASUREMENT** | S4 — *"`rxTimeouts` is ORDER-DEPENDENT while `status` is NOT"*; launched-second gives `-3` with **`rxTimeouts=0`**, twice. ⛔ *"S4 RETIRES A SIGNATURE WE QUOTED FOR TEN ROUNDS ... The stalls are not necessary for the `-3`."* |
| 8.5 | "-3" names one fault | ⛔ **FALSE — it is three faults** | §4b.1: site A `micro_sd_fat32_fs.spin2:10620` (CMD0 answered, not idle); site B `:10667` (CMD8 refused on CRC-7 after 3 attempts); site C `:10746` (CMD58 collapsed to R1). *"These are not variants of one fault."* Site B is **excluded by the elapsed-time budget** (§4b.3); A and C remain live and the budget **cannot** separate them. |
| 8.6 | ⭐⭐ "THE LIVE LEAD ... the suite calls mount from a LAUNCHED cog" | ⛔ **CONFOUNDED — §3 exists to name exactly this** | *"BOTH IDENTITIES MOVE TOGETHER. Caller-cog and worker-cog are CONFOUNDED, and nothing run so far separates them."* `cogspin(NEWCOG, fs_worker(), ...)` at `micro_sd_fat32_fs.spin2:1726`. And the more plausible half — the **worker**, which actually drives SPI — is the one the task never names. |
| 8.7 | "⚠ SECOND CANDIDATE ... the suite links isp_rt_utilities ... Same shape" | ⛔ **DEAD BY READING** | §4b.4 — `isp_rt_utilities.reportMailboxTick()` (`:1108-1135`) reads `mb_inflight_*` through a registered pointer as a direct hub read, issues **no** `send_command()`. *"The obvious 'cog 0 interferes with cog 1's mount' account is dead by reading."* |
| 8.8 | "NEXT: bisect the suite ... the launched cog first, then isp_rt_utilities" | ⛔ **NO LONGER THE NEXT THING** | §5 — *"THIS IS NO LONGER THE NEXT THING TO RUN, AND IT WAS NEVER THE CHEAPEST ... it would tell us which cog produced a `-3` without telling us **which `-3`**."* The site discriminator (`TIERSITE`, already built, 3 occurrences in `SD_init_tier_bisect.spin2`) goes first and costs no new measurement. |
| 8.9 | "⚠ TWO COSMETIC DEFECTS ... FIX BEFORE THE NEXT USE" | ⛔ **STALE — fixed** | §4b.5, commit `7b3aa46`. |
| 8.10 | "crossing 18's sckIn=1 / misoZ=$0000_0000 ... 'fired correctly' is NEITHER confirmed NOR refuted" | **TRUE and now further narrowed** | §4b.4 — `stallOps=$BFBF_BFBF` decodes to bits[5:0] = `$3F` = `RX_OP_NONE` (`:511`), `stallSeq=$0403_0201` = the 1st-4th bounded transfers, i.e. the `INIT_DUMMY_BYTES` clocks of step 3.5. *"The stall registers carry no information about which command failed."* |
| 8.11 | "CLOSE THIS when mount succeeds in SD_RT_recovery_tests ... and the nine gated suites can be attempted" | **STILL THE RIGHT EXIT** | but §4 checkpoint has **not** passed (§4b.6) and `defect-fixing` forbids a driver edit until it does. |

⭐ **Premise/done question:** the defect is real and open, but **the task text would misroute a cold
reader in at least five ways** (8.1, 8.3, 8.4, 8.6, 8.7, 8.8). None of its *work* is done; almost all
of its *content* is superseded.

**Classification: NEEDS RE-DERIVATION.** The live state is `MOUNT-BLOCKER-COG-DEPENDENCE.md`, and a
replacement task should be a pointer to it plus one line: **run `SD_init_tier_bisect` and read the
`TIERSITE` line to decide site A vs site C via `flush_extra`** — no new measurement, reads at every
tier including LEAN.

---

# 9. ⭐ REFUTATION LEDGER — carry forward verbatim

⛔ Every item below is expensively earned "already disproven / already settled — DO NOT RE-DERIVE".
Quoted verbatim from the task text or the governing document named. **This section must survive the
plan reset intact.**

## 9.1 From `#172` (the largest ledger)

> *** ALREADY REFUTED -- do not spend a crossing re-deriving any of it: *** the cascade; the teardown's DIRL as terminator; "four CMD0 stalls"; THE CARD ITSELF (P2KB: SYNC_RX raises IN on B-input CLOCK EDGES, so an unready card cannot stall the pin -- clock-side); STACK_CHECK's silent halt; the _8/_32 asymmetry; initSPIPins ordering; a pure elapsed-time settle model (control implies ~366 ms, a 400 ms probe still stalled ordinal 1); B-input ROUTING (verified against P2KB's selector encoding table); and DIRL clearing WRPIN (P2KB: WRPIN #0 clears configuration, not DIRL -- the driver comment saying otherwise is WRONG and punch-listed).

> *** SO, ELIMINATED BY MEASUREMENT, NOT BY ARGUMENT: *** THE CARD AND ITS FILESYSTEM STATE (a corrupt volume would have failed the bisect vehicle's mount too -- this also disposes of the "we never formatted it" worry, and better than a format could); THE FLAG TIER; THE ENTRY POINT (mount vs initCardOnly); sysclk (all 350 MHz); and any session, thermal or time-of-day drift (fourteen seconds apart).

> ⭐ ALSO SETTLED: all six cells report rxTimeouts=0, so THE FOUR STALLS ARE SPECIFIC TO THE SUITE AND NOT A UNIVERSAL BENIGN ARTIFACT -- the signature is a real signal, which was an open worry.

> *** MEASURED AND UNEXPLAINED, not to be smoothed over: *** a 248 ms window residual (control 662 ms vs probe 1035 ms); the non-stall window contains ACMD41 polling so it is NOT constant; and crossing 18's sckIn=1 / misoZ=$0000_0000 proves the 16 transitions COMPLETED and the receiver counted ZERO edges -- but sckIn carries no timing and no waveform, so "fired correctly" is NEITHER confirmed NOR refuted.

## 9.2 From `MOUNT-BLOCKER-COG-DEPENDENCE.md` §2, §4 and §4b — additions the task text does not carry

> | The card, and its filesystem state | Formatted (empty, 1_907_821 clusters); suite failed identically 20 s later. Round 72. |
> | Feature-flag tier (ASYNC/DEBUG/DEFRAG/INSTRUMENT/TEST_HOOKS/STACK_CHECK/MAILBOX_CHECK) | Flat in both cog shapes. Rounds 71-72. |
> | Entry point (`mount` vs `initCardOnly`) | Flat in both cog shapes. Rounds 71-72. |
> | sysclk | All vehicles 350 MHz; `hp=438 f=399_543` confirmed from the capture banner. |
> | Two-build artifact | One binary, both limbs, one invocation. Round 73. |
> | First-call-after-boot / order | `-D COG0_FIRST` reverses the limbs; verdict unmoved. Round 73. |
> | Elapsed-time smart-pin settle | Control implies ~366 ms; a 400 ms probe still stalled ordinal 1. Crossing 17. |
> | B-input clock routing | Verified against P2KB's selector encoding table. |
> | `DIRL` clearing `WRPIN` | P2KB: `WRPIN #0` clears configuration, not `DIRL`. |

> **H-WorkerCogPhase** ... ⛔⛔ **DEAD -- killed by Stephen, 2026-09-06, in one line.** Cogs are identical, and the egg-beater shifts hub access by at most 7 clocks against a 437-sysclk half-period; that cannot turn a correct card response into `E_BAD_RESPONSE`. ⚠ The "Leading" standing this row carried was built on a **misread of the ledger**: `H-CodeLayout`'s entry is a DISPROOF of timing-by-layout, and it was cited here as SUPPORT for a timing mechanism -- inverting the exact ledger entry whose purpose is to kill mechanisms of this family.

> **H-DebugPerCog** ... ⚠ Adjacent to `H-DebugISROverhead`, **already disproven 2026-05-24** (event-triggered, zero per-instruction overhead). Do NOT re-adopt the disproven form.

> ⭐ **There is no cog-id-dependent path anywhere in `initCard()` or the SPI path.** Every use of `COGID()` in the driver is enumerated at `:2451, 2467, 2503, 2516, 2532, 2552, 2595, 2698, 5230, 5318, 5513, 5522, 5992, 6007, 6020, 6038, 6048`. They index `last_error[]`, `cog_dir_sec[]`, `pb_caller` and `async_caller` -- **none of which is reachable from any decision point in `initCard()`.** So "the caller's cog decides it" cannot be caused by the driver branching on a cog id.

> ⭐ **The suite's cog-0 mailbox monitor does NOT contend for `api_lock`.** `isp_rt_utilities.reportMailboxTick()` (:1108-1135) reads `mb_inflight_*` through a registered pointer as a direct hub read. It issues no `send_command()`. The obvious "cog 0 interferes with cog 1's mount" account is dead by reading.

> ⭐ **The four stalls are outside every command frame, confirmed from the slot encoding.** `stallOps=$BFBF_BFBF`: bit 7 OCCUPIED, bit 6 WIDTH, bits [5:0] = `$3F` = `RX_OP_NONE` (`:511`). `stallSeq=$0403_0201` = the 1st-4th bounded transfers.

> ⛔ **THE BUDGET CANNOT SEPARATE A FROM C AND MUST NOT BE READ AS IF IT DID.** ... What it does settle is that 563 ms is not consistent with site B.

## 9.3 From `#137`

> ⛔ HOLDING CS ASSERTED STILL RETURNS -3 -- that premise is ALREADY REFUTED, so this run is NOT re-testing it.

> ⚠ Relevant carry-forward: the keep_cs_on_busy_timeout fork was REMOVED from the driver in the de-experiment task precisely because its premise was this refuted one, so there is no flag to toggle here and none should be re-added to enable a comparison.

## 9.4 From `#167` (parked; the whole entry is a ledger)

> (1) A power cycle restores it; measured directly after Stephen cycled at 02:11Z -- probe went 60/60, six phases, 144 s. (2) ONE GOOD RUN PER POWER CYCLE. (3) The chip is NEVER hung: it emits continuously at ~98.16 s per CHARACTER, and a cog making ZERO driver calls slowed identically -- so it is chip-wide, not a blocked caller and not a stopped chip. (4) THE CONSTANT: 98.158-98.175 s, ELEVEN intervals, TWO unrelated cogs, TWO rounds, 17 ms spread. (5) Time-to-collapse is NOT monotonic (32 s, 78 s, 2 s) -- the accumulation gates WHETHER, not simply WHEN. Do not draw a trend through it. (6) The driver never calls clkset or hubset (source sweep).

> === ⛔ TWO CORRECTIONS TO THE RECORD, BOTH LOAD-BEARING === (a) EVERY "whole-chip stall" / "the observer died too" VERDICT IN THIS CAMPAIGN WAS INFERRED FROM SILENCE and is unsafe -- including R18's file_ops #34 and the four arm-2 stalls. Silence meant "emitting one character per 98 s", not "dead". Re-read any conclusion that rests on a suite going quiet. (b) THE GARBAGE LINE WAS NEVER MEMORY CORRUPTION -- it is a debug call emitting its digits one per 98 s. Every prior sighting is this same event.

> === ⛔ A FAILED EXPLANATION, RECORDED SO IT IS NOT RETRIED === "98.1707 s = 2^32 hub-slot ticks at sysclk/8 = 2^35 sysclks" fits the band dead centre. STEPHEN REJECTED IT AND IS RIGHT: the P2 system counter is 64-bit, so there is no 32-bit wrap to hit. Without a named mechanism the fit is NUMEROLOGY -- a number found to match and dressed as a signature. Do not resurrect it.

> === RE-ENTRY CONDITIONS (any one) === a defect that survives a power cycle; the artifact appearing on a DIFFERENT board or card; a suite failure that cannot be explained by the one-good-run-per-cycle rule; or new silicon/errata information. ⛔ Absent one of those, do not spend bench time here.

## 9.5 From `#144`

> DO NOT COMPARE AGAINST G1_EXPECTED_RISES -- session 132 proved that constant wrong by cross-check (smart-pin counter and streamer decode both read 4_576 on the same sector, same 160 deficit); the comparison here is SOURCE COUNT vs MIRROR COUNT, two measurements of the same run, which needs no constant.

> It says NOTHING about delay, and does not need to: a 4-inch stub is ~500-600 ps one way against a 2.857 ns sysclk at 350 MHz, 0.21 samples, below the grid by a factor of five and common-mode across four matched stubs so it cancels in every differential. Do not attempt a timing version; no smart-pin mode reaches finer than the sysclk.

> EVERY OBSERVER NEEDS A LIVE CONTROL, and G9's own history is the argument -- until 2026-08-29 its control had ONE branch against the observer's three, so a control of 2 against a stated expect-~1 passed unremarked for weeks. Name the expected range as a constant; "expect ~1" is not something a check can be written against. An off-model control does NOT fail the gate -- it means the calibration is unmodelled and the reader must be told before trusting the pair.

> Never configure P63. TT=%00 throughout so observers cannot drive.

## 9.6 From `#139`

> ⛔ The pull-down strength is not free choice and the familiar value is wrong: P_LOW_15K gives 3.3 x 15/65 = 0.76 V with a card present, below threshold, so it reads LOW either way and always says absent; P_LOW_150K gives 3.3 x 150/200 = 2.48 V, cleanly HIGH.

> Pre-registered 2x2: HIGH+answers = healthy; HIGH+silent = present but not answering, the state E_CARD_WEDGED is reserved for; LOW+silent = empty; ⛔ LOW+answers = IMPOSSIBLE, meaning the detector is faulty rather than the card -- a free false-negative-only gate.

> ⚠ Edge-socket caveat: P60 is boot-flash CLK and the boot ROM drives it before any user instruction runs, so confirm the ROM releases it and take the sample after boot but before we assert CS.

> ⭐ GATE ON got_response; RECORD EVERY ELECTRICAL FIELD AS COMMENTARY, NEVER AS A GATE -- the absence of that rule is what shipped the inverted v1.8.0 detection.

> (D3, the warm cell, was CUT -- the startup wedge is closed and B8 characterizes OPEN mechanisms.)

## 9.7 From `#169`

> ⛔ Do NOT edit W4's pre-registration or its departure text as part of this -- both need rewriting, but that is a RE-REGISTRATION and belongs to #140 with the measured answer as input; editing a registered expectation after seeing its data is the one thing the discipline exists to prevent.

> ⚠ KEEP THE SLIP-COMPLETENESS PROPERTY -- the v2 stamp is position-stamped so a half-sector slip cannot hide, and punch item (p) exists because an earlier stamp was not; do not trade that away for the MSB.

> ⭐ IF THE EARLY LOW IS THE STREAMER PRE-LOADING BIT 0, THE WINDOW WILL READ HIGH RIGHT UP TO THE BURST. IF IT IS THE TEARDOWN, THE WINDOW WILL STILL GO LOW ~21.6 BIT CELLS EARLY. One write capture settles it either way, and both outcomes are results.

## 9.8 From `#138`

> ⛔ Never seat the Kingston 2GB, it heats when powered.

> ⛔ THAT ONE IS SEATED READ-ONLY AND CAN NEVER BE FORMATTED; the axis is FORMAT, not seating.

> ⛔ NOT OPTIONAL AND IT NEEDS A CARD THE MAIN SET DOES NOT CONTAIN -- CW_NO_DATA_CRC is set only on cards returning a placeholder data CRC and none of the five qualifies.

> ⚠ Order is a confound -- a rested card's first write arm is a one-shot -- so run both orders or record which arm went first.

## 9.9 From `#140`

> ⛔ G1:PASS is recorded NARROWER than it looks because it would otherwise be over-read -- it certifies agreement with G1_EXPECTED_RISES, a constant session 132 showed wrong by cross-check (two independent mechanisms both read 4_576, same 160 deficit); that repair is open.

> I deliberately did NOT edit the R10 pre-registration during the #147 run -- editing a registered expectation after seeing the data is the one thing the discipline exists to prevent.

> Do NOT author any accept-or-fix disposition in Stephen's name.

## 9.10 Determinations from `PLAN-TASK-DRIFT-FINDINGS-2026-09-06.md` §10.4 (given as context; restated so they travel with the ledger)

> The three phase sweeps (`SD_tx_phase_shmoo`, `SD_hs_align_sweep`, `SD_phase_sweep_test`) **cannot** be de-gated and **should not** stamp `features=` ... **A field that cannot vary is not evidence.**

> **B6's reselect / `-3` half has no instrument.** No arm produces a reselect-during-programming ... **There is no flag to toggle and none should be re-added.**

> **W13 is not reachable by the busy-release arm.**

## 9.11 ⭐ NEW REFUTATIONS THIS AUDIT ADDS (not previously in any task)

1. ⛔ **`#138`'s M1 continuity value of 10.000 is REFUTED on the current rig.** The current-rig value on
   `$0000_0F14` is **12, bins 11/12/13**, three independent captures, four days, two fixtures
   (`SD-EDGE-MEASUREMENT-RECORD.md:218-222`). The 10.000 archive was taken on **capture base 56 with
   SCK through a jumper mirror and MISO read directly** — a different topology for a *relative* timing
   measurement, never controlled for (`M1-ARCHIVE-PRIMARY-EVIDENCE.md:32-46`). **Do not re-register
   10.000 as a continuity gate on any future run.**
2. ⛔ **The P62/SCK observer exclusion is a PIN CONFLICT with the DEBUG transmitter, not an arm-shape
   problem.** P62 is the DEBUG TX pin and P63 the RX (`SD_bus_capture.spin2:563`, `:1036`); P62 is
   simultaneously the **only** pin in the part that can observe P61/SCK (`:333-338`). Any standing
   source-side SCK gate requires **no `debug()` output at all between counter setup and `RDPIN`**.
   **Do not plan this as "rework the arm structure".**
3. ⛔ **`isp_rt_utilities` is NOT a live candidate for the mount blocker** — dead by reading
   (`MOUNT-BLOCKER-COG-DEPENDENCE.md:§4b.4`). `#172`'s "SECOND CANDIDATE, exclude it first because it
   is cheaper" is already excluded.
4. ⛔ **`hs_active` can never identify stage 4** (`SD_card_census.spin2:458-466`): stage 4 *is* the
   fallback to 25 MHz, so by the time `attemptHighSpeed()` returns, `isHighSpeedActive()` is 0. The
   pair `hs_active set + hs_ok clear` **cannot occur**. The stage is recoverable only from the
   `DEBUG[CH_HSPEED]` trace, via the harvester, on a `SD_DBG_HSPEED` build.
5. ⛔ **`#140`'s "section 9's pre-registrations do NOT carry over" is refuted by section 9 itself**
   (`BIT-CENTERING-RUN-BRIEF.md:318-323`): they were re-registered 2026-08-27 and *"nothing below
   needed rewording"* because each row predicts an outcome, not a rig detail.
6. ⛔ **The deliberate-wedge run `#139` assumes is available has NOT been commissioned** and is
   explicitly **Stephen's call** (`PLAN-TASK-DRIFT-FINDINGS-2026-09-06.md:§10.3(x)`).

---

# 10. Cross-cutting observations

⭐ **10.1 The error class recurs, and it now has a third level.** §2 found it in tasks and §7 in run
sheets; `#144` shows it **inside one task**: the header says `#140` created
`BENCH-CERTIFICATION-RECORD.md`, and the same task's tail says the file *"DOES NOT EXIST"*. A task can
go stale **against itself** when it is edited by append.

⭐ **10.2 Line-number citations are the most reliably rotten thing in the roster.** Three of three
line-cited claims I checked were wrong: `#144`'s `:502-516` (now `:561-575`), `#144`'s `:5900 kvGates`
(defined `:6724`, emitted `:5973`), `#140`'s `ROUND-16-RUN-SHEET.md:2438` (wrong line *and* wrong
subject). ⭐ **Recommendation: cite by identifier — `kvGates`, `positionStampShift()`, `P62_OBS_RISES`
— never by line.** An identifier is greppable and moves with the code; a line number is a copy of the
truth, which §3.1 says a task must not contain.

⭐ **10.3 The two clean tasks share a form.** `#167` and `#169` are the only two with zero false claims,
and both are written as **determinations with the outcome space closed in advance** — `#167` has
explicit re-entry conditions, `#169` states both outcomes before the run. That is §3.3's control
reproducing itself in an independent sample of two. **The correlation between "outcome-closed" and
"did not rot" is now 4 for 4** (`#135`, `#167`, `#169` clean; the assertion-style ones rotted).

⚠ **10.4 What I could NOT settle, and what would settle it.** `tools/logs/` is gitignored, so every
claim resting on a transcript — `#167`'s whole ledger, `#144`'s 1_009/601 P62 result, `#138`'s
"NEVER READ ON ANY CARD", `#172`'s run counts — is **UNKNOWN from the tree**, not false. These are
settled by `SOCKET-SHMOO-RUN-NOTES.md` / the bench notes / the catalog, which agent A5's question 7
covers. I have marked each as UNKNOWN rather than assuming.

⭐ **10.5 The audit closed less than 2026-09-06 predicted, but reshaped more.** Only `#137` is close-on-
sight. But `#138`, `#140` and `#144` each contain a *substantial already-done fraction*, and `#139` and
`#172` are mostly-superseded rather than mostly-wrong. **The dominant repair is not deletion; it is
re-scoping four tasks down to the residue that is genuinely open.**
