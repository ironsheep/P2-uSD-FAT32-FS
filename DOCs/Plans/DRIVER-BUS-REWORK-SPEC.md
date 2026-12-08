# Driver bus rework: design specification

**Status:** design, not yet implemented. Written 2026-12-07 against HEAD `e26f37f8`. **Audit round 1 folded
2026-12-08**: all 38 items of `DRIVER-BUS-REWORK-SPEC-AUDIT-1.md`, each placed in the section it belongs to; §10 maps
each item to where it went. **Audit round 2 folded 2026-12-08**: all 9 items of `DRIVER-BUS-REWORK-SPEC-AUDIT-2.md`,
each as the arbiter ruled it; §11 maps each item to where it went and lists the contradictions the closing read found.
**Source of the rules and findings:** `DOCs/Analysis/DRIVER-BUS-INVARIANTS-AUDIT.md` (the audit). The audit's rules
I1–I8, themes T1–T9, the T1 shape and the long-wait proposal are taken as approved; this document turns them into a
build. The design choices this document left open (§9) were **ruled by the arbiter on 2026-12-08**, each taking the
recommendation given here; round 1 added six more arbiter rulings and round 2 nine. All of them are for Stephen's
review and may be changed before implementation.
**Line numbers** are those of `src/micro_sd_fat32_fs.spin2` at `e26f37f8`. A citation marked *(per audit)* was taken
from the audit and not re-read for this document; every other citation was re-read here.

**All five region passes are in the audit**, R4 included (its section "R4, transaction ends and recovery", with the
classification of all 24 bare `pinh(cs)` sites and R4's own I7 list). §3, §5 and §6 are reconciled against it.

⛔ **Rules this build keeps** (CLAUDE.md): the streamer and the smart pins stay at every data site; no `waitms`/`waitus`
is added as a workaround; the other-data-pin clear and rebuild stays at all four burst sites; source comments describe
the code and carry no finding, task or punch-list ids and no test results. The ids in this document are for planning.
They never go into the source.

⛔ **No `GETMS()` or `GETSEC()` in any deadline, wait or budget this design adds or touches** (round 2, item 1; erratum
E3, `DOCs/P2-HAZARD-REGISTER.md` TIM-9). Both read the counter's upper long, which a cog group that missed a rollover
holds a whole wrap stale. `tools/check_worker_deadlines.sh` fails on any use except the two it allows by location: the
clock's own 64-bit reads (`ct64`, `tbRead`) and the hook-only `CMD_TEST_LONG_SCAN` arm (11573–11578, a scan length,
no card deadline, which documents its own E3 limit). This rework adds no third. **Every deadline in this design is one
of two lower-long forms:**
- **a clock span:** `t0 := GETCT()` at the start, `span := clkfreq / 1000 * ms`, and the test
  `(GETCT() - t0) +>= span`, as `probeDataCrc()` does (26054–26065). Allowed only for a span under one counter wrap
  (13.4 s at 320 MHz, 12.6 s at 340 MHz); this design uses it only up to 10 s;
- **a millisecond count:** whole milliseconds accumulated from the lower long, `repeat while (GETCT() - t0) +>=
  clkfreq / 1000` / `t0 += clkfreq / 1000` / `waited++`, as `waitBusyComplete()` already does (the loop at
  24948–24950, its reason at 24888–24895). Exact for any length, provided the count is advanced at least once per
  counter wrap. Every limit that can exceed 10 s (the busy classes at a ceiling of up to 60 s, and the recovery budget
  of §2.5.4, up to 132 s) uses this form.

---

## 1. The card-state model

### 1.1 States

One DAT byte, `card_state`, plus one DAT byte, `card_state_reason`. It sits in the per-card block near `card_wedged`
(1538) and replaces it.

| state | value | meaning | the bus may carry |
|---|---|---|---|
| `CST_READY` | 0 | The last transaction ended, and the end was confirmed (§2.3, the one judging rule). Set only by a proven recovery or by `initCard()`'s full success | anything |
| `CST_UNCONFIRMED` | 1 | An end-the-card step (§2.3) ran and could not confirm that the card is idle | only `endCard()` and `recoverCard()` (§2.4) |
| `CST_NEEDS_POWER_CYCLE` | 2 | Recovery failed, a busy line outlasted the ceiling, the retry after a recovery failed again, or the command's recovery budget ran out | one line sample per call (§2.6), or the full `initCard()` of a mount (T-j); nothing else |

**The states are a lattice: READY < UNCONFIRMED < NEEDS_POWER_CYCLE.** Every writer but two goes through
`raiseState(state, reason)`, which only raises: `if state > card_state` it sets both bytes, otherwise it changes
nothing (the first reason that reached a level is kept). **Only two writers lower the state**, and only to READY:
`recoverCard()`'s proof (R9) and `initCard()`'s full success (§1.2). Nothing else assigns `card_state` directly; C4
does not accept a state assignment as an end (§6).

**Invariant S1, checked by C4 and by the catch-all (§2.5.3).** At the end of every worker command, the idle flush
included, `card_state` is `CST_READY` or `CST_NEEDS_POWER_CYCLE`. `CST_UNCONFIRMED` never outlives the command that set
it.

**A raised state is never left with CS low.** Every path that raises the state (a ceiling, an unconfirmed end, a
refused frame) ends with CS high and one byte clocked (`endTransaction()`) before it returns. A byte clocked with CS
high is not traffic to the card: a deselected card ignores SCK and MOSI.

**Reason codes** (`card_state_reason`, read by `cardState()`; the `CSRN_` prefix is free: the `CSR_` prefix is taken
by the card-status bits):

| code | value | set when |
|---|---|---|
| `CSRN_NONE` | 0 | `CST_READY` |
| `CSRN_STOP_UNCONFIRMED` | 1 | a read stop, or a write's `$FD`/CMD12, was not confirmed |
| `CSRN_PHASE_UNKNOWN` | 2 | a data phase was left in an unknown place: an expired burst, no data response, an expired single-byte send, a CMD13 or a preselect or a busy wait that showed a stream |
| `CSRN_BUSY_CEILING` | 3 | a busy wait reached the ceiling with the line still held |
| `CSRN_REINIT_FAILED` | 4 | a step of the re-initialisation failed, or an init's own step left the state raised (§1.2) |
| `CSRN_PROOF_FAILED` | 5 | the proof's CMD13 or its known-sector read failed |
| `CSRN_RETRY_FAILED` | 6 | the retry after a proven recovery left the card unconfirmed again, or a second own recovery was needed in one command |
| `CSRN_REPLY_RESET` | 7 | a reply carried R1 `$01` mid-session (the card was reset under the driver) |
| `CSRN_HANDBACK_RESET` | 8 | the hand-back met a card still busy at the ceiling and sent CMD0 anyway (§2.7 H3): the write it was programming was abandoned (7.2.4) |
| `CSRN_EPISODE_DEADLINE` | 9 | the command's recovery budget (§2.5.4) ran out before an end or a recovery could finish |

### 1.2 Who sets it

| writer | sets |
|---|---|
| `endCard()` (§2.3) | raises to `CST_UNCONFIRMED` when it cannot confirm; to `CST_NEEDS_POWER_CYCLE` (`CSRN_BUSY_CEILING`) when one of its busy waits reaches the ceiling. It never lowers: a confirmed end leaves the state as it found it |
| `waitBusyLine()` (§2.1) | raises to `CST_NEEDS_POWER_CYCLE` at the ceiling; to `CST_UNCONFIRMED` when the line shows a stream |
| `preselectReady()` (§2.2) | raises to `CST_NEEDS_POWER_CYCLE` when the line stays held to the ceiling; to `CST_UNCONFIRMED` when the preselect shows a stream or expires |
| any R1 judgement that reads `$01` outside init | raises to `CST_UNCONFIRMED`, `CSRN_REPLY_RESET` |
| `sendCmd13Transaction()` | raises to `CST_UNCONFIRMED` (`CSRN_PHASE_UNKNOWN`) when the reply shows a stream, as §2.2.1 defines one (one residual bit-7-set byte before the R1 is not a stream); never runs an end itself (W11, §2.3) |
| `recoverCard()` (§2.4) | **lowers** to `CST_READY` on a proven recovery; raises to `CST_NEEDS_POWER_CYCLE` on failure |
| the retry wrappers (§2.5) | raise to `CST_NEEDS_POWER_CYCLE` (`CSRN_RETRY_FAILED`) when the retry leaves the card unconfirmed |
| the episode deadline (§2.5.4) | raises to `CST_NEEDS_POWER_CYCLE` (`CSRN_EPISODE_DEADLINE`) |
| the hand-back (§2.7) | raises to `CST_NEEDS_POWER_CYCLE` (`CSRN_HANDBACK_RESET`) when H3 reaches the ceiling, written after H7 with `hand_back_status`; it never lowers |
| `initCard()` | **lowers** to `CST_READY` only on its **full success**: every step passed **and** none of its own steps asked for a raise (`init_raised`, below). Mid-init the state is whatever it was before: a CMD0 that reads idle no longer clears anything (where `card_wedged := FALSE` stands today, 21437). An init that ends with `init_raised` set raises the state to `CST_NEEDS_POWER_CYCLE` (`CSRN_REINIT_FAILED`), whether or not a later step failed; when every step had otherwise passed, it returns `E_CARD_NEEDS_POWER_CYCLE` rather than success, so no init ends in UNCONFIRMED (S1) and the caller's next mount is the retry (§2.5.3). The CMD0 outcomes are stated one by one below the table. Any other init failure leaves the state as it was |
| `start()` | **keeps** the state (W13): a `CST_NEEDS_POWER_CYCLE` from an earlier session survives, so the new session's first card action meets it (T-k). A `CST_UNCONFIRMED` (possible only from a worker stopped mid-command) is raised to `CST_NEEDS_POWER_CYCLE`, `CSRN_PHASE_UNKNOWN`: nothing in the new session can confirm it before an init |

**`init_raised` is a flag, not a state (round 2, item 9).** A DAT byte. `initCard()` clears it at entry and reads it
once, at its end, to decide full success. `raiseState()` sets it on **every** call, whether or not the call changed the
state, so a step that judged the card unconfirmed is seen even when the state was already higher (an init run in
NEEDS_POWER_CYCLE, T-j). Nothing else reads it; a value left by a raise outside an init is cleared by the next init's
entry. It is never compared with `card_state` and never published.

**What each first-CMD0 outcome ends as** (21415–21487; the paths end as today, with `card_wedged` read from the state):
- **A CMD0 reads idle** (`$01`, on the first try or a retry): the init goes on; the state is untouched until full
  success.
- **No CMD0 drew any R1** (`got_response` FALSE): `E_NO_CARD`, or, through the existing relabel (21480), now
  `card_state == CST_NEEDS_POWER_CYCLE ? E_CARD_NEEDS_POWER_CYCLE : E_NO_CARD`. The busy check did not run (it needs a
  first reply of `$00`). No state change.
- **The first CMD0 drew `$00`:** `initBusyWait()` runs once, to `busy_ceiling_ms` (§2.1.1), then the CMD0 retries
  follow as today. If a retry reads idle, the init goes on. If none does, the path **ends as today** (ruled): whether
  or not the busy check reached its limit, `E_BAD_RESPONSE`, or `E_CARD_NEEDS_POWER_CYCLE` through the relabel (21487)
  when the state was already NEEDS_POWER_CYCLE. **No state change**: the busy check raises nothing (§2.1.1), and an
  init failure leaves the state as it was. A `$00` is an R1 that arrived, so `got_response` is TRUE (21415–21416) and
  `E_NO_CARD` is not reachable from this path; the ruling's "E_NO_CARD or the existing wedge relabel" is the
  no-response path's pair, above (noted in §11).
- **An R1 that is neither idle nor `$00`:** `E_BAD_RESPONSE`, or the relabel's `E_CARD_NEEDS_POWER_CYCLE`. No state
  change.

### 1.3 Who reads it

| reader | reads it to |
|---|---|
| `fs_worker` dispatcher, before each command (placement in §2.5.2) | apply the gate (§2.5.2) to every command that may talk to the card |
| the four wrappers and the five frame senders, on entry (§2.5.5) | refuse with no wire traffic in `CST_NEEDS_POWER_CYCLE` (W9) |
| the retry wrappers (§2.5) | decide on recover-and-retry |
| the catch-all `catchAll()` (§2.5.3): called by `fs_worker` finalisation (beside the `wedgedStatus()` at 11924), and explicitly at the end of `do_idle_flush()` and in the `CMD_STOP` arm before the hand-back | catch a `CST_UNCONFIRMED` left by a path that has no wrapper and run `recoverCard()`, then retry the command once where §2.5.3 says it is retried |
| `do_idle_flush()` (15828) | skip the flush unless `CST_READY` (restoring the guard aa86d838 removed) |
| `do_mount()` raw-mode upgrade (14126 *(per audit)*) | a raw session can leave only READY or NEEDS_POWER_CYCLE (S1); NEEDS_POWER_CYCLE takes the mount's full `initCard()` (T-j) |
| `do_unmount()` | run its no-traffic form when the gate left `CST_NEEDS_POWER_CYCLE` (§2.5.2); reach the high-speed switch-back and its `settleDefaultSpeed()` only in `CST_READY` (§2.4, R6) |
| the `CMD_STOP` arm (11381–11455) | choose the hand-back (§2.7) |
| `wedgedStatus()` (13576), which is folded | map a failure to `E_CARD_NEEDS_POWER_CYCLE` when the state is `CST_NEEDS_POWER_CYCLE` |
| `cardState()` (public, §4.2) | the application |

### 1.4 Transitions

```
              recoverCard proves / initCard fully succeeds          (the only two ways down)
   ┌──────────────────────────────────────────────────────────────────┐
   ▼                                                                  │
 READY ──endCard cannot confirm; a stream seen; R1 $01──────────► UNCONFIRMED
   │                                                                  │
   │ a busy wait reaches the ceiling                                  │ a ceiling; recoverCard fails;
   ▼                                                                  │ the retry is unconfirmed again;
 NEEDS_POWER_CYCLE ◄──────────────────────────────────────────────────┘ the recovery budget runs out
   │
   │ a later ordinary call: one line sample reads $FF → recoverCard → proven → READY (the call proceeds)
   │ a mount() or initCardOnly(): no sample; the full initCard() → full success → READY
   └─ the sample reads anything else → the call returns E_CARD_NEEDS_POWER_CYCLE with no frame sent
```

Every transition, listed:

| # | from | event | to | count |
|---|---|---|---|---|
| T-a | READY | an end confirmed | READY | — |
| T-b | READY | `endCard()` unconfirmed; preselect, busy wait or CMD13 shows a stream; preselect expires; an R1 of `$01` mid-session | UNCONFIRMED | — |
| T-c | READY | a busy wait (any class) reaches the ceiling; init's busy check (`initBusyWait()`) excepted, which raises nothing (§2.1.1) | NEEDS_POWER_CYCLE | `over_ceiling[class]++` |
| T-c2 | UNCONFIRMED | a busy wait inside `endCard()` or `recoverCard()` reaches the ceiling | NEEDS_POWER_CYCLE | `over_ceiling[class]++` |
| T-d | UNCONFIRMED | `recoverCard()` proven | READY | `recoveries_proven++` |
| T-e | UNCONFIRMED | `recoverCard()` fails | NEEDS_POWER_CYCLE | `recoveries_failed++` |
| T-f | READY (after T-d) | the retry is unconfirmed again | NEEDS_POWER_CYCLE | `retries_failed++` |
| T-g | NEEDS_POWER_CYCLE | gate sample `$FF`, then `recoverCard()` proven | READY | `recoveries_proven++`, `gate_recoveries++` |
| T-h | NEEDS_POWER_CYCLE | gate sample `$FF`, then `recoverCard()` fails | NEEDS_POWER_CYCLE | `recoveries_failed++` |
| T-i | NEEDS_POWER_CYCLE | gate sample not `$FF` | NEEDS_POWER_CYCLE | `gate_refusals++` |
| T-j | NEEDS_POWER_CYCLE | `mount()`/`initCardOnly()`: **no sample**; the full `initCard()` reaches full success | READY | `npc_inits++` |
| T-k | any | `start()` | unchanged; UNCONFIRMED raised to NEEDS_POWER_CYCLE | — |
| T-l | READY, or NEEDS_POWER_CYCLE after H1 read `$FF` (UNCONFIRMED cannot reach the hand-back: the catch-all runs first, §2.7) | the hand-back's busy wait (H3) or a busy wait in its H2 reaches the ceiling; CMD0 is sent anyway | NEEDS_POWER_CYCLE, `CSRN_HANDBACK_RESET` (from NEEDS_POWER_CYCLE the level is unchanged and the first reason is kept, §1.1) | `over_ceiling[WC_HANDBACK]++` |
| T-m | UNCONFIRMED | the command's recovery budget runs out (§2.5.4) | NEEDS_POWER_CYCLE, `CSRN_EPISODE_DEADLINE` | `episode_deadline_hits++` |

**Why a mount in NEEDS_POWER_CYCLE takes no line sample (T-j).** The remedy the new code names is "remove power from
the card, then mount again". A card that has just been powered is still in SD mode until CMD0, and selected it reads 0
whether or not a card is there (the init's own note, 21374–21377). A sample cannot tell that card from a busy one, so a
sampled mount would refuse exactly the card the user has just power-cycled, for the life of the loaded program. The
mount's full `initCard()` is the right check instead: its first CMD0 reply of `$00` runs init's busy check, at the
ceiling, before any other command (21366–21377). A card that is in fact still busy then fails the init and stays in
NEEDS_POWER_CYCLE. A CMD0 may reach a card still programming; the user was told to remove power, which ends that
programming too.

**Recoveries per call (ruled, item 36; scope ruled in round 2, item 3).** A DAT byte, `recovery_spent`, and the
recovery budget (§2.5.4) are **scoped per top-level API call, or per idle-flush pass**. Both are reset in exactly two
places: at the dispatcher's command start (before its `case`, once per command taken from the queue) and at the start
of `do_idle_flush()`. Nothing else resets them: the catch-all's retry re-enters a dispatch arm, not the dispatcher's
command start, so it runs on the same budget and the same `recovery_spent`; `CMD_STOP`'s final unmount and its
hand-back are one API call. `recovery_spent` is set by the call's own `recoverCard()`. **A gate recovery (T-g, a card
left in NEEDS_POWER_CYCLE by an earlier command) does not spend it.** A call therefore runs at most two recoveries: the
gate's and its own, each counted. A second need for the call's own recovery goes straight to NEEDS_POWER_CYCLE
(`CSRN_RETRY_FAILED`). One API call is one worker command.

### 1.5 What the state replaces

| today | becomes |
|---|---|
| `card_wedged` (1538): set TRUE at 24041 and 24507 by a write that ended busy; cleared at 21437 (init's CMD0 idle), 22686 and 23002 (a read that passed its checks), 24030 and 24505 (a write that finished programming), and 13136 (`start()`) | `card_state`. The "write ended busy" history is now the ceiling transition T-c. **The fold lands in one step (S2, §8)**: `card_wedged` is deleted there, not left in parallel. Until the gate exists (S8), the five clear sites lower a `CSRN_BUSY_CEILING` NEEDS_POWER_CYCLE to READY, as `card_wedged := FALSE` does today; S8 deletes them (§8 staging rule) |
| `write_busy_expired` (set at 24973) | kept as the HEALTH-free flag behind `getWriteBusyExpired()`, now meaning "the last busy wait reached its ceiling" (I7 fix at 7153–7154 *(per audit)*) |
| `wedgedStatus()` (13576) | maps to `E_CARD_NEEDS_POWER_CYCLE` from `card_state`, not from history plus `card_no_answer` |
| `card_no_answer` (1539) | kept, for init's `E_NO_CARD` versus `E_BAD_RESPONSE` only. It is cleared before each `do_unmount()` step (R5-A5) |
| `E_CARD_BUSY` returns (writeSector's busy failures, `cmd25FailStatus()` paths 5 and 6 at 24730–24731, `do_release_card()` 25988) | `E_CARD_NEEDS_POWER_CYCLE` (OPEN-3 (a)): S2 for the write paths, S9 for the hand-back (§8) |

---

## 2. The primitives

Each primitive is a PRI in the driver, in the worker cog. **Locals rule:** the inline PASM reaches only a method's first
16 longs (`reference_inline_pasm_first_16_longs`). Any method gaining locals takes them **after** the existing ones.
The new primitives hold no inline PASM.

### 2.1 `waitBusyLine(waitClass) : status` — the busy wait

Today's `waitBusyComplete()` (24866–24994) is generalised. It keeps its loop, its lower-long millisecond count
(the loop at 24948–24950, its reason at 24888–24895; exact for any ceiling), its HEALTH bracket and its SD_WRITE_TRACE stores. `waitBusyComplete()` stays as
a one-line wrapper, `waitBusyLine(WC_WRITE_BUSY)`, for its six write call sites (23904, 23906, 23993, 24344, 24400,
24459). The three stop sites (25193, 25204, 25427) call `waitBusyLine(WC_STOP_BUSY)`, and the hand-back's (25968)
calls `waitBusyLine(WC_HANDBACK)`. That is ten call sites in all, from `grep -nE "waitBusyComplete\(\)"`.

- **Precondition:** CS low. A deselected card cannot show busy (7.2.4, as the `do_release_card()` header says at
  25921–25923). Every caller that has just ended a transaction re-lowers CS first (the hand-back's H3 included, W10).
- **Wire:** `$FF` clocked repeatedly, MISO read each byte.
- **What each byte means (the preselect's release-shape rule, kept from `judgePreselect()` 22026–22041, C13/W8):**
  - `$00`, or a release shape (`(v & (v + 1)) == 0`: `$01`, `$03` … `$7F`, the line rising inside the byte): busy.
    The run of `$FF` restarts.
  - `$FF`: counts toward the run that ends the wait.
  - `RX_EXPIRED`: no byte. The wait ends at once: `raiseState(CST_UNCONFIRMED, CSRN_PHASE_UNKNOWN)`, return
    `E_TIMEOUT`, nothing more clocked.
  - **any other byte:** the card is sending, not holding a busy line. The wait ends at once:
    `raiseState(CST_UNCONFIRMED, CSRN_PHASE_UNKNOWN)`, return `E_TIMEOUT`. *Today any non-`$FF` byte counts as busy,
    so a streaming card holds the wait to its ceiling.*
- **Ends:** when `BUSY_DONE_RUN` consecutive bytes read `$FF` (2, OPEN-9 ruled; R3-F4: a busy that starts one byte
  late is not read as done).
- ⛔ **A run of `$FF` proves only that a held-low busy has ended (W5).** It proves nothing about a stream: the spec allows
  up to 100 ms of `$FF` between a read's blocks, and data holds `$FF` runs. No decision that "the card stopped" rests on
  it anywhere in this design: every such decision is the one judging rule of §2.3 (CMD12's R1 and a CMD13). The run is
  used only to end a held-low wait; `sampleLine()` (§2.6) only decides whether to try a recovery.
- **Mark:** `markMs(waitClass)` (§2.1.1). Passing it does not stop the wait. It sets a per-call flag, and at the end the
  wait records `over_mark[waitClass]++`.
- **Ceiling:** `ceilingMs(waitClass)` (§2.1.1), counted in whole milliseconds from the lower long. **Only a recovery
  wait is clipped (round 2, item 3):** when the wait runs inside `endCard()` or `recoverCard()` (`end_depth > 0`, a DAT
  byte each of them increments on entry and decrements on every exit), the ceiling is the smaller of the class ceiling
  and the budget left (§2.5.4), and each millisecond the wait counts also advances the budget (`episodeTick()`). A
  primary command's wait (its first attempt, or the retry's own transfer) is never clipped: it always runs to its class
  ceiling. On reaching it, the wait **sends nothing more**, sets `write_busy_expired := TRUE`,
  `raiseState(CST_NEEDS_POWER_CYCLE, CSRN_BUSY_CEILING)` (or `CSRN_EPISODE_DEADLINE` when the budget was the limit),
  counts `over_ceiling[waitClass]++` (or `episode_deadline_hits++`), and returns `E_CARD_NEEDS_POWER_CYCLE`. Its caller
  ends with `endTransaction()` before it returns (§1.1).
- **Records**, always (not HEALTH-gated, §4.2): `longest_wait_ms[waitClass] #>= waited`, and `last_wait_ms[waitClass] :=
  waited`. The HEALTH `last_busy_*` fields stay as they are.
- **Returns:** `SUCCESS`, `E_TIMEOUT` (a stream or an expiry: the state is UNCONFIRMED) or `E_CARD_NEEDS_POWER_CYCLE`.
- **Happy path:** unchanged except for `BUSY_DONE_RUN`: one extra byte per busy wait (0.32 µs at 25 MHz) when the first
  `$FF` ends today's wait. The shape test is one AND and one compare per busy byte, outside every burst. The records are
  three long writes outside the loop.

**`waitIfHeld(waitClass) : status`** (new, CS low). One byte is clocked. `$FF`: return `SUCCESS` with no wait. `$00` or
a release shape: `waitBusyLine(waitClass)`. Any other byte: return `HELD_STREAM` (a positive code) with no state change,
so that `PH_UNKNOWN` (§2.3) goes straight to its stream-first stop. `RX_EXPIRED`: as in `waitBusyLine()`. Used only
where a stream is as likely as a busy line.

#### 2.1.1 Wait classes, marks and ceilings

| class | value | the wait | mark (the spec maximum) | ceiling default | today's limit |
|---|---|---|---|---|---|
| `WC_READ_TOKEN` | 0 | a read's start token: `waitDataToken()` 24741, `readSector`'s own token loop 22325–22432 *(per audit)* | 100 ms (4.6.2.1) | `max(card_read_timeout_ms, 400)`: SDHC/SDXC 400 ms, SDSC 400 ms–5 s | 100 ms (SDHC/SDXC); SDSC 100 ms–5 s (24745) |
| `WC_WRITE_BUSY` | 1 | a write's busy: single block, block gap, last busy after `$FD` | 250 ms; 500 ms on SDXC (4.6.2.2 a, c, d) | `busy_ceiling_ms` = 2000 ms | 1000 ms (`WRITE_TIMEOUT_MS`, 576) |
| `WC_STOP_BUSY` | 2 | the R1b busy after CMD12, read or write (25193, 25204, 25427) | 250 ms; 500 ms on SDXC (4.6.2.2 b, (2)) | `busy_ceiling_ms` | 1000 ms (it is `waitBusyComplete()`) |
| `WC_PRESELECT` | 3 | a line held before a frame (§2.2); init's busy check (`initBusyWait()` 22046) | 500 ms (the longest write busy it can be carrying) | `busy_ceiling_ms` | 500 ms, then the frame is sent anyway (`PRESELECT_BUSY_MS`, 798); init 500 ms (`INIT_BUSY_CEILING_MS`, 1249) |
| `WC_INIT_READY` | 4 | the ACMD41 loop | 1000 ms (4.2.3, spec line 5327: "within 1 second from the first ACMD41") | 4000 ms | 2000 ms (`ACMD41_TIMEOUT_SECS`, 1252) |
| `WC_HANDBACK` | 5 | the hand-back busy (§2.7) | 500 ms | `busy_ceiling_ms` | 1000 ms in a shipped build (`do_release_card()` 25964–25971; `RELEASE_BUSY_MAX_MS` = 2000 at 1255 caps only an INSTRUMENT override) |

**Init's busy check keeps today's rule (C1 = W4).** It runs only when the init's **first CMD0** reply is `$00`
(21366–21377, 21419–21420), never before CMD0, and never before the init's CMD12: a cold card or an empty socket reads 0
with CS low before CMD0, and a streaming card shows data, which is why init's CMD12 goes out first and without looking
at the line (21326–21329) and why `initBusyWait()` waits on `$00` only (22054–22058). Its limit moves from
`INIT_BUSY_CEILING_MS` to `busy_ceiling_ms` and to the millisecond count (below). It is not `waitBusyLine()`: it waits on
`$00` only, raises nothing, and is never clipped (an init is no recovery). **At its limit the CMD0 retries follow, as
today, with no state change**, and an init whose retries then never read idle ends as today too (§1.2, the CMD0
outcomes): no first-CMD0 path raises the state. `diag_init_busy_us` keeps its name and unit and reports the milliseconds counted × 1000, so its resolution
becomes 1 ms; its docs (2086, 7348) say so and lose `INIT_BUSY_CEILING_MS`.

SDXC is decided from the capacity: more than 32 GB (`cardSizeSectors() > 67_108_864`). The card's class is unknown
before identification, so init's waits use the SDXC figure.

**Every default is no shorter than today's limit and at least 4× the spec maximum:**

| class | 4 × spec max | today | default |
|---|---|---|---|
| read token | 400 ms | 100 ms–5 s | max(today, 400 ms) |
| write busy | 2000 ms | 1000 ms | 2000 ms |
| stop busy | 2000 ms | 1000 ms | 2000 ms |
| preselect | 2000 ms | 500 ms | 2000 ms |
| init ready | 4000 ms | 2000 ms | 4000 ms |
| hand-back | 2000 ms | 1000 ms | 2000 ms |

**Not busy waits, so unchanged:** the R1 window of `cmdWithCRC()` (1 s, beside the R1 poll at 21948), the stop's R1
window (100 ms, 25162), CMD13's R1 window (100 ms, 25570) and the data-response window (100 ms, 24817). Each is a reply
window. The spec's NCR is at most 8 bytes, so each window is already far past the spec. Reaching one is "no reply",
which §2.3 handles, and never "busy".

**Counter safety (round 1 item 19; round 2 item 1).** Every deadline is one of the two lower-long forms stated at the
top of this document; none reads `GETMS()` or `GETSEC()`. Every wait whose limit is `busy_ceiling_ms` (up to 60 s)
uses the millisecond count of 24948–24950, never a clock span. Two clock spans exist today and are **replaced** by that
count: `initBusyWait()`'s `clkfreq / 1000 * INIT_BUSY_CEILING_MS` (22074, with its hook window at 22076, which keeps a
clock span: `test_init_line_ms` is capped at `INIT_BUSY_CEILING_MS * 4` today and is re-capped at 10 s) and
`judgePreselect()`'s `clkfreq / 1000 * PRESELECT_BUSY_MS` (22043). A clock span overflows 32 bits past about 12.6 s at
340 MHz, which a 60 s ceiling would reach. The clock-span waits that stay are each under 10 s: `waitDataToken()`
(24759–24760, its ceiling capped at 5 s, 1.7 × 10⁹ clocks at 340 MHz; a read-token ceiling above 10 s would have to
move to the millisecond count first), the ACMD41 loop (`WC_INIT_READY`, 4 s, 21551–21554) and the reply windows
(≤ 1 s). The recovery budget (§2.5.4) is a millisecond count advanced by `episodeTick()`; `setTestHoldLine()` (§7.1) is
a clock span capped at 10 s.

### 2.2 The preselect: no frame into a held-low line

`judgePreselect()` (22015–22044) returns nothing. Its caller in `cmdWithCRC()` (the preselect byte at 21824, the call at
21903 *(per audit)*) sends the frame whatever happened. It becomes:

`preselectReady(op, seen) : status`, called by `cmdWithCRC()`, `fetchDataRegisterOnce()`'s own preselect *(per
audit)*, and **new in `sendCmd13Transaction()`** (25520–25529, which today sends two CS-high bytes and then the frame).

- **Precondition:** CS low; `seen` is the preselect byte already clocked.
- **Judging `seen`:**
  - `$FF`: return `SUCCESS` at once. This is the happy path, and it costs nothing new.
  - `$00` or a release shape (`(seen & (seen + 1)) == 0`, the test of 22026–22032, kept): the line is held or is
    releasing. `waitBusyLine(WC_PRESELECT)` runs, with its own byte rule (§2.1): a byte inside the wait that is no busy
    level and no `$FF` is a stream (UNCONFIRMED, `E_TIMEOUT`, no frame). `SUCCESS` → proceed. Ceiling →
    `E_CARD_NEEDS_POWER_CYCLE`, with no frame.
  - `RX_EXPIRED`: the receive expired (an SCK stall). `raiseState(CST_UNCONFIRMED, CSRN_PHASE_UNKNOWN)`; return
    `E_TIMEOUT`; no frame.
  - any other byte (one that fails the release-shape test): the card is sending (a stream, or a token off the byte
    grid). `raiseState(CST_UNCONFIRMED, CSRN_PHASE_UNKNOWN)`; return `E_TIMEOUT`; no frame. *Today a non-busy shape
    ends the wait early and the frame goes out (22041–22042).*
- **Exempt, as today:** CMD0 and the init CMD12 sent with `send_unjudged` (the exemption list at 21903 *(per audit)*).
  Init's busy check (`initBusyWait()`) is its own rule (§2.1.1).
- **On a non-`SUCCESS` return**, `cmdWithCRC()` sends no frame. It ends the selection with `endTransaction()`, sets
  `cmd_r1_ms := -1`, and returns 0. That is the "no R1" shape every caller already handles (the
  `cmd_r1_ms < 0` tests at 24612, 25676, 25810, 25903, 25980). The card state then routes the call to recovery
  (§2.5) or refusal.
- **Test hook kept:** `test_force_preselect` (`setTestForcePreselect`, 9655).

#### 2.2.1 What a stream is in a CMD13 reply (round 2, item 4)

**One residual bit-7-set byte before an R1 is normal** (`CARD-BEHAVIORS.md` B14 and D11: healthy cards send one; today
it is passed over and recorded as `RF_OFF_GRID`, 25568–25569). It stays exactly that: passed over, recorded, no state
change, and the R1 after it is judged as usual. `sendCmd13Transaction()` calls the card **streaming** in two cases
only:
- **more than one non-`$FF` byte passed over in the one R1 window:** a second bit-7-set byte other than `$FF` before
  the R1, whether or not `$FF` bytes fall between the two (the first is recorded as today, and the second ends the wait
  at once);
- **a bit-7-clear byte where no R1 can be:** any of the six MISO bytes received while the frame itself goes out (the
  command byte, the four argument bytes when the argument transfer did not expire, the CRC byte) with bit 7 clear. A
  card answers only after a frame's last bit, and a card that is idle holds DataOut high while it receives one, so a
  bit-7-clear byte there is the card sending data.

**Its exact return in the stream case:** `r1 := CMD13_R1_STREAM` (CON, -2) and `status := 0`; CS is ended with
`endTransaction()` as on every other path; nothing more is clocked; `raiseState(CST_UNCONFIRMED, CSRN_PHASE_UNKNOWN)`;
the diagnostic records (25611–25616) read `last_cmd13_r1 = $FE` (the byte of -2; the timeout path keeps its `$FF`), and
`last_cmd13_status` and `last_cmd13_error` are not written (as for a timeout, `r1 < 0`). Today's two shapes are
unchanged: `r1 = -1, status = 0` for no R1 in the window, and `r1 ≥ 0` with its STATUS for a reply. **Every caller tests
`r1 < 0` for "no usable reply"** and none tests `r1 == -1` alone. Three test `== -1` today and change in the step that
adds the stream case (S3): `probeCmd13()` (25638), `checkCardStatus()` (26355, where -2 would otherwise fall to the
`r1 <> $00` arm and read as `E_IO_ERROR`; a stream returns `E_TIMEOUT` with the state UNCONFIRMED) and `testCMD13()`
(17463). `writeSector()`'s re-sent CMD13 already tests `< 0` (23941); `do_debug_raw_command()` passes the value on
(below).

**`do_debug_raw_command()` and `debugRawCommand()`** (25334–25335; doc 8430–8455): for CMD13 the method returns the
transaction's `r1` as it is, so -2 reaches the worker's `wk_data` for a stream. Because the catch-all then recovers the
card and repeats the command (§2.5.3), the reply the caller receives is the repeat's; a repeat that meets a stream
again ends in NEEDS_POWER_CYCLE and the call returns -1 (its status is not `SUCCESS`). `debugRawCommand()`'s doc is
rewritten to say this: -1 when no reply arrived, the op is refused or the call failed; a CMD13 that met a stream is
recovered and sent again, which `getRecoveryCounts()` shows, and its reply is the second one's.

### 2.3 `endCard(phase) : status` — the end-the-card step

This is the one bounded step that ends what the card may still be doing. It is used at every failure site that may
leave the card not idle (§3), at the hand-back (§2.7), and as `recoverCard()`'s first step (R1).

- **Precondition:** CS low or high (it raises and re-lowers CS itself where the phase needs it).
- **Postcondition:** CS high and one byte clocked (I2), on every path, the ceiling and expiry paths included. The state
  raised when the end is not confirmed (I5); never lowered. The status returned (I6).
- **Sets** `retry_owed := TRUE` when the step may have completed a write block with filler bytes. Such a sector's
  content is unknown until the operation is retried (§2.5).
- **Knows the operation's range:** the four sector primitives record `op_first_sector` and `op_count` (DAT longs) as
  they start, so the last-block tolerances below can be applied inside `endCard()` (W3).
- **No recursion (W11).** Inside `endCard()` (and inside `recoverCard()`), a CMD13 that shows a stream, a short
  capture, or an expiry **raises the state to UNCONFIRMED and returns** `E_TIMEOUT`. It never runs a nested
  `endCard()`. `sendCmd13Transaction()` itself never runs an end (§1.2, R4-F4).
- **The recovery budget (§2.5.4)** is armed by the first `endCard()` of a command, and every step of the sequence calls
  `episodeTick()` before it starts: a step that would start past the deadline is not started (T-m). `endCard()` holds
  `end_depth` raised for its whole run, so its waits, and only its waits and `recoverCard()`'s, are clipped (§2.1).

#### 2.3.1 The one judging rule (W3, W12, W5)

Every phase is judged by the same rule. **The end is confirmed when both hold:**
- **(a) the stop's R1**, where the phase sends a CMD12, is exactly `$00`, or exactly `$04` (illegal command: the card
  reports nothing to stop, because it had already left the operation). Any other value, a window that expires, or a
  short capture is not confirmed. **Every phase that may leave a multi-block write open sends a CMD12** (round 2,
  item 9): `$FD` is sent where the phase's wire sequence says, but **no end is ever confirmed by `$FD` alone**, because
  a card may ignore `$FD` after a refused block (`CARD-BEHAVIORS.md` B5); CMD12's R1 by (a) and the CMD13 by (b) confirm
  it.
- **(b) a CMD13** sent after it through `sendCmd13Transaction()` (preselect included) answers in frame with **R1 exactly
  `$00`**; or, after a multi-block write that ended exactly on the card's last sector with every block accepted, R1
  exactly `$40` with STATUS exactly `$80` (the conditions of `lastWriteBlockOutOfRange()`, 24531–24585, carried into
  `endCard()` unchanged).

**The CMD13's STATUS byte is request-level, never a reason to call the end unconfirmed.** It becomes the call's own
status by today's mapping: after `$0D`, STATUS carries the cause bits by design (7.3.3.1, 7.3.4), so `$0D` stays
`E_WRITE_REJECTED` with the card confirmed idle (W12); `OUT_OF_RANGE` alone after a multi-block read that ended exactly
on the card's last sector is ignored, as `lastBlockOutOfRange()` (23149–23168) already directs (4.3.3), and the read
stands. A confirmed end with a request-level error is not retried (§2.5.1), so a legal reply at the last sector can
never be repeated into a power-cycle verdict.

**The last-sector error token.** A read that ended exactly on the card's last sector may answer the stop with a data
error token carrying out-of-range (`$08`, 7.3.3.2) in the stop's NCR window, for the block past the end. When the read's
range ends on the last sector, that one byte is passed over and the R1 after it is judged by (a). Anywhere else, `$08`
in the window is taken as an R1 and fails (a).

**`CW_CMD13_UNRELIABLE` cards.** (b) cannot be asked, so it is skipped and counted in `end_cmd13_skipped`; the end then
rests on (a), and for a phase with no CMD12 on the busy end. `getRecoveryDetail()` reports the count (§4.2).

**A ceiling ends the sequence:** a busy that reaches it raises NEEDS_POWER_CYCLE and returns
`E_CARD_NEEDS_POWER_CYCLE` at once; nothing after it in the sequence is sent but the closing `endTransaction()`.

#### 2.3.2 Phases (CON `PH_*`)

| phase | value | when | wire sequence | confirmed when |
|---|---|---|---|---|
| `PH_NONE` | 0 | a command with no data phase | `endTransaction()` | always |
| `PH_READ_IDLE` | 1 | a read command was accepted and the card is sending nothing: the token wait ran out, a data error token came (7.2.3: the card "will not transmit any data") | `sendStopTransmission(TRUE)` (the stuff byte is the R1 when bit 7 is clear, 25147), the R1b busy (`WC_STOP_BUSY`), `endTransaction()`, then the CMD13 | the rule (a) + (b). A `$FE` block is drained as today (25184–25197) |
| `PH_READ_STREAM` | 2 | the card may be sending: an R1 then bytes that were no token, a burst cut short, a CMD13 that showed a stream | CS high + 1 byte, CS low (re-aligns the byte grid: the card's byte count starts at CS assertion, 7.2, as 25443–25444 says), then `sendStopTransmission(FALSE)` with the R1 in the NCR window (1–8 bytes after the stuff byte, §3 R2-F5). **No R1 in the window** (an idle card's R1 can fall in the stuff byte's slot, which the stream form skips): the stop is sent once more in the idle form, `sendStopTransmission(TRUE)`. Then the R1b busy, `endTransaction()`, the CMD13 | the rule |
| `PH_WRITE_SINGLE` | 3 | CMD24 accepted, its block possibly partial or waiting for its CRC (an expired burst, no data response, an expired token or CRC send; R4-F6) | `drainWriteBlock(badCrc)` (below). A data response seen: `waitBusyLine(WC_WRITE_BUSY)`, `endTransaction()`, the CMD13 | a data response (`xxx0sss1`) seen in the drain, the busy ends, and (b); `retry_owed := TRUE`. No data response in the whole drain: not confirmed |
| `PH_WRITE_MULTI` | 4 | CMD25 open, a block possibly partial or waiting for its CRC (R4-F6) | `drainWriteBlock(badCrc)`. A `$0B`/`$0D` seen there continues as `PH_WRITE_REFUSED` (R4-F6's refused-block arm). Otherwise `waitBusyLine(WC_WRITE_BUSY)`, `$FD` + one byte, `waitBusyLine(WC_WRITE_BUSY)` (the last busy, 500 ms mark), then **CMD12 as `stopWriteAfterError()` sends it** (R1 judged by (a): `$04` is the expected answer from a card the `$FD` already closed, `$00` from one that ignored it, B5), its R1b busy (`WC_STOP_BUSY`), `endTransaction()`, the CMD13 | the rule: (a) and (b), never the `$FD` busy alone (B5); `retry_owed := TRUE` |
| `PH_WRITE_REFUSED` | 5 | CMD25 open, the last block answered `$0B` or `$0D` | `waitBusyLine(WC_WRITE_BUSY)`, `stopWriteAfterError()` with its R1 **judged** (§3 R3-F3), `endTransaction()`, the CMD13 | the rule: (a) `$00`, or `$04` (the card already left the write), and (b). The STATUS cause bits after `$0D` are request-level: `E_WRITE_REJECTED` (W12) |
| `PH_BUSY` | 6 | only programming is owed, and no multi-block write can be open (a single-block write whose data response was accepted) | `waitBusyLine(WC_WRITE_BUSY)`, `endTransaction()`, the CMD13 | the busy ends and (b). A site where a CMD25 may still be open uses `PH_WRITE_MULTI`, never this phase (B5) |
| `PH_UNKNOWN` | 7 | the phase cannot be told: a held-low `$00` came where a data response belongs, an expired single-byte send in a write, the hand-back, recovery | **A stream is assumed first (C7)**: `waitIfHeld(WC_WRITE_BUSY)`; `drainWriteBlock(badCrc)` (-1 when no write was open); `waitIfHeld(WC_WRITE_BUSY)`; `$FD` + one byte; `waitIfHeld(WC_WRITE_BUSY)`; then the `PH_READ_STREAM` sequence (re-align, CMD12 in the stream form with `bIdle = FALSE`, and the idle form only when the stream form heard no R1); `endTransaction()`, the CMD13 | the rule; `retry_owed := TRUE` when the operation was a write |

*Why `PH_UNKNOWN` assumes a stream first (C7).* Sent in the idle form to a card that is streaming, the CMD12's stuff
slot holds a data byte; a data byte with bit 7 clear would be taken as the stop's R1, and a data `$00` as a clean stop.
That is the card-25 case. The stream form skips the stuff slot and takes the R1 only inside the NCR window; the idle form
is the fallback for a card that was not streaming and answered in the stuff slot. *Why `waitIfHeld()` and not
`waitBusyLine()`:* a streaming card's data bytes would end a busy wait as "a stream" (§2.1), which is right for a
write's busy but not here, where the stream is the expected case and the stop follows.

**`drainWriteBlock(badCrc) : result, byte`** (new, CS low). This is the "finish the block" branch the audit says went
in aa86d838 (audit 323), and it adopts R4-F6's proposal: a card that has had a block's clocks and is waiting for its
CRC is sent a **deliberately wrong CRC**, so it refuses the block instead of programming whatever the next command's
bytes would have made of it.
1. **The CRC is computed at every site before the drain (W2).** At both write burst sites the `calcDataCRC(p_buf,
   SECTOR_SIZE)` call moves above the burst-expiry test (from 23840 to before 23829 in `writeSector()`; from 24311 to
   before 24301 in `writeSectors()`), so the happy path computes it once, as now, and the expiry path has it too. The
   value is kept as `blk_crc` (DAT WORD) **before** the test-hook corruption (23841–23849, 24312–24319), which applies
   to `crc_sent` alone. `badCrc := (!blk_crc & $3F3F) | $8080`. Each of its bytes lies in `$80..$BF`: it differs from
   the true CRC's byte in every case (a byte in that range has its low six bits inverted; a byte outside it differs
   anyway), it is never a token (`$FC`, `$FD`, `$FE`), never `$FF`, and with bit 7 set never a command's first byte.
   *The former `(!calc | $8080)` can produce `$FC`–`$FE`, and `$FFFF` for an expired burst could be the true CRC.*
   A caller that has no write open (init's drain, R1-F7; a `PH_UNKNOWN` met outside a write) passes -1, and step 1 is
   skipped.
2. Clock `$FF` with `sp_poll_ff()` (20960), at most `SECTOR_SIZE + 2 + NCR_MAX_BYTES + 1` bytes (523 in all with step
   1), stopping at the first byte that is not `$FF` and continuing with what is left of the budget when that byte is
   not of the data-response form. **An expiry ends the drain at once (W6):** `sp_poll_ff()` returns `RX_EXPIRED` and
   has already torn down and stopped (20966–20968); the drain returns `DR_EXPIRED`, `endCard()` raises UNCONFIRMED, and
   nothing more is clocked in that `endCard()`.

The drain returns `DR_RESPONSE` and the byte at the first byte of the data-response form (`(b & $11) == $01`),
`DR_NONE` when the budget ran out, or `DR_EXPIRED`. How each card takes it:
- **Waiting for the CRC:** it takes step 1 as the CRC and answers `$0B`. That gives R4-F6's refused-block arm:
  `PH_WRITE_REFUSED` for a multi-block write, the busy and end for a single one.
- **In the middle of a block:** it takes step 1 and the `$FF`s as data, and the `$FF $FF` that complete the block as
  its CRC. That CRC is wrong for the block (a 1 in 65,536 chance otherwise), so a card checking CRC answers `$0B`.
- **Waiting for a start token:** it reads the bytes as idle.
- **In the transfer state:** it ignores the bytes. None has bit 7 clear, so none can be a command's first byte.
- **Streaming a read** (`PH_UNKNOWN` only): the bytes read are data; a data byte of the data-response form stops the
  drain early, which is harmless, since the stream-first stop follows.

So the drain is harmless in every state. It costs 523 bytes (about 0.17 ms at 25 MHz), and only on a failure path.
*With data CRC checking off (`CW_NO_DATA_CRC`) a card takes any CRC, so the block may be programmed. That is why
`retry_owed` is set: the retry writes the held data over it.* (OPEN-17 (a).)

**Judging is exact (I4).** Each R1 is compared with the one value the phase allows (§2.3.1), never against an error
mask. Anything else, an R1 window that expires, or a short capture (`sp_read_ff()` returning fewer bytes than asked)
gives `raiseState(CST_UNCONFIRMED, CSRN_STOP_UNCONFIRMED)` and returns `E_TIMEOUT`.

**Hooks:** `test_force_stop_unconfirmed` (§7.1) forges the verdict *after* the real sequence has run, as
`test_force_cmd13` forges a CMD13 (25604).

`recoverToIdle()` (25434–25475) is no longer called at any failure site. It survives only as the CS-high clock helper
`endCard()` and `recoverCard()` use, and loses its MISO check and return value (T7, §3 R4-F5).

### 2.4 `recoverCard(bGate) : status` — re-initialise and prove

This reuses init's start-up sequence. It does **not** call the whole `initCard()`. `initCard()` resets the per-card
state (21152–21169 *(per audit)*), clears `cmd_crc_on`, resets the HEALTH counters, re-runs the probes (which read
sector 0 into `buf`, `probeDataCrc()` 26027) and re-identifies the card. Any of those would break the rule that the
mount, the handles and the caches survive.

**Precondition (C20):** `card_identified` (a DAT byte set by `initCard()`'s full success and cleared at init entry and
by the hand-back) is TRUE. `recoverCard()` needs what a completed init recorded (`hcs`, the CMD8 echo, the speed
target); without it, it returns `E_CARD_NEEDS_POWER_CYCLE` with `CSRN_REINIT_FAILED` and sends nothing. The gate never
recovers in a command that starts in MODE_NONE (§2.5.2), and the catch-all's recovery after an unmount still has the
mount's init record, so this fires only after an init that failed (its entry clears `card_identified`), for instance
the whole-init fallback of `settleDefaultSpeed()`; a recovery could not succeed there anyway.

**Step 0, the split (refactor only, no behaviour change; §8 step S6).** `initCard()` (21092–21724) is cut into four
PRIs, which it then calls in order:
1. `initCardReset()` — the per-card resets, `POWER_ON_DELAY_MS`, the start-up clocks (21092–21300 *(per audit)*);
2. `initCardStartup() : status` — init's CMD12, the CMD0 loop with `initBusyWait()`, CMD8, ACMD41, CMD58, CMD16 on SDSC
   (21300–21653 *(per audit)*). It reads and writes only `hcs`, the card version and `last_init_error`;
3. `initCardIdentify()` — step 8: `identifyCard()`, `setOptimalSpeed()` (21659 on);
4. `initCardProbes()` — `probeCmd13`, `probeCmd23`, `probeCommandCrc`, `probeDataCrc`, `probeSpiCeiling`,
   `enableCrcByDefault`.

**`recoverCard(bGate)`, in order.** `bGate` is TRUE for the gate's recovery (T-g), which neither checks nor spends
`recovery_spent` (item 36). `reinit_active` is set for the whole call, so the frame senders' entry gate (§2.5.5) lets
its frames through, and `end_depth` is raised for the whole call, so its waits draw on the budget (§2.1, §2.5.4).
**`recoverCard()` never calls `initCard()` or `settleDefaultSpeed()`** (round 2, item 2): either would reset what the
recovery must keep (§2.4 opening), and `settleDefaultSpeed()` can itself call `initCard()` (27246–27300).

| step | wire | must read | on failure |
|---|---|---|---|
| R0 | none: `handback_active`? `NOT bGate AND recovery_spent`? `card_identified`? budget left (`episodeTick()`, §2.5.4)? | — | `handback_active`: return `E_CARD_NEEDS_POWER_CYCLE` at once, no wire, no state change and no count (the hand-back cannot start a recovery, §2.7; C2 (d) makes the call unreachable, this is the backstop). Otherwise NEEDS_POWER_CYCLE with `CSRN_RETRY_FAILED`, `CSRN_REINIT_FAILED` or `CSRN_EPISODE_DEADLINE`; return |
| R1 | `endCard(PH_UNKNOWN)` first, unless the caller has just run it | (its own rules) | a ceiling here: NEEDS_POWER_CYCLE; return. Unconfirmed: go on (the re-init is what settles it) |
| R2 | **save** `saved_target_hz := current_spi_target_hz`, `was_hs := hs_mode_active` and `saved_hs := was_hs AND driver_mode <> MODE_NONE` (an unmount or a stop has set `MODE_NONE` and wants the card left in default speed, so a recovery made by its catch-all restores no high speed, and `hs_mode_active := FALSE` is set at R4 when `was_hs AND NOT saved_hs`) (C6: `applySPISpeed()` overwrites the target, 20366; the probe at 26195 saves it the same way); then `applySPISpeed(400_000)`; CS high and 80 clocks through the smart pins (no bit-bang; the start-up clocks of `initCardReset()` are not re-run) | — | — |
| R3 | `initCardStartup()` | CMD0 `$01`; CMD8 echo equal to the mount's (a v2 card must answer v2); ACMD41 `$00` within `WC_INIT_READY`; CMD58 bit 31 set and CCS equal to the recorded `hcs`; CMD16 `$00` on SDSC | `CSRN_REINIT_FAILED`; CMD0 is sent once more so the card is left idle, not half-initialised (the aa86d838 `reinitForResend` rule); return |
| R4 | the default-speed host clock: `applySPISpeed(saved_target_hz)` when `was_hs` is FALSE; `setOptimalSpeed()` (host only, 27070–27079) when it is TRUE, because the saved target is then the high-speed rate (`applySPISpeed(50_000_000)` wrote it, 20366) and a card that CMD0 has just put in default speed must not be clocked at it | — | — |
| R5 | CMD59 with the CRC mode held before (`do_set_cmd_crc(cmd_crc_on)`, 25882), always sent so the mode is known whatever CMD0 did | R1 exactly `$00` | `CSRN_REINIT_FAILED` |
| R6 | high speed, when `saved_hs` was TRUE: `applyHighSpeed()` then `applySPISpeed(50_000_000)` with the held `hs_read_delay` (no new delay sweep) | `applyHighSpeed()` returns `SUCCESS`, as `do_attempt_high_speed()` takes it (17649) | **recovery continues at default speed** (round 2, item 2): no `settleDefaultSpeed()`, no `initCard()`, no switch-back; the host clock stays where R4 put it; `hs_mode_active := FALSE`, `hs_read_delay := 0`, `hs_lost_count++`, and the reason is recorded in `last_recovery_hs` (`applyHighSpeed()`'s code; `HS_RESTORE_NOT_RUN` = 1 when `saved_hs` was FALSE; `SUCCESS` when restored), read by `getLastRecovery()` (§4.2). **Not** a recovery failure: R7 and R8 run at default speed, and the proof alone decides whether the state is lowered. A card the failed switch left on high-speed timing that the proof cannot read is a proof failure, bounded like any other. **OPEN-5** (stack, decided at S8) |
| R7 | proof part 1: CMD13 via `sendCmd13Transaction()`, preselect included | R1 `$00`, STATUS `$00` exactly; skipped on `CW_CMD13_UNRELIABLE`, counted in `proof_cmd13_skipped` | `CSRN_PROOF_FAILED` |
| R8 | proof part 2: `proof_sec_in_buf := -1` **first** (W1: `readSector` skips the card on a tag hit, 22212), then `readSectorOnce(PROOF_SECTOR, BUF_PROOF)`, the streamer read into the dedicated proof buffer (§2.4.2), then `got := calcDataCRC(@proof_buf, SECTOR_SIZE)` | `SUCCESS`, and `got == proof_crc` when `proof_crc_valid`; otherwise the read's own CRC-16 check must have run and passed (data CRC on) | `CSRN_PROOF_FAILED` |
| R9 | `card_state := CST_READY`, `card_state_reason := CSRN_NONE` (one of the two lowering writes), `recovery_spent := TRUE` unless `bGate`, `recoveries_proven++` | — | — |

A failure at any step raises `card_state` to `CST_NEEDS_POWER_CYCLE` with that step's reason, sets `recovery_spent :=
TRUE` unless `bGate`, increments `recoveries_failed` and returns `E_CARD_NEEDS_POWER_CYCLE`. Whatever the outcome, the
reason that called for the recovery and the step it ended at are kept in `last_recovery_reason` and `last_recovery_step`
(§4.2), which stay readable after the state is READY again (C14).

**`settleDefaultSpeed()` outside recovery (round 2, item 2).** It keeps its whole-init fallback (27246–27300) for the
driver's own exits from high speed, and it **runs in no recovery**: it is never reached while `reinit_active`,
`end_depth > 0` or `handback_active` is set. `do_unmount()`'s call (14472–14477) is reached **only when the state is
`CST_READY`**: the block becomes `if hs_mode_active AND card_state == CST_READY`. Otherwise, with `hs_mode_active`
set, it sends nothing: `hs_mode_active := FALSE` and `setOptimalSpeed()` (host only), as the no-traffic form does
(§2.5.2), whether the gate left NEEDS_POWER_CYCLE or an earlier unmount step's wrapper raised it. The state cannot be
UNCONFIRMED there, because every card step before it ends through a wrapper. The same guard
applies to `do_attempt_high_speed()`'s two calls (17664, 17706) and `CMD_READ_SWITCH_RESULT`'s (11751), which run only
after the gate has left the state READY. An `initCard()` that `settleDefaultSpeed()` makes is an init, not a recovery:
its full success is one of the two lowering writers (§1.2), and it is what settles the UNCONFIRMED that an unconfirmed
switch-back raises (R1-F11). An init there that fails leaves the state raised, and the catch-all then settles it
(`card_identified` is clear after a failed init, so the recovery stops at R0 with NEEDS_POWER_CYCLE, bounded).

**`last_calc_crc` does not exist (W15).** The proof computes its own CRC over `proof_buf` (R8). The DAT `crc_calc`
(2073) is not used: `readSector` sets it only when it checks the data CRC (22616–22619), so on a `CW_NO_DATA_CRC` card it
is stale.

**What survives (settled):** `F_MOUNTED` and every volume field; every handle and its buffer; `buf`, `dir_buf`,
`fat_buf` and their tags, **all untouched** (the proof has its own buffer); `cmd13_reliable`, `cmd23_supported`,
`card_warning_flags`, `cmd_crc_on`, `hs_mode_active` (unless R6 falls back); the HEALTH counters; the card size; the
speed target. **What it changes:** the card's own state, `last_init_error`, the recovery counters, `proof_buf`.

#### 2.4.1 The proof sector and `proof_crc`

- `PROOF_SECTOR = 0` (the MBR: present on every card, read at every init by `probeDataCrc()`, written only by format).
  OPEN-6 (a).
- `proof_crc` (WORD) and `proof_crc_valid` (BYTE) in DAT:
  - set by `probeDataCrc()` (26027–26118) from its `calc_crc` (26080) when its read got a token and 512 bytes;
  - refreshed by any `readSectorOnce(0, …)` whose received CRC matched (`proof_crc := crc_calc` where `crc_calc ==
    crc_recv`, 22629);
  - set from `blk_crc` (the uncorrupted CRC, §2.3) by any successful `writeSector(0, …)` and by a `writeSectors()` whose
    range starts at 0 (block 0's `blk_crc`);
  - cleared (`proof_crc_valid := FALSE`) by any failed write covering sector 0, and at `start()`.
- With neither `proof_crc_valid` nor a validating data CRC (`CW_NO_DATA_CRC` and no reference held), R8 accepts a read
  that returned `SUCCESS` and counts `proof_unverified++`. OPEN-7 (a).

#### 2.4.2 The proof buffer (item 38; replaces the scratch cache)

The draft borrowed one of the three sector caches for the proof read, on the claim that the caches hold clean copies.
**That claim fails for at least one caller, so the proof read has its own 512-byte buffer.** The counterexample, from
the source:
- A handle flush copies the handle buffer into `buf` and calls `storeSector(_, BUF_DATA)` with the bytes not yet on the
  card (23214–23217).
- `storeSector()` calls `markVolumeDirty(BUF_DATA, …)` before the transfer, which calls `writeVolumeFlags(FALSE,
  BUF_FAT)` (19005), which writes FAT[1] with `writeSector(fat_sec, BUF_FAT)` (19077).
- Under the draft's rule the scratch for `writeSector(_, BUF_FAT)` was `BUF_DATA`. A recovery there would have read
  sector 0 into `buf` over the handle's unwritten bytes, and the payload write that follows would have written the MBR's
  bytes to the file's sector.

More generally, every in-place edit (`dir_buf` or `fat_buf` changed under a valid tag before its `storeSector()`) holds
unwritten bytes under a valid tag, and writes nest (the volume mark runs inside the payload's write), so no per-caller
proof is practical. A dedicated buffer needs none.

- **DAT:** `proof_buf` (128 longs, 512 bytes) and `proof_sec_in_buf` (LONG). **Hub cost: 516 bytes**, plus one `case`
  arm.
- `readSector`'s buffer `case` (22197–22206) gains `BUF_PROOF: p_buf := @proof_buf, p_cache := @proof_sec_in_buf`.
  Only R8 passes `BUF_PROOF`.
- `scratchFor()` and the draft's R9 (give the scratch back) are removed. OPEN-8 is moot (§9).

### 2.5 Retry once

#### 2.5.1 The wrappers

The four sector primitives are renamed `readSectorOnce`, `writeSectorOnce`, `readSectorsOnce`, `writeSectorsOnce`
(their bodies, signatures and locals unchanged). New PRIs take the old names, so the 177 existing call sites (counted
with `grep -cE "\b(readSector|writeSector|readSectors|writeSectors)\(" src/micro_sd_fat32_fs.spin2`) are untouched:

```
PRI readSector(sector, buf_type) : status
  if card_state == CST_NEEDS_POWER_CYCLE          ' entry gate (W9): no wire traffic
    return E_CARD_NEEDS_POWER_CYCLE
  retry_owed := FALSE
  status := readSectorOnce(sector, buf_type)
  if card_state == CST_UNCONFIRMED
    if recoverCard(FALSE) <> SUCCESS              ' the call's own recovery (spends recovery_spent)
      return E_CARD_NEEDS_POWER_CYCLE
    retried_ops++
    status := readSectorOnce(sector, buf_type)
    if card_state <> CST_READY
      status := failRetry()                       ' raises NEEDS_POWER_CYCLE, CSRN_RETRY_FAILED; returns the code
  elseif card_state == CST_NEEDS_POWER_CYCLE
    status := E_CARD_NEEDS_POWER_CYCLE
```

Each write wrapper also retries once, without recovery, when the call returned with `card_state == CST_READY` but
`retry_owed` set (a block finished with filler, §2.3). `writeSectors`' retry rewrites the whole range from the caller's
buffer. Both forms are idempotent: the driver still holds the data (settled).

**The bound (round 2, item 9): one retry per wrapper call, so at most two `*Once` attempts.** The second attempt is
made for one reason only, whichever came first: a proven own recovery (UNCONFIRMED after the first), or `retry_owed`
with the state READY. It is never made twice, and `retry_owed` is not looked at after it. A write wrapper is therefore:

```
PRI writeSector(sector, buf_type) : status
  if card_state == CST_NEEDS_POWER_CYCLE
    return E_CARD_NEEDS_POWER_CYCLE
  retry_owed := FALSE
  status := writeSectorOnce(sector, buf_type)
  if card_state == CST_UNCONFIRMED
    if recoverCard(FALSE) <> SUCCESS
      return E_CARD_NEEDS_POWER_CYCLE
  elseif card_state == CST_NEEDS_POWER_CYCLE
    return E_CARD_NEEDS_POWER_CYCLE
  elseifnot retry_owed
    return                                        ' READY and nothing owed: the first attempt's status stands
  retried_ops++                                   ' the one retry: after a proven recovery, or for retry_owed
  retry_owed := FALSE
  status := writeSectorOnce(sector, buf_type)
  if card_state <> CST_READY
    status := failRetry()
```

A second attempt that again ends with `retry_owed` set and the state READY returns its own status, which is a failure
code (an attempt sets `retry_owed` only on a failure path): the card is confirmed idle, the range's content is unknown,
and the caller has the error. Per wrapper call: at most two attempts and one own recovery; per API call, at most one
own recovery (`recovery_spent`) plus the gate's.

**No retry where the card was left confirmed idle and the failure concerns the request**: out of range, the metadata
floor, `$0D` with the end confirmed (its STATUS cause bits are request-level, §2.3.1), a CRC error after the existing
CRC retries, a CMD13 STATUS with error bits, the last-sector tolerances. Those keep their codes as today (I6).

**Callers that must not recurse into recovery** call `*Once` directly: `recoverCard()`'s proof read (R8),
`probeDataCrc()`, the high-speed verify reads (`hsSelectDelay`/`hsVerifyAt`), and `readSectorSlow()` (DEBUG).

#### 2.5.2 The gate

`cardGate(cmdCode) : status`, in the dispatcher.

**Placement (C20).** After the mode enforcement (11345–11362), so a command refused for its mode is refused before any
card traffic, and inside the `CMD_MOUNT` arm after the "already mounted" early path (11376–11377), so a mount of a
mounted volume reads nothing. **The gate never recovers in a command that starts in MODE_NONE:** there only `MOUNT`,
`INIT_CARD_ONLY` and `STOP` reach the card (R5-A10 adds the mode check to the raw arms); the first two take the full
init (below), and `STOP` takes the hand-back's rules (§2.7). **One recovery does run in MODE_NONE, and it is not the
gate's:** the catch-all after an unmount (an `UNMOUNT` command, or `CMD_STOP`'s final unmount) runs after `do_unmount()`
has set MODE_NONE. Its precondition holds there, because `card_identified` is cleared only by an init's entry and by
the hand-back's H7, and its R2 restores no high speed in MODE_NONE (§2.4).

**Exempt** (no wire, no gate): `CMD_NONE`, `SET/GET_DATE`, `TELL_H`, `FILESIZE_H`, `EOF_H`, `CMD_TEST_HOLD`,
`CMD_TEST_CLOCK`, `CMD_TEST_INVAL_CACHES`, `CMD_TEST_INVAL_RANGE`, `CMD_APPLY_CLOCK_STATE`, `CMD_SET_BUSY_CEILING`,
`CMD_CLEAR_WAIT_RECORDS` (§4.2), and `CMD_TEST_PROBE_IDLE`, which has its own handling (§7.1). The draft also listed
`FILESIZE`; S8 confirms every entry against its arm, and an arm that can reach the card (a lookup by name reads the
directory) is not exempt.

- `CST_READY`: `SUCCESS`, no wire.
- `CST_NEEDS_POWER_CYCLE`, ordinary command: `sampleLine()` (§2.6). `$FF` → `recoverCard(TRUE)`. A proof → proceed.
  Anything else → the command returns `E_CARD_NEEDS_POWER_CYCLE` and sends no frame.
- `CST_NEEDS_POWER_CYCLE`, `MOUNT` or `INIT_CARD_ONLY`: **no sample**; the full `initCard()` runs (T-j, and §1.4 for
  why). Its full success → READY and the mount proceeds; its failure → the command's status, the state as §1.2 leaves it.
- `UNMOUNT`: the gate as for an ordinary command. If the state is still `CST_NEEDS_POWER_CYCLE` after it,
  `do_unmount()` runs its **no-traffic form** (W9): every handle is freed and its unwritten data discarded, the caches
  are dropped, `F_MOUNTED` and the mode are cleared, the volume fields are cleared, `hs_mode_active := FALSE` and the host
  clock goes to `setOptimalSpeed()`'s rate (host-only, 27070–27079). It sends nothing: no sync, no FSInfo, no FAT[1], no
  CMD6 switch-back. It returns `E_CARD_NEEDS_POWER_CYCLE` (data in dirty handles was lost, and the call says so).
- `STOP`: the arm's own rules (§2.7). When a volume is mounted, the final unmount takes the gate first as `UNMOUNT`
  does, then the catch-all runs (§2.5.3), then the hand-back; the hand-back's H1 uses the gate's sample if the gate took
  one in this command (one sample per call).

#### 2.5.3 The catch-all (with the retry, C12)

The catch-all is one PRI, `catchAll(cmdCode, status) : status`. A `CST_UNCONFIRMED` left by a path with no wrapper
runs `recoverCard(FALSE)`. **On a proof, the command is run once more** where it is retried (below; the settled design:
retry once after a proven recovery), by re-entering its dispatch arm with the same parameters; its second status is the
one returned, and `retried_ops++`. A second UNCONFIRMED after the retry → `failRetry()`. On a failed recovery the
command returns `E_CARD_NEEDS_POWER_CYCLE`. This is what makes invariant S1 hold.

**Where it is called (round 2, item 6): three places, so no command escapes it.**
- **The dispatcher's finalisation** (beside `wedgedStatus()` at 11924), for every command that publishes through it.
  `UNMOUNT` is covered here.
- **The end of `do_idle_flush()`**, explicitly: the flush is not a dispatched command and never reaches the
  finalisation (§2.5.6).
- **The `CMD_STOP` arm**, explicitly, after the final unmount and **before the hand-back**: the arm publishes its own
  answer and returns (11381–11455), so it never reaches the finalisation either. The hand-back therefore always meets
  READY or NEEDS_POWER_CYCLE, never UNCONFIRMED (§2.7).

C2 checks that `catchAll(` appears exactly in those three places.

The commands that can reach the catch-all, each idempotent, so each is retried: the register reads (`CMD_READ_SCR`,
`CMD_READ_CID`, `CMD_READ_CSD`, `CMD_READ_SD_STATUS`), the CMD6 queries and the switch with its switch-back
(`CMD_READ_SWITCH_STATUS`, `CMD_READ_SWITCH_RESULT`, `CMD_CHECK_HS_CAPABILITY`, `CMD_ATTEMPT_HIGH_SPEED`), the CRC setter
(`CMD_SET_CMD_CRC`, CMD59), `CMD_TEST_CMD13`, and the diagnostics (`CMD_DEBUG_RAW_COMMAND`, `CMD_DEBUG_RAW_FRAME`,
`CMD_DEBUG_CMD6_RAW`: CMD0, CMD8, CMD12, CMD13, CMD58, CMD59 and CMD6 are each idempotent; the reply returned is the
retry's, and the retry is visible in `getRecoveryCounts()`).

**These cases do not retry, and none is an operation the settled rule covers:**
- `MOUNT` and `INIT_CARD_ONLY`: init is the recovery. An init that leaves UNCONFIRMED raises it to NEEDS_POWER_CYCLE
  (§1.2), and the caller's next mount is the retry (T-j). `recoverCard()` cannot run there: it needs a completed init's
  record (§2.4 precondition).
- `CMD_TEST_PROBE_IDLE` (hooks only): it reports what it saw; the catch-all recovers the card after it but does not
  repeat it, so the report is the first observation (§7.1).
- **`UNMOUNT` and `CMD_STOP`'s final unmount:** recovered, not repeated. By the catch-all the volume is already
  released (MODE_NONE, the handles freed), so a second run would be a different operation (it would find nothing
  mounted). Every card write of the unmount went through a wrapper and had its own retry; what can leave UNCONFIRMED is
  the unwrapped switch-back (R1-F11), and a proven recovery leaves the card in default speed (CMD0 at R3, and no
  high-speed restore in MODE_NONE, R2), which is what the switch-back was for. The unmount's own status is returned
  when it failed; otherwise `E_CARD_NEEDS_POWER_CYCLE` when the recovery failed, and the unmount's `SUCCESS` when it
  was proven.
- **The idle flush:** recovered, not repeated. Its writes go through the wrappers (each with its own retry); an
  UNCONFIRMED at its end comes from an unwrapped path, and the next idle period's flush is the repeat.

#### 2.5.4 One recovery budget per command (W7)

A failure episode is bounded as a whole, so that a wait near its ceiling early in the episode shortens the ones after it.
- **Armed** by the first of these in a top-level API call (or idle-flush pass): the gate's sample, `endCard()`,
  `recoverCard()`. `EPISODE_BUDGET_MS = 2 × busy_ceiling_ms + EPISODE_FIXED_MS` and `EPISODE_FIXED_MS = 12_000`, so up
  to 132 s at the 60 s ceiling. The fixed part is one recovery's own waits: CMD8's two lost replies before its third
  attempt (2 s), ACMD41 (`WC_INIT_READY`, 4 s), the proof's token at its longest (5 s on SDSC), and the reply windows,
  rounded up. The ceiling part is one busy near its ceiling in an end and one in a recovery's end.
- **Counted in whole milliseconds from the lower long, never with `GETMS()` (round 2, item 1).** The budget can exceed
  one counter wrap (13.4 s at 320 MHz, 12.6 s at 340 MHz), so it is no clock span. Arming sets `episode_ct := GETCT()`,
  `episode_ms := 0` and `episode_armed := TRUE`. **`episodeTick() : leftMs`** advances the count as `waitBusyComplete()`
  does (24948–24950): `repeat while (GETCT() - episode_ct) +>= clkfreq / 1000`, `episode_ct += clkfreq / 1000`,
  `episode_ms++`; it returns `EPISODE_BUDGET_MS - episode_ms` (≤ 0 is the deadline). It is called before every step of
  `endCard()` and `recoverCard()` and once per millisecond counted inside each of their millisecond-count waits. The
  longest gap between two calls is one clock-span wait inside them (the proof's token wait, at most 5 s on SDSC; the
  ACMD41 loop, 4 s), against a wrap of 12.6 s at 340 MHz, so the count is exact. A clock-span wait inside a recovery
  is clipped by taking the smaller of its span and the budget left as its span.
- **Shared, and it clips only recovery waits (round 2, item 3).** Every `endCard()`, `recoverCard()` (the gate's and
  the call's own) and every end the retry reaches draws on it. Each busy, token and init wait **inside `endCard()` or
  `recoverCard()`** (`end_depth > 0`) is clipped to the time left (§2.1); each of their steps checks the deadline before
  it starts. **A primary command's class wait is never shortened**: the first attempt's and the retry's own transfers
  run to their normal per-class ceilings, since a transfer takes as long as it takes. `initCard()`'s waits are not
  clipped either (an init is no recovery).
- **At the deadline:** T-m, NEEDS_POWER_CYCLE with `CSRN_EPISODE_DEADLINE`, `episode_deadline_hits++`.
- **Reset** (`episode_armed := FALSE`) only at the dispatcher's command start and at the idle flush's start, with
  `recovery_spent` (§1.4); never at the catch-all's re-entry of an arm.

**Worst case per command**, from these rules (ceiling `c` = `busy_ceiling_ms`; the reply windows are at most 1 s):

| command | worst case | defaults (c = 2 s) | at c = 60 s |
|---|---|---|---|
| a sector read or write, any API call that makes one | its first attempt + the retry's transfer + `2c + 12 s` + 1 s | attempts + 17 s | attempts + 133 s |
| `mount()` / `initCardOnly()` | the init (its busy check ≤ c, the CMD0 retries, ACMD41 4 s, reply windows) + the mount's reads, each bounded as above | about 8 s + reads | about 66 s + reads |
| `stop()` | the final unmount (as above) + the hand-back: H2 within the budget, H3 ≤ c, CMD59 and CMD0 ≤ 1 s each | unmount + about 21 s | unmount + about 195 s |
| the idle flush | as a sector write, per write it makes | — | — |

The per-wait ceiling alone left an episode unbounded by anything but the count of its waits (an end of `PH_UNKNOWN` has
three, a recovery four more, a gate recovery four more).

#### 2.5.5 The entry gate of the frame senders (W9, C2)

The four wrappers (above) and the five methods that start a command frame — `cmdWithCRC()`, `sendStopTransmission()`,
`stopWriteAfterError()`, `sendCmd13Transaction()`, `fetchDataRegisterOnce()` — check on entry:
`card_state == CST_NEEDS_POWER_CYCLE AND NOT reinit_active AND NOT handback_active`. When it holds they send nothing and
return their "no reply" shape (`cmd_r1_ms := -1` and 0 for `cmdWithCRC()`; `E_CARD_NEEDS_POWER_CYCLE` for the rest). That covers the
unwrapped CMD6 switch-back in `do_unmount()` (14472–14477) and every other unwrapped command. `setOptimalSpeed()` sends
nothing and needs no gate.

`reinit_active` (DAT byte) is set for the whole of `initCard()` (T-j) and of `recoverCard()`. **`handback_active`**
(DAT byte, round 2, item 5) is set for the whole of the hand-back's H-steps (§2.7). Neither is set anywhere else.
**The frame counter sits at one place:** the six `sp_transfer_8($40 | …)` command-byte sites (21905, 25116/25129,
25400/25412, 25530, 26553) call one PRI, `frameStart(op)`, which clocks the byte and, in a test-hook build, counts
`test_frames_sent++` and, when the state is NEEDS_POWER_CYCLE and both `reinit_active` and `handback_active` are clear,
`test_frames_in_npc++` (C11). C2 checks that no `sp_transfer_8($40` remains outside `frameStart()` (§6).

#### 2.5.6 The idle flush (C19)

`do_idle_flush()` (15828) is a worker command for every rule above: it clears `recovery_spent` and resets the budget at
its start, runs only in `CST_READY` (in NEEDS_POWER_CYCLE it records `E_CARD_NEEDS_POWER_CYCLE` once through
`recordFlushError()`, 15885, and sends nothing: unprompted traffic to such a card is not wanted, so it takes no
sample), and **calls `catchAll()` explicitly as its last statement** (round 2, item 6: it is not dispatched, so the
finalisation never sees it), so S1 holds after it. The catch-all recovers there and does not repeat the flush (§2.5.3).
Its writes go through the wrappers.

### 2.6 `sampleLine() : byte` — the power-cycle state's re-check

- **Wire:** `pinl(cs)`, `sp_transfer_8($FF)`, `endTransaction()`: eight clocks with CS low and MOSI high, then CS high
  and one byte. `$FF` carries no command start bit, so a card in any state ignores it.
- **Returns** the byte. `$FF` means the card has released the line. `$00` means it is still busy (or, for a card just
  powered, is not yet in SPI mode, which is why a mount does not sample, §1.4). `RX_EXPIRED`, or any other byte, means
  not released.
- **It decides only whether to try a recovery (W5).** A `$FF` proves nothing about the card's state; the recovery that
  follows is what proves it.
- **Once per call:** the gate samples once, and never loops on it (settled).
- **Why not `pinr(miso)`:** with MISO in `P_SYNC_RX`, `pinr` reads the smart pin's flag, not the level (T7). A
  deselected card tri-states DataOut with no pull-up configured (25458–25464), so a level read with CS high means
  nothing either. Only a selected, clocked byte is meaningful.
- **It is not traffic to the card (C22).** The audit's stage 3 says "`stop()` sends nothing". This design reads that as
  *no frame and no data*: one selected byte of `$FF`, which no card in any state takes as a command or as data, is the
  sample. The audit document's wording is to be brought into line by the arbiter (it is outside this document).

### 2.7 The hand-back (the `CMD_STOP` arm and `do_release_card()`)

Today, in order (11381–11455; 25955–25996): `do_set_cmd_crc(CMD59_CRC_OFF)` if `cmd_crc_on`, then the busy wait (held
to 1 s), then a bare `pinh(cs)` (25972), then CMD0 **sent anyway** (25929–25932), then 16 clocks and pinclear. The
results reach DEBUG only (11183–11184 *(per audit)*: "logged, never returned").

**Before the hand-back** the arm runs the final unmount (when mounted) and then `catchAll()` (§2.5.3, round 2 item 6),
so the hand-back meets READY or NEEDS_POWER_CYCLE, never UNCONFIRMED.

**The H-steps run under `handback_active` (round 2, item 5).** The arm sets it before H0 and clears it after H7. While
it is set:
- the frame senders' entry gate passes their frames (§2.5.5), so H2's CMD12 and CMD13, H4's CMD59 and H5's CMD0 go out
  in NEEDS_POWER_CYCLE when H1 read `$FF`; `reinit_active` is not used by the hand-back;
- **no wrapper may be called**: the H-steps call `sampleLine()`, `endCard()`, `waitBusyLine()`, `do_set_cmd_crc()`
  and the frame senders only, never `readSector`/`writeSector`/`readSectors`/`writeSectors` (C2 (d) checks it);
- **no recovery may start**: `recoverCard()` returns at R0 (§2.4), and `catchAll()` is not called after H0.

**The state and `hand_back_status` are published after the last H-step.** The H-steps record into locals: the first
failing step's code, and whether T-l's raise is owed. After H7, and before the arm publishes the stopper's answer, the
arm writes `hand_back_status`, makes T-l's `raiseState(CST_NEEDS_POWER_CYCLE, CSRN_HANDBACK_RESET)` when it is owed,
and clears `handback_active`. Nothing writes either afterwards, so `lastHandBackStatus()` and `cardState()` read a
consistent pair once `stop()` has returned. (A raise made inside H2's `endCard()` is written where it happens, as
every raise is; it is published to the caller by the same answer.) **The hand-back never lowers the state:** a card
handed back idle from NEEDS_POWER_CYCLE (H1 read `$FF`, H2 confirmed, CMD0 answered idle) gets `hand_back_status :=
SUCCESS` and still reads NEEDS_POWER_CYCLE; the next mount's full init (T-j) is what lowers it.

The new order:

| step | when | wire | judged |
|---|---|---|---|
| H0 | `card_answered` FALSE | none (pinclear only, as today, 25943–25945) | status owed: `SUCCESS` |
| H1 | `card_state == CST_NEEDS_POWER_CYCLE` | `sampleLine()` once, or the gate's sample if it ran in this command. Not `$FF` → **send nothing more**; go straight to H7 (no H6 clocks) | not `$FF`: status owed `E_CARD_NEEDS_POWER_CYCLE` |
| H2 | H1 read `$FF` (a READY card's last end was confirmed, so it needs none; UNCONFIRMED cannot reach here, and is still listed as a defensive condition) | `endCard(PH_UNKNOWN)` (it ends with CS high and one byte) | §2.3. A ceiling inside it goes to H5 as H3's does |
| H3 | always, unless H1 refused | **`pinl(cs)` first** (W10: H2 left CS high, and a deselected card does not show busy, 7.2.4); `waitBusyLine(WC_HANDBACK)`, the HEALTH busy fields saved and restored as today (25957–25978); **then `endTransaction()`**: CS high and one byte clocked, explicitly, before any frame (C8: `cmdWithCRC()`'s lead byte would be clocked with CS low if CS were still low) | ceiling → **CMD0 is still sent (H5)**, H4 is skipped, the status owed is `E_CARD_NEEDS_POWER_CYCLE` and T-l's raise is owed (published after H7). Not clipped by the budget: it is not inside `endCard()` (§2.1) |
| H4 | `cmd_crc_on` or `NOT crc_mode_known`, and H3 ended without the ceiling | CMD59(0), after the busy, never before (R4-F3) | R1 exactly `$00` |
| H5 | always, unless H1 refused | CMD0 (the entry gate passes it under `handback_active`, §2.5.5) | R1 exactly `$01`: `hs_mode_active := FALSE`, `hs_read_delay := 0` as today (25985–25986). After an H3 ceiling the R1 is recorded (`hand_back_cmd0_r1`) and the status stays the ceiling's |
| H6 | always, unless H1 refused | `RELEASE_CLOCK_BYTES` with CS high (25990–25991) | — |
| H7 | always | pinclear SCK, MOSI, MISO; `card_answered := FALSE`, then `card_identified := FALSE` on the line after it (25992–25995; the three `pinclear` lines and `card_answered := FALSE` stay contiguous, the active seed `release-leaves-pins-configured` targets them, §5.3). The arm then publishes the state and `hand_back_status`, clears `handback_active`, and floats all four pins (11401–11404) | — |

**H3 at its ceiling (ruled, item 11).** Today's rule is kept: CMD0 goes out after the ceiling, since a card handed back
still programming is worse for whatever boots next than a write abandoned by a reset (7.2.4: CMD0 "will terminate any
pending or active programming operation"). The abandoned write is not hidden: `stop()` returns
`E_CARD_NEEDS_POWER_CYCLE` (when the final unmount succeeded), `lastHandBackStatus()` reads it, and `cardState()` reads
NEEDS_POWER_CYCLE with `CSRN_HANDBACK_RESET`, all from DAT after the cog has stopped. H4 is skipped there because a
CMD59 frame into a held line is the R4-F3 defect itself.

**What the next `start()` and `mount()` do with that card** (T-k, T-j). `start()` keeps the state. Until a mount or
`initCardOnly()`, every other call is refused for its mode (E_NOT_MOUNTED, R5-A10) and sends nothing. `mount()` and
`initCardOnly()` take no sample; the full `initCard()` runs: its CMD12, then CMD0, whose first reply of `$00` from a
card still busy runs init's busy check at the ceiling, and then the CMD0 retries (§2.1.1). A card that has finished, or
has been power-cycled, answers idle, the init reaches full success, and the state is READY. A card still holding the
line fails the init with `E_CARD_NEEDS_POWER_CYCLE` and stays in that state.

**H1 and H3 differ on purpose; noted for review (§9).** H1 meets a card that a ceiling already condemned earlier in the
session and that the gate has since found still held; the driver has concluded that only removing power clears it, and
the spec's own stage 3 says nothing is sent. H3 meets the first ceiling of the hand-back; the ruling sends CMD0 there.

`hand_back_status` is a DAT long holding the first failing step's code, or `SUCCESS`. `start()` sets it to
`HAND_BACK_NOT_RUN = 1` (positive, as `CSTAT_NOT_CHECKED` is). The getter (§4.2) reads DAT, so it is valid after the
worker cog has stopped. The `crc_status`/`release_status` locals at 11183–11184 go.

`stop()`'s return (OPEN-4, ruled (b)): the final unmount's status if that failed, otherwise `hand_back_status`.

**The pins after `stop()` (ruled, item 37: documented, no code change).** The `CMD_STOP` arm floats all four pins
(11401–11404), and a stopped cog's OUT and DIR reach no pin, so CS cannot be held driven past `stop()`. `stop()`'s public
doc (2681–2692) is rewritten to say precisely:
- After `stop()` all four pins are high-Z. **The card sees CS at its own CD/DAT3 pull-up** (the 50 kΩ connected at
  power-up, disconnected only by ACMD42, which this driver never sends; Physical Layer 3.7.1 and the ACMD42 row of the
  command table), so it rests deselected, unless the board adds its own pull. SCK and MOSI float; with CS high the card
  ignores them, and it holds DataOut high-Z.
- **On the P2 Edge, the next P2 reset is where the hand-back matters.** The microSD socket shares P58–P61 with the boot
  flash, with CLK and CS swapped: P60 is the flash's CLK and the card's CS, P61 the flash's CS and the card's CLK
  (21300–21305). The boot sequence therefore toggles the card's CS at the flash clock rate with traffic on its data
  lines, before any user instruction runs. A card left in a data state (streaming a read, inside a write block, or
  programming) meets that traffic as data, and is what init's CMD12 then has to stop (21307–21313). The end-the-card
  step (H2), the busy wait (H3) and CMD0 (H5) are what put the card in the idle state before that happens.
- A P2 reset or a power loss without `stop()` skips all of this: the card is left in whatever state the last command
  put it in, and the next init's CMD12 and CMD0 are what meet it.

---

## 3. The site table

Theme column: T1 to T9 as in the audit. "Change" names the primitive of §2. "No change" gives the reason. Lines are the
current ones. Each row's test and hook are in §7.4.

### R1, commands and init

| id | theme | site | change |
|---|---|---|---|
| R1-F1 | T2 | `judgePreselect()` 22015–22044; `cmdWithCRC()` 21824, 21903 *(per audit)* | `preselectReady()` (§2.2): `$00` and the release shapes are waited out to the `WC_PRESELECT` ceiling (the rule of 22026–22032 kept); any other byte is a stream; no frame on expiry, stream or ceiling |
| R1-F2 | T4 | ACMD41 loop 21557–21583 *(per audit)* | Every exit ends with `endTransaction()`. The loop keeps the last R1. When every ACMD41 drew an R1 with error bits, it returns `E_BAD_RESPONSE`, not `E_TIMEOUT`. The loop is bounded by `WC_INIT_READY` (4 s) and records its wait. Shared with R4-F9 |
| R1-F3 | T5 | CMD8 21499–21541 *(per audit)*; `readR3R7()` 24586–24618 | A timeout, tail expiry or echo mismatch is retried up to `MAX_R7_ATTEMPTS` (3, line 1184). After that the card is unusable: `E_BAD_RESPONSE`, never a v1.x fallback. An illegal-command R1 (the real v1.x answer, 24597–24600) still selects v1.x |
| R1-F4 | T5 | CMD16 21640–21653 *(per audit)* | Judged exactly `$00` and retried once. A second refusal on SDSC fails the init with `E_BAD_RESPONSE`, and `last_init_error` says so. Also R5-A7 |
| R1-F5 | T2 | `checkRegisterCRC()` 26504–26506, `fetchDataRegisterOnce()` 26611 *(per audit)* | A placeholder CRC is accepted only on a `CW_NO_DATA_CRC` card, and never on 16 bytes all `$FF`. A mid-block expiry returns `E_TIMEOUT` and the card is ended with `endCard(PH_READ_STREAM)`. A TRAN_SPEED that decodes to 0 Hz is refused before `applySPISpeed()` (default 25 MHz kept, `id_degraded` flag, R1-F8) |
| R1-F6 | T2 | `probeCmd13()` 25618–25653 | It uses the one judgement `cmd13Clean(r1, status)`: R1 `$00` and STATUS `$00` on an idle card, as `checkCardStatus()` (26355–26379). The dead branch is removed (R1 bit 7 cannot be set: `sendCmd13Transaction()` only takes a bit-7-clear byte as R1, 25564). Shared with R4-F7 |
| R1-F7 | T1 | init CMD12 21320–21364 *(per audit)* | **The CMD12 stays unconditional and first, sent without looking at the line** (C1 = W4: 21326–21329; an empty socket or a cold card reads 0 before CMD0, and a streaming card shows data). **After it**, `drainWriteBlock(-1)` clocks the rest of a write block a P2 reset may have left open (no CRC bytes: nothing is known to be open), so its `$FF $FF` end the block with a wrong CRC. The drain is **advisory**: its result is recorded (`diag_init_drain`) and changes no state; init's busy check keeps today's rule (only after a first CMD0 reply of `$00`, §2.1.1). The CMD12's R1 is recorded and judged for the record (not for the init's outcome). The comment at 21320–21322 is rewritten. **Cost:** about 523 bytes at 400 kHz, roughly 10 ms per mount (OPEN-10 (a)) |
| R1-F8 | T3 | `identifyCard()` 26934–26953 *(per audit)* | A failed CID or CSD read is retried once. A second failure fails the mount (`E_IO_ERROR`), because size 0 disables the past-card-end guard. The flag `id_degraded` and the getter `getLastInitProbe()` (7330) carry it in `initCardOnly()` |
| R1-F9 | T2 | CMD59, CMD16, the CRC probe, CMD58 | Exact `$00`. An R1 of `$01` outside init raises `CST_UNCONFIRMED`, `CSRN_REPLY_RESET` (the card was reset). CMD58's R1 is read before its tail and judged |
| R1-F10 | T2 | `fetchDataRegisterOnce()` 26597–26606 *(per audit)* | A data error token returns `E_IO_ERROR` at once, through `endCard(PH_READ_IDLE)`. ACMD13's R2 STATUS byte is judged exactly `$00` |
| R1-F11 | T2 | `defaultSpeedConfirmed()` 27243, `CMD_READ_SWITCH_RESULT` 11714 *(per audit)* | A reading that contradicts the switch-back is not accepted: it is `CST_UNCONFIRMED`, settled by `settleDefaultSpeed()`'s own whole-init fallback where that is the caller (an init, not a recovery, §2.4), and by the catch-all with its retry for `CMD_READ_SWITCH_RESULT` (§2.5.3). The raw diagnostic sends its switch-back on `E_BAD_RESPONSE` too |
| R1-F12 | T2 | CMD58 21610–21620 *(per audit)* | OCR bit 31 (power-up done) must be set before CCS is read. The 3.2–3.4 V window bits (20, 21) must be set. Otherwise `E_BAD_RESPONSE` |
| R1-F13 | T3 | `probeCommandCrc()` 25727–25880, `enableCrcByDefault()` 25998 | A DAT byte `crc_mode_known` is cleared when a CMD59 R1 is lost and set by a judged CMD59. The hand-back sends CMD59(0) when the mode is unknown (H4). `commandCRCChecking()` documents the unknown case. **Lands in S6, before H4 (S9)** |
| R1-F14 | T4 | `cmd()` tail expiry; CMD55 conventions | A tail expiry sets `card_no_answer`. **One CMD55 convention everywhere (round 2, item 9):** one CS-low transaction from CMD55 through the ACMD's reply, as init's step 6 does today. `cmd()` leaves CS low after CMD55 (22007), the ACMD follows in the same selection, and **every exit ends with `endTransaction()`**: the ACMD's own exits, and the CMD55 error exit (an R1 above `$01`; on no R1, `cmd()` has already ended the transaction). Shared with R4-F10 |

### R2, reads

| id | theme | site | change |
|---|---|---|---|
| R2-F1 | T2 | `readSectors()` 22764–22771 *(per audit)* | CMD23's R1 is judged exactly `$00`. Anything else, or a timeout, takes the CMD12 path for this read (the count is not trusted), and `getLastCMD23R1()` stores -1 on a timeout, not `$00` |
| R2-F2 | T2 | verify byte 23027–23035, 23067–23069 *(per audit)* | `$FF` no longer means "stopped" (W5). On the CMD23 path the end is confirmed by the rule's (b): a CMD13, preselect included, whose R1 is exactly `$00` (its STATUS request-level, the last-sector `OUT_OF_RANGE` tolerated, §2.3.1). A CMD13 that shows a stream raises UNCONFIRMED and the wrapper recovers. An expired verify byte is `PH_READ_STREAM` |
| R2-F3 | T1 | kept path 23072–23086 *(per audit)* | A failed CMD13 is evidence of a stream: the state is UNCONFIRMED (no nested end, W11), the count is not returned as full, and the wrapper recovers and retries |
| R2-F4 | T1 | failed `sendStopTransmission()` followed by `recoverToIdle()`: the read-side calls of R4-F2's list, 22297, 22390, 22427, 22564, 22960, 23020, 23062 and 25289 *(per audit except 25289)* | Each becomes `endCard(PH_READ_IDLE or PH_READ_STREAM)`. An unconfirmed stop goes to the wrapper's recovery and retry. **Failure path 5 (a failed stop with a full count returns SUCCESS, 24696) no longer exists as a success:** the read is recovered and retried, or the call returns `E_CARD_NEEDS_POWER_CYCLE` |
| R2-F5 | T2 | stop R1 detection 25147–25161, 25198–25208 | The R1 is the first byte with bit 7 clear in the NCR window: 1 to `NCR_MAX_BYTES` (8) bytes after the stuff byte, or the stuff byte itself with `bIdle`. A confirmed stop needs that R1 to be exactly `$00` or `$04`, and the CMD13 (§2.3.1). Bytes with bit 7 set other than `$FE` are passed over in the window. After a read that ended on the card's last sector, one `$08` (the out-of-range error token) is passed over too. The `$FE` drain stays (25184–25197). Its `sp_read_ff()` count is already checked (25186) |
| R2-F6 | T3 | streamer expiry 22886–22895, 23005–23023 *(per audit)* | A new read failure path, `RS_FAIL_BURST_EXPIRED` (the next free code; `RS_FAIL_PAST_CARD_END` is 8), recorded and mapped by `cmd18FailStatus()` (24674) to `E_TIMEOUT`, matching `cmd25FailStatus()` path 10 (24733) |
| R2-F7 | T2 | path 2, 22803–22806 to the stop at 22958/23019 *(per audit)* | `bIdle` follows the token: an error token gives `PH_READ_IDLE`; a held-low `$00` gives `waitBusyLine(WC_PRESELECT)`, then `PH_READ_IDLE`; anything else gives `PH_READ_STREAM` |
| R2-F8 | T1 | `readSector` 22387–22388 *(per audit)* | A first token byte of `$00` gives `waitBusyLine(WC_PRESELECT)`, then `endCard(PH_READ_IDLE)`. It is never a bare end |
| R2-F9 | T6 | 22355, 24774, 27400 *(per audit except 24774)* | `RX_EXPIRED` in a token wait ends the wait: `endCard(PH_READ_STREAM)`, UNCONFIRMED if not confirmed |
| R2-F10 | T6 | CRC bytes 22602, 22898 *(per audit)* | An expired CRC byte is handled as an expired burst: `endCard(PH_READ_STREAM)`, never a plain retry |
| R2-F11 | T6 | `sp_read_ff` 25171–25172 | The capture's returned count is checked. A short capture is unconfirmed (§2.3) |
| R2-F12 | T1 | `xfi_late` 22558–22580, 22886–22895 *(per audit)* | `endCard(PH_READ_STREAM)`, which raises CS for one byte before the stop to put the frame back on the byte grid |
| R2-F13 | T2 | the last sector, 22957–22962 *(per audit)* | **Tolerated, not failed (W3):** after a read that ended on the card's last sector, an out-of-range error token (`$08`) in the stop's window is passed over and the R1 after it judged (R2-F5); the CMD13's `OUT_OF_RANGE` alone is ignored by `lastBlockOutOfRange()`, now applied inside `endCard()`. A legal reply is never recovered or retried |
| R2-F14 | T3 | `last_cmd18_sread` 1491, 23000 *(per audit)* | It becomes a LONG. Paths 1 and 6 set it to 0 |
| R2-F15 | T2 | `readSector` 22286 *(per audit)* | CMD17 needs exactly `$00`, as CMD18 does. Stale bits are an R1 refusal, with no data phase owed |

### R3, writes and erase

| id | theme | site | change |
|---|---|---|---|
| R3-F1 | T1 | `writeSectors()` 24301–24307, 24325–24330, 24344–24345, 24400–24405, 24354–24357, 24461–24467; post-loop `recoverToIdle()` 24441 *(per audit)* | Expired burst, and no data response → `endCard(PH_WRITE_MULTI)` with the deliberately wrong CRC computed from `p_buf` before the drain (W2, R4-F6, §2.3). Refused block → `PH_WRITE_REFUSED`, and a busy past the ceiling there returns `E_CARD_NEEDS_POWER_CYCLE`, not the refusal's code. Block-gap busy → the `WC_WRITE_BUSY` ceiling rule. A failed CMD12 stop → UNCONFIRMED. Each is followed by the wrapper's recovery and retry |
| R3-F2 | T1 | `writeSector()` 23829–23836, 23858–23864 *(per audit)* | Expired burst, and no data response → `endCard(PH_WRITE_SINGLE)` with the deliberately wrong CRC computed from `p_buf` before the drain (W2, R4-F6, §2.3); `retry_owed` |
| R3-F3 | T2 | `stopWriteAfterError()` 25421–25429 | Its R1 is judged by the one rule (§2.3.1): `$00` or `$04`, each confirmed by the CMD13's R1 `$00`; `$08` (the stop frame's CRC refused) and every other value unconfirmed. A busy `$00` read as R1 is excluded: the stop's R1 is taken only after `waitBusyLine()` has seen the line high (the precondition at 25380–25381 is enforced, not assumed) |
| R3-F4 | T2 | `waitBusyComplete()` 24931–24964 | `BUSY_DONE_RUN = 2` consecutive `$FF` end a busy wait (OPEN-9): a busy that starts one byte late is not read as done. The run ends a held-low busy only; it confirms no stop (W5). The CMD13 preselect (§2.2) catches a held-low `$00 $00` |
| R3-F5 | T2 | `writeSector()` 23908–23931 *(per audit)* | After `$0D`, a busy that reached the ceiling sends no CMD13. The state is NEEDS_POWER_CYCLE. A `$0D` whose busy ended is confirmed by the rule and returns `E_WRITE_REJECTED` (W12) |
| R3-F6 | T3 | `writeSectors()` 24368–24397 *(per audit)* | A failed rewrite after `$0B` returns the rewrite's own code. A failed resumed CMD25 keeps the first fail code (`setPostLoopFail()` style, 24620–24637) and does not count the block |
| R3-F7 | T5 | `writeSector()` 23593–23595; `writeSectors()` 24217–24221 *(per audit)* | CMD24 needs exactly `$00`. A CMD25 refused on its CRC (`$08`) is re-sent once, as CMD24's is |
| R3-F8 | T6 | token, CRC and stuff sends 23595, 23850, 24239, 24320, 24456 *(per audit)* | Each single-byte send's expiry is checked. An expiry gives `endCard(PH_UNKNOWN)` |
| R3-F9 | T3 | `recoverToIdle()` at 23835, 23864, 24004, 24357, 24442, 24467 *(per audit)* | These calls go (replaced as above). `recoverToIdle()` keeps no return (R4-F5) |
| R3-F10 | T9 | `do_erase_block()` 27433 (test hooks only) | A CMD13 after CMD38. The erase busy uses `WC_WRITE_BUSY` scaled by the block count per 4.6.2.3 (250 ms per write block), at least the ceiling, counted in milliseconds. Low priority: not shipped |
| R3-F11 | T2 | `waitDataResponse()` 24818–24837 | A `$00` before the response is a held-low line, not noise: the wait ends at once, and the caller runs `endCard(PH_UNKNOWN)`. `card_no_answer` is no longer set for it (24821–24822) |

### R4, transaction ends and recovery

| id | theme | site | change |
|---|---|---|---|
| R4-F1 | T1 | `CMD_STOP` 11393–11400 *(per audit)*, `do_release_card()` 25955–25995: no CMD12, CMD59(0) before the busy wait, a stream `$01` passing as CMD0's idle reply, E_CARD_BUSY DEBUG-only (= R5-A1) | The hand-back of §2.7: `endCard(PH_UNKNOWN)` first (H2); CS re-lowered for the busy (H3) and ended explicitly before CMD59(0) (H4); CMD0 judged exactly `$01` (H5), still sent after an H3 ceiling (item 11), which is recorded as NEEDS_POWER_CYCLE; every result in `hand_back_status` |
| R4-F2 | T1 | all 14 `recoverToIdle()` calls: 22297, 22390, 22427, 22564, 22960, 23020, 23062, 23835, 23864, 24004, 24357, 24442, 24467, 25289 *(per audit except 25289)*. Each return is ignored. The comments at 22960, 24357, 24442 and 24467 say "Force card back to idle" | Each call is replaced by `endCard(phase)` for its site, with the phases of R2-F4 (the read-side calls), R3-F1 and R3-F2 (the write-side calls). `recoverToIdle()` survives only as the CS-high clock helper inside `endCard()`/`recoverCard()`, with no return value (R4-F5). C2 enforces this. The four comments are rewritten (§5.1) |
| R4-F3 | T2 | `do_set_cmd_crc()` 25902–25911: eight byte values pass as a clean CMD59 R1, a held-low `$00` among them; at `stop()` CMD59(0) goes to a still-busy card, so `cmd_crc_on` records FALSE while the card keeps checking | The R1 is judged exactly `$00` (`r1Is()`, C3). A held-low `$00` can no longer reach it, because the preselect (§2.2) waits out a held-low line before any frame. In the hand-back, CMD59(0) comes after the busy (H3 before H4), and not at all after an H3 ceiling. A lost or refused R1 clears `crc_mode_known` (R1-F13), so `cmd_crc_on` never records a change the card was not shown to make |
| R4-F4 | T2 | `sendCmd13Transaction()` 25521–25588: no preselect, so a busy card reads `$00 $00` = OK; reached from `writeSector()` 23917 after a `$0D` whose busy failed | `preselectReady()` after `pinl(cs)` (§2.2); its two CS-high bytes (25522) stay. The 23917 path sends no CMD13 after a busy ceiling (R3-F5). **One** bit-7-set byte before the R1 stays normal (passed over, `RF_OFF_GRID`, B14/D11); a second non-`$FF` byte in the window, or a bit-7-clear byte received during the frame, is a stream (§2.2.1): the CMD13 result is discarded, the state is raised to UNCONFIRMED and the method returns `r1 = CMD13_R1_STREAM` (-2), `status = 0`. **It runs no end itself (W11)**: outside `endCard()` the wrapper's recovery ends the card (its R1 is `endCard(PH_UNKNOWN)`, stream first); inside `endCard()` the end is simply unconfirmed |
| R4-F5 | T7 | `recoverToIdle()` 25468, 25473: `pinr(miso)` reads the `P_SYNC_RX` event flag, not the line | The MISO check and its claim go. The line is judged only by a selected, clocked byte (§2.6). The comment at 25458–25467 is replaced by that reason |
| R4-F6 | T1 | the write burst expiry and no-data-response exits, 23829, 23857, 24301, 24325 *(per audit)*: the card has had a block's clocks and waits for its CRC, so the next command's bytes become the CRC and a garbage block may be programmed | The audit's proposal, adopted: `drainWriteBlock(badCrc)` sends a deliberately wrong CRC, `(!blk_crc & $3F3F) \| $8080` from the block's own CRC computed before the drain, which can never equal the block's own, is never a token and has no command start bit (§2.3, W2). The drain stops at the first expiry (W6). Then the refused-block arm: `PH_WRITE_REFUSED` on a CMD25, the busy and end on a CMD24. `retry_owed` so the held data is written again |
| R4-F7 | T2 | `probeCmd13()` 25636–25653 against `checkCardStatus()` 26355–26379: different judgements, a dead branch, and one garbled probe turns status checks off for the mount (= R1-F6) | One judgement, `cmd13Clean()` (R1-F6). The probe re-asks once (T5) before it sets `cmd13_reliable := FALSE`. Only two garbled or missing replies in a row mark the card unreliable. The dead branch (25643) goes |
| R4-F8 | T5 | callers of `checkCardStatus()`: 22678, 24022 and 24482 *(per audit; the audit prints the second as 22022, and the single-block write's success CMD13 is at 24022)*: one garbled CMD13 fails a good write, with no re-ask | Inside `checkCardStatus()` (26344–26379), a CMD13 whose R1 window expired or whose capture was short is re-sent once before it fails. A CMD13 that showed a stream is not re-asked: it raises UNCONFIRMED (R4-F4) and the wrapper recovers. A reported error bit is never re-asked |
| R4-F9 | T4 | init step 6, 21558–21582: CS left low across the return (= R1-F2) | as R1-F2: every exit of the ACMD41 loop ends with `endTransaction()` |
| R4-F10 | T4 | `sendAppCmdPrefix()` 27314–27315 against init step 6: the CMD55 split is handled two ways. The theory doc at 902 and the comment at 21999–22006 describe one way only. The bare-raise classification adds that 27315 is **not ended** on CMD55's error path, and that 25972 is ended only by CMD0's lead | One convention (R1-F14): one CS-low transaction from CMD55 through the ACMD's reply; every exit, the CMD55 error path included, ends with `endTransaction()`. **`sendAppCmdPrefix()` loses its bare `pinh(cs)` (27315)**: it becomes `resp := cmd(CMD55, 0)`, then `endTransaction()` when an R1 arrived above `$01` (the error exit; `fetchAppRegister()` 27339–27345 then returns that error with CS high), and otherwise CS stays low for the ACMD, whose `fetchDataRegisterOnce()` clocks its pre-command byte and preselect in the same selection. `sendAppCmdPrefix()` and init step 6 both use it. **25972 is replaced by `endTransaction()`** at the end of H3 (C8: an explicit CS raise and one clocked byte before the CMD59/CMD0 frames, never their lead byte). Theory 902 and 21999–22006 are rewritten to the one convention (§5) |
| R4-F11 | T6 | expiries dropped: `cmdWithCRC()` argument 21906 (the wrapper drops the expiry, 20538); `sendCmd13Transaction()` 25522, 25579; `sendStopTransmission()` 25172. On a dead bus `recoverToIdle()` takes about 3 s | Each expiry is checked. An argument transfer that expired means the frame is not known to have gone out: `cmdWithCRC()` reads no R1, sets `cmd_r1_ms := -1` and raises UNCONFIRMED. A short capture after an R1 is unconfirmed (§2.3). A short pre-frame clock (25522) is an expired line: UNCONFIRMED, no frame. On a dead bus the first expiry ends the call: no 240-clock loop follows (R4-F5), and each step of the recovery that follows fails at its first expiry |
| R4-F12 | T9 | the MOSI rebuild after the write bursts, 23805–23807 and 24282–24284: no `pinfloat(mosi)` first, unlike the read bursts (22544–22547, 22876–22879) and unlike MISO in the same blocks | `pinfloat(mosi)` is added before the `WRPIN`/`WXPIN`/`pinh` rebuild at both sites. That matches the read bursts' sequence for MISO and `initSPIPins()`'s sequence (float, mode, config, then drive). The other-data-pin clear and rebuild at all four burst sites stays as it is (CLAUDE.md rule 5): this only adds the float that resets the smart pin before its mode is rewritten. The line-timing cost is one instruction, outside the burst |

**The 24 bare `pinh(cs)` sites** (the audit's R4 classification) feed C1's allowlist (§6):
- **Ended properly, or not an end at all (allowlisted with that reason):** 11226, 20273, 21206, 21362, 21659, 22275,
  22780, 23559, 24216, 24385, 25247, 25260, 25312, 25337, 25454, 25521, 25989, and 27471–27499 (hook-only).
  25247 and 25260 are the `endTransaction*` bodies, so C1 passes them by method. Two are removed, and their allowlist
  entries go with them: 25312, redundant after `cmd()` already ended the transaction (the audit's R2 corrections), and
  25989, because H6 raises CS and clocks. The redundant hygiene raises at 22275, 22780, 23559, 24216 and 24385 may stay,
  allowlisted as "after `cmd()` ended it".
- **Ended only by the next command's prelude:** 25972, which is **replaced by `endTransaction()`** (R4-F10, C8), and
  27315, which is **removed** (round 2, item 9): CS stays low into the ACMD, and the CMD55 error exit ends with
  `endTransaction()` (R4-F10).
- **Not ended, CS left low:** 21558–21582, fixed by R1-F2.

### R5, the worker and the session

| id | theme | site | change |
|---|---|---|---|
| R5-A1 | T1 | `CMD_STOP` 11393–11400 *(per audit)*, `do_set_cmd_crc()` 25882–25912, `do_release_card()` 25915–25996 | §2.7: the card ended first, the busy waited out with CS re-lowered, CMD0 still sent at the ceiling and the abandoned write recorded, every reply judged exactly, `hand_back_status` kept. **The pins floating afterwards: documented, no code change** (item 37, §2.7): a stopped cog cannot hold CS; `stop()`'s doc states what the card sees and why the hand-back matters on the P2 Edge |
| R5-A2 | T1 | dispatcher 11314–11365; `do_unmount()` 14386; `do_sync_all()` 15899; `do_idle_flush()` 15828–15883 | The gate (§2.5.2) runs before every card command, placed after the mode enforcement. The idle flush is one command for every rule (§2.5.6): `recovery_spent` and the budget reset at its start, S1 at its end through its explicit `catchAll()`, run only in `CST_READY`; in NEEDS_POWER_CYCLE it records `E_CARD_NEEDS_POWER_CYCLE` once through `recordFlushError()` (15885) and sends nothing. `do_unmount()`'s card steps go through the wrappers; in NEEDS_POWER_CYCLE it runs its no-traffic form; its high-speed switch-back runs only in READY (§2.4) |
| R5-A3 | T1 | `do_mount()` RAW upgrade 14126–14127 *(per audit)* | A raw session ends every command in READY or NEEDS_POWER_CYCLE (S1). NEEDS_POWER_CYCLE takes the mount's full `initCard()` (T-j); READY needs none, since every earlier end was confirmed |
| R5-A4 | T1 | `initCard()` 21157, stop gate 11393 *(per audit)* | `crc_mode_known` (R1-F13). A failed re-init leaves it FALSE, so H4 sends CMD59(0) |
| R5-A5 | T3 | `do_unmount()` 14419–14477 *(per audit)*, `wedgedStatus()` | `card_no_answer` is cleared before each step. The wedge relabel goes with the fold (§1.5). The first failing step is still returned; later steps' codes are in `getLastUnmountSteps()` **only if** OPEN-11 says to add it |
| R5-A6 | T3 | `mount()` 3049–3061 | Under HS_ALWAYS, a failed fallback re-init makes `mount()` return that failure, not SUCCESS |
| R5-A7 | — | = R1-F4 | as R1-F4 |
| R5-A8 | T1 | `do_mount()` 14275–14297 *(per audit)* | A failed tolerated FSInfo or label read goes through the wrappers, so the card state it leaves is settled inside the call. The flags stay |
| R5-A9 | T3 | `markVolumeDirty()` 19005 *(per audit)* | A failed in-use mark is returned by the write call that made it (it is that call's first card write), not left for the unmount |
| R5-A10 | T9 | raw calls in MODE_NONE (dispatch has no MODE check for the raw arms, 11595 on) | The raw arms check the mode as the others do (11353–11362) and return `E_NOT_MOUNTED` at once |
| R5-A11 | T9 | `hs_negotiation_mode` | Reset by the `CMD_STOP` arm and by a refused mount, as well as by `do_unmount` |
| R5-A12 | T8 | `unmount()` doc 3117–3118 | The text is corrected: after a raw-mode high-speed switch, `unmount()` sends the switch-back when the card state is READY (§2.4). Generally, "sends no command" is replaced by what it sends in each case, the NEEDS_POWER_CYCLE form (nothing) included |

---

## 4. Public API changes

### 4.1 The new status code

`E_CARD_NEEDS_POWER_CYCLE`: "the card could not be returned to a known state; call `unmount()` (in this state it sends
nothing), remove power from the card (not just reseat it), then `mount()` again". It is returned by any call that meets
`CST_NEEDS_POWER_CYCLE` (§1). The caller handles it once, as it handles a pulled card (settled). A `mount()` in that
state takes no line sample and runs the full init (T-j), so the remedy works on a card that has just been powered.

**Value (OPEN-2, ruled (a)):** `E_CARD_NEEDS_POWER_CYCLE = -11`, keeping `E_CARD_WEDGED = E_CARD_NEEDS_POWER_CYCLE` as
the former name. The alias has a precedent: `E_NOT_A_DIR_HANDLE = E_WRONG_HANDLE_KIND`. Checked for collisions: -11 is
used only by `E_CARD_WEDGED` (527). Every application and suite that tests `E_CARD_WEDGED` keeps working. **Because the
two names are one value, no `case` may carry both as labels** (a duplicate label): `isp_format_utility.spin2`'s name
table keeps one label, the new name (3013–3017 and 3060–3061 today both label `E_CARD_WEDGED`), and `isp_fsck_utility`'s
`or` chain at 762 names it once (§5.2, §5.3).

**`E_CARD_BUSY` (-6)** is returned today by `writeSector` busy failures, `cmd25FailStatus()` paths 5 and 6
(24730–24731) and `do_release_card()` (25988). After the rework a busy past the ceiling is NEEDS_POWER_CYCLE.
**OPEN-3, ruled (a):** the constant is kept and documented as no longer returned (the `E_INIT_FAILED` precedent).
`isp_format_utility.spin2`'s name label for it (3050–3051) stays. **The five test expectations of `E_CARD_BUSY` change
in the same step that changes the return (ruled, item 20):** S2 (§8).

### 4.2 Getters and the setting

The getters read DAT from the caller's cog, like the existing `getLast*` family, and need no worker command. They are
compiled into **every** build, not HEALTH-gated, because the settled direction is that every field run records the
longest waits (OPEN-12 (a)). **Every count the state model keeps is readable (C14).**

| method | returns | notes |
|---|---|---|
| `cardState() : state, reason` | `CST_*`, `CSRN_*` | public CON for both sets |
| `getRecoveryCounts() : proven, failed, retried` | recoveries proven, recoveries failed, operations retried | since `start()` |
| `getRecoveryDetail() : gateRecoveries, gateRefusals, retriesFailed, deadlineHits, proofCmd13Skipped, proofUnverified, endCmd13Skipped, hsLost, npcInits` | `gate_recoveries`, `gate_refusals`, `retries_failed`, `episode_deadline_hits`, `proof_cmd13_skipped`, `proof_unverified`, `end_cmd13_skipped`, `hs_lost_count`, `npc_inits` | since `start()`. `hs_lost_count` (DAT LONG) is new: R6's fallbacks to default speed |
| `getLastRecovery() : reason, step, result, hsStatus` | `last_recovery_reason` (the `CSRN_*` that called for it), `last_recovery_step` (`RIF_*` it ended at, 0 when proven), its status, `last_recovery_hs` (R6: `SUCCESS`, `HS_RESTORE_NOT_RUN` = 1, or `applyHighSpeed()`'s failure code) | **readable after the state is READY again** (C14). A test that asserts a recovery reads the reason that called for it here, since `card_state_reason` is `CSRN_NONE` again once the recovery is proven (§7.4) |
| `getLongestWaitMs(waitClass) : ms` | `longest_wait_ms[waitClass]` | `WC_*` public; -1 for a bad class |
| `getLastWaitMs(waitClass) : ms` | `last_wait_ms[waitClass]` | -1 for a bad class |
| `getOverSpecCount(waitClass) : overMark, overCeiling` | waits past the mark; waits that reached the ceiling | |
| `clearWaitRecords() : status` | — | zeroes the wait arrays and every recovery count above (a long soak can read a window). **Posted to the worker** as `CMD_CLEAR_WAIT_RECORDS = 55` (C21): the worker writes those fields, so the clear runs there, never from the caller's cog |
| `lastHandBackStatus() : status` | `hand_back_status` | valid after `stop()`; `HAND_BACK_NOT_RUN` (1) before the first stop of a session |
| `setBusyCeiling(ms) : status` | `SUCCESS`, or `E_INVALID_PARAM` out of range | **posted to the worker** as `CMD_SET_BUSY_CEILING = 54` (C21) |
| `getBusyCeiling() : ms` | `busy_ceiling_ms` | |

**The two new worker commands (C21).** Codes 54 and 55 are free (`grep -nE "\bCMD_\w+\s*=\s*(54|55|56)\b"` finds
nothing); 56 goes to the test probe (§7.1). Both are accepted in every mode (as `CMD_SET_DATE` is, 444) and are exempt
from the card gate (§2.5.2): neither touches the card. With no worker running they return `E_NOT_MOUNTED`, as other
posted calls do; `start()` resets `busy_ceiling_ms` to its default, so an application sets it after `start()` (or after
`mount()`, whose own init then ran at the default).

**The setting (OPEN-13, ruled (a)):** `busy_ceiling_ms`, CON default `BUSY_CEILING_MS = 2_000`, range
`BUSY_CEILING_MIN_MS = 2_000` to `BUSY_CEILING_MAX_MS = 60_000`. The floor is 4 × the 500 ms SDXC maximum, so an
application cannot set a ceiling that declares a compliant card dead. It governs `WC_WRITE_BUSY`, `WC_STOP_BUSY`,
`WC_PRESELECT` and `WC_HANDBACK`, and the recovery budget (§2.5.4). `WC_READ_TOKEN` (400 ms floor) and `WC_INIT_READY`
(4 s) are fixed. Rationale: they are not held-low lines; reaching them costs one recovered call.
- **`debugSetWriteTimeout()` (8359) and `card_write_timeout_ms`** (INSTRUMENT): kept as an INSTRUMENT override of
  `WC_WRITE_BUSY` alone, below the floor too, for characterisation. `getWriteTimeout()` (6976) reports the effective
  value: `busy_ceiling_ms` (2000 by default), or the override where one is set. **Its doc (6976–6992, "EVERY CARD
  CLASS: 1000 ms (WRITE_TIMEOUT_MS)") and `SD_RT_register_tests.spin2`'s check of it (778–780, against
  `WRITE_TIMEOUT_DOC_MS = 1_000` at line 209) change in S2, the step that changes the write ceiling** (round 2,
  item 8): the doc states the class ceiling and the setting; the test's documented literal becomes 2_000, the default
  ceiling, still a literal and not the driver's constant.

**Caller-side waits.** A longer ceiling holds the worker longer: the worst case per command is in §2.5.4. A
`start()`/`mount()` that meets a `stop()` under way waits only `STOP_TAIL_MS` (100 ms, 1277; 12969, 13057, 13343) and
then returns `E_DRIVER_BUSY`. That is unchanged and is documented. No caller-side deadline shorter than the ceiling
guards an ordinary call (to be confirmed at S2, risk list).

### 4.3 Budget notes

**Measure first (round 2, item 9): step S0b, before any growth, records three figures**, and they are re-measured at S8
(the step that adds `recoverCard()`'s first caller) and at the close (S14):
1. the hub headroom, **500,600 − OBJ − VAR** from the `.lst` of the default build and of the fullest test build;
2. the DEBUG data size against the 16 KB cap (`check_debug_cap.sh`);
3. the worker stack depth (`check_stack_budget.sh`, below).

Every other step records (1) and (2) as well (`tools/hub_diff.py`), so a step that grows past its share is seen at that
step.

- **The 16 KB DEBUG data cap counts `debug()` format strings** (`reference_debug_data_cap_counts_format_strings`). The
  rework adds no DEBUG line without a `CH_` channel gate. Results go to getters, not DEBUG (C5). Every DEBUG line in a
  removed path (`recoverToIdle`'s two, `do_release_card`'s, the `CMD_STOP` arm's `crc_status`/`release_status` lines)
  is deleted, not moved.
- **Hub headroom = 500,600 − OBJ − VAR** from each build's `.lst` (`reference_hub_limit_obj_plus_var`). New DAT: the
  proof buffer, **516 bytes** (§2.4.2), plus about 3 + 6×4 + 16 longs of state, records and counts. **Estimate, not
  measured:** 2–4 KB of new code (the wrappers, `endCard`, `drainWriteBlock`, `recoverCard`, the gate, the getters),
  less the code removed from the failure sites. The baseline is S0b's (above).
- **Worker stack:** `STACK_SIZE` 272 longs (512 under `STACK_REPORT`). The deepest new path is a handle sync → …
  `storeSector` → `writeSector` wrapper → `recoverCard` → `applyHighSpeed` → CMD6 → `fetchDataRegister`. aa86d838
  found the CMD6 chain did not fit at `writeSector` depth. The wrapper frame is smaller than `writeSector`'s (18 locals
  plus the trace local), but this must be measured. `cd tools && ./check_stack_budget.sh` computes the worst-case chain
  from the source, per build, without a board (its header), so it runs at the desk; a `STACK_REPORT` build run on the
  bench with the recovery hooks armed gives the watermark that corroborates it. Baseline at S0b; **measured at S8**,
  once the first caller of `recoverCard()` and the hooks that drive it exist (C3); OPEN-5 is decided by that
  measurement; again at the close.

---

## 5. The I7 rewrite list

Every comment and document that will misdescribe the code after the rework. A comment is shipping documentation
(CLAUDE.md release gate). These are rewritten **in the same step as the code they describe**, never after.

### 5.1 Source comments and public method docs (`src/micro_sd_fat32_fs.spin2`)

- **Error codes:** the `E_CARD_WEDGED` doc at 527–531; the new code's doc (its remedy: unmount, remove power, mount);
  `E_CARD_BUSY` (524) per OPEN-3; every `@returns` naming `E_CARD_WEDGED` (about 50 lines: 2977, 3134, 3186, 3262, 3335,
  3410, 3475, 3578, 3640, 3785, 3809, 3840, 3871, 3929, 3957, 3987, 4038, 4100, 4170, 4255, 4305, 4350, 4397, 4559, 4639,
  4706, 4844, 4883, 5038, 5635, 5836–5843, 5878, 5961, 6078, 6157, 6226, 6329, 6380, 6412, 6436, 6461, 6485, 6640, 6694,
  6728, 6790, 6881, 6914, 7331, 7693, 11006; from `grep -n E_CARD_WEDGED`) and every `@returns` naming `E_CARD_BUSY`
  (2914, 5837, 6157, 10940, 11653, 15704, 24005, 24035, 25947).
- **`start()`** 2523–2586: the hand-back sequence ("CMD59, the busy wait, CMD0"), the timing at 2539–2542, and that a
  NEEDS_POWER_CYCLE state survives it (T-k).
- **`stop()`** 2594–2827: "THE CARD IS HANDED BACK IDLE" 2681 and "the card is now idle" 2692 (R4's I7 list gives
  2681–2692 whole), **rewritten to the pin-float text of §2.7** (item 37: what the card sees at its CD/DAT3 pull-up, and
  why the end-the-card step matters at the P2 Edge's next reset); 2667; the busy text 2698–2708 ("the CMD0 is sent
  anyway" stays true, now with the abandoned write reported; 2707 "it is logged" goes); the timing 2710–2711; `@returns`
  2731–2736; 2654–2656; the new `lastHandBackStatus()`.
- **`mount()`** 2829–2985: the `E_CARD_WEDGED` block 2913–2930; "A FAILED CALL RETURNS ITS OWN ERROR … Nothing is run
  between calls" 2932–2935 (now: the driver ends and recovers inside the call); 2937–2940, 2948–2953; the HS_ALWAYS note
  3049–3061 (R5-A6); a mount in NEEDS_POWER_CYCLE (T-j).
- **`unmount()`** 3117–3118 (R5-A12), and its NEEDS_POWER_CYCLE form.
- **`setHighSpeedNegotiation()`** 6515–6517 (C18): "unmount() resets it to HS_AUTO" becomes "unmount(), stop() and a
  refused mount reset it" (R5-A11).
- **`setCommandCRCChecking()`** 5590, 5604–5605 and 5614–5616 ("the card is now idle"; R4's I7 list), and
  **`commandCRCChecking()`** 5646 (the unknown mode, R1-F13, R4-F3).
- **`readSectorsRaw()`** 6182–6200: path 5, "validated" with CRC checking off; **`writeSectorsRaw()`** 6261, 6350–6353,
  6385 ("path 11", "exact by spec").
- **Getters:** `getWriteBusyExpired()` 7153–7154; `getLastCMD18FailPath()` 7494–7526 (path 5, the new expired path);
  `getLastCMD25FailPath()` 7550–7595 (7579–7581 and 7595: "programmed"); `getLastCMD12Result()` 7644–7649;
  `getLastCMD23R1()` 7700–7703; `getLastCMD23Verify()` 7707–7714; `getWriteTimeout()` 6976–6992 (S2, with the
  register test, §4.2); `debugRawCommand()` 8430–8455 (CMD13's stream case and the catch-all's repeat, §2.2.1); the
  `diag_init_busy_us` DAT comment 2086 and `getLastInitProbe()`'s text at 7348 (milliseconds × 1000, no
  `INIT_BUSY_CEILING_MS`, §2.1.1).
- **DAT comments** 1523–1524 (`$00` accepted, `$FF` stopped); 1538–1539 (`card_wedged`, `card_no_answer`), with the
  `card_wedged` writers removed at S2: 13136, 21437, 21475–21487 (the `card_wedged ? E_CARD_WEDGED` relabels), 22686,
  22954, 23002, 24030, 24041, 24505–24507 (C18); 11916 (the finalisation comment naming `card_wedged`); 13580–13592
  (`wedgedStatus()`); 1491 (`last_cmd18_sread`).
- **Constants:** `WRITE_TIMEOUT_MS` 576, `PRESELECT_BUSY_MS` 798, `INIT_BUSY_CEILING_MS` 1249, `ACMD41_TIMEOUT_SECS`
  1252, `RELEASE_BUSY_MAX_MS` 1255: each is replaced by the class table, or its comment says what it now bounds.
- **Methods:** the `initCard()` header 21093–21111, 21293–21298, 21320–21322 (the CMD12 stays first; the drain after
  it), 21366–21377 (the busy check's limit), 21432–21437 (the CMD0 idle no longer clears a state); 21999–22006;
  `cmdWithCRC()` `@returns` 21787–21788 and its preselect text at 21771 ("bounded by PRESELECT_BUSY_MS … The command
  is then sent in every case"); the init CMD12 comment's `PRESELECT_BUSY_MS` at 21328; `judgePreselect()` 22015
  (replaced); `initBusyWait()` 22046–22070 (its
  ceiling, now milliseconds and `busy_ceiling_ms`); `readSectors()` 22698, 22712, 22882, 22886–22895, 22960 ("Force card
  back to idle"), 22977, 23025–23026, 22411; `writeSector()` 23384–23409 (23400 "CS must stay LOW"), 23818–23828 (the
  expiry comment: the CRC now computed above it and the drain), 23838–23839; `writeSectors()` 24069–24070, 24098, 24296–24300,
  24309–24310, 24357, 24442 and 24467 (each "Force card back to idle", R4-F2), 24409–24440 (24411–24415); the
  write-burst MOSI rebuilds 23802–23807 and 24282–24284 (their comments gain the float, R4-F12); `sendAppCmdPrefix()`
  27314–27315 (the one CMD55 convention, R4-F10); `waitDataToken()` 24741–24745; `waitDataResponse()` 24792–24800;
  `waitBusyComplete()` 24870–24877; `sendStopTransmission()` 25047–25107 (25060 "the card is stopped either way",
  25066–25068); `endTransaction()` 25244–25245; `endAbandonedRead()` 25279–25283; `stopWriteAfterError()` 25379–25393
  (its R1 now judged); `recoverToIdle()` 25434–25467; `sendCmd13Transaction()` 25477–25492; `probeCmd13()` 25618–25623
  (R4's I7 list gives 25621–25623), 25637 ("Check 1: … r1 = -1") and 25643 (the dead branch); `checkCardStatus()`
  26301–26317; `do_debug_raw_command()` 25319–25330 (its `@returns`: the CMD13 stream value); `do_release_card()`
  25919–25947 (25929–25935: the switch-back mechanism that no longer exists; 25947 "logs it"); `fs_worker` locals
  11183–11184; the `CMD_STOP` arm's comment 11390–11392 (and 11382–11385, which says the arm never reaches the
  completion: it now calls `catchAll()` itself); `identifyCard()` 26922–26929; `fetchDataRegisterOnce()` 26512–26514 and
  26530–26534 ("waited on (judgePreselect()), and the command is sent"); `fetchAppRegister()` 27325–27326 (the CMD55
  error exit now ends the selection); `readSector()`'s buffer `case` 22195–22206 (the proof arm); `writeVolumeFlags()` 19044–19051 (the proof no
  longer borrows a cache, so its "scratch given back" text is unchanged but its neighbours' must not claim otherwise).

### 5.2 User documents and utilities (each with its `.release/` shadow where one exists)

| document | what changes |
|---|---|
| `DOCs/SD-CARD-DRIVER-THEORY.md` | 111–112 (wedge exception at init); 305 (hand-back sequence); 825 (`recoverToIdle()` relies on a held-low MISO); 902 (transaction ends, "recovered … by `recoverToIdle()`", and the CMD55 split described one way only, R4-F10); 960–966 (stops followed by `recoverToIdle()`, the wedge history); 1045–1048 ("If CMD12's R1 is bad, `recoverToIdle()`…", CS as the out-of-band reset); 1142, 1146 (write failure table: "straight to `recoverToIdle()`"); 1455, 1493, 1498, 1526–1528 (the hand-back); 1799, 1802 (error table); 1843 (`stop()` row). **New section:** the card-state model and its lattice, the end-the-card step and the one judging rule, recover-and-retry, the recovery budget, the wait classes and the ceiling, the pins after `stop()` |
| `DOCs/ERROR-HANDLING-GUIDE.md` | 511, 514 (stop timing); 540 (`E_NO_CARD`); 543 (`E_CARD_WEDGED` row); 551; "When a card wedges" 562–649 rewritten as "When the card needs a power cycle" (unmount, remove power, mount); new rows for the getters |
| `DOCs/MIGRATION-GUIDE-v1.8.0.md` | its 10 wedge or hand-back mentions; a new entry: recovery inside the call, the new code, `stop()`'s return (OPEN-4), the ceiling setting, `E_CARD_BUSY` (OPEN-3) |
| `DOCs/SD-CARD-DRIVER-TUTORIAL.md` | its 4 mentions; the error-handling example handles the one new code |
| `DOCs/cards/CARD-BEHAVIORS.md` | its 18 mentions, each checked: a card behaviour stays; a description of what the driver then did is updated |
| `DOCs/Decisions/ARCHITECTURE-DECISIONS.md` | its 3 mentions; a new decision record: recovery owned behind the interface, one step, proven, counted |
| `DOCs/Utils/SD-FORMAT-UTILITY-THEORY.md` | 302–306: `E_CARD_WEDGED` and its remedy become the new code's (C17) |
| `src/UTILS/isp_format_utility.spin2` | 1463 (the remedy text); the name table at 3013–3017 and 3060–3061: one label, `sd.E_CARD_NEEDS_POWER_CYCLE`, with the power-cycle remedy text, and no second label of the same value (C17); 3085–3097 (the refusal test and its comment name the new code) |
| `src/UTILS/isp_fsck_utility.spin2` | 754 and 762: the new name, once in the `or` chain (C17) |
| `README.md` 26 and `.release/README.md` (1) | the "Bounded Card Waits" bullet |
| `src/README.md` 72 and `.release/src/README.md` (1) | the wedge text |
| `src/UTILS/README.md` 106 and `.release/src/UTILS/README.md` (1 each) | the wedge text and its remedy |
| `src/regression-tests/THEORY-OF-OPERATIONS.md` (4) | the wedge and hand-back mentions; the card probe every suite registers (§7.3) |
| `src/regression-tests/README.md` | the template gains the probe registration (§7.3) and the closing `lastHandBackStatus()` check; a note under the per-suite table that the probe check is outside every count (§7.3) |

The `.release/` READMEs overwrite the `src/` ones at release (`reference_release_readme_shadow_tree`). Each pair is
edited together, and `tools/check_release_readme_pairs.sh` is part of the doc audit the arbiter runs.

### 5.3 Callers, tests and data outside the driver (round 2, item 8)

Each changes in the step named, never later. Line numbers are at `e26f37f8`.

| what | today | the change | step |
|---|---|---|---|
| `stop()` callers: `src/UTILS/isp_format_utility.spin2` 1855–1859 | a non-`SUCCESS` stop prints "ERROR: stopping the driver returned status %d" and fails the format | under OPEN-4 (b) a hand-back that could not leave the card idle **is** a non-`SUCCESS` stop and a failure for this program; the message for `E_CARD_NEEDS_POWER_CYCLE` says "the card was not left idle; remove and reinsert it" | S9 |
| `src/UTILS/SD_card_identify.spin2` 309 | prints `STOP: status=%d` into its report row | as above: the row reads the code, and a non-`SUCCESS` stop adds the same line | S9 |
| `src/UTILS/SD_format_card.spin2` 115 | a non-zero stop prints an error and the format is not reported successful | the same message for the new code | S9 |
| `src/UTILS/SD_performance_benchmark.spin2` 653 | a non-zero stop prints "ERROR: stop returned a failure" | the same message for the new code | S9 |
| `src/DEMO/SD_demo_shell.spin2` (`sd.stop()` at 399, 1191, 1215, 1260, 1388) | **discards the return** at every call (checked here; the audit's "each treats non-`SUCCESS` as a failure" does not hold for this file) | each call checks the return and prints the same line on `E_CARD_NEEDS_POWER_CYCLE` (a demo is a worked example of what users do, CLAUDE.md on `sd.stop()`); recorded in §11 as the one place this fold goes past the audit's wording | S9 |
| `E_CARD_WEDGED` readers: `isp_format_utility.spin2` 1463 (the remedy text), 3013–3016 and 3060–3061 (the name table), 3085–3097 (the refusal test and its comment) | name `E_CARD_WEDGED` with the "wedged" meaning; 3013 and 3060 are two labels of one value today | **value -11 kept as the alias** (OPEN-2); the text says the new meaning (the card could not be returned to a known state: unmount, remove power, mount); **no `case` lists both names**, so each table keeps the one label `sd.E_CARD_NEEDS_POWER_CYCLE` | S10 |
| `src/UTILS/isp_fsck_utility.spin2` 754 and 762 | `E_CARD_WEDGED` in the comment and once in the `or` chain | the new name, once; the comment says the new meaning | S10 |
| `getWriteTimeout()` doc (6976–6992) and `SD_RT_register_tests.spin2` 778–780 with `WRITE_TIMEOUT_DOC_MS` (209) | 1000 ms | both change with the new write ceiling, 2000 ms by default (§4.2) | S2 |
| `tools/seed_fault_expected.json`, the `uncovered` entries that target `card_wedged` text: `wedge-never-set` (5279), `wedge-not-cleared-by-cmd0-idle` (5290), `wedge-mapped-without-the-history` (5320), `wedge-not-cleared-by-sector-read` (5350), `wedge-not-set-by-multi-block-write` (5360), `wedge-survives-the-session` (5370) | their targets name `card_wedged`, which S2 deletes. They sit in `uncovered`, which `seed_fault.py --check` does not read (its header, 22–24), so nothing would flag them stale | **re-targeted to the new state code in S2**, each to the mechanism that replaced its target: the ceiling's `raiseState()` in `waitBusyLine()` (5279, 5360); `initCard()`'s full-success lowering (5290); `wedgedStatus()` reading `card_state` (5320); the staging lowering (1) at the read clear site (5350, re-targeted again at S8 to R9's lowering, when S8 deletes the clear sites); `start()`'s raise of an UNCONFIRMED to NEEDS_POWER_CYCLE (5370). Each `edit` and `caught_by` title is rewritten to the new behaviour. The neighbours that target `wedgedStatus()` and `card_no_answer` text (`wedge-ignored-by-read-write-path`, `wedge-ignored-by-handle-path`, `wedge-bad-response-not-mapped`, `wedge-held-low-not-recorded`) are checked in the same step | S2 |
| `seed_fault_expected.json`, **active** `mutations` whose targets the rework rewrites (found here, beyond the audit's list): `busy-ceiling-on-getms` (4535, the `waitBusyComplete()` loop, which moves into `waitBusyLine()`); `release-sends-no-clocks` (3365) and `release-leaves-pins-configured` (3378) in `do_release_card()` | `seed_fault.py --check` (in `SELF_TESTS`) fails a target that no longer occurs exactly once, so the gate would catch these, late | re-targeted in the step that rewrites their text: `busy-ceiling-on-getms` to the loop in `waitBusyLine()` in S2; the two `release-*` in S9 (H6 keeps `repeat RELEASE_CLOCK_BYTES`; H7 keeps the `pinclear` lines and `card_answered := FALSE` contiguous, §2.7) | S2, S9 |
| The declared counts of every suite that gains a test (`declareSuite`, `EXPECT_FIXED_CHECKS`, `declareScores`, `declareListedChecks()` ranges) | — | **move in the same step as each new test**, so `check_declared_counts.py` holds at every step. These are the suite files' own declarations; the README per-suite table and the five README copies move once at closeout from a green certification transcript, as CLAUDE.md requires | every step that adds a test |

---

## 6. Checkers C1–C5

Five text checkers over the driver source, in `tools/`. Like `check_worker_deadlines.sh`, they ignore `'` comments,
`''` doc lines, `{ }`/`{{ }}` blocks, string literals and DEBUG statements. They exit 0 when clean and 1 on a hit, and
each hit gives `file:line method: rule`. Bash 3.2 compatible where they are `.sh`.

**Each has a seeded-miss self-test (round 2, item 9)**, modelled on `check_worker_deadlines.sh --self-test` (its
self-test block, 74–93; the audit's 51–70 is the scan it exercises): the self-test writes small fixtures to a temp
directory, **one seeded miss per rule** (source the rule must catch) and the clean counterparts it must pass (the
allowed locations, a comment, a DEBUG line, a string), runs the real scan on each, and exits 1 when any seeded miss
passes or any clean fixture is flagged, printing which. It prints `<n> of <m> cases passed`. Each self-test is
registered in `SELF_TESTS` in `tools/check_self_tests.sh` in the step that adds its checker (below).

**Joining the gates (C16; corrected).** Neither gate globs `check_*.sh`: `BUILD_COMMAND` is an explicit list
(`.claude/skill-conventions.md` line 37), and `check_self_tests.sh` runs its explicit `SELF_TESTS` list and globs only
`test_*` files (111–121). So, each in the step that adds the checker:
- its normal run is appended to `BUILD_COMMAND`: `./check_bus_cs_raises.sh && ./check_bus_recover_sites.sh && python3
  -I check_bus_cmd_judged.py && python3 -I check_bus_exit_state.py && python3 -I check_debug_results_stored.py`, the
  `.py` ones invoked as `check_declared_counts.py` already is (an arbiter edit; that file is gitignored; OPEN-14 ruled
  `BUILD_COMMAND`);
- its self-test is added to `SELF_TESTS` in `tools/check_self_tests.sh` (`bash check_bus_cs_raises.sh --self-test`,
  `python3 -I check_bus_cmd_judged.py --selftest`, and so on).

**`check_worker_deadlines.sh` itself is not on either list** (read here: it is in neither `BUILD_COMMAND` nor
`SELF_TESTS`, and no script under `tools/` globs `check_*.sh`, though its header says "the crossing gate, which globs
them, runs it"). The rework's timing rule (no `GETMS()`/`GETSEC()`, round 2 item 1) leans on that check, so where it runs
is a question for the arbiter (§11); this document does not add it to a gate.

| checker | script | rule | allowlist |
|---|---|---|---|
| C1 | `tools/check_bus_cs_raises.sh` | Every `pinh(cs)` is inside `PRI endTransaction`, `PRI endTransactionClocked`, `PRI endCard`, `PRI recoverToIdle` (the helper), `PRI sampleLine`, or on the allowlist | In the script, keyed by method name and the ordinal of the `pinh(cs)` within it, each with a reason. Seeded from the audit's classification of the 24 bare sites (§3, after the R4 table): the "ended properly, or not an end at all" group, less the two removed (25312, 25989), each keyed by its method (for example: `sendCmd13Transaction` #1, 25521, the two clocks with CS high before the frame; `initCardReset`, the start-up clocks; `do_debug_raw_command` #1, 25337; the hook-only erase 27471–27499). The "next command's prelude" and "not ended" groups get no entries: their fixes (R4-F10, R1-F2) must make them pass by rule. A stale entry (a key that no longer matches) also fails |
| C2 | `tools/check_bus_recover_sites.sh` | (a) `recoverToIdle(` is called only from `PRI endCard` and `PRI recoverCard`; `recoverCard(` only from the four wrappers, `cardGate` and `PRI catchAll`. (b) **The failure sites call `endCard` (C16):** in the data-phase methods (`readSectorOnce`, `readSectorsOnce`, `writeSectorOnce`, `writeSectorsOnce`, `fetchDataRegisterOnce`), every assignment of a failure code to the status (`status :=`, `failure_path :=`, `last_cmd25_fail :=`, `last_cmd18_fail :=` with a non-zero value) is listed in the script's site table with the phase it ends with, and an `endCard(PH_<that phase>)` must follow it in the same block before the block's exit; an unlisted failure assignment fails, so a new failure site must be classified. (c) No `sp_transfer_8($40` appears outside `PRI frameStart` (§2.5.5). (d) `catchAll(` is called exactly from the dispatcher's finalisation, the end of `do_idle_flush` and the `CMD_STOP` arm (§2.5.3); and the hand-back's methods (`do_release_card`, and the `CMD_STOP` arm between the `handback_active` set and clear) call no `readSector(`, `writeSector(`, `readSectors(`, `writeSectors(`, `recoverCard(` or `catchAll(` (§2.7) | (b)'s site table, each entry keyed by method and the ordinal of the assignment, with its phase, or with "request-level, no data phase owed" (an R1 refusal before any data phase; the metadata floor; past the card's end) |
| C3 | `tools/check_bus_cmd_judged.py` | Every `cmd(` and `cmdWithCRC(` call is followed, within the same method and before the next wire call, by a read of `cmd_r1_ms`, and its result reaches either `r1Is(resp, expected)` (a new two-line judge: `cmd_r1_ms >= 0 AND resp == expected`) or an `==`/`<>` comparison against a named constant | The classifying sites by method name: `readR3R7`, `probeCommandCrc`, `cmdCrcControlAccepted` (which split R1 bits on purpose), each with a reason. `do_set_cmd_crc` is **not** listed: R4-F3 makes it judge exactly |
| C4 | `tools/check_bus_exit_state.py` | Every PRI that touches the wire (calls `sp_transfer*`, `sp_read_ff`, `sp_poll_ff`, `frameStart(`, `cmd(`, `cmdWithCRC(`, or holds a streamer `xinit`) is classified in the script's table as **ends**, **inner** or **gate**. **ends:** every textual exit (each `return` and the fall-through end) is preceded on its block path by a call that leaves **CS high with a byte clocked**: `endTransaction*`, `endCard(`, `sampleLine(`, or a call to another method classified **ends**. **An assignment to `card_state`, or a `raiseState(` call, is not an end and does not satisfy the rule (C16, W14).** **inner:** called with CS low by methods classified **ends** only (the checker verifies that every caller is one). **gate:** `cardGate`, `sampleLine`. An unclassified wire method fails | The table is the classification |
| C5 | `tools/check_debug_results_stored.py` | In a wire method **and in `fs_worker`** (C16: the dispatcher prints card results without touching the wire), every DEBUG statement that prints a variable named in the result set (`resp`, `r1`, `status`, `cmd_status`, `busy_status`, `stop_status`, `rw_status`, `post_status`, **`crc_status`, `release_status`**) prints a value that the same method also assigns to a DAT field (a name declared under DAT), or returns | By method name and a variable name, with a reason |

**Known limit:** these are text checkers. C4 follows blocks by indentation, not control flow. A method it cannot parse
is reported **UNPARSED** and fails, never passes quietly (the `check_declared_counts.py` convention).

---

## 7. Tests (I8)

### 7.1 Hooks (`SD_INCLUDE_TEST_HOOKS` only)

| hook | what it forges or reads | relation to existing hooks | lands in |
|---|---|---|---|
| `setTestBusyHold(ms)` (9606), **existing** | the line reads busy for `ms` while the real ceiling runs: **busy past the mark** (choose ms between the mark and the ceiling) | unchanged | — |
| `setTestHoldLine(ms)` **new** | every busy wait, preselect and `sampleLine()` reads `$00` until `ms` of real time have passed since arming: **busy past the ceiling, then released**. Timed as a lower-long clock span (round 2, item 1): the worker records `test_hold_ct := GETCT()` when it takes the setting, and a read holds while `(GETCT() - test_hold_ct) +< clkfreq / 1000 * test_hold_ms`; the first read that finds the span passed disarms the hook, so a later wrap cannot re-arm it. `ms` is clamped to 1..10_000 (under one wrap at 340 MHz); every test of it holds for at most a few seconds against the 2 s ceiling | new; it times out the real ceiling, unlike `setTestForceBusyTimeout` | S2 |
| `setTestBusyLateStart()` **new** | the first byte of the next busy wait reads `$FF`, the following ones `$00` for 2 ms: a busy that starts one byte late (`BUSY_DONE_RUN`, R3-F4) | new | S2 |
| `setTestBusyByte(value, count)` **new** | the next `count` bytes of the next busy wait read `value` (after the card's own byte is clocked): a stream byte inside a busy (§2.1's byte rule) | modelled on `setTestForcePreselect` (9655) | S2 |
| `setTestForceBusyTimeout(count)` (9628), **existing** | one busy wait reports the ceiling at once (24952–24960) | redefined by the driver's change: it now lands in NEEDS_POWER_CYCLE (T-c), and the next call samples a healthy line and recovers. That is faithful to what the driver does with a short ceiling, so the "unfaithful forgery" notes (multiblock 3461–3467, 3631, 3658; error_injection 2684–2697) are rewritten | S2 (its text) |
| `setTestForceStopUnconfirmed(count)` **new** | the next `count` `endCard()` verdicts read unconfirmed, after the real sequence ran: **stop unconfirmed** | modelled on `test_force_cmd13` (25604–25608) | S5 |
| `getTestLastDrain() : result, byte` **new** | what the last `drainWriteBlock()` returned (`DR_*`) and the byte it stopped at, from which a test checks the **data-response form** `xxx0sss1` (`(byte & $11) == $01`) as well as the status bits `sss` (round 2, item 9) | reads a real drain; forges nothing | S5 |
| `getTestPathCount(pathId) : count, lastReason` **new** | how many times a named path ran since `start()`, and the `card_state_reason` in force the last time it ran (round 2, item 7: the hook count that proves a new path ran). `pathId` is a `TPC_*` CON: `TPC_DRAIN` (`drainWriteBlock()`), `TPC_INIT_DRAIN` (R1-F7's drain), `TPC_END_CARD`, `TPC_RECOVER_CARD` (entries), `TPC_CATCH_ALL` (a recovery started by `catchAll()`), `TPC_LAST_SECTOR_TOKEN` (an out-of-range `$08` passed over in a stop's window), `TPC_LAST_SECTOR_OOR` (a CMD13 `OUT_OF_RANGE` ignored at the last sector), `TPC_VERIFY_CMD13` (R2-F2's CMD13 after a CMD23 read), `TPC_STAGED` (a staging lowering, §8; its `lastReason` is the reason that was lowered). One DAT long array in hook builds; -1 for a bad id | reads counts; forges nothing | S1 (the getter and `TPC_STAGED`); each id lands with its path |
| `setTestForceR1Lead(cmdIndex, leadByte)` (9671), **existing, extended** | today it records a forged lead byte (`RF_OFF_GRID`) but the R1 loop never sees it. S3 adds `setTestForceR1LeadRun(cmdIndex, leadByte, count)`: the next reply of that command finds `count` copies of `leadByte` in its R1 window ahead of the card's own reply, **judged by the R1 loop** as card bytes. `count` 1 is B14's residual byte (normal); 2 is a stream (§2.2.1) | extends an existing hook rather than adding one | S3 |
| `setTestLeaveUnconfirmed(cmdCode)` **new** | the next command with that code (or the next idle flush, for `CMD_NONE`) ends its own work with `raiseState(CST_UNCONFIRMED, CSRN_PHASE_UNKNOWN)` forged just before `catchAll()` runs, as an unwrapped path would leave it: **the catch-all at each of its three call sites** (round 2, item 6). The card itself is healthy, so the recovery that follows is real | new; nothing existing reaches the catch-all on a healthy card, since every wrapped path settles inside its wrapper | S8 |
| `setTestForceReinitFail(step)` **new** | `recoverCard()` step `step` (`RIF_CMD0`, `RIF_CMD8`, `RIF_ACMD41`, `RIF_CMD58`, `RIF_CMD59`, `RIF_HS`, `RIF_PROOF_CMD13`, `RIF_PROOF_READ`, `RIF_PROOF_COMPARE`) reads failed, once: **re-init failure** | new | S7 (its first test lands with its first caller, S8) |
| `getTestFramesSent() : count, inNpc` **new** | command frames put on the wire since `start()`, counted in `frameStart()` (§2.5.5, C11); and those sent in NEEDS_POWER_CYCLE outside a re-init and outside the hand-back (`reinit_active` and `handback_active` both clear; must stay 0) | proves "sends nothing" | S1 |
| `probeCardIdle() : status, detail` **new** | **a wire check, not the driver's belief (C4):** posted as `CMD_TEST_PROBE_IDLE = 56`. In READY: CMD13 through `sendCmd13Transaction()` (preselect included), requiring R1 `$00` and STATUS `$00`, then one more byte with CS low that must read `$FF` (no stream after the reply), then `endTransaction()`. In NEEDS_POWER_CYCLE: one `sampleLine()`, no recovery, and the status `E_CARD_NEEDS_POWER_CYCLE` with the sampled byte as `detail`. Exempt from the gate; the catch-all recovers after it but does not repeat it (§2.5.3) | new | S12 |

Each new hook gets one test in `SD_RT_test_hooks_tests.spin2`, in the step it lands in (or, for
`setTestForceReinitFail`, the step of its first caller): armed, it fires once, and unarmed, it changes nothing. **A hook
always lands no later than the first test that uses it.**

### 7.2 Tests by suite

**Every test that asserts a recovery also asserts the reason and a hook count (round 2, item 7):** the reason that
called for it, read from `getLastRecovery()` (`card_state_reason` is `CSRN_NONE` again once a recovery is proven), or
`cardState()`'s reason where the state stays raised; and `getTestPathCount(TPC_RECOVER_CARD)` (with `TPC_END_CARD` or
`TPC_CATCH_ALL` where the path is one of those) moved by exactly the recoveries the test causes. The same holds for the
tests of R1-F7 (`TPC_INIT_DRAIN`), R2-F13 (`TPC_LAST_SECTOR_TOKEN` or `TPC_LAST_SECTOR_OOR`, reason `CSRN_NONE`) and R2-F2
(`TPC_VERIFY_CMD13`), each listed in §7.4.

**`SD_RT_recovery_tests.spin2`, a new group "Card state and recovery" (S8):**
1. A write held busy past the mark and under the ceiling returns SUCCESS. `getOverSpecCount(WC_WRITE_BUSY)` overMark
   +1, `getLongestWaitMs` at least the hold, no recovery counted, state READY.
2. A write held past the ceiling (`setBusyCeiling(2000)`, `setTestHoldLine(2300)`) returns `E_CARD_NEEDS_POWER_CYCLE`.
   State NEEDS_POWER_CYCLE, reason `CSRN_BUSY_CEILING`. A call made during the hold returns the code with
   `getTestFramesSent()` unchanged and `inNpc` 0. After the release the next call returns SUCCESS, with
   `gateRecoveries` +1, READY, and the sector read back equal.
3. A multi-block read whose stop is forged unconfirmed returns SUCCESS, with proven +1 and retried +1. The data equals
   single reads. State READY. `getLastRecovery()` reads `CSRN_STOP_UNCONFIRMED`, step 0, after READY.
4. The same for a single-block read and for a single-block write (`setTestForceStreamerStall`, 9104, on the write's
   burst). The write's sector reads back equal; `getTestLastDrain()` reads `DR_RESPONSE` with a byte of the
   data-response form `xxx0sss1` and status `101` (`$0B`, refused for its CRC) on a card that checks data CRC.
5. A re-init failure, once per `RIF_*` step: the call returns `E_CARD_NEEDS_POWER_CYCLE`, failed +1, with the step's
   reason. The next call recovers through the gate.
6. One own recovery per call: unconfirmed armed twice gives `E_CARD_NEEDS_POWER_CYCLE`, proven +1, failed 0, reason
   `CSRN_RETRY_FAILED`. The next call recovers.
7. **Two recoveries in one call (item 36):** a call made in NEEDS_POWER_CYCLE with the line released, and its own read's
   stop forged unconfirmed once, returns SUCCESS with `gateRecoveries` +1 and proven +2.
8. The mount, handles and caches survive: an open file written through a forced recovery is complete after close, and
   its handle's position is right; `buf`, `dir_buf` and `fat_buf` keep their tags across the recovery (the proof buffer,
   §2.4.2).
9. Speed and CRC mode are restored: `getSPIFrequency()` and `commandCRCChecking()` are equal before and after a
   recovery (and high speed, in the HS build).
10. The idle flush in NEEDS_POWER_CYCLE sends nothing (`getTestFramesSent()` unchanged), and `lastFlushError()` is
    `E_CARD_NEEDS_POWER_CYCLE`.
11. The recovery budget: with `setBusyCeiling(2000)`, a hold that keeps the end's busy just under the ceiling and a
    forced unconfirmed end, the recovery's own busy is clipped and the call returns `E_CARD_NEEDS_POWER_CYCLE` with
    `CSRN_EPISODE_DEADLINE`, `deadlineHits` +1, inside the §2.5.4 worst case.
12. `unmount()` in NEEDS_POWER_CYCLE with the line held: returns `E_CARD_NEEDS_POWER_CYCLE`, `getTestFramesSent()`
    unchanged, no volume mounted afterwards; then the line released, `mount()` succeeds (T-j, `npcInits` +1).
13. **The dispatcher's catch-all retries (§2.5.3):** with `setTestLeaveUnconfirmed(CMD_READ_CID)`, a CID read returns
    SUCCESS with the CID equal to an unforged read, proven +1, retried +1, `TPC_CATCH_ALL` +1, `getLastRecovery()`
    reason `CSRN_PHASE_UNKNOWN`; and with `setTestLeaveUnconfirmed(CMD_UNMOUNT)`, `unmount()` returns SUCCESS, proven
    +1, retried +0 (recovered, not repeated).
14. **The bound on retries (§2.5.1):** a single-block write whose first attempt sets `retry_owed` (a stalled burst,
    refused by the drain's wrong CRC and confirmed idle) and whose retry sets it again returns the retry's failure code
    with the state READY, `retried` +1 and no recovery counted: two attempts, never a third
    (`getTestPathCount(TPC_DRAIN)` +2). `setTestForceStreamerStall()` is one-shot (9104); S8 gives it a count argument so it
    fires on both attempts.

**`SD_RT_lifecycle_tests.spin2` (S9):** `lastHandBackStatus()` is SUCCESS after a clean `stop()`, read after the cog
has stopped. In NEEDS_POWER_CYCLE with the line held, `stop()` sends no frame and the status is the code. **In
NEEDS_POWER_CYCLE with the line released** (a raw session, so no final unmount's gate recovers it first: a raw write
forced past its ceiling, then `stop()`), H1 samples `$FF` and the
hand-back's CMD12 is counted (`getTestCmd12StopCount()`, 9315; `TPC_END_CARD` +1), `lastHandBackStatus()` is SUCCESS and
`cardState()` still reads NEEDS_POWER_CYCLE with its first reason (the hand-back never lowers, §2.7). **The catch-all
before the hand-back (round 2, item 6):** with `setTestLeaveUnconfirmed(CMD_STOP)` armed, the final unmount ends
UNCONFIRMED and is recovered before the hand-back (`TPC_CATCH_ALL` +1, proven +1, not repeated, `getLastRecovery()`
reason `CSRN_PHASE_UNKNOWN`), and the hand-back then meets READY (`lastHandBackStatus()` SUCCESS). With the hand-back's busy held past the ceiling, `stop()`
returns `E_CARD_NEEDS_POWER_CYCLE`, `cardState()` reads `CSRN_HANDBACK_RESET` after the stop, and the next `start()` +
`mount()` succeeds once the hold ends (item 11). The existing tests at 1265 and 1284 (whether the next init's CMD12 R1
carries the idle bit) keep their meaning.

**`SD_RT_error_injection_tests.spin2`:** the four wedge titles (409–412) and their body (2682–2916) move to the new
model. A forced busy timeout gives NEEDS_POWER_CYCLE (the expectations at 2738, 2813, 2886 and 2901 change from
`E_CARD_BUSY` to `E_CARD_NEEDS_POWER_CYCLE` **in S2**, item 20). In S8, when the entry gate and the mount rule exist,
the same tests add: a held-low line read during it is refused with no frame, and a mount after it re-initialises (T-j). Silence with no history is still `E_NO_CARD`/`E_TIMEOUT`. #42 (a start token in
a stopped read's block) is kept.

**`SD_RT_multiblock_tests.spin2`:**
- **#28** (3343, the demoted read whose CMD12 is reported not confirmed): its expectation changes from "path 5,
  SUCCESS, no status check" to "recovered and retried: SUCCESS, proven +1, state READY" (S8; S5 gives it a temporary
  expectation, §8).
- **#29** (3728, the CMD23 path forced on): from S8 it ends asserting state READY and that the next read succeeds, on
  every card (S5 gives it a temporary expectation, as #28). A card that ignores CMD23 is now ended and recovered inside the call, not "left streaming" (the ordering notes
  at 760–761 and 772–775 are rewritten).
- **The disabled `testStopFailKeepsCause()`** (782, header 3607) is re-enabled in S8. The forged busy now has a defined
  outcome (NEEDS_POWER_CYCLE, then recovery on the next call). Its cause stays readable as failure path 7 through
  `getLastCMD18FailPath()`.
- **#32** (the closing "unmount() and stop() return what the driver documents", 603–608) adds, in S9,
  `lastHandBackStatus() == SUCCESS` after `stop()` and `cardState()` READY before it.
- **The recorder (C9)**, `mon : "isp_bus_monitor"` (declared idle at 358), in a build that defines `BUS_INSTRUMENT` and
  the ring (`BUS_RECORDER`). Its API is `arm(trig, param)`, `trigger()`, `finish(msLimit)` and `dump(seq, suiteDone)`
  (isp_bus_monitor 1439, 1566, 1633, 2427). **`arm()` clears the previous recording** (1475–1477), so each window is
  dumped before the next is armed: around #23 `mon.arm(mon.TRIG_CALLER, 0)`, `mon.trigger()`, the test, `mon.finish(…)`,
  `mon.dump(1, FALSE)`; around #24 the same with `mon.dump(2, FALSE)`; around #29 the same with `mon.dump(3, TRUE)`.

**`SD_RT_crc_validation_tests.spin2`** (the forced busy at 2722–2757; the expectation at 2768 changes from
`E_CARD_BUSY` to `E_CARD_NEEDS_POWER_CYCLE` in S2, item 20), **`SD_RT_raw_sector_tests.spin2`** (`edgeWedged`, 197–224,
2844–3740) and **`isp_rt_filemap.spin2`**: `E_CARD_WEDGED` reads as `E_CARD_NEEDS_POWER_CYCLE` (the same value, OPEN-2),
and the stop-on-wedge rule becomes stop-on-NEEDS_POWER_CYCLE.

**`SD_RT_idle_worker_tests.spin2`:** the idle flush is skipped in NEEDS_POWER_CYCLE (as recovery #10, from the
idle-worker side), and after a forced recovery inside an idle flush the state is READY (S1 at its end, §2.5.6). **The
flush's explicit catch-all (round 2, item 6):** with `setTestLeaveUnconfirmed(CMD_NONE)`, the next idle flush ends
recovered (`TPC_CATCH_ALL` +1, proven +1, retried +0: the flush is not repeated), state READY.

**`SD_RT_mount_tests.spin2` / `SD_RT_mount_interaction_tests.spin2`:** a mount in NEEDS_POWER_CYCLE with the line
released initialises (T-j). **The raw-to-mount upgrade (C15):** `initCardOnly()`, then a raw read with its stop forged
unconfirmed **and** `setTestForceReinitFail(RIF_CMD0)`, so the raw read's recovery fails and the session is left in
NEEDS_POWER_CYCLE; then `mount()`: it must run the full `initCard()` (`npcInits` +1, `getLastInitProbe()` moves) and
succeed, state READY. A forged *unconfirmed* stop alone is recovered inside the raw call and never reaches the upgrade.

**`SD_RT_test_hooks_tests.spin2`:** the new hooks (§7.1), each in its step.

**`src/UTILS/isp_format_utility.spin2`, `isp_fsck_utility.spin2`:** their `E_CARD_WEDGED`/`E_CARD_BUSY` handling
follows OPEN-2 and OPEN-3, without a duplicate case label (§4.1, §5.2).

### 7.3 Every test ends with the card checked (OPEN-15 (a), and the ruling on item 22)

**One scored check per suite, outside every per-test count (ruled, item 22).** The card is checked on the wire after
every test, and the results are scored **once per suite**, so no suite's declared counts or README row move.

- **The probe** is the driver's `probeCardIdle()` (§7.1): a CMD13 with its preselect, a clean R1 and STATUS, then a
  `$FF`. It reads the wire, not `cardState()` (C4).
- **Declared once:** `utils.declareCardProbe(pProbe)`, called by the suite cog once, after the driver's first start and
  before its second test opens, with `@sd.probeCardIdle` (Spin2 method pointers reach a child object's method,
  `p2kbSpin2MethodPointers`). The call is inside `#ifdef SD_INCLUDE_TEST_HOOKS`; a build without hooks calls
  `utils.declareCardProbe(0)`, which prints `* CARD PROBE: none build=SD_INCLUDE_TEST_HOOKS`, and the host fails that
  line when the build's `-D` set holds the symbol (the rule `recordNotRunForBuild()` already has, 1531–1552).
- **Run at each test's opening:** `startTest()` for test n ≥ 2 calls the probe for test n−1. The last test of every
  suite is the scored unmount and `stop()`, which checks its own hand-back (`lastHandBackStatus()`, §7.2). A probe that
  answers `E_NOT_MOUNTED` (no worker: between a `stop()` and the next `start()`) counts as *not probed*, not as a
  failure. A NOT RUN or skipped test sends nothing, so the probe after it checks the card the earlier test left.
- **A test that leaves the card in NEEDS_POWER_CYCLE on purpose** calls `utils.expectCardProbe(sd.E_CARD_NEEDS_POWER_CYCLE)`
  before it closes; the next probe must then answer that code.
- **Scored once, at the totals:** `ShowTestEndCounts()` prints `* CARD PROBE: <p> probed, <f> failed (first after test
  #<n>: <status> <detail>)`. When f > 0 it adds **exactly one** to `failCount`, beside the framework's other end checks
  (COGS STILL RUNNING, CLOCK MISMATCH, LEDGER WRITERS, 1273–1299). A clean probe adds nothing to `passCount`. So the
  totals line's test count, `EXPECT_TESTS`, `EXPECT_FIXED_CHECKS`, `declareScores()` and every `declareListedChecks()`
  range are unchanged: **no suite is re-baselined from hardware.**
- **`tools/check_declared_counts.py` learns it once:** a new rule, `probe`. Every suite that declares the driver object
  (`micro_sd_fat32_fs`) and calls `declareSuite()` must call `utils.declareCardProbe(` exactly once on the walked path,
  before its second test opens (missing, twice, or late is a MISMATCH). The call opens no test, sets no count and makes
  no score, so the `tests`, `fixed`, `listed` and `scores` rules ignore it. `--selftest` gains three fixtures: clean,
  missing, twice. A suite with no driver (`SD_RT_fifo_tests`) is exempt by the first condition.
- **The README per-suite table and its totals** (the project's count authority) are unchanged: the probe is neither a
  test nor a check. A note under the table says each driver suite also carries one card-probe check, scored only on
  failure and outside every count. The NOT RUN and skipped rule is unchanged. Card-dependent range tests are unaffected:
  the probe runs between tests, outside their ranges.
- **Host side:** `tools/lib_verdict.sh` reads the totals line as now (the probe's failure is inside it), and judges the
  `none` line against the `-D` set; `tools/check_runner_verdicts.sh` gains a vector for each.
- **Its own traffic:** one CMD13 and two bytes between tests. A test that reads a counter across a test boundary
  (CMD13 counts, `getTestFramesSent()`) reads it inside one test instead; S12 checks every suite for such a read.

### 7.4 Every change, its test and its hook (C10)

One row per change. "existing" names a hook already in the driver; "new" is in §7.1. A row's test lands in the step
that makes its change (§8 lists the rows per step).

**Two-stage rows (round 2, item 7: a test depends only on earlier steps).** A row whose expectation says "recovered" or
"retried" and whose change lands before S8 is written in two stages. **In its own step** the test asserts what that step
can show: the raise, its reason (`cardState()` where the state stays raised, or `getTestPathCount(TPC_STAGED)`'s
`lastReason` where the staging lowering returned it to READY at the command's end), the hook count of the new path, and
`TPC_STAGED` +1, with no recovery counted. **S8** changes each such test to its recovery form (the reason from
`getLastRecovery()`, `TPC_RECOVER_CARD` +1, proven and retried counts) in the same step that deletes the staging
lowerings, and lists every test it changes.

**Every row that asserts a recovery asserts the reason and a hook count** (§7.2), and so do R1-F7, R2-F13 and R2-F2.

| change | the test that fails without it | suite | hook |
|---|---|---|---|
| R1-F1 preselect `$00` | `$00` forged before CMD17: the frame waits, then goes out once released; R1 judged | error_injection | `setTestForcePreselect` (existing) + `setTestHoldLine` (new) |
| R1-F1 preselect release shape | `$0F` forged: waited out as a release, no stream verdict, the command succeeds | error_injection | `setTestForcePreselect` (existing) |
| R1-F1 preselect stream byte | `$5A` forged: no frame (`getTestFramesSent()` unchanged), UNCONFIRMED, recovered, the call succeeds (retried +1) | error_injection | `setTestForcePreselect` (existing) |
| R1-F1 preselect expiry | the preselect byte expires: no frame, recovered | error_injection | `setTestForceRxExpiry(8, n)` (existing) |
| R1-F1 preselect ceiling | line held past the ceiling before CMD17: `E_CARD_NEEDS_POWER_CYCLE`, no frame | recovery | `setTestHoldLine` (new) |
| R4-F4 CMD13 preselect | line held low before a CMD13 after a write: the CMD13 waits; never reads `$00 $00` as clean | error_injection | `setTestHoldLine` (new) |
| §2.2.1 one residual byte is normal (B14) | **one** bit-7-set byte before the CMD13's R1: passed over, `RF_OFF_GRID` recorded, the CMD13 clean, state READY, nothing recovered | error_injection | `setTestForceR1LeadRun(13, $AA, 1)` (existing hook, extended in S3) |
| R4-F4 CMD13 stream | **two** bit-7-set bytes before the CMD13's R1: `r1 = -2`, UNCONFIRMED, reason `CSRN_PHASE_UNKNOWN`, recovered (two-stage), not a pass | error_injection | `setTestForceR1LeadRun(13, $AA, 2)` (as above) |
| R3-F4 `BUSY_DONE_RUN` | a busy that starts one byte late: the wait does not end on the first `$FF`; the CMD13 after reads clean | error_injection | `setTestBusyLateStart` (new) |
| §2.1 busy stream byte | a write's busy reads data bytes: the wait ends as a stream (UNCONFIRMED), not at the ceiling | error_injection | `setTestBusyByte($5A, 1)` (new) |
| R1-F2 = R4-F9 ACMD41 exits | ACMD41 answered with errors every pass: `E_BAD_RESPONSE`, CS high after the init (`getTestNoAnswer()`, the C4 checker) | identify | `setTestForceR1(41, $04, n)` (existing hook, extended to ACMD41 if not reachable) |
| R1-F3 CMD8 retry | one CMD8 echo mismatch: the init retries and mounts v2 | identify | `setTestForceR1(8, …, 1)` (existing) |
| R1-F4 CMD16 | CMD16 refused twice on an SDSC card: init fails `E_BAD_RESPONSE`; once: retried and mounts | identify | `setTestForceR1(16, $04, n)` (existing) |
| R1-F5 placeholder CRC | a register block of all `$FF` with a placeholder CRC: refused | identify | `setTestForceRegisterCrcValue` (existing) |
| R1-F6 = R4-F7 CMD13 probe | one lost probe reply: re-asked, `cmd13_reliable` stays TRUE; two: FALSE. (A single residual lead byte is normal, §2.2.1, so it is not the forge) | identify | `debugForceCMD13Response(-1, 0, n)` (existing, 9023) |
| R1-F7 init drain | a mount after a write left mid-block (forged by a streamer stall then `start()`): the init's drain clocks it (`TPC_INIT_DRAIN` +1, `diag_init_drain` recorded), the mount succeeds with reason `CSRN_NONE`, the sector holds old or new data, never garbage | mount | `setTestForceStreamerStall` (existing) + `getTestPathCount` (new) |
| R1-F8 identify retry | one failed CSD read: retried, the mount succeeds; two: `E_IO_ERROR` | identify | `setTestForceRegisterCrcErrorOn(9, 0, n)` (existing) |
| R1-F9 R1 `$01` mid-session | CMD16 or CMD59 answered `$01` after the mount: UNCONFIRMED, `CSRN_REPLY_RESET`, recovered | error_injection | `setTestForceR1(59, $01, 1)` (existing hook, extended to CMD59 if not reachable) |
| R1-F10 register error token | an error token in a CID read: `E_IO_ERROR` at once, not after 1 s | identify | `setTestForceTokenByte` (existing, register path) |
| R1-F11 switch-back | an unconfirmed switch-back: UNCONFIRMED, catch-all recovers and retries the command | speed (HS build) | `setTestForceSwitchUnconfirmed` (existing) |
| R1-F12 OCR bits | OCR without bit 31: init refuses | identify | `setTestForceR1(58, …)` (existing; OCR forge to be confirmed at S6) |
| R1-F13 `crc_mode_known` | a lost CMD59 R1 at init: `commandCRCChecking()` reports unknown. (That `stop()` then sends CMD59(0) is H4's row, S9) | identify | `setTestForceCmdCrcR1` / `setTestForceNoAnswer` (existing) |
| R1-F14 = R4-F10 CMD55 error path | CMD55 refused in `sendAppCmdPrefix()`: CS high after (the C4 checker) and the next command clean | identify | `setTestForceCtrlR1` (existing) |
| R2-F1 CMD23 R1 | CMD23 answered `$04`: the read takes the CMD12 path, the data is right, `getLastCMD23R1()` reads `$04` | multiblock | `setTestForceCmd23Demotion` (existing) |
| R2-F2 verify byte | after a CMD23 read, a stream forged after the last block: not "stopped" (`TPC_VERIFY_CMD13` +1, its CMD13 shows the stream), reason `CSRN_PHASE_UNKNOWN`; recovered | multiblock #29 | `setTestForceCmd23Demotion` (existing) + `getTestPathCount` (new) |
| R2-F3 kept path CMD13 | the CMD13 after a kept CMD23 read is lost: not a full count; UNCONFIRMED, recovered and retried | multiblock | `debugForceCMD13Response(-1, 0, 1)` (existing) |
| R2-F4 failed stop | a read stop forged unconfirmed: recovered and retried, SUCCESS, proven +1 (path 5 gone) | multiblock #28, recovery #3 | `setTestForceStopUnconfirmed` (new) |
| R2-F5 stop R1 window | a data `$00` before the stop's R1: not a clean stop | multiblock | `setTestForceTokenInBlock` (existing) |
| R2-F6 burst expired path | a read burst expired: `getLastCMD18FailPath()` reads `RS_FAIL_BURST_EXPIRED`, `E_TIMEOUT` | multiblock | `setTestForceStreamerStall` (existing) |
| R2-F7 `bIdle` follows the token | an error token on CMD18: the stop takes the stuff slot as R1 (`PH_READ_IDLE`) and confirms | multiblock | `setTestForceTokenByte` (existing) |
| R2-F8 `$00` first token | `$00` as the first token byte of CMD17: busy waited, then `PH_READ_IDLE`, never a bare end | error_injection | `setTestForceTokenByte($00)` (existing) |
| R2-F9 token expiry | an expired token byte: `PH_READ_STREAM`, recovered | error_injection | `setTestForceRxExpiry(8, n)` (existing) |
| R2-F10 CRC byte expiry | an expired read CRC byte: `PH_READ_STREAM`, not a plain retry | error_injection | `setTestForceRxExpiry(8, n)` (existing) |
| R2-F11 short capture | a short `sp_read_ff` in the `$FE` drain: unconfirmed, recovered | multiblock | `setTestForceRxExpiry(8, n)` (existing) |
| R2-F12 `xfi_late` re-align | a stalled read burst: CS raised one byte before the stop (recorder or `getTestCmd12StopCount()`), recovered | multiblock | `setTestForceStreamerStall` (existing) |
| R2-F13 last sector | a multi-block read ending on the card's last sector: SUCCESS, no recovery counted (`TPC_RECOVER_CARD` +0), reason `CSRN_NONE`, and the tolerance shown to have run (`TPC_LAST_SECTOR_TOKEN` or `TPC_LAST_SECTOR_OOR` +1, whichever the card sent), on every card | raw_sector | `setTestCardSizeSectors` (existing) where the card's own last sector is not reachable; `getTestPathCount` (new) |
| R2-F14 LONG count | a 300-sector read's `last_cmd18_sread` reads 300 | multiblock | none |
| R2-F15 CMD17 exact | CMD17 answered with a stale bit: refused, no data phase | error_injection | `setTestForceR1(17, …)` (existing) |
| R3-F1 multi expiry / no response | a CMD25 burst stalled, and a CMD25 block with no data response: `endCard(PH_WRITE_MULTI)`, the drain's byte of the data-response form `xxx0sss1` with status `101` on a checking card, retried, the range reads back equal | multiblock | `setTestForceStreamerStall`, `setTestForceDataResponseAfter` (existing) + `getTestLastDrain` (new) |
| §2.3.1 B5: no end on `$FD` alone | a `PH_WRITE_MULTI` end (a CMD25 block with no data response) sends CMD12 after its `$FD` (`getTestCmd12StopCount()` +1) and is confirmed only by its R1 (`$00` or `$04`) and the CMD13 | multiblock | `setTestForceDataResponseAfter` (existing) + `getTestCmd12StopCount` (existing) |
| R3-F1 refused-block ceiling | a refused block whose busy runs past the ceiling: `E_CARD_NEEDS_POWER_CYCLE`, not the refusal's code | multiblock | `setTestForceDataResponseAfter` (existing) + `setTestHoldLine` (new) |
| R3-F2 single expiry / no response | the same for CMD24 | error_injection, recovery #4 | `setTestForceStreamerStall`, `setTestForceDataResponse` (existing) |
| R4-F6 drain CRC refused | after a stalled CMD24 burst, the drain's wrong CRC is refused on a checking card: the byte has the data-response form `xxx0sss1` (`(b & $11) == $01`) and status `101` (`$0B`), not merely a status; the sector holds the old data until the retry writes the new | recovery | `setTestForceStreamerStall` (existing) + `getTestLastDrain` (new) |
| R3-F3 `PH_WRITE_REFUSED` with `$08` | the write stop's CMD12 answered `$08`: unconfirmed, recovered | multiblock | `setTestForceR1(12, $08, 1)` (existing hook, extended to the write stop if not reachable) |
| R3-F3 `PH_WRITE_REFUSED` with `$04` | the write stop answered `$04` after a refused block: confirmed by the CMD13, the refusal's own code returned | multiblock | `setTestForceR1(12, $04, 1)` (as above) |
| R3-F5 `$0D` ceiling | `$0D` then a busy past the ceiling: no CMD13 sent (`getTestFramesSent()`), NEEDS_POWER_CYCLE | error_injection | `setTestForceDataResponse($0D)` (existing) + `setTestHoldLine` (new) |
| R3-F6 rewrite codes | a failed rewrite after `$0B` returns the rewrite's code | multiblock | `setTestForceWriteCrcAfter` (existing) + `setTestFailWriteAfter` (existing) |
| R3-F7 CMD25 CRC re-send | CMD25 answered `$08` once: re-sent, the write succeeds | multiblock | `setTestForceR1(25, $08, 1)` (existing) |
| R3-F8 single-byte send expiry | the start-token send expires: `endCard(PH_UNKNOWN)`, recovered, retried | error_injection | `setTestForceRxExpiry(8, n)` (existing) |
| R3-F10 erase | the hook-only erase: a CMD13 after CMD38, judged | raw_sector | none (hook command itself) |
| R3-F11 data-response `$00` | `$00` before the data response: the wait ends at once, `PH_UNKNOWN` | error_injection | `setTestForceDataResponse($00)` (existing) |
| R4-F1 / H2 hand-back CMD12 | in a raw session (`initCardOnly()`, so no final unmount and no gate recovery before the hand-back), a raw write forced past its ceiling, then `stop()`: H1 samples `$FF`, the hand-back's CMD12 is counted, `hand_back_status` SUCCESS, the state still NEEDS_POWER_CYCLE | lifecycle | `setTestForceBusyTimeout` (existing) + `getTestCmd12StopCount` (existing) |
| H-steps under `handback_active` | the same stop: its frames go out in NEEDS_POWER_CYCLE (`getTestFramesSent()` moves) while `inNpc` stays 0, and no recovery is counted | lifecycle | `getTestFramesSent` (new) |
| §2.5.3 catch-all, three sites | recovery #13 (dispatcher, retried; UNMOUNT, not repeated); idle_worker (idle flush, not repeated); lifecycle (`CMD_STOP`, before the hand-back) | recovery, idle_worker, lifecycle | `setTestLeaveUnconfirmed` (new) |
| §2.5.1 retry bound | recovery #14 | recovery | `setTestForceStreamerStall` (existing, given a count in S8) |
| §2.4 R6 at default speed | HS build: a recovery whose high-speed restore is forced to fail continues at default speed: proven +1, `hsLost` +1, `getLastRecovery()`'s `hsStatus` the failure code, `isHighSpeedActive()` FALSE, `getTestSpeedResetCount()` unchanged (no `initCard()`) | speed (HS build) | `setTestForceReinitFail(RIF_HS)` (new) + `getTestSpeedResetCount` (existing) |
| H3 reselect and ceiling | the hand-back's busy held past the ceiling: CMD0 sent, `CSRN_HANDBACK_RESET`, `stop()` returns the code | lifecycle | `setTestHoldLine` (new) |
| H4 order | `stop()` with checking on and the line held below the ceiling: CMD59(0) after the busy (recorder, or the frame count at the hold's end) | lifecycle | `setTestHoldLine` (new) |
| H4 / R1-F13 mode unknown | after a lost CMD59 R1 at init (`crc_mode_known` FALSE), `stop()` sends CMD59(0) | lifecycle | `setTestForceCmdCrcR1` / `setTestForceNoAnswer` (existing) |
| H5 CMD0 exact | CMD0 answered with a stream byte at the hand-back: `hand_back_status` is `E_BAD_RESPONSE`, not SUCCESS | lifecycle | `setTestForceR1(0, …)` (existing hook, extended to the hand-back CMD0 if not reachable) |
| R4-F3 CMD59 exact | CMD59 answered `$40`: not accepted, `crc_mode_known` FALSE | crc_validation | `setTestForceCmdCrcR1` (existing) |
| R4-F5 MISO check gone | none possible on the wire (a removed claim); C2 and C4 hold the structure | — | — |
| R4-F8 CMD13 re-ask | one expired CMD13 after a good write: re-asked, the write succeeds | error_injection | `setTestForceRxExpiry(8, n)` (existing) |
| R4-F11 expiries | a CMD17 argument byte expires: no R1 read, UNCONFIRMED, recovered | error_injection | `setTestForceRxExpiry(8, n)` (existing) |
| R4-F12 MOSI float | none on the wire distinguishable; held by the burst-site review | — | — |
| R5-A2 idle flush | recovery #10; idle_worker | recovery, idle_worker | `setTestHoldLine` (new) |
| R5-A3 raw upgrade | the C15 test (§7.2, mount) | mount_interaction | `setTestForceStopUnconfirmed` + `setTestForceReinitFail` (new) |
| R5-A5 unmount steps | a silent later unmount step does not relabel an earlier code | error_injection | `setTestForceNoAnswer` (existing) |
| R5-A6 HS_ALWAYS | a failed fallback re-init under HS_ALWAYS: `mount()` returns it | speed (HS_ALWAYS build) | `setTestForceHighSpeedMismatch` (existing) |
| R5-A8 FSInfo read | a failed FSInfo read at mount: recovered inside the mount, flag set | mount | `setTestFailReadAfter` (existing) |
| R5-A9 mark failure | the first write's FAT[1] mark fails: that write returns it | error_injection | `setTestFailWriteAfter` (existing) |
| R5-A10 raw in MODE_NONE | a raw read before any init: `E_NOT_MOUNTED` at once | raw_sector | none |
| R5-A11 `hs_negotiation_mode` | HS_ALWAYS, then a refused mount: the next mount negotiates HS_AUTO | speed | none |
| R5-A12 / unmount doc | none on the wire; §5.1 | — | — |
| §2.5.4 budget | recovery #11 | recovery | `setTestHoldLine` + `setTestForceStopUnconfirmed` (new) |
| §2.5.5 entry gate | recovery #2 and #12: `inNpc` stays 0 | recovery | `getTestFramesSent` (new) |
| item 36 two recoveries | recovery #7 | recovery | `setTestHoldLine` + `setTestForceStopUnconfirmed` (new) |

Rows marked "extended … if not reachable" name an existing hook whose documented commands (8988–9013) do not list that
command. **The step that lands the row** confirms each and, where needed, extends the hook rather than adding a new one,
so the hook is never later than its first test: R3-F3's write stop in S5; R1-F2's ACMD41 and R1-F9's CMD59 in S6; H5's
hand-back CMD0 in S9.

---

## 8. Implementation order

Each step compiles on its own and leaves every suite green (or changes a suite's expectation in the same step,
naming it). The arbiter runs the gates after each step. The bench runs the suites the step names.

**The ordering rules (round 2, item 7):**
- **Each step's tests depend only on that step and earlier ones.** A test never asserts behaviour a later step adds;
  where a row's full expectation needs the recovery of S8, the row is two-stage (§7.4): its own step asserts the raise,
  the reason and the path count, and S8 converts it to the recovery form.
- **A hook lands no later than its first test**, and a hook extension lands in the step of the row that needs it.
- **A row's test lands in the step that makes its change**; each step below names its rows.
- **The declared counts move with the test** (`declareSuite`, `EXPECT_FIXED_CHECKS`, `declareScores`,
  `declareListedChecks()` ranges), in the same step (§5.3).
- **The mutation rule.** At each step's close, for each behaviour the step adds, the implementer builds a **scratch**
  copy with that behaviour disabled (never committed, never left in the tree) and confirms that the behaviour's test
  fails on it. This applies only where the test can run, which is on the bench; at the desk the step's close records
  each such check as **owed to the instrument reads**, naming the test and the disabled behaviour, and the bench pays it
  at the next visit.

**Staging rule (S2–S7 only).** The lattice says only a proof or an init's full success lowers the state. Until the gate
and the wrappers exist (S8), nothing could lower it, and a suite would carry a raised state into every later test. Two
temporary lowerings keep today's behaviour meanwhile, and **S8 deletes both**:
1. from S2, the five `card_wedged := FALSE` sites (§1.5) lower a `CSRN_BUSY_CEILING` NEEDS_POWER_CYCLE to READY, as
   they clear the wedge today;
2. **from S2** (the first step that can raise UNCONFIRMED: `waitBusyLine()`'s stream verdict), `catchAll()` exists in a
   staged body, called at its three sites (§2.5.3) from the start: it lowers an UNCONFIRMED to READY and counts it as
   `TPC_STAGED`, keeping the reason it lowered as that count's `lastReason` (today nothing recovers and the next command
   runs). S8 replaces the staged body with the recovery.

| step | content | suites that change |
|---|---|---|
| S0 | The happy-path throughput baseline (`SD_RT_speed_tests` figures), recorded on the bench, nothing built | none |
| S0b | **Measure first, before any growth (round 2, item 9):** the hub headroom (500,600 − OBJ − VAR from the `.lst`, default and fullest test builds), the DEBUG data size against the 16 KB cap (`check_debug_cap.sh`), and the worker stack depth (`check_stack_budget.sh`), recorded (§4.3). Re-measured at S8 and at the close (S14) | none |
| S1 | CON (`CST_*`, `CSRN_*`, `PH_*`, `WC_*`, `RIF_*`, `TPC_*`, `CMD13_R1_STREAM`, `HS_RESTORE_NOT_RUN`, ceilings, **`E_CARD_NEEDS_POWER_CYCLE = -11` with `E_CARD_WEDGED` as its alias**, `CMD_SET_BUSY_CEILING = 54`, `CMD_CLEAR_WAIT_RECORDS = 55`), DAT (`card_state`, `card_state_reason`, records and counts, `proof_crc`, `proof_buf`, `hand_back_status`, `busy_ceiling_ms`, `recovery_spent`, `retry_owed`, `crc_mode_known`, `reinit_active`, `handback_active`, `end_depth`, `episode_ct`, `episode_ms`, `episode_armed`, `init_raised`, `card_identified`, `last_recovery_hs`, `blk_crc`, `op_first_sector`, `op_count`), `raiseState()` (setting `init_raised` on every call), the getters, `setBusyCeiling`, `clearWaitRecords` and their worker arms. `frameStart()` replaces the six command-byte sites (no behaviour change) with `getTestFramesSent()`; `getTestPathCount()`; each with its test. No behaviour change | test_hooks |
| S2 | `waitBusyLine()` with classes, marks, records, the byte rule (§2.1) and the ceilings at the new defaults, all on the millisecond count (no `GETMS()`); `waitBusyComplete()` wraps it; `waitIfHeld()`; `waitDataToken()` at the 400 ms floor; ACMD41 at 4 s; `BUSY_DONE_RUN` (R3-F4); `initBusyWait()` and the preselect wait on the millisecond count (item 19). **The `card_wedged` fold (§1.5), whole:** the DAT byte is deleted, the ceiling raises NEEDS_POWER_CYCLE, `wedgedStatus()` and init's relabel read `card_state`, the staging lowering (1) replaces the clear sites. **`catchAll()` in its staged body** at its three sites (staging lowering (2)). **The busy-ceiling returns become `E_CARD_NEEDS_POWER_CYCLE`** (writeSector, `cmd25FailStatus()` paths 5 and 6), **and the five tests that expect `E_CARD_BUSY` change in this step** (crc_validation 2768; error_injection 2738, 2813, 2886, 2901; ruled, item 20). `getWriteTimeout()`'s doc and the register test's 1000 → 2000 (§5.3). The seed-fault re-targets of §5.3 (the six `card_wedged` entries and `busy-ceiling-on-getms`). Hooks `setTestHoldLine`, `setTestBusyLateStart`, `setTestBusyByte`; the `setTestForceBusyTimeout` notes rewritten. **Rows:** R3-F4; §2.1 busy stream byte (two-stage) | error_injection, crc_validation, register, multiblock (forced-busy notes), test_hooks |
| S3 | `preselectReady()` with the release-shape rule in `cmdWithCRC()`, `fetchDataRegisterOnce()`, `sendCmd13Transaction()` (R1-F1, R4-F4); the CMD13 stream rule and its `-2` return (§2.2.1), the three callers' `r1 < 0`, `do_debug_raw_command()` and `debugRawCommand()`'s doc; hook extension `setTestForceR1LeadRun`. **Rows:** the five R1-F1 rows (the stream and expiry rows two-stage); R4-F4 preselect; R4-F4 stream (two-stage); §2.2.1 one residual byte | error_injection, test_hooks |
| S4 | The `recoverToIdle()` MISO check removed (R4-F5); expiries checked (R4-F11); `pinfloat(mosi)` before the write-burst MOSI rebuilds at 23805–23807 and 24282–24284 (R4-F12). **Rows:** R4-F11 (two-stage) | error_injection |
| S5 | `endCard()` with the one judging rule (§2.3.1), the last-sector tolerances and `PH_WRITE_MULTI`'s CMD12 after `$FD` (B5); `drainWriteBlock(badCrc)` with the corrected CRC computed above the expiry test (W2, W6); exact stop judging (R2-F5, R3-F3, with the write-stop hook extension); short captures checked (R2-F11, which needs the judging rule); all 14 `recoverToIdle()` calls and every other failure site of §3 R2/R3 moved to `endCard()` (R4-F2): R2-F4, F7, F8, F9, F10, F12, F13; R3-F1, F2, F5, F8, F9, F11; R4-F6. Hooks `setTestForceStopUnconfirmed`, `getTestLastDrain`; path ids `TPC_DRAIN`, `TPC_END_CARD`, `TPC_LAST_SECTOR_*`. **Here UNCONFIRMED is set but nothing recovers yet**: the staged `catchAll()` lowers it. **Rows:** each named, those with recovery two-stage; the B5 row | multiblock #28 and #29 (temporary: the read returns its stop's failure, `TPC_STAGED` +1 with reason `CSRN_STOP_UNCONFIRMED`), error_injection, raw_sector (R2-F13), test_hooks |
| S6 | The `initCard()` split (refactor, no behaviour change), then R1-F2 (= R4-F9), F3, F4, F7 (the init drain after the CMD12, `TPC_INIT_DRAIN`), F9 (two-stage), F12, F14 with the one CMD55 convention in `sendAppCmdPrefix()` (R4-F10: its bare `pinh(cs)` removed), **R1-F13 (`crc_mode_known`; its `stop()` half is H4's row in S9)** and R5-A4, `initCard()`'s full-success rule with `init_raised` and the CMD0 outcomes (§1.2); hook extensions for ACMD41 and CMD59. **Rows:** those named | identify, mount |
| S7 | `recoverCard()` with the saved speed and HS state (C6, `was_hs`, R4's default-speed clock), R6's default-speed continuation (no `initCard()`, no `settleDefaultSpeed()`, `last_recovery_hs`), the proof buffer and the forced miss (W1, item 38), `proof_crc`, R0's `handback_active` check, `end_depth`; the high-speed restore at R6 written, its fate decided at S8 (OPEN-5); hook `setTestForceReinitFail` (no caller yet, so its test lands in S8) | none |
| S8 | The `*Once` renames and wrappers with their entry gate and the one-retry bound (§2.5.1), `recovery_spent` and the gate's own accounting (item 36), both reset only at the dispatcher's command start and the idle flush's start, `cardGate` with its placement (C20) and the mount rule (T-j), `sampleLine()`, the frame senders' entry gate (§2.5.5), **`catchAll()`'s recovery body** with its retry and its no-repeat cases (§2.5.3), the recovery budget with `episodeTick()` and the clip of recovery waits only (§2.5.4), the idle flush as a command (C19), `do_unmount()`'s no-traffic form and its `CST_READY` guard on the switch-back (§2.4), `start()` keeping the state (W13). **Both staging lowerings deleted**, and **every two-stage test converted** to its recovery form (each listed in the step's record); seed `wedge-not-cleared-by-sector-read` re-targeted to R9 (§5.3). Hooks `setTestLeaveUnconfirmed`, `setTestForceStreamerStall` given a count, path ids `TPC_RECOVER_CARD`, `TPC_CATCH_ALL`. **Re-measure (S0b's three figures); the stack decides OPEN-5** (C3). **Rows:** R5-A2, R5-A3, §2.5.1 bound, §2.5.3 catch-all (dispatcher and idle flush), §2.5.4, §2.5.5, item 36, §2.4 R6 (HS build) | recovery (new group, #1–#14), multiblock #28/#29 final, every suite holding a two-stage test, idle_worker, mount, mount_interaction (C15), speed (HS build), test_hooks (`setTestForceReinitFail`, `setTestLeaveUnconfirmed`) |
| S9 | The hand-back (§2.7: `handback_active`, the catch-all before it, H2 on H1's `$FF`, the reselect W10, the explicit end C8, the ceiling ruling item 11, the state and `hand_back_status` published after H7), `do_set_cmd_crc()` judged exactly (R4-F3), `stop()` returning the unmount's status if it failed and otherwise the hand-back status (OPEN-4 (b), ruled), `stop()`'s doc with the pin-float text (item 37); the `stop()` callers of §5.3; the `release-*` seed re-targets; the hand-back CMD0 hook extension. **Rows:** R4-F1/H2, H-steps under `handback_active`, §2.5.3 catch-all (`CMD_STOP`), H3, H4, H4/R1-F13, H5, R4-F3 | lifecycle, crc_validation (R4-F3), and every suite's closing unmount/stop test; the four UTILS programs and the demo shell (§5.3) |
| S10 | The utilities and the test names: the `E_CARD_WEDGED` readers of §5.3 (`isp_format_utility.spin2`, one label, item 30; `isp_fsck_utility.spin2`), the suites' `E_CARD_WEDGED` names read as the new name (same value), `DOCs/Utils/SD-FORMAT-UTILITY-THEORY.md` | raw_sector, crc_validation, multiblock, filemap, the two UTILS objects |
| S11 | The remaining rows of §3, none of which an earlier step made: R1-F5, F6 (= R4-F7), F8, F10, F11; R2-F1, F2 (`TPC_VERIFY_CMD13`), F3, F6, F14, F15; R3-F6, F7, F10; R4-F8; R5-A5, A6, A8–A12; each with its §7.4 test and any hook extension it needs. Each needs only S1–S10 (the endCard phases of S5, the catch-all of S8) | per row (§7.4) |
| S12 | `probeCardIdle()` and `CMD_TEST_PROBE_IDLE = 56`; `utils.declareCardProbe()`, `expectCardProbe()` and the end-of-suite score (§7.3); the `probe` rule and fixtures in `check_declared_counts.py`; the `lib_verdict.sh` rule and its `check_runner_verdicts.sh` vectors; every suite's registration; the recorder windows (C9); the README template and table note | every driver suite (one registration line each), multiblock (recorder) |
| S13 | Checkers C1–C5 and their seeded-miss self-tests, joined to `BUILD_COMMAND` and `SELF_TESTS` (§6) | none |
| S14 | The I7 document set (§5.2). Source comments move with their code in S1–S11. **The close:** S0b's three figures re-measured and the S0 throughput compared | none |

### Risks

- **Hub size.** 2–4 KB of code is an estimate, plus the 516-byte proof buffer. If the default build loses its headroom,
  the getters move behind HEALTH first (OPEN-12 (b)), and `drainWriteBlock()` and `endCard()` are written as one
  table-driven PRI. Measured at every step.
- **The DEBUG cap.** Removed DEBUG lines (above) should cover the added channel-gated lines. `check_debug_cap.sh` runs
  at every step.
- **The stack.** The recovery chain at write depth is the aa86d838 failure. Measured at S8, when its caller exists. The
  fallback is the high-speed restore deferred to the end of the worker command (OPEN-5 (b)), and `STACK_SIZE` raised only
  on a measured need.
- **Happy-path timing must not get slower except where required.** The required costs: one CMD13 preselect byte; one
  `BUSY_DONE_RUN` byte per busy wait, and the shape test per busy byte; a `card_state` compare and one call frame per
  sector call (the wrapper) and per frame sender (the entry gate); about 10 ms per mount for the init drain (OPEN-10);
  and one `pinfloat(mosi)` after each write burst (R4-F12), outside the burst. The write CRC computation moves above the
  expiry test but is computed once, as now. Nothing inside a read or write burst changes: the streamer and smart pins are
  untouched, and so is the four burst sites' other-pin clear and rebuild. S0 and the close (S14) compare
  `SD_RT_speed_tests` figures.
- **A longer worker hold.** With a 2 s ceiling a dying card holds the worker for up to the §2.5.4 worst case, where
  today one wait is 1 s. Other cogs' calls queue behind it. This is documented (§5.2) and settled by consequence (audit
  137–141).
- **The busy byte rule** (§2.1) ends a write's busy wait on a byte that is neither busy nor `$FF`, where today it waits.
  A card whose busy line is noisy would now be recovered rather than waited for. The bench's catalog runs at S2 show
  whether any card does this (`over_mark` and the stream verdict are both counted).
- **The CMD13 stream rule** (§2.2.1) allows exactly one residual byte, as B14 and D11 measured. A card that sends two
  before every CMD13 reply would be recovered at every status check. The `RF_OFF_GRID` record and the recovery counts
  show it on the bench's catalog runs at S3, before the rule is relied on.
- **Forged hooks over a healthy card.** Every forged failure now ends in a real recovery on a healthy card. Each test
  must expect the recovery count it causes, or the closing probe (§7.3) and its own counts fail it.
- **The proof read on a card that wraps addresses or is swapped.** The sector 0 compare catches a swapped card. A
  CID compare (OPEN-16) would also catch a swapped card with an identical MBR.

---

## 9. Decisions (formerly the OPEN items, and the round-1 rulings)

**OPEN-1 is resolved:** the R4 pass table is in the audit, and §3, §5 and §6 are reconciled against it.

**OPEN-2 to OPEN-17 were RULED by the arbiter on 2026-12-08.** Each took the recommendation this document gave. *These
rulings are for Stephen's review and may be changed before implementation.* Where the text above still says "OPEN-n",
read it as the ruling recorded here.

| # | item | options considered | ruling (arbiter, 2026-12-08; for Stephen's review, may be changed before implementation) |
|---|---|---|---|
| OPEN-1 | The R4 pass results were missing from the audit | (a) the R4 return supplied and §3 reconciled; (b) accept a reconstruction | **RESOLVED**: (a). The R4 table is in the audit; R4-F12 has its change |
| OPEN-2 | The new code's value | (a) -11 with `E_CARD_WEDGED` as its alias; (b) -12, with -11 reserved | **RULED (a)**: `E_CARD_NEEDS_POWER_CYCLE = -11`, `E_CARD_WEDGED = E_CARD_NEEDS_POWER_CYCLE` |
| OPEN-3 | `E_CARD_BUSY` after the rework | (a) keep the constant, never returned, documented; (b) return it for a busy past the mark | **RULED (a)** |
| OPEN-4 | `stop()`'s return | (a) the unmount's status as today, the hand-back through `lastHandBackStatus()` only; (b) the unmount's status if it failed, else the hand-back status | **RULED (b)**: a SUCCESS from `stop()` means the card was handed back idle (I6). Every suite's closing test changes in S9 |
| OPEN-5 | The high-speed restore inside recovery | (a) at R6, if the stack measures fit; (b) deferred to the end of the worker command (aa86d838's `reselectHighSpeed` pattern), with the retry at default speed | **RULED (a) if the stack fits, else (b)**, decided by the stack measurement, now at S8 (round 1, C3) |
| OPEN-6 | The proof sector | (a) sector 0; (b) the volume boot sector; (c) the last sector read | **RULED (a)** |
| OPEN-7 | The proof with no CRC reference (`CW_NO_DATA_CRC`, no `proof_crc`) | (a) accept a SUCCESS read, counted `proof_unverified`; (b) fail the proof | **RULED (a)** |
| OPEN-8 | The scratch cache after the proof | (a) drop its tag; (b) re-read its sector | **RULED (a); MOOT since round 1**: the proof has its own buffer (item 38), so no cache is borrowed |
| OPEN-9 | `BUSY_DONE_RUN` | 1 (today), 2, or more | **RULED 2**; round 1 (W5): the run ends a held-low busy only and proves no stop |
| OPEN-10 | The init drain (R1-F7) | (a) add it, about 10 ms per mount; (b) leave it and document the gap | **RULED (a)**; round 1 (C1 = W4): after the init's CMD12, never before it, and advisory |
| OPEN-11 | Every `do_unmount()` step's code | (a) a getter for the step codes; (b) the first failing code only, as now | **RULED (b)**, unless a test needs (a) |
| OPEN-12 | The tier of the new getters | (a) every build; (b) HEALTH only | **RULED (a)**; (b) stays the hub-size fallback |
| OPEN-13 | The form of the setting | (a) one ms ceiling for the busy classes; (b) a multiplier on every class's spec maximum | **RULED (a)**: `setBusyCeiling(ms)`, default 2,000, range 2,000–60,000 |
| OPEN-14 | The gate slot for C1–C5 | `BUILD_COMMAND` or `STYLE_GATE_COMMAND` | **RULED `BUILD_COMMAND`**; round 1 (C16): appended to the explicit list, self-tests to `SELF_TESTS` (neither globs) |
| OPEN-15 | The end-of-test state assertion | (a) framework probe; (b) per test | **RULED (a)**; round 1: the probe is a wire check (C4) and is scored once per suite (item 22, below) |
| OPEN-16 | A CID compare in the proof | (a) add a CMD10 read and compare with the mount's CID; (b) sector 0 only | **RULED (b)** for the first build; (a) may be added after |
| OPEN-17 | `drainWriteBlock()` on a card with data CRC off | (a) as specified, with the retry rewriting the block; (b) re-initialise straight away on such cards (CMD0 terminates programming, 7.2.4) | **RULED (a)** |

**Round-1 rulings** (arbiter 2026-12-08, for Stephen's review):

| item | question | ruling (arbiter 2026-12-08, for Stephen's review) | where |
|---|---|---|---|
| 11 (W10) | H3 at its ceiling: send CMD0 or not | **Keep today's rule**: CMD0 is sent anyway at the hand-back after the busy ceiling, since handing back a card still programming is worse for whatever boots next. The abandoned write is recorded: `hand_back_status` = `E_CARD_NEEDS_POWER_CYCLE`, reason `CSRN_HANDBACK_RESET`. The next `start()` keeps the state; the next `mount()`/`initCardOnly()` runs the full init with no sample (T-j) | §2.7, §1.4 |
| 20 (C3) | The five `E_CARD_BUSY` test expectations | **Changed in the same step that changes the return**: S2 | §4.1, §7.2, §8 |
| 22 (C5) | How the end-of-test check is declared | **One separate scored check per suite**, declared once (`declareCardProbe`), outside every per-test count; `check_declared_counts.py` gains the `probe` rule; the README table and totals do not move | §7.3 |
| 36 (C23) | Does a gate recovery spend the call's one recovery | **No.** A call has at most two recoveries (the gate's and its own), both counted; a second need for its own goes to NEEDS_POWER_CYCLE | §1.4, §2.4, §2.5 |
| 37 (C24) | The pins floating after `stop()` | **Documented, no code change**: a stopped cog releases its pins, so CS cannot stay driven; `stop()`'s doc states what the card sees and why the end-the-card step before it matters on the P2 Edge | §2.7, §5.1 |
| 38 (C25/W15) | The scratch-cache cleanliness claim | **Not provable per caller** (counterexample in §2.4.2), so the proof read uses a dedicated 512-byte buffer; hub cost 516 bytes | §2.4.2, §4.3 |

**Choices this document made while folding round 1, for the arbiter and Stephen** (each follows from an audit item but
picks a form the item did not fix):

| choice | from | what was chosen | why, and the alternative |
|---|---|---|---|
| A mount in NEEDS_POWER_CYCLE takes no line sample | W13 (item 14) | the full `initCard()` runs instead (T-j) | A card just powered reads `$00` selected before CMD0 (21374–21377), so a sampled mount would refuse the card the user has just power-cycled, for the life of the loaded program. The alternative, a sample at mount, makes the code's own remedy unreachable |
| H1 sends nothing; H3 sends CMD0 | items 11 and 35 | the asymmetry of §2.7 | H1's card was condemned earlier in the session and is still held; H3 is the hand-back's first ceiling. The alternative is CMD0 at H1 too, by the item-11 reasoning; that would contradict the audit's stage 3 |
| The recovery budget is per failure episode, armed at the first end, gate or recovery | W7 (item 17) | `2 × busy_ceiling_ms + 12 s`, shared by every end and recovery of the command | A budget from the command's start would count healthy transfer time: a long unmount or a large raw read would exhaust it with nothing wrong. The fixed 12 s is one recovery's own waits |
| The busy wait ends on a byte that is neither busy nor `$FF` | W8, C7 | a stream verdict (UNCONFIRMED) | Today such a byte counts as busy, so a streaming card holds the wait to its ceiling. Risk noted (§8) |
| Two temporary lowerings in S2–S7 | C3 (item 20) | the staging rule of §8, deleted at S8 | Without them a raised state would persist through every later test before the gate exists. The alternative is to merge S2–S8 into one step |
| The catch-all retries the diagnostics too | C12 (item 26) | every unwrapped command is retried once; only init and the test probe are not (round 2 adds three no-repeat cases, below) | init is itself the recovery; the probe must report its first observation |

**Round-2 rulings** (arbiter 2026-12-08, for Stephen's review; `DRIVER-BUS-REWORK-SPEC-AUDIT-2.md`):

| item | question | ruling | where |
|---|---|---|---|
| 1 | `GETMS()` in the budget and the hold hook | none anywhere; lower-long clock spans under one wrap, and whole-millisecond counts beyond (the budget, to 132 s) | top of document; §2.1, §2.1.1, §2.5.4, §7.1 |
| 2 | R6's fallback called `settleDefaultSpeed()`, which can call `initCard()` | R6 never calls either; recovery continues at default speed, `hs_lost_count++`, the reason recorded, the proof at default speed; `do_unmount()`'s `settleDefaultSpeed()` runs in no recovery and only in READY | §2.4 R6 and the note after the table; §1.3; §4.2 |
| 3 | What the budget clips, and its scope | only recovery waits (inside `endCard`/`recoverCard`); never a primary class wait; scoped per top-level API call or idle-flush pass, reset at the dispatcher's command start and the flush's start | §1.4; §2.1; §2.5.4 |
| 4 | One residual byte before an R1 | normal (B14/D11); a stream is more than one non-`$FF` byte, or a bit-7-clear byte during the frame; CMD13 returns `-2, 0` | §2.2.1; §1.2; §3 R4-F4; §7.4 |
| 5 | The hand-back's authority | `handback_active`: bypasses the entry gate, calls no wrapper, starts no recovery; the state and `hand_back_status` published after H7 | §2.5.5; §2.7; §2.4 R0; §6 C2 (d) |
| 6 | Commands that miss the finalisation | `catchAll()` called explicitly at the end of `do_idle_flush()` and in `CMD_STOP` before the hand-back; UNMOUNT covered by the finalisation | §2.5.3; §2.5.6; §2.7; §1.3 |
| 7 | Step order and discriminating tests | §8 reordered (two-stage rows, staging (2) from S2); reason + hook count on R1-F7, R2-F13, R2-F2 and every recovery test; the mutation rule | §7.2; §7.4; §8 |
| 8 | Unlisted callers, tests, data | listed with their steps | §5.3 |
| 9 | Smaller items | `init_raised` defined and the CMD0 outcomes stated; one CMD55 convention; the drain's response form tested; one retry per wrapper call; S0b; no end on `$FD` alone; seeded-miss self-tests | §1.2; §3 R1-F14, R4-F10; §7.1, §7.4; §2.5.1; §4.3, §8; §2.3.1–2; §6 |

**Choices this document made while folding round 2, for the arbiter and Stephen:**

| choice | from | what was chosen | why, and the alternative |
|---|---|---|---|
| The catch-all recovers but does not repeat UNMOUNT, `CMD_STOP`'s final unmount, or the idle flush | item 6, with C12 | recovered, not repeated (§2.5.3) | By the catch-all an unmount has released the volume, so a repeat is a different operation; the flush repeats at the next idle period. The alternative, re-running the unwrapped step alone (the switch-back), needs a second entry point into `do_unmount()` |
| "More than one non-`$FF` byte" counted across `$FF` bytes | item 4 | a second bit-7-set byte anywhere in the one R1 window | The ruling says "a run"; a run broken by `$FF` (data holds `$FF`) is still a card sending. The alternative, two consecutive bytes, would pass a stream whose second byte is preceded by `$FF` |
| One path-count getter, `getTestPathCount(pathId)` | item 7 | one test-hook array, ids per path | The ruling asks for a hook count per new path; one getter serves them all. The alternative is one getter per path |
| A forge for the catch-all, `setTestLeaveUnconfirmed(cmdCode)` | item 6, with item 7 | a test hook that leaves UNCONFIRMED at a command's end | Every wrapped path settles inside its wrapper, so nothing reaches the catch-all on a healthy card; without a forge its three sites have no discriminating test |
| `setTestHoldLine(ms)` clamped to 10 s and disarmed at its first expiry | item 1 | a clock span, under one wrap | Its tests hold for seconds; a millisecond count would need the worker to tick while idle between calls. The alternative is a hook-build idle tick |
| H2 runs only when H1 read `$FF` | item 6 | UNCONFIRMED cannot reach the hand-back once the catch-all runs first | a READY card's last end was confirmed. The UNCONFIRMED condition stays as a defensive branch |
| `saved_hs` is FALSE when the command has set MODE_NONE | items 2 and 6 | a catch-all recovery after an unmount restores no high speed | the unmount's purpose is a card left in default speed |
| The demo shell gains a `stop()` check | item 8 | each `sd.stop()` in `SD_demo_shell.spin2` checks its return | the audit says each caller treats non-`SUCCESS` as a failure; the demo discards it (read here). A demo is the worked example users copy |

---

## 10. Audit round 1 disposition

Every item of `DOCs/Plans/DRIVER-BUS-REWORK-SPEC-AUDIT-1.md`, and where it was folded.

| item | finding | folded into |
|---|---|---|
| 1 | W1 proof read can be a cache hit | §2.4 R8 (forced miss), §2.4.2 |
| 2 | W2 wrong CRC can be a token; `$FFFF` on expiry | §2.3 `drainWriteBlock` step 1; §3 R3-F1, R3-F2, R4-F6 |
| 3 | W3 legal last-sector replies judged as failures | §2.3.1 (one rule, tolerances, `op_first_sector`/`op_count`); §3 R2-F5, R2-F13; §2.5.1 |
| 4 | W12 `$0D` and the CMD13 cause bits | §2.3.1; §2.3.2 `PH_WRITE_REFUSED`; §3 R3-F5 |
| 5 | C1 = W4 no wait or drain before init's CMD12 | §2.1.1 (init's busy check); §3 R1-F7; §9 OPEN-10 |
| 6 | C7 `PH_UNKNOWN` must assume a stream first | §2.3.2 `PH_UNKNOWN`, `PH_READ_STREAM`; `waitIfHeld()` in §2.1 |
| 7 | W5 a `$FF` run proves nothing about a stream | §2.1 (stated); §2.3.1; §2.6; §3 R2-F2, R3-F4; §9 OPEN-9 |
| 8 | C13 = W8 keep the release-shape rule | §2.1 byte rule; §2.2; §3 R1-F1 |
| 9 | C6 R4 restores 400 kHz | §2.4 R2 (save) and R4 (restore) |
| 10 | W6 drain stops at the first expiry | §2.3 `drainWriteBlock` step 2 (`sp_poll_ff`) |
| 11 | W10 reselect CS before H3; H3 at its limit | §2.7 H3 and the ruling; T-l; §9 round-1 table |
| 12 | W11 no recursion | §2.3 (no recursion); §1.2; §3 R2-F3, R4-F4, R4-F8 |
| 13 | W14 the state is a lattice | §1.1 (`raiseState`, two lowering writers, CS on raise); T-c2; §6 C4 |
| 14 | W13 history survives `start()`; READY at mid-init | §1.2 (`start()`, `initCard()` full success, `init_raised`); T-k, T-j; §1.4 note |
| 15 | W9 = C2 entry gates; UNMOUNT in NEEDS_POWER_CYCLE | §2.5.1 pseudo-code; §2.5.2 UNMOUNT; §2.5.5 |
| 16 | C8 explicit CS raise after the hand-back busy | §2.7 H3; §3 R4-F10 and the bare `pinh(cs)` list |
| 17 | W7 one deadline per command; worst case | §2.5.4; T-m; `CSRN_EPISODE_DEADLINE`; §9 choices |
| 18 | W15 define `last_calc_crc` | §2.4 R8 and the note after the step table; §2.4.1 |
| 19 | W clock spans overflow past 12.6 s | §2.1.1 counter safety; §8 S2 |
| 20 | C3 step order | §8 (S1 code, S2 tests, hooks before tests, stack at S8, R1-F13 in S6, fold whole in S2, staging rule); §9 round-1 table |
| 21 | C4 I8 check must not read the driver's belief | §7.1 `probeCardIdle()`; §7.3 |
| 22 | C5 framework probe and declared counts | §7.3 (ruled form); §9 round-1 table |
| 23 | C9 the recorder API | §7.2 multiblock (arm/trigger/finish/dump per window) |
| 24 | C10 every change names its test | §7.4 |
| 25 | C11 where `getTestFramesSent()` increments | §2.5.5 (`frameStart()`); §7.1; §6 C2 (c) |
| 26 | C12 unwrapped commands retried once | §2.5.3 |
| 27 | C14 expose every count; keep the last recovery's reason | §4.2 (`getRecoveryDetail`, `getLastRecovery`, `getLastWaitMs`, `hs_lost_count`) |
| 28 | C15 raw-upgrade test needs a forced recovery failure | §7.2 mount tests; §7.4 R5-A3; §3 R5-A3 |
| 29 | C16 the checkers | §6 (C2 (b)/(c), C4 CS-high rule, C5 variables and `fs_worker`, gate joining corrected) |
| 30 | C17 `E_CARD_WEDGED` in the utilities | §4.1 (no duplicate label); §5.2 utility rows; §8 S10 |
| 31 | C18 6515–6517; the `card_wedged` writers | §5.1 (`setHighSpeedNegotiation`, DAT writers); §1.5 |
| 32 | C19 idle flush | §2.5.6; §3 R5-A2; §7.2 idle_worker |
| 33 | C20 gate placement; no recovery in MODE_NONE | §2.5.2 placement; §2.4 precondition (`card_identified`). Narrowed in round 2: the gate never recovers in a command that starts in MODE_NONE, but the catch-all after an unmount does (§2.5.2, §11) |
| 34 | C21 `setBusyCeiling`'s code; `clearWaitRecords()` on the worker | §4.2 (codes 54 and 55, mode and gate treatment) |
| 35 | C22 "stop() sends nothing" against H1's sample | §2.6 (a sample is not traffic); §2.7 H1. **The audit document's own wording is not edited here** (this document only) |
| 36 | C23 gate recovery and the call's one recovery | §1.4; §2.4 (`bGate`); §2.5.1; §7.2 recovery #7; §9 round-1 table |
| 37 | C24 pins floating onto the boot flash lines | §2.7 (the pins after `stop()`); §5.1 `stop()`; §3 R5-A1; §9 round-1 table |
| 38 | C25 / W15 scratch-cache cleanliness | §2.4.2 (counterexample, dedicated buffer); §4.3 hub; §9 OPEN-8 moot and round-1 table |

---

## 11. Audit round 2 disposition

Every item of `DOCs/Plans/DRIVER-BUS-REWORK-SPEC-AUDIT-2.md`, each folded as the arbiter ruled (2026-12-08, for
Stephen's review), and where. Line numbers are at `e26f37f8`.

| item | ruling, in short | folded into |
|---|---|---|
| 1 | No `GETMS()`/`GETSEC()`; every deadline a `GETCT()` clock span with `+>=`, or whole milliseconds counted from the lower long beyond one wrap; stated for the budget | the ⛔ block at the top (the two forms; the checker's two location exceptions, `ct64`/`tbRead` and `CMD_TEST_LONG_SCAN`, and no third added); §2.1 (every busy class on the millisecond count); §2.1.1 counter safety (`initBusyWait()` and `judgePreselect()` spans replaced; the hook window at 22076 re-capped at 10 s; the clock spans that stay, each ≤ 5 s); §2.5.4 (the budget, up to 132 s, a millisecond count advanced by `episodeTick()`); §7.1 `setTestHoldLine()` (a span clamped to 10 s, disarmed at first expiry); §8 S2; §5.3 (the active seed `busy-ceiling-on-getms` re-targeted) |
| 2 | R6 never calls `initCard()` or `settleDefaultSpeed()`; continue at default speed, `hs_lost_count++`, reason recorded, proof decides; `do_unmount()`'s `settleDefaultSpeed()` in no recovery and only in READY | §2.4 opening, R2 (`was_hs`, `saved_hs`), R4 (`setOptimalSpeed()` when `was_hs`), R6, and the note after the table; §1.3 `do_unmount()` row; §3 R1-F11, R5-A2, R5-A12; §4.2 (`getLastRecovery()`'s `hsStatus`, `last_recovery_hs`, `HS_RESTORE_NOT_RUN`); §7.4 R6 row; §8 S7, S8 |
| 3 | The budget clips only recovery waits; never a primary class wait; scoped per top-level API call or idle-flush pass, reset at the dispatcher's command start and the flush's start | §1.4 (recoveries per call); §2.1 (the clip, `end_depth > 0`); §2.3 (`episodeTick()` with `end_depth`); §2.5.4; §2.5.6; §3 R5-A2; §8 S8 |
| 4 | One residual bit-7-set byte before an R1 is normal; a stream is more than one non-`$FF` byte, or a bit-7-clear byte where no R1 can be; `sendCmd13Transaction()`'s two-value return; `do_debug_raw_command()` and `debugRawCommand`'s doc | §2.2.1 (new: the rule, `CMD13_R1_STREAM = -2` with `status = 0`, the three `== -1` callers to `r1 < 0`, the raw command and its doc); §1.2 `sendCmd13Transaction` row; §3 R4-F4, R4-F8; §5.1; §7.1 `setTestForceR1LeadRun` (count 1 normal, 2 a stream); §7.4 (the B14 row, the R4-F4 stream row; R1-F6 no longer forged with one lead byte); §8 S3; Risks (the CMD13 stream rule) |
| 5 | The hand-back runs under `handback_active`: bypasses the entry gate, calls no wrapper, starts no recovery; state and `hand_back_status` published after the last H-step | §2.7 (the rules under the flag; H0/H1 statuses now "owed" and published after H7; H5 no longer sets `reinit_active`); §2.4 R0; §2.5.5 (the entry gate's condition; `inNpc` counts only with both flags clear); §6 C2 (d); §7.1 `getTestFramesSent()`; §7.4 "H-steps under `handback_active`"; §8 S1, S9 |
| 6 | The catch-all is called explicitly at the end of `do_idle_flush()` and in `CMD_STOP` before the hand-back; UNMOUNT is covered | §2.5.3 (three call sites; the no-repeat cases); §2.5.6; §2.7 (the catch-all before the hand-back; H2 only on H1's `$FF`); §1.3; §2.5.2 (the MODE_NONE text reconciled); §6 C2 (a), (d); §7.1 `setTestLeaveUnconfirmed()`; §7.2 recovery #13, lifecycle, idle_worker; §7.4; §8 S2 (staged body), S8, S9 |
| 7 | §8 reordered so tests depend only on earlier steps; R1-F7, R2-F13, R2-F2 and every recovery test assert the reason and a hook count; the mutation rule | §8 (the ordering rules, the mutation rule, staging lowering (2) from S2, the steps re-assigned); §7.1 `getTestPathCount()` and its `TPC_*` ids; §7.2 (the reason-and-count rule); §7.4 (two-stage rows; the R1-F7, R2-F13, R2-F2 rows; the hook-extension note) |
| 8 | Unlisted callers, tests and documents, each with its step | §5.3 (new table: the five `stop()` callers, the `E_CARD_WEDGED` readers, `getWriteTimeout()` and the register test, the six `card_wedged` seeds, the active seeds, the declared counts); §4.1; §4.2; §5.1; §8 S2, S9, S10 |
| 9 | `init_raised` defined and the first-CMD0 outcomes stated; one CMD55 convention; the drain's response form tested; the retry bound; S0b; no end on `$FD` alone; seeded-miss self-tests | §1.2 (`init_raised`; the CMD0 outcomes, the `$00` path ending as today); §2.1.1; §3 R1-F14, R4-F10 and the bare-`pinh` list (27315 removed); §5.1; §7.1 `getTestLastDrain()`, §7.2 recovery #4, §7.4 R3-F1, R4-F6 (form `xxx0sss1`); §2.5.1 (one retry per wrapper call, so at most one per recovery: two attempts, one own recovery); §7.2 recovery #14; §4.3 and §8 S0b (measured before growth, re-measured at S8, which adds `recoverCard()`'s callers, and at S14); §2.3.1 (a) and §2.3.2 `PH_WRITE_MULTI` (CMD12 after `$FD`, B5); §7.4 B5 row; §6 (seeded-miss self-tests in `SELF_TESTS`) |

**Not folded:** none. Every item is folded as ruled. Three places where the fold had to read the ruling against the
tree are stated here rather than decided silently:
- **Item 9, the first CMD0's `$00` path.** The ruling says it ends "then E_NO_CARD or the existing wedge relabel". A
  `$00` is an R1 that arrived, so `got_response` is TRUE (21415–21416) and `E_NO_CARD` cannot be returned on that path;
  it ends in `E_BAD_RESPONSE` or the relabel (21487). `E_NO_CARD` or its relabel (21480) is the no-response path. §1.2
  states both, and the `$00` path raises nothing, as today.
- **Item 8, the demo shell.** The ruling says each `stop()` caller treats a non-`SUCCESS` stop as a failure.
  `SD_demo_shell.spin2` discards the return at all five calls (399, 1191, 1215, 1260, 1388). §5.3 has it check the
  return and print the message, which goes past the ruling's wording (§9 round-2 choices).
- **Item 9, the self-test model.** The ruling cites `check_worker_deadlines.sh` 51–70. Those lines are the scan; the
  `--self-test` block it should copy is 74–93 (§6).

**Found while folding (facts read from the tree):**
- `tools/check_worker_deadlines.sh` is in neither `BUILD_COMMAND` nor `SELF_TESTS`, and no script under `tools/` globs
  `check_*.sh`, although its header (line 14) says the crossing gate globs and runs it. Item 1's rule leans on that
  check. Where it runs is a question for the arbiter (§6); this document adds it to no gate.
- Three active seed mutations target text the rework rewrites: `busy-ceiling-on-getms` (`waitBusyComplete()`'s loop),
  `release-sends-no-clocks` and `release-leaves-pins-configured` (`do_release_card()`). `seed_fault.py --check` would
  catch them late; §5.3 re-targets them in S2 and S9. The six `card_wedged` entries sit in `uncovered`, which `--check`
  does not read, so nothing would have flagged them.
- The driver keeps one `GETMS()` use of its own, the hook-only `CMD_TEST_LONG_SCAN` arm (11573–11578), which the
  checker allows by location. It is no card deadline and the rework leaves it alone.

**Contradictions found by the closing read, and fixed:**
1. R4 restored the default-speed host clock while R6 needed the high-speed target. Fixed with `was_hs` and
   `setOptimalSpeed()` at R4 when `was_hs` (§2.4).
2. Staging lowering (2) began at S5, but UNCONFIRMED can be raised from S2 (`waitBusyLine()`'s stream verdict). It now
   begins at S2 as the staged `catchAll()` body (§8).
3. S5 claimed every failure site of §3 while S11 re-listed R2-F7–F10, F12, R3-F5, F8 and F11. Re-assigned: S5 owns
   them, and S11 lists only rows no earlier step makes (§8).
4. R3-F4 sat in both S2 and S11. It stays in S2.
5. R2-F11 sat in S4 but needs S5's judging rule. It moved to S5.
6. R1-F13's test asserted H4, a S9 behaviour, inside S6. The row is split: S6 asserts the unknown mode, S9's H4 row
   asserts the CMD59(0) (§7.4).
7. Hook extensions were deferred to S11, after the steps whose rows need them. Each now lands with its row (§7.4 note,
   §8).
8. "No `recoverCard()` in MODE_NONE" contradicted the catch-all after an unmount. Reconciled: the gate never recovers
   in a command that starts in MODE_NONE; the catch-all after an unmount does (§2.5.2; §10 item 33 narrowed).
9. §4.3 called the stack checker a STACK_REPORT run. Corrected: `check_stack_budget.sh` is static, with a STACK_REPORT
   watermark from the bench.
10. H2's UNCONFIRMED branch became unreachable once the catch-all runs before the hand-back, and so did the old T-l and
    the lifecycle test built on it. H2 now runs on H1's `$FF`; T-l and the lifecycle test use a raw session (§1.4,
    §2.7, §7.2).
11. Single-lead-byte forges (R1-F6) became invalid once one residual byte is normal. Re-forged with
    `debugForceCMD13Response(-1, 0, n)` (§7.4).
12. The budget clipped primary waits, against §2.5.4's own scope. Now it clips only recovery waits (§2.1).
13. `init_raised` was set only while `reinit_active`, so a raise in an init run in NEEDS_POWER_CYCLE could be missed.
    `raiseState()` now sets it on every call (§1.2).
14. H5 set `reinit_active`. Replaced by `handback_active`; `reinit_active` is set only by `initCard()` and
    `recoverCard()` (§2.5.5, §2.7).
15. The precondition said it "never fires in normal use". Re-worded: it fires only after a failed init (§2.4).
16. An init that passed every step with `init_raised` set would have ended UNCONFIRMED, against S1. It now raises
    NEEDS_POWER_CYCLE and returns `E_CARD_NEEDS_POWER_CYCLE` (§1.2).
17. The episode tick's longest gap was stated as a millisecond, which is wrong for clock-span waits. Corrected: the
    longest gap is one clock-span wait, at most 5 s (§2.5.4).
18. The `$00` first-CMD0 path raised NEEDS_POWER_CYCLE at the busy limit, against item 9's "ends as today" and §2.1.1's
    "raises nothing". It now ends as today; T-c excepts init's busy check (§1.2, §1.4, §2.1.1).
19. The top block said "no `GETMS()` anywhere in the driver" while naming the checker's exception. It now says no
    deadline, wait or budget this design adds or touches uses them, and names both location exceptions.
20. The H0/H1 rows wrote `hand_back_status` directly, against item 5's "published after H7". They now record the status
    owed; H1's refusal goes straight to H7. `sampleLine()` is added to the calls the H-steps may make (§2.7).
21. R1-F11 said the catch-all settles a contradicted switch-back, but `settleDefaultSpeed()`'s own whole-init fallback
    is the settler where it is the caller. Both are now named (§3).
22. R4-F10 said twice that the `cmd()` comment and the theory doc are rewritten. Deduplicated (§3).
23. R5-A2 said the idle flush in NEEDS_POWER_CYCLE "disarms" and omitted the budget reset and the explicit catch-all;
    R5-A12 promised the switch-back without the READY guard. Both aligned with §2.4 and §2.5.6 (§3).
24. `getTestFramesSent()`'s `inNpc` excluded only a re-init, so the hand-back's legitimate frames in NEEDS_POWER_CYCLE
    would have counted. It now excludes both flags (§7.1).
25. R4-F3's test row (crc_validation) was in no step. It lands in S9 with the hand-back (§8).
26. §5.1 missed comments that name the replaced preselect or the old CMD55 split or the `CMD_STOP` arm's flow (21328,
    21771, 11382–11385, 26530–26534, 27325–27326). Added.

Left running: none (this document only; nothing built, run or started).

## 12. S0b baseline (measured by the arbiter at HEAD `e26f37f8`, 2026-12-08, before any rework edit)

- **DEBUG data (`check_debug_cap.sh`):** PASS, with thin margins against 12,000. The default vehicle is 10,772 (1,228
  free). The tightest arm is `TX_HS RECOVERY REC_FORCED_3 REC_CMD13_AFTER_REJECT REC_RESEND_CMD13
  REC_STOP_AFTER_TIMEOUT` at 11,827 (**173 free**). Any new DEBUG format string in a path those arms compile must be
  paid for.
- **Worker stack (`check_stack_budget.sh`):** budget 272 longs, peak 230 (fsck_tests) and 233 (worst suite), so 39–42
  longs of margin. The deepest chain already ends `readSector > checkCardStatus > sendCmd13Transaction > sp_read_ff`
  at depth ~200. **A `recoverCard()` reached from inside `readSector`/`writeSector` adds the init chain under that
  depth, and will not fit in 39 longs.** The worker's `STACK_LONGS` must grow, re-measured at S8. The script's overall
  result is FAIL today: its two worker calibration points await a board measurement, and one occupier stack budget is
  unresolved. That is not caused by this change; it is recorded here so that no one reads it as a regression.
- **Hub headroom (500,600 − OBJ − VAR from the current `.lst` files):** `SD_RT_fsck_tests` **880 bytes**;
  `SD_RT_fsck_guards_tests` **1,076 bytes**. Every other listing has 38 KB or more. The rework's 2–4 KB of code and the
  516-byte proof buffer will overflow both fsck suites. **Ruling (arbiter):** the growth is paid from those two suites'
  own test-side VAR or code. It is never paid by shrinking the shipped fsck utility's capacity (`BITMAP_LONGS`), and
  never by gating the driver's recovery out of any build. It is resolved at the first compile that overflows.
- **Happy-path throughput (S0):** a bench measurement; owed to the first instrument visit, recorded in RELEASE-STATUS.

## 13. The close re-measure (arbiter, 2026-12-08, after S1–S13, before any bench run)

- **DEBUG data:** PASS. Unchanged at the thin end: the tightest arm is still 11,827 (**173 free**), the same diagnostic
  arm as at S0b, and the tightest record count is 8 from the 255 limit, as at S0b. The rework added no DEBUG format
  string to any path those arms compile.
- **Worker stack:** `STACK_SIZE` grew 272 → **384** longs (static peak 346 in the deepest builds, plus 32, rounded up to
  16). Every build PASSes; the least margin is **38 longs**. The script's overall FAIL is the same two items as at S0b
  (calibration awaits the board; one occupier stack unresolved). The 384 is a static sizing; the measurement-build
  sweep on the board (the release sizing formula in the driver) is owed to the bench.
- **Hub headroom:** the two fsck suites now instantiate the format utility with `MULTI_BATCH_SIZE = 32` (half its
  shipped CMD25 batch), which halves its zero buffer: the 16 KB saved is test-side, the shipped utility is unchanged,
  and `BITMAP_LONGS` is untouched. `SD_RT_fsck_tests` **15,616 bytes** free, `SD_RT_fsck_guards_tests` **15,808**.
- **Checkers C1–C5:** all five clean on the driver, each with a seeded-miss self-test, joined to `BUILD_COMMAND` and
  `check_self_tests.sh`. C3's first run found three CMD17 sends whose R1 was thrown away (`probeDataCrc`,
  `probeSpiCeiling`, `readSectorSlow`); each now judges it exactly and ends a refused read before its token wait.
- **Test rows not written, each for a stated reason:** R1-F7's open-block variant (no hook leaves a write block open
  across `start()`); R5-A9's mark-first rule directly (the failure hooks are set aside around the FAT[1] mark;
  the existing indirect check stands); recovery row 11 clips the end's busy rather than the recovery's own busy (the
  line hold starts at the first preselect; the test fails without the shortened budget, which its control shows);
  multiblock tests 39–40 (verify-CMD13 faults) run only on a card that honours CMD23, and the table holds none.
- **Toolchain finding (not the driver):** `SD_RT_stress_tests` compiles cold and fails warm with "Invalid object image
  found for file: isp_rt_filemap.spin2", from the pnut-ts object cache reading its own cached image back. It is on the
  punch list with its reproduction; `USE_CACHE=0` builds it.
