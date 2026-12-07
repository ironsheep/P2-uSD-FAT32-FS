# The SD-bus recorder as a user-facing instrument — design (2026-12-04)

**Revision 6 (2026-12-04): the document agrees with the instrument as built** (`f6eedb6b`:
`src/regression-tests/isp_bus_monitor.spin2`, `SD_RT_multihandle_tests.spin2`, `SD_bus_recorder_example.spin2`,
`tools/rec_extract.py`, `tools/check_compiles.sh`). Where the build departed from revision 5, the code is the
truth and the text follows it. A bare `:N` for the engine is still a line of the 1,561-line file the design was
written against, and was not re-pointed. A citation that names `isp_bus_monitor.spin2` in full, with the `:N` that
continue it, points into the built file (3,910 lines). What changed from revision 5:
- **The bus-pin overrides are `BUS_MISO`, `BUS_MOSI`, `BUS_CS` and `BUS_SCK`**, not `SD_*`. The name on the left of
  an override must not also be a constant of the declaring program: pnut-ts v1.55.13 stops with "Expected a symbol
  (m190)". `SD_MISO` … `SD_SCK` stay as constants a program reads, each equal to its `BUS_` pin (§0, §1A.3, §2.1,
  §2.2, §2.3, §3.0, §6.1, §12).
- **Ten pin rules, not nine** (§6.2). Rule 10 is the landed-pad build's own; rule 5's text names `BUS_CS`.
  `pinCheck`'s parameters are `busX, monX` pairs (§3.2).
- **The one-shot build refuses a caller trigger** (§3.1, §3.3, §7): its `arm` takes only the kind that names the
  bus condition its capture cog was built with.
- **`arm` claims the recording by a test and then a set, and two cogs arming at one instant are not arbitrated**
  (§0, §3.2, §3.3). It is refused in FROZEN too, and from FINISHED on a cog that is not the owner.
- **`adopt`, `stop`, a non-owner's `freeze` and `finish`** as built (§3.1, §3.2, §3.3): `adopt` never returns
  `E_FINISHED` and returns `E_NOT_ARMED` with no owner; `stop` returns the observers to the default when it cleans
  up a launch; a non-owner's `freeze` is taken only while recording; `finish` returns `E_NOT_DONE` when cog 7 does
  not report done.
- **Error codes** (§3.1): every code with its value; `E_NOT_DONE` (−215) is new; `E_RANGE`'s limit for
  `freezeAfter` is 2^30 clocks (§7).
- **Every call that acts returns a status**, the set-up and print calls included; `lastErrorCog()` is new (§3.2).
- **`printNoCapture` prints a label**, `win=REFUSED` or `win=NOT_REACHED` (§3.2; §9.1 R3, H5).
- **The limits' figures** (§0, §3.6, §5.2): a sector is 28,672 bytes of ring at 320 MHz; the ring is sure to hold
  `MON_DEPTH` − 80,128 bytes of the bus before the newest segment; N sectors need 80,128 + N × 28,672 bytes.
- **The example** is one recorded sector read with four `check_compiles.sh` entries (§5.1), and the instrument's
  own entries are `#rec`, `#recwrong`, `#recpads` and `#recone` (§9).
- **The host** refuses a lane-map word that is not 0 and not a whole valid map; only a 0 word takes the lookup by
  base (§6.3).
- **Multihandle's recorder arm** as built: six kept statuses, each call scored, and three compile entries (§9.1 R2).
- **§12:** the same-name override and the lane-map word move from open to answered.

**Revision 5 (2026-12-04): this document is the build's specification.** Stephen ended the design review and ordered
the build; his words are in §13, beside his review of §0. Nothing in it is open for review: every choice it
states is decided as written. What changed:
- **The recording memory is DAT, not VAR** (§3.4). The instrument is a singleton, so its ring, segment table,
  control block and notes are class state. §0, §2.3, §2.5, §2.6, §3.0, §3.1, §3.2, §3.6, §5.2, §8, §9, §11 and §12
  follow. The consequences are stated with their figures: the image and the download grow by the memory (about
  3.4 s more download at the default depth, estimated from four measured downloads), the fit check stays the
  compiler's, `arm` clears what it uses, and one `ALIGNL` aligns the block.
- **The instrument depends on nothing outside the group of pins it is handed.** Which pins are free is the user's
  design. It is stated once, in §1A.3 and in the guide outline, and every remark about what a board wires to a pin
  is removed. The debugger's pins stay, because they belong to the P2 toolchain.
- **Jumpers** (§1A.4): the project's own experience replaces the "not measured" text. Whether a design uses jumpers,
  with or without series resistors, is that design's decision.
- **The build order** is Stephen's rollout (§9): the instrument, then `SD_RT_multihandle_tests` on it, then its
  certification at the next bench visit, then fixes, then the crc suite with a timed freeze. Each step names its
  files, whether any existing binary changes and how that is proven, and what its audit reads.

**Revision 4 (2026-12-04).** This revision works in Stephen's review of §0, recorded beside the Q1 note in §13. What
changed:
- **Pins are described per signal.** For each of MISO, MOSI, CS and SCK the program gives the bus pin and the pin
  that observes it, as `OBJ`-line overrides (`SD_MISO` … `SD_SCK`, `MON_MISO` … `MON_SCK`). The single `MON_BASE`
  override of revision 3 is removed everywhere (§0, §2, §3.0, §3.1, §3.2, §3.6, §5, §6, §8, §9, §11, §12). The
  instrument derives every mirror offset, route word, lane bit, the group base, the lane mask and the lane map from
  the eight pins (§6.1). Observers need not be contiguous, and neither do the lanes.
- **New §1A: the Edge socket as the worked example** of the neighbour model: its three problems, the solution as
  built, a procedure a user follows for any wiring, and two more worked cases (the external header, and a wiring
  that does not fit one group of 8).
- **The refusals** (§6.2): nine pin rules, all made by `arm` as `E_PINS` with a text that names the rule, because
  the preprocessor cannot test a constant's value.
- **The host takes the lane map from the recording** (§6.3): a lane-map word in control long 14 replaces the
  revision 3 plan of writing `CH_MASK` there, since a mask does not say which lane is which signal.
- **Wider groups are deferred** (§9, W2): v1.8.0 captures one group of 8 pins. A routed CS is deferred too (W1).
- The guide outline (§5.2) teaches from the Edge socket, and §5.3 names the program each wiring case comes from.

**Revision 3 (2026-12-04).** This revision works Stephen's rulings of the same day into the design. His words are
in the note at the head of §13's Q1. What changed:
- **One file.** The instrument lives in `isp_bus_monitor.spin2` behind the switch `BUS_INSTRUMENT`. The
  two-object placement is removed everywhere (§1.5, §2, §9, §13). It is not kept as an alternative.
- **Two build steps** (§9). S1 lands the instrument under the switch and changes no existing binary. G1 moves the
  engine's own code under a switch. G1 changes the binary of all 73 declarers, so it lands with the release's fix
  set, before the one final certification.
- **The conditional `OBJ` line** is the documented pattern for a user's program (§2.2). Our own 73 programs do not
  adopt it, and §2.2 says why.
- **Configuration comes first** (§0, §3.0). `MON_BASE` (which pins; replaced in revision 4 by the per-signal pins)
  and `MON_DEPTH` (how much memory) are overrides on the `OBJ` line. The engine's declaration rule is restated as
  "declare it once" (§2.3).
- **`layout()`, the three named layouts and the exported layout symbol are gone.** `MON_BASE` replaced them
  (revision 4: the per-signal pins do) (§6).
  §6.1 lists, with file:line, how every pin, the lane mask, the quiet time and the table size reach the PASM: as
  compile-time constants and immediates, all overridable.
- **The recording memory is the instrument's own VAR** (revision 5: DAT), sized by `MON_DEPTH` (§3.4).
  `setProgramEnd()`, `E_NO_EXTENT`, `E_NO_FIT`, the guard band and the `REC_NOTE` ceiling are removed. The compiler
  checks the fit.
- **Large programs never record** (§3.4, rule R1; revision 5 renames it rule NR, since R1-R6 now name the build
  order).
- **The deliverable** is three things (§5): the object's shape, a user's guide (outlined, not written), and examples
  named after the programs they are drawn from.
- **The API on one page** for Stephen's review (§0).
- **Q2 to Q7 are decided** in §13, each with its reason and what would reverse it. No question is open.
- **Found while revising:**
  - the instrument's `arm`, `trigger` and `freeze` collide with the engine's method names inside one file (§2.4);
  - a program that still writes the fixed hub region must not receive the instrument's VAR (revision 5: its
    memory), which adds the `BUS_ENGINE` layer (§2.5);
  - the host's `layout_for` knows only window bases 48 and 56 (§6.3).

**Revision 2 (kept for history).** An adversarial review found defects in revision 1. Each finding was checked
against the code before it was folded in. Revision 2 changed:
- **Measured:** pnut-ts v1.55.12 keeps a method that is never called, PUB or PRI (§1.1).
- **Ownership hand-off (B1):** `adopt()` and a once-only `finish()` (§3.2, §3.3, §10).
- **Fit check (B2):** `setProgramEnd()` and the guard band. Revision 3 removes both (§3.4).
- **Corrected figures:** the suite labels in the hub table, the declarer count (73), the DEBUG data ceiling, the
  ring cog's size (unmeasured).
- **Phase 1 error codes (S3), user limits (S4), timed freeze (S5), caller-specific dump fields and label order (S6),
  migration risk (S7), what 1.8 gains (S10), the garbled engine comment (S13), compiles in both modes (S14).**
- **Closed by P2KB:** `exportdef` and method pointers (N1). The `DEBUG_MASK` conflict is recorded (N2).
- **Smaller corrections:** N3, N4, N5, N7.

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

## 0. The API on one page

**What it is.** A recorder for the four wires of an SD card's SPI bus. It runs on cog 7 and samples the bus once
every two system clocks, only while the bus is active. It keeps the newest activity in memory whose size you choose.
You start it, freeze it around the code you want to see, and print it; a host script decodes the printout.

**How it sees the bus (§1A).** The driver runs MISO, MOSI and SCK as smart pins, whose own input is a status flag,
not the wire. So each of them is watched by a free **observer** pin within 3 pins of it, whose input selector shows
the bus pin's level. CS is plain I/O and is read directly. The four lanes must lie in one group of 8 pins starting
at a multiple of 8. On the P2 Edge socket that is P56..P63: MOSI seen from P56, MISO from P57, CS on P60, SCK from P63.

**Declaring it.** It is optional: without the switch, the program contains none of it. The defaults are the Edge
socket's, so a program on that socket writes no pin.
```spin2
CON
    SD_MISO = 58                       ' the P2 Edge card socket
    SD_MOSI = 59
    SD_CS   = 60
    SD_SCK  = 61
    DEBUG_PIN_RX = 54                  ' P63 observes SCK, so the debugger's receive pin moves
#define BUS_INSTRUMENT                 ' delete these two lines to build without the recorder
#pragma exportdef BUS_INSTRUMENT
#pragma exportdef SD_INCLUDE_RAW       ' the driver's raw sector read, used below
OBJ
    sd  : "micro_sd_fat32_fs"
#ifdef BUS_INSTRUMENT
    rec : "isp_bus_monitor" | MON_DEPTH = 131_072
#endif
```
- **Other wiring:** give each signal's bus pin (`BUS_MISO`, `BUS_MOSI`, `BUS_CS`, `BUS_SCK`) and its observer
  (`MON_MISO`, `MON_MOSI`, `MON_CS`, `MON_SCK`). An observer equal to its bus pin means "read directly". The name
  on the left of an override must not be a constant of your own program, which is why the bus pins are `BUS_` there
  and your program's `SD_` constants go on the right (§2.2). For the project's external header (§1A.3), in a
  program whose own `SD_MISO`, `SD_MOSI`, `SD_CS` and `SD_SCK` are 18, 19, 20 and 21:
  `rec : "isp_bus_monitor" | BUS_MISO = SD_MISO, MON_MISO = 17, BUS_MOSI = SD_MOSI, MON_MOSI = 16, BUS_CS = SD_CS, MON_CS = SD_CS, BUS_SCK = SD_SCK, MON_SCK = 23`
- `arm` refuses a wiring the model cannot record with `E_PINS`, and `errorText` names the rule (§6.2): an observer
  more than 3 pins away, observers in two groups of 8, two signals on one lane, an observer on a bus pin, a smart-pin
  signal read directly. In v1.8.0 CS is always read directly.
- Arm from one cog. Two cogs that call `arm` at the same instant are not arbitrated (§3.2).
- `MON_DEPTH` (default 245,760): bytes of recording memory, a multiple of 64. The memory is the object's DAT, one
  copy for the program. It is part of the program image, so it is downloaded with the program (§3.4), and a program
  that cannot hold it does not compile.
- Declare it **once** in the program, and put every `rec.` call inside `#ifdef BUS_INSTRUMENT` too.
- Which pins are free for observers is your design's to decide (§1A.3). The instrument depends on nothing outside
  the group of pins it is handed.

**Methods.** A `status` is 0 on success or a negative error code. More calls are in §3.2.

| Call | What it does |
|---|---|
| `setOutput(@emit) : status` | Where printed lines go: `emit(pLine)` receives one zero-terminated line per call |
| `arm(rec.TRIG_CALLER, 0) : status` | Checks the pins, clears the memory, starts cog 7, and waits; `trigger() : status` starts recording |
| `mark() : status`, `freeze() : status` | `mark` notes when the code of interest begins; `freeze` stops recording as it returns |
| `freezeAfter(us) : status` | Stops recording `us` µs from now, through a helper cog (`watcherBody()`, `setWatcher(cog)`) |
| `finish(msLimit) : status` | Waits for cog 7, then works out the summary. Call it once |
| `printAll(seq, @"text") : status` | Prints the summary and the recording for the host |
| `stop() : status` | Frees cog 7 and the helper cog |
| `lastError()`, `errorText(code)` | Why the last call failed, as a code and as text |

**Limits.**
- One byte per two system clocks of active bus: 160 MB/s at 320 MHz. At 320 MHz the driver clocks a bit in 14
  system clocks (22.9 MHz SPI), so a 512-byte sector is about 179 µs and 28,672 bytes of ring. The default 245,760
  bytes hold about 1.5 ms of active bus; idle time is skipped.
- After 500 µs of silence 80,000 bytes of idle have been written over the ring's oldest bytes, so of the bus before
  the newest segment the ring is sure to hold only `MON_DEPTH` − 80,128 bytes (the tail and one 128-byte margin).
  To be sure of N sectors of data, `MON_DEPTH` is at least 80,128 + N × 28,672 (§3.6). Freeze while the bus is
  busy, or within 500 µs of it.
- It needs cog 7 (kept out of `DEBUG_COGS`) and one lock. An observer on P63 needs `DEBUG_PIN_RX` moved, and P62,
  the debugger's transmitter, is never an observer while the debugger runs. The instrument cannot see the debugger's
  pins, so it cannot check either.
- v1.8.0 captures one group of 8 pins. A wiring that fits no group of 8 needs the jumpered layout, wired as the
  design being instrumented decides (§1A.4); 16- and 32-pin capture comes after v1.8.0.
- Memory is `MON_DEPTH` + 32,896 bytes of DAT, which the download carries: about 3.4 s more at the default depth
  over the 2 Mbaud link (an estimate, §3.4). A program with a large VAR (the filesystem check's 256 KB bitmap)
  cannot hold it; record a small program that makes the same bus traffic instead.

**A complete use** (in the program above, with a 512-byte VAR `buf`):
```spin2
PUB main()
    sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK)
    rec.setOutput(@emit)                       ' printed lines go to emit()
    rec.arm(rec.TRIG_CALLER, 0)                ' cog 7 starts and waits
    rec.trigger()                              ' recording starts
    sd.readSectorRaw(0, @buf)                  ' the code under study
    rec.freeze()                               ' recording stops as it returns
    rec.finish(1000)                           ' wait for cog 7, compute the summary
    rec.printAll(1, @"id=demo")                ' then on the host: python3 tools/rec_extract.py <log>
    rec.stop()
    sd.unmount()
    sd.stop()

PRI emit(pLine)
    debug(zstr_(pLine))
```

---

## 1. What exists today (measured)

### 1.1 The engine: `src/regression-tests/isp_bus_monitor.spin2` (1,561 lines as measured here, before the build)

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
§3.4 builds on this.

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
preprocessor symbol the program does not define. Text the preprocessor removes never reaches the compiler. P2KB
states it: "Code in non-matching blocks is completely removed" (`p2kbSpin2Ifdef`, notes). It was not measured
separately.

### 1.2 Who declares the engine

**73 programs** declare `isp_bus_monitor`:
- 42 `SD_RT_*` suites;
- 23 apparatus probes;
- 8 diagnostic programs.

The command is `grep -rl --include=*.spin2 'isp_bus_monitor"' src diagnostic-tests`. It lists 74 paths; the 74th is
the object itself, whose header shows the declaration (:182).

**Each declaring file holds exactly one declaration, and every one of them is a program.**
`grep -rc --include=*.spin2 -E '^\s*[a-zA-Z_]+\s*:\s*"isp_bus_monitor"' src/regression-tests diagnostic-tests`
reports 1 for each of the 73 and 0 for every library object (`isp_rt_utilities.spin2`, `isp_rt_cards.spin2`,
`isp_rt_watch.spin2`, `isp_rt_filemap.spin2`, `isp_rt_clockprobe.spin2`). The one program that declares other
programs, `diagnostic-tests/SD_stack_probe.spin2`, picks one suite per build (:80-98).

**Nine of the 73 use the engine; the other 64 use only its four pin constants.** These two commands each list the
same nine programs, the programs of §1.3:
- `grep -rlE --include=*.spin2 'mon\.(arm|launch|launched|trigger|waitDone|freeze|stackIntact|stackUsed|modeFor)\b' src diagnostic-tests`
- `grep -rlE --include=*.spin2 'mon\.(CAPTURE_COG|CTL_[A-Z_]+|EVENT_[A-Z_]+|CH_[A-Z_]+|MON_[A-Z_]+|STAGE_[A-Z_]+|REC_[A-Z_]+|DONE_BOUND_MS|LAUNCH_WAIT_MS)\b' src diagnostic-tests`

The other 64 declare it **idle**: it starts no cog and serves as the pin source (`SD_CS = mon.SD_CS` …, for example
`SD_RT_fsck_tests.spin2:82-85`) and, by convention, the cog-7 reservation. The object has been its own object since
`bb46edc4` (2026-10-29). It already ships: `.github/workflows/release.yml:136` copies it.

### 1.3 The programs that arm it, and the readout code each one carries

| Program | Mode | Readout / transcript code | Notes |
|---|---|---|---|
| `SD_RT_crc_validation_tests.spin2` (WIRE_34) | ring | `wireStart` … `wireHeading` :3106-3510 | Armed on the suite cog (1). If the observer stops that cog, cog 0 finishes and dumps through `wireFinish(0)` (:747-754), guarded to run once (`wireFinishStarted` :665, :3272-3275). Watcher on cog 3 (:3143-3219). Readings walked **newest first**, age-bounded, with an `na` variant (:3346-3389, :3457-3460) |
| `diagnostic-tests/SD_bus_transaction_audit.spin2` | ring | `readings` :1927, `ringExtent` :1951, `health` :1980, `printLabel` :1997, `dumpCapture` :2008, watcher :2035-2151 | Readings walked **oldest first**, counting only while `rSegs <= REC_SEG_MAX`; no `na`; adds FLUSH/NTH/LONG/DIAG_SECTOR watcher modes (:314-319, :2091-2186); prints a real `w_target` (:2005) |
| `SD_RT_multihandle_tests.spin2` | ring | `go()` dump :367-404, :442-484 | Headings carry **no `#$len`**; adds a `REC HUB` block and sets `NOTE_HUB_BYTES` and both anchors (:473-483) |
| `diagnostic-tests/SD_erase_busy_probe.spin2`, `SD_tail_write_probe.spin2` | ring | `startRecorder`/`freezeRecorder` :2355/:1367 and :1616/:1625; `sampleAt` :2364, `findCsEdge` :2373, `wireView` :2401 | Decode **on target** |
| `diagnostic-tests/SD_recorder_window_proof.spin2` | ring | collect/health/phases P0-P5 | The recorder's own proof vehicle |
| `SD_RT_clock_rate_tests.spin2` | one-shot | `measureCapture` :744 | Reads `CTL_STAGE`, `CTL_EVENTS`, `CH_SCK`, `EVENT_IDX_SHIFT` straight from the engine (:766-785). Holds its own buffers in DAT: `capBuf BYTE 0[CAP_SAMPLES]` (32,768), `capEvents LONG 0[mon.EVENT_MAX]`, `capCtl` (:224, :275-278) |
| `apparatus/RT_apparatus_busmon.spin2` | one-shot + reducer | lifecycle and refusal tests 1-12 | Its `.expect` files match the refusal texts verbatim |
| `diagnostic-tests/SD_bus_capture.spin2` | one-shot | the old vehicle | The **only** override, `MON_CLKFREQ = _CLKFREQ` (:1983); uses `ARM_*`/`WRONG_BASE` |

**Six of them use the fixed hub region.** `grep -rln --include=*.spin2 -E 'REC_RING|REC_NOTE|REC_SEGS|REC_CTL|REC_META_BYTES' src diagnostic-tests`
lists the six ring programs above and the engine itself.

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
  - Row: `RE_ROW` `Cog(\d)\s+\$oooo_oooo: $hh, …` (:110-111). Rows are **offsets from 0**, not hub addresses
    (:60-65, `render_dump` :128-136).
  - Declared length: `RE_DECLARED` `name #$len` (:114).
  - Rows are attributed to the cog that printed the heading (:107-108, `parse_dumps` :200-225).
  - The producer form is `render_dump` :128-135.
- **Where the host learns the addresses.** `Meta` reads the 16 notes at the start of `REC META`. It takes the notes'
  own address from `NOTE_SELF`, the control block and table from `NOTE_CTL` and `NOTE_SEGS` as offsets from it, and
  the ring from `NOTE_RING` and `NOTE_RING_BYTES` (:242-254). Segment pointers are placed in the ring relative to
  `NOTE_RING` (:350). The control block and the table must follow the notes in the same block (:243-247).
- **Which pins the samples carry.** `layout_for` takes the window base from the mode word's D[22:20]
  (`channel_base` :271-273) and looks it up among the known layouts (:423-428), which are base 48 (landed pads) and
  base 56 (neighbour) only (`cap_synth.py:102-109`).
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
- **What `capture_inventory.py` grades** (line numbers of the working tree at revision 2; re-read at revision 3 for
  :1485-1564):
  - `REC READING` and `REC HEALTH` per seq (:1490-1495);
  - `stage == 10`, `done == 1` (:1515-1517);
  - `guard_changed` falsy, `table_changed` falsy and `cog7_stack == 1` (:1518-1521);
  - `frozen_by` ∈ {caller, watcher} per window rule (:1523-1540);
  - `guard_joined == 1` where the window needs a guard (:1542). This "guard" is the guard **segment** a window opens
    before its call, not the guard band of §3.4;
  - `ring_dump` against META and the declared heading (:1504-1510);
  - `w_target` for watcher windows (:1556);
  - `call_us` of the read lines (:1201, :2127).
- **Which regexes need the debugger's `CogN` prefix:** only `RE_HEAD`, `RE_ROW` and `RE_LABEL`
  (`rec_extract.py:109-115`). `RE_REC_LINE` (`capture_inventory.py:521`), which reads `REC READING`, `REC HEALTH` and
  `REC ANSWER`, has no prefix. No tool parses the monitor's refusal texts; they are matched only by the busmon
  apparatus `.expect` files.
- **No host tool holds a fixed recorder address.** `grep -rn -i -E '0x37f80|0x40000|0x7bfff|0x7c000|0x30000|...' tools --include=*.py --include=*.sh`
  finds only ACMD41 arguments (`0x40000000`) in `test_bus_audit.py` and `test_cmd_crc.py`.

### 1.5 Hub headroom: why the instrument is compiled only into programs that ask for it

The headroom is 500,600 − OBJ − VAR (memory: hub limit), read from the default-build listings of 2026-12-03
06:37-06:39 (error injection: 2026-12-04 06:27). Each listing is newer than its program's source file.

| Suite | OBJ | VAR | Headroom | Listing |
|---|---|---|---|---|
| `SD_RT_fsck_tests` | 192,528 | 305,896 | **2,176** | `.lst:2344-2345` |
| `SD_RT_fsck_guards_tests` | 186,424 | 311,796 | **2,380** | `.lst:2007-2008` |
| `SD_RT_fsck_windows_tests` | 144,020 | 317,248 | 39,332 | `.lst:1419-1420` |
| `SD_RT_format_tests` | 170,328 | 79,024 | 251,248 | `.lst:2013-2014` |
| `SD_RT_error_injection_tests` (#41's host) | 147,568 | 32 | 353,000 | `.lst:1641-1642` |
| `SD_RT_stress_tests` | 133,368 | 4,560 | 362,672 | `.lst:1661-1662` |

Only four suite listings show a VAR of 100 KB or more (`grep -E '^VAR bytes: +[0-9]{3}_'` over `SD_RT_*.lst`):
these three fsck suites and `SD_RT_multiblock_tests`, whose VAR is 210,292. The two tightest suites are therefore
fsck_tests and fsck_guards. Their VAR is mostly the fsck utility's cluster bitmap, `LONG bitmapData[BITMAP_LONGS]`
with `BITMAP_LONGS = 65536`, 256 KB (`src/UTILS/isp_fsck_utility.spin2:157, :261, :357`).

The crc suite's readout block is about 400 source lines. §1.1 shows that the compiler keeps code nothing calls. If
that block were added to the engine **without a preprocessor guard**, all 73 programs would pay for it, and the two
fsck suites have about 2 KB to spare. **So the instrument's code is compiled only into a program that defines
`BUS_INSTRUMENT`** (the ruling, §2). After G1 (§9) the engine's own code leaves the 64 idle programs too. By the
stale map of §1.1 that is about 2,952 bytes each; not measured at the current source.

The fsck programs never record (rule NR, §3.4).

---

## 1A. The Edge socket: the problem, and how the neighbour model solves it

This is the worked example the pin model is taught from (Stephen, 2026-12-04: "We need to use our model as something
we use to solve"). Line numbers without a file are `isp_bus_monitor.spin2`.

### 1A.1 The problem

**The bus.** On the P2 Edge module's card socket the bus is MISO P58, MOSI P59, CS P60 and SCK P61 (:216-220). P62 is
the debugger's transmit pin and P63 its receive pin by default (`p2kbSpin2SpecialConfigurationSymbols`:
`DEBUG_PIN_TX` default 62, `DEBUG_PIN_RX` default 63).

**Problem 1: three of the four wires cannot be sampled on their own pins.**
- The driver runs SCK as `P_TRANSITION`, MOSI as `P_SYNC_TX` and MISO as `P_SYNC_RX`
  (`micro_sd_fat32_fs.spin2:19993-19995`, written to the pins at :20013, :20023, :20034).
- On a pin in a smart-pin mode, IN is the smart pin's event flag, not the wire level (`p2kbArchPinCapture`,
  `in_signal_on_a_smart_pin`). The streamer captures IN, and the engine's triggers test it: "TESTP on a smart pin
  returns its IN flag instead" (:273-275). A capture of P58, P59 and P61 would record completion flags.
- CS is different. The driver drives it as plain GPIO (`pinh(cs)`, `micro_sd_fat32_fs.spin2:20006`), so its own IN
  is its level, and it **is** read directly (:36, :234).

**The mechanism.** A free pin with smart mode off, whose `%AAAA` input selector names a pin −3..+3 away, presents
that pin's level on its own IN, without configuring or driving the bus pin (:30-33, :230-234; `p2kbArchPinCapture`,
`neighbour_capture_composition`). The encoding is `p2kbPasm2Wrpin`, `input_selectors`: x001..x011 are +1..+3,
x101..x111 are −3..−1, x000 is the pin itself and x100 is its OUT bit. The selector is the offset from the observer
to the bus pin (:231-232). The observer keeps DIR low and drives nothing (:44-45).

**Problem 2: one group of 8.** The streamer's 8-pin capture reads one contiguous group of 8 pins whose base is a
multiple of 8, because at 8 pins and wider the base lives only in D[22:20] (:283-286; `p2kbArchPinSelection`,
`pin_base_encoding.alignment_rule`). CS is read on P60, so the group is P56..P63, and every observer must lie in it.

**Problem 3: SCK.** Within P56..P63 and within 3 of P61, the pins that are not bus pins are P62 and P63 (:233-234).
P62 is the debugger's transmitter. So SCK is observed from P63, and the debugger's receive pin must leave it: every
suite moves it to a pin its own design leaves free, `DEBUG_PIN_RX = 54` (:191-192;
`RT_apparatus_busmon.spin2:103-104`; `src/regression-tests/README.md:928`).

### 1A.2 The solution as built

| Signal | Bus pin | Observer | Offset (bus − observer) | Route word | Lane (sample bit) |
|---|---|---|---|---|---|
| MOSI | P59 | P56 | +3 | `$3000_0000` | 0 |
| MISO | P58 | P57 | +1 | `$1000_0000` | 1 |
| CS | P60 | P60 (read directly) | 0 | none | 4 |
| SCK | P61 | P63 | −2 | `$6000_0000` | 7 |

Source: :34-37, :235-237, :242-244, :250-259. The lane mask is `$93` (:259). Bits 2, 3, 5 and 6 are P58, P59, P61 and
P62, the bus pins and the debug transmitter, and are masked out of the record (:39-40).

- **The choice.** MISO could use P56 or P57, MOSI P56, P57 or P62, SCK P62 or P63. With P62 the debugger's, SCK takes
  P63, and MISO and MOSI share P56 and P57 one of two ways. The engine takes MOSI on P56 (+3) and MISO on P57 (+1).
  That P56, P57 and P63 are free is this design's own decision (§1A.3, step 3).
- **What this shows about the model.** CS is read directly. The three observers are **not** one contiguous block:
  P56 and P57 are adjacent, and P63 is not next to them. The lanes, bits 0, 1, 4 and 7, are not contiguous either. The
  capture does not need them to be: it records all eight pins of the group, and the lane map says which bit is which
  signal (the decoder takes the map from the capture, never from a constant: `tools/cap_decode.py:185-187`). The
  constraints are only the reach of 3 pins and one group of 8. That is what makes the model general.
- **No filter on a routed lane.** A route word sets `%AAAA` alone; `%FFF` is %000, no filter (:239-241). A filter of N
  flip-flops would delay its lane N + 1 clocks against an unfiltered lane (`p2kbArchPinCapture`,
  `capture_behaviour.filter_delay`). Unfiltered, a routed lane adds no clocks against the direct CS lane.

### 1A.3 Solving your own wiring with the model

The procedure, for any four pins, with this driver:
1. **Which signals run smart pins.** MISO, MOSI and SCK do (`micro_sd_fat32_fs.spin2:19993-19995`); each needs an
   observer. CS is plain I/O and is read directly.
2. **The group.** CS is read on its own pin, so the capture group is the 8 pins from `SD_CS & !7`.
3. **Candidates for each of MISO, MOSI and SCK:** the pins within 3 of its bus pin that lie in the group, are not
   one of the four bus pins, and are free. **Which pins are free is the user's design and the user's
   responsibility:** what the circuit wires to each pin, and what the program does with it. The instrument depends
   on nothing outside the group of pins it is handed, and it cannot see or check what lies outside it. Of the
   toolchain's pins: P62 is not free while the debugger transmits on it, and P63 is free only with `DEBUG_PIN_RX`
   moved.
4. **Choose three distinct observers.** If a signal has no candidate, the wiring does not fit (§1A.4).
5. **Write the eight overrides** on the `OBJ` line, `BUS_x` and `MON_x` for each signal, with `MON_CS` equal to
   `BUS_CS`. The names on the left are the instrument's (`BUS_`, `MON_`); the program's own `SD_x` constants go on
   the right (§2.2).
6. **`arm` checks the result.** A wiring the model cannot record returns `E_PINS`, and `errorText(E_PINS)` names the
   rule and the pins (§6.2).

**Worked case: the project's external header.** `SD_PINS_EXTERNAL` builds use MISO P18, MOSI P19, CS P20, SCK P21
(`SD_RT_mount_tests.spin2:330-334`).
- CS on P20 puts the group at P16..P23.
- Candidates: MISO P16 (+2) or P17 (+1); MOSI P16 (+3), P17 (+2) or P22 (−3); SCK P22 (−1) or P23 (−2). P15 and P24
  are outside the group.
- Choosing as on the Edge socket: MOSI from P16 (+3, `$3000_0000`), MISO from P17 (+1, `$1000_0000`), CS on P20,
  SCK from P23 (−2, `$6000_0000`). The lanes are 0, 1, 4 and 7 and the mask is `$93`: the Edge arrangement 40 pins
  lower.
- The debugger's pins are not involved, so `DEBUG_PIN_RX` need not move.

```spin2
rec : "isp_bus_monitor" | BUS_MISO = SD_MISO, MON_MISO = 17, BUS_MOSI = SD_MOSI, MON_MOSI = 16, BUS_CS = SD_CS, MON_CS = SD_CS, BUS_SCK = SD_SCK, MON_SCK = 23
```

`SD_MISO` … `SD_SCK` on the right are the declaring program's own constants, 18, 19, 20 and 21
(`SD_bus_recorder_example.spin2:186-190`, :230).

### 1A.4 A wiring that does not fit one group of 8

Take MISO P6, MOSI P7, CS P8, SCK P9. It is illustrative; no program in this tree uses it.
- CS on P8 puts the group at P8..P15.
- MISO P6's candidates are P3, P4 and P5 (P7, P8 and P9 are bus pins), all in P0..P7.
- SCK P9's candidates are P10, P11 and P12, all in P8..P15.
- No group of 8 holds an observer for both, whatever the choice. A routed CS would not help: MISO still needs
  P0..P7 and SCK still needs P8..P15. `arm` refuses with the group rule.

What the user does:
- **In v1.8.0: jumper four spare pins of one group to the four bus pins,** and build the engine's jumpered layout.
  That is the landed-pad layout (:46-49): pads wired to the bus pins, each read as a plain pin with no route, named
  by `PAD_MISO` … `PAD_SCK` (:222-228), selected by exporting `MON_LANDED_PADS` (as
  `diagnostic-tests/SD_bus_capture.spin2:1686` does). The engine configures no lane in that layout (:985-986). For
  this wiring, four free pins such as P0..P3 jumpered to P6..P9 give lanes 0..3. §6.1 says how the pads become
  overridable. The engine supports this layout for a wiring the neighbour model cannot reach.
- **Jumpers touch the bus; that is the design's to weigh.** This project wired landing pads to the Edge socket's
  bus with short jumpers, each with a 100 Ω series resistor at the bus pin
  (`DOCs/Research/SD-BUS-INSTRUMENT-GUIDE.md:455-456`, :481-486). The jumpers affected the bus: with the series
  resistors in them the performance behaviour was not acceptable (Stephen, 2026-12-04, §13). The project moved to
  the neighbour model, which touches no bus pin, and removed the pad wires; the instrument guide records that
  decision as Stephen's of 2026-11-04: "the landed pads gave signal trouble, and their wires are removed"
  (`SD-BUS-INSTRUMENT-GUIDE.md:612-614`). Whether jumpers are
  usable, and whether they carry resistors, depends on the circuit being instrumented and is decided by that
  design, not by the instrument.
- **After v1.8.0: the 16-pin capture** (`MON_WIDTH`, W2 in §9). P0..P15 holds this wiring: MOSI from P4 (+3), MISO
  from P5 (+1), CS on P8, SCK from P10 (−1), lanes 4, 5, 8 and 10 of a 16-bit sample.
- Or move the card's lines to a wiring that fits.

---

## 2. Structure: one file, behind a switch

### 2.1 The file

```
isp_bus_monitor.spin2
  CON   BUS_* and MON_* pins, PAD_*, MON_DEPTH,          overridable on the OBJ line; always compiled
        MON_CLKFREQ
  CON   SD_* (each its BUS_ pin), routes, lanes, mask,   always compiled (CON costs no image bytes)
        lane map derived from the pins (§6.1); CAPTURE_COG
  PUB   instrumented()                                   always compiled, from G1 (an object needs one PUB)
  #ifdef BUS_ENGINE          (BUS_INSTRUMENT defines it, §2.5)
        the engine: DAT launch record, cap* methods, the capture cog
  #ifdef BUS_INSTRUMENT
        the instrument: state and memory (DAT), API, readouts, transcript
```

Until G1 the engine section is not guarded, as today. S1 adds only the `BUS_INSTRUMENT` section and the
binary-neutral CON changes of §6.1.

`instrumented()` returns TRUE in a `BUS_INSTRUMENT` build and FALSE otherwise. It exists because a child object needs
at least one PUB (P2KB `p2kbSpin2ObjectArchetypes`, `pasm_driver_object`: "A Spin2 object needs at least one PUB").
Once G1 has guarded everything else, a build without either switch would otherwise have none.

**What a program gets without the switch:** the pin constants, `CAPTURE_COG` (the cog-7 reservation), the
overridable constants and, from G1, the one small PUB. It gets no DAT, no VAR and no capture code.

### 2.2 How a program declares it

**A user's program: the conditional `OBJ` line (the documented pattern).**

```spin2
#define BUS_INSTRUMENT                 ' present only in the build that records
#pragma exportdef BUS_INSTRUMENT

OBJ
#ifdef BUS_INSTRUMENT
    rec : "isp_bus_monitor" | MON_DEPTH = 131_072      ' the Edge socket: its pins are the defaults
#endif
```

On other wiring the same line carries the eight pins (§1A.3). The right side of an override may be the parent's own
constant, as `SD_bus_capture.spin2:1983` already declares `| MON_CLKFREQ = _CLKFREQ`. **The name on the left of an
override must not also be a constant of the declaring program** (measured, §12): pnut-ts v1.55.13 reads such a name
as the program's own constant and stops with "Expected a symbol (m190)", so `| SD_MISO = SD_MISO` does not compile
in a program that defines `SD_MISO`. A program that uses the driver names its own pins `SD_MISO` … `SD_SCK`, so the
instrument takes its bus pins as `BUS_MISO`, `BUS_MOSI`, `BUS_CS` and `BUS_SCK`, and the program's `SD_` constants
stand on the right: `| BUS_MISO = SD_MISO, MON_MISO = 17, …` (`isp_bus_monitor.spin2:91-96`, :349-359).

- Without the switch, the object is absent from the program: the smallest build. P2KB documents an `OBJ` line
  under `#IFDEF` (`p2kbSpin2PragmaExportdef`, example "Child object selecting on an exported symbol"), and this tree
  already uses it (`diagnostic-tests/SD_stack_probe.spin2:80-98`).
- The program therefore takes its SD pin numbers from its own `CON` (§0), never from `rec.`, and wraps every
  `rec.` call in `#ifdef BUS_INSTRUMENT`.
- Both the `#define` and the `#pragma exportdef` are needed. The pragma does not define the symbol in its own file,
  where the `#ifdef` around the `OBJ` line reads it. The `#define` does not reach the child, where the instrument's
  code reads it (`p2kbSpin2PragmaExportdef`: "The pragma exports the symbol; it does not define it in the file that
  holds the pragma").

**Our 73 programs.**
- **What adoption would take.** 64 programs take only the four pins from the monitor (§1.2). Wrapping their `OBJ`
  line would leave them with no pin source. Each would need its own four pin numbers: 73 × 4 literal lines, or a
  new shared pin object, which is a second owner of the Edge socket's pins. Every one of the 73 binaries would change
  once more.
- **What adoption would save.** After G1 an unconditional idle declaration costs one small PUB. Its size is not
  measured; it is a method header and a `return` of a constant.
- **Decision: they do not adopt it, in 1.8 or after.** The engine stays the one owner of the Edge socket's
  pin numbers (D7, one fact one owner). The saving is a handful of bytes. The cost is 73 edits and 73 moved
  binaries.
- **What would reverse it:** a program that runs out of hub by fewer bytes than that PUB, or the pin numbers gaining
  another owner (for example, the driver exporting them).
- The nine programs that arm the engine keep their unconditional line. Each defines the switch in the build that
  records (§9).

### 2.3 The declaration rule, restated

**Today's rule** (:176-187): the object is a singleton; it "takes no per-instance override", and every suite
declares it identically. `SD_bus_capture` is the stated exception (`MON_CLKFREQ`, :1983).

**The new rule: declare it once in a program, or give every declaration the identical override set. That
declaration may carry overrides.**
- **It is the project's singleton rule, applied.** `DOCs/procedures/DRIVER-ARCHITECTURE-REFERENCE.md:228-229`:
  "For an object intended as a singleton, every instantiation must resolve to EXACTLY THE SAME effective override
  set, or it will not be built as a singleton." The instrument is a singleton: one cog 7, one launch record, one
  recording.
- The objection in today's rule is to **several declarations that differ**. pnut-ts de-duplicates by compiled image,
  and a differing override forks a second image with its own DAT. That is a second launch record for the one cog 7,
  and now a second recording memory too ("WANTED ONE, GOT TWO", P2KB `p2kbSpin2ObjectImageDedup`,
  `the_other_silent_trap`). With one declaration there is nothing to differ from.
- **Every override that sizes the memory forks the image.** `MON_DEPTH` sizes a DAT array (§3.4), and P2KB names
  exactly that case: "any CON that sizes a DAT array" changes the image bytes (`p2kbSpin2ObjectImageDedup`,
  `which_cons_matter`). A pin override reaches immediates in the capture cog (§6.1) and changes the image too.
  So any override makes a distinct compiled image, and a second declaration without the same override set is a
  second instrument.
- **Identical declarations share everything.** The memory is DAT, so declarations with the identical override set
  collapse onto one image with one launch record and one recording memory ("DAT is shared by the instances built
  from one image; VAR is per instance", `p2kbSpin2ObjectImageDedup`, `dat_versus_var`). Revision 4's VAR memory
  would have given each identical declaration its own copy; that cost is gone.
- **Our programs already comply.** Every declaring file holds exactly one declaration, no library object declares it,
  and `SD_stack_probe` reaches it through one suite per build (§1.2). Nothing changes for them.
  `SD_bus_capture`'s override becomes an ordinary case of the rule.
- **The pin overrides are part of the one declaration.** The bus-pin overrides are four new names (`BUS_MISO`,
  `BUS_MOSI`, `BUS_CS`, `BUS_SCK`), and the observers four more (`MON_MISO`, `MON_MOSI`, `MON_CS`, `MON_SCK`);
  none is a name a declaring program defines (§2.2). The four constants the 73 declarers read (`SD_MISO`,
  `SD_MOSI`, `SD_CS`, `SD_SCK`) stay, each defined as its `BUS_` pin and none of them an override
  (`isp_bus_monitor.spin2:420-432`). A declarer that writes no override, as all 73 do, reads `mon.SD_CS` and the
  rest exactly as today, and its image does not change (§6.1). A program that overrides the pins takes its pin
  numbers from its own `CON` (§2.2); `rec.SD_CS` is `BUS_CS`, a derived constant, and a parent's read of it was not
  built separately (§12). Nothing depends on it.
- **Our rule stays "declare it once"**, because it is the one a reader checks at a glance; identical override sets
  on several declarations are allowed by the singleton rule and needed by no program here.
- **A program whose recording build needs an override** writes the line twice, under `#ifdef`/`#else`, so each
  build still has one declaration:

  ```spin2
  #ifdef WIRE_34
      mon : "isp_bus_monitor" | MON_DEPTH = 196_608
  #else
      mon : "isp_bus_monitor"
  #endif
  ```
- The header text :176-187 is rewritten to this rule in S1, with THE LAYOUT (:28-49) rewritten to the per-signal
  pins. Comment edits change no binary.

### 2.4 Method names inside one file

The instrument's `arm`, `trigger` and `freeze` have the names of three engine methods (:566, :704, :836). One file
cannot hold two methods of one name.

**Decision: S1 renames the engine's three to `capArm`, `capTrigger` and `capFreeze`.** The prefix matches the
engine's own DAT names (`capCog`, `capLock`, :530-536). The call sites in the nine programs of §1.3 are edited in
the same step; `mon.arm`, `mon.trigger` and `mon.freeze` occur only there (§1.2's first command). The other engine
methods keep their names. The instrument re-uses `stackIntact()` (:797) as its own readout, since the meaning is
the same.
- **Reason:** the user API takes the plain verbs, and the engine layer is used only by the project's own programs.
- **Binary-neutral, checked (§12).** Method calls compile to method indices, and a renamed method gives the same
  image. The §1.1 probe settles it in one build pair before S1: rename the called method
  of the scratch child and compare md5s.
- **If the image changes,** every declarer's binary changes with it. S1 then lands whole with G1 in the fix set,
  and #41 (S6) waits for it.

### 2.5 Two layers: `BUS_ENGINE` and `BUS_INSTRUMENT`

From G1, a program that drives the engine directly must still get it. It must **not** get the instrument's memory:
- **The six ring programs write the fixed region** `REC_NOTE` $37F80 to $7BFFF, bytes 229,248 to 507,903
  (:513-523). The instrument's 278,656 bytes of DAT (§3.4) are part of the program image, so they would push the
  image itself, and the VAR and cog 0's stack above it, into that region. Multihandle, for example, would end its
  image near 452,092 bytes and its VAR near 456,652 (173,436 OBJ + 278,656, then + 4,560 VAR,
  `SD_RT_multihandle_tests.lst:1996-1997`). A write to the fixed region would then overwrite the program's own code
  or the instrument's memory, not spare bytes.
- **The clock-rate suite holds its own one-shot buffers** in DAT (§1.3).

**Decision:**
- `BUS_INSTRUMENT` defines `BUS_ENGINE` inside the file, as the file already defines `NEIGHBOUR_56` (:208-212).
- A program defines and exports `BUS_ENGINE` alone only to drive the engine directly.
- From S1, the fixed-region constants `REC_RING`, `REC_SEGS`, `REC_CTL`, `REC_NOTE` and `REC_META_BYTES` are
  compiled only when `BUS_INSTRUMENT` is **not** defined. A program cannot use the fixed region and the instrument's
  memory together: a reference fails to compile. A CON change costs no image bytes.
- Users see only `BUS_INSTRUMENT`. The user's guide does not mention `BUS_ENGINE`.
- After the migrations (§9), `BUS_ENGINE` remains for three programs whose subject is the engine itself:
  `RT_apparatus_busmon`, which tests the engine's own lifecycle and refusals; `SD_recorder_window_proof`, which proves
  the engine's raw readings against known edges (it scores the guard band below `REC_NOTE`, the raw `CTL_STOPLEN`
  beyond the ring, `CTL_STOPCT`, T0 and T1, none of which the instrument exposes); and `SD_bus_capture`, the old
  vehicle, which checks its own `$CC` sentinel and guard, drives the reducer alone through `launch()`, reads
  `CTL_T0`, `CTL_T1` and `CTL_ENDPTR`, and indexes its buffers directly. Neither carries a copy of the capture code;
  each uses the one object. Moving them would mean growing the instrument with readouts only they need, so they stay
  (decided 2026-12-06, when M4 found it). M4 is the clock-rate suite's one-shot alone; M5's constants stay while
  these programs read them.
- The erase and tail probes (M3) stay on the engine as well. Both print the newest segment's uncapped length
  (`took=`, `RING WRAPPED`, from `CTL_STOPLEN`), which `newestWindow()` caps at `MON_DEPTH`; the wrapped case is
  their usual one. They are diagnostics of finished investigations, not regression tests, so neither an instrument
  readout for them alone nor a capped reading is worth its cost (decided 2026-12-06). §3.2's description of
  `newestWindow()` as the decoders' `CTL_STOPPTR`/`CTL_STOPLEN` view holds for the pointer, not the uncapped length.

### 2.6 State, default builds, naming, location

- **State lives in DAT** (driver convention: DAT vs VAR, `DRIVER-ARCHITECTURE-REFERENCE.md:211-262`). The engine is
  one cog and one launch record per chip, so the instrument's state is a singleton too:
  - the owner cog;
  - the finish-started flag;
  - the mark, end and freeze stamps;
  - who froze the recording;
  - the readings;
  - the output method;
  - the line buffer;
  - the watcher mailbox;
  - **the recording memory** (§3.4): the notes, the control block, the segment table and the ring.

  The instrument has no VAR. Every declaration with the same override set reads the one recording. The watcher's
  stack is the caller's (§7).
- **Singleton.** In a recording program, the one declaration resolves to one image and one DAT launch record
  (`p2kbSpin2ObjectImageDedup`, `singleton_rule`). `#pragma exportdef` reaches the whole tree below the file that
  holds it ("Propagation is recursive", `p2kbSpin2PragmaExportdef`).
- **Default builds stay byte-identical through S1-S6.** The instrument reaches only programs that define the switch.
  The arbiter checks it by comparing every default build's `.bin` hash before and after (§8.3). G1 is the step that
  moves every image, deliberately (§9).
- **Naming.** The file keeps its name. Renaming it would touch 73 declarations, `release.yml:136`,
  `README.md:84,177`, `.release/README.md:66,188` and `src/regression-tests/README.md:513,632-659,744,747,928`, all
  for no user gain.
- **Location for 1.8:** `src/regression-tests/`. `run_test.sh` already puts that directory on the include path
  (`tools/run_test.sh:487-496`).

---

## 3. The public API

### 3.0 Configuration

| Name | Kind | Default | Meaning | Checked |
|---|---|---|---|---|
| `BUS_INSTRUMENT` | switch: `#define` and `#pragma exportdef` in the top file | absent | Compiles the instrument and the engine. Without it: pins and constants only (§2.1) | — |
| `BUS_ONESHOT` | switch, as above | absent | A one-shot capture instead of the ring (§3.5) | `#error` when `BUS_RECORDER` is also defined |
| `BUS_MISO`, `BUS_MOSI`, `BUS_CS`, `BUS_SCK` | `OBJ`-line overrides (new, `isp_bus_monitor.spin2:420-423`) | 58, 59, 60, 61 | The bus pins: the pins the driver drives | `arm`, `E_PINS` (§6.2) |
| `SD_MISO`, `SD_MOSI`, `SD_CS`, `SD_SCK` | constants a program reads (`mon.SD_CS`); **not** overrides (`isp_bus_monitor.spin2:429-432`) | each its `BUS_` pin | The bus pins under the names the 73 declarers read them by (§2.2) | — |
| `MON_MISO`, `MON_MOSI`, `MON_CS`, `MON_SCK` | `OBJ`-line overrides (new) | 57, 56, 60, 63 | Each signal's observer. Equal to its bus pin: read directly (CS only, in 1.8). Otherwise a free pin within 3 whose input selector reads the bus pin | `arm`, `E_PINS` (§6.2) |
| `MON_LANDED_PADS` | switch, `#pragma exportdef` or `-D` (exists, :208) | absent | The jumpered layout: the observers are `PAD_*` pins wired to the bus (§1A.4) | — |
| `PAD_MISO`, `PAD_MOSI`, `PAD_CS`, `PAD_SCK` | `OBJ`-line overrides under `MON_LANDED_PADS` (exist, :225-228) | 50, 51, 52, 53 | The jumpered observers | `arm`, `E_PINS` (§6.2) |
| `MON_DEPTH` | `OBJ`-line override | 245,760 | Bytes of recording memory in DAT: the ring, or the one-shot's sample buffer (§3.4) | `arm` returns `E_DEPTH` unless it is a multiple of 64, at least 192, and at most 16,383 blocks of 64 (the engine's `lengthRefused`, `isp_bus_monitor.spin2:2247-2255`); in a `BUS_ONESHOT` build, unless it is at least 1 (:2259-2265) |
| `MON_CLKFREQ` | `OBJ`-line override (exists, :354) | 320,000,000 | The clock the quiet time is computed for: 500 µs at this clock (§3.6) | — |

- **Why these defaults.** The pins are the P2 Edge card socket's, as built (§1A.2), so a program on that socket
  writes none. 245,760 is today's ring (:513-514), so a migrated program records exactly what it records today, and
  S5's graded W34 run compares like with like.
- **Every overridable constant is defined in every build,** outside every `#ifdef`, so an override never names a
  symbol the child lacks. CON costs no image bytes.
- **The checks are made at `arm`, not at compile time.** The preprocessor evaluates no expression ("There is also
  no #IF expression evaluation in this preprocessor", `p2kbSpin2PragmaExportdef`, `anti_patterns`), and from
  pnut-ts v1.55.8 `#if` is an error (memory: pnut-ts preprocessor gotchas, item 8). `#error` fires only from a taken
  `#ifdef` branch (same file, item 1), so it can test that a symbol is defined, never a constant's value. An
  oversized `MON_DEPTH` is refused by the compiler's hub limit instead (§3.4).

### 3.1 Constants and error codes

| Group | Names |
|---|---|
| Triggers (`arm`'s `trig`) | `TRIG_CALLER` (0), `TRIG_CS_FALL_N` (1), `TRIG_CS_FALL_DELAY` (2), `TRIG_BUSY_RELEASE` (3), `TRIG_INIT_CLOCKS` (4) (`isp_bus_monitor.spin2:2968-2972`). **The ring takes `TRIG_CALLER` alone. A `BUS_ONESHOT` build has no caller trigger:** its `arm` takes the one kind that names the bus condition its capture cog was built with and refuses every other, `TRIG_CALLER` included, with `E_TRIGGER_NOT_BUILT` (`triggerRefused`, :3276-3303). With no `ARM_AT_` flag that kind is `TRIG_CS_FALL_N`, whose param must equal the compiled `CS_ARM_NTH` (1; `ARM_CS2`: 2; `ARM_CS3`: 3); with `ARM_AT_BUSY_RELEASE` alone, `TRIG_BUSY_RELEASE`; with `ARM_AT_INIT_CLOCKS` alone, `TRIG_INIT_CLOCKS`; with `ARM_AT_BURST`, or both of the other two, none. No build takes `TRIG_CS_FALL_DELAY` |
| Freeze kinds (`frozenBy()`) | `BY_NONE` (0), `BY_CALLER` (1), `BY_WATCHER` (2), `BY_END` (3); `BY_TIMED` from E3 |
| Memory | `MON_DEPTH`; `MEMORY_BYTES` (the instrument's whole recording memory in DAT, §3.4) |
| One-shot event fields | `CH_MOSI`, `CH_MISO`, `CH_CS`, `CH_SCK`, `EVENT_IDX_SHIFT` (the engine's) |
| Errors (all negative) | below |

**Error codes in phase 1** (before E1, the engine's `capArm` says only TRUE or FALSE, :587). These fifteen are every
code the instrument defines (`isp_bus_monitor.spin2:2982-2996`). Every code lies below −1, so none reads as TRUE or
as the −1 a readout gives for "not known".

| Code | Value | Raised by the instrument when |
|---|---|---|
| `E_ARMED` | −201 | `arm` while a recording is ARMED, RECORDING or FROZEN, while the engine is launched by the program itself, or while another cog's claim stands (another cog is arming or stopping) |
| `E_NOT_ARMED` | −202 | the recording is not in the state the call needs: `trigger` outside ARMED; `mark`, `freezeAfter` and `freeze` outside RECORDING; `finish` with nothing armed or an armed recording not yet triggered; an owner's call, a print or `adopt` while no recording has an owner |
| `E_NOT_FROZEN` | −203 | a readout or print before FINISHED |
| `E_NOT_OWNER` | −204 | an owner-only call from another cog (§3.3), including `arm` on a FINISHED recording from a cog that is not its owner |
| `E_OWNER_RUNNING` | −205 | `adopt` while the owner's cog still runs |
| `E_FINISHED` | −206 | `finish` after a finish has begun on any cog |
| `E_PINS` | −207 | the pins break one of the ten rules of §6.2; `errorText(E_PINS)` names the rule and the pins |
| `E_DEPTH` | −208 | `MON_DEPTH` is not a length the capture takes (§3.0) |
| `E_TRIGGER_NOT_BUILT` | −209 | `arm` with a trigger the build did not compile (§3.5): any kind but `TRIG_CALLER` in the ring build; `TRIG_CALLER` and every kind but the build's own in a one-shot build |
| `E_NO_OUTPUT` | −210 | a print method with no output set |
| `E_NO_WATCHER` | −211 | `freezeAfter` with no watcher set: the window's start is still stamped, and the owner's `freeze()` freezes as the call returns, as `wirePost` does with no watcher (crc :3180-3197) |
| `E_RANGE` | −212 | a value outside the range the call takes: `freezeAfter(dtUs)` with `dtUs < 0` or a delay of more than 2^30 system clocks (`WATCH_MAX_CLKS`; 3,355,443 µs at 320 MHz, §7); `segment(index, …)` for a segment not closed or no longer in the table; in a one-shot build, `event(index)` and `sampleAt(index)` outside what was written |
| `E_JOIN_TIMEOUT` | −213 | the owner's `freeze()`, `cancelTimed()` or `freezeAfter()` waited `JOIN_MS` (200 ms) and the watcher never answered. From `freeze()` the owner froze, and the reading says `caller` |
| `E_ENGINE_REFUSED` | −214 | **every refusal made inside the engine.** The cause is in the engine's own `debug()` line (cog busy, no lock, launch timeout, late launch, lost cog, outstanding launch), printed on the arming cog if that cog is in `DEBUG_COGS`. The memory was already cleared, and the recording is left IDLE with no owner |
| `E_NOT_DONE` | −215 | `finish`: the capture cog did not report done inside `msLimit`. It is stopped where it is and its lanes and lock are given back; there is then no recording (IDLE, no owner), and every readout and print refuses |

`lastError()` returns the most recent of these that any call returned to any cog; it is one record for the object,
and `lastErrorCog()` says which cog it was returned to. A call that succeeds leaves it as it was; only an `arm` that
gets as far as clearing the memory sets it back to 0 (`isp_bus_monitor.spin2:1500-1516`).

Revision 2's `E_NO_EXTENT`, `E_NO_FIT`, `E_LAYOUT` and `E_MODE_NOT_BUILT` are removed. The memory is the compiler's
to fit (§3.4), the layout is the per-signal pins (§6), and the mode is a build choice whose other mode's readouts are
not compiled at all (§3.5).

`E_COG_BUSY` is not reported separately in phase 1. A `COGCHK(7)` made before `arm` can be overtaken before the
engine's own check, so the engine's answer is the only true one.

**From E1 (§9)** the engine records a cause for each refusal instead of printing it. It exposes the cause as
`capCause()` and its DAT text as `capCauseText(code)`, and `capArm` still returns TRUE or FALSE, so the raw callers'
tests do not change. `E_ENGINE_REFUSED` then splits one-to-one onto today's refusal texts (:538-555):

| Code | Refusal text |
|---|---|
| `E_COG_BUSY` | `msgCogRefusedHead`, `msgCogBusy` |
| `E_ARMED` | `msgOutstanding` |
| `E_COG_LOST` | `msgCogLost` |
| `E_NO_LOCK` | `msgNoLock` |
| `E_LAUNCH_TIMEOUT` | `msgNoReport*` |
| `E_LAUNCH_LATE` | `msgLateStopped*` |

The base and length refusals (`msgFatalBase`, `msgBaseAligned`, `msgFatalCount`) cannot be reached through the
instrument, which refuses first with `E_PINS` and `E_DEPTH`. At G1 `capArm` gains the pin check of §6.2 too, so an
engine-layer program is held to the same rules; its cause is `E_PINS`.

### 3.2 Methods

**What a call returns** (`isp_bus_monitor.spin2:128-135`). The calls that act return a status, 0 or a negative
`E_` code: the set-up calls, `arm`, `trigger`, `mark`, `freezeAfter`, `cancelTimed`, `freeze`, `adopt`, `finish`,
`stop`, `pinCheck`, `segment`, `newestWindow` and the print calls. The readouts return their value, and
`E_NOT_FROZEN` in its place (`E_RANGE` for an index outside the recording) when there is none to give. `stage()`,
`segments()`, `isFrozen()`, `ringBase()`, `ringBytes()`, `tableBase()`, `lastError()`, `lastErrorCog()` and
`errorText()` return their value in any state. A `BUS_ONESHOT` build has `pinCheck`, `arm`, `trigger`, `adopt`,
`finish`, `stop`, `stage`, `ringBase`, `ringBytes`, `lastError`, `lastErrorCog`, `errorText` and its four readouts,
and none of the ring's other calls (:1566-2241).

**Always present:**
- `instrumented() : yes`: TRUE in a `BUS_INSTRUMENT` build (§2.1). From G1.

**Set-up (the owner's call, or any cog's while no recording has an owner; each returns 0 or `E_NOT_OWNER`, and
`arm` keeps what was set):**
- `setOutput(pEmit) : status`: a method pointer `emit(pLine)` called once per transcript line. `pLine` points to a
  zero-terminated line with no line end. With no output set, the print methods return `E_NO_OUTPUT`.
  - A method pointer is a LONG and carries no parameter check (P2KB `p2kbSpin2MethodPointers`), so the instrument
    calls it with exactly one argument.
  - The instrument tests it for 0 before every call.
  - A pointer into the parent (`@emit`) or into another child (`@serial.str`) is valid, since the pointer encodes
    the method and its VAR base.
- `setCogPrefix(bOn) : status`: on, each line starts with `Cog<n>  `, where n is the calling cog. Turn it on for an
  output that is not the debugger (§4).
- `setAnchors(anchorDat, anchorStk, hubBytes) : status`: the three caller notes (§1.4), written into
  `NOTE_ANCHOR_DAT`, `NOTE_ANCHOR_STK` and `NOTE_HUB_BYTES` by `dump`.
  - Defaults are 0, 0, 0.
  - The crc suite passes `@suite_stack, 0, 0` (crc :3474-3476).
  - Multihandle passes `@suite_stack, @suiteCog, @suiteCog + REC_STACK_SPAN`
    (`SD_RT_multihandle_tests.spin2:516`), and calls `dumpHub()`.
- `setWatcher(watchCog) : status`: names the cog, 0..7, that the caller started on `watcherBody()` (§7); any other
  value names none. `finish` and `stop` stop that cog and forget it, so a later recording needs it started and
  named again.
- `pinCheck(busMiso, monMiso, busMosi, monMosi, busCs, monCs, busSck, monSck) : status`: the rules of §6.2 applied
  to eight pins, 0 or `E_PINS`, recording the cause for `errorText`. `arm` calls it with the compiled pins (the
  `PAD_*` pins as the observers in a landed-pad build). It is public so the apparatus reaches every rule in one
  build (§8.2), since a refused override set otherwise needs a build of its own. Any cog; it touches no pin.

Revision 2's `setProgramEnd()` and `layout()` are removed (§3.4, §6).

**The watcher's body (run by the caller's launch, not called):**
- `watcherBody()`: the timed-freeze loop (§7). The caller starts it on a cog of its choice with its own stack. For
  example: `utils.launchedOn(COG_HELPER_BASE, cogspin(COG_HELPER_BASE, rec.watcherBody(), stack))`. COGSPIN of a
  child object's method is documented (P2KB `p2kbSpin2Cogspin`: "Can be in current object or another object").
  The launch then goes through the caller's framework, so its cog map and stack registration see it. The instrument
  never starts a cog of its own.

**Arming and running (owner cog):**
- `arm(trig, param) : status` (`isp_bus_monitor.spin2:1195-1294`):
  1. claims the recording for the calling cog: where no owner stands it writes its cog number, and goes on only if
     that number is the one it reads back. Another cog's number there returns `E_ARMED` (`E_NOT_OWNER` when that
     cog's recording is FINISHED), with nothing changed;
  2. refuses with `E_ARMED` a recording that is ARMED, RECORDING or FROZEN, or an engine the program launched
     itself; then checks the compiled pins with `pinCheck` (`E_PINS`, §6.2), `MON_DEPTH` (`E_DEPTH`) and the
     trigger (`E_TRIGGER_NOT_BUILT`), all before anything is launched or any pin is touched. It reads the claim
     back once more. A refusal here changes nothing: a cog that claimed the recording in step 1 gives the claim
     back, and an owner keeps its finished recording;
  3. reclaims a launch an earlier owner's cog was stopped in the middle of, then clears everything an earlier
     recording left (§3.4, "What `arm` clears"): zeroes the notes, the control block and the ring, fills the table
     with the fill byte, resets the recording's DAT state and `lastError()`, and writes the notes' fixed fields.
     What the set-up calls hold is kept;
  4. calls the engine's `capArm(@recRing, MON_DEPTH, @recTable, @recCtl)` (the one-shot: `@recEvents` in the
     table's place). A refusal inside the engine returns `E_ENGINE_REFUSED` after the clear, and leaves IDLE with
     no owner;
  5. writes the lane-map word `LANE_MAP` into control long 14, `CTL_LAYOUT`, for the host (§6.3), and in the ring
     build stamps the window's start, which `trigger` then moves.

  The calling cog is the owner. **Arm from one cog: the claim is a test and then a set, two separate acts, and two
  cogs that call `arm` at the same instant are not arbitrated.** Hub memory has no test-and-set, and the instrument
  holds no lock before a launch allocates one. The case that passes both readings is a cog that tested before the
  other's write and wrote after the other's second reading; both cogs then clear the memory and launch (:1217-1225).
  The capture cog is always cog 7 in phase 1. Revision 2's `mode` and `cog` parameters are removed: the mode is a
  build choice (§3.5), and a user cog is a phase 2 item that can add its own method without changing this one.
- `trigger() : status`: owner only, from ARMED (`E_NOT_ARMED` otherwise). The ring records from here, and this is
  the window's start until `mark` or `freezeAfter` moves it. In a one-shot build it records nothing yet: it
  releases the capture cog to wait for the bus condition its build compiled, and the window opens on that.
- `mark() : status`: owner only, while RECORDING (`E_NOT_ARMED` otherwise). It stamps the start of the window of
  interest (CT), replacing the stamp `trigger` took. The window's start is what `freeze_us` and `call_us` count
  from.
- `freezeAfter(dtUs) : status`: owner only, while RECORDING. **It stamps the window's start now** (replacing any
  earlier mark, as `wirePost` sets `wireGoCT` :3190-3191). It then posts a timed freeze `dtUs` after that stamp to
  the watcher.
  - Out of range, it returns `E_RANGE` and stamps nothing (§7).
  - With no watcher, it returns `E_NO_WATCHER` and keeps the stamp.
  - A request still outstanding is withdrawn first (`cancelTimed`): when that finds the recording frozen by the
    watcher it returns `E_NOT_ARMED`, and when the watcher does not answer it returns `E_JOIN_TIMEOUT` with the
    stamp taken and nothing posted.
- `cancelTimed() : status`: owner only. It withdraws an outstanding timed freeze and waits up to `JOIN_MS` for the
  watcher to stand down (`E_JOIN_TIMEOUT` when it does not answer). If the freeze has already happened, it is kept:
  the recording is then FROZEN `BY_WATCHER`, with this call as its end. With none outstanding it returns 0.
- `freeze() : status`: the freeze made as the call under study returns. What it does depends on the calling cog
  (`isp_bus_monitor.spin2:1751-1806`).
  - **On the owner's cog**, while RECORDING, it stamps the end CT (`call_us`), as `wireClose` and
    `wireFreezeCaller` do (crc :3207, :3233). Then:
    - with a timed freeze outstanding, it runs the claim of §7: cancel, wait up to `JOIN_MS`, and record
      `BY_WATCHER` if the watcher froze first;
    - with a freeze another cog made through this method, it records `BY_WATCHER` with that cog's stamp;
    - otherwise it freezes and records `BY_CALLER`.

    A recording already frozen is left as it is and returns 0. In any other state it returns `E_NOT_ARMED`.
  - **On any other cog** it is a watcher's freeze, and it is taken only while the recording is RECORDING. It sets
    the engine's flag (`capFreeze()`) and stamps the time into a slot the owner reads at its own `freeze()` or
    `finish()`. **In every other state (before any `arm`, armed and not yet triggered, already frozen, finished)
    it returns `E_NOT_ARMED` and writes nothing**, so a freeze made too early cannot leave the owner's later
    `trigger()` with an empty recording. At most one non-owner cog may freeze a recording. That cog is the declared
    watcher or one caller-written structural watcher.
- `adopt() : status`: makes the calling cog the owner (`isp_bus_monitor.spin2:1320-1361`). It returns 0 when the
  calling cog is already the owner, and when a cog's number stands as the owner and `COGCHK` reads that cog
  stopped. **The state of the recording is not looked at, so it succeeds in every state, a finish that has begun
  included; `finish` itself then answers `E_FINISHED`.** It fails, and changes nothing, when no owner stands
  (`E_NOT_ARMED`: before any `arm`, after `stop`, after a `finish` that returned `E_NOT_DONE`) and while the
  owner's cog runs (`E_OWNER_RUNNING`). Two cogs that adopt the same stopped owner at the same instant are not
  arbitrated, as two that arm are not. The owner is known by its cog's number, so a program started since on that
  number is taken for the owner. This is the observer's path: it stops a suite that did not finish, then adopts
  and finishes (§3.3).
- `finish(msLimit) : status` (owner; `isp_bus_monitor.spin2:1364-1431`):
  1. **runs once**: a second call, from any cog, returns `E_FINISHED`. A finish cut off part-way, by its cog being
     stopped, is not repeated, and its partial transcript is what the log holds (crc :750-751, :3272-3275);
  2. needs a recording that was triggered: with nothing armed, or an armed recording not yet triggered, it returns
     `E_NOT_ARMED` at once and the recording stands;
  3. stops the watcher, if any;
  4. if the owner's `freeze()` had not frozen it: takes another cog's `freeze()` as `BY_WATCHER` with its stamp, or
     else freezes `BY_END` and stamps the end and freeze times (crc :3287-3291). A timed freeze that had stopped
     the ring and that the owner's `freeze()` never came to claim reads `BY_END` too;
  5. waits up to `msLimit` for done (`waitDone`). **If the capture cog does not report done, it is stopped, its
     lanes and lock are given back, and `finish` returns `E_NOT_DONE`: there is then no recording (IDLE, no
     owner);**
  6. computes the readings and health.

  The readouts are valid only after a `finish` that returned 0. **`finish` prints nothing.** The caller prints the
  software line first, then the label (§1.4).
- `stop() : status` (`isp_bus_monitor.spin2:1434-1476`): gives back what the instrument holds, from any state and
  whatever call an earlier owner's cog was stopped in. The owner's call (`E_NOT_OWNER` from another cog).
  - The ring build stops the watcher's cog.
  - A capture cog still launched is given `STOP_WAIT_MS` (100 ms) to end (the ring's is told to freeze first),
    then stopped and reclaimed through `waitDone`, which returns its lanes.
  - A launch or a reclaim that was itself cut off is completed (`reclaimCapture`): a capture cog still holding the
    launch's lock is stopped, the lock is returned, and **the three observers are returned to the default
    (`WRPIN` 0) when nothing runs on cog 7.** The observers are touched only to clean up after a launch this
    instrument made and has not yet seen reclaimed; a `stop` after `finish`, or with nothing launched, touches no
    pin.
  - The recording is then gone: IDLE, no owner, and the readouts refuse.
  - With no owner any cog may call it: the ring build stops the watcher's cog if one is set, nothing else is read
    or written, and it returns 0.

**Live readouts (any cog, in any state):**
- `stage()`: the engine's `CTL_STAGE`.
- `segments()`: closed segments, from `CTL_SEGS`.
- `isFrozen()`: TRUE once `CTL_FREEZE` is set.
- `ringBase()`, `ringBytes()`, `tableBase()` (addresses inside the instrument's DAT, and `MON_DEPTH`).
- `lastError()`, `lastErrorCog()` and `errorText(code)` (the DAT text; for `E_PINS`, the rule and its pins rendered
  into a buffer of the object's own).

These are what a caller-written structural watcher builds on: the FLUSH/NTH/LONG/DIAG_SECTOR modes of the audit
vehicle (`watchOnce()` and `watchDiagSector()`, :2250-2347 after M1) stay with that caller.

**Readouts after `finish` (any cog, read-only), ring mode.** Each returns `E_NOT_FROZEN` before a `finish` that
returned 0:
- `frozenBy()`, `freezeUs()` (freeze − start), `callUs()` (end − start; when the owner made no `freeze()` of its
  own it runs to `finish()`, which is no call's return);
- `segsInWindow()` and `guardJoined()` (each −1 when unknown, printed `na`: the recording ran 2^31 system clocks
  or more from `trigger()` to its freeze, 6.7 s at 320 MHz, so its stamps cannot be compared, or the table wrapped
  inside the window);
- `wrapped()`, `ringExtent()` (bytes to dump), `metaLength()`;
- `tableChanged()`, `stackIntact()` (the engine's, which answers FALSE before any launch);
- `segment(index, pRec) : status` (copies one `{startPtr, startCT, lastPtr, lastCT}`; `E_RANGE` for a segment not
  closed or no longer in the table);
- `sampleAt(offset)` (one ring byte, modulo the ring);
- `newestWindow(pStart, pLen) : status` (the on-target decoders' `CTL_STOPPTR`/`CTL_STOPLEN` view).

Revision 2's `guardOn()` and `guardChanged()` are removed with the guard band (§3.4).

**Readouts after `finish`, one-shot mode** (what `SD_RT_clock_rate_tests` reads directly today, :766-785). These
are compiled only in a `BUS_ONESHOT` build:
- `stageReached()` (`CTL_STAGE`; `STAGE_REDUCED` when the capture completed);
- `eventCount()` (`CTL_EVENTS`);
- `event(index)` (one reduced event long; decode it with `CH_*` and `EVENT_IDX_SHIFT`; `E_RANGE` outside the events
  written);
- `sampleAt(index)` (one raw sample, 0..`MON_DEPTH` − 1; `E_RANGE` outside the buffer).

**Transcript (owner cog, after `finish`).** Each returns a status: 0, `E_NOT_OWNER`, `E_NOT_ARMED` (no recording
has an owner), `E_NO_OUTPUT` or `E_NOT_FROZEN`:
- `printAll(seq, pTail) : status`: `printLabel(seq, pTail)`, `printReading(seq, −1)`, `printHealth(seq)` and
  `dump(seq, TRUE)`, in the order the host needs. It is the user's one call. A caller that needs a software line
  prints it before this call, as before `printLabel`.
- `printLabel(seq, pTail) : status`: `REC CAPTURE seq=<seq> clk=<clkfreq> hp_init=<hp> `, followed by the caller's
  own `key=value` words. `hp_init` is the half-period of the 400 kHz initialisation clock,
  `(clkfreq + 400_000) / 800_000`.
  - The fields that describe the experiment (`id`, `row`, `arm`, `rep`, `win`, `dt_us`, `speed`, `hp`) belong to
    the caller. The instrument does not declare the driver.
  - `parse_label` is order-free (`rec_extract.py:606-614`).
  - The caller prints its software line (`[wire34] seq=…`, crc :3260) **before** this call (§1.4).
- `printReading(seq, wTarget) : status`: the exact `REC READING` words of the crc suite (crc :3458-3460), with
  `w_target=` set to `wTarget`: `REC READING seq= segs= stage= done= frozen_by= freeze_us= call_us= segs_in_call=
  guard_joined= wrapped= ring_dump= w_target=` (`isp_bus_monitor.spin2:3218-3219`). `frozen_by` is `caller`,
  `watcher` or `end`.
  - The crc suite passes −1.
  - The audit vehicle passes its watcher's target segment, or −1 when the caller froze (audit :2005).
- `printHealth(seq) : status`: the exact `REC HEALTH` words (crc :3461, :3318): `REC HEALTH seq= guard_changed=0
  table_changed= cog7_stack= guard_on=0`. `guard_on=0` and `guard_changed=0` are printed in every capture, since
  there is no guard band (§3.4).
- `dump(seq, suiteDone) : status`: completes the 16 notes with the six that `arm` does not write: the caller's
  three (`setAnchors`), `clkfreq`, `suiteDone` and whether cog 7 reported done. It then prints
  `** REC META #$xxxx_xxxx:` (the notes, the control block and the table's closed entries) and
  `** REC RING #$xxxx_xxxx:` (`ringExtent()` bytes) with 16-byte rows. This is the crc `wireDump` and `wireHeading`
  (:3463-3509).
- `dumpHub() : status`: `** REC HUB #$xxxx_xxxx:` from $00000 for `hubBytes`; nothing is printed for a length
  of 0. It is for a caller that set it, as multihandle does (`SD_RT_multihandle_tests.spin2:549`).
- `printNoCapture(seq, reason, pTail) : status`: a capture that holds no ring, in the two forms the host grades as
  unrecorded. **Both print a label**, with the window word last, so the caller's words must not carry a `win=`
  (`isp_bus_monitor.spin2:2123-2189`, :3226-3229):
  - `reason <> 0`, the status that left the run unrecorded (`arm`'s refusal, or `finish`'s):
    `REC CAPTURE seq=<seq> clk=<clkfreq> hp_init=<n> <the caller's words> win=REFUSED`; then
    `  nothing was recorded (status <reason>): <errorText(reason)>`; then a `REC READING` with `segs=0 stage=0
    done=0 frozen_by=none freeze_us=0 call_us=0 segs_in_call=na guard_joined=na wrapped=0 ring_dump=0
    w_target=-1`. No block is printed. The owner's call, or any cog's while no recording has an owner, as after a
    refused `arm`.
  - `reason == 0`, a recording that ran and was finished, whose window of interest the caller never reached:
    the label with `win=NOT_REACHED`, a line saying so, a `REC READING` with the recording's own `segs`, `stage`,
    `done` and `frozen_by` and the rest as above, and the `REC HEALTH` line. Owner only, after `finish`.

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

- `BUS_ONESHOT` runs ARMED → `trigger()`, which only releases the capture cog → the bus condition the build
  compiled opens the window (CS fall N, …) → DONE (`CTL_DONE`, reduced) → `finish` → FINISHED. It has no caller
  trigger and no freeze (§3.1).
- A `finish` whose capture cog does not report done inside its limit leaves IDLE with no owner, as `stop` does
  (`E_NOT_DONE`), and so does an `arm` the engine refused (`E_ENGINE_REFUSED`).
- **Calls out of order return an error and change nothing:**
  - `trigger` outside ARMED → `E_NOT_ARMED`;
  - `mark`, `freezeAfter` and `freeze` outside RECORDING → `E_NOT_ARMED` (the owner's `freeze` on a recording
    already FROZEN returns 0);
  - `finish` with nothing armed, or on an armed recording not yet triggered → `E_NOT_ARMED`;
  - `arm` in ARMED, RECORDING or FROZEN → `E_ARMED`. This keeps the existing contract of `outstandingRefused`
    (:872): the standing launch is kept;
  - a readout before FINISHED → `E_NOT_FROZEN`;
  - a second `finish` → `E_FINISHED`.
- **Cog rules:**
  - The cog that calls `arm` owns the recording. `trigger`, `mark`, `freezeAfter`, `cancelTimed`, `finish`, `stop`,
    the set-up calls and the print methods from any other cog return `E_NOT_OWNER`, and so does `arm` on a FINISHED
    recording, which the owner may still be printing. While no recording has an owner, the set-up calls, `stop` and
    `printNoCapture` with a reason may be called from any cog, and the other owner's calls return `E_NOT_ARMED`.
    The line buffer and the window's stamps are single and live in DAT.
  - **`arm` is not arbitrated between cogs.** Its claim is a test and then a set (§3.2), so a program arms the
    instrument from one cog.
  - **Ownership moves only by `adopt()`, and only from a stopped owner.** The crc suite arms on cog 1. When the
    observer on cog 0 stops that cog, cog 0 finishes and dumps (crc :747-754). WIRE-41 C1 needs the same. Under the
    instrument, cog 0 calls `rec.adopt()`, `rec.finish(…)`, and the print calls. Requiring a stopped owner is what
    makes this safe without a lock: no other cog can be inside an owner-only call. `adopt` is allowed whatever call
    the owner's cog was stopped in, so `stop` can always be reached. If the owner was stopped mid-finish, `adopt`
    succeeds and it is `finish` that returns `E_FINISHED`: the partial transcript stands, as crc :750-751 rules,
    and the new owner's `stop()` ends that recording. What the new owner can do, by where the owner stopped
    (`isp_bus_monitor.spin2:1336-1347`):

    | The owner's cog was stopped | The new owner may call |
    |---|---|
    | inside `arm` | `stop`, which reclaims a launch that call had begun; or `arm`, which does the same reclaim first |
    | armed, not triggered | `trigger` and on, or `stop` |
    | recording, or inside `freeze` | `finish`, which freezes `BY_END` when the owner's `freeze` had not completed; the prints; `stop` |
    | inside `finish` | `stop`; `finish` answers `E_FINISHED` |
    | finished, or inside a print | the prints, again from the label; `stop`; or `arm` |
  - `freeze` may be called from any cog, with the single-writer rule of §3.2; from a cog that is not the owner it
    is taken only while RECORDING. `stage`, `segments` and `isFrozen` may be called from any cog.
  - The readouts may be read from any cog after FINISHED.
  - **A cog that prints must be in `DEBUG_COGS`** when the output is the debugger. A `debug()` on a cog outside the
    mask prints nothing, and nothing reports it (P2KB `p2kbSpin2DebugMask`, `debug_cogs_interaction`). The owner and
    any adopter print; the watcher and the engine's cog never do.

### 3.4 The recording memory: the instrument's own DAT

**Decision: the ring, the segment table, the control block and the notes are the instrument's DAT, sized by
`MON_DEPTH`. `setProgramEnd()`, `E_NO_EXTENT`, `E_NO_FIT`, the guard band ($30000 to `REC_NOTE`, crc :576-579) and
the `REC_NOTE` ceiling ($37F80, 229,248 bytes) are removed. The compiler does the fit check.**

**Why DAT.** The project's convention puts singleton state in DAT and per-instance state in VAR
(`DOCs/procedures/DRIVER-ARCHITECTURE-REFERENCE.md:213-221`), and P2KB says it in the same terms: "Think of DAT
variables as CLASS variables and VAR variables as INSTANCE variables" (`p2kbSpin2KwDAT`, `instance_model`). The
instrument is a singleton: one cog 7, one launch record (already DAT in the engine, :526-563) and one recording. Its
memory is therefore class state. In VAR, a second identical declaration anywhere in the program would silently get
a second copy of the memory; in DAT, identical declarations share the one copy (§2.3). Stephen, 2026-12-04: "make
sure you understand that `var` is for instance variables, and `dat` is for class variables" (§13).

**The layout,** one DAT block under `#ifdef BUS_INSTRUMENT`, in this order so that the `REC META` block stays
contiguous (§1.4):

| DAT (after one `ALIGNL`) | Ring build | One-shot build |
|---|---|---|
| `recNotes LONG 0[16]` | 64 B | — |
| `recCtl LONG 0[16]` | 64 B | 64 B (the engine uses 9, :405) |
| `recTable LONG 0[REC_SEG_MAX * 4]` | 32,768 B | — |
| `recRing BYTE 0[MON_DEPTH]` | `MON_DEPTH` | the sample buffer, `MON_DEPTH` |
| `recEvents LONG 0[EVENT_MAX]` (after a second `ALIGNL`) | — | 81,920 B (`EVENT_MAX` 20,480, :332) |
| **`MEMORY_BYTES`** | **`MON_DEPTH` + 32,896** | **`MON_DEPTH` (rounded up to a multiple of 4) + 81,984** |

The ring build's 32,896 fixed bytes equal today's `REC_META_BYTES` (`REC_RING − REC_NOTE`, :516-523), so `REC META`
keeps its length. The table stays 2,048 entries whatever `MON_DEPTH` is (§12 says why it is not scaled).
`MON_DEPTH` sizes the ring through the `OBJ`-line override, so a declaration that overrides it is a distinct
compiled image (§2.3).

**The evidence and the consequences, point by point:**
1. **The engine needs no fixed address.** `capArm` and the capture cog take the ring, its length, the table and the
   control block as parameters (:566, :1043). Only `REC_SEG_MAX` (:1149) and `REC_QUIET_CLKS` (:1092) are
   immediates, and neither is an address.
2. **Alignment: one `ALIGNL` before `recNotes`.** In DAT, data is packed: "ALIGNL aligns the next data element to
   the beginning of the next long", and "elements after the ALIGNL are still packed right after each other"
   (P2KB `p2kbSpin2AsmAlignl`). Every element of the block is a whole number of longs (64, 64, 32,768, and
   `MON_DEPTH`, a multiple of 64 by the `E_DEPTH` rule, §3.0), so one `ALIGNL` long-aligns all of them. The FIFO
   needs no more: WRFAST and FBLOCK take "S[19:0] = start address, with S[1:0] = %00 when wrapping" (P2KB
   `p2kbPasm2Wrfast`, `p2kbPasm2Fblock`), and every segment opens at the ring's base plus a multiple of 64
   (:1166-1174). The engine does not check the ring's address (it checks the pin base and the length only,
   :591-597, :858), so the `ALIGNL` is the instrument's to keep. The suites already use the directive in DAT
   (`SD_RT_multihandle_tests.spin2:349`).
3. **DAT is part of the program image, so the image grows by the memory.** A zero array in DAT is counted in the
   listing's OBJ bytes and is written into the `.bin`. The clock-rate suite shows it: its DAT buffers (32,768 +
   81,920 + 36 = 114,724 bytes, §1.3) sit inside OBJ bytes 235,680 (`SD_RT_clock_rate_tests.lst:1563`), and its
   `.bin` is 245,761 bytes (`ls -l`, 2026-12-04 15:17; the two files are from different builds). An instrumented
   build's image and `.bin` grow by `MEMORY_BYTES` plus the instrument's code: **278,656 bytes at the default
   depth, 163,968 at `MON_DEPTH = 131_072`.** A build without `BUS_INSTRUMENT` compiles none of it and is unchanged.
4. **The download carries those bytes.** The bench downloads with `pnut-term-ts --headless -r <bin>`
   (`tools/run_test.sh:813`) at the binary's own debug baud, 2,000,000 (:726-731; the logs' "Serial port opened …
   at 2000000 baud"). Four downloads of 2026-12-03, each of a `.bin` whose md5 equals the log's `BINARY md5` line,
   timed from "Starting download" to "Download completed":

   | `.bin` | Bytes | Download | Log (`tools/logs/`) |
   |---|---|---|---|
   | `RT_apparatus_busmon` | 54,473 | 1.269 s | `RT_apparatus_busmon_261203-200229.log` |
   | `SD_RT_smoke_tests` | 91,666 | 1.717 s | `SD_RT_smoke_tests_261203-223054.log` |
   | `SD_RT_error_injection_tests` | 157,558 | 2.500 s | `SD_RT_error_injection_tests_261203-205214.log` |
   | `SD_RT_crc_validation_tests` | 161,402 | 2.564 s | `SD_RT_crc_validation_tests_261203-204958.log` |

   The time is linear in the size: the first and last give 12.11 µs per byte (about 82.6 KB/s) above a fixed
   0.61 s, and the middle two lie within 0.02 s of that line. **Estimated, not measured on an instrumented build:
   the memory adds about 3.4 s to each download at the default depth (278,656 × 12.11 µs) and about 2.0 s at
   131,072 (163,968 bytes).** The fit is measured up to 161 KB and extrapolated above it. `run_test.sh` allows 60 s
   of download grace before its silence watchdog counts (`RT_DOWNLOAD_GRACE_SECS`, :747, :789), far above the
   added time.
5. **The fit check is still the compiler's.** The limit is OBJ + VAR ≤ 500,600 bytes (memory: hub limit, measured
   2026-12-01 by padding VAR). The memory now counts in OBJ instead of VAR, and the sum is the same, so a program
   that cannot hold it fails at compile time and never runs. That a DAT byte counts against the limit exactly as a
   VAR byte does was not measured separately (§12). The limit lies below the debugger's 16 KB at $7C000 (:509).
6. **What `arm` clears, and why.** VAR is "initialized to zero at run time" (P2KB `p2kbSpin2KwVAR`, notes); DAT is
   not. DAT starts as the image's bytes, zeros from `BYTE 0[n]` and `LONG 0[n]`, only on a fresh download. Nothing
   re-initialises it while the program runs, so a second `arm` in one run, or any re-entry of the program's code
   without a fresh load, finds the previous recording's bytes. The host decodes the ring and the table as dumped
   and takes the segments from the table (`rec_extract.py:242-254`, :350), so stale bytes would read as samples or
   segments. **The rule: `arm` leaves
   nothing of an earlier recording.** Before the launch it zeroes `recNotes`, all 16 longs of `recCtl` and `recRing`
   (and `recEvents` in a one-shot build), fills `recTable` with the fill byte (`TABLE_FILL`, `$5A`), resets the
   recording's DAT state (stamps, readings, freeze kind, last error, watcher mailbox), and writes the notes' fixed
   fields (`clearRecording`, `isp_bus_monitor.spin2:3391-3414`); `capArm` then clears the engine's control longs
   again (`longfill(pCtl, 0, CTL_LONGS)`, :604). What the set-up calls hold is kept: the output, the cog prefix,
   the anchors and the watcher's cog. Nothing depends on the image's initial zeros.
7. **Size of one DAT block.** The largest DAT buffer built in this tree is the clock-rate suite's 114,724 bytes, in
   its top object (point 3). A 278,656-byte DAT block in a child object has not been built (§12); S1's check_compiles
   entries build it.

Revision 4 gave "VAR is not downloaded" as the reason for VAR. It was the reason for the wrong choice: download time
is the price of the right storage class, and point 4 states it.

**What depended on the fixed addresses, and what changing it costs:**
- **The host: nothing.** It reads every address from the notes (`rec_extract.py:242-254`, :350). Dump rows are
  offsets from 0 and headings carry lengths, not addresses (:60-65, :128-136). The grep of §1.4 finds no fixed
  recorder address in `tools/`. `REC META` stays contiguous by declaration order (:243-247).
- **The six ring programs** of §1.3 use `REC_RING`, `REC_SEGS`, `REC_CTL` and `REC_NOTE` directly. Each keeps
  working on the engine's fixed constants, as a `BUS_ENGINE` program, until its migration (M2 in R2, S5 in R5, and
  M1, §9). The constants are deleted after the last one (M5). The cost is the migrations already planned. The window
  proof, `SD_bus_capture` and the erase and tail probes stay on the engine (§2.5), so M5 waits on them as well.
- **The crc suite's fit check and band** (`wireVarMark` :697, `WIRE_EXTENT_ALLOW` :575, the band :576-579, the test
  :3123-3129) are deleted at S5.
- **The `REC HEALTH` words.** The grader requires `guard_changed` to be falsy (`capture_inventory.py:1518-1521`).
  The instrument prints `guard_on=0 guard_changed=0`, which is true of a build with no band. The host is unchanged.
- **Multihandle's `REC HUB` block and anchors** do not depend on the region and are kept (`setAnchors`, `dumpHub`).
- **Captures compared across the change** have a different ring address and a different compilation structure
  (memory: compilation structure is an instability axis). Decoding does not depend on the address. The structure
  difference is covered by S5's graded W34 run (§8.3) and by landing S5 after the compared captures (§9).
- **The PASM: nothing.**

**The budget of today's recording programs** at the default depth (278,656 bytes), before the instrument's own
code, which is not measured (§12). The memory adds to OBJ, not VAR; the column "Left" is 500,600 − OBJ − VAR −
278,656 either way. The listing's build flags were not read; a recording build's OBJ is larger by its recording
code.

| Program | OBJ | VAR | Left after 278,656 | Listing (date) |
|---|---|---|---|---|
| `SD_RT_crc_validation_tests` | 155,868 | 36 | 66,040 | `.lst:1688-1689` (12-04 06:27) |
| `SD_RT_error_injection_tests` | 147,568 | 32 | 74,344 | `.lst:1641-1642` (12-04 06:27) |
| `SD_RT_multihandle_tests` | 173,436 | 4,560 | 43,948 | `.lst:1996-1997` (12-03 06:38) |
| `diagnostic-tests/SD_bus_transaction_audit` | 121,560 | 34,120 | 66,264 | `.lst:1417-1418` (12-04 06:27) |
| `diagnostic-tests/SD_recorder_window_proof` | 114,516 | 28 | 107,400 | `.lst:1295-1296` (11-30 05:23) |
| `SD_RT_fsck_tests` (for contrast) | 192,528 | 305,896 | **−276,480** | `.lst:2344-2345` (12-03 06:39) |

The clock-rate suite is a one-shot. At M4 its DAT buffers (32,768 + 81,920 + 36 = 114,724 bytes, §1.3) become the
instrument's DAT with `MON_DEPTH = 32_768` (114,752 bytes). Its image, hub use and download each grow by 28 bytes,
before the instrument's code. Each listing is newer than its program's source file. Measured at the move (2026-12-06):
the default build grew by 5,000 bytes in all (OBJ 236,188 → 241,188, the instrument's state, error texts, line
buffers and methods), leaving 259,360 bytes under the hub limit.

**Rule NR (no recording in large programs): programs that carry a large VAR never record.** The filesystem-check
and filesystem-audit programs carry the fsck utility's 256 KB cluster bitmap (`isp_fsck_utility.spin2:357`), and they are built **without** the
instrument. Even the smallest depth needs 33,088 bytes in a ring build (192 + 32,896), against 2,176 bytes of
headroom in fsck_tests. To see the bus traffic such a program makes, a small targeted test makes the same traffic
and records it. The bus-transaction audit vehicle (`diagnostic-tests/SD_bus_transaction_audit.spin2`) is a
recording program of that kind; it does not carry the bitmap. The user's guide states NR in its budget chapter
(§5.2).

### 3.5 Modes are a build choice in 1.8

- **`BUS_INSTRUMENT` alone gives the ring.** Inside the file, `BUS_INSTRUMENT` without `BUS_ONESHOT` defines
  `BUS_RECORDER`, as the file already defines `NEIGHBOUR_56` (:208-212). The engine's ring code is selected by
  `BUS_RECORDER`, as today (`#ifdef BUS_RECORDER`, :1042 and :1238).
- **`BUS_ONESHOT` gives the one-shot.** Defining both `BUS_ONESHOT` and `BUS_RECORDER` stops the build with `#error`.
  pnut-ts supports `#error` (memory: pnut-ts preprocessor gotchas).
- **Programs that define `BUS_RECORDER` themselves today** (`SD_RT_crc_validation_tests.spin2:405-406`) keep working
  unchanged.
- **Both lines are needed** in the top file: the pragma does not define the symbol in the file that holds it, and a
  symbol is exported only once (P2KB `p2kbSpin2PragmaExportdef`).

**The instrument must compile in both builds.** `capFreeze()`, `CTL_SEGS`, `CTL_STOPPTR`, `CTL_STOPCT`,
`CTL_STOPLEN` and every `REC_*` constant exist only under `BUS_RECORDER` (:394-403, :484-524, :834-858). The
instrument's ring code sits under its own `#ifdef BUS_RECORDER`, and its one-shot readouts under `#else`. A one-shot
readout called in a ring build is therefore a compile error, which is why `E_MODE_NOT_BUILT` is gone. check_compiles
entries compile each build (§9 S1). The globs of `tools/check_compiles.sh` (:41-48) do not reach `isp_*` objects.

Making both modes runtime would put both capture cogs in one image. After G1 that would cost only the instrumented
programs, not all 73. Q4 (§13) keeps it a build choice for 1.8.

### 3.6 Limits a user must know

These go into the user's guide and the example's header (§5). Every figure is at `MON_CLKFREQ` = 320 MHz and the
default `MON_DEPTH` unless stated.

- **Rate and capacity.** One sample per 2 sysclks (`REC_XFRQ`, :487): 160 MB/s at 320 MHz, 100 MB/s at 200 MHz.
  The default 245,760 bytes (3,840 × 64, :513-515) hold 491,520 sysclks of bus: 1.536 ms at 320 MHz, 2.458 ms at
  200 MHz. A 512-byte sector is 4,096 bits. For 25 MHz SPI at 320 MHz the driver clocks a bit in 14 system clocks
  (half-period 7, 22.9 MHz), which is 7 bytes of ring a bit: **28,672 bytes of ring a sector**, 179 µs of clocking
  (`isp_bus_monitor.spin2:177-180`; `tools/rec_extract.py:159-162`, `driver_hp`).
  - **The idle tail.** A segment that closes on silence has first run on through the quiet time, writing
    `REC_QUIET_CLKS / 2` = 80,000 bytes of idle past its last edge, and the next segment opens `REC_MARGIN`
    (128 bytes) past that edge, inside the idle. The idle bytes went round the ring as any bytes do and overwrote
    its oldest ones (`isp_bus_monitor.spin2:166-171`, :314-327).
  - **What the ring is sure to hold.** Of the bus before the newest segment, `MON_DEPTH` less one tail and one
    margin: `MON_DEPTH` − 80,128 bytes, which is 165,632 at the default, 1.035 ms of active bus (:174-175).
  - **The depth rule.** To be sure of N bytes from before the newest segment, `MON_DEPTH` is at least
    `REC_QUIET_CLKS / 2 + REC_MARGIN + N`, rounded up to a multiple of 64. **N sectors of data need
    80,128 + N × 28,672 bytes at 320 MHz** (:176-180): 108,800 for one sector, 137,472 for two.
  - With `MON_DEPTH` at or below the tail (80,000), every close on silence overwrites the whole ring: only the
    newest segment survives, and only when the freeze closed it (:181-182). Such a ring still records a window
    frozen while the bus is active.
  - Idle time between segments costs only the 128-byte margin (:107, :499).
  - **The segment limits.** The table holds 2,048 segments (`REC_SEG_MAX`), indexed modulo 2,048, so it keeps the
    newest 2,048. A segment takes `REC_MARGIN` bytes of ring at least, so the ring holds at most
    `MON_DEPTH / REC_MARGIN` of them: 1,920 at the default, where the ring wraps first. A ring above 262,144 bytes
    (`REC_SEG_MAX * REC_MARGIN`) can hold more segments than the table, which then wraps first
    (`isp_bus_monitor.spin2:752-759`). `segment(index, …)` returns `E_RANGE` for a segment no longer in the table.
  - **The window's counts need a recording under 2^31 system clocks** from `trigger()` to its freeze (6.7 s at
    320 MHz, 10.7 s at 200 MHz). Beyond that the stamps cannot be compared: `segs_in_call` and `guard_joined` print
    `na`, and the ring is taken as wrapped and dumped whole (`isp_bus_monitor.spin2:3655-3676`, :3738-3742).
- **`MON_DEPTH`** is a multiple of 64, at least 192, and at most 16,383 blocks of 64 (1,048,512 bytes); `arm`
  returns `E_DEPTH` otherwise (§3.0).
- **Segments open only on a CS or SCK edge** (`REC_SE_CS`, `REC_SE_SCK`, :504-507). A change on MOSI or MISO alone
  opens nothing. A card's busy release on MISO with no clock running is recorded only inside an open segment.
- **Blind time at a segment's opening:** the first sample is taken about 16 to 29 sysclks after the opening edge.
  On the one pass in 511 that also reads the freeze flag, it is about 47 (:162-166). That is one to two SCK periods
  at 25 MHz.
- **Blind time at a close:** about 150 sysclks (two QDIVs and the table writes). An edge in that time opens the next
  segment that much later (:166-168).
- **The quiet time is fixed in sysclks,** `REC_QUIET_CLKS = MON_CLKFREQ / 2_000` (:498). At the default
  `MON_CLKFREQ` it is 160,000 sysclks: 500 µs at 320 MHz, 800 µs at 200 MHz. A program at another clock may set
  `MON_CLKFREQ` to its `_CLKFREQ` to get 500 µs; the tail is then `MON_CLKFREQ / 4_000` bytes (50,000 at
  200 MHz).
- **Memory.** `MEMORY_BYTES` of DAT (§3.4), part of the program image and of its download (about 3.4 s more at
  the default depth over the 2 Mbaud link, estimated). The compiler refuses a program that cannot hold it. Rule NR
  applies. `arm` clears the memory each time; nothing relies on its initial zeros.
- **Pins.** Each smart-pin signal needs a free observer within 3 pins of its bus pin; CS is read directly; the four
  lanes lie in one group of 8 pins starting at a multiple of 8 (§1A, §6.2). Observers need not be contiguous and the
  bus may be wired in any order. Which pins are free is the user's design (§1A.3): the instrument depends on nothing
  outside the group of pins it is handed. A wiring that fits no group of 8 needs the jumpered layout, wired as that
  design decides (§1A.4).
- **One group of 8 in v1.8.0.** 16- and 32-pin capture comes after v1.8.0 (W2, §9).
- **Resources.** Cog 7 (`CAPTURE_COG`, refused if it is running, never taken from its owner, :620-623) and one
  hardware lock per launch (`LOCKNEW` :674; refused with none free, :551). A timed freeze adds the watcher's cog and
  stack.
- **`DEBUG_COGS` must exclude cog 7** (:193). The capture cog runs with the interpreter suspended and relies on no
  debug interrupt taking it (:1044-1047). An enabled cog takes a debug interrupt at every COGINIT
  (P2KB `p2kbSpin2DebugMask`).
- **An observer must not be a debugger pin in use.** On the Edge socket P63, the debugger's default receive pin, is
  SCK's observer, so the program moves the receive pin to a pin its design leaves free, `DEBUG_PIN_RX = 54` in this
  project's programs (:191-192; `RT_apparatus_busmon.spin2:104`). P62, the default transmit pin, is never an observer while the debugger runs.
  The instrument cannot check either: `DEBUG_PIN_TX` and `DEBUG_PIN_RX` are the top file's constants
  (`p2kbSpin2SpecialConfigurationSymbols`), and a child object does not see them. The guide states it; the external
  header's observers (§1A.3) touch neither.
- **Silent output.** A print from a cog outside `DEBUG_COGS` prints nothing, without error (§3.3).
- **Declare it once** (§2.3).

---

## 4. Output path

**Decision: an injected output method; the instrument holds no `debug()` format string.** (Q3, §13.)

The instrument renders each transcript line into one DAT line buffer, then calls the caller's `emit(pLine)` through a
method pointer (`p2kbSpin2MethodPointers`). A program on the debugger passes a one-line method,
`PRI emit(p) / debug(zstr_(p))`. A program on its own serial object passes that object's string writer.

**Why not `debug()` in the object:**
- **DEBUG data ceiling.** The compiler reports the ceiling on each listing's last line, and in this tree it is about
  10.5 KB, not 16 KB:
  - `SD_bus_capture.lst:1907`: "5_381 of 10540 bytes";
  - `SD_RT_error_injection_tests.lst:1642`: "753 of 10700";
  - `SD_RT_crc_validation_tests.lst:1518`: "615 of 10706".

  These line numbers are revision 2's. The error-injection and crc listings have been rebuilt since (2026-12-04
  06:27), so they are **stale** as line numbers; the ceilings were not re-read. The table counts every literal
  `debug()` format string. Its byte overrun fails silently on hardware (memory: the DEBUG data cap). A transcript
  block in the object would put its strings into every recording program's count. With an injected method the
  instrument costs one record, the caller's `zstr_` line.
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
not re-implement it. The cost of handing back lies elsewhere:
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
(§3.1). From E1 they become causes. Callers that must keep the evidence in the log print `errorText(lastError())`.
`RT_apparatus_busmon`, a `BUS_ENGINE` program, prints `capCauseText(capCause())`, so its `.expect` lines keep their
text.

---

## 5. The deliverable: the object, a user's guide, and examples

Stephen's direction names three things, each essential to a standalone instrument: the object's shape, a user's
guide, and the ways this project uses it today documented as its examples (the note at §13 Q1). The object's shape
is §2 and §3. This section gives the example program, the guide's outline, and the examples.

### 5.1 The example program

**`src/regression-tests/SD_bus_recorder_example.spin2`** (Q6, §13: next to the object, per the ruling). **It is one
recorded sector read:** it mounts the card, records the bus while the driver reads sector 0, prints the recording,
and shuts the driver down. It has no watcher and no timed freeze. Its header carries the pins, the depth rule and
the limits of §3.6.

1. **Configuration.**
   - It declares its own pins, the Edge socket's 58 to 61 (the external header's 18 to 21 under
     `SD_PINS_EXTERNAL`), and declares the instrument with the conditional `OBJ` line of §2.2 as
     `| MON_DEPTH = RING_BYTES`: 245,760, or 131,072 under `EXAMPLE_SMALL_DEPTH`. The Edge build names no pin. The
     `SD_PINS_EXTERNAL` build adds the eight-pin line of §1A.3, `BUS_MISO = SD_MISO, MON_MISO = 17, …`, which its
     header also shows as the form for other wiring.
   - It defines and exports `BUS_INSTRUMENT` unless `EXAMPLE_NO_RECORDER` is defined, so the default build
     records. The header says that deleting the two lines builds the same program without the recorder.
   - It exports `SD_INCLUDE_RAW`, for the driver's raw sector read.
   - On the Edge socket it sets `DEBUG_PIN_RX` off P63 (to 54, as `RT_apparatus_busmon.spin2:104` does), since P63
     is SCK's observer (§1A.1). The external header's build moves nothing.
   - It sets `DEBUG_COGS` to `%0000_0001`: cog 0, which prints every line, and not cog 7.
2. **Set-up.**
   - It mounts the card.
   - It calls `rec.setOutput(@emit)`, then `rec.arm(rec.TRIG_CALLER, 0)`, then `rec.trigger()`, all on cog 0, each
     only when the one before it returned 0.
3. **The session.** It calls `sd.readSectorRaw(0, @sectorBuf)`, the code under study, and `rec.freeze()` as the
   read returns.
4. **The transcript.** It calls `rec.finish(1_000)`, then `rec.printAll(1, @"id=example win=READ")`.
5. **Closing.** It calls `rec.stop()` whatever happened above, then `sd.unmount()` and `sd.stop()`, prints one
   verdict line and `END_SESSION`.

Every `rec.` call sits inside `#ifdef BUS_INSTRUMENT`. Every call's status is checked: a call that fails prints one
line that starts `ERROR:` with the call, the status and `rec.errorText()` of it, and the last line before
`END_SESSION` is `SD bus recorder example: ok` or `ERROR: SD bus recorder example: <n> call(s) failed`, which
`run_test.sh` reads as a run that did not pass.

It runs with `cd tools && ./run_test.sh ../src/regression-tests/SD_bus_recorder_example.spin2`. The user then runs
`python3 rec_extract.py logs/<the run's log> -o <a directory>` and `python3 cap_decode.py` on one of the `.cap`
files written there, and the header gives both lines. It writes nothing to the card: it mounts, reads sector 0 and
unmounts.

It is added by name:
- to `tools/check_compiles.sh`, whose globs (:41-48) reach only `SD_RT_*`, apparatus, diagnostic, EXAMPLES, UTILS and
  DEMO. **It holds four entries** (`check_compiles.sh:71-74`, :210-221): the plain entry, the default build, which
  records the Edge socket at the default depth; `#exoff`, `-D EXAMPLE_NO_RECORDER`, the same program without the
  recorder; `#exext`, `-D SD_PINS_EXTERNAL`, the external header's eight pin overrides; and `#exsmall`,
  `-D EXAMPLE_SMALL_DEPTH`, the 131,072-byte ring. The three variants' binaries go to a scratch directory;
- to `release.yml` beside :136 (not yet done: S4).

### 5.2 The user's guide: outline

The guide is a section of `src/regression-tests/README.md`, and of `.release/README.md` if that file carries the
section (memory: release README shadow tree). It is written in S4. Its chapters, and what each says:

1. **What the instrument is.** It records the four SPI wires between the P2 and an SD card, on cog 7, at one sample
   per two sysclks, and skips idle bus. It answers "what did the bus actually carry" for a driver call. The host
   tools decode the printout.
2. **How it sees the bus: the Edge socket.** The teaching example, §1A.1 and §1A.2 in full: the bus on P58..P61;
   why a smart pin's input is a flag and CS's is a level; the observer and its input selector; one group of 8;
   why SCK is seen from P63 and the debugger's receive pin moves to P54; the table of the solution; the point that
   neither the observers nor the lanes are contiguous, and need not be; no filter on a routed lane.
3. **Solving your own wiring.** The six-step procedure of §1A.3, stating once that which pins are free is the
   user's design and responsibility and that the instrument depends on nothing outside the group of pins it is
   handed; then the external header worked through; then the wiring that does not fit one group of 8 and its two
   answers (§1A.4): the jumpered layout with `MON_LANDED_PADS`, with this project's jumper experience and the rule
   that the instrumented design decides whether jumpers, and resistors in them, are usable; or the 16-pin capture
   after v1.8.0. Every `E_PINS` text of §6.2 with the rule it reports.
4. **Declaring and sizing.** The two switch lines and why both. The `OBJ` line with the eight pins (`BUS_x`,
   `MON_x`) and the one rule of an override, that its left-hand name is not a constant of the declaring program
   (§2.2); `MON_DEPTH` (and `MON_CLKFREQ`). The conditional `OBJ` line as the normal pattern, with the program's own pin constants and
   every `rec.` call inside `#ifdef`. Declare it once, or with the identical override set everywhere: the memory is
   DAT, one copy per compiled image (§2.3). `BUS_ONESHOT` for the one-shot.
5. **The memory budget.** One byte per two sysclks of active bus: 160 MB/s at 320 MHz. A 512-byte sector at
   320 MHz is about 179 µs and 28,672 bytes. The full 245,760-byte ring is about 1.5 ms of active bus. Idle bus is
   skipped (128 bytes per gap). The 80,000-byte idle tail after a silence close, the depth rule (N sectors need
   80,128 + N × 28,672 bytes), and what a depth at or below the tail keeps (§3.6). The fixed 32,896 bytes. That the memory is DAT, so the download carries it (about 12 µs a byte at
   2 Mbaud). The compiler's check. Rule NR: why a program with a large VAR, such as the
   filesystem check's 256 KB bitmap, cannot record, and the targeted-test approach that replaces it.
6. **Recording.** `arm`, `trigger`, `mark`, `freeze`, `finish`, `stop`. The state diagram. Which cog may call what;
   `adopt` for a recording whose cog was stopped.
7. **Freezing on time.** `freezeAfter` and the helper cog: how to start `watcherBody()`, its stack, `setWatcher`.
   How the owner's `freeze()` and the watcher settle who froze, and what `frozen_by` then says.
8. **Reading the result on the host.** `printAll`, or the four calls separately, and the order rule (a software line
   first, then the label). `rec_extract.py` and `cap_decode.py`, with the commands. What each `REC READING` and
   `REC HEALTH` field means. The lane map travels in the recording, so no command names the wiring.
9. **Reading the result on the P2.** `sampleAt`, `segment`, `newestWindow` and the channel bits, for a program that
   decodes on target.
10. **One-shot capture.** `BUS_ONESHOT`, its triggers, `stageReached`, `eventCount`, `event`, the event long's
    layout.
11. **Errors.** Every code, when it arises, and `errorText`.
12. **Limits.** §3.6 in full, including the stated limit that v1.8.0 captures one group of 8 pins, with what the
    16- and 32-pin capture will cost when it comes (W2, §9), and that CS is read directly in v1.8.0 (W1).
13. **Examples.** The tables of §5.3, each with what it shows and where to find it: the program examples, and the
    wiring cases A to D with the program each comes from.

### 5.3 The examples, and the programs they are drawn from

Each example documents how this project uses the instrument today. It is written from its source program after that
program has migrated (§9); until then it describes the program as it stands.

| Example | What it shows | Drawn from |
|---|---|---|
| X1 Record one read | The minimal use: arm, trigger, freeze at the call's return, `printAll` | `SD_bus_recorder_example.spin2` (§5.1) |
| X2 Timed freeze with a helper cog | `freezeAfter`, `watcherBody`, the claim, `frozen_by` | `SD_RT_crc_validation_tests.spin2`, the W34 watcher (:3143-3219), after S5 |
| X3 Finishing a recording whose cog was stopped | `adopt`, the once-only `finish`, printing from cog 0 | `SD_RT_crc_validation_tests.spin2`, `wireFinish(0)` (:747-754), after S5; and #41's suite after S6 |
| X4 A caller-written structural watcher | Freezing on the bus's own shape (flush, Nth segment, long segment) from `segments()`, `stage()` and `freeze()` | `diagnostic-tests/SD_bus_transaction_audit.spin2` (its watcher section, :2191-2347 after M1) |
| X5 A hub dump with anchors | `setAnchors`, `dumpHub`, the `REC HUB` block | `SD_RT_multihandle_tests.spin2` (:513-557, its `BUS_INSTRUMENT` build) |
| X6 Decoding on the P2 | `sampleAt`, `newestWindow`, finding a CS edge on target | `diagnostic-tests/SD_erase_busy_probe.spin2` and `SD_tail_write_probe.spin2`, after M3 |
| X7 Proving the recorder's own window | Driving known traffic and checking what the ring holds | `diagnostic-tests/SD_recorder_window_proof.spin2`, on the engine (§2.5) |
| X8 Measuring SCK with the one-shot | `BUS_ONESHOT`, `eventCount`, `event`, `CH_SCK` | `SD_RT_clock_rate_tests.spin2` `armCapture` and `measureCapture` |
| X9 Bus-triggered one-shot | CS fall N and the compiled `ARM_*` triggers | `diagnostic-tests/SD_bus_capture.spin2`, on the engine (§2.5) |

`RT_apparatus_busmon.spin2` is not an example: it tests the engine layer, which the guide does not document.

**The wiring cases, and where each comes from:**

| Wiring case | Observers | Drawn from |
|---|---|---|
| Case A: the P2 Edge socket (the teaching example, §1A.2) | MOSI P56, MISO P57, CS P60 direct, SCK P63 | `isp_bus_monitor.spin2:38-59`, :416-514; armed by the nine programs of §1.3 |
| Case B: the project's external header (§1A.3) | MOSI P16, MISO P17, CS P20 direct, SCK P23 | the pins of `SD_RT_mount_tests.spin2:330-334` (`SD_PINS_EXTERNAL`); the example's `SD_PINS_EXTERNAL` build declares it (`SD_bus_recorder_example.spin2:230`, compiled as `#exext`); S3's second build is planned to exercise it (§8.2) |
| Case C: jumpered pads (§1A.4) | four pads wired to the bus, read directly | the landed-pad layout, `isp_bus_monitor.spin2:71-78`, :447-454, as `diagnostic-tests/SD_bus_capture.spin2` builds it (:1684-1686); with the pads overridden, multihandle's `#recpads` build (`SD_RT_multihandle_tests.spin2:220`) |
| Case D: a wiring that fits no group of 8 (§1A.4) | none in one group | illustrative only; no program |

---

## 6. The pin model: derivation, refusals, the host

### 6.1 What is a constant, and how it reaches the PASM (verified in the source)

**Today** (:214-279):

| Constant | Defined | Reaches the cog as |
|---|---|---|
| `SD_MISO`, `SD_MOSI`, `SD_CS`, `SD_SCK` | literals 58-61 (:217-220) | through the constants below |
| `MON_MOSI_PIN`, `MON_MISO_PIN`, `MON_SCK_PIN` | `SD_MOSI − 3`, `SD_MISO − 1`, `SD_SCK + 2` (:235-237) | immediates `DIRL #`, `WRPIN …, #` (:1097-1102, :1229-1231 recorder; :1283-1288, :1522-1524 one-shot); Spin2 `wrpin` in `releaseLanes` (:990-992) |
| `MON_ROUTE_*` | relative selectors +3, +1, −2 (:242-244) | `WRPIN ##` (:1100-1102); independent of the base |
| `CH_BASE` | **literal** 56 under `NEIGHBOUR_56` (:250); 48 landed (:261) | `CAP_BASE = CH_BASE` (:302), passed to `modeFor` at arm (:607) and checked there (:591) |
| `CH_MOSI`…`CH_SCK` | `MON_*_PIN − CH_BASE` (:251-254) | {0, 1, 4, 7} for any base, since the monitors sit at base +0, +1, +7 and CS at +4 |
| `CH_MASK` | from the `CH_*` (:259) | immediate `AND tmp, #CH_MASK` (:1493, the one-shot reducer) |
| `LANE_*_PIN` | `CH_BASE + CH_*` (:276-279) | immediates `TESTP #` (:1327-1416, one-shot triggers); `REC_SE_CS`/`REC_SE_SCK` = `%011_000000 \| LANE_*` (:506-507) → `SETSE1 #`, `SETSE2 #` (:1110-1111) |
| `REC_QUIET_CLKS` | `MON_CLKFREQ / 2_000` (:498) | `MOV PR3, ##` (:1092) |
| `REC_SEG_MAX` | literal 2,048 (:516) | `AND entry, ##REC_SEG_MAX − 1` (:1149) |

**Every one is a compile-time constant.** An immediate built from a CON is resolved when the program is compiled, so
an override on the `OBJ` line reaches it. Each `#` immediate holds 0 to 511 (9 bits). Pin numbers 0-63 and
`%011_PPPPPP` (at most 255) fit.

**What is wrong with today's form for a user.** The observers are tied to the bus pins by fixed offsets (:235-237),
the route words are literals (:242-244), and `CH_BASE` is a literal (:250, :261). Overriding the four `SD_*` pins
would move the observers but leave the routes, `CH_BASE`, `CAP_BASE`, `CH_*` and `LANE_*` where they are, and a
wiring in another order could not be described at all.

**Decision (S1): eight per-signal overrides; everything else is derived from them.** As built
(`isp_bus_monitor.spin2:416-514`, :644):

```spin2
' Overridable on the OBJ line. Defaults: the P2 Edge socket as built (§1A.2).
BUS_MISO = 58       BUS_MOSI = 59       BUS_CS = 60       BUS_SCK = 61      ' bus pins: new names (§2.2)
MON_MISO = 57       MON_MOSI = 56       MON_CS = 60       MON_SCK = 63      ' observers: new names
PAD_MISO = BUS_MISO - MIRROR_OFFSET  ...                                    ' jumpered observers; MIRROR_OFFSET = 8
MON_DEPTH = 245_760

' Derived.
SD_MISO        = BUS_MISO              ' and SD_MOSI, SD_CS, SD_SCK likewise: the names a declaring
                                       '   program reads (mon.SD_CS); none is an override
MON_MOSI_PIN   = MON_MOSI              ' aliases kept for SD_bus_capture.spin2:2065-2067 and
MON_MISO_PIN   = MON_MISO              '   RT_apparatus_busmon.spin2:482, :492; deleted at M5
MON_SCK_PIN    = MON_SCK
MON_ROUTE_MISO = ((BUS_MISO - MON_MISO) & %111) << 28    ' %AAAA = (bus - observer) & %111
MON_ROUTE_MOSI = ((BUS_MOSI - MON_MOSI) & %111) << 28
MON_ROUTE_SCK  = ((BUS_SCK - MON_SCK) & %111) << 28
#ifdef NEIGHBOUR_56
CH_BASE        = MON_CS & !%111                          ' the group: CS is read on its own pin
CH_MISO        = MON_MISO - CH_BASE    ' and CH_MOSI, CH_SCK likewise;  CH_CS = MON_CS - CH_BASE
#else
CH_BASE        = PAD_CS & !%111
CH_MISO        = PAD_MISO - CH_BASE    ' and the other three likewise
#endif
CH_FIRST       = CH_MISO <# CH_MOSI <# CH_CS <# CH_SCK    ' lowest lane
CH_LAST        = CH_MISO #> CH_MOSI #> CH_CS #> CH_SCK    ' highest lane
CH_MASK        = ((1 << CH_MOSI) | (1 << CH_MISO) | (1 << CH_CS) | (1 << CH_SCK)) & $FF
LANE_MAP_TAG   = $A5
LANE_MAP       = (LANE_MAP_TAG << 24) | ((CH_SCK & $1F) << 15) | ((CH_CS & $1F) << 10) | ((CH_MOSI & $1F) << 5) | (CH_MISO & $1F)   ' §6.3
LANE_MISO_PIN  = CH_BASE + CH_MISO     ' and the other three: the observer's own pin
CTL_LAYOUT     = 14
```

**The derivations, stated:**
- **Mirror offset** = bus pin − observer, the offset from the observer to the bus pin that the selector names
  (:231-232).
- **`%AAAA`** = offset `& %111`, in D[31:28]. For +1..+3 that is %001..%011, and for −1..−3 it is %111..%101, which is
  the `p2kbPasm2Wrpin` `input_selectors` table, and the engine's three words follow it: +3 → `$3000_0000`, +1 →
  `$1000_0000`, −2 → `$6000_0000` (:242-244). The driver already composes its own `%BBBB` this way,
  `((sck - mosi) & 7) << 24` (`micro_sd_fat32_fs.spin2:19994-19995`). The invert bit stays 0. An offset of 0 gives
  %000, the pin itself, and ±4 or more gives %100 (the OUT bit) or a wrong neighbour, which is why reach is a
  refusal (§6.2), not a mask.
- **Group base** = `CH_BASE` = the CS observer `& !%111` (in the jumpered layout, `PAD_CS & !%111`). `CAP_BASE =
  CH_BASE` (:302) and `modeFor(CAP_BASE)` (:607, :794) carry it into D[22:20] unchanged.
- **Lane bit** of each signal = its observer − `CH_BASE`.
- **Lane mask** = the OR of the four lane bits.
- **Lane map** = `LANE_MAP` (§6.3).

**Which of today's constants become derived:** the three `MON_*_PIN` (were `SD_* ± k`, now aliases of the
observers), the three `MON_ROUTE_*` (were literals), `CH_BASE` (was a literal in each layout), `CH_FIRST` and
`CH_LAST` (were named picks), and the landed layout's `CH_MASK` (was the literal `$3C`). `CH_MOSI` … `CH_SCK`,
`LANE_*_PIN`, `CAP_BASE` and `REC_SE_CS`/`REC_SE_SCK` keep their text and follow. `MIRROR_OFFSET` stays (read by
`SD_bus_capture.spin2:2011`). `SD_MISO` … `SD_SCK` (were literals) are each defined as their `BUS_` pin. `MON_BASE`
of revision 3 is never added. The engine's own uses (:990-992, :1097-1102,
:1229-1231, :1283-1288, :1522-1524) are renamed to `MON_MOSI`, `MON_MISO`, `MON_SCK` in S1; the two programs that
read the `_PIN` names move to the new names at M5, which then deletes the aliases.

**What the 73 declarers see.** The names they read keep their names and, with no override, their values: `SD_CS` …
`SD_SCK` (all 73), and the `CH_*`, `LANE_*`, `PAD_*`, `MIRROR_OFFSET`, `CAP_*`, `MON_*_PIN` and `MON_ROUTE_*` that
six programs read (`grep -rln --include=*.spin2 -E 'mon\.(MON_|LANE_|CH_|PAD_|MIRROR_OFFSET|CAP_)' src
diagnostic-tests`, which also matches `busmon.`). The four new observer names and the four new `BUS_` names are
added beside them and replace nothing:

| Constant | Neighbour layout, derived | Landed layout, derived | Today |
|---|---|---|---|
| `MON_ROUTE_MOSI`, `_MISO`, `_SCK` | `$3000_0000`, `$1000_0000`, `$6000_0000` | the same (from the same pins) | the same (:242-244) |
| `MON_MOSI_PIN`, `_MISO_PIN`, `_SCK_PIN` | 56, 57, 63 | 56, 57, 63 | 56, 57, 63 (:235-237) |
| `CH_BASE` | 60 & !7 = 56 | 52 & !7 = 48 | 56, 48 (:250, :261) |
| `CH_MOSI`, `CH_MISO`, `CH_CS`, `CH_SCK` | 0, 1, 4, 7 | 3, 2, 4, 5 | the same (:251-254, :262-265) |
| `CH_FIRST`, `CH_LAST` | 0, 7 | 2, 5 | `CH_MOSI`, `CH_SCK` = 0, 7; `CH_MISO`, `CH_SCK` = 2, 5 (:257-258, :268-269) |
| `CH_MASK` | `$93` | `$3C` | `$93`, `$3C` (:259, :270) |
| `LANE_*_PIN` | 57, 56, 60, 63 | 50, 51, 52, 53 | the same (:276-279) |

So no default image changes (expected; the arbiter's hash check proves it, §8.3). Two facts carry this, both
measured on pnut-ts v1.55.13 (§12): a constant derived from an `OBJ`-line override follows the override, including
as a `##` immediate in inline PASM; and a renamed method gives a byte-identical image. A renamed constant was not
built separately; the hash check covers S1's renames. `<#` and `#>` fold correctly in `CON` (memory: pnut-ts
preprocessor gotchas, item 7, certified on v1.55.8).

**The jumpered pads become overridable.** In the landed layout the observers are `PAD_*`, not `MON_*`, because the
`MON_*_PIN` and `MON_ROUTE_*` names keep their neighbour values in that build: `SD_bus_capture` defines them from
the engine "in every build" (:2055, :2065-2074). `PAD_*` are defined by expression, `BUS_x − MIRROR_OFFSET`
(`isp_bus_monitor.spin2:451-454`). Whether an `OBJ`-line override replaces a constant whose own definition is an
expression was not measured by the §12 probe, which overrode a literal. The build that has that shape is
multihandle's `#recpads` check_compiles entry (`-D BUS_INSTRUMENT -D MON_LANDED_PADS`), which overrides all four:
`| PAD_MISO = 48, PAD_MOSI = 49, PAD_CS = 50, PAD_SCK = 51` (`SD_RT_multihandle_tests.spin2:220`); its listing
settles it (§12). If the override does not take, the four defaults become the literals 50 to 53, which changes no
value and no image.

**What the capture cog does in 1.8, and why it bounds the rules.** The cog's set-up routes exactly three observers,
`DIRL` and `WRPIN` on `MON_MOSI`, `MON_MISO` and `MON_SCK`, and gives CS no route (:1095-1103, :1279-1288). S1 does
not change that code, so before G1 no declarer's image moves. So in 1.8 CS is read directly and MISO, MOSI and SCK
are routed. A wiring that asked for a direct MISO would make the cog `WRPIN` the bus pin itself with selector %000,
replacing the driver's smart-pin mode (`p2kbPasm2Wrpin`: WRPIN sets the pin's mode). A routed CS needs a per-signal
choice in the cog; that is W1 (§9).

### 6.2 The refusals

**Where.** Every rule is checked by `pinCheck` (§3.2; `isp_bus_monitor.spin2:1107-1192`), which `arm` calls before
it clears memory, launches the cog or touches a pin. From G1, `capArm` calls the same check, so an engine-layer
program is held to it too. None of them can be a compile-time refusal: the pins are constants, and the preprocessor
cannot test a constant's value (§3.0). The refusal is `E_PINS`; the first rule broken, in the order below, is the
one reported, and `errorText(E_PINS)` renders it with the signals and pin numbers into a buffer of the object's own
(the texts: :3170-3179).

**There are ten rules** (`PIN_RULES`). A neighbour build checks rules 1 to 9, in that order. A landed-pad build
(`MON_LANDED_PADS`) checks 1, 2, 3, 10, 8 and 9, in that order, with the `PAD_*` pins as its observers. "bus" below
is a signal's `BUS_` pin and "observer" its `MON_` pin (its `PAD_` pin in a landed-pad build).

| # | Rule | Why | `errorText(E_PINS)` says |
|---|---|---|---|
| 1 | Every bus pin and observer is P0..P63 | `WRPIN` takes its pin from S[5:0] (`p2kbPasm2Wrpin`, description), and a `#` immediate up to 511 still assembles (§6.1), so a larger number would silently name another pin | `E_PINS: <SIG> <bus\|observer> pin <n> is not P0..P63` |
| 2 | The four bus pins are distinct | two signals cannot share one wire | `E_PINS: <A> and <B> are both on bus pin P<n>` |
| 3 | No observer is another signal's bus pin | the cog would `DIRL` and `WRPIN` a pin the driver drives (:1097-1102) | `E_PINS: <A> observer P<n> is the <B> bus pin; an observer must be a free pin` |
| 4 | MISO, MOSI and SCK are not read directly | the driver runs them as smart pins (`micro_sd_fat32_fs.spin2:19993-19995`), whose IN is a flag (`p2kbArchPinCapture`, `in_signal_on_a_smart_pin`); and the cog would `WRPIN` the bus pin itself (§6.1) | `E_PINS: <SIG> is read directly on P<n>, but the driver runs it as a smart pin, whose input is not the wire level; give it a free observer within 3 pins` |
| 5 | CS is read directly: CS's observer is CS's bus pin | the 1.8 cog routes no CS lane (§6.1); W1 lifts this | `E_PINS: CS observer P<o> is not CS bus pin P<b>; this version reads CS directly (MON_CS = BUS_CS)` |
| 6 | Each routed observer is 1 to 3 pins from its bus pin | the input selector reaches −3..+3 (`p2kbPasm2Wrpin`, `input_selectors`) | `E_PINS: <SIG> observer P<o> is <d> pins from its bus pin P<b>; an observer reaches 3 pins` |
| 7 | No route crosses P31/P32 | whether a selector reaches across the two 32-pin ports is not documented (§12); refused until measured | `E_PINS: <SIG> observer P<o> and bus pin P<b> are on opposite sides of P31/P32, which is not supported` |
| 8 | The four observers are distinct | one sample bit carries one signal | `E_PINS: <A> and <B> share observer P<n>; each signal needs its own lane` |
| 9 | The four observers lie in one group of 8 from a multiple of 8: the group of CS's observer | the 8-pin capture reads one such group (:283-286; `p2kbArchPinSelection`, `alignment_rule`) | `E_PINS: <SIG> observer P<o> is outside P<g>..P<g+7>, the group of the CS lane; all four lanes must lie in one group of 8` |
| 10 | Landed-pad build only: no pad of MISO, MOSI or SCK is that signal's own bus pin | a pad is a different pin, wired to the bus pin; the bus pin itself is a smart pin, whose IN is a flag | `E_PINS: <SIG> pad P<n> is the <SIG> bus pin itself, which the driver runs as a smart pin; a pad is a different pin, wired to the bus pin` |

**The rules exactly as `pinCheck` tests them,** for signals MISO, MOSI, CS, SCK in that order:
1. each bus pin, then each observer, is 0..63 (`PIN_LAST`); the signals are tested in order, a signal's bus pin
   before its observer;
2. no two bus pins are equal;
3. no signal's observer equals a **different** signal's bus pin;
4. (neighbour) for MISO, MOSI and SCK, the observer is not the signal's own bus pin;
5. (neighbour) CS's observer equals CS's bus pin;
6. (neighbour) for MISO, MOSI and SCK, `abs(observer − bus)` is at most 3 (0 was refused by rule 4);
7. (neighbour) for MISO, MOSI and SCK, `observer >> 5` equals `bus >> 5`: both in P0..P31 or both in P32..P63;
8. no two observers are equal;
9. every observer has `observer & !7` equal to CS's observer `& !7`;
10. (landed-pad, in the place of rules 4 to 7) for MISO, MOSI and SCK, the pad is not the signal's own bus pin.

- **Five rules are the model's own limits:** an observer more than 3 pins away (rule 6), observers in two groups
  (rule 9), two signals on one lane (rule 8), an observer on another signal's bus pin (rule 3), and a smart-pin
  signal read directly (rule 4). Rules 1 and 2 guard the numbers, rule 5 is the 1.8 cog's shape, and rule 7 is an
  undocumented boundary.
- **In the jumpered layout** (`MON_LANDED_PADS`) the observers are `PAD_*` and rules 1, 2, 3, 10, 8 and 9 apply to
  them. Rules 4 to 7 do not: a pad is wired, not routed, and is read as a plain pin. Rule 10 stands in their place
  for the one case they would have caught, a pad that is the smart pin itself. A CS pad may be the CS bus pin. The
  instrument cannot see whether the jumpers exist; a missing jumper records a floating lane, and the host's lane
  evidence check refuses a capture whose SCK lane never moves (`tools/cap_decode.py:974-1021`).
- **What the instrument does not check, and the guide states instead:** that an observer is free, which is the
  user's design and responsibility (§1A.3), since the instrument depends on nothing outside the group of pins it is
  handed; and that no observer is a debugger pin in use, which a child object cannot see (§3.6).
- **Rule 4 rests on the shipped driver.** What would reverse it: a driver that runs MISO, MOSI or SCK as plain I/O.
  Rule 5 is reversed by W1. Rule 7 is reversed by one bench measurement of a route across P31/P32.

Revision 2's phase 2 runtime layout (E2) is withdrawn. The pins are chosen at compile time on the one declaration,
which the declaration rule makes safe (§2.3). `WRONG_BASE` stays a project test flag, outside the user API. The
jumpered layout is documented to users as case C (§5.3), under its existing flag name `MON_LANDED_PADS`; a new
user-facing name would be a second name for one switch. What would reverse that: Stephen choosing a user-facing name.

### 6.3 What the host must learn (S2)

**Where the lane map came from before S2.**
- `rec_extract.py` takes the group base from the mode word, `CTL_MODE` D[22:20] × 8 (`channel_base`, :271-273), and
  `layout_for` looks it up among `cap_synth.LAYOUTS` (:423-428). That table holds two constants: `LAYOUT_LANDED_PAD`,
  base 48 with bits 2..5 (`cap_synth.py:69-76`, :102), and `LAYOUT_BASE56`, base 56 with MOSI 0, MISO 1, CS 4, SCK 7
  (:107). Any other base is refused ("no channel map is known", :428), and a neighbour group at base 48 would be
  decoded with the landed-pad map.
- `rec_extract.py` writes the chosen map into each segment's `.cap` header as `chanmap`, `base` and `chanbase`
  (:400-409). `cap_decode.py` takes the map from the header, "never from a constant or a base pin" (:185-187), and
  refuses a map that names a signal twice, a bit twice, or a bit outside the sample (:124-166).
- `capture_inventory.py:1498` and `bus_audit.py:2130` call `rec_extract.layout_for`; neither holds a map of its own.
  `bus_audit.py`'s `layout_of` (:2057-2079) names a build by its INIT addresses, not by pins, and is unaffected.
- So the one place that must change is `layout_for`. The `CH_MASK` that revision 3 planned to write is not enough:
  `$93` says which bits are lanes, not which lane is which signal, and a user's wiring can put the four signals on
  any four bits.

**Decision: the instrument writes the lane map itself, as one word, `LANE_MAP`, into control long 14 (`CTL_LAYOUT`)
after `capArm` returns** (`recCtl[CTL_LAYOUT] := LANE_MAP`, `isp_bus_monitor.spin2:1288`).
- Layout (`isp_bus_monitor.spin2:501-506`): bits 4:0 MISO's lane, 9:5 MOSI's, 14:10 CS's, 19:15 SCK's; bits 23:20
  the width code (0 = 8 pins, the only value in 1.8; W2 adds 16 and 32, which is why each lane field has 5 bits);
  bits 31:24 the tag `$A5` (`LANE_MAP_TAG`). The Edge socket's word is `$A503_9001`; the default pads' is
  `$A502_9062`.
- The recorder uses longs 0..13 (:398-403). `capArm` clears all 16 before the launch (:604). The cog never touches
  long 14. The host already reads all 16 (`rec_extract.py:97`, :248-250).
- The word is printed with the rest of `REC META` by `dump`, so the lane map travels in the transcript with the
  recording it describes.

**What changed on the host (S2), as built:**
1. `rec_extract.py`: `CTL_LAYOUT = 14` beside the `CTL_*` indices (`rec_extract.py:136`).
2. `layout_for(meta)` (`rec_extract.py:517-528`) reads the word through `Meta.lane_word()` (:315-320).
   - **A word that is not 0 is read by that word alone, and must be a whole, valid map:** the tag `$A5` in bits
     31:24, width code 0, four lanes in 0..7 and no two alike, at a base that is a multiple of 8. **Anything else
     is refused, an untagged non-zero word included** (`RecError`: "the control block's lane-map word $… is
     refused: …"); it does not fall back to the lookup by base.
   - **A word of 0 is an old recording,** one whose program wrote no map, and so is a control block that the notes
     end before long 14. Both take the lookup by base among `cap_synth.LAYOUTS`, P48 and P56, and any other base
     is refused, as before.
3. `cap_synth.py`: `Layout.from_lane_word(word, base)` (`cap_synth.py:116`) builds the layout and raises
   `LaneMapError` for a word or a base that is not valid; `layout_from_word` (`rec_extract.py:505-514`) turns that
   into the refusal. `LAYOUTS` is unchanged.
4. `cap_decode.py`, `capture_inventory.py` and `bus_audit.py`: no change. They see the map through the `.cap` header
   or through `layout_for`.

**Earlier transcripts stay decodable.** Long 14 is 0 in every recording made before the instrument: `capArm` clears
it (:604), the recorder never writes it (:398-403), and no program writes it by index
(`grep -rn --include=*.spin2 -E '(REC_CTL|Ctl|ctl)[^ ]*\]\[ *(14|15) *\]' src diagnostic-tests` finds none). A 0 takes the lookup by base, which is the earlier code path, so
every such log decodes exactly as it did. S2's cases prove both paths (§8.1).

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
- **The one-shot,** with the bus condition its build compiles: the CS-fall-N of `CS_ARM_NTH` (`ARM_CS2`/`ARM_CS3`),
  or what an `ARM_AT_` flag names. **It has no trigger of the caller's.** `trigger()` only releases its capture cog
  to wait for that condition, and its `arm` refuses `TRIG_CALLER` with `E_TRIGGER_NOT_BUILT`
  (`isp_bus_monitor.spin2:154-164`, :3276-3303).
- **The rest of the instrument:**
  - the readouts and the transcript of §3.2, in one place;
  - the observer hand-off;
  - the memory sized by the declaration;
  - any wiring whose four lanes fit one group of 8 (§1A.3);
  - the example;
  - the apparatus exercise.

Runtime CS-fall-N, busy release, init clocks, burst delay and the CT1 timed freeze are phase 2.

| Trigger | Mode | Mechanism | Phase |
|---|---|---|---|
| Caller (now) | ring only | `arm(TRIG_CALLER, 0)`, then `trigger()` (engine `capTrigger`, :704). The one-shot build refuses `TRIG_CALLER`; there `trigger()` releases the cog to wait for its compiled condition | 1 |
| CS fall N | one-shot | `arm(TRIG_CS_FALL_N, CS_ARM_NTH)` in a build with no `ARM_AT_` flag (`ARM_CS2/3`, `CS_ARM_NTH`, :357-363); runtime N in a PR register | 1 (compiled N) / 2 (runtime) |
| Busy release, init clocks | one-shot | `arm(TRIG_BUSY_RELEASE, 0)` in an `ARM_AT_BUSY_RELEASE` build, `arm(TRIG_INIT_CLOCKS, 0)` in an `ARM_AT_INIT_CLOCKS` build; runtime in PR registers | 1 (compiled) / 2 (runtime) |
| Burst delay | one-shot | `ARM_AT_BURST`, or both of the flags above, compiles a sequence no `TRIG_` kind names: `arm` refuses every kind. `TRIG_CS_FALL_DELAY` is taken by no build | 2 |
| Mark | ring | a CT stamp in the instrument's DAT; no PASM | 1 |
| Caller freeze | ring | `capFreeze()` (:836) | 1 |
| Timed freeze N µs after its post | ring | **a**: watcher cog (today's audited W34 path); **b**: the capture cog's CT1 event | **a** in 1, **b** after 1.8 (Q2) |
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
  watcher has published it. If the join times out, the owner freezes, records `BY_CALLER`, and returns
  `E_JOIN_TIMEOUT`. A late freeze by the watcher then changes nothing in the engine, since its flag is already set.
  The watcher freezes only while the recording is still RECORDING: a request left over when the owner has since
  frozen, finished or armed again stands down and freezes nothing (`watchOnce`, `isp_bus_monitor.spin2:3528-3557`).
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
  - **So is a delay of more than 2^30 system clocks** (`WATCH_MAX_CLKS`, `isp_bus_monitor.spin2:3073-3081`). The
    limit in microseconds is worked out from the clock the program runs at, 2^30 × 1,000,000 / clkfreq rounded
    down: 3,355,443 µs at 320 MHz (3.355 s), 5,368,709 at 200 MHz. The watcher's test `getct() - wGo >= wDt` is a
    signed comparison, true from the delay until 2^31 clocks after the stamp. A delay of 2^30 leaves 2^30 clocks in
    which it reads true; one near 2^31 would be true for a few clocks only, and the watcher's loop would pass over
    it. At 500 kHz and below every delay a long can hold is within the limit (:1670-1677).
  - A refused delay stamps nothing.
- **Its precision** is the Spin2 poll loop (µs), plus up to 511 × 10 sysclks (16 µs at 320 MHz) of the QUIET loop's
  freeze-poll latency (:1117-1127).

**(b) CT1 in the capture cog.** It needs no extra cog and no stack.
- `freezeAfter` writes the deadline CT into a free control-block long (15; 14 is `CTL_LAYOUT`, §6.3; `CTL_LONGS` is
  16 and the recorder uses 0..13, :398-403). It then sets the freeze long to "timed".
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
- **The 2^31 horizon.** A deadline 2^31 sysclks or more ahead reads as past. `freezeAfter`'s `E_RANGE` bound, 2^30
  clocks, lies inside it.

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
- notes with non-zero `NOTE_HUB_BYTES` and both anchors, and a `REC HUB` block;
- **a META whose notes, table and ring lie at addresses inside a program image** (the instrument's DAT, not the
  fixed region), at a non-default depth;
- **The lane-map word in `CTL_LAYOUT`** (§6.3): the Edge socket's `$A503_9001` at base 56; the external header's
  word at base 16 (refused today by the base lookup); a neighbour group at base 48 that the base lookup would
  mis-map as landed pads; the landed layout's `$A502_9062`; a permuted map (signals on bits 7, 0, 3, 1) to prove the
  map, not the base, decides; a width code of 1, refused; two signals on one lane, refused; and 0 at bases 48 and
  56, decoded exactly as today.

Each case must parse to the same Meta, segments and fields as today's `render_dump` output.
`test_capture_inventory.py` gets:
- a `frozen_by=timed` case when (b) lands;
- a case where a W34 log graded today grades unchanged after the crc migration.

### 8.2 The hardware exercise: `src/regression-tests/apparatus/RT_apparatus_recorder.spin2`

This apparatus probe uses no driver and no card I/O. Its body drives a known pattern on the bus pins as plain outputs:
- MISO is never driven;
- CS is high except inside the pattern;
- MOSI is held high throughout, so no byte on the bus carries a command's start bit (a 0).

**Three builds,** selected by a build flag of the probe, each with one declaration:
- the default (the Edge socket's pins, case A; default depth);
- the external header's eight pins of §1A.3 (case B), which drives P18-P21;
- a short ring, `MON_DEPTH = 65_536`, below the 80,000-byte idle tail (§3.6). A ring that short has never run on
  hardware. The small depth built today is the example's 131,072 (`EXAMPLE_SMALL_DEPTH`, §5.1), which is above the
  tail: it is the depth rule's sum for one sector, 80,128 + 28,672, and 22,272 bytes more
  (`SD_bus_recorder_example.spin2:206-211`). No build at or below the tail exists yet.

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
   probe's way (:27-65). Each of the ten pin rules of §6.2, with its exact `errorText`, is reached by calling
   `pinCheck` with a refused set, and the cases of §1A (A, B, case C's pads, case D's wiring) by calling it with
   theirs. A fourth build with an invalid override (SCK's observer 4 pins from its bus pin) proves that `arm`
   itself refuses with `E_PINS` before it touches a pin. `arm` checks the pins first, so `E_DEPTH` needs a fifth
   build, with valid pins and an invalid `MON_DEPTH`.
   `E_RANGE` and `E_NO_WATCHER` are reached by calls.
2. **Segments:** N bursts separated by more than the quiet time give N segments, at the CT spacing the probe drove.
   A MOSI-only change opens none.
3. **Caller freeze:** the stop CT falls between the probe's CT before and after the call.
4. **Timed freeze:** `freezeAfter(d)` for d in {50, 300, 1000} µs. The freeze CT minus the deadline is measured and
   reported, (a) and then (b) against the same bound. A deadline already past freezes at once. The claim is exercised
   with the call returning before, at, and after the deadline.
5. **The hand-off:** the owner's cog is stopped by the probe's observer, which then calls `adopt` and `finish`.
   `adopt` with the owner still running returns `E_OWNER_RUNNING`, and with no owner `E_NOT_ARMED`. A second
   `finish` returns `E_FINISHED`.
6. **Readouts against the driven pattern:** `segsInWindow`, `guardJoined`, `wrapped`, `ringExtent`, `newestWindow`,
   `sampleAt`.
7. **The transcript, decoded by the host in the probe's `.expect` check, gives back the driven pattern.** It is
   printed through `emit`, a method pointer into the probe, which exercises the pointer across objects. In the
   external-header build this also exercises the lane-map word end to end (§6.3).
8. **The short ring:** a burst, silence past the quiet time, then a freeze. The ring holds no active sample of that
   segment, and the readouts say so. A burst frozen while active is recorded whole.

Its `.expect` and a `tools/run_apparatus.sh` line follow the busmon probe's (`run_apparatus.sh:329-332`). The edits
that revision 1 waited on landed in `64347f31`, so the line can be added against the committed runner.

### 8.3 The audit pair

- **The code audits.** Every logic step gets a deep and an adversarial audit, recorded in
  `tools/suite_audit_ledger.tsv`.
- **The graders.** For each migrated recording program with an audited window, one bench run of that window is
  graded by `capture_inventory.py` and `bus_audit.py`, and must give the same verdicts as its last audited run on
  the same card: W34 for the crc suite (R5), an audited scenario row for the audit vehicle (M1). Multihandle's
  whole-run recording has no window row (the grader grades rows of its tables, `capture_inventory.py:1470-1471`),
  so its certification is the list of §9 R3 instead.
- **The binary identity check.** Every step says which existing binaries it may move (§9, the "Existing binaries"
  column). The check is the md5 of every program's `.bin` before and after the step: the rows of the seal's
  manifest (`tools/seal_build.sh`, one md5 per binary), or, without a seal, the `.bin` files that
  `tools/run_regression.sh --compile-only` leaves beside each source, together with the scratch binaries of the
  check_compiles recording entries (`check_compiles.sh:153-168`). Every binary the step does not name must hash the
  same. The arbiter runs it with the gates. G1 moves every image on purpose; its check is the compile matrix, the
  apparatus run and the final certification.

---

## 9. Build plan

Each step is one commit. The arbiter runs the gates after each step. "Logic" means a deep and an adversarial audit.
The project dispatches one task at a time (`arbiter-serial`). "Independent" below means the order is free, not that
two steps run at once. "Hash check" is the binary identity check of §8.3.

**Where the migration stands (2026-12-06):** the ring and one-shot migrations are done and certified on card 11,
each against its old build's run on the same card: M4 (`ae5a1c83`), M1 (`d540d085`), S5 = R5 (`623a0569`). M3 is
withdrawn and the window proof and `SD_bus_capture` stay on the engine (§2.5). M5 and G1 + E1 change the instrument's
file, which every declarer carries, so they land with the release's fix set and ride its certification. The graded runs are in
`DOCs/Analysis/migration-baselines/`, the audits in `DOCs/Analysis/RECORDER-MIGRATION-AUDITS-2026-12-06.md`.

**The two build steps of the ruling** are S1 and G1:
- **S1** lands the instrument under `BUS_INSTRUMENT`. No existing binary changes.
- **G1** moves the engine's own code, which the 64 idle programs carry today, under `BUS_ENGINE`. Every declarer's
  binary changes. G1 lands with the release's fix set, before the one final certification.

### 9.1 The build order (Stephen, 2026-12-04)

His rollout, recorded in §13: build the instrument; put one quick test on it; certify the instrument with that test
at a bench run as soon as possible; fix it if it does not certify; then move a second test that uses a different
kind of trigger and certify that. This order replaces the "After" column wherever the two differ.

**R1. The instrument and the host's lane map: S1 with S2.**
- **Files:** S1: `src/regression-tests/isp_bus_monitor.spin2`; the `mon.arm`/`mon.trigger`/`mon.freeze` call sites
  in the nine programs of §1.3 (renamed to `capArm`/`capTrigger`/`capFreeze`); `tools/check_compiles.sh` (the
  entries of "S1 contents" below). S2: `tools/rec_extract.py`, `tools/cap_synth.py`, `tools/test_rec_extract.py`.
- **Existing binaries:** none change. The instrument's section is compiled only under `BUS_INSTRUMENT`, which no
  existing build defines. The renames and CON derivations were measured binary-neutral on pnut-ts v1.55.13 (§12).
  Proven by the hash check over every program and the four `#w34*` scratch binaries.
- **The audit reads:** the instrument's section against §3 (the DAT block, its `ALIGNL` and order, `arm`'s clears
  of §3.4 point 6, the state machine, the cog rules, the claim of §7); `pinCheck` against the ten rules and texts
  of §6.2; the header rewrite; the nine call-site diffs (renames only); the four new check_compiles entries; each
  instrumented entry's listing (OBJ bytes, VAR bytes, headroom = 500,600 − OBJ − VAR) and `.map` (one
  `isp_bus_monitor` image in the SUMMARY sentence; `recNotes` at a long-aligned address); the hash-check result. For
  S2: `layout_for`'s new path and its fallback, and the §8.1 cases.

**R2. The first test on the instrument: `SD_RT_multihandle_tests` (today's M2).**
- **Why this test.** It is quick: its last run took 75 s from session start (22:42:48.002) to `END_SESSION`
  (22:44:03.141), `tools/logs/SD_RT_multihandle_tests_261203-224403.log:1, :664`. And it is the simplest use of
  the instrument in the tree: cog 0 arms and triggers before the suite cog is launched, and cog 0 freezes after the
  observer returns (`SD_RT_multihandle_tests.spin2:442-465`). It has no watcher, no window inside the run and no
  adopted recording; on the instrument it marks once, at the trigger, so the window is the whole run. Every other recording program adds one of those (§1.3): the crc suite a watcher cog, the audit vehicle
  a structural watcher, the erase and tail probes decoding on target, the window proof its phases, the one-shot
  programs a different mode. It is confirmed as the first test.
- **What its instrumented build calls.** The build is
  `./run_test.sh ../src/regression-tests/SD_RT_multihandle_tests.spin2 -D BUS_INSTRUMENT`; a `-D` symbol is defined
  in every file, so it reaches the instrument (P2KB `p2kbSpin2PragmaExportdef`: "If the symbol was defined on the
  command line with -D … it is already defined everywhere"). The suite's recorder code sits under
  `#ifdef BUS_INSTRUMENT`; each build holds one `mon` line (§2.3), and the build without the switch keeps the plain
  one. `go()` calls, on cog 0, the owner (`SD_RT_multihandle_tests.spin2:513-557`):

  ```spin2
  #ifdef BUS_INSTRUMENT
      rec_output := mon.setOutput(@emit)                      ' PRI emit(pLine) / debug(zstr_(pLine)), same #ifdef
      rec_anchors := mon.setAnchors(@suite_stack, @suiteCog, @suiteCog + REC_STACK_SPAN)
      rec_status := mon.arm(mon.TRIG_CALLER, 0)
      if rec_status == 0
          rec_trigger := mon.trigger()
          rec_mark := mon.mark()                              ' the window is the whole run
  #endif
      ' ... the suite cog is launched and observed, as in every build, with utils.SUITE_TIMEOUT_MS
  #ifdef BUS_INSTRUMENT
      recHeld(rec_output, …)                                  ' the kept statuses are scored first
      recHeld(rec_anchors, …)
      if rec_status == 0
          recHeld(rec_trigger, …)
          recHeld(rec_mark, …)
          recHeld(mon.freeze(), …)                            ' BY_CALLER: the owner's cog, no watcher
          rec_finish := mon.finish(REC_FREEZE_MS)             ' 100 ms
          if recHeld(rec_finish, …)
              recHeld(mon.printLabel(REC_SEQ, @recLabelTail), …)   ' "id=multihandle win=RUN"
              recHeld(mon.printReading(REC_SEQ, -1), …)
              recHeld(mon.printHealth(REC_SEQ), …)
              recHeld(mon.dump(REC_SEQ, suite_done), …)       ' NOTE_SUITE_DONE from the suite's own flag
              recHeld(mon.dumpHub(), …)
          else
              recHeld(mon.printNoCapture(REC_SEQ, rec_finish, @recRefusedTail), …)   ' "id=multihandle"
      else
          recHeld(rec_status, …)                              ' not in the wrong-wiring build, which expects the refusal
          recHeld(mon.printNoCapture(REC_SEQ, rec_status, @recRefusedTail), …)
      recHeld(mon.stop(), …)
  #endif
  ```

  It calls the four print methods rather than `printAll`, because `printAll` passes `suiteDone` as TRUE (§3.2) and
  this suite records its own flag. It prints no software line, so nothing stands between the label and its
  reading. **Every call's status is held to success** (`recHeld`, :573-585): a status that is not 0 is scored as a
  failing test named for the call, followed by the status and its `errorText`; a status of 0 scores nothing, so a
  run in which every call succeeds opens no test there. The statuses of the calls made before the launch
  (`rec_output`, `rec_anchors`, `rec_status`, `rec_trigger`, `rec_mark`) and `rec_finish` are DAT longs inside the
  build's `#ifdef` DAT block (:462-471), not new locals of `go()`, so the default build's `go()` is unchanged. The
  refused-capture tail carries no `win=` word, since `printNoCapture` writes it (§3.2). The instrument writes the
  notes and the headings, which carry `#$len` (§1.3). `SUITE_STACK_LONGS` and `rec_pad` keep their purpose, so the
  top object keeps its stock size: the stack is shorter by `REC_STACK_CUT` (238 longs; 329 in the wrong-wiring
  build) and the pad is 3 bytes (:385-397, :437-440, :472-478).
- **The wrong-wiring build**, for R3: under `#ifdef MH_WRONG_PINS` the one `mon` line carries `| MON_SCK = 57`
  (§2.3's `#ifdef`/`#else` pattern), four pins from SCK's bus pin P61. Built with
  `-D BUS_INSTRUMENT -D MH_WRONG_PINS`; `MH_WRONG_PINS` without `BUS_INSTRUMENT` stops the build with `#error`. It
  runs one test more than the suite's own, the last of the body (`scoreWrongWiring`, :589-601, four sub-checks):
  `arm` returned `E_PINS`; `errorText(E_PINS)` is exactly `E_PINS: SCK observer P57 is 4 pins from its bus pin P61;
  an observer reaches 3 pins`; `launched()` is FALSE; and no cog runs on cog 7.
- **The jumpered-layout build:** with `-D BUS_INSTRUMENT -D MON_LANDED_PADS` the `mon` line carries
  `| PAD_MISO = 48, PAD_MOSI = 49, PAD_CS = 50, PAD_SCK = 51` (:219-220). It is compiled, not run.
- **The recorded builds record the Edge socket only:** `BUS_INSTRUMENT` with `SD_PINS_EXTERNAL` stops the build
  with `#error`, because none of the suite's declarations gives the external header's pins (:213-216).
- **Files:** `src/regression-tests/SD_RT_multihandle_tests.spin2`; `tools/check_compiles.sh` (three entries:
  `#rec`, the instrumented build; `#recwrong`, the wrong-wiring build; `#recpads`, the jumpered-layout build;
  `check_compiles.sh:67-69`, :194-205).
- **Existing binaries:** none change. Every edit lies inside `#ifdef BUS_INSTRUMENT` or `#ifdef MH_WRONG_PINS`.
  The old `BUS_RECORDER` build of multihandle has no check_compiles entry and no seal row, and is replaced. Proven
  by the hash check, multihandle's default `.bin` included.
- **The audit reads:** the diff, confined to the two `#ifdef`s; the call order against §3.2 and §3.3 (owner on cog
  0, `freeze` before `finish`, the label before its reading); the instrumented listing's OBJ and VAR and its
  headroom (estimate before the instrument's code: 43,948 bytes, §3.4's budget); the `.map`: one `isp_bus_monitor`
  image, `recNotes` long-aligned, and whether the driver's image keeps the default build's address; the stack and
  pad re-sized from that map.

**R3. Certification of the instrument with multihandle, at the next bench visit.** "Certified" means all of the
following hold. The desk proves D1-D4 before the visit; H1-H6 need the hardware.
- **D1.** Both R2 builds compile, and each listing's OBJ + VAR is at most 500,600.
- **D2.** The hash check of R1 and R2 shows no existing binary moved.
- **D3.** The S2 cases pass: the host decodes the instrument's producer form, the lane-map word at base 56 and the
  fallback (§8.1).
- **D4.** The `.map` of the instrumented build shows one image of `isp_bus_monitor` and a long-aligned `recNotes`.
- **H1.** The instrumented run ends `END_SESSION` with run_test.sh exit 0 and the suite's own result unchanged
  (103 tests, `SD_RT_multihandle_tests.spin2:353`), with no failing `RECORDER:` test (§9.1 R2): the instrument did
  not disturb the run.
- **H2.** `python3 tools/rec_extract.py <log>` decodes the transcript: the `REC META`, `REC RING` and `REC HUB`
  blocks present with no lost rows and none out of order; `recorder stage=10 done=1 frozen=1 suite_finished=1`
  (`rec_extract.py:515`); every segment still in the ring has status `ok` and none is "not decoded"
  (:539-555); the `RING` heading's declared length equals the reading's `ring_dump`.
- **H3.** The `REC READING` and `REC HEALTH` lines say `frozen_by=caller`, `stage=10`, `done=1`, `segs` equal to
  META's closed segments, `wrapped=1` with `ring_dump` equal to `MON_DEPTH` (a 75 s run wraps the ring),
  `guard_changed=0`, `table_changed=0` and `cog7_stack=1`; and `CTL_LAYOUT` holds `$A503_9001`. These are the
  integrity and health checks of the capture grader (`capture_inventory.py:1480-1521`), applied by reading. The
  grader itself gives no verdict here: it grades rows of its window tables (:1470-1471), and a whole-run recording
  has none. The grader's verdict is R5's certification.
- **H4.** The recorded traffic matches the run's known traffic. The newest decoded frames are the end of
  `runSuiteBody()` (:508-524). When the run's notes say FAT[1] was written back, they are `initCardOnly`'s
  initialisation, then `restoreFat1()`'s raw reads of the MBR and the boot sector, then, for each FAT, a
  single-block read of its first sector, a single-block write where FAT[1] differed, and a read-back
  (`isp_rt_filemap.spin2:987-1006`), at the sector numbers the run's own notes name, as far back as the ring
  reaches. Every decoded command frame parses (no "PARSE FAILURE", `rec_extract.py:572`).
  `python3 tools/hub_diff.py --bin <bin> --map <map> --transcript <log>` reports no CODE byte changed: "Code bytes
  never change at run time, so a code difference is the headline" (`hub_diff.py:6-11`). DAT differences are
  expected in the instrument's memory and state, and are read, not counted.
- **H5.** The wrong-wiring build (`MH_WRONG_PINS`) is refused: the transcript carries `printNoCapture`'s three
  lines and no `REC META`, `REC RING` or `REC HUB` block. The three lines are a `REC CAPTURE` label that ends
  `id=multihandle win=REFUSED`; `  nothing was recorded (status -207): E_PINS: SCK observer P57 is 4 pins from its
  bus pin P61; an observer reaches 3 pins`, which is `E_PINS` and the rule-6 text (§6.2); and a `REC READING` with
  `segs=0 stage=0 done=0 frozen_by=none` and `ring_dump=0` (§3.2). (Cog 7 is outside `DEBUG_COGS`, so its launch
  would print no `INIT` line either way; the refusal is read from the instrument's own lines.) The suite then runs
  to `END_SESSION` with its own tests' results unchanged and one test more, the body's last, in which all four
  sub-checks of the refusal pass (§9.1 R2).
- **H6.** The download of the instrumented build completes, and its time is recorded beside §3.4 point 4's
  estimate (about 3.4 s more than the default build's).
- **The apparatus exercise (S3) is not needed to certify this use.** Its tests cover what multihandle does not
  call: the timed freeze, the hand-off, the short ring, the external-header wiring and every refusal rule. It
  follows in R6.

**R4. Fixes from R3, before anything else is migrated.**
- **Files:** those each fix touches; most fall in the instrument's section of `isp_bus_monitor.spin2`, or in
  multihandle's two `#ifdef`s.
- **Existing binaries:** a fix inside the instrument's section moves none; proven by the hash check. A fix that must
  touch the engine's code outside that section moves all 73 declarers, and is held to G1's terms (it lands in the
  fix set) unless G1 has landed.
- **The audit reads:** each fix against the R3 result that called for it; then R3 is run again at the bench, whole.

**R5. The second test, with a different trigger: `SD_RT_crc_validation_tests`' WIRE_34 builds (today's S5).**
- **Why.** Its freeze is timed through the watcher cog (`freezeAfter`, §7 a), and its owner hands the recording to
  cog 0 when the observer stops the suite (`adopt`). A W34 run took 49.6 s from session start (22:14:48.997) to
  `END_SESSION` (22:15:38.560), `tools/logs/SD_RT_crc_validation_tests_261203-221538.log:1, :15887`. The
  instrumented download adds about 3.4 s (§3.4).
- **Files:** `src/regression-tests/SD_RT_crc_validation_tests.spin2`.
- **Existing binaries:** the crc default build does not change; the four `#w34*` scratch binaries change, by design.
  Proven by the hash check.
- **The audit reads:** the S5 row below, and the W34 bench run graded by `capture_inventory.py` and `bus_audit.py`
  with the same verdicts as the last audited W34 run on the same card (§8.3). That graded run is R5's bench
  certification.

**R6. Everything else, in this order:** S3 (the apparatus exercise, which S6 depends on); S4 (the example and the
user's guide); S6 and S6' (#41's C1 and C2); G1 + E1 in the fix set; M1, M3, M4, M5. After v1.8.0: W1, W2, E3.
- **S4 is a v1.8.0 deliverable and is not dropped.** It never stands ahead of R2 or R3 in the queue. Its example
  and guide are drafted while R3 waits for the bench visit, where that does not delay R2 or R3, and are finished
  after R4, so they describe the certified instrument. They land before the v1.8.0 seal.
- Each R6 step's files, existing binaries and audit are its row of the table below.

### 9.2 The steps

| Step | What | Files | Existing binaries (hash check, §8.3) | Audit | After |
|---|---|---|---|---|---|
| **S1** | The instrument (contents below). No existing binary changes | `isp_bus_monitor.spin2`; the call sites of `mon.arm`/`trigger`/`freeze` in the nine programs of §1.3; `tools/check_compiles.sh` | none | logic + deep (gate configuration); R1 | the method-name probe (§2.4); R1 |
| **S2** | Host producer-form cases (§8.1); the lane-map word in `layout_for`, with today's base lookup as the fallback for a 0 word; a `Layout` from a lane-map word in `cap_synth.py` (§6.3) | `tools/test_rec_extract.py`, `tools/rec_extract.py`, `tools/cap_synth.py` | none (host only) | deep | S1 (renders fixed); R1 |
| **M2** | Multihandle's `go()` on the instrument (R2 above) | `SD_RT_multihandle_tests.spin2`, `tools/check_compiles.sh` | none | logic + deep (gate configuration); R3's certification | R1 |
| **S5** | The crc suite on the instrument: `wireStart` … `wireHeading` (:3106-3510) become instrument calls; cog 0's finish becomes `adopt` + `finish`; the WIRE_34 builds define `BUS_INSTRUMENT`; the fit check and band go (§3.4); the `#w34*` entries (`check_compiles.sh:63-66`) unchanged | `SD_RT_crc_validation_tests.spin2` | the four `#w34*` builds, by design; the default build none | logic + one W34 bench run graded as §8.3 | R4 (R5) |
| **S3** | The apparatus exercise (§8.2) with its `.expect`; the runner line | `src/regression-tests/apparatus/RT_apparatus_recorder.spin2`, `.expect`, `tools/run_apparatus.sh` | none (a new program) | logic | R5 |
| **S4** | The example (§5.1), its four check_compiles entries, its release line, and the user's guide (§5.2) | `src/regression-tests/SD_bus_recorder_example.spin2`, `tools/check_compiles.sh`, `.github/workflows/release.yml`, `src/regression-tests/README.md`, `.release/` README if it carries the section | none (a new program and documents) | deep (example) + doc audit | drafted during R3, finished after R4 (§9.1 R6) |
| **S6 = #41 C1** | WIRE-41 C1 built on the instrument: the `#error` chain, the flags, `BUS_INSTRUMENT` in the recording build, `mark`/`freezeAfter(300)`/`freeze`, cog 0's `adopt` + `finish`, the `[wire41]` line before the label, the label tail. No wire routines are copied, so C1's audit scope shrinks to the suite's own block | `SD_RT_error_injection_tests.spin2` | none: the default build unchanged; the recording builds are new | logic | S3 |
| **S6' = #41 C2** | The three check_compiles entries, unchanged from the WIRE-41 design §9 | `tools/check_compiles.sh` | none | deep (gate configuration) | with S6 |
| **G1 + E1** | The engine's DAT launch record, methods and capture cogs go under `BUS_ENGINE`; `instrumented()` added; each of the nine programs not yet migrated defines and exports `BUS_ENGINE`. E1 with it: the engine records refusal causes instead of printing them (§3.1); `RT_apparatus_busmon` prints `capCauseText`, so its `.expect` text holds. `capArm` calls the pin check of §6.2 (§3.1) | `isp_bus_monitor.spin2`, the nine programs, `RT_apparatus_busmon.spin2` and its `.expect` files | **every declarer's binary, by design** | logic + full compile matrix + apparatus run + the hub figures of §1.5 re-read | inside the fix set, **before the final certification**, after the compared bench captures (#41, the card investigations); Q7 |
| **M1** | The audit vehicle on the instrument (Q5: the readings semantics change) | `diagnostic-tests/SD_bus_transaction_audit.spin2` | the vehicle's own recording binaries; no other | logic + one graded scenario run | R5, its pending edits landed |
| **M3** | Withdrawn: the erase and tail probes stay on the engine, because they print the uncapped `CTL_STOPLEN` that `newestWindow` caps (§2.5) | the two probes | the two probes' own binaries; no other | deep | R4 |
| **M4** | The clock-rate suite's one-shot (on `stageReached`/`eventCount`/`event`, with `MON_DEPTH = 32_768`). The window proof and `SD_bus_capture` were planned here and stay on the engine (§2.5) | the suite | the suite's own binaries. The clock-rate suite's **default** build moves: it arms the one-shot in its default build (`SD_RT_clock_rate_tests.spin2:273-287`, :714), so it is a certified suite's binary and lands in the fix set before the final certification | logic | R4 |
| **M5** | After the last ring migration: the fixed-region constants `REC_RING`…`REC_META_BYTES` are deleted. The `MON_*_PIN` aliases are deleted, after `SD_bus_capture` (:2065-2067) and `RT_apparatus_busmon` (:482, :492) read `MON_MOSI`, `MON_MISO`, `MON_SCK` (CON names only) | `isp_bus_monitor.spin2`, those two programs | none expected (CON only) | deep | M1-M4 |
| **E3** | CT1 timed freeze (§7 b, with its hazards) and the `timed` word in the grader | `isp_bus_monitor.spin2`, the instrument, `tools/capture_inventory.py`, its tests | the instrumented builds after G1 | logic + S3 timing test | after 1.8 (Q2) |
| **W1** | Any signal routed or read directly: a routed CS. The capture cog's set-up and release give each signal its own choice, made from constants and spending no register, since the recorder cog has none free (:1053-1062). One candidate: `MODZ` with a modifier of %1111 or %0000 computed in `CON` from `MON_x <> BUS_x` sets or clears Z (`p2kbPasm2Modz`, `modifier_rule`), and the route instructions run `IF_Z`; whether pnut-ts takes a constant expression in that field is not checked. Rule 5 of §6.2 is lifted | `isp_bus_monitor.spin2` | every declarer's image unless it lands after G1 | logic + S3 | after 1.8 |
| **W2** | `MON_WIDTH = 16` or `32`: the 16- and 32-pin capture (below) | `isp_bus_monitor.spin2`, the instrument, `tools/rec_extract.py`, `tools/cap_decode.py`, `tools/cap_synth.py` | the instrumented builds after G1 | logic + S3 at each width | after 1.8 |

Revision 2's E2 (runtime quiet time and runtime layout) is withdrawn. The per-signal pins and `MON_CLKFREQ` give
both at compile time (§3.0, §6). `SD_bus_capture`'s `MON_CLKFREQ` override is an ordinary case of the new
declaration rule (§2.3).

**After v1.8.0: wider groups (W2), deferred by Stephen's ruling** ("I like your deferring larger, wider
implementations till later", §13). v1.8.0 has the 8-pin group only.
- **What it is.** A `MON_WIDTH` override, 8 (the default), 16 or 32, selecting `X_16P_2DAC8_WFWORD` or
  `X_16P_4DAC4_WFWORD` (16 pins, a word per sample) or `X_32P_4DAC8_WFLONG` (32 pins, a long per sample)
  (`p2kbArchModesReference`, the capture block). The base stays a multiple of 8 (`p2kbArchPinSelection`,
  `alignment_rule`), so a 16-pin window spans two groups of 8 and holds case D (§1A.4).
- **What it costs.** Memory per unit of bus time doubles at 16 pins and quadruples at 32: at one sample per 2
  sysclks and 320 MHz, 320 MB/s and 640 MB/s against 160 MB/s, so the default ring holds 768 µs and 384 µs of active
  bus instead of 1.536 ms (§3.6). The idle tail after a silence close doubles and quadruples with it. The lane
  fields of `LANE_MAP` already carry 5 bits and a width code (§6.3); `cap_decode.py` reads one byte per sample today
  (:186-187) and needs wider samples.
- **What is not verified.** Whether the hub FIFO keeps up for a long recording at one sample per 2 sysclks: P2KB
  records one sample per clock sustained in the 4-, 8- and 16-pin modes for 1,024-sample captures with the hub used
  by the capturing cog only, and documents no sustained rate for the 32-pin mode (`p2kbArchPinCapture`,
  `capture_behaviour.sustained_sample_rate`, `not_documented`). The offset order inside the wrap-around groups %101
  to %111, which a 16-pin window at base 56 would use, is not documented (`p2kbArchPinSelection`,
  `one_pin_mapping`). Whether the segment arithmetic (64-byte blocks, `REC_MARGIN`, GETPTR differences, :125-149)
  holds unchanged at 2 or 4 bytes per sample is not analysed.

**S1 contents:**
- the API of §3, with the memory in DAT behind one `ALIGNL` and cleared by `arm` (§3.4), `setAnchors`/`dumpHub`,
  `adopt` and the once-only `finish`;
- the configuration constants outside every `#ifdef`: the four bus pins `BUS_MISO` … `BUS_SCK` and the four
  observers `MON_MISO` … `MON_SCK`, all new names, beside the existing `PAD_*`, and `MON_DEPTH`; `SD_*` defined as
  the `BUS_` pins; the routes, `CH_BASE`, `CH_FIRST`, `CH_LAST`, `CH_MASK`, `LANE_MAP` and `CTL_LAYOUT` derived from
  the pins, the `MON_*_PIN` aliases, and the engine's own uses renamed (§6.1);
- `pinCheck` and the ten rules of §6.2, with their `errorText` texts;
- `BUS_INSTRUMENT` defining `BUS_ENGINE`, and without `BUS_ONESHOT` defining `BUS_RECORDER`; `#error` on
  `BUS_ONESHOT` with `BUS_RECORDER` (§2.5, §3.5);
- the fixed-region constants compiled only without `BUS_INSTRUMENT` (§2.5);
- the rename of the engine's `arm`, `trigger` and `freeze` to `capArm`, `capTrigger` and `capFreeze`, with the
  nine programs' call sites (§2.4);
- the injected output;
- the readouts lifted from the crc suite with its semantics (newest-first, `na`), plus the one-shot readouts;
- the watcher-backed `freezeAfter` through `watcherBody`/`setWatcher` and the claim;
- the phase-1 error codes (§3.1) and the lane-map word written to `CTL_LAYOUT` (§6.3);
- the ring code under `#ifdef BUS_RECORDER` and the one-shot code under `#else` (§3.5);
- four `tools/check_compiles.sh` entries for the instrument (`check_compiles.sh:67-70`, :194-209): `#rec`, the ring
  at the default pins and depth, multihandle's recorded build; `#recwrong`, the same suite's wrong-wiring build;
  `#recpads`, its landed build with `PAD_*` overrides, whose listing settles the `PAD_*` question of §6.1; and
  `#recone`, the one-shot instrument (`-D BUS_INSTRUMENT -D BUS_ONESHOT`), compiled into
  `RT_apparatus_busmon.spin2`, where nothing calls it. The external header's eight pins and the small depth are
  compiled by the example's `#exext` and `#exsmall` entries (§5.1). The globs (:41-48) do not reach `isp_*`
  objects;
- the header rewritten: THE LAYOUT (:28-49) as the per-signal pins with the Edge socket as its example, and its
  landed-pad paragraph (:47-49) saying that the pad wiring, jumpers and any resistors in them, is the instrumented
  design's decision (§1A.4); that free pins are the user's design (§1A.3); THE INTERFACE; the new declaration rule
  (§2.3); the configuration;
- **the garbled engine comment at :191-192.** It reads "so P63 is not the debugger's receive
  pin and clock-frequency repository". It becomes: P63, the debugger's default receive pin, is SCK's observer on the
  Edge socket, so the program moves the receive pin to a pin its own design leaves free (P54 in this project's
  programs). It is a comment in a shipping file, so it is a user-affecting defect, fixed in this step. The fix
  changes no binary.

The engine's code is unchanged in S1 apart from the three method names and the constant names of §6.1, and its
refusal lines still print.

**Where #41 slots in.** C1 and C2 are S6 and S6'. They need S1, the instrument, its certification (R3 and R4), and
S3, its exercise on hardware; by §9.1 they follow R5. They do **not** wait for G1. S1 must carry what C1 depends on (§10):
- the observer hand-off;
- printing that leaves the label after the caller's software line;
- the watcher that prints nothing.

C3-C7 of the WIRE-41 plan are unchanged. C3's grader rules then see the instrument's lines, which are the crc suite's
lines.

**Compile and hub risk per step:**
- **S1-S6, M1, M3.** These reach no default build of a suite: the instrument is compiled only where a recording
  flag defines `BUS_INSTRUMENT`, and the renames and CON derivations are binary-neutral as measured (§2.4, §6.1).
  The hash check of §8.3 shows it.
- **M4** moves the clock-rate suite's default build, which records (§9.2), so it lands in the fix set and the final
  certification covers it.
- **M2 (R2).** The instrumented multihandle image grows by the instrument's code and its 278,656 bytes of DAT, and
  its download by about 3.4 s (§3.4). Whether the driver's image keeps the default build's address depends on where
  the instrument's image sits in hub; the R2 audit reads it from the `.map`.
- **S5.** The WIRE_34 build trades the suite's own wire routines and fixed region for the instrument's code and DAT.
  The top object comes first in hub (`RT_apparatus_busmon.map:20,38`), so the driver's address moves in that
  build, as it already does today from the `#ifdef` block. The net size is not measured (§12).
- **G1 + E1.** These move the image of all 73 programs.
  - The idle programs shrink by the engine's code (about 2,952 bytes by the stale map of §1.1). After G1 an engine
    edit reaches only the programs that define `BUS_ENGINE` or `BUS_INSTRUMENT`, and the `oneShotPad` coupling
    (:556-562) binds only those.
  - The evidence the step carries, the compile matrix and the apparatus run, shows that the programs compile and
    that the engine behaves. It does not show how 73 programs run.
  - The project runs **one certification at the final seal** (`RELEASE-STATUS.md:46-47`), and compilation structure
    is an instability axis (memory: compilation structure).
  - **So G1 lands inside the fix set, before the final certification, which covers it.** It lands after the bench
    captures that are compared across builds (#41, the card investigations) have been taken. Otherwise a capture
    before and a capture after differ in compilation structure as well as in what they study.
  - **E1 shrinks the engine:** it drops 11 `debug()` records, which lowers the DEBUG count in every program that
    still compiles the engine.
- **M5.** CON deletion only; no image changes.
- **E3.** A PASM change in the ring loop, under `BUS_RECORDER`. The risk is timing, covered by S3. After G1 it
  reaches only instrumented programs.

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
- **The memory.** The recording build defines and exports `BUS_INSTRUMENT`, and the suite's one `mon` declaration
  becomes the instrument (`SD_RT_error_injection_tests.spin2:308`). At the default depth the suite has 74,344 bytes
  left before the instrument's code (§3.4). No fit call is made.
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
| A declaration with a different override set forks the engine and the recording memory | any program | the rule: declare it once, or with the identical override set (§2.3); the memory is DAT, so identical declarations share it; every declaring file holds one declaration today (§1.2); the `.map` SUMMARY image count is read at R1, R2 and S5 |
| A program writes the fixed region while its image holds the instrument's memory | the six ring programs, before migration | the fixed-region constants are not compiled under `BUS_INSTRUMENT` (§2.5), so the combination fails to compile |
| A recording reads an earlier recording's bytes | a second `arm` in one run; DAT is not cleared at run time | `arm` clears the notes, ring, table and state, and `capArm` the control block, before every launch (§3.4 point 6) |
| An instrumented download takes longer | every instrumented build | about 12 µs a byte, 3.4 s at the default depth (§3.4 point 4); within `run_test.sh`'s 60 s download grace; R3's H6 records the real figure |
| The method rename moves every image | S1 | the method-name probe before S1 (§2.4); if it does, S1 joins G1 in the fix set |
| An `OBJ`-line override does not reach a derived constant | S1 | measured on v1.55.13 for a literal overridden (§12); the external-header check_compiles entry and its listing (§9); S3's external-header build. An override of the expression-defined `PAD_*` is the one unmeasured shape: S1's landed entry settles it, and literal defaults are the fallback (§6.1) |
| A wrong observer configures a bus pin the driver drives | any user wiring | rules 3 and 4 of §6.2, checked before any pin is touched; `capArm` checks too from G1 |
| An observer is a pin the debugger uses | any user wiring | cannot be checked by a child object (§6.2); stated in the guide (§5.2 chapters 2 and 3) and §3.6. Every other pin's freedom is the user's design (§1A.3) |
| A finish runs on two cogs at once | the observer path | `adopt` only from a stopped owner; `finish` once (§3.3); S3 test 5 |
| Two cogs call `arm` at the same instant | any program that arms from more than one cog | not arbitrated: the claim is a test and then a set (§3.2); the rule "arm from one cog" is stated in §0, in the object's header and in the example's |
| A depth below the idle tail records nothing of a closed segment | a user's small `MON_DEPTH` | stated in §0 and §3.6; S3 test 8 |
| Output lost from a cog outside `DEBUG_COGS` | adopter, example | §3.3 and §3.6; the example's mask; S3 prints from both cogs |
| The readings change meaning for the audit vehicle | M1 | Q5; one graded run before and after |
| `guard_joined=na` grades INVALID where a guard is required | `capture_inventory.py:1542` | the same as today's crc behaviour; documented in the API; S2 case |
| The host decodes a wiring with the wrong lanes | any wiring other than the Edge socket's | the lane-map word in `CTL_LAYOUT` (§6.3); S2 cases, including a permuted map; S3's external-header build |
| Rendering text costs more bytecode than `noteValues*` calls | S1, S5 | measured at S5 from the WIRE_34 listing; §3.4's budget table |
| Two producers of the row format drift | S1 | S2 holds both to `render_dump` |
| G1 moves 73 images outside a certification | G1 | it lands inside the fix set, before the final certification (§9, Q7) |
| CT1 is touched by something else on the capture cog, or armed on a zero deadline | E3 | the capture runs inside inline PASM where the interpreter does not run; CT1 loaded only after "timed" is seen (§7); the S3 timing test is the proof |
| `oneShotPad` stops equalising the builds after an engine edit | G1, E3 | the pad's own instruction (:557-561): re-size from both maps |
| The method pointer to a caller method from a child | S1 | documented (P2KB `p2kbSpin2MethodPointers`); exercised by S3 test 7 |

---

## 12. Not checked

- **The instrument's code size,** the WIRE_34 build's OBJ/VAR and DEBUG figures before and after S5, and the size of
  `instrumented()` in an idle program. No build was made.
- **The engine image size now, and the recorder cog's size at all.** The map used is from 2026-11-21, older than the
  11-28 source edit. The 492-byte figure is the one-shot cog's. The recorder's is known only as "97 bytes more in its
  conditional sections" (§1.1).
- **CHECKED 2026-12-04 (pnut-ts v1.55.13): a method's name is not in the image.** Two builds of a top object calling
  a child's method, the child's method named `arm` in one and `capArm` in the other, give the same binary (9,281
  bytes, md5 `e7e7100fead0…` both). S1's rename is binary-neutral (§2.4). Built with
  `USE_CACHE=0 tools/run_test.sh <scratch>/top_name_a.spin2 --build-only`.
- **CHECKED 2026-12-04 (pnut-ts v1.55.13): derived constants follow an `OBJ`-line override.** A child with
  `BASE = 56`, `DER = BASE + 2`, `MASK = 1 << (BASE & 7) | DER`, using `DER` and `MASK` in Spin2 and `##DER` as an
  inline-PASM immediate, declared `| BASE = 16`, gives the same binary as the same child written with `BASE = 16`
  and no override (md5 `8656649d66af…` both); the unoverridden build differs (`091ecdcf13ea…`).
- **ANSWERED (pnut-ts v1.55.13): an override whose left-hand name is also a constant of the declaring program does
  not compile.** pnut-ts reads the name as the program's own constant and stops with "Expected a symbol (m190)", so
  `| SD_MISO = SD_MISO` fails in a program that defines `SD_MISO`. The right side may be the program's own
  constant. The instrument therefore takes its bus pins as `BUS_MISO`, `BUS_MOSI`, `BUS_CS` and `BUS_SCK`, and no
  name it takes an override by may be a constant of the declaring program (§2.2;
  `isp_bus_monitor.spin2:91-96`, :349-359). The example's `SD_PINS_EXTERNAL` build is the working form
  (`SD_bus_recorder_example.spin2:230`, compiled as `#exext`).
- **Whether a parent reading `rec.SD_CS` sees the overridden value.** `SD_CS` is defined as `BUS_CS`, a derived
  constant; a parent's read of it was not built separately. The design does not depend on it: the user's program
  takes its pins from its own `CON` (§2.2).
- **An `OBJ`-line override of a constant defined by an expression** (`PAD_MISO = BUS_MISO − MIRROR_OFFSET`). The
  v1.55.13 probe overrode a literal. Multihandle's `#recpads` check_compiles entry builds that shape and its
  listing settles it; literal defaults are the fallback (§6.1).
- **A relative input selector across P31/P32.** Whether a pin in one 32-pin port can select a pin in the other is
  not documented in `p2kbPasm2Wrpin` or `p2kbArchPinCapture`. Rule 7 refuses it until a bench measurement shows it.
- **The size of `pinCheck` and its ten texts** in an instrumented program.
- **How long `arm`'s clear of the memory takes** (about 279 KB at the default depth, §3.4 point 6). It runs before
  the launch, so it delays the arm, not the recording.
- **The download time of an instrumented build.** The 12.11 µs a byte of §3.4 point 4 is a straight-line fit of four
  measured downloads of 54 KB to 161 KB (2026-12-03); an instrumented image (about 450 KB for multihandle) lies
  outside that range, so the added 3.4 s is an estimate. R3's H6 measures it.
- **A 278,656-byte DAT block in one child object.** The largest DAT buffer built in this tree is the clock-rate
  suite's 114,724 bytes, in its top object (§3.4 point 3). Whether pnut-ts limits one object's DAT below the hub
  limit was not looked up. S1's check_compiles entries build it.
- **That a DAT byte counts against the hub limit exactly as a VAR byte does.** The 500,600 limit was measured by
  padding VAR (memory: hub limit). The compiler refuses an image that does not fit in either case (§3.4 point 5).
- **Where the instrument's image sits in an instrumented program's hub**, and so whether the driver's image keeps
  its default address there. R2's `.map` shows it (§9.1 R2).
- **That a `.bin` holds a DAT zero array in full.** The clock-rate suite's OBJ bytes contain its 114,724 bytes of DAT
  buffers and its `.bin` is larger than that OBJ (§3.4 point 3), but the two files are from different builds; the
  bytes were not located in the `.bin`.
- **A ring shorter than `REC_QUIET_CLKS / 2`** has not run on hardware. The engine accepts it and states that the
  QDIVs keep every published pointer inside the ring (:494-497, :133-137). S3 test 8 is its first run.
- **How much of `runSuiteBody()`'s closing traffic multihandle's ring holds** (§9.1 R3, H4). At the default depth the
  ring keeps about 1.5 ms of active bus (§3.6), against 28,672 bytes a sector at 320 MHz; how many of the closing
  transfers that reaches was not computed from the suite's own timing.
- **16- and 32-pin capture (W2):** the sustained FIFO rate for a long recording at one sample per 2 sysclks, the 32-pin
  mode's rate at all, and the offset order of the wrap-around groups (§9, W2).
- **A constant expression in `MODZ`'s modifier field** (W1's candidate, §9).
- **Why the table is not scaled with `MON_DEPTH`.** `REC_SEG_MAX` must be a power of two (:516, the mask at :1149).
  Deriving the next power of two from `MON_DEPTH` in a CON expression needs an operator whose availability in
  constant expressions was not checked. The table therefore stays 32,768 bytes; scaling it is a later reduction.
- **The DEBUG data ceilings of §4** were not re-read after the 12-04 rebuilds; their line numbers are stale.
- **Whether the interpreter uses CT1** on a cog it runs on. The design depends on it only for the window of inline
  PASM, where the interpreter is not running.
- **Free longs in the capture cog's code area** for the `POLLCT1` additions (E3).
- **`DEBUG_MASK` from a parent.** P2KB says a parent can set it at the OBJ line. The project's 2026-08-23
  measurement says "Expected a symbol". The re-measure at the current compiler (v1.55.12) is owed. The design avoids
  depending on either.
- **COGSPIN of a child object's method from the parent** (`cogspin(c, rec.watcherBody(), stack)`). P2KB documents
  it, but it was not built here. S3 exercises it.
- **The uncalled-method measurement** was one build shape (a child of the top object, a DEBUG build, pnut-ts
  v1.55.12). Code removed by the preprocessor costing nothing is stated by P2KB (`p2kbSpin2Ifdef`) and was not
  measured.
- **Whether `SD_stack_probe.spin2` compiles today.** It is cited only as a use of an `OBJ` line under `#ifdef`.

Closed since revision 1 (P2KB):
- `#pragma exportdef` reaches grandchildren ("propagation is recursive", `p2kbSpin2PragmaExportdef`). The pragma does
  not define the symbol in its own file, and a symbol is exported once.
- Method pointers to another object's method are supported (`p2kbSpin2MethodPointers`):
  - a pointer is a LONG that encodes the method and its VAR base;
  - calls through it have no parameter check;
  - `:N` gives the result count when the call is used in an expression;
  - a null check comes before every call.

Closed in revision 3 (P2KB and the tree):
- VAR is per instance, zeroed at run time, packed in declaration order from a long-aligned address
  (`p2kbSpin2KwVAR`); DAT is per image (`p2kbSpin2ObjectImageDedup`).
- The FIFO needs a long-aligned start when wrapping (`p2kbPasm2Wrfast`, `p2kbPasm2Fblock`).
- (Withdrawn in revision 5: "VAR is not in the download image" was true and was the reason for the wrong storage
  class. The memory is DAT, §3.4.)
- An `OBJ` line may sit under `#IFDEF` (`p2kbSpin2PragmaExportdef` example; `SD_stack_probe.spin2:80-98`).
- No host tool holds a fixed recorder address (§1.4).

Closed in revision 6 (the tree):
- The lane-map word and the host change (§6.3) are built: `recCtl[CTL_LAYOUT]` in `isp_bus_monitor.spin2:1288`,
  `layout_for` in `tools/rec_extract.py:517-528`, `Layout.from_lane_word` in `tools/cap_synth.py:116`.
- The same-name override (ANSWERED, above).

Closed in revision 5 (P2KB and the tree):
- DAT is class state and VAR instance state (`p2kbSpin2KwDAT`, `instance_model`); `ALIGNL` aligns the next element
  to a long and later elements stay packed (`p2kbSpin2AsmAlignl`).
- A command-line `-D` symbol is defined in every file (`p2kbSpin2PragmaExportdef`), so `-D BUS_INSTRUMENT` reaches
  the instrument (§9.1 R2).
- The download rate of the bench link, 12.11 µs a byte from 54 KB to 161 KB (§3.4 point 4).

---

## 13. Decisions

**Q1 is ANSWERED (Stephen, 2026-12-04): one object, guarded.** *"the same file behind a compile switch is absolutely
the right thing to do, because that way users, when they want to use the instrument, have the ability to wire up the
instrument and have the ability to get the results"*, and *"including the entire instrument is optional with conditional
compiles as well."* The instrument lives in `isp_bus_monitor.spin2` under `BUS_INSTRUMENT`. The whole instrument is
optional: a program that does not define the symbol gets the pin constants and the cog reservation and nothing else.
The readout lands under the symbol first, which changes no existing binary. Moving the capture code that idle programs
carry today under the same symbol changes every declarer's binary, so it lands with the fix set, ahead of the one
final certification. Wherever the text below offers the two-object placement or recommends it, this answer replaces
it.

**Review of §0 (Stephen, 2026-12-04).** (a) *"the API in the document looks pretty good. The overall setup looks good.
However, in general, for any set of pins we're monitoring: 1. May not be contiguous. 2. The pins we use as nearest
neighbors may not be contiguous either."* (b) After the per-signal form was proposed: *"Your document should identify
the problems we had with monitoring the edge socket and how we got around it. For instance, I think we pick up CS
directly, and I think the other three pins sit on a contiguous nearest-neighbor pin group. That was interesting. We
need to use our model as something we use to solve. I like the new per-signal form above, and I like your deferring
larger, wider implementations till later."* Revision 4 works this in: the per-signal pins replace `MON_BASE` (§0,
§3.0, §6); §1A teaches the model from the Edge socket and records the accurate picture (CS is read directly; the
observers are P56 and P57, adjacent, and P63, not adjacent to them; the lanes are bits 0, 1, 4 and 7); and the 16- and
32-pin capture and a routed CS are deferred past v1.8.0 (W1, W2 in §9).

**The build ordered, with three corrections (Stephen, 2026-12-04).** (a) *"I don't know why you're asking about 16,
17, 20, and 22 and 23. Our instrument cannot have any dependencies outside of the group it's been handed. We pulled
off of using the jumper wires because it did have an effect. When the jumper wires had resistors in them, we were not
liking the performance behaviors, so we backed off of that. Depends on what kind of circuitry you're actually
interacting with, whether you use resistorless jumper wires or resistors, but that's by design. That has to be decided
by the design being instrumented. And if you're worried about this thing being compiled multiple times, then our data
should be in `dat`, not `var`. I'm not sure why you put the data in `var`, but make sure you understand that `var` is
for instance variables, and `dat` is for class variables."* (b) *"I think we need to stop reviewing the plan. ... go
ahead and implement the instrument to the plan so we can begin using it. I'm thinking also that we want to: 1. Modify
one test to use the new instrument, one that's fairly quick-running that we can prove it with. 2. Certify the new
instrument using that test at one of our bench runs as soon as possible. 3. Fix the instrument if it doesn't certify.
4. Move to the second test, one that's using a different type of trigger, and make sure that one set works
correctly."* Revision 5 works this in: the recording memory is DAT (§3.4, §2.3); free pins are the user's design and
every board remark is gone (§1A.3, §6.2, §8.2, §12); the jumper text states the project's experience and leaves the
choice to the instrumented design (§1A.4); and §9.1 is his order, with multihandle as the first test and the crc
suite's timed freeze as the second. The review is over: this document is the build's specification.

**Further direction, same day (Stephen), worked in by revision 3:**
- The `OBJ` line itself may sit inside the conditional, which leaves the whole object out of a program that is not
  instrumenting. That is the smallest build. Such a program then takes its SD pin numbers from its own `CON`.
- The public API is first of all configuration: which pins are monitored and how deep the recording memory is. Depth
  can be an override on the `OBJ` line. An override is safe when the instrument is declared once in the program, which
  the conditional `OBJ` line gives; the declaration rule's objection (:176-187) is to several declarations that differ.
- The public API was to be put to him as one page before S1 is built. (He reviewed §0, recorded above, and then
  ordered the build.)
- The deliverable is three things, each essential to a standalone instrument: the object's shape, a user's guide for
  how to use it, and the ways this project uses it today documented as its examples (§1.3's programs).
- The guide states the memory budget plainly: why a program with a large VAR (the fsck engine's 256 KB bitmap) cannot
  hold a full-depth recording, and what depth buys in bus time.

*Revision 3 works this direction into §0, §2 to §6 and §9. The one page for his review is §0. Revision 2's list of
Q1 options, which recommended two objects, is removed.*

**Q2 to Q7 are decided below.** Each is an engineering choice that his rulings leave to the engineer. Each entry
gives the decision, the reason and what would reverse it. **No question is open for Stephen.** His review of §0 is
recorded beside Q1 above and worked in by revision 4; his order to build, and his three corrections, by revision 5.

**Q2. The timed freeze: a watcher cog, or the capture cog's own timer?**
- **Decision:** the watcher cog in 1.8. The CT1 timer (§7 b) comes after 1.8, as E3; from then on the transcript
  prints `timed` and the grader learns both words.
- **Reason:** the watcher is audited and graded already (W34) and needs no PASM change, so #41 is not delayed. CT1 is
  a change to a register-saturated, timing-audited loop with three known hazards (§7). After G1 it reaches only
  instrumented programs, so nothing forces it into the release.
- **What would reverse it:** a recording that needs freeze precision finer than the watcher's (µs plus up to 16 µs at
  320 MHz), or a program that cannot spare the cog.

**Q3. How the instrument prints.**
- **Decision:** an injected output method, `setOutput(@emit)` (§4).
- **Reason:** the object then holds no `debug()` format string, so it costs no recording program any of its roughly
  10.5 KB DEBUG ceiling, which fails silently when overrun. It needs no answer to the `DEBUG_MASK` dispute, and it
  works without the debugger. The host contract is unchanged (§4). Handing buffers back would return the label,
  reading, health and order to every caller, which is the duplication of §1.3.
- **What would reverse it:** the S5 listing showing that the instrument's renderer costs more hub than the recording
  builds can spare (§3.4's budget).

**Q4. Ring and one-shot: a build-time or a runtime choice in 1.8?**
- **Decision:** build-time. `BUS_INSTRUMENT` alone gives the ring; `BUS_ONESHOT` gives the one-shot (§3.5).
- **Reason:** a runtime choice puts both capture cogs in one image and needs a launch-time selector, which is a
  restructure of the audited PASM file. No program today needs both modes in one build. After G1 the cost would
  fall only on instrumented programs, so the 2 KB fsck headroom no longer decides it, but the audit cost does.
- **What would reverse it:** a program, ours or a user's, that needs both modes in one build.

**Q5. Which readings meaning wins when the audit vehicle migrates?**
- **Decision:** the crc meaning: newest first, aged against the stop, `na` when the window or the table outruns it.
- **Reason:** it is correct across CT wrap and table wrap, and it is the one #41 uses. Two meanings of one word in
  one instrument would be a defect in waiting.
- **The cost:** the audit vehicle's `guard_joined` can now print `na`, which grades INVALID where a guard is
  required (`capture_inventory.py:1542`). M1's one graded run must show that no verdict moves.
- **What would reverse it:** that run moving a verdict for a reason the crc meaning cannot explain.

**Q6. Where the example lives in 1.8.**
- **Decision:** `src/regression-tests/`, next to the object (§5.1).
- **Reason:** the ruling keeps the instrument in the test tree for 1.8 (`RELEASE-STATUS.md:40-41`). The include path
  is already there, and it runs with `run_test.sh`. In `src/EXAMPLES` the README's `pnut-ts -I ..`
  (`src/EXAMPLES/README.md:12`) would not find the instrument. The cost is an explicit check_compiles entry.
- **What would reverse it:** the instrument moving out of the test tree after 1.8; the example moves with it.

**Q7. When do the engine steps land?**
- **Decision:**
  - G1, with E1 inside it, lands inside the fix set, before the final certification, after the compared bench
    captures (#41, the card investigations) have been taken. That is the ruling for G1. E1 rides with it because G1
    already reopens the engine's audit and moves every image once.
  - E2 is withdrawn (§6.2, §9).
  - E3 comes after 1.8 (Q2).
- **Reason:** one certification must cover everything that ships, and compilation structure is an instability axis
  here. After G1, any later engine edit reaches only the programs that compile the engine, not all 73.
- **What would reverse it:** E1's audit not being closed when the fix set closes. E1 then moves after 1.8 alone. G1
  does not wait for it.
