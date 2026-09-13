# Back to a working regression — what fails once mount works

**2026-09-13 · container-side · follows `MOUNT-ROOT-CAUSE-2026-09-12.md`, whose §13 cause is fixed and confirmed**

Stephen, 2026-09-12: *"We had a working regression before all of this happened, so we're on the hunt here.
We have to get back to working regression."*

---

## 1 · The baseline and the gap

| sweep | source | result |
|---|---|---|
| `tools/logs/sweep_260903-140711.txt` | `8c8b30d` (2026-09-03), the last green-era sweep | **508 pass / 8 fail**; every suite below that fails today passed or ran |
| crossing 44, `tools/logs/sweep_crossing44.txt` | `4bead7f` (heartbeat removed, pin fixes, D-a/D-b/D-c) | **275 pass / 2 fail; 13 suites pass, 16 fail. No suite fails at `mount()`** |

Between them sit **23 driver commits** and **7 test-utility commits**. The heartbeat's mount failure hid every
one of them from 2026-09-04 to 2026-09-12, so none has run past mount on silicon until now.

## 2 · The symptom set — crossing 44 (run notes SESSION 150 CROSSING 44, `ed968e0`), gathered before any theory

| shape | suites | what was measured |
|---|---|---|
| **A · 98 s stall** | crc_diag, crc_validation, fatchain, multihandle, seek, defrag | a numeric field cut off mid-line, one `0` arriving 98.155-98.173 s later (`MOUNT-ROOT-CAUSE` §14) |
| **B · silence, observer too** | file_ops, read_write, dirhandle, multicog, stress | output stops and cog 0's observer stops with it |
| **C · cog 1 silent, observer keeps printing `idle`** | volume, write_integrity | write_integrity first: **seven content failures** `VERDICT: OTHER … Value: 3 (expected 0)` |
| **D · collapse** | error_injection | after test #13 sat ~20 s in `freeSpace()`: cog `INIT` lines with garbage addresses, 424 control bytes |
| **E · completed but wrong** | error_handling (19 ≠ 18), cogcwd (setup writes FILE_A/FILE_B failed), **recovery_tests green with 0 tests** | |

**Anomalies with a specific shape** (each read from the log, not decoded):
- `dirhandle`: four `MAILBOX DESYNC` lines, **each echo exactly one behind** — the first on the command
  immediately after a 10.4 s `freeSpace()`.
- `multicog`: reap roster `0 4 5` for workers launched on cogs 3, 4, 5.
- `file_ops` #22: `[exec=4 decl=1]`.
- error_injection's and the stalls' printed values contain `~` and `0_000_…` where numbers belong.

⛔ **No candidate list is built from this yet.** Most shapes show *values that are wrong* — echoes, rosters,
counts, printed numbers — which is where the one concrete driver-side signal (the desync) points.

## 3 · The lead — a second wake after a long command

`dirhandle_tests_260912-191817.log:40-41`:

```
19:16:28.915  Free Space: sd.freeSpace() = 122_134_336 sectors      <- cmd 15, seq 2, ~10.4 s, echo matched
19:16:28.917  [send_command] MAILBOX DESYNC: cmd 12 cog 1 sent seq 3 got echo 2
```

Command 15's own echo matched, so its caller woke **after** the worker finished. Command 12's caller woke at
once with command 15's echo, and every later command stayed one behind. So **a second attention request was
already latched for cog 1** when command 12's `WAITATN()` began.

**What the source rules out (read 2026-09-13):**
- ⛔ **REFUTED — "send_command's wait was bounded and gave up during the long command."** `send_command` waits
  with a bare, unbounded `WAITATN()`; commit `6ec5949` bounded the streamer's `WAITXFI`, not the caller.
- The only `COGATN` senders in the driver and test utilities are the worker's two (mode rejection, normal
  completion); the only drains are async's (`getResult`/`cancelAsync`), and dirhandle makes no async calls.

**Two readings remain, and reading cannot separate them:** the worker issued **two** wakes for one command,
or something **other** than the worker issued one.

## 4 · The instrument — wake accounting (observe only, failure path)

Under `SD_INCLUDE_MAILBOX_CHECK` (which every suite already exports):
- the worker counts every `COGATN` it issues (`mb_atn_sent`) and stamps `mb_done_ms` at each;
- `send_command` captures `pb_cmd` and `GETMS()` the instant `WAITATN()` returns and counts the wake (`mb_wakes`);
- **on a desync only**, it prints `DESYNC DETAIL: pb_cmd_at_wake · atn_sent · wakes · ms_since_done`.

Nothing is drained, retried or re-waited — that would be a workaround that hides the second wake.

**Pre-registered readings, for the dirhandle desync:**

| reading | means |
|---|---|
| `pb_cmd_at_wake` = the command's own opcode | the caller woke **before** the worker finished that command — not its completion wake |
| `pb_cmd_at_wake` = 0 | the worker had finished (and cleared `pb_cmd`) when the caller woke |
| `wakes` = `atn_sent` | every wake had a worker `COGATN` behind it → **the worker woke this cog twice** |
| `wakes` > `atn_sent` | a wake came from **something other than the worker** |
| no desync at all | not reproduced this run — report plainly; the counter build itself may have moved timing |

## 5 · Provenance

Crossing 44's summary table and the dirhandle, error_injection logs read directly; `send_command`, the worker's
completion and rejection paths, and the async drains read at `4bead7f`; commit `6ec5949` read.

## 6 · Crossing 45 — the desync did not reproduce (run notes SESSION 150 CROSSING 45, `86ff8fe`)

`SD_RT_dirhandle_tests`, the first program after a power cycle (after one reformat), **passed 25/25 with no
`MAILBOX DESYNC` and no `DESYNC DETAIL`**. Its `freeSpace()` took 10.03 s, exactly the shape that preceded crossing
44's desync; structure creation then took 222 ms. The wake-accounting readings could not be evaluated.

**The bench's two anomalies are baseline behaviour, not findings.** The green `SD_RT_dirhandle_tests_260903-142944.log`
has the same 13 `[exec=N decl=1]` lines and the same test #25 result printed by `Cog0` after the suite watermark
(the framework flushes the last sub-test from `ShowTestEndCounts`, which runs on cog 0).

### 6.1 What crossing 44's run order says

Failures are **interleaved, not clustered late**: suites 1-5 pass, 6 stalls, 7 passes, 8-10 fail, 11 passes with 0
tests, 12 passes, 13-19 fail, 20-21 pass, 22 fails, 23 passes, 24-25 fail, 26 passes, 27 fails, 28 passes, 29 fails.

| | typical green-era duration | long `freeSpace()` scan early |
|---|---|---|
| passing suites (raw_sector, multiblock, v180, guard_limb, subdir_ops, fifo, async …) | 3-4 s | mostly no |
| failing suites (crc_diag, file_ops, multihandle, seek, dirhandle, fatchain, read_write, stress, volume …) | 13-46 s | mostly yes |

Every stall in crossings 42-44 followed a ~10 s FAT scan — but the scan does not fail every time: `mount_tests`
passed it in crossing 44, `dirhandle` in crossing 45. ⚠ n = 1, recorded not claimed: `mount_tests` stalled 3 of 3 on
`8771442` (once as the first program after a cycle) and passed as the first suite on `4bead7f`.

### 6.2 Crossing 46 — suite-specific or position-dependent?

Power cycle, then the **16 failing suites run one at a time, each after a reformat, in the REVERSE of crossing 44's
order**. Pre-registered:

| reading | means |
|---|---|
| the same suites fail as in crossing 44, wherever they now run | suite-specific defects — each gets its own root cause |
| failures follow POSITION (late runs fail, early runs pass) regardless of suite | accumulation since the power cycle — «#167»'s territory (its re-entry condition is already met) |
| everything passes | the suites that ran between them in the sweep matter, or the failures are rate-limited |
| a suite fails differently than in crossing 44 | report both; neither reading is claimed |

## 7 · Crossing 46 — not the suites, not the position (run notes SESSION 150 CROSSING 46, `5f44c36`)

Power cycle, then the 16 crossing-44 failures one at a time after a reformat, reverse order, source `dca12da`:
**5 pass** (defrag, fatchain, read_write, file_ops, crc_validation) · **2 complete with failures** (write_integrity 7/6,
recovery 8/1) · **9 stall or go silent** (stress, cogcwd, multicog, dirhandle, volume, seek, multihandle, error_injection,
crc_diag). By position: 1 P · 2-8 F · 9 P · 10 C · 11 P · 12 P · 13 C · 14 P · 15-16 F.

**Pre-registered row that fired: "a suite fails differently than in crossing 44" — for all 11 that did not pass.**
Neither suite identity nor position predicts the result. ⭐ **The same `dirhandle` binary (md5 `0a3880e4`) passed 25/25
first after a cycle in crossing 45 and went silent right after mount as the fifth program here.** The failure is
non-deterministic at the binary level.

### 7.1 Worker stack — measured, and not the cause on these numbers

Every suite that completes prints `* STACK WATERMARK`. Shipping stack is 192 longs; the green 09-03 sweep was a
`--stack-report` build (512).

| suite | 09-03 green (of 512) | crossings 44/46 (of 192) |
|---|---|---|
| mount · recovery · cogcwd | 135 | 136 |
| error_handling · subdir_ops · file_ops | 135 | 143 |
| defrag · fatchain | 138 | 147 · 144 |
| write_integrity | 135 | 147 |
| **crc_validation** | **153** (08-31, certifying sweep) | **166** |

Worker depth has grown **8-13 longs** since the green sweep. The suites that stall read 135-138 at green, so on the same
growth they would sit near 145-150 — about 45 longs short of an overflow, and `dirhandle` stalled on mount's 136-long
path. ⛔ **Not named as the cause.** ⚠ **But a real finding on its own:** 166 + 32 = 198 > 192, so the shipping
`STACK_SIZE` is below its own headroom rule (punch list). The guard between `cog_stack` and the pin variables reports only
through a masked `DEBUG[CH_API]` or `E_STACK_OVERFLOW`, which a hung caller never reaches — recorded as a gap, not a lead.

### 7.2 The green references were not all green

At `8c8b30d` (`sweep_260903-140711.txt`, same card `$0000_0F14`) four of the eleven already failed: **recovery 6/1,
write_integrity 9/4, cogcwd 3/2, stress 0/0 in 121 s**. Only seven are true regressions — **crc_diag 19/0,
error_injection 39/0, multihandle 22/0, seek 38/0, volume 38/0, dirhandle 25/0, multicog 16/0**.

### 7.3 Crossing 47 — our commits, or the rig?

Every variable that is NOT our source has moved or may have since 09-03: compiler build (v1.55.5 dated 2026-08-30; the
green sweep's version was not logged), bench environment, host terminal, card wear, and «#167»'s 98 s signature, which
was first seen on 2026-09-01 — before the green sweep. `8c8b30d` has no heartbeat, no pin code in the test framework,
and no negative-operand constant `>`/`>=` (checked 2026-09-13); three of its suites compile clean on v1.55.5 today.

**Design:** power cycle, then the 11 suites, each run as an **A/B pair** — A = `8c8b30d` extracted with `git archive`,
B = `dca12da` — **both `--stack-report`** (the build the green sweep used), each after a reformat, the order within the
pair **alternating** so neither arm owns the early slot. Pre-registered:

| reading | means |
|---|---|
| A fails the seven regressions at a rate like B | **not our commits** — the rig, compiler, host or card moved |
| A passes the seven, B fails them | **our commits** — bisect the 23 driver + 7 framework commits (heartbeat patched out in the range) |
| A and B both pass the seven | the **measurement build rescues HEAD** — layout or stack size is implicated; ordinary vs measurement next |
| mixed within an arm | report the rates per arm; neither reading is claimed |

## 8 · Crossing 47 (partial) — the green commit fails too (run notes SESSION 150 CROSSING 47, `443cc72`)

Pairs 1-8 ran; Stephen stopped for the night before pairs 9-11 (recovery, cogcwd, stress). The seven regression pairs —
the crossing's product — are complete. Both arms `--stack-report`, same card `$0000_0F14`, PNut-TS v1.55.5, one cycle.

| pair | suite | A = green `8c8b30d` | B = `dca12da` |
|---|---|---|---|
| 1 | dirhandle | ✅ 25/25 | ✅ 25/25 |
| 2 | multicog | ✅ 16/16 | ⛔ workers reaped at #8 and #10, wedge at #13 |
| 3 | volume | ✅ 38/38 | ✅ 38/38 |
| 4 | seek | ⛔ collapse after #5 (`Cog5 INIT $FA9B_ABD5 $0000_0000 load` + binary) | ⛔ 98 s stall at #8 |
| 5 | multihandle | ⛔ silence at #6, 66 ms after the scan line | ⛔ silence after #5, 67 ms after the scan line |
| 6 | error_injection | ⛔ silence at #38, ~141 s | ⛔ silence after #35, ~141 s |
| 7 | crc_diag | ✅ 19/19 | ✅ 19/19 |
| 8 | write_integrity (already failing) | ✅ 13/13 | ⚠ 9/4 (#8-#11) |

**Tally over the seven: A 4 pass / 3 stall · B 3 pass / 4 stall. Pre-registered row fired: "A fails the seven at a rate
like B".**

### 8.1 What is now established

1. ⭐ **The post-mount-fix failures are NOT caused by the 23 driver + 7 framework commits since 09-03.** Source that passed
   all seven on 09-03 stalls three of them today, with the same shapes — including a collapse into a garbage-address cog
   `INIT`, which is memory or stream corruption in code that predates every change under suspicion. **A bisect would
   have been wasted bench time and is struck.**
2. **Something outside the source has moved since the 09-03 sweep** — or that sweep was a good draw from a rig that was
   already marginal. «#167»'s 98 s signature was first seen 2026-09-01, before it; the rule it left behind was *only the
   first run after a cycle is trustworthy*.
3. **The failures are non-deterministic per run** (crossings 45-47): one binary passes and fails; pairs 5 and 6 fail at
   nearly the same point in both arms, so the failure point tracks the SUITE's activity, not the build.
4. **The long `freeSpace()` scan is still the strongest co-occurrence** — pair 5 in both arms goes silent 66-67 ms after it.
   It does not cover multicog (no scan) or pair 6's late silence.
5. **Stack exonerated for these stalls** (§7.1) — the measurement build (512 longs) stalls just as the shipping build does.

### 8.2 Not claimed

- `write_integrity` A 13/13 vs B 9/4 — n = 1, and A's own 09-03 sweep scored 9/4. Recorded, not a lead.
- Which non-source variable moved. The candidates the record allows, none yet discriminated: **the card** (`$0000_0F14`,
  reformatted ~50 times since 2026-09-12), **the board** (the «#167» state), **the host link** (PNut-Term-TS v1.0.5 on both
  dates; the terminal's decode of a corrupted stream is not separable from the P2's emit on these logs), **the compiler**
  (v1.55.5 on both dates as far as recorded; the 09-03 build was not logged).

### 8.3 Next — short, one variable at a time (Stephen, 2026-09-13: *"we need shorter bench runs"*)

The cheapest discriminator is **the card**, and it is also on the plan's path: gate 1 must pass on the red Lexar A1 64GB and
the Gigastone 8GB. A crossing of **one card swap and the three suites that failed in BOTH arms** (seek, multihandle,
error_injection; ~70 s of suites + reformats, ≤ 15 min board time with `-t` capped near 3× green) answers *card or not*.
