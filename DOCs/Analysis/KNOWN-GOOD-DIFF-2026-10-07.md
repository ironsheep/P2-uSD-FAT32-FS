# Known-good diff — what changed since v1.7.0, and when the failures appeared

**Task:** «#208», «#205». **Date:** 2026-10-07. **Why this exists:** Stephen, 2026-10-07 — *"This driver was rock
stable, and the purpose of this effort was to add instrumentation so we could analyze the transactions and timing
of the transactions on the SPI bus … This effort has somehow resulted in causing this problem … Is there any
relationship between the two efforts? Yes."* The hunt is anchored on the last certified state (v1.7.0, tag
`v1.7.0` = `450b057`, 2026-08-14) and on the diff since. This is the CHEAP pass (Stephen: option 3's dated table
first, then the known-good swap, then all of option 3). The full classification of the diff is still owed.

**Scale:** the driver is 9,741 lines at v1.7.0 and ~15,700 now; `diff` reports ~8,400 changed lines over 141
commits.

## 1 · The changes that sit in the timed path or change the test architecture

| change | commit | date | where it runs | motivated by |
|---|---|---|---|---|
| Read phase pad `align_delay = hp` → `hp + ALIGN_OFFSET_DEFAULT` (+5) | `0c6de31` | 08-26 | every streamer read burst | socket characterization 08-17 |
| Write path WYPIN fix, hp=5 write cliff fix | `61c4811`, `30be195` | 08-25/26 | every write burst | phase sweeps |
| Thirteen diagnostic captures moved out of the read window | `16a5248` | 08-27 | read burst | capture vehicle |
| **Observer harness**: suites run on a launched cog; cog 0 watches | `eee9d93` | 08-30 | every suite | "the tests now run somewhere we can watch them" |
| Mailbox sequence stamp/check (`SD_INCLUDE_MAILBOX_CHECK`) | `548cf0e` | 09-02 | `send_command` and worker dispatch, hub writes | desync hunt |
| `WAITXFI` → bounded `POLLXFI` loop + `XSTOP` teardown | `6ec5949` | 09-04 | every burst (6 sites) | capture vehicle wedges |
| Clock state applied by the worker (`CMD_APPLY_CLOCK_STATE`) | `4bead7f` | 09-13 | speed changes | bus ownership |
| Streamer-captures-IN corrections | `745c19f` | 09-22 | burst sites | capture study |
| **Worker phase marks** (phase instrument) | `6cc9a61` | 09-23 | ~10 hub writes in the worker incl. every sector read | wedge hunt |
| MOSI/MISO out of smart mode and rebuilt around EVERY burst | `6fd3172` | 10-04 | every burst | half-byte slip found by capture (crossing 57) |
| Card CRC checking on by default + write retry | `b45c340` | 10-05 | every command | TD-011 |
| Observer invariant watch (continuous polling) | `d89d78c` | 10-06 | cog 0 | crossing 66 |

## 2 · When the failures appeared (compiler era E2 only — E1 ≤ 09-19 is confounded by the pnut-ts v1.55.5 fold)

| crossing | date | build | what it showed |
|---|---|---|---|
| 49 | 09-23 | `72eab45` | multicog wedge at test #10; observer ticking |
| **50** | 09-23 | `6cc9a61` (+ phase instrument) | **10 of 15 runs die early, observer silent after t=0 (S50)** |
| 52-53 | 10-02/03 | control `69d4f9c` | S50 not reproduced in 4 runs; S50 seen on the deliberate stack-overrun arm |
| 58 | 10-04 | `6fd3172` | targeted suites all green |
| 59 | 10-04 | `6fd3172` | gate 1 Lexar `FAILED SUITES (2)` |
| 61 | 10-05 | `b45c340` | 4 suites silent |
| 65 | 10-05 | `05f0e66` | Lexar 4 / 8GB 15 failing |
| 66, 68 | 10-06 | + invariant watch | Lexar 19, then 22 failing — same driver |
| 69-70 | 10-07 | + image diff | 350 MHz: cog 0 dies silently during `freeSpace()`; 250 MHz: 16 of 16 clean |

**What the table says:** the silent-observer death first appears the day the phase instrument landed (crossing
50), and every later instrument moved the failure rate or the failure point. It does not yet say whether the
cause is an instrument, a burst-path change, or their interaction.

## 2a · The full classification (option 3) — what runs PER SECTOR in `freeSpace()` today and did not at v1.7.0

From a read-only survey of every driver and harness commit `v1.7.0..HEAD` (~135 driver commits; the ~90 pure
logic/doc commits classified from titles, every timed-path commit from its diff). `do_freespace` itself is
unchanged apart from its error code; what changed is everything `readSector` does on each of its ~15,000 calls.

| # | per-sector change | commit | gate | in all failing suites? |
|---|---|---|---|---|
| P1 | **Phase marks at `readSector` entry** — `mb_phase_arg`, `mb_phase` writes + `mb_phase_marks++` RMW, on every call incl. cache hits (`:11978-11980`) | `6cc9a61` 09-23 | `SD_INCLUDE_MAILBOX_CHECK` | **yes** — read_write, directory, defrag, stress, cogcwd, multicog all export it |
| P2 | **Read phase pad `hp` → `hp+5`** (`effectiveAlignDelay`, a Spin2 call before every burst) | `a1d8b08` 08-19 | default | yes |
| P3 | **`WAITXFI` → `POLLXFI` loop** with `XSTOP` teardown; `xfi_late := 0` Spin2 statement before `ORG` | `6ec5949` 09-04 | default | yes |
| P4 | **Bounded receive in `sp_transfer_8/_32`** (`TESTP`/`DJNZ` loop, `RX_EXPIRED`) on every byte | `a9647a9` 09-05, `4bead7f` 09-13 | default | yes |
| P5 | **MOSI out of smart mode and rebuilt around every burst** — `pinclear`/`pinh` before, `pinfloat`/`WRPIN`/`WXPIN`/`pinh` after (`:12156-12157`, `:12234-12237`) | `6fd3172` 10-04 | default | yes |
| P6 | CMD17's R1 checked (`R1_FATAL_MASK`, `R1_CRC_ERROR` branches) | C2 family | default | yes |
| P7 | Per-command CRC-7 computed by a `calcCommandCRC` inline-PASM block | `0f0696f` 08-29 | default | yes |
| P8 | Card CRC enforcement on (CMD59 at init) | `b45c340` 10-05 | default | yes |
| P9 | `diag_rx_calls++` per byte, `diag_cmd_*`, `diag_crc_*` | 09-04/05 | `DEBUG`/`HEALTH` | directory, defrag; **not read_write** |
| P10 | `test_read_call_count++` and hook checks | 08-29..31 | `TEST_HOOKS` | directory, defrag; **not read_write** |

And on the other side: v1.7.0 wrote 13 `diag_*` longs INSIDE the burst window, ungated; `16a5248` moved them out
and behind `DEBUG`. Coordination calls (`COGATN`/`WAITATN`/`LOCK*`/`COGSTOP`/`cogspin`) are one-for-one the same in
the driver; what changed around them is the `MAILBOX_CHECK` stamping (`548cf0e`, `dca12da`). The harness changed
shape entirely at `eee9d93` (08-30): suites moved off cog 0 onto a launched cog, and cog 0 became the observer —
since `d89d78c` (10-06) a continuous poll with no sleep.

**What this narrows.** read_write dies without P9 and P10, so they are not necessary. Everything that runs per
sector in EVERY dying suite is P1-P8 plus the observer shape. The bisect, if crossing 72 implicates the driver,
walks P1-P8 — P1 first, because it is the only per-sector change that is an INSTRUMENT, it arrived the day the
silent-observer death first appeared (crossing 50), and `-D SD_NO_PHASE_WRITES` / `-D NO_PHASE_INSTRUMENT` already
exist to remove it.

## 2b · Mechanism × symptom audit (Stephen, 2026-10-07: *"Is it possible that any of these new mechanisms contribute
to some of those symptoms?"*)

Each new mechanism read against the ledger's families (`SYMPTOM-LEDGER-2026-10-05.md`). Four kinds of relation:
**CREATES** (the mechanism can produce the symptom by itself), **RESHAPES** (it changes what a failure LOOKS like),
**REVEALS** (the symptom is only visible because of it), **RATE** (it moves how often a failure appears, mechanism
unknown). Code read here at HEAD; "no" means read and found no path.

| mechanism | relation | symptoms | evidence |
|---|---|---|---|
| **Observer harness** (`eee9d93`, 08-30): suites on a launched cog; cog 0 prints totals and `END_SESSION` | **RESHAPES** | **S7, S2** | Any cog-0 death now reads as a *silent suite*. Crossing 70: 6 of 8 "deaths after the last test" were cog 0 dying 4-22 s earlier while the suite ran on. Before 08-30 the suite cog WAS cog 0, so this shape did not exist. S7's ~40 logs must be re-sorted by "did cog 0 keep ticking". |
| **Continuous invariant polling** (`d89d78c`, 10-06) | **RATE** | S5, S7, S8 | Lexar failing suites 4 → 19 → 22 on the same driver as the poll got busier. It only reads; how a reader raises failures is unexplained. |
| **Phase marks** (`6cc9a61`, 09-23): 2 writes + 1 RMW at every `readSector` entry; +20 B DAT shift | **RATE** (+ layout) | S7 (crossing 50's S50), S5 | The silent-observer death first appeared on this build (10/15). The observer's `phase=UNKNOWN-CODE` and garbage `arg` values in S5 are this field read back wrong. No path found by which the writes themselves corrupt anything. |
| **MAILBOX_CHECK stamping** (`548cf0e`, `dca12da`) | **REVEALS** (+ prints) | S4a, S4b, S4c; part of S8 | The desync families are DETECTIONS of this instrument; S4c's precondition reads its counter. The `DESYNC DETAIL`/`MAILBOX DESYNC` lines are its own output. Ordering checked: `mb_seq` is written before `pb_cmd` and latched after it — the stamp cannot itself produce `echo = seq−1`. |
| **Stack check in the worker dispatch** (`checkStack` every command) | **could CREATE — EXCLUDED** | S2 (worker frozen at `dispatch`) | If the end mark were ever not intact, `lockupForAnly()` would park the WORKER in `repeat` at dispatch — S2's exact shape. But it prints `^^^ STACK Overflow!` / `stopping here for Analysis` first, from a debug-enabled cog, and **0 of 9,798 logs in `tools/logs/` contain either line** (searched 2026-10-07). |
| **Read phase pad `hp+5`** (`a1d8b08`, 08-19, after certification) | **CREATES — data** | S6 (reads), CRC retries | Moves the streamer's sample instant on every sector read. Wrong bits are caught by CRC on reads; stress #3's read mismatch WITH CRC on is not explained by it. |
| **MOSI out of smart mode around every burst** (`6fd3172`, 10-04) | **CREATES — bus** / timeline | S12 fixed by it; S7 rises after it | Fixed the half-byte slip (crossing 58 all green). The first gate-1 silent suite under E2 is crossing 59, the same build. Adds 6 Spin2 pin statements per burst; MISO's smart pin is re-enabled with nothing waiting for SCK's last edge (ledger's first suspect). |
| **CRC enforcement on** (`b45c340`, 10-05) | **RATE?** | S7, S2 | Crossing 61 (first gate after it): 4 silent suites. Crossing 62: cogcwd wedged CRC-on, its CRC-off twin clean — one pair, not a measurement. Crossing 63: 6/6 green CRC-on. Open. |
| **Bounded `POLLXFI` / bounded receive** (`6ec5949`, `a9647a9`, `4bead7f`) | **CREATES — expiry paths only** | S12 | Their effects run only on expiry. **Excluded for the cog-0 deaths by measurement**: every crossing-70 death tick reads `rxTimeouts=0`, no `STREAMER TIMEOUT` line. |
| **Per-command CRC-7 PASM** (`0f0696f`) | no | — | Pure register arithmetic, own locals, no hub, no pins (`:10871-10933`). |
| **DEBUG / TEST_HOOKS captures** in `readSector` | not necessary | S14? | read_write compiles neither and dies the same way. |
| **Our image snapshot + second witness** (`2856a21`, `b9bd19f`, 10-07) | **RATE / RESHAPES** | S7 | The 350 MHz death point moved from ~250 ms (crossing 69) to mid-run (crossing 70) when the 60 KB snapshot `longmove` landed at launch. |

**No new mechanism issues `COGINIT` or `COGSTOP`, or redirects a cog's execution** — S1 (worker STOPPED) and S3
(restart storms) still need a cog running something that is not its program, and nothing in this diff supplies one
directly. Both S1 instances are in `MAILBOX_CHECK` + `STACK_CHECK` builds.

**S7 re-sorted (2026-10-07, every E2 suite log with an observer and no totals, 111 logs).** Which cog went quiet first,
by the gap between cog 0's last line and the suite cog's last line. Resolution is one observer tick (5 s), so a gap
inside ±5.5 s is ambiguous.

| verdict | logs | dates |
|---|---|---|
| **cog 0 died first** (gap > 5.5 s, suite kept printing) | **17** | **every one 10-06 or later** — read_write ×5, directory ×2, defrag ×2, error_injection ×2, multicog ×2, volume ×2, crc_diag ×2, stress ×1 |
| suite cog died first (cog 0 kept ticking > 5.5 s) | 10 | 09-22 → 10-06 |
| within one tick — ambiguous | 84 | throughout |

**The observer dying ahead of the suite has never been seen before 10-06 — the day the continuous invariant poll
(`d89d78c`) made cog 0 busy.** Before it, every resolvable silent suite was the suite cog dying with cog 0 still
watching. So the busy observer is not only raising the failure RATE (4 → 19 → 22): it has become a VICTIM in its
own right, and from 10-06 the silent-suite count mixes two different deaths.

**What the audit changes in the plan.** (1) S7 is in large part an artifact of the harness shape, and every S7 log
has to be re-read for "did cog 0 keep ticking". (2) S4 is a detector's output, not evidence of a new fault. (3) The one
mechanism that could create S2 by itself — the worker's `checkStack` lockup — is excluded by a search of every log.

## 2c · How a cog can stop at all (Stephen, 2026-10-07: *"do you have a theory about why any of our cogs are
stopping? they shouldn't..."*)

From the v55 interpreter source, a Spin2 cog stops by exactly three routes:

| route | where | in our code |
|---|---|---|
| its top method RETURNS | `task_return_` → `cogid`/`cogstop` (`Spin2_interpreter.spin2:2985-2990`) | normal only for the suite cog and test workers at their end; `fs_worker` is an endless `repeat`; cog 0's `go()` returns only after printing totals |
| an untrapped `ABORT` unwinds to the top | `aborth` (`:1471-1477`) → the same `task_return` | **no `ABORT` anywhere** in `src/` (grep) |
| someone executes `COGSTOP` with its id | — | `stop()` (`COGSTOP(cog_id)`, guarded) and the observer's timeout `cogstop(suiteCog)`; neither names cog 0 |

(v55 also has in-cog TASKs — `TASKSTOP`/`task_return` per task — which no code of ours uses.)

So every stop we have seen — the worker (S1), cog 0 (crossing 70), cogs reloaded in storms (S3) — means **that cog
executed bytecode other than what we compiled**: a return reached through a corrupted frame, or garbage taken as
a return/abort/stop. Crossing 69's read_write trip is direct evidence of the frame form: cog 0 received its own
frame-header words (`$1888` = the top object's base, `$EC74` = an address in its own stack) as method arguments.

**Code is not being overwritten** — four image diffs show no illegitimate write into bytecode, and the three
in-code scratch literals the driver writes are written strictly in bounds (`"FILENAMETXT"` 12 B incl. NUL, written
to byte 11; `"FILENAME.TXT"` 13 B, to byte 11; `"filename.txt"` 13 B, to byte 12 — `idx` ≤ 9). **What remains is
the STACK of the dying cog** — the one region the diff did not cover until `b9bd19f` (cog 0's live frames sit above
the snapshot point). Leading theory, not yet evidenced by a capture: a write lands in the dying cog's stack frames
(return linkage or `dbase`/`pbase`), and the cog later returns through it. The writer is still unnamed; the
second witness's diff of cog 0's stack is the first instrument that can show the overwritten frame and its bytes.

## 2d · Crossing 72 (hand-back `71370b3`) — read 2026-10-07 against maps built from `811d33d`

**The swap measured nothing.** V170 failed `mount()` at test #1 in 4 of 4 runs, 0.2 s in, cog 0 alive (WATCH and
totals printed). The suite tests only `== 0` and v1.7.0's debug channels are masked, so the failing status was
never printed. Same return convention as today (`SUCCESS` 0). The CRC-state-left-on hypothesis is weak: the
format utility runs `sd.stop()` (`isp_format_utility.spin2:312`), which turns card CRC checking back off. **Open:
print the status, then re-run.** Then the card stopped initialising after run 9 (three `FORMAT FAILED`), and has
not been power-cycled.

**TODAY lost cog 0 three times, and the second witness fired for the first time:** read_write `135746`
`OBSERVER DOWN: cog 0 is STOPPED` (beat frozen 1,108 ms, test #42); read_write `145022` `RUNNING but not polling
(hung)` (test #42); defrag `144630` `RUNNING but not polling (hung)` (17.6 s, test #14). **So cog 0 both stops AND
hangs** — the same fault leaving it in either state. (Its diffs were taken at the earlier first trip, so they
show the stack at the trip, not at the death.)

**⭐ A genuine stray write INTO CODE** — directory `144251` (the run that reached 33/0): `isp_rt_utilities`
`EVALUATESUBVALUEHEX` bytecode, long `$0CCF0` `$9E00_4C49` → `$9E00_4C4A`: **the low byte incremented by one**, in a
string literal no code writes. The only increments through a computed address in our source are the clock tick's
`FIELD[fld_*][0]++` (`:6581-6596`) — excluded here: directory never calls `setDate()`, so `ct_active` is false and
the diff shows `date_stamp` and every `fld_*` unchanged. A `++` on a DAT counter addressed through a WRONG object
base was tested: no known object base puts any of the 8 framework counters or 19 driver counters on `$CCF0`. Writer
unnamed.

**⭐ Cog 0 ran a runaway call chain and survived.** The same run's cog-0 stack holds ~32 frames, $18 bytes apart,
each `[link = own address − $14, $0000_C9AC]` — `$C9AC` is `isp_rt_utilities`' runtime base. Cog 0's normal depth
is 4-5 frames; no framework method recurses. So cog 0 executed a chain of ~32 nested calls into the framework that
our code does not contain, then came back (the suite finished 33/33 with cog 0 printing). This is the "executing
something other than what was compiled" that §2c's theory requires, caught on the cog that dies. The diff line now
prints four new longs per run (landed with the top-of-cog guards), so the next capture decodes each frame's return
linkage.

## 2e · Crossing 73 (hand-back `096ced2`) — read 2026-10-07

**V170 `mount() returned -7` in 4 of 4 — and the swap was invalid on this card from the start.** Read in
`micro_sd_fat32_fs_v170.spin2`: `initCard()` can fail only with `E_NO_CARD`, `E_BAD_RESPONSE` or `E_TIMEOUT`, so
init SUCCEEDED — the card accepted v1.7.0's commands, which carry CMD8's `$87` CRC byte on everything but CMD0
(`cmd()`, `CRC_CMD8 = $87`; no CMD59 anywhere), so the card was not checking CRCs: the CRC-state hypothesis is
dead. `do_mount` maps ANY `readSector(0)` failure to `E_IO_ERROR` (-7): **v1.7.0 cannot read the MBR on the red
Lexar at 350 MHz.** The reason is on record: v1.7.0 was certified on the Gigastone 64GB (574/574, release config
08-13), never on the Lexar; its read phase pad is `hp + 0`, and the `+5` default arrived after the release
(`a1d8b08`, 08-19, inside a commit about high-speed state) from a five-card survey that found cards needing it
(`RESEARCH-HEADS.md:585`, `SPI-PHASE-MARGIN-API.md`). **A known-good swap is only valid on a card the known-good
build was good on** — the Gigastone 64GB, or the Gigastone 8GB `$0001_B9D5` (v1.6.1's certification card, and
gate 1's second card, on which today's driver also fails: crossing 65, 15 suites). Under the 2026-10-07 bench
ruling that swap waits for the ledger or rides in the proof crossing.

**TODAY, 0 of 4 reached totals; no top-method guard fired anywhere.** read_write silent before test #1 right after
`freeSpace()` (cog 0's tick stopped too); directory died in #21 after an invariant trip with a garbled rule name;
defrag `OBSERVER DOWN … hung` at #14; read_write ran on into an unbroken stream of float-formatted values with no
cog prefix — the debugger formatting records with the wrong format bytes, which is what a `BRK` issued from
garbage bytecode produces. **No guard line means the deaths are not clean returns out of a top method through an
intact base frame**: they are hangs, or execution that never comes back to the guard — consistent with R1
(execution off the compiled program), and it narrows R1 away from "a frame that returns early" toward "a cog
running elsewhere".

## 3 · The next discriminator — the known-good swap

`src/regression-tests/micro_sd_fat32_fs_v170.spin2` is the v1.7.0 driver **verbatim** (md5
`6cfbc8c48a856ebd2f6bb24de30b7f82`, equal to `git show v1.7.0:src/micro_sd_fat32_fs.spin2`). `-D
SD_TEST_KNOWN_GOOD` links it into read_write, directory and defrag under today's harness and observer; v1.7.0 has
no mailbox watch, so the arm registers a static stand-in block and cog 0 keeps the same polling reads. Without the
symbol the three suites are byte-identical to the previous build (verified by md5). stress is not armed: it calls
five mailbox getters v1.7.0 does not have.

Readings: v1.7.0 survives at 350 MHz where today's driver loses cog 0 → **the driver diff is implicated** (next:
bisect it along §1). v1.7.0 loses cog 0 the same way → **the harness/observer/toolchain is implicated**, not the
driver diff. API changes since v1.7.0 (e.g. `f9047b2`'s count→status) may fail individual tests on the old driver;
the reading is the death shape, not the pass count.
