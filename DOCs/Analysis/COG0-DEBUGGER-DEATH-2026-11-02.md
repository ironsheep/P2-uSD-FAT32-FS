# Cog 0 stops inside its own debug message — desk analysis of the two crossing-91 watch-build hangs

**Date:** 2026-11-02 · **Build:** `5efd1f0` · **Card:** Gigastone HE 8 GB `$0001_B9D5` · **Kind:** desk only (no bench, no hardware)
**Subject logs:** `tools/logs/SD_RT_read_write_tests_261102-151256.log` (rw), `tools/logs/SD_RT_seek_tests_261102-151943.log` (seek),
and for comparison crossing 70's `tools/logs/SD_RT_read_write_tests_261007-123155.log` (c70).
**Maps used:** `tools/compile_one.sh --map -D RT_MEM_WATCH` on both suites, plus a plain read_write build. These reproduce the bench layout:
the baseline line's skip range `$DA00..$2E000` (rw) and `$B400..$2BA00` (seek) and the logged PTRA values all match. In both
builds, hub address = map address + `$1888`.

---

## 0 · The answer in brief

- **Both hangs have the same shape. Cog 0 is alive inside its debug interrupt, partway through one MEM WATCH record, and it
  never releases `LOCK[15]`.** Cog 1's next `debug()` therefore waits forever. The "A channel-dead" signature in these two
  runs is the observer taking the suite down through the debugger's lock. It is not a driver hang.
- **The rw signature is byte-for-byte identical to crossing 70's.** Both lines are `0` + 27×`_000` + `_0` (83 digits), then
  one `0` 98.165 s / 98.164 s later. Those were different builds, a month apart, with different layouts and different
  argument values. So the runaway follows a **fixed path that reads fixed memory**. It does not depend on our layout or on
  the value being printed.
- **All four bad records are the first cog-0 record after `LOCK[15]` passed straight from cog 1 to cog 0** (c70 rw, c91 rw,
  c91 seek ×2). Each one comes in the middle of a run of cog-1 lines. In the rw log about 33 of 131 MEM WATCH records sit in
  that position.
- **Every channel by which our code can reach a cog inside its debug ISR has been enumerated (§2).** Lock, COGINIT and clock
  are excluded by reading. P62 is still open, and it can explain seek's final stall. A hub write into cog 0's stack is still
  open, and it can explain seek's all-zero record. **Neither can produce the rw runaway, and no actor is running at the
  moment of the seek write** (§3, R1).
- So the desk cannot name the mechanism. It ranks three candidates (§3) and specifies **one instrument that decides
  between them at the next occurrence, whichever candidate is true** (§5). The instrument is the removed second witness,
  moved to a cog that does not need `LOCK[15]`, plus a stack and save-buffer dump.

---

## 1 · Facts established at the desk

**F1 — In both hangs cog 0 is inside its debug ISR and holds `LOCK[15]`.**
- Every debug ISR spins on `locktry #15` before it prints (`Spin2_debugger.spin2:201-202`) and releases the lock only at exit (`:235`).
- seek: cog 1 printed `byte at 255: 255` (`:163`). Its next instruction is the `-> pass` `debug()` in the same
  `evaluateSingleValue()` (`isp_rt_utilities.spin2:521-522`), and that line never came. rw: cog 1 printed `GROUP STACK`
  (`:267`). `startTest()` follows immediately with `debug(" ")` (`SD_RT_read_write_tests.spin2:369-371`,
  `isp_rt_utilities.spin2:270`), and that line never came either.
- A stopped owner's lock reads free (memory `reference_cogstop_releases_held_locks`, measured on silicon). So cog 0 had not
  stopped. In rw it was demonstrably running: it printed one more `0` 98 s later.

**F2 — The logger stamps a partial line when it flushes it, about 50–70 ms after its last byte (inferred).** rw `:267`→`:268` is
`.408`→`.475`, and c70 `:134`→`:135` is `.578`→`.645`. Cog 1 printed nothing in either gap, although its next `debug()` was
microseconds away. So cog 0's record began right after the cog-1 line, and the stamp is the time the line was flushed. The same
applies to seek `:164`: the stamp is `.079`, and the bytes were sent at about `.030`, right after cog 1's `.029`.

**F3 — The rw gap is `decout`'s digit loop with a zero divisor.**
- 2^32 iterations of `cmpsub` / `cmp` / `ijnz` (`Spin2_debugger.spin2:927-929`) at 8 clocks each make 2^35 clocks. At
  350 MHz that is 98.171 s. The logs show 98.165 s (rw) and 98.164 s (c70).
- `w` is read from `teni + pb` (`:922-924`).
- `decout` sets `pb := 36` and Z := 0 (`:917`), so with intact registers it prints at most 10 digits and never prints a
  leading `0`.
- The output shows Z = 1 from the first digit, more than 83 iterations, and the underscore cadence of `dig ∈ {0,1,2}`, which
  proves `:918` ran. So inside one call `pb` left 0..36 and Z became 1. No instruction in `decout`/`doutdig` does that.
- This repeats UNIFIED-MAP §2d's reading (`UNIFIED-SYMPTOM-CAUSE-MAP-2026-10-07.md:189-195`) and adds the identity in the next fact.

**F4 — The c70 and c91 runaways are identical.** `grep -o "=0_[0_]*"` on both logs gives the same 111-character string. Their
first arguments differed (c70: an IMGDIFF count `n`; c91: the elapsed time `t ≈ 29_1xx`), and so did their layouts. The
memory the loop read (`teni + pb`, `pb` stepping down 4 per digit) was therefore identical in both builds: 83 longs larger than
either value, then zero longs. *Inferred:* the only such boundary I found that is common to both builds is the start of the
DEBUG data at `$FC000`, with zero hub below it. That would put the first read about 332 bytes above `$FC000`. It is not verified.

**F5 — Seek's final stall is NOT the zero-divisor loop.**
- That loop always prints a digit within 98.17 s. After `t=7` (sent at about 15:18:02.03) the log is silent for 101.6 s, until
  the 15:19:43.684 timeout.
- Once the `7` was out, `decout` had finished (any later digit would have printed at once, or within 98 s).
- Between the end of `decout` and the first byte of `" ms "`, the only instruction that can block is `txbyte`'s busy loop
  (`:447-448`), reached through `.str` → `dstrout` → `txbyte` (`:594`, `:814-816`). Either cog 0 waited there for ≥ 101 s on
  a P62 that reported busy, or execution left the path, as in F3.

**F6 — Seek `:133` is one record with wrong arguments; the records on either side are right.**
- The printed values are 7, 0, 0, 0, 0, 0. The neighbours `$4EEF` and `$4EF1` (both `t=15_069`, report 1) show that
  `memWatchScan`'s locals were intact.
- `debug()` leaves its arguments in hub above PTRA (`Spin2_interpreter.spin2:821-831`). The debugger reads them with
  `rdlong x,++ptra` (`Spin2_debugger.spin2:788`) after it acquires `LOCK[15]`, and at `:133` it had to wait for cog 1's
  `byte at 0: 0`.
- So either the six hub longs changed during that wait, or the debugger read six longs from somewhere else.
- Both bad seek records start with `t=7`.

**F7 — DEBUG data does not overlap the debugger's save buffer.** Room is `$FEA00 - $FC000` = 10,752 B
(`Spin2_debugger.spin2:7-8`). The length word at file `$B74` reads `$1699` = 5,785 B (rw watch) and `$13D4` = 5,076 B (seek
watch). This cause is excluded by measurement.

**F8 — The watch cannot see what it would most need to.**
- It stops at `mwEnd = @pWhen & !511` (`isp_rt_utilities.spin2:1288`). It never covers cog 0's stack: rw `$2F6C4+`, seek
  `$2D0D8+` (map, and the INIT lines).
- After a block has been reported `MW_REPORTS = 2` times (`:110`, `:1317`), the block is still re-copied (`:1327-1328`) but
  never reported again. In rw that point was reached by t = 1.3 s for `$6800`/`$6A00`/`$6C00`/`$6E00`. Those blocks hold the
  worker stack, the four pin longs `cs..sck` (hub `$6DA6..$6DB5`), `date_stamp`/`fld_*` (`$6E12..$6E2D`) and the mailbox's
  neighbours.
- **"Nothing reported" after 1.3 s therefore exonerates none of the amplifiers in HYPOTHESIS-LEDGER `:741`.**

**F9 — The clock longs are at hub `$40`/`$44`, not `$14`** (`Spin2_interpreter.spin2:48-49`; `isp_rt_utilities.spin2:21-22`).
Block `$0` is watched and was never reported.

---

## 2 · What of ours can reach cog 0 from outside — the enumeration

| Channel | Our code that touches it | Verdict |
|---|---|---|
| COGINIT / COGSPIN onto cog 0 | `cogspin(COG_SUITE=1, …)` once (rw `:143`, seek `:98`); `cogspin(NEWCOG, fs_worker(), …)` (driver `:1911`). NEWCOG never takes a running cog. | **Excluded.** A restart would also print `Cog0 INIT` (debug-enabled cog; `Spin2_debugger.spin2:368-369`). None appears. |
| `LOCK[15]` | The only lock is `api_lock := LOCKNEW()` (`:1887`). LOCKRET is applied only to a value LOCKNEW returned (`:1913`, `:1989`). LOCKTRY/LOCKREL act only on `api_lock` (`:2811`, `:2862`, `:2932`, `:2961`, `:6688`, `:6718`). LOCKNEW cannot return 15 while the debugger holds it (DBG-10). | **Excluded by reading.** The only COGSTOPs that could free a held 15 are `stop()` on the worker (cog 2, not in `DEBUG_COGS`) and the observer's timeout `cogstop(suiteCog)` (`isp_rt_utilities.spin2:1235`, `:1243`). Neither ran before these hangs. |
| Clock (HUBSET/CLKSET, hub `$40/$44`) | None in any compiled source (grep). | **Excluded** (F9). |
| ATN to cog 0 | `COGATN(1 << pb_caller)` (driver `:6249`, `:6562`) reaches cog 0 if `pb_caller` reads 0. | **Cannot derail it.** Neither the observer nor the debugger waits on or vectors ATN. |
| **P62** (debug TX smart pin) and **P44** (`DEBUG_PIN_RX = 44`, rw `:37`, seek `:26`, the clock repository) | Every driver pin operation goes through the DAT longs `cs/mosi/miso/sck` (`:1341-1344`) or local copies of them. Their only writer is `start()` (`:1884`), after `pinGeometryBad()` (`:1877`). A later hub write into those longs turns the worker's next WRPIN/WXPIN/WYPIN/FLTL/DIRH onto another pin: e.g. `:12297-12311`, `:12377-12389`, `:12631-12637`, `:12692-12701`, `:13174-13186`, `:13370-13381`, `:13737-13742`, `:13780-13789`. The streamer's pin field is built from the same longs. | **Open.** The longs sit in a block the watch stopped reporting at t = 1.3 s (F8). A P44 hit would garble the baud of the next message, which is not what we see. A P62 hit mid-message fits F5. |
| Hub writes into cog 0's stack (frames, and the arguments parked above PTRA) | Any computed-address write by the worker or cog 1: streamer/WRFAST destinations, `bytemove`/`longmove`, the FIELD writes through `fld_*` (`:6570-6585`, set at `:6196-6201`; also `setDate()` on the caller's cog, `:2667-2672`), `LONG[@last_error][COGID()]` (`:6172`). | **Open.** The region is unwatched (F8). It explains F6 only, and no actor is running at that instant (R1 below). |
| Hub writes into the debugger's protected 16 KB | — | **Not reachable.** Writes there are dropped (DBG-9). |

---

## 3 · Ranked candidates (no single one is shown to produce both signatures)

**R1 — An in-ISR divergence of cog 0's debugger on a fixed path, triggered when `LOCK[15]` passes from cog 1 to cog 0
inside a cog-1 burst.** *Rank 1: it is the only candidate consistent with F3, F4 and the 4/4 handoff position.*
- **rw `:268`: yes.** That is what F3/F4 describe. The path is fixed, because the 83-digit count repeats across builds.
- **seek `:164`: yes, if** the divergence landed in a wait. With `DEBUG_PIN_RX = 44` unconnected (`.claude/rig-state:105`),
  any debugger path that waits for host input (`rxlong`, `:463-474`) waits forever on an idle line.
- **seek `:133`: yes only if** the divergence displaced the argument reads. That is *inferred*: PTRA is a live cog register,
  and I found no instruction that moves it.
- **The line of ours:** not identified. The 4/4 position and the fixed path say *what moment* it happens at. They do not say
  *what of ours* produces the state the debugger diverges from. The channels in §2 that remain open cannot, as read, steer
  `decout`.
- This is the row that must not be closed as "the debugger". Per Stephen's ruling the debugger is the victim, and the
  instrument in §5 is built to show the state it was entered with.

**R2 — A driver pin operation lands on P62 while cog 0 is partway through a message.** Its route is a stray write into
`cs/mosi/miso/sck` (`:1341-1344`), which the watch is blind to after t = 1.3 s.
- **seek `:164`: yes.** After a P62 WRPIN into a sync-serial mode, whose shifter is clocked by a B-input that does not
  toggle, the smart pin reports busy forever. `txbyte` then spins (`:447-448`) holding `LOCK[15]`, which is exactly F5.
- **rw `:268`: no.** Pin state cannot change how many digits `decout` prints.
- **seek `:133`: no.**
- Its value is that it is the one candidate whose stall is a single observable bit, P62's busy flag.

**R3 — A write by another cog into cog 0's stack, above PTRA, while a record's arguments are parked during the `LOCK[15]`
wait.**
- **seek `:133`: yes**, directly (F6). It also gives the `t=7` of `:164`.
- **rw `:268`: no.** Argument values cannot change how many digits are printed.
- **No actor is running at the moment.** At `:133`, cog 0 is in its ISR (waiting) and cog 1 is in its ISR (printing). The
  worker had just completed `readHandle` and was in its idle loop (`:6207-6219`, `:6561-6564`), whose only writes are
  `tick_clock()` every 2 s and `do_idle_flush()` 200 ms after a command. Neither fits two hits 25 ms apart, so this needs a
  writer the desk has not found.

**Not candidates:** layout or "placement" (D4 overlay). The DEBUG data / save-buffer overlap is excluded (F7), as are clock,
lock and COGINIT (§2).

---

## 4 · Why the watch build makes it more frequent — as mechanism

1. **Exposure to the vulnerable moment.**
   - Every candidate acts only while cog 0 is inside its debug ISR (R1, R2) or parked on `LOCK[15]` (R3). All four failing
     records were taken at a cog-1→cog-0 lock handoff in a cog-1 burst.
   - The watch makes cog 0 print *at exactly the moments cog 1 prints*: the changes it reports are the suite's own buffer
     writes. rw printed 131 records in 29 s, about 33 of them at such a handoff. The plain build prints one tick line per 5 s,
     about 6 lines in the same span, which rarely land inside a cog-1 burst.
   - The hazard is per handoff, so the watch multiplies the opportunities by roughly 5–30×. This is the measured mechanism
     for "more frequent" under every candidate.
2. **Where cog 0's stack sits (a lever, not a cause).**
   - The 128 KB DAT moves cog 0's stack from hub `$EFEC` (plain rw: VAR end `$0D763` + `$1888`) to `$2F6C4` (rw watch) or
     `$2D0D8` (seek watch).
   - If R3's writer exists and targets a fixed address, it would hit free hub in the plain build and cog 0's frames in the
     watch build. That says only that the writer is still unnamed.
3. **The watch's scan load is not a mechanism.** `getcrc` over about 60 KB every 56 ms on cog 0 uses cog 0's own hub
   slots. It changes nothing for another cog.

So the 36/36 plain pass is not evidence that the plain build is free of the shape. In the plain build, cog 0 is almost never
inside its ISR when the shape could fire.

---

## 5 · The single bench visit

**Instrument: the second witness (removed at `4e44852`, added at `b9bd19f`), moved off the `LOCK[15]` path.** Bind it to
`RT_MEM_WATCH` so that `--diagnostic` carries it with no harness change. Every addition is in `isp_rt_utilities.spin2`; no
suite or driver line changes.

| # | Where | What |
|---|---|---|
| a | CON under `#ifdef RT_MEM_WATCH`, after `:112` | `COG_WITNESS = 6` (cog 6 is unassigned, `:94`, and in no suite's `DEBUG_COGS`, so it takes no debug interrupt and never touches `LOCK[15]`); `WITNESS_FREEZE_MS = 1_000`; `WITNESS_SAMPLES = 20`; `SAVE_BUF = $FEA00`, `SAVE_BYTES = 1_952`; `COG0_REGBUF = $FFF80` (`Spin2_debugger.spin2:8`, `:49`) |
| b | DAT under `RT_MEM_WATCH`, `:191-202` | `obsBeat`, `mwSerial`, `mwLast LONG 0[6]`, `cog0Frame`, `witnessDone`, `witnessLock`, `witnessBusy LONG 0[20]`, `witnessIn LONG 0[20]`, `witnessStack LONG 0[64]`, `witnessDump BYTE 0[1024]`, `witnessSave BYTE 0[1952]`, `witnessRegs BYTE 0[64]` |
| c | `:1172`, after `memWatchBaseline(@pWhen)` | `cog0Frame := @pWhen`, then `cogspin(COG_WITNESS, witness(), @witnessStack)` behind `cogFreeForLaunch()` |
| d | `:1184`, the top of the poll loop | `obsBeat++` (b9bd19f's placement) |
| e | `:1322-1324`, just before the record's `debug()` | `obsBeat++`, then the record's six values written to `mwLast[0..5]`. Append `" #", udec_(mwSerial++), " ", uhex_long_($5A5A_A5A5)` to the record. |
| f | new `PRI witness()` after `:1329` | Poll `obsBeat` every 1 ms. When it has been frozen for ≥ 1 s and `cogchk(0)`: `witnessLock := LOCKCHK(15)`; take 20 samples 50 ms apart of P62 with inline `rqpin t,#62 wc` / `wrc` (busy, no acknowledge) and `testp #62 wc` (IN); `bytemove` 1 KB from `cog0Frame - 256`, the save buffer (cog 0's interpreter `$010..$1F7`, written at ISR entry, `Spin2_debugger.spin2:204-205`) and `$FFF80` (its `$000..$00F`). Then `COGSTOP(0)` (lock 15 then reads free) and `witnessDone := 1`. It writes nothing outside its own DAT. |
| g | `startTest()` `:271`, after the `debug()` | b9bd19f's `checkObserver()` call site, now printing the witness record once `witnessDone` is set: the lock state, the busy and IN series, `mwLast`, the serial, then `dbgMemDump` of the three buffers, then `debug("END_SESSION")`. Cog 1 resumes once cog 0 is stopped. |

**Run:** `--diagnostic --layer L1` twice (22 suite runs). At c91's rate of 2 in 11, P(no freeze) ≈ 0.012.

**Pre-registered readings** (the frozen record's true values are in `mwLast`; its parked arguments are in `witnessDump`):

| Reading | R1 in-ISR divergence | R2 P62 hit | R3 stack write |
|---|---|---|---|
| `LOCKCHK(15)` | captured, owner 0 | captured, owner 0 | captured, owner 0 |
| P62 busy, 20 samples | all 0 | **all 1** | all 0 |
| P62 IN | steady 1 (buffer empty) | steady 0 | steady 1 |
| parked args vs `mwLast` | **equal**, while the line printed something else (seek type) | equal | **differ, and equal to what was printed** (e.g. `7`); the surrounding bytes fingerprint the writer |
| `witnessSave` | the record of what cog 0 brought into the ISR; read at the desk next | normal | normal |

**Out-of-frame outcomes, decided now:**
- If `LOCKCHK` shows owner 1, then cog 1 is the stuck one and F1 is wrong.
- If it shows the lock free, cog 0 is not in its ISR. F1 is wrong, and the dump says where cog 0 is.
- If `witnessSave` holds cog 1's interpreter state (its object bases), `LOCK[15]` exclusion failed. That is a new row.
- If no freeze happens in 22 runs, the instrument changed the rate. Record it as a null that certifies nothing, and as a
  datum about exposure.

---

## 6 · What the desk could not settle

- **The rw runaway's trigger and path.** F3/F4 prove a fixed path and a register state (`pb`, Z) that `decout` cannot
  produce. No input our code supplies through any channel in §2 can steer it there, and the desk cannot see what state cog 0
  enters the ISR in. That is what `witnessSave` is for.
- **Whether seek `:164` is R1 or R2.** F5 narrows it to "blocked in `txbyte`" or "left the path". P62's busy flag decides it.
- **Who wrote seek `:133`, if anyone (R3).** No cog is outside an ISR at that instant except the idle worker, and its idle
  writes do not fit. The meaning of `7` is unknown.
- **The pin longs and the `fld_*` pointers after t = 1.3 s.** The watch's report cap hides them (F8). They are not exonerated.
- **The `$FC000` boundary in F4** is the only common region I found. It is not verified.
