# Symptom Ledger — 2026-10-05

**The rule (Stephen, 2026-10-05):** every symptom in the logs is accounted for — a root cause, the
reasoning, and the test or proof that would confirm it — **before** any alternative is suggested and
**before** the next bench run. Governing document: `DOCs/Plans/CURRENT-WORKING-STATE.md` §9.

**Source:** a mechanical census (`census.py`, scratchpad) of **477 logs** — the 316 suite logs dated
2026-09-12 or later, plus 161 earlier logs carrying a coordination signature — and 199 sweep transcripts.
**1,219 symptom rows, 0 logs unreadable.** Every row is grouped into a family below; a family closes only
when every instance in it is explained, including where it did NOT occur.

**Reference build:** `05f0e66` (unchanged during the research). **No source changes until every row is
closed.**

## Status words

`OPEN` no cause named · `CANDIDATE` a cause is named, reasoning incomplete · `EXPLAINED` cause traced in the
code and consistent with every instance and every absence · `NOT-A-SYMPTOM` the census matched text the
test prints by design (must be shown, not asserted) · `PROOF` the confirming test/proof is written.

---

## ⭐ THE UNIFIED VIEW IS `DOCs/Analysis/UNIFIED-SYMPTOM-CAUSE-MAP-2026-10-07.md`

It crosses every symptom (27 rows, incl. S21-S27 added 2026-10-07) against BOTH cause axes — the root causes
below AND the 16 changes since v1.7.0 (instruments included) — and says where to go. Read it before this file.

## ⭐ REDUCTION — families onto causes (2026-10-07)

**Why this table leads the ledger.** Stephen, 2026-10-07: *"we collect symptoms and trace symptoms to root
cause. That reduces the number of things we're fixing to essential fixes. If we don't attribute a root cause,
we likely haven't gone that far."* The ledger's health is its ratio of rows to named causes. Until today it
was ~20 families against 8 candidate causes. Below, each family is placed on the cause it collapses onto, with
how firm the attribution is. **No family is EXPLAINED by this table**; it is the shape the research must now
close, cause by cause. Evidence: `DOCs/Analysis/KNOWN-GOOD-DIFF-2026-10-07.md` §2b-§2d.

| cause | families it would account for | attribution | what closes it |
|---|---|---|---|
| **R1 · A cog executes bytecode we did not compile** — a return through a damaged stack frame (§2c: the only route by which our cogs can stop) | **S1** worker STOPPED · **S3** restart storms · **S5** impossible values · **S8** corrupt output (part) · **S10** framework state · **S14** impossible flag · **S17** the drip (the debugger's `decout` stalled on cog 0, crossing 70) · **S20** foreign pins · cog 0's silent death (crossings 70-72) | CANDIDATE — direct evidence: cog 0 handed its own frame words as arguments (c69); a ~32-deep call chain in cog 0's stack that no code of ours makes (c72); one `+1` written into framework bytecode (c72). Writer unnamed | the overwritten frame and the writer's bytes, from a top-of-cog guard's report or the stack diff |
| **R2 · The harness shape** — since 08-30 cog 0 prints totals and `END_SESSION`, so a cog-0 death reads as a silent suite | **S7** (~40 logs) · part of **S2** | RESHAPES only — 17 of 111 resolvable silent suites are cog 0 dying first, all from 10-06 | R1 for the deaths themselves; S7 is re-sorted, not fixed |
| **R3 · The `MAILBOX_CHECK` instrument reports** | **S4a, S4b, S4c**; **S9** (rides S4a); the DESYNC lines in **S8** | REVEALS — the stamps are ordered correctly and cannot themselves produce `echo = seq−1` | whether the stray `pb_cmd` write / stray ATN they detect is R1 |
| **R4 · Era E1 compiler fold** (`pinlow(-1)`, `HEARTBEAT_PIN`) | **S11** · E1 populations of **S17**, **S6** | CANDIDATE (named; mechanism per instance owed) | already fixed by v1.55.8; rows close by instance |
| **R5 · Write path with card CRC off** (wire flips stored, crossing 60) | **S6** writes (E2) | CANDIDATE, measured | fixed by `b45c340` (CRC on by default) — confirm no E2 write flip after 10-05 |
| **R6 · Error-path sequencing** (`$FD` before busy release; half-byte slip) | **S12** | partly EXPLAINED and fixed (`8f380e3`, `6fd3172`) | re-check each S12 instance against those fixes |
| unattributed | **S13** multicog misc · **S15** 8GB fsck reclaim · **S16** sweep-phase · **S18** death after a cog launch (fits R1) · stress #3 READ mismatch with CRC on (S6) | OPEN | read each |

**So the essential fixes, if the attributions hold, are about three: R1's writer, and (already landed) R4, R5,
R6.** R2 and R3 are not faults to fix but readings to correct.

---

## Partition 0 — two eras of binaries (cross-cuts every family)

| era | dates | compiler | consequence |
|---|---|---|---|
| E1 | ≤ 2026-09-19 | **pnut-ts v1.55.5** | folds constant `>`/`>=` as unsigned; the harness's `HEARTBEAT_PIN = -1` guard was miscompiled so **cog 0 drove a pin during every launched-cog suite** — the mount regression's root cause (`DOCs/Analysis/PNUT-TS-CONSTANT-FOLD-GT-2026-09-12.md` :50-54, :93-99) |
| E2 | ≥ 2026-09-19 | **pnut-ts v1.55.8** (certified 1,470/1,470) | no known miscompile |

**Consequence for the ledger:** a symptom seen **only in E1** has a named candidate (the miscompile and
the second pin driver); it is still not closed until its own mechanism through that cause is stated. A
symptom seen **in E2** cannot be attributed to it.

---

## The families

| ID | family | instances (logs) | era | cards | status | candidate cause(s) | excluded so far |
|---|---|---|---|---|---|---|---|
| **S1** | **Worker cog STOPPED** — multicog #10 (`dispatch cmd=30`), cogcwd #3 (`read-fat`) | 2 | E2 | Lexar, 8GB | OPEN | §C1 runaway execution; §C2 a stop by stale id | driver `COGSTOP` (one site, guarded); `fs_worker` cannot return; inline-PASM overruns (largest block 30 lines vs 288-long limit) |
| **S2** | **Wedge / waitForWorkers TIMEOUT / caller never answered** — multicog #8, #10, #13; cogcwd #3, #4 | ~10 | E1+E2 | all three | OPEN | the pre-instrument face of S1; F-A/F-B cascade (working-state §5) | H7 unmarked loop (analysis §7) |
| **S3** | **Restart storm** — several cogs `INIT … jump` at once, cog 0 reloading mid-run — error_injection #20 (×2), multihandle #8, read_write #4, seek "Cross-Sector Seeks" (08-29) | 5 | E1+E2 | Gigastone 64 (09-12, inferred), 8GB, (08-29 card unknown) | OPEN | §C1 runaway execution issuing `COGINIT`s | `moveFile`'s injected-failure path (R1: returns before any card I/O, card-independent, same branch passes in #7/#17/#19) |
| **S4a** | **Mailbox desync, two callers** — stress #1 (10-04; `wakes > atn_sent`, `pb_cmd_at_wake 35`), directory #11 (10-05; `wakes 79 > atn_sent 49`, echo `3_675_832_368`), async #2/#11, dirhandle (09-12) | 5 | E1+E2 | Lexar, 8GB, 0F14 | CANDIDATE | F-A (wake trusted as completion) + a foreign ATN; F-B cascade | — |
| **S4b** | **Mailbox desync, ONE caller** — seek #35, timestamp #3, write_integrity #9, #11; `echo = sent−1`, `pb_cmd_at_wake 0`, `wakes == atn_sent` | 4 | E2 | Lexar | OPEN | unreachable under the protocol as written → an assumption beneath it is wrong (§C1/§C3) | F-A/F-B (need two callers); the skew test hook (not compiled: these suites do not export `SD_INCLUDE_TEST_HOOKS`); any other writer of `mb_seq`/`mb_seq_echo` (only the caller and worker write them; the observer only reads) |
| **S4c** | **guard_limb #33 "Precondition: no desync has been detected yet" FAILS** | 6 | E1+E2 | all three | OPEN | a real desync BEFORE the deliberate one in the same suite — to be read | — |
| **S5** | **Impossible values** — `4_294_967_295` pass counts (cogcwd #1/#2 10-05), multicog #13 (10-02), mount #12 (09-12); `in-flight cog 8_335 … desyncs 15_739` | 6 | E1+E2 | all | OPEN | hub RAM written by a non-owner (§C1, F-B) | — |
| **S6** | **Content mismatch** — write_integrity #2,#5-#11 (09-12→09-22, «#207»); fatchain #1 one-bit flip (10-04); stress #3 `main mismatches 1` (10-05) | ~20 | E1+E2 | 0F14, Lexar | CANDIDATE | E1: the second pin driver (MISO); E2: write-side wire flips stored with CMD59 off (measured, crossing 60) — but stress #3 is a READ with CRC on | — |
| **S7** | **Silent suite, no storm, no STOPPED** — ~40 logs across 20 suites | ~40 | E1+E2 | all | OPEN | each must be sorted into S1/S2/S3 or its own cause by reading its last lines and whether the observer kept ticking | — |
| **S8** | **Corrupt text output** — truncated or `0_000_…` `Test #` lines, duplicated headers, binary floods, sanitized-byte footers | ~45 | E1+E2 | all | OPEN | output assembled from corrupted strings/values (S5's cause), or interleaved debug output from two cogs (M6) | — |
| **S9** | **cogcwd #4/#5 `-7` in a just-populated CWD; worker status `-1`; #5 `unmount() returned -7`** | 1 | E2 | Lexar | CANDIDATE | `do_chdir` **writes** `cog_dir_sec[pb_caller]` (`:8882`, `:8893`); with two callers a `changeDirectory` lands in the other cog's slot **only if `pb_caller` is overwritten mid-command, which the R2 model shows needs a stray wake** — so S9 reduces to S4a's unnamed stray-ATN source | the rename/move swap (`:8995-9069`, `:9159-9208`): cogcwd never renames or moves |
| **S10** | **async #2 prints `Pass: 1, Fail: 0` then `-> FAIL`** | 1 | E2 | 8GB | OPEN | framework state corrupted (S5) | — |
| **S11** | **mount-era failures** — mount #12-#48 fail (09-12 13:14-15:23), mount silent at #14/#15/#19/#25/#42 | ~12 | **E1 only** | 0F14 | CANDIDATE | the E1 miscompile + second pin driver (Partition 0) | — |
| **S12** | **Error-path suite failures** — error_injection #40/#41/#42 (10-02→10-04), recovery #8/#9, multiblock #10/#11 | ~17 | E2 | Lexar | OPEN | must be matched to the commits that changed those paths, and whether they recur at `05f0e66` | — |
| **S13** | **multicog misc** — #5, #9, #11, #15, #19 failures; #18 `guard=BROKEN` (10-02) | ~10 | E1+E2 | 0F14, Lexar | OPEN | — | — |
| **S14** | **8GB crc_validation: mounts, starts no test; `bDummyCrcCard = 4_256_170_080`** | 1 | E2 | 8GB | OPEN | an uninitialised or overwritten value read as the dummy-CRC flag | — |
| **S15** | **8GB preflight fsck reclaimed lost chains** | 1 | E2 | 8GB | OPEN | damage left by the previous crossing's runs on that card (it last ran on …?) | — |
| **S16** | **Sweep-phase issues** (14 rows, census class OTHER) | 10 | E2 | — | OPEN | to be read | — |
| **N1** | **Text the tests print by design** — crc_validation #2 "mismatch" wording, crc_validation #18 negative mount status, raw_sector #6-#10/#13 nested `-> pass`, cogcwd #5 `unmount() returned -7`, multicog #6 same-cog-ID `4_294_967_295` (pre-09-12) | ~40 | — | — | NOT-A-SYMPTOM **to be shown** | each must be shown to be the test's expected output by reading its source line | — |

## Candidate causes (shared across families)

These are causes under investigation, **not proposals**.

- **§C1 · A cog executes something that is not its program.** Would produce S1 (a runaway executes a stop),
  S3 (it executes `COGINIT`s), S5/S8 (it writes hub RAM), and S4b (a skipped latch). How a Spin2 cog could
  get there is itself open: the interpreter's bytecode fetch runs through the cog's FIFO, and the driver's
  inline PASM reprograms that FIFO (`WRFAST`) and stops the streamer mid-burst on expiry. **Whether the
  interpreter re-arms its FIFO after an inline block is NOT settled by P2KB** (`p2kbSpin2InlinePasm` says only
  that FIFO/streamer instructions are usable there) — an open fact, and the one this candidate rests on.
  - **Narrowed by reasoning:** the interpreter fetches bytecode through the FIFO and the streamer bursts work
    in thousands of runs, so the interpreter must re-arm its FIFO after an inline block on the ordinary path.
    What stays exposed is the **expiry** path (`XSTOP` mid-burst with a `WRFAST` pending): P2KB
    `p2kbPasm2Rdfast` says a waiting `RDFAST` *"waits for any previous WRFAST to finish"* — if a stopped
    burst's `WRFAST` never finishes, the interpreter's next fetch waits forever: a cog that **hangs while
    running** (S2's shape, `cog=running` frozen), not one that stops (S1). **Source needed:** the Spin2
    interpreter's inline-return sequence (Parallax interpreter source or Spin2 v55 doc; neither is in P2KB
    or on disk).
  - **Excluded: P2 erratum E7** (a hub op within 16 clocks of a NO-WAIT `RDFAST` reads the previous hub
    read's data / loses a write). All six driver FIFO sites use the waiting form `#0` (`:12173`, `:12499`,
    `:13076`, `:13125`, `:13167`, `:13509`).
- **§C2 · A cog is stopped by a stale id.** The harness `cogstop`s ids of workers that have already
  returned (F-C); a freed id can be re-issued to a new cog.
- **§C3 · The coordination protocol itself (F-A, F-B).** Wake trusted as completion; caller-owned memory
  and `pb_caller` used after the caller may have left.
- **§C4 · The debug subsystem (F-D).** Every cog debug-enabled; a debug interrupt on every `COGINIT` and
  every `debug()`; P2KB: *"Debug can disrupt streamer operations."*
- **§C5 · The E1 miscompile** (Partition 0).

## Findings so far (each verified here, not taken from an agent)

**R2 — the mailbox protocol, modelled exhaustively** (`census-2026-10-05/mbmodel.py`, `python3` it; every
interleaving of 1-2 callers × the worker, each step one hub access, mirroring `:6697-6768` and
`:6170-6562`):

| configuration | reachable |
|---|---|
| 1 or 2 callers, no stray ATN | **nothing** — no desync, no wrong-caller read. The protocol is correct as written. |
| + one stray ATN | desyncs, **always `wakes > atn_sent`** (S4a's shape); with 2 callers also a CWD read with another cog's `pb_caller` (S9's candidate) |
| S4b's shape (`wakes == atn_sent`, echo `seq−1`, `cmd_at_wake 0`) | **unreachable in every configuration** |

Consequences: **F-A/F-B are fragilities, not causes** — they need a stray wake to fire (working-state §5
is corrected by this). S4a needs a named stray-ATN source. **S4b is beneath the protocol**: the worker
latched `S−1`, so the caller's write `mb_seq := S` was not seen — a lost or stale hub access (§C6 below).

**R4 — the driver's mailbox DAT itself is overwritten.** 8GB multicog (`SD_RT_multicog_tests_261005-151713.log`
:107-112): the caller is "waiting on cmd **0** seq 25" with the worker idle at doneSeq 24 — a command code of
0 is `CMD_NONE`, so the worker never takes it (a wedge, S2) — and three seconds later the same fields read
`in-flight cog 8_335 … desyncs 15_739`. In the `05f0e66` image those are driver DAT `MB_SEQ_ECHO $02A40`,
`MB_INFLIGHT_COG $02A60` (map of the multicog build). **Hub RAM inside the driver's own DAT was written by
a non-owner.** The writer is not yet named.

**S14 — the impossible value IS a word of the Spin2 interpreter.** crc_validation (8GB,
`…145202.log:30`) prints `bDummyCrcCard = 4_256_170_080` = `$FDB0_0060` one statement after
`bDummyCrcCard := (… & CW_NO_DATA_CRC) <> 0` (`SD_RT_crc_validation_tests.spin2:197-198`) — a `<>` result
can only be `0` or `-1`. `$FDB0_0060` occurs in the `05f0e66` image exactly once, at offset **`$6AC`**, the
same offset in every suite's binary; the map puts the program's hub base at **`$1888`**, so `$6AC` is
**inside the Spin2 interpreter** at the bottom of hub RAM. So either the suite cog's local was overwritten
with an interpreter code word, or the read used a near-zero base and landed in the interpreter. **The
shape of S5 is therefore "an access at the wrong address", not random noise** — which a wrong base pointer
(the cog's frame/variable base) produces, and a stray write does not explain as neatly. The other impossible
values (`8_335`, `15_739`, `$DB18_C030`) do not occur in the image as longs; `4_294_967_295` is `-1`, i.e. a
TRUE read where a count was expected — also consistent with a read from the wrong slot. OPEN: which base.

**Misaligned stacks — a harness design flaw, excluded as the common cause.** Spin2 does not align a `LONG`
that follows odd-length `BYTE` data: multicog's `WORKER_STACKS $00083` and `SUITE_STACK $007A3`, async's
`HELPER_STACK $00573`, guard_limb's `SUITE_STACK $000AF` are unaligned. But cogcwd (`$000D8`, `$00398`) and
stress (`$00078`, `$0070C`) are aligned and fail anyway. P2KB does not state what an unaligned SETQ block
transfer does — open fact, recorded for completeness.

**S12 — EXPLAINED (fixed before `05f0e66`), commits verified:** multiblock #10/#11 by `8f380e3` (busy before
the `$FD` stop; its message: failing since 08-31); recovery #8 by `e67c743` (the short-clock hook never
expired the streamer — test replaced); recovery #9 and error_injection CMD18/CMD25 by `6fd3172` (the
half-byte slip; error_injection attribution INFERRED — no `Source:` line on the passing run). At `05f0e66`:
recovery 10/10 and multiblock 10/10 on both cards; error_injection 42/42 on the Lexar, **silent on the 8GB
(that is S3, not S12)**.

**S13 — split.** `guard=BROKEN` is the deliberate overrun arm (`1b3d0b8`) → NOT-A-SYMPTOM. The 10-02 multicog
`-40/-3/-7` failures: **OPEN** — no fixing commit found; intermittent (21:15 clean, 21:16 failed). At
`05f0e66` multicog fails differently (S1/S2/S5).

**S16 — mostly harness:** two download-handshake failures (09-22, pnut-term-ts v1.0.9); two compiles of a
dirty tree (09-23, 10-05); six census-classifier false positives (normal `OK` reformat lines). **One real
row: 10-02 21:01 `Could not initialize SD card` 15 s after error_injection's CMD18/CMD25 failures** — OPEN
(post-fault card state; likely the 6fd3172 family, not shown).

**Excluded by reading:** E7 in driver code (all FIFO sites wait); inline-PASM size overrun (largest 30
lines vs 288 longs); `moveFile`'s injected-failure path as the storm source (R1); the skew hook as S4b's
source (not compiled in those suites); other writers of `mb_seq`/`mb_seq_echo`.

**Inline PASM writing interpreter registers — EXCLUDED.** All 11 inline blocks reference only locals within
the method's first 16 longs (highest index 13; `census-2026-10-05/` scratch `inline_locals.py`), none uses
`PTRA`/`PTRB`/`PA`/`PB`, block moves, hub writes, calls or the LUT. The one event write is `SETSE1`
(`configureEvent`, `:10747`) — open whether the interpreter or debugger relies on SE1.

**§C7 · The debugger is an eighth coordination mechanism, serialized by hardware `LOCK[15]`.** P2KB
`p2kbSpin2Debug`: *"DLY(ms) … RELEASES LOCK[15] while it waits, so other cogs can emit DEBUG output"* — the
debugger takes lock 15 by number. Every debug-enabled cog (all eight under `DEBUG_COGS $FF`) contends for
it on every `debug()`, and the debug ISR saves and restores the cog's registers through the upper 16 KB of
hub (`p2kbArchDebugInterrupt`). Two interactions with our own code are now named and OPEN: (a) the
driver's `api_lock := LOCKNEW()` (`:1961`) collides with it if the allocator ever hands out 15 — whether
the debugger reserves 15 in the allocator is unknown; (b) `COGSTOP` releases locks the stopped cog holds
(measured in this project, memory `reference_cogstop_releases_held_locks`), so a cog stopped inside a debug
print releases the debugger's lock under it. S5/S8/S14 — wrong values in DEBUG OUTPUT — are exactly what a
corrupted debug ISR context would print. **(a) EXCLUDED:** P2KB `p2kbSpin2Locknew` — *"A DEBUG build takes one of the sixteen locks before your
program runs"*; lock 15 is reserved in the allocator, so `api_lock` can never be 15. **What a debug build
takes** (P2KB `p2kbSpin2DbgDebugStrategyGuide`, *what_a_debug_build_takes_from_your_program*), each now a
constraint the ledger must account for: an interrupt with register save/restore **at every COGINIT on
every enabled cog** (S18); **"Leaving the default [DEBUG_COGS] corrupted streamer accumulators by
1,000,000-7,000,000"** (measured — the worker streams); the top 16 KB of hub write-protected with writes
**silently dropped**; P62 reconfigured by every `debug()`; and a **16 KB debug-data cap that fails
silently — "output dies partway through a report with no end marker"** (S3c's shape) — **cap EXCLUDED
for S3c**: measured at `05f0e66` as `-d` minus non-`-d` binary size for all 30 suites, the largest is
11,177 B (raw_sector), and the top three (raw_sector, multiblock 11,110, format 10,804) are suites that
PASS; the failing suites sit mid-table (cogcwd 7,933, error_injection 8,008, multicog 9,418). **(b) narrowed:** no test worker prints after publishing its
status — the status write is each worker's last statement before it returns (multicog `:590-594`, cogcwd
`:531-539`, stress `:617-620`) — so the harness's `cogstop` cannot catch a worker mid-print; the remaining
`cogstop` is the suite-cog timeout (`isp_rt_utilities.spin2:1021`). **Source needed:** the Spin2 debugger's ISR (P2KB cites
`Spin2_debugger.spin2` v51 but exposes no entry for it).

**§C6 · A hub access that does not happen (lost write / stale read).** What S4b requires and what R4 shows
(a caller's `op_cmd`/`mb_inflight_cmd` reading 0). The only documented P2 mechanism found so far is E7, which
needs a no-wait `RDFAST` — not in the driver. Whether the Spin2 interpreter or the debugger issues one is
unknown (interpreter source needed). OPEN.

## The Parallax sources (Stephen, 2026-10-06: `DOCs/REF-NO-COMMIT/pnut-v55/` — gitignored, cited by line, never committed)

`Spin2_interpreter.spin2` (v55, 3,042 lines) and `Spin2_debugger.spin2` (v51 2025.04.02, 1,262 lines).

**Interpreter — what it settles:**
- **E7 EXCLUDED for the interpreter too.** Every `RDFAST` it issues is the waiting form `#0` (`:713`, `:845`,
  `:1099`, `:1209`, `:1373`, `:1447`, `:1621`, `:1660`, `:3027` and the rest). No no-wait `RDFAST` exists
  anywhere in the code a Spin2 cog runs (driver sites already excluded).
- **Inline PASM call** (`:2087-2129`): loads 16 longs `dbase → $1E0..$1EF` (the interpreter's own scratch
  `rd/wr/sz/ad/fd/fb/fm/fx/a..h`, `:463-491`), `call`s the block (*"can use pa/pb/ptra/ptrb/stack"*),
  restores `pb` and `ptra`, and **writes all 16 longs back to `dbase` whatever the method's local count**.
  Safe while a frame sits ≥16 longs below its stack's end; the worker's peak is 166/256 — EXCLUDED, recorded
  as a constraint on any future stack size.
- **⭐ S1's mechanism, from the source:** `task_return` (`:56`, `:2985-2990`) — when a cog's top-level method
  returns and no other task runs, the interpreter executes **`cogid v` / `cogstop v`**. A Spin2 cog therefore
  stops ITSELF whenever its call chain unwinds to the base frame. The driver and its child object contain
  **no `ABORT`** (grep), and `fs_worker` is a `repeat` with no exit, so the only way the worker reaches its
  base frame is **a corrupted return frame or bytecode that is not its program** — S1 joins the
  wrong-address family as a consequence, not a separate cause.

**Debugger — what it settles:**
- **Lock 15 is reserved** by allocating all 16 and returning 0-14 (`:77-84`) — C7(a) excluded, confirmed.
- **One shared save buffer for every cog** (`sav_addr $FEA00`, `:8`, `:24`): on every debug interrupt a cog
  spins `LOCKTRY #15` (`:201`), saves `$010..$1F7` into it (`:204-205`), restores (`:232-233`), then
  `LOCKREL #15` (`:235`). The protocol is sound: only the owner can release; the upper 16 KB is write-protected
  from user code (`HUBSET`, `:121`); and the only way the lock frees mid-interrupt is the cog being STOPPED,
  which then never restores. **A register swap between cogs is EXCLUDED.** A stop mid-print would let other
  cogs' output into a half-sent line — one mechanism for S8's spliced text.
- **⭐ The debugger's baud is derived from P63** — every interrupt re-reads the clock frequency from P63's
  smart-pin repository (`:327`), computes the bit period from it (`:338-350`), reconfigures P62/P63
  (`:352-360`) and writes it back at exit (`:394-395`). Anything that disturbs P63 corrupts every later
  debug message's timing.

- **⭐ C1's FIFO mechanism EXCLUDED.** Every hub bytecode — inline PASM included (`bc_org`/`bc_orgh` are
  hub bytecodes, `:79-80`) — returns through **`resume  _ret_ rdfast #0,pb  'restart bytecode stream`**
  (`:830-845`): the interpreter re-arms its bytecode FIFO with the WAITING `RDFAST` after every inline block,
  which waits for any pending `WRFAST` to finish — on the normal path and after an expiry's `XSTOP` alike.
- **The worker is never debug-interrupted in normal operation.** The driver's four unconditional `debug()`s
  run on the CALLER side (`:3274-3276` stack-guard violation, `:6739`, `:6749` desync); `isp_stack_check`
  prints only on overflow (`:76`). With `DEBUG_MASK = 0` the worker takes a debug interrupt only at its own
  COGINIT. Debug-ISR disturbance of the worker's bursts — EXCLUDED.
- **The INIT banner** (`coginit_`): prints `PTRB`, `PTRA`, and `load`/`jump` (= started cogexec/hubexec).
  Each storm line is a real COGINIT in hub-exec with both pointers zero. Cogs 1 (suite) and 2 (worker) never
  re-announce in the 10-05 storm — the instigator is one of them.

## R4 continued — what a 512-byte write at the wrong place does (map of the `05f0e66` multicog image)

The driver's state block, in address order: `COG_ID $2988`, `API_LOCK $298C`, `DRIVER_MODE $2990`, error and
capture fields `$2994-$2A17`, **the mailbox `PB_CMD $2A18` … `MB_DONE_MS $2A8C`**, `IDLE_TIMER $2A90` …
`ASYNC_CALLER $2AAB`, then **`COG_STACK $2AAC`** (the worker's stack, base frame first). `H_BUF $3788`,
`BUF $3484`, `FAT_BUF $3284`, `DIR_BUF $3084`.
- **A 512-byte write starting anywhere in `$2988-$2A18` covers the whole mailbox AND the bottom of the
  worker's stack** — R4's FAT-like mailbox values (`8_335`, `15_739` look like FAT32 cluster entries on a
  4 KB-cluster card, and the worker's last phase was `read-fat`) AND, through `task_return`, S1. One event,
  three rows. This is the shape to look for; the WRITER is not named.
- **Excluded:** `getHandleBuffer(-7)` = `$3788 − 7×512` = `$2988` would be exactly that write, but every
  caller of `getHandleBuffer`/`flushHandleBuffer` validates the handle first (`do_read_h`, `do_write_h`,
  `do_seek_h`, `do_sync_h`) and the handle is a by-value local. `readSector`/`writeSector` target only the
  three fixed caches (`:11985-11994`, `:12802-12811`).
- **Still exposed (needs the S4a stray wake):** `CMD_READ_SECTOR` copies 512 bytes to `pb_param1` read from the
  mailbox AFTER the card I/O (`:6310-6312`); `CMD_READ_SECTORS`/`WRITE_SECTORS` use `pb_param1` as a caller
  pointer for `count×512` (`:6321`, `:6341`, `:12470`, `:13484`).
- **Design flaw, recorded:** the driver's own DAT carries unaligned LONGs after odd-sized `BYTE` captures —
  `LAST_CMD18_CMD13_ERR $29CD`, `LAST_CMD25_SECTOR $29D9`, `DIAG_WRITE_REFUSED_SECTOR $29DF`,
  `DIAG_WRITE_REFUSED_COUNT $29E3`, `FLUSH_ERROR $2A99`, `LAST_RAW_SECTOR_COUNT $2A9D`, `CT_LAST_TICK $2AA2`,
  `CT_TICK_CLOCKS $2AA6`.

## Crossing 68 (hand-back `55efc85`) — the trend, and what a read-only cog cannot do

**Excluded by measurement:** unaligned `SETQ` block transfers and `longmove` (align probe 16/16, offsets 0-3
byte-exact, neighbours untouched) — S20's candidate (c), and unaligned harness stacks at the transfer level.
**S20 not reproduced:** no pin left its idle level in any of the 9 suites whose watch reported (20 suites died
before reporting).

**⭐ The trend, same driver `05f0e66`, same Lexar:** crossing 65 (observer sleeps between ticks) 4 failing suites;
crossing 66 (observer samples continuously) 19; crossing 68 (same, plus a pin read) 22. The observer only READS
shared memory and prints — it writes nothing another cog uses — yet the failures scale with it.

**⭐ Cog 0 computes wrongly.** Every `COUNTER WENT BACKWARDS` trip printed a previous sample EQUAL to or LOWER
than the current one (read_write, write_integrity, cogcwd, timestamp: equal; crc_diag, error_injection,
fatchain, defrag: rising 1-3) — the rule's condition was false when it fired. In stress the "current" values
are garbage (`marks=575_920_105 atnSent=1_443_081_680`). With crossing 66's image-words-at-unaligned-reads,
this is a cog whose own reads and arithmetic go wrong — a cog running only framework code.

**New symptoms:** closing audit `REPAIRS NEEDED` (FSInfo free count 6 high); multiblock ledger counts absurd
(`count=6_568 … Fail: 6_568`, `count=32_939`); seek `GUARD VIOLATION: readBuffer guard at offset 0: $00
(expected $CC)` in every read test; error_injection remount after `stop()` `-22`, injection not firing; mid-run
`INIT`s with ASCII-like address words (defrag `$7265_7461`) and a cog 0 reload (stress).

**⭐ Candidate C8 — the clock (OPEN, the hypothesis the trend points at).** What a continuously running cog
changes is PHYSICAL: cog 0 used to stall in `waitms`; now it executes non-stop, raising core current and heat.
Every suite sets `_CLKFREQ = 350_000_000`; P2KB (`p2kbSpin2SpecialConfigurationSymbols`, `_CLKFREQ.silicon_limit`):
the datasheet rates the PLL **180 MHz typical, 320 MHz MAXIMUM**; 350 MHz is the documented overclock ceiling
(VCO/1). A clock past its margin predicts every recorded shape: wrong reads and arithmetic in ANY cog including
one that runs no driver code; "impossible" values that are real program words (a read that latched the wrong
word); stopped and restarted cogs; worse with more activity (multi-cog suites; the busy observer); worse later in
a run (heat); better after a power cycle («#167»: "one good run per power cycle", chip-wide). It is a choice in
OUR code. **Discriminator:** the same build at a lower `_CLKFREQ`, alternated with 350 MHz, on the failing suites.
**Constraint (Stephen, 2026-10-06): "this driver has been certified at prior releases at 350MHz."** So the
clock ALONE is not the cause; what C8 would mean is that something since certification has consumed the
margin at 350 MHz, and the discriminator then asks what. One dated fact bears on that: the suite-cog + observer
architecture arrived 2026-08-30 (`eee9d93`, "The tests now run somewhere we can watch them"), after v1.7.0's
certification on 2026-08-14. Arm: `-D SD_TEST_CLK_250` (`f9a5b1f`, six suites).

**⭐⭐ RESULT — crossing 69 (`1310880`), verified here against all 24 logs:** the six worst-failing suites, same
SHA, same observer, same Lexar, arms alternated from a power cycle. **350 MHz: 12 of 12 runs died silent (no
totals).** **250 MHz: 12 of 12 reached totals with Fail 0** — multicog 16/16, cogcwd 5/5, read_write 49/49, stress
5/5, defrag 14/14, directory 33/33, twice each. `clkfreq` on every tick matched its arm. The only 250 MHz trap:
one `LOCK NUMBER CHANGED` in multicog at its `stop()` — most likely the watch misreading a legitimate
stop/restart that reuses the cog number with a new lock (to verify). **C8 fires: at 350 MHz this build, on this
board, runs past the margin the silicon delivers; at 250 MHz the same code is clean.** What remains open is WHAT
consumed the margin since the 350 MHz certifications, and which ledger rows (if any) survive at 250 MHz.

⛔ **CORRECTED (Stephen, 2026-10-07): the clock is the LEVER, not the cause.** *"This chip runs fine at 350 …
This is a code problem, not a chip performance problem"* and *"Something is timing-sensitive … it's not the
clock rate."* "Runs past the silicon's margin" is WITHDRAWN. What crossing 69 proves is that OUR CODE contains a
timing-sensitive point whose window is closed at 250 MHz and open at 350 MHz. **Reasoning that locates it:** a
race between two of our own cogs cannot be clock-sensitive — every cog scales with sysclk together. What does
NOT scale: the SPI bus (held at ~25 MHz — half-period 7 sysclks at 350, 5 at 250), the card's own timing, the
debug serial line (2 Mbaud), `waitms`/`waitus`. So the bug is where our code hands work to fixed-time hardware
and proceeds WITHOUT a completion signal; at 350 MHz the code arrives ~40% sooner in real time.
**Excluded by reading:** iteration-count bounds too tight at 350 (`XFI_POLL_LIMIT` 16,000,000, `RX_POLL_LIMIT`
4,000,000 — both ~0.1 s or more at 350 MHz); 32-bit clock overflow (`idle_flush_clocks` 70 M at 350,
`ct_tick_clocks` 700 M); `waitms` past the ~6.1 s ceiling (longest is 5,000 ms). **First suspect (OPEN):**
`6fd3172`'s MOSI/MISO teardown and rebuild after each burst proceeds on the STREAMER's completion (`WAITXFI`);
SCK is a separate smart pin emitting its own transitions, and nothing waits for its last edge — a trailing edge
that reaches a freshly rebuilt shifter is the half-byte misframe that commit was written to prevent. An
inventory of every unsynchronised hardware handoff is running.

**⚠ Crossing 69 is CONFOUNDED (inventory, verified here).** The two arms differ in more than the clock: the
driver CHOOSES its MISO sample mode from the half-period — `half_period <= PRE_EDGE_HP_THRESH` (`= 5`, `:690`;
`applySPISpeed` `:10790-10805`) gives pre-edge `%0_00111` at hp=5 (250 MHz) and on-edge `%1_00111` at hp=7
(350 MHz) — and the read phase pad is `hp + 5` sysclks (`effectiveAlignDelay` `:15261-15269`: 12 vs 10).
So "350 dies, 250 lives" is equally "on-edge dies, pre-edge lives". The INSTRUMENT-tier
`debugSetSampleMode()` (`:4897`) can separate them in the two suites that export `SD_INCLUDE_ALL` (cogcwd,
stress).

**⭐ What the 350 MHz deaths actually show — read 2026-10-07 against maps built from `258e0f2`.**
- **They die EARLY and in the same place.** 10 of 12 first trip between 229 ms and 3 s — at or just after
  mount; read_write both times during the SECOND command (cmd 15, `read-fat`, 240 / 279 ms).
- **The runtime hub base of every top object is `$1888`** (suite cog `PTRA` minus the map's `SUITE_STACK`
  offset: read_write `$2DB2 − $152A`, directory `$1BD5 − $34D`). Cog 0's stack starts exactly at image end.
- **Directory (`221159`): the observer's own DAT long `watchedMailbox` held `$137` at the trip.** Every
  garbage value in its PB and MB lines is, long for long, the image's low-hub words at `$EF..$11F` — the
  read went through `$137 + 4·index`. `watchedMailbox` has ONE writer (`registerMailboxWatch`, at launch).
  **A long in `isp_rt_utilities`' DAT was overwritten.**
- **Read_write (`220122`, `214118`): both runs print `t=6_280 ms` — `$1888`, the top object's base — and
  `arg=$EC74`, an address inside cog 0's own stack.** Those are Spin2 call-frame header words arriving as
  arguments: cog 0 read its parameters from the wrong place in its frame, identically in two runs. And its
  first trip contradicts itself — `api_lock` tested out of 0..14, then re-read as 0 for the printout.
  **Cog 0 was executing something other than what was compiled, or reading its frame through a wrong base.**
- Both sit in the top ~5 KB of the image (`isp_rt_utilities` DAT + code, `isp_stack_check`, VAR) and cog
  0's stack directly above it. Cog 0 runs only framework code.

**So the question is WHO WROTE THERE, and reasoning has not named it. The bytes can:** the observer now
snapshots hub `$0`..image end at launch and, at its FIRST trip, prints every run that differs
(`dumpImageDiff`, `isp_rt_utilities.spin2`); `census-2026-10-05/imagediff.py <log> <map>` sorts each run
into CODE (never legitimately written — any run there is the finding), low hub, VAR, DAT, and the stack
above the image, with old/new longs to fingerprint the writer (sector bytes, frame words, a pointer).

## Crossing 70 (hand-back `17e8b63`) — read 2026-10-07 against maps built from `faef77f`

**Sample mode is NOT the lever.** 250 MHz forced ON-edge: cogcwd 2/2, stress 2/2 clean. 350 MHz forced PRE-edge:
cogcwd 2/2 clean, stress 2/2 died. Every 250 MHz run in crossings 69-70 (16 of 16) is clean, whatever the sample
mode.

**The image diffs (4 taken) show NO illegitimate write into code.** Every CODE-region run is one of three driver
string literals the driver deliberately uses as scratch buffers — `fileName()` `@"filename.txt"` (`:2933`),
`do_movefile` `@"FILENAME.TXT"` (`:9155`), `searchDirectory` `@"FILENAMETXT"` (`:9575`); old bytes are the
literal, new bytes a filename. By design, not the writer (a shared mutable literal is its own question: `fileName()`
is PUB and runs on the caller's cog). The DAT runs are the expected ones (stacks, buffers, mailbox, counters).

**⭐ The 350 MHz "deaths after the last test passed" are COG 0 dying EARLIER, silently.** In read_write `124448`
cog 0's last output is its t=15 s tick at 12:42:05.4; its next tick never comes, while cog 1 runs 49 tests and
prints `Complete` at 12:42:27. Same in both stress 350-PRE runs, directory `123435`, both defrag runs. With cog 0
gone nobody prints the WATCH line, totals or END_SESSION — the suite only LOOKS dead at the end. Crossing 69's
multicog showed the same death from the other side: `Cog0 INIT $0000_0FA8 $0000_1D13 jump` — a later `cogspin`
landed ON cog 0, which a NEWCOG can only do if cog 0 had stopped. Nothing in any compiled source stops cog 0
(every `cogstop`/`COGSTOP` and `cogspin` listed: `isp_rt_utilities:1075` `cogstop(suiteCog)`, driver `:1994`,
`:2063`) — so cog 0 stops or hangs BY ITSELF.

**⭐ Where: during cmd 15, `freeSpace()`.** In read_write, stress and directory the last tick reads `cog 1 waiting
on cmd 15` / `phase=read-fat`, and the next never comes. Crossing 69's read_write trips were at cmd 15 too (240,
279 ms). `do_freespace` (`:8909`) is a plain loop of `readSector(n_sec++, BUF_FAT)` over the whole FAT — on the
64 GB Lexar ~15,000 single-sector streamer reads in ~16 s. So the deaths ride the single-sector read path's
REPETITION at 350 MHz, and the victim is a cog that never touches it.

**One death inside the debugger:** read_write `123155` died printing the diff — `IMGDIFF $0000_6A64
n=0_000_000_000_…` (an endless decimal from `decout`, `Spin2_debugger.spin2:917-943`, whose loop ends on `pb`
going negative), then a lone `0` 98 s later. The debug ISR's own code on cog 0 misbehaved.

**Instrument for the next crossing — a second witness** (`isp_rt_utilities`): cog 0 bumps `obsBeat` each poll;
the suite cog checks it at every `startTest()` and, after 500 ms frozen, prints `*** OBSERVER DOWN: cog 0 is
STOPPED` or `RUNNING but not polling (hung)` and takes the image diff itself, now including 1 KB of cog 0's stack
above the snapshot point — its last frames carry the return addresses that say where it was.

## S20 — the third socket's two LEDs light during some tests (Stephen, 2026-10-06)

**Observed by Stephen:** the adapter on P8-P15 has two blue LEDs; in some tests BOTH light, never one. **The
driver must never write those pins.** Per the socket's record (`project_third_sd_socket_6bit_at_p8`):
**P14 drives an indicator LED; P15 switches 3.3 V to the card, and the powered card lights the second LED.**
So "both, never one" = **P14 and P15 driven together** — a write covering two adjacent pins in one act
(a pin FIELD, base 14 count 2, or a port write touching bits 14-15), not one stray pin.

**By reading (verified here):** nothing in any compiled source names P8-P15 — no `DIRA/OUTA/DIRB/OUTB`, no
literal pin numbers in pin calls, no pin-field construction (`addpins`, `..`, `<< 6`). Every pin operation
goes through a pin VARIABLE (`cs`, `mosi`, `miso`, `sck`, or local copies). In Spin2 a pin argument is a pin
field (bits 0-5 base, bits 6-10 additional pins), so **a pin variable holding e.g. `14 + (1 << 6) = 78`
drives exactly P14-P15**. The driver's pin variables (`CS $2EC8`, `MOSI $2ECC`, `MISO $2ED0`, `SCK` next,
multicog `05f0e66` map) have ONE writer: `start()`'s `longmove(@cs, @_cs, 4)` (`:1958`), copying the four
parameters off the CALLING cog's stack. Candidates (OPEN): (a) a pin variable or a local copy of one holding a
field value; (b) a cog executing something that is not its program (S3/S1 family); (c) the parameter copy
from a caller frame on an UNALIGNED stack (multicog's workers run at `PTRA = $190B`) — whether a `SETQ`
block transfer honours an unaligned hub address is not stated in P2KB (`p2kbPasm2Rdlong`: single unaligned
reads cost +1 clock; block behaviour unstated). **Needed from the bench: which tests light them.**

**Rig fact, measured in crossing 67** (`SD_invariant_watch_selftest_261006-174358.log:31`, no driver, 3 ms after
a power cycle): **P15 idles HIGH (pulled up by the adapter) and P14 idles LOW.** P15's card-power switch is
therefore active-LOW: driving P15 low powers the card and lights its LED. So "both LEDs lit" is most likely
**both pins moved from their idle levels** — P15 pulled low, P14 changed — not "both driven high"; a two-pin
write of LOW (a pin field driven low) fits as well as one driven high. The pin watch now reports departure
from each pin's level at program start (`3122985`), which needs neither polarity.

## Crossing 66 (hand-back `ae0368b`) — the invariant watch, read

**Self-test 3/3** (`$00` benign, `$7F` planted): the traps fire and stay quiet on a static benign mailbox.
Parades: 8GB `FAILED SUITES (14)`, **Lexar `FAILED SUITES (19)` — against 4 in crossing 65 on the same
driver**; the only change is the framework's watch (`d89d78c`). Unexplained; NOT yet attributable to the
instrument (one sample each, a power cycle before each, «#167»'s environment effect unexcluded).

**What the trips show, read against the image (verified here):**
- **Most "impossible" values are words of the program image, read at UNALIGNED offsets** — `$CD640E28` at
  `$2AC`, `$4E003DC9` at `$22B3`, `$410B0041` at `$5CF8…`, `$3DDB8000` at `$5E96`, `$DC938001` at `$1E32`,
  `$F603ABD0` at `$1FF4`, `$CC14CC14` at `$1E13` (`d89d78c` binaries). The mailbox fields are long-aligned, so
  these are not image bytes copied INTO the mailbox: they are **reads through a wrong address**.
- **The observer's own state is corrupted:** trip blocks with a blank rule name, `t=3_445_886_504 ms` with
  `consistent sample 0` (a trip is only reachable after a counted sample), the ledger's `BAD TEST COUNTS: 17
  <> 26`. Cog 0 runs ONLY framework code in this loop — no driver call, no SD pin — so **the corruption reaches
  a cog that never touches the driver**. Its trips therefore cannot all be read as statements about the
  mailbox; each must be re-validated.
- **Excluded by measurement — DEBUG data overlapping the debugger's shared save buffer.** The debugger maps
  DEBUG data at `$FC000` and the one shared register save buffer at `$FEA00` (`Spin2_debugger.spin2:7-10`):
  10,752 bytes of room. The DEBUG-data length word (at `DEBUGGER_END = $B74` in every `-d` image) is at most
  7,101 B (c65) / 7,520 B (c66) across all 30 suites; the watch added 419 B to each. No overlap.
- **Excluded by reading — concurrent `start()` in multicog:** the driver is started once, sequentially
  (`SD_RT_multicog_tests.spin2:245`), before workers call `start()`, so the singleton check holds.
- **Events whose shape matches earlier evidence** (to be re-read with the above caveat): Lexar multicog
  `WORKER STOPPED` at `phase=dispatch arg=30`, caller cog 4, seq 25, 1 ms after the stress workers launched
  — the same signature as crossing 65's K1; 8GB read_write `PHANTOM` at `phase=dispatch arg=10` with
  `echo=136` vs `seq=137`; Lexar multiblock #6 content corruption (bytes 32,177+ read `$00`).

## `DEBUG_COGS` — how our suites configure the debug interrupt (Stephen's question, 2026-10-06)

P2KB `p2kbSpin2SpecialConfigurationSymbols`: `DEBUG_COGS` is the top-level, per-cog debug INTERRUPT enable
(not only an output filter); an enabled cog takes the highest-priority interrupt at every COGINIT with the
register save/restore it implies; default `%1111_1111`; applied by `HUBSET` with its lock bit (fixed until
reset; debugger `_hubset_ long $2003_00FF`, `Spin2_debugger.spin2:172`); `DEBUG_MASK = 0` in a child does
not remove its cog.

⛔ **CORRECTED 2026-10-06 — the first version of this section was WRONG.** It said two suites restrict
`DEBUG_COGS`. Both `DEBUG_COGS = %0000_0011` lines are inside `#ifdef` arms — `MC_NO_WORKER_DEBUG`
(`SD_RT_multicog_tests.spin2:40`) and `MT_NO_WORKER_DEBUG` (`SD_RT_mount_tests.spin2:14`) — that no harness
run defines, and the logs prove the default was in force: the 8GB multicog run prints `Cog2 INIT` (the
driver's worker) and `Cog3`/`Cog4 INIT` (the test workers), which only debug-enabled cogs print
(`SD_RT_multicog_tests_261005-151713.log:40`, `:65-66`). **Every suite, as run, has all eight cogs
debug-enabled**: the driver's worker and every launched cog take a debug interrupt at each COGINIT and contend
for `LOCK[15]`. The conclusion drawn from the wrong reading — "multicog's STOPPED worker occurred with no
debug interrupt on the worker" — is WITHDRAWN. Error source: the `#ifdef` above the constant was not read
(shape-inventory agent caught it; verified here).

**A second fact from the same lines:** the multicog test workers start with `PTRA = $190B`, `$1B0F` — their
stacks are at **unaligned hub addresses** (`WORKER_STACKS` at image offset `$83`, hub base `$1888`), so these
cogs run Spin2 on a misaligned stack. Aligned-stack suites (cogcwd, stress) fail too, so this is not the
common cause, but it is live in the failing runs.

## ⭐ S4b's trigger is identified by its shape: a write to `pb_cmd` that no caller made

Neither the interpreter nor the debugger raises or consumes ATN (`Spin2_interpreter.spin2:930-932,
1109, 1125` are the user bytecodes only; the debugger has none), so the only ATN sources are the driver's two
`COGATN(1 << pb_caller)`. The R2 model (`census-2026-10-05/mbmodel.py atn|cmd`) was extended with a second
kind of single stray event:

| stray event | reachable desync shape |
|---|---|
| one stray **ATN** | `wakes > atn_sent` always — S4a's shape (stress 10-04, directory 10-05) |
| one stray **write making `pb_cmd` non-zero** | **`cmd_at_wake 0`, `wakes == atn_sent`, echo `seq−1`, caller ok — S4b's exact shape, with ONE caller**; with two callers also the wrong-cog CWD write (S9) |

**Mechanism (the "phantom dispatch"):** with `pb_cmd` set by no caller, the worker latches it with the
previous sequence `S−1`, runs it on the **previous command's parameters still in the mailbox** (a replay),
then clears `pb_cmd` — erasing the real command the caller wrote meanwhile — and wakes that caller with the
replay's status. A replayed READ writes into a buffer its caller has already left (its stack), which is a
mechanism for the first wrong-address write with no second cog involved. **So S4a and S4b are two different
triggers, distinguished in the field by `wakes` vs `atn_sent`, and both are writes into the mailbox block
by something that does not own it.** The writer is still unnamed.

**Excluded as that writer:** the `CMD13_CAPTURE[8]`/`CMD13_CAPTURE_LEN` bytes that sit immediately below
`PB_CMD $2A18` (both writes bounded `idx < 8`, `:14125`, `:14139` — a read-only flaw remains: R1 in byte 8
makes `status := cmd13_capture[8]` read the length byte, `:14144`); `CMD12_CAPTURE` (bounded `idx < 16`,
`:14021`, `:14036`).

## The writer audit — no computed write in the driver or harness reaches the mailbox

Every computed-destination write in `micro_sd_fat32_fs.spin2`, `isp_rt_utilities.spin2` and
`isp_stack_check.spin2` was enumerated (agent; bounds spot-checked here): **none can reach `$2988-$2B88`**.
- **Nothing lies below to overrun upward:** `$2530-$2987` is the driver image's header and method table;
  the test objects' DAT ends at `$17B7`.
- Every FAT-cell write is `@fat_buf + (… & SECTOR_OFFSET_MASK)` (`:9793-9834`, `:10095`, `:10526-10549`): a
  garbage cluster number yields a wrong SECTOR, never a wrong hub address. Every directory-entry write is
  `@dir_buf + (32-aligned & MASK)`. `cog_dir_sec[pb_caller]` and `last_error[COGID()]` sit ABOVE the mailbox.
- **Streamer overrun EXCLUDED:** the transfer count is the constant `SECTOR_SIZE * 8` at all four sites
  (`:12020`, `:12417`, `:12981`, `:13455`); `WRFAST/RDFAST #0` (max block count) leaves the count as the only
  limit, and it is fixed. (The pin is shifted into the mode word, `_miso << 17` — only an out-of-range pin
  value could alter the mode, which presupposes earlier corruption.)
- **Remaining writers, by elimination:** a caller handing the driver a bad pointer or length (the raw paths
  `readSectorRaw`/`readSectorsRaw`/`writeSectorsRaw` and `readHandle` write `count`/`512` bytes to a caller
  pointer the driver cannot bound — `:6312`, `:12389`, `:13352`, `:7774`); or something beneath the
  software.

**The test-side pointer audit (agent, all ~340 call sites in 27 suites):** every destination buffer a test
hands the driver is in DAT or VAR and at least as large as the bytes the driver writes into it; the only
method-local destinations (file_ops `runTests`, `debugGetReadSectorDiag*`) are bounded single-LONG writes on
a 1,024-long suite stack. **Test-side writer EXCLUDED.** Two harness defects recorded (timeout path only, not
the writer): a timed-out worker is left running while its replacement reuses the same stack and buffer
(multicog `:737-780`, stress `:742-765`, cogcwd `:656-686`); async `cogstop`s a helper that may still be
inside `send_command` (`SD_RT_async_tests.spin2:489`, `:589`, `:657`).

**The embedded interpreter — EXCLUDED.** pnut-ts assembles Parallax's `Spin2_interpreter.spin2` (v55) to
6,280 bytes = `$1888`, exactly the programs' hub base. Byte-compared with the first 6,280 bytes of the
`05f0e66` crc_validation and multicog images (non-debug builds): **23 bytes differ, all compiler-patched
per-program fields** — `PBASE_INIT`/`VBASE_INIT`/`DBASE_INIT`/`VAR_LONGS`/`CLKMODE_HUB`/`CLKFREQ_HUB`
(`$30-$47`) and `_DEBUGNOP1-3` (`$F78-$F83`). The interpreter every cog runs is Parallax v55, unmodified.

**Where elimination leaves the writer:** every software writer that can be read — driver, harness, stack
checker, all 27 suites, interpreter, debugger — has been read and excluded. What has NOT been verified is
(a) **pnut-ts's code generation for our program** (the bytecode after `$1888`) — the toolchain produced a
miscompile once already (E1), and no second, independent compiler output has been compared; and (b) the
**silicon and environment** — the parked «#167» established a chip-wide degradation that a power cycle
clears. In c65 the Lexar's failures are late (suites 14, 24, 25, 27 of 29, after 13 straight greens); the
8GB's begin at error_injection but are interleaved with greens (fatchain, volume, fifo, timestamp pass
after it) — so "accumulates over the run" fits the Lexar and only loosely the 8GB. «#167» recorded "one good
run per power cycle; accumulation gates whether".

**(a) staged 2026-10-06:** `DOCs/REF-NO-COMMIT/pnut-v55/multicog-05f0e66/` holds the four sources of
`SD_RT_multicog_tests` at `05f0e66` (md5-verified against the tree), flat, for Stephen to compile by hand in
PNut v55 with DEBUG. pnut-ts reference: 59,046 B, md5 `b3ce1794…` — identical to the harness's `-I`-path
build. **RESULT 2026-10-06: IDENTICAL.** Stephen compiled the PNut-compatible copy
(`multicog-05f0e66-pnut/`, the three `exportdef`s converted to driver `#define`s — proven byte-exact under
pnut-ts, and its negative control without them fails to compile) by hand in PNut v55 with DEBUG:
`SD_RT_multicog_tests.bin.GOLD` is 59,046 B, md5 `b3ce179448cf30f93b849bdade189832`, **0 differing bytes**
from pnut-ts v1.55.8's output. **(a) pnut-ts code generation — EXCLUDED** for the suite whose failures carry
the STOPPED worker, the wedge and the corrupt mailbox. The binary the bench ran is the binary Parallax's
own compiler produces.

**State of elimination after (a):** every software layer that can be read or rebuilt has been checked and
excluded — driver, harness, stack checker, all 27 suites' pointers, the debugger, the interpreter (byte-exact
v55) and the compiler (byte-exact PNut v55). What remains for the wrong-address family is (b), the silicon
and environment, or a reading gap in the audits above.

**New defect found on the way (D1, latent, user-affecting — not a cause of any logged row):** `setDate()`
(`:2609-2632`) runs on the CALLER's cog and writes `FIELD[fld_yr…fld_sec][0]`; those field pointers are
DAT `0` until the worker executes `:6160-6165`. A `setDate()` before the worker has started writes into
**hub `$0`, the Spin2 interpreter that every later `cogspin` loads**. No logged run exercises it — only
`timestamp` and `volume` call `setDate()`, both after `mount()` — so it explains no row; it is recorded for
the punch list.

## ⭐ E1 explained — one mechanism, many rows

The E1 miscompile (Partition 0) did not just "drive MISO". `pinlow(-1)` is a **pin field: base 63 plus 31,
wrapping across P32..P63** (`PNUT-TS-CONSTANT-FOLD-GT-2026-09-12.md` §*What it did*): cog 0 drove **all of
P32-P63** low, then **`pintoggle(-1)` every 250 ms** for the whole suite — the SD socket's MISO/MOSI/CS/SCK
(P58-P61), the debugger's **TX (P62)** and its **frequency repository (P63)**. Rows this accounts for, in E1
only:

| row | how |
|---|---|
| S11 mount-era failures | the card's CS/SCK/MOSI toggled under the worker |
| S6 (E1) write_integrity 09-12/13 content | the same, during the file round trips |
| S3c (E1, 35 logs), S8 (E1) | P62 (TX) driven and toggled: output cut, spliced, garbled |
| **S17 (E1, 8 of 10 drips)** | P63 driven: the repository is destroyed, every later message's bit period is derived from garbage |
| S4b (E1, dirhandle) | **NOT accounted** — a pin cannot change a hub value; stays OPEN |
| S3 (E1) storms (error_injection 09-12, seek 08-29) | **NOT accounted** — a pin cannot COGINIT a cog; stays OPEN |

**Proof available on the bench (later, with the rest):** an E1-built binary run with a logic analyser on P62/
P63 shows the 250 ms toggle; the same source at v1.55.8 does not. The listing difference (`A0`/`A1` at the
guard) is already recorded.

**S17 has THREE populations, and the earliest is NOT explained by E1** (corrected 2026-10-06): (i) the
original sightings recorded in «#167» on 2026-08-31/09-01 — **before** the P32-P63 pin-field toggle existed
(it arrived with the heartbeat disable on 09-04; the earlier P57 heartbeat, `62871fe`, was held by the bench
and never run); (ii) the 8 drips of 09-12, explained by the pin-field toggle destroying P63; (iii) the 2 E2
drips of 10-05 below. «#167» is not a separate investigation — it is population (i) of this row, and its
recorded facts are evidence here: a power cycle restores normal operation with no code change; one good run
per power cycle; the chip keeps emitting (one character per ~98.16 s, 98.158-98.175 s over 11 intervals,
two unrelated cogs) and a cog making no driver calls slows identically, so it is the shared debug output,
not one cog; time-to-collapse not monotonic (32 s, 78 s, 2 s); the driver never calls `clkset`/`hubset`.
Population (i) stays OPEN. The P63 mechanism read today (the debugger re-derives its baud from P63 on every
message, `Spin2_debugger.spin2:327`, `:338-350`, `:394-395`) is the place to look: anything that disturbs
P63's repository slows every cog's output identically.

**E2 drips (S17, 2 logs: subdir_ops and dirhandle, 8GB, 10-05)** occur inside the 15-suite run where hub
corruption is rampant — consequence of the open wrong-address family until shown otherwise.

## Sorting pass (agent, spot-checked here) — N1, S4c, S7

**N1 — CLOSED as NOT-A-SYMPTOM, except one.** crc_validation #2 (`:287`, expects `-4` and `after > before`),
crc_validation #18 (`:772`, expects `-3`), raw_sector #6-#10/#13 (`verifyPattern` prints `-> pass` at `:545`
and `recordPass` prints it again, `isp_rt_utilities.spin2:381`), multicog #6 (pre-`548cf0e` rendering of
TRUE as `4_294_967_295`; every row ≤ 09-01), multicog #13 `ROSTER … 4_294_967_295` (`-1 = already reaped`,
self-describing) — each shown passing in ≥2 logs. **cogcwd #5 `unmount() returned -7` is a REAL failure**
(printed only when `status < 0`, `SD_RT_cogcwd_tests.spin2:218-220`; suite 3/2 in all 4 logs) → moved to S9.

**S4c — CLOSED as NOT-A-SYMPTOM.** #33 passes in every log (`desync count: 0`); the DESYNC line is the
deliberate skew armed at `SD_RT_guard_limb_tests.spin2:527-528` after #33's check, before #34's header —
the census attached it by position. Same line in all 9 logs (`cmd 40 … seq 51 echo 50`), as #35 asserts.

**S7 — 75 silent logs (35 E1, 40 E2), sorted:** S1 ×2 (both 10-05) · S2 ×5 · S3 storm/reload/flood ×8 ·
array-style flood ×4 · suite silent with worker idle and observer alive ×4 (NEW-A) · harness download abort
×2 (NEW-B, harness) · cut by a 20 s timeout while progressing ×1 (NEW-C, harness) · observer dead after t=0
×3 (NEW-D) · **46 "stream stops within one observer tick"** (S3c) — the whole port goes quiet together, so
whether the worker or the observer died first is not decidable from these logs. Per-log table:
`census-2026-10-05/s7.md`.

**New rows from the sort:**

| ID | family | evidence | status |
|---|---|---|---|
| **S17** | **The drip** — in 10 S3c logs a single `0` arrives every **98.15-98.17 s**, mid-way through a debug record's decimal field; 19 of the 46 S3c logs end inside a decimal field | logs 3-6, 8, 12-14, 69, 71 of `s7.md` | OPEN — **this is the phenomenon parked as «#167»**, now inside the ledger. The interval is recorded as measured; the 2³⁵-clock reading Stephen rejected as numerology is NOT adopted. It is DEBUG OUTPUT that drips — M8 |
| **S4b (widened)** | single-caller `echo = sent−1` also in **E1**: dirhandle 09-12 (`…191817.log:34`, cmd 12 seq 3, no TEST_HOOKS), stress 10-04 (`…183320.log:36-37`, cog 1) | verified here | OPEN — predates every recent change |
| **S18** | **Death follows a cog launch** — every failing stress log, multicog #5/#8/#10 and cogcwd #3/#4 go silent at or just after a worker cog's `INIT` | verified for stress: failing runs stop after `Cog3 INIT`; **passing runs launch `Cog3` too and continue** | a CONSTRAINT any cause must meet (launch precedes death; launch does not always cause it), not a cause |
| **S8 (widened)** | empty test titles (`* Test #15: `, `* Test #5: `) — a literal read as empty | logs 44, 49 | OPEN, joins S5's wrong-address shape |
| **S19** | `clkfreq=0 clkmode=$0000_0000` on every 09-22 observer line | logs 36-37 | EXPLAINED — the observer read CLKFREQ/CLKMODE from the wrong hub longs; fixed by `ec269a8` (task 196), 350 MHz from 10-02 on |

## Research queue (container-side; no source changes, no bench)

1. **N1** — show each by-design line from the test source, and remove it from the symptom set.
2. **S7** — sort every silent log into S1/S2/S3 or a new family.
3. **S4c** — read guard_limb #33's precondition and the first desync in each of its six logs.
4. **S12/S13/S16** — match each to its commits; does it recur at `05f0e66`?
5. **§C1's open fact** — how the Spin2 interpreter fetches bytecode and what an inline block must leave the
   FIFO in; P2KB `p2kbPasm2Rdfast`/`Wrfast`, the Spin2 v55 inline section.
6. **R2** — model M1-M3 with two callers and a stray ATN; confirm or kill S4a's and S9's candidates; show
   S4b unreachable under the protocol.
7. **R4** — map S5's corrupted values to addresses in the `05f0e66` listing.
8. **R6** — the harness's cog lifecycle, every suite (§C2's extent).

## Revision history

- 2026-10-05 — created from the census; 16 families + N1.
