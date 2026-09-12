# The worker cog has been debug-enabled in every run of this campaign

**2026-09-12 · container-side · zero bench time · task «#182»**

This is the analysis crossing 38 is designed from. Everything in it was derived from
`--map`, `md5sum`, `cmp` and P2KB, against sources read but not modified while the bench
held custody of `src/` and `diagnostic-tests/`.

---

## 1 · What crossing 36 left on the table

Crossing 36 attributed the component: **the worker cog reproduces truncation**, with no
card and no streamer present — arm C truncated at 220 with zero corruption, and arm D
(worker + 224 KB DAT) truncated at 392 *and* corrupted, the damage confined to one table
entry, `txHexDigits[13]`. The buffer was exonerated properly rather than merely
un-convicted: a per-record hazard would have failed 50,000 records near-certainly.

It also left the rate: **6 of 6 on the worker arm**, against 17-25 % for a real export. So
the worker arm does not merely reproduce the fault, it appears to make it far more likely.

⭐ **That is the thing that changed the economics.** A 17-25 % event needing card, streamer,
driver and a 224 KB buffer became a ~90-second cardless run that fails every time.

What it did **not** produce is a mechanism, and it named one candidate it declined to test:
*"`DEBUG_COGS` becomes a candidate fix rather than a probe."*

---

## 2 · What P2KB says, and it is authoritative

`p2kbArchDebugInterrupt` (Propeller 2 Documentation v35, Rev B/C silicon, DEBUG INTERRUPT
section):

> Debug interrupts are enabled **per cog** via HUBSET. **A debug-enabled cog takes a debug
> interrupt on every (re)start from a COGINIT exercised upon it.**

and, on what that ISR does:

> Registers `$000..$00F` are saved at `($FF800 + !CogNumber << 7)` and the ISR image is
> loaded from `($FF840 + !CogNumber << 7)`.

Under limitations: *"Debug ISR hub access affects timing."*

`p2kbSpin2DebugMask` separates the two controls, and the distinction matters here:

| | level | controls |
|---|---|---|
| `DEBUG_MASK` | compile-time | whether `debug[N]()` generates any code at all |
| `DEBUG_COGS` | **runtime** | **whether a cog can trigger debug output** |

⛔ **The soak's worker arm calls `sd.start()`, which is a COGINIT on a second cog.** Under
`pnut-ts -d` — which `run_test.sh:323` always passes — that cog is debug-enabled unless
`DEBUG_COGS` says otherwise.

---

## 3 · The default is `$FF`, and nobody set it

**Measured, not recalled.** Building the soak's worker+buffer arm twice, once with
`DEBUG_COGS = %0000_0001` added and once without:

```
cmp -l P_BOTH.bin P_BOTH_NODBG.bin
   233 377   1          <- one differing byte: offset 233, $FF -> $01
```

**`DEBUG_COGS` defaults to `$FF` — all eight cogs debug-enabled.** Every run this campaign
has made, on every arm, has had the worker cog debug-enabled. That was never a choice
anyone made; it is the default nobody looked at.

---

## 4 · A candidate DISPROVEN in-container, so no run is owed to it

**Hypothesis:** arm D's extra 224 KB pushed the program's string constants into the top-of-hub
debug save area, and the debug ISR overwrote `txHexDigits[13]`.

**DISPROVEN by `--map`.** Hub is 512 KB (`$00000..$7FFFF`); the debug region is the last
16 KB, `$7C000+`. In the 224 KB arm:

| symbol | address |
|---|---|
| `TXT0` / `TXT1` / `TXEMITTED` (runtime-written LONGs) | `$3815C` / `$38160` / `$38164` |
| `TXHEXDIGITS` | `$38168` |
| `TXB64ALPHA` | `$38179` |
| whole image ends | ≈ `$3EF68` (257,768 bytes) |

`TXHEXDIGITS` sits about **278 KB below** the debug region. The image never reaches it.
The hypothesis is dead and costs no bench time.

⚠ **What the map did surface:** `txHexDigits` is immediately preceded by three LONGs the
program *writes at run time* — `txT0`, `txT1`, `txEmitted` — while the table itself is
never written by any code. `txHexDigits[13]` is at `$38175`, inside the LONG-aligned word
at `$38174`. **Labelled OPEN.** A neighbour overrun and a stray computed-address write both
predict this, and nothing here separates them.

---

## 5 · Why crossing 38's comparison cannot be confounded

Crossing 37 section B was going to spend a run deciding whether the power cycle or the
preceding completed run owns crossing 36's bimodal stop points (post-cycle 11/13/15/26,
pre-cycle 220/392), which were confounded because every pre-cycle arm followed completed
runs and everything post-cycle followed only hung ones.

⭐ **That question cancels rather than needing an answer.** Crossing 38 runs B1 and B2 back
to back in the same regime, so whatever owns the stop points acts on both arms equally and
the *difference* between them stays attributable.

And the difference is as small as a difference can be:

- Without `-D TX_NO_WORKER_DEBUG`, the patched source compiles **byte-identical** to the
  unpatched one — `md5 eeb04119d1a10b47987dfb19bbdaa0e6` — so every existing arm, including
  the one crossing 36 actually ran, is provably unperturbed.
- With it: **same 266,996 bytes**, `TXHEXDIGITS` still at `$38168`, `TXB64ALPHA` still at
  `$38179`, and **exactly one byte different in the whole image.**

⛔ **So the layout does not move, and the corruption experiment is not perturbed by the
truncation experiment.** Both faults are tested by the same pair of runs.

---

## 6 · What each outcome would mean

| B1 (repro) | B2 (`TX_NO_WORKER_DEBUG`) | verdict |
|---|---|---|
| truncates | clean ×3 | the worker cog's **debug participation** owns the fault, and `DEBUG_COGS` is the fix |
| truncates + corrupts | truncates, no corruption | the two faults **split** on debug participation |
| truncates | truncates alike | debug participation **eliminated**; the worker's hub traffic or its `LOCKNEW` owns truncation |
| clean | — | the 6-of-6 prior does not hold this session; stop, nothing after is interpretable |

⚠ **This analysis asserts no mechanism.** It establishes that a condition nobody chose has
been present in every run, that it is removable by one byte, and that removing it is
testable without disturbing anything else. Whether it *is* the cause is what the run decides.

---

## 7 · Provenance

- `p2kbArchDebugInterrupt`, `p2kbSpin2DebugMask` — P2KB, via `p2kb_get`.
- `--map`, `md5sum`, `cmp -l` over four soak builds compiled in a scratchpad copy, with
  `--cache-dir` pointed away from the tree; **nothing under `src/` or `diagnostic-tests/`
  was written**, the bench holding custody at the time.
- Crossing 36's results: `DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md`, session 147.
