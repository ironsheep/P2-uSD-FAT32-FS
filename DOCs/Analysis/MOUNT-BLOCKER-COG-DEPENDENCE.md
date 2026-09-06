# Mount blocker — the cog-dependence investigation

**Opened 2026-09-05 (round 73) under task «#172», following `defect-fixing`.**
Symptom inventory and hypothesis ledger. ⛔ Nothing here is a fix; §4's checkpoint has NOT been
passed and no code change is authorised by this document.

---

## 1. Symptom inventory — every observable, collected before theorising

| # | symptom | evidence |
|---|---|---|
| S1 | `SD_RT_recovery_tests` fails at `mount()` with `error=-3` (`E_BAD_RESPONSE`) | 23 for 23, byte-identical, incl. first run after power-on |
| S2 | The same failure carries `stallOps=$BFBF_BFBF stallSeq=$0403_0201` | 7/7 and 5/5 respectively where reported |
| S3 | `sckIn=1`, `misoZ=$0000_0000` at the first stall | 6 readings, both limbs, crossing 18 |
| S4 | ⭐ **`rxTimeouts` is ORDER-DEPENDENT while `status` is NOT** | launched-first (cold) = `-3` with `rxTimeouts=4`; launched-second after a successful cog0 init = `-3` with **`rxTimeouts=0`**, twice (round 73) |
| S5 | The failing limb never leaves `spiHz=399_543`; the succeeding limb reaches `25_000_000` | round 73 |
| S6 | Identical binary, one invocation: `callerCog=launched` fails every time, `callerCog=cog0` succeeds every time | round 73 |
| S7 | Order does not move the verdict — only the `rxTimeouts` count | `-D COG0_FIRST`, round 73 |

⛔⛔ **S4 RETIRES A SIGNATURE WE QUOTED FOR TEN ROUNDS.** `error=-3 rxTimeouts=4` was treated as ONE
signature from round 64, and crossings 17, 18 and 19 were spent chasing the four stalls. **The stalls
are not necessary for the `-3`.** They belong to the COLD PATH. Any mechanism must explain a `-3`
arriving with ZERO receive timeouts, which the stall-based readings of 17-19 cannot.

⭐ **S5 is under-used and narrows the window hard:** the failure lands BEFORE the post-init speed
switch, i.e. inside init at 400 kHz. Combined with S4's `rxTimeouts=0`, the receive path did not time
out — **the card answered, and answered wrongly.** That is a protocol/timing fault, not a silence.

## 2. Eliminated — by measurement, not argument

| eliminated | how |
|---|---|
| The card, and its filesystem state | Formatted (empty, 1_907_821 clusters); suite failed identically 20 s later. Round 72. |
| Feature-flag tier (ASYNC/DEBUG/DEFRAG/INSTRUMENT/TEST_HOOKS/STACK_CHECK/MAILBOX_CHECK) | Flat in both cog shapes. Rounds 71-72. |
| Entry point (`mount` vs `initCardOnly`) | Flat in both cog shapes. Rounds 71-72. |
| sysclk | All vehicles 350 MHz; `hp=438 f=399_543` confirmed from the capture banner. |
| Two-build artifact | One binary, both limbs, one invocation. Round 73. |
| First-call-after-boot / order | `-D COG0_FIRST` reverses the limbs; verdict unmoved. Round 73. |
| Elapsed-time smart-pin settle | Control implies ~366 ms; a 400 ms probe still stalled ordinal 1. Crossing 17. |
| B-input clock routing | Verified against P2KB's selector encoding table. |
| `DIRL` clearing `WRPIN` | P2KB: `WRPIN #0` clears configuration, not `DIRL`. |

## 3. ⛔ THE CONFOUND THIS DOCUMENT EXISTS TO NAME

The campaign has been saying **"the caller's cog decides it."** That is not what the experiment
shows, because the driver launches its worker with `cogspin(NEWCOG, fs_worker(), ...)`
(`src/micro_sd_fat32_fs.spin2:1726`).

- Caller on cog 0 -> worker lands on **cog 1** -> SUCCEEDS
- Caller on launched cog 1 -> worker lands on **cog 2** -> FAILS

⭐⭐ **BOTH IDENTITIES MOVE TOGETHER. Caller-cog and worker-cog are CONFOUNDED, and nothing run so
far separates them.** And the more plausible half is the one nobody has named: the **worker** is the
cog that actually drives SPI, while the caller posts to a mailbox and sleeps in `WAITATN`.

## 4. Hypotheses — ranked against the evidence, none adopted

| id | hypothesis | standing |
|---|---|---|
| **H-WorkerCogPhase** | The WORKER's hub egg-beater phase is cog-id-determined, and something in init is phase-sensitive. | ⭐ **Leading.** Grounded in the ledger's OWN disproof of `H-CodeLayout` — *"egg-beater is cog-phase-deterministic, not hub-address-dependent"* (2026-05-24). That ruling says the phase follows the COG, deterministically, which is exactly the variable that moved. Explains S5 (fails at 400 kHz init) and is compatible with S4 (no timeout; a wrong answer, not a missing one). |
| **H-CallerCogMailbox** | The caller's identity breaks the mailbox handshake (`pb_caller`, `COGATN`, `WAITATN`). | Plausible but **weakened by S4**: a mailbox handshake fault should not produce a `-3` from inside `initCard` with zero receive timeouts, and the caller is asleep while the worker does the SPI. |
| **H-CogCount** | Three active cogs vs two changes hub contention, independent of which ids. | Untested. Distinguishable from H-WorkerCogPhase only by pinning ids while holding the count. |
| **H-DebugPerCog** | Per-cog DEBUG interrupt behaviour differs for a launched cog. | ⚠ Adjacent to `H-DebugISROverhead`, **already disproven 2026-05-24** (event-triggered, zero per-instruction overhead). Do NOT re-adopt the disproven form. Only a genuinely per-cog claim is new, and no evidence points there yet. |

## 5. The discriminating experiment — designed, not yet run

**Hold the caller on cog 0 and force the worker onto cog 2**, by occupying cog 1 with a do-nothing
cog before starting the driver. `NEWCOG` then places the worker at cog 2 while the caller stays at 0.

- **FAILS** -> the **WORKER's** cog is the cause. `H-CallerCogMailbox` is dead; `H-WorkerCogPhase`
  stands and the next question is what in init is phase-sensitive.
- **SUCCEEDS** -> the **CALLER's** cog is the cause after all, and `H-WorkerCogPhase` is dead.
- ⚠ Either way the cog COUNT also rises to three, so `H-CogCount` is NOT separated by this run alone.
  A second arm holding three cogs with the worker back on cog 1 is what closes that, and it should be
  designed into the same vehicle rather than deferred.

⛔ **Do not fix anything until §4's checkpoint passes.** Right now the root cause cannot be stated,
so per `defect-fixing` this returns to §3, not to an edit.
