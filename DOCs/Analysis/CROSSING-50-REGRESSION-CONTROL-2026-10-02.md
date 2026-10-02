# Crossing 50's regression: what it is not, and the control that decides what it is

**Task:** «#208» (plan §10). **Date:** 2026-10-02, container-side, no bench time. **Purpose:** the committed analysis
`doctrine-overlay` D4 requires before the next crossing is flipped. It replaces crossing 51 as committed at `cdb62da`,
which is not flipped.

## 1 · The question

Crossing 50 ran build `6cc9a61`, which added the worker-phase instrument. 10 of 15 runs died early: every multicog
arm, stress at its first command, raw_sector mid-line, async, and error_injection at a test with an empty name. In 9 of
those 10 the observer never ticked again after t=0. Crossing 49 ran build `72eab45`. There, multicog reached test #10
and wedged («#208»), and the observer ticked every 5 s through the wedge. **Is the instrument the cause, and if so
which part of it?**

## 2 · What was ruled out here, by measurement

Every build below was compiled with the harness's flags (`pnut-ts -d -I ../ -I ../UTILS/ -I ../DEMO/ -I .`, v1.55.8)
from a `git archive` copy, and compared by md5.

| claim | measurement | result |
|---|---|---|
| The `-D` arms reach the compiler | multicog plain, `SD_NO_PHASE_WRITES`, `OBS_NO_PHASE_LINE`, both; stress plain and both | **six distinct binaries** |
| Only the instrument changed between the two builds | `git log 72eab45..6cc9a61 -- src` gives a docs commit, a style pass, a rename, and the instrument. The one control-flow diff (`return` → `#else`) is inside `#ifdef MC_ARM_WORKER_TIMEOUT` and is equivalent. | **`53ba360` (the instrument's parent) is byte-identical to `72eab45`**: multicog `2e0844e46652`, stress `5598e6d2c0e4` |
| The 16 KB debug-data cap | `-d` build minus non-`-d` build, ten suites, both SHAs | **7,206 to 11,157 bytes**, all well under the 13,332 bytes this project has measured as running (`tools/check_debug_cap.sh`). Dying and clean suites overlap: multicog 8,633, async 7,859 and error_injection 7,636 died; crc_validation 8,055 and seek 7,560 were clean. *Ruled out.* (The plan's "raw_sector ~16.3 KB" was a wrong figure; the conclusion it supported stands.) |
| «#167»'s "one good run per power cycle" | crossing 50 run 1a was the first program after the 04:33Z cycle and died at test #5 | *Not the explanation.* |

## 3 · Why crossing 51 as committed could not answer it

1. **No control.** Crossing 51 compares four arms of `181df06` with each other and has no arm equal to what crossing
   49 ran. If arm 4 (both halves off) died, it concluded "the DAT layout shift alone". But the rig also changed
   between the two crossings: an overnight gap, and the Lexar's identify line went from `Class 10, U3, V30, SPI 25
   MHz` to `Class 7, U0, V0, SPI 0 MHz` after crossing 49's hung run. The crossing could not separate the two.
2. **Arm 4 is not "layout only".** With both halves off, multicog is 54,269 bytes against crossing 49's 53,616:
   **+653 bytes** of instrument still compiled in. That is the five DAT longs (declared outside any `#ifdef`), the
   counter-address stores in `mailboxWatchPtr()`, and the observer's `reportWorkerPhase`/`phaseName`/`phaseArgName`
   with their strings. `OBS_NO_PHASE_LINE` removes the call only, which is 4 bytes.
3. **Pass/fail readings on a suite that did not pass on the control build.** Crossing 49 wedged multicog at test #10
   twice on `72eab45`. An innocent arm would reproduce that wedge, be scored "dies", and the bisect would blame the
   wrong thing. **The readings have to be SHAPES:**
   - **S50**, crossing 50's shape: dies at test #2-#5, and the observer prints no tick after t=0.
   - **S49**, crossing 49's shape: reaches test #10 (wedges there or passes), and the observer keeps ticking.

## 4 · The control: `-D NO_PHASE_INSTRUMENT`

One symbol, visible to every object because it comes from `-D`, removes the instrument whole:
- the driver's writes (it implies `SD_NO_PHASE_WRITES`);
- the five watch longs;
- the counter-address stores;
- the observer's line and its three methods.

**Verified by md5 against the pre-instrument build:**

| build | `-D NO_PHASE_INSTRUMENT` | pre-instrument | |
|---|---|---|---|
| multicog | `2e0844e46652` | `72eab45` `2e0844e46652` | identical |
| stress | `5598e6d2c0e4` | `72eab45` `5598e6d2c0e4` | identical |
| raw_sector | `e9d70e14208b` | `53ba360` `e9d70e14208b` | identical |
| multiblock | `f875a0b975cf` | `53ba360` `f875a0b975cf` | identical |
| async | `ab3b25a74398` | `53ba360` `ab3b25a74398` | identical |
| multicog `-D MC_ARM_STACK_OVERRUN` | `def2ab488b74` | `53ba360` `def2ab488b74` | identical |
| multicog `-D MC_ARM_WORKER_TIMEOUT` | `7f99a4c64530` | `53ba360` `7f99a4c64530` | identical |

**The gate is invisible when it is off.** The plain build and arms 2 and 4 are byte-identical to `181df06`: multicog
`547a05661005` / `a757a02edf0e` / `2a009524e834`, stress plain `dde362630389`, stress both-off `c77d5ca903ae`.

## 5 · The reading the control makes possible

| arm 0 (control) | arm 1 (instrument) | means |
|---|---|---|
| **S50** | S50 | **The rig or card changed.** The instrument is cleared, the bisect is not run, and the card/board state becomes the subject. |
| S49 | **S50** | **The instrument is the cause.** The bisect arms (both off, writes off, line off) name which part. |
| S49 | S49 | Crossing 50 is not reproduced. The phase series at the S49 wedge is read straight from arm 1, which is what the instrument was built for. |

## 6 · The wedge path, read again (no measurement)

`do_open_read` (`src/micro_sd_fat32_fs.spin2` `PRI do_open_read`) has no loop of its own. `searchDirectory` is bounded
per call:
- **its scan ends** on a match, on an empty entry, or on `readNextSector` going negative;
- **end of chain is not a hang**: `readNextSector` serves a zeroed `dir_buf` (`END_OF_CHAIN`), so the next entry's
  first byte is `$00` and the scan ends;
- **cluster hops are capped** per path component (`n_chain_hops` against `maxChainClusters()`, `E_BAD_CHAIN`).

So a 55 s stay inside `CMD_OPEN_READ` means one of two things. Either **the worker stopped executing**, or **the worker
answered and the caller never woke**. Crossing 49's evidence cannot tell them apart: `MAILBOX AT TIMEOUT: in-flight
cog 5 cmd 30 seq 32` is caller-stamped (`mb_inflight_*`), and the worker's side (`mb_seq_echo`, `mb_worker_seq`,
`mb_atn_sent`, `mb_done_ms`) has **no getter**. Reading cannot settle it, and that is what the phase instrument was
for. If §5 clears the instrument, it reads the answer. If §5 indicts it, the smallest discriminator that does not
move the driver's layout is the next design question, and it waits on that reading.

## 7 · Sequencing consequence

The held «#209» patch (`.claude/held/209-phase2-on-6cc9a61.patch`) changes the driver image in every build that has
debug turned on:
- two DAT longs;
- an unconditional `TESTP` in the streamer teardown;
- the CRC drain on expiry.

If it landed before the control ran, the control would stop being byte-identical to crossing 49. **It lands after the
visit's hand-back, and its bench verification rides the visit that verifies «#208»'s fix.** That visit is needed
anyway, so this adds none. error_injection's two "streamer expiry" groups also wait for it: they use the short-clock
hook, which cannot cause an expiry (plan §11). Run now, they would score «#198»'s edge case on a mislabelled test.

## Revision history

- 2026-10-02: created.
