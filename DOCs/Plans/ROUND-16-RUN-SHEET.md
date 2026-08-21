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
| **Source SHA to run** | **`746009d`** — `git log --oneline -1 -- src/ diagnostic-tests/` |
| **PROVE IT IN THREE LINES** | `git log -1 --oneline -- src/micro_sd_fat32_fs.spin2` → **`00a8d45`**, driver untouched. `git log -1 --oneline -- src/regression-tests/` → **`35ca016`**, roster untouched. `git log -1 --oneline -- src/ diagnostic-tests/` → **`746009d`**, the two measurement instruments and nothing else |
| **What changed** | **Both card-block emitters fixed — your finding.** `SD_performance_benchmark` and `SD_speed_characterize` no longer emit a NUL, a doubled `$`, or a grouped year. Plus a NUL guard on captured logs in `run_test.sh` |
| **What it invalidated** | ⚠ **Not your measurements — your shake-out.** The 5.2 numbers stand; they came through the machine-readable path, which was already correct. But **both instruments have now been edited since they last ran on hardware**, so the overlay's fourth hard stop applies to them again. Re-establish it on the retained card before any one-shot unit. Your **535 / 0 certification is untouched** |
| **Roster** | **535 / 0**, both geometries — established by you at 4j, unaffected by any of this |
| **Tree** | Clean and committed at `746009d`. Documentation will go dirty again while the container works; `run_regression.sh` says so itself and it is **not a stop** |
| **Resume at** | ▶ **Step 5.2 re-shake on the retained `$0000_0F14`** (41 s), then **5.2b** for `SD_speed_characterize`, then **5.3** |

### Container hand-back, session 8 → 9

**You were right to stop, and the fix was wider than the one tool you were
holding.** Nothing perishable was spent finding it, which is what the shake-out
gate is for.

#### ✅ Your finding — fixed in both instruments

Four defects in two lines, and I checked the formatter semantics against P2KB
rather than taking them from your report alone — your reading was exact:

| What | Why |
|---|---|
| `$$12`, `$$0000_0F14` | `UHEX_BYTE_` / `UHEX_LONG_` **already supply the `$`**; the literal `$` in the string doubled it |
| `2_023/6` | `UDEC_` applies digit grouping |
| `ASTC<NUL>` | `LSTR_` emits a fixed byte count, so a PNM shorter than five characters emits its NUL padding |

**Both human blocks now build through `sFormatStr` like every other line in these
tools**, via a shared `buildCidKeys()` that produces the NUL-terminated,
space-trimmed keys — which also removes the last inline copy of the trim in each
file. `SD_speed_characterize` carried the identical block with a hardcoded `5`, as
you said; it is fixed the same way.

*What made this ours to find and not yours to fix:* both files have carried the
comment *"built with sFormatStr, never debug()'s formatters"* above their line
buffers since 2026-08-19. The rule was already written down and the human block
violated it. `SD_card_identify` — the tool the 08-19 fix was verified on — does not
emit this block at all, which is why it read as fully fixed.

#### 🔧 THE REGRESSION CHECK YOU ASKED FOR — `run_test.sh` now guards it

Every captured log is checked for NUL bytes and warns loudly, naming the count.
**A warning, not a failure:** the captured data may be perfectly good, as yours
was, and refusing a capture is worse than flagging it.

Worth knowing how it detects, because the obvious way is broken: **a NUL cannot be
passed as a shell argument**, so `grep $'\x00'` silently degrades to an empty
pattern that matches every *clean* file and misses every dirty one. The first
version I wrote did exactly that and reported backwards on both test files.
Detection is by byte-count difference through `tr -d`, which is portable across BSD
and GNU — it matters that this works on your side, not mine. Both directions
tested.

#### ⚠ WHAT THIS INVALIDATED — read this before seating a card

**Your 5.2 measurements stand.** The harvested numbers came from the
machine-readable path, which was already canonical; no re-run is owed for the data.

**But both instruments have been edited since they last ran on hardware**, which is
precisely the overlay's fourth hard stop — *an instrument that has not run on
hardware since it was last edited, being used on a one-shot card.* That stop just
paid for itself; do not let the fix quietly re-open it. Re-shake both on the
retained card first. It costs about a minute and it is the same gate you invoked.

#### 📌 Your run-variance result is carried into step 5.3

Your asymmetry finding — reads repeating to 0–3 %, writes spreading 17–34 % on one
card in one session — is now the acceptance rule for 5.3 and 5.4, written into
those steps. It is exactly what 5.2 existed to produce, and it lands directly on
the Lexar red **+44 % write** claim that 5.4 is meant to test: 44 % is only just
outside the spread you measured on a different product.

### Earlier hand-backs — completed, and deliberately not kept here

Sessions 1 → 2, 2 → 3, 6 → 7 and 7 → 8 are done and their instructions are spent.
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

### 5.2r — RE-SHAKE the benchmark ◀ **START HERE** (about 41 s)

Both emitters were edited after your session, so the shake-out has to be
re-established before any one-shot unit — same hard stop you invoked, do not let
the fix quietly re-open it.

```bash
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D REPEAT_3 -t 180
```

Retained `$0000_0F14`. **Expect:**

- `Card: MID=$12 OID='4V' PNM='ASTC' rev 2.0` — single `$`, no `<NUL>`
- `>>> SERIAL PSN=$0000_0F14  mfg 2023/6 <<<` — single `$`, **`2023` not `2_023`**
- **No NUL warning** from `run_test.sh` after the capture
- `file tools/logs/<newest>.log` reports **ASCII text**, not `data`
- A bare `grep PNM tools/logs/<newest>.log` — no `-a` — now returns the line

**If the NUL warning fires, stop.** The emitter fix is incomplete and a one-shot
transcript would carry it permanently.

### 5.2b — Shake out `SD_speed_characterize` too (retained card)

You flagged it and you were right: it carries the identical block, it has not run
on hardware since its 2026-08-19 rewrite, it has now been edited again, and **step 6
runs it on every card in the drawer**.

```bash
./run_test.sh ../diagnostic-tests/SD_speed_characterize.spin2 -t 300
```

Same expectations as 5.2r. Feed the log to `harvest_catalog.sh` as well — that
proves the whole path before step 6 depends on it.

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

- [~] **Step 5** — ▶ in progress. 5.1 identify ✅, 5.2 run variance ✅ *(reads 0–3 %, writes 17–34 %)*. **5.2r / 5.2b re-shake next**, then 5.3–5.5; one-shot cards not yet seated
- [ ] **Step 6** — catalog tables harvested, single driver-version banner 🔴 **RELEASE GATE**
- [ ] Card records for the two uncatalogued retained Gigastones (`$0000_0E2F`, `$0000_01C7`), plus `$0001_9B39` — that last one needs **one human look at its printed label**

**Then and only then** the v1.8.0 release gate is satisfied.
