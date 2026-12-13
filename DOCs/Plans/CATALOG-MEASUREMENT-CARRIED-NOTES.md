# Catalog measurements: notes carried from August 2026

Two working notes from August 2026 were held in session context keys, where they did not belong. They are
recorded here on 2026-12-13 so the catalog work finds them. Nothing here has been re-checked against the tree as
it stands in December; each point says what was true when it was written, and the catalog work checks it before
acting on it. The plan for that work is `DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md`.

## The perspective to hold (Stephen, 2026-12-13)

> "We do need to find measurements that make sense to track and that indicate performance. If we go too far
> astray, it's going to be hard for us to reconcile where we were in past performance to where we are today. We
> need to keep that in mind."

When the catalog's measurements are chosen or changed, each must indicate performance a user would see, and each
must stay comparable with the figures already recorded, or carry a stated bridge to them.

## Part 1 — the catalog's throughput table (written 2026-08-18, paused for two decisions)

**Done at the time:** every card record carries a `Label:` line; `CARD-REFERENCE.md` gained its two missing
entries (26 entries, 26 records); `CARD-CATALOG.md` gained a Label column in both tables.

**Finding 1: the throughput table mixes two instruments under one heading.**
- It is titled "10,000 random single-sector reads at 25 MHz" (`SD_speed_characterize`), but only some rows are that.
- Other rows are the benchmark's raw one-sector figure (`SD_performance_benchmark`, 10 iterations of one fixed
  sector). Random reads pay the card's seek latency; repeated reads of one sector do not. The rows are not
  comparable with each other.
- One card shows both in its own record: `sandisk-sh32g-32gb.md`, about 951 KB/s random against 998 KB/s raw.
- Rows from the random-read instrument then: gigastone-astc 944, lexar-mssd0-64gb 1059, samsung-gd4qt 783,
  pny 31.3, sandisk-sa16g 824, sandisk-sn128 780, sandisk-sh32g 951.
- Rows from the benchmark's raw figure then: siliconpower-spcc 967, sandisk-aggce 866, gigastone-sd16g 368,
  phison-sony 714, sandisk-ss08g 687.
- **Consequence:** a new benchmark figure set against a random-read row shows a gain that is only the change of
  instrument. Compare like with like.

**Finding 2: six cards had data that never reached the summary.**
- lexar-mssd0-128gb (the blue Lexar PLAY A2 128 GB): 1,196 KB/s random plus a full benchmark, absent from the
  table. Its record calls it the fastest card tested.
- samsung-jd1y7-128gb 1,283 raw; amazon-basics-usd00-64gb 1,245 raw; sandisk-sn64g-64gb 1,005 raw; wd-wx64g-64gb
  920 raw; sandisk-aggcf-128gb with a benchmark present. All five read "not yet tested" in the summary.
- "Tested: 12 of 23 cards" was wrong in both numbers.

**Finding 3: three table dialects** for the same measurement across eras ("Read (1x512B)", "RAW read 1x512B",
"Read  1 sector"). The counterfeits do have benchmark data, in the third dialect.

**Finding 4: no provenance.** The benchmark stamped no driver version, and most card records do not name the
driver that produced their numbers (exceptions then: lexar-mssd0-128gb at `797f913`, samsung-gd4qt at `d62e30d`).
Most figures predate v1.6.0, so they cannot answer "did we lose performance".

**The two decisions it waited on (Stephen's):**
1. Keep the two instruments as two separate tables, or retire the random-read metric in favour of the
   benchmark's per-traffic-type figures.
2. Mark the pre-v1.6 rows as stale until remeasured.

**The fix planned once decided:** one table per instrument, each row with its date and driver commit, each card
in the table it has data for, the right card count, the six missing cards added; a driver version stamped into
the benchmark's output.

**Also open then:** the catalog's Samsung EVO Select row read PSN `C0305565` while its record's designator said
`4AC85F42`. Later notes (Part 2) treat these as two units.

**The blue Lexar:** Stephen wanted it fully characterized. A2's gains (command queuing, cache) belong to the
4-bit SD bus and are out of reach in SPI mode. Its record held a CMD6 high-speed failure at 27 MHz from before the
verify rework, untested on the current driver.

## Part 2 — high speed: what the August measurements showed (written 2026-08-22)

**Decided since:** high speed is opt-in in 2.0 and certified as strongly as the default (Stephen, 2026-11-19).
Stephen's position in August was that he would rather avoid opt-in; the material below is what a later
reconsideration of the default would start from.

**No confirmed high-speed write loss remained in the fleet.**
- The PNY's loss was withdrawn as card noise. Its 25 MHz figures swing 3x while its high-speed figures repeat to
  0.3 %: the card became repeatable when run faster. Never followed up.
- The Samsung EVO Select's −52 % was withdrawn as an artifact of run order: it compared a rested card with a
  worked one. On unit `$4AC8_5F42` the standard run alone decays 405 → 289 → 153 KB/s within one run of three
  passes. On unit `$C030_5565`, with the order reversed, six passes decay straight through the change of speed
  with no step. High speed on a rested card was the fastest of the four cells.
- The decay is card-side and specific to that Samsung: the Lexar and SanDisk logs are flat to ±3 %.
- Standing gains: Lexar Red +47.0 % read and +43.4 % write on three units. Both SanDisk Extremes decline CMD6.

**The method rule that came out of it** (catalog procedure rule 5a): never compare two runs without stating the
card's write history, and never leave the order of the runs uncounterbalanced. A rested card's first run can be
taken once.

**The residual model.** Time for a transfer = payload time + a residual, where payload time is arithmetic
(bytes × 8 ÷ SPI clock) and the residual is everything else (command, response wait, busy polling, chip select,
programming).
- On the three Lexar Reds the residual did not change with the clock, to within 2 %, at 512 B to 32 KB.
- It predicted the high-speed raw figures from the standard-speed ones to ±1 % (raw write of 32,768 bytes:
  10,537 µs predicted, 10,487 measured). File traffic missed by up to 13.6 %, so it is scoped to raw traffic.
- As a discriminator: a residual that does not move with the clock is normal; one that grows means running faster
  costs the card, which points at our busy polling; one that shrinks sharply needs a look.
- Proposed use: apply it to every card of the catalog sweep and flag each card that misses its prediction.

**Stephen's capacity question.** Is the Samsung's rested-then-decaying write rate independent of capacity? He
has 64 GB and 32 GB EVO Select units. Method: identify first, then five passes on the rested card, and compare
where the rate breaks against cumulative bytes written. One unit per capacity cannot separate capacity from the
unit; say so with the result. If the break scales with capacity, every catalog write figure is one sample of a
curve, taken at an arbitrary point.

**Stephen's predictor idea.** The argument against per-card policy is that brand does not predict the
controller. That argues against a brand table, not against something the driver can read at mount. Candidates
then: AU size and performance-move from SD Status, speed class, CMD23 support, spec version, manufacture date,
measured run variance, and the residual's slope. Caution agreed in advance: with zero or two losing cards a
predictor is a coincidence; state the number of cards with any claim.

**Why a wrong default would not corrupt data:** a high-speed write that goes wrong is refused by the card and
the driver reports it; the raw-write verify reads back and attributes a mismatch.
