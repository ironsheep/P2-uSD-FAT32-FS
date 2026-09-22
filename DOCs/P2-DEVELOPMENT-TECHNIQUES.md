# P2 Development Techniques

**The techniques this project runs on — what they are, why they exist, and which of them
will bite you silently if you do not know them.**

---

## Why this document exists

Every technique below was learned the same way: by losing time to it. The 16 KB DEBUG cap
cost a bench evening. The md5-across-arms check cost an hour of reasoning about a binary
that had the feature compiled out. The stack guard sat on the wrong side of the stack for
months while every failing log reported `guard=intact`.

None of that had to happen twice. This document exists so the next agent — or the next
session of this one — arrives already knowing.

**Read the first two sections before you do anything else.** They are first because both
failures are *invisible*: the board simply goes quiet, or the compiler says
`Compilation successful` about a binary that does not contain your code. Neither produces
an error message, so neither is discoverable by the normal loop of "run it and read what
broke".

### How entries are marked

| Marker | Meaning |
|---|---|
| **Project practice** | How *we* work in this tree. Lives here; belongs to this repo. |
| **General P2 fact** | True of the Propeller 2, Spin2 or pnut-ts regardless of this project. ⭐ **P2KB-promotion candidate** — it should not stay private to one repo. |

A **General P2 fact** entry says what the fact is *and* how this tree relies on it, so it
can be lifted into P2KB without losing the worked example.
---

# 1 · The two that cost the most time

## 1.1 The DEBUG format-string budget is 16 KB program-wide, and breaching it mutes the board

**General P2 fact.** ⭐ P2KB-promotion candidate.

The P2 caps DEBUG format-string data at **16 KB across the whole program**. Three properties
make this the single most expensive thing on this list:

1. **The cap counts the literal format strings inside `debug()` calls.** It does *not* count
   `DAT` byte strings. A `BYTE "..."` table in `DAT` is free; the same text sitting inside a
   `debug()` call is charged.
2. **A breach mutes the board.** There is no compiler error, no warning, no truncated-output
   marker. The program downloads, runs, and says nothing.
3. **The cost is in the framing, not the data.** A `debug()` per field spends the budget on
   label text that never changes — `"  seq="`, `"  crc="`, `"  len="` — repeated at every
   call site.

### The technique: format into memory, then emit once

Assemble the entire line into a hub byte buffer, then emit it with a single `zstr_()`.

```spin2
' EXPENSIVE — five format strings, charged to the 16 KB budget every one of them
debug("  seq=", uhex_long(seq))
debug("  len=", udec(len))
debug("  crc=", uhex_word(crc))

' CHEAP — one format string total; the labels live in the buffer as data
bytefill(@lineBuf, 0, LINE_MAX)
' ... build "seq=00000D len=24 crc=B5A3" into lineBuf ...
debug(zstr_(@lineBuf))
```

⛔ **The consequence for diagnostics, and it is the opposite of the intuitive one:** when you
are over budget, **gate the `debug()` calls — never delete the diagnostic content.** Moving
text out of a `debug()` and into a `DAT` string *removes it from the budget entirely*. The
information survives; only the charge disappears.

**It cost this project a bench evening on 2026-08-27.**

## 1.2 Verify a `-D` arm by comparing binary md5s across arms

**Project practice.**

`Compilation successful` is not evidence that your arm compiled anything. It is evidence
that the compiler did not object.

⛔ **Three arms once produced a byte-identical binary, and all three reported
`Compilation successful`.** The feature under test sat inside `#ifdef EXPORT_ARM`, and the
arm that was supposed to exercise it never defined the flag — so the whole path compiled out
and three "different" runs measured the same nothing.

### The technique

Take the md5 of every arm's binary before you trust any of them:

```bash
md5sum build/arm_a.binary build/arm_b.binary build/arm_c.binary
```

**Two arms that differ only in a `-D` flag MUST produce different md5s.** If they match, one
of these is true and both are fatal to the measurement:

- the flag is not reaching the compiler at all, or
- the flag guards nothing on the path you believe it guards.

⭐ **Do this before the run, not after.** The md5 comparison costs a second; a bench session
built on identical binaries costs the session and, worse, produces a *clean-looking* result
set that agrees with itself.

---

# 2 · Getting the board to speak

Three separate mechanisms decide whether a given `debug()` produces output. They are
independent, they fail silently, and two of them are routinely mistaken for each other.

## 2.1 `DEBUG_COGS` — runtime, which cogs may emit

**General P2 fact.**

An **8-bit mask, bit N = cog N**, default `%1111_1111`. A cog whose bit is clear produces no
debug output *even though the code compiled and is executing*. This is **runtime** control.

⭐ **What it actually sets is the per-cog debug-INTERRUPT enable**, not an output filter. The
debugger issues `HUBSET` with the per-cog enables in its low bits, locked until reset. Building
with `DEBUG_COGS = %0000_0001` changes exactly one byte of the binary, `$FF → $01` (measured
2026-09-12). So every cog in the mask takes a debug interrupt at every `COGINIT` aimed at it,
whether or not it ever prints. A cog outside the mask takes none. ⛔ `DEBUG_MASK = 0` in an object
does **not** take its cog out of the mechanism, because it removes code and does not disable an
interrupt. P2KB's streamer guidance is to restrict `DEBUG_COGS` to the reporting cog before
trusting any capture (`p2kbArchPinCapture` → `measurement_hygiene`).

**In this tree it is set at exactly one site**, and it is worth knowing why:
`diagnostic-tests/SD_bus_capture.spin2:1336-1337` sets `DEBUG_COGS = %0000_0001` (cog 0 only)
behind `#ifdef DEBUG_COGS_MAIN`. ⚠ **That is an ARM, not a fix** — a deliberate one-constant
build variant for testing whether other cogs' debug capability affects the truncation rate.
**Unless you pass `-D DEBUG_COGS_MAIN`, the default applies and all eight cogs may emit.**
## 2.2 `DEBUG_MASK` — compile-time, which channels exist

**General P2 fact.** Documented in P2KB (`p2kbSpin2DebugMask`); the project-specific part is
the override limitation.

A **32-bit compile-time channel mask** for `debug[N]()`, introduced in PNut/pnut-ts v46.
Channels are 0-31; a channel whose bit is clear generates **no code at all**.

⛔⛔ **THE TRAP, and it is the one that wastes the evening: plain `debug()` — with no channel
index — IGNORES `DEBUG_MASK` COMPLETELY AND IS ALWAYS COMPILED.**

`DEBUG_MASK` gates `debug[N]()` **only**. So:

| Statement | With `DEBUG_MASK = 0` |
|---|---|
| `debug[3]("...")` | Not compiled — zero code, zero budget |
| `debug("...")` | ⛔ **Compiled, emitted, and charged to the 16 KB budget** |

⚠ **Two consequences that are easy to get backwards.** "The driver ships `DEBUG_MASK = 0`"
does **not** mean the driver is silent — it means its *channelled* debug is compiled out while
every plain `debug()` still runs. And setting `DEBUG_MASK = 0` is **not** a way to reclaim
§1.1's format-string budget from plain `debug()` calls.

⚠ **It is a per-object `CON` and cannot be overridden at instantiation.** You cannot hand a
different mask to an object you are including; you edit that object, or its mask does not
change.

⚠ Using `debug[N]()` **without** defining `DEBUG_MASK` is a compile error, not a silent
no-op — this is the one failure in this section that does announce itself.

## 2.3 `DEBUG_MASK` and `DEBUG_COGS` are independent, and BOTH must pass

**General P2 fact.**

For a `debug[N]()` to produce output, **both** conditions must hold:

1. **Compile-time** — bit N set in `DEBUG_MASK`, or no code exists.
2. **Runtime** — the executing cog's bit set in `DEBUG_COGS`, or the code exists and says
   nothing.

⛔ **A silent board can be either, and checking one tells you nothing about the other.** They
operate at different levels and neither is visible in the other's symptom.

## 2.4 `zstr_()` — one hub string, one debug record

**General P2 fact.**

`zstr_()` emits a zero-terminated hub string as **ONE debug record**. It is the emitter that
makes §1.1's format-into-memory technique possible, and it is what makes a record **atomic**:
one call, one record, one line on the wire.

The clearest worked example in this tree is `src/UTILS/SD_card_identify.spin2` — a `keyBuf`
of 160 bytes (`:78`), filled by `fmt.sFormatStr4/5(@keyBuf, ...)`, then emitted as
`debug(zstr_(@keyBuf))` (`:244-246`, `:302-316`). ~69 files in the tree use `zstr_()`.

## 2.5 `sd.stop()` kills the debug channel

**Project practice**, measured here.

After `sd.stop()`, output dies **mid-word in the very next `debug()`** — measured, and
recorded in `DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md` as "debug output dies mid-word at the stop
call, zero payload lines." No mechanism is established. The candidate is that a `-d` build
enables the debug interrupt in every cog in `DEBUG_COGS` (all eight by default, §2.1), so the
driver's cog takes part in the debug mechanism and stopping it can take the channel with it.

⚠ **The practical rule: do not put diagnostics after `sd.stop()` and expect to read them.**
Take the final reading *before* the stop.

---

# 3 · Conditional compilation: proving you built what you think you built

§1.2 is the check. This section is why the check is needed so often.

## 3.1 Map the preprocessor guard stack before inserting code

**Project practice.**

Before adding code at a line, count `#ifdef` / `#endif` from the top of the file and establish
**what is still open there**. Anchoring new code inside a conditional that is off is a
recurring, silent no-op: the code is in the file, absent from the binary, and nothing reports
the difference.

Two gates in this tree already implement the nesting-stack parser, and are worth reading
before writing a third: `tools/check_gate_tiers.sh:166-184` and
`tools/check_instrumentation.sh:60-91` (both track a push/pop stack and detect `UNBALANCED`).

## 3.2 Read flag *implications*, not flag names

**Project practice.**

In `diagnostic-tests/SD_bus_capture.spin2`, `EXPORT_CAP` (`:889-890`) and `CERT_EXPORT`
(`:892-893`) **each `#define EXPORT_ARM`**. The consequence is not visible from any flag's
name:

> ⛔ **`-D EXPORT_ARM` alone compiles the exporter and never calls it.**

`EXPORT_ARM` guards the exporter's *definition*; `EXPORT_CAP` and `CERT_EXPORT` guard the
*call sites*. Defining the inner flag by hand yields a binary that contains the feature and
never reaches it — and it compiles cleanly, runs, and emits nothing.

⚠ A **bare** build compiles the whole export path out. **Three different states, one
silence** — which is exactly why §1.2's md5 check is not optional here.

## 3.3 `#pragma exportdef X` is invisible to `#ifdef X` in the declaring file

**General P2 fact.** ⭐ P2KB-promotion candidate.

`#pragma exportdef X` propagates `X` *downward* to included objects. It is **not visible to
`#ifdef X` in the file that declares it**. A `-D X` on the command line, by contrast, is
visible everywhere including the top file. Stated in the driver header at
`src/micro_sd_fat32_fs.spin2:188`, and designed around in
`DOCs/CONDITIONAL-COMPILATION-GUIDE.md:300-378`.

⭐ **The asymmetry decides what a gate may be asked to do:** *"prove this flag is ABSENT"* is
answerable; *"prove this flag is PRESENT"* is not. Any check written the second way is
unsound in the declaring file.

## 3.4 Negative limbs belong in the build flags, never in hand edits

**Project practice.**

To verify a detector actually fires, feed it the fault — with a **build flag**, never a hand
edit:

| | Build flag | Hand edit |
|---|---|---|
| Can be forgotten | No — it is in the command | ⛔ Yes |
| Recorded in the run header | Yes | No |
| Leaves the tree dirty | No | ⛔ Yes |

⛔ **And a compile-time fault limb proves only the start-up gate.** To test a *runtime* watch,
the fault must fire **mid-run**.

This tree does it correctly: `diagnostic-tests/SD_transport_soak.spin2:234-241` gates
`if seqNo == TX_NEG_AT: txB64Alpha[31] := $E9` behind `#ifdef TX_NEG_ALPHA` — the corruption
lands **at a specific sequence number, mid-run**, not at compile time. That is what exercises
a *watch*; a compile-time corruption would only exercise the start-up check.

⚠ **Where the limbs live** — they are not all in one file. `TX_NEG_ALPHA` and `TX_NEG_STALE`
are in `SD_transport_soak.spin2:68-69`; **`B64_NEG_RUNTIME` is in a different vehicle**,
`diagnostic-tests/SD_bus_capture.spin2:6547`.

---

# 4 · Memory safety on a chip with no MMU

There is no memory protection on the P2. Every address is physical, nothing traps, and a wrong
address silently rewrites whatever is actually there. Everything here is a way of *noticing*
that, because the hardware will not tell you.

## 4.1 Stack checking, and the two rules that are easy to get backwards

**Project practice**, resting on a **general P2 fact**: ⭐ **a Spin2 cog stack grows FORWARD**,
toward higher addresses.

The technique:

1. **Sentinel-fill** the launched cog's stack before `COGSPIN`.
2. **Scan** afterwards for the high-water mark — see §4.2, which is where the subtlety is.
3. **Guard past the END** of the stack, because the stack grows forward into whatever follows.

⛔⛔ **This tree had the guard on the wrong side for months.** A guard placed *before* the
stack catches a **streamer** overrun, not a stack overrun — a forward-growing stack can never
reach it. Every failing log read `guard=intact`, and all that ever meant was *the streamer
stayed inside its buffer*. The reading was true; it was simply not the reading anyone thought
they were getting.

⚠ **And do not let two detectors share one address.** `src/isp_stack_check.spin2:44-50` records
what this cost: a byte-fill guard and the stack guard demanded **different values at the same
address** (`$addee5e5` vs the fill byte), only the last writer won, and `checkStackGuard()`
became a **stuck-at-FAIL**. Put a spacer long between them.

⭐ **Two reporting rules:**

- **Report MARGIN, not a yes/no.** "Intact" answers a question nobody needed answered;
  "68 longs of headroom" tells you whether you are about to have a problem.
- **Print a saturated watermark as `SATURATED at N (a floor, not a peak)`**, never as a bare
  number. `isp_stack_check.spin2:86-95` spells out why: a return of `nStackLongCt` means the
  scan found no sentinel, and that has **two causes it cannot distinguish** — the stack
  overflowed, or `prepStackForCheck()` was never called and the buffer holds zeros. A floor
  printed as a value is worse than no reading.

## 4.2 ⭐ Scan direction decides whether you get a high-water mark or a floor

**Project practice.** This tree contains **two** stack scanners that scan in **opposite
directions**, and the difference is not a style choice.

| Scanner | Direction | Reports |
|---|---|---|
| `isp_stack_check.getStackDepth()` (`:79-103`, loop at `:98`) | **Upward** from index 0, `quit` at the first sentinel | The first never-written long |
| `SD_bus_capture.stackHighWater()` (`:3534-3553`, loop at `:3549`) | **Downward** from the top, `quit` at the first non-sentinel | The deepest long ever touched |

The capture version states the reasoning in its own comment, and it is the correct one:

> "*A stack is written from the bottom up, so the first long from the TOP that is no longer
> `CAP_STACK_FILL` is the deepest the cog ever reached. Scanning upward would stop at the
> first untouched long and report a floor of whatever the current call happened to use.*"

⛔ **The upward scan is only equal to the downward one if the used region is perfectly
contiguous.** Any hole — a frame that reserves space it does not fully write — stops the
upward scan early and **under-reports the high-water mark**, silently, as a plausible number.

⭐ **Prefer the downward scan for a high-water mark.** And note that even it is a floor in one
case, which `stackHighWater()` says out loud: if the cog ever wrote the fill value *as data*,
that long reads as untouched — which is why it reports "used" rather than "high water".

## 4.3 Guard zones on DMA targets

**Project practice.**

Put sentinel bytes after any buffer the **streamer** writes into. The streamer writes at
sysclk rate with **no bounds check of any kind** — it stops when its count runs out and not
one instruction sooner. The sentinels are the only thing that will ever tell you it went long.

In the capture vehicle: `CAP_SENTINEL = $CC` and `GUARD_SIZE = 64`
(`SD_bus_capture.spin2:1382-1383`), laid down as `capGuard BYTE CAP_SENTINEL[GUARD_SIZE]`
(`:2004`) immediately after the DMA target. ⚠ Guard sizes differ by purpose — the regression
test buffers use 16 bytes; a 224 KB streamer target uses 64.

## 4.4 Object-image dedup can silently fork a "singleton"

**General P2 fact** (pnut-ts). ⭐ P2KB-promotion candidate.

pnut-ts de-duplicates objects **by compiled-image content**. Identical images share one image
and therefore **one `DAT` region**. An override that changes the bytes **forks an independent
`DAT`**.

⛔ The failure mode: an override applied to one declaration and not its sibling **silently
splits what was meant to be one instance** — two `DAT` regions, two cog ids, no diagnostic.

⚠ **`VAR` is not covered by any of this.** `VAR` *always* forks per instance, so a `--map`
audit that counts object images **cannot see a split `VAR` ledger at all**.

> **The rule:** for an object intended as a singleton, every instantiation must resolve to
> **exactly the same effective override set**, or it will not be built as one.

Prefer designs where the question cannot arise.

## 4.5 Spin2 inline PASM reaches only a method's first 16 longs

**General P2 fact.** ⭐ P2KB-promotion candidate. Stated in the driver at
`src/micro_sd_fat32_fs.spin2:555`.

Inline PASM in a Spin2 method can address only the method's **first 16 longs**. Locals past
that point are unreachable from the inline block, so in any method containing inline PASM the
variables the PASM touches **must be declared first**.

---

# 5 · Building an instrument you can trust

An instrument shown only healthy input has not been verified. Everything here makes an
instrument's *failures* visible — because one that fails silently produces confident, wrong
measurements, which is strictly worse than producing none.

## 5.1 Self-test against PUBLISHED check vectors, and report PASS or FAIL ALWAYS

**Project practice.**

Before an instrument may sign anything, it self-tests against **published** vectors — not
values this project computed, which would only prove the code agrees with itself:

| Algorithm | Input | Expected |
|---|---|---|
| CRC-16/CCITT-FALSE | `123456789` | `$29B1` |
| CRC-32/ISO-HDLC | `123456789` | `$CBF43926` |

Both are live in the tree: `tools/test_tx_verify.py:99-104` checks the CRC-16 vector, and
`$CBF43926` appears at `tools/test_cap_extract.py:220-224` and `tools/test_cap_decode.py:352`.

⛔ **Print the result on success too.** A self-test that prints only on failure is **silent on
the run where somebody needs to know it ran** — and that is identical to the output of a
self-test that never executed. `tools/test_tx_verify.py:28-30` does this correctly: `check()`
prints `PASS` or `FAIL` unconditionally.

## 5.2 Know what each integrity field can and cannot see

**Project practice.** This table is why our record format carries four things instead of one.

| Field | Sees | ⛔ Cannot see |
|---|---|---|
| Per-line CRC | Corruption within a line | **Truncation** — every line it got is valid |
| Counts + whole-stream digest | Truncation | **Duplicates** — a repeat can preserve the count |
| Sequence number | Duplicates, gaps, stale records | Corruption within a record |
| CRC over raw bytes | Byte damage | ⛔ **A wrong ALPHABET** — it never reads the emitted characters |

⭐ **The last row is the subtle one.** A CRC taken over the raw bytes *before* encoding cannot
detect a corrupted encoding table: the corruption happens after the CRC is computed, and the
CRC never looks at the output. This is not hypothetical here — a corrupted base64 alphabet
entry is exactly the fault class that motivated the row.

## 5.3 Bind the sequence INTO the checksum, and derive payloads FROM the sequence

**Project practice.** Two rules that together make a stale record self-evident:

- **Bind the sequence number into the checksum**, so an altered sequence cannot pass.
  `tools/tx_verify.py:94-96`: `bound(seq, payload)` prepends the sequence to the payload
  before the CRC is taken.
- **Derive the payload from the sequence by a stateless rule** the host can recompute.
  Emitter: `SD_transport_soak.spin2:230-232`, `txPayload[idx] := (seqNo + idx) & $FF`.
  Host: `tools/tx_verify.py:79-82`, `expected_payload(seq)`.

Then a **stale** record is detectable **from its content alone** — its payload says which
record it was supposed to be, and it disagrees with its own header. Without the second rule a
stale record is a perfectly valid record and nothing can tell.

## 5.4 Encode the same bytes twice, in two alphabets

**Project practice.** ⭐ The cheapest per-record discriminator we have found.

Carry the same payload **twice — once as base64, once as hex**
(`SD_transport_soak.spin2:245-253`: `txPutB64(@txPayload, ...)` then a hex loop over the same
buffer, in the same record). Then:

- **A wire fault cannot tell one field from another** and damages **both**.
- **A table fault damages exactly one**, because the two encodings render through **different
  tables**.

One record then answers "link, or memory?" — a question that otherwise costs a second run, a
different vehicle, and an argument. ⭐ **This is not theory: it is what identified
`txHexDigits[13]` as the damaged entry** — all corrupted characters were the hex digit `D`,
with zero base64 fields malformed across the same records.

## 5.5 A detector must not be steerable by the thing it inspects

**Project practice.**

Anchor a detector's markers to **structure** — a Markdown heading, column 1, a declaration —
never to **prose**. A detector that greps for a phrase can be satisfied by any document that
merely *discusses* the phrase.

⛔ **The incident that produced this rule** is recorded at `tools/check_punch_list.sh:44-48`:
the unanchored first draft matched the tag **named in prose**, and "the census silently fell
from 139 items to 2, reporting `VERDICT: clear`."

⛔ **And a discovery failure must never render as a zero.** "Found 0 problems" and "found
nothing to look at" are opposite results and must never print the same way.
`tools/check_results_landed.sh` is the model to copy — it anchors to Markdown headings.

## 5.6 Give every gate a LIVE self-test, in both directions

**Project practice.**

A gate needs a control that can actually fail:

- ⛔ **A finder that never finds** and **an input that genuinely contains nothing** print the
  same refusal.
- ⛔ **A finder that accepts everything** passes every positive test there is.

So the control must run **live, on every invocation** — not as a test someone ran once.

**The model to copy** is `tools/check_plan_progress.sh:64-76`. It hands its own extractor a
body known to carry a `Plan-Item:` trailer, and if the extractor cannot find it, the script
**refuses with `exit 2`** rather than reporting every crossing off-plan. It pairs that with a
second refusal when no crossings are discovered at all — "*an empty match is NOT the same
finding as nothing to match*."

⚠ **Coverage in this tree, measured 2026-09-08: 2 of 20 `tools/check_*.sh` carry a live
control; 18 do not.** And none of them runs anywhere automatically — `.git/hooks/` holds
**0** non-sample hooks and `.github/workflows/release.yml` references **0** `check_*` scripts.
⛔ A runner that fixes this must **compute** its list (`for f in tools/check_*.sh`), never
hand-maintain one — a hand-listed runner would reproduce the very defect
`check_punch_list.sh` was written to catch.

⭐ **And a gate should state the claim it is ENTITLED to make** from what it measured. Its exit
code should mean that claim, partial scope must be declared, and where a gate cannot support
the conclusion its *name* invites, it reports the measurement and **refuses the conclusion**.

---

# 6 · The bench harness

## 6.1 `pnut-term-ts -u` — USB-level TX/RX bytes

**Project practice.** Wired through `tools/run_test.sh` on 2026-09-07: the flag is declared at
`:64`, handled at `:136-155` (`-u|--usb-dump` appends to `EXTRA_TERM_FLAGS`), and passed to
`pnut-term-ts` at `:368`.

`-u` dumps the bytes at the **USB level**, and its value is that it **splits producer from
link**. A byte absent at the USB layer was never sent, which exonerates the terminal and the
harness above it. A byte present there and absent from the log puts the fault above the link.
One flag, one whole class of "who ate my output" answered.

## 6.2 `run_test.sh` exit codes — and the one that is routinely misread

**Project practice.** Read from `tools/run_test.sh:328-334` and `:634-648`.

| Code | Meaning |
|---|---|
| `0` | Pass — ran to completion |
| `1` | ⛔ **Compile failure** (raised before any hardware interaction) |
| `2` | ⛔ **Compile SUCCEEDED**; the run never reached completion |
| `3` | Timeout |
| `4` | Ran to completion, but the terminal exited non-zero — an anomaly, **not** a download failure |

⛔ **`rc=2` does NOT mean your change broke the build.** The compile already succeeded — code
that fails to compile exits `1` long before this branch is reachable. `rc=2` is the normal
result of container-side work with **no P2 attached**, and reading it as a compile error
wastes a session chasing an error that does not exist.

⚠ **Be precise about what `rc=2` claims.** The script's own history is instructive: it used to
over-claim "download failure" for any non-zero terminal exit and was **narrowed** to add `4`.
`rc=2` means "compile succeeded, run produced no evidence it completed" — consistent with no
board attached, but not *diagnosed* as that.
---

# 7 · Silicon and language behaviour that contradicts the documentation

Both entries here are **measured on silicon**, and the first contradicts published Spin2
documentation. That is exactly why they are recorded: the documentation will not warn you.

## 7.1 A stopped cog's lock comes free — but it is not `COGSTOP` that does it, and the lock NUMBER leaks

**General P2 fact.** ⭐ P2KB-promotion candidate — and a **documented-contradiction** case,
which is the strongest kind.

⛔ **SUPERSEDED IN PART, 2026-09-08 — read `DOCs/Reference/P2-LOCK-SEMANTICS.md` first.** A
silicon study of the hub RTL showed our *observation* was right and our *mechanism* was wrong,
and that we had only ever been looking at half the behaviour. In brief:

- Nothing "releases" the lock. `lock_clr` carries a standing term `!lock_ena[i]` where
  `lock_ena[i] = cog_ena[lock_cog[i]]`, so the ownership condition **stops holding
  continuously, in hardware, for ANY cause that drops the owner cog's enable** — `COGSTOP` is
  just the one we tested. It clears on the next clock.
- ⭐⭐ **The lock STATE falls away; the lock ALLOCATION does not.** `lock_e` changes only on
  `LOCKNEW` and `LOCKRET`. So **`COGSTOP` frees the lock and leaks the lock number** — nobody
  can be *issued* it again, though anybody can now *take* it. **Sixteen of those and `LOCKNEW`
  returns nothing forever.**
- ⭐ Our own measurement already contained the stale-owner half and we never read it: the
  recorded raws are `$8000_0002` held and `$0000_0002` free — **owner field still 2 after the
  state cleared**.

The rest of this section is the original entry, kept because the measurement stands.

**MEASURED on P2 silicon in this project: `COGSTOP` DOES release a lock the stopped cog held.**
Recorded at `src/micro_sd_fat32_fs.spin2:1223` ("measured 2026-08-31, 3/3") and
`src/regression-tests/SD_RT_multicog_tests.spin2:574,595`. The measuring vehicle is
`diagnostic-tests/SD_lock_orphan_probe.spin2`.

⛔ **The published documentation says the opposite.** P2KB's `COGSTOP` page
(`p2kbSpin2Cogstop`, sourced from Spin2 v51 documentation) states under `resources`:

> "Locks owned by cog are NOT released"

and carries "Release locks before stopping cog" as a best practice, plus the note "Locks must
be manually released before stopping".

⚠ **What to do with this.** The measurement is ours and it is direct; the documentation is
published and it disagrees. Until that is reconciled upstream:

- **Do not design a recovery path that depends on the lock surviving the stop.** It does not
  survive, here, on this silicon.
- **Do not design one that depends on the stop releasing it either** — write the explicit
  `lockrel` and be correct under both readings.
- ⛔ **And always `LOCKRET`.** Per the 2026-09-08 study this is the *only* thing that reclaims
  the number; a stopped cog reclaims nothing. The published page's *advice* is right even
  though its stated reason is wrong.

⭐ The second bullet is the actual engineering answer. When measurement and documentation
disagree, code that is correct under *both* costs one line.
## 7.2 `waitms()` silently returns instantly past ~6.1 s at 350 MHz

**General P2 fact.** ⭐ P2KB-promotion candidate.

Past roughly **6.1 seconds at 350 MHz**, `waitms()` **returns instantly** — no error, no
clamp, no partial wait. The delay simply does not happen, and the code looks exactly like code
that works. Recorded where it was hit, `diagnostic-tests/SD_lock_orphan_probe.spin2:298-299`:
"*waitms() silently returns instantly past about 6.1 s at 350 MHz, so one long wait would spin
rather than wait*"; the `getms()` slicing workaround is at `:188,193,303,308`.

**The workaround: use `getms()` and slice the wait.**

```spin2
PUB longWaitMs(ms) | deadline, chunk
    deadline := getms() + ms
    chunk := deadline - getms()
    repeat while chunk > 0
        waitms(chunk <# 1000)       ' <# is limit-maximum: never exceed one second
        chunk := deadline - getms()
```

⚠ **Two Spin2 operator notes, because both are P1 habits that break here:**

- **`<#` is limit-maximum** and `#>` is limit-minimum — `chunk <# 1000` clamps `chunk` to at
  most 1000.
- ⛔ **`=>` and `=<` do not compile in Spin2.** The comparisons are `>=` and `<=`. This is a
  P1 spelling and it is a compile error here, not a subtle bug — but it is easy to type from
  muscle memory, and it appears in published P2 example code.

---

# 8 · P2KB-promotion candidates, collected

These are **general P2, Spin2 or pnut-ts facts**. They are true regardless of this project and
should not stay private to one repository.

| # | Fact | Where it sits here |
|---|---|---|
| §2.2 | Plain `debug()` ignores `DEBUG_MASK` entirely and is always compiled | Already in P2KB (`p2kbSpin2DebugMask`) — cited, not a gap |
| §3.3 | `#pragma exportdef X` is invisible to `#ifdef X` in the declaring file; `-D` is visible everywhere | `micro_sd_fat32_fs.spin2:188` |
| §4.4 | pnut-ts object-image dedup silently forks a `DAT` when overrides differ; `VAR` always forks and `--map` cannot see it | `PUNCH-LIST.md:154` |
| §4.5 | Spin2 inline PASM reaches only a method's first 16 longs | `micro_sd_fat32_fs.spin2:555` |
| §7.1 | ⛔ `COGSTOP` **releases** a held lock — **contradicts** the published `COGSTOP` page | `micro_sd_fat32_fs.spin2:1223`, measured 3/3 |
| §7.2 | `waitms()` silently returns instantly past ~6.1 s at 350 MHz | `SD_lock_orphan_probe.spin2:298` |
| §7.2 | `=>` and `=<` do not compile in Spin2 — and appear in published P2 example code | — |

⭐ **§7.1 is the strongest of these**, because it is not a gap but a **contradiction**: P2KB's
`COGSTOP` page states "Locks owned by cog are NOT released" and recommends releasing locks
before stopping. Our measurement says the lock is released. One of the two is wrong, and the
measurement is ours and repeatable.

---

# 9 · What this document does not cover

Stated plainly so nobody reads a silence as a claim:

- **§1.2's md5-across-arms check has no tooling behind it.** It is a discipline you perform by
  hand; nothing in `tools/` compares binary md5s across `-D` arms. Verified 2026-09-08 —
  the only `md5` uses in `tools/` are `check_doc_claims.sh:160` (hashing Markdown blocks) and
  an archived compiler benchmark.
- **§2.1's `DEBUG_COGS` default** (`%1111_1111`) is a compiler special-config default, not a
  value declared in this tree, so it is asserted from documentation rather than demonstrated
  from source.
- **§7.1 and §7.2 are measurements, not explanations.** No mechanism is asserted for either.

---

*Written 2026-09-08. Every claim above was checked against the tree on that date; file:line
references are to that state. ⛔ **The tree is the authority** — if a citation here disagrees
with the code, the code is right and this document is stale.*
