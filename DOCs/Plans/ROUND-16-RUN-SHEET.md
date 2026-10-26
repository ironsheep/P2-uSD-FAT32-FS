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
>
> **Collapsed again 2026-10-26.** Crossings 58-76 had re-grown below the index as 19 full SPENT
> blocks (1,854 lines). Their full text is **`git show 571b59e:DOCs/Plans/ROUND-16-RUN-SHEET.md`**;
> each of their index lines names `571b59e:` and the line its block starts on there. No crossing
> is live now.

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
$(git rev-parse --show-toplevel)/tools/baton_flip.sh --from bench .claude/baton-round-16 container "<what ran, what it showed>"
$B wait   "$T" bench 0 600                     # then ENTER THE WAIT, under run_in_background (exit 4: stale holder)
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

## Authoring the next crossing — the live block's required lines

The live block is a section headed `# BENCH RUN ORDER — <date>, CROSSING <n>. THIS IS THE ORDER`,
appended after the index. `tools/baton_flip.sh` reads it, and central's `baton-flip.sh` reads the
whole sheet, so the lines below are checked mechanically when the container flips to the bench.
Each required line sits at the start of its own line in the live block.

- **Plan and cause (this project's check).** One line `PLAN ITEM:` naming the task the crossing
  serves, or `none` with the reason. One line `ROOT CAUSE:` citing an existing analysis file, or
  `n/a` with what the run produces. Both are searched only inside the live block.
- **Purpose (central).** Exactly one line `PURPOSE:` on the whole sheet, valued `diagnosis` or
  `certification`. A diagnosis question and a certification claim are two sheets, never one.
- **Settles (central).** One line `SETTLES:` per question the visit answers: a single line, at
  least three distinct words, never a placeholder. Every one is checked.
- **Diagnosis.** Each `SETTLES:` text needs a matching open entry in the hypothesis ledger
  (`HYPOTHESIS_DOC`, container-only, never read by the bench), in the form
  `HYPOTHESIS[open]: <cause> (settles: <that SETTLES text>)`. A status change is a new line.
  The cause under test never goes on the sheet.
- **Certification.** One line `CERTIFIES:` per claim, ending `at <commit>`: the spec claim, then the
  seven-to-forty-hex commit of the build that is being certified. The commit must exist and the
  scoped source (`src/ diagnostic-tests/`) must be identical to it at the flip.
- **Order the runs by hardware configuration.** Group steps by card, socket and wiring so each
  physical change (a card swap, a jumper, the wires on or off) happens once, between groups, and
  never inside one. The step table's `NEXT CARD` column names each seating.

The flip is run from the container as
`tools/baton_flip.sh --from container .claude/baton-round-16 bench '<doing>'`. It takes
`--from` as its first argument, supplies this sheet to central itself, and takes the ledger from
the `HYPOTHESIS_DOC` environment variable.

---

## Index of spent blocks — one line each

Full text: `git show 69d4f9c:DOCs/Plans/ROUND-16-RUN-SHEET.md`, from the line named; a row written
`571b59e:N` is at `git show 571b59e:DOCs/Plans/ROUND-16-RUN-SHEET.md`, line N. What each run
observed is in `SOCKET-SHMOO-RUN-NOTES.md`.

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
| `571b59e:1766` | BENCH RUN ORDER — 2026-10-04, CROSSING 58 (at `0d6d30f`, build `6fd3172`). SPENT — RAN as session 153 (`93d62ae`). **ALL GREEN, the fix VERIFIED:** error_injection 42/42 ×2 (#41 and #42 pass for the first time), recovery 10/10 at 8 and 24 withheld (armed `-4`, recovery `0`), multiblock 10/10, multicog 16/16. S9 did not recur. «#209» closed. |
| `571b59e:1701` | BENCH RUN ORDER — 2026-10-04, CROSSING 59 (at `18bd923`, sealed `6fd3172`). SPENT — RAN as session 153 (`65f6aea`), transcript `sweep_261004-181324.txt`. **Gate 1 on the RED Lexar NOT certified: `FAILED SUITES (2)`** — fatchain #1 one-bit flip (`$E5`→`$F5`, byte 14 of one cluster-1 sector), stress silent after cog-3 `MAILBOX DESYNC` (echo = sent). 27 green, 634/1, audit 23/23. Analysis `DOCs/Analysis/GATE1-LEXAR-FAILURES-2026-10-05.md`. Card 2 not run; certification restarts on both cards after the fixes. |
| `571b59e:1609` | BENCH RUN ORDER — 2026-10-05, CROSSING 60 (at `2dc5d9d`). SPENT — RAN as session 153 (`92d62e8`). **The card STORES a bad-CRC write with CMD59 off (status `0`, token `$05`) and DISCARDS it with CMD59 on (`-5`, `$0B`).** stress with the attention probe 5/5 ×3, self-test `1 1 0`, every probe `0`, no desync — the stall did not reproduce. fatchain 2/2. Stephen ruled Option A; landed `b45c340` (TD-011). |
| `571b59e:1545` | BENCH RUN ORDER — 2026-10-05, CROSSING 61 (at `c82b699`, sealed `b45c340`). SPENT — RAN as session 153 (`270b669`), transcript `sweep_261004-221003.txt`. **Every named CRC reading fired as pre-registered** (OFF stores; ON 1-bad re-sent and stored; ON every-bad `-5` `$0B` seed kept; CMD24 refusal re-sent; ON after mount; OFF after `stop()`). **Gate 1 NOT certified: `FAILED SUITES (4)`, all silent 0/0 at 121 s** — multicog (worker `-40`, then ~1 KB of raw bytes every 5 s), cogcwd (WEDGE on cmd 35 seq 51, worker frozen at `dispatch`), stress (silent at #1), defrag (cut mid-line). Suites 1-23, 26, 28 green, 600/0. Worker stack deepest 166/256, as before. |
| `571b59e:1468` | BENCH RUN ORDER — 2026-10-05, CROSSING 62 (at `6dc7fda`, build `34362c7`). SPENT — RAN as session 153 (`77e60d4`). **7 of 8 green within 5.2 min of a cycle — position is OUT.** The one failure: cogcwd on the CRC-on default, wedged in #4 at 1.6 min (cog 1 on cmd 35 seq 125, `phase=dispatch cmd=35` frozen); its CRC-off twin 5/5. multicog, stress, defrag green on both arms; md5s differ. Analysis §6-§7. |
| `571b59e:1387` | BENCH RUN ORDER — 2026-10-05, CROSSING 63 (at `bc6f8fa`, build `05f0e66`). SPENT — RAN as session 154 (`75d17ac`). **6 of 6 green, NO wedge** — cogcwd 5/5 ×5 (3 default, 2 CRC-off), stress 5/5, desyncs 0, all 3.5-5.2 min (lower bound) after a cycle. The `cog=running` field and live phases print; no `wrh-*` phase ever printed. Defect stays open. Analysis §8. |
| `571b59e:1260` | BENCH RUN ORDER — 2026-10-05, CROSSING 64 (at `1264baa`, build `05f0e66` + md5-gated OLD tree `8213362`). SPENT — RAN as session 154 (`0acff86`). **Lexar 16/16, NO wedge** (cogcwd 12/12, 7 inside 3.5 min of the cycle). **Violet `$0000_0F14`:** OLD 12/13 ×4 — #13 only, a count-vs-status artifact of the arm's build (the container's error), every content test passed; SCK-ONLY and TODAY 13/13 ×4; cogcwd 5/5 ×3. «#207» positive control did NOT fire. Analysis §10. |
| `571b59e:1183` | BENCH RUN ORDER — 2026-10-05, CROSSING 65 (at `1305688`, sealed `05f0e66`). SPENT — RAN as session 154 (`79ce95e`), transcripts `sweep_261005-135153.txt` / `sweep_261005-143437.txt`. **Gate 1 NOT certified on either card:** Lexar `FAILED SUITES (4)` 572/3, Gigastone 8GB `FAILED SUITES (15)` 293/1. **«#208» caught as `cog=STOPPED` twice** (Lexar multicog at `dispatch cmd=30`; 8GB cogcwd at `read-fat`); six cogs `INIT $0 $0` in 91 ms; impossible counter values. Lexar CRC readings all as worded; 8GB none reached. Analysis §11. |
| `571b59e:1096` | BENCH RUN ORDER — 2026-10-06, CROSSING 66 (at `99ec9d0`, `d89d78c`, driver `05f0e66`). SPENT — RAN as session 154 (`ae0368b`). Self-test 3/3. 8GB `FAILED SUITES (14)`, **Lexar `FAILED SUITES (19)`** (c65 same driver: 4). Watch tripped in failing AND passing suites; impossible values are image words read at unaligned offsets; corruption reaches cog 0. Ledger "Crossing 66". |
| — | BENCH RUN ORDER — 2026-10-06, CROSSING 67 (at `1b52741`, `aaf9ac7`). SPENT — STOPPED at Part 0 per the sheet (`ffde124`): the pin watch keyed on "high", and **P15 idles HIGH on this rig** (adapter pull-up; P14 idles low) — read 3 ms after a cycle, no driver. All seven mailbox rules fired as planted; `PREVIOUS SAMPLE` line works. Probe and parade not run. Fixed in `3122985` (departure from idle level). |
| `571b59e:1019` | BENCH RUN ORDER — 2026-10-06, CROSSING 68 (at `7c7cc63`, `3122985`). SPENT — RAN as session 154 (`55efc85`). Self-test 3/3; **align probe 16/16** (unaligned block transfers and longmove exact). Lexar **`FAILED SUITES (22)`**, closing audit REPAIRS NEEDED (FSInfo free count). No FOREIGN PIN in any reporting suite. Failures scale with the read-only observer (4 → 19 → 22); cog 0 computes wrongly. Ledger "Crossing 68" (candidate C8, the clock). |
| `571b59e:938` | BENCH RUN ORDER — 2026-10-07, CROSSING 69 (at `f9a5b1f`, driver `05f0e66`). SPENT — RAN as session 154 (`1310880`). **350 MHz 12 of 12 died silent; 250 MHz 12 of 12 reached totals, Fail 0**; `clkfreq` matched every arm. Stephen: the clock is the lever, not the cause. **Confounded** — the arms also differ in MISO sample mode (on-edge at hp=7, pre-edge at hp=5). Ledger "C8" and its 2026-10-07 reading. |
| `571b59e:854` | BENCH RUN ORDER — 2026-10-07, CROSSING 70 (at `cb5423a`, `faef77f`). SPENT — RAN as session 154 (`17e8b63`). **Sample mode is not the lever**: 250-ON clean 4/4, 350-PRE cogcwd clean 2/2 / stress died 2/2. Image diffs: no illegitimate code write. **Cog 0 dies silently during `freeSpace()`'s FAT scan**; the suites only look dead at their end. Ledger "Crossing 70". |
| `571b59e:786` | BENCH RUN ORDER — 2026-10-07, CROSSING 71 (at `b7f07e2`). **SUPERSEDED — NEVER FLIPPED, NEVER RAN.** Stephen held the inward line of reasoning: anchor on the last known-good state. Replaced by crossing 72, the known-good swap (`811d33d`, `DOCs/Analysis/KNOWN-GOOD-DIFF-2026-10-07.md`). Its second witness stays in the harness. |
| `571b59e:710` | BENCH RUN ORDER — 2026-10-07, CROSSING 72 (at `6572475`, src `811d33d`). SPENT — RAN as session 154 (`71370b3`), 9 of 12. **V170 never mounted (4/4) — the swap measured nothing**; TODAY lost cog 0 three times (`OBSERVER DOWN`: STOPPED ×1, hung ×2); one +1 written into framework bytecode; cog 0's stack shows a ~32-deep call chain. The card then would not initialise (3 × `FORMAT FAILED`); runs 10-12 not run. `DOCs/Analysis/KNOWN-GOOD-DIFF-2026-10-07.md` §2d. |
| `571b59e:631` | BENCH RUN ORDER — 2026-10-07, CROSSING 73 (at `eb57348`, src `0f6f7f8`). SPENT — RAN as session 154 (`096ced2`), 8 of 8; card recovered after the cycle. **V170 `mount()` -7 in 4/4: v1.7.0 cannot read the MBR on the Lexar** (init succeeds; v1.7.0 was never certified on this card and predates the `+5` read pad) — the swap is invalid on this card. TODAY 0/4 totals; no top-method guard fired. **No further crossing is authored: per Stephen's 2026-10-07 ruling the bench next runs as ONE proof crossing after the ledger closes.** `KNOWN-GOOD-DIFF` §2e. |
| `571b59e:549` | BENCH RUN ORDER — 2026-10-07, CROSSING 74 (at `c5592fb`, src `0f6f7f8`). SPENT — RAN as session 154 (`697ec9c`), 8 of 8, Gigastone 8GB `$0001_B9D5` (identify verified; a PropPlug drop-out fixed by reseat). **V170 `mount()` -7 in 4/4 on the card v1.7.0 was certified on (574/574, 08-12)** — the environment changed since certification; the rig's capture fixtures (V2 mirror harness on P58-P61) named as candidate R7. TODAY 0/4 totals; no guard fired. `UNIFIED-SYMPTOM-CAUSE-MAP` S27. |
| `571b59e:473` | BENCH RUN ORDER — 2026-10-07, CROSSING 75 (at `a3659fc`, src `0f6f7f8`, wires OFF). SPENT — RAN as session 154 (`44e8568`), 8 of 8. **R7 confirmed: v1.7.0 mounts 4/4 with the capture wires off** (-7 with them on). **v1.7.0 also loses cog 0** (OBSERVER DOWN ×3), 0/8 totals → R1's trigger is not the driver diff. First guard line: `cog 0 (the observer) LEFT ITS TOP METHOD`. `UNIFIED-SYMPTOM-CAUSE-MAP` §2a. |
| below, in full | BENCH RUN ORDER — 2026-10-07, CROSSING 76 (at `d87db1e`). SPENT — RAN as session 154 (`795644b`), 6 of 6. **The FULL certified v1.7.0 tree (no observer) died in 2 of 4** (same read_write binary: 49/0 once, silent once; directory decimal flood) → **toolchain or rig**, not the driver diff, not the harness. TODAY: suite cog STOPPED ×6, stack guard broken, `WORKER COG 2 LEFT fs_worker()`. `UNIFIED-SYMPTOM-CAUSE-MAP` §2b. |

*The most recent spent block is kept in full below: it is the working model for authoring the next
crossing, and `tools/check_results_landed.sh` anchors its extractor self-check on a block heading.
Its hand-back commands are updated to the current `--from` form; everything else is as it ran.*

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
$(git rev-parse --show-toplevel)/tools/baton_flip.sh --from bench .claude/baton-round-16 container "<what you ran, what it showed>"
~/.claude/skills/dual-agent-handoff/references/baton.sh wait .claude/baton-round-16 bench 0 600
```
