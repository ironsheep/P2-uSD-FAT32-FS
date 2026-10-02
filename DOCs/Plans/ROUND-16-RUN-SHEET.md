# Round 16 — Bench Run Sheet

**This is a CURRENT-STATE document** (`dual-agent-handoff` §9, central v14; classified in
`.claude/skills/dual-agent-handoff/project-overlay.md`, *Augments §9*). It holds the live
crossing, the standing rules a bench reader acts on today, and one status line for every
block that has run. **The campaign's record is `SOCKET-SHMOO-RUN-NOTES.md`** — append-only,
never pruned. Background: [SOCKET-SHMOO-RUN-BRIEF.md](SOCKET-SHMOO-RUN-BRIEF.md).

> ⭐ **THERE IS EXACTLY ONE LIVE ENTRY POINT: the section headed `⭐ BENCH RUN ORDER … THIS IS
> THE ORDER`, at the end of this file.** A sheet with **no** such section is a legal state: every
> commission has been discharged and the next one is owed by the plan; `baton_flip.sh` refuses to
> flip it.
>
> **A block is marked SPENT when it RUNS** (carrying its result, including `RESULT NULL`), or when
> a successor is authored — either event retires it. **Then it COLLAPSES to one line** in the
> index below: what it was, its result, and where its full text is. *Never delete a block* still
> holds in that sense — every block keeps its line, and its full text is in git.
>
> **Collapsed 2026-10-02 («#210»).** The sheet stood at 10,263 lines: every brief from round 16
> to crossing 51 in full, and three separate *Open questions* sections. The full pre-collapse
> text is **`git show 69d4f9c:DOCs/Plans/ROUND-16-RUN-SHEET.md`**; each index line below names
> the line its block starts on in that version.

**Goal of the current sprint:** get the driver back on the air
(`DOCs/Plans/DRIVER-BACK-ON-THE-AIR-SPRINT-PLAN.md`), ending in gate 1 green on two cards.

All commands run from `tools/`.

---

## Before you start

```bash
cd tools
./check_doc_version.sh      # must exit 0
```

A sweep run under a stale version constant mislabels every row it produces, and the
mislabelling is indistinguishable from correct data afterwards.

⚠ **POWER-CYCLE THE BOARD before a crossing's first run**, and record whether each run is the
first after a cycle («#167»'s practical rule; parked, not re-opened).

---

## Handoff protocol — the `dual-agent-handoff` skill, plus this bench's overlay

```
~/.claude/skills/dual-agent-handoff/SKILL.md          # the protocol (central)
.claude/skills/dual-agent-handoff/project-overlay.md  # this bench's residue
```

Run `uname -s` first; `Darwin` means you are the executing agent, and §4 is your stop list.
The container never announces a hand-off until the instructions are followable.

**The baton** is `.claude/baton-round-16` — per campaign, gitignored. Resolve the path, never
hard-code it (the two sides mount the same bytes at different absolute paths):

```bash
B=~/.claude/skills/dual-agent-handoff/references/baton.sh
T=$(git rev-parse --show-toplevel)/.claude/baton-round-16     # works on both sides

$B status "$T"                                 # whose turn is it?
$B show   "$T"                                 # holder + since + heartbeat + doing
# hand back -- PUBLISH FIRST (notes written + committed), then flip; the flip is the last operation:
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what ran, what it showed>"
$B wait   "$T" bench                           # then ENTER THE WAIT, under run_in_background
```

**End by entering the wait, not by stopping** — a flip into a token nobody watches stalls exactly
like no token at all. Heartbeats come from inside a sweep when `BATON_FILE` and `BATON_HOLDER=bench`
are exported before `./run_regression.sh`. Only the arbiter touches the token.

### ⛔ The custody rule that outlives every crossing

`git checkout <sha> -- <paths>` **stages**, and a commit takes the whole index rather than the
path named on the `git add` — that is how a container documentation commit once rolled `src/`
back to a red state mid-run. **The container commits NOTHING while the bench holds the baton,
documentation included.** A sheet needing historical files uses `git show <sha>:path > path`,
which does not touch the index.

---

## Roster — the Phase 4 FORMAT grant — ✅ RESOLVED TO SERIALS

> ⚠ **Current authority, 2026-09-12 (Stephen): every catalog card may be FORMATTED except the
> UNMARKED Gigastone 64 GB `$0000_0E2F`** (`CLAUDE.md`, *Settled*). The four exceptions below are
> consistent with it — `$0000_0E2F` is the only never-format card *in the catalog*; the other three
> are out for being lost, not ours, or a seating hazard. Identify by PSN, every seating.

**Stephen's scope, 2026-08-22, verbatim:** *"any card in catalog is formattable but our
known exceptions (not our cards, dead cards, and our protected write failing card)...
no format perms for these."* Plus: *"those two cards"* — the Samsung EVO Select **64 GB
and 32 GB** — *"should be considered in the catalog from here forward."*

**Resolved by the container against the 26 card records**, reading each record's
`**Unique ID:**` field rather than its first serial-shaped string. *(A naive first-match
extraction was tried and was wrong — it returned a cross-referenced serial for
`gigastone-astc-64gb`. A roster with one wrong serial is worse than none, because the
bench's check is mechanical: read the PSN, is it on the list?)*

### ⚠ THE GRANT IS ABOUT **FORMATTING**, NOT ABOUT WRITING

*** Stephen, 2026-08-22: "I never said readable is formattable... write tests are not the
issue, they are needed here, but FORMATTING is how I distinguish." ***

**These are two different permissions and only one of them is being withheld.** An earlier
version of this table read *"NO WRITE, NO FORMAT"* — that was wrong, and it would have
blocked the exact tests `$0000_0E2F` exists to provide. Corrected: **the axis is format.**

- **Writing** is ordinary test activity. On `$0000_0E2F` it is not merely allowed, it is
  **the measurement** — P1.3 and P1.4-R both provoke writes that must fail, and that
  failure is the result. The session-15 grant said so in as many words.
- **Formatting** is the destructive act, because it replaces the on-disk state — and on a
  card whose state *is* the evidence, that state cannot be recreated.

### ⛔ NO FORMAT — four exceptions

| PSN | Card | Format | Write | Why |
|---|---|---|---|---|
| `$0000_0E2F` | Gigastone Camera Plus 64 GB, unmarked twin | ⛔ **NEVER** | ✅ **YES — and needed** | Open finding. Its on-disk state is the only evidence behind D1, and its wedge is the only reproducer. Writes cannot land on it anyway, which is what makes write-testing safe here |
| `$D9FB_539C` | Samsung 8 GB | ⛔ | — | `not-located` — cannot be found. Moot until it turns up; if it does and runs, capability is superseded and it joins the formattable set |
| `$006C_D5B2` | SanDisk SU01G 1 GB | ⛔ | ⛔ | **Not ours** — customer's card, off-site in Italy. The one entry where writing is *also* out, because the content belongs to someone else |
| *(no record)* | Kingston **2 GB** | ⛔ | ⛔ | ⛔ **NEVER SEAT — IT HEATS.** In hand, unusable. Not the 8 GB `$43F6_5DC9`, which IS in the set. **This is a seating ban, not a capability claim** — do not seat it to re-test whether it is dead |

### ⚖ THE CARD IN HAND BEATS THE RECORD — but only about CAPABILITY

**Stephen, 2026-08-22:** *"if we test and one of these appears, having the physical card
and running it supersedes our recorded status."*

**Correct, and it applies to the first two exceptions only.** The four exclusions above
are two different kinds of claim, and only one kind is a claim the card itself can
refute:

| Kind | Exceptions | Does presence supersede it? |
|---|---|---|
| **CAPABILITY** — a claim about whether the card exists or works | `not-located`, `dead` | ✅ **YES — with ONE carve-out.** Find the Samsung 8 GB and it runs → it is not lost; update the record from the run and it joins the formattable set. ⛔ **THE KINGSTON 2 GB IS NOT IN SCOPE FOR THIS RULE. IT IS A SEATING BAN — IT HEATS. Do not seat it to test whether it is dead; the test is the hazard.** Its exclusion is not a capability claim awaiting refutation. |
| **PERMISSION** — a claim about whether we may write to it | `not ours`, `open finding` | ⛔ **NO. Presence is irrelevant to both.** Holding the customer's SU01G would not make it ours. And *** `$0000_0E2F` IS in hand and DOES run — `initCardOnly()` succeeds on it today *** — so "it runs" cannot be what releases it. Its on-disk state is the evidence for the busy-recovery finding, and it is the only reproducer we have |

*** The distinction matters because `$0000_0E2F` satisfies a literal reading of "the
physical card runs" RIGHT NOW. *** It is present, it initialises, it reads. Under a
blanket precedence rule it would become formattable, and formatting it would destroy the
only specimen behind D1. It stays out until the finding closes and Stephen releases it —
which is a decision, not an observation.

### ✅ FORMATTABLE — 25 catalogued units

`$3584_1E2E` Amazon Basics 64 · `$0000_1680` Cloudisk 2 · `$0000_01C9` Gigastone 32
(marked) · `$0001_B9D5` Gigastone High Endurance 8 · `$0000_0F14` Gigastone Camera Plus
64 (marked) · `$0000_03FB` Gigastone 16 · `$43F6_5DC9` Kingston 8 · `$0000_01F4` Lerdisk
1 · `$3449_0F1E` Lexar PLAY 128 (blue) · `$3354_9024` Lexar red 64 · `$DA00_094B`
Phison/Sony 16 · `$01CD_5CF5` PNY 16 · `$4AC8_5F42` Samsung EVO Select 128 **u1** ·
`$C030_5565` Samsung EVO Select 128 **u2** · `$D276_54A6` Samsung Pro Endurance 128 ·
`$DD1C_1144` SanDisk 64 · `$E05C_352B` SanDisk 128 · `$93E9_C0A1` SanDisk 16 ·
`$5BFE_CCD8` SanDisk MAX ENDURANCE 32 · `$F79E_34F6` SanDisk 128 · `$7E65_0771` SanDisk
Extreme 64 · `$DAAE_E8AD` SanDisk 8 · `$0AA8_1F11` SanDisk 8 · `$0094_0105` Silicon
Power 64 · `$EEBA_D6C0` WD 64

### ✅ FORMATTABLE — 2 twins in the set that owe records

`$0000_01C7` Gigastone 32 GB unmarked twin · `$0001_9B39` Cloudisk 2 GB unmarked twin
*(the latter still needs one human look at its printed label before its record closes)*

### ⚠ FORMATTABLE, BUT IDENTITY NOT YET CAPTURED — 3 units

*** A roster keyed on PSN cannot enumerate a serial nobody has read. *** These are named
rather than numbered, and the rule that keeps *identity precedes permission* intact is:
**capture identity read-only FIRST — tier 1 needs no filesystem — write the PSN into this
table at that moment, and only then does FORMAT permission attach.** That is a closed
grant over a named unit, not an open one.

| Unit | Status |
|---|---|
| **Samsung EVO Select 64 GB** | Newly in catalog per Stephen. No record. **P4-PRE subject** |
| **Samsung EVO Select 32 GB** | Newly in catalog per Stephen. No record. **P4-PRE subject** |
| **SanDisk Extreme 64 GB, 2nd unit `$7DF5_023B`** | PSN known, but **disposition still unresolved** — nothing in the tree says retained or departing. If retained it owes a record and holds this slot; if departing it is a one-shot and leaves the roster |

### 🧬 LOOK-ALIKE UNITS — most of the set IS distinguishable by label

**Stephen, 2026-08-22:** *"maybe two are identical, rest have label differences we can
use... so yes, violet mark on one identical makes them unique. We'll clarify as we run."*

**So this is the existing marking problem, extended — not a new identity crisis.**
*(My first draft of this section said labels were unreliable across the board. Corrected:
the printed label is real information for most of the set and should be used.)*

| Tier | Distinguishes | When |
|---|---|---|
| **Printed label** | Most of the set | Different products — use it |
| **Violet mark** | Members of a look-alike pair | ⚠ **CORRECTED 2026-08-27:** this row read *"marked = catalogued, unmarked = record owed"*, which `CATALOG-PROCEDURE.md` **retracted on 2026-08-24**. The mark is a **visual disambiguator and nothing else** — *which of these two*, never *whether this one counts*. Where both twins are catalogued, the old reading marked a retained card as deployable, which is the failure the convention exists to prevent |
| **CID / PSN** | Everything | **The roster check, every seating** |

**The PSN check stays mandatory even when the label is obvious** — not because labels are
worthless, but because **the roster is keyed on PSN, so permission is a PSN question.**
*"Read the serial, is it on the list"* is mechanical and auditable; *"that's the Lexar
red"* is a judgement made with a card already in the socket.

**Which pairs are genuinely identical is OPEN and gets settled as the sweep runs.** Record
it in the run notes when you meet one, and mark one of the pair.

> **Watch for, never yet observed: a duplicate PSN.** Several units here carry low
> sequential serials (`$0000_01C7`, `$0000_01C9`, `$0000_01F4`, `$0000_03FB`), which is
> what naive controller counters look like — so a collision is plausible. Free to catch:
> **reconcile physical cards handled against distinct PSNs captured.** A mismatch means
> PSN has stopped being a unique key for that pair; both then need a second discriminator
> before either is catalogued. Finding, not tidy-up.

**Closing the set (Stephen's proposal, adopted).** The sweep's byproduct is a census of
the drawer. Any physical card whose PSN matched no roster entry is uncatalogued by
definition → identify read-only, mark uniquely in violet, write its record. **No format
permission from this grant** — the roster closed when it was given.

### Not in the set at all — deploy-bound, already captured and leaving

`$0000_0E83`, `$0000_0C0E`, `$0000_0EAF` (Camera Plus) and `$3219_8E9E`, `$3189_9471`
(Lexar red). Fully captured in step 5; they are not catalog members, so the grant does
not reach them and does not need to.

> **Two record-keeping debts this resolution exposed, both container-side:**
> `samsung-gd4qt-128gb.md` **covers two physical units in one file** (`$C030_5565` in
> its `Unique ID`, `$4AC8_5F42` in its designator block), which the one-record-per-unit
> convention forbids — it owes a split to `samsung-gd4qt-128gb-4AC85F42.md`. And the
> **dead Kingston 2 GB is in hand with no record at all**, so nothing in the catalog
> documents why it is excluded. Both are punch-listed.

---

## ❓ Open questions — what this campaign is trying to settle

Questions, never predictions: an agent who knows what is expected explores toward confirming
it. `dual-agent-handoff` §5b's exploration derives from this list; measuring the CONTROL or
NEGATIVE limb of anything here is a deepening, not a new question.

1. **Is crossing 50's collapse caused by the worker-phase instrument, or did the rig change
   after crossing 49?** («#208»; `DOCs/Analysis/CROSSING-50-REGRESSION-CONTROL-2026-10-02.md`)
2. **If the instrument — which part of it:** the worker's writes, the observer's line, or what
   is left when both are off?
3. **At the multicog test-10 wedge, has the worker stopped, or did it answer a caller that never
   woke?** («#208»)
4. **Does a single-block read expiry leave the card between blocks** once the teardown reads
   the CRC the card still owes? («#209» — needs the NCO-starving hook, not the short-clock one)
5. **Does the cluster-boundary content failure recur** (write_integrity #10/#11, N·cluster+1)?
   Not reproduced 3 of 3 on `72eab45`. («#207»)
6. **Does the Lexar `$3354_9024`'s changed identify line** (`Class 10, U3, V30, SPI 25 MHz` →
   `Class 7, U0, V0, SPI 0 MHz`, first seen after crossing 49's hung run) **describe the card,
   or the read of it?**

*Parked, not this sprint:* the MISO presence-detection questions (empty-socket MISO level, the
15K pull-up at DIR=0, `flush_extra`'s separation, configuration order) — full text at `69d4f9c`
line 677; they need the neighbour-pin instrument, which is container-side and unbuilt.

---

## Index of spent blocks — one line each

Full text: `git show 69d4f9c:DOCs/Plans/ROUND-16-RUN-SHEET.md`, from the line named. What each
run observed is in `SOCKET-SHMOO-RUN-NOTES.md`.

| line @ `69d4f9c` | block — status as its own heading recorded it |
|---|---|
| 165 | RUN SHEET — CONTAINER HAND-BACK, 2026-08-30, session 104 |
| 312 | ENTRY BASELINE — the "before" limb of the four-wire sprint |
| 773 | Completed — status only |
| 794 | Step 2 — 16d: the speed-policy cell — ⏸ DEFERRED, DO NOT RUN — and it may now be moot |
| 824 | Step 3 — decide the policy — ⏸ STEPHEN'S CALL, deferred to Phase 6 |
| 848 | Step 5 — 16e: multi-card instance variance — COMPLETE (2026-08-21) |
| 892 | PHASE 1 — pre-parade discovery — COMPLETE 2026-08-22 |
| 915 | Phases 2–6 — not yours yet |
| 928 | PHASE 4 (was step 6) — 16c: the catalog sweep 🔴 RELEASE GATE — ⏸ NOT YET |
| 1031 | What "done" looks like |
| 1245 | 2d. CONTAINER FINDINGS FROM THE ARCHIVE — read at the NEXT crossing, do NOT interrupt for this |
| 1317 | 2e. A1.1's METHOD WAS NOT BUILDABLE — CORRECTED BEFORE YOU REACH IT |
| 1349 | 2f. THE INSTRUMENT'S MUTENESS IS DIAGNOSED AND A1.1 IS UNBLOCKED — `42b0caa` CROSSED THE DEBUG CAP |
| 1414 | 2g. RUN THIS UNATTENDED — THE WIRES-OFF LIMB. One command, no card change, no supervision. |
| 1469 | 2h. WIRES-LIFTED PROOF — forensics, then format, then read/write incl. HIGH SPEED |
| 1538 | 2i. THE WIRE COMPARISON — one short mix, run in BOTH conditions, same card |
| 1616 | 2j. RE-CERTIFY THE WIRING — A1.1 again, CARD OUT. Then hand back. |
| 2446 | PAUSED AWAITING STEPHEN — decision packet, 2026-08-28 ~09:10Z |
| 2506 | Container hand-back — 2026-08-28, session 102. STEP A, REDUCED. No card swap. |
| 2597 | Container hand-back — 2026-08-28, session 102b. STEP A CLOSE-OUT: one command, and it is my defect not yours. |
| 2668 | Container hand-back — 2026-08-28, session 102c. TWO ARMS, ONE CROSSING. Card may stay seated. |
| 2736 | Container ruling — 2026-08-28, session 102d. STEP A STANDS across `0511f6e`. |
| 2817 | Container hand-back — 2026-08-28, session 102e. THE EXPORT PATH EXISTS. Two arms, in this order. |
| 2887 | Container hand-back — 2026-08-28, session 102f. ARM 1 BANKED. Arm 2's hang is probably NOT NEW. |
| 2965 | Container hand-back — 2026-08-28, session 102g. ONE RUN. The B limb of a pair you already measured. |
| 3034 | Container hand-back — 2026-08-28, session 102h. TWO RUNS. No new code — the flags already exist. |
| 3102 | Container hand-back — 2026-08-29, session 103. QUEUED BEHIND THE BLOCK BELOW — do not start here. |
| 3110 | Container hand-back — 2026-08-29, session 103 (QUEUED). THE CRC SPRINT'S SILICON GATE. Four runs, strict order. |
| 3216 | Container hand-back — 2026-08-30, session 106. SPENT -- superseded, kept for status only. One precondition, then the same sweep twice. |
| 3329 | Container hand-back — 2026-08-30, session 106b. SPENT -- superseded, kept for status only. Card released. Then run the queued 103 block. |
| 3406 | Container hand-back — 2026-08-30, session 107. SPENT -- superseded, kept for status only. Supersedes 106b and the misfiled 107 brief. |
| 3508 | Container hand-back — 2026-08-31, session 107b. SPENT -- superseded, kept for status only. The C10 red was real; the hole is closed. |
| 3583 | Container hand-back — 2026-08-31, session 107c. SPENT -- superseded, kept for status only. multicog #13 has a cause. |
| 3644 | Container hand-back — 2026-08-31, session 107d. SPENT -- superseded, kept for status only. Stop waiting for the condition; create it. |
| 3714 | Container hand-back — 2026-08-31, session 107e. SPENT -- superseded, kept for status only. Refutation accepted; the probe now measures its own precondition. |
| 3792 | Container hand-back — 2026-08-31, session 107f. SPENT -- superseded, kept for status only. Stop arguing about the lock and read it. |
| 3853 | Container hand-back — 2026-08-31, session 107g. SPENT -- superseded, kept for status only. The before-limb, gated on the lock itself. |
| 3912 | Container hand-back — 2026-08-31, session 107h. SPENT -- superseded, kept for status only. Guard removed on the measurement. |
| 3974 | Container hand-back — 2026-08-31, session 107i. SPENT -- superseded, kept for status only. One regression gap closed, one experiment built. |
| 4051 | ROUND 17 — the CMD13 red/green pair, plus everything session 108 left unobserved |
| 4144 | ROUND 18 — C5 is runnable now, and it needs Stephen's hands |
| 4230 | ROUND 19 — three red/green pairs, and the one that shows a 512x addressing error |
| 4303 | ROUND 20 — two regressions, both mine, both fixed. Verify and re-arm. |
| 4378 | ROUND 21 — the red arm that could not be red, explained and replaced |
| 4446 | ROUND 22 — one line, one re-run |
| 4495 | ROUND 23 — both stops answered; the arm is re-cut on the right tests |
| 4553 | ROUND 24 — Experiment 1: does `mount_tests` fail COLD? |
| 4600 | ROUND 25 — Experiment 1b: the discriminator you offered |
| 4641 | ROUND 26 — the minimal reproducer, because the stall points name the fault |
| 4698 | ROUND 27 — probe v2: the phase v1 was missing |
| 4747 | ROUND 28 — the answer to what you stopped for, and the defect fixed |
| 4804 | ROUND 29 — is the chip slow, or is the output starved? |
| 4861 | ROUND 30 — a heartbeat that survives the stall, and one run that needs Stephen |
| 4917 | ROUND 31 — task #130: the first whole-transaction captures, READ then WRITE, EXPORTED |
| 4986 | ROUND 32 — separate the emitter from the transport, cheaply |
| 5047 | ROUND 33 — the control could not have failed, and the fault has an exact signature |
| 5120 | ROUND 34 — arm (c), the WRITE capture |
| 5181 | ROUND 35 — #132 / B1 + B1.1, the write launch. READY TO RUN, NOT YET FLIPPED. |
| 5337 | ROUND 36 — the v2 WRITE capture, so the cross-check has a same-vintage partner |
| 5380 | ROUND 37 — #132 UNBLOCKED. Fresh cycle, Stephen gone, run it in value order. |
| 5436 | Container hand-off — 2026-09-01, session 110. SPENT -- superseded, kept for status only. The instrument was inside the window it measures. It no longer is. |
| 5582 | BENCH RUN ORDER of 2026-09-01 — ALL FIVE RUNS COMPLETE. SPENT, collapsed 2026-09-03. |
| 5616 | BENCH RUN ORDER — 2026-09-03, CROSSING 5. SPENT — superseded by CROSSING 6 at the end of this file. Kept for status only. |
| 5835 | BENCH RUN ORDER — 2026-09-03, CROSSING 6. SPENT — superseded by CROSSING 7 at the end of this file. Kept for status only. |
| 5877 | RUN 1 — `fatchain`, and it answers your ROUND 54 question 1 |
| 5983 | BENCH RUN ORDER — 2026-09-04, CROSSING 7. SPENT — superseded by CROSSING 8 at the end of this file. Kept for status only. |
| 6141 | BENCH RUN ORDER — 2026-09-04, CROSSING 8. SPENT — superseded by CROSSING 9 at the end of this file. Kept for status only. |
| 6245 | ANSWERS TO YOUR THREE ROUND 57 QUESTIONS |
| 6290 | BENCH RUN ORDER — 2026-09-04, CROSSING 9. SPENT — superseded by CROSSING 10 at the end of this file. Kept for status only. |
| 6402 | BENCH RUN ORDER — 2026-09-04, CROSSING 10. SPENT — superseded by CROSSING 11 at the end of this file. Kept for status only. |
| 6406 | YOUR ROUND 60 IS THE BIGGEST RESULT OF THE CAMPAIGN, AND Q1 HAS AN ANSWER |
| 6520 | BENCH RUN ORDER — 2026-09-05, CROSSING 11. SPENT — superseded by crossing 12, kept for status only. |
| 6738 | BENCH RUN ORDER — 2026-09-05, CROSSING 12. SPENT — superseded by crossing 13, kept for status only. |
| 6743 | YOUR ROUND 62 WAS RIGHT TO REFUSE THE TABLE. HERE IS WHY, FROM SOURCE. |
| 6859 | BENCH RUN ORDER — 2026-09-05, CROSSING 13. SPENT — superseded by crossing 14, kept for status only. |
| 6864 | ROUND 63 CLOSED THE WEDGE. SAY IT PLAINLY BEFORE ANYTHING ELSE. |
| 6890 | ⚠ AND A THIRD READING YOUR ROUND 63 DID NOT NAME — because I had not written it down |
| 6955 | BENCH RUN ORDER — 2026-09-05, CROSSING 14. SPENT — superseded by crossing 15, kept for status only. |
| 7070 | BENCH RUN ORDER — 2026-09-05, CROSSING 15. SPENT — superseded by crossing 16, kept for status only. |
| 7174 | BENCH RUN ORDER — 2026-09-05, CROSSING 16. SPENT — superseded by crossing 17, kept for status only. |
| 7179 | TWO THINGS CLOSED IN ROUND 66, AND ONE OF THEM WAS MY PREDICTION |
| 7272 | BENCH RUN ORDER — 2026-09-05, CROSSING 17. SPENT — collapsed 2026-09-06. |
| 7284 | BENCH RUN ORDER — 2026-09-05, CROSSING 18. SPENT — collapsed 2026-09-06. |
| 7294 | BENCH RUN ORDER — 2026-09-05, CROSSING 19. SPENT — collapsed 2026-09-06. |
| 7303 | BENCH RUN ORDER — 2026-09-05, CROSSING 20. SPENT — collapsed 2026-09-06. |
| 7313 | BENCH RUN ORDER — 2026-09-05, CROSSING 21. SPENT — collapsed 2026-09-06. |
| 7323 | BENCH RUN ORDER — 2026-09-05, CROSSING 22. SPENT — collapsed 2026-09-06. |
| 7336 | BENCH RUN ORDER — 2026-09-06, CROSSING 23. SPENT — collapsed 2026-09-06. |
| 7353 | BENCH RUN ORDER — 2026-09-06, CROSSING 24. SPENT — collapsed 2026-09-06. |
| 7374 | BENCH RUN ORDER — 2026-09-06, CROSSING 25. SPENT — collapsed 2026-09-06. |
| 7395 | BENCH RUN ORDER — 2026-09-06, CROSSING 26. SPENT — collapsed 2026-09-06. |
| 7419 | BENCH RUN ORDER — 2026-09-06, CROSSING 27. SPENT — RAN 2026-09-06 (ROUND 78); RESULT NULL. Kept for status only. |
| 7603 | BENCH RUN ORDER — 2026-09-07, CROSSING 28. SPENT — ran runs 1, 2 and 3 — the card-free half; results at SOCKET-SHMOO-RUN-NOTES.md:30438. Superseded by crossi… |
| 7770 | BENCH RUN ORDER — 2026-09-07, CROSSING 29. SPENT — ran run 1, the witness calibration; results at SOCKET-SHMOO-RUN-NOTES.md:30769. Superseded by crossing 30.… |
| 7889 | BENCH RUN ORDER — 2026-09-07, CROSSING 30. SPENT — ran run 1, the enable-level sweep — EXPORT_CAP attempt 1 of 3 COMPLETED, attempts 2 and 3 HUNG; results at… |
| 8002 | BENCH RUN ORDER — 2026-09-07, CROSSING 31. SPENT — stopped on instruction; see crossing 32. |
| 8105 | BENCH RUN ORDER — 2026-09-07, CROSSING 32. SPENT — ran run 1 of 5, stopped on its own stop condition. Both defects it found are FIXED in 2b1ab0f; see crossin… |
| 8241 | BENCH RUN ORDER — 2026-09-07, CROSSING 33. SPENT — complete, no stop fired. Byte path settled, 50k soak clean. See crossing 34. |
| 8374 | BENCH RUN ORDER — 2026-09-07, CROSSING 34. SPENT — stopped at 3 of 12 on a section 4 hard stop. Run 1 gave the first wire-level truncation attribution. See c… |
| 8477 | BENCH RUN ORDER — 2026-09-07, CROSSING 35. SPENT — 12 of 12 clean. A cycle is a RECOVERY, not a preparation. See crossing 36. |
| 8573 | BENCH RUN ORDER — 2026-09-07, CROSSING 36. SPENT — ran in full, 4 arms of 4. The WORKER COG is the component: arm C (+worker, no card, no streamer) truncated… |
| 8676 | BENCH RUN ORDER — 2026-09-11, CROSSING 37. SPENT — BOTH SECTIONS RAN, BOTH NEGATIVE ON THEIR PRE-REGISTERED EXPECTATIONS. Notes 475a246 + 1f15dbc. SECTION B:… |
| 8806 | BENCH RUN ORDER — 2026-09-12, CROSSING 38. SPENT — superseded by crossing 39, kept for status only. |
| 8989 | BENCH RUN ORDER — 2026-09-12, CROSSING 39. SPENT — RAN as session 149 (6fe3820): the signature reproduced 4 for 4 (21 for 21); format-proximity and worker de… |
| 9149 | BENCH RUN ORDER — 2026-09-12, CROSSING 40. SPENT — RAN as session 149 (b9ce7ef): mailbox check ELIMINATED on the failing suite; cog-shape split HOLDS on toda… |
| 9247 | BENCH RUN ORDER — 2026-09-12, CROSSING 41. SPENT — RAN as session 150 (301aada): init failed exactly where cog 0 ran the suite observer, 14 of 14, both passe… |
| 9356 | BENCH RUN ORDER — 2026-09-12, CROSSING 42. SPENT — RAN as session 150 (6a62fca): the fix and the mimic both fired in both passes; mount_tests mounted, then h… |
| 9452 | BENCH RUN ORDER — 2026-09-12, CROSSING 43. SPENT — RAN as session 150 (8d83e9d): E1, the first program after the cycle, STALLED; E2 stalled too; 98.167 s per… |
| 9533 | BENCH RUN ORDER — 2026-09-13, CROSSING 44. SPENT — RAN as session 150 (ed968e0): NO suite failed at mount (mount_tests 48/48); 13 of 29 pass, 16 fail; six sh… |
| 9601 | BENCH RUN ORDER — 2026-09-13, CROSSING 45. SPENT — RAN as session 150 (86ff8fe): dirhandle first after a cycle PASSED 25/25, no desync; wake accounting not e… |
| 9664 | BENCH RUN ORDER — 2026-09-13, CROSSING 46. SPENT — RAN as session 150 (5f44c36): 5 pass, 2 complete with fails, 9 stall; not by suite, not by position. |
| 9747 | BENCH RUN ORDER — 2026-09-13, CROSSING 47. SPENT (PARTIAL) — RAN as session 150 (443cc72): pairs 1-8; green 8c8b30d stalls 3 of 7, dca12da 4 of 7 — not our c… |
| 9837 | BENCH RUN ORDER — 2026-09-22, CROSSING 48. SPENT — RAN as session 151 (0102de6): 13 of 15 readings (1b, 4d lost to a host download false-abort); guard never… |
| 9954 | BENCH RUN ORDER — 2026-09-23, CROSSING 49. SPENT — RAN as session 151 (4788b06): stopped at run 8 by its own rule. write_integrity 13/13 ×3 («#207» non-repro… |
| 10075 | BENCH RUN ORDER — 2026-09-23, CROSSING 50. SPENT — RAN as session 151 (e309a62): 10 of 15 runs die early on 6cc9a61 — every multicog build (7/7, worker-debug… |
| 10182 | BENCH RUN ORDER — 2026-09-23, CROSSING 51. **SUPERSEDED 2026-10-02 — NEVER FLIPPED, NEVER RAN.** Its bisect had no control arm; replaced, on Stephen's ruling, by a combined crossing with `-D NO_PHASE_INSTRUMENT` as the control (`69d4f9c`, `DOCs/Analysis/CROSSING-50-REGRESSION-CONTROL-2026-10-02.md`). |

---

# ⭐ BENCH RUN ORDER — 2026-10-02, CROSSING 52. *** THIS IS THE ORDER ***

**PLAN ITEM:** «#208» — plan §10: is crossing 50's collapse the worker-phase instrument or the rig, then the runs crossing 49 never reached.

**ROOT CAUSE:** DOCs/Analysis/CROSSING-50-REGRESSION-CONTROL-2026-10-02.md §5 — **not named; this crossing is a DISCRIMINATION
with a named product: which of three readings §5 pre-registers.** Container measurement ruled out the debug-data cap and
«#167»'s power-cycle effect, and found that crossing 51 (superseded, never run) had no control arm. This crossing has one:
`-D NO_PHASE_INSTRUMENT` builds **byte-for-byte what crossing 49 ran** (md5-verified for every binary below).

**SHA to run:** all three of `git log --oneline -1 -- src/ diagnostic-tests/`, `git log --oneline -1 -- src/micro_sd_fat32_fs.spin2`
and `git log --oneline -1 -- src/regression-tests/` must print **`69d4f9c`**. Anything else: stop, hand back without running.

**BUILD:** the harness's ordinary suite build, plus the `-D` symbols exactly as written per run. ⛔ No `--stack-report`.

⚠ **POWER-CYCLE THE BOARD FIRST.** The first program after it is the identify:
`./run_test.sh ../src/UTILS/SD_card_identify.spin2` (read-only; no reformat before it).

**CARD: the RED Lexar A1 V30 U3 64GB (`$3354_9024`)**, seated. Identify by PSN before anything writes, and **record the identify's
L2 line verbatim** (open question 6: it read `Class 7, U0, V0, SPI 0 MHz` after crossing 49's hung run, where it had read `Class 10,
U3, V30, SPI 25 MHz`). Format authority: Stephen 2026-09-12 (every catalog card except `$0000_0E2F`) and 2026-09-23 01:11Z for this
card.

⛔ **Every command is one bare allowlisted call from `tools/`**: `./run_regression.sh --reformat-only` (checked) before **every**
run, then `./run_test.sh ../src/regression-tests/<suite>.spin2 [-D …] -t N`. Never chain, never parallel, no re-runs (a download
that dies before the first test line is re-issued once and counted as a host fault).

⭐ **BOARD TIME: about 15 minutes on the longest branch, and 5 on the shortest.** The STEP 1 table decides which.

---

## THE TWO SHAPES — read every multicog run as one of these, never as pass/fail

| shape | what the log shows |
|---|---|
| **S50** (crossing 50's) | the last line printed is in tests **#1-#9**, AND the observer prints **no `* SUITE STACK: t=` tick after `t=0s`** |
| **S49** (crossing 49's) | reaches **`Test #10: Launch workers for stress test`** (and wedges there, or goes on to pass), AND the observer **keeps ticking** every 5 s |
| *other* | anything else — copy the last 15 lines verbatim; it counts as neither |

⛔ **multicog wedging at test #10 is NOT a failure of this crossing** — it is «#208» itself, and it happened on the control build
in crossing 49 twice. A 20 s timeout on an S49 run is the expected end of that run.

## STEP 1 — ALWAYS: the control against the instrument (4 runs, ~3 minutes)

| # | suite / arm | `-t` | THE READING to copy into the hand-back |
|---|---|---|---|
| 1a | `SD_RT_multicog_tests -D NO_PHASE_INSTRUMENT` — **arm 0, the control** (first program after the identify) | 20 | the shape; the test number and last line; every observer tick line |
| 1b | `SD_RT_multicog_tests` — **arm 1, the instrument** | 20 | the shape; the same; **and every `WORKER:` line** |
| 1c | `SD_RT_multicog_tests -D NO_PHASE_INSTRUMENT` | 20 | as 1a |
| 1d | `SD_RT_multicog_tests` | 20 | as 1b |

### Then branch — the bench applies this table itself, without asking

| step 1 reads | branch | do next |
|---|---|---|
| **1a or 1c is S50** (the control collapsed) | **R — the rig or card changed; the instrument is CLEARED** | **skip steps 2 and 3.** Run the identify once more and `SD_RT_crc_validation_tests -D NO_PHASE_INSTRUMENT -t 40` once (md5-identical to its pre-instrument build) (crossing 50's cleanest suite), then hand back |
| 1a and 1c are both S49, and **1b or 1d is S50** | **I — the instrument is the cause** | STEP 2, then STEP 3 |
| all four are S49 | **N — crossing 50 not reproduced** | skip STEP 2; go to STEP 3. 1b/1d's `WORKER:` lines at the wedge are «#208»'s phase reading — copy every one |
| any *other* | — | STEP 3 only if both 1a and 1c are S49; otherwise hand back after step 1 |

## STEP 2 — ONLY on branch I: which part of the instrument (4 runs, ~3 minutes)

| # | suite / arm | `-t` | THE READING |
|---|---|---|---|
| 2a 2b | `SD_RT_multicog_tests -D SD_NO_PHASE_WRITES -D OBS_NO_PHASE_LINE` (both halves off; **still carries 653 bytes** of instrument code and data) | 20 | the shape |
| 2c | `SD_RT_multicog_tests -D SD_NO_PHASE_WRITES` (the worker's writes off) | 20 | the shape; the `WORKER:` lines (they should read `phase=idle doneSeq=0 marks=0` on every tick) |
| 2d | `SD_RT_multicog_tests -D OBS_NO_PHASE_LINE` (the observer's line off) | 20 | the shape; no `WORKER:` line should appear |

## STEP 3 — the runs crossing 49 never reached, all on the CONTROL build (6 runs, ~8 minutes)

Every binary here is md5-identical to its pre-instrument build, so these results compare directly with crossing 49.

| # | suite / arm | `-t` | decision it feeds | THE READING |
|---|---|---|---|---|
| 3a | `SD_RT_stress_tests -D NO_PHASE_INSTRUMENT` | 40 | «#197» normal | totals; the `WORKER STACK 0:` line |
| 3b | `SD_RT_raw_sector_tests -D NO_PHASE_INSTRUMENT` | 15 | «#198»/«#200» normal | totals |
| 3c | `SD_RT_multiblock_tests -D NO_PHASE_INSTRUMENT` | 15 | «#198»/«#200» normal | totals; any failing test's `status`/`lastRawSectorCount=` line |
| 3d | `SD_RT_async_tests -D NO_PHASE_INSTRUMENT` | 60 | «#197» helper stack guard | totals; the `WORKER STACK 0:` line |
| 3e | `SD_RT_multicog_tests -D NO_PHASE_INSTRUMENT -D MC_ARM_STACK_OVERRUN` | 20 | «#197» ERROR | the `WORKER STACK 2: … guard=…` line (expected `guard=BROKEN`, which scores as a fail), the `worker_buffers guard` line, totals |
| 3f | `SD_RT_multicog_tests -D NO_PHASE_INSTRUMENT -D MC_ARM_WORKER_TIMEOUT` (**last** — it can wedge) | 60 | «#197» EDGE | the `TIMEOUT`, `still in a driver call` and two `EDGE ARM:` lines; whether END_SESSION is reached |

⛔ **Do not stop at a failure — each die point is the datum.** Let each dead run reach its `-t`; the next download resets the P2.

## Pre-registered readings for step 3 — the container decides from these, the bench copies them

| run | reading | means |
|---|---|---|
| 3a, 3d | totals green, `WORKER STACK 0: … guard=intact` | «#197» normal met on that suite |
| 3b, 3c | totals green | «#198»/«#200» normal met |
| 3e | `guard=BROKEN` and `worker_buffers guard` intact | «#197» error met; `guard=intact` → report the depth line (`MC_ARM_DEPTH` retune) |
| 3f | TIMEOUT + still-in-a-driver-call + both `EDGE ARM:` pass + END_SESSION | «#197» edge met; it wedging at test 10 first is «#208» again — record it as that |

Known framework behaviour, NOT findings: `[exec=N decl=1]` on passing tests; `rxTimeouts=not-built` on multicog's `WORKER:` line; INIT lines for cogs 3-5 at test 5.

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ No error_injection: its two "streamer expiry" groups use the short-clock hook, which cannot cause an expiry (plan §11);
they wait for «#209»'s NCO-starving hook. ⛔ No recovery: test 8's before-measurement (−7/−7) is already taken. ⛔ No seek,
guard_limb, crc_validation (except branch R's single check): crossing 50 already read them clean. ⛔ No gate 1, no card swap,
no `--stack-report`, no source change.

## The seven attributes

**purpose** discrimination (product: R / I / N, then which part on I) plus crossing 49's unreached normal/edge/error readings ·
**hardware risk** none beyond formatting the Lexar (authorised) · **who can observe** the bench agent alone · **runs that carry
state** none (checked reformat before every run) · **run length** ≤ 60 s each; 6 runs on R, 10 on N, 14 on I · **repeatability**
every step-1 arm twice, interleaved, so drift across the visit shows · **variant matrix** one SHA; arms 0 and 1 always, three
bisect arms on I only.

## Read into the hand-back

One row per run: order · arm · UTC start · whether it was the first after the cycle · **shape** (S50 / S49 / other) · die point
(test number, last line, last tick time) · log name. Then **the branch taken and why, in one line**. The identify's L2 line, versions
once, the false-abort count.

⭐ **And one rig-state request, from the container:** `.claude/rig-state`'s single `updated:` block still carries crossing 48's
and 49's close records inside it. Under central v14 (`dual-agent-handoff` §9) it is a current-state record and holds ONE moment —
please collapse it to the present when you write it at this crossing's close. (It is yours; the container does not write it.)

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, the branch, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.
