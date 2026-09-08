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

## 4 · Scope this audit did NOT cover

Stated plainly so a silence is not read as a clearance:

- **Class D covered roughly a third of the driver's 369 methods.** Traced: the handle read/write/
  seek/tell/eof/size group, the sync family, `do_unmount`, `closeFileHandle`, `getFreeSectorCount`,
  the cluster-geometry getters, `setDate`/attributes/volume-label. **NOT traced:** the
  directory-enumeration group, the async group, the CRC/health `CW_*`/`CC_*` bit-flag blocks, the
  inline PASM/streamer blocks, format/fsck interactions, and the fault-injection gated methods.
- **Classes A-C are complete** across all 14 shipped objects (and the suites for class C).
- **No behaviour was executed.** Every finding is static; the compile was checked on three suites.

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
