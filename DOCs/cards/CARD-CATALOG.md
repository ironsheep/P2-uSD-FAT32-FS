# SD Card Catalog

This catalog documents SD cards tested with the P2 SD card driver. Cards are characterized using the `SD_card_characterize.spin2` diagnostic tool. Each card has a dedicated page in [DOCs/cards/](cards/) with full register dumps, field decodes, and test results.

![The test cards in their four numbered holders, positions 1 to 40](card-catalog.jpg)

*The cards we test, in four holders numbered 1–10, 11–20, 21–30 and 31–40. In each holder, positions 1–5 run down the
left column, and 6–10 run up the right column, whose cards sit upside down (position 6 is at the bottom right). The numbers are the `#` column of the tables in [Registers of all 35 cards](#registers-of-all-35-cards-identity-pass-driver-v180-2026-11-29).*

---

## Register Field Reference

This section documents ALL fields available from SD card registers and indicates which are actively used by the driver.

- **[USED]** = Field is actively used by the driver for operation
- **[INFO]** = Informational only - available but not used by driver

### CID Register (Card Identification) - 16 bytes

| Field | Bits | Size | Usage | Description |
|-------|------|------|-------|-------------|
| MID | [127:120] | 8 bits | [INFO] | Manufacturer ID - recorded for card identification; does not affect driver operation |
| OID | [119:104] | 16 bits | [INFO] | OEM/Application ID (2 ASCII chars) |
| PNM | [103:64] | 40 bits | [INFO] | Product Name (5 ASCII chars) |
| PRV | [63:56] | 8 bits | [INFO] | Product Revision (BCD: major.minor) |
| PSN | [55:24] | 32 bits | [INFO] | Product Serial Number |
| MDT | [19:8] | 12 bits | [INFO] | Manufacturing Date (year + month) |
| CRC7 | [7:1] | 7 bits | [INFO] | CRC checksum |

**Driver Usage:** MID is read and exposed via `getManufacturerID()` for card identification only. The driver applies **no manufacturer-specific behavior** — SPI speed is `min(TRAN_SPEED, 25 MHz)` for every card regardless of brand.

> **Note (audited 2026-05-18):** Earlier revisions of this catalog and the driver comments claimed MID `$27` (Phison/PNY) triggered a 20 MHz SPI cap. This was never implemented — it originated as an early-2026 *proposal*. Characterization showed every Phison/`$27` card runs reliably at 25 MHz, so the per-brand speed cap was evaluated and **deliberately not adopted**. The stale claims were removed.

### CSD Register (Card Specific Data) - 16 bytes

| Field | Bits | Size | Usage | Description |
|-------|------|------|-------|-------------|
| CSD_STRUCTURE | [127:126] | 2 bits | **[USED]** | CSD version: 0=v1.0 (SDSC), 1=v2.0 (SDHC/SDXC) |
| TAAC | [119:112] | 8 bits | **[USED]** | Data read access time-1 (for timeout calculation) |
| NSAC | [111:104] | 8 bits | **[USED]** | Data read access time-2 in CLK cycles |
| TRAN_SPEED | [103:96] | 8 bits | **[USED]** | Max data transfer rate (determines SPI clock) |
| CCC | [95:84] | 12 bits | [INFO] | Card Command Classes supported |
| READ_BL_LEN | [83:80] | 4 bits | [INFO] | Max read data block length (always 9=512 bytes) |
| READ_BL_PARTIAL | [79] | 1 bit | [INFO] | Partial blocks for read allowed |
| WRITE_BLK_MISALIGN | [78] | 1 bit | [INFO] | Write block misalignment |
| READ_BLK_MISALIGN | [77] | 1 bit | [INFO] | Read block misalignment |
| DSR_IMP | [76] | 1 bit | [INFO] | DSR implemented |
| **CSD v1.0 only (SDSC):** |
| C_SIZE | [73:62] | 12 bits | **[USED]** | Device size (SDSC capacity calculation) |
| VDD_R_CURR_MIN | [61:59] | 3 bits | [INFO] | Max read current @ VDD min |
| VDD_R_CURR_MAX | [58:56] | 3 bits | [INFO] | Max read current @ VDD max |
| VDD_W_CURR_MIN | [55:53] | 3 bits | [INFO] | Max write current @ VDD min |
| VDD_W_CURR_MAX | [52:50] | 3 bits | [INFO] | Max write current @ VDD max |
| C_SIZE_MULT | [49:47] | 3 bits | **[USED]** | Device size multiplier (SDSC capacity) |
| **CSD v2.0 only (SDHC/SDXC):** |
| C_SIZE | [69:48] | 22 bits | **[USED]** | Device size (capacity = (C_SIZE+1) × 512KB) |
| **Common fields (both versions):** |
| ERASE_BLK_EN | [46] | 1 bit | [INFO] | Erase single block enable |
| SECTOR_SIZE | [45:39] | 7 bits | [INFO] | Erase sector size |
| WP_GRP_SIZE | [38:32] | 7 bits | [INFO] | Write protect group size |
| WP_GRP_ENABLE | [31] | 1 bit | [INFO] | Write protect group enable |
| R2W_FACTOR | [28:26] | 3 bits | **[USED]** | Write speed factor (write time = read time × 2^R2W) |
| WRITE_BL_LEN | [25:22] | 4 bits | [INFO] | Max write data block length |
| WRITE_BL_PARTIAL | [21] | 1 bit | [INFO] | Partial blocks for write allowed |
| FILE_FORMAT_GRP | [15] | 1 bit | [INFO] | File format group |
| COPY | [14] | 1 bit | [INFO] | Copy flag |
| PERM_WRITE_PROTECT | [13] | 1 bit | [INFO] | Permanent write protection |
| TMP_WRITE_PROTECT | [12] | 1 bit | [INFO] | Temporary write protection |
| FILE_FORMAT | [11:10] | 2 bits | [INFO] | File format |
| CRC7 | [7:1] | 7 bits | [INFO] | CRC checksum |

**Driver Usage:**
- CSD_STRUCTURE determines SDSC vs SDHC/SDXC capacity formulas
- TRAN_SPEED calculates maximum SPI clock frequency
- TAAC/NSAC/R2W_FACTOR calculate read/write timeouts (SDSC only)
- C_SIZE + multipliers calculate card capacity in sectors

### SCR Register (SD Configuration) - 8 bytes

| Field | Bits | Size | Usage | Description |
|-------|------|------|-------|-------------|
| SCR_STRUCTURE | [63:60] | 4 bits | [INFO] | SCR structure version |
| SD_SPEC | [59:56] | 4 bits | **[USED]** | SD Physical Layer spec version |
| DATA_STAT_AFTER_ERASE | [55] | 1 bit | [INFO] | Data status after erase |
| SD_SECURITY | [54:52] | 3 bits | [INFO] | CPRM security support |
| SD_BUS_WIDTHS | [51:48] | 4 bits | [INFO] | DAT bus widths supported (bit 0=1-bit, bit 2=4-bit) |
| SD_SPEC3 | [47] | 1 bit | [INFO] | SD spec 3.0 support |
| EX_SECURITY | [46:43] | 4 bits | [INFO] | Extended security support |
| SD_SPEC4 | [42] | 1 bit | [INFO] | SD spec 4.0 support |
| SD_SPECX | [41:38] | 4 bits | [INFO] | SD spec 5.x/6.x/7.x indicator |
| CMD_SUPPORT | [36:32] | 5 bits | [INFO] | Command support bits (SD 9.10 Table 5-17): bit 32 CMD20 Speed Class Control, bit 33 CMD23 Set Block Count, bit 34 CMD48/49 Extension Register single block, bit 35 CMD58/59 Extension Register multi-block, bit 36 ACMD53/54 Secure Receive / Secure Send (Table 5-23) |

**Reading the version.** The Physical Layer version is the combination SD_SPEC / SD_SPEC3 / SD_SPEC4 / SD_SPECX (SD 9.10 Table 5-19): 0/0/0/0 is 1.01, 1/0/0/0 is 1.10, 2/0/0/0 is 2.00, 2/1/0/0 is 3.0X, 2/1/1/0 is 4.XX, and 2/1/0-or-1/1 is 5.XX, with SD_SPECX 2 giving 6.XX. A card that supports no Version 4.XX function may clear SD_SPEC4 while setting SD_SPECX, so SD_SPEC4 = 0 does not mean the version is below 4. The demo shell's version label (`getSDSpecVersion` in `SD_demo_shell.spin2`) stops at SD_SPEC4 = 0 and prints "SD 3.x" for such a card; the SCR decode is the record.

**Driver Usage:** SD_SPEC determines High Speed (CMD6) support availability.

### OCR Register (Operating Conditions) - 4 bytes

| Field | Bits | Size | Usage | Description |
|-------|------|------|-------|-------------|
| Power Up Status | [31] | 1 bit | [INFO] | Card power up status (1=ready) |
| CCS | [30] | 1 bit | **[USED]** | **CRITICAL** - Card Capacity Status |
| UHS-II Status | [29] | 1 bit | [INFO] | UHS-II card status |
| S18A | [24] | 1 bit | [INFO] | Switching to 1.8V accepted |
| Voltage Window | [23:15] | 9 bits | [INFO] | Supported voltage range (2.7V-3.6V) |

**Driver Usage:** CCS bit is **CRITICAL** - determines addressing mode:
- CCS=0: SDSC byte addressing (sector << 9)
- CCS=1: SDHC/SDXC block addressing (sector number directly)

### Summary: Fields Used by Driver

| Register | Field | Purpose |
|----------|-------|---------|
| CSD | CSD_STRUCTURE | SDSC vs SDHC/SDXC formulas |
| CSD | TRAN_SPEED | SPI clock frequency |
| CSD | TAAC | Read timeout (SDSC) |
| CSD | NSAC | Read timeout (SDSC) |
| CSD | R2W_FACTOR | Write timeout calculation |
| CSD | C_SIZE | Capacity calculation |
| CSD | C_SIZE_MULT | Capacity calculation (SDSC) |
| SCR | SD_SPEC | High Speed (CMD6) support |
| OCR | CCS | **Addressing mode** (byte vs block) |

---

## Summary Table

> **Label text is not mastered here.** The `Label` column is a **cache** of
> [CARD-LABELS.md](CARD-LABELS.md), kept inline because this table has to be
> scannable at a glance. Edit the master, never this column;
> `tools/check_card_labels.sh` fails if a single character diverges.


**Speed Rating Key** (based on register values, not marketing claims):
- **A** = Video-optimized (CCC=$DB7 with Classes 1+11 for sustained writes)
- **B** = Fast (Premium brand, SD 4.xx spec, 25 MHz)
- **C** = Standard (SD 3.0x spec, 25 MHz)

> **The A to E letters were assigned before the SCR versions were re-decoded** (2026-11-16, SD 9.10 Table 5-19) and have not been re-derived. Several cards rated B and C carry a newer version than the key names: the SanDisk Extreme PRO pair and the SanDisk Industrial are 5.xx (rated B), the Gigastone Camera Plus 64 GB is 6.xx (rated B), and the Gigastone 8 GB and 16 GB are 5.xx and the Gigastone 32 GB is 6.xx (rated C). The letters are historical ratings, not a version ranking.
- **D** = Limited (markedly low *measured* internal throughput, e.g. < 100 KB/s; runs at 25 MHz like every card — the card's own controller, not the SPI bus, is the bottleneck)
- **E** = SDSC class (CSD v1.0, pre-2010 architecture, recommend ≤ 12.5 MHz)

> **Note (audited 2026-05-18):** Rating **D** previously read "MID $27 triggers 20 MHz SPI limit." That MID-based SPI derate was never implemented in the driver and has been removed (see Driver Usage note above). **D** is now defined by measured throughput.

| Card ID | Label (what is printed on the card) | Manufacturer | Product | Capacity | Speed | Test Status |
|---------|-------------------------------------|-------------|---------|----------|:-----:|-------------|
| SanDisk_SN64G_8.6_7E650771_202211 | SanDisk Extreme 64GB U3 A2 microSD XC I V30 | SanDisk ($03) | SN64G | 64 GB | **A** | PASS |
| SanDisk_SN128_8.0_F79E34F6_201912 | SanDisk 128GB Nintendo Switch microSD XC I | SanDisk ($03) | SN128 | 128 GB | **A** | PASS |
| Longsys/Lexar_MSSD0_6.1_33549024_202411 | Lexar A1 V30 U3 64GB microSD XC (Red card) | Lexar (Longsys $AD) | MSSD0 | 64 GB | **A** | PASS — **unit `$33549024` is RETIRED** (unreadable since 2026-10-29, `initCardOnly()` error -1); the unit in service is `$31899471` (identity pass position 25, 2026-11-29; its census row is in the generated register table below). Corrected 2026-12-03: the page's designator and CID now carry the in-service unit's; they were the retired unit's. CSD, OCR and SCR are identical on both units. The Card ID in this row still names the retired unit |
| $C9_MSSD0_6.1_34490F1E_202504 | Lexar PLAY A2 128GB microSD XC (Blue card) | **$C9 — NOT Longsys** (suspected BIWIN; measured, not decoded to a name) | MSSD0 | 128 GB | **A** | PASS |
| Samsung_JD1Y7_3.0_D27654A6_202512 | Samsung Pro Endurance microSD XC I U3 V30 | Samsung ($1B) | JD1Y7 | 128 GB | **A** | PASS |
| Samsung_GD4QT_3.0_C0305565_201805 | Samsung EVO Select microSD XC I U3 | Samsung ($1B) | GD4QT | 128 GB | **B** | PASS |
| SanDisk_AGGCF_8.0_E05C352B_201707 | SanDisk Extreme PRO 128GB microSD XC I V30 U3 A1 | SanDisk ($03) | AGGCF | 128 GB | **B** | PASS |
| SanDisk_AGGCE_8.0_DD1C1144_201703 | SanDisk Extreme PRO 64GB microSD XC I V30 U3 | SanDisk ($03) | AGGCE | 64 GB | **B** | PASS |
| GigastoneOEM_ASTC_2.0_00000F14_202306 | Gigastone "Camera Plus" microSD XC I, A1 V30 U3 64GB | Gigastone (OEM $12) | ASTC | 64 GB | **B** | PASS |
| SanDisk_SA16G_8.0_93E9C0A1_202511 | SanDisk Industrial microSD HC I, U1 C10, 16GB | SanDisk ($03) | SA16G | 16 GB | **B** | PASS |
| Transcend_00000_0.0_000001C9_202307 | Gigastone 32GB microSD HC I A1 U1 (10) | Gigastone (Transcend $74) | 00000 | 32 GB | **C** | PASS |
| Unknown_00000_0.0_0001B9D5_202109 | Gigastone 10x High Endurance 8GB MLC microSD HC I U1 | Gigastone (Shared OEM $9F) | 00000 | 8 GB | **C** | PASS |
| BudgetOEM_SD16G_2.0_000003FB_202502 | Gigastone 10x High Endurance 16GB MLC microSD HC I U3 V30 4K | Gigastone (Budget OEM $00) | SD16G | 16 GB | **C** | PASS |
| Kingston_SD8GB_3.0_43F65DC9_201504 | Kingston 8GB microSD HC I ui (10) "Taiwan" F(c)o | Kingston ($41) | SD8GB | 8 GB | **C** | PASS |
| SanDisk_SU08G_8.0_0AA81F11_201010 | microSD HC 8GB (4) - Chinese text, no brand - Card #1 | Unknown (claims SanDisk $03) - **suspect counterfeit, needs re-characterization** | SU08G | 8 GB | **C** | PASS |
| Samsung_00000_1.0_D9FB539C_201408 | Unlabeled 8GB microSD (Chinese text/no brand) - Card #2 | **LIKELY COUNTERFEIT** — Samsung MID `$1B` with placeholder PNM `"00000"` (brand/PNM mismatch) | 00000 | 8 GB | **C** | PASS |
| SanDisk_SS08G_3.0_DAAEE8AD_201509 | SanDisk 8GB (4) microSD HC, Made in Taiwan | SanDisk ($03) - Taiwan | SS08G | 8 GB | **C** | PASS |
| SharedOEM_SPCC_0.7_00940105_202507 | SP Elite microSD XC UHS-I U1 (10) | Silicon Power (Shared OEM $9F) | SPCC | 64 GB | **A** | PASS |
| Longsys/Lexar_USD00_2.0_35841E2E_202507 | Amazon Basics microSD XC I (10) U3 A2 V30 | Amazon Basics (Longsys $AD) | USD00 | 64 GB | **A** | PASS |
| SanDisk_SH32G_8.0_5BFECCD8_202508 | SanDisk MAX ENDURANCE microSD HC I U3 V30 (10) | SanDisk ($03) | SH32G | 32 GB | **A** | PASS |
| SanDisk_WX64G_8.0_EEBAD6C0_202403 | Western Digital WD Purple QD101 microSD XC I U1 (10) 64GB | SanDisk ($03) — WD subsidiary | WX64G | 64 GB | **A** | PASS |
| Phison_SD16G_3.0_01CD5CF5_201808 | PNY 16GB microSD HC I | PNY (Phison $27) | SD16G | 16 GB | **D** | PASS |
| Phison_SD16G_3.0_DA00094B_201610 | Sony 16GB microSD HC (10) i U3 SR-16D, Made in Taiwan | Sony (Phison $27) - Taiwan | SD16G | 16 GB | **D** | PASS |
| SanDisk_SU01G_8.0_006CD5B2_200706 | microSD 1GB — SanDisk Industrial SU series | SanDisk ($03) — Industrial SDSC | SU01G | 1 GB | **E** | **FAIL** (v1.5.1, 350 MHz) |
| Unknown_asdfg_2.2_000001F4_202512 | microSD 1GB Class 4 — "Lerdisk" | **CONFIRMED COUNTERFEIT** — MID $05 unknown, PNM "asdfg" (label "Lerdisk") | asdfg | 1 GB | **E (FAIL) / X (PASS 25/25)** | **Both sockets** (v1.8.0). The Edge-socket restriction was withdrawn 2026-08-20: #3240 is fixed at card init and this card now runs the Edge reproducer clean (mount 45/45, raw 14/14). Historical: External passed all 25 suites 467/467. See lerdisk-asdfg-1gb.md. |
| Unknown_asdfg_2.2_00001680_202511 | microSD 2GB Class 4 — "Cloudisk" | **CONFIRMED COUNTERFEIT** — MID $05 unknown, PNM "asdfg" (label "Cloudisk"); silicon twin of Lerdisk | asdfg | 2 GB | **E (FAIL) / X (PASS 25/25)** | **Both sockets** (v1.8.0). The Edge-socket restriction was withdrawn 2026-08-20: 45/45 mount + 14/14 raw on four warm Edge runs across two power cycles, boot access enabled. Historical: External passed all 25 suites 467/467. See cloudisk-asdfg-2gb.md. |

---

**Added 2026-08-24 from the whole-drawer capability census.** Speed rating is `—` because the census is read-only: these units have **no throughput measurement** and a rating would be a claim we cannot support.

| $AD_LX128_2.2_300ED3B0_202602 | Lexar Silver Plus 128GB | Lexar (Longsys $AD) | LX128 | 117 GB | — | **stage 4** on high speed — a DRIVER-side verify failure, not a card fault. Census 2026-08-24, read-only; no throughput yet. |
| $AD_LX128_2.2_300ED10C_202602 | Lexar Silver Plus 128GB | Lexar (Longsys $AD) | LX128 | 117 GB | — | Second unit of the pair; it carries the pair's violet mark (a mark within this pair, not the daily violet card `$0000_0F14`). **stage 4**, identical `crc_hs 2/3` fingerprint to its twin. |
| $89_NCard_1.0_0000058F_201008 | Maxell microSD HC 4GB C2 | Silicon Motion NCard ($89) | NCard | 3 GB | — | **Brand is MAXELL, not Maxwell** — corrected 2026-08-24. **No recognised filesystem** (`[???]`, 3 GB against a 4 GB label): raw-only in its current state. Negotiates high speed. **Last tested:** identity pass 2026-11-29 (v1.8.0 pre-release, a94bec20; SD status Class 4 against the C2 label) and a format recheck at bench crossing 177 on 2026-12-01, where its first write was accepted then the card stayed busy until a power cycle (it also timed out on the SD Association formatter on macOS). **This unit left the test holder 2026-12-03; holder position 23 now holds a PNY 32 GB Elite.** |
| $1B_GB1QT_3.0_55976740_202003 | Samsung 32GB EVO Select microSD HC I U3 | Samsung ($1B) | GB1QT | 29 GB | — | Negotiates high speed at 43_750 kHz. |
| $03_SL32G_8.0_43694009_201611 | SanDisk Ultra 32GB microSD HC I C10 | SanDisk ($03) | SL32G | 29 GB | — | Declines CMD6 cleanly, consistent with the other SanDisk silicon here. |
| $00__0.0_00000000_200000 | Samsung EVO 64GB | unreadable — card is dead | — | — | — | **FAULTY.** All-zero identity, fails at stage 1 on the SCR read; four attempts, two sockets, cleaned contacts, power cycle, byte- and microsecond-identical. The card was worked on separately from the driver; the driver did not touch it. **Last seated:** crossing 164 (2026-11-29, status -3) and a Mac card reader 2026-11-30 (no response). **This unit left the test holder 2026-12-03; holder position 26 now holds a PNY 64 GB Elite.** |

**Added 2026-11-16: census units that had a card page and no catalog row.** Same rule as above: no throughput measurement, so no rating.

| $74_00000_0.0_000001C7_202307 | Gigastone 32GB microSD HC I A1 U1 (10) | Gigastone (Transcend $74) | 00000 | 32 GB | — | Unmarked twin of `$000001C9`. Negotiates high speed at 43_750 kHz. The unit that failed streamer writes at half-period 8 before the fix (research note `PNY-HP8-STREAMER-WRITE-ALIGNMENT.md`). Page: gigastone-00000-32gb-01C7.md. |
| $1B_GD4QT_3.0_4AC85F42_201805 | Samsung EVO Select microSD XC I U3 | Samsung ($1B) | GD4QT | 128 GB | — | Twin of `$C0305565` (rated B above). Negotiates high speed at 43_750 kHz. The serial discrepancy against `samsung-gd4qt-128gb.md` is settled (2026-12-03): that page's registers are the twin's and its designator now says so. Page: samsung-gd4qt-128gb-5F42.md. |
| $01_SD16G_6.0_DADBEF2C_201808 | PNY 16GB microSD HC I | Panasonic ($01), sold as PNY | SD16G | 16 GB | — | Second PNY unit, different silicon from the Phison `$27` unit (rated D above). Violet mark within the PNY pair. Negotiates high speed at 43_750 kHz. Page: pny-sd16g-16gb-EF2C.md. |
| $05_asdfg_2.2_00019B39_202511 | microSD 2GB Class 4 — "Cloudisk" | **CONFIRMED COUNTERFEIT** — MID $05 unknown, PNM "asdfg"; second unit, twin of `$00001680` | asdfg | 2 GB | — | Pre-2.0 (SD_SPEC 1). The August driver never asked it CMD6; the v1.8.0 driver does, and it switches and verifies at 40 MHz (identity pass, position 27). Dummy data-block CRC (`cardWarnings()=$04`). Page: cloudisk-asdfg-2gb-9B39.md. |

## Registers of all 35 cards (identity pass, driver v1.8.0, 2026-11-29)

Generated by `tools/catalog_generate.py identity-registers` at 2026-12-01T20:30:24Z from the census transcripts `tools/logs/catalog/_identity/pos-NN/census.log` (NN = the card number, 01 to 35, its place in the holder order). Nothing in these two tables is typed. To regenerate: run that command and paste its output over this section. These values supersede the August 2026 census values for the same cards; the per-card pages below keep their history.

Registers read: 32 of 35. Not read at this seating: 3. Every register is the raw bytes the log printed, most significant byte first, with no spaces and no `$`.

### Identity and registers

| Card | PSN | MID | PNM | PRV | MDT | CID | CSD | SCR | OCR | CRC-7 | CMD6 max current | CMD6 group 1 support | Census capability row |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `$300E_D3B0` | $AD | LX128 | 2.2 | 2026/2 | `AD4C534C5831323822300ED3B0A1A2AD` | `400E0032DB790003AE077F800A400027` | `0245848700000000` | `C0FF8000` | cid ok, csd ok | 100 mA | $8003 | hs_ok=1 hs_err=0 |
| 2 | `$3584_1E2E` | $AD | USD00 | 2.0 | 2025/7 | `AD4C5355534430302035841E2EA19727` | `400E0032DB790001D77B7F800A40008B` | `0245848700000000` | `C0FF8000` | cid ok, csd ok | 100 mA | $8003 | hs_ok=1 hs_err=0 |
| 3 | `$0001_B9D5` | $9F | 00000 | 0.0 | 2021/9 | `9F54493030303030000001B9D5015993` | `400E00325B5900003A0D7F800A40008D` | `02B5804300000000` | `C0FF8000` | cid ok, csd ok | 50 mA | $8003 | hs_ok=1 hs_err=0 |
| 4 | `$0000_03FB` | $00 | SD16G | 2.0 | 2025/2 | `003432534431364720000003FB0192D5` | `400E00325B590000770B7F800A40004F` | `02B5804300000000` | `C0FF8000` | cid ok, csd ok | 50 mA | $8003 | hs_ok=1 hs_err=0 |
| 5 | `$0000_0F14` | $12 | ASTC | 2.0 | 2023/6 | `12345641535443002000000F1401764D` | `400E00325B590001D1EB7F800A4000A1` | `02C5848300000000` | `C0FF8000` | cid ok, csd ok | 50 mA | $8003 | hs_ok=1 hs_err=0 |
| 6 | `$300E_D10C` | $AD | LX128 | 2.2 | 2026/2 | `AD4C534C5831323822300ED10CA1A249` | `400E0032DB790003AE077F800A400027` | `0245848700000000` | `C0FF8000` | cid ok, csd ok | 100 mA | $8003 | hs_ok=0 hs_err=-4 |
| 7 | `$7E65_0771` | $03 | SN64G | 8.6 | 2022/11 | `035344534E363447867E650771016B8D` | `400E0032DB790001DBD37F800A4040F9` | `0245848700000000` | `C0FF8000` | cid ok, csd ok | 0 mA | $8001 | hs_ok=0 hs_err=0 |
| 8 | `$5BFE_CCD8` | $03 | SH32G | 8.0 | 2025/8 | `0353445348333247805BFECCD8019879` | `400E0032DB790000EDC87F800A4040E5` | `0235848700000000` | `C0FF8000` | cid ok, csd ok | 0 mA | $8001 | hs_ok=0 hs_err=0 |
| 9 | `$0000_01C9` | $74 | 00000 | 0.0 | 2023/7 | `744A60303030303000000001C9017709` | `400E00325B590000E8F57F800A4000D1` | `02B5808300000000` | `C0FF8000` | cid ok, csd ok | 50 mA | $8003 | hs_ok=1 hs_err=0 |
| 10 | `$0000_01C7` | $74 | 00000 | 0.0 | 2023/7 | `744A60303030303000000001C701770B` | `400E00325B590000E8F57F800A4000D1` | `02B5808300000000` | `C0FF8000` | cid ok, csd ok | 50 mA | $8003 | hs_ok=1 hs_err=0 |
| 11 | `$93E9_C0A1` | $03 | SA16G | 8.0 | 2025/11 | `03534453413136478093E9C0A1019B59` | `400E00325B59000076B27F800A404013` | `0235844300000000` | `C0FF8000` | cid ok, csd ok | 0 mA | $8001 | hs_ok=0 hs_err=0 |
| 12 | `$4AC8_5F42` | $1B | GD4QT | 3.0 | 2018/5 | `1B534D4744345154304AC85F420125B9` | `400E00325B590003B9FF7F800A4040AB` | `02C5800300000000` | `C0FF8000` | cid ok, csd ok | 200 mA | $8003 | hs_ok=1 hs_err=0 |
| 13 | `$C030_5565` | $1B | GD4QT | 3.0 | 2018/5 | `1B534D474434515430C03055650125E9` | `400E00325B590003B9FF7F800A4040AB` | `02C5800300000000` | `C0FF8000` | cid ok, csd ok | 200 mA | $8003 | hs_ok=1 hs_err=0 |
| 14 | `$F79E_34F6` | $03 | SN128 | 8.0 | 2019/12 | `035344534E31323880F79E34F6013C63` | `400E0032DB790003B8AB7F800A40405F` | `0245848700000000` | `C0FF8000` | cid ok, csd ok | 0 mA | $8001 | hs_ok=0 hs_err=0 |
| 15 | `$DD1C_1144` | $03 | AGGCE | 8.0 | 2017/3 | `035344414747434580DD1C1144011355` | `400E00325B590001DBD37F800A4040DF` | `0245844300000000` | `C0FF8000` | cid ok, csd ok | 0 mA | $8001 | hs_ok=0 hs_err=0 |
| 16 | `$EEBA_D6C0` | $03 | WX64G | 8.0 | 2024/3 | `035344575836344780EEBAD6C001834B` | `400E0032DB790001DBD37F800A4040F9` | `0245848700000000` | `C0FF8000` | cid ok, csd ok | 0 mA | $8001 | hs_ok=0 hs_err=0 |
| 17 | `$43F6_5DC9` | $41 | SD8GB | 3.0 | 2015/4 | `41343253443847423043F65DC900F4A1` | `400E00325B5900003A8F7F800A400087` | `02B5800000000000` | `C0FF8000` | cid ok, csd ok | 50 mA | $8003 | hs_ok=1 hs_err=0 |
| 18 | `$DADB_EF2C` | $01 | SD16G | 6.0 | 2018/8 | `015041534431364760DADBEF2C0128CB` | `400E00325B59000073677F800A4000F1` | `0205808001000000` | `C0FF8000` | cid ok, csd ok | 200 mA | $8003 | hs_ok=1 hs_err=0 |
| 19 | `$01CD_5CF5` | $27 | SD16G | 3.0 | 2018/8 | `27504853443136473001CD5CF501281F` | `400E00325B59000074277F800A40000F` | `0235800001000000` | `C0FF8000` | cid ok, csd ok | 200 mA | $8003 | hs_ok=1 hs_err=0 |
| 20 | `$E05C_352B` | $03 | AGGCF | 8.0 | 2017/7 | `035344414747434680E05C352B0117F9` | `400E00325B590003B8AB7F800A404079` | `0245844300000000` | `C0FF8000` | cid ok, csd ok | 0 mA | $8001 | hs_ok=0 hs_err=0 |
| 21 | `$5597_6740` | $1B | GB1QT | 3.0 | 2020/3 | `1B534D4742315154305597674001439D` | `400E00325B590000EE7F7F800A404055` | `0285848200000000` | `C0FF8000` | cid ok, csd ok | 200 mA | $8003 | hs_ok=1 hs_err=0 |
| 22 | `$D276_54A6` | $1B | JD1Y7 | 3.0 | 2025/12 | `1B534D4A4431593730D27654A6A19CBD` | `400E0032DB790003BAFF7F800A40002D` | `0205848700000000` | `C0FF8000` | cid ok, csd ok | 100 mA | $8003 | hs_ok=1 hs_err=0 |
| 23 | `$0000_058F` | $89 | NCard | 1.0 | 2010/8 | `8903024E43617264100000058F00A839` | `400E00325B5900001D997F800A4000D3` | `0235800000000000` | `C0FF8000` | cid ok, csd ok | 100 mA | $8003 | hs_ok=1 hs_err=0 |
| 24 | not read at this seating: the card did not initialize at this seating (CENSUS-NOINIT cmd0_resp=0 flush_extra=3739 miso_held=0 status=-8): no register was read |||||||||||||
| 25 | `$3189_9471` | $AD | MSSD0 | 6.1 | 2024/11 | `AD4C534D535344306131899471718B7D` | `400E0032DB790001D2677F800A400059` | `0245848733333039` | `C0FF8000` | cid ok, csd ok | 150 mA | $8003 | hs_ok=1 hs_err=0 |
| 26 | not read at this seating: the card did not initialize at this seating (CENSUS-NOINIT cmd0_resp=1 flush_extra=0 miso_held=0 status=-3): no register was read |||||||||||||
| 27 | `$0001_9B39` | $05 | asdfg | 2.2 | 2025/11 | `05000C61736466672200019B39019B00` | `000E00325B5A83BFDDFFFF9F0A804000` | `0185000000000000` | `80FF8000` | cid BAD, csd BAD | 200 mA | $8003 | hs_ok=1 hs_err=0 |
| 28 | not read at this seating: the card did not initialize at this seating (CENSUS-NOINIT cmd0_resp=0 flush_extra=3817 miso_held=0 status=-8): no register was read |||||||||||||
| 29 | `$D9FB_539C` | $1B | 00000 | 1.0 | 2014/8 | `1B534D303030303010D9FB539C00E8B1` | `400E00325B5900003ACD7F800A400097` | `0235800300000000` | `C0FF8000` | cid ok, csd ok | 200 mA | $8003 | hs_ok=1 hs_err=0 |
| 30 | `$0AA8_1F11` | $03 | SU08G | 8.0 | 2010/10 | `0353445355303847800AA81F1100AA03` | `400E00325B5900003B377F800A4040AF` | `0235800100000000` | `C0FF8000` | cid ok, csd ok | 0 mA | $8001 | hs_ok=0 hs_err=0 |
| 31 | `$DA00_094B` | $27 | SD16G | 3.0 | 2016/10 | `275048534431364730DA00094B010AFF` | `400E00325B590000775F7F800A40004B` | `0235840201000000` | `C0FF8000` | cid ok, csd ok | 100 mA | $8003 | hs_ok=1 hs_err=0 |
| 32 | `$DAAE_E8AD` | $03 | SS08G | 3.0 | 2015/9 | `035054535330384730DAAEE8AD00F9BB` | `400E00325B59000039B77F800A40003B` | `0235800201000000` | `C0FF8000` | cid ok, csd ok | 100 mA | $8003 | hs_ok=1 hs_err=0 |
| 33 | `$3449_0F1E` | $C9 | MSSD0 | 6.1 | 2025/4 | `C94D604D535344306134490F1EA194B1` | `400E0032DB790003A8537F800A4000F3` | `0245848700000000` | `C0FF8000` | cid ok, csd ok | 100 mA | $8003 | hs_ok=1 hs_err=0 |
| 34 | `$0000_01F4` | $05 | asdfg | 2.2 | 2025/12 | `05000C617364666722000001F4019C00` | `000E00325B5983BFDDFFFFBF0A404000` | `0185000000000000` | `80FF8000` | cid BAD, csd BAD | 200 mA | $8003 | hs_ok=1 hs_err=0 |
| 35 | `$4369_4009` | $03 | SL32G | 8.0 | 2016/11 | `035344534C3332478043694009010B1D` | `400E00325B590000EDC87F800A4040C3` | `0235800300000000` | `C0FF8000` | cid ok, csd ok | 0 mA | $8001 | hs_ok=0 hs_err=0 |

### SD Status and CMD6 check block

<details><summary>SD Status (64 bytes) and CMD6 check-mode block (64 bytes), per card</summary>

| Card | SD Status | CMD6 check block |
|---|---|---|
| 1 | `00000000080000000400A00100FD3A1E000800000002FC0000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00648001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 2 | `00000000080000000400A00100FD3A1E000800000002FC0000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00648001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 3 | `000000000300000004049000080A190A000800000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00328001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 4 | `000000000400000004049000080A190A000800000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00328001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 5 | `000000000800000004049000080A391E000800000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00328001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 6 | `00000000080000000400A00100FD3A1E000800000002FC0000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00648001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 7 | `0000000008000000040090000F05391E000800000002FC0003000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00008001800180018001C001800100000F0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 8 | `0000000005000000040090000F05391E000800000002FC0003000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00008001800180018001C001800100000F0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 9 | `000000000500000004049000080A190A000800000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00328001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 10 | `000000000500000004049000080A190A000800000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00328001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 11 | `0000000004000000040090000F051A0A000800000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00008001800180018001C001800100000F0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 12 | `00000000080000000400C0000F053C00006000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00C88001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 13 | `00000000080000000400C0000F053C00006000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00C88001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 14 | `0000000008000000040090000F05391E000800000002FC0003000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00008001800180018001C001800100000F0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 15 | `0000000008000000040090000F053A1E000800000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00008001800180018001C001800100000F0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 16 | `0000000008000000040090000F05190A000800000002FC0003000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00008001800180018001C001800100000F0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 17 | `000000000300000004049000080A1900000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00328001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 18 | `00000000040000000202900200330000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00C88001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 19 | `00000000040000000202900200AB0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00C88001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 20 | `0000000008000000040090000F053A1E000800000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00008001800180018001C001800100000F0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 21 | `0000000005000000040090000F051C00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00C88001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 22 | `0000000008000000040090000811391E000800000002FF0003000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00648001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 23 | `00000000020000000202900008050000000000000000000000534D49000000000000000000000000000000000000000000000000000000000000000000000000` | `00648001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 24 | not read at this seating | not read at this seating |
| 25 | `00000000080000000400A00100FD3A1E0008000000023C0000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00968001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 26 | not read at this seating | not read at this seating |
| 27 | `00000000000000000200900008050000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00C88001800180018001800180030000010100000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 28 | not read at this seating | not read at this seating |
| 29 | `00000000030000000303900008110900000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00C88001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 30 | `0000000003000000020290000B050000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00008001800180018001C001800100000F0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 31 | `00000000040000000400900200AB3F00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00648001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 32 | `00000000030000000202900200AA0F00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00648001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 33 | `00000000080000000400A00100FD3A1E000800000002FC0000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00648001800180018001800180030000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 34 | `00000000000000000400900008051000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00C88001800180018001800180030000010100000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| 35 | `0000000005000000040090000F050A00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` | `00008001800180018001C001800100000F0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |

</details>

### Cards with open problems (hand-kept, 2026-11-30)

This table is judgement, not generated. It was built from `DOCs/Analysis/HIGH-SPEED-TIMING-CHARACTERIZATION.md` (section 0.1 table, section 0.2 and section 8.6), the open entries of `DOCs/Plans/PUNCH-LIST.md` that name a card, and `tools/logs/catalog/_identity/SUMMARY.md`. Group A cards launch their read on time; group B cards launch half a bit late. Every other card: no open problem.

| Card | Name | PSN | Status | Tracked in |
|---|---|---|---|---|
| 1 | Lexar Silver Plus 128 GB | `$300E_D3B0` | Group B. Fails the High-Speed verify at the shipped read delay (hs_err -4). Its passing bands start at +1, above the shipped delay, so a per-group read delay is what the table points to. Not yet certified. | Characterization 0.1, 0.2 and 8.6 item 1; `HS-REPLY-PATH-ONE-SYSCLK-ON-GROUP-B` |
| 2 | Amazon Basics 64 GB | `$3584_1E2E` | Group B. Same as card 1. | Characterization 0.1 and 0.2 |
| 6 | Lexar Silver Plus 128 GB (violet pair mark) | `$300E_D10C` | Group B. Same as card 1. | Characterization 0.1 and 0.2 |
| 33 | Lexar Blue 128 GB | `$3449_0F1E` | Group B. Same as card 1. Also answers function 1 after the CMD6 switch back to default (open, unexplained). | Characterization 0.1 and 8.6 item 4; `CMD6-SWITCH-BACK-CONFIRM-RULE-UNMEASURED` |
| 25 | Lexar Red 64 GB | `$3189_9471` | Open. After a CRC-rejected write it fails every later call until it is re-initialised (cause unexplained). Answers function 1 after the CMD6 switch back (open). Loses write pads 2 and 6; the shipped pad 4 is safe. Also failed multiblock reads and died in earlier runs (this unit only, inferred). | `TX-SWEEP-HEALTH-CHECK-STOPS-CARD-25`; `CMD6-SWITCH-BACK-CONFIRM-RULE-UNMEASURED`; `MULTIBLOCK-22-RED-LEXAR-READS-FAIL`; `LEXAR-ERRINJ-FSINFO-STALE`; characterization 8.6 items 2 to 4 |
| 5 | Gigastone Camera Plus 64 GB (violet) | `$0000_0F14` | Loses write pads 2 and 6. This is the host's timing at those pads; the shipped pad 4 is safe. The card recovers from the rejected write. | `TX-PAD-TOOTH-IS-CARD-DEPENDENT`; characterization 0.1 and 8.6 item 2 |
| 19 | PNY 16 GB (Phison) | `$01CD_5CF5` | High-Speed verify unproven: the verify sector holds one byte value, so the check cannot show a misread. Also: the alias sweep found 14 changed sectors holding no markers, and the card then went busy for good (unexplained). | `The High-Speed entry check admits a card on a verify sector that cannot detect misalignment` (punch list); `PNY-16GB-ALIAS-SWEEP-AND-BUSY-FOREVER`; characterization 0.1 |
| 23 | Maxell NCard 4 GB | `$0000_058F` | High-Speed verify unproven (one byte value in the verify sector). The card is permanently deferred. **This unit left the test holder 2026-12-03; position 23 now holds a PNY 32 GB Elite.** | Characterization 0.1; `SUMMARY.md` |
| 24 | Cloudisk 2 GB (violet) | `$0000_1680` (August) | Did not initialise at the identity seating (status -8, no CMD0 answer). Last answered 2026-08-31. Its identity at position 24 is confirmed: crossing 177 (2026-12-01) seated holder #24 and read PSN `$0000_1680` (`SD_card_identify_261201-162711.log`). | `SUMMARY.md`; characterization 0.1; `CARD-ATTRITION` |
| 26 | "Samsung EVO 64G" (faulty) | `$0000_0000` | Did not initialise at the identity seating (status -3, the card answered CMD0 once). Known faulty; no CID. **This unit left the test holder 2026-12-03; position 26 now holds a PNY 64 GB Elite.** | `SUMMARY.md`; characterization 0.1; `CARD-ATTRITION` |
| 28 | Silicon Power Elite 64 GB | `$0094_0105` | Did not initialise at the identity seating (status -8, no CMD0 answer). Intermittent, not dead: it failed, answered and failed again. Cause unknown. | `SP-ELITE-64GB-NO-CMD0-ANSWER`; `CARD-ATTRITION`; `SUMMARY.md` |
| 27 | Cloudisk 2 GB (unmarked) | `$0001_9B39` | Counterfeit. Sends a dummy read CRC, so a misread is not caught. Its High-Speed second island at +12 is explained: a one-bit alias, the card has one eye. The High-Speed entry check could admit it on a sector that cannot show misalignment. | Characterization 0.1 and 8.6 item 5; `The High-Speed entry check admits a card on a verify sector that cannot detect misalignment` |
| 34 | "Lerdisk" 1 GB | `$0000_01F4` | Counterfeit SDSC. NOT measured at the last visit: its default-speed write at sector 100,000 timed out, and the cause is unexplained. One failed sector does not rule a card out. At that seating its first identify read no registers until one power cycle. When it runs again, its writes go to several free-space sectors far apart from each other. | `LERDISK-DEFAULT-SPEED-WRITE-TIMEOUT-C168`; characterization 0.1 and 8.6 item 6 |
| 17 | Kingston 8 GB | `$43F6_5DC9` | A read capture missed it (slow access). An instrument gap only; the read itself was correct. | `BUS-CAPTURE-READ-WINDOW-MISSES-A-SLOW-CARD`; characterization 0.1 |
| 8 | SanDisk MAX Endurance 32 GB | `$5BFE_CCD8` | Declines High-Speed (the card's own no). Init records an off-grid CMD12 byte after a format. Recorded only; no test failed. | `INIT-NOTE-CMD12-C1-AFTER-FORMAT` |
| 35 | SanDisk Ultra 32 GB | `$4369_4009` | Same as card 8. | `INIT-NOTE-CMD12-C1-AFTER-FORMAT` |

## Card Quirks — Non-Standard Behaviors

Some cards deviate from spec-typical behavior in ways the driver must recognize and accommodate. Documented here so a card showing the same pattern is matched against a *known, handled* quirk instead of triggering a fresh investigation.

### Dummy data-block CRC (SPI read CRC not provided)

Some cards — observed so far on older **SDSC** (CSD v1.0) media — do **not** compute a real CRC-16 for the data blocks they return on a read. They transmit a fixed placeholder (`$0000` or `$FFFF`) in the CRC field. **The card's 512 data bytes are correct** — only the trailing CRC is a dummy.

**Recognition signature:** a slow/tolerant read returns valid, structured data (e.g. sector 0 ends in the `55 AA` MBR signature), but the CRC read back from the card is a constant placeholder that does not match the CRC computed over that data — and is identical across different sectors.

A driver that hard-fails on a data-CRC mismatch rejects every card in this class. The driver detects such a card with an init-time CRC probe and disables read-CRC *validation* for the session (write-CRC generation and the post-read CMD13 check are unaffected).

| Card | MID | Capacity | Behavior | Notes |
|------|-----|----------|----------|-------|
| Cloudisk `asdfg` (counterfeit) | `$05` | 2 GB SDSC | Sends `$0000` data-block CRC | Wire-confirmed by hardware LA, 2026-05-18 |
| "Lerdisk" `asdfg` (counterfeit) | `$05` | 1 GB SDSC | Sends dummy data-block CRC (`cardWarnings()=$04`) | Twin of Cloudisk: same PNM/MID/PRV; characterized 2026-05-25 |
| SanDisk SU01G 1 GB SDSC | `$03` | 1 GB SDSC | **Suspected** — same streamer-read symptom | Re-test with `SD_la_streamer_diag.spin2` to confirm |

> CRC-validation / CRC error-injection regression suites implicitly assume a *real-CRC* card. On a dummy-CRC card those specific tests are **inapplicable** and must not be read as failures.

Recognition procedure and what the driver does about it: [COUNTERFEIT-CARDS.md](COUNTERFEIT-CARDS.md).

### Counterfeit classification (preliminary, under refinement)

Counterfeit SD cards (forged silicon, fake capacity, dummy CRC, lying CSD) cluster — many indicators show up together. Single indicators are noisy; combinations are diagnostic. The classifier below scores observed CID/CSD/empirical fields against a weighted rubric, applied by hand (the driver computes no score); how to read it and what the driver does about these cards is in [COUNTERFEIT-CARDS.md](COUNTERFEIT-CARDS.md).

| # | Indicator | Weight |
|:---:|---|:---:|
| 1 | PNM not alphanumeric-printable (gibberish like `"asdfg"`) | +3 |
| 2 | PNM is all zeros (`"00000"`) / all spaces, *alone* | +2 |
| 3 | **Major-brand MID with placeholder/anomalous PNM** (silicon says SanDisk/Samsung/etc., but PNM doesn't match that brand's conventions — strong forged-silicon tell) | **+4** |
| 4 | MID not in known-manufacturer list | +2 |
| 5 | CID CRC7 = `$00` | +2 |
| 6 | CSD v1.0 (SDSC) with MDT year > 2012 (real SDSC silicon ended ~2010) | +3 |
| 7 | CSD TRAN_SPEED claims 25 MHz but empirical probe finds ceiling < 23 MHz | +3 |
| 8 | `CW_NO_DATA_CRC` set (dummy data-block CRC) | +2 |
| 9 | SD spec 1.x + Class 4 + CSD v1.0 (lowest of everything) | +1 |
| 10 | Gold standard: CSD-claimed capacity ≠ actual usable sectors | +5 |

**Decision thresholds:**
- Score < 3 → legitimate
- Score 3-5 → suspected counterfeit (advisory; empirical SCK probe + drift headroom recommended)
- Score 6-8 → likely counterfeit (advisory; expose via `cardWarnings()`)
- Score ≥ 9 → confirmed counterfeit (user-visible warning recommended)

**Cards in this catalog meeting counterfeit thresholds:**

| Card row in summary | Score (no empirics) | Indicators firing | Classification |
|---|:---:|---|---|
| `Samsung_00000_1.0_D9FB539C_201408` (Chinese #2) | **6** | #2 PNM zeros (+2), **#3 Samsung MID with `"00000"` PNM (+4)** | **LIKELY COUNTERFEIT** |
| `SanDisk_SU08G_8.0_0AA81F11_201010` (Chinese #1) | 0 (from CID) | — | needs empirical re-characterization (CID alone looks legitimate; physical-card suspicion not yet confirmed in silicon) |

The two `asdfg` SDSC cards, both catalogued above:

| Card | Score | Classification |
|---|:---:|---|
| Cloudisk `"asdfg"` 2 GB SDSC (MID `$05`, MDT 2025/11) | **12-16** (with empirics) | **CONFIRMED COUNTERFEIT** |
| "Lerdisk" `"asdfg"` 1 GB SDSC (MID `$05`, MDT 2025/12) | **15** (with empirics) | **CONFIRMED COUNTERFEIT** — twin of Cloudisk |

---

## Performance

Performance figures live in **two tables that are never merged**, named by the
question each answers. They come from two different instruments measuring two
different things, and a row from one compared against a row from the other shows
a large gain or loss that is purely an instrument change.

> **Both tables are being repopulated.** Every figure previously published here
> predated the v1.8.0 align-offset change, the production speed bound and the
> card-quiesce fix, and the old single table silently mixed both instruments under
> one heading. The rows are generated from a full sweep rather than hand-edited --
> see [CATALOG-PROCEDURE.md](CATALOG-PROCEDURE.md).

**How rows are produced.** Both instruments emit `CATALOG-CARD` and `CATALOG-ROW`
lines; `tools/harvest_catalog.sh` turns a set of sweep logs into the Markdown
below. Do not hand-edit rows -- re-harvest. The script refuses to emit a table
whose rows came from more than one driver version, because a pristine table states
its provenance in one banner and cannot do that for a mixed set.

**Keys.** Rows are per physical instance, keyed by full **Card ID**
(`MID_PNM_PRV_PSN_YYYYMM`), and grouped by **silicon key** = `MID_PNM_PRV`
(e.g. `$27_SD16G_3.0`). The MID stays hex: mapping it to a manufacturer is not a
function -- `$9F` appears in this drawer as both a Silicon Power and a
Gigastone-branded card -- so the name is decoration applied from
[Known Manufacturer IDs](#known-manufacturer-ids-heuristic), which this document
owns in one place. **Brand does not predict controller**: Gigastone-branded cards
here carry four different MIDs (`$00`, `$12`, `$74`, `$9F`), and the same
silicon key can carry different labels: `Phison_SD16G_3.0` appears in this drawer
as both a PNY and a Sony card.

**Repeat runs show as a range, never an average.** One physical card has been
measured moving up to 3x between rounds. An average over runs reports a confident
single number for a measurement that is not stable, and hides the dispersion the
repeat run existed to expose. The `Runs` column says how many passes a row spans.

---

### Card capability (random access)

**Instrument:** `diagnostic-tests/SD_speed_characterize.spin2`
**Workload:** 10,000 single-sector reads at random offsets, CRC-16 verified.

This is a property of the **card**. Every read pays the controller's full internal
seek latency, which is why these figures spread roughly 38x across our drawer while
sequential figures nearly converge. **Random access separates cards.**

No limiter attribution column appears here: this metric is card-bound for every
card by construction, so the column would carry one constant answer.

<!-- harvested: tools/harvest_catalog.sh --capability -->

| Silicon key | Card ID | Reads | Landed clock | Throughput | Runs | Mean latency | Min | Max |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| _(awaiting sweep)_ | | | | | | | | |

---

### Driver throughput by traffic type

**Instrument:** `src/UTILS/SD_performance_benchmark.spin2`
**Workload:** raw single-sector, raw multi-sector (CMD18/CMD25) and file-level
handle traffic, at several sizes, writes verified byte-for-byte.

This is what an application actually gets from **this driver**. On sequential
multi-block traffic the bus does the limiting and cards nearly converge.
**The benchmark separates drivers.**

Limiter attribution belongs on this table only. Each rate is expressed as a
percentage of the bus ceiling -- one data line carries one bit per SCK, so nothing
can exceed `spi_freq / 8` bytes per second -- which turns "what is the limiting
factor" into a derived number rather than a judgement. `BUS-bound` means a faster
card cannot help and only a faster clock or 4-bit transfers would; `CARD-bound`
means the card's internal latency dominates and neither would help much.

<!-- harvested: tools/harvest_catalog.sh --throughput -->

| Silicon key | Card ID | Traffic | Bytes | SPI | Throughput | Runs | % of bus | Limiter |
|---|---|---|---:|---:|---:|---:|---:|---|
| _(awaiting sweep)_ | | | | | | | | |

---

### Register and identity data is exempt

Everything in the register tables above -- CID, CSD, SCR, capacity, quirks -- is a
property of the card. It does not stale when the driver changes and carries no
provenance requirement. Only performance data is driver-dependent, which is why
only performance data lives under a version banner.

### A caveat for anyone reading this as a buying guide

Performance here stratifies by something **a buyer cannot see before purchase**:
MID, PNM and PRV live in the CID register and are not printed on the card or the
packaging. SKUs are silently re-sourced between production runs, so two cards with
the same label and the same part number can carry different controllers. The honest
form of any claim from this table is "these specific cards, purchased then,
measured this" -- never "buy brand X".

---

## Card Details

Each card has a dedicated page with full register dumps, field-by-field decode, filesystem info, test results, notes, and (where tested) SPI speed characterization and internal throughput data. The 2-line designator for each card is from [CARD-REFERENCE.md](CARD-REFERENCE.md).

**Rating A** - Video-optimized:

**SanDisk Extreme 64GB SDXC** — [sandisk-sn64g-64gb.md](sandisk-sn64g-64gb.md)
```
SanDisk SN64G SDXC 59GB [FAT32] SD 6.x rev8.6 SN:$7E65_0771 2022/11
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

**SanDisk Nintendo Switch 128GB SDXC** — [sandisk-sn128-128gb.md](sandisk-sn128-128gb.md)
```
SanDisk SN128 SDXC 119GB [FAT32] SD 6.x rev8.0 SN:F79E34F6 2019/12
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

**Lexar MicroSD XC A1 V30 U3 64GB** — [lexar-mssd0-64gb.md](lexar-mssd0-64gb.md)
```
Lexar MSSD0 SDXC 58GB [FAT32] SD 6.x rev6.1 SN:31899471 2024/11
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```
> Unit `$33549024` is **retired** (unreadable since 2026-10-29); the unit in service is `$31899471` (identity pass position 25, 2026-11-29). Corrected 2026-12-03: the designator above used to carry the retired unit's serial.

**Lexar PLAY A2 128GB SDXC** — [lexar-mssd0-128gb.md](lexar-mssd0-128gb.md)
```
Lexar MSSD0 SDXC 117GB [FAT32] SD 6.x rev6.1 SN:34490F1E 2025/04
Class 10, U3, A2, V30, SPI 25 MHz  [formatted by P2FMTER]
```

**Samsung PRO Endurance 128GB SDXC** — [samsung-jd1y7-128gb.md](samsung-jd1y7-128gb.md)
```
Samsung JD1Y7 SDXC 119GB [FAT32] SD 6.x rev3.0 SN:D27654A6 2025/12
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

**Amazon Basics 64GB SDXC** — [amazon-basics-usd00-64gb.md](amazon-basics-usd00-64gb.md)
```
Longsys/Lexar USD00 SDXC 58GB [FAT32] SD 6.x rev2.0 SN:$3584_1E2E 2025/07
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

**SanDisk MAX Endurance 32GB SDHC** — [sandisk-sh32g-32gb.md](sandisk-sh32g-32gb.md)
```
SanDisk SH32G SDHC 29GB [FAT32] SD 6.x rev8.0 SN:$5BFE_CCD8 2025/08
Class 10, U3, A2, V30, SPI 25 MHz  [P2FMTER]
```

**Western Digital WD Purple QD101 64GB SDXC** — [wd-wx64g-64gb.md](wd-wx64g-64gb.md)
```
SanDisk WX64G SDXC 59GB [FAT32] SD 6.x rev8.0 SN:$EEBA_D6C0 2024/03
Class 10, U1, A2, V10, SPI 25 MHz  [P2FMTER]
```

**Rating B** - Fast:

**Silicon Power Elite 64GB SDXC** — [siliconpower-spcc-64gb.md](siliconpower-spcc-64gb.md)
```
SharedOEM SPCC SDXC 57GB [FAT32] SD 6.x rev0.7 SN:00940105 2025/07
Class 10, U3, A1, V30, SPI 25 MHz  [P2FMTER]
```

**Samsung EVO Select 128GB SDXC** — [samsung-gd4qt-128gb.md](samsung-gd4qt-128gb.md)
```
Samsung GD4QT SDXC 119GB [FAT32] SD 3.x rev3.0 SN:C0305565 2018/05
Class 10, U3, SPI 25 MHz  [formatted by P2FMTER]
```

**SanDisk Extreme PRO 128GB SDXC** — [sandisk-aggcf-128gb.md](sandisk-aggcf-128gb.md)
```
SanDisk AGGCF SDXC 119GB [FAT32] SD 5.x rev8.0 SN:E05C352B 2017/07
Class 10, U3, A1, V30, SPI 25 MHz  [formatted by P2FMTER]
```

**SanDisk Extreme PRO 64GB SDXC** — [sandisk-aggce-64gb.md](sandisk-aggce-64gb.md)
```
SanDisk AGGCE SDXC 59GB [FAT32] SD 5.x rev8.0 SN:DD1C1144 2017/03
Class 10, U3, A1, V30, SPI 25 MHz  [formatted by P2FMTER]
```

**Gigastone "Camera Plus" 64GB SDXC** — [gigastone-astc-64gb.md](gigastone-astc-64gb.md)
```
Gigastone ASTC SDXC 58GB [FAT32] SD 6.x rev2.0 SN:00000F14 2023/06
Class 10, U3, A1, V30, SPI 25 MHz  [formatted by P2FMTER]
```

**SanDisk Industrial 16GB SDHC** — [sandisk-sa16g-16gb.md](sandisk-sa16g-16gb.md)
```
SanDisk SA16G SDHC 14GB [FAT32] SD 5.x rev8.0 SN:93E9C0A1 2025/11
Class 10, U1, V10, SPI 25 MHz
```

**Rating C** - Standard:

**Gigastone 32GB SDHC** — [gigastone-00000-32gb.md](gigastone-00000-32gb.md)
```
Gigastone 00000 SDHC 29GB [FAT32] SD 6.x rev0.0 SN:000001C9 2023/07
Class 10, U1, A1, V10, SPI 25 MHz  [formatted by P2FMTER]
```

**Gigastone "High Endurance" 8GB SDHC MLC** — [gigastone-00000-8gb.md](gigastone-00000-8gb.md)
```
Gigastone 00000 SDHC 7GB [FAT32] SD 5.x rev0.0 SN:0001B9D5 2021/09
Class 10, U1, V10, SPI 25 MHz  [formatted by P2FMTER]
```

**Gigastone "High Endurance" 16GB SDHC MLC** — [gigastone-sd16g-16gb.md](gigastone-sd16g-16gb.md)
```
Budget OEM SD16G SDHC 14GB [FAT32] SD 5.x rev2.0 SN:000003FB 2025/02
Class 10, U1, V10, SPI 25 MHz  [formatted by P2FMTER]
```

**Kingston 8GB SDHC** — [kingston-sd8gb-8gb.md](kingston-sd8gb-8gb.md)
```
Kingston SD8GB SDHC 7GB [FAT32] SD 3.x rev3.0 SN:43F65DC9 2015/04
Class 10, U1, SPI 25 MHz
```

**"Chinese Made" #1 8GB SDHC (claims SanDisk)** — [sandisk-su08g-8gb.md](sandisk-su08g-8gb.md) — **SUSPECT COUNTERFEIT, needs empirical re-characterization**
```
SanDisk SU08G SDHC 7GB [FAT32] SD 3.x rev8.0 SN:0AA81F11 2010/10
Class 4, SPI 25 MHz
```
> CID alone looks legitimate (MID `$03` SanDisk + PNM `SU08G` matches SanDisk product code conventions). Catalog flag is from physical-card suspicion. Counterfeit classifier requires empirical follow-up (`cardWarnings()`, TRAN_SPEED-vs-probe check) to confirm or refute.

**"Chinese Made" #2 8GB SDHC (Samsung inside)** — [samsung-00000-8gb.md](samsung-00000-8gb.md) — **LIKELY COUNTERFEIT (classifier score 6)**
```
Samsung 00000 SDHC 7GB [FAT16] SD 3.x rev1.0 SN:D9FB539C 2014/08
Class 6, SPI 25 MHz
```
> Counterfeit indicators firing: PNM is `"00000"` placeholder (+2), and **Samsung MID `$1B` with placeholder PNM is brand/PNM mismatch** (+4). Real Samsung cards use real product codes (`GD4QT`, `JD1Y7`). The silicon claims Samsung but the conventions don't match — strong forged-silicon tell.

**SanDisk 8GB SDHC (Taiwan)** — [sandisk-ss08g-8gb.md](sandisk-ss08g-8gb.md)
```
SanDisk SS08G SDHC 7GB [FAT32] SD 3.x rev3.0 SN:DAAEE8AD 2015/09
Class 4, SPI 25 MHz
```

**Rating D** - Limited:

**PNY 16GB SDHC** — [pny-sd16g-16gb.md](pny-sd16g-16gb.md)
```
Phison SD16G SDHC 14GB [FAT32] SD 3.x rev3.0 SN:$01CD_5CF5 2018/08
Class 4, U0, V0, SPI 25 MHz  [P2FMTER]
```

**Rating E** - SDSC (counterfeit class):

**"Lerdisk" 1GB SDSC (counterfeit twin of Cloudisk)** — [lerdisk-asdfg-1gb.md](lerdisk-asdfg-1gb.md)
```
Unknown asdfg SDSC 960MB [FAT32] SD 1.x rev2.2 SN:$0000_01F4 2025/12
Class 10, U1, V0, SPI 21 MHz  [P2FMTER]
```

**"Cloudisk" 2GB SDSC (counterfeit twin of Lerdisk)** — [cloudisk-asdfg-2gb.md](cloudisk-asdfg-2gb.md)
```
Unknown asdfg SDSC 1GB [FAT32] SD 1.x rev2.2 SN:$0000_1680 2025/11
Class 4, U0, V0, SPI 21 MHz  [P2FMTER]
```

---

## Template for New Cards

Create a new file in `DOCs/cards/` named `brand-product-capacity.md` (e.g., `sandisk-sn64g-64gb.md`).
Use the product name from the CID register (PNM field) and lowercase the brand.

```markdown
# Card: [Brand] [Model] [Capacity]

**Unique ID:** `[Manufacturer]_[ProductName]_[Rev]_[Serial]_[YYYYMM]`
**Test Date:** YYYY-MM-DD

### Hardware Identification

| Field | Value |
|-------|-------|
| Manufacturer ID | $XX ([Name]) |
| OEM/Application | $XX $XX |
| Product Name | [name] |
| Product Revision | X.X |
| Serial Number | $XXXX_XXXX |
| Manufacturing Date | [Month] [Year] |

### Card Capabilities

| Field | Value |
|-------|-------|
| CSD Version | X.0 |
| Card Type | [SDSC/SDHC/SDXC] |
| Capacity | ~XX GB |
| Total Sectors | XXX,XXX,XXX |
| SD Spec Version | X.Xx |
| Bus Width Support | 1-bit, 4-bit |

### Raw Registers

```
CID: [16 bytes hex]
CSD: [16 bytes hex]
OCR: $XXXX_XXXX
SCR: [8 bytes hex]
```

### Test Results

| Test | Status | Notes |
|------|--------|-------|
| Card Init | ? | |
| Mount | ? | |
| Read | ? | |
| Write | ? | |
| Seek | ? | |
| Format | ? | |

### Notes

- [Any observations about this card]
```

---

## Known Manufacturer IDs (Heuristic)

**Note:** This table is heuristic - mappings are inferred from observed CIDs and may change as OEM relationships shift. Source: Matt Cole's survey + CID/OEM compilation.

| MID | OID | Manufacturer/Controller | Example Brands |
|-----|-----|------------------------|----------------|
| $00 | "42" | Unknown OEM, many rebrands | Gigastone, Patriot, fake cards |
| $02 | "TM" | Kioxia (Toshiba) | Toshiba, Kioxia |
| $03 | "SD" | SanDisk / Western Digital | SanDisk, WD |
| $09 | "AP" | ATP Electronics | ATP industrial |
| $12 | "4V" | Patriot-related OEM | Patriot, Gigastone |
| $1B | "SM" | Samsung | Samsung EVO/PRO |
| $1D | "AD" | ADATA | ADATA retail |
| $27 | "PH" | Phison controller family | Delkin, HP, Kingston, Lexar (older), PNY |
| $28 | "BE" | Lexar (pre-Longsys) | Older Lexar cards |
| $31 | — | Silicon Power | Silicon Power |
| $41 | — | Kingston | Kingston |
| $45 | "-B" | TEAMGROUP | TEAMGROUP |
| $6F | $0303 | Hiksemi / Longsys-related | Hiksemi, HP, Kodak, Lenovo, Netac |
| $74 | $4A60 | Gigastone / Transcend OEM | Gigastone, Transcend |
| $76 | — | Patriot Memory | Patriot |
| $82 | — | Sony | Sony |
| $89 | $0303 | Netac | Netac |
| $9C | — | Angelbird / Hoodman | Angelbird, Hoodman |
| $9F | "TI" | Shared OEM (many brands) | Amazon, Kingston, Kodak, Silicon Power |
| $AD | "LS" | Longsys | Amazon Basics, newer Lexar, RPi |
| $FE | "42" | Unknown OEM, budget brands | HP, ORICO, TEAMGROUP, fake SanDisk |

---

*Catalog created: 2026-01-20*
*Last updated: 2026-11-16*
*Cards cataloged: 36 summary rows: the 35 units of the 2026-08-24 census (CARD-STATE.md) plus SanDisk SU01G, which is not in our possession (individual card pages in [DOCs/cards/](cards/)). The Lexar Red unit in service, `$31899471`, is not one of them and owes a census row.*
