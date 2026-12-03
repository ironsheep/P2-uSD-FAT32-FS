# The final driver pass before v1.8.0 certification — plan (2026-11-30)

**What this document is.** The one set of shipped-code changes that ends driver development for v1.8.0, decided with
Stephen on 2026-11-30. It records each change, the answer that decided it, how the changes interact, and the order of
work. After this pass is sealed, the next driver change is one that certification itself forces.

**How it was reached.**
- Crossing 169 explained both open High-Speed symptoms (`DOCs/Analysis/HIGH-SPEED-TIMING-CHARACTERIZATION.md` §8.7).
  Stephen approved both fixes.
- Stephen then asked whether anything else needed a driver change, so that this seal is the last one. Every open
  driver-side punch entry and every held fix-queue item was reconciled against the code at `4d807cd5`. Three survey
  agents did the reading; every deciding claim was re-read by the arbiter.
- The open choices were put to Stephen one at a time (Q1–Q6c below). Engineering choices with no product or
  acceptance content were decided and shown (6b, 6d, 6e, 6f).

**Where the findings live.** Each item has its punch entry in `DOCs/Plans/PUNCH-LIST.md`. `RELEASE-STATUS.md` points
here and keeps no copy.

---

## 1. Shipped-code changes

### 1.1 High-Speed (one function, `do_attempt_high_speed()`, audited as one unit)

| # | Change | Decided by |
|---|---|---|
| H1 | Per-group read delay computed from the clock (characterization §8.3); the pre-switch baseline read stays at the default-mode delay (`HS-ENTRY-BASELINE-AT-THE-HS-DELAY`) | design approved 2026-11-29 |
| H2 | The entry check verifies on a sector that can show a misaligned read (the volume boot sector, not a possibly uniform one) | crossing-168 plan §5 |
| H3 | The switch-back confirm accepts function 1: on cards 25 and 33 the wire shows default timing while CMD6 still reports function 1 (`CMD6-SWITCH-BACK-CONFIRM-RULE-UNMEASURED`) | Stephen, 11-30 |
| H4 | The write pad stays fixed at 4 | crossing 168 |

### 1.2 Read and write error paths

| # | Change | Decided by |
|---|---|---|
| E1 | `readSector()` sends CMD12 on the start-token timeout (`:21055`), so a card left in the read's data state is returned to transfer state; the call still returns `E_TIMEOUT` (`TX-SWEEP-HEALTH-CHECK-STOPS-CARD-25`) | Stephen, 11-30 |
| E2 | `writeSectors()`: a block refused on CRC (`$0B`) is stopped with CMD12, written again through `writeSector()` (its three-attempt retry), then CMD25 resumes at the next block. THEORY-OF-OPERATIONS describes the retry once every driver update is in | Q1, fix 1 |
| E3 | `readSectorSlow()` honours `CW_NO_DATA_CRC` as the normal read path does (`:25574` vs `:21606`) | reconciliation |

### 1.3 Init

| # | Change | Decided by |
|---|---|---|
| I1 | The extended flush that polls MISO with CS high (`:20087`, up to 1.31 s, measures nothing) is replaced by a real busy check with the card selected, ended by the spec's write-busy ceiling (250 ms; 500 ms SDXC) | Q2, fix 2 |
| I2 | `diag_init_cmd12_r1` records the off-grid byte, or a flag for it, and the identify utility prints "off the byte grid" in place of a misframed R1 (`INIT-CMD12-R1-RECORDS-THE-MISFRAMED-BYTE`) | built at `fd5c66c5` (`INIT_CMD12_OFF_GRID`; `SD_card_identify.spin2:24-25`); no longer held |

### 1.4 Driver start, filesystem and API

| # | Change | Decided by |
|---|---|---|
| S1 | Lamport's bakery algorithm guards the launch section that `start()`, a first `mount()` and `initCardOnly()` share; 16 DAT longs (a flag and a ticket per cog); no new lock (`START-IS-NOT-LOCKED`) | Q4, fix 1, longs |
| F1 | `allocateContiguousChain()` records each committed FAT sector's cluster range and which FATs took it; on failure it frees exactly those cells in both FATs and restores the free count; an undo that itself fails leaves today's lost chain and reports (`COMPACT-PARTIAL-LINK-LEAKS-ON-FAT-FAILURE`) | Q5, fix 1 |
| F2 | `MAX_FILE_SIZE` stays `$FFFF_FF00` (4 GB − 256) so `isHandleError()` stays exact on the value alone; a larger entry is refused at open with `E_FILE_TOO_LARGE`. The raise to `$FFFF_FFFF` was dropped once it was found to collide with the −1..−255 error band (Stephen 2026-11-30: option A, over B "raise and test `ERROR()`" and C "raise and document the ambiguity") | 6d, A |
| F3 | The `$FFFF_FFFF` sector tag: the handle-buffer compares (`:14140` and the others) and the FAT walks' `fat_sec_in_buf` shortcut (`:14656`, `:17643`) refuse an empty tag, as `readSector()` does | reconciliation |
| A1 | `volumeFlagsAtMount()` leaves `SD_INCLUDE_HEALTH` for the default build, and gains `VF_LABEL_UNREAD` ($04, the root-directory label scan failed and the boot-sector label was used) and `VF_FSINFO_UNREAD` ($08); its doc says per bit what each means. What a mount found is its outcome, not telemetry | Q6a, 1b |
| A2 | The data-CRC probe's "skipped" verdict is reported through the `getCommandCRCProbe()` family (health tier: telemetry about the card) | 6b, decided |
| A3 | `effectiveTxAlignDelay()` guards `spi_period` = 0, reachable through `debugGetEffectiveTxAlignDelay()` before a speed is set | reconciliation |

### 1.5 Utilities

| # | Change | Decided by |
|---|---|---|
| U1 | The formatter aligns the partition start and the data area to the larger of the card's allocation unit (SD Status; 4 MB when unreported) and the official formatter's boundary for the card's capacity class, by padding the reserved sectors; reserved count and FAT size are solved together | Q3, fix 1, refined by the experiment below |

**The official-formatter experiment (2026-11-30, Stephen at the Mac, SD Association formatter, Quick format).** Both
128 GB cards came out exFAT (the formatter gives every SDXC card exFAT), cluster 128 KB, partition start at sector
32,768 (16 MB) running to the card's end: #12 Samsung GD4QT (AU 16 MB) and #22 Samsung JD1Y7 (AU **4 MB**; offset
read from `diskutil info`, 32,768 + 250,314,752 = its CSD size 250,347,520). So the formatter does not follow the AU
register; it uses a boundary per capacity class (16 MB at 128 GB SDXC). U1 therefore aligns to the larger of the two,
which matches the official layout and still honours an AU above the class boundary. The SDHC (FAT32) boundary and
the official FAT32 reserved count and FAT size come from a 32 GB card in the same session.

**SDHC readings, same session** (`diskutil info` before and after; "before" is our formatter's layout):

| Card | Size | Partition start, ours → official | Cluster, ours → official |
|---|---|---|---|
| #8 (32 GB, AU 4 MB) | 62,333,952 sectors | 8,192 → 8,192 (4 MB) | 16 KB → **32 KB** |
| #17 Kingston 8 GB (AU 4 MB) | 15,351,808 sectors | 8,192 → 8,192 (4 MB) | 4 KB → **32 KB** |
| #11 16 GB `$93E9_C0A1` (AU 4 MB) | 31,116,288 sectors | 8,192 → 8,192 (4 MB) | 8 KB → **32 KB** |

So the official SDHC boundary is 4 MB, as ours, and the official cluster is 32 KB at 8 GB and at 32 GB, where our
table (`isp_format_utility.spin2:1284`) gives 4 KB and 16 KB. A 16 GB card completes the table. **Boot sectors read at crossing 170** (`SD_dump_mbr_vbr`, SESSION 242; absolute sectors):

| Card | fs | part start | rsvd | FAT × count | data start | data start ÷ boundary |
|---|---|---|---|---|---|---|
| #8 32 GB (official) | FAT32 | 8,192 | 1,170 | 7,607 × 2 | 24,576 | 3 × 4 MB |
| #17 8 GB (official) | FAT32 | 8,192 | 4,446 | 1,873 × 2 | 16,384 | 2 × 4 MB |
| #11 16 GB (official) | FAT32 | 8,192 | 598 | 3,797 × 2 | 16,384 | 2 × 4 MB |
| #12 128 GB, AU 16 MB (official) | exFAT | 32,768 | FatOffset 16,384 | 16,384 × 1 | 65,536 | 4 × 16 MB |
| #22 128 GB, AU 4 MB (official) | exFAT | 32,768 | FatOffset 16,384 | 16,384 × 1 | 65,536 | 4 × 16 MB |
| #25 64 GB (**ours**, `P2FMTER`) | FAT32 | 8,192 | 40 | 14,924 × 2 | 38,080 | **not on a 4 MB boundary** |

**So the official rule is:** partition start on the class boundary (4 MB SDHC, 16 MB at 128 GB SDXC), and the
reserved count padded so the *data area* also starts on that boundary. That is U1's design exactly, reserved padding
included. Our formatter gets the partition start right and misses only the data-area padding. #12 and #22 lay out
identically despite their different AUs, confirming the class rule.

**Cluster size, decided (Stephen, 2026-11-30):** our smaller clusters stay the default. An embedded driver favours many
small files: on 8 GB, about 1.9 M one-cluster files at 4 KB against 240 K at 32 KB. The formatter's documentation
gives the trade (FAT size and whole-FAT scans, chain hops per cluster) and the build option `FORMAT_SPC_64` for a
user who wants 32 KB clusters, the SD Association's choice. The official reserved-sector count and FAT size
(whether the data area also lands on a boundary) come from the boot sectors, read on the bench with
`SD_dump_mbr_vbr.spin2`.
| U2 | fsck writes all output through a bounded put (`FSCK-FIFO-PUT-UNBOUNDED`) | reconciliation |
| U3 | `sFormat()` reads only decimal digits for a numeric escape (`isp_mem_strings.spin2:286`) | reconciliation |

## 2. Comment and document changes (no binary changes; written from the sealed code)

- Source comments that cite documents the release does not ship (`RELEASE-DOCS-POINT-TO-UNSHIPPED-FORMAT-THEORY`).
- `E_NO_CARD`'s documentation and the demo shell's message: "no card, or a card that does not respond: if a card is
  inserted, power-cycle it" (Q6c, fix 3; on the Edge socket P60 is microSD CS and flash CLK, so no CS-line detector).
- The compilation guide: A1's tier move, and the demo shell's triple declaration of the driver (6f, documented, no
  code change).
- SDSC timeouts: a table of all 128 TAAC values shows the driver's 100 ms–5 s read and 1 s write timeouts are never
  shorter than the spec's ceilings; documented as conservative (6e).
- THEORY-OF-OPERATIONS: E2's retry.
- Footprint figures in the four user docs, measured from the sealed build. Test counts at closeout.

## 3. How the changes interact (design rules the work must keep)

1. **I1 with the init CMD12.** A card left streaming by the boot ROM's flash traffic sends data bytes; a programming
   card holds MISO at `$00`. I1 waits only while the line reads `$00`, then the existing CMD12, then CMD0. Waiting for
   `$FF` would stall to the ceiling on exactly the cards the CMD12 rescues. I1 and I2 are one change.
2. **E1 with the wedge history.** Only a timeout that CMD12 does not recover feeds `card_no_answer` and so
   `E_CARD_WEDGED`. A card the stop recovered is not reported wedged. The single-block path is made to match the
   multi-block read path, which already stops with CMD12.
3. **E2 with U1.** The formatter zeroes through `writeSectorsRaw()`, so E2 makes the aligned format robust on a noisy
   wire. `lastRawSectorCount()` counts a retried block once; the formatter's failure text is checked against it.
4. **S1's reach.** The guard sits on the launch section every first call reaches, and interlocks with the stop-tail
   wait and `reclaimDeadSession()`, so neither runs outside it.
5. **H1–H4 are one function's change,** audited together; H1's baseline rule and H2's sector choice touch the same
   read.
6. **F2 with F1 and seek.** Superseded: F2 is option A, the cap is unchanged (see the table).

### 1.6 Test hooks (compiled out of every shipping build)

| # | Change | Decided by |
|---|---|---|
| T1 | `setTestInitCmd12Polls(n)`: the next init's CMD12 waits up to n bytes (at most 64) for its R1 in place of `INIT_CMD12_R1_POLLS`, and logs every byte it reads, read back with a getter. This sees a reply landing after byte 17 on the real start-up path, which no recording can reach (`WIRE-ITEMS-MEASUREMENT-DESIGN-2026-12-02.md` §3.3 FI_LATE, §9 C6). Shipping builds are expected byte-identical; every TEST_HOOKS build gets a new digest. Baseline: `20e14fc6` | his 12-02 ruling (alter the path only where the recording cannot reach) |

## 4. Tests that change with the code

E2 the multi-block rejection tests, rebuilt on the forced-CRC hook (`DISABLED-MULTIBLOCK-REJECTION-STOP-CMD13-TESTS`)
· U1 the format suite's layout expectations, re-derived · S1 a racing-cog start test · F1 an injected FAT write
failure mid-link, then both FATs agree, the free count matches and fsck finds no lost chain · I1 a re-init during a
write's busy time · A1 forced label and FSInfo read failures · E1 the forced-CRC strand on card 25.

## 5. Order of work

1. **Bench, first, independent of the pass:** the official-formatter experiment. Stephen formats #12 (Samsung GD4QT
   128 GB, AU 16 MB) and #22 (Samsung JD1Y7 128 GB, AU 4 MB), optionally #13 and #25, with the SD Association
   formatter; the bench reads each card's MBR and boot sector and records partition start, reserved sectors, FAT size
   and cluster size. The result checks U1's boundaries.
2. **Desk:** the changes in §1 through audited agents, each changed file through its audit pair; the tests in §4.
3. **Gates, then the seal,** which includes the recorded DEBUG-data gate pass so the flip at Stephen's go is instant.
4. **Certification:** the regression roster and the High-Speed integrity suite on every High-Speed card; the
   CMD0-alone CRC-off measurement (6e) as one of its steps.
5. **Documents** (§2), from the sealed code.
6. **The init's first command, looked at again once the driver is rebuilt** (Stephen, 2026-12-01). On the new bench
   module, cards #24 and #28 answer the init's unconditional CMD12 with a few off-grid bytes (counts 2 and 5,
   `RF_OFF_GRID`, crossing 173; 0 on the 32 MB module at crossing 171), then initialise fully. I1 changes the commands
   just before that CMD12. **Measure:** the certification visit identifies #24, #28, the control #25 and violet with
   the new driver, and compares the init counts with crossings 171 and 173. **Only if they persist:** a desk look at
   sending CMD0 first and the CMD12 stop only when CMD0 gets no clean idle reply (card 34 is why the stop exists),
   put to Stephen as its own question.

**Then the catalog's step 8 (charter §7.5, revised 2026-11-28), its shape decided by Stephen 2026-11-30:** the least
runtime per card, plus the driver's full regression once.
- **The full regression** runs once, at the sealed build, on the two golden cards (violet `$0000_0F14`, Gigastone HE
  8 GB `$0001_B9D5`). It certifies the driver; cards do not repeat it.
- **Per card, about 4–7 minutes with the swap:** a cold swap (power off, card in, power on), identify (PSN check before
  anything writes), format with our formatter, the benchmark at normal speed, and a closing identify. About 30 cards in
  three visits of about ten.
- **High-Speed cards do normal and High-Speed in the same bench run:** one seating carries the High-Speed integrity
  suite (step 5), the normal-speed benchmark and the High-Speed benchmark, so each is inserted once.
- **Dropped from the per-card run:** the canary suites, lifecycle, speed, error injection and the capacity check.
  Behaviours keep accumulating from every run's logs.
- **Targeted additions, one card each (Stephen 2026-11-30, "yes A"):** the suites four open punch entries need run
  in that card's seating only, last, so a wedge costs nothing already gathered: error_injection and multiblock on the
  red Lexar `$3189_9471` (`LEXAR-ERRINJ-FSINFO-STALE`, `MULTIBLOCK-22-RED-LEXAR-READS-FAIL`); the alias sweep and
  mount on the PNY 16 GB `$01CD_5CF5` (`PNY-16GB-ALIAS-SWEEP-AND-BUSY-FOREVER`); crc_validation and error_injection
  on the MAX Endurance `$5BFE_CCD8` (its stall-against-refusal comparison). About 15–20 minutes in all.
- **New cards, if Stephen buys them:** a PNY Elite 64 GB (Phison at SDXC size; about two days) and a Kioxia Exceria
  64 GB (the one maker the catalog lacks; about two weeks) join step 8 when they arrive, with the lean run. #26 "EVO 64" is ruled out
  (dead on every host).
- The five cards the official formatter wrote (#8, #11, #17, #12, #22) are formatted by our formatter in their seating,
  before any writing step; none is used for a writing test before then.
