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
| **H-WorkerCogPhase** | The WORKER's hub egg-beater phase is cog-id-determined, and something in init is phase-sensitive. | ⛔⛔ **DEAD -- killed by Stephen, 2026-09-06, in one line.** Cogs are identical, and the egg-beater shifts hub access by at most 7 clocks against a 437-sysclk half-period; that cannot turn a correct card response into `E_BAD_RESPONSE`. ⚠ The "Leading" standing this row carried was built on a **misread of the ledger**: `H-CodeLayout`'s entry is a DISPROOF of timing-by-layout, and it was cited here as SUPPORT for a timing mechanism -- inverting the exact ledger entry whose purpose is to kill mechanisms of this family. That is the failure the `defect-fixing` overlay §3 exists to prevent, committed while reading the ledger. |
| **H-CallerCogMailbox** | The caller's identity breaks the mailbox handshake (`pb_caller`, `COGATN`, `WAITATN`). | Plausible but **weakened by S4**: a mailbox handshake fault should not produce a `-3` from inside `initCard` with zero receive timeouts, and the caller is asleep while the worker does the SPI. |
| **H-CogCount** | Three active cogs vs two changes hub contention, independent of which ids. | Untested. Distinguishable from H-WorkerCogPhase only by pinning ids while holding the count. |
| **H-DebugPerCog** | Per-cog DEBUG interrupt behaviour differs for a launched cog. | ⚠ Adjacent to `H-DebugISROverhead`, **already disproven 2026-05-24** (event-triggered, zero per-instruction overhead). Do NOT re-adopt the disproven form. Only a genuinely per-cog claim is new, and no evidence points there yet. |

## 4b. ⭐⭐⭐ THE READING PASS, 2026-09-06 -- and it changes what the symptom IS

Task «#172» was frozen on the bench and moved into the container to be root-caused **by reading**.
The reading has **not** produced a root cause. It produced something the campaign needed more.

### 4b.1 `-3` IS NOT ONE SYMPTOM. IT IS THREE, AND THEY HAVE NEVER BEEN SEPARATED.

`E_BAD_RESPONSE` has **three distinct producers inside `initCard()`**:

| site | source | what it means |
|---|---|---|
| **A** | `micro_sd_fat32_fs.spin2:10620` | CMD0 answered, but not with `R1_IN_IDLE`. The card never reached idle. |
| **B** | `micro_sd_fat32_fs.spin2:10667` | CMD8 still refused on CRC-7 after `MAX_R7_ATTEMPTS` (3). The card cannot be classified. |
| **C** | `micro_sd_fat32_fs.spin2:10746` | CMD58 collapsed to R1 -- OCR unknown, addressing refused. |

⛔ **These are not variants of one fault.** Site A says the card never initialised. Site C says
**CMD0, CMD8 and the entire ACMD41 loop all SUCCEEDED** and the card then mis-framed a 40-bit
reply. They demand different investigations, and S1's "`-3`, 23 for 23, byte-identical" has been
quoted for 23 runs as though it named one of them.

⭐ **This is the same error class as S4, one level up.** S4 retired `rxTimeouts=4` as a composite
read as atomic. `status=-3` is the *other half of the same signature* and is composite in exactly
the same way. Retiring one while continuing to quote the other is what kept the search wide.

### 4b.2 THE DRIVER HAS CARRIED THE DISCRIMINATOR SINCE BEFORE THE CAMPAIGN OPENED

Nothing new needs to be measured, and nothing new touches the card path:

- **`getLastInitProbe()`** (HEALTH tier) -- `miso_held`, `got_response`, `flush_extra`. Latched by
  `initCard()` on **every** attempt at `:10482-10484` and `:10571`, all inside
  `#ifdef SD_INCLUDE_HEALTH`, and **every tier arm of the bisect vehicle exports HEALTH**. It reads
  at LEAN.
- **`getCmdR1Diag()`** (DEBUG tier) -- `cmd_r1_ms`, poll count, and `diag_cmd_last_op`, **the opcode
  of the last command `cmd()` issued**. Present at TIER_ALL and TIER_SUITE; absent at LEAN.

Neither the suite's error line nor the `TIERBISECT` line has ever printed any of them.
`SD_init_tier_bisect` now emits a second greppable line, **`TIERSITE `**, carrying all of it, with
`callerCog=` repeated so a site reading cannot be paired with the wrong limb. The last-opcode
fields print `n/a` at LEAN rather than 0 -- opcode 0 **is** CMD0, so a zero there would be
indistinguishable from the answer the line exists to give.

### 4b.3 THE ELAPSED-TIME BUDGET ALREADY EXCLUDES ONE SITE

From `tools/logs/SD_init_tier_bisect_260905-173932.log`, both limbs in **one** binary, one run:

| limb | worker `INIT` | verdict printed | elapsed | outcome |
|---|---|---|---|---|
| `callerCog=cog0` | 17:39:29.995 | 17:39:31.195 | **1_200 ms** | `status=0`, `spiHz=25_000_000` |
| `callerCog=launched` | 17:39:31.497 | 17:39:32.060 | **563 ms** | `status=-3`, `spiHz=399_543` |

The fixed floor before CMD0 is `POWER_ON_DELAY_MS` (100 ms) + `RECOVERY_FLUSH_CLKS` 4_096 x ~20 us
of `waitus(10)` pairs (~85-125 ms) + CMD12 and `CMD_RETRY_DELAY_MS` (~10 ms) = **~195-235 ms**.

- **Site B is excluded.** `readR3R7()` retries with **no** inter-attempt delay, so three refused
  CMD8 frames cost microseconds. Site B lands at the floor, ~230 ms, not 563 ms. Reaching 563 ms
  through CMD8 would need R1 timeouts, and those are 1 s each -- which overshoots instead.
- **Site A is strained but alive.** Five CMD0 attempts at `CMD_RETRY_DELAY_MS` cost ~51 ms, giving
  ~250 ms total. The remaining ~310 ms would have to be `flush_extra` -- about 16_000 extra clocks
  of MISO held low, well under the 65_536 cap.
- **Site C fits without strain.** It requires CMD0, CMD8 and ACMD41 all to succeed, and the ACMD41
  poll loop is the only place in init where hundreds of milliseconds naturally live.

⛔ **THE BUDGET CANNOT SEPARATE A FROM C AND MUST NOT BE READ AS IF IT DID.** It rests on an
*estimate* of the flush cost, not a measurement. What it does settle is that 563 ms is not
consistent with site B. **`flush_extra` decides A vs C outright**, it is already latched, and it is
HEALTH tier -- so the one line added above answers it at every tier including LEAN.

### 4b.4 WHAT READING THE DRIVER ELIMINATED OUTRIGHT

- ⭐ **There is no cog-id-dependent path anywhere in `initCard()` or the SPI path.** Every use of
  `COGID()` in the driver is enumerated at `:2451, 2467, 2503, 2516, 2532, 2552, 2595, 2698, 5230,
  5318, 5513, 5522, 5992, 6007, 6020, 6038, 6048`. They index `last_error[]`, `cog_dir_sec[]`,
  `pb_caller` and `async_caller` -- **none of which is reachable from any decision point in
  `initCard()`.** So "the caller's cog decides it" cannot be caused by the driver branching on a
  cog id. Whatever the mechanism is, it is environmental, not a branch on identity.
- ⭐ **The suite's cog-0 mailbox monitor does NOT contend for `api_lock`.**
  `isp_rt_utilities.reportMailboxTick()` (:1108-1135) reads `mb_inflight_*` through a registered
  pointer as a direct hub read. It issues no `send_command()`. The obvious "cog 0 interferes with
  cog 1's mount" account is dead by reading.
- ⭐ **The four stalls are outside every command frame, confirmed from the slot encoding.**
  `stallOps=$BFBF_BFBF`: bit 7 OCCUPIED, bit 6 WIDTH, bits [5:0] = `$3F` = `RX_OP_NONE` (`:511`).
  `stallSeq=$0403_0201` = the 1st-4th bounded transfers. Those are the `INIT_DUMMY_BYTES` clocks of
  step 3.5, exactly as `initCard()`'s own comment predicts. **The stall registers carry no
  information about which command failed**, which independently confirms S4's retirement.

### 4b.5 ⚠ A STALE INSTRUMENT NOTE IN THE TASK RECORD

Task «#172» still lists two cosmetic defects in `SD_init_tier_bisect` as "FIX BEFORE THE NEXT
USE": the `-1` sentinel printed unsigned, and doubled dollar signs. **Both were already fixed in
`7b3aa46`** -- the sentinel prints `n/a` on all three fields and the literal `$` characters are gone
from the hex fields. The task text is stale, not the file.

### 4b.6 ⛔ SECTION 4's CHECKPOINT STILL HAS NOT PASSED

The root cause cannot be stated. Two sites remain live and the mechanism behind either is unknown.
Per `defect-fixing` this returns to its section 3, not to an edit of the driver. The only change
made is to an **instrument**, and it adds no measurement -- it prints state the driver already
latched.

## 5. The discriminating experiment — designed, not yet run

⛔ **THIS IS NO LONGER THE NEXT THING TO RUN, AND IT WAS NEVER THE CHEAPEST.** Section 4b.1 shows
the symptom this experiment would attribute to a cog is itself unresolved: it would tell us which
cog produced a `-3` without telling us **which `-3`**. The site discriminator (4b.2) costs no new
measurement, reads at every tier, and narrows the question this experiment would answer. It goes
first. Keep the design below intact -- it is still the right instrument for the cog axis once the
site is known.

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
