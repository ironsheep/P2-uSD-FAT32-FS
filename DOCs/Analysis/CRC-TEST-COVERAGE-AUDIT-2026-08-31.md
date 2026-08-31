# Why the regression suite never caught the CRC defects — and what the gap looks like now

**Date:** 2026-08-31 · **Driver:** `src/micro_sd_fat32_fs.spin2` @ `571dc88` · **Task:** C0 «#150»
**Trigger:** Stephen, 2026-08-29 — *"we need an audit of why our regression tests have never caught this."*
**Method:** read-only. No fixes proposed, no source edited.

---

## ⭐ THE HEADLINE: THE PREMISE THIS AUDIT WAS COMMISSIONED ON IS NOW HISTORY

The task was written on 2026-08-29 and states the answer it expected to find:

> *"the fault-injection machinery — `inject_fail` / `testFailArmedFor()` — exists in `readSector` and
> `writeSector` and DOES NOT EXIST IN `readSectors`. So `SD_RT_crc_validation_tests` is not failing
> through weak assertions; IT HAS NO HOOK TO PULL on the multi-sector path."*

**That was true when written and is not true now.** The work done between then and now (C1, C6–C9)
built the hooks as a side effect of fixing the defects. There are now **nine** `setTestForce*` entry
points, not two, and every production CRC-consuming path has injection reach.

⛔ **An audit that had simply enumerated against the task's premise would have produced a table of
gaps that no longer exist.** The first two drafts of this one did exactly that, from a `grep` narrow
enough to miss five of the nine hooks. Both drafts were discarded.

---

## The cross-product, as it actually stands

| CRC-consuming path | injection reach | via |
|---|---|---|
| `readSector` | ✅ | `inject_fail` / `testFailArmedFor`, `setTestForceReadError` |
| `readSectors` | ✅ | `testFailArmedFor` — **added by C1**, the defect's own fix |
| `writeSector` | ✅ | `testFailArmedFor`, `setTestForceWriteError`, `setTestForceDataResponse` |
| `writeSectors` | ✅ **by sharing** | `setTestForceDataResponse`, via the shared `waitDataResponse()` |
| `fetchDataRegisterOnce` / `checkRegisterCRC` | ✅ | `setTestForceRegisterCrcError` |
| `probeDataCrc` | ✅ | `setTestForceProbeCrcMismatch` |
| `probeCommandCrc` | ✅ | `setTestForceCmdCrcR1`, `setTestForceCtrlR1` |
| `probeSpiCeiling` | ✅ | `setTestForceSpiCeilingFail` |
| `cmdWithCRC` (any command's R1) | ✅ | `setTestForceR1` |
| `readSectorSlow` | ❌ | none — see below |

---

## ⭐⭐ THE FINDING: THE FAILURE MODE HAS CHANGED SHAPE, NOT DISAPPEARED

The original defect class was **"no hook exists, so the path cannot be tested."** That class is
closed. What replaced it is quieter and will not be caught by counting hooks:

> **REACH IS NOT COVERAGE.** `writeSectors` is injectable only because `waitDataResponse()` is shared
> with `writeSector`. The hook was built for the single-block path; the multi-block path inherited it
> for free and **no test asserts on the multi-block rejection arm specifically.**

That is the same shape as the defect C1 fixed, one level over. `readSectors` computed the CRC,
compared it, and acted on nothing — correct-looking code whose correctness nothing exercised.
`writeSectors` today **is** correct: it quits before `sectors_written++` on a rejected block. But that
correctness is established by reading it, not by running it.

⚠ **This project already has a name for that state**: *structural, not demonstrated* — the phrase the
bench used about the write-floor gate, and the reason C1's tests were run red before they were run
green. A path with reach and no assertion is indistinguishable, from the outside, from a path with a
test that cannot fail.

### The one true hole, and it is minor

`readSectorSlow` has no injection reach. It is the byte-by-byte diagnostic read behind
`SD_INCLUDE_DEBUG` (`CMD_DEBUG_SLOW_READ`), not a production path — classification: **Diagnostic
tier, not user-affecting.** Recorded so nobody re-derives it as a finding.

---

## What would have caught the original five, and what would catch the next one

| the defect | what a test needed | did it exist? |
|---|---|---|
| `readSectors` ignored a detected mismatch | a hook on the multi-sector read | **no** — built as part of the fix |
| `probeDataCrc` cached an unvalidated sector 0 | a probe-mismatch hook | **no** — built as part of the fix |
| no command CRC at all (`CMD59` never sent) | a command-frame CRC and a wrong-CRC probe | **no** — built by C2/C3 |
| register CRCs read and discarded | a register-CRC hook | **no** — built as part of the fix |
| README/theory claimed validation that did not happen | a doc-vs-code check | **partly** — `check_doc_claims.sh` |

⭐ **Every one of the five was invisible for the same reason: the hook that would have exposed it was
built by the person fixing it.** The suite could only ever test what someone had already thought to
make failable. That is why the cross-product above is the deliverable rather than the fixes.

**So the forward-looking question is no longer "which path has no hook" but "which path has reach and
no assertion".** On today's tree that is `writeSectors`' multi-block rejection arm, and it is the
place to look first when the next defect of this class surfaces.

---

## On counters, checked as the task asked

The task asked whether any test asserts on a CRC counter in a way that would read *zero-because-
unchecked* as *zero-because-clean*. `getCRCMismatchCount()` and friends are gated behind
`SD_INCLUDE_DEBUG`, and `SD_RT_crc_validation_tests` asserts on them **only after arming an
injection** — the count is compared against an expected non-zero (`MAX_REG_CRC_ATTEMPTS`, for
example), never against zero as evidence of health. ✅ **The trap the bench raised on 2026-08-28 about
the write-refused counter is not present here.**

---

## Confidence

Every row read directly at the cited symbol in `571dc88`. Two earlier drafts of the cross-product were
wrong — built from a `grep` that matched four hooks of nine — and were discarded after checking each
`setTestForce*` against its consuming method. The tables above are from that second enumeration.
