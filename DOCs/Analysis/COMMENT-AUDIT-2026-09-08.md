# Comprehensive comment audit — shipping source

**2026-09-08. Container-side, no bench time.** Triggered by Stephen's ruling: *"any comment
that is not correct/misleading in the shipping code is a defect in the user's ability to
understand our driver by reading. These are never NOT serious."*

Scope: all 14 shipped `.spin2` objects under `src/` (655 methods), plus the shipped regression
suites for the phantom-reference class.

---

## 1 · Method

Four classes, three of them **computed** rather than read, because a hand-read of 14 629 lines
certifies whatever the reader's attention happened to cover.

| Class | How | Verified how |
|---|---|---|
| A · `@param`/`@returns` vs signature | computed | ⭐ **negative control**: three planted defects in a synthetic file, all three detected |
| B · documented error codes vs produced error codes | computed | refuses if zero `E_*` constants are harvested |
| C · comments naming methods that do not exist | computed | refuses if zero definitions harvested; case-normalised (Spin2 is case-insensitive) |
| D · prose vs behaviour | read (dispatched, then re-verified by hand) | every reported finding re-traced independently |

⛔ **Class A returned zero, and zero is the same output a broken finder produces.** That is why
the negative control exists and why its result is recorded here: **all three planted defects were
detected**, so the zero is a real result. Across 369 driver methods and 286 in the other objects,
`@param`/`@returns` discipline is genuinely clean.

⚠ **Two false-positive families were found and are recorded so the next run does not chase them:**

1. **Class B over-reports on this driver's architecture.** A public method's shape is
   `validate -> send_command(CMD_x) -> read pb_status`, so error codes live in the worker's
   `do_*` handler, not lexically in the PUB. A naive lexical check produced **23 candidates,
   nearly all this**. The sound question is *"is this code produced ANYWHERE in the driver"*,
   which is what the recorded check asks.
2. **Class C cannot distinguish "names a method that does not exist" from "deliberately
   discusses a method that does not exist."** Six such references remain and are all correct:
   a migration note in `SD_RT_file_ops_tests.spin2:13-17` contrasting the handle API against the
   old `newFile()`/`openFile()`/`closeFile()`/`writeString()`/`readString()`, and
   `SD_RT_error_injection_tests.spin2:1296`'s *"a `debugFatSectorForCluster()` getter would make
   this exact. Backlogged."* ⛔ **Do not "fix" these.**

---

## 2 · Findings, all fixed

| # | Site | Comment said | Code does |
|---|---|---|---|
| 1 | `sectorsPerCluster()` :2414 | "Returns 0 if no card is mounted" | Direct DAT read, **no mount check**; `do_unmount()` never clears `sec_per_clus` |
| 2 | `clusterBytes()` :2422 | "or 0 when unmounted" | Same field, same problem |
| 3 | `initCardOnly()` :3168 | returns `E_INIT_FAILED` | Returns `last_init_error`: `E_NO_CARD`/`E_BAD_RESPONSE`/`E_TIMEOUT`. **`E_INIT_FAILED` is produced nowhere** |
| 4 | `do_init_card_only()` :8599 | "`E_INIT_FAILED` on failure" | Same |
| 5 | `E_INIT_FAILED` const :507 | "Card initialization failed" | Reserved, unproduced — now says so, matching `E_CARD_WEDGED`'s honest treatment |
| 6 | :4404 and :12941 | `setWriteTimeout()` | Real name is **`debugSetWriteTimeout()`** |
| 7 | :5022 and `SD_RT_multiblock_tests.spin2:740` | `debugForceR1()` | No such hook; rewritten to name no phantom |
| 8 | :7613 | `syncAll()` | Real name is **`syncAllHandles()`** |
| 9 | :11950 | `getDiagWriteSector()` | Real name is **`getWriteDiag()`** |

⭐ **Findings 1-2 are the founding defect class exactly** — the `debugClearRootDir()` shape, a
public method whose documentation asserts what the code does not do. A caller following the
documented idiom (`clusterBytes() == 0` means "nothing mounted") gets the **previous card's
cluster size** and can size a buffer to a filesystem that is no longer present.

⚠ **Finding 3-5 is drift with a paper trail.** `DOCs/Reference/CARD-PRESENCE-DETECTION.md:194`
records `pb_status := last_init_error   ' Was: E_INIT_FAILED (generic)`, and the CHANGELOG says
"instead of generic `E_INIT_FAILED`". **The code changed and the `@returns` lines did not.**
Three user-facing error tables still listed it as live and were corrected too.

⛔ **One finding was mine.** The first correction to `sectorsPerCluster()` told readers to
"use `isMounted()`" — **there is no such method**; the driver exposes no mount-state predicate at
all. The re-run of the class-C check caught it. ⭐ **This is the argument for computing the check
rather than reading carefully: the audit caught the auditor.**

---

## 3 · What is NOT fixed, and why

**`do_unmount()` does not clear ANY filesystem geometry.** `sec_per_clus`, `vbr_sec`, `fat_sec`
and `root_sec` each have exactly one writer (`do_mount()`) and all four survive an unmount.
`do_unmount()` clears the cache tags, the handle buffer tags, `F_MOUNTED` and `driver_mode` —
and no geometry.

⚠ `fat_sec_in_buf` is a CACHE TAG, not the geometry field `fat_sec`. One character apart, and it
makes the unmount body read as though it clears geometry.

⛔ **FIXED SAME DAY — and my write-up of it was wrong before the fix was.** I raised this as a
three-option ruling for Stephen. He rejected the framing: stale state is not a design alternative,
and the only real question was whether anything DEPENDED on the stale value — which is a thing to
check, not to ask. Nothing does: every reader is inside a `MODE_FILESYSTEM`-gated worker handler or
a getter.

`do_unmount()` now clears all **ten** mount-derived fields, not the four I first reported —
including ⭐ **`cog_dir_sec`, the per-cog CWD**, which had been left pointing every cog at the
REMOVED card's root directory. All ten declare `LONG 0`, so the reset restores the exact
never-mounted state. Both getters now do what they always claimed. 107/107 targets compile.

---

## 3b · Round two — directory, async, flags, gates (2026-09-08/09)

| # | Site | Comment said | Code does |
|---|---|---|---|
| 10 | `do_create` :7019, `do_newfile` :7984, `do_newdir` :8035 | error list omitting `E_DIR_FULL` | All three produce `E_DIR_FULL` (-49) or `E_FILE_NOT_FOUND` from ONE shared branch |
| 11 | `E_NO_RESPONSE` const :496 | "Card not responding" | **Never produced.** A card that does not answer reports `E_TIMEOUT` or `E_BAD_RESPONSE` |

⭐ **`E_DIR_FULL` was invisible to BOTH my checker and the user.** Produced at **four** sites
(`do_create`, `do_newfile`, `do_newdir`, `do_create_contiguous`), documented in **no** `@returns`,
and **absent from all three user-facing error tables** — a code a caller can receive and cannot
look up anywhere. It exists precisely to fix the v1.8.0 bug of telling a caller its path was wrong
when the path was fine, which is the failure it would now be blamed for.

⛔ **My class-B checker had two blind spots and this is why it missed it.**
1. **Production through an expression.** The site is `status := search_dir_full ? E_DIR_FULL : ...`
   — my pattern required the constant immediately after `:=`.
2. **PRI docs use a single `'`, not `''`.** My "documented" scan only read `''` lines, so every
   internal `@returns` was invisible to it.
⭐ Both are fixed; the corrected check treats *any* non-comment occurrence as production and *any*
comment occurrence as documentation. Re-run after the fix, `E_DIR_FULL` left the gap.

⚠ **Five codes remain produced-but-not-named-in-any-comment** (`E_END_OF_FILE`,
`E_FILE_ALREADY_OPEN`, `E_NOT_A_FILE`, `E_NO_COG`, `E_NO_LOCK`). **Not defects** — all five are in
all three user-facing error tables, so a caller can look them up. Recorded so the next run does not
re-raise them.

**Checked clean, with negative controls:**

- **`CW_*`/`CC_*` flag values and bit claims** — checker verified against two planted defects
  (wrong value, wrong bit) while correctly NOT firing on two correct lines. Zero mismatches. The
  block's prose is accurate too: the no-collision claim holds ($01/$04/$10 vs $02/$08), the
  "reset to HS_AUTO on unmount" claim is true, and `GETCT_SAFE_SYSCLKS`'s "about 6_135 ms at
  350MHz" checks out (2^31 / 350_000 = 6135.7).
- **Gate markers** — every method carrying an authoritative `[SD_INCLUDE_*]` marker sits inside
  that gate. ⚠ Only two methods use the convention, so this check has almost no scope; that is a
  statement about the check, not a clearance.
- **Directory-enumeration and async groups** — traced against their `do_*` handlers including the
  async ownership/lock claims and the per-cog CWD semantics. One finding (#10), rest clean.

⛔ **A third false-positive family, and it has now appeared twice:** a comment that DELIBERATELY
discusses something nonexistent, or explicitly DENIES a property, reads to a checker as asserting
it. `debugZeroRootSector` mentions `SD_INCLUDE_DEBUG` only to say it does **not** imply the gate.
Nine gate "mismatches" were all this. **Do not fix these.**

---

## 3c · Round three — test hooks, streamer/PASM, raw tier, rename/move, readDirectory

⭐ **All five groups traced CLEAN.** No misdescribing comment found. Recorded as a real result,
with the traces named so it can be spot-checked rather than trusted: `TF_*` semantics against the
`CON` values, `clearTestErrors()`'s reset list, the streamer read/write PASM blocks' WAITXFI and
MSB-first CRC claims, `GETCRC`'s reflected `$8408` and `CRC_BASE_512`, the `E_METADATA_PROTECTED`
raw-vs-filesystem split, `do_rename`/`do_movefile`, and `readDirectory`'s skip contract.

**Three claims re-verified by hand rather than accepted:** the CRC polynomial and base constant,
the `TF_*` bit values, and the metadata guard's actual condition. All three hold.

⚠ **And the metadata guard was checked against THIS session's own change.** It reads
`vbr_sec > 0`, which `do_unmount` now zeroes — but both of its sites pair that with
`driver_mode == MODE_FILESYSTEM`, already `MODE_NONE` when unmounted, so the guard was inert then
anyway and clearing the geometry weakened nothing.

**Other shipped objects audited by hand this round:**

- **`isp_string_fifo`** — CLEAN. The full/empty arithmetic matches its documented "one slot always
  kept empty", `head` publishes after the copy, truncation matches `put()`'s claim, and
  `getOutput()`'s doc states the real hazard correctly ("the string must be consumed before the
  producer wraps around to it"). Its singleton/shared-queue note is accurate and names the one
  program that shares the queue.
- **`isp_stack_check.getStackDepth()`** — FIXED, see the punch list. It scanned upward and could
  under-report the high-water mark by more than 3x across a hole; it now scans downward, which is
  never worse. The saturation note was corrected with it, since it described the old direction.

---

## 4 · Scope this audit did NOT cover

Stated plainly so a silence is not read as a clearance:

- **Class D covered roughly a third of the driver's 369 methods.** Traced: the handle read/write/
  seek/tell/eof/size group, the sync family, `do_unmount`, `closeFileHandle`, `getFreeSectorCount`,
  the cluster-geometry getters, `setDate`/attributes/volume-label. **NOT traced:** the
  directory-enumeration group, the async group, the CRC/health `CW_*`/`CC_*` bit-flag blocks, the
  inline PASM/streamer blocks, format/fsck interactions, and the fault-injection gated methods.
- **Classes A-C are complete** across all 14 shipped objects (and the suites for class C).
- **No behaviour was executed.** Every finding is static. Compilation was checked with
  `check_compiles.sh`: **107 of 107 buildable targets pass.**
- **Round three named its own next steps, in priority order:**
  `setTestForceProbeCrcMismatch`/`probeDataCrc`, `setTestForceSpiCeilingFail`/`probeSpiCeiling`,
  `setTestForceRegisterCrcError`/`fetchDataRegister`, `setTestForceDataResponse(After)`,
  `setTestForceShortClock`'s write-side twin, `setTestForceMailboxSkew` against `send_command`'s
  real `mb_seq_echo` check, and the CMD18/CMD25 multi-block dispatcher bodies.
- **Still unaudited for prose:** `isp_format_utility`, `isp_fsck_utility`, `isp_mem_strings`,
  `SD_demo_shell`, `isp_serial_singleton`. Their mechanical classes are clean; their prose is not
  yet traced.

---

## 5 · The class-C checker, preserved

Kept here rather than added to `tools/` — gate work is deferred by task «#177» as off the
critical path, and this is a record, not a gate.

```python
import re,glob
files=sorted(set(glob.glob("src/*.spin2")+glob.glob("src/UTILS/*.spin2")
                +glob.glob("src/DEMO/*.spin2")+glob.glob("src/regression-tests/*.spin2")))
defined=set()
for f in files:
    defined|={n.lower() for n in re.findall(r'^(?:PUB|PRI)\s+(\w+)',
              open(f,encoding="utf-8",errors="replace").read(),re.M)}
assert defined, "REFUSING: no definitions harvested — a zero here would be indistinguishable
                 from a clean result"
# builtin list elided; see the audit session. Spin2 is CASE-INSENSITIVE — normalise or every
# `PUB ERROR()` reads as a phantom `error()`.
for f in files:
    for i,l in enumerate(open(f,encoding="utf-8",errors="replace").read().split("\n")):
        if not l.strip().startswith("'"): continue
        for name in re.findall(r'\b([a-zA-Z_][A-Za-z0-9_]{3,})\s*\(\s*\)',l):
            if name.lower() not in defined and name.lower() not in builtin:
                print(f,i+1,name)
```
