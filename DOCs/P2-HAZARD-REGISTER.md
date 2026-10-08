# P2 hazard register — every issue this tree has paid for, and its mitigation

**One row per hazard. Read your area before you work, not after it bites.**

This register exists because three long-form documents already hold this material and **nobody
reads 2,375 lines of prose before starting work.** It is the itemized index to them: each row
states the hazard, how it presents, what to do, and where the full account lives. If you need the
mechanism, follow the pointer. If you only need to not lose an evening, the row is enough.

⭐ **Working on a DIFFERENT P2 project?** Read every row marked **P2** — they are properties of the
silicon, of Spin2, or of pnut-ts, and they will bite you there exactly as they bit us here. Rows
marked **TREE** are this repository's own arrangement: the mechanism usually generalizes, the
file names and the numbers do not. The two are marked on every row, in the last column.

⛔ **The failure class this register is built around is SILENT failure.** On the P2 there is no MMU,
no memory protection, no preemption, and most inter-cog channels carry no attribution — so the
common failure is not a crash or an error message. It is a program that compiles, downloads, runs,
and quietly does something other than what its source says. Every row marked **SILENT** produces
**no error, no warning and no crash**.

### How to read a row

| field | meaning |
|---|---|
| **ID** | stable, citable (`DBG-7`, `TCH-6`) — use it in a commit message, a task record or a brief |
| **SILENT** | no error, no warning, no crash. The program looks like it worked |
| **M** | measured on P2 silicon in this project, with the date or run named in the source |
| **D** | documented — P2KB, the Parallax Silicon Doc v35, or the Spin2 docs |
| **I** | inferred from measurement plus documentation; no direct measurement |
| **P2** | true of any P2 project · **TREE** — this tree's own arrangement, arguable elsewhere |

**Pointers:** `AN §n` = `DOCs/Agent-Reports/P2KB-CONTRIBUTIONS-RUNNING-LOG.md` (the application
note — mechanism and worked cases) · `DT §n` = `DOCs/Plans/ext-agents/P2-DEVELOPMENT-TECHNIQUES.md` (our practice,
with file:line) · `RS §n` = `DOCs/Agent-Reports/P2KB-RESEARCH-DEBUG-AND-STACK-2026-08-30.md`
(primary sources for the DEBUG region, the ISR and the stacks).

### Read these before you do that

| about to… | read |
|---|---|
| add or move any `debug()` | **DBG-1 … DBG-6, DBG-16** |
| start a cog, or measure anything under `-d` | **DBG-7, DBG-8, DBG-12, DBG-18, MEM-9** |
| put an instrument on a pin | **DBG-11, PIN-1 … PIN-4** |
| add a diagnostic inside the driver or its worker | **DBG-17, TCH-18, HRN-10** |
| read a pin, or watch a bus | **PIN-5, PIN-6, STR-1, STR-2** |
| use the streamer | **STR-1 … STR-10, MEM-2** |
| add a build arm or a `-D` flag | **TCH-1 … TCH-5, TCH-17 … TCH-19** |
| change compiler version | **TCH-6, TCH-7, TCH-8, TCH-20, HRN-7** |
| size, guard or check a stack | **MEM-2 … MEM-8** |
| take or hold a lock | **LCK-1 … LCK-7** |
| tune phase, clock or code layout | **TIM-1 … TIM-8** |
| read a log and decide something | **OUT-1 … OUT-10** |
| build an instrument or a gate | **INS-1 … INS-15** |
| ask for board time | **HRN-2 … HRN-5, RIG-1 … RIG-7** |
| write or change a test suite | **HRN-8, HRN-9, HRN-10, INS-15** |
| touch a card | **CARD-1 … CARD-12, RIG-5** |
| edit a comment, a README, or anything that ships | **DOC-1 … DOC-6** |

---

## A · The debug channel — `DBG`

`DEBUG()` is not a window onto the system. It is a shared, interrupt-driven subsystem with hard
budgets, one transmit pin, a reserved region of hub RAM, and failure modes that look like failures
of your program.

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **DBG-1** | The DEBUG **byte** budget — 16,384 bytes documented — is **SILENT** when breached: the program dies partway through its output or prints nothing at all. The usable ceiling is **below** the documented cap: 13,332 ran to completion · 15,347 died mid-report · 15,737 died earlier · 15,936 failed · 17,821 printed nothing. The limit lies in (13,332, 15,347] and has **not** been bisected | Gate at the highest value **measured to run**, never at the documented cap. Measure by building once without `-d`, once with `-d`, and subtracting the binary sizes — no parsing, nothing that can drift. `tools/check_debug_cap.sh` does exactly this | M · P2 · AN §11, DT §1.1 |
| **DBG-2** | The cap counts the **literal format strings inside `debug()` calls** plus per-statement overhead. It does **not** count `DAT` strings. Estimating it by counting literals with regexes gave a confident wrong answer | Format the whole line into a hub buffer and emit once: `debug(zstr_(@lineBuf))`. ⛔ When over budget, **gate the `debug()` call sites — never delete the diagnostic**: moving text into `DAT` removes it from the budget and keeps the information | M · P2 · AN §11 |
| **DBG-3** | About **2,945 bytes are already gone** before your first `debug()`. A bare vehicle and one including the whole driver (at `DEBUG_MASK = 0`) both measured 2,945 — a child object with its mask at 0 contributes **zero bytes**, not merely zero records | Budget from 2,945, not from zero | M · P2 · AN §11 |
| **DBG-4** | The **record** budget is 255 distinct `debug()` statements. This one is **loud**: the build fails with *"DEBUG data is too long: too many records: max 255"*. Measured: 255 compile, 256 fail | Merge statements — format several values into one line and emit it once | M·D · P2 · AN §11 |
| **DBG-5** | **Plain `debug()` ignores `DEBUG_MASK` completely and is always compiled.** `DEBUG_MASK` gates `debug[N]()` only. So *"this object ships with `DEBUG_MASK = 0`"* does **not** mean it is silent, and setting the mask to 0 does **not** reclaim DBG-1's budget | Read the call form, not the mask. Channel your debug output (`debug[N]()`) if you want a mask to reach it | D·M · P2 · DT §2.2 |
| **DBG-6** | `DEBUG_MASK` is a **per-object `CON`** and **cannot be overridden at instantiation** — `OBJ sd : "child" \| DEBUG_MASK = $201` fails with *"Expected a symbol"*. A parent's mask never reaches a child — measured: a probe's size stayed at **43,664 bytes** whatever the probe declared, and moved to **52,319** only when the driver's own mask changed | Define an ordinary `CON` in the child (`SD_DEBUG_CHANNELS = 0`), set `DEBUG_MASK = SD_DEBUG_CHANNELS`, and override the ordinary constant — ⚠ that `\|` override takes a **literal**, not a bitwise-OR expression. `-D` is global to every object in a build, so a flag can then light a child's channels with no source edit | M · P2 · DT §2.2 |
| **DBG-7** | **`DEBUG_COGS` is the per-cog debug-INTERRUPT enable, not an output filter**, and it defaults to `%1111_1111` — **all eight cogs**. Every cog in the mask takes a debug interrupt at **every `COGINIT` aimed at it**, whether or not it ever prints. Nobody chooses this; it is the default nobody looks at | Clear the bit of any cog that runs the streamer or a timed window, then **verify the change reached the binary by md5** (TCH-1). Building with `DEBUG_COGS = %0000_0001` changes exactly one byte, `$FF → $01`. ⚠ In this tree it is set at exactly one site, `diagnostic-tests/SD_bus_capture.spin2:1336-1337`, behind `#ifdef DEBUG_COGS_MAIN` — that is an **arm**, not a fix | D·M·I · P2 · AN §10, DT §2.1, `DOCs/Analysis/DEBUG-COG-PARTICIPATION-2026-09-12.md` |
| **DBG-8** | ⛔ **`DEBUG_MASK = 0` does NOT take an object's cog out of the debug mechanism.** The mask removes code; it does not disable an interrupt | Never reason from a mask to interrupt participation. ⚠ An earlier analysis **in this tree** drew exactly that wrong conclusion and was corrected 2026-09-19 — an older copy may still be in someone's context | I · P2 · AN §10, RS §7 |
| **DBG-9** | A `-d` build takes the **top 16 KB of hub RAM** (`$7C000..$7FFFF`, remapped to `$FC000..$FFFFF` and write-protected). A buffer placed there works in a non-debug build and its writes are **SILENTLY dropped** under `-d` | Keep buffers clear of the top 16 KB, or verify the address range against the debug build | D · P2 · RS §1, AN §12 |
| **DBG-10** | DEBUG holds **`LOCK[15]`**, so `LOCKNEW` has one fewer lock available — and only in a debug build, so the shortfall appears in the build you debug with and not the one you ship | Check `LOCKNEW` for `-1` and treat it as a hard error (LCK-5). Not measured here | D · P2 · RS §3 |
| **DBG-11** | `debug()` owns **P62 (TX)** and **P63** (the debugger's clock-frequency repository). **Anything else on P62 lasts only until the first `debug()`**, which reconfigures it as the serial transmitter | Never place an instrument on P62/P63 in a `-d` build. A counter on P62 routed from P61 did count exactly **1,009 of 1,009** edges — only because it was read into hub **before** the program's first `debug()` (matched control on P57: 601 of 601). ⚠ An earlier *"P62 is unusable"* verdict was a counter that could not survive to be read | M · P2 · AN §12 |
| **DBG-12** | Debug is the **highest-priority interrupt** and *"can interrupt any code including other interrupt service routines"*; its **hub access affects timing**, and it *"can disrupt streamer operations"* | Restrict `DEBUG_COGS` to the reporting cog before believing any capture. Keep capture and export **strictly sequential**. In P2KB's own measurement, streamer accumulators read 1,000,000–7,000,000 of corruption and fell to their true values in the hundreds once the mask was restricted | D · P2 · AN §10, §12 |
| **DBG-13** | A **clock change that does not rewrite P63** makes the debugger emit garbage — which reads as a dead application | Rewrite P63 on any runtime clock change, or do not change the clock in a `-d` build. (This driver never calls `clkset`/`hubset` at runtime) | D · P2 · RS §3 |
| **DBG-14** | After `sd.stop()` the debug channel **dies mid-word in the very next `debug()`**. No mechanism is established | Take every final reading **before** the stop. Never put diagnostics after it and expect to read them | M · TREE · DT §2.5 |
| **DBG-15** | A `-d` build corrupts a program's **own** serial output: the debug runtime emits cog-start frames on P62 when a cog starts mid-session | A program with its own serial driver is built **without** `-d`, so that driver is the single owner of the serial pins (PIN-1) | M · TREE · `src/DEMO/README.md` |
| **DBG-16** | **Runtime debug controls do not reduce the compiled record count.** `DEBUG_COGS` and `debug IF()`/`IFNOT()` still compile a record and only suppress output at run time — so reaching for them when you are against DBG-4's 255-record limit silently does nothing for that problem | Only **compile-time** mechanisms reduce records: dropping `-d`, `DEBUG_DISABLE`, or `DEBUG_MASK` with `debug[N]()` | D · P2 · `DOCs/procedures/Debug-Strategy-Guide.md` |
| **DBG-17** | An object compiled with **`DEBUG_DISABLE = 1`** — which driver objects commonly are — **cannot report through `debug()` at all**: the calls are compiled out entirely, so a reporter added inside it silently produces nothing and reads as a logic bug | Pass a diagnostic value back **through the existing mailbox**, not through `debug()`, from any object built that way | D · P2·TREE · `DOCs/procedures/WORKER-COG-STACK-CHECK-GUIDE.md` |
| **DBG-18** | ⚠ **Not a hazard — an attribution trap.** There is **no per-instruction debug overhead**. The interrupt fires on events (`COGINIT`, a `BRK` from a `debug()`), not continuously | A timing difference between a `-d` and a non-`-d` build comes from **code size and layout** (TIM-5), not from an always-running ISR. Do not attribute it to the ISR | D·M · P2 · AN §12 |

---

## B · Pins and smart pins — `PIN`

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **PIN-1** | **`DIR` and `OUT` are ORed across all eight cogs.** The channel is all-to-all, needs **no opt-in**, and gives the receiver **no way to learn which cog did it**. A cog that sets `DIR` makes the pin an output for everyone, and the owning cog **cannot take it back** | **Exactly one owning cog per pin, and ownership covers the whole resource** — not the subset you think is in play. The earlier form of this rule said *"the SD bus"*, and that narrower scope is how the eight-day mount regression got in | D·M · P2 · AN §1, §17 |
| **PIN-2** | **A pin field of `-1` is 32 pins.** The field is base in [5:0] plus an additional-pin count in [10:6], wrapping within a 32-pin port — so `-1` is base 63 plus 31 more: **P32..P63**. `-1` is also the usual *"no pin"* sentinel, which is what makes it easy to hit | Never let a sentinel reach a pin field; validate first. What it cost: `pinlow(-1)` from cog 0 drove all of port B low — the SD socket's MISO, the debug pins and the LEDs — toggling every 250 ms, for eight days | D·M · P2 · AN §17, §28 |
| **PIN-3** | An observer that needs a channel the subject cannot silence **reaches for a pin**, and that makes it a second writer on the subject's I/O. ⭐ The tell is the question that gets asked: *which* pin — never *whether* a second cog should drive one at all | Get the channel from the subject's **owner** (a getter, a driver-side instrument) or from **outside the chip**. Never from a spare pin | taught·M · P2 · AN §17 |
| **PIN-4** | Two legitimate ways to watch a bus pin **without owning it**: **landing pads** (mirror wires onto spare pins the capture cog alone owns) and **nearest neighbour** (a smart pin whose A input is routed from a bus pin, the bus pin never configured or driven) | A smart pin's input selector reaches only **−3..+3**, so a neighbour observer must sit within ±3 of its subject | M·D · P2 · AN §17, §19 |
| **PIN-5** | ⛔ **On a pin running a smart-pin mode, `IN` (and `TESTP`) returns the smart pin's event FLAG, not the pin's level.** For `P_TRANSITION` the flag means *"Y transitions complete"* | Never read `IN` as a level on a smart pin. What it cost: about **twenty bench sessions** built an edge census, a CS profile, a rate ladder and a concurrency test, all *"watching SCK"* — every one a true measurement of the wrong thing. The fact sat in a comment in this project's own driver, eight months earlier | D·M · P2 · AN §18, §30 |
| **PIN-6** | In `P_SYNC_RX`, `IN` rises when the configured number of **clock (B-input) edges** has arrived; the data line is only sampled. So **a receive that never reports a byte cannot be blamed on the remote device** — a card that is not ready leaves MISO idle and `IN` still rises on schedule | Use it as an exoneration: if the receive flag fired, the fault is on the P2's receive side. This is what localized the mount regression | D · P2 · AN §18 |
| **PIN-7** | `P_HIGH_15K` is a **drive characteristic, not a pull-up**. Read as *"15 kΩ pull-up"* it looks like the right choice for an SPI line | Use `P_HIGH_FAST` for actively driven SPI lines and digital outputs | M · P2 · AN §20 |

---

## C · The streamer — `STR`

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **STR-1** | The streamer's capture reads **`{INB, INA}`**, so capturing a pin that runs a smart-pin mode records **ready-pulses, not traffic** — **SILENT**, with the buffer filling at exactly the expected rate | Disable the smart pin for the burst (this driver disables MISO before every streamer read) or capture a non-smart neighbour (PIN-4). ⛔ A pin whose smart pin **cannot** be disabled — SCK running `P_TRANSITION` to make the clock — cannot be captured directly at all | D·M · P2 · AN §19 |
| **STR-2** | **Neighbour capture is documented but unmeasured** — neither this project nor P2KB has measured a routed non-smart neighbour against a **busy** smart pin on silicon | Treat it as unproven. Measure it with a positive control in the same buffer before building on it | D·open · P2 · AN §19, §31 |
| **STR-3** | A streamer count of **`$FFFF` does not terminate** — it selects continuous streaming. A chunk loop sized to the documented bound `longs * 32 < 65536` admits 65,535 and collapsed a seven-chunk chain into one chunk of 32,771 samples | Use **`$FFFE`** as the terminating maximum | M · P2 · AN §19 |
| **STR-4** | A **count overflowing its field corrupts the pin base**: 131,072 spilled into the pin-base bits, producing base 57 and a count of 0. Nothing transferred and **`WAITXFI` never returned** | Range-check the count before composing the word | M · P2 · AN §19 |
| **STR-5** | **Mode constants occupy bits inside the pin-base field** — `X_8P_4DAC2_WFBYTE = $E006_0000` sets bits 17 and 18 — so adding a base with `+` can **silently move the base** | Combine with `\|`, never `+`, and check the resulting field | M · P2 · AN §19 |
| **STR-6** | **The hub FIFO and hub execution are mutually exclusive.** A capture that armed the streamer and then returned to Spin2 — which executes from hub — **tore down its own `WRFAST`** | Keep the armed window in PASM; do not return to Spin2 inside it | D · P2 · AN §19 |
| **STR-7** | To make streamer **output** visible on a pin you must issue **`DRVL` on that pin immediately before `XINIT`**. The streamer's word is ANDed with `DIR` and ORed with `OUT`, and only `DRVL` sets both in one instruction — `OUTL` leaves `DIR` alone, `FLTL` leaves the pin undriven. While an output smart-pin mode runs, the pin ignores `OUT` entirely, so a **stale high `OUT` bit goes unnoticed until the streamer takes over** | `DRVL` immediately before `XINIT`, every time. ⚠ **Not measured on silicon here** — the mechanism is Stephen's and P2KB agrees with it (EF-062: 4 of 8 with `DIR` low, 8 of 8 with `DIRH`), but this tree carries it as a candidate | taught·D · P2 · AN §19, memory `reference_streamer_pin_needs_drvl` |
| **STR-8** | The streamer writes at **sysclk rate with no bounds check of any kind** — it stops when its count runs out and not one instruction sooner | Sentinel bytes **after** every buffer the streamer writes: they are the only thing that will ever tell you it ran long. Guard sizes differ by purpose here — 64 bytes on the 224 KB capture target, 16 on regression-test buffers | M · P2 · AN §19, DT §4.3 |
| **STR-9** | Any change to the streamer's **`xfrq` (NCO) arithmetic must touch every call site.** This driver has four; fixing the two in front of you leaves a driver that works until it doesn't | Sweep all four call sites in the same change | M · TREE · AN §19 |
| **STR-10** | **SCK clocks every sync-serial smart pin whose B-input it drives — including the one NOT in the streamer burst.** During a read burst MOSI's `P_SYNC_TX` counts every edge; during a write burst MISO's `P_SYNC_RX` does. A burst whose SCK count is not a multiple of 8 cycles leaves that shifter mid-word, and **every later byte through it is misframed** until something resets the pin — read as a run of impossible R1s (`$0F`, `$4F`, `$F0`) that a remount alone cured | Take the other data pin out of smart-pin mode for the burst too (MOSI held high, MISO floating), and **reset** it afterwards — `pinfloat` then `WRPIN`/`WXPIN`/`pinh`, on every exit path. Re-arming with `WXPIN`/`WYPIN` or `AKPIN`/`DIRH` is not a reset | M (read side, MOSI) · I (write side, MISO) · P2 · `DOCs/Analysis/POST-FAULT-CARD-STATE-2026-10-03.md` §7-§8 |

---

## D · Toolchain, flags and conditional compilation — `TCH`

*"Compilation successful"* means only that the compiler did not object. **None of TCH-1 … TCH-8
produces an error message.**

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **TCH-1** | **SILENT:** three build arms once produced a **byte-identical binary**, all three reporting *"Compilation successful"*, with the feature under test compiled out of all three | **Compare binary md5s across arms BEFORE any run.** Two arms differing only in a `-D` flag **must** have different md5s; if they match, either the flag never reached the compiler or it guards nothing on the path you believe. ⚠ Nothing in `tools/` does this — it is a hand discipline | M · P2·TREE · DT §1.2 |
| **TCH-2** | **Flag names lie about implications.** `-D EXPORT_ARM` compiles the exporter and **never calls it**: `EXPORT_ARM` guards the definition while `EXPORT_CAP` and `CERT_EXPORT` guard the call sites and each `#define EXPORT_ARM` themselves. Three different states, one silence — and a bare build compiles the whole path out | Read the implication graph, not the names, before choosing an arm; then TCH-1 | M · TREE · DT §3.2 |
| **TCH-3** | **SILENT:** code inserted inside a conditional that is off is present in the file and absent from the binary | Map the `#ifdef`/`#endif` stack from the top of the file and establish what is open at your insertion point. Two gates here already implement the parser — `tools/check_gate_tiers.sh:166-184`, `tools/check_instrumentation.sh:60-91` | M · TREE · DT §3.1 |
| **TCH-4** | **`#pragma exportdef X` is invisible to `#ifdef X` in the file that declares it** — it propagates downward to child objects only, while `-D X` is visible everywhere including the top file | ⭐ The asymmetry decides what a gate may be asked: *"prove this flag is ABSENT"* is answerable; *"prove it is PRESENT"* is not. Never write a check the second way | D · P2 · DT §3.3 |
| **TCH-5** | A plain `#define` is **file-local**, so an object's own implication rules are invisible to its consumers — a driver that turns `INSTRUMENT` into `DEBUG` internally still reads as *"no `DEBUG`"* from outside | Ask the object which features it compiled; never infer a feature set from the consumer's flags | D · P2 · AN §22 |
| **TCH-6** | ⛔ **pnut-ts up to v1.55.5 folds constant `>` and `>=` as UNSIGNED when an operand is negative** — `-1 >= 0` folds TRUE, `1 > -1` folds FALSE. **SILENT: the guard compiles to the opposite of what it says.** This single defect produced eight days of *"the mount is broken"* | ✅ **Fixed in v1.55.8, certified 2026-09-19** — 1,470 of 1,470 checks across CON, DAT and method bodies, and the same harness reproduces exactly 12 failures per context on v1.55.5. **On any compiler older than v1.55.8, never guard on a constant `>`/`>=` that can be negative. On every new compiler version run `tools/cert_const_fold.py` against it AND against v1.55.5** — a compiler fix is a claim until the old compiler still fails the table | M · P2 · `DOCs/Analysis/PNUT-TS-CONSTANT-FOLD-GT-2026-09-12.md`, AN §22 |
| **TCH-7** | **Object images are de-duplicated by compiled-image content**, so identical images share one image and one `DAT`. An override applied to one declaration and not its sibling **forks an independent `DAT`** — two regions, two cog ids, **no diagnostic**. And `VAR` **always** forks per instance, so a `--map` audit that counts images cannot see a split `VAR` ledger at all | For an object intended as a singleton, **every instantiation must resolve to exactly the same effective override set**. Prefer designs where the question cannot arise | D·M · P2 · DT §4.4 |
| **TCH-8** | The **object cache had a staleness bug before v1.55.4**: an edit two or more levels down left the levels above cached, so an object reached by two paths could become two unmerged copies — for a `DAT` singleton, a separate lock, separate state and separate cog, with nothing reported | Stay at v1.55.4 or later; on an older compiler, force a clean build after any deep edit | D · P2 · AN §22 |
| **TCH-9** | **Inline PASM reaches only a method's first 16 longs** (parameters, result and locals, in declaration order). Adding a local can push PASM-touched variables out of reach, and the error — *"Local variable must be LONG and within first 16 longs"* — names the **method**, not the local you just added | Declare PASM-touched variables **first**, and comment that the order is load-bearing | D · P2 · DT §4.5 |
| **TCH-10** | **Inline PASM gets 5 of the 8 hardware stack levels** — the interpreter holds three across the block. An undocumented deep push becomes reachable at 6, not 9, the moment code goes inline | Budget 5. ⚠ Inline PASM touching `PTRA` is **not** a corruption hazard (the interpreter saves and restores `PTRA` and `PB`); the real reason `$120..$1D7` is off-limits is that its saved copies live there | D · P2 · RS §6 |
| **TCH-11** | **`_STACK` and `_FREE` are inert in Spin2** — the program compiles byte-identically with or without them. A P1 migrant reaching for them is silently ignored, and **cog 0's stack cannot be sized, bounded or guarded** | Move deep work into a `cogspin` cog whose stack buffer you own | D + md5-verified · P2 · AN §22, RS §5 |
| **TCH-12** | **`cogspin(-1, …)` is not `NEWCOG`.** `-1` reaches `COGINIT` as `D[5:0] = %111111`, which means *"if an even/odd cog **pair** is free, start them"* — two cogs, running the same method, **sharing one stack buffer** | Use `NEWCOG`. Every launch site in this tree does | D · P2 · RS §4 |
| **TCH-13** | **P1 operators that mean something else in Spin2.** `\|\|` is logical OR, **not** absolute value — it compiles cleanly between two non-zero values and yields `-1` (use `ABS`). `=>` and `=<` do **not** compile at all, and the error points at syntax rather than the operator. `<#` is limit-**maximum**, `#>` limit-minimum | Grep a P1 port for `\|\|`, `=>` and `=<` before trusting it. `=>`/`=<` appear in published P2 example code | M·D · P2 · DT §7.2, AN §22 |
| **TCH-14** | **Two identifier traps.** `PA`/`PB` are cog registers and identifiers are case-insensitive, so a parameter named `pA` fails with *"Expected a unique parameter name."* And an apostrophe inside a Spin2 string was recorded as starting a comment, so `BYTE "driver's word ", 0` **loses its terminator** | Avoid `pa`/`pb` in any case as identifiers; avoid apostrophes inside string literals | M · P2 · AN §22 |
| **TCH-15** | `#error` stops the build **from v1.55.2 on**, and fires only from taken branches. On earlier compilers a bad flag combination failed with an unrelated message about 2,400 lines away | Guards written as `#error` are live on v1.55.2+; do not expect them to fire on older compilers, and verify one actually stops the build on the exact toolchain in use. This tree enforces *"`SD_INCLUDE_SPEED` requires `SD_INCLUDE_REGISTERS`"* that way | D·M · P2 · AN §22, memory `reference_pnut_ts_preprocessor_gotchas` |
| **TCH-16** | A script shared by two host OSes can **report an error, change nothing, and let the build proceed**: `sed -i -E` works on Linux, while macOS `-i` takes a mandatory suffix that swallows `-E` | Assert the **effect** (the file changed), never the precondition (INS-12) | M · TREE · AN §22, §26 |
| **TCH-17** | A **negative limb driven by a hand edit** can be forgotten, does not appear in the run header, and leaves the tree dirty. And a **compile-time** fault limb proves only the start-up gate | Fire negative limbs from **build flags**, and fire a runtime watch's fault **mid-run** at a chosen record — `diagnostic-tests/SD_transport_soak.spin2:234-241` is the model. ⚠ The limbs are not all in one file: `TX_NEG_ALPHA`/`TX_NEG_STALE` at `SD_transport_soak.spin2:68-69`, `B64_NEG_RUNTIME` at `SD_bus_capture.spin2:6547` | M · TREE · DT §3.4 |

| **TCH-18** | ⛔ **TIER INVERSION — a field READ at a shippable tier whose only WRITE site is gated deeper.** `SD_INCLUDE_DEBUG` implies `SD_INCLUDE_HEALTH` and **not the reverse**, so a getter gated at `HEALTH` whose backing field is written only under `DEBUG` compiles perfectly in a `HEALTH`-only build with **every writer gone**. ⭐ **And the zero it then returns is not an obvious null — it is a plausible reading**: *"0 timeouts"*, *"not yet determined"*, *"MISO high, no response"*. Four programs here build `HEALTH` without `DEBUG` and **three of them ship** | A field's write sites are gated **at or below the tier of its lowest-tier reader** — unless the write's enclosing method is itself gated above that reader. Run `tools/check_gate_tiers.sh` | M · P2·TREE · `tools/check_gate_tiers.sh` header |
| **TCH-19** | **A section marker can disagree with the `#ifdef` that actually encloses the code**, and nothing catches it while no consumer builds that combination alone: a block marked `[SD_INCLUDE_TEST_HOOKS]` compiled **none** of its fault-injection code in a `TEST_HOOKS`-only build, because every consumer exporting it also exported the broader flag | The enclosing `#ifdef` is the truth and the marker is a comment. **Classify a method by what it does, never by which block it sits in** — and build the flag combinations no consumer currently builds | M · P2·TREE · `DOCs/CONDITIONAL-COMPILATION-GUIDE.md` |
| **TCH-20** | **A tool that parses a compiler-generated artifact reports false-clean when the format moves.** pnut-ts v1.55.8 changed the `.map` substantially — a new `MEMORY LAYOUT` Images table, `OBJECT TREE` replacing `OBJECT HIERARCHY` — and also now **rejects unknown options** and `-D SYM=value`, and errors on `#if`/`#elseif` | Any such parser must **refuse (non-zero exit) on an unrecognized format** rather than report zero findings, and be re-verified against every new toolchain version. `tools/check_single_driver.sh` was rewritten for exactly this and now self-tests every run | M · P2 · memory `reference_pnut_ts_preprocessor_gotchas` |

---

## E · Memory, stacks and guards — `MEM`

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **MEM-1** | There is **no memory protection**. Every address is physical, nothing traps, and a wrong address **silently rewrites whatever is actually there** | Every mechanism in this section exists to *notice* that, because the hardware will not tell you | D · P2 · DT §4 |
| **MEM-2** | ⛔ **A Spin2 stack grows FORWARD, toward higher addresses**, so a guard placed *before* the stack can never be reached by it. This tree had the guard on the wrong side **for months**, and every failing log read `guard=intact` — which only ever meant *the streamer stayed inside its buffer* | Guard **past the end** of the stack. A true reading of the wrong thing is the most expensive kind | M · P2 · DT §4.1 |
| **MEM-3** | **Scan direction decides what you get.** Scanning **up** from the base stops at the first untouched long, so any hole — a frame that reserves space it does not fully write — makes it **under-report the high-water mark, silently, as a plausible number** | Scan **downward** from the top for a high-water mark. Even that is a floor if the cog ever wrote the fill value as data, which is why the correct report reads *"used"*, not *"high water"* | M · P2 · DT §4.2 |
| **MEM-4** | **A floor printed as a value is worse than no reading.** A scan that finds no sentinel has two indistinguishable causes: the stack overflowed, or the prepare step never ran and the buffer holds zeros | Report **margin**, not yes/no — *"68 longs of headroom"*, never *"intact"* — and print a saturated watermark as **`SATURATED at N (a floor, not a peak)`** | M · TREE · DT §4.1 |
| **MEM-5** | **Two detectors sharing one address** silently disable each other: a byte-fill guard and a stack guard demanded different values at the same address, only the last writer won, and the check became **stuck-at-FAIL** | Put a spacer long between detectors. Recorded at `src/isp_stack_check.spin2:44-50` | M · TREE · DT §4.1 |
| **MEM-6** | **Cog 0's stack is unbounded and unmeasurable**, and **no Spin2 stack is checked against any limit anywhere in the interpreter** — the interpreter's own source carries an unimplemented TODO to track it | Move deep work off cog 0 (TCH-11). A call frame is exactly **6 longs** plus the method's locals, and one method may declare up to 64 KB of locals | D · P2 · RS §5, AN §24 |
| **MEM-7** | **An undersized cog stack silently corrupts adjacent hub RAM rather than crashing** — there is no stack protection, so the damage surfaces later, elsewhere, looking unrelated. And **depth drifts as code grows**: the worker's measured depth grew **8–13 longs** over one campaign. ⚠ Two measurements, both real, at different dates: the stack-check guide records a peak of **113 longs, sized to 160**; a later campaign measured **166 of 192** on the deepest suite, past this project's own headroom rule | Size from a **measured** high-water mark plus 25–30 % headroom, never from a guess, and re-measure after any growth — do not carry a depth measurement forward across a campaign | M · P2·TREE · AN §24, `DOCs/procedures/WORKER-COG-STACK-CHECK-GUIDE.md` |
| **MEM-8** | **A stray hub write is a wrong address, not an overflow.** One arm corrupted exactly one entry of one table (`txHexDigits[13]`) among string constants that nothing in the program writes; no inter-cog channel writes another cog's hub data, so the writer is a cog legitimately writing hub — to the wrong place. ⚠ **A large `DAT` buffer chooses the victim; it is not the writer** — the same buffer alone ran 50,000 records clean | When a table entry is damaged, look for wrong-address arithmetic, not for a neighbour overflowing. Two-alphabet encoding (INS-4) is what names the entry | M·I · P2 · AN §25 |
| **MEM-9** | **How you park a cog changes what you can still observe.** `cogstop(cogid())` changes three things at once (pins undriven, locks freed, cog reusable) and needs `waitx #20` first if the cog used `WRFAST`. An empty `repeat` leaves the interpreter running | Park with **`org / jmp #$ / end`** — it freezes the stack and `PTRA` at a known value. ⛔ **Never park with `REP`**: a `REP` block is shielded even from the debug interrupt, which makes the cog **invisible to the debugger**. ⚠ A parked cog 0 cannot emit `DEBUG()` | D · P2 · RS §6 |

---

## F · Locks — `LCK`

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **LCK-1** | ⛔ **A lock held by a cog reads FREE immediately after that cog is stopped** — measured 3/3: `LOCKCHK` returned `$8000_0002` (held by cog 2) before the stop and `$0000_0002` (free) after. **P2KB's `COGSTOP` page states the opposite:** *"Locks owned by cog are NOT released"* | Write code that is **correct under both readings** — it costs one line. Never design a recovery path that depends on the lock surviving the stop, and never one that depends on the stop releasing it | M **vs** D · P2 · DT §7.1, `DOCs/Reference/P2-LOCK-SEMANTICS.md` |
| **LCK-2** | The mechanism is not a release at all: the clear condition ORs *released by owner* **or** *owner cog inactive* **or** *unallocated*, so the ownership condition **stops holding continuously, in hardware, for any cause that drops the owner's enable** — `COGSTOP` is only the one that was tested | Treat *"the owner cog stopped for any reason"* as freeing the lock's state | D (hub RTL study, 2026-09-08) · P2 · `P2-LOCK-SEMANTICS.md` |
| **LCK-3** | ⭐ **State and allocation are different things.** Only `LOCKNEW`/`LOCKRET` change **allocation**. So **stopping a cog frees the lock and leaks the lock number** — sixteen leaks and `LOCKNEW` returns nothing, ever, and **the failure appears far from its cause**, at the seventeenth `LOCKNEW`, in unrelated code | Always `LOCKRET` a lock you `LOCKNEW`ed, on **every** error and shutdown path. Nothing else reclaims the number | D·M · P2 · DT §7.1 |
| **LCK-4** | **The owner field is stale for a free lock** — it is not updated when the state falls away. Our own 3/3 capture already showed it (owner still 2 after the lock went free) and nobody read it at the time | Do not trust the owner field of a free lock. `LOCKREL` with `WC` is documented to return *"the last owner (if released)"* | M·D · P2 · DT §7.1 |
| **LCK-5** | `if lock <> -1 : locktry(lock)` turns **lock exhaustion into serialization quietly switched off** | Treat `LOCKNEW` returning `-1` as a **hard error**, and never allocate in a method that can run twice without checking the existing handle | taught · P2 · AN §23 |
| **LCK-6** | Under `-d` there is one fewer lock than you counted (DBG-10) | Check for `-1`; the shortfall only shows in debug builds | D · P2 · RS §3 |
| **LCK-7** | **An async operation holds the SD bus lock until you collect it.** `startReadHandle()`/`startWriteHandle()` keep the lock until `getResult()` or `cancelAsync()` — so a caller that starts one and never retrieves it **blocks every other cog's SD access indefinitely, with no timeout and no error** | Call `getResult()` or `cancelAsync()` after every start, **on every path** including early returns and error exits | D · TREE·P2 · `DOCs/CONDITIONAL-COMPILATION-GUIDE.md` §`SD_INCLUDE_ASYNC` |

---

## G · Time, clocks, phase and layout — `TIM`

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **TIM-1** | **`waitms()` silently returns instantly past about 6.1 s at 350 MHz** — no error, no clamp, no partial wait. The documented limit is `$8000_0000` clocks, which is 6.14 s at 350 MHz; what exceeding it does is undocumented | Loop on `getms()` against a deadline and wait in slices of at most one second (worked implementation: `DT §7.2`); `getms()` itself wraps at 49.7 days. The mechanism is 32-bit overflow in `WAITX((CLKFREQ/1000)*ms - 1)`, and what it cost here was a bench session: **`waitms(45_000)` returned in ~250 ms** | M·D · P2 · DT §7.2 |
| **TIM-2** | **A delay measured at one sysclk does not scale by clock ratio.** A sysclk-constant model predicted 9.00 at 200 MHz; the measured value was 6.25, and a nanosecond-constant model fits about 4× better | Re-measure at each clock. Never carry a tick count across clock frequencies | M · P2 · AN §21 |
| **TIM-3** | **Some effects exist only at the top clock.** A timing step present at 350 MHz was absent or inverted at 300, 250 and 200 MHz | A fix validated only at a lower clock proves nothing about 350 MHz | M · P2 · AN §21 |
| **TIM-4** | ⛔ **Phase between a smart-pin clock and the streamer is a sawtooth, and one phase loses with SILENT whole-sector write corruption** — no error and no status bit. SCK starts on the next half-period boundary after `WYPIN` while the streamer's start moves continuously, so only `hp` phases exist (`hp` = SCK half-period in sysclks). Five measured rungs fit `pad ≡ −6 (mod hp)` | A pad chosen at one `hp` does **not** carry to another — the shipped default of 4 was maximally safe at `hp = 7` and landed exactly on the cliff at `hp = 5`. ⚠ **This is a fit to five points, not a law**: `hp = 2` and 3 are untested, and whether the quantity is sysclks or nanoseconds is unknown (TIM-2) | M · TREE·P2 · AN §21 |
| **TIM-5** | ⛔ **Code layout can decide whether a driver works.** A write-path `RDFAST` landing inside the SCK phase window produced failures that moved with the **position of unrelated code** — **42 bytes of never-executed code changed which suites passed** | If adding dead code moves your results, stop looking at the code you added. Certified by seven layout perturbations and a 574/574 green run after the fix | M · TREE · AN §21 |
| **TIM-6** | A wiring or socket delay **published in ticks** is wrong at any other clock: carried from 350 MHz to a 200 MHz design, *"one tick"* is off by a factor of 1.75 | Publish such figures in **nanoseconds**, never in ticks | M · P2 · `DOCs/Research/SD-SOCKET-TIMING-CASE-STUDY.md:100` |

| **TIM-7** | ⛔ **The read path's alignment band is a SINGLE window; the write path's is PERIODIC with period `hp`.** The read sweep spans more than a full bit period at every frequency measured and no second band appears — offsets −3 and +11, exactly one bit period apart at `hp = 7`, behave **oppositely** | **Never reason about read- and write-path alignment interchangeably**, and never carry one path's pad or period onto the other. Sweep the write pad across a full `hp` period at each target frequency | M · P2·TREE · `DOCs/Research/SD-SOCKET-TIMING-CASE-STUDY.md` §3.6, §4.1 |
| **TIM-8** | **A sysclk ladder built from convenient frequencies measures the same thing twice.** Two clocks whose tick grids coincide at a small integer ratio — 175/350 (grids nest completely), 200/300 (first coincidence at 10 ns), 280/350 (14.3 ns) — carry redundant information while **looking like independent coverage** | Select frequencies so that, with the ratio `p/q` in lowest terms, `p/f_i ≥ 20 ns` for **every pair** | M · P2 · `DOCs/Research/SD-SOCKET-TIMING-CASE-STUDY.md` §5.5 |

---

## H · Reading output, and silence — `OUT`

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **OUT-1** | ⛔ **Silence is not death.** The chip that read as hung was emitting **one character every 98.158–98.175 s**. Every cog's debug output stopped at the same moment, including a cog that made no driver calls | **Every *"hung"* or *"dead"* verdict inferred from silence is unsafe** — this campaign had to re-read several. ⚠ No mechanism is established, and *"chip-wide"* is **not** established: every observer reported through `debug()` | M·open · TREE · AN §15 |
| **OUT-2** | A power cycle looks like preparation and is not: four back-to-back runs with no cycles all completed and were trustworthy; one hang then broke the next two runs | **Cycle after a failure, not before every run.** That also keeps samples independent | M · TREE · AN §15 |
| **OUT-3** | **A runaway numeric field** prints endless `0_000_000_…` groups. The computed value was never wrong — `freeSpace()` returned the same correct `122_134_336` in a runaway run and a clean one | ⭐ **A letter inside a decimal run is the signature**: the emitter has lost record framing and is printing memory, which no arithmetic bug does | M · TREE · AN §13 |
| **OUT-4** | **A single printed value can be wrong.** After a failed init, one line printed `status=0` and the next line, printing the same variable, printed `status 7` | **Any value that decides a verdict is printed twice, from separate lines, and read only if the two agree** | M · TREE · AN §13 |
| **OUT-5** | **The final line is lost without a drain** — that cost an audit its entire `STATUS:` line, the one line the run existed to produce | Wait before emitting the end marker | M · TREE · AN §13 |
| **OUT-6** | **The end marker misleads in both directions.** A present `END_SESSION` does not mean the run passed — requiring it would have false-failed **18 of 51** historical logs — and a suite can pass every assertion yet never reach it because a runaway display is still emitting, which scores naively as *"0 pass, 0 fail"* | Score the assertions, not the marker; and read the tail of the transcript | M · TREE · AN §13 |
| **OUT-7** | **The log is not the wire.** 681 lone `$E9` bytes on the wire became **681 three-byte `EF BF BD` sequences** (U+FFFD) in the log file, one for one. A trailer line lost exactly **5 bytes** from its tail in 2 of 3 runs while the wire carried it complete each time | Split the chain with a USB-level dump — `pnut-term-ts -u`, wired through `tools/run_test.sh`. A byte missing there was never sent; a byte present there and missing from the log puts the fault above the link | M · TREE·P2 · AN §14, DT §6.1 |
| **OUT-8** | **A single NUL makes a log read as empty** to BSD `grep` on macOS while Linux reads it fine | Run `file` on a transcript before believing it is empty. And never let a harness drop non-text bytes silently: substitute a visible character 1:1, keep byte offsets, and print the count | M · P2 · AN §13 |
| **OUT-9** | **Grepping for the marker confirms what you already suspect and can find nothing else.** A display defect that emitted minutes of runaway digits was visible only in the tail of the transcript | Read the whole artifact | taught · TREE · AN §3 |
| **OUT-10** | Silence is measurable, not merely absent: if **no end marker reached the wire**, the loop never exited — which eliminates in one step every explanation where a corrupted loop variable ended it early | Have the silent cog bump a hub counter once per record and a second running cog watch it: counter stops → that cog halted · both stop → chip-wide · counter advances with nothing on the wire → output is being dropped. This adds no timing in the measured path | M·I · P2 · AN §16 |

---

## I · Instruments and gates — `INS`

An instrument that fails silently produces confident wrong measurements, which is worse than none.

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **INS-1** | A self-test **that prints only on failure** is indistinguishable from one that never ran. And values you computed yourself only prove the code agrees with itself | Self-test against **published** vectors and print PASS or FAIL **every time**: CRC-16/CCITT-FALSE of `123456789` = `$29B1`, CRC-32/ISO-HDLC = `$CBF43926` | TREE · DT §5.1 |
| **INS-2** | **Every integrity field is blind to something**: a per-line CRC cannot see truncation · counts plus a whole-stream digest cannot see duplicates · a sequence number cannot see in-record corruption · **a CRC over raw bytes cannot see a corrupted encoding table**, because the damage happens after the CRC and the CRC never reads the emitted characters | Carry enough fields to cover each other, and know which blind spot each one leaves | TREE · DT §5.2 |
| **INS-3** | Without content bound to identity, **a stale record is a perfectly valid record** and nothing can tell | Bind the sequence number **into** the checksum, and derive each payload **from** the sequence by a stateless rule the host recomputes. A stale record then contradicts itself | TREE · DT §5.3 |
| **INS-4** | *"Link fault or memory fault?"* normally costs a second run, a different vehicle and an argument | **Encode the same bytes twice, in two alphabets** (base64 and hex, one record): a wire fault damages both, a table fault exactly one. This is what named `txHexDigits[13]` | TREE · DT §5.4 |
| **INS-5** | ⛔ **A detector must not be steerable by the thing it inspects.** An unanchored census matched a tag merely *named in prose*, silently fell from **139 items to 2**, and reported *"clear"* | Anchor markers to **structure** — a heading, column 1, a declaration — never to prose. **And a discovery failure must never render as a zero**: *"found 0 problems"* and *"found nothing to look at"* are opposite results | TREE · DT §5.5 |
| **INS-6** | **A gate with no live control is not a gate.** A finder that never finds and an input that genuinely contains nothing print the same refusal; a finder that accepts everything passes every positive test there is | Run the control **live, on every invocation**, in both directions. Model: `tools/check_plan_progress.sh:64-76`. ⚠ Measured 2026-09-08: **2 of 20** `tools/check_*.sh` carry one, 18 do not — and no gate runs anywhere automatically (`.git/hooks/` has 0 non-sample hooks; `release.yml` references 0 `check_*` scripts) | TREE · DT §5.6 |
| **INS-7** | ⛔ **A gate can print red and return success.** `check_doc_counts.sh` printed two DRIFT lines with **zero `exit 1` sites**, and it fooled the audit's own gate sweep, which read exit codes exactly as the discipline prescribes | A gate states the claim it is **entitled** to make from what it measured; its exit code means that claim; partial scope is declared; where it cannot support the conclusion its name invites, it reports the measurement and **refuses the conclusion** | TREE · DT §5.6 |
| **INS-8** | **A timeout below the subject's real runtime manufactures the failure you are hunting** | Derive timeouts from measured clean durations. The reverse is a tool: one suite suspected of a false timeout was given 300 s, still never finished, and the generous cap killed the hypothesis | TREE · AN §26 |
| **INS-9** | **A uniform reference pattern hides a one-bit shift** — an instrument is only as sensitive as its reference content. One capture reported an empty sector correctly for twelve sessions while the card's own answer sat unread in a buffer | **Suspect the reference before the hardware** | M · TREE · AN §26 |
| **INS-10** | **A counter that returns zero cannot tell *"no signal"* from *"cannot see"*** | Run it against a positive control it **must** count, in the same run | M · TREE · AN §30 |
| **INS-11** | **A pass in isolation is not a pass.** One suite hung in a sweep and then passed alone and in the next sweep; one **byte-identical** binary passed 25/25 as the first program after a power cycle and went silent as the fifth program in another sequence | Record *"clean standalone, unresolved in sweep"* — never *"fixed"* | M · TREE · AN §26 |
| **INS-12** | **Assert the effect, not the precondition.** A script meant to pad a driver to a target size checked that its anchor line existed; the substitution then failed, it printed an error, changed nothing, and built and ran anyway — producing a clean 36/0 that was the same measurement taken twice | After an edit, verify **that the file changed** | M · TREE · AN §26 |
| **INS-13** | **An instrument built at the fault site shares every failure mode with its subject** | Isolate: the transport soak vehicle uses **no card, no streamer, no driver and no capture buffer**, which turned a four-component 17–25 % fault into a 90-second cardless run that failed 6 of 6 | taught·M · TREE · AN §7 |

| **INS-14** | ⛔ **An instrument that has never reported a failure is not yet known to be capable of reporting one, so its green results are not yet evidence.** One probe ran roughly **336 write cells across four cards of two families** and produced zero `WRITE_ERR`, zero `READBACK_ERR`, zero `DATA_MISMATCH` and zero wedges — every defined failure mode unreached | Run at least one cell **known to fail** and confirm the instrument reports it. Only then does a green grid count as evidence | M · P2 · `DOCs/Research/SD-CARD-WEDGE-CASE-STUDY.md` §5.1, §7.2 |
| **INS-15** | **A getter nothing calls can neither be satisfied nor violated by any run**, yet it returns a plausible healthy value. `getRxTimeoutCount()` was minted and named as an acceptance criterion **with zero callers in the tree** | Before naming a getter as an acceptance criterion, verify something actually calls it (`tools/check_getter_reachability.sh`). An unread getter is not automatically a defect, but it must never anchor a pass/fail judgment | M · TREE · `tools/check_getter_reachability.sh` header |

---

## J · The harness and bench runs — `HRN`

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **HRN-1** | ⛔ **`run_test.sh` `rc=2` does NOT mean your change broke the build.** A compile failure exits `1`, long before that branch is reachable. `rc=2` means *"compile succeeded, the run produced no evidence it completed"* — the normal container-side result with **no P2 attached**. `rc=4` means the terminal exited non-zero: an anomaly, **not** a download failure | Read `rc` against the table, not by intuition: `0` pass · `1` compile failure · `2` compiled, no completion · `3` timeout · `4` terminal anomaly | TREE · DT §6.2 |
| **HRN-2** | A timeout far above a suite's real duration **buys time for a stall to hide in** | Cap each `-t` near **3×** the suite's known-good duration — a 13-second suite does not get 180 s | TREE · AN §4 |
| **HRN-3** | ⛔ **A permission prompt during a hardware run stops the board, not just the agent.** One run waited **~63 minutes** on an approval while the card sat idle | Every command in a brief must match the allowlist **as written** — run from `tools/` as `./run_test.sh`, never a `cd` into a path outside the tree. Check a new command's form **before** the first run of a sequence | TREE · AN §4 |
| **HRN-4** | A long run that is stopped part-way **answers nothing** if its order was arbitrary | **One question per run sequence, ≤ ~15–30 minutes of board time**, and order the runs so that stopping at any point still leaves a readable answer. One sequence stopped at pair 8 of 11 still answered, because the seven that mattered ran first | TREE · AN §4 |
| **HRN-5** | A run with no pre-registered readings produces a story instead of a result | **Write down what each possible result will mean before the run.** If no result would change what you do next, the run has no product and must not be run | taught · TREE · AN §4 |
| **HRN-6** | The container and the bench **share one working tree** — a virtiofs bind mount, not two checkouts. There is **no git barrier between the two sides**: the other one sees a **half-written file the instant it is saved**, gitignored files included | Never reason from *"gitignored, therefore invisible to the other side"* — that inference was made and acted on before being caught. Check custody before editing shared source, and write → commit → only then hand off a run | TREE · memory `project_shared_tree_with_host` |
| **HRN-7** | The two sides can run **different compiler versions**. As of 2026-09-21 the container is on pnut-ts v1.55.8 and the bench is probably older; `tools/check_single_driver.sh` **refuses (exit 2)** on the older `.map` format | Verify the compiler version on the side that will run the gate, before quoting its verdict | TREE · `next_session_start_here` |

| **HRN-8** | ⛔ **A test that asserts a PREDICATE instead of the known VALUE stays green across a real regression.** `readSectorsRaw()` discarded a validated partial count and returned **0** on every failure — defeating a fix made two days earlier — while the test asserting `readCt <> MB_COUNT` stayed green, because 0 also satisfies *"not equal"* | Where a correct implementation produces a **known number, assert that number.** Reserve predicate assertions for genuinely card-dependent quantities, with a comment saying why. Also check **where** a fault-injection hook injects, relative to the real signal path | M · P2·TREE · `DOCs/procedures/REGRESSION-TEST-STYLE-GUIDE.md` |
| **HRN-9** | **A suite that returns early without emitting `END_SESSION` produces a harness timeout instead of a reported failure — and the transcript LOOKS COMPLETE.** All the measurement output is there and correct; only the final system line distinguishes a finished run from a killed one. Bench session 46 lost a full run to a re-indent that carried the marker inside a conditional, and **every rung on the reference card took that branch, so it was 100 % of runs** | Emit `debug("END_SESSION")` on **every** exit path, and keep the last one at method-body indent (4 spaces) — `tools/check_end_session.sh` checks exactly that | M · TREE · `tools/check_end_session.sh` header |
| **HRN-10** | **A worker-cog mailbox diagnostic called after the worker is stopped fails or hangs**, because nothing is polling the mailbox — `reportStackDepth()` returns -1 or hangs after `unmount()`/`stop()` | Call every worker-cog diagnostic **before** `unmount()`/`stop()` (same ordering rule as DBG-14) | D · P2·TREE · `DOCs/procedures/WORKER-COG-STACK-CHECK-GUIDE.md` |

---

## K · Rig discipline — `RIG`

No datasheet contains these, and none can be inferred from code.

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **RIG-1** | A rig fact carried without its provenance becomes a precondition nobody checked | Record **how each fact is known**, as part of the fact: `requested:` · `asserted:` · `verified:` · `assumed:` · `unknown:`. ⛔ `assumed` and `unknown` never satisfy a precondition and are never reported as results. `asserted` and `verified` differ by exactly one failure: a sweep that ran on the wrong card | taught · TREE · AN §8 |
| **RIG-2** | **A pin map in the build is a claim about the wiring, not a measurement of it.** Two sessions printed a correct pin map while the wires were untested | Verify wiring with an instrument, or mark it `asserted` | taught · TREE · AN §8 |
| **RIG-3** | Asking a person for what an instrument could read spends their attention; asking an instrument for what only a person can see wastes a run | **No instrument sees a wire.** Identify a card with an instrument (seconds); a wire, jumper or harness always needs a person | taught · TREE · AN §8 |
| **RIG-4** | With more than one socket, a step that does not name its socket is unrepeatable — and **the socket cannot be inferred from the pins a test happens to use** | Every step names its socket | taught · TREE · AN §8 |
| **RIG-5** | A missing card invites a substitution that invalidates the comparison | **A missing card is a failed precondition.** Stop and ask; never substitute another card | taught · TREE · AN §8 |
| **RIG-6** | **A redirect mid-run steers the next step. It never kills the current run.** A remark during a dense 16-sample sweep was once read as a stop, and six samples already on the board were thrown away | Let the run finish unless the word *abort* (or its equivalent) is used | taught · TREE · AN §8 |
| **RIG-7** | An agent writing *"Stephen asked for this"* about an irreversible act **is not Stephen asking** | Take an irreversible act's permission **from its source**, in that person's own words, recorded | taught · TREE · AN §8 |

---

## L · The card on the other end — `CARD`

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **CARD-1** | ⛔ **Boot-time traffic on shared pins leaves a card mid-transfer, and it then refuses `CMD0` until power is removed.** On the P2 Edge module P58–P61 are shared between the boot flash and the microSD socket, **with the roles exchanged** — the boot ROM drives `P61 = CS, P60 = CK, P59 = DI, P58 = DO` while the driver uses `CS = P60, MOSI = P59, MISO = P58, SCK = P61`. The card sees its own CS toggling at flash clock rate with arbitrary data, at every reset, **before user code runs**. It presents as `E_NO_CARD` (`-8`) on every driver start after the first, and it is **SILENT at the stage that caused it** | **Issue `CMD12` before `CMD0` at card init — unconditionally, every start, every card.** Never gate it on detection, card type or a build switch. A card left mid-read rejects `CMD0` and accepts `CMD12` (legal during read, and **Mandatory** in SPI mode, so it is available on any card) | M · P2·TREE · `DOCs/Research/SD-CARD-WEDGE-CASE-STUDY.md` §4.1, §4.2, §6 |
| **CARD-2** | **SPI mode is one-way.** Once a card enters it via a CS-asserted `CMD0`, only a **full power cycle** returns it to SD mode — no software sequence does | Never write, or expect, an *"exit SPI mode"* cleanup path. No unmount tidy-up can achieve it | D (SD Phys. Layer Simplified v9.10 §7.2.1) · P2·general · memory `reference_sd_spec_in_tree` |
| **CARD-3** | **A counterfeit class exists and is identifiable.** The *"asdfg"* SDSC class (MID `$05`, PRV 2.2) reports no data CRC; a Lerdisk 1 GB and a Cloudisk 2 GB are the same silicon under different labels. They enumerate, mount and read, then depart from the specification where a conformance test does not look | Identify the class first, then expect specification departures rather than reading them as driver defects | M · TREE · AN §27 |
| **CARD-4** | ⛔ **The dummy-CRC card class returns a fixed constant in the data-block CRC position instead of computing one, so the host's read check ALWAYS passes** — a shifted or corrupted payload raises no CRC error and is **invisible to any error-driven mechanism**. Two of the twenty-six cards in this catalog are in that class, both counterfeit SDSC parts | This driver detects it and raises `CW_NO_DATA_CRC` (`cardWarnings() = $04`) — **check that before trusting any CRC-derived reading.** Never build a calibration or health mechanism on CRC error counts alone; reference against a byte-by-byte read compare, and lean harder on CMD13, error-token decode and R1 bits | M · P2 · `DOCs/Research/SD-SOCKET-TIMING-CASE-STUDY.md` §1.2, §3.5 |
| **CARD-5** | ⛔ **In SPI mode a card does not check the CRC the host sends with a WRITE unless `CMD59` has enabled it — and most drivers never send `CMD59`.** With it off the write direction has **no referee**: a corrupted payload is accepted with no error. Measured directly: cards accepted a block whose payload no longer matched the CRC transmitted after it; and on 2026-10-05 the RED Lexar `$3354_9024` **stored** a block sent with an inverted CRC-16 with `CMD59` off (token `$05`) and **refused** it with `CMD59` on (token `$0B`), keeping the old sector content. The spec text names only command CRC bits, so the data half is a measured property, not a read one | **Enable `CMD59` on any card that proves it enforces, and re-send a block refused with `$0B`** — this driver does both from v1.8.0, and leaves checking off on cards that do not prove enforcement, break under it, or fake their read CRC (`CW_NO_DATA_CRC`). On a card left off, readback remains the only write-integrity detector | M·D · P2·general · `SD-SOCKET-TIMING-CASE-STUDY.md` §1.2, §4.4 · `Analysis/GATE1-LEXAR-FAILURES-2026-10-05.md` §5 |
| **CARD-6** | ⛔ **A `$00` or `$FF` returned by a receive that timed out is not data.** `$FF` is exactly what a busy-wait watches for, so an expired receive reads as *"write finished"*; `$00` has bit 7 clear, so an R1 poll accepts it as a clean reply to a command that was never answered | A receive that expires must return a value **outside 0..255** | M · TREE · AN §27 |
| **CARD-7** | Folding a distinct card response into a generic error **discards the evidence that says whether you are still in sync with the card** | Decode every token, response byte and status field — the data-error token's four LSBs, the write data-response token (`010` accepted · `101` CRC error · `110` write error), R1/R2 bits | taught · TREE · `.claude/doctrine-overlay.md` |
| **CARD-8** | **`CSD` `TRAN_SPEED` is a claim, not a ceiling** | Record the SPI rate **actually negotiated** whenever it differs from the claim | M · TREE · AN §27 |
| **CARD-9** | **Two cards can be identical by eye and by printed label.** Here, one 64 GB card may be formatted and another must **never** be | **Identify by PSN before any write.** Name cards to a person by brand + printed size (what they can see while holding one), and to a machine by PSN | M·taught · TREE · AN §8, §27 |
| **CARD-10** | **The formatter's sysclk matters on marginal cards**: at 350 MHz with probe detune, formatting succeeds on counterfeits where the default 270 MHz fails | The faster clock is the one that works — do not *"fall back"* to a lower clock as a fix | M · TREE · AN §27 |
| **CARD-11** | **A discarded status code manufactures false symptoms.** `doFormat()` discarded the return of `readSectorRaw(0, @verifyBuf)` and reported *"MBR READBACK MISMATCH! Written data not on card"* — a write failure that **had not occurred**, masking a `-3` from a wedged card. The fsck utility carried the same defect | Never discard a sector read's or write's status. Both are fixed and the class was swept across the driver | M · TREE · `DOCs/Research/SD-CARD-WEDGE-CASE-STUDY.md` §3 |
| **CARD-12** | **The public SD spec cannot give you an electrical timing budget.** The *Simplified* Specification removes what you need to bound a card's clock-to-output delay: §6.6.6 keeps the figures but not the values, §6.6.7 is blank, and §7.5.4's Table 7-7 (SPI Timing Values) is removed | Do not expect to compute the round-trip budget from the public spec — **measure the margin empirically.** The full spec PDFs this project does hold are in `DOCs/Specs/` (capital S — DOC-6) | D · P2·general · `SD-SOCKET-TIMING-CASE-STUDY.md` §5.2 |

---

## M · Documentation, comments and what actually ships — `DOC`

⛔ **This project ships as SOURCE** — the release bundle contains `.spin2` files and no compiled
artifact — so a wrong comment is a defect in the user's ability to understand the driver by reading
it. Same tier as wrong output, never a lesser one.

| ID | Hazard, and how it presents | Mitigation | Known |
|---|---|---|---|
| **DOC-1** | **A comment carrying a superseded MECHANISM is dangerous even when its OBSERVATION still stands.** `micro_sd_fat32_fs.spin2:6089` said *"COGSTOP releases a held lock"* — the measurement was right, the mechanism wrong, and the wrong mechanism **invited a maintainer to delete the `LOCKRET` in `stop()` as redundant**, leaking a lock number per start/stop cycle (LCK-3) | When a mechanism is corrected, **sweep every comment that repeats it**, not just the one you tripped over — there were **five** | TREE · `.claude/doctrine-overlay.md` |
| **DOC-2** | **The READMEs users receive are not the ones you edited.** `release.yml` copies five hand-maintained variants from `.release/` over their `src/` counterparts, with **no automated relationship** between the two sets — so the shipped copies drift silently. (`src/regression-tests/README.md` ships directly from `src/` and has no twin) | Any README fact that changes — counts, feature lists, document tables, code samples, file inventories — is updated in **both** sets, and the `.release` copies are the higher-priority ones | TREE · memory `reference_release_readme_shadow_tree` |
| **DOC-3** | **`release.yml` is an explicit per-file copy list**, so a new file **does not ship** merely by existing in a packaged directory — and `diagnostic-tests/` never ships at all | Add a new shipping file to the workflow's list in the same change that creates it | TREE · memory `reference_release_workflow_scope` |
| **DOC-4** | **Unicode box-drawing (U+2500–U+257F) and block elements in Spin2/PASM2 comments are Propeller Tool heritage**, and a large part of the community's P1/P2 code base uses them | **Never propose converting them to ASCII** — in this project or any sibling P2 project. Source that strips them stops reading as ordinary Propeller source to the community. It is ecosystem compatibility, not aesthetics | TREE·P2 · memory `reference_box_drawing_propeller_heritage` |
| **DOC-5** | **A fact copied into five places produces five copies that agree with each other and disagree with the code.** The test total lives in five documents plus a per-suite table; on 2026-09-01 the bench measured **six suites that had grown without their rows moving (+26 tests)** while every copy agreed with every other copy and the checker reported green | One authority — here the per-suite table's **grand-total row**. Do not add a sixth copy, and move a count **once**, at closeout, from a fully green certification transcript: correcting visible rows while suites are red manufactures a new wrong total with more confidence behind it | M · TREE · `CLAUDE.md`, `tools/check_doc_counts.sh` header |

| **DOC-6** | **A case-insensitive host filesystem hides a case-wrong path until it reaches git or a Linux clone.** `DOCs/Specs/` is the tracked name; `DOCs/specs/` opens fine on the macOS/virtiofs side, but **git matches pathspecs case-sensitively**, so `git ls-files DOCs/specs/` returns **nothing — which reads exactly like *"untracked"*** | Always use the exact tracked-case spelling in git commands and in document references. A clone on a genuinely case-sensitive filesystem gets the correct case, and any miscapitalized reference breaks there | TREE·P2 · memory `reference_sd_spec_in_tree` |

---

## N · Two claims of ours that were RETRACTED — and may still be in someone's context

⛔ **Both were corrected on 2026-09-19. If you read an older copy of any document in this tree, you
may be carrying the wrong one.** The current claim is what this register states above.

| retracted claim | why it fell | what replaces it |
|---|---|---|
| *"The streamer reads the pin, not `IN`"* (2026-08-25) | The experiment's SCK mirror sat on **P62**, which every `debug()` reconfigures (DBG-11), and the run **printed before it captured** — so its mirror was gone before the capture began. The null result could not decide the question | **STR-1**: capture reads `{INB, INA}`, and on a pin running a smart-pin mode `IN` is that smart pin's flag. ⭐ Three *"wire-free capture is dead"* verdicts in `DOCs/Plans/FOUR-MIRROR-CAPTURE-DESIGN.md` are **reopened**, not settled |
| *"`DEBUG_COGS` gates emission, not the ISR — a `-d` build installs the ISR in every cog regardless"* | It confused a compile-time code mask with a per-cog interrupt enable | **DBG-7 / DBG-8**: `DEBUG_COGS` **is** the per-cog debug-interrupt enable, default all eight; a cog outside it takes no debug interrupt at all, including the one at its `COGINIT` |

⭐ **The transferable rule is STR-1's:** before reading a null result as a property of the silicon,
check whether anything else writes the pins involved — **the debugger included**.

---

## O · Open questions — do not report these as solved

| question | what is known | the next discriminator |
|---|---|---|
| The **~98 s-per-character stall** (OUT-1) | Follows a ~10 s FAT walk; stops every cog's debug output at once; **survived** a fresh power cycle on 2026-09-12 | Measure the **bit width on the debug TX pin** during a stall — it needs no debug line |
| **Post-fix stalls in seven suites** | **Not our commits**: the three-week-old green commit fails at a similar rate on today's rig (3 of 7 against 4 of 7); non-deterministic per binary | Swap the card, then run the three suites that failed in **both** arms |
| **Export truncation** | Needs the worker cog (6 of 6 with it, 0 of 50,000 records without); stops inside a `debug()` or an interrupt that never returned | `DEBUG_COGS` excluding the worker; or the worker's pins moved away from P62 |
| **Who writes `txHexDigits[13]`** (MEM-8) | A wrong-address hub write; needs the worker cog | A watch on that address that records the writer's identity |
| **Neighbour capture from a busy smart pin** (STR-2) | Documented; measured here only from plain pins | Capture a smart-pin lane and a neighbour lane in the **same** buffer while SCK clocks a real transaction |
| **The layout-shaped failures of 2026-08-29** (TIM-5) | A known-good driver padded with 36 inert bytes to the failing build's exact size ran 36/0, so byte count alone does not reproduce it | Unresolved |

---

## Where the long form lives

| document | what it adds beyond this register |
|---|---|
| `DOCs/Agent-Reports/P2KB-CONTRIBUTIONS-RUNNING-LOG.md` | The application note: mechanism, evidence tags, and three worked cases end to end (the mount regression, the export truncation, twenty sessions measuring a completion flag) |
| `DOCs/Plans/ext-agents/P2-DEVELOPMENT-TECHNIQUES.md` | The same ground as **practice in this tree**, with `file:line` citations and the technique written out. ⚠ A handoff file, gitignored, so a fresh clone does not carry it. Its project-independent sibling, `P2-DEBUG-AND-INSTRUMENTATION-TECHNIQUES.md`, sits beside it |
| `DOCs/Agent-Reports/P2KB-RESEARCH-DEBUG-AND-STACK-2026-08-30.md` | Primary sources for the DEBUG region, the debug ISR, the Spin2 stacks and inline PASM, plus an applicability table against this tree |
| `DOCs/Reference/P2-LOCK-SEMANTICS.md` | The hub-RTL study behind LCK-1 … LCK-4 |
| `DOCs/Reference/P2-INTER-COG-CHANNELS.md` | The full inter-cog channel table behind PIN-1 |
| `DOCs/Analysis/PNUT-TS-CONSTANT-FOLD-GT-2026-09-12.md` | TCH-6's repro, defect table and the v1.55.8 certification |
| `DOCs/CONDITIONAL-COMPILATION-GUIDE.md` | The flag graph this driver actually ships |

---

## Revision history

- **2026-09-21** — created. Itemized from the three long-form documents plus
  `DOCs/Analysis/DEBUG-COG-PARTICIPATION-2026-09-12.md`, the case studies in `DOCs/Research/`, the
  `tools/check_*.sh` headers and `.claude/doctrine-overlay.md`. Written because the material existed
  only as prose: a second agent cannot be kept out of these hazards by 2,375 lines it will not read.
