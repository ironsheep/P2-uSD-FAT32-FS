# Unified symptom × cause map — everything we track, in one place

**Task:** «#208», «#205». **Date:** 2026-10-07. **Why this exists:** Stephen, 2026-10-07 — the ledger's reduction
table placed symptoms on root causes, and `KNOWN-GOOD-DIFF-2026-10-07.md` §2b crossed the changes since v1.7.0
against symptoms, but no single view held both: *"I need to see is a unified set that has us tracking everything
and deciding where to go based on the full picture."* This is that set. It supersedes neither source; each row
cites them. **Rule in force:** no bench until every row has a cause; then ONE proof crossing
(`.claude/doctrine-overlay.md` D1, ruled 2026-10-07).

## 1 · The change axis — everything that moved since the last certified state (v1.7.0, 2026-08-14)

Relation key: **CREATES** can produce a symptom by itself · **RESHAPES** changes what a failure looks like ·
**REVEALS** makes a symptom visible · **RATE** moves its frequency, mechanism unknown. Dates are commit dates.

| id | change | date | runs where | in all dying suites? |
|---|---|---|---|---|
| **H1** | Observer harness: suite on a launched cog; cog 0 owns totals and `END_SESSION` (`eee9d93`) | 08-30 | cog 0 + suite cog | yes |
| **H2** | Continuous invariant poll on cog 0, no sleep (`d89d78c`) | 10-06 | cog 0 | yes |
| **H3** | Our 10-07 instruments: image snapshot (60 KB `longmove` at launch), second witness, top-of-cog guards | 10-07 | cog 0, suite cog, worker | yes |
| **I1** | `MAILBOX_CHECK` stamps in `send_command` and worker dispatch (`548cf0e`, `dca12da`) | 09-02, 09-13 | caller + worker, per command | yes |
| **I2** | Worker phase marks, incl. every `readSector` entry; +20 B DAT shift (`6cc9a61`) | 09-23 | worker, per sector | yes |
| **I3** | `STACK_CHECK` `checkStack` in the worker's dispatch | pre-v1.7.0 flag, armed in suites | worker, per command | yes |
| **I4** | `DEBUG`/`HEALTH`/`TEST_HOOKS` captures in the read path | 08-27 → 09-05 | worker, per byte/sector | directory, defrag; **not read_write** |
| **B1** | Read phase pad `hp` → `hp+5` (`a1d8b08`, hidden in a high-speed commit) | 08-19 | worker, every read burst | yes |
| **B2** | `WAITXFI` → bounded `POLLXFI` + `XSTOP` teardown (`6ec5949`) | 09-04 | worker, every burst | yes |
| **B3** | Bounded receive in `sp_transfer_8/_32`, `RX_EXPIRED` (`a9647a9`, `4bead7f`) | 09-05/13 | worker, every byte | yes |
| **B4** | MOSI out of smart mode and rebuilt around every burst (`6fd3172`) | 10-04 | worker, every burst | yes |
| **B5** | Per-command CRC-7 in inline PASM (`0f0696f`) | 08-29 | worker, every command | yes |
| **B6** | Card CRC enforcement on by default (`b45c340`) | 10-05 | card, every command | yes |
| **B7** | CMD17's R1 checked | (C2 family) | worker | yes |
| **T1** | Compiler era E1 (pnut-ts v1.55.5 fold: `pinlow(-1)` drove P32..P63 from cog 0) | ≤ 09-19 | cog 0 | E1 only |
| **D0** | The debug subsystem as configured (all 8 cogs debug-enabled, `LOCK[15]`, one shared save buffer, baud from P63) — unchanged, but every instrument above PRINTS through it | — | every cog | yes |

## 2 · The symptom axis — every row, against both cause axes

"Root cause" column uses the ledger's reduction causes: **R1** a cog executes bytecode we did not compile ·
**R2** = H1's reshaping · **R3** = I1's reporting · **R4** = T1 · **R5** write flips stored with card CRC off ·
**R6** error-path sequencing. Status words as the ledger: OPEN · CANDIDATE · EXPLAINED.

| sym | what | first seen / era | changes involved (relation) | root cause | status | what closes it |
|---|---|---|---|---|---|---|
| **S1** | worker cog STOPPED | c65 10-05, E2 | I1, I2 present in both instances (RATE?) | R1 | CANDIDATE | the frame/bytes a guard or stack diff captures |
| **S2** | wedge — caller never answered, worker frozen at `dispatch` | E1+E2 | I3 could CREATE (`lockupForAnly`) — **excluded: 0 of 9,798 logs**; H1 RESHAPES | R1 (frozen worker) or S1 | OPEN | read each S2 log for worker-alive vs stopped |
| **S3** | restart storms (several cogs `INIT` at once) | 08-29 →, E1+E2 | none CREATES (no new `COGINIT`) | R1 | CANDIDATE | — same as S1 |
| **S4a/b/c** | mailbox desync (stray ATN / phantom `pb_cmd` / guard_limb precondition) | 09-12 →, after I1 | **I1 REVEALS** (they are its detections) | R3 over an unnamed stray write → R1? | CANDIDATE | whether the stray write is R1's writer |
| **S5** | impossible values (framework counters, mailbox fields) | E1+E2 | H2 RATE (4→19→22); I2 (phase field read back wrong) | R1 | CANDIDATE | — |
| **S6** | content mismatch | E1+E2 | B1 can CREATE read errors (caught by CRC); B6 cured R5 | R5 (writes, E2); R4 (E1); **stress #3 READ mismatch with CRC on: unattributed** | split | confirm no E2 write flip after 10-05; read stress #3 |
| **S7** | silent suite | throughout | **H1 RESHAPES** (cog-0 death reads as silent); H2 RATE; H3 RESHAPES (death point moved) | R2 + R1 | re-sorted: 17 cog-0-first (all ≥ 10-06), 10 suite-first, 84 ambiguous | R1 |
| **S8** | corrupt text output (truncations, floods, float streams with no cog prefix) | E1+E2 | I1 adds its own DESYNC lines; **D0**: a wrong-format record = a `BRK` from garbage bytecode | R1 (+ R3 for DESYNC text) | CANDIDATE | — |
| **S9** | wrong-cog CWD write | E2 | rides S4a | R3/R1 | CANDIDATE | with S4a |
| **S10** | framework says Pass then FAIL | E2 | H2 RATE | R1 | CANDIDATE | — |
| **S11** | mount-era failures | **E1 only** | **T1 CREATES** | R4 | CANDIDATE (per-instance mechanism owed) | fixed by v1.55.8; close by instance |
| **S12** | error-path suite failures | E2 | B4 + `8f380e3` fixed | R6 | partly EXPLAINED | re-check each instance against the fixes |
| **S13** | multicog misc (#5 #9 #11 #15 #19; #18 `guard=BROKEN`) | E1+E2 | — | — | **OPEN, unread** | read |
| **S14** | impossible dummy-CRC flag (`4_256_170_080`) | E2, 8GB | — | R1 (an overwritten long) | CANDIDATE | — |
| **S15** | 8GB fsck reclaimed lost chains | E2 | — | damage from an earlier failed run? | **OPEN, unread** | read the 8GB's prior run |
| **S16** | sweep-phase issues (14 rows) | E2 | — | — | **OPEN, unread** | read |
| **S17** | "the drip": one `0` every 98.15 s mid-decimal | E1 (8 logs), **E2 (2 on 10-05, 1 on 10-07)** | **T1 CREATES in E1** (P63 driven → debugger baud from a destroyed repository); **E2: no change of ours names P63** | E1: R4 · **E2: a pin operation landing on P63 → R1** | E1 CANDIDATE · E2 OPEN | find any E2 path that can touch P62/P63 |
| **S18** | death follows a cog launch | E2 | constraint, not a cause | — | constraint | any cause must meet it |
| **S19** | `clkfreq=0` on observer lines | 09-22 | observer read the wrong longs | — | **EXPLAINED**, fixed `ec269a8` | — |
| **S20** | P14/P15 (third socket LED / card power) driven, "both, never one" | **08-28, 08-30** (E1, before the observer harness), Stephen 10-06 | T1 drove P32..P63 only — **does NOT reach P14/P15**; since the pin watch (10-06) **no reporting suite has caught a move** | a pin operation on a pin field we never name → R1 | OPEN | same as S17: any path that can produce a pin field covering 14-15 |
| **S21** | **cog 0 dies silently** (STOPPED ×1, hung ×4 measured) | ≥ 10-06 | **H2 RATE + timing** (first seen the day it landed); H3 moved the death point; I2 timeline (crossing 50, 09-23: observer silent after t=0) | R1 | CANDIDATE | the capture of what cog 0 was executing |
| **S22** | **a `+1` written into framework bytecode** (c72) | 10-07 | the only pointer-`++` in our source is the clock tick — excluded (not running); no object base fits any of 27 counters | R1 (a `++` executed off-program) | CANDIDATE | — |
| **S23** | **~32-deep call chain in cog 0's stack**, no code of ours recurses (c72) | 10-07 | — | R1 (direct evidence) | CANDIDATE | decode frames (now 4 longs per run) |
| **S24** | **350 MHz dies, 250 MHz clean** (16/16 at 250) | c69-70 | sample mode excluded (c70); B1/B2/B3/B4 are clock-relative handoffs to the fixed-rate bus | R1's TRIGGER is timing-sensitive | constraint | any cause must meet it |
| **S25** | **failures scale with observer load** (4→19→22 on one driver) | 10-05 → 10-06 | **H2** | R1's trigger involves cog 0's activity | constraint | any cause must meet it |
| **S26** | card would not initialise after a run (c72 run 9, binary-stream death) | 10-07 | — | unknown (the run before it ended in a 504 KB binary stream) | **OPEN** | read c72 run 9's last bytes |
| **S27** | **v1.7.0 cannot read sector 0 — on the Lexar (c73) AND on the Gigastone 8GB `$0001_B9D5` (c74), the card v1.7.0 was CERTIFIED on: 574/574 at 350 MHz, 2026-08-12** (`archive/2026-08-13-v1.7.0-Closeout.md:27`) | c72-74 | **"never certified on this card" is REFUTED by c74.** The certified build fails on its own certification card, so the ENVIRONMENT changed: **R7 (rig)** — `rig-state` [fixtures]: the **V2 mirror harness FITTED, P58→P50 P59→P51 P60→P52 P61→P53** (asserted 09-03, after certification; never continuity-tested) and a 100 Ω jumper P61→P57 — wire on every SD line moves edge timing and so the read sampling band, exactly where v1.7.0's `+0` and today's `+5` differ (B1); or the toolchain (pnut-ts then vs v1.55.8 — no 08-12 binary hash to compare); or the harness (mount from a launched cog under the observer) | init succeeds; -7 is `readSector(0)` | **OPEN — the swap cannot be read until it closes** | the certified rig: fixtures off, v1.7.0 on the 8GB |
| **R7?** | **the rig's capture fixtures on the SD lines** (new cause candidate, 2026-10-07) | fitted after 08-12 | MISO/SCK timing is what B1 (+5 pad), S24 (350 vs 250) and S27 all turn on | — | CANDIDATE | as S27 |

## 2a · Crossing 75 (hand-back `44e8568`, the NO-WIRES run) — read 2026-10-07

**S27 / R7 CONFIRMED.** With the capture wires removed (Stephen: *"4 sd socket 100ohm wires"*; the P61→P57 jumper
stays `unknown:`), **v1.7.0 `mount()` returned 0 in 4 of 4** — it returned -7 in 4 of 4 with them on (c74), same
card, same builds, same order. The fixtures shifted the SD bus timing enough to move v1.7.0's `+0` read pad out of
its passing band. **Every bench result since the fixtures were fitted (asserted 09-03) was measured on a bus
electrically different from the certified one** — including the `+5` read-pad characterization's later
corroborations, the 350/250 split (S24), and every gate-1 run.

**⭐ R1's trigger is NOT the driver diff.** With the wires off **v1.7.0 also loses cog 0**: OBSERVER DOWN in 3 of 4
V170 runs, 0 of 8 runs reach totals in either arm. Pre-registered reading: *"V170 mounts and loses cog 0 the same
way → the harness/observer is in R1's trigger, not the driver diff."* **P1-P8 (the per-sector driver changes) are
out of the trigger** — they are absent from the V170 build and the death persists. What both arms share: today's
harness and observer (H1, H2, H3), the debugger configuration (D0), the toolchain (pnut-ts v1.55.8), and the rig
(P61→P57 jumper `unknown:`).

**Further evidence, both arms:**
- **The cog-0 guard fired** — defrag TODAY `170633:33`, 4 s in: `cog 0 (the observer) LEFT ITS TOP METHOD --
  unexpected return or abort` → R1's return/abort route caught on the dying cog; parked, then OBSERVER DOWN.
- **The V170 arm's static mailbox stand-in was overwritten** — read_write V170 `171001:81` `IMPOSSIBLE VALUE …
  seq=-536_813_031`, from `kg_watch`, a DAT block in the TOP object that nothing writes after launch → R1's writer
  is active with the v1.7.0 driver too.
- **S20 caught with V170** — directory V170 `170130:40` `P15..P14=%1 idle was %10`: BOTH pins left their idle levels.
- V170 read_write #34 FAIL (`read first 512` → `-1`) — not yet read (API change since v1.7.0, or a real failure).

**Where this points.** The trigger is in what both arms share. The decisive discriminator is the FULL v1.7.0 tree —
driver AND its suites AND its framework (suites on cog 0, no observer, no continuous poll) — built with today's
compiler on the no-wires rig: clean → the harness/observer since 08-30 is the trigger; dies → the toolchain or the
rig (the unknown jumper) is.

## 2b · Crossing 76 (hand-back `795644b`, the FULL v1.7.0 tree) — read 2026-10-07

**The certified tree dies too.** FULL-V170 — v1.7.0's driver (md5 `6cfbc8c4…`, the certified source), its suites
running ON cog 0, its framework, **no observer, no continuous poll** — built with today's pnut-ts v1.55.8, wires
off, Gigastone 8GB (its own certification card): **2 of 4 reached totals** (read_write 49/0, defrag 13/0), **2 of 4
died** — read_write, **the same binary that passed 49/0**, silent after #19; directory into a flood of decimal
numbers after #12 (S17's shape — the debugger's decimal output). Pre-registered reading fired: **"the toolchain or
the rig"** — neither the driver diff (c75) nor today's harness (c76) is NECESSARY for the death.

**What is left — everything that differs between 2026-08-12 (574/574) and now, with this tree:**
| candidate | then | now | evidence |
|---|---|---|---|
| compiler + the interpreter and debugger it embeds (`-d`) | pre-v1.55.4 (v1.55.4 in use by 08-26; v1.53.2 and v1.55.0-.3 recorded before) | v1.55.8 | no 08-12 binary hash to compare; today's builds were checked byte-identical to PNut v55 (`DOCs/REF-NO-COMMIT/pnut-v55`) |
| download / debug terminal | PNut-Term-TS **v1.0.0** (08-12 logs) | **v1.1.1** | S17/S8 (decimal and float floods, the drip) are failures of the DEBUG OUTPUT path |
| rig | as certified | P8-P15 third-socket adapter fitted 08-28; capture wires fitted ~09-03 and removed 10-07; 100 Ω P61→P57 jumper `unknown:` | R7 showed the rig CAN change behaviour |
| card formatting | v1.7.0-era formatter | today's `--reformat-only` before every run | a filesystem layout cannot silence a cog |

**Today's tree, run 2, with every guard reporting:** the suite cog STOPPED six times (`SUITE COG 6_280 / 4_294_967_295 /
6_282 STOPPED without finishing` — the cog number itself printed as garbage), relaunched onto cogs 3-5, the suite
stack guard BROKEN (`1_540 of 4_255_356 longs`), and `WORKER COG 2 LEFT fs_worker()`. Run 6 died at t=7 ms.

**Note on the rule in force:** this was a measurement before the ledger closed, on Stephen's explicit go.

**⭐ TOOLCHAIN EXCLUDED, by one binary compare (2026-10-07, Stephen: "compile with that version and do a binary
compare, once").** The certifying compiler is bracketed by the record and the release dates (v1.55.1 07-11, v1.55.2
and v1.55.3 08-08, v1.55.4 08-24; bench on v1.55.3 by 08-21): one of v1.55.0-v1.55.3. The v1.7.0 tree's three
crossing-76 suites, built with EACH of v1.55.0, .1, .2, .3 and today's v1.55.8, same flags, no cache: **all
byte-identical** — read_write `34f7a89721d9…` 54,443 B, directory `a88be5032cd9…` 48,922 B, defrag
`1f3e518e3f62…` 48,692 B. The binary carries the interpreter and debugger, so they are excluded with the compiler.
**The certified tree that failed in crossing 76 is the same bytes that certified 574/574 on 08-12.** What changed is
the conditions, and the shape is in the code — `.claude/doctrine-overlay.md` D1 (a), "not in the diff never means
not in our code".

## 3 · What the full picture says

**Ratio.** 27 rows; 2 EXPLAINED (S19, S27), 3 constraints (S18, S24, S25), 5 unread (S13, S15, S16, S26, and
S6's stress #3). **13 rows sit on R1**, the one cause whose mechanism is evidenced (S21-S23) and whose WRITER /
TRIGGER is unnamed. Everything else either is already fixed (R4, R5, R6), or is an instrument changing what a
failure looks like (R2, R3).

**The cross-axis reading the reduction table missed.** Three constraints every candidate trigger for R1 must meet,
and the change axis says which changes can meet them:

| constraint | which changes can meet it |
|---|---|
| S24 — timing-sensitive against the fixed-rate bus (350 dies, 250 lives) | B1, B2, B3, B4 (worker handoffs to the bus); I2 (per-sector hub writes inside that path) |
| S25 — scales with cog 0's activity | H2, H3 (cog 0's load); D0 (cog 0 printing through the shared debugger) |
| S20 / S17 — a pin we never name gets operated on | any `WRPIN`/`WXPIN`/`DIR`/`OUT` reaching the wrong pin field: B4 added six pin statements per burst; S20 predates H1 and H2 |

**No single change meets all three.** That points at an interaction: something on the worker's per-burst path
(timing-sensitive, adds pin operations and hub writes per sector) and something on cog 0 (load-sensitive), meeting
in a resource both touch. The shared resources between the worker and cog 0 are few: **hub RAM** (the mailbox
block cog 0 polls and the worker stamps — I1, I2), **the debugger** (D0: lock 15, the save buffer, P62/P63), and
**pins** (OUT/DIR are ORed across cogs). Those three are where the next reading goes.

## 4 · Where to go — container first, then one proof crossing

1. **Close the five unread rows** (S13, S15, S16, S26, stress #3) — reading only. Any of them could be the
   counter-example that kills an attribution.
2. **R1's meeting point, by reading:** for each of the three shared resources, enumerate every access by the worker
   on the per-burst path and by cog 0 in its poll, and test each against S24, S25 and S20/S17. Start with the pin
   axis: B4's six pin statements per burst are the newest code that both runs at bus rate and operates pins, and
   S20/S17 say some pin operation lands where it should not.
3. **Decode the frames** S23 left: next capture prints four longs per run; until then, re-read the c72/c73 diffs
   for any other ABOVE run whose words name a return point.
4. **The proof crossing** (one, after 1-3), **on the Gigastone 8GB `$0001_B9D5`** (a card v1.7.0's lineage was
   certified on, and one today's driver fails on — c65, 15 suites). Arms, each pre-registered with the prediction
   the ledger's attributions make: v1.7.0 · today · today with I1+I2 compiled out (`NO_PHASE_INSTRUMENT`, no
   `MAILBOX_CHECK`) · today with H2 slowed to a sleeping poll. If R1's trigger is the interaction §3 names, the
   arms that remove one side of it should survive and the predictions say which.
