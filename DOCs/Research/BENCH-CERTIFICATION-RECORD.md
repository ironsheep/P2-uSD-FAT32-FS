# Bench certification record

**What this is.** The standing record of what has been certified about the measurement rig, with the
evidence for each entry. A future re-certification compares against **this file** — so every row says
what was measured, on what, and when, and an uncertified thing is written as uncertified rather than
left blank.

⛔ **An unrun gate must never read as a passed one.** That is the single rule this document exists to
enforce, and it is why `NA` and `NOT TESTED` are distinct from `PASS` throughout.

Last updated 2026-09-01.

---

## 1. The certification gates, G1–G9

Roster and pass conditions: `DOCs/Plans/FOUR-MIRROR-CAPTURE-DESIGN.md` §15.11. Verdicts below are
read from the `gates=` field of the `[[CAP-H]]` header of captures actually taken, not from
intention.

| # | gate | status on this rig | evidence |
|---|---|---|---|
| **G1** | reproduce the known answer — SCK rises/sector | ⚠ **PASS on the read arm, NOT TESTED on the write arm** | `260901-022958` `G1:PASS`; `260901-023359` `G1:NOTTESTED` |
| **G2** | stub transparency at the new location | ⛔ **not run** | — |
| **G3** | mirror ≡ direct | ⛔ **not run.** Its completeness half is task #144 | — |
| **G4** | wrong-base must FAIL | ⛔ **not run** (`-D WRONG_BASE` exists and is build-exclusive) | — |
| **G5** | decode round-trip | ✅ **PASS, four for four** | `260831-223327`, `260831-231218`, `260901-022958`, `260901-023359` |
| **G6** | `XCONT` chain seamlessness | ✅ **PASS, four for four** | same four captures |
| **G7** | mid-chain `SETXFRQ` | ⛔ **not run.** Flagged in §15.11 as most likely to fail | — |
| **G8** | four-stub loading | ⛔ **not run** | — |
| **G9** | landing-pad neighbour counter | ⛔ **not run** as a capture-time gate; build-exclusive with every capture arm | — |

**Buffer guard: `guard=intact` on all five captures held.**

### Two things a reader must not conclude from the table

⛔ **G1:PASS is narrower than it looks, and its constant is under repair.** G1 is now scoped
**per arm** (`4_736` default, `4_528` `PROBE_STAMPED`, `4_704` `WRITE_CAPTURE`) after four wrong
scopings. Separately, session 132 showed `G1_EXPECTED_RISES` itself to be wrong by cross-check — a
smart-pin counter and a streamer decode independently read `4_576` on the same sector, the same 160
deficit — and **that repair is open**. So a `G1:PASS` certifies agreement with a constant that is
itself contested. **Do not compare anything against `G1_EXPECTED_RISES`.**

⭐ **`G1:NOTTESTED` on the write arm is correct behaviour, not a gap in the run.** `g1Verdict()`
returns NOT-TESTED when `G1_ANSWER_KNOWN` is false — no established count for that arm — rather than
fabricating a verdict. The v1 pair (2026-08-31) reports `G1:FAIL` on both arms; that is the
wrong-scoping, since repaired, and is **not** evidence about the bus.

---

## 2. Certified: the source-side observer on SCK

**P62 observes P61/SCK at AAAA rel −1.** Settled on silicon 2026-08-28, session 132, log
`SD_bus_capture_260828-151115`:

```
CONTROL  P57 <- rel -1 -> P56 :   601   expect   601
OBSERVER P62 <- rel -1 -> P61 : 1_009   expect 1_009
```

Both exact, on the first pre-registered branch. **The control at 601 is what makes the 1_009 mean
anything** — the mechanism was demonstrably alive, so a zero would have been a real answer rather
than a dead rig. Two distinct primes, so a cross-wired route could not read as a pass.

**Observer coverage is therefore four of four**: P57 reaches P58 at +1, P59 at +2, P60 at +3; SCK is
reachable only from P62 at −1. **P63 is permanently out** — a counter there killed a transcript
mid-line, losing the run *and* its evidence.

⛔ **The ordering rule that makes it work.** Every `debug()` reconfigures P62 as a serial
transmitter, so the counter is never prevented from *counting* — it is prevented from *surviving to
be read*. `RDPIN` into a variable **before the first `debug()` call**. Any arm that prints first will
report a zero, and the zero will not be a reading.

⛔ **Not yet certified: the counters as a STANDING per-capture gate.** They cannot run during a
capture today — `-D P62_PROBE` is build-exclusive with `CAPTURE`, `WRONG_BASE`, `WRITE_CAPTURE`,
`HARNESS_CONTINUITY` and `G9_COUNTER` via five `#error` directives. Task #144.

---

## 3. Certified: the decoder and the host tool chain

### The shakeout gate, against content known by construction

`tools/cap_shakeout.py` over the v2 slip-complete pair: **19 passed, 0 failed** (2026-09-01). Both
directions frame the command, validate CRC-7, frame the data token, **reconstruct the v2 position
stamp exactly for all 512 bytes**, and validate CRC-16 — read `62678`, write `62678`.

⭐ This is what licenses the discrimination rule the campaign runs on: **the decoder demonstrably
frames a transaction whose content is known by construction, so a later decoder-versus-driver
disagreement is a driver finding until shown otherwise.**

### The export path's checksums match the named standards

The P2 side computes per-line CRC-16/CCITT-FALSE and trailer CRC-32/ISO-HDLC and **self-tests both
against the published check vectors `$29B1` and `$CBF43926`**
(`diagnostic-tests/SD_bus_capture.spin2:5396-5410`), which is the same pair the host asserts
(`tools/test_cap_extract.py:194-203`). Producer and consumer therefore agree **with the standard**,
not merely with each other — which is what makes the format implementable by someone who does not
own a Propeller 2.

`-D CERT_EXPORT` fills the buffer by a known rule and exports it with no card and no bus, breaking
the circularity where a good capture would be needed to prove the exporter and a proven exporter to
judge the capture. Control capture held: `260831-222538`, all gates `NA` — correct, there is no bus
in it.

### Host self-test suites — all green, 2026-09-01

| suite | result |
|---|---|
| `test_cap_extract.py` | 15 / 0 |
| `test_cap_decode.py` | 38 / 0 |
| `test_cap_measure.py` | 71 / 0 |
| `test_cap_synth.py` | 34 / 0 |
| `test_cap_shakeout.py` | 15 / 0 |
| `test_cmd_crc.py` | 49 / 0 |
| `test_cmd_crc_limbs.py` | 6 / 6 negative limbs red against a green control |

---

## 4. ⭐⭐ Certified: the instrument is reproducible

Measured, not asserted. The twenty-six edge measurements were run over **two independent capture
pairs** — different day, different session, different position-stamp fixture, same card and rate:

- **Every phase cell identical** across the pairs: R2, R3, R10, W2, W3, W6, W7 all agree to zero.
- **Every statement-cost window agrees to better than 1.5 %**: R6 `1 790` / `1 785`, R12 `2 030` /
  `2 044`, R1 `1 193` / `1 177`, W8 `9 184` / `9 191`. W12 is `504` both times.
- R11 is the only row that moves (3 → 1); it registers *at least 1* and both readings pass.

**Consequence:** nothing downstream has to treat a single capture as an anecdote, and a departure
that reproduces is a property rather than noise.

Full record: `DOCs/Research/SD-EDGE-MEASUREMENT-RECORD.md`.

---

## 5. ⛔ NOT certified, and named so it cannot be mistaken for certified

| | |
|---|---|
| G2, G3, G4, G7, G8, G9 as capture-time gates | never run on this rig |
| `G1_EXPECTED_RISES` | shown wrong by cross-check; repair open |
| The rig against a **shippable driver build** | every capture ever taken compiled the driver's diagnostics into the measured window — task #168 |
| Which build produced a given capture | `[[CAP-H]]` records no compiled feature set; both held pairs also carry `host_tree_clean=no` |
| `debug()` emission throughput over ~2 400 lines | never measured; the no-compression ruling rests on it — task #145 |
| The archived M1 prior (`10.000`, zero spread) | does not reproduce here; three independent captures over four days all read 12 in three bins. **Retiring it is Stephen's open decision** — `ROUND-16-RUN-SHEET.md:2438` |

---

## 6. How to re-certify

```bash
cd tools
for t in test_cap_extract test_cap_decode test_cap_measure test_cap_synth \
         test_cap_shakeout test_cmd_crc test_cmd_crc_limbs; do python3 $t.py; done
python3 cap_shakeout.py <read.cap> <write.cap>
python3 cap_measure.py <capture.cap> --reference v2 --verbose
```

⚠ Identify a capture by its `[[CAP-H]]` fields — card PSN, arm, `sysclk`, `hp`, gate verdicts — never
by filename. The `.cap` files are untracked and will not survive.
