# CRC conformance audit — every surface, against the specification

**Date:** 2026-08-29
**Driver:** `src/micro_sd_fat32_fs.spin2` @ `b6deeeb` (11,930 lines)
**Authority:** `DOCs/Specs/Part1PhysicalLayer.txt` — SD Physical Layer Simplified Spec v9.10.
Every spec claim below is a line-cited quote from that file. Nothing here is from recall.
**Method:** three parallel read-only surveys (command-CRC surface, data-CRC surface, spec
extraction), every load-bearing claim re-verified by direct read before it was written down.

---

## ⭐⭐ THE HEADLINE — THE AXIS WE HAD NOT DRAWN

**Every CRC finding on the punch list to date is host-side detection: *we computed a CRC and
dropped the result*.** All five C0/C1 items are that shape — `readSectors` ignoring a mismatch,
`probeDataCrc` caching an unvalidated sector, register CRCs read and discarded, no command CRC at
all, docs claiming validation that did not happen. C1 fixed them and the fixes are confirmed
landed (see *Strengths*).

**There is a second axis, and it had no entries: the card telling US it rejected our command.**

That channel is one bit — `COM_CRC_ERROR`, bit 3 of R1 — and the driver treats it as a **stale
status bit to be logged and walked past**. Five of the ten findings below (D1, D2, D4, D5, D7) sit
on that axis. It was invisible to the C0 cross-product because C0 asked *which computed-CRC paths
have an injection hook* — a question about our own arithmetic. The card's verdict on our
arithmetic was never enumerated.

⚠ **This axis becomes load-bearing exactly when the CRC sprint ships.** Today command-CRC checking
is off (`cmd_crc_on := FALSE`, `:10709`), so most of it is latent. `setCommandCRCChecking()` is a
**public shipping API** (`:2412`). The moment a user calls it, the driver starts receiving a signal
it does not act on — and D1 turns a rejected write command into 512 bytes pushed at a card that
never accepted it. **Turning the feature on makes the driver less safe than leaving it off.**

---

## 1. THE SURFACE INVENTORY — every place CRC is produced, consumed, or reported

Fourteen surfaces. The **Verdict** column is conformance against the spec, not code quality.

### 1a. Command CRC-7 — what we send

| # | Surface | Site | Behaviour | Verdict |
|---|---|---|---|---|
| 1 | CRC-7 computation | `:8509` `calcCommandCRC` | inline PASM2, poly `$09`, MSB-first, init 0, 40 bits, `(crc<<1)\|1` | ✅ **CORRECT — proven** |
| 2 | General command send | `:9152` `cmd()` → `:9199` | computes per frame, every command | ✅ conformant |
| 3 | Hand-built frames | `:10372` CMD12, `:10480` CMD13, `:11153` registers | all call `calcCommandCRC` | ✅ conformant |
| 4 | Deliberate corruption | `:10674` `^ CRC7_ONE_BIT_ERROR` | one bit, never bit 0 | ✅ correctly shaped |
| 5 | Stored CRC literals | — | **none exist**; `:641` says so deliberately | ✅ the C2 defect is gone |

### 1b. Command CRC — what the card tells us

| # | Surface | Site | Behaviour | Verdict |
|---|---|---|---|---|
| 6 | R1 bit 3 in the probe | `:10691` | `resp & R1_CRC_ERROR` → `CRCP_ENFORCES` | ✅ the **only** decision made on bit 3 anywhere |
| 7 | R1 bit 3 on CMD24 | `:9854` | in `R1_STALE_MASK`, "stale bits, proceeding" | ⛔ **D1** |
| 8 | R1 bit 3 on CMD16 (init) | `:9074` | same mask, observability-only by stated policy | ⚠ **D1 (minor limb)** |
| 9 | R1 on CMD17 | `:9322` | **return value discarded entirely** | ⛔ **D4** |
| 10 | Probe control frames | `:10601` | `R1_FATAL_MASK = $64` — **excludes bit 3** | ⛔ **D2** |
| 11 | Multi-byte responses | `:8957` R7, `:9029` R3 | fixed-width read; no truncation handling | ⚠ **D5** |

### 1c. Data CRC-16

| # | Surface | Site | Behaviour | Verdict |
|---|---|---|---|---|
| 12 | Read, single | `:9460`/`:9470` | compare, retry ×3, `E_CRC_ERROR` | ✅ conformant |
| 13 | Read, multi | `:9619`/`:9633` | stop stream, short count → `E_CRC_ERROR` | ✅ **fixed in C1** |
| 14 | Write, both | `:9981`/`:10169` | computed and appended | ✅ conformant |
| 15 | Data response token | `:10298` mask `$1F`, `:10022` decode | three outcomes distinguished | ✅ conformant |
| 16 | Data response, multi | `:10187` mask `$0F` | CRC-error and write-error **collapsed** | ⚠ **D9** |
| 17 | Data error token | `:9349` | decoded (DEBUG only); 3 of 4 waits don't decode | ⚠ **D9 (minor)** |
| 18 | Register CRCs | `:11185`/`:11092` | read **and validated**, retry ×2 | ✅ **fixed in C1** |
| 19 | `probeDataCrc` cache tag | `:10803-10812` | per-arm; mismatch → `sec_in_buf := -1` | ✅ **fixed in C1** |
| 20 | `probeSpiCeiling` cache tag | `:10948` | **rejected bytes left tagged valid** | ⛔ **D3** |
| 21 | CID internal CRC-7 | `:720` `cid_t.crc` | declared, never read | ✅ spec does not require it (see §3) |

---

## 2. WHAT THE SPECIFICATION ACTUALLY REQUIRES

The five quotes that decide the findings.

**a) In SPI mode a CRC-failed command is REJECTED — and still answered.** `:27790-27796`
> "Unlike the SD Memory Card protocol, in the SPI mode, the card will always respond to a command.
> The response indicates acceptance or **rejection** of the command. A command may be rejected in
> any one of the following cases: … - CRC check failed."

⛔ **This overrides §4.6.1** (`:9908`, "the card does not respond and the command is not executed"),
which is SD-mode. A driver written from §4.5/§4.6 alone implements the wrong behaviour. But the
operative half survives the override: **rejected means not executed.**

**b) The bit means *this* command, not a leftover.** `:28908`
> "Communication CRC error: The CRC check of the **last command** failed."

**c) Default is CRC OFF, and only two commands are exceptions.** `:27482`, `:27480-27481`, `:27492`
> "The SPI interface is initialized in the CRC OFF mode in default."
> "In the CRC OFF mode, the CRC bits of the command are defined as 'don't care'…"
> "The CMD8 CRC verification is always enabled… If CRC error is detected, card returns CRC error in
> R1 response regardless of command index."

⭐ And CMD0 is **not** a permanent exception — `:27488-27489`: *"After the card is put into SPI mode,
CRC check for all commands including CMD0 will be done according to CMD59 setting."* Only the
mode-switching CMD0 must carry `$95`.

**d) Enable CRC before ACMD41.** `:27491`
> "Host **should** enable CRC verification before issuing ACMD41."

**e) A multi-byte response collapses to one byte on a CRC error.** `:28894-28896`
> "Multiple bytes responses are defined in SPI mode but the card outputs **only first byte**
> (equivalent to R1) when Illegal Command Error or Command CRC Error is indicated in it."

---

## 3. SPEC SILENCES — what we are *not* obliged to do

Recording these because they bound the audit. Each was searched for and is genuinely absent.

- **No requirement that the host verify CRC-16 on received data blocks.** The card has no channel to
  report it — the data error token (`:29070-29079`) has **no CRC bit**. Read-path CRC verification is
  entirely a host-chosen safety net. *Our doing it is a strength beyond the spec, not compliance.*
- **No requirement to verify the internal CRC-7 of CID/CSD on read.** `:22933` requires only that a
  host **recalculate** it when writing a modified CSD via CMD27. ⭐ **`cid_t.crc` being unread is
  therefore NOT a defect** — worth recording, because it looks like one.
- **No general host retry policy for CRC errors.** Only two obligations exist anywhere: CMD12 on a
  multi-block write error (`:29047`) and a **power cycle** on CMD6 status-data CRC error (`:13148`).
- **⚠ No statement of what CRC state the card is in after a post-SPI-entry CMD0.** A genuine gap and
  a real risk for us: if a recovery path re-issues CMD0 while CRC is on, the spec does not say
  whether the CMD59 setting survives. `recoverToIdle()` is the path to check.
- **No reference CRC value for CMD8 in the spec.** Our `$87` is correct, but it is validated by our
  own two implementations, not by the document.

---

## 4. DEFECTS AND DIVERGENCES

### ⛔ D1 — `COM_CRC_ERROR` is classified as a stale bit, and a rejected write proceeds anyway

`R1_STALE_MASK = $1B` (`:635`) includes `$08`. At `:9846-9856`, `writeSector` checks
`R1_FATAL_MASK` (which excludes bit 3), then:

```spin2
if resp & R1_STALE_MASK
  DEBUG[CH_SECTOR]("  [writeSector] CMD24 warning: R1=", uhex_byte_(resp), " (stale bits, proceeding)")
sp_transfer_8($FE)                      ' data start token — to a card that rejected CMD24
```

Then 512 bytes and a CRC-16 go out. Per §2(a) a CRC-rejected command **was not executed**, so the
card is not in a receive-data state; per §2(b) the bit is about *this* command, not a leftover.

⭐ **The driver's own constant comment says so** — `:633`: *"Bit 3: the card rejected this frame's
CRC-7."* It is documented as a live rejection and then placed in a mask whose semantics are
"proceed".

- **Severity:** LATENT today (CRC off by default); **LIVE via the public `setCommandCRCChecking()`**.
- **Same class, lesser limb:** `:9074` CMD16 during init — but that one is explicitly
  observability-only by stated policy, so it is a comment fix, not a behaviour fix.
- **Fix shape:** bit 3 must leave `R1_STALE_MASK`. It is not stale; it is the card's rejection.

### ⛔ D2 — the probe's control frames are blind to the bit the probe exists to detect

`:10601`:
```spin2
bAccepted := (cmd_r1_ms >= 0) AND ((resp & R1_FATAL_MASK) == 0)   ' $64 = bits 2,5,6 — no bit 3
```

Used twice: step 3 (`:10666`, *did a known-good frame survive under checking?*) and step 5
(`:10704`, *did the card come back after CMD59(0)?*). **A frame the card rejected with
COM_CRC_ERROR is reported ACCEPTED.**

Consequences: `CRCP_BROKE` and `CRCP_NO_RESTORE` are both under-detectable, and `:10709` sets
`cmd_crc_on := FALSE` unconditionally — so the driver can record "CRC is off" while the card still
has it on. The verdict step (`:10691`) checks bit 3 correctly; **the two control steps use a weaker
predicate than the step they bracket.**

⚠ This is the *"measure both limbs"* rule applied to the probe itself. The probe was built to prove
a card enforces; two thirds of its own scaffolding cannot see enforcement.

### ⛔ D3 — `probeSpiCeiling` leaves bytes it just rejected cached as a valid sector 0

`:10930-10941`, per sample: `sec_in_buf := -1` → `readSector(0, BUF_DATA)` → compare against
`truth_crc`. It runs **only on `CW_NO_DATA_CRC` cards** (`:10864`), where `readSector`'s CRC check
is always skipped (`:9457`) — so `status == 0` always, and `:9500` commits `sec_in_buf := 0`. On
`cand_crc <> truth_crc` the loop quits. Cleanup at `:10948` clears **only** `fat_sec_in_buf`.

Result: `buf` holds bytes the probe itself rejected as corrupt, tagged as a valid sector 0, and
`probeSpiCeiling` runs at `:9129` — before `do_mount` reads the MBR.

⭐ **The sibling path already knows to do this** — `:7264`:
> `sec_in_buf := -1   ' buf holds the suspect-speed bytes -- must not stay cached as valid`

**This is the same defect C1 just fixed in `probeDataCrc`, in a path C1 did not look at** — the C0
audit predicted the class would recur, and this is the recurrence. It lands on exactly the
counterfeit cards (the asdfg Lerdisk / Cloudisk) that carry `CW_NO_DATA_CRC`.

### ⛔ D4 — `readSector` discards CMD17's R1 entirely

`:9322` — `cmd(CMD17, sector << hcs)` as a bare statement. Only `cmd_r1_ms < 0` is consulted. Not
just CRC: **illegal command, address error and parameter error are all invisible** on the driver's
most-used read path. `readSectors` checks CMD18 strictly (`:9561`, `resp <> $00`).

A card that answers CMD17 with `$08` proceeds to the token wait as if accepted.

### ⚠ D5 — no truncated-response handling

Per §2(e), on a Command CRC Error the card sends **only R1**. The driver reads R7 (CMD8, `:8957`)
and R3 (CMD58, `:9029`) as fixed-width.

⚠ **Consequence corrected from the naive reading:** in SPI the host supplies the clock, so the extra
reads return `$FF` filler — **there is no bus desynchronization**. The real consequence is
*misclassification*: `resp` becomes `$FFFFFFFF`, the echo test at `:8971` fails, and an SDHC card is
treated as **Ver 1.x** with the HCS bit cleared. Latent while our CMD8 CRC is correct — and CMD8's
CRC is checked unconditionally per §2(c), so this is the one place a CRC-7 regression would bite
even with CMD59 off.

### ⚠ D6 — CMD59 is never enabled before ACMD41 (known, reasoned divergence)

Spec `:27491` says the host *should* enable CRC before ACMD41. `probeCommandCrc()` runs at `:9115`
(step 10.5) — after CMD0, CMD8, CMD55/ACMD41, CMD58 and CMD16 — and restores CRC to off.

**Not filed as a defect:** it is a "should", and `:10637-10643` records that pre-ACMD41
normalization was considered and deliberately rejected. Listed so the divergence is a decision on
the record rather than drift.

### ⚠ D7 — `CC_CRC_SUPPORTED` survives a `NO_RESTORE` verdict

`:10693` grants the capability bit; `:10705` overwrites `cmd_crc_probe := CRCP_NO_RESTORE` but never
clears it. `getCommandCRCProbe()` and `cardCapabilities()` then disagree about the same card — and
`:452` documents `NO_RESTORE` as *"Overrides the verdict because it is the fact you need first."*
It overrides one reporter and not the other.

### ⚠ D8 — CMD6 status CRC: spec says power cycle, we retry

`:13148` — *"If CRC error occurs on the status data, the host should issue a power cycle."* This is
the **strongest host-side CRC obligation in the document**. The driver treats a CMD6 switch-status
CRC failure as an ordinary `E_CRC_ERROR` with `MAX_REG_CRC_ATTEMPTS = 2` (`:11049`).

⚠ Carried into SPI by `:27824-27827`, which incorporates §4.3.10 with two named exceptions, neither
of them the CRC rule. **Needs a decision, not a silent divergence** — a power cycle is not something
this driver can do, so the honest options are to escalate the error or to record the divergence.

### ⚠ D9 — write-path token decoding is inconsistent

`writeSector` (`:10022`) distinguishes `$0B` CRC-error from `$0D` write-error. `writeSectors`
(`:10187`, mask `$0F`) collapses both into `failure_path := 2`. Impact is diagnostic only — both
paths send `$FD`, wait busy, run CMD13 and zero the count, which **is** spec-conformant termination
for SPI. Similarly, only 1 of 4 data-token waits decodes the data error token, and that decode is
DEBUG text with no effect on the returned status.

### ⚠ D10 — the injection-hook gap, extended

Extending C0's cross-product to this axis. No hook exists for:
`writeSectors` write-CRC corruption · any specific data-response token (`$0B` vs `$0D` unreachable) ·
any data error token · `readSectorSlow`'s comparison · `probeSpiCeiling`'s ground-truth compare ·
`checkRegisterCRC`'s placeholder arm · **and nothing can force an R1 with bit 3 set on an ordinary
command** — which is precisely why D1 and D4 were never caught.

---

## 5. STRENGTHS — verified, not assumed

1. ⭐ **The CRC-7 implementation is provably correct.** A bit-exact Python model of the `:8552-8570`
   PASM loop was checked against an independently written canonical CRC-7 across **512 frames
   (64 opcodes × 8 arguments): zero mismatches** — and against 8 published reference bytes including
   the spec's own `0x95` for CMD0 (`:27487`) and `$87` for CMD8. `$C7` for ACMD51 and `$65` for
   CMD55 both confirm the C2 defects are gone. `tools/test_cmd_crc.py` independently interprets the
   same PASM block, so this is now checked by **three** implementations and needs no card.
2. ✅ **`CRC7_ONE_BIT_ERROR = $02` is correctly shaped** — flips exactly one CRC bit and never bit 0,
   so the frame stays correctly framed and the card can only object to the CRC. Verified.
3. ✅ **The probe has a real negative limb.** It sends a deliberately wrong CRC and requires
   *rejection*. `CRCP_NO_ENFORCE` exists precisely to catch a card that takes CMD59 and checks
   nothing — the false-positive guard this project has shipped inverted once before.
4. ✅ **All five C1 fixes are confirmed landed** by direct read: `readSectors` stops the stream and
   the caller sees `E_CRC_ERROR`; `probeDataCrc` assigns its cache tag per-arm; register CRCs are
   validated with retry; docs corrected.
5. ✅ **Data-response handling in `writeSector` is fully conformant** — `$1F` mask, format validation,
   all three outcomes distinguished.
6. ✅ **`writeSectors` termination is correct and well-reasoned — and now SPEC-CONFIRMED.** `$FD`
   stop-tran, busy wait, CMD13, count zeroed. The `:10233` comment records a prior bug where a
   rejected CMD25 returned a partial count that read as success.
   ⛔ **RETRACTED 2026-08-29 — AN EARLIER REVISION OF THIS REPORT CLAIMED THIS WAS RESOLVED IN THE
   DRIVER'S FAVOUR. IT IS NOT. The claim was that spec `:29047` (*"the host **shall** stop the data
   transmission using CMD12"*) was SD-mode wording that had leaked into section 7. That was an
   inference from finding an SD-mode twin at `:11888` (section 4.7.4), and it is wrong: `:29047`
   sits in **7.3.3.1 Data Response Token** — verified by walking the section headings above it —
   which is SPI-only text standing on its own.**
   **The spec is internally inconsistent inside section 7.** `:27662` (7.2.4) and `:28811`
   (Table 7-4 note 2) both say the Stop Tran token terminates a multi-block write, unconditionally
   (*"whether the pre-erase (ACMD23) feature is used or not"*). `:29047` says CMD12, specifically
   for the **error** case, and says **shall**. The driver follows the first pair and sends `$FD`
   on every path including the error path. For *normal* termination it is unambiguously correct.
   For the *error* case it diverges from the stronger modal, and **a decision is owed after all** —
   on a card implementing `:29047` literally, a rejected block could leave the CMD25 state machine
   un-terminated, with the following `waitBusyComplete` and CMD13 running against a card still in
   receive-data state. ✅ The read side is unaffected and correct: `:27570` / `:29072` both name
   CMD12 for multi-block read, and `readSectors` sends it on the non-CMD23 path.

---

## 6. WHAT TO DO — ordered

| | Item | Why this rank |
|---|---|---|
| 1 | **D1** — take bit 3 out of `R1_STALE_MASK`; act on it at `:9854` and `:9322` | The only one that corrupts a card. Gates shipping `setCommandCRCChecking()` |
| 2 | **D2** — give `cmdCrcControlAccepted()` a bit-3-aware predicate | The probe cannot be trusted until this is fixed; every catalog result depends on it |
| 3 | **D3** — add `sec_in_buf := -1` to `probeSpiCeiling` cleanup | One line; live now on counterfeit cards, no CMD59 needed |
| 4 | **D4** — check CMD17's R1 | Most-used path in the driver; wider than CRC |
| 5 | **D10** — an injection hook that forces R1 bit 3 on an ordinary command | Without it D1 and D4 cannot be red-green tested |
| 6 | **D8** — decide the CMD6 power-cycle divergence | A decision, not a fix |
| 7 | **D5, D7, D9** | Correctness-adjacent; none corrupt data |
| 8 | **D6** | Already a recorded decision; re-affirm or revisit |

⛔ **A release-gate note.** D1 and D2 both sit between the driver and the C5 catalog scan. The scan
asks each card *"do you enforce command CRC?"* — and D2 means two of the probe's three steps cannot
see the answer. **Running C5 before D2 is fixed produces a catalog whose negative results are
uninterpretable**, which is the same failure C2 was sequenced to prevent.

---

## 7. METHOD AND ITS LIMITS

Three read-only surveys ran in parallel over the driver's command-CRC surface, its data-CRC surface,
and the specification. Every claim reproduced here was re-read at its cited line before being
written down; the CRC-7 correctness claim was established by independent computation rather than by
reading. Two agent claims were **corrected** in this pass: the truncated-response consequence is
misclassification and not bus desynchronization (§D5), and `cid_t.crc` going unvalidated is **not**
a defect because the spec never requires it (§3).

**Not covered:** nothing here was run against hardware. Whether any real card exhibits D1's failure
is unmeasured — it is derived from source and spec, exactly as C1's red-green predictions were
before the bench measured them. **The claims in §4 are structural, not demonstrated**, and by this
project's own rule a test never seen to fail is indistinguishable from a test that cannot.

---

# 8. RECOVERY CONFORMANCE — added 2026-08-29 after Stephen asked the question this report had not

⛔ **THE ORIGINAL AUDIT DID NOT COVER RECOVERY, AND THAT WAS A REAL GAP.** Sections 1–7 trace
*detection* (do we notice?) and *propagation* (does the caller hear?). They never ask whether what
the driver does **after** detecting is what the standard requires. Those are different questions,
and the second is the one whose wrong answer contaminates the **next** operation rather than merely
losing the current one. Stephen's question: *"did the analysis prove that our recovery is correct
with respect to the standard?"* — it had not.

Ten recovery paths audited against section 7. Verdicts below; every load-bearing claim re-read.

## ✅ Conformant, or in spec silence

- **`readSector` CRC retry** (`:9319-9481`) — the 512 bytes and both CRC bytes are fully clocked in
  *before* validation, so the card has completed its transaction and a fresh CMD17 is a legal next
  transaction. The spec imposes no host duty for single-block read recovery. **SPEC-SILENT — our
  policy is unconstrained and defensible.**
- **Register CRC retry** (`:11085-11090`) — same structure, same reasoning. **CONFORMANT.**
- **The 8-clock rule** (`:9822-9828`) — satisfied, but *by accident of structure*: the rule is
  conditioned on *"before shutting down the clock"*, this driver never stops SCK, and every command
  entry pre-clocks 8+ bits with CS high (`:9195`, `:10470`, `:11148`). Section 7 never restates the
  rule. Failure exits drop CS with no trailing clocks and that is **not** citable as non-conformant.
- **Cache tags across every abort** — audited clean. `readSector` commits only after all checks
  (`:9499`); write paths invalidate up front; `readSectors` touches no tags.

## ⛔ Recovery defects

**R1 — `readSectors` CMD23 branch misreads an early abort as a card fault.** `:9661` clocks one byte
and treats `resp <> $FF` as *"card didn't honor CMD23 auto-stop"*. After a CRC abort the card is
**still streaming by construction** — we stopped early, it did nothing wrong. `:9666` then sets
`cmd23_supported := FALSE`, which only a remount restores. **One transient wire error permanently
demotes CMD23 for the mount.** And `CC_CMD23_SUPPORTED` (`:10579`) is never cleared, so
`cardCapabilities()` keeps advertising it while `isCMD23Supported()` returns FALSE.

⭐ **THIS IS A CLASS, NOT AN INSTANCE — it is structurally identical to D7** (`CC_CRC_SUPPORTED`
surviving `CRCP_NO_RESTORE`). Those are the **only two capability bits the driver publishes, and
both can disagree with the internal state they mirror. 2 of 2.**

**R2 — the same branch, when the streaming byte happens to be `$FF`.** `$FF` is an ordinary data
value and the *likely* one over a zero- or `$FF`-filled region. Then no CMD12 and no recovery runs,
and `:9669` drops CS on a card still executing CMD18. `checkCardStatus` at `:9673` immediately
reselects it and sends CMD13 into an active data stream; the R1 scan (`:10487`) latches the first
byte with bit 7 clear — **a data byte misread as R1**. The read is judged good or bad on a coin
flip and the bus stays desynchronised into the next command.

**R3 — `writeSector` `$0D` Write Error drops CS with no busy wait and no CMD13** (`:10029-10041`;
the busy wait at `:10046` and CMD13 at `:10068` are both gated on `status == SUCCESS`). The spec is
explicit that this does not stop the card — `:27717-27719`: *"While the card is busy, resetting the
CS signal will not terminate the programming process… If the card is reselected before the
programming is finished, the DataOut line will be forced back to low and **all commands will be
rejected**."* And `$0D` is the exact response for which `:29048` names CMD13 (*"the host may send
CMD13 in order to get the cause of the write problem"*) and `:27656` recommends it. **Consequence:
the next command meets a still-programming card and is rejected — surfacing as a spurious failure
attributed to an unrelated later operation.**

**R4 — the `$FD`-vs-CMD12 divergence on the error path.** See the retraction in §5 item 6, **and then
the correction below, which supersedes both.**

⛔ **SUPERSEDED 2026-08-31 — THE "INCONSISTENCY" IS A MISREADING, AND THE SPEC IS CONSISTENT.**
`:27662` (7.2.4) describes **normal** termination, and its next sentence handles the error case by
naming **ACMD22**. `:28811` (Table 7-4 note 2) reads *"whether the pre-erase (ACMD23) feature is used
or not"* — **that clause qualifies pre-erase**, not error state, and the note sits on the ACMD23 row.
Neither citation speaks to the error path. `:29047` (7.3.3.1) does, and says **shall… CMD12**.

So there is no contradiction to adjudicate: **Stop Tran for normal termination, CMD12 for the error
case.** The driver diverges on one path only — `writeSectors()`'s `failure_path := 2`, whose comment
cites 7.3.3.1 as its authority for doing the opposite of what 7.3.3.1 says.

**Fix approved by Stephen 2026-08-31**, on the explicit understanding that this is a conformance
argument with **no card behind it** and a verdict that has flipped three times on re-reading alone.

**R5 — `recoverToIdle()`'s success criterion is unmeasurable** (`:10440`). It sends **no commands
at all** — 80 to 240 clocks with CS high, then `pinr(miso)`. The code documents the flaw itself at
`:10430-10439`: `initSPIPins` has overwritten `P_HIGH_15K`, `P_SYNC_RX` sets no pull bits, and
`:27718` tri-states a deselected card's DataOut — so **a `1` here has no configured mechanism behind
it.** All three callers (`:9683`, `:10211`, `:10222`) treat a `0` return as "card is idle again"
when nothing was established. Already punch-listed; the driver's own comment warns against fixing it
without measuring both limbs.

**R6 — ACMD22 is absent and the well-written count is discarded** (`:10240` sets `sectors_written :=
0`). Both `:29049` and `:27664` name ACMD22 (SEND_NUM_WR_BLOCKS) as how a host learns how many
blocks actually landed. **Consequence: a retry rewrites blocks the card already programmed** —
harmless for idempotent data, wrong for any caller reasoning about progress.

## ⚠ The highest-leverage unaudited exit

**`cmd()`/`cmdWithCRC` R1-timeout** (`:9224-9228`) — `pinh(cs)`, return, `cmd_r1_ms := -1`. No
recovery clocking, no resync. For CMD17/18/24/25/55 the *success* path deliberately leaves CS
asserted. **A card that is merely slow rather than dead may deliver its R1 and then its data block
after the driver has given up**, and nothing on this path drains the bus. The spec is **SILENT** on
resynchronising after a command timeout, so this is ours to design.

## Busy-handling summary — failure paths only

| failure exit | busy wait? |
|---|---|
| `writeSector` dresp rejected (`$0B`/`$0D`/unknown) | ⛔ **no** — gated out at `:10043` |
| `writeSector` dresp timeout | ⛔ no (`:10015`) |
| `writeSectors` path 1 (no dresp) | ⛔ no — straight to `recoverToIdle()` |
| `writeSectors` path 2 (rejected) | ✅ yes, after `$FD` |
| `sendStopTransmission` R1 error | ⛔ no — **and returns with CS still asserted** (`:10406`) |
| `do_erase_block` R1 failures | ⛔ no — an erase in progress is busy per `:27727` |

## New spec silences this pass established

- **Whether CMD0 clears the CMD59 setting — CONFIRMED SILENT.** `:27488-27489` treats CMD0 as
  *subject to* the CMD59 setting, never as resetting it. No recovery path currently sends CMD0, so
  no divergence exists today — but **any future recovery that adds CMD0 would silently desynchronise
  `cmd_crc_on` from the card, and the spec gives us no way to detect it.**
- **"Deassert CS and clock" as an abort primitive** — never sanctioned nor forbidden. `:27717` only
  tells us what it does *not* accomplish. `recoverToIdle()` operates entirely inside that silence.
- **Retry counts, backoff, clock counts** — no numbers anywhere in section 7.
