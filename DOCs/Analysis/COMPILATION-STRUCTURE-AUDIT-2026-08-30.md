# Compilation structure as an instability source — audit, 2026-08-30

**Container (authoring) agent, session 105.** Written with Stephen, live, from his framing:
*"Stack overrun is a major instability. This is not the first time we've seen compilation
structure being a major instability. Our compilation structure has to be golden, or we're
chasing faults, as we're seeing."*

⛔ **Nothing here is fixed yet.** This is the audit and the pattern set. Fixes are punch-listed.

---

## 1. THE RULE (Stephen, 2026-08-30) — state it before anything else

> For an object **intended as a singleton**, every instantiation of that singleton must have
> **exactly the same object overrides**, or it will not be built as a singleton.
> For an object **not** meant as a singleton, being included multiple times in a tree is
> perfectly fine — each instance gets its own `VAR` section. They are standalone objects.

⭐ This is the clause our own conventions were missing. `CLAUDE.md` says *"DAT for
singleton/shared state (the driver is a singleton); VAR for instance-specific state."* That
tells an author how to **store** state and says nothing about how many times they may
**declare** the object — so the safe-looking inference ("it's a singleton, a second instance is
harmless") is wrong in exactly the case that matters, and it is written down in our tree at
`isp_rt_utilities.spin2:48-49`.

---

## 2. WHAT THE TREE ACTUALLY CONTAINS

Measured this session across all 117 `.spin2` files in `src/` + `diagnostic-tests/`.

### 2.1 Children-only files — 9. These must NEVER be compiled standalone.

```
micro_sd_fat32_fs        isp_rt_utilities     isp_format_utility    isp_string_fifo
micro_sd_fat32_fs_v161   isp_stack_check      isp_fsck_utility      isp_serial_singleton
isp_mem_strings
```

⛔ **Four are being standalone-compiled today** by `_sweep_consumer_dir()`
(`run_regression.sh:1030`, called at `:1057-1059`), which globs `*.spin2` across
`src/EXAMPLES`, `src/DEMO`, `src/UTILS`: **`isp_format_utility`, `isp_fsck_utility`,
`isp_string_fifo`, `isp_serial_singleton`.**

**Why that is improper, in Stephen's words:** compiled standalone they get **no override
directives**; compiled by a real consumer they get the parent's. Those are *two different
objects sitting in the cache*, and one of them will never be linked by anything. Wasted time
producing an artifact that cannot be used.

⚠ And two of those four — `isp_format_utility`, `isp_fsck_utility` — are two of the three
exposure sites named in our own `pnut-ts` record.

### 2.2 Dual-role files — 9 regression suites are BOTH root and child

`diagnostic-tests/SD_stack_probe.spin2` links a suite as an `OBJ` so it can launch it on a cog
whose stack the probe owns (commit `6bd554a`, *"The only stack we can measure is one we launch
ourselves"*). The arms are an `#ifdef/#elseifdef/#else` chain (`:80-98`), so **exactly one suite
is linked per build** — the construction is correct, and the `#else` default is the
known-passing control.

⭐ **But the probe's own comment states the hazard** (`:71-73`): *"the exportdef must be in the
TOP-LEVEL file, so it lives here rather than in the suite."* A child's `exportdef` stops taking
effect once it is a child. **So a dual-role file's override set is a property of the BUILD, not
of the FILE.**

⛔ **Consequence — measured:**

| arm | its own exportdefs | same driver under the probe? |
|---|---|---|
| crc_validation, error_injection, cogcwd, write_integrity, timestamp, stress | `SD_INCLUDE_ALL` | ✅ yes |
| **volume** | DEBUG, RAW, REGISTERS, TEST_HOOKS | ⛔ **no** |
| **directory** | DEBUG, RAW, STACK_CHECK, TEST_HOOKS | ⛔ **no** |
| **multicog** | *(none)* | ⛔ **no — core-only (~21 KB) vs ALL (~24 KB)** |

For those three the probe measures a **different driver** than the one that fails standalone —
a ~3 KB difference in a system where **40 bytes of never-called code flips a suite from pass to
fail**.

✅ **2026-08-30's stack measurement is NOT affected** — it ran the default arm
(`crc_validation`), which declares `SD_INCLUDE_ALL` itself, so probe and standalone agree.
*"Peak 76 of 1024, overflow excluded"* stands as measured. It does **not** transfer to the three
arms above.

### 2.3 Singleton diamonds — 49 roots

`micro_sd_fat32_fs` (DAT state) is reachable by two or more declaration paths from 49 roots.
Most are the `#ifdef SD_INCLUDE_STACK_REPORT` arm in `isp_rt_utilities`. **Unguarded** ones —
i.e. diamonds in *every* build — include `SD_RT_format_tests` (via `isp_format_utility`),
`SD_demo_shell`, `SD_diag_fsck_window_test`, `SD_fsck_pass4_verify`.

---

## 3. ⭐⭐ WHY WE KEEP DRIFTING — and it is not missing knowledge

**`tools/check_single_driver.sh` already exists** (2026-08-26). It uses `pnut-ts --map` and the
v1.55.4 Instance column and checks exactly the right property. Its header is a near-perfect
statement of the problem. **We had the rule, the insight, and the tool.**

It has two defects, neither about knowledge:

1. ⛔ **Its scope is a hand-curated list that froze.** `:27-35` hard-codes **five** targets with
   the comment *"Derived by inspection 2026-08-26; re-derive if OBJ blocks change."* The tree
   has **49**. `SD_stack_probe` was created 2026-08-29 — three days after that list was derived.
   The comment predicted its own decay and nobody re-derived it.
2. ⛔ **Nothing invokes it.** Not `run_regression.sh`, not `run_test.sh`, not any workflow or
   document. Verified by grep across the repo.

> ### THE LESSON, STATED GENERALLY BECAUSE IT WILL RECUR ELSEWHERE
> **We do not drift because we do not know better. We drift because our knowledge is stored in
> artifacts that do not execute.** The rule lives in a code comment; the check lives in a script
> nobody calls; the scope lives in a list nobody updates. Each is individually correct and
> collectively inert.
>
> ⭐ **A gate whose scope is hand-maintained certifies only history.** It goes green forever
> while its coverage silently shrinks as the tree grows — and it *reads* as protection, which is
> worse than no gate, because it stops people looking. Same family as this project's existing
> *"a check that cannot fail has not been verified, it has been run"* — here it is a check that
> cannot **see**.

⚠ **And the failure is misrouted, which is why it costs evenings.** A build-structure defect
presenting as a compile error is fixed in minutes. This one presents as an intermittent SD card
fault — separate lock, separate state, separate cog handle, silently — so the investigation goes
to the bench, the analyzer and the card catalogue.

---

## 4. THE PATTERNS TO ADOPT

1. **Singleton declaration rule (hard).** A `DAT`-state object is declared at **exactly one
   site** per build tree. More than one requires every site to resolve to an identical effective
   override set, **proven, not asserted**.
2. **Helpers take a reference, not an instance.** A support object needing driver capability
   receives a pointer/handle/value from its parent rather than declaring its own `OBJ`. This
   deletes the `isp_rt_utilities` diamond rather than supporting it.
3. **Children-only files are never compiled standalone** — no `.bin`, no second cache object
   built with no overrides. Parse-check only.
4. **A dual-role file must produce an identical object in both roles** — same effective
   `exportdef` set as root and as child.
5. **All compiles before any runs, with a hashed manifest**, so every run is attributable to
   exact bytes.

---

## 5. ⭐ THE GATE — Stephen's map-file audit, and why it beats both alternatives

> *"if we were to emit a map file, you could probably do a live audit in the run build script
> portion that says, 'This file didn't get built correctly because the map file would contain
> two different drivers.'"*

| candidate | checks | decay mode |
|---|---|---|
| static source-graph gate | the **precondition** (source shape) | ⛔ blind to a compiler merge failure — the bug that actually bit us |
| `check_single_driver.sh` as it stands | the **effect**, correctly | ⛔ curated list; certifies history |
| ⭐ **inline `--map` audit in `run_test.sh`** | the **effect**, on every binary | ✅ **no list at all** — the thing being compiled *is* the target |

`pnut-ts -m/--map` is confirmed available (v1.55.4). `run_test.sh` already compiles every binary
it downloads, so adding `--map` and auditing the `MEMORY LAYOUT` section there means **every
binary that ever reaches hardware is verified, and the decay mode is designed out rather than
patrolled.** It fails *before* download, so a two-driver binary can never reach the card.

**Keep a source-graph check as a SECONDARY gate** — it catches two things no single map can:
a children-only file compiled standalone (§2.1), and a dual-role file whose two roles produce
*different* drivers (§2.2), which is a cross-build property.

⚠ **Any such tool must model `#elseifdef`.** The first version of tonight's audit script did
not, and it produced a false positive against `SD_stack_probe` — caught only by opening the
file. That is the argument for the gate being a real tool with its own tests rather than a
one-off script.
