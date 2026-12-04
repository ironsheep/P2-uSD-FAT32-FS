# SD Card Quick Reference — Canonical 2-Line Designators

Every SD card in the project has a canonical 2-line designator derived from register data and the physical label. This file is the single source of truth **for the designator** — the designator block for each card must be character-for-character identical everywhere it appears (card files, CARD-CATALOG.md, Reference/BENCHMARK-RESULTS.md).

> **It is not the source for the printed label text.** That is mastered in
> [CARD-LABELS.md](CARD-LABELS.md), because label text is read under a microscope
> and hand-entered once, then referenced. Any label wording here is a **cache** of
> the master; `tools/check_card_labels.sh` fails if a single character diverges.
> Register-derived content is unaffected — it is a card property and is read by an
> instrument, not by a person.

**Line 1** — Identity & Filesystem (from CID, CSD, OCR, SCR, MBR registers):
```
<Manufacturer> <ProductName> <CardType> <CapacityGB>GB [<Filesystem>] SD <SpecVersion> rev<Major>.<Minor> SN:<Serial> <Year>/<Month>
```

**Line 2** — Speed & Capabilities (from ACMD13 SD Status + label + SPI):
```
Class <N>, U<N>, V<N>, SPI <Freq> MHz  [<optional notes>]
```

**Note:** Speed class fields on Line 2 currently come from physical label markings. As cards are re-characterized with the updated `SD_card_characterize.spin2` (which now reads ACMD13), Line 2 values will be verified against register data.

---

## Rating A — Video-optimized

### sandisk-sn64g-64gb

**Label:** SanDisk Extreme 64GB U3 A2 microSD XC I V30

```
SanDisk SN64G SDXC 59GB [FAT32] SD 6.x rev8.6 SN:$7E65_0771 2022/11
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

### sandisk-sn128-128gb

**Label:** SanDisk 128GB Nintendo Switch microSD XC I

```
SanDisk SN128 SDXC 119GB [FAT32] SD 6.x rev8.0 SN:F79E34F6 2019/12
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

### lexar-mssd0-64gb

**Label:** Lexar A1 V30 U3 64GB microSD XC (Red card)

```
Lexar MSSD0 SDXC 58GB [FAT32] SD 6.x rev6.1 SN:31899471 2024/11
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

> **Unit `$33549024` is RETIRED** (unreadable since 2026-10-29, `initCardOnly()` error -1). Corrected 2026-12-03: the designator above and the page's CID now carry the in-service unit `$31899471`, read at the catalog identity pass (position 25, 2026-11-29); they used to be the retired unit's. The two units' CSD, OCR and SCR are identical.

### lexar-mssd0-128gb

**Label:** Lexar PLAY A2 128GB microSD XC (Blue card)

```
Lexar MSSD0 SDXC 117GB [FAT32] SD 6.x rev6.1 SN:34490F1E 2025/04
Class 10, U3, A2, V30, SPI 25 MHz  [formatted by P2FMTER]
```

### samsung-jd1y7-128gb

**Label:** Samsung Pro Endurance microSD XC I U3 V30

```
Samsung JD1Y7 SDXC 119GB [FAT32] SD 6.x rev3.0 SN:D27654A6 2025/12
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

### amazon-basics-usd00-64gb

**Label:** Amazon Basics microSD XC I (10) U3 A2 V30

```
Longsys/Lexar USD00 SDXC 58GB [FAT32] SD 6.x rev2.0 SN:$3584_1E2E 2025/07
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

### sandisk-sh32g-32gb

**Label:** SanDisk MAX ENDURANCE microSD HC I U3 V30 (10)

```
SanDisk SH32G SDHC 29GB [FAT32] SD 6.x rev8.0 SN:$5BFE_CCD8 2025/08
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

---

## Rating B — Fast

### samsung-gd4qt-128gb

**Label:** Samsung EVO Select microSD XC I U3

```
Samsung GD4QT SDXC 119GB [FAT32] SD 3.x rev3.0 SN:C0305565 2018/05
Class 10, U3, SPI 25 MHz  [formatted by P2FMTER]
```

### sandisk-aggcf-128gb

**Label:** SanDisk Extreme PRO 128GB microSD XC I V30 U3 A1

```
SanDisk AGGCF SDXC 119GB [FAT32] SD 5.x rev8.0 SN:E05C352B 2017/07
Class 10, U3, A1, V30, SPI 25 MHz  [formatted by P2FMTER]
```

### sandisk-aggce-64gb

**Label:** SanDisk Extreme PRO 64GB microSD XC I V30 U3

```
SanDisk AGGCE SDXC 59GB [FAT32] SD 5.x rev8.0 SN:DD1C1144 2017/03
Class 10, U3, A1, V30, SPI 25 MHz  [formatted by P2FMTER]
```

### gigastone-astc-64gb

**Label:** Gigastone "Camera Plus" microSD XC I, A1 V30 U3 64GB

```
Gigastone ASTC SDXC 58GB [FAT32] SD 6.x rev2.0 SN:00000F14 2023/06
Class 10, U3, A1, V30, SPI 25 MHz  [formatted by P2FMTER]
```

### sandisk-sa16g-16gb

**Label:** SanDisk Industrial microSD HC I, U1 C10, 16GB

```
SanDisk SA16G SDHC 14GB [FAT32] SD 5.x rev8.0 SN:93E9C0A1 2025/11
Class 10, U1, V10, SPI 25 MHz
```

### wd-wx64g-64gb

**Label:** Western Digital WD Purple QD101 microSD XC I U1 (10) 64GB

```
SanDisk WX64G SDXC 59GB [FAT32] SD 6.x rev8.0 SN:$EEBA_D6C0 2024/03
Class 10, U1, A2, V10, SPI 25 MHz  [P2FMTER]
```

### siliconpower-spcc-64gb

**Label:** SP Elite microSD XC UHS-I U1 (10)

```
SharedOEM SPCC SDXC 57GB [FAT32] SD 6.x rev0.7 SN:00940105 2025/07
Class 10, U3, A1, V30, SPI 25 MHz  [P2FMTER]
```

**STATUS:** not blocked. The 2026-08-24 capability census (CARD-STATE.md, PSN `$00940105`) records the card negotiating high speed with its 32 KB read-only verify passing, error 0, and its [card file](siliconpower-spcc-64gb.md) records the mount passing and the CMD18 benchmark.

---

## Rating C — Standard

### gigastone-00000-32gb

**Label:** Gigastone 32GB microSD HC I A1 U1 (10)

```
Gigastone 00000 SDHC 29GB [FAT32] SD 6.x rev0.0 SN:000001C9 2023/07
Class 10, U1, A1, V10, SPI 25 MHz  [formatted by P2FMTER]
```

### gigastone-00000-8gb

**Label:** Gigastone 10x High Endurance 8GB MLC microSD HC I U1

```
Gigastone 00000 SDHC 7GB [FAT32] SD 5.x rev0.0 SN:0001B9D5 2021/09
Class 10, U1, V10, SPI 25 MHz  [formatted by P2FMTER]
```

### gigastone-sd16g-16gb

**Label:** Gigastone 10x High Endurance 16GB MLC microSD HC I U3 V30 4K

```
Budget OEM SD16G SDHC 14GB [FAT32] SD 5.x rev2.0 SN:000003FB 2025/02
Class 10, U1, V10, SPI 25 MHz  [formatted by P2FMTER]
```

### kingston-sd8gb-8gb

**Label:** Kingston 8GB microSD HC I ui (10) "Taiwan" F(c)o

```
Kingston SD8GB SDHC 7GB [FAT32] SD 3.x rev3.0 SN:43F65DC9 2015/04
Class 10, U1, SPI 25 MHz
```

### sandisk-su08g-8gb

**Label:** microSD HC 8GB (4) - Chinese text, no brand - Card #1

```
SanDisk SU08G SDHC 7GB [FAT32] SD 3.x rev8.0 SN:0AA81F11 2010/10
Class 4, SPI 25 MHz
```

### samsung-00000-8gb

**Label:** Unlabeled 8GB microSD (Chinese text/no brand) - Card #2

```
Samsung 00000 SDHC 7GB [FAT16] SD 3.x rev1.0 SN:D9FB539C 2014/08
Class 6, SPI 25 MHz
```

### sandisk-ss08g-8gb

**Label:** SanDisk 8GB (4) microSD HC, Made in Taiwan

```
SanDisk SS08G SDHC 7GB [FAT32] SD 3.x rev3.0 SN:DAAEE8AD 2015/09
Class 4, SPI 25 MHz
```

---

## Rating D — Limited

### pny-sd16g-16gb

**Label:** PNY 16GB microSD HC I

```
Phison SD16G SDHC 14GB [FAT32] SD 3.x rev3.0 SN:$01CD_5CF5 2018/08
Class 4, U0, V0, SPI 25 MHz  [P2FMTER]
```

---

### Sony SR-16UY 16GB (Phison)

**Label:** Sony 16GB microSD HC (10) i U3 SR-16D, Made in Taiwan

```
Phison SD16G SDHC 14GB [FAT32] SD 4.x rev3.0 SN:DA00094B 2016/10
Class 10, U3, V0, SPI 25 MHz
```

---

## Rating E — SDSC (counterfeit class)

### lerdisk-asdfg-1gb

**Label:** microSD 1GB Class 4 — "Lerdisk" (suspected counterfeit; silicon PNM `"asdfg"`)

```
Unknown asdfg SDSC 960MB [FAT32] SD 1.x rev2.2 SN:$0000_01F4 2025/12
Class 10, U1, V0, SPI 21 MHz  [P2FMTER]
```

> SPI detuned by probe-fix (CSD claims 25 MHz; settled 21.875 MHz @ sysclk 350, 20.833 MHz @ sysclk 250). `cardWarnings() = $04` (`CW_NO_DATA_CRC`). Counterfeit classifier score 15.

---

### cloudisk-asdfg-2gb

**Label:** microSD 2GB Class 4 — "Cloudisk" (confirmed counterfeit; silicon PNM `"asdfg"`, silicon twin of the Lerdisk)

```
Unknown asdfg SDSC 1GB [FAT32] SD 1.x rev2.2 SN:$0000_1680 2025/11
Class 4, U0, V0, SPI 21 MHz  [P2FMTER]
```

> Silicon twin of the Lerdisk: same CID layout, sequential MDT and PSN, same probe-settled SPI ceiling, same dummy-CRC handling, same Edge-socket wedge (fixed in v1.8.0; the External-only restriction was withdrawn 2026-08-20 and this card runs clean in both sockets). `cardWarnings() = $04` (`CW_NO_DATA_CRC`). Counterfeit classifier score 12-16. See `cloudisk-asdfg-2gb.md`.

---

### sandisk-su01g-1gb

**Label:** microSD 1GB — SanDisk Industrial SU series

```
SanDisk SU01G SDSC 1GB SD 2.0 rev8.0 SN:$006C_D5B2 2007/06
Class 2, U0, V0, SPI 25 MHz
```

> Legitimate SDSC silicon (June 2007), unlike the two `asdfg` cards above — it sits in Rating E for its CSD v1.0 architecture, not for counterfeit indicators. **Not in our physical possession** (customer's card, Italy), so it cannot be re-run; entries for it are historical.

---

## Re-characterization Status

Cards that need to be re-run through the updated `SD_card_characterize.spin2` to get verified ACMD13 data for Line 2:

| Card | ACMD13 Status | Line 2 Source | Benchmark |
|------|:---:|---|:---:|
| sandisk-sn64g-64gb | **verified** | ACMD13 (Class 10, U3, A2, V30) | 350+250 (re-run) |
| sandisk-sn128-128gb | **verified** | ACMD13 (Class 10, U3, A2, V30) | 350+250 |
| lexar-mssd0-64gb | **verified** | ACMD13 (Class 10, U3, A2, V30) — label says A1; the in-service unit SN:31899471 reads the same at the 2026-11-29 identity pass (the earlier characterization read the retired unit SN:33549024) | 350+250 |
| lexar-mssd0-128gb | **verified** | ACMD13 (Class 10, U3, A2, V30) | 350+250 |
| samsung-gd4qt-128gb | **verified** | ACMD13 (Class 10, U3, V0, no application class) — both units, SN:C0305565 (position 13) and SN:4AC85F42 (position 12), read the same at the identity pass | 350+250 |
| sandisk-aggcf-128gb | **verified** | ACMD13 (Class 10, U3, V30, A1) — label prints A1 and the card reports A1 (corrected 2026-12-03; this row used to say no application class) | 350+250 |
| sandisk-aggce-64gb | **verified** | ACMD13 (Class 10, U3, V30, A1) — label does not print A1; the card reports it (corrected 2026-12-03) | 350+250 |
| gigastone-astc-64gb | **verified** | ACMD13 (Class 10, U3, V30, A1) — label prints A1 and the card reports A1 (corrected 2026-12-03; this row used to say no application class) | 350+250 |
| sandisk-sa16g-16gb | **verified** | ACMD13 (Class 10, U1, V10) — V10 not on label | 350+250 |
| gigastone-00000-32gb | **verified** | ACMD13 (Class 10, U1, V10, A1) — V10 not on label; label prints A1 and the card reports A1 (corrected 2026-12-03; this row used to say no application class) | — |
| gigastone-00000-8gb | **verified** | ACMD13 (Class 10, U1, V10) — Class 10, V10 not on label | — |
| gigastone-sd16g-16gb | **verified** | ACMD13 (Class 10, U1, V10) — label claims U3/V30! | 350+250 |
| kingston-sd8gb-8gb | **verified** | ACMD13 (Class 10, U1, V0) — U1 not on label | — |
| sandisk-su08g-8gb | **verified** | ACMD13 (Class 4, U0, V0) | — |
| samsung-00000-8gb | **verified** | ACMD13 (Class 6, U0, V0) — FAT16, format failed | — |
| sandisk-ss08g-8gb | **verified** | ACMD13 (Class 4, U0, V0) | — |
| pny-sd16g-16gb | **verified** | ACMD13 (Class 4, U0, V0) | 350+250 |
| wd-wx64g-64gb | **verified** | ACMD13 (Class 10, U1, A2, V10) | 350+250 |
| siliconpower-spcc-64gb | **verified** | ACMD13 (Class 10, U3, A1, V30) as printed by the March 2026 characterization tool (`SD_card_characterize_260305-185139.log:289`); the 2026-12-01 identify log's L2 line gives Class 10, U3, V30 and does not print the application class, and no SD-status byte dump exists for this unit (A1 not re-read) — label says U1 | **--** |
| samsung-jd1y7-128gb | **verified** | ACMD13 (Class 10, U3, A2, V30) | 350+250 |
| amazon-basics-usd00-64gb | **verified** | ACMD13 (Class 10, U3, A2, V30) | 350+250 |
| sandisk-sh32g-32gb | **verified** | ACMD13 (Class 10, U3, A2, V30) | 350+250 |
| lerdisk-asdfg-1gb | **verified** | ACMD13 (Class 10, U1, V0) — label claims Class 4; counterfeit class | 350@22M+250@21M |
| phison-sd16g-16gb-sony | **verified** | ACMD13 (Class 10, U3, V0) — label prints U3 and the card reports U3 (corrected 2026-12-03; this row said U0 from a wrong SD-status dump, see `phison-sd16g-16gb-sony.md`) | — |

**Where the label and the ACMD13 reading disagree, both are recorded and neither is picked** (Lexar Red: label A1, card A2; Gigastone 16 GB: label U3/V30, card U1/V10; Silicon Power: label U1, card U3; Lerdisk: label Class 4, card Class 10; Samsung EVO Select 32 GB: label U3, card U1; Maxell NCard: label C2, card Class 4). Corrected 2026-12-03: the SanDisk Extreme PRO 128 GB, Gigastone Camera Plus 64 GB and Gigastone 32 GB read A1, which agrees with their labels, and the Sony reads U3, which agrees with its label; this paragraph used to list all four as disagreeing.

**ACMD13 readings of the census-only units, from the catalog identity pass (driver v1.8.0 pre-release, source a94bec20, 2026-11-29; the 2026-08-24 census did not read SD status):** Lexar Silver Plus `$300ED3B0` (position 01, rerun on fd5c66c5 2026-12-01) and `$300ED10C` (06): Class 10, U3, V30, A2; Gigastone Camera Plus 32 GB `$000001C7` (10): Class 10, U1, V10, A1; Samsung EVO Select 128 GB `$4AC85F42` (12) and its twin `$C0305565` (13): Class 10, U3, V0, no application class; PNY Panasonic `$DADBEF2C` (18): Class 4, U0, V0, no application class; Samsung EVO Select 32 GB (21): Class 10, U1, V0, no application class; Maxell NCard (23): Class 4, U0, V0, no application class; Cloudisk `$00019B39` (27): Class 4, U0, V0, no application class; SanDisk Ultra 32 GB (35): Class 10, U0, V0, no application class. Each is decoded from SD-status bytes 8, 14 (high nibble), 15 and 21 (low nibble) of `tools/logs/catalog/_identity/pos-NN/census.log` REG-SDSTAT-LO. **No SD-status reading exists** for the dead Samsung EVO 64 GB (position 26, never initialised) or Cloudisk `$00001680` (24) and Silicon Power (28), which did not initialise at the pass; their identify logs (2026-12-01) print only the L2 classes (Class 4, U0, V0 and Class 10, U3, V30), not the application class.

---

*Created: 2026-02-15*
*Cards: 23 in the re-characterization table above; the uncharacterized section below adds the census-only cards, and the census (CARD-STATE.md) covers 35 units.*

## Uncharacterized — capability census only, no throughput rating

Added 2026-08-24. These carry **measured capability and identity but no throughput**,
because the census is read-only. They are deliberately **not** given a rating letter:
a rating is a throughput claim and none was measured.

### lexar-lx128-128gb

**Label:** Lexar Silver Plus 128GB

```
Lexar LX128 SDXC 117GB [FAT32] SD 6.x rev2.2 SN:$300E_D3B0 2026/02
```

### lexar-lx128-128gb-D10C

**Label:** Lexar Silver Plus 128GB

```
Lexar LX128 SDXC 117GB [FAT32] SD 6.x rev2.2 SN:$300E_D10C 2026/02
```

### maxell-ncard-4gb

**Label:** Maxell microSD HC 4GB C2

```
Maxell NCard SDHC 3GB [???] SD 3.x rev1.0 SN:$0000_058F 2010/08
```

### samsung-gb1qt-32gb

**Label:** Samsung 32GB EVO Select microSD HC I U3

```
Samsung GB1QT SDHC 29GB [FAT32] SD 6.x rev3.0 SN:$5597_6740 2020/03
```

### sandisk-sl32g-32gb

**Label:** SanDisk Ultra 32GB microSD HC I C10

```
SanDisk SL32G SDHC 29GB [FAT32] SD 3.x rev8.0 SN:$4369_4009 2016/11
```

### gigastone-00000-32gb-01C7

**Label:** Gigastone 32GB microSD HC I A1 U1 (10)

```
Gigastone 00000 SDHC 29GB SD 6.x rev0.0 SN:$0000_01C7 2023/07
```

*Unmarked twin of `$0000_01C9`; filesystem not recorded (census is read-only on identity and capability).*

### samsung-gd4qt-128gb-5F42

**Label:** Samsung EVO Select microSD XC I U3

```
Samsung GD4QT SDXC 119GB SD 3.x rev3.0 SN:$4AC8_5F42 2018/05
```

*Twin of `$C0305565`; filesystem not recorded here. The serial discrepancy in CARD-LABELS.md is settled (2026-12-03): the `samsung-gd4qt-128gb.md` page's registers are the twin's, and its designator now says so.*

### pny-sd16g-16gb-EF2C

**Label:** PNY 16GB microSD HC I

```
Panasonic SD16G SDHC 14GB SD 6.x rev6.0 SN:$DADB_EF2C 2018/08
```

*Second PNY unit, Panasonic silicon (MID `$01`), not the Phison `$27` unit `$01CD5CF5`; filesystem not recorded.*

### cloudisk-asdfg-2gb-9B39

**Label:** microSD 2GB Class 4 — "Cloudisk"

```
Unknown asdfg SDSC 1GB SD 1.x rev2.2 SN:$0001_9B39 2025/11
```

*Second Cloudisk unit (counterfeit, dummy data-block CRC, `cardWarnings() = $04`); filesystem not recorded.*

### samsung-evo-64gb-faulty

**Label:** Samsung EVO 64GB

```
identity unreadable -- all-zero CID, stage-1 SCR failure
```
