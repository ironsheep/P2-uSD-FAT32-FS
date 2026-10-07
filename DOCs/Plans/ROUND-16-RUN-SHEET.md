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

1. ~~Is crossing 50's collapse caused by the instrument, or did the rig change?~~ **Not reproduced
   in crossing 52** (0 of 4: two control, two instrument runs). Between crossings 50 and 52 the host's
   `pnut-term-ts` went 1.0.10 → 1.1.1 and the Lexar's identify L2 line returned to normal. Neither is
   claimed as the cause.
2. ~~Which part of the instrument?~~ Moot unless 1 reproduces.
3. **At the multicog test-10 wedge, has the worker stopped?** *Crossing 52 1b: NO.* `marks` climbed
   69 → 85 → 105 and the waiting seq advanced 16 → 20 → 25. Every open sat in `read-dir` on sector
   38_072, the root directory's first sector. The worker is serving commands at about 1 per second,
   each stuck on the root read. **Open now: why the root read fails (`-3`/`-7`) from test 8 on, why the
   card then will not init until a power cycle, and why the control's test 8 got a clean `-40`
   instead.** («#208»)
4. **Does a single-block read expiry leave the card between blocks** once the teardown reads
   the CRC the card still owes? («#209» — needs the NCO-starving hook, not the short-clock one)
5. **Does the cluster-boundary content failure recur** (write_integrity #10/#11, N·cluster+1)?
   Not reproduced 3 of 3 on `72eab45`. («#207»)
6. **Does the Lexar `$3354_9024`'s changed identify line describe the card, or the read of it?**
   It read `Class 7, U0, V0, SPI 0 MHz` after crossing 49's hung run, then back to `Class 10, U3,
   V30, SPI 25 MHz` at crossing 52's first identify after a power cycle. So the bad reading tracks
   the state a hung run leaves behind, not the card.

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
| — | BENCH RUN ORDER — 2026-10-02, CROSSING 52 (at `44d7de2`). SPENT — RAN as session 152 (`6527639`): step 1 only. No run was S50, so crossing 50's collapse was not reproduced in 4 runs (2 control, 2 instrument). 1a control 14/16 (`-40` ×3 at test 8); 1b instrument wedged at test 10 with every open stuck reading the root-dir sector 38_072, after which the card would not initialise until a power cycle; 1c/1d both 16/16. The bench scored 1a *other* and handed back. ⛔ That was the brief's defect, not the bench's: S49's "observer keeps ticking" cannot be seen on a run under 5 s. Read correctly, the branch was N, and step 3 is re-issued as crossing 53. |
| — | BENCH RUN ORDER — 2026-10-03, CROSSING 53 (at `ce58678`, src `69d4f9c`, control build throughout). SPENT — RAN as session 152 (`f8c2524`). **Met:** stress 5/5 and async 13/13 with `WORKER STACK 0 … guard=intact` («#197» normal); raw_sector 14/14 («#198»/«#200» normal); the timeout arm 16/16 with TIMEOUT, still-in-a-driver-call and END_SESSION, and its two `EDGE ARM` sub-checks passed silently (`[exec=5 decl=5]`; `evaluateSubValue` prints only on failure, so the brief's "two `EDGE ARM:` lines" was a mis-registered reading) («#197» edge). **Findings:** multiblock 8/11, the same as crossing 50, now on the control build (#9 no result, #10 setup failed, #11 first write `-5`): every write after test 8's injected mid-stream rejection fails, and these tests have never passed in any log that carries them. The overrun arm wedged at test 14 with the observer silent after t=0 (the S50 signature), before any guard line printed. No reformat failed to init. |
| — | BENCH RUN ORDER — 2026-10-03, CROSSING 54 (at `365e138`, default build). SPENT — RAN as session 152 (`be0e178`). **Verified:** «#211» (multiblock 10/10 ×2, #8 `-4`/`2`, the `$FD` test `stop=1`); «#212» (`guard=BROKEN`, END_SESSION, `worker_buffers` intact — `checkGuard` prints only on a violation); «#209»'s real single-block stall (recovery #8 pass, mid-block `0`); multicog READ-BACK `28 of 28 match` 3 of 3 (H1 out). **Findings:** a short-clocked burst leaves the bus misframed — R1 `$0F`, `$4F`, CMD12 `$F0` (a clean `$00` four bits out of step) — recovery #9 `-7`; error_injection's misaligned read broke everything after it, controls included, so the stall group's reading was contamination; the card would not init after error_injection until a cycle. multicog 7b: stress `-3` on all three workers with every counter 0, then `error()`/`unmount()` `-3`. ⛔ The brief's own defects: "observer ticking" again asked of a run under 1 s, and multiblock's test count was named 11 (it is 10). Analysis `DOCs/Analysis/POST-FAULT-CARD-STATE-2026-10-03.md` §5 (H4, the half-byte slip). |
| — | BENCH RUN ORDER — 2026-10-03, CROSSING 55 (at `f6bcc98`, default build). SPENT — RAN as session 152 (`5050b59`). **The CMD18 stall group passes** run first — «#198»'s CS-before-stop fix and the changelog's "no longer leaves the card mid-stream" are MEASURED. **A whole-byte short clock recovers** (`RC_ARM_SHORT_CLOCK_16`: armed `-4` R1 `$00`, recovery `0` R1 `$00`), so the half-byte PHASE is the mechanism (analysis §6, H4′). multicog 16/16 ×3, no `-3`, no R1 captured. Misaligned read fails as c54; misaligned write's armed and `$FD`-stop checks now pass (its control is broken by the read group before it). No reformat failed; error_injection ran last, so its card-kill was not tested. |
| — | BENCH RUN ORDER — 2026-10-04, CROSSING 56 (at `d8b788e`, default build). SPENT — RAN as session 153 (`45e0e9d`). **H4′ measured on four arms:** 24 withheld persists (armed `-7` R1 `$0F`, recovery `-7` R1 `$4F`), 32 recovers (armed `-4`, recovery `0` R1 `$00`). **A remount realigns** (unmount `-7`, mount `0`, recovery `0`). The closing reformat straight after error_injection initialised (S3 not reproduced); #41/#42 as c55. multicog 16/16 ×3, no `-3`. Read into analysis §7, which then found spec §7.2 against a card-side slip and named H5 (the host's MOSI shifter). |
| — | BENCH RUN ORDER — 2026-10-04, CROSSING 57 (at `b165fe9`). SPENT — RAN as session 153 (`899ecd5`). **H5 CONFIRMED:** the MOSI-rebuild arm recovered the 8-withheld slip 10/10 (`marker=1`, armed `-4` R1 `$00`, recovery `0`) against a same-session control that reproduced it (`-7` `$0F`/`$4F`); #41 passed under the arm; #42 failed a new set (H5w, the write path's MISO, named by reading). The default error_injection HUNG after #22 (S9, analysis §8). Every md5 pair differed. Fixed at root in `6fd3172`. |
| — | BENCH RUN ORDER — 2026-10-04, CROSSING 58 (at `0d6d30f`, build `6fd3172`). SPENT — RAN as session 153 (`93d62ae`). **ALL GREEN, the fix VERIFIED:** error_injection 42/42 ×2 (#41 and #42 pass for the first time), recovery 10/10 at 8 and 24 withheld (armed `-4`, recovery `0`), multiblock 10/10, multicog 16/16. S9 did not recur. «#209» closed. |
| — | BENCH RUN ORDER — 2026-10-04, CROSSING 59 (at `18bd923`, sealed `6fd3172`). SPENT — RAN as session 153 (`65f6aea`), transcript `sweep_261004-181324.txt`. **Gate 1 on the RED Lexar NOT certified: `FAILED SUITES (2)`** — fatchain #1 one-bit flip (`$E5`→`$F5`, byte 14 of one cluster-1 sector), stress silent after cog-3 `MAILBOX DESYNC` (echo = sent). 27 green, 634/1, audit 23/23. Analysis `DOCs/Analysis/GATE1-LEXAR-FAILURES-2026-10-05.md`. Card 2 not run; certification restarts on both cards after the fixes. |
| — | BENCH RUN ORDER — 2026-10-05, CROSSING 60 (at `2dc5d9d`). SPENT — RAN as session 153 (`92d62e8`). **The card STORES a bad-CRC write with CMD59 off (status `0`, token `$05`) and DISCARDS it with CMD59 on (`-5`, `$0B`).** stress with the attention probe 5/5 ×3, self-test `1 1 0`, every probe `0`, no desync — the stall did not reproduce. fatchain 2/2. Stephen ruled Option A; landed `b45c340` (TD-011). |
| — | BENCH RUN ORDER — 2026-10-05, CROSSING 61 (at `c82b699`, sealed `b45c340`). SPENT — RAN as session 153 (`270b669`), transcript `sweep_261004-221003.txt`. **Every named CRC reading fired as pre-registered** (OFF stores; ON 1-bad re-sent and stored; ON every-bad `-5` `$0B` seed kept; CMD24 refusal re-sent; ON after mount; OFF after `stop()`). **Gate 1 NOT certified: `FAILED SUITES (4)`, all silent 0/0 at 121 s** — multicog (worker `-40`, then ~1 KB of raw bytes every 5 s), cogcwd (WEDGE on cmd 35 seq 51, worker frozen at `dispatch`), stress (silent at #1), defrag (cut mid-line). Suites 1-23, 26, 28 green, 600/0. Worker stack deepest 166/256, as before. |
| — | BENCH RUN ORDER — 2026-10-05, CROSSING 62 (at `6dc7fda`, build `34362c7`). SPENT — RAN as session 153 (`77e60d4`). **7 of 8 green within 5.2 min of a cycle — position is OUT.** The one failure: cogcwd on the CRC-on default, wedged in #4 at 1.6 min (cog 1 on cmd 35 seq 125, `phase=dispatch cmd=35` frozen); its CRC-off twin 5/5. multicog, stress, defrag green on both arms; md5s differ. Analysis §6-§7. |
| — | BENCH RUN ORDER — 2026-10-05, CROSSING 63 (at `bc6f8fa`, build `05f0e66`). SPENT — RAN as session 154 (`75d17ac`). **6 of 6 green, NO wedge** — cogcwd 5/5 ×5 (3 default, 2 CRC-off), stress 5/5, desyncs 0, all 3.5-5.2 min (lower bound) after a cycle. The `cog=running` field and live phases print; no `wrh-*` phase ever printed. Defect stays open. Analysis §8. |
| — | BENCH RUN ORDER — 2026-10-05, CROSSING 64 (at `1264baa`, build `05f0e66` + md5-gated OLD tree `8213362`). SPENT — RAN as session 154 (`0acff86`). **Lexar 16/16, NO wedge** (cogcwd 12/12, 7 inside 3.5 min of the cycle). **Violet `$0000_0F14`:** OLD 12/13 ×4 — #13 only, a count-vs-status artifact of the arm's build (the container's error), every content test passed; SCK-ONLY and TODAY 13/13 ×4; cogcwd 5/5 ×3. «#207» positive control did NOT fire. Analysis §10. |
| — | BENCH RUN ORDER — 2026-10-05, CROSSING 65 (at `1305688`, sealed `05f0e66`). SPENT — RAN as session 154 (`79ce95e`), transcripts `sweep_261005-135153.txt` / `sweep_261005-143437.txt`. **Gate 1 NOT certified on either card:** Lexar `FAILED SUITES (4)` 572/3, Gigastone 8GB `FAILED SUITES (15)` 293/1. **«#208» caught as `cog=STOPPED` twice** (Lexar multicog at `dispatch cmd=30`; 8GB cogcwd at `read-fat`); six cogs `INIT $0 $0` in 91 ms; impossible counter values. Lexar CRC readings all as worded; 8GB none reached. Analysis §11. |
| — | BENCH RUN ORDER — 2026-10-06, CROSSING 66 (at `99ec9d0`, `d89d78c`, driver `05f0e66`). SPENT — RAN as session 154 (`ae0368b`). Self-test 3/3. 8GB `FAILED SUITES (14)`, **Lexar `FAILED SUITES (19)`** (c65 same driver: 4). Watch tripped in failing AND passing suites; impossible values are image words read at unaligned offsets; corruption reaches cog 0. Ledger "Crossing 66". |
| — | BENCH RUN ORDER — 2026-10-06, CROSSING 67 (at `1b52741`, `aaf9ac7`). SPENT — STOPPED at Part 0 per the sheet (`ffde124`): the pin watch keyed on "high", and **P15 idles HIGH on this rig** (adapter pull-up; P14 idles low) — read 3 ms after a cycle, no driver. All seven mailbox rules fired as planted; `PREVIOUS SAMPLE` line works. Probe and parade not run. Fixed in `3122985` (departure from idle level). |
| — | BENCH RUN ORDER — 2026-10-06, CROSSING 68 (at `7c7cc63`, `3122985`). SPENT — RAN as session 154 (`55efc85`). Self-test 3/3; **align probe 16/16** (unaligned block transfers and longmove exact). Lexar **`FAILED SUITES (22)`**, closing audit REPAIRS NEEDED (FSInfo free count). No FOREIGN PIN in any reporting suite. Failures scale with the read-only observer (4 → 19 → 22); cog 0 computes wrongly. Ledger "Crossing 68" (candidate C8, the clock). |
| — | BENCH RUN ORDER — 2026-10-07, CROSSING 69 (at `f9a5b1f`, driver `05f0e66`). SPENT — RAN as session 154 (`1310880`). **350 MHz 12 of 12 died silent; 250 MHz 12 of 12 reached totals, Fail 0**; `clkfreq` matched every arm. Stephen: the clock is the lever, not the cause. **Confounded** — the arms also differ in MISO sample mode (on-edge at hp=7, pre-edge at hp=5). Ledger "C8" and its 2026-10-07 reading. |
| — | BENCH RUN ORDER — 2026-10-07, CROSSING 70 (at `cb5423a`, `faef77f`). SPENT — RAN as session 154 (`17e8b63`). **Sample mode is not the lever**: 250-ON clean 4/4, 350-PRE cogcwd clean 2/2 / stress died 2/2. Image diffs: no illegitimate code write. **Cog 0 dies silently during `freeSpace()`'s FAT scan**; the suites only look dead at their end. Ledger "Crossing 70". |
| — | BENCH RUN ORDER — 2026-10-07, CROSSING 71 (at `b7f07e2`). **SUPERSEDED — NEVER FLIPPED, NEVER RAN.** Stephen held the inward line of reasoning: anchor on the last known-good state. Replaced by crossing 72, the known-good swap (`811d33d`, `DOCs/Analysis/KNOWN-GOOD-DIFF-2026-10-07.md`). Its second witness stays in the harness. |
| — | BENCH RUN ORDER — 2026-10-07, CROSSING 72 (at `6572475`, src `811d33d`). SPENT — RAN as session 154 (`71370b3`), 9 of 12. **V170 never mounted (4/4) — the swap measured nothing**; TODAY lost cog 0 three times (`OBSERVER DOWN`: STOPPED ×1, hung ×2); one +1 written into framework bytecode; cog 0's stack shows a ~32-deep call chain. The card then would not initialise (3 × `FORMAT FAILED`); runs 10-12 not run. `DOCs/Analysis/KNOWN-GOOD-DIFF-2026-10-07.md` §2d. |
| — | BENCH RUN ORDER — 2026-10-07, CROSSING 73 (at `eb57348`, src `0f6f7f8`). SPENT — RAN as session 154 (`096ced2`), 8 of 8; card recovered after the cycle. **V170 `mount()` -7 in 4/4: v1.7.0 cannot read the MBR on the Lexar** (init succeeds; v1.7.0 was never certified on this card and predates the `+5` read pad) — the swap is invalid on this card. TODAY 0/4 totals; no top-method guard fired. **No further crossing is authored: per Stephen's 2026-10-07 ruling the bench next runs as ONE proof crossing after the ledger closes.** `KNOWN-GOOD-DIFF` §2e. |
| — | BENCH RUN ORDER — 2026-10-07, CROSSING 74 (at `c5592fb`, src `0f6f7f8`). SPENT — RAN as session 154 (`697ec9c`), 8 of 8, Gigastone 8GB `$0001_B9D5` (identify verified; a PropPlug drop-out fixed by reseat). **V170 `mount()` -7 in 4/4 on the card v1.7.0 was certified on (574/574, 08-12)** — the environment changed since certification; the rig's capture fixtures (V2 mirror harness on P58-P61) named as candidate R7. TODAY 0/4 totals; no guard fired. `UNIFIED-SYMPTOM-CAUSE-MAP` S27. |
| — | BENCH RUN ORDER — 2026-10-07, CROSSING 75 (at `a3659fc`, src `0f6f7f8`, wires OFF). SPENT — RAN as session 154 (`44e8568`), 8 of 8. **R7 confirmed: v1.7.0 mounts 4/4 with the capture wires off** (-7 with them on). **v1.7.0 also loses cog 0** (OBSERVER DOWN ×3), 0/8 totals → R1's trigger is not the driver diff. First guard line: `cog 0 (the observer) LEFT ITS TOP METHOD`. `UNIFIED-SYMPTOM-CAUSE-MAP` §2a. |
| — | BENCH RUN ORDER — 2026-10-07, CROSSING 76 (at `d87db1e`). SPENT — RAN as session 154 (`795644b`), 6 of 6. **The FULL certified v1.7.0 tree (no observer) died in 2 of 4** (same read_write binary: 49/0 once, silent once; directory decimal flood) → **toolchain or rig**, not the driver diff, not the harness. TODAY: suite cog STOPPED ×6, stack guard broken, `WORKER COG 2 LEFT fs_worker()`. `UNIFIED-SYMPTOM-CAUSE-MAP` §2b. |

---

# BENCH RUN ORDER — 2026-10-07, CROSSING 76. SPENT — see the status table.

**PLAN ITEM:** «#208», «#205» — the FULL known-good tree. Crossing 75: with the wires off v1.7.0 mounts, and
**v1.7.0 still loses cog 0** under today's harness — so R1's trigger is in what both arms shared: today's harness /
observer, the debugger configuration, the toolchain, or the rig. This crossing removes the harness too.

**ROOT CAUSE:** DOCs/Analysis/UNIFIED-SYMPTOM-CAUSE-MAP-2026-10-07.md sec 2a — R1's trigger, candidate set
{harness/observer, toolchain, rig}. Readings below name which.

**ARMS:**
- **FULL-V170** — the whole v1.7.0 tree: its driver, its suites (tests run ON cog 0, no observer, no continuous
  poll) and its framework, built by its own `run_test.sh` with today's pnut-ts. Gitignored, so gated by md5:
  `md5 -q ../.claude/v170-full/src/micro_sd_fat32_fs.spin2` must print **`6cfbc8c48a856ebd2f6bb24de30b7f82`**
  (= `git show v1.7.0:src/micro_sd_fat32_fs.spin2`). Container verified: read_write, directory and defrag compile
  (54,443 / 48,922 / 48,692 bytes).
  **Run it from its own tree:** `cd ../.claude/v170-full/tools && ./run_test.sh ../src/regression-tests/<suite>.spin2
  -t N` — its log lands in `.claude/v170-full/tools/logs/`.
- **TODAY** — the ordinary build, from `tools/`, as crossings 73-75. SHA: `git log --oneline -1 -- src/
  diagnostic-tests/` must print **`0f6f7f8`**.

**RIG:** wires OFF, as crossing 75 (P61→P57 jumper `unknown:`, do not ask). **CARD:** Gigastone 8GB `$0001_B9D5`,
seated. Reformat before every run with the MAIN tree's `tools/run_regression.sh --reformat-only`.

⚠ **Ask Stephen for a power cycle first.** ⭐ **BOARD TIME: about 20 minutes** — 6 runs.

⛔ One bare call per command. Never chain, never parallel, no re-runs. Do not stop at a test failure; stop and
hand back if two reformats in a row print `FORMAT FAILED`.

## THE RUNS

| # | suite | arm | `-t` |
|---|---|---|---|
| 1 | `SD_RT_read_write_tests` | FULL-V170 | 180 |
| 2 | `SD_RT_read_write_tests` | TODAY | 180 |
| 3 | `SD_RT_directory_tests` | FULL-V170 | 120 |
| 4 | `SD_RT_defrag_tests` | FULL-V170 | 120 |
| 5 | `SD_RT_read_write_tests` | FULL-V170 | 180 |
| 6 | `SD_RT_read_write_tests` | TODAY | 180 |

## Pre-registered readings

| reading | means |
|---|---|
| FULL-V170 reaches totals in every run (END_SESSION, `Tests - Pass`) where TODAY does not | **the harness/observer since 08-30 is R1's trigger** — H1/H2/H3, not the driver, not the toolchain, not the rig |
| FULL-V170 dies too (no totals, silent, garbled) | **the toolchain or the rig** — neither the driver diff nor today's harness; next: the unknown jumper and the compiler |
| FULL-V170 reaches totals with individual test FAILs | record them; failures are not deaths — the reading is totals vs silence |

## Read into the hand-back

The md5 gate result. One row per run: order · suite · arm · UTC start · totals or die point · log path. Versions once.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

---

# BENCH RUN ORDER — 2026-10-07, CROSSING 75. SPENT — see the status table.

**PLAN ITEM:** «#208», «#205» — the NO-WIRES run. Crossing 74: v1.7.0 could not read sector 0 on the card it was
certified on (Gigastone 8GB, 574/574 at 350 MHz, 2026-08-12), so the environment changed since certification.
Candidate R7: the capture fixtures on the SD lines. **Stephen, 2026-10-07: "wires are off, ready for no-wires run."**

**ROOT CAUSE:** `DOCs/Analysis/UNIFIED-SYMPTOM-CAUSE-MAP-2026-10-07.md` S27 / R7 — candidate. This crossing tests it.

**RIG CHANGE TO RECORD FIRST (bench-owned `rig-state`):** the capture wires are OFF — asserted: Stephen @ this
session. Replace the [fixtures] V2-mirror line accordingly; record exactly what he says was removed if he names it.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`0f6f7f8`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`0f6f7f8`** (crossing 73/74's builds, unchanged).

**BUILD:** **TODAY** (no `-D`) and **V170** (`-D SD_TEST_KNOWN_GOOD`), 350 MHz, exactly as crossing 74.

**CARD: Gigastone 8GB `$0001_B9D5`** — seated since crossing 74, EDGE socket. Format authority: Stephen 2026-09-12.

⚠ **Ask Stephen for a power cycle first** (the rig was just handled). Run 1's reformat is the first program after it.
**Stop and hand back** if two reformats in a row print `FORMAT FAILED`.

⭐ **BOARD TIME: about 25 minutes** — 8 runs, each after a checked reformat.

⛔ **Every command is one bare allowlisted call**: `--reformat-only` (checked `Card reformatted`) before **every**
run, then `run_test.sh …/<suite>.spin2 [-D SD_TEST_KNOWN_GOOD] -t N`. Never chain, never parallel, no re-runs.
⛔ Do not stop at a test failure.

## THE RUNS — alternating arms (crossing 74's order, so the two are directly comparable)

| # | suite | arm | `-t` |
|---|---|---|---|
| 1 | `SD_RT_read_write_tests` | V170 | 180 |
| 2 | `SD_RT_read_write_tests` | TODAY | 180 |
| 3 | `SD_RT_directory_tests` | TODAY | 120 |
| 4 | `SD_RT_directory_tests` | V170 | 120 |
| 5 | `SD_RT_defrag_tests` | V170 | 120 |
| 6 | `SD_RT_defrag_tests` | TODAY | 120 |
| 7 | `SD_RT_read_write_tests` | V170 | 180 |
| 8 | `SD_RT_read_write_tests` | TODAY | 180 |

## Pre-registered readings — the container decides from these, the bench copies them

| reading | means |
|---|---|
| **V170 `mount() returned 0`** (it reads sector 0 again) | **R7 confirmed: the capture fixtures shifted the bus timing.** Every result since they went on was measured on a different electrical bus |
| V170 still `-7` | R7 excluded for S27 — the toolchain or the harness is next |
| TODAY reaches totals with cog 0 alive, where it lost cog 0 with the wires on | the fixtures are in the cog-death trigger too |
| TODAY still loses cog 0 | the fixtures are not the whole story for R1 |
| V170 mounts AND reaches totals with cog 0 alive where TODAY loses cog 0 | the known-good swap finally reads: the driver diff is in R1's trigger |

## The seven attributes

**purpose** test R7 (fixtures) and read the swap on the certified rig · **hardware risk** formatting the 8GB
(authorised) · **who can observe** the bench agent; Stephen for the cycle · **runs that carry state** none · **run
length** ~25 min · **repeatability** read_write ×2 per arm, others ×1 · **variant matrix** one SHA, two arms, one card,
no wires.

## Read into the hand-back

The rig change as recorded in `rig-state`. One row per run: order · suite · arm · UTC start · V170 `mount() returned`
value · totals or die point · every `OBSERVER DOWN` / `LEFT` / `STOPPED without finishing` line verbatim · `IMAGE
DIFF END` count · log name. A side-by-side tally against crossing 74. Versions once.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-07, CROSSING 74. SPENT — see the status table.

**PLAN ITEM:** «#208», «#205» — the known-good swap on a card the known-good lineage was good on. Stephen
2026-10-07: *"I don't mind running against a card that it can be run on"* — after crossing 73 showed v1.7.0
cannot read the Lexar's MBR (it predates the `+5` read pad and was never certified on the Lexar).

**ROOT CAUSE:** `DOCs/Analysis/UNIFIED-SYMPTOM-CAUSE-MAP-2026-10-07.md` — R1 (a cog executing bytecode we did not
compile), trigger unnamed. This crossing decides whether the driver diff since v1.7.0 is in the trigger (row S27
explains why the Lexar could not answer it).

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`0f6f7f8`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`0f6f7f8`**. Anything else: stop, hand back.
(The builds are crossing 73's exactly.)

**BUILD:** **TODAY** (no `-D`) and **V170** (`-D SD_TEST_KNOWN_GOOD`), 350 MHz. Expected lines as crossing 73:
V170 prints `* KNOWN-GOOD ARM: v1.7.0 mount() returned <n>`; the top-method guard lines and `OBSERVER DOWN`
are expected if they fire.

**CARD: Gigastone 8GB SDHC `$0001_B9D5`** (SharedOEM, MID `$9F`) — v1.6.1's certification card, gate 1's card 2,
and a card today's driver fails on (crossing 65: 15 failing suites). **Seat it in the EDGE socket in place of the
Lexar** — a card swap, so identify it before run 1 (`SD_card_identify` or the first mount's identify line must
show PSN `$0001_B9D5`). Format authority: Stephen 2026-09-12 — every catalog card may be formatted except
`$0000_0E2F`.

⚠ **Ask Stephen for the card swap and a power cycle first.** Run 1's reformat is the first program after them.
**Stop and hand back** if the identify does not show `$0001_B9D5`, or if two reformats in a row print `FORMAT FAILED`.

⭐ **BOARD TIME: about 25 minutes** — 8 runs, each after a checked reformat.

⛔ **Every command is one bare allowlisted call**: `--reformat-only` (checked `Card reformatted`) before **every**
run, then `run_test.sh …/<suite>.spin2 [-D SD_TEST_KNOWN_GOOD] -t N`. Never chain, never parallel, no re-runs.
⛔ Do not stop at a test failure.

## THE RUNS — alternating arms

| # | suite | arm | `-t` |
|---|---|---|---|
| 1 | `SD_RT_read_write_tests` | V170 | 180 |
| 2 | `SD_RT_read_write_tests` | TODAY | 180 |
| 3 | `SD_RT_directory_tests` | TODAY | 120 |
| 4 | `SD_RT_directory_tests` | V170 | 120 |
| 5 | `SD_RT_defrag_tests` | V170 | 120 |
| 6 | `SD_RT_defrag_tests` | TODAY | 120 |
| 7 | `SD_RT_read_write_tests` | V170 | 180 |
| 8 | `SD_RT_read_write_tests` | TODAY | 180 |

## Pre-registered readings — the container decides from these, the bench copies them

| reading | means |
|---|---|
| V170 `mount() returned` non-zero | v1.7.0 cannot mount this card either — the status names why; the swap still has no subject |
| V170 mounts and reaches totals with cog 0 alive where TODAY loses cog 0 | **the driver diff since v1.7.0 is in R1's trigger** — the unified map's §3 interaction narrows to the worker side |
| V170 mounts and loses cog 0 the same way | **the harness/observer is in R1's trigger**, not the driver diff |
| TODAY reaches totals on this card where it died on the Lexar | the card is part of the trigger — record it; the map's S24 constraint gains a card term |
| any `LEFT … TOP METHOD` / `LEFT fs_worker()` / `STOPPED without finishing` line | a cog fell out of its top method — copy verbatim |

## The seven attributes

**purpose** the known-good swap on a valid card · **hardware risk** a card swap and formatting the 8GB (authorised)
· **who can observe** the bench agent; Stephen for the swap and the cycle · **runs that carry state** none ·
**run length** ~25 min · **repeatability** read_write ×2 per arm, the others ×1 · **variant matrix** one SHA, two
arms, alternating, one card.

## Read into the hand-back

The card's identify line (PSN) once. One row per run: order · suite · arm · UTC start · the V170 `mount() returned`
value · totals or die point · every `OBSERVER DOWN` / `LEFT` / `STOPPED without finishing` line verbatim · `IMAGE
DIFF END` count · log name. Versions once. Leave the 8GB seated at the end and say so in `rig-state`.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-07, CROSSING 73. SPENT — see the status table.

**PLAN ITEM:** «#208», «#205» — the known-good swap again, now able to say why v1.7.0 fails to mount, and with
every cog's top method guarded.

**ROOT CAUSE:** DOCs/Analysis/KNOWN-GOOD-DIFF-2026-10-07.md §2c-§2d — not named. Leading theory: the dying cog
returns through a corrupted stack frame.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`0f6f7f8`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`0f6f7f8`** (the driver gained only the
worker's top guard). Anything else: stop, hand back.

**BUILD:** as crossing 72 — **TODAY** (no `-D`) and **V170** (`-D SD_TEST_KNOWN_GOOD`), 350 MHz.

**NEW LINES, all EXPECTED when they fire, none a garbling:**
- V170: `* KNOWN-GOOD ARM: v1.7.0 mount() returned <n>` — copy `<n>` into the hand-back.
- `*** WORKER COG n LEFT fs_worker() …`, `*** cog 0 (the observer) LEFT ITS TOP METHOD …`, `*** SUITE COG n STOPPED
  without finishing …` — a cog fell out of its top method; it now parks instead of stopping. Copy verbatim.
- `IMGDIFF` lines now carry four `new=` longs.

**CARD: RED Lexar A1 V30 U3 64GB `$3354_9024`** — seated; no reseat. **It would not initialise after crossing 72's run
9 and has not been power-cycled since.** Format authority: Stephen 2026-09-12 and 2026-09-23 01:11Z.

⚠ **Ask Stephen for a power cycle first — REQUIRED, not optional this time.** Then run 1's reformat must print
`Card reformatted`; if it prints `FORMAT FAILED`, stop and hand back.

⭐ **BOARD TIME: about 25 minutes** — 8 runs, each after a checked reformat.

⛔ **Every command is one bare allowlisted call**: `--reformat-only` (checked `Card reformatted`) before **every**
run, then `run_test.sh …/<suite>.spin2 [-D SD_TEST_KNOWN_GOOD] -t N`. Never chain, never parallel, no re-runs.
⛔ Do not stop at a test failure. **Do stop** if two reformats in a row print `FORMAT FAILED` — hand back.

## THE RUNS — alternating arms

| # | suite | arm | `-t` |
|---|---|---|---|
| 1 | `SD_RT_read_write_tests` | V170 | 180 |
| 2 | `SD_RT_read_write_tests` | TODAY | 180 |
| 3 | `SD_RT_directory_tests` | TODAY | 120 |
| 4 | `SD_RT_directory_tests` | V170 | 120 |
| 5 | `SD_RT_defrag_tests` | V170 | 120 |
| 6 | `SD_RT_defrag_tests` | TODAY | 120 |
| 7 | `SD_RT_read_write_tests` | V170 | 180 |
| 8 | `SD_RT_read_write_tests` | TODAY | 180 |

## Pre-registered readings — the container decides from these, the bench copies them

| reading | means |
|---|---|
| V170 `mount() returned` non-zero again | the old driver cannot mount on this rig as it stands — the status code names why; the swap waits on that |
| V170 mounts and reaches totals with cog 0 alive where TODAY loses cog 0 | the driver diff since v1.7.0 is implicated — bisect it (`KNOWN-GOOD-DIFF` §2a, P1 first) |
| V170 mounts and loses cog 0 the same way | the harness/observer is implicated, not the driver diff |
| any `LEFT … TOP METHOD` / `LEFT fs_worker()` / `SUITE COG … STOPPED without finishing` line | a cog fell out of its top method — the theory's mechanism caught directly; the container decodes the frames from the diff |

## The seven attributes

**purpose** the known-good swap, readable this time · **hardware risk** formatting the Lexar (authorised); the card
already failed to initialise once this session · **who can observe** the bench agent; Stephen for the cycle · **runs
that carry state** none · **run length** ~25 min · **repeatability** read_write ×2 per arm, the others ×1 ·
**variant matrix** one SHA, two arms, alternating.

## Read into the hand-back

One row per run: order · suite · arm · UTC start · the V170 `mount() returned` value · totals or die point · every
`OBSERVER DOWN` / `LEFT` / `STOPPED without finishing` line verbatim · `IMAGE DIFF END` count · log name. Versions once.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-07, CROSSING 72. SPENT — see the status table.

**PLAN ITEM:** «#208», «#205» — the known-good swap. Stephen 2026-10-07: *"This driver was rock stable … This
effort has somehow resulted in causing this problem"*; approved the swap first.

**ROOT CAUSE:** DOCs/Analysis/KNOWN-GOOD-DIFF-2026-10-07.md — not named. This crossing decides whether the driver
diff since v1.7.0 or the harness/observer around it owns cog 0's silent death at 350 MHz.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`811d33d`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`05f0e66`**. Anything else: stop, hand back.

**BUILD:** two arms. **TODAY** = the harness's ordinary build (no `-D`). **V170** = `-D SD_TEST_KNOWN_GOOD` — the
v1.7.0 driver, verbatim, under today's harness and observer. 350 MHz both. Container verified: TODAY is
byte-identical to the previous build; V170 links `micro_sd_fat32_fs_v170.spin2` (map). On V170 the observer's
`MAILBOX:` tick line reads idle and `WORKER: … cog=not-built` — EXPECTED (v1.7.0 publishes no mailbox). V170 may fail
individual tests (API changed since v1.7.0) — record them, they are not the reading.

The suite cog prints `*** OBSERVER DOWN: cog 0 is STOPPED …` or `… (hung) …` when cog 0 stops polling, followed by
an `IMAGE DIFF` block. Long `IMGDIFF` blocks are EXPECTED.

**CARD: RED Lexar A1 V30 U3 64GB `$3354_9024`** — seated; no reseat. Format authority: Stephen 2026-09-12 and
2026-09-23 01:11Z.

⭐ **BOARD TIME: about 35 minutes** — 12 runs, each after a checked reformat.

⚠ **Ask Stephen for a power cycle first.** Run 1's reformat is the first program after it.

⛔ **Every command is one bare allowlisted call**: `--reformat-only` (checked `Card reformatted`) before **every**
run, then `run_test.sh …/<suite>.spin2 [-D SD_TEST_KNOWN_GOOD] -t N`. Never chain, never parallel, no re-runs.
⛔ Do not stop at a failure.

## THE RUNS — alternating arms

| # | suite | arm | `-t` |
|---|---|---|---|
| 1 | `SD_RT_read_write_tests` | V170 | 180 |
| 2 | `SD_RT_read_write_tests` | TODAY | 180 |
| 3 | `SD_RT_directory_tests` | TODAY | 120 |
| 4 | `SD_RT_directory_tests` | V170 | 120 |
| 5 | `SD_RT_defrag_tests` | V170 | 120 |
| 6 | `SD_RT_defrag_tests` | TODAY | 120 |
| 7-12 | runs 1-6 again, in the same order | | |

## Pre-registered readings — the container decides from these, the bench copies them

| reading | means |
|---|---|
| V170 reaches totals with cog 0 alive (`INVARIANT WATCH` line, totals, END_SESSION, no `OBSERVER DOWN`) where TODAY loses cog 0 | **the driver diff since v1.7.0 is implicated** — bisect it next |
| V170 loses cog 0 the same way (`OBSERVER DOWN`, or no totals after the last test) | **the harness / observer / toolchain is implicated**, not the driver diff |
| both arms clean | the death did not reproduce this session — say so; no conclusion |
| V170 dies some OTHER way | record the shape exactly; the container reads it |

## The seven attributes

**purpose** known-good swap · **hardware risk** formatting the Lexar (authorised) · **who can observe** the bench
agent; Stephen for the cycle · **runs that carry state** none · **run length** ~35 min · **repeatability** ×2 per
arm per suite · **variant matrix** one SHA, two arms, alternating.

## Read into the hand-back

One row per run: order · suite · arm · UTC start · totals or die point · the `OBSERVER DOWN` line verbatim (or none) ·
whether `INVARIANT WATCH` printed · `IMAGE DIFF END` count · failing test numbers · log name. Versions once.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-07, CROSSING 71. SUPERSEDED — NEVER FLIPPED, NEVER RAN (Stephen: hold that line; the known-good swap first).

**PLAN ITEM:** «#208», «#205» — catch cog 0's silent death from a second cog.

**ROOT CAUSE:** DOCs/Analysis/SYMPTOM-LEDGER-2026-10-05.md "Crossing 70" — not named. At 350 MHz cog 0 (the
observer) stops polling during `freeSpace()`'s FAT scan and the suite only looks dead at its end. The suite cog now
checks cog 0's heartbeat at every test start and, when frozen, says STOPPED or hung and takes the image diff.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`b9bd19f`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`05f0e66`**. Anything else: stop, hand back.

**BUILD:** the harness's ordinary build only — no `-D`. 350 MHz.

**NEW:** a line `*** OBSERVER DOWN: cog 0 is STOPPED …` or `… RUNNING but not polling (hung) …`, printed by Cog1,
followed by an `IMAGE DIFF` block (`IMGDIFF` lines, `IMAGE DIFF END`). Long `IMGDIFF` blocks are EXPECTED.

**CARD: RED Lexar A1 V30 U3 64GB `$3354_9024`** — seated; no reseat. Format authority: Stephen 2026-09-12 and
2026-09-23 01:11Z.

⭐ **BOARD TIME: about 15 minutes** — 6 runs, each after a checked reformat.

⚠ **Ask Stephen for a power cycle first.** Run 1's reformat is the first program after it.

⛔ **Every command is one bare allowlisted call**: `--reformat-only` (checked `Card reformatted`) before **every**
run, then `run_test.sh …/<suite>.spin2 -t N`. Never chain, never parallel, no re-runs. ⛔ Do not stop at a failure.

## THE RUNS

| # | suite | `-t` |
|---|---|---|
| 1 | `SD_RT_read_write_tests` | 180 |
| 2 | `SD_RT_stress_tests` | 120 |
| 3 | `SD_RT_directory_tests` | 120 |
| 4-6 | runs 1-3 again | |

## Pre-registered readings — the container decides from these, the bench copies them

| reading | means |
|---|---|
| `OBSERVER DOWN: cog 0 is STOPPED` | cog 0 stopped itself (nothing of ours stops it): its stack frames in the diff say from where |
| `OBSERVER DOWN: … RUNNING but not polling (hung)` | cog 0 is alive in a loop or a wait — the diff's stack frames say which |
| no `OBSERVER DOWN`, totals reached | cog 0 survived — say so |
| no `OBSERVER DOWN`, no totals | the suite cog died too, or before its next test — say where its output ends |

## The seven attributes

**purpose** catch cog 0's death · **hardware risk** formatting the Lexar (authorised) · **who can observe** the
bench agent; Stephen for the cycle · **runs that carry state** none · **run length** ~15 min · **repeatability** ×2
· **variant matrix** one SHA, one build.

## Read into the hand-back

One row per run: order · suite · UTC start · totals or die point · the `OBSERVER DOWN` line verbatim (or none) ·
`IMAGE DIFF END` run count · log name. Versions once.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-07, CROSSING 70. SPENT — see the status table.

**PLAN ITEM:** «#208», «#205» — name the writer, and separate sample mode from clock.

**ROOT CAUSE:** DOCs/Analysis/SYMPTOM-LEDGER-2026-10-05.md — not named. Crossing 69's 350 MHz deaths showed the
framework's own DAT overwritten (`watchedMailbox` read back as `$137`) and cog 0 reading call-frame words as its
arguments. Nothing yet says WHO wrote; this crossing makes the bytes say it.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`faef77f`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`05f0e66`**. Anything else: stop, hand back.

**BUILD:** the harness's ordinary build plus, on four runs, `-D` arms (pass each `-D` as its own flag):
- **350-PRE** = `-D SD_TEST_SAMPLE_PRE` (350 MHz, MISO forced pre-edge)
- **250-ON** = `-D SD_TEST_CLK_250 -D SD_TEST_SAMPLE_ON` (250 MHz, MISO forced on-edge)

Container verified: all eight cogcwd/stress arm binaries differ. cogcwd and stress print
`* SPI SAMPLING: hp=… miso_wxpin=…` after mount — **350-PRE must read `hp=7 miso_wxpin=%0_00111`, 250-ON
`hp=5 miso_wxpin=%1_00111`**; anything else means the arm did not take.

**NEW IN EVERY SUITE — the image diff.** At its FIRST `*** INVARIANT` trip the observer prints
`*** IMAGE DIFF: …`, then one `IMGDIFF $addr n=… old=… new=…` line per changed run (up to 400), then
`*** IMAGE DIFF END: N runs`. A long block of these lines is EXPECTED — do not treat it as garbling. Copy nothing
out of it by hand; the container reads the logs.

**CARD: RED Lexar A1 V30 U3 64GB `$3354_9024`** — seated; no reseat. Format authority: Stephen 2026-09-12 and
2026-09-23 01:11Z.

⭐ **BOARD TIME: about 30 minutes** — 14 runs, each after a checked reformat.

⚠ **Ask Stephen for a power cycle first.** Run 1's reformat is the first program after it.

⛔ **Every command is one bare allowlisted call from `tools/`**: `./run_regression.sh --reformat-only` (checked
`Card reformatted`) before **every** run, then `./run_test.sh ../src/regression-tests/<suite>.spin2 [-D …] -t N`.
Never chain, never parallel, no re-runs. ⛔ Do not stop at a failure.

## THE RUNS

| # | suite | arm | `-t` |
|---|---|---|---|
| 1 | `SD_RT_read_write_tests` | 350 (plain) | 180 |
| 2 | `SD_RT_directory_tests` | 350 (plain) | 120 |
| 3 | `SD_RT_defrag_tests` | 350 (plain) | 120 |
| 4 | `SD_RT_cogcwd_tests` | **350-PRE** | 120 |
| 5 | `SD_RT_cogcwd_tests` | **250-ON** | 120 |
| 6 | `SD_RT_stress_tests` | **250-ON** | 120 |
| 7 | `SD_RT_stress_tests` | **350-PRE** | 120 |
| 8-14 | runs 1-7 again, in the same order | | |

## Pre-registered readings — the container decides from these, the bench copies them

| reading | means |
|---|---|
| a 350 (plain) run prints an IMAGE DIFF | the container classifies every run against the map (`census-2026-10-05/imagediff.py`); a run inside method bytecode names the overwritten place, its new longs fingerprint the writer |
| a 350 run dies with NO `*** INVARIANT` trip | no diff was taken — say so; the death came before the watch could see it |
| 350-PRE clean AND 250-ON dies | **the sample mode is the lever**, not the clock — the deaths ride on-edge sampling |
| 350-PRE dies AND 250-ON clean | **the clock is the lever**, not the sample mode |
| both die, or both clean | neither alone — the two interact, or the lever is something else that moved with the clock |
| `SPI SAMPLING` reads anything but the arm's expected pair | the arm did not take — that run proves nothing; say so |

## The seven attributes

**purpose** name the writer; separate sample mode from clock · **hardware risk** formatting the Lexar
(authorised) · **who can observe** the bench agent; Stephen for the cycle · **runs that carry state** none
(reformat each) · **run length** ~30 min · **repeatability** ×2 each · **variant matrix** one SHA, three builds.

## Read into the hand-back

One row per run: order · suite · arm · UTC start · totals or die point · the `SPI SAMPLING` line (cogcwd/stress) ·
count of `*** INVARIANT` blocks · whether an `IMAGE DIFF END` line appeared and its run count · log name.
Versions once.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-07, CROSSING 69. SPENT — see the status table.

**PLAN ITEM:** «#208», «#205» — the clock-margin discriminator (ledger candidate C8). Stephen 2026-10-06 approved:
*"you may but this driver has been certified at prior releases at 350MHz"* — so a difference here would mean
something since certification has consumed the margin at 350 MHz, not that 350 MHz was always wrong.

**ROOT CAUSE:** DOCs/Analysis/SYMPTOM-LEDGER-2026-10-05.md — candidate C8 (not named). Failures scale with a
read-only observer (4 → 19 → 22 suites, same driver, same Lexar) and cog 0 computes wrongly; a cog that writes
nothing shared cannot do that in software. This crossing separates "clock margin" from "code".

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`f9a5b1f`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`05f0e66`**. Anything else: stop, hand back.

**BUILD:** two arms of six suites — the harness's ordinary build (**350 MHz**) and the same with
`-D SD_TEST_CLK_250` (**250 MHz**). Nothing else differs; the observer stays in both (it is the aggravator).
Container verified: every pair of binaries differs, and the 250 MHz images carry `250_000_000` in the debugger's
clock word. Every observer tick prints `clkfreq=` — check it reads `250_000_000` on the 250 arm.

**CARD: RED Lexar A1 V30 U3 64GB `$3354_9024`** — seated since crossing 66; no reseat. Format authority: Stephen
2026-09-12 and 2026-09-23 01:11Z.

⭐ **BOARD TIME: about 50 minutes** — 24 runs, each after a checked reformat; failing runs reach their `-t`.

⚠ **Ask Stephen for a power cycle first.** Run 1's reformat is the first program after it.

⛔ **Every command is one bare allowlisted call from `tools/`**: `./run_regression.sh --reformat-only` (checked
`Card reformatted`) before **every** run, then `./run_test.sh ../src/regression-tests/<suite>.spin2 [-D SD_TEST_CLK_250] -t N`.
Never chain, never parallel, no re-runs. ⛔ Do not stop at a failure.

## THE RUNS — alternating arms, so warming and position fall on both equally

| # | suite | arm | `-t` |
|---|---|---|---|
| 1 | `SD_RT_multicog_tests` | 350 | 120 |
| 2 | `SD_RT_multicog_tests` | **250** | 120 |
| 3 | `SD_RT_cogcwd_tests` | **250** | 120 |
| 4 | `SD_RT_cogcwd_tests` | 350 | 120 |
| 5 | `SD_RT_read_write_tests` | 350 | 180 |
| 6 | `SD_RT_read_write_tests` | **250** | 180 |
| 7 | `SD_RT_stress_tests` | **250** | 120 |
| 8 | `SD_RT_stress_tests` | 350 | 120 |
| 9 | `SD_RT_defrag_tests` | 350 | 120 |
| 10 | `SD_RT_defrag_tests` | **250** | 120 |
| 11 | `SD_RT_directory_tests` | **250** | 120 |
| 12 | `SD_RT_directory_tests` | 350 | 120 |
| 13-24 | runs 1-12 again, in the same order | | |

## Pre-registered readings

| reading | means |
|---|---|
| 250 MHz arm clean (totals reached, no `*** INVARIANT` other than none, no garbled lines) where the 350 arm fails or garbles | **clock margin** — at 350 MHz something in this build runs past what the chip delivers; the next question is what consumed the margin since certification |
| both arms fail alike | **clock excluded** — the fault is in the code's logic at any clock |
| 250 better but not clean | margin is a factor, not the whole cause — both questions stay open |
| `clkfreq=` on the 250 arm's ticks reads anything but `250_000_000` | the arm did not take — the run proves nothing; say so |

## The seven attributes

**purpose** discriminate clock margin (C8) · **hardware risk** formatting the Lexar (authorised) · **who can
observe** the bench agent; Stephen for the cycle · **runs that carry state** none (reformat each) · **run length**
~50 min · **repeatability** each suite ×2 per arm · **variant matrix** one SHA, two arms, alternating.

## Read into the hand-back

One row per run: order · suite · arm · UTC start · totals or die point · count of `*** INVARIANT` blocks · any
garbled/impossible line · the `clkfreq=` of the first tick · log name. Then a per-suite, per-arm tally (clean /
failed / garbled). Versions once.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-06, CROSSING 68. SPENT — see the status table.

**PLAN ITEM:** «#208», «#205» — name the tests that drive P14/P15 (symptom S20, the third socket's two LEDs),
and measure what a SETQ block transfer and `longmove` do at an unaligned hub address. Stephen 2026-10-06: the
LEDs light in some tests, but *"I have no way of knowing which tests cause this since they are run in batch"* —
so the observer reads P14/P15 (`pinread`, never drives them) and reports the first time either LEAVES ITS IDLE
LEVEL (taken at the observer's first sample — crossing 67 measured P15 pulled high, P14 low), beside the test
that was running (`3122985`). Still zero driver lines. Crossing 67's order, re-issued with the corrected watch.

**ROOT CAUSE:** DOCs/Analysis/SYMPTOM-LEDGER-2026-10-05.md — not named; S20 and the crossing-66 reading. This
crossing names WHERE (which test, which worker state) and settles one fact (unaligned block transfers).

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`3122985`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`05f0e66`**. Anything else: stop, hand back.

**BUILD:** as the harness builds. No `-D`, no `--stack-report`, no `--include-format`, no `--from`, no
`--stop-on-failure`.

**CARD: RED Lexar A1 V30 U3 64GB `$3354_9024`** — seated since crossing 66 Part 2; no reseat. Format authority:
Stephen 2026-09-12 and 2026-09-23 01:11Z.

⭐ **BOARD TIME: about 45 minutes** — 2 min of probes, then one parade. Stephen is needed only for the cycle.

## PART 0 — the probes (they touch no card)

⚠ **Ask Stephen for a power cycle first.** Then, from `tools/`, one bare call each:

1. `./run_test.sh ../diagnostic-tests/SD_invariant_watch_selftest.spin2 -t 60` — drives P14 (the LED) to the
   opposite of its idle level for 250 ms by design; it never touches P15.
2. `./run_test.sh ../diagnostic-tests/SD_block_align_probe.spin2 -t 60`

| reading | means |
|---|---|
| self-test: `benign mailbox trips nothing` pass (`$0000`), `every planted violation …` pass (`$00FF`), free cog pass | the watch fires on every rule (including P14 moved alone), stays quiet on a benign mailbox, and **undriven P14/P15 hold their idle levels** — continue |
| self-test fails, OR its benign step shows a pin bit | the pin watch cannot be trusted on this rig (a pin wanders on its own) — **STOP, hand back** |
| align probe: all 16 tests pass | block transfers and `longmove` honour unaligned addresses — candidate (c) of S20 is excluded |
| align probe: any offset ≥ 1 test fails (offset 0 must pass) | they do NOT — the printed bytes show how; candidate (c) is live, and so is every unaligned stack in our suites |

## PART 1 — the parade, Lexar

From `tools/`: `./run_regression.sh`. ⛔ Do not stop at a failure.

## Pre-registered readings

| reading | means |
|---|---|
| `*** INVARIANT: FOREIGN PIN …` / `FOREIGN PINS (P14 AND P15 …)` in a suite | **that suite's test drove the pins** — the test is the one whose lines surround it; the `PIN CONTEXT` line says what the worker was doing |
| every suite's `* INVARIANT WATCH:` line shows `pins moved P15..P14=%0` (and `idle P15..P14=2`, i.e. P15 high, P14 low) | the parade never moved them this time — S20 did not occur (rate, not absence) |
| `COUNTER WENT BACKWARDS` now followed by `PREVIOUS SAMPLE:` | the from→to values name which counter moved and by how much |
| the other rules | as crossing 66's table |

## The seven attributes

**purpose** locate S20; settle unaligned block transfers · **hardware risk** formatting the Lexar (authorised);
P14 lit for 250 ms by the self-test · **who can observe** the bench agent; Stephen for the cycle · **runs that
carry state** none · **run length** ~45 min · **repeatability** one parade · **variant matrix** one SHA, one card.

## Read into the hand-back

Part 0: every test result verbatim, and every `[block read/write k=…]` and `[longmove … k=…]` line verbatim.
Part 1: the transcript; `FAILED SUITES`; **every `FOREIGN PIN` block verbatim with its suite and the test lines
around it**; every `* INVARIANT WATCH:` line; every other `*** INVARIANT` block (now including `PREVIOUS
SAMPLE`); each failing suite's die point. Versions once.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-06, CROSSING 66. SPENT — see the status table.

**PLAN ITEM:** «#208», «#205» — LOCATE the code whose side effect writes the driver's mailbox and stops its
worker. Stephen 2026-10-06: *"We need to find the problem … the maximum number of symptoms that lead us the
quickest to finding the root cause."* The suites' observer (cog 0) now checks the driver's mailbox invariants
continuously between its 5-second ticks and prints the FIRST violation of each rule at once, with the whole
mailbox (`d89d78c`). The instrument adds zero driver lines.

**ROOT CAUSE:** DOCs/Analysis/SYMPTOM-LEDGER-2026-10-05.md — not named; this crossing is the LOCATING run
chosen in DOCs/Analysis/INSTRUMENT-SELECTION-2026-10-06.md (most findings for the least implementation).

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`d89d78c`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`05f0e66`** (the driver is unchanged).
Anything else: stop, hand back without running.

**BUILD:** as the harness builds. No `-D`, no `--stack-report`, no `--include-format`, no `--from`, no
`--stop-on-failure`.

⭐ **BOARD TIME: about 60 minutes** — 1 min self-test, ~36 min 8GB parade, the swap, ~15 min Lexar parade.
Stephen is needed for the cycle at the start and the swap.

## PART 0 — the instrument proves itself first (any card seated; it touches no card)

⚠ **Ask Stephen for a power cycle first.** Then, from `tools/`: `./run_test.sh ../diagnostic-tests/SD_invariant_watch_selftest.spin2 -t 60`

| reading | means |
|---|---|
| `benign mailbox trips nothing` → pass (`tripped mask` = `$00`) AND `every planted violation trips its invariant` → pass (`$7F`) AND `a free cog existed` → pass | the watch fires on every rule and stays quiet on a benign mailbox — **continue** |
| any of the three fails | the instrument is not trustworthy — **STOP, hand back** with the log; do not run the parades |

## PART 1 — Gigastone High Endurance 8GB SDHC (`$0001_B9D5`) — seated since crossing 65

No reseat, so no identify needed; the cycle for Part 0 serves. From `tools/`: `./run_regression.sh`.
Format authority: Stephen 2026-09-12 (every catalog card except `$0000_0E2F`).

## PART 2 — RED Lexar A1 V30 U3 64GB (`$3354_9024`)

Ask Stephen to pull the 8GB, seat the RED Lexar, and power-cycle. Identify first (roster check, read-only):
`./run_test.sh ../src/UTILS/SD_card_identify.spin2` — must read PSN **`$3354_9024`**; any other PSN: stop,
hand back. Then `./run_regression.sh`. Format authority: Stephen 2026-09-12 and 2026-09-23 01:11Z.

⛔ **Do not stop at a failure** — every invariant trip and every die point is the datum. Let each parade finish.

## Pre-registered readings — each `*** INVARIANT` block (four lines) names a fault class

| first line reads | means | names |
|---|---|---|
| `PHANTOM (a command phase with no caller in flight)` | a command ran that no caller sent — S4b caught when it happens | the phase and arg (the command or the write-handle step), and `pb_cmd`/`caller`/params in the PB line: what the replay was running on |
| `WRONG COMMAND …` | the worker latched a command other than the in-flight caller's — the mailbox changed under a live command | the in-flight caller (cog/cmd/seq) vs the latched cmd |
| `IMPOSSIBLE VALUE …` | the published mailbox was written by a non-owner — R4 caught to within a sample | the values, and the worker's phase at that instant |
| `COUNTER WENT BACKWARDS …` | the same class, on a monotonic counter | which counter, and when |
| `FOREIGN WAKE …` | a caller woke with no worker signal — S4a | the in-flight caller and the counts |
| `WORKER STOPPED …` | the worker cog stopped — S1 | its last phase and arg (the code it was in) |
| `LOCK NUMBER INVALID` / `LOCK NUMBER CHANGED` | callers can take the debugger's `LOCK[15]` or split the API lock | the lock value (in the `arg=` field) and the phase |
| no trip in a suite that FAILS | the fault lies outside the published mailbox — the suite's own memory or the cog that died; that itself narrows it | — |

**Every suite** must also print `* INVARIANT WATCH: N consistent samples, tripped=$xx` with N > 0 — that line
proves the watch was alive in that suite; a missing line or N = 0 means the suite's silence carries no
information.

## The seven attributes

**purpose** locate the fault (instrument run) · **hardware risk** formatting the 8GB and the Lexar (both
authorised) · **who can observe** the bench agent; Stephen for the cycles and the swap · **runs that carry
state** none; the harness reformats before every suite · **run length** ~60 min · **repeatability** one parade
per card · **variant matrix** one SHA, two cards, plus the self-test.

## Read into the hand-back

Part 0: the three test results verbatim. Per parade: transcript name; the `FAILED SUITES` line; **every
`*** INVARIANT` block verbatim (all four lines) with its suite, the test that was running, and the log line
numbers**; every suite's `* INVARIANT WATCH:` line; for each failing suite its die point and last WORKER/
MAILBOX lines. Versions once, the false-abort count.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-05, CROSSING 65. SPENT — see the status table.

**PLAN ITEM:** «#205» (plan §8) — gate-1 CERTIFICATION restarted from zero on BOTH cards in one crossing: the full parade on the RED
Lexar, then on the Gigastone 8GB. Stephen 2026-10-05: *"maybe the right move next is to go back and run our full regression test on
two cards, as planned."* The parade is also the widest hunt for «#208» on the instrumented build (crossing 61's four silent suites
came from a parade) and the broad check of «#207» on both cards.

**ROOT CAUSE:** n/a -- measurement run, product is two gate-1 transcripts (a CERTIFICATION), each `FAILED SUITES (0)` or the suites
that failed, plus the named readings below. Open and unreproduced since `05f0e66`: «#208» (DOCs/Analysis/GATE1-LEXAR-FAILURES-2026-10-05.md §8, §10)
and «#207» (§9-§10); this parade measures both again.

**SHA to run (SEALED):** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`05f0e66`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`05f0e66`**; `git log --oneline -1 -- src/regression-tests/`
must print **`05f0e66`**. Anything else: stop, hand back without running. The same SHA for BOTH parades.

**BUILD:** the suites exactly as the harness builds them. No `-D`, no `--stack-report`, no `--include-format`, no `--from`, no
`--stop-on-failure`. ⛔ Nothing from `.claude/c64-old/` — that tree is spent.

**THE COMMAND, each part — one bare allowlisted call from `tools/`:** `./run_regression.sh`. ⛔ Do not interrupt it, do not re-run a
suite, do not resume with `--from`. A red suite is a reading: let the parade finish.

⭐ **BOARD TIME: about 65 minutes — two 30-minute parades and the swap.** Stephen is needed at the start (seat + cycle) and at the swap.

## PART 1 — RED Lexar A1 V30 U3 64GB (`$3354_9024`)

⚠ The violet `$0000_0F14` is in the socket from crossing 64. **Ask Stephen to pull it, seat the RED Lexar, and power-cycle.** The
first program after the cycle is the identify (roster check, read-only, no reformat before it):
`./run_test.sh ../src/UTILS/SD_card_identify.spin2` — it must read PSN **`$3354_9024`**; any other PSN: stop, hand back. Then the
parade. Format authority: Stephen 2026-09-12 and 2026-09-23 01:11Z.

## PART 2 — Gigastone High Endurance 8GB SDHC (`$0001_B9D5`) — run it WHATEVER Part 1 shows

**Ask Stephen to pull the Lexar, seat the Gigastone 8GB, and power-cycle.** Identify first, as in Part 1: it must read PSN
**`$0001_B9D5`**; any other PSN: stop, hand back. Then the parade. Format authority: Stephen 2026-09-12 (every catalog card except
`$0000_0E2F`). *Why regardless of Part 1:* a red Lexar suite restarts certification on both cards after its fix, but the 8GB
parade's failures, if any, belong to the same symptom set and should be in hand before that fix is designed — and punch 7605
(4 KB-cluster stalls) is measured only on this card.

## Pre-registered readings

| reading | means |
|---|---|
| both `FAILED SUITES (0)` | gate 1 certifies at `05f0e66` on two cards; counts move once from these two transcripts; «#205» and «#188» close |
| a suite fails | its shape is read from its log here; it reopens the section that owns it; certification restarts on BOTH cards after the fix |
| a suite dies silent with a frozen WORKER line | «#208» caught on the instrumented build — read by crossing 63's table (`cog=STOPPED` → H-halt; `dispatch`/`wrh-*` frozen, `cog=running` → H-wild there; bad `wrh-entry handle`/`wrh-accepted count` → H-params; `idle` with done seq = waiting seq → stranded caller) |
| write_integrity or fatchain prints a content verdict | «#207»'s family live on the shipping build; its offset/expected/actual are the symptom |
| `read_write`, `cogcwd`, `multicog` or `seek` stall on the 8GB only | punch 7605 reproduces — it becomes its own plan section |
| crc_validation: the `[write-crc CMD59 OFF]` line reads stored; ON, one bad attempt → `0`, re-sends +1, 512 as written; every attempt bad → `E_WRITE_REJECTED`, token `$0B`, re-sends +2, seed kept; CMD24 refusal once → `0`, every time → `E_WRITE_REJECTED`; test #23 ON after mount; error_injection test 35 FALSE after `stop()` | the CRC-on default works on that card (crossing 61 measured it on the Lexar; this is its first measurement on the 8GB) |

## The seven attributes

**purpose** certification, two cards · **hardware risk** formatting the Lexar and the Gigastone 8GB (both authorised) · **who can
observe** the bench agent; Stephen for the two seatings and cycles · **runs that carry state** none; the harness reformats before
every suite · **run length** about 30 min per parade, two invocations · **repeatability** one parade per card, as the plan sets it
· **variant matrix** one sealed SHA, two cards.

## Read into the hand-back

Per part: both cycle times; the identify's PSN line; the transcript's name; verbatim its banner, preflight identify line, final
summary table and `FAILED SUITES` line. **Verbatim from each crc_validation log:** test 4's `[write-crc …]` lines, the
CMD24-refusal test's result lines, test #23's lines; **from each error_injection log:** test 35's lines. For each failing suite:
its log, the failing tests and sub-checks with values, or its die point, its last WORKER and MAILBOX lines, and the last two lines
it printed. Versions once, the false-abort count.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-05, CROSSING 64. SPENT — see the status table.

**PLAN ITEM:** «#208» and «#207», both reopened by gate 1 («#205») — (1) catch the cmd-35 (`WRITE_H`) wedge on the instrumented
build, including inside the first 3.5 min after a cycle, which crossing 63 never sampled; (2) settle whether «#207»'s content failure
is still live on the shipping build, against a positive control on the card where it reproduced.

**ROOT CAUSE:** DOCs/Analysis/GATE1-LEXAR-FAILURES-2026-10-05.md §7-§9 — **neither is named; this crossing is TWO DISCRIMINATIONS.**
§8: the wedge did not come in crossing 63, so the rate is low or the marks moved a race. §9: «#207»'s failures fit a per-sector
write fault that CRC-on and/or `6fd3172` may now cover; only an OLD-build positive control can tell "fixed" from "not seen".

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`05f0e66`**; `git log --oneline -1 -- src/micro_sd_fat32_fs.spin2`
must print **`05f0e66`**. **The OLD arm is a gitignored tree, so it is gated by md5 instead:** `md5 -q ../.claude/c64-old/src/micro_sd_fat32_fs.spin2`
must print **`0ac1371fb66f562dc2627bb3d9120dc6`** (= `git show 8213362:src/micro_sd_fat32_fs.spin2`), and
`md5 -q ../.claude/c64-old/src/regression-tests/SD_RT_write_integrity_tests.spin2` and `md5 -q ../src/regression-tests/SD_RT_write_integrity_tests.spin2`
must BOTH print **`5dd5e535f1fd719b78bc73d7920889c7`** (one test file, three drivers). Anything else: stop, hand back.

**BUILD:** the harness's ordinary suite build; `-D SD_TEST_CRC_DEFAULT_OFF` exactly where written. ⛔ No `--stack-report`.
**The OLD arm builds from its own tree:** `cd ../.claude/c64-old/tools && ./run_test.sh ../src/regression-tests/SD_RT_write_integrity_tests.spin2 -t 180`
— its `run_test.sh` resolves `src/` from its own location, and its log lands in **`.claude/c64-old/tools/logs/`**, not `tools/logs/`.
Return to `tools/` after each OLD run. ⚠ If the bench allowlist refuses the OLD tree's `run_test.sh`, ask Stephen once; do not
substitute any other way of building it.

⛔ **Every other command is one bare allowlisted call from `tools/`**: `./run_regression.sh --reformat-only` (checked `Card reformatted`)
before **every** run — OLD arm included — then the run. Never chain, never parallel, no re-runs.

⭐ **BOARD TIME: about 20 minutes if nothing wedges, plus the swap; at most about 45** (each wedge runs to its `-t`).

## PART L — RED Lexar A1 V30 U3 64GB (`$3354_9024`), seated

⚠ **ASK STEPHEN FOR A POWER CYCLE FIRST, and record its UTC time as he gives it.** Run L1's reformat is the first program after it —
start it at once; L1-L4 are the under-3.5-min window crossing 63 missed. Format authority: Stephen 2026-09-12 and 2026-09-23 01:11Z.

| # | suite / arm | `-t` |
|---|---|---|
| L1 | `SD_RT_cogcwd_tests` | 90 |
| L2 | `SD_RT_cogcwd_tests` | 90 |
| L3 | `SD_RT_write_integrity_tests` | 180 |
| L4 | `SD_RT_cogcwd_tests` | 90 |
| L5 | `SD_RT_cogcwd_tests` | 90 |
| L6 | `SD_RT_write_integrity_tests` | 180 |
| L7 | `SD_RT_cogcwd_tests` | 90 |
| L8 | `SD_RT_cogcwd_tests` | 90 |
| L9 | `SD_RT_write_integrity_tests` | 180 |
| L10 | `SD_RT_cogcwd_tests` | 90 |
| L11 | `SD_RT_cogcwd_tests` | 90 |
| L12 | `SD_RT_write_integrity_tests` | 180 |
| L13 | `SD_RT_cogcwd_tests` | 90 |
| L14 | `SD_RT_cogcwd_tests` | 90 |
| L15 | `SD_RT_cogcwd_tests` | 90 |
| L16 | `SD_RT_cogcwd_tests` | 90 |

## THE SWAP — Stephen's visit

Ask Stephen to **pull the Lexar, seat the violet Gigastone Camera Plus 64GB `$0000_0F14`** (the violet-marked one — ⛔ NOT the
unmarked `$0000_0E2F`, which is never formatted), **and power-cycle.** Record the cycle's UTC. **The first program after it is the identify** (the roster check, every seating —
read-only, no reformat before it): `./run_test.sh ../src/UTILS/SD_card_identify.spin2`. It must read PSN **`$0000_0F14`**; any other
PSN: stop, hand back. (The Lexar in Part L is not reseated — it stays in the socket from crossing 63 — so Part L starts straight at L1.) Format authority: Stephen 2026-09-12 (every catalog card
except `$0000_0E2F`).

## PART V — violet Gigastone 64GB (`$0000_0F14`), seated

| # | suite / arm | `-t` |
|---|---|---|
| V1 | write_integrity **OLD** (from `.claude/c64-old/tools`) | 180 |
| V2 | write_integrity **SCK-ONLY** `-D SD_TEST_CRC_DEFAULT_OFF` | 180 |
| V3 | write_integrity **TODAY** | 180 |
| V4 | OLD | 180 |
| V5 | SCK-ONLY | 180 |
| V6 | TODAY | 180 |
| V7 | OLD | 180 |
| V8 | SCK-ONLY | 180 |
| V9 | TODAY | 180 |
| V10 | OLD | 180 |
| V11 | SCK-ONLY | 180 |
| V12 | TODAY | 180 |
| V13 | `SD_RT_cogcwd_tests` | 90 |
| V14 | `SD_RT_cogcwd_tests` | 90 |
| V15 | `SD_RT_cogcwd_tests` | 90 |

⛔ **Do not stop at a failure — each die point and each failing verdict is the datum.** Let each dead run reach its `-t`.

## THE READINGS to copy into the hand-back, verbatim

- **cogcwd, any wedge:** the first and the last WORKER line (phase, arg, `cog=`), the MAILBOX line, the WEDGE banner, the test number.
- **write_integrity, any failing test:** the test number and title, and **every line between its `Test #` line and its `VERDICT`** —
  `SHORT WRITE`, `VERIFY STOPPED`, the offset / expected / actual / mismatch-count line, the size line. These values are the product.
- **Every run:** totals or die point, `WORKER STACK` line, log name (OLD logs: under `.claude/c64-old/tools/logs/`).

## Pre-registered readings

| reading | means |
|---|---|
| a cogcwd WORKER line frozen | as crossing 63's table: `cog=STOPPED` → H-halt; `dispatch` or a `wrh-*` frozen with `cog=running` → H-wild at that point; bad `wrh-entry handle`/`wrh-accepted count` → H-params; `idle` with done seq = waiting seq → stranded caller |
| no cogcwd wedge in 19 runs, 4 of them inside 3.5 min of a cycle | the marks likely moved a race (or the rate is very low) — itself a reading for §8 |
| OLD fails ≥1, TODAY 0/4, SCK-ONLY 0/4 | `6fd3172` covers «#207»; OLD's bytes name the mechanism |
| OLD fails, SCK-ONLY fails, TODAY 0/4 | CRC-on + retry covers it; the wire fault itself is still live |
| TODAY fails | «#207» live on the shipping build; its values are half B's symptom |
| OLD 0/4 | no positive control — nothing about «#207» is concluded |

Known framework behaviour, NOT findings: `[exec=N decl=1]` on passing tests; INIT lines for cog 3; `evaluateSubValue` prints only on
a failure.

## The seven attributes

**purpose** two discriminations: where the cmd-35 wedge stops; whether «#207» is live · **hardware risk** formatting the Lexar and
`$0000_0F14` (both authorised) · **who can observe** the bench agent; Stephen for the cycles and the swap · **runs that carry state**
none; every run starts from a checked reformat · **run length** ≤ 180 s each, 31 runs · **repeatability** cogcwd ×19, each
write_integrity arm ×4 · **variant matrix** one SHA plus one md5-gated OLD tree, two cards, three arms.

## Read into the hand-back

One row per run: order · card · arm · UTC start · minutes since that card's cycle · totals or die point · the readings verbatim · log
name. Both cycle times. Any reformat that failed to init. Versions once, the false-abort count.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA or md5 gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-05, CROSSING 63. SPENT — see the status table.

**PLAN ITEM:** «#208» (reopened by gate 1, «#205») — locate the cmd-35 (`WRITE_H`) wedge inside the worker: which of the eight
new write-handle phase points it stops at, and whether the worker cog is still running.

**ROOT CAUSE:** DOCs/Analysis/GATE1-LEXAR-FAILURES-2026-10-05.md §6-§7 — **not named; this crossing is a DISCRIMINATION.** By
reading, the wedged command is a short append that should take microseconds with no card I/O, so the pinned WORKER line names one
of H-wild (running but not the code as written), H-halt (the cog stopped), H-params (another caller's parameters) or a stranded
caller.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`05f0e66`**; `git log --oneline -1 -- src/micro_sd_fat32_fs.spin2`
must print **`05f0e66`**; `git log --oneline -1 -- src/regression-tests/` must print **`05f0e66`**. Anything else: stop, hand back.

**BUILD:** the harness's ordinary suite build, plus `-D SD_TEST_CRC_DEFAULT_OFF` exactly where written. ⛔ No `--stack-report`.

⚠ **ASK STEPHEN FOR A POWER CYCLE FIRST.** Run 1's reformat is the first program after it (crossing 62's wedge came 1.6 min in).

**CARD: the RED Lexar A1 V30 U3 64GB (`$3354_9024`)**, seated. Format authority: Stephen 2026-09-12 and 2026-09-23 01:11Z.

⚠ **If a checked reformat reports `Could not initialize SD card`**, record which run came before it, ask Stephen for a power cycle,
and continue with the next run.

⛔ **Every command is one bare allowlisted call from `tools/`**: `./run_regression.sh --reformat-only` (checked) before **every**
run, then `./run_test.sh ../src/regression-tests/<suite>.spin2 [-D …] -t N`. Never chain, never parallel, no re-runs.

⭐ **BOARD TIME: about 4 minutes if nothing wedges; at most about 15** (each wedge runs to its `-t`, chosen so the 60 s WEDGE banner
prints).

## THE RUNS — product-first, alternating

| # | suite / arm | `-t` | THE READING to copy into the hand-back |
|---|---|---|---|
| 1 | `SD_RT_cogcwd_tests` (first suite after the cycle) | 90 | totals or die point; **if it wedges: the first and the last WORKER line verbatim (phase, arg, `cog=`), the MAILBOX line, the WEDGE banner**, and the test number |
| 2 | `SD_RT_cogcwd_tests -D SD_TEST_CRC_DEFAULT_OFF` | 90 | as run 1 |
| 3 | `SD_RT_cogcwd_tests` | 90 | as run 1 |
| 4 | `SD_RT_cogcwd_tests -D SD_TEST_CRC_DEFAULT_OFF` | 90 | as run 1 |
| 5 | `SD_RT_cogcwd_tests` | 90 | as run 1 |
| 6 | `SD_RT_stress_tests` | 120 | totals or die point; as run 1 if it stalls; every `MAILBOX DESYNC` line |

⛔ **Do not stop at a failure — each die point is the datum.** Let each dead run reach its `-t`; the next download resets the P2.

## Pre-registered readings — of a WORKER line that stops changing

| reading | means |
|---|---|
| `cog=STOPPED` | **H-halt** — the worker cog died; its phase is the last point it passed |
| `cog=running phase=dispatch` | stuck between the latch and `do_write_h`'s first statement → **H-wild** |
| `wrh-entry` / `wrh-accepted` / `wrh-copied` / `wrh-returned` frozen, `cog=running`, args sane | **H-wild** at that point |
| `wrh-entry handle` outside 0..5, or `wrh-accepted count` not 9, 2 or 64 | **H-params** — another caller's parameters |
| `wrh-flush sector=4_294_967_295` frozen, no `write-data` after it | stuck in a flush of a clean buffer (straight-line code) → **H-wild** |
| `wrh-loop remaining=` changing while marks move | **H7** — an unmarked loop after all |
| `phase=idle`, done seq equal to the waiting seq | the worker answered and the caller never woke — **stranded caller** (H5 family) |
| no wedge in any run | the rate is low or the added marks moved a race — itself a reading |

Known framework behaviour, NOT findings: `[exec=N decl=1]` on passing tests; INIT lines for cog 3; `evaluateSubValue` prints only on
a failure.

## The seven attributes

**purpose** discrimination: where the cmd-35 wedge stops · **hardware risk** formatting the Lexar (authorised) · **who can observe**
the bench agent alone · **runs that carry state** none; every run starts from a checked reformat · **run length** ≤ 120 s each,
6 runs · **repeatability** cogcwd ×5 · **variant matrix** one SHA, one `-D` arm, alternating.

## Read into the hand-back

One row per run: order · arm · UTC start · minutes since the cycle · totals or die point · the reading verbatim · log name. Any
reformat that failed to init. Versions once, the false-abort count.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-05, CROSSING 62. SPENT — see the status table.
**PLAN ITEM:** «#205», with «#208» — decide what made crossing 61's four suites go silent: their POSITION in a long run after a
power cycle (they were suites 24-29, all past ~25 minutes; the parked «#167» shape), or the new CRC-ON default of `b45c340`
(crossing 59 at `6fd3172`, CRC off, lost only stress), or neither.

**ROOT CAUSE:** not named — a DISCRIMINATION. Each of the four suites runs FIRST-ish after a power cycle, alternately on the default
build (CRC on) and with `-D SD_TEST_CRC_DEFAULT_OFF` (init leaves CRC off, exactly as before TD-011), so position and CRC mode are
not confounded.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`34362c7`**; `git log --oneline -1 -- src/micro_sd_fat32_fs.spin2`
must print **`34362c7`**; `git log --oneline -1 -- src/regression-tests/` must print **`b45c340`**. Anything else: stop, hand back.

**BUILD:** the harness's ordinary suite build, plus `-D SD_TEST_CRC_DEFAULT_OFF` exactly where written. ⛔ No `--stack-report`.

⚠ **ASK STEPHEN FOR A POWER CYCLE FIRST.** Run 1's reformat is the first program after it.

**CARD: the RED Lexar A1 V30 U3 64GB (`$3354_9024`)**, seated. Format authority: Stephen 2026-09-12 and 2026-09-23 01:11Z.

⚠ **If a checked reformat reports `Could not initialize SD card`**, record which run came before it, ask Stephen for a power cycle,
and continue with the next run.

⛔ **Every command is one bare allowlisted call from `tools/`**: `./run_regression.sh --reformat-only` (checked) before **every**
run, then `./run_test.sh ../src/regression-tests/<suite>.spin2 [-D …] -t N`, and **after runs 1 and 2 only**, `md5
../src/regression-tests/SD_RT_multicog_tests.bin` (one bare call, before the next reformat). Never chain, never parallel, no
re-runs.

⭐ **BOARD TIME: about 10 minutes**, plus the cycle.

## THE RUNS — alternating, product-first

| # | suite / arm | `-t` | THE READING to copy into the hand-back |
|---|---|---|---|
| 1 | `SD_RT_multicog_tests` (first suite after the cycle) | 30 | totals or die point (last line, its timestamp); any `LAST R1` / `BUS HEALTH` / `FAILED` line; the md5 |
| 2 | `SD_RT_multicog_tests -D SD_TEST_CRC_DEFAULT_OFF` | 30 | as run 1, with its md5 |
| 3 | `SD_RT_cogcwd_tests` | 30 | totals or die point; any `WEDGE` / `MAILBOX` line |
| 4 | `SD_RT_cogcwd_tests -D SD_TEST_CRC_DEFAULT_OFF` | 30 | as run 3 |
| 5 | `SD_RT_stress_tests` | 30 | totals or die point; any `MAILBOX DESYNC` line |
| 6 | `SD_RT_stress_tests -D SD_TEST_CRC_DEFAULT_OFF` | 30 | as run 5 |
| 7 | `SD_RT_defrag_tests` | 90 | totals or die point |
| 8 | `SD_RT_defrag_tests -D SD_TEST_CRC_DEFAULT_OFF` | 90 | as run 7 |

⛔ **Do not stop at a failure — each die point is the datum.** Let each dead run reach its `-t`; the next download resets the P2.

## Pre-registered readings

| reading | means |
|---|---|
| runs 1 and 2 md5s are equal | the arm did not reach the driver — every even run is void |
| default runs FAIL, CRC-off runs PASS | **the CRC-ON default is implicated** — a command path, a response the card now sends, or the retry |
| default and CRC-off runs both PASS | the silence is POSITION / time since the cycle (crossing 61 ran them past ~25 min) — the «#167» family, not this build |
| default and CRC-off runs both FAIL | the build or the suites themselves, not the CRC mode — «#208» |
| a mix that follows run order, not arm (early pass, late fail) | position again, with a shorter onset |

## The seven attributes

**purpose** discrimination: position vs CRC mode · **hardware risk** formatting the Lexar (authorised) · **who can observe** the
bench agent alone · **runs that carry state** none; every run starts from a checked reformat · **run length** ≤ 90 s each, 8 runs ·
**repeatability** each suite ×2, one per arm · **variant matrix** one SHA, one `-D` arm, alternating.

## Read into the hand-back

One row per run: order · arm · UTC start · minutes since the cycle · totals or die point · the reading verbatim · log name; the two
md5s. Any reformat that failed to init. Versions once, the false-abort count.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-05, CROSSING 61. SPENT — see the status table.

**PLAN ITEM:** «#205» (plan §8) — gate-1 CERTIFICATION restarted from zero, card 1 of 2: the full parade on the RED Lexar at
`b45c340`, which turns card-side CRC checking on by default and retries a CRC-rejected single-block write (Stephen's ruling
2026-10-05, Option A, TD-011). Every suite now runs with CRC on, so the parade is also the change's broad verification.

**ROOT CAUSE:** not applicable — a CERTIFICATION. Product: one transcript, `FAILED SUITES (0)` or the suites that failed, plus the
named readings below from two suite logs. The stress stall («#208») is open and unreproduced since crossing 59; this parade
measures it again.

**SHA to run (SEALED):** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`b45c340`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`b45c340`**; `git log --oneline -1 -- src/regression-tests/`
must print **`b45c340`**. Anything else: stop, hand back without running.

**BUILD:** the suites exactly as the harness builds them. No `-D`, no `--stack-report`, no `--include-format`, no `--from`, no
`--stop-on-failure`.

⚠ **ASK STEPHEN FOR A POWER CYCLE FIRST.** The parade's preflight is then the first program.

**CARD: the RED Lexar A1 V30 U3 64GB (`$3354_9024`)**, seated. Format authority: Stephen 2026-09-12 and 2026-09-23 01:11Z.

**THE COMMAND — one bare allowlisted call from `tools/`:** `./run_regression.sh`. ⛔ Do not interrupt it, do not re-run a suite,
do not resume with `--from`. A red suite is a reading: let the parade finish.

⭐ **BOARD TIME: about 30 minutes.** Stephen is needed only for the cycle at the start.

## Pre-registered readings

| reading | means |
|---|---|
| `FAILED SUITES (0)` | card 1 certifies at `b45c340`; crossing 62 (the Gigastone 8GB) follows after a swap planned with Stephen |
| a suite fails | its shape is read from its log here; it reopens the section that owns it; certification restarts on BOTH cards after the fix |
| a suite dies silent | the same; its die point and last observer line are the datum |
| crc_validation test 4: the `[write-crc CMD59 OFF]` line reads stored; the ON limbs read: one bad attempt → status `0`, re-sends +1, 512 as written; every attempt bad → `E_WRITE_REJECTED`, token `$0B`, re-sends +2, 512 as seeded | the default-on CRC and the single-block retry work on this card |
| crc_validation, the CMD24-refusal test: refused once → `0`, re-sends 1, sector `$5A`; refused every time → `E_WRITE_REJECTED`, re-sends 2, seed `$A5` kept | the CMD24 CRC-7 retry works |
| crc_validation test #23: `commandCRCChecking()` after mount is ON for this card | the enable rule fired |
| error_injection test 35: `commandCRCChecking()` after `stop()` is FALSE | `stop()` hands the card back with checking off |

## The seven attributes

**purpose** certification · **hardware risk** formatting the Lexar (authorised) · **who can observe** the bench agent alone ·
**runs that carry state** none; the harness reformats before every suite · **run length** about 30 min, one invocation ·
**repeatability** the same parade runs on card 2 in crossing 62 · **variant matrix** one SHA, one card.

## Read into the hand-back

The transcript's name; verbatim its banner, preflight identify line, final summary table and `FAILED SUITES` line. **Verbatim from
the crc_validation log:** test 4's `[write-crc …]` lines, the CMD24-refusal test's result lines, and test #23's lines; **from the
error_injection log:** test 35's lines. For each failing suite: its log, the failing tests and sub-checks with values, or its die
point and the last two lines it printed. Versions once, the false-abort count.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-05, CROSSING 60. SPENT — see the status table.

**PLAN ITEM:** «#207» (data integrity) and «#208» (multi-cog stall), reopened by gate 1 («#205») — two discriminations, product
first: (1) does this card check the CRC-16 on WRITE data, with command CRC checking off (the mount default) and on; (2) does a
stress caller cog hold an attention it was never sent.

**ROOT CAUSE:** DOCs/Analysis/GATE1-LEXAR-FAILURES-2026-10-05.md §3-§4 — **not named; this crossing is a DISCRIMINATION** with
two named products: the card's data-response token and read-back for a deliberately bad write CRC in each CMD59 state (H1, the
unprotected write direction), and the attention flag at each caller cog's entry, first call and last call (H5).

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`011e90b`**; `git log --oneline -1 -- src/micro_sd_fat32_fs.spin2`
must print **`6fd3172`**; `git log --oneline -1 -- src/regression-tests/` must print **`011e90b`**. Anything else: stop, hand back
without running.

**BUILD:** the harness's ordinary suite build, plus the `-D` symbols exactly as written per run. ⛔ No `--stack-report`.
⚠ `-D ST_ARM_ATN_PROBE` is not built by the container's compile gate (it builds defaults only). If run 2 fails to COMPILE, copy
the compiler's error lines verbatim, skip runs 3-4, and continue with run 5.

**NO POWER CYCLE NEEDED.** Crossing 59 ended with the closing audit OK and the board powered. If a reformat cannot initialise, ask
Stephen for a cycle.

**CARD: the RED Lexar A1 V30 U3 64GB (`$3354_9024`)**, seated, unchanged. Format authority: Stephen 2026-09-12 and 2026-09-23
01:11Z. Run 1 overwrites one raw scratch sector past the FATs (the same one crc_validation tests 23 and 29 already write).

⚠ **If a checked reformat reports `Could not initialize SD card`**, record which run came before it, ask Stephen for a power
cycle, and continue with the next run.

⛔ **Every command is one bare allowlisted call from `tools/`**: `./run_regression.sh --reformat-only` (checked) before **every**
run, then `./run_test.sh ../src/regression-tests/<suite>.spin2 [-D …] -t N`. Never chain, never parallel, no re-runs (a download
that dies before the first test line is re-issued once and counted as a host fault).

⭐ **BOARD TIME: about 6 minutes.**

## THE RUNS — product-first

| # | suite / arm | `-t` | task | THE READING to copy into the hand-back |
|---|---|---|---|---|
| 1 | `SD_RT_crc_validation_tests` | 30 | «#207» **product 1** | totals; **both `[write-crc CMD59 OFF]` and `[write-crc CMD59 ON]` lines verbatim** (or the NOT RUN / skip line); any failing sub-check with values |
| 2 | `SD_RT_stress_tests -D ST_ARM_ATN_PROBE` | 60 | «#208» **product 2** | totals or die point; **every ATN-probe line verbatim** (self-test, suite cog, each worker cog); every `MAILBOX DESYNC` / `DESYNC DETAIL` line |
| 3 | as run 2 | 60 | «#208» | as run 2 |
| 4 | as run 2 | 60 | «#208» | as run 2 |
| 5 | `SD_RT_fatchain_tests` | 40 | «#207» | totals; any `Value mismatch` line verbatim |

⛔ **Do not stop at a failure — each die point is the datum.** Let each dead run reach its `-t`; the next download resets the P2.

## Pre-registered readings — the container decides from these, the bench copies them

| run | reading | means |
|---|---|---|
| 1 | OFF: status `0`, token `$05`, read-back 512 as written | the card does NOT check write-data CRC by default — **H1 stands**: a wire flip on a write is stored silently |
| 1 | ON: status `-5`, token `$0B`, read-back 512 as seeded | **CMD59 ON protects write data on this card** — the default-off question goes to Stephen with this reading |
| 1 | ON: status `0`, token `$05`, stored | CMD59 does not protect write data on this card even when asked |
| 1 | anything else (e.g. `$0B` with CMD59 off) | a third behaviour — copy verbatim |
| 2-4 | self-test reads `1 1 0` | the probe works; every other probe reading in that log counts |
| 2-4 | self-test reads anything else | that log's probe readings are void |
| 2-4 | a worker reads `1` at entry | an attention was delivered at or before COGINIT (H5, the stray's origin is next) |
| 2-4 | `0` at entry, `1` before the first call | the stray arrived between entry and the first call |
| 2-4 | `0` / `0`, `1` after the last call | a leftover attention at the end — fits the +1 offset model |
| 2-4 | all `0` with a desync | rules out a stray pending BEFORE the first call only |
| 5 | 2/2 | the flip did not recur standalone (one sample; not a verdict on F1) |

Known framework behaviour, NOT findings: `[exec=N decl=1]` on passing tests; runs under 5 s show only the `t=0s` observer tick;
`evaluateSubValue` prints only on a failure; INIT lines for worker cogs.

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ No gate 1 (it restarts on both cards after the fixes), no card swap, no `--stack-report`, no source change.

## The seven attributes

**purpose** discrimination: write-CRC protection, stray attention · **hardware risk** formatting the Lexar and one raw scratch
sector (authorised) · **who can observe** the bench agent alone · **runs that carry state** none; every run starts from a checked
reformat · **run length** ≤ 60 s each, 5 runs · **repeatability** the stress arm ×3 · **variant matrix** one SHA; one `-D` arm.

## Read into the hand-back

One row per run: order · arm · UTC start · totals or die point · the reading verbatim · log name. Any reformat that failed to
init, and the run before it. Versions once, the false-abort count.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-04, CROSSING 59. SPENT — see the status table.

**PLAN ITEM:** «#205» (plan §8, DOCs/Plans/DRIVER-BACK-ON-THE-AIR-SPRINT-PLAN.md) — gate-1 CERTIFICATION, card 1 of 2: the full
regression parade on the RED Lexar. Card 2 (the Gigastone 8GB SDHC) is crossing 60, after a card swap planned with Stephen.

**ROOT CAUSE:** not applicable — this is a CERTIFICATION, not a diagnosis. Its product is one transcript whose verdict is
`FAILED SUITES (0)` or names the suites that failed. Every code task the plan requires has landed; the last driver change,
`6fd3172`, was verified in crossing 58.

**SHA to run (SEALED):** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`6fd3172`**;
`git log --oneline -1 -- src/micro_sd_fat32_fs.spin2` must print **`6fd3172`**; `git log --oneline -1 -- src/regression-tests/`
must print **`6fd3172`**. Anything else: stop, hand back without running. ⛔ Any source edit after this parade decertifies it.

**BUILD:** the suites exactly as the harness builds them. No `-D`, no `--stack-report`, no `--include-format`, no `--from`, no
`--stop-on-failure`.

⚠ **ASK STEPHEN FOR A POWER CYCLE FIRST.** The parade's preflight (card identify, sweep-start fsck) is then the first program.

**CARD: the RED Lexar A1 V30 U3 64GB (`$3354_9024`)**, seated. Format authority: Stephen 2026-09-12 and 2026-09-23 01:11Z.

**THE COMMAND — one bare allowlisted call from `tools/`:**

```
./run_regression.sh
```

It runs every gate-1 suite in order with a reformat before each, scores each suite (silence is a FAIL), and tees a transcript to
`tools/logs/sweep_<stamp>.txt`. ⛔ Do not interrupt it, do not re-run a suite, do not resume with `--from`. A red suite is a
reading, not a reason to stop: let the parade finish.

⭐ **BOARD TIME: about 30 minutes.** Stephen is needed only for the cycle at the start.

## Pre-registered readings

| reading | means |
|---|---|
| `FAILED SUITES (0)` | card 1 certifies; crossing 60 (the Gigastone 8GB) follows after the swap |
| a suite fails | its shape is read from its log here; it reopens the plan section that owns that shape, and the certification restarts from zero on BOTH cards after the fix |
| a suite dies silent (no totals) | the same, and its die point and last observer line are the datum (S9's shape is the first candidate) |

## The seven attributes

**purpose** certification · **hardware risk** formatting the Lexar (authorised) · **who can observe** the bench agent alone ·
**runs that carry state** none; the harness reformats before every suite · **run length** about 30 min, one invocation ·
**repeatability** the same parade runs on card 2 in crossing 60 · **variant matrix** one SHA, one card.

## Read into the hand-back

The transcript's name, and verbatim: its banner (invocation, SHA, compiler version), its preflight identify line, the final summary
table, and the `FAILED SUITES` line. For each failing suite: its log name, the failing test numbers and sub-checks with values, or
its die point and the last two lines it printed. Versions once, the false-abort count.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.

---

# BENCH RUN ORDER — 2026-10-04, CROSSING 58. SPENT — see the status table.

**PLAN ITEM:** «#209» — verify the root-cause fix (`6fd3172`: every streamer burst takes the other data pin out of smart mode) on the read path (confirmed mechanism) and the write path (H5w, inferred), and re-run S9 — the default error_injection that hung after #22 in crossing 57 — as the first suite after a power cycle.

**ROOT CAUSE:** DOCs/Analysis/POST-FAULT-CARD-STATE-2026-10-03.md §8 — **NAMED and fixed:** SCK clocks every sync-serial pin whose B-input it drives; a read burst left MOSI's shifter, and a write burst left MISO's receiver, clocked and un-reset. This crossing is the VERIFICATION, plus one re-run of an unnamed hang (S9) whose product is a named quantity: does it recur, and where.

**SHA to run:** `git log --oneline -1 -- src/ diagnostic-tests/` must print **`6fd3172`**; `git log --oneline -1 -- src/micro_sd_fat32_fs.spin2`
must print **`6fd3172`**; `git log --oneline -1 -- src/regression-tests/` must print **`6fd3172`**. Anything else: stop, hand back
without running.

**BUILD:** the harness's ordinary suite build (default), plus the `-D` symbols exactly as written per run. ⛔ No `--stack-report`.
⛔ `RC_ARM_REBUILD_MOSI` and `SD_TEST_REBUILD_MOSI_AFTER_READ` NO LONGER EXIST — the fix replaced them; never pass either.

⚠ **ASK STEPHEN FOR A POWER CYCLE FIRST.** Crossing 57 left the P2 hung (run 4) and the card un-reformatted after it. After the
cycle, run 1's reformat is the first program; run 1's suite is the first suite.

**CARD: the RED Lexar A1 V30 U3 64GB (`$3354_9024`)**, seated, unchanged. Format authority: Stephen 2026-09-12 (every catalog
card except `$0000_0E2F`) and 2026-09-23 01:11Z for this card.

⚠ **If a checked reformat reports `Could not initialize SD card`**, record which run came before it — that run is the datum — ask
Stephen for a power cycle, and continue with the next run. Do not re-run the one that preceded it.

⛔ **Every command is one bare allowlisted call from `tools/`**: `./run_regression.sh --reformat-only` (checked) before **every**
run, then `./run_test.sh ../src/regression-tests/<suite>.spin2 [-D …] -t N`. Never chain, never parallel, no re-runs (a download
that dies before the first test line is re-issued once and counted as a host fault).

⭐ **BOARD TIME: about 6 minutes**, plus the cycle.

---

## THE RUNS — product-first

| # | suite / arm | `-t` | task | THE READING to copy into the hand-back |
|---|---|---|---|---|
| 1 | `SD_RT_error_injection_tests` (first suite after the cycle) | 60 | S9 + «#209» write path | totals or die point (last `-> pass`, last line, its timestamp); every failing sub-check of #40, #41, #42 with values; any observer line after #22 verbatim |
| 2 | `SD_RT_recovery_tests -D RC_ARM_CAPTURE_R1` | 15 | «#209» read path | totals; both `RC_ARM_CAPTURE_R1` lines; any failing sub-check with values |
| 3 | `SD_RT_recovery_tests -D RC_ARM_SHORT_CLOCK_24 -D RC_ARM_CAPTURE_R1` | 15 | «#209» read path, second phase | as run 2 |
| 4 | `SD_RT_multiblock_tests` | 30 | write-path no-regression («#211») | totals; #8's `written=` / `lastRawSectorCount=` line; any failing sub-check |
| 5 | `SD_RT_multicog_tests` | 20 | «#208», heavy traffic on the new burst sites | totals; any `LAST R1` / `BUS HEALTH` / `FAILED` line |
| 6 | `SD_RT_error_injection_tests` | 60 | S9 repeat | as run 1 |

⛔ **Do not stop at a failure — each die point is the datum.** Let each dead run reach its `-t`; the next download resets the P2.

## Pre-registered readings — the container decides from these, the bench copies them

| run | reading | means |
|---|---|---|
| 1, 6 | reaches END_SESSION | S9 did not recur (on the fixed build, first after a cycle) — it stays OPEN as an observation, not closed |
| 1, 6 | dies again after #22 / before #23 | S9 is deterministic on this card at this point in the suite — it becomes its own plan section |
| 1, 6 | dies elsewhere | S9 is a hang that moves — record the die point; it joins the parked «#167» shape census |
| 1, 6 | **#41 passes** | the read-path fix holds in the multi-block path |
| 1, 6 | **#42 passes** (armed `-5`, zero written, stop `WS_STOP_FD`, both recoveries `0`) | **H5w confirmed and fixed** |
| 1, 6 | #42 armed `-5` with stop `WS_STOP_FD`, but a recovery limb fails | the MISO fix holds; the card does not find a `$FD` sent off its grid — a separate, card-side question |
| 1, 6 | #42 armed `-1`, stop `NONE` (as crossing 57) | H5w is not the write-path mechanism, or the fix does not reach it |
| 2, 3 | **10/10**: armed `-4` R1 `$00`, recovery `0` R1 `$00` | **the read-path fix works** at 4 left-over bits (8 and 24 withheld) |
| 2, 3 | any `-7` | the fix is incomplete |
| 4 | **10/10**, #8 `written=-4 lastRawSectorCount=2` | the write path is unchanged where it was healthy |
| 5 | **16/16** | no regression under contention |

Known framework behaviour, NOT findings: `[exec=N decl=1]` on passing tests; runs under 5 s show only the `t=0s` observer tick;
`evaluateSubValue` prints only on a failure, so a passing sub-check leaves no line; INIT lines for cogs 3-5 in multicog.

## WHAT IS NOT IN THIS CROSSING, AND WHY

⛔ No gate 1 (it follows once this crossing is green, «#205»), no card swap, no `--stack-report`, no source change, no 16/32/
remount arms (whole-byte and remount behaviour were measured before the fix and the fix does not touch them).

## The seven attributes

**purpose** verification of a root-cause fix, plus one re-run of an unnamed hang · **hardware risk** none beyond formatting the
Lexar (authorised) · **who can observe** the bench agent alone · **runs that carry state** none; every run starts from a checked
reformat · **run length** ≤ 60 s each, 6 runs · **repeatability** error_injection ×2 · **variant matrix** one SHA; two
recovery arms.

## Read into the hand-back

One row per run: order · arm · UTC start · whether it was the first after the cycle · totals or die point · the reading verbatim
· log name. Any reformat that failed to init, and the run before it. Versions once, the false-abort count.

## THE HAND-BACK

Observations into `SOCKET-SHMOO-RUN-NOTES.md` **first**, commit, then flip and enter the wait:

```bash
$(git rev-parse --show-toplevel)/tools/baton_flip.sh .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench
```

Stop anything you start in the background before reporting. If the SHA gate fails at pickup, hand back without running.
