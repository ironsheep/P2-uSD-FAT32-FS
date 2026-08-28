# ARCHIVED M1 — PRESERVED PRIMARY EVIDENCE (extracted 2026-08-28)

⛔ **Why this file exists.** The only raw transcript of the archived M1 measurement lives at
`tools/logs/SD_bus_capture_260826-024414.log`, and `tools/logs/` is **gitignored**. The single
git-protected copy was a transcription inside the bench run-notes. This preserves the
instrument's own lines, verbatim, in a tracked file — because the whole M1 question turns on
them and they were one `rm` from gone.

## The measurement (log `:324-330`, verbatim, timestamps stripped)

```
Cog0      channels identified FROM THE DATA: SCK = ch 1 (4_681 transitions), MISO = ch 2 (2_340)
Cog0      ratio x1000 = 2_000   (2000 = the forced 2:1)
Cog0      samples=2_340   total=23_400   mean x100 = 1_000 sysclks/100   (bit period 14)
Cog0      *** total and n are printed so the mean can be recomputed exactly; an
Cog0      *** integer mean alone would discard the sub-sysclk information.
Cog0      distribution, delay -> count:
Cog0        10 sysclks : 2_340
Cog0      *** THE RAW MEAN IS NOT THE LAUNCH DELAY. *** SD SPI is mode 0: the card
```

## ⭐⭐⭐ THE RIG IT WAS TAKEN ON — and this is the part no comparison has accounted for

```
Cog0    capture base=56  samples=32_768
Cog0    SKIP_PIN = P57  (SD_SCK is P61) <<< the skip counts edges HERE
Cog0    SCK_EDGE_SKIP = 700   xfrq = $$8000_0000   CS_ARM_NTH = 1   N_BLOCKS = 64
Cog1  INIT $0000_0FA8 $0000_B71E jump
Cog0    card up. hp=7  spi=25_000 kHz
Cog0    predicted SCK period = 2*hp = 14 sysclks
```

**Capture base 56**, so the 8-pin window is P56..P63 and the channels are:

| ch | pin | signal | path |
|---|---|---|---|
| 1 | P57 | SCK | ⭐ **through a jumper mirror from P61** |
| 2 | P58 | MISO | ⭐ **the card's own pin, read DIRECTLY** |

⛔ **The current four-mirror rig measures BOTH through equal-length stubs** — SCK at P53, MISO
at P50, uniform offset −8. That is a fundamentally different topology for a RELATIVE timing
measurement, and it has never been controlled for in any archive comparison.

⭐ **It also has the right sign.** The measured interval is (MISO change observed) − (SCK rise
observed). If the archive's SCK arrives LATE through its jumper while its MISO arrives
undelayed, the interval measures SHORT. Archive 10.000; current 11.50; difference +1.50 sysclks
= 4.29 ns at 350 MHz. ⚠ That is too long for pure wire propagation, but it is plausible as
loaded rise-time: the jumper adds a second pin's input capacitance to a `P_TRANSITION` output,
and a threshold crossing on a slowed edge moves by exactly this order. **Candidate mechanism,
right sign, plausible magnitude — NOT proven.**

## ⭐⭐ AND IT IS THE SAME QUESTION AS THE UNSERVED G3

G3 asks whether **the mirror reports what the wire does**. The M1 discrepancy is a
mirror-versus-direct difference by construction. G3 lost its method when A2.3 was withdrawn
(capturing P58..P61 perturbs the driver's streamer working set), so it is **unserved, not
satisfied** — and that gap is now blocking a real result rather than being a tidy-up item.

## Also settled by this transcript

⭐ `count 32_768 -> bits[15:0] = $0000_8000` — **a SINGLE XINIT, no chaining at all.** The
archive never went through the perpetual-`$FFFF` chain, which independently confirms why the
`LEGACY_CHUNK` control could not reproduce it: there was no broken chain to restore.

## Provenance chain, verified

Instrument → this log → `SOCKET-SHMOO-RUN-NOTES.md:16259-16265` (verbatim) → design doc →
sprint plan. Build `edbf18d`, driver `3765b2b`, roster `ca56c83`, PNut-TS v1.55.4, card
`$0000_0F14`, 350 MHz, hp=7, f_spi 25 MHz, fixture `$AA` × 512 at LBA 100_000.

⛔ **It is a real measurement, not a fabricated expectation.** In build `edbf18d`,
`wantSck`/`wantMiso` print ONLY on the refusal path, which returns before measuring; the
success line prints counting-loop results. A second, independent per-block routine in the same
run counted 4_672 against the identifier's 4_681 — a 9-count structural gap from per-block
re-initialisation. **Two routines cannot disagree slightly about a hardcoded constant.**

⚠ **But it is n = 1, never reproduced, and every later attempt disagrees.**
