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
Lexar MSSD0 SDXC 58GB [FAT32] SD 6.x rev6.1 SN:33549024 2024/11
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

> **Unit `$33549024` is RETIRED** (unreadable since 2026-10-29, `initCardOnly()` error -1; the designator above and the page's registers were read from it). The unit in service is `$31899471`, which owes a census row and has none.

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
Class 10, U3, V30, SPI 25 MHz  [formatted by P2FMTER]
```

### sandisk-aggce-64gb

**Label:** SanDisk Extreme PRO 64GB microSD XC I V30 U3

```
SanDisk AGGCE SDXC 59GB [FAT32] SD 5.x rev8.0 SN:DD1C1144 2017/03
Class 10, U3, V30, SPI 25 MHz  [formatted by P2FMTER]
```

### gigastone-astc-64gb

**Label:** Gigastone "Camera Plus" microSD XC I, A1 V30 U3 64GB

```
Gigastone ASTC SDXC 58GB [FAT32] SD 6.x rev2.0 SN:00000F14 2023/06
Class 10, U3, V30, SPI 25 MHz  [formatted by P2FMTER]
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
Class 10, U1, V10, SPI 25 MHz  [formatted by P2FMTER]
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
| lexar-mssd0-64gb | **verified** | ACMD13 (Class 10, U3, A2, V30) — label says A1; read from unit SN:33549024, now retired (in service: SN:31899471) | 350+250 |
| lexar-mssd0-128gb | **verified** | ACMD13 (Class 10, U3, A2, V30) | 350+250 |
| samsung-gd4qt-128gb | **verified** | ACMD13 (Class 10, U3, V0) — different unit SN:4AC85F42 | 350+250 |
| sandisk-aggcf-128gb | **verified** | ACMD13 (Class 10, U3, V30, no application class) — label prints A1 | 350+250 |
| sandisk-aggce-64gb | **verified** | ACMD13 (Class 10, U3, V30) | 350+250 |
| gigastone-astc-64gb | **verified** | ACMD13 (Class 10, U3, V30, no application class) — label prints A1 | 350+250 |
| sandisk-sa16g-16gb | **verified** | ACMD13 (Class 10, U1, V10) — V10 not on label | 350+250 |
| gigastone-00000-32gb | **verified** | ACMD13 (Class 10, U1, V10, no application class) — V10 not on label; label prints A1 | — |
| gigastone-00000-8gb | **verified** | ACMD13 (Class 10, U1, V10) — Class 10, V10 not on label | — |
| gigastone-sd16g-16gb | **verified** | ACMD13 (Class 10, U1, V10) — label claims U3/V30! | 350+250 |
| kingston-sd8gb-8gb | **verified** | ACMD13 (Class 10, U1, V0) — U1 not on label | — |
| sandisk-su08g-8gb | **verified** | ACMD13 (Class 4, U0, V0) | — |
| samsung-00000-8gb | **verified** | ACMD13 (Class 6, U0, V0) — FAT16, format failed | — |
| sandisk-ss08g-8gb | **verified** | ACMD13 (Class 4, U0, V0) | — |
| pny-sd16g-16gb | **verified** | ACMD13 (Class 4, U0, V0) | 350+250 |
| wd-wx64g-64gb | **verified** | ACMD13 (Class 10, U1, A2, V10) | 350+250 |
| siliconpower-spcc-64gb | **verified** | ACMD13 (Class 10, U3, A1, V30) — label says U1 | **--** |
| samsung-jd1y7-128gb | **verified** | ACMD13 (Class 10, U3, A2, V30) | 350+250 |
| amazon-basics-usd00-64gb | **verified** | ACMD13 (Class 10, U3, A2, V30) | 350+250 |
| sandisk-sh32g-32gb | **verified** | ACMD13 (Class 10, U3, A2, V30) | 350+250 |
| lerdisk-asdfg-1gb | **verified** | ACMD13 (Class 10, U1, V0) — label claims Class 4; counterfeit class | 350@22M+250@21M |
| phison-sd16g-16gb-sony | **verified** | ACMD13 (UHS grade U0) — label prints U3 | — |

**Where the label and the ACMD13 reading disagree, both are recorded and neither is picked** (Lexar Red, SanDisk Extreme PRO 128 GB, Gigastone Camera Plus 64 GB, Gigastone 32 GB, Gigastone 16 GB, Silicon Power, Lerdisk, Sony). **No ACMD13 reading is recorded** for these units, because the capability census does not read it: Lexar Silver Plus `$300ED3B0` and `$300ED10C`, Maxell NCard, Samsung EVO Select 32 GB, SanDisk Ultra 32 GB, Samsung EVO Select 128 GB `$4AC85F42` (the reading above is attributed to it by this table but is an open discrepancy against its twin's page), Cloudisk `$00019B39`, Gigastone 32 GB `$000001C7`, PNY Panasonic `$DADBEF2C`.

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

*Twin of `$C0305565`; filesystem not recorded here. See the open serial discrepancy in CARD-LABELS.md.*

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
