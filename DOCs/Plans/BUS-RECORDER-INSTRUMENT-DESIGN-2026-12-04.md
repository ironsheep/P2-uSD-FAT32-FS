# The SD-bus recorder as a user-facing instrument — design (2026-12-04)

**Revision 2.** An adversarial review found defects in revision 1. Each finding was checked against the code before
it was folded in. What changed:
- **Measured:** pnut-ts v1.55.12 keeps a method that is never called, PUB or PRI (§1.1). This answers whether hub
  cost decides Q1: it decides only for code that is not behind a preprocessor guard.
- **Ownership hand-off (B1):** `adopt()` and a once-only `finish()` let the observer's cog finish a recording whose
  owner it stopped (§3.2, §3.3, §10).
- **Fit check (B2):** `arm` refuses unless `setProgramEnd()` was called, and the guard band is specified (§3.4).
- **Corrected figures:** the suite labels in the hub table (§1.5, §9, §13); the declarer count, now 73
  (§1.2 and everywhere); the DEBUG data ceiling the listings report (§4, Q3); the ring cog's size, which is
  unmeasured (§3.5, Q4).
- **Phase 1 error codes (S3):** stated, with one `E_ENGINE_REFUSED` for every refusal made inside the engine
  (§3.1).
- **User limits (S4):** a new §3.6, repeated in the example's header (§5).
- **Timed freeze (S5):** `watcherBody()`/`setWatcher()` are in §3.2. The caller does the launch through its own
  framework. The claim protocol, the end stamp and range checks are specified (§7). `freezeAfter` now starts the
  window when it is called, as `wirePost` does; revision 1 counted from the mark, which `wirePost` does not.
- **Caller-specific dump fields and the label order (S6):** §3.2.
- **Migration risk (S7):** the engine steps land before the final certification seal or after 1.8, never in
  between (§9, Q7).
- **Q1 (S8):** now has three options, including the instrument inside `isp_bus_monitor.spin2` under its own symbol.
- **What 1.8 gains (S10):** said plainly; it gains no new on-bus trigger (§7).
- **Garbled engine comment (S13):** a fix in S1 (§9).
- **Compiles in both modes (S14):** the instrument does, and it gets check_compiles entries (§3.5, §9).
- **Closed by P2KB:** §12's two open items, `exportdef` and method pointers (N1). The `DEBUG_MASK` conflict is
  recorded, and a re-measure is owed (N2).
- **Re-read line numbers:** for `capture_inventory.py`, `run_test.sh` and `run_apparatus.sh`. All three changed
  while this revision was written.
- **Smaller corrections:** the CT1 hazards (N3, §7); which host regexes need the `CogN` prefix, with Q3 reweighed
  (N4, §1.4, §4); what #41 needs from S1 (N5, §10); the card condition for the hardware exercise (N7, §8.2).

**Ruling being designed (Stephen, 2026-12-04, `DOCs/Plans/RELEASE-STATUS.md:40-41`):** the bus recorder becomes a
*user-facing* instrument now — "an instrument recorder that uses nearest-neighbor pins and has different triggering
opportunities". The ruling's own words are "`isp_bus_monitor.spin2` owns the trigger modes and readout". It gets a
documented public API and its own example program. It does not depend on the test framework, and it is held to the
quality of the shipped objects. For 1.8 it stays in the test tree. The #41 recording (WIRE-41 design, steps C1/C2)
is built on it.

**This supersedes WIRE-41 Q1** (`DOCs/Plans/WIRE-41-RECORDING-DESIGN-2026-12-04.md:445-453`). That question
recommended copying the crc suite's wire routines. The ruling moves them into the instrument instead, so C1 shrinks
(§10).

Every figure below cites the file and line, or the command that produced it. A figure taken from a stale artifact is
marked stale. Anything not measured is in §12.

---

## 1. What exists today (measured)

### 1.1 The engine: `src/regression-tests/isp_bus_monitor.spin2` (1,561 lines)

| Part | Where |
|---|---|
| Header: layout, interface, recorder, declaration rule | :1-196 (THE LAYOUT :28-49, THE INTERFACE :51-94, THE RECORDER :96-174, DECLARATION RULE :176-187) |
| Build flags `NEIGHBOUR_56`, `WRONG_BASE`, `ARM_AT_INIT_CLOCKS`, `ARM_AT_BUSY_RELEASE`, `ARM_AT_BURST`, `ARM_CS2/3`, `BUS_RECORDER` | :198-212 |
| Pins: SD_MISO 58, MOSI 59, CS 60, SCK 61; monitors 56/57/63; routes; `CH_MASK` $93 (neighbour) / $3C (landed) | :214-279 |
| `CAPTURE_COG = 7`, locks, `LAUNCH_WAIT_MS` 100, `CAP_STACK_LONGS` 80, `MON_CLKFREQ` 320 MHz, `CS_ARM_NTH` | :307-378 |
| Control block (`CTL_LONGS` 16 recorder / 9 one-shot; the recorder uses indices 0..13, so 14 and 15 are free), stages 0..7 and 8/9/10 | :385-434 |
| Recorder CON: `REC_QUIET_CLKS = MON_CLKFREQ / 2_000` :498, ring of 3,840 × 64 B at $40000..$7BFFF :513-515, `REC_SEG_MAX` 2,048 :516, table/ctl/notes below the ring :519-523 (`REC_NOTE` = $37F80) | :485-523 |
| DAT launch record; 15 refusal texts; `oneShotPad BYTE 0[97]`, which keeps both builds at one size so "everything after it sits at one address" | :526-563 |
| Public methods `arm` :566, `launch` :615, `trigger` :704, `launched` :717, `waitDone` :725, `modeFor` :781, `stackIntact` :797, `stackUsed` :816, `freeze` :836 (recorder only) | |
| Recorder capture cog. Its 4 parameters and 12 locals fill all 16 inline-reachable longs, and it uses PR0..PR7 (:1053-1062). `REC_QUIET_CLKS` is an immediate (`MOV PR3, ##REC_QUIET_CLKS` :1092), as is `REC_SEG_MAX` (:1149) | :1043-1236 |
| One-shot capture cog. It uses 16 longs and leaves PR0..PR7 free | :1239-1530 |
| 11 plain `debug()` statements (refusals), unchannelled, no `DEBUG_MASK` | :592, 594, 597, 671, 672, 677, 777, 897, 900, 965, 967 |

**`arm()` reports only TRUE or FALSE** (:587). The cause of a refusal exists only as the text of the engine's own
`debug()` line. §3.1 states what that means for the instrument's error codes in phase 1.

**The ring address and length are already parameters.** The recorder is armed as
`arm(REC_RING, REC_RING_BYTES, REC_SEGS, REC_CTL)` (:160, :582-586). The fixed hub addresses are a convention of the
callers, not of the PASM. Only `REC_SEG_MAX` (:1149) and `REC_QUIET_CLKS` (:1092) are baked into the cog code.

**Size.** In `src/regression-tests/apparatus/RT_apparatus_busmon.map:41` (generated 2026-11-21, so **stale** against
the 11-28 source), the one-shot build's image is $0965C-$0A1E3, **2,952 bytes**. The methods start at `ARM` $09C8C
(:898). The one-shot `CAPTURECOG` occupies $09FF8 to the image end, **492 bytes** (:915). **The recorder cog's size
has not been measured.** The only figure is `oneShotPad` (:556-563): the recorder build's conditional sections are
97 bytes larger in total than the one-shot build's.

**Uncalled methods are compiled in (measured).** The question was whether pnut-ts drops a method that nothing calls.
It does not. The probe was a top object that declares one child and calls one small method of it. It was built
three times, with three versions of the child:
- (a) the called method only;
- (b) that method plus a PUB of 125 arithmetic lines that nothing calls;
- (c) as (b), with the uncalled method made a PRI.

Each was built with the project's sanctioned path,
`USE_CACHE=0 tools/run_test.sh <scratch>/strip_top.spin2 --build-only`. `run_test.sh` accepts a source outside
`src/`, because it computes its include paths relative to the source's directory (:487-496). pnut-ts v1.55.12
reported:

| Build | `OBJ bytes` (`.lst`) | `.bin` | md5 |
|---|---|---|---|
| (a) called method only | 44 | 9,258 | `b059d5d1…` |
| (b) + uncalled PUB | 972 | 10,186 | `b40d8292…` |
| (c) + uncalled PRI | 972 | 10,186 | `b40d8292…` |

The uncalled method costs its full 928 bytes, whether it is PUB or PRI. The listing's symbol table names the
uncalled PUB (`OBJ_PUB … BIGNEVERCALLED`). The throwaway sources were deleted afterwards; the command above re-runs
the probe from any two such files. One existing build agrees: `SD_RT_mount_tests.spin2` never calls `stackUsed()`,
yet its listing carries `STACKUSED` (`SD_RT_mount_tests.lst:1632`).

**What follows.** Code in an object a program declares costs that program hub space, unless the code sits behind a
preprocessor symbol the program does not define. Text the preprocessor removes never reaches the compiler. That is
true by construction, and it was not measured separately.

### 1.2 Who declares the engine

**73 programs** declare `isp_bus_monitor`:
- 42 `SD_RT_*` suites;
- 23 apparatus probes;
- 8 diagnostic programs.

The command is `grep -rl --include=*.spin2 'isp_bus_monitor"' src diagnostic-tests`. It lists 74 paths; the 74th is
the object itself, whose header shows the declaration (:182).

Nearly all of them declare it **idle**: it starts no cog and serves as the pin source (`SD_CS = mon.SD_CS` …) and the
cog-7 reservation. The object has been its own object since `bb46edc4` (2026-10-29). It already ships:
`.github/workflows/release.yml:136` copies it.

### 1.3 The programs that arm it, and the readout code each one carries

| Program | Mode | Readout / transcript code | Notes |
|---|---|---|---|
| `SD_RT_crc_validation_tests.spin2` (WIRE_34) | ring | `wireStart` … `wireHeading` :3106-3510 | Armed on the suite cog (1). If the observer stops that cog, cog 0 finishes and dumps through `wireFinish(0)` (:747-754), guarded to run once (`wireFinishStarted` :665, :3272-3275). Watcher on cog 3 (:3143-3219). Readings walked **newest first**, age-bounded, with an `na` variant (:3346-3389, :3457-3460) |
| `diagnostic-tests/SD_bus_transaction_audit.spin2` | ring | `readings` :1927, `ringExtent` :1951, `health` :1980, `printLabel` :1997, `dumpCapture` :2008, watcher :2035-2151 | Readings walked **oldest first**, counting only while `rSegs <= REC_SEG_MAX`; no `na`; adds FLUSH/NTH/LONG/DIAG_SECTOR watcher modes (:314-319, :2091-2186); prints a real `w_target` (:2005) |
| `SD_RT_multihandle_tests.spin2` | ring | `go()` dump :367-404, :442-484 | Headings carry **no `#$len`**; adds a `REC HUB` block and sets `NOTE_HUB_BYTES` and both anchors (:473-483) |
| `diagnostic-tests/SD_erase_busy_probe.spin2`, `SD_tail_write_probe.spin2` | ring | `startRecorder`/`freezeRecorder` :2355/:1367 and :1616/:1625; `sampleAt` :2364, `findCsEdge` :2373, `wireView` :2401 | Decode **on target** |
| `diagnostic-tests/SD_recorder_window_proof.spin2` | ring | collect/health/phases P0-P5 | The recorder's own proof vehicle |
| `SD_RT_clock_rate_tests.spin2` | one-shot | `measureCapture` :744 | Reads `CTL_STAGE`, `CTL_EVENTS`, `CH_SCK`, `EVENT_IDX_SHIFT` straight from the engine (:766-785) |
| `apparatus/RT_apparatus_busmon.spin2` | one-shot + reducer | lifecycle and refusal tests 1-12 | Its `.expect` files match the refusal texts verbatim |
| `diagnostic-tests/SD_bus_capture.spin2` | one-shot | the old vehicle | The **only** override, `MON_CLKFREQ = _CLKFREQ` (:1983); uses `ARM_*`/`WRONG_BASE` |

**Duplication.** Five readout copies exist, not three:
- `hpOf`, `ringExtent`, `health` and the dump are near-identical in the crc suite and the audit vehicle.
- **`readings()` differs.** The crc version is newest-first: it uses ages before the stop CT, quits at the first
  older segment, and reports `na` when the window or the table outruns it. The audit version is oldest-first: it
  compares `sCT − goCT >= 0`, and any older segment with `last >= go` joins the guard.
- The host never reads `segs_in_call` (grep of `capture_inventory.py`, `rec_extract.py` and `bus_audit.py`: no hit).
  It does require `guard_joined == 1` where a guard is needed (`capture_inventory.py:1542`). An `na` there therefore
  grades INVALID.

**What is duplicated is the readings and the dump sequence, not the row format.** Every recording program prints
its rows and headings through one framework routine, `utils.dbgMemDump` (`isp_rt_utilities.spin2:2212-2222`, through
`note`/`noteValue` :853-865).

### 1.4 The host contract (`tools/rec_extract.py`, `tools/capture_inventory.py`)

- **Dump rows and headings:**
  - Heading: `RE_HEAD` `Cog(\d)\s+\*\* (head):` (`rec_extract.py:109`).
  - Row: `RE_ROW` `Cog(\d)\s+\$oooo_oooo: $hh, …` (:110-111).
  - Declared length: `RE_DECLARED` `name #$len` (:114).
  - Rows are attributed to the cog that printed the heading (:107-108, `parse_dumps` :200-225).
  - The producer form is `render_dump` :128-135.
- **The label and the per-capture lines.** `RE_LABEL` `Cog(\d)\s+REC CAPTURE fields` (:115). `parse_label` reads
  order-free `key=value` words (:606-614). `split_captures` assigns every following line to the latest label
  (:617-632).
- **The software line comes before the label.** `software_line` (`capture_inventory.py:947-973`) looks back from a
  capture's label to the previous label for the `[wire34]` line carrying the same seq. Nothing may print a label
  between the caller's software line and its own label.
- **The notes.** There are 16 `NOTE_*` longs with magic "REC1" (:89-94), and the `CTL_*` indices used under
  `BUS_RECORDER` (:96-99). Three of the notes are the caller's, not the recorder's:
  - `NOTE_HUB_BYTES`, the length of a `REC HUB` block (0 when there is none);
  - `NOTE_ANCHOR_DAT`, the address of a DAT symbol that fixes the hub base;
  - `NOTE_ANCHOR_STK`, a frame on cog 0's stack.

  `rec_extract.py` reports them (:295-297).
- **What `capture_inventory.py` grades** (line numbers of the working tree at this revision, which holds
  uncommitted edits to that file; revision 1's numbers were about 24 lower):
  - `REC READING` and `REC HEALTH` per seq (:1490-1495);
  - `stage == 10`, `done == 1` (:1515-1517);
  - `guard_changed`, `table_changed` and `cog7_stack` (:1518-1521);
  - `frozen_by` ∈ {caller, watcher} per window rule (:1523-1540);
  - `guard_joined == 1` where the window needs a guard (:1542);
  - `ring_dump` against META and the declared heading (:1504-1510);
  - `w_target` for watcher windows (:1556);
  - `call_us` of the read lines (:1201, :2127).
- **Which regexes need the debugger's `CogN` prefix:** only `RE_HEAD`, `RE_ROW` and `RE_LABEL`
  (`rec_extract.py:109-115`). `RE_REC_LINE` (`capture_inventory.py:521`), which reads `REC READING`, `REC HEALTH` and
  `REC ANSWER`, has no prefix. No tool parses the monitor's refusal texts; they are matched only by the busmon
  apparatus `.expect` files.

### 1.5 Hub headroom: why the instrument cannot be unguarded code in the engine

The headroom is 500,600 − OBJ − VAR (memory: hub limit), read from the default-build listings of 2026-12-03 06:37-06:39.
Each listing is newer than its suite's source.

| Suite | OBJ | VAR | Headroom | Listing |
|---|---|---|---|---|
| `SD_RT_fsck_tests` | 192,528 | 305,896 | **2,176** | `.lst:2344-2345` |
| `SD_RT_fsck_guards_tests` | 186,424 | 311,796 | **2,380** | `.lst:2007-2008` |
| `SD_RT_fsck_windows_tests` | 144,020 | 317,248 | 39,332 | `.lst:1419-1420` |
| `SD_RT_format_tests` | 170,328 | 79,024 | 251,248 | `.lst:2013-2014` |
| `SD_RT_error_injection_tests` (#41's host) | 147,412 | 28 | 353,160 | `.lst:1638-1639` |
| `SD_RT_stress_tests` | 133,368 | 4,560 | 362,672 | `.lst:1661-1662` |

Only four suite listings show a VAR of 100 KB or more (`grep -E '^VAR bytes: +[0-9]{3}_'` over `SD_RT_*.lst`):
these three fsck suites and `SD_RT_multiblock_tests`, whose VAR is 210,292. The two tightest suites are therefore
fsck_tests and fsck_guards.

The crc suite's readout block is about 400 source lines. §1.1 shows that the compiler keeps code nothing calls. If
that block were added to the engine **without a preprocessor guard**, all 73 programs would pay for it, and the two
fsck suites have about 2 KB to spare. **So the instrument's code must not be compiled into an idle declarer.** There
are two ways to do that:
- a separate object, declared only by programs that record;
- the instrument inside the engine file, behind a symbol only recording programs define.

Q1 chooses between them.

---

## 2. Structure: an engine and an instrument

The two placements Q1 offers:

```
(two objects)
user program / recording suite
  └─ rec : "isp_bus_recorder"        the instrument: API, triggers, readouts, transcript (NEW)
        └─ mon : "isp_bus_monitor"   the engine: capture cog, launch identity, PASM (EXISTING)
every other suite
  └─ mon : "isp_bus_monitor"         idle, as today; image unchanged

(one object, guarded)
user program / recording suite        #define BUS_INSTRUMENT / #pragma exportdef BUS_INSTRUMENT
  └─ rec : "isp_bus_monitor"         engine + instrument (the instrument under #ifdef BUS_INSTRUMENT)
every other suite
  └─ mon : "isp_bus_monitor"         idle, symbol not defined; image unchanged
```

The API (§3) is the same whichever placement Q1 picks. "The instrument" below means that API and its code, wherever
they live.

**Singleton.** Every declaration of the engine stays override-free. In a recording program, every declaration then
resolves to one image and one DAT launch record (P2KB `p2kbSpin2ObjectImageDedup`, `singleton_rule`): the
instrument's child or a suite's own `mon` under two objects, every `mon` under the guarded single object.
`#pragma exportdef` reaches the whole tree below the file that holds it (P2KB `p2kbSpin2PragmaExportdef`:
"propagation is recursive"). One rule follows from this: **`SD_bus_capture` (the one `MON_CLKFREQ` override, :1983)
never declares the instrument** until that override is retired (§9, step E2). Declaring it before then would fork a
second engine image that targets the same cog 7. That is the "wanted one, got two" trap.

**Default builds stay byte-identical.** The instrument reaches only programs that ask for it:
- two objects: `#ifdef WIRE_34 / rec : "isp_bus_recorder" / #endif`;
- one object: the symbol, exported only under the recording flag.

No default build of any suite changes. That is checkable by comparing `.bin` hashes before and after, which is the
arbiter's step (§8).

**State lives in DAT** (driver convention: DAT vs VAR, `DRIVER-ARCHITECTURE-REFERENCE.md:211-262`). The engine is one
cog and one launch record per chip, so the instrument is a singleton too. Its state is the following DAT:
- the owner cog;
- the finish-started flag;
- the mark, end and freeze stamps;
- who froze the recording;
- the readings;
- the program extent and the guard state;
- the output method;
- the line buffer;
- the watcher mailbox.

The watcher's stack is the caller's (§7).

**Naming.** `isp_bus_recorder` follows the library prefix `isp_<name>` (the naming rule in
`DRIVER-ARCHITECTURE-REFERENCE.md`). The engine keeps its name under either placement. Renaming it would touch 73
declarations, `release.yml:136`, `README.md:84,177`, `.release/README.md:66,188` and
`src/regression-tests/README.md:513,632-659,744,747,928`, all for no user gain.

**Location for 1.8:** `src/regression-tests/`, next to the engine (or inside it). `run_test.sh` already puts that
directory on the include path (`tools/run_test.sh:487-496`).

---

## 3. The public API

### 3.1 Constants

| Group | Names |
|---|---|
| Modes | `MODE_RING` (the recorder), `MODE_ONESHOT` |
| One-shot triggers | `TRIG_CALLER`, `TRIG_CS_FALL_N` (param N, 1..3), `TRIG_CS_FALL_DELAY` (param µs, phase 2), `TRIG_BUSY_RELEASE`, `TRIG_INIT_CLOCKS` (phase 2: today `ARM_AT_*` flags) |
| Freeze kinds (`frozenBy()`) | `BY_NONE`, `BY_CALLER`, `BY_WATCHER`, `BY_END`; `BY_TIMED` from E3 |
| Layouts | `LAYOUT_EDGE` (window base 56: bus P58..P61, monitors P56/P57/P63), `LAYOUT_HEADER` (base 16: bus P18..P21, monitors P16/P17/P23), `LAYOUT_LANDED` (base 48, landed pads) |
| One-shot event fields | `CH_MOSI`, `CH_MISO`, `CH_CS`, `CH_SCK`, `EVENT_IDX_SHIFT` (the engine's, re-exported) |
| Errors (all negative) | below |

**Error codes in phase 1** (the engine unchanged; its `arm()` says only TRUE or FALSE, :587):

| Code | Raised by the instrument when |
|---|---|
| `E_ARMED` | `arm` while its own recording is ARMED or RECORDING, or `mon.launched()` is TRUE |
| `E_NOT_ARMED` | `trigger` outside ARMED |
| `E_NOT_FROZEN` | a readout or print before FINISHED |
| `E_NOT_OWNER` | an owner-only call from another cog (§3.3) |
| `E_OWNER_RUNNING` | `adopt` while the owner's cog still runs |
| `E_FINISHED` | `finish` or `adopt` after a finish has begun on any cog |
| `E_NO_EXTENT` | `arm` before `setProgramEnd` (§3.4) |
| `E_NO_FIT` | the declared extent reaches `REC_NOTE` |
| `E_LAYOUT` | a layout other than the compiled one |
| `E_MODE_NOT_BUILT`, `E_TRIGGER_NOT_BUILT` | a mode or trigger the build did not compile (§3.5) |
| `E_NO_OUTPUT` | a print method with no output set |
| `E_NO_WATCHER` | `freezeAfter` with no watcher set: the window's start is still stamped, and the owner's `freeze()` freezes as the call returns, as `wirePost` does with no watcher (crc :3180-3197) |
| `E_RANGE` | `freezeAfter(dtUs)` with `dtUs < 0`, or a delay of 2^31 sysclks or more (§7) |
| `E_JOIN_TIMEOUT` | the owner's `freeze()` waited `JOIN_MS` and the watcher never answered; the owner froze, and the reading says `caller` |
| `E_ENGINE_REFUSED` | **every refusal made inside the engine.** The cause is in the engine's own `debug()` line (cog busy, no lock, launch timeout, late launch, lost cog, outstanding launch), printed on the arming cog if that cog is in `DEBUG_COGS` |

`E_LENGTH` and `E_BASE_ALIGN` cannot occur in phase 1: the instrument passes `REC_RING_BYTES` and the compiled base,
both constants. `E_COG_BUSY` is not reported separately: a `COGCHK(7)` made before `arm` can be overtaken before the
engine's own check, so the engine's answer is the only true one.

**From E1 (§9)** the engine returns a cause code, and `E_ENGINE_REFUSED` splits one-to-one onto today's refusal texts
(:538-555):

| Code | Refusal text |
|---|---|
| `E_BASE_ALIGN` | `msgFatalBase`, `msgBaseAligned` |
| `E_LENGTH` | `msgFatalCount` |
| `E_COG_BUSY` | `msgCogRefusedHead`, `msgCogBusy` |
| `E_ARMED` | `msgOutstanding` |
| `E_COG_LOST` | `msgCogLost` |
| `E_NO_LOCK` | `msgNoLock` |
| `E_LAUNCH_TIMEOUT` | `msgNoReport*` |
| `E_LAUNCH_LATE` | `msgLateStopped*` |

### 3.2 Methods

**Set-up (owner cog, before `arm`):**
- `setOutput(pEmit)`: a method pointer `emit(pLine)` called once per transcript line. `pLine` points to a
  zero-terminated line with no line end. With no output set, the print methods return `E_NO_OUTPUT`.
  - A method pointer is a LONG and carries no parameter check (P2KB `p2kbSpin2MethodPointers`), so the instrument
    calls it with exactly one argument.
  - The instrument tests it for 0 before every call.
  - A pointer into the parent (`@emit`) or into another child (`@serial.str`) is valid, since the pointer encodes
    the method and its VAR base.
- `setCogPrefix(bOn)`: on, each line starts with `Cog<n>  `, where n is the calling cog. Turn it on for an output
  that is not the debugger (§4).
- `setProgramEnd(addr, allowance)`: **required before `arm`** (§3.4). `addr` is an address known to lie at the end of
  the program's VAR, usually a VAR long of the top object. `allowance` covers the VAR above it and cog 0's stack.
- `setAnchors(anchorDat, anchorStk, hubBytes)`: the three caller notes (§1.4), written into `NOTE_ANCHOR_DAT`,
  `NOTE_ANCHOR_STK` and `NOTE_HUB_BYTES` by `dump`.
  - Defaults are 0, 0, 0.
  - The crc suite passes `@suite_stack, 0, 0` (crc :3474-3476).
  - Multihandle passes `@suite_stack, @suiteCog, @suiteCog + REC_STACK_SPAN` (multihandle :473-475), and calls
    `dumpHub()`.
- `setWatcher(cogId)`: names the cog the caller started on `watcherBody()` (§7). `finish` and `stop` stop that cog.
- `layout(code) : status`: selects the pin layout. Phase 1 accepts only the compiled layout (§6) and returns
  `E_LAYOUT` otherwise.

**The watcher's body (run by the caller's launch, not called):**
- `watcherBody()`: the timed-freeze loop (§7). The caller starts it on a cog of its choice with its own stack. For
  example: `utils.launchedOn(COG_HELPER_BASE, cogspin(COG_HELPER_BASE, rec.watcherBody(), stack))`. COGSPIN of a
  child object's method is documented (P2KB `p2kbSpin2Cogspin`: "Can be in current object or another object").
  The launch then goes through the caller's framework, so its cog map and stack registration see it. The instrument
  never starts a cog of its own.

**Arming and running (owner cog):**
- `arm(mode, trig, param, cog) : status`:
  1. checks the extent and fit (§3.4);
  2. fills the guard band where the program leaves it clear;
  3. zeroes the ring and fills the table with the fill byte;
  4. launches the engine.

  `cog` is −1 for the engine's fixed cog 7. A user cog id is a phase 2 item; in phase 1, −1 or 7 are accepted.
  A mode the build did not compile returns `E_MODE_NOT_BUILT` (§3.5). The calling cog becomes the owner.
- `trigger() : status`: starts recording (ring) or fires the one-shot (`TRIG_CALLER`).
- `mark()`: stamps the start of the window of interest (CT). The window's start is what `freeze_us` and `call_us`
  count from.
- `freezeAfter(dtUs) : status`: **stamps the window's start now** (replacing any earlier mark, as `wirePost` sets
  `wireGoCT` :3190-3191). It then posts a timed freeze `dtUs` after that stamp to the watcher.
  - With no watcher, it returns `E_NO_WATCHER` and keeps the stamp.
  - Out of range, it returns `E_RANGE` (§7).
- `cancelTimed()`: withdraws an outstanding timed freeze. If the freeze has already happened, it is kept.
- `freeze() : status`: the freeze made as the call under study returns. What it does depends on the calling cog.
  - **On the owner's cog** it stamps the end CT (`call_us`), as `wireClose` and `wireFreezeCaller` do
    (crc :3207, :3233). Then:
    - with a timed freeze outstanding, it runs the claim of §7: cancel, wait up to `JOIN_MS`, and record
      `BY_WATCHER` if the watcher froze first;
    - otherwise it freezes and records `BY_CALLER`.

    A recording already frozen is left as it is.
  - **On any other cog** it is a watcher's freeze. It sets the engine's flag (`mon.freeze()`, one long write
    :846) and stamps the CT into the watcher slot. The owner reads that slot at its own `freeze()` or `finish()`.
    At most one non-owner cog may freeze a recording. That cog is the declared watcher or one caller-written
    structural watcher.
- `adopt() : status`: makes the calling cog the owner. It is allowed only when the owner's cog has stopped
  (`COGCHK(owner) == 0`); otherwise it returns `E_OWNER_RUNNING`. After a finish has begun it returns `E_FINISHED`.
  This is the observer's path: it stops a suite that did not finish, then adopts and finishes (§3.3).
- `finish(msLimit) : status` (owner):
  1. **runs once**: a second call, from any cog, returns `E_FINISHED`. A finish cut off part-way, by its cog being
     stopped, is not repeated, and its partial transcript is what the log holds (crc :750-751, :3272-3275);
  2. stops the watcher, if any;
  3. if nothing froze, freezes `BY_END` and stamps the end and freeze CTs (crc :3287-3291);
  4. waits for done (`mon.waitDone`);
  5. computes the readings and health.

  The readouts are valid after it. **`finish` prints nothing.** The caller prints the software line first, then
  the label (§1.4).
- `stop()` (owner): reclaims the engine and the watcher from any state. It never touches the lanes itself; the
  engine's `waitDone` and `outstandingRefused` already return them.

**Live readouts (any cog, while recording):**
- `stage()`: the engine's `CTL_STAGE`.
- `segments()`: closed segments, from `CTL_SEGS`.
- `isFrozen()`.

These are what a caller-written structural watcher builds on: the FLUSH/NTH/LONG/DIAG_SECTOR modes of the audit
vehicle (:2091-2186) stay with that caller.

**Readouts after `finish` (any cog, read-only), ring mode:**
- `frozenBy()`, `freezeUs()` (freeze − start), `callUs()` (end − start);
- `segsInWindow()` and `guardJoined()` (each −1 when unknown, printed `na`);
- `wrapped()`, `ringExtent()` (bytes to dump), `metaLength()`;
- `guardOn()`, `guardChanged()`, `tableChanged()`, `stackIntact()`;
- `segment(i, pRec)` (copies one `{startPtr, startCT, lastPtr, lastCT}`);
- `sampleAt(offset)` (one ring byte, modulo the ring);
- `newestWindow(pStart, pLen)` (the on-target decoders' `CTL_STOPPTR`/`CTL_STOPLEN` view);
- `ringBase()`, `ringBytes()`, `tableBase()`;
- `lastError()` and `errorText(code)` (the DAT text, with any number rendered into the line buffer).

**Readouts after `finish`, one-shot mode** (what `SD_RT_clock_rate_tests` reads directly today, :766-785):
- `stageReached()` (`CTL_STAGE`; `STAGE_REDUCED` when the capture completed);
- `eventCount()` (`CTL_EVENTS`);
- `event(i)` (one reduced event long; decode it with `CH_*` and `EVENT_IDX_SHIFT`);
- `sampleAt(i)` (one raw sample).

**Transcript (owner cog, after `finish`):**
- `printLabel(seq, pTail)`: `REC CAPTURE seq=<seq> clk=<clkfreq> hp_init=<hp> `, followed by the caller's own
  `key=value` words.
  - The fields that describe the experiment (`id`, `row`, `arm`, `rep`, `win`, `dt_us`, `speed`, `hp`) belong to
    the caller. The instrument does not declare the driver.
  - `parse_label` is order-free (`rec_extract.py:606-614`).
  - The caller prints its software line (`[wire34] seq=…`, crc :3260) **before** this call (§1.4).
- `printReading(seq, wTarget)`: the exact `REC READING` words of the crc suite (crc :3458-3460), with `w_target=`
  set to `wTarget`.
  - The crc suite passes −1.
  - The audit vehicle passes its watcher's target segment, or −1 when the caller froze (audit :2005).
- `printHealth(seq)`: the exact `REC HEALTH` words (crc :3461, :3318).
- `dump(seq, suiteDone)`: fills the 16 notes, including the caller's three (`setAnchors`). It then prints
  `** REC META #$xxxx_xxxx:` and `** REC RING #$xxxx_xxxx:` with 16-byte rows. This is the crc `wireDump` and
  `wireHeading` (:3463-3509).
- `dumpHub()`: `** REC HUB #$len:` from $00000 for `hubBytes`. It is for a caller that set it, as multihandle does
  (:483).
- `printNoCapture(seq, reason, pTail)`: the label-less refusal and not-reached forms (:3301-3318).

### 3.3 The state machine

```
            arm ok                  trigger                 freeze / timed / finish(BY_END)
 IDLE ───────────────► ARMED ─────────────────► RECORDING ─────────────────────────────► FROZEN
  ▲   arm refused: stays IDLE,   (stage 0)                 (stage 1, 8, 9)                 (stage 10)
  │   lastError() says why                                                                    │ finish (once):
  │                                                                                           ▼ waitDone + readings
  └──────────────────────────────── stop() from any state ◄────────────────────────────── FINISHED
                                     arm() from FINISHED re-arms                          (readouts valid)
```

- `MODE_ONESHOT` runs ARMED → (trigger, or CS fall N, …) → DONE (`CTL_DONE`, reduced) → FINISHED.
- **Calls out of order return an error and change nothing:**
  - `trigger` outside ARMED → `E_NOT_ARMED`;
  - `arm` in ARMED or RECORDING → `E_ARMED`. This keeps the existing contract of `outstandingRefused` (:872): the
    standing launch is kept;
  - a readout before FINISHED → `E_NOT_FROZEN`;
  - a second `finish` → `E_FINISHED`.
- **Cog rules:**
  - The cog that calls `arm` owns the recording. `trigger`, `mark`, `freezeAfter`, `cancelTimed`, `finish`, `stop`,
    the set-up calls and the print methods from any other cog return `E_NOT_OWNER`. The line buffer and the
    window's stamps are single and live in DAT.
  - **Ownership moves only by `adopt()`, and only from a stopped owner.** The crc suite arms on cog 1. When the
    observer on cog 0 stops that cog, cog 0 finishes and dumps (crc :747-754). WIRE-41 C1 needs the same. Under the
    instrument, cog 0 calls `rec.adopt()`, `rec.finish(…)`, and the print calls. Requiring a stopped owner is what
    makes this safe without a lock: no other cog can be inside an owner-only call. If the owner was stopped
    mid-finish, `adopt` returns `E_FINISHED`, and the partial transcript stands, as crc :750-751 rules.
  - `freeze` may be called from any cog, with the single-writer rule of §3.2. `stage`, `segments` and `isFrozen`
    may be called from any cog.
  - The readouts may be read from any cog after FINISHED.
  - **A cog that prints must be in `DEBUG_COGS`** when the output is the debugger. A `debug()` on a cog outside the
    mask prints nothing, and nothing reports it (P2KB `p2kbSpin2DebugMask`, `debug_cogs_interaction`). The owner and
    any adopter print; the watcher and the engine's cog never do.

### 3.4 The fit check and the guard band

The fixed recorder region runs from `REC_NOTE` ($37F80) to $7BFFF. Everything the program holds must end below
`REC_NOTE`: its image, its VAR, and cog 0's stack.

**The default is refusal.** `arm` returns `E_NO_EXTENT` unless `setProgramEnd(addr, allowance)` was called.
Revision 1 proposed the address of a local on the arming cog as a default. That is unsound. A suite's arming cog
runs on a stack declared in DAT (`suite_stack`, crc :548, launched at :738). That stack lies inside the program
image, below VAR and below cog 0's stack, so a local's address says nothing about where the program ends. The
instrument cannot find the end of the top object's VAR by itself either. The caller must say where it is.

**The test** is the one `wireStart` makes (crc :3123-3126). The extent `addr + allowance` must be below `REC_NOTE`;
otherwise `arm` returns `E_NO_FIT` and nothing is armed. The crc suite passes `@wireVarMark` (a VAR long of the top
object, :697) and `WIRE_EXTENT_ALLOW` = 4,096 (:575).

**The guard band** is `$30000` up to `REC_NOTE`, 32,640 bytes, with fill byte $5A (crc :576-579).
- It is filled only when the extent lies below `$30000`, that is, where the program leaves it clear
  (crc :3127-3129). `guardOn()` reports it.
- `guardChanged()` counts the longs in it that are no longer $5A5A_5A5A (crc :3435-3439). With the band not filled,
  it is 0 and `guard_on=0` is printed (crc :3461).
- The band is the instrument's, not the caller's, so its base and fill are constants of the instrument.

Phase 2 (§9 E3) lets the caller supply the ring and table, which removes the fixed region.

### 3.5 Modes are a build choice in 1.8

The two capture cogs are compile-time alternatives (`#ifdef BUS_RECORDER`, :1042 and :1238). A program selects the
ring with `#define BUS_RECORDER` and `#pragma exportdef BUS_RECORDER` (`SD_RT_crc_validation_tests.spin2:405-406`).
- Both lines are needed: the pragma does not define the symbol in the file that holds it.
- A symbol is exported only once; a second pragma for it has no effect (P2KB `p2kbSpin2PragmaExportdef`).

The API is the same either way; asking for the mode not built returns `E_MODE_NOT_BUILT`.

**The instrument must compile in both builds.** `mon.freeze()`, `CTL_SEGS`, `CTL_STOPPTR`, `CTL_STOPCT`,
`CTL_STOPLEN` and every `REC_*` constant exist only under `BUS_RECORDER` (:394-403, :484-524, :834-858). The
instrument's ring code therefore sits under its own `#ifdef BUS_RECORDER`, and its one-shot readouts under `#else`.
A check_compiles entry compiles it in each build (§9 S1). The globs of `tools/check_compiles.sh` (:41-48) do not
reach `isp_*` objects.

Making both modes runtime would put the second capture cog in the engine. Unless that is guarded, every one of the 73
declarers gets it (§1.1). Idle declarers build the one-shot today, so the addition would be the recorder's code. **Its
size has not been measured.** The 492-byte figure (§1.1) is the one-shot cog's, from a stale map. The pad shows only
that the recorder's conditional sections are 97 bytes larger than the one-shot's (Q4).

### 3.6 Limits a user must know

These go into the API documentation and the example's header (§5). Every figure is at `MON_CLKFREQ` = 320 MHz
unless stated.

- **Ring capacity.** 245,760 samples (3,840 × 64 bytes, :513-515), at one sample per 2 sysclks (`REC_XFRQ`, :487).
  That is 491,520 sysclks of bus: 1.536 ms at 320 MHz, 2.458 ms at 200 MHz.
  - When the newest segment closed on silence, the last `REC_QUIET_CLKS / 2` = 80,000 bytes of the ring are idle
    tail (:171-174). Only about 165,760 samples, 1.04 ms at 320 MHz, are certain to be active bus before the stop.
  - Idle time between segments costs only the 128-byte margin (:107).
  - The table holds 2,048 segments (`REC_SEG_MAX`, :516). The ring holds at most `REC_RING_BYTES / REC_MARGIN` =
    1,920 of them (:516-517).
- **Segments open only on a CS or SCK edge** (`REC_SE_CS`, `REC_SE_SCK`, :504-507). A change on MOSI or MISO alone
  opens nothing. A card's busy release on MISO with no clock running is recorded only inside an open segment.
- **Blind time at a segment's opening:** the first sample is taken about 16 to 29 sysclks after the opening edge.
  On the one pass in 511 that also reads the freeze flag, it is about 47 (:162-166). That is one to two SCK periods
  at 25 MHz.
- **Blind time at a close:** about 150 sysclks (two QDIVs and the table writes). An edge in that time opens the next
  segment that much later (:166-168).
- **The quiet time is fixed in sysclks**, not in time. `REC_QUIET_CLKS = MON_CLKFREQ / 2_000` = 160,000 sysclks
  (:498) is 500 µs at 320 MHz and 800 µs at 200 MHz. It is a PASM immediate (:1092) until E2.
- **Program ceiling.** The program, its VAR and cog 0's stack must end below `REC_NOTE` = $37F80, which is 229,248
  bytes (:519-522). §3.4's check enforces this only with `setProgramEnd`.
- **Resources.** Cog 7 (`CAPTURE_COG`, refused if it is running, never taken from its owner, :620-623) and one
  hardware lock per launch (`LOCKNEW` :674; refused with none free, :551). In ring mode, a timed freeze adds the watcher's cog and stack.
- **`DEBUG_COGS` must exclude cog 7** (:193). The capture cog runs with the interpreter suspended and relies on no
  debug interrupt taking it (:1044-1047). An enabled cog takes a debug interrupt at every COGINIT
  (P2KB `p2kbSpin2DebugMask`).
- **P63 must not be the debugger's receive pin** in the Edge layout. P63 is SCK's monitor, so the program sets
  `DEBUG_PIN_RX = 54`, and P54 must be free on the board (:191-192; `RT_apparatus_busmon.spin2:104`).
- **Silent output.** A print from a cog outside `DEBUG_COGS` prints nothing, without error (§3.3).
- **One-shot readout.** One-shot captures are read through `stageReached`, `eventCount`, `event` and `sampleAt`
  (§3.2), not through the ring readouts.

---

## 4. Output path

**Decision: an injected output method; the instrument holds no `debug()` format string.**

The instrument renders each transcript line into one DAT line buffer, then calls the caller's `emit(pLine)` through a
method pointer (`p2kbSpin2MethodPointers`). A program on the debugger passes a one-line method,
`PRI emit(p) / debug(zstr_(p))`. A program on its own serial object passes that object's string writer.

**Why not `debug()` in the object:**
- **DEBUG data ceiling.** The compiler reports the ceiling on each listing's last line, and in this tree it is about
  10.5 KB, not 16 KB:
  - `SD_bus_capture.lst:1907`: "5_381 of 10540 bytes";
  - `SD_RT_error_injection_tests.lst:1642`: "753 of 10700";
  - `SD_RT_crc_validation_tests.lst:1518`: "615 of 10706".

  The table counts every literal `debug()` format string. Its byte overrun fails silently on hardware (memory: the
  DEBUG data cap). A transcript block in the object would put its strings into every recording program's count.
  With an injected method the instrument costs one record, the caller's `zstr_` line.
- **DEBUG_MASK.** `DEBUG_MASK` is per object. The sources disagree on whether a parent can set it.
  - P2KB (`p2kbSpin2DebugMask`, notes) says a parent can set it where it declares the object
    (`OBJ drv : "driver" | DEBUG_MASK = %1`).
  - The project's measurement of 2026-08-23 (memory: DEBUG_MASK per object) says that declaration fails with
    "Expected a symbol".

  The measurement predates the current compiler (v1.55.12), and a re-measure is owed (§12). An object with no
  `debug()` needs neither answer, so this design does not depend on it.
- **Independence.** A user who runs no debugger gets the transcript anyway.

**Why not hand the caller buffers to print.** The row and heading format already has one owner inside the framework,
`utils.dbgMemDump` (`isp_rt_utilities.spin2:2212-2222`). A framework caller handed the ranges would print through it,
not re-implement it (N4 of the review corrected revision 1 here). The cost of handing back lies elsewhere:
- a user without the framework writes the row formatter himself;
- the label, reading and health words, and the order the host needs (§1.4), still need one owner;
- the five copies of §1.3 are copies of exactly that sequence.

**The cost of the injected path, stated.** The instrument cannot use the framework, so it carries its own row
renderer: a second producer of the row format beside `utils.dbgMemDump`. Both are held to the host's one consumer
form, `render_dump`, by the S2 host cases (§8.1).

**The transcript contract is unchanged.** Through `debug(zstr_())`, the debugger adds the `CogN  ` prefix, and the
instrument's rows `$oooo_oooo: $hh, $hh, …` and headings `** REC META #$len:` are exactly `render_dump`'s
(`rec_extract.py:128-135`).
- On a non-debugger output, `setCogPrefix(TRUE)` makes the instrument write `Cog<n>  ` itself. `RE_HEAD`, `RE_ROW`
  and `RE_LABEL`, the three regexes that need it (§1.4), therefore match **without a parser change**. A timestamp
  prefix is optional in those regexes already (they use `search`, not `match`).
- The per-record length limit (about 388 characters fails) is far above the longest line. `REC READING` is under
  250 characters.

**Refusals.** In phase 1 the engine's 11 `debug()` lines still print, and the instrument reports `E_ENGINE_REFUSED`
(§3.1). From E1 they become codes. Callers that must keep the evidence in the log print `errorText(lastError())`.
`RT_apparatus_busmon` does this so its `.expect` lines keep their text.

---

## 5. The example program

**`src/regression-tests/SD_bus_recorder_example.spin2`** (Q6 asks whether it should go to `src/EXAMPLES`). It records
one ordinary driver session on the P2 Edge uSD socket. Its header carries the limits of §3.6.

1. **Configuration.**
   - It sets `DEBUG_PIN_RX` off P63 (to 54, as `RT_apparatus_busmon.spin2:104` does). The neighbour layout uses P63
     as SCK's mirror. A host's transmitter on P63 does no harm, since the mirror reads P61 through the input
     selector.
   - It sets `DEBUG_COGS` to include cog 0, which prints, and to exclude cog 7.
2. **Set-up.**
   - It starts the driver.
   - It calls `rec.setOutput(@emit)` and `rec.setProgramEnd(@varMark, ALLOW)`, with `varMark` a VAR long of the
     example.
   - It starts the watcher with `cogspin(NEWCOG, rec.watcherBody(), @watchStack)`, tests the result with `< 0`
     (P2KB `p2kbSpin2Cogspin`), and passes it to `rec.setWatcher`.
   - It calls `rec.arm(rec.MODE_RING, rec.TRIG_CALLER, 0, -1)`, all on cog 0.
3. **The session.** It calls `rec.trigger()`, mounts, and writes a 2 KB file. It then calls `rec.freezeAfter(300)`
   as the read-back starts, reads, and calls `rec.freeze()` as the read returns. The reading then says whether the
   watcher (300 µs) or the call's return froze it.
4. **The transcript.** It calls `rec.finish(1000)`, prints its own one-line software note, then
   `printLabel(1, @"id=example win=READ")`, `printReading(1, -1)`, `printHealth(1)` and `dump(1, TRUE)`.
5. **Closing.** It calls `sd.unmount()`, then `sd.stop()`, `rec.stop()` and `END_SESSION`.

It runs with `cd tools && ./run_test.sh ../src/regression-tests/SD_bus_recorder_example.spin2`. The user then runs
`python3 rec_extract.py <log>` and `cap_decode.py` on the extracted capture, and the header gives both lines. It needs
the BUS_RECORDER define and exportdef (§3.5). It formats nothing and writes one file in the root, so it needs a card
the user may write to.

It must be added by name:
- to `tools/check_compiles.sh`, whose globs (:41-48) reach only `SD_RT_*`, apparatus, diagnostic, EXAMPLES, UTILS and
  DEMO;
- to `release.yml` beside :136.

---

## 6. Pin layouts

**The neighbour layout, generalised.** The engine's routes are relative. A monitor pin with its smart mode off and a
`%AAAA` input selector of −3..+3 reads a neighbour. Any 8-aligned window `base` works when:
- the bus occupies `base+2` (MISO), `+3` (MOSI), `+4` (CS) and `+5` (SCK);
- `base+0`, `+1` and `+7` are free for the monitors (MOSI +3, MISO +1, SCK −2);
- CS, plain GPIO, is read directly.

The window base must be a multiple of 8, because the base lives only in D[22:20] (`modeFor` :781). The lanes stay
`CH_MASK` $93 = {MOSI 0, MISO 1, CS 4, SCK 7}, which is `cap_synth.py` `LAYOUT_BASE56` (:102-109). Any base therefore
decodes with the same layout.

| Layout | Window | Bus | Monitors | Fits |
|---|---|---|---|---|
| `LAYOUT_EDGE` | 56 | P58 MISO, P59 MOSI, P60 CS, P61 SCK | P56, P57, P63 | the Edge socket (compiled today) |
| `LAYOUT_HEADER` | 16 | P18 MISO, P19 MOSI, P20 CS, P21 SCK | P16, P17, P23 | the project's external header (`SD_RT_mount_tests.spin2:330-334`), unchanged |
| `LAYOUT_LANDED` | 48 | the user wires four free pins | P48..P55, pads at bus − 8 | `MON_LANDED_PADS` (:28-49) |

`LAYOUT_HEADER` is the user case: it gives `SD_PINS_EXTERNAL` builds a recorder, which today they cannot have
(`src/regression-tests/README.md:513`).

**Phase 1** compiles one layout, chosen as now by exportdef (`MON_LANDED_PADS`). `LAYOUT_HEADER` would be a new
exported symbol. The exportdef rules that apply:
- An exported symbol reaches every descendant, so the engine under the instrument sees it as a direct child does
  (P2KB `p2kbSpin2PragmaExportdef`).
- The top file needs its own `#define` if it tests the symbol itself.
- It is exported once.

The symbol is then the same in every declaration, so the singleton holds. `layout()` refuses any other layout.

**Phase 2** makes the layout runtime (§9 E2):
- The recorder's WRPIN set-up and release move into Spin2 (`captureEntry`, `releaseLanes` :984).
- `SETSE1/2` take the CS and SCK numbers from a register loaded before the loop. The recorder has no free register
  inside the loop, but these are set-up instructions, so the loop's registers are untouched.
- The one-shot keeps the pin numbers in its free PR registers.

---

## 7. Triggers

**Said plainly: 1.8 gains no new on-bus trigger.** Every trigger that phase 1 offers exists in the engine today.

What phase 1 delivers:
- **The ring recorder, with five ways to end or bound a window.** None of them is new PASM:
  - the caller's trigger;
  - the mark;
  - the caller's freeze;
  - the timed freeze through a watcher cog, the audited W34 path;
  - the end freeze.
- **The one-shot,** with the caller's trigger and the CS-fall-N it compiles from `ARM_CS2`/`ARM_CS3`. The `ARM_*`
  build flags must be exported alike in every declaration, or the singleton breaks.
- **The rest of the instrument:**
  - the readouts and the transcript of §3.2, in one place;
  - the observer hand-off;
  - the fit check;
  - the example;
  - the apparatus exercise.

Runtime CS-fall-N, busy release, init clocks, burst delay and the CT1 timed freeze are phase 2.

| Trigger | Mode | Mechanism | Phase |
|---|---|---|---|
| Caller (now) | both | `trigger()` (:704) | 1 |
| CS fall N | one-shot | today `ARM_CS2/3`, `CS_ARM_NTH` (:357-363); runtime N in a PR register | 1 (compiled N) / 2 (runtime) |
| Busy release, init clocks, burst | one-shot | today `ARM_AT_*`; runtime in PR registers | 2 |
| Mark | ring | a CT stamp in the instrument's DAT; no PASM | 1 |
| Caller freeze | ring | `mon.freeze()` (:836) | 1 |
| Timed freeze N µs after its post | ring | **a**: watcher cog (today's audited W34 path); **b**: the capture cog's CT1 event | **a** in 1, **b** in 2 (Q2) |
| End freeze | ring | `finish()` | 1 |
| Structural (segment count, long segment, flush) | ring | the caller's own watcher, built on `segments()`, `stage()` and `freeze()` | stays with the caller |

**Timed freeze: (a) against (b).**

**(a) Watcher cog.** It is lifted from the crc suite (:3143-3219).
- **Who launches it.** The caller starts `rec.watcherBody()` with COGSPIN through its own framework, then calls
  `rec.setWatcher(cog)` (§3.2). The framework records the launch (`utils.launchedOn`) and registers the stack
  (`utils.prepWorkerStacks`, crc :3149-3152), so the suites keep their stack judging. The instrument depends on no
  framework.
- **Its cost:**
  - a cog;
  - a stack of 160 longs (`WIRE_WATCH_STACK_LONGS`, crc :567), the caller's.
- **It prints nothing.** It therefore needs no place in `DEBUG_COGS` (§10).
- **The mailbox, with one writer per field** (crc :649-660). The owner writes the request fields, then `wReq` last.
  The watcher writes `wResult` and `wFrozeCT`, then clears `wReq` last.
- **The claim between the two freezes** (crc :3199-3218). The owner's `freeze()`:
  1. stamps the end CT;
  2. sets `wCancel`;
  3. waits up to `JOIN_MS` (200 ms, `WIRE_JOIN_MS` crc :580) for `wReq` to clear;
  4. reads `wResult`.

  If the watcher froze, the reading is `BY_WATCHER` with the watcher's CT. Otherwise the owner freezes, now, and
  records `BY_CALLER`. The watcher's test of `wCancel` and its freeze are not one act. It can freeze after the
  owner has set the cancel, and the protocol still sees it, because the owner reads the result only after the
  watcher has published it. If the join times out, the owner freezes, records `BY_CALLER`, and sets
  `E_JOIN_TIMEOUT`. A late freeze by the watcher then changes nothing in the engine, since its flag is already set.
- **The end stamp.** The owner's `freeze()` takes it as the call returns. `call_us` is the end minus the window's
  start (crc :3207, :3458), and the host reads it on the read lines (`capture_inventory.py:1201, :2127`).
  `freeze_us` is the freeze CT minus the start. For `BY_WATCHER` that freeze CT is the CT the watcher took just after
  it set the flag (crc :3176-3177). The engine's own `CTL_T1` records when the freeze took effect and the FIFO was
  flushed.
- **Range checks on `freezeAfter(dtUs)`:**
  - The delay is computed as `muldiv64(clkfreq, dtUs, 1_000_000)` (P2KB `p2kbSpin2Muldiv64`). The crc suite's
    `clkfreq / 1_000_000 * dtUs` (:3189) truncates the clock to whole MHz, which is exact at 320 MHz and short at a
    clock that is not a whole number of MHz.
  - A negative `dtUs` is refused with `E_RANGE`.
  - So is a delay of 2^31 sysclks or more, about 6.7 s at 320 MHz. The watcher's test `getct() - wGo >= wDt`
    (:3174) is a signed comparison, so such a delay would read as already past.
- **Its precision** is the Spin2 poll loop (µs), plus up to 511 × 10 sysclks (16 µs at 320 MHz) of the QUIET loop's
  freeze-poll latency (:1117-1127).

**(b) CT1 in the capture cog.** It needs no extra cog and no stack.
- `freezeAfter` writes the deadline CT into a free control-block long (index 14 or 15; `CTL_LONGS` is 16 and the
  recorder uses 0..13, :398-403). It then sets the freeze long to "timed".
- On the next freeze read, the cog runs `RDLONG tmp, deadline` and `ADDCT1 tmp, #0`. CT1 then holds the target, and
  the flag is set whenever the MSB of CT − CT1 is 0. ADDCT1 clears the flag (P2KB `p2kbPasm2Addct1`).
- `POLLCT1 WC` joins the ACTIVE and QUIET loops. A deadline already past freezes at once. The cog records the CT of
  the freeze it actually made.

**The hazards (b) must clear (E3):**
- **No register is free.** The 4 parameters and 12 locals fill all 16 inline-reachable longs, and PR0..PR7 all carry
  state (:1053-1062). `tmp` is free again straight after the ADDCT1, but every new instruction must fit in the loops'
  existing registers. The cog's code area is limited ($000..$11F).
- **Deadline 0.** The control block is cleared to 0 at `arm` (:604). An ADDCT1 on a deadline long that was never
  written sets CT1 = 0. The flag then reads set for the half of the CT range where CT's MSB is 0, which is a spurious
  freeze. CT1 must be loaded only after the "timed" value is seen in the freeze long. 0 is also a legal CT (the
  reason T0 and T1 start at −1, :602-606), so 0 cannot mean "no deadline" either.
- **The 2^31 horizon.** A deadline 2^31 sysclks or more ahead reads as past, so the same `E_RANGE` bound applies.

(b) is a PASM change in a loop that is register-saturated and timing-audited. It therefore needs a deep and an
adversarial audit, and a hardware exercise (§8.2), before any capture relies on it.

**The `frozen_by` word.** The grader accepts `caller` and `watcher` (`capture_inventory.py:1523-1540`). (a) keeps
printing `watcher`. (b) must not, since no watcher exists and output that misdescribes the code is a user-affecting
defect. It prints `timed`, and the grader adds `timed` to the timed-freeze class in the same step (Q2).

---

## 8. Testing

### 8.1 Host self-tests (container, no hardware)

`tools/test_rec_extract.py` gets producer-form cases:
- lines exactly as the instrument renders them through the debugger;
- the same lines with the instrument's own `Cog<n>  ` prefix and no timestamp;
- the same rows as `utils.dbgMemDump` renders them, so the two producers of the row format (§4) are held to one
  form;
- a label assembled from `printLabel`'s fixed words plus a caller tail, after a software line;
- the `na` reading, and a reading with a non-negative `w_target`;
- notes with non-zero `NOTE_HUB_BYTES` and both anchors, and a `REC HUB` block.

Each case must parse to the same Meta, segments and fields as today's `render_dump` output.
`test_capture_inventory.py` gets:
- a `frozen_by=timed` case when (b) lands;
- a case where a W34 log graded today grades unchanged after the crc migration.

### 8.2 The hardware exercise: `src/regression-tests/apparatus/RT_apparatus_recorder.spin2`

This apparatus probe uses no driver and no card I/O. Its body drives a known pattern on the bus pins as plain outputs:
- MISO is never driven;
- CS is high except inside the pattern;
- MOSI is held high throughout, so no byte on the bus carries a command's start bit (a 0).

**The socket.** Unlike the busmon probe, this probe drives CS, MOSI and SCK. The busmon probe drives only the
monitor pins P56 and P57, and it touches no card (`RT_apparatus_busmon.spin2:76-91`). So the sheet says which
of two conditions holds for each run:
- **No card seated** (recommended).
- **Or a card the pattern leaves idle.** A card that sees only clocks with MOSI high receives no command. A card left
  in SPI mode by an earlier program drives MISO while CS is low, and the probe never drives MISO, so the two never
  contend.

The busmon probe's own assumption, that nothing holds P58 or P59 at the driven level (:86-88), applies to the
monitor reads here too.

Its tests:
1. **Lifecycle and refusals through the API:** every phase-1 error code and its `errorText`, reached in the busmon
   probe's way (:27-65). This includes `E_NO_EXTENT`, `E_NO_FIT` (a declared extent at `REC_NOTE`), `E_RANGE` and
   `E_NO_WATCHER`.
2. **Segments:** N bursts separated by more than the quiet time give N segments, at the CT spacing the probe drove.
   A MOSI-only change opens none.
3. **Caller freeze:** the stop CT falls between the probe's CT before and after the call.
4. **Timed freeze:** `freezeAfter(d)` for d in {50, 300, 1000} µs. The freeze CT minus the deadline is measured and
   reported, (a) and then (b) against the same bound. A deadline already past freezes at once. The claim is exercised
   with the call returning before, at, and after the deadline.
5. **The hand-off:** the owner's cog is stopped by the probe's observer, which then calls `adopt` and `finish`.
   `adopt` with the owner still running returns `E_OWNER_RUNNING`. A second `finish` returns `E_FINISHED`.
6. **Readouts against the driven pattern:** `segsInWindow`, `guardJoined`, `wrapped`, `ringExtent`, `newestWindow`,
   `sampleAt`.
7. **The transcript, decoded by the host in the probe's `.expect` check, gives back the driven pattern.** It is
   printed through `emit`, a method pointer into the probe, which exercises the pointer across objects.

Its `.expect` and a `tools/run_apparatus.sh` line follow the busmon probe's (`run_apparatus.sh:329-332`). The edits
that revision 1 waited on landed in `64347f31`, so the line can be added against the committed runner.

### 8.3 The audit pair

- **The code audits.** Every logic step gets a deep and an adversarial audit, recorded in
  `tools/suite_audit_ledger.tsv`.
- **The graders.** For each migrated recording program, one bench run of an audited window is graded by
  `capture_inventory.py` and `bus_audit.py`, and must give the same verdicts as its last audited run on the same
  card: W34 for the crc suite, an audited scenario row for the audit vehicle.
- **The default-build identity check.** For steps that must not reach default builds (§9 S1-S6), the `.bin` hash of
  every default build is compared before and after. The arbiter runs it with the gates.

---

## 9. Build plan

Each step is one commit. The arbiter runs the gates after each step. "Logic" means a deep and an adversarial audit.
The project dispatches one task at a time (`arbiter-serial`). "Independent" below means the order is free, not that
two steps run at once.

| Step | What | Files | Audit | After |
|---|---|---|---|---|
| **S1** | The instrument. Contents are listed below the table | `src/regression-tests/isp_bus_recorder.spin2` (new), or the guarded block in `isp_bus_monitor.spin2` (Q1); the comment fix in `isp_bus_monitor.spin2`; `tools/check_compiles.sh` | logic + deep (gate configuration) | Q1, Q3 answered |
| **S2** | Host producer-form cases (§8.1) | `tools/test_rec_extract.py` | deep | S1 (renders fixed) |
| **S3** | The apparatus exercise (§8.2) with its `.expect`; the runner line | `src/regression-tests/apparatus/RT_apparatus_recorder.spin2`, `.expect`, `tools/run_apparatus.sh` | logic | S1 |
| **S4** | The example (§5), its check_compiles entry, its release line, and the README section that documents the API and §3.6 | `src/regression-tests/SD_bus_recorder_example.spin2`, `tools/check_compiles.sh`, `.github/workflows/release.yml`, `src/regression-tests/README.md`, `.release/` README if it carries the section | deep (example) + doc audit | S1; independent of S5/S6 |
| **S5** | The crc suite on the instrument: `wireStart` … `wireHeading` (:3106-3510) become instrument calls; cog 0's finish becomes `adopt` + `finish`; the `#w34*` entries (`check_compiles.sh:63-66`) unchanged; the default build unchanged by hash | `SD_RT_crc_validation_tests.spin2` | logic + one W34 bench run graded as §8.3 | S1, S3 |
| **S6 = #41 C1** | WIRE-41 C1 built on the instrument: the `#error` chain, the flags, `setProgramEnd`, `mark`/`freezeAfter(300)`/`freeze`, cog 0's `adopt` + `finish`, the `[wire41]` line before the label, the label tail. No wire routines are copied, so C1's audit scope shrinks to the suite's own block | `SD_RT_error_injection_tests.spin2` | logic | S1, S3; independent of S5 |
| **S6' = #41 C2** | The three check_compiles entries, unchanged from the WIRE-41 design §9 | `tools/check_compiles.sh` | deep (gate configuration) | with S6 |
| **E1** | Engine refusals become codes; the engine prints nothing; `E_ENGINE_REFUSED` splits (§3.1); `RT_apparatus_busmon` prints `errorText` so its `.expect` text holds; every program's image moves once | `isp_bus_monitor.spin2`, `RT_apparatus_busmon.spin2` and its `.expect` files | logic + full compile matrix + apparatus run | S5; **before the final certification seal, or after 1.8 (Q7)** |
| **E2** | Runtime quiet clocks (from the control block, `clkfreq` at arm, in place of `##REC_QUIET_CLKS` :1092) and runtime layout (§6). `MON_CLKFREQ`'s override in `SD_bus_capture` is retired. The `oneShotPad` is re-sized from both builds' maps (:556-562) | `isp_bus_monitor.spin2`, `SD_bus_capture.spin2` | logic + S3 re-run on both layouts that can be wired | E1; same window as E1 (Q7) |
| **E3** | CT1 timed freeze (§7 b, with its hazards) and the `timed` word in the grader; the caller-supplied ring and table | `isp_bus_monitor.spin2`, the instrument, `tools/capture_inventory.py`, its tests | logic + S3 timing test | E2, Q2 |
| **M1** | The audit vehicle on the instrument (Q5: the readings semantics change) | `diagnostic-tests/SD_bus_transaction_audit.spin2` | logic + one graded scenario run | S5, its pending edits landed |
| **M2** | Multihandle's `go()` dump on the instrument (gains `#$len`; `setAnchors` + `dumpHub`) | `SD_RT_multihandle_tests.spin2` | logic | S5 |
| **M3** | The erase and tail probes' `sampleAt`/`findCsEdge`/`wireView` on `sampleAt`/`newestWindow` | the two probes | deep | S1 |
| **M4** | The window proof; then `SD_bus_capture` and the clock-rate suite's one-shot (on `stageReached`/`eventCount`/`event`), last | the three | logic | E2 |

**S1 contents:**
- the API of §3, including `setProgramEnd` and the guard band (§3.4), `setAnchors`/`dumpHub`, `adopt` and the
  once-only `finish`;
- the injected output;
- the readouts lifted from the crc suite with its semantics (newest-first, `na`), plus the one-shot readouts;
- the watcher-backed `freezeAfter` through `watcherBody`/`setWatcher` and the claim;
- the phase-1 error codes (§3.1);
- the ring code under `#ifdef BUS_RECORDER` and the one-shot code under `#else`, so the instrument compiles in both
  builds (§3.5);
- two `tools/check_compiles.sh` entries that compile it in each build. The globs (:41-48) do not reach `isp_*`
  objects;
- **the garbled engine comment at `isp_bus_monitor.spin2:191-192`.** It reads "so P63 is not the debugger's receive
  pin and clock-frequency repository". It becomes: P63, the debugger's default receive pin, is SCK's monitor in the
  neighbour layout, so the program moves the receive pin to P54, which must be free on the board. It is a comment in
  a shipping file, so it is a user-affecting defect, fixed in this step. The fix changes no binary.

The engine's code is unchanged in phase 1, and its refusal lines still print.

**Where #41 slots in.** C1 and C2 are S6 and S6'. They need S1, the instrument, and S3, its exercise on hardware.
They do **not** wait for S5, the crc migration, or for any engine step. S1 must carry what C1 depends on (§10):
- the observer hand-off;
- `setProgramEnd`;
- printing that leaves the label after the caller's software line;
- the watcher that prints nothing.

C3-C7 of the WIRE-41 plan are unchanged. C3's grader rules then see the instrument's lines, which are the crc suite's
lines.

**Compile and hub risk per step:**
- **S1-S4, S6.** These reach no default build: the instrument is declared, or its symbol exported, only under a
  recording flag. The hash check of §8.3 shows it.
- **S5.** The WIRE_34 build trades the suite's own wire routines for the instrument's image. The top object comes
  first in hub (`RT_apparatus_busmon.map:20,38`), so the driver's address moves in that build, as it already does
  today from the `#ifdef` block. The net size is not measured (§12).
- **E1, E2.** These move the engine image in all 73 programs.
  - E2's recorder changes reach idle declarers too: `oneShotPad` holds the one-shot build at the recorder build's
    size (:556-562), so any recorder growth grows the pad.
  - The evidence the steps carry, the compile matrix and the apparatus run, shows that the programs compile and
    that the engine behaves. It does not show how 73 programs run.
  - The project runs **one certification at the final seal** (`RELEASE-STATUS.md:46-47`), and compilation structure
    is an instability axis (memory: compilation structure).
  - **So E1 and E2 land inside the fix set, before the final certification seal, where that certification covers
    them, or after 1.8 ships. Never after the seal.** They also land after the bench captures that are compared
    across builds (#41, the card investigations) have been taken. Otherwise a capture before and a capture after
    differ in compilation structure as well as in what they study.
  - When they land, the fsck_tests and fsck_guards headroom (2,176 and 2,380 bytes) is re-read from their listings.
  - **E1 shrinks the engine:** it drops 11 `debug()` records and the long texts move to the instrument, so it
    lowers the DEBUG count in every program.
- **E3.** A PASM change in the ring loop, under `BUS_RECORDER`. The risk is timing, covered by S3. Through the pad,
  it is also the size risk of E2.

---

## 10. What changes for WIRE-41

- **C1** keeps its order of calls (`WIRE-41-RECORDING-DESIGN-2026-12-04.md:430-436`):
  - `wireMark()` becomes `rec.mark()`;
  - `wirePost()` becomes `rec.freezeAfter(WIRE_DT_US)`. As `wirePost` does, it stamps the window's start at the
    post, so `freeze_us` and `call_us` count from the post, not from the mark (crc :3190-3191);
  - `wireFreezeCaller()` (and `wireClose()` where it is used) becomes `rec.freeze()` on the suite cog. With a
    timed freeze outstanding, that runs the claim of §7, so a W41h window records `watcher` or `caller` correctly;
  - `wireFinish(1)` becomes `rec.finish()`, followed by the `[wire41]` software line and then the print calls;
  - **cog 0's `wireFinish(0)` becomes `rec.adopt()` + `rec.finish()` + the prints**, guarded as crc :752 guards it
    (B1). WIRE-41 C1 lists "`go()`'s observer and cog 0's `wireFinish(0)`" (:428), and this is that path.

  The "copied from the crc suite" line (:437-438) is dropped.
- **The fit.** C1 calls `rec.setProgramEnd(@wireVarMark, WIRE_EXTENT_ALLOW)` before `arm`. The suite cog runs on a DAT
  stack, so no default applies (§3.4).
- **The software line.** `software_line` looks for the literal `[wire34]` (`capture_inventory.py:965`). A `[wire41]`
  line needs that host rule widened, which is WIRE-41 C3's grader work. The instrument's part is only the order:
  `finish` prints nothing, so the suite's line precedes the label.
- **The W41h watcher** is the instrument's (a), started by the suite on cog 3 (`COG_HELPER_BASE`,
  `isp_rt_utilities.spin2:138`) through `utils.launchedOn` with its registered stack. **`DEBUG_COGS` stays
  `%0000_0011`** (`SD_RT_error_injection_tests.spin2:147`). The watcher prints nothing, and cog 0, which prints after
  `adopt`, is already in the mask. That answers WIRE-41 §15's open item (:468). Adding cog 3 would give it a debug
  interrupt at its COGINIT for no output.
- Q1 of WIRE-41 is answered by this ruling.

---

## 11. Risks

| Risk | Where | Mitigation |
|---|---|---|
| The instrument forks a second engine image | any program that overrides the engine | §2 rule: no override at any declaration; `SD_bus_capture` excluded until E2; the `.map` SUMMARY image count is read at S5 |
| A finish runs on two cogs at once | the observer path | `adopt` only from a stopped owner; `finish` once (§3.3); S3 test 5 |
| A program reaches the recorder's notes unseen | every arming program | refusal unless `setProgramEnd` (§3.4); `guard_on` printed |
| Output lost from a cog outside `DEBUG_COGS` | adopter, example | §3.3 and §3.6; the example's mask; S3 prints from both cogs |
| The readings change meaning for the audit vehicle | M1 | Q5; one graded run before and after |
| `guard_joined=na` grades INVALID where a guard is required | `capture_inventory.py:1542` | the same as today's crc behaviour; documented in the API; S2 case |
| Rendering text costs more bytecode than `noteValues*` calls | S1, S5 | measured at S5 from the WIRE_34 listing; the recording builds are far from the limit (error injection: 353,160 B headroom) |
| Two producers of the row format drift | S1 | S2 holds both to `render_dump` |
| Engine steps move 73 images outside a certification | E1, E2 | land before the final seal or after 1.8, never between (§9, Q7) |
| CT1 is touched by something else on the capture cog, or armed on a zero deadline | E3 | the capture runs inside inline PASM where the interpreter does not run; CT1 loaded only after "timed" is seen (§7); the S3 timing test is the proof |
| `oneShotPad` stops equalising the builds after an engine edit | E1, E2, E3 | the pad's own instruction (:557-561): re-size from both maps |
| The method pointer to a caller method from a child | S1 | documented (P2KB `p2kbSpin2MethodPointers`); exercised by S3 test 7 |

---

## 12. Not checked

- **The instrument's code size** and the WIRE_34 build's OBJ/VAR and DEBUG figures before and after S5. No build was
  made.
- **The engine image size now, and the recorder cog's size at all.** The map used is from 2026-11-21, older than the
  11-28 source edit. The 492-byte figure is the one-shot cog's. The recorder's is known only as "97 bytes more in its
  conditional sections" (§1.1).
- **Whether the Spin2 interpreter uses CT1** on a cog it runs on. The design depends on it only for the window of
  inline PASM, where the interpreter is not running.
- **Free longs in the capture cog's code area** for the `POLLCT1` additions (E3).
- **`DEBUG_MASK` from a parent.** P2KB says a parent can set it at the OBJ line. The project's 2026-08-23
  measurement says "Expected a symbol". The re-measure at the current compiler (v1.55.12) is owed. The design avoids
  depending on either.
- **COGSPIN of a child object's method from the parent** (`cogspin(c, rec.watcherBody(), stack)`). P2KB documents
  it, but it was not built here. S3 exercises it.
- **The uncalled-method measurement** was one build shape (a child of the top object, a DEBUG build, pnut-ts
  v1.55.12). Code removed by the preprocessor costing nothing is true by construction and was not measured.

Closed since revision 1 (P2KB):
- `#pragma exportdef` reaches grandchildren ("propagation is recursive", `p2kbSpin2PragmaExportdef`). The pragma does
  not define the symbol in its own file, and a symbol is exported once.
- Method pointers to another object's method are supported (`p2kbSpin2MethodPointers`):
  - a pointer is a LONG that encodes the method and its VAR base;
  - calls through it have no parameter check;
  - `:N` gives the result count when the call is used in an expression;
  - a null check comes before every call.

---

## 13. Questions for Stephen

Seven questions, asked one at a time in this order. Each is stated so it can be answered from cold.

**Q1. Where does the instrument live?** The ruling says "`isp_bus_monitor.spin2` owns the trigger modes and readout"
(`RELEASE-STATUS.md:40-41`). The readouts, triggers and transcript are about 400 lines of Spin2 today. A measurement
(§1.1) changed the question. pnut-ts keeps a method nothing calls (an uncalled 125-line method cost 928 bytes), so
unguarded code in the engine costs all 73 declarers. Code behind a preprocessor symbol they do not define costs them
nothing. The tightest suites, fsck_tests and fsck_guards, have 2,176 and 2,380 bytes of hub left.
- *One object, unguarded.*
  - Pro: one file; no build flag.
  - Con: every one of the 73 programs pays for the instrument in hub, about 400 lines of code against 2 KB of
    headroom in the tightest two.
- *One object, guarded:* the instrument inside `isp_bus_monitor.spin2` under its own symbol (`BUS_INSTRUMENT`,
  defined and exported by recording programs). The engine already guards its recorder this way (:394, :416, :834,
  :1042).
  - Pro: idle programs pay nothing, and their binaries do not change. One file for the user. It matches the ruling's
    wording.
  - Con: every instrument change is an edit to the audited PASM file. That file reached a clean audit only at its
    fourth certification round (`tools/suite_audit_ledger.tsv:317-648`), and each such edit reopens its audit
    scope. The file grows from about 1,560 lines to about 2,500. A recording program must define and export one more
    symbol.
- *Two objects:* a new `isp_bus_recorder` that declares the engine.
  - Pro: idle programs pay nothing. The audited engine is untouched by instrument work, so audits stay apart. No
    declaration, README row or release line is renamed.
  - Con: the user sees two files. It departs from the ruling's wording, which names the engine file as the owner.
    The singleton rule (no override at any declaration) must hold across both.
- *Recommended:* two objects. The reason is audit separation, not hub, since the measurement removes the hub
  argument for both guarded options. Because this departs from the ruling's words, it is yours to confirm.

**Q2. The timed freeze: a watcher cog, or the capture cog's own timer?**
- *Watcher cog (today's W34 path).*
  - Pro: it is audited and graded already, and needs no PASM change. The caller launches it through its own
    framework, so stack judging is kept.
  - Con: it costs the user a cog and a 160-long stack. Its precision is microseconds plus up to 16 µs of poll
    latency.
- *The CT1 event in the capture cog.*
  - Pro: no extra cog, and precision in tens of nanoseconds.
  - Con: a PASM change in an audited ring loop that has no free register. Its known hazards (a zero deadline, the
    2^31 horizon, §7) must be closed. It needs a deep and an adversarial audit and a bench timing test. The
    transcript word must change from `watcher` to `timed`, with a grader change. It also moves every idle image
    through `oneShotPad` (§9).
- *Recommended:* ship the watcher in phase 1, so #41 is not delayed. Replace it with CT1 in phase 2, once the
  apparatus timing test passes, in the same window as the other engine steps (Q7). Print `timed` from then on, and
  teach the grader both words.

**Q3. How the instrument prints.**
- *An injected output method (recommended).* The caller passes `emit(pLine)`; the instrument renders the lines.
  - Pro: no DEBUG-data cost and no `DEBUG_MASK` question. It works without the debugger. The host contract is
    unchanged, because the instrument writes the `CogN` prefix for the three regexes that need it when no debugger
    adds it.
  - Con: the caller writes a one-line method. The instrument carries its own number and row formatter: a second
    producer of the row format beside the framework's `dbgMemDump`, held to the host's form by host tests.
- *`debug()` inside the object.*
  - Pro: no caller code.
  - Con: its format strings count against every recording build's DEBUG data ceiling, about 10.5 KB in this tree's
    listings, which fails silently when overrun. It is tied to the debugger. Whether a parent can set its mask is
    disputed (P2KB against a project measurement).
- *Buffers and ranges the caller prints.*
  - Pro: the smallest object. A framework caller prints rows through the one existing `dbgMemDump`, so the row
    format keeps one producer.
  - Con: a user without the framework writes the formatter. The label, reading and health words and their order,
    which the host depends on, return to every caller. Five copies of that sequence exist today.

**Q4. Ring and one-shot: build-time or runtime choice in 1.8?**
- *Build-time (recommended for 1.8).* A program defines and exports `BUS_RECORDER` to get the ring, as today.
  - Pro: no engine growth in the 73 programs.
  - Con: a user flips a define to change mode, and the other mode's calls return `E_MODE_NOT_BUILT`.
- *Runtime.*
  - Pro: one build does both.
  - Con: both capture cogs in the engine, unless guarded. Idle programs build the one-shot today, so they would gain
    the recorder's code, **whose size is unmeasured**. The pad shows only that it exceeds the one-shot's
    conditional code by 97 bytes. The one-shot cog alone is 492 bytes by a stale map. The tightest suites have about
    2 KB.

Recommended: build-time now. Runtime is filed as backlog, and measuring the recorder's size is its first step.

**Q5. Which readings meaning wins when the audit vehicle migrates?** Its `readings()` walks oldest first and joins
the guard on any older segment reaching the window. The crc suite walks newest first, ages every time against the
stop, and prints `na` when the window or the table outruns it.
- *The crc meaning (recommended).*
  - Pro: it is correct across CT wrap and table wrap, and it is the one #41 will use.
  - Con: the audit vehicle's `guard_joined` can now print `na`, which grades INVALID where a guard is required. One
    graded run must show no verdict moves.
- *Keep both, selected by a parameter.*
  - Pro: no change to the audit vehicle's readings.
  - Con: two meanings of one word in one instrument.

**Q6. Where the example lives in 1.8.**
- *Next to the object in `src/regression-tests` (recommended, per the ruling).*
  - Pro: the include path is already there, and it runs with `run_test.sh`.
  - Con: users look in `src/EXAMPLES` first, and it needs an explicit check_compiles entry.
- *`src/EXAMPLES`.*
  - Pro: users find it there, and it is globbed by the gate.
  - Con: the EXAMPLES README's `pnut-ts -I ..` (`src/EXAMPLES/README.md:12`) would not find the instrument, which
    lives in the test tree.

**Q7. When do the engine steps land: before the final certification seal, or after 1.8?** Three steps change the
engine:
- E1: refusals become codes;
- E2: runtime quiet time and runtime pin layout;
- E3: the CT1 timed freeze.

Each moves the compiled image of all 73 programs that declare the engine. E2 and E3 do so even though they change the
recorder, because `oneShotPad` keeps the one-shot build at the recorder build's size. The evidence the steps carry,
the compile matrix and the apparatus run, shows that the programs compile and that the engine works. It does not show
how 73 programs run. The close-out plan runs **one certification at the final seal**, and compilation structure is a
known instability axis here.
- *Before the final seal, inside the one fix set.*
  - Pro: a user with the external header (P18-P21) can record without a rebuild flag, and `SD_PINS_EXTERNAL` builds
    gain a recorder. Refusals become codes, and the instrument's `E_ENGINE_REFUSED` splits into causes. The final
    certification covers the moved images.
  - Con: the steps must land after #41's capture and the card investigations' compared captures. Otherwise those
    captures differ in build structure as well as in what they study. E2 needs both layouts wired at the bench. If
    the fix set closes first, the steps miss 1.8.
- *After 1.8.*
  - Pro: 1.8 ships on the engine that is audited today, with no image moved after its discovery runs.
  - Con: in 1.8, users pick the layout by exportdef, phase 1 refuses any other layout, and engine refusals report
    one code, with the cause only in the engine's debug line.
- *Never after the seal and before shipping.* That would ship images the certification did not run.

Recommended: before the seal, inside the fix set, ordered after the compared bench captures are taken. If E2's bench
exercise on both layouts cannot be run before the fix set closes, E1 to E3 move to after 1.8 together, because the
pad couples their images. The ruling asks for a user instrument now, and pins vary by user. Still, one certification
covering everything that ships outweighs having the runtime layout in 1.8.
