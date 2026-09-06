# SD transaction seam scaling laws

**What scales with the P2's clock, what scales with the SPI bus, and what does neither.**

Round 77 (bench, 2026-09-06, crossing 26) drew both scaling axes of a single-block SD read
for the first time. Diagnostics `bd65fcc`, driver `6825c18`. Card `$3354_9024`, P2 Edge
socket, no swap; **card came up on all seven builds.**

This record exists because the result is a **driver** result, not an instrument result, and
it was banked only in bench run notes. It answers a question this project had asked for
months without a measurement able to settle it: *of the time an SD transaction costs, how
much is ours to fix and how much is the interface charging us?*

---

## 1. The three intervals, and the reason the classification is decidable

Three intervals bracket a single-block read, all reported in **sysclks** by
`SD_bus_capture.spin2`:

| interval | what it spans |
|---|---|
| `R1` | CS fall to first SCK rise |
| `t_entry` | the seam entering the streamer burst |
| `t_exit` | the seam leaving the streamer burst |

An interval measured on one axis cannot be classified: a number that grows could be growing
with either clock. **Two axes decide it.** Hold `f_spi` and vary sysclk; then hold sysclk and
vary `f_spi`. A sysclk-constant interval is flat in sysclks on both. A nanosecond-constant
interval scales with sysclk on axis A. A fraction-of-a-bit-cell interval scales with `hp` on
axis B.

`hp` is the SPI half-period in sysclks — the driver's `spi_period`. One bit cell is `2*hp`.

---

## 2. The measurements

### Axis A — `f_spi` held at 25.000 MHz, sysclk varied (1.75x)

| sysclk | `hp` | cell | `R1` | `t_entry` | `t_exit` | G1 rises |
|---|---|---|---|---|---|---|
| 200 MHz | 4 | 8 | 1_118 | 1_060 | 1_148 | 4_248 |
| 250 MHz | 5 | 10 | 1_117 | 1_063 | 1_155 | 4_256 |
| **300 MHz** | **6** | 12 | 1_121 | 1_064 | 1_158 | 4_272 |
| 350 MHz | 7 | 14 | 1_117 | 1_061 | 1_162 | 4_280 |

### Axis B — sysclk held at 350 MHz, `f_spi` varied (63x). Never drawn before this run.

| `f_spi` | `hp` | cell | `R1` | `t_entry` | `t_exit` | G1 rises |
|---|---|---|---|---|---|---|
| 25 MHz | 7 | 14 | 1_117 | 1_061 | 1_162 | 4_280 |
| 12.5 MHz | 14 | 28 | 1_117 | 1_070 | 1_190 | 4_280 |
| 6.25 MHz | 28 | 56 | 1_119 | 1_084 | not measurable | 3_499 |
| 399 kHz | 438 | 876 | 1_153 | 1_494 | not measurable | 244 |

### ⛔ Two axis-B cells are window-limited. They are a property of the instrument.

At 6.25 MHz and 399 kHz the instrument itself refuses `t_exit` — *"NOT MEASURABLE — the burst
touches the window edge"* — and the G1 rise count collapses to 3_499 then 244. The capture
window is fixed in **sysclks** (229_376 = 1_146 us), so a slower bus does not fit inside it.
**That falling G1 column is the window running out, not the card degrading.** The instrument
flagged it; it is repeated here because the column looks alarming out of context.

### ⚠ The probe sector was all zero on this card

Every one of the seven runs reported *"THE SECTOR IS ENTIRELY ZERO. MISO is held LOW through
the whole data phase."* `PATTERN_LBA` writes and was not commissioned, so it was not run.
**Consequence: the MISO data phase carries no information in any of these seven captures.**
SCK timing — which is what these intervals measure — is unaffected.

---

## 3. The classification

| interval | verdict | evidence |
|---|---|---|
| `R1` | **SYSCLK-CONSTANT: ours, and therefore fixable** | 1_118 / 1_117 / 1_121 / 1_117 on axis A; 1_117 / 1_117 / 1_119 / 1_153 on axis B |
| `t_entry` | **MIXED: ours plus exactly one half-period** | `t_entry = 1_056 + hp` |
| `t_exit` | **MIXED: ours plus exactly two bit cells** | `t_exit = 1_134 + 4*hp` |

`R1` is flat in sysclks through a 1.75x sysclk change **and** a 63x rate change.
Nanosecond-constant would have scaled 1.75x on axis A; a fraction of a bit cell would have
scaled 63x on axis B. It does neither. **That entire interval is the driver's own cost.**

### `t_entry = 1_056 + hp`

Exact at `hp` 4, 14, 28 **and** 438 — across a 100x `hp` range — and within ±2 sysclks at
the rest.

### `t_exit = 1_134 + 4*hp`

Residuals `t_exit - 4*hp` across `hp` 4, 5, 6, 7, 14: **1_132 · 1_135 · 1_134 · 1_134 ·
1_134**. Flat to ±1.

⭐ **Neither mixed interval is nanosecond-constant, and neither is a pure phase.** Each is a
sysclk-constant **base** plus an **integer number of half-periods**. Since `4*hp` is `2*cell`,
`t_exit` reads as *"1_134 sysclks, plus two bit cells."* **Both bases are ours. Both hp-terms
are the interface.** That is a sharper answer than a three-bucket classification can express,
which is why the decomposition is reported rather than a bucket.

---

## 4. ⭐ `hp=6` measured for the first time — as an interval cell

`SYSCLK_300` / `hp=6` had never been run on this project. It ran clean, and it is
**unremarkable** — it sits exactly on the trend its neighbours set. That is the result: the
never-measured cell is no longer a hole in the interval scaling laws.

⛔ **This does not close `hp=6` generally.** What round 77 measured is the **interval cell**.
The `hp=6` **pad map** — the tooth set and safe centre that the bit-centering campaign asks
for — is a different measurand and **remains unmeasured**. Arm E of
`../Plans/BIT-CENTERING-RUN-BRIEF.md` is what would collect it.

---

## 5. ⛔ OPEN — `t_exit`'s `4*hp` term has no explicit term in source

`t_entry`'s `hp` term is **traced and closed**. `effectiveAlignDelay()`
(`src/micro_sd_fat32_fs.spin2:14139`) computes `spi_period + align_delay_offset` — literally
`hp + k` — and that WAITX sits at exactly the seam `t_entry` measures.

**`t_exit`'s `4*hp` has no such term.** A source sweep finds nothing on the exit path that
multiplies `hp` by four. It is a handover cost that the driver does not name anywhere, and
that makes it a **new finding, stated here as open.**

⛔ **No explanation is offered, and none should be manufactured.** Two bit cells is a
suggestive quantity and a plausible story is easy to write; a plausible story fitted to a
number is exactly what this project's pre-registration discipline exists to prevent. What is
established is the *shape* of the term and the fact that source does not account for it.

**What would settle it:** an instrumented walk of the read-burst exit path with `hp` varied,
attributing the four half-periods to named instructions — or a demonstration that they are
the card's, not ours, in which case `t_exit`'s base is the only part we can fix.

---

## 6. What this record does not establish

- **M1's launch-delay prediction is untested, not unmet.** No launch-delay figure appears on
  this arm's output at any of the seven builds. `R1` is CS-fall-to-first-SCK-rise, which is
  not the launch delay.
- **One card, one socket.** Everything above is `$3354_9024` in the P2 Edge socket. The
  sysclk-constant classification of `R1` is a claim about the driver and should hold across
  cards; the `hp` terms are the interface and are the ones that could differ.
- **Read side only.** No write-side seam was measured on this axis pair.

---

## Provenance

| | |
|---|---|
| Run | Round 77, crossing 26, session 145, 2026-09-06 |
| Plan item | B5 `«#136»` |
| Hand-back | `../Plans/SOCKET-SHMOO-RUN-NOTES.md`, ROUND 77 |
| Run order | `../Plans/ROUND-16-RUN-SHEET.md`, crossing 26 |
| Instrument | `diagnostic-tests/SD_bus_capture.spin2` at `bd65fcc` |
| Driver | `6825c18` |
