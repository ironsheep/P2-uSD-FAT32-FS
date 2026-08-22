# Round 16 — Bench Run Sheet

**One ordered pass. Read this; the campaign record is
[SOCKET-SHMOO-RUN-BRIEF.md](SOCKET-SHMOO-RUN-BRIEF.md) and you only need it for
background on a step.**

**Goal:** certify v1.8.0 and produce a catalog measured on the driver that ships.
**Gate:** nothing ships until step 6 (the catalog sweep) has run.

All commands run from `tools/`.

---

## Handoff protocol — it is a skill now, not a section on this page

**Set 2026-08-19; moved off this page 2026-08-21.** The protocol that governs
these two agents — which side you are, custody of the tree, who may change source
and why, when you stop, what each hand-back must carry — is now the
**`dual-agent-handoff`** skill.

**Bench: you already have it.** This tree is a shared mount, so your Claude Code
discovers the skill automatically — it is in your skill list. Invoke
`dual-agent-handoff` and read it before acting on anything below. Run `uname -s`
first; `Darwin` means you are the executing agent, and §4 is your stop list.

```
.claude/skills/dual-agent-handoff/SKILL.md            # the protocol
.claude/skills/dual-agent-handoff/project-overlay.md  # this bench's residue
```

Nothing was dropped in the move. The bench-specific parts — the card hard stops,
the one-shot rule, the `-dirty` mechanics, the second `git log` line that says
whether the *driver* moved — are in the overlay.

**Why it moved off this page:** this run sheet is transient. `DOCs/Plans/README.md`
says plans leave this directory once implemented, and round-16 closeout archives
this file out of git. A durable protocol written into a document scheduled for
deletion leaves with it.

The one line worth repeating here, because it is the one that gets skipped:
**the container never announces a handoff until the instructions are followable.**

---

## ▶ SESSION STATE — read this before anything

*Updated by the container agent at each handback. Bench: confirm the SHAs first.*

| | |
|---|---|
| **Source SHA to run** | **`f41aa7b`** — `git log --oneline -1 -- src/ diagnostic-tests/` |
| **PROVE IT IN THREE LINES** | driver `git log -1 --oneline -- src/micro_sd_fat32_fs.spin2` → **`00a8d45`** · roster `git log -1 --oneline -- src/regression-tests/` → **`35ca016`** · buildable `git log -1 --oneline -- src/ diagnostic-tests/` → **`f41aa7b`**. Instruments and probes only |
| **What changed** | **CR-A and CR-B both done**, plus three more instances of your NUL defect that the change requests did not name, plus the `mapfile` gate blocker from session 8 |
| **What it invalidated** | ⚠ **The shake-out, for the third time — nothing else.** Your 5.2r / 5.2b results stand as *results*; both instruments have been edited again, so re-establish before any one-shot unit. **535 / 0 untouched** |
| **Roster** | **535 / 0**, both geometries. Unaffected — `src/regression-tests/` was deliberately not touched, see below |
| **Tree** | Clean at `f41aa7b`. Documentation dirt is **not a stop** |
| **Resume at** | ▶ **5.2r + 5.2b re-shake** (now ~2 min total, and 5.2b exits in ~62 s instead of 300), then **5.3** |

### Container hand-back, session 9 → 10

**Both change requests are in, and the sweep you prompted found three more live
instances of the defect that stopped you. Nothing perishable has been spent.**

#### ✅ CR-A — end condition normalized

Both exit sites in `SD_speed_characterize` now carry the `waitms(500)` +
`END_SESSION` pattern that `SD_card_characterize` already had. **Including the
mount-failure path**, which you were right to call out separately — a card that
will not mount should not also cost five minutes and a red banner on a correct
diagnosis.

**Your scope was exactly right.** A survey of every `.spin2` in `src/` and
`diagnostic-tests/` confirms `SD_speed_characterize` was the **only** runnable
top-level still missing `END_SESSION`; the four files without it are library
objects, as you said. *(My first survey said "none missing" — it keyed on
`_CLKFREQ`, which that file does not define. The corrected sweep is the one above.)*

`CATALOG-PROCEDURE.md` no longer tells the reader to expect a timeout. It now says
a red banner on a completed characterization is **a defect to report**.

#### ✅ CR-B — one spelling, and the machine keys untouched

Human identity lines converge on the majority form: **grouped, single sigil,
`$0000_0F14`**. The two `%.8x` sites became `%.4x_%.4x`; the four doubled-sigil
sites lost the literal `$` (`SD_edge_wedge_probe`'s MID too).

**Machine-readable keys are untouched** — `psn=$00000F14` and `CARD-ID` stay
ungrouped, exactly as you recommended, because `harvest_catalog.sh` keys on them.

#### 🔎 THE SWEEP FOUND THREE MORE — this is the part worth reading

You flagged `SD_socket_shmoo`, `SD_write_probe` and `SD_tx_phase_shmoo` for the
**doubled sigil**. All three also carried the **NUL** — the same
`lstr_(@cid_buf[3], 5)` on a padded field that muted grep on your side. Fixing only
the sigil would have left three tools still producing unreadable transcripts.
All three now build a NUL-terminated name the way `SD_edge_wedge_probe` already
did.

Two checks came back **clean**, which is worth knowing:

- **Every machine-readable line in all three catalog tools is already built with
  `sFormatStr`**, not `debug()` formatters. The awk `+0` truncation hazard that
  `emitCatalogCard`'s comment warns about is closed everywhere.
- No other runnable top-level is missing `END_SESSION`.

#### ⛔ DELIBERATELY NOT SWEPT — so you do not re-report it

- **~40 doubled-sigil sites in regression suites and ad-hoc repro tools.** Their
  transcripts are not kept as card records, and **editing `src/regression-tests/`
  would move the roster SHA and re-open the certification question** for a cosmetic
  fix. Not worth it before the parade.
- **Grouped year (`2_023`) in three campaign probes.** They have no formatter
  object; fixing it means adding a dependency to tools that are not in the parade.
  Recorded, not done.

#### 🔧 THE `mapfile` BLOCKER — routed and fixed

From your session-8 note, unrouted until now: four of seven `check_*.sh` used
`mapfile` and one used `${var,,}`. Neither exists in **bash 3.2**, which is what
macOS ships as `/bin/bash` — so the gate the overlay asks *you* to satisfy could
not run on the machine that needs it. All four are now portable (`while IFS= read
-r` loops and `tr`), and all seven still pass here.

**The container cannot detect this regression class** — it runs bash 5 — so the
rule now sits in the overlay next to the gate. If any of the seven still fails on
your side, that is a finding and not your environment.

### Earlier hand-backs — completed, and deliberately not kept here

Sessions 1 → 2, 2 → 3, 6 → 7, 7 → 8 and 8 → 9 are done and their instructions are spent.
They are removed rather than demoted, because a superseded hand-back is not
harmless: the session 1 → 2 block still ended "continue at **step 2**", which is now
the one step that must **not** run, and a bench agent skimming for its next command
could act on it.

The history is in git (`git log --oneline DOCs/Plans/ROUND-16-RUN-SHEET.md`) and in
the bench's own record, `SOCKET-SHMOO-RUN-NOTES.md`. What survived from those
sessions is already live elsewhere on this page.

## Before you start

```bash
cd tools
./check_doc_version.sh      # must exit 0
```

A sweep run under a stale version constant mislabels every row it produces, and
the mislabelling is indistinguishable from correct data afterwards.

**First-light status, current as of session 8 (2026-08-21).** The driver is certified
on hardware at **535 / 0 on both geometries**. `SD_card_identify` is verified end to
end, emitter through harvester.

**`SD_performance_benchmark`** ran at 5.2 and its machine-readable path is proven —
`harvest_catalog.sh` took the log, exit 0, no refused field. Its *human* card block
was found mangled and has since been **fixed but not yet re-run**.
**`SD_speed_characterize`** still has **never** run since its 2026-08-19 rewrite,
and it has now been edited too.

So both instruments are again in the state the fourth hard stop names — *edited
since they last ran on hardware*. **5.2r and 5.2b re-establish that on the retained
card, and they come before any one-shot unit is seated.**

---

## ✅ Completed — status only

*Procedure collapsed per `dual-agent-handoff` §9. What was actually run is recorded
in `SOCKET-SHMOO-RUN-NOTES.md`; the full text of every step is in this file's git
history. **These do not run again.***

| Step | What it was | Result | Recorded |
|---|---|---|---|
| **0** | Identify and mark the two retained 64 GB Gigastones | Card A `$0000_0E2F` unmarked (record owed), card B `$0000_0F14` marked. **Same silicon key on both** — one product, one silicon | notes, sessions 1–2 |
| **1** | 16a — certify the driver | **534 / 0** both geometries at `00a8d45` (step 4h). **Superseded by 4j's 535 re-baseline** | notes §4h |
| **4** | 16b — Lerdisk in the EDGE socket | Wedge **GONE** (mount 45/45, raw 14/14). Found the `findContiguousRun()` stale-FAT defect; root-caused, fixed, regression test written (4a–4h) | notes §4a–4h |
| **4i** | 16f — Cloudisk twins on a quiesce build | Both clean. Caveat **weakened, not deleted** — no control arm existed | notes §4i |
| **4j** | Re-baseline the suite changes | **535 / 0 on both geometries**, clean closing audits. `$0001_9B39` mount_tests now **45 / 0** (was 44/1 four times) — the #39 test-defect diagnosis **confirmed on hardware** | notes §4j |

> **Carried forward from step 0, because two owed card records need it:** both 64 GB
> units key to `$12_ASTC_2.0_0000xxxx_202306` — same silicon, one product. The marking
> is violet permanent marker as of 2026-08-20 (the green highlighter rubbed off), and
> *marked = catalogued + do-not-deploy*, *unmarked = record owed*.

---

## Step 2 — 16d: the speed-policy cell — ⏸ DEFERRED, DO NOT RUN

**Deferred 2026-08-19, before it ran. The cell is unreachable with the shipped
driver; the full reasoning is in the punch-list entry "Read/write speed policy is
undecided", which also carries the decision rule and the cost estimate.**

In one line: `setSPISpeed()` CMD6-switches the card *out* of high-speed mode before
applying any hand-set clock, so "high speed negotiated, writes at 25 MHz" cannot be
constructed — and round 8a run 2 already showed that holding the card in high speed
while the host drops to 25 MHz strands the link with a `-7` cascade.

Reaching it needs a debug-only clock knob that skips the switch-back, plus a read-band
phase sweep at hp=7 *inside* high-speed mode to find the sampling centre there. That
is **H2's next campaign, after v1.8.0 tags**, on the retained Samsung — not this
round, whose scarce resource is the one-shot deployment-bound cards.

Nothing downstream depends on it: step 6 is two-armed, so the sweep is valid for
whichever policy is eventually chosen, and v1.8.0 does not change the high-speed
default.

---

## Step 3 — decide the policy — ⏸ STEPHEN'S CALL, deferred to after step 6

**Not decided by the container.** Whether to spend bench time reaching the 16d cell
is Stephen's decision, and he has asked to make it himself.

**What is not in question:** v1.8.0 changes nothing about the high-speed default —
it stays opt-in via `attemptHighSpeed()`, now with correct mode bookkeeping and a
switch-back on every exit. That is the state the driver was just certified in, and no
driver change is proposed, so **step 1 does not re-run**.

**Why the decision waits for step 6 rather than preceding it.** The value of any
asymmetric policy depends on how many cards actually lose writes in high-speed mode,
and today that is n=1 per card on three cards — with one of the three already
withdrawn on re-measurement. Step 6 runs both arms on every working card at no extra
bench cost, which either makes the 16d campaign clearly worth funding or makes it
unnecessary. The decision rule and the full cost estimate are in the punch-list entry
"Read/write speed policy is undecided".

---

## Step 5 — 16e: multi-card, run variance BEFORE instance variance — ▶ IN PROGRESS

*Hold released 2026-08-21 and acted on; 5.1 and 5.2 are done. **Start at 5.2r.***

**Order is not optional.** One physical card has moved up to 3× between rounds, so
a card-to-card delta means nothing until the same-card spread is known.

### 5.1 — Identify every unit — ✅ DONE (session 8)

Retained Gigastone Camera Plus 64 GB `$0000_0F14`, EDGE socket, `cardWarnings() = $00`,
SPI 25 MHz, key lines canonical. The 2026-08-19 identify emitter defect is **fixed
and confirmed on hardware**.

Same label ≠ same silicon — Gigastone labels sit on four different MIDs here. Identify
each remaining unit as it is seated.

### 5.2 — Run variance — ✅ MEASURED (session 8)

`-D REPEAT_3` verifiably took effect; `harvest_catalog.sh` exit 0, 15 rows, no
refused field. **The spread is asymmetric and this is now an acceptance rule:**

| Traffic | Spread on one card, one session |
|---|---|
| reads | **0–3 %** — an n=1 read delta is trustworthy |
| writes | **17–34 %** — an n=1 write delta below ~35 % is inside one unit's own noise |

### 5.2r / 5.2b — RE-SHAKE both instruments ◀ **START HERE** (~2 min total)

**Third time, and it is the fix that re-opened it, not a fault.** Both instruments
were edited again for CR-A and CR-B, so the shake-out has to be re-established
before any one-shot unit. Your previous 5.2r / 5.2b results stand as *results* —
this is the gate, not a re-measurement.

```bash
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D REPEAT_3 -t 180
./run_test.sh ../diagnostic-tests/SD_speed_characterize.spin2 -t 180
```

Retained `$0000_0F14`, still in the socket.

**Expect, both tools:**

| Check | Expected |
|---|---|
| Card line | `Card: MID=$12 OID='4V' PNM='ASTC' rev 2.0` — single `$`, no `<NUL>` |
| Serial line | `>>> SERIAL PSN=$0000_0F14  mfg 2023/6 <<<` — single `$`, **grouped**, `2023` not `2_023` |
| NUL guard | **no NUL warning** from `run_test.sh` after capture |
| File type | `file tools/logs/<newest>.log` → **ASCII text**, not `data` |
| Bare grep | `grep PNM tools/logs/<newest>.log` with **no `-a`** returns the line |
| Machine keys | `psn=$00000F14` in `CATALOG-CARD` still **ungrouped** — unchanged on purpose |

**New for 5.2b, and the point of CR-A:** `SD_speed_characterize` now emits
`END_SESSION`, so it should exit **clean in ~62 s** — no 300 s wait, no red
`TEST FAILED`. The `-t 180` above is deliberately below the old timeout: if it
still runs to the limit, `END_SESSION` did not land and that is a finding.

**Also worth one line while you are here:** run all seven `tools/check_*.sh`. Four
were rewritten for bash 3.2 and the container cannot test that — if any still dies
on your side, it is a finding, not your environment.

**Stop and hand back if** the NUL warning fires, either tool times out, or the
serial line is not the grouped single-sigil form. Any of those means a fix is
incomplete and a one-shot transcript would carry it permanently.

Then feed both logs to `harvest_catalog.sh` together — same as last session, it
proves the whole path before step 6 depends on it.

### 5.3d — DISCRIMINATE the `$0000_0E2F` fault before filing it ◀ **when the bench resumes**

**Stephen's question was whether this falls inside the read/write defaults v1.8.0
changed. Answered from source below; two of the three answers are structural, the
third needs one measurement — and the card and instrument are both already here.**

**What v1.8.0 actually changed on the phase defaults, and what it did not:**

| Control | Path it affects | Changed in v1.8.0? |
|---|---|---|
| `align_delay_offset` 0 → **+5** | **READ only** — `effectiveAlignDelay()` is called from exactly two places, `readSector()` and `readSectors()` | **yes** (`a1d8b08`, 2026-08-19) |
| `tx_align_delay` = **4** | **WRITE** — the WAITX pad in `writeSector()` / `writeSectors()` | **no.** 2 → 4 landed in `8b6cca9` on 2026-08-11, **before the v1.7.0 tag** — this card would behave the same on the released driver |

So **the changed read default cannot make writes fail** — it is not in the write
path at all. And the write pad is not new. `clampUserSpeed()` only *lowers* speed
(more margin, and the control card ran the same clamp), the CMD6 switch-back only
runs if high speed was negotiated, and the CMD12 quiesce is init-time.

**Where the control argument is weaker than it looks.** An identical silicon key is
MID/PNM/PRV — *product identity, not timing margin.* This campaign measured that
same-family units differ: the tx tooth appeared on **3 of 5 cards**, and one PNY
unit moved 3× between rounds. Step 5.3 exists because same label ≠ same behaviour.
So `$0000_0F14` passing is strong evidence, **not proof**.

**Three runs, in this order, all on the card already in the socket. Nothing
perishable.**

> ⚠ **CORRECTION (2026-08-22): run 1 IS destructive.** `SD_write_probe` declares
> `DESTRUCTIVE: scratch LBA 200_100+` in its own banner, and on a card with a
> populated volume that LBA is inside the data area. An earlier version of this
> section said "nothing destructive", which is exactly the kind of instruction a
> bench agent is entitled to trust — it asked anyway and Stephen granted permission
> per card. **Run 1 needs the card on the session's write-permission roster
> (`CATALOG-PROCEDURE.md` §Arrival protocol); runs 2 and 3 are read-only.**

1. **Clock discriminator — run this first, it is the cheapest and the sharpest.**
   Re-run the failing write at roughly half clock (`setSPISpeed()` ~12.5 MHz).
   **A dead write path does not care about clock; a marginal one does.** Writes
   recover → this is a timing-margin story and the defaults are back in scope.
   Writes fail identically at any clock → the write path is genuinely dead and it
   is a unit fault.

2. **tx-pad sweep — the one that could make this a fleet finding.**
   `SD_tx_phase_shmoo` already sweeps pads 2..30 and its model predicts losing
   teeth at pad ≡ 1 (mod hp) — 8, 15, 22, 29 at hp=7. The shipped default is **4**,
   clear of those on the three cards measured. **If some other pad restores writes
   on this unit, its tooth is wider or shifted and the shipped default lands on it**
   — that is a shipped-default defect affecting an unknown fraction of cards, not a
   card to put in a drawer. *(This is the tool whose NUL defect was fixed this
   session, so re-shake it first.)*

3. **Align discriminator — for the multi-block-read half only.**
   `debugSetAlignDelayOffset(0)` restores the pre-v1.8.0 value. Writes are
   unaffected by construction, but `readSectors()` (CMD18) *does* use it, so this
   is the one part of the symptom the read default is not structurally excluded
   from. Single-sector reads passing at the same value argues against it; measure
   rather than argue.

**Report all three outcomes even if the first is decisive** — a negative result
here is what lets the unit-fault verdict be written down as measured rather than
inferred.

### 5.3 — Instance variance: all 5 Camera Plus

n=5 is the only set that can show a distribution. **Apply 5.2's acceptance rule:**
report write deltas below ~35 % as *inside run-to-run spread*, not as unit
differences. Read deltas stand at n=1.

### 5.4 — The 3 Lexar reds — not optional

The Lexar red is one of the three H2 cards and the clean-win case (+47 % reads,
**+44 % writes**). Every H2 conclusion is n=1 per card and is about to inform a
shipped default.

**Your 5.2 result bears directly on this:** +44 % is only just outside the write
spread measured on a different product. If the Lexar's own run-to-run spread is
comparable, the +44 % claim does not survive n=1 — so take `-D REPEAT_3` on at
least one Lexar red rather than a single pass.

### 5.5 — The 2 SanDisk Extremes

Cannot show a distribution; will catch a gross outlier cheaply. Lowest priority.

**THE DEPLOYMENT-BOUND UNITS ARE A ONE-SHOT.** Only the retained cards stay — the
rest are deployed and do not come back. Capture *everything* while they are in the
socket: identity, both speed arms, the full benchmark. A gap found at write-up time
cannot be filled, and the n=5 / n=3 findings are unrepeatable by construction.

Working stock gets **no card record** — its numbers go in this round's run notes.

---

## Step 6 — 16c: the catalog sweep 🔴 RELEASE GATE

**Two-armed: standard and high-speed, same session, same card, same instrument.**

Two arms produce the release numbers for *whichever* policy is eventually chosen —
step 3 is deferred, and two arms are precisely what lets this sweep run without it —
answer the policy question across the whole fleet rather than three cards, and
satisfy the same-instrument comparator rule. One long afternoon instead of two.

**This sweep is also the input to the deferred step 3 decision.** It measures both
arms on every working card, which is what says whether the high-speed write
regression is a fleet property or a single controller family's quirk. Capture both
arms on every card even where the standard arm looks uninteresting.

Procedure: [../cards/CATALOG-PROCEDURE.md](../cards/CATALOG-PROCEDURE.md).

```bash
./harvest_catalog.sh logs/SD_speed_characterize_*.log logs/SD_performance_benchmark_*.log
```

**Do not hand-type rows.** Harvest them. The script refuses to emit a table
spanning two driver versions.

---

## What "done" looks like

**Completed** *(collapsed above; procedure in the run notes)*

- [x] Step 0 — both 64 GB PSNs recorded, `$0000_0F14` marked (violet since 2026-08-20)
- [x] Step 1 — 534/0 both geometries at `00a8d45`; **superseded by 4j's 535 re-baseline**
- [x] Step 4 — wedge **GONE** (mount 45/45, raw 14/14); 4a–4h complete, chain defect root-caused, fixed and regression-tested
- [x] Step 4i — Cloudisk twins clean on the quiesce build; caveat weakened, not deleted
- [x] **Step 4j — 535 / 0 on both geometries**, clean closing audits; `$0001_9B39` mount_tests **45 / 0**, #39 diagnosis confirmed on hardware
- [x] `findContiguousRun()` stale-FAT defect fixed; `SD_RT_defrag_tests` Test 10 covers it
- [x] `SD_RT_seek_tests` handle leak fixed — the cleanup delete is now scored
- [x] `mount_tests` #39 root-caused as a **test** defect and fixed
- [x] `asdfg` External-only restriction withdrawn in all four places

**Settled — no longer owed by anyone**

- [x] Control-arm decision — **closed**: no debug-only quiesce-disable knob will be built. Case-study §11 keeps its per-card limitation wording

**Deferred by decision**

- [~] Step 2 — 16d cell unreachable on the shipped driver; funding the campaign is Stephen's call
- [~] Step 3 — policy decision waits for step 6; no default change in v1.8.0 either way

**Outstanding**

- [~] **Step 5** — ▶ in progress. 5.1 identify ✅, 5.2 run variance ✅ *(reads 0–3 %, writes 17–34 %)*, 5.2r/5.2b shake-outs ✅ once and **owed again after the CR-A/CR-B edits**. Then 5.3–5.5; **no one-shot card seated yet**
- [ ] **Step 6** — catalog tables harvested, single driver-version banner 🔴 **RELEASE GATE**
- [ ] Card records for the two uncatalogued retained Gigastones (`$0000_0E2F`, `$0000_01C7`), plus `$0001_9B39` — that last one needs **one human look at its printed label**

**Then and only then** the v1.8.0 release gate is satisfied.
