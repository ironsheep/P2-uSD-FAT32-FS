# Board instability — experiment design

**Task `#167`. Container-side design, 2026-09-01. Nothing here has been run.**

The rule this document exists to satisfy: ⛔ **on a marginal system a single A/B tells you nothing**
(session 139, and it has since cost two retracted conclusions). So every arm below is repeated, and
**every prediction is stated for both limbs before the run.**

---

## 1. The evidence, and the one line in it that reshapes the design

**Trajectory, 2026-08-31 afternoon** — one board, one card, same binary: `590/0` → `561/1` →
`411/4`, monotonically worse across ~75 minutes, ending in four whole-chip stalls in suites that had
never hung.

**Round 23, same evening** — `SD_RT_mount_tests` never completed: **3 attempts, 2 SHAs, 3 different
signatures**, one a garbage line no driver could emit.

⭐⭐ **AND THE LINE THAT MATTERS MOST IS THE CONTROL:** `SD_FAT32_audit` ran **58 s, immediately
afterwards, CLEAN.**

**That control is inconvenient for the hypothesis this task was created under.** If the board were
globally degraded at that moment, a 58-second exercise of the same driver, same card and same bus
should not come back clean. It did. So *"the board is sick right now"* does not, on its own, explain
Round 23 — and the task's own leading candidate (power/thermal) predicts a board-wide effect that
the control argues against.

⚠ **This does not refute the trajectory.** Two things may be happening, and conflating them is how
this campaign has already lost two conclusions. **Experiment 1 exists to tell them apart before
anything is spent on the supply lever.**

---

## 2. EXPERIMENT 1 — is `mount_tests`' failure CONSTANT or ACCUMULATED?

⭐ **This is first because it is cheap, needs no lever, and splits the hypothesis space in half.**
`mount_tests` is now the cheapest known reproducer — 3 for 3, minutes not hours — which is worth more
than a sweep for exactly this purpose.

**Procedure.** Power-cycle the board. Run `SD_RT_mount_tests` **three times back to back, from
cold**, recording completion, signature and elapsed time for each. Then run the ordinary load that
preceded Round 23 (a full sweep is fine; its result is not the measurement), then `mount_tests`
**three more times.**

| outcome | reading | where the work goes next |
|---|---|---|
| **Fails cold, 3/3** | **CONSTANT.** Not board degradation — a `mount_tests`-specific fault present from power-up | ⛔ Leaves `#167` entirely. Becomes a defect hunt with `defect-fixing`, and it is a **release-gate** item because `mount_tests` exercises shipping paths |
| **Passes cold 3/3, fails hot 3/3** | **ACCUMULATED.** The trajectory and this are the same phenomenon | Stays in `#167`. Proceed to Experiment 2 |
| **Mixed either side** | **MARGINAL, and neither.** No single-run comparison downstream is interpretable | ⛔ STOP. Do not proceed to Experiment 2; report the split |

⛔ **A mixed result is a real outcome, not a failed run.** It is the third row on purpose: this
campaign's habit has been to read a mixed result as noise and re-run until it looks clean.

**Also record, every run:** the garbage line verbatim if it recurs. A byte pattern no driver can emit
is a transport-layer artifact and it may be the most specific evidence available — it points at the
serial path or a P2 in a state the driver cannot produce, neither of which is card wear.

---

## 3. EXPERIMENT 2 — only if Experiment 1 says ACCUMULATED

**One axis, because we have exactly one lever:** the 5 V supply. The Edge socket is not probeable.

**Prediction, stated before the run.** If accumulation is supply- or thermal-driven, raising the
supply within its rated band lengthens the time-to-first-failure, and a cooldown at power-off
restores it. **Refutation:** time-to-first-failure is unchanged by the supply and unchanged by
cooldown duration — which would point instead at cumulative card wear (~84 reformats/day since
`--clean-each` became the default on 2026-08-30) or at something not on this list.

⭐ **The discriminating observation already in hand, and it survives into this experiment:** a
**whole-chip** stall (the cog-0 observer dies) is a P2-side symptom, not a card-busy symptom — a busy
card yields timeouts, not a dead observer. That is what makes the supply the right first lever *if*
accumulation is real. ⛔ It is an argument, not a measurement, and it is not evidence yet.

---

## 4. What this design deliberately does NOT do

- ⛔ **No fourth sweep.** Session 139's lesson. A sweep is a *load generator* in Experiment 1 and its
  score is not read as data.
- ⛔ **No release-config comparison.** Confounded until this closes. R18's `561/1` and `411/4` must
  not be cited as evidence about the release configuration.
- ⛔ **No card swap in Experiment 1.** Adding a variable to a run whose purpose is to establish
  whether *one* variable is even time-dependent.

## 5. A side finding that is not about the board

`mount_tests` hangs **inside its own corruption tests**, leaving the card at `STATUS: REPAIRS NEEDED`
(1 free-count repair, errors 0, structural 23/23). A sweep preflight reclaims it, so nothing is at
risk — but **a suite that can strand the card mid-corruption-test is a test-design question in its
own right**, independent of why it hangs. Worth a punch-list line once the cause is known.

---

# REVISION 2 — 2026-09-01, after Experiment 1 stopped on MIXED

⛔ **Experiment 1 as designed could not have answered the question, and the bench found why.**

## What Experiment 1 established, and it is not nothing

| run | result |
|---|---|
| COLD 1 | **45/45 clean, 57 s** — first load after the power-cycle |
| COLD 2 | timeout at test **#39** |
| COLD 3 | timeout at test **#23** — ⭐ **the stall point moved EARLIER** |

- ⭐ **NOT CONSTANT.** The first cold load was flawless, so this is not a fault present from power-up.
  That branch of Revision 1 is closed.
- ⭐ **NOT the ACCUMULATED branch either**, as that branch was written. It degraded after **one run and
  about two minutes**, not after a sweep's worth of load.

## ⛔ THE CONFOUND — the two arms compared CARD STATE, not the board

`mount_tests` **corrupts the volume by design** (#38 VBR `secPerClus=0`, #39 Corrupt FSInfo).
**Nothing reclaimed the card between the three cold runs**, and the audit confirms run 1 left
`REPAIRS NEEDED`. Meanwhile the hot arm **would have started clean**, because Revision 1 specified the
load generator whose preflight reclaims.

**So the design compared a degrading card against a freshly reclaimed one and would have called the
difference "temperature."**

## ⭐⭐ AND THE SUITE'S OWN STRUCTURE COMPLETES THE MECHANISM

The corruption tests **do** restore — they save the original sector, restore it, and verify the
restore. **But a test that times out mid-corruption never reaches its restore.** So:

> run 2 timed out **at** #39, the FSInfo corruption test → FSInfo left corrupt → run 3 met a corrupt
> volume and failed **earlier**, at #23.

**Self-amplifying after the first seed**, which is exactly the "stall point moves earlier" signature.
⚠ **What seeded run 2 is still open** — run 1 left only a benign free-count discrepancy. Either that
is enough, or something independent caused run 2's timeout and card state amplified it. **Those are
two different worlds and Experiment 1b separates them.**

## EXPERIMENT 1b — the bench's discriminator, adopted verbatim

**Reclaim the card, then run `mount_tests` ONCE. Repeat three times, reclaiming before EACH run.**

| result | reading | consequence |
|---|---|---|
| **3/3 pass** | **CARD STATE explains the whole effect.** No board fault in evidence | ⛔ `#167` narrows to a **suite-idempotency defect**, not an environment problem |
| **Any run fails from a reclaimed card** | An **independent** fault exists; card state only amplified it | Board/environment stays live; Experiment 2 becomes justified |
| **Mixed across the three** | Still marginal, but now **with the card controlled** — a much stronger result than Experiment 1's mixed | ⛔ STOP and hand back |

⭐ **The control that keeps surviving:** twice now `mount_tests` has failed and a 57–58 s
`SD_FAT32_audit` has run **clean** minutes later. *"The board is degraded"* does not survive that,
and Experiment 1b is aimed squarely at what does.

⚠ Also recorded: **the debug-corruption signature did NOT recur** — 0 sanitized bytes across all four
runs. The garbage line remains a one-off and is not part of this mechanism.

## What Revision 1 got wrong, kept here on purpose

It reached for a board-level hypothesis and never asked what the *measurement instrument* does to the
thing being measured. **`mount_tests` was chosen as the reproducer precisely because it fails
reliably — and the reason it fails reliably is that it damages its own fixture.**
