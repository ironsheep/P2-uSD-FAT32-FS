# The export loop did not exit — it stopped inside

**What this is.** Container-side analysis of crossing 34 run 1, the first truncation ever observed
with a wire-level dump. No bench time was used to produce it; every number is read from artifacts
already on disk. It narrows the truncation fault from "something goes wrong" to a specific,
small region of control flow.

⛔ **Scope: this is about TRUNCATION only** — the fault that stops the export. It is a **different
fault from the byte expansion and the trailer cut**, which crossing 33 measured on the **other side
of the wire**. See `EXPORT-SYMPTOM-SET-2026-09-07.md`; conflating them was easy while every
observation came from the decoded log alone, and it is no longer excusable.

---

## 1. What run 1 measured

Verified twice — the bench's parse and mine, independently, both reconciling to the dump's own
declared byte total of **65 337**:

| | |
|---|---|
| records on the **wire** | **351**, last seq `00015E` |
| records in the **log** | the same |
| `[[CAP-END]]`, `[[CAP-DONE]]`, `END_SESSION` on the wire | **none** |
| last bytes on the wire | `…09PT09P 59F3` — **a complete record, CRC and all** |

**Nothing was lost after the wire.** The producer stopped, with 2 039 records still to emit.

---

## 2. ⭐⭐⭐ THE LOOP DID NOT EXIT, AND THAT IS DECISIVE

`exportCapture()`'s trailer is emitted **immediately** after the emit loop closes — no branch, no
condition, the next statements in the method:

```
    repeat while offset < nBytes
        ...
        capEmitLine()
        ...
        offset += chunk
        seqNo++

    capPutStr(@capEnd)          ' <-- the very next thing that runs
    ...
    capEmitLine()
```

⛔ **So if the loop had ended for ANY reason — completion, or `offset`/`chunk` corrupted to a large
value — `[[CAP-END]]` would be on the wire.** It is not.

⭐ **That eliminates the whole "a corrupted loop variable ended it early" family in one step.** It
also eliminates a normal return followed by a silent `finish()`, because `finish()`'s output and
`END_SESSION` are absent too. **Execution never reached the statement after the loop.**

---

## 3. Where inside the loop, bounded from both sides

**From below:** record 351 arrived **complete on the wire**, CRC `59F3` and its line ending. So
`capEmitLine()` — and the `debug()` inside it — **fully succeeded** for record 351.

**From above:** **zero bytes of record 352 reached the wire.** Not a partial record, not a stray
character. Nothing.

So the stop is in the window between one successful `debug()` returning and the next one putting
its first byte on the wire. In that window the code does:

| step | what it is |
|---|---|
| the CRC-32 accumulation loop, 96 iterations | pure hub arithmetic |
| `offset += chunk`, `seqNo++` | arithmetic |
| the alphabet re-check, every 64 records | pure hub arithmetic (**not** at 351 — 351 is not a multiple of 64) |
| next record's assembly: `capPutStr`, `capPutHex`, `capPutB64`, `crc16Line` | pure hub arithmetic |
| `capEmitLine()` → `debug(zstr_(@capLine))` | ⭐ **the only step that touches anything but hub RAM** |

⭐⭐ **A cog does not stop doing arithmetic.** Every step but the last is computation over hub
memory with no hardware interaction, no wait, and no branch that can leave the method. **The only
step in the window that can block, and the only one that involves the debug mechanism, is the
`debug()` call itself.**

⛔ **What this does NOT establish.** It does not name a mechanism inside `debug()`, it does not
distinguish "the cog blocked" from "the cog stopped", and it does not rule out an interrupt that
did not return — the debug ISR is the highest-priority interrupt and can pre-empt any code
including other ISRs, so it can halt a cog mid-arithmetic without any code path doing so. **Those
three are the live set.**

---

## 4. ⭐ THE DISCRIMINATOR, AND IT NEEDS NO CARD AND NO POWER CYCLE

**Blocked and stopped look identical from the transcript — both are silence.** ⚠ `«#167»` already
recorded that every "whole-chip stall" verdict in this campaign was **inferred from silence and is
unsafe**; a cog emitting one character per 98 s was read as dead. We must not repeat that by
inferring a mechanism from an absence.

⭐⭐ **A second cog can tell them apart, and there is already one running.** The driver's worker cog
spins on a hub read for the whole export (`micro_sd_fat32_fs.spin2:5677`) and is otherwise doing
nothing. Have the exporting cog bump a hub counter each record, and have the worker watch it:

- exporter's counter **stops** while the worker still runs → **the exporting cog halted.** The chip
  is fine, and the fault is in that cog's own execution or its debug path.
- **both** stop → chip-wide, and a different investigation entirely.
- exporter's counter **keeps advancing** while nothing reaches the wire → the cog is running and
  `debug()` is silently discarding, which is a third mechanism nobody has proposed.

That is a cheap, purely additive instrument, it is off the timed path, and it converts a silence
into a measurement. ⛔ It changes no behaviour and must be built and proven container-side before
any bench time is spent on it.

---

## 5. ⚠ AN ASSUMPTION WORTH RE-TESTING — the failure may not be memoryless

The campaign has carried `p ≈ 0.00022 per line`, memoryless. The ten truncation points on record —
**11, 12, 148, 259, 351, 588, 886, 966, 1594, 1701** — do not sit comfortably with that:

| | constant hazard predicts | observed |
|---|---|---|
| share of failures before line 400 | **21%** | **50%** (5 of 10) |
| median failure point | ~1 039 | **588** |

⭐ Failures cluster **early**, which a constant per-line hazard does not predict.

⛔ **This is an observation, not a finding, and I am not upgrading it.** n = 10; the runs are
heterogeneous in arm and in vehicle vintage, so pooling them into one hazard was already
questionable; and two of the points (11 and 12) come from the same arm and may not be independent
samples at all. ⭐ What it does say is that **"memoryless at p=0.00022" should be re-derived rather
than re-quoted** — it is currently doing load-bearing work in run-length estimates it may not
support.

---

## 6. What follows

⭐ **The rate question is now the less valuable one.** Crossing 34's A/B could not measure its
variable: the baseline was collected one-power-cycle-per-run and the arm was run back-to-back, and
run 1's hang armed the state that killed runs 2 and 3, so the samples were not independent.

⛔ **BUT "REPEATING IT COSTS TWELVE POWER CYCLES" IS WRONG, AND I WROTE IT BEFORE CHECKING.**
Stephen challenged it and the evidence is against me. **Two separate questions were collapsed:**

| question | answer |
|---|---|
| Was the 26-run baseline collected one-cycle-per-run? | **Yes** — session 146, fourteen power cycles. So a back-to-back arm is **not comparable to it** |
| Does every run **need** a cycle? | ⛔ **No.** Crossing 33 ran **four back-to-back with no cycles and all four completed** — and run 5's observer gate matched all seven earlier captures with byte-identical `srcmir`, so those runs were trustworthy as well as successful |

⭐⭐ **What the two crossings actually show is that a cycle is a RECOVERY action, not a
PREPARATION.** Crossing 33: four clean runs, no cycles, no contamination. Crossing 34: one hang,
and the next two runs died. **The cycle is owed after a lock, not before every run.**

⚠ **And `«#167»`'s "one good run per power cycle" came from a DIFFERENT, PARKED phenomenon** — the
98-seconds-per-character board artifact, whose re-entry conditions have not been met. Carrying its
recovery rule into every bench run everywhere is over-applying a measurement from a condition that
is not currently present.

⭐ **So the real cost is roughly one cycle per FAILURE, about four in a twelve-run arm at the
observed rate — not twelve.** And it lands at exactly the moments the arm would pause anyway, since
a failure is a data point to examine. ⭐⭐ It also *improves* the A/B rather than merely cheapening
it: cycling after each failure is what makes the samples independent, which is the assumption
crossing 34 broke.

⭐⭐ **This analysis gives a sharper question than a rate would have**: *what halts a cog between
one successful `debug()` and the next?* That is answerable with the second-cog witness in §4, which
costs no card, no power cycle, and no bench time to build.
