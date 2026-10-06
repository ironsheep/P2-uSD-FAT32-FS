# Instrument Selection — brainstorm, ranked by evidence per run (2026-10-06)

**What we are chasing** (`SYMPTOM-LEDGER-2026-10-05.md`): code we wrote has a cross-cog side effect we
did not design for. Its fingerprints: the driver's mailbox and state block overwritten with FAT-like values
(R4); a command dispatched that no caller wrote, replaying the previous one (S4b, the "phantom"); a caller
woken without a worker signal (S4a); the worker cog unwinding to its base frame and stopping itself (S1);
several cogs restarted at once (S3); impossible values (S5, S14); a per-cog working directory landing in
another cog's slot (S9). Reading has excluded every computed write it can find; the offending code is not
located.

**Method (Stephen's):** brainstorm wide, state what ONE run of each would reveal, and pick the tools whose
single run yields the most evidence — ideally one that NAMES the offending code.

## The brainstorm

Perturbation: **none** = no change to any cog's code path or timing; **low** = a few hub writes at points the
cog already passes; **high** = changes timing in the windows under suspicion.

| # | technique | what ONE run reveals | perturbation | cost |
|---|---|---|---|---|
| 1 | **Watchpoint cog** — a spare cog in a tight PASM loop block-reads protected regions (mailbox + driver state block `$2988-$2AAC`, worker stack base, interpreter image `$0-$1887`) and compares with a shadow copy | **the first write into a region nobody may write**: time (CT, ~1 µs), address, old and new value. Every cog has its own guaranteed hub slot, so reading continuously takes nothing from the others | **none** to other cogs | one PASM cog, ~60 lines |
| 2 | **Per-cog flight recorder** — each cog writes (CT, cog, command/phase, sequence) into its own small ring at points it already passes | the **interleaving** in the microseconds before any trap: what every cog was executing | low (existing points only) | small |
| 3 | **Freeze on trap** — when #1 fires it copies the rings, the region, the worker's stack bottom and the mailbox into a capture block, then stops updating | a **frozen snapshot of all cogs at the instant of the write** — the context that names the code | none until it fires | small (part of #1) |
| 4 | **Trap pin + logic analyser** — #1 also raises a spare pin; the analyser captures SD CS/SCK/MOSI/MISO alongside it | **which card transaction was on the bus** when the write happened — ties R4's FAT-like values to a specific read | none | one pin; Stephen's analyser |
| 5 | **Poison the mailbox after each command** (Stephen) + trap on use | the **line** that uses a stale parameter or a stale `pb_caller`, and proof of a phantom dispatch | low | small |
| 6 | **Ownership invariants** — "only the lock holder writes `pb_*`", "the worker clears only the command it dispatched", checked at existing points | the **first violation** of the protocol's own rules, with the violating cog | low | small |
| 7 | **Caller-buffer canaries** — after each call the suite fills its buffer with a pattern and checks it before reuse | a **late write into memory a caller has left** (the replay's footprint) | none in the driver | small, test-side |
| 8 | **Whole-image block checksums** (the earlier proposal) — every block of the program image, per observer tick | that SOMETHING changed SOMEWHERE in a 5 s window | none | small; **low yield** — no address precision, no context |
| 9 | **Deterministic reproducer** — `error_injection` #20 on a Gigastone card (storm 2 of 2), or the 8GB parade from `error_injection` on | turns "sometimes" into "this run" — a TRIGGER, not an instrument; multiplies the yield of 1-7 | — | none |
| 10 | **Stress amplification** — a test-only delay at a named point (e.g. between dispatch and the late `pb_caller` read) | confirms ONE race hypothesis per arm | **high** (by design) | small per arm; needs a hypothesis first |
| 11 | **Discriminating arms** — `DEBUG_COGS = %1` everywhere; observer off; CRC off | a yes/no on one factor per arm | varies | cheap; **low yield** — binary, needs several runs |
| 12 | **Delta-debug the reproducer** — remove test steps until the fault disappears | the minimal triggering sequence | none | many runs |
| 13 | **Commit bisection** across the parade | which commit changed the failure | none | many runs; names a commit, not a mechanism |
| 14 | **Static shape inventory** (running now) | every instance of each code shape, by reading | none | no bench |
| 15 | **Debugger breakpoint on trap** — halt all cogs and read their registers through the Spin2 debugger | each cog's PC at the instant | high; interactive | not automatable in a parade |

## ⭐ Final pick — maximum findings for the least implementation (Stephen: "the maximum amount of findings in the shortest possible time")

**Reuse the observer that already exists.** `isp_rt_utilities.observeSuiteCog()` already runs on cog 0 in
EVERY suite and already reads the driver's published mailbox/phase state through the registered pointer —
it just sleeps (`waitms(POLL_MS)`, `:1007-1016`) and prints every 5 s. Convert it to sample continuously and
check read-only invariants: ~20-30 lines of Spin2 in the framework, **zero driver lines, no new cog, no PASM**,
~10 µs per pass.

| invariant (fields the driver already publishes) | a violation names |
|---|---|
| `pb_cmd ≠ CMD_NONE` while `mb_inflight_cog = -1` (the caller sets `mb_inflight_cog` before `pb_cmd`, `:6713`/`:6719`, and clears it only after the worker has cleared `pb_cmd`) | a phantom command (S4b), at the moment it appears |
| caller in flight and `pb_caller ≠ mb_inflight_cog` | the mailbox overwritten under a live command (S9, R4) |
| `mb_inflight_cog` ∉ −1..7, `mb_phase` outside its enum, `mb_atn_sent`/`mb_wakes`/`mb_phase_marks` decreasing | memory overwritten (R4, S5), to within one pass |
| `COGCHK(worker)` false | the moment the worker stops (S1), with its phase and sector |

On each invariant's FIRST violation: copy the mailbox and state block (fixed DAT addresses, read twice to
reject torn reads) into the observer's own buffer; print it on the next tick. **Coverage is the multiplier:**
the observer is in all 30 suites, so the two-card parade itself is the reproducer (19 failing suites last
time) — one run yields a timestamped snapshot per fault event across every suite.

**Held:** the PASM watchpoint cog (#1) — only if a ~10 µs pass is too coarse or the writes land outside what
the observer watches; recorder/poison/invariants inside the driver — only at the site the snapshots name.

## Revised ranking — evidence per run AND least implementation in the code under test (Stephen, same day)

*"you want the least amount of implementation possible when you're choosing your tools … the more
implementation you have, the more risk of the tool causing problems."* The first ranking (below) put new code
in every cog's path (#2) and in the driver's completion path (#5, #6). Re-ranked:

1. **#1 alone, reading what the driver ALREADY publishes, run on #9.** A watchpoint cog owned by the test
   framework — **zero lines added to the driver**. It only READS hub RAM (its own guaranteed hub slot; no
   other cog is slowed) and writes its own capture block. Context at the trap comes from fields the driver
   already maintains under `MAILBOX_CHECK` — `mb_phase`, `mb_phase_arg`, `mb_phase_marks`, `mb_inflight_cog/
   cmd/seq`, `mb_atn_sent`, `mb_wakes`, `mb_worker_seq`, `pb_caller`, `pb_cmd` — snapshotted with the region at
   the instant of the change. The cog-0 observer prints the capture block; the watchpoint never calls
   `debug()`.
2. **#4 as one extra instruction in #1** (raise a spare pin on the trap) — the logic analyser then places the
   instant against the SD bus.
3. **Second line, only where #1's snapshot points:** #2 (flight recorder), #5 (poison), #6 (invariants), #7
   (canaries) — each adds code inside or beside the subject, so each is spent at ONE site the first run has
   named, not everywhere.

## First ranking (superseded by the revision above; kept for the reasoning)

1. **#1 + #2 + #3 together, run on #9.** One run that reproduces the fault yields: the written address, the
   old and new values, the exact time, and what every cog was executing just before — the context that names
   the offending code. Nothing else on the list yields that in a single run, and #1 perturbs no other cog.
2. **#4 added to that run** when the trap is on the mailbox: the card transaction in flight at the instant,
   which tests the "a sector landed in the mailbox" reading of R4 directly. Needs the analyser at the bench.
3. **#5, #6, #7** — each names a line for a SPECIFIC shape (B, C, D); best as confirmation once #1-#3 point at
   one, or folded into the same build since each is low-perturbation.
4. **#14** continues in parallel (no bench) and supplies the candidate list #1-#3's context is read against.
5. **#8, #10-#13, #15** — lower yield per run: binary answers, many runs, or high perturbation. Held.

## What the top choice pre-registers

| reading from the frozen snapshot | means |
|---|---|
| the watchpoint fires on the mailbox; the rings show the worker in a sector read and the new values match that sector's data | a transfer landed at the wrong address — the read path that was running is named |
| it fires; the rings show a CALLER cog in a driver PUB outside `send_command` at that instant | shape D (caller-side code touching driver state) — the PUB is named |
| it fires; the writer's ring shows a command replaying stale parameters | shape B/C (the phantom) — the command and the late-read site are named |
| it fires on the worker's stack base | the frame corruption behind S1 — the same context names who |
| it fires on the interpreter image | a write into code — the cog and its last phase are named |
| it never fires and the fault still occurs | the corruption is outside the protected regions — widen them; the regions themselves are cleared |
