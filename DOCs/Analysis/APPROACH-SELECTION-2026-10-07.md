# Approach selection — how to find the code shape, weighed

**Task:** «#208», «#205». **Date:** 2026-10-07. **Why:** Stephen — *"you've identified one approach find more, then
weight them and let's decide - remember our matrix of symptoms and instrumentation... factor this in too."* Inputs:
`UNIFIED-SYMPTOM-CAUSE-MAP-2026-10-07.md` (27 rows × 16 changes), `KNOWN-GOOD-DIFF-2026-10-07.md`, crossings 69-76.

## 0 · What the matrix now says (it changes the weighting)

1. **The shape is in code v1.7.0 and today SHARE.** The certified v1.7.0 tree — byte-identical under every compiler
   that could have certified it — died in 2 of 4 runs (c76). The driver diff (P1-P8) and the 08-30 harness (H1-H3)
   are not necessary. **They can still be RATE or RESHAPE factors** (the matrix's S7, S25), not the cause.
2. **Almost all prior evidence is confounded.** Every E2 log (≥ 09-19) was taken with the capture wires on the SD
   lines (R7, confirmed c75); every earlier log is in E1 (the compiler fold that drove P32-P63). **The only clean
   evidence is crossings 75-76 (wires off, E2).** Under clean conditions the symptom set PERSISTS: cog 0 hung/left its
   top method (S21), silent suites (S7), decimal floods (S8/S17), a static block overwritten (S5), P14+P15 moved (S20),
   suite cog STOPPED ×6 and the worker leaving `fs_worker()` (S1). So the rows are real, not artifacts of the wires.
3. **Instruments raise the rate** (S25: 4→19→22 with a busier observer; c50 with the phase marks). So any approach
   that adds a busy cog or hub traffic to the subject risks manufacturing the next symptom. **Least implementation in
   the subject is a hard constraint, not a preference.**
4. **Every death shape passes through the debug output path** (S7 silence, S8/S17 floods, S21 "running but not
   polling"). D0 — the debugger as a resource every cog shares (`LOCK[15]`, one save buffer, P62/P63) — is the one
   shared mechanism the matrix has never tested.

## 1 · The candidates

Scored 1 (poor) to 5 (best) on: **E** evidence per run (does one run NAME code?) · **I** implementation in the subject
(5 = none) · **W** Stephen's wall clock (5 = none) · **M** matrix rows it can close · **C** confound risk (5 = clean).

| # | approach | how | E | I | W | M | C | total |
|---|---|---|---|---|---|---|---|---|
| **A** | **Focused reading of the SHARED code against the R1 rows** | Container only. Restrict to code present in v1.7.0 AND today, and to shapes that can put a cog off its compiled program: (a) a caller trusting one `WAITATN` as completion (F-A, present since before v1.7.0) — a stray or early ATN lets the caller return while the worker is still writing through `pb_param*` into the caller's buffer; (b) any write by one cog into memory another cog's FRAMES live in (stacks: suite on cog 0 in v1.7.0, worker in DAT); (c) inline-PASM 16-long write-back vs every frame's distance to its stack end; (d) our `debug()` use from several cogs, incl. inside driver calls | 3 | 5 | 5 | 4 | 4 | **21** |
| **B** | **Debugger-isolation arm: `DEBUG_COGS = %0000_0001` on the certified tree** | One CON line (v1.7.0's suites run ON cog 0, so all test output survives). Removes the debug interrupt from every other cog — no COGINIT interrupts, no `LOCK[15]` contention, no shared save buffer use by the worker. 6 runs, same as c76 | 4 | 4 | 3 | 4 | 4 | **19** |
| **C** | **Reproducer reduction** (bisect the certified read_write program by halves) | Remove test groups, then features, keeping the death. ⚠ At a ~50% death rate one PASS proves little: each step needs ~4 runs for 94% confidence, so ~5 steps × 4 runs ≈ 20 runs | 4 | 3 | 1 | 3 | 5 | **16** |
| **C+** | **C with rate amplification first** | Make the death near-certain (e.g. repeat the `freeSpace()` scan, the phase every death clusters on) so each step is 1 run | 4 | 3 | 2 | 3 | 4 | **16** |
| **D** | **Logic analyzer on non-SD pins** (P62 TX, P63, P14, P15) | Physical; no SD-line contact. Shows whether the debugger stalls mid-byte, whether P63 is driven, and when P14/P15 move, against the TX stream | 3 | 5 | 2 | 3 | 3 | **16** |
| **E** | **Re-weigh the existing evidence by condition** | Container only: re-read c75-76 logs (the only clean ones) and the image diffs/frames they hold; mark every matrix row "seen clean / only seen confounded" | 2 | 5 | 5 | 3 | 5 | **20** |
| **F** | **Clock lever on the certified tree** (250 vs 350, wires off) | Confirms S24 for the old code; does not locate anything | 2 | 5 | 3 | 1 | 4 | 15 |
| **G** | **Watch cog** — a spare cog polling canaries around every stack, timestamping the first damaging write | Moderate code; a busy extra cog is exactly what S25 says raises the rate | 4 | 2 | 3 | 4 | 1 | 14 |
| **H** | **Per-call frame checks / canaries in every method** | Heavy implementation inside the subject | 4 | 1 | 3 | 4 | 1 | 13 |
| **J** | **Debug-free build** (no `-d`, report through a plain serial driver) | Removes D0 entirely; but every suite reports through `debug()` — large rewrite of the reporting path | 4 | 1 | 3 | 4 | 3 | 15 |

## 2 · Recommendation — a sequence, not one pick

1. **A + E now, container only, zero perturbation** (highest totals, no bench, no wall clock). E first (an hour):
   it fixes which rows stand on clean evidence, which narrows A. A is focused this time by two hard filters the
   reading never had before — *shared with v1.7.0* and *can put a cog off its compiled program* — and by the clean rows.
2. **B as the ONE bench run** if A + E do not close R1: the cheapest test of the matrix's last untested shared
   mechanism, one line of change, and the v1.7.0 suites keep all their output.
3. **C+ only if B leaves the debugger in or out without naming the code** — it is the systematic fallback, but at the
   current death rate it costs the most wall clock.
4. **Rejected for now:** G and H (implementation inside the subject, contradicted by S25); F (a lever, not a locator);
   J (B tests the same thing for one line instead of a rewrite).
