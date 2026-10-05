# Current Working State — audit of 2026-10-05

**This is the working state going forward.** Stephen, 2026-10-05: *"write down a complete audit of this
present state … so we know that this is our current working state going forward."* It supersedes the
task records and context keys wherever they disagree; where it disagrees with the tree, the tree wins
(doctrine D3). Detail and log citations live in `DOCs/Analysis/GATE1-LEXAR-FAILURES-2026-10-05.md`
(§1-§11.1); this document is the audit, that one is the evidence.

**Written at:** `045f1a7` (docs) · driver/suites sealed at `05f0e66` · central skills v14 (reconciled).

---

## 1 · Where we are, in one paragraph

The sprint goal is gate 1 — the full regression parade — green on two cards (Stephen, 2026-09-12). **It is
not green, and the latest run made the picture worse, not better:** crossing 65 ran gate 1 at the sealed
`05f0e66` on the red Lexar (`FAILED SUITES (4)`) and the Gigastone 8GB (`FAILED SUITES (15)`). The run
did what four discrimination crossings could not: it caught the long-hunted "wedge" (task «#208») — and
it is not a wedge. **The driver's worker cog is STOPPED**, at two different points. Alongside it: cogs
restarted that nothing launched, test-framework memory holding values nothing writes, one content error,
and file-system damage on the 8GB. Stephen's ruling on direction (2026-10-05): *the next step is not
another instrument. In a multi-processor system, coordinating cogs is simple; failing in this many forms
means our model is wrong. Find the different synchronization mechanisms, the different ways they are
failing, and their possible causes — container-side, looking for what the failures have in common.*

---

## 2 · Status board

| item | state |
|---|---|
| **Gate 1 («#205»)** | NOT certified on either card. Restarts from zero on both after the fix. |
| **Worker death / "wedge" («#208»)** | **Reclassified.** Not a stuck loop (§7 of the analysis killed that); the worker cog stops. Cause unknown. |
| **Cluster-boundary content failure («#207»)** | Not reproduced since 09-22: no content failure in 22 runs across three cards, including 4 on the driver it failed on. The positive control did not fire. Open; leading reading is "the write-side wire fault, now covered by CRC-on + retry". Its family may be part of §4's memory-corruption class. |
| **Mount regression («#188»)** | Fix landed long ago; closes only with gate 1. |
| **CRC-on default (TD-011, `b45c340`)** | **Verified on the Lexar** (crossings 61, 65: every reading as worded). No measurement on the 8GB yet (crossing 65 never reached those tests). |
| **SCK-clocks-idle-pin fix («#209», `6fd3172`)** | Verified (crossing 58). Closed. |
| **Export failure («#182»)**, check-gates repair («#177»), 98 s drip («#167») | Unchanged — pending / deferred / parked as their records say. |
| **Bench** | Idle. Board powered; Gigastone 8GB `$0001_B9D5` seated; Lexar and violet out. Baton with the container. |
| **Tree** | Clean, on `main`. |

---

## 3 · What is ESTABLISHED (do not re-derive)

1. **The worker cog stops.** `cog=STOPPED` (a `COGCHK` of the worker's id) on two WORKER lines, at different
   convergence points: Lexar multicog, immediately after latching `OPEN_READ` with three caller cogs live;
   8GB cogcwd, inside a FAT sector read with two caller cogs live.
2. **Cogs are (re)started that the program did not launch.** Each debug `INIT` banner is a real `COGINIT`
   (P2KB `p2kbArchDebugInterrupt`: a debug-enabled cog takes a debug interrupt on every COGINIT).
   **The abnormal form — several cogs at once, `jump`, PTRA = PTRB = 0 — has appeared in exactly three logs
   ever:** `error_injection` test #20 on **2026-09-12** and on **2026-10-05** (same test, different builds;
   on 09-12 cog 0 also reloaded from `$FD67_CE28`), and `seek` at "Cross-Sector Seeks" on 2026-08-29.
3. **⭐ The storm reproduces in SINGLE-COG code.** Test #20 is run by the suite cog alone: it writes a file,
   arms an injected write failure on the root-directory sector, and calls `moveFile`. No second caller
   exists. **So at least one source of the corruption is a driver path that fails on its own — not a
   coordination failure between cogs.** This is the strongest constraint in the whole symptom set.
4. **Hub RAM is being written where nothing writes.** Framework DAT counters read `4_294_967_295`,
   `15_739`, `3_675_832_368`; a test number reads `0_000_…`; a result line prints twice.
5. **The mailbox has woken callers that were not finished.** 13 `DESYNC DETAIL` lines on disk; in **3** of
   them `wakes > atn_sent` — a wake with no worker `COGATN` behind it. 16 logs carry `MAILBOX DESYNC`, first
   on 2026-09-02.
6. **The 8GB is hit far harder** (15 suites vs 4) and its preflight fsck had to reclaim lost chains.
7. **CRC-on works as designed on the Lexar**; the card refuses bad-CRC writes and the retry stores the
   clean resend (crossings 60, 61, 65).
8. **By reading:** the driver has one `cogspin` and one guarded `COGSTOP`; every streamer burst ends in
   `XSTOP` on expiry; no inline-PASM hub write goes through a computed pointer other than the 512-byte
   `WRFAST` bursts (analysis §11.1).

---

## 4 · The synchronization model — every mechanism the system relies on

A P2 program like ours coordinates cogs through **seven** mechanisms. Each has one invariant; each failure
in the symptom set is a violation of one of them.

| # | mechanism | where | invariant it must hold |
|---|---|---|---|
| M1 | **The API lock** (`api_lock`, `LOCKTRY`/`LOCKREL`) | `send_command` `:6697`/`:6768`; async `:2756`, `:2808`, `:2884`, `:2913` | exactly one caller owns the mailbox from parameter write to result read |
| M2 | **The mailbox** (`pb_cmd`, `pb_caller`, `pb_param0..3`, `pb_status`, `pb_data0`) | driver DAT `:1271`…; worker reads throughout the command | the parameters the worker uses are the ones its caller wrote, and nobody writes them while the worker runs |
| M3 | **The completion signal** (`COGATN`/`WAITATN`) | worker `:6238`, `:6562`; caller `:6722` | a caller wakes only when ITS command is finished |
| M4 | **Cog lifecycle** (`cogspin`, `COGSTOP`, `COGCHK`, cog ids) | driver `:1994`, `:2063`; harness launches/reaps in multicog, cogcwd, stress, the suite cog in every suite | a cog id names the cog it was issued for; a stack serves one cog at a time |
| M5 | **Shared memory ownership** (DAT buffers, stacks, framework ledger) | driver DAT; `isp_rt_utilities` DAT; per-suite stacks | every hub byte has one writer at a time, and only its owner writes it |
| M6 | **The debug subsystem** (debug ISR, upper 16 KB of hub, the shared serial TX) | every `debug()` in every debug-enabled cog; `DEBUG_COGS` `$FF` by default (multicog `%11`) | a debug interrupt is invisible to the interrupted code, and nothing but the debugger writes its hub region |
| M8 | **The debugger's own lock** — hardware `LOCK[15]`, taken by number (P2KB `p2kbSpin2Debug`: `DLY()` releases it) | every `debug()` from every debug-enabled cog | exactly one cog emits at a time, and no other code takes or releases lock 15 |
| M7 | **Pins** (one owning cog per pin) | worker owns the SD pins; debug TX pin owned by the debugger | exactly one cog drives each pin (doctrine-overlay D6) |

---

## 5 · Conceptual faults found by reading — each a violation of a mechanism's invariant

These are **design facts read from the tree**, not hypotheses about the failures. Whether each one *causes*
an observed failure is §6's question.

| # | fault | mechanism | evidence |
|---|---|---|---|
| F-A | **A wake is treated as completion.** The caller executes ONE `WAITATN()` and then reads `pb_status` (`:6722`, `:6753`). ATN is a single latched bit that **any** cog's `COGATN` sets and that survives until consumed (P2KB `p2kbPasm2Waitatn`). A stale or foreign ATN returns the caller immediately; it then reads someone else's status and **releases the lock while the worker is still running**. The robust form waits on a *condition* (its own sequence echoed, `pb_cmd == CMD_NONE`) with ATN only as the sleep. | M3 → M1 | `send_command` `:6697-6768`; `wakes > atn_sent` ×3 on disk |
| F-B | **The worker keeps using the mailbox after the caller may have left.** Parameter *values* are passed by value at dispatch (`:6250-6516`), but (i) most are **pointers into the caller's memory** — path strings, data buffers, often the caller's own stack — which the worker reads and writes for the whole command; (ii) **`pb_caller` is read late, deep inside commands**: the per-cog CWD `cog_dir_sec[pb_caller]` (`:8436`, `:8882-8893`, `:9222`, `:9576`), and `do_rename`/`do_movefile` **swap a cog's CWD out and restore it by `pb_caller`** (`:8995`→`:9069`, `:9159`→`:9208`); (iii) the completion `COGATN(1 << pb_caller)` (`:6562`) and the unconditional `pb_cmd := CMD_NONE`. Once F-A releases the lock early, the next caller's writes land **under a running command**: the old caller's buffer is reused while the worker still writes it; a CWD restore lands in **another cog's** slot; the new caller is woken early and its command erased. **One stray wake cascades, and each step writes memory its owner no longer expects** — §3 items 1, 2, 4, and K7's `-7` in a just-populated CWD. | M2, M5 | `fs_worker` `:6147-6215`, `:6540-6566`; the `pb_caller` sites listed |
| F-C | **The harness abandons running workers and reuses their stacks.** On a worker timeout, multicog clears the roster entry and leaves the cog running (`:774-781`); the next launch at that index uses the same stack slot — **two cogs on one stack** (M4/M5). Also `cogstop(launched_cogs[idx])` on a cog that already returned: a stale id. | M4, M5 | `SD_RT_multicog_tests.spin2:737-797`; same shape in cogcwd `:686`, stress `:777` (unchecked) |
| F-D | **Every cog is debug-enabled by default** (`DEBUG_COGS = $FF`). Every `COGINIT` and every `debug()` interrupts its cog and runs the debugger out of the upper 16 KB of hub; P2KB: *"Debug can disrupt streamer operations. Workaround: disable debug when using streamer."* The worker streams; the test cogs debug. | M6 | P2KB `p2kbArchDebugInterrupt`; driver `DEBUG_COGS` default |
| F-E | **The async path's ATN drain sits on the wrong side of a race** (punch item, OPEN, classed latent). An undrained ATN is exactly F-A's trigger. | M3 | `PUNCH-LIST.md` "async collect path drains a stale COGATN" |

---

## 6 · The observed failures, sorted by mechanism

| failure | mechanism it violates | which §5 fault could produce it | counter-evidence |
|---|---|---|---|
| Worker cog STOPPED (K1, K2) | M4 (or M5 → corrupted worker) | F-B wrong-address write onto the worker's stack/bytecode; F-C if a stale `cogstop` id equals the worker's | K1 had no prior timeout, so F-C's slot reuse does not apply there |
| Six-cog restart storm (K3) | M4 / M6 | something executing garbage (a corrupted method or debug ISR) issues `COGINIT`s | ⭐ **occurs in single-cog test #20** — F-A/F-B need two callers, so they cannot be the source THERE |
| Impossible framework values (K5) | M5 | F-B (wild write); the storm itself | — |
| `MAILBOX DESYNC`, `wakes > atn_sent` | M3 | F-A (+F-E) | the foreign-ATN source is not yet named |
| Stress content mismatch (K6) | M2 / M5 | F-B (i): a read completing into a buffer its caller has already left | — |
| cogcwd `-7` in a just-populated CWD (K7) | M2 | F-B (ii): a CWD swap/restore by `pb_caller` landing in another cog's `cog_dir_sec` slot | not yet shown that a rename/move ran concurrently in that test — R2/R5 |
| 8GB far worse; lost chains | — | longer card busy times widen every window F-A/F-B need; error paths run more often | not a mechanism by itself |

**The one-sentence reading:** two separate things are likely happening, and treating them as one is part of
why the problem looked "broad but not broad": **(1) a mailbox protocol that trusts the wake signal (F-A)
and reads its parameters late (F-B)** — a genuine coordination flaw that turns any stray wake into
wrong-caller parameters; and **(2) a single-cog driver path — reproducibly `moveFile` with a failed
root-directory write — that corrupts memory on its own.** Both end in the same picture: hub RAM written
where nothing should write, and everything sharing hub RAM fails afterwards.

---

## 7 · Container-side research — the forms available, cheapest first

None of these needs the board.

| # | research | answers | cost |
|---|---|---|---|
| R1 | **Read test #20's path end to end** — `moveFile` → `do_movefile`, the source-delete with the injected root-sector write failure, every error return, every buffer and pointer it touches after the failure | the single-cog corruption source (§3 item 3) — it reproduced twice at the same test | 1-2 h |
| R2 | **Model the mailbox protocol** (M1-M3) as a small state machine — caller, worker, a second caller, a stray ATN — and enumerate the interleavings mechanically | whether F-A + F-B can produce each observed DESYNC shape, the STOPPED worker and wrong-buffer I/O, and which one-line protocol change closes all of them | 2-3 h |
| R3 | **Name every possible ATN source** for a caller cog: worker `COGATN` (×2 sites), async completions, harness, debugger, cog restart — and whether any can land on a cog that is not waiting | the foreign wake behind `wakes > atn_sent` | 1 h |
| R4 | **Map the corrupted values to addresses** from the pnut-ts `.map`/listing: where the framework counters, the worker stack, `cog_stack`, the handle buffers and the debugger region sit, and which writer's footprint (512 B, a stack frame, a long) covers them | whose write it was | 1-2 h |
| R5 | **Log census by mechanism over all 9,530 logs on disk** — every DESYNC, STOPPED, storm, impossible value, `-7`, mismatch: date, suite, test, card, build, and the event 0-2 s before it (a cog launch, an error path, a timeout) | the commonality Stephen asked for, mechanically, not by recollection | 1-2 h |
| R6 | **Cog-lifecycle audit of the harness** — every launch, reap, stack slot and id across all suites, against M4/M5 | F-C's full extent, and any other stale-id or shared-stack path | 1 h |
| R7 | **History against commits** — first appearance of each signature (DESYNC 09-02; storms 08-29, 09-12, 10-05; STOPPED 10-05) against what changed just before | whether a commit introduced or exposed a class | 1 h |

**Recommended order:** R1 and R2 first — R1 because it is the only deterministic reproducer we have, R2
because F-A/F-B are design facts that will need fixing whatever R1 finds (doctrine D7: a state that should
never exist is the defect). R5 runs alongside as the cross-check that nothing in the symptom set is left
unclaimed.

---

## 8 · Errors of our own this session (recorded so they are not repeated)

- **The crossing-64 OLD arm** put today's test on the `8213362` driver; it compiled and the binaries
  differed, but `readSectorsRaw`/`writeSectorsRaw` return a count there and a status here — test #13 failed
  for that reason alone. Verifying a mixed build means verifying the **contract**, not only the compile.
- **Four discrimination crossings (62-64 + the plan for 65) were aimed at one symptom** ("the wedge") while
  the symptom set was broader — the doctrine-overlay D1 trap, repeated. Gate 1, run as planned, produced more
  evidence in one crossing than the four together.
- **One `sed -i` on a tracked file** (`tools/baton_flip.sh`) against the global rule; content correct,
  method wrong.
- `tools/baton_flip.sh` printed a stale plan item for crossing 63; fixed in `1264baa` (live block bounded).

---

## 9 · The rule this research runs under (Stephen, 2026-10-05)

*"We do deep root-cause research until we have explained everything we have with a root cause for each …
we are not allowed to suggest [alternatives] until our root cause depth search is fully complete."*

- **The deliverable is a symptom ledger with every row closed** — each observed failure, its named root
  cause, the code that produces it, and why it does not occur where it did not occur.
- **No fix, no design alternative, no source change** until every row is closed. §5's faults are candidate
  causes for rows, not proposals; the earlier wording here that offered a protocol change is withdrawn.
- **«#207» is a row like any other**, not a decision to close.
- **The bench comes last.** Stephen: *"before we go to the bench, next, we must have ALL symptoms we see in
  the logs accounted for in our reasoning/causes/and tests/proofs."* Every row carries its cause, its
  reasoning and the test/proof that confirms it before any crossing is authored; that crossing then carries
  every row's proof.
- **Ledger scope:** every failure on disk since the 09-12 build era, plus every coordination signature
  (desync, STOPPED, restart storm, impossible value) from any date. **Suspects:** driver, harness, debugger
  configuration, toolchain/build structure. **Reference build:** `05f0e66`, unchanged during the research.
- **Ledger file:** `DOCs/Analysis/SYMPTOM-LEDGER-2026-10-05.md`.
- Doctrine: `.claude/doctrine-overlay.md`, *Instantiates D1*.

## Revision history

- 2026-10-05 — created after crossing 65, at Stephen's request.
