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
