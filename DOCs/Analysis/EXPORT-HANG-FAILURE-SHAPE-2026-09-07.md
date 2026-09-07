# The export hang is memoryless, and it is not one fault

**2026-09-07, container. No hardware was used to produce this.** Every number below is measured
from the thirteen export attempts already in `tools/logs/`, by re-reading their timestamps and
their bytes. It is «#182» progress bought at zero bench cost, and it exists because the sprint's
own rule says to check whether an artifact on disk answers the question before asking for a run.

---

## 1. The population

Thirteen attempts that reached the export at all, across six calendar days and three builds.

| attempt | lines emitted | outcome | U+FFFD | observer gate in build |
|---|---|---|---|---|
| `260901-022958` | 2_390 | DONE | 0 | no |
| `260901-023359` | 2_390 | DONE | 0 | no |
| `260901-192245` | 2_390 | DONE | 0 | no |
| `260901-192419` | 2_390 | DONE | 0 | no |
| `260903-180635` | 886 | ⛔ HUNG | **7_028** | no |
| `260903-223454` | 2_390 | DONE | 0 | no |
| `260905-200050` | 259 | ⛔ HUNG | **1_148** | no |
| `260906-183833` | 2_390 | DONE | 0 | yes |
| `260906-201706` | 2_390 | DONE | 0 | yes |
| `260906-224709` | 11 | ⛔ HUNG | 0 | yes |
| `260906-225820` | 2_390 | DONE | 0 | yes |
| `260906-230807` | 1_701 | ⛔ HUNG | 0 | yes |
| `260906-231449` | 966 | ⛔ HUNG | 0 | yes |

**8 completions, 5 hangs — 61.5%.** ⛔ **The record's "0 for 2" and "the export is broken" both
overstate it.** It has been succeeding more often than failing the whole time.

---

## 2. ⭐ The failure is MEMORYLESS, and that refutes everything cumulative

**22_943 lines were emitted across all thirteen attempts. Five of them ended in a hang.** Treat
that as a constant hazard per emitted line:

```
p = 5 / 22_943 = 0.00022 per line
P(complete a 2_390-line export) = (1 - p)^2390 = 59.4%
observed                                       = 61.5%   (8 of 13)
```

⭐ **A one-parameter memoryless model predicts the completion rate to within two points.** That is
a strong fit, and it is the kind of fit that kills a family of hypotheses at once.

### What it refutes

- ⛔ **A cumulative output ceiling.** A ceiling predicts deaths clustered near a boundary. These
  land at **11, 259, 886, 966 and 1_701** lines, with completions at 2_390 — scattered across the
  whole range, which is what memorylessness looks like and a threshold does not.
- ⛔ **The "cumulative DEBUG records" hypothesis the source itself calls live**
  (`SD_bus_capture.spin2`, the comment above `mark(MK_EXPORT_OPEN)`). It reasons from
  `CERT_EXPORT` carrying 93 records against `EXPORT_CAP`'s 208. ⚠ **The `-D MINIMAL` experiment it
  proposes is now much less attractive** — it is designed to move a threshold that the data says
  is not there. Not forbidden, but it should no longer be the first thing bought with a seating.
- ⛔ **Any degradation ramp.** Measured directly from the millisecond timestamps: the completing
  run holds **2.1 ms** per line at the start and **1.9 ms** at the end; the run that died at 1_701
  holds 2.0 ms and 2.1 ms with a **maximum gap of 4 ms**; the run that died at 966 ends at 3.4 ms
  with a maximum gap of **16 ms**. **Emission runs at full cadence right up to the instant it
  stops.** Nothing slows down first.

### ⛔ What it does NOT establish, stated because the distinction is load-bearing

A flat cadence followed by silence discriminates **gradual decay from abrupt stop**. It does
**not** discriminate a stopped producer from one that fell instantly into the ~98 s-per-character
state «#167» documents. At 98 s/char a 140-character line takes **3.8 hours**, so within our 300 s
timeout that state emits at most three characters, never completes a line, and **renders as
silence in every log we have.** ⭐ **Our tooling is structurally incapable of telling those two
apart**, which is exactly why «#182» names a raw-byte capture as its blocking prerequisite. This
analysis confirms that prerequisite is real and says precisely what it is needed for.

---

## 3. ⭐⭐ THE HANGS ARE NOT ONE FAULT — corruption is SUFFICIENT but NOT NECESSARY

| | hangs | completions |
|---|---|---|
| **with** U+FFFD corruption | **2** (7_028 and 1_148) | **0** |
| **without** any corruption | **3** | **8** |

**Every completion is corruption-free — 8 for 8.** But **three of the five hangs carry no corrupted
byte at all.** So there are at least **two distinct failure modes** wearing one name:

- **MODE C — corrupting.** `260903-180635` and `260905-200050`. Thousands of invalid bytes, then
  death. ⚠ This confirms the corruption reported in «#182»'s "signature claim" is **real** — the
  independently recounted 7_028 here matches the 7_020 recorded there. What that claim got wrong
  was its *shape* (single-valued `f` vs pervasive), not its existence.
- **MODE S — silent.** `260906-224709`, `-230807`, `-231449`. **Zero corrupted bytes.** Full
  cadence, then nothing.

⛔ **Lumping them lost this.** A cause proposed for one mode need not explain the other, and a fix
verified against one proves nothing about the other. **«#182» must name a cause per mode.**

### ⚠ An observation that is NOT yet a conclusion

**All three MODE S hangs are from 2026-09-06 and all three carry the observer gate; both MODE C
hangs predate it.** That is suggestive and it is **confounded**: the same day is also a different
session, a different build and ten power cycles. ⛔ **Do not read it as the gate causing MODE S** —
three of the six gate-carrying runs completed, and the gate block finishes before the export even
opens. It is recorded so the next run can test it rather than so anyone can assume it.

---

## 4. What this changes about the next bench spend

1. ⭐ **A hang costs «#183» nothing.** The gate block runs before the export, so a hung run still
   delivers a full gate verdict. Only «#182» pays for a hang. *(Bench, crossing 30 — recorded here
   because it changes how a run is priced.)*
2. **The rate is now estimated, not guessed:** ~1 failure per 4_500 lines emitted, 61.5% completion
   at 2_390 lines. More attempts sharpen it cheaply, since every export attempt is a sample whether
   it completes or not.
3. ⛔ **Separate the modes before proposing a cause.** The next export runs should record U+FFFD
   count as a first-class outcome alongside the death point, because that single number sorts a
   hang into MODE C or MODE S at a glance.
4. **The raw-byte capture remains the blocking prerequisite** for distinguishing a stopped producer
   from an instantly-slowed one — and §2 now states exactly what it must resolve: sub-line
   granularity, because a line is the unit our tooling can see and the fault lives below it.
