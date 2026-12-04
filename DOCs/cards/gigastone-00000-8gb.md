# Card: Gigastone "High Endurance" 8GB SDHC MLC

**Verified:** 2026-12-03 against the catalog identity pass (driver v1.8.0 pre-release, source a94bec20, 2026-11-29), position 03: CID, CSD, SCR identical; PSN decimal checked correct; classes as read from its SD status: Class 10, U1, V10, no application class (A0).

**Label:** [`gigastone-high-endurance-8gb`](CARD-LABELS.md#gigastone-high-endurance-8gb) — printed text is mastered there, not here
**Disposition:** `retained`
**Unique ID:** `SharedOEM_00000_0.0_0001B9D5_202109`
**Test Date:** 2026-02-01 (characterization)

### Card Designator

```
Gigastone 00000 SDHC 7GB [FAT32] SD 5.x rev0.0 SN:0001B9D5 2021/09
Class 10, U1, V10, SPI 25 MHz  [formatted by P2FMTER]
```

### Raw Registers

```
CID: $9F $54 $49 $30 $30 $30 $30 $30 $00 $00 $01 $B9 $D5 $01 $59 $93
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $3A $0D $7F $80 $0A $40 $00 $8D
OCR: $C0FF_8000
SCR: $02 $B5 $80 $43 $00 $00 $00 $00
```

### CID Register (Card Identification) - All Fields

| Field | Bits | Raw | Value | Usage |
|-------|------|-----|-------|-------|
| MID | [127:120] | $9F | Shared OEM (Amazon, Kingston, Kodak, Silicon Power) | **[USED]** |
| OID | [119:104] | $54 $49 | "TI" (ASCII) | [INFO] |
| PNM | [103:64] | $30 $30 $30 $30 $30 | "00000" | [INFO] |
| PRV | [63:56] | $00 | 0.0 | [INFO] |
| PSN | [55:24] | $0001_B9D5 | 113,109 | [INFO] |
| MDT | [19:8] | $159 | 2021-09 (September 2021) | [INFO] |
| CRC7 | [7:1] | $49 | $49 | [INFO] |

### CSD Register (Card Specific Data) - All Fields

| Field | Bits | Raw | Value | Usage |
|-------|------|-----|-------|-------|
| CSD_STRUCTURE | [127:126] | 1 | CSD Version 2.0 (SDHC/SDXC) | **[USED]** |
| TAAC | [119:112] | $0E | Read access time-1 | **[USED]** |
| NSAC | [111:104] | $00 | 0 CLK cycles | **[USED]** |
| TRAN_SPEED | [103:96] | $32 | 25 MHz max | **[USED]** |
| CCC | [95:84] | $5B5 | Classes 0,2,4,5,7,8,10 | [INFO] |
| READ_BL_LEN | [83:80] | 9 | 512 bytes | [INFO] |
| READ_BL_PARTIAL | [79] | 0 | Not allowed | [INFO] |
| WRITE_BLK_MISALIGN | [78] | 0 | Not allowed | [INFO] |
| READ_BLK_MISALIGN | [77] | 0 | Not allowed | [INFO] |
| DSR_IMP | [76] | 0 | DSR not implemented | [INFO] |
| C_SIZE | [69:48] | $3A0D | 14,861 (7,431 MB) | **[USED]** |
| ERASE_BLK_EN | [46] | 1 | 512-byte erase supported | [INFO] |
| SECTOR_SIZE | [45:39] | 127 | Erase sector = 64 KB | [INFO] |
| WP_GRP_SIZE | [38:32] | 0 | — | [INFO] |
| WP_GRP_ENABLE | [31] | 0 | Disabled | [INFO] |
| R2W_FACTOR | [28:26] | 2 | Write = Read × 4 | **[USED]** |
| WRITE_BL_LEN | [25:22] | 9 | 512 bytes | [INFO] |
| WRITE_BL_PARTIAL | [21] | 0 | Not allowed | [INFO] |
| FILE_FORMAT_GRP | [15] | 0 | — | [INFO] |
| COPY | [14] | 0 | Original | [INFO] |
| PERM_WRITE_PROTECT | [13] | 0 | Not protected | [INFO] |
| TMP_WRITE_PROTECT | [12] | 0 | Not protected | [INFO] |
| FILE_FORMAT | [11:10] | 0 | Hard disk-like | [INFO] |
| CRC7 | [7:1] | $46 | $46 | [INFO] |

**Derived Values:**
- Read Timeout: 100 ms (calculated)
- Write Timeout: 250 ms (calculated)
- Total Sectors: 15,218,688
- Capacity: ~7 GB

### OCR Register (Operating Conditions) - All Fields

| Field | Bits | Raw | Value | Usage |
|-------|------|-----|-------|-------|
| Power Up Status | [31] | 1 | Ready | [INFO] |
| CCS | [30] | 1 | SDHC/SDXC (block addressing) | **[USED]** |
| UHS-II Status | [29] | 0 | Not UHS-II | [INFO] |
| S18A | [24] | 0 | 3.3V only | [INFO] |
| 3.5-3.6V | [23] | 1 | Supported | [INFO] |
| 3.4-3.5V | [22] | 1 | Supported | [INFO] |
| 3.3-3.4V | [21] | 1 | Supported | [INFO] |
| 3.2-3.3V | [20] | 1 | Supported | [INFO] |
| 3.1-3.2V | [19] | 1 | Supported | [INFO] |
| 3.0-3.1V | [18] | 1 | Supported | [INFO] |
| 2.9-3.0V | [17] | 1 | Supported | [INFO] |
| 2.8-2.9V | [16] | 1 | Supported | [INFO] |
| 2.7-2.8V | [15] | 1 | Supported | [INFO] |

**OCR Value:** $C0FF_8000

### SCR Register (SD Configuration) - All Fields

| Field | Bits | Raw | Value | Usage |
|-------|------|-----|-------|-------|
| SCR_STRUCTURE | [63:60] | 0 | SCR Version 1.0 | [INFO] |
| SD_SPEC | [59:56] | 2 | SD Physical Layer 2.00+ | **[USED]** |
| DATA_STAT_AFTER_ERASE | [55] | 1 | Data = 1 after erase | [INFO] |
| SD_SECURITY | [54:52] | 3 | SDHC (security v2.00) | [INFO] |
| SD_BUS_WIDTHS | [51:48] | $5 | 1-bit and 4-bit supported | [INFO] |
| SD_SPEC3 | [47] | 1 | SD 3.0 support: Yes | [INFO] |
| EX_SECURITY | [46:43] | 0 | No extended security | [INFO] |
| SD_SPEC4 | [42] | 0 | SD 4.0 support: No | [INFO] |
| SD_SPECX | [41:38] | 1 | 1 = Version 5.XX | [INFO] |
| CMD_SUPPORT | [36:32] | $03 | CMD20 (bit 32) + CMD23 (bit 33) | [INFO] |

**SD Version:** 5.xx (SD_SPEC=2, SD_SPEC3=1, SD_SPEC4=0, SD_SPECX=1; SD 9.10 Table 5-19). The demo shell's version label prints "SD 3.x" for this card because it stops at SD_SPEC4=0 and never reads SD_SPECX; the SCR decode here is the record.

### Filesystem (FAT32)

| Field | Value |
|-------|-------|
| MBR Partition Type | $0C (FAT32 LBA) |
| VBR Sector | 8,192 |
| OEM Name | P2FMTER |
| Volume Label | P2-XFER |
| Volume Serial | $0562_1275 |
| FS Type | FAT32 |
| Bytes/Sector | 512 |
| Sectors/Cluster | 8 (4 KB clusters) |
| Reserved Sectors | 32 |
| Number of FATs | 2 |
| Sectors per FAT | 14,854 |
| Root Cluster | 2 |
| Total Sectors | 15,210,496 |
| Data Region Start | Sector 29,740 |
| Total Clusters | 1,897,594 |

> **This is the P2FMTER volume the card carried when the page was written, not its factory format** (the factory cluster size was not recorded). The project formatter (`src/UTILS/isp_format_utility.spin2`, `calculateParameters()`) picks sectors per cluster from the volume's data sectors: up to 8 GB (16,777,216 sectors) 8, up to 16 GB 16, up to 32 GB 32, larger 64. For this card it picks **8 sectors per cluster (4 KB)**, the figure above.

### Test Results

| Test | Status | Notes |
|------|--------|-------|
| Card Init | PASS | CMD0/CMD8/ACMD41 sequence successful |
| CID Read | PASS | Worker cog routing |
| CSD Read | PASS | Worker cog routing |
| SCR Read | PASS | Worker cog routing |
| OCR Read | PASS | Cached during init |
| MBR Read | PASS | FAT32 LBA ($0C) partition |
| VBR Read | PASS | |
| Mount | PASS | |
| Regression | PASS | All tests pass |

### Notes

- **Gigastone-branded** card using shared OEM silicon (MID $9F)
- MID $9F + OID "TI" = common across Amazon, Kingston, Kodak, Micro Center, Silicon Power
- Likely a large contract manufacturer supplying multiple brands
- **"High Endurance"** product line for continuous recording (dashcams, security cameras)
- **MLC** (Multi-Level Cell) flash - more durable than TLC for write-intensive applications
- **10x** = marketing claim for endurance vs standard cards
- **HC I** = SDHC UHS-I interface
- **U1** = UHS Speed Class 1 (10 MB/s minimum write)
- Product name "00000" and revision "0.0" = OEM/white-label product
- Currently formatted with P2FMTER and used as primary development card
- Third different silicon source found in Gigastone cards
- **Stays silent on a read past its end.** A CMD17 for sector 15_218_688 (one past the last)
  got neither of the refusals the SD specification describes, an R1 error bit or a data error
  token, and the driver of the time gave up with E_TIMEOUT
  (`tools/logs/SD_RT_raw_sector_tests_261110-115049.log`, 2026-11-10, 320 MHz). The violet
  Gigastone 64GB (`$0000_0F14`) refuses the same read with an R1 error at once. The driver now refuses a
  sector past the card's end itself, before anything is sent, so this card's behaviour no
  longer reaches a caller.
