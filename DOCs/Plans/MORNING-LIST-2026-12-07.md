# Morning list, 2026-12-07: back to the release plan

**Why this exists.** Stephen, 12-06 evening: the instrument leg is done, so return to the plan (release the driver,
catalog the cards, the high-speed tests). Where are we, is it time to go forward, and what is the next bench? This
holds the answer, the proposed bench, and what the desk did overnight. Current state stays in `RELEASE-STATUS.md`.

## 1. Where we are against the close-out plan (`CLOSE-OUT-PLAN-2026-12-01.md` §3)

| Phase | State |
|---|---|
| A, rulings | Partly. The 12-02 group rulings landed. Owed: the «#295» packet (eight ruling entries, D11 "does the catalog gate 1.8", D12, the certification matrix) and one new question (card 8, §3). |
| B, desk | Done for code and tests. Six doc entries are left, and they are written from the sealed build. |
| Final driver pass | **Built.** I1, I2, S1, F1–F3, A1–A3, E1–E3, H1–H4, U1–U3 and T1 are in, with four later changes on top (`4fe3d04a`, `b55098a9`, `727576e2`, `47347fd0`). |
| C/D, discovery and burn-down | **Nearly at cause on everything.** See §2. |
| E, fix set | Open: the instrument's G1+E1, M5 and the out-of-ring write detector (they change the file every recording program carries, so they come before certification); `HS-VERIFIED-MESSAGE-SAYS-50-MHZ-AT-40-MHZ`; whatever §3's answer adds. |
| Certification | Not started. As ruled 12-02 and 12-04: the stack audit; the user build at 25 MHz on violet and on the Industrial (card 11); the user build at high speed on violet; each shipped program; **every catalog card a 3–4 minute pass**. |
| F, numbers and docs; G, external socket and tag | Not started; they come after certification. |

Punch list: 33 open user-affecting (7 fix, 17 measurement, 8 ruling, 1 unknown) and 16 user-affecting FIXED that a run
must prove. Almost all of the measurement items, and every FIXED proof, close at certification on violet and the
Industrial, or in the catalog card passes.

## 2. The discovery items, where each stands

| Item | Card | State | What closes it |
|---|---|---|---|
| Zero read after refused writes (user-affecting) | 8 | **At cause on the wire** (crossings 179 and 180). The driver sent the right block, the card accepted it, and the card stored the *refused* block in its place. It survives a power cycle. Card fault. | §3's ruling: does the driver read back the next write after a CRC refusal? No bench. |
| The `$03` token and the audit reads | 24 (Cloudisk, counterfeit) | **At cause**: a one-bit framing slip on the start token at 22.86 MHz; the card's own ceiling is below 23 MHz. | Closed as a card limit, recorded. No bench. |
| High speed fails after a good switch, then the card goes silent | 22 | **Read at the desk overnight.** The card ends holding MISO low until a power cycle; no host framing error and no spec departure on the wire. Two of its four failures began at the default clock, before any high-speed command. The first 40 MHz read, the one that failed, is not in any window. | **Deferred** as a card-specific investigation (punch entry updated). Separating it needs a new vehicle window after the switch, not built. Not on the sheet. |
| Error_injection #41 returns -7 | 11 (Industrial) | Seen once (crossing 179). The recorded build (S6) is not written. | The proving regression in §4 runs #41 again. Recurs → build S6 for the next visit. Does not → record it as not reproduced. |
| Board stopped answering after card 25's multiblock | 25 | Not reproduced; the design says no instrument reaches it. | A ruling, in the «#295» packet. |
| Framework: the worker's cog read from `COG_WORKER` | all suites | Open (`WATCH-BUILDS-…`, «#303»). By the 12-06 rule it must close by the next bench. | Desk tonight; proven by §4's APP and the regression. |

## 3. Question 2 of 2 (queued): card 8, and the driver

The MAX Endurance stores a refused block in place of the next accepted write, and returns it later with a valid token
and CRC, so nothing on the read side can see it. A CRC refusal can come from line noise. Options: (a) the driver
reads back the next write after any CRC refusal, before it reports success: a cost only on a path that is already
retrying, and it would catch this card; (b) document it as a card defect in the card notes and known issues, with no
code change. To be asked once question 1 is answered.

## 4. The proposed next bench: the last discovery visit (crossing 192)

**Purpose:** close discovery and widen the certified area. Prove the framework fix, give the Industrial the proving
full regression the 12-02 ruling requires before it can be a certification card, and see whether #41 recurs. The
long unattended block is where the «#295» rulings are asked, as planned.

| Step | Card | What | Time |
|---|---|---|---|
| APP | none needed | The framework's apparatus run (the worker-cog fix moves its digest; the sheet gate requires it first) | ~23 min |
| ID | 11 (seated) | Identify, PSN check | 1 min |
| REG | 11 | **The proving full regression, `--user-build` at 25 MHz**, the certification's own form; error_injection carries #41 | ~65 min, unattended |
| ID2 | 11 | Closing identify | 1 min |

About 1 h 30 min, no swap: card 11 is already seated. (Card 22 was dropped after the overnight reading, §2.)

**After it:** the fix set at the desk (instrument G1+E1, M5, the out-of-ring detector; the 40 MHz message; §3's
answer; S6 only if #41 recurred), then the freeze and the seal. Then the certification visits: the four runs (about
65 min each, unattended, so one overnight can carry them), then the catalog passes, five or six cards a sitting, each
a cold swap, identify, our format, the benchmark and a closing identify; high-speed cards add the integrity suite and
the high-speed benchmark in the same seating. Then the numbers, the docs for Stephen's review, the external socket,
and the tag.

## 5a. What the desk found and did overnight

- **flexspin: the driver did not compile.** flexspin 7.6.1 has no `LOCKCHK` built in, and the driver uses it at
  three sites, so no shipped program built with flexspin. That would have shipped under a guide sentence about to say
  "compile-checked". Fixed with a flexspin-only `lockchk` method: the same LOCKREL-with-WC the built-in is, invisible
  to pnut-ts (three pnut-ts binaries byte-identical before and after). Now the demo shell, the four examples and the six
  utilities build in flexspin's `-2nu` mode. In its native mode the demo shell is about 12 KB too big for hub RAM; the
  guide says so. `tools/check_flexspin.sh` proves the guide's sentence and runs inside `check_compiles.sh`, so every
  gate run re-proves it. Audited by a pair; all findings fixed.
- **The high-speed message** now prints the clock the driver set (40 MHz at 320 MHz), not "50 MHz"; the method's doc
  and comments say "high-speed mode", not a rate; the catalog generator reads both forms. One fresh reader; findings
  fixed.
- **`stop()`'s doc** no longer says CMD0's effect on the CRC setting is unmeasured.
- **Card 22: read, deferred** (§2).
- **«#303», the worker's cog:** built, then sent back by its audit pair for two blocking defects. In the diagnostic
  builds a framework cog could start inside the window the worker is recorded in, and a recorded cog went stale after a
  restart. Being reworked; it affects only the diagnostic builds, none of which this visit runs.
- **The «#295» packets:** 12 written (`DOCs/Plans/RULING-PACKETS-2026-12-07.md`), with what is already ruled listed so
  nothing is asked twice.

- **«#303», after three rounds:** the framework now records the worker's cog from what it observes. It refreshes the
  record at every restart a check reads, and it fails loudly when nothing was observed (`workerStopped()`,
  `noWorkerRunning()`, `cogsStartedSinceMark()`). Every gate is green. It meets hardware first at APP.
- **The run notes moved aside whole** (`archive/SOCKET-SHMOO-RUN-NOTES-20261207.md`); the next hand-back is SESSION
  264. The crossing-192 sheet is drafted, the crossing-191 sheet archived, and the seal check refuses no line.
- **Still over its size limit:** the doctrine overlay, by 948 bytes (`check_doc_sizes.sh`). It is a governing file:
  condense it without dropping a rule, before the next front starts. Not done overnight, by choice.

## 5. The desk overnight (decided work only; nothing here needs an answer)

1. «#303»: suites take the worker's cog from `start()`, through the framework, audited.
2. Card 22: read crossing 180's recorded high-speed pass with today's grader and decoder; decide whether HS22 joins
   the sheet.
3. flexspin: the «#283» blocker is stale (flexspin 7.6.1 is at `/opt/flexprop/bin/flexspin`). Run the compile sweep;
   it closes `FLEXSPIN-COMPILE-NEVER-CHECKED` at the desk, or names each failure.
4. `RELEASE-STATUS.md` rewritten to this state, with the survey's disagreements corrected ("open questions: none",
   the two carried blockers).
5. The crossing-192 sheet drafted and sealed to §4, so it flips at Stephen's word; resealed in the morning if he
   changes the scope.
6. The «#295» ruling packets written, ready to ask during REG.
