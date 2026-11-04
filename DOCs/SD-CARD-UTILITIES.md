# SD Card Utilities

This document describes the standalone utility programs included with the P2 SD Card Driver. These utilities help with card formatting, characterization, performance testing, and filesystem validation.

## Overview

The utilities are located in `src/UTILS/`. Each is a standalone top-level program you compile and run on its own -- see Running Utilities below.

### Utility Summary

| Utility | Purpose | Destructive? |
|---------|---------|:------------:|
| **SD_format_card.spin2** | FAT32 card formatter (standalone) | Yes |
| **SD_card_identify.spin2** | Two-line card identification | No |
| **SD_card_characterize.spin2** | Card register reader | No |
| **SD_performance_benchmark.spin2** | Throughput measurement | Yes* |
| **SD_FAT32_audit.spin2** | Deep filesystem scan, read-only (same engine as fsck) | No |
| **SD_FAT32_fsck.spin2** | Filesystem check & repair | Yes |

*Creates temporary test files that are deleted after testing.

---

## Running Utilities

Each utility is a standalone top-level program. Compile it, then download and run it
on the P2. From `src/UTILS/`:

```bash
# Compile (-I .. finds the driver in the parent directory)
pnut-ts -d -I .. <utility>.spin2

# Download and run, 2 Mbaud debug output
pnut-term-ts -r <utility>.bin
```

Installing `pnut-ts` and `pnut-term-ts`:
**[macOS](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-macOS.md#installing-pnut-term-ts-on-macos)**
· **[Windows](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-win.md#installing-pnut-term-ts-on-windows)**
· **[Linux/RPi](https://github.com/ironsheep/P2-vscode-langserv-extension/blob/main/TASKS-User-RPi.md#installing-pnut-term-ts-on-rpilinux)**

Each utility runs to completion and then halts, printing a completion banner. The
destructive ones say so before they act — read the warnings in each section below.

The `-t <seconds>` timeouts shown in the sections below matter only for unattended
capture; running interactively you simply watch the output.

---

## Utility Details

### 1. SD_format_card.spin2

**Purpose:** Format an SD card with a FAT32 filesystem.

Uses `isp_format_utility.spin2` (library) which provides the formatting logic.

**Usage:**
```bash
pnut-ts -d -I .. SD_format_card.spin2
pnut-term-ts -r SD_format_card.bin
```

**WARNING:** This will **ERASE ALL DATA** on the SD card!

**Creates:**
- MBR with single FAT32 LBA partition (type $0C)
- 4MB-aligned partition start (sector 8192)
- VBR (Volume Boot Record) with standard BPB
- The boot record's third sector (sector 2: zeros and the boot signature)
- Backup of the three boot record sectors at sectors 6, 7 (FSInfo) and 8
- FSInfo sector with free cluster tracking
- Dual FAT tables (FAT1 and FAT2)
- Root directory with volume label entry

The volume label is stored as the driver's `setVolumeLabel()` stores one: upper case, cut or
space-padded to 11 characters. A label that starts with `$E5` is written to the root entry as
`$05`. A label holding a character a FAT name may not hold (anything below a space, or
`" * + , . / : ; < = > ? [ \ ] |`), or one that starts with a space and has more after it, is
refused with nothing written. The same 11 bytes go to the root entry and to both boot sectors.
An empty label, or one of spaces only, means no label: the root gets no label entry and the boot
sectors hold `NO NAME`. The reserved area is 32 sectors plus the few that start the data area on
a cluster boundary, and a volume needs at least 65,541 clusters (16 more than the 65,525 that
divides FAT16 from FAT32).

**Cross-OS Compatibility:**
- Windows, macOS, and Linux compatible
- Follows Microsoft FAT32 specification
- Uses standard sector sizes and alignments

**Output:**
```
======================================================
  SD Card Format Utility
======================================================

WARNING: This will ERASE ALL DATA on the card!

Formatting card with label 'P2-BENCH'...

FORMAT SUCCESSFUL!

END_SESSION
```

---

### 2. SD_card_characterize.spin2

**Purpose:** Extract and display all card register information.

**Usage:**
```bash
pnut-ts -d -I .. SD_card_characterize.spin2
pnut-term-ts -r SD_card_characterize.bin
```

**Reads and Displays:**

| Register | Size | Information |
|----------|------|-------------|
| **CID** | 16 bytes | Manufacturer ID, OEM ID, Product Name, Revision, Serial Number, Manufacturing Date |
| **CSD** | 16 bytes | Card capacity, transfer speeds, command classes, read/write block sizes |
| **SCR** | 8 bytes | SD specification version, security features, bus widths supported |
| **OCR** | 4 bytes | Operating voltage ranges, card capacity status |
| **VBR/BPB** | 512 bytes | FAT32 filesystem parameters |

**Sample Output** — captured on a SharedOEM SDHC (8 GB marketing / 7,431 MiB actual),
v1.6.1, 2026-07-26. Abridged: the SCR, OCR and SD-Status sections are elided.
Registers are tagged `[USED]` where the driver acts on the field and `[INFO]` where
it is reported only.

```
##############################################
#  SD Card Characterization Report V3       #
#  All register fields - comprehensive      #
##############################################

Initializing SD card (no-mount mode)...
Card initialized successfully.

--- Reading Card Registers ---
  CID: OK (16 bytes)
  CSD: OK (16 bytes)
  SCR: OK (8 bytes)
  OCR: OK (4 bytes)
  SD Status: OK (64 bytes)

======== CID REGISTER (Card Identification) ========
[USED] = Field used by V3 driver
[INFO] = Informational only

[USED] MID (Manufacturer ID):     $9F (Shared OEM)
[INFO] OID (OEM/Application ID): $54 $49 (ASCII)
[INFO] PNM (Product Name):        [00000]
[INFO] PRV (Product Revision):    0.0
[INFO] PSN (Serial Number):       $0001_B9D5
[INFO] MDT (Manufacturing Date): 2021-09
[INFO] CRC7:                      $49

======== CSD REGISTER (Card Specific Data) ========

[USED] CSD_STRUCTURE:        1 (CSD Version 2.0)
       Card Type:            SDHC/SDXC (High/Extended Capacity)

--- Timing Parameters ---
[USED] TRAN_SPEED:           $32 (25 MHz max)
[USED] TAAC:                 $0E (read access time-1)
[USED] NSAC:                 0 (read access time-2, CLK cycles)
[USED] R2W_FACTOR:           2 (write time = read time x 4)
       Read Timeout:         100 ms (calculated)
       Write Timeout:        250 ms (calculated)

--- Capacity ---
[USED] C_SIZE:               14_861 (7_431 MiB)
       Marketing Capacity:   8 GB
       Actual Capacity:      7_431 MiB (7_795 MB decimal)
       Total Sectors:        15_218_688

  ... SCR, OCR and SD Status sections follow ...

##############################################
END_CHARACTERIZATION
##############################################
```

**Use Cases:**
- Identify card manufacturer and model
- Verify card capacity matches specification
- Check supported features before use
- Debug card compatibility issues
- Build a card database/catalog

---

### 3. SD_performance_benchmark.spin2

**Purpose:** Measure read/write throughput for real-world performance data.

**Usage:**
```bash
pnut-ts -d -I .. SD_performance_benchmark.spin2
pnut-term-ts -r SD_performance_benchmark.bin
```

**Measurements:**

| Category | Tests |
|----------|-------|
| **Mount/Unmount** | Timing for card initialization and filesystem mount |
| **Raw Sector** | Hardware-level read/write bypassing filesystem |
| **Multi-Sector** | CMD18/CMD25 bulk transfers (8, 32, 64 sectors) |
| **Filesystem** | Real-world file read/write through driver API |
| **Overhead** | File open/close timing |

**Test Sizes (Based on Embedded Use Cases):**

| Size | Use Case |
|------|----------|
| 512 B | Single log entry |
| 4 KB | Configuration file |
| 32 KB | Icon or small data batch |
| 128 KB | Small display image |
| 256 KB | Larger display image |

**Output Format** — captured on a SharedOEM SDHC (8 GB marketing / 7,431 MiB actual)
at 350 MHz sysclk and 25 MHz SPI, v1.6.1, 2026-07-26. Abridged. These are one card's
numbers, not a specification: throughput varies substantially between cards, so run it
on yours for figures you can rely on.

```
======================================================
  SD Card Performance Benchmark v2.0
======================================================

SysClk: 350 MHz
Iterations per test: 10

MOUNT:
  Mount time: 216.7 ms
  SPI Frequency: 25_000 kHz
  Volume: P2-BENCH
  Free: 7_426 MB (15_210_472 sectors)

------------------------------------------------------
  CARD IDENTIFICATION
------------------------------------------------------
  MID: $9F  Product: 00000
  CID: $9F $54 $49 $30 $30 $30 $30 $30
       $00 $00 $01 $B9 $D5 $01 $59 $93

------------------------------------------------------
  RAW SINGLE-SECTOR (1x512B per operation)
------------------------------------------------------

Single-Sector Read (10 iterations):
  1 sector(s) (512B): Min=817 Avg=849 Max=1_131 us => 603 KB/s

------------------------------------------------------
  RAW MULTI-SECTOR (CMD18/CMD25 bulk transfers)
------------------------------------------------------

Multi-Sector Read (CMD18):
  8 sector(s) (4_096B): Min=2_531 Avg=2_563 Max=2_845 us => 1_598 KB/s
  32 sector(s) (16_384B): Min=8_458 Avg=8_490 Max=8_772 us => 1_929 KB/s
  64 sector(s) (32_768B): Min=16_334 Avg=16_366 Max=16_648 us => 2_002 KB/s

File Read (open + read + close):
  4KB: Min=5_760 Avg=5_879 Max=6_951 us => 696 KB/s
  32KB: Min=50_720 Avg=50_926 Max=52_776 us => 643 KB/s
  128KB: Min=203_818 Avg=204_023 Max=205_863 us => 642 KB/s

File Open/Close:
  Open:  Min=149 Avg=270 Max=1_357 us
  Close: Min=37 Avg=37 Max=37 us

  ... single-sector write, CMD25 write and unmount sections follow ...

======================================================
  Benchmark Complete
======================================================
```

Every measurement reports `Min`/`Avg`/`Max` across its iterations, so a single slow
outlier is visible rather than averaged away.

**Statistics:**
- Each measurement repeated 10 times
- Reports min/avg/max values
- Calculates throughput in KB/s and MB/s

**Use Cases:**
- Establish performance baselines
- Compare different SD cards
- Measure impact of driver optimizations
- Verify production card performance

---

### 4. SD_FAT32_audit.spin2

**Purpose:** Verify FAT32 filesystem integrity without modifying the card.

`audit` and `fsck` are **two front-ends over one four-pass engine** — structural
integrity, chain validation, lost-cluster detection, and free-count verification.
The only difference is that `audit` suppresses every write: repair lines are
reported in the conditional -- each finding reads `needs repair: N lost clusters`,
and the run closes `Nothing was repaired -- run SD_FAT32_fsck to fix what is listed
above.` with `STATUS: REPAIRS NEEDED`. Nothing on the card is changed. Run `audit` first; run `fsck` when you want the repairs applied.

> **Since v1.6.0.** `audit` previously ran a shallower single-pass check and could
> report a damaged card as clean — notably a card carrying lost clusters from the
> pre-v1.6.0 write-path defect. It now runs the full scan. The separate
> check-only tool (`SD_FAT32_check`) is gone; `audit` supersedes it.

**Usage:**
```bash
pnut-ts -d -I .. SD_FAT32_audit.spin2
pnut-term-ts -r SD_FAT32_audit.bin
```

**Read-Only:** This tool does NOT modify any data on the card.

**Checks Performed:**

| Structure | Validations |
|-----------|-------------|
| **MBR** | Boot signature, boot flag, partition type, partition boundaries |
| **VBR** | Jump instruction, BPB fields, extended signature; a boot sector the driver's `mount()` would refuse stops the run before any pass, in audit and fsck alike. A value the specification forbids (a sectors-per-cluster that is not a power of 2, no reserved sectors, a filesystem version other than 0:0, a FAT12/16 size field, a total beyond the partition) is damage: a failed check and an error. A legal value the driver does not support (1024, 2048 or 4096 bytes per sector, one FAT, FAT mirroring disabled) is `[UNSUPPORTED]`, not an error, and the run ends `STATUS: UNSUPPORTED`. A legal value that differs from the formatter's layout (root cluster other than 2, other hidden sectors, an absent extended boot signature while the serial number, label and type are zero) is a `[NOTE]` and changes nothing; a sectors-per-FAT no FAT32 table can have stops the run, and a cluster count larger than the FAT holds is reported as an error |
| **Backup VBR** | Matches primary VBR, at the sector the boot sector's `BPB_BkBootSec` names (none when it is 0) |
| **FSInfo** | All three signatures valid, in the sector the boot sector's `BPB_FSInfo` names; the copy beside the backup boot record is not kept up to date by the FAT specification, so it is not compared |
| **FAT Tables** | FAT[0], FAT[1] (its clean-shutdown and no-disk-error bits may be clear) and the root cluster's cell valid; FAT1 and FAT2 match in every sector. A volume with one FAT, or with FAT mirroring disabled, is legal but not supported: it is refused before any pass, nothing is changed, and the run ends `STATUS: UNSUPPORTED` |
| **Directories and chains** | Every cluster chain valid and free of bad clusters, no cross-links, no stranded entries; a chain too short for its file's size, and a size of 0 with a first cluster, are errors (not repaired), a chain longer than the size needs is a note; each subdirectory's `.` and `..` name the right clusters (reported, not repaired), and no directory but `..` lacks a first cluster |
| **Lost clusters** | Allocated clusters that no file or directory references |
| **Free count** | FSInfo free count matches the FAT |

**Sample Output** — captured on Card 1 (SharedOEM SDHC 7 GB), v1.6.1, 2026-07-26.
Abridged: the MBR and VBR check lines are elided by count.

```
==============================================
  FAT32 Audit (via isp_fsck_utility)
==============================================

=== FAT32 Filesystem Audit ===
Read-only -- nothing on this card is changed.
Card: 15218688 sectors (7431 MB)

  Geometry:
    Partition start:  8192
    Sectors/cluster:  8
    Sectors/FAT:      14854
    Total clusters:   1897594
    Root cluster:     2
    Data start:       37932

Checking MBR (sector 0)...
  [PASS] MBR boot signature ($AA55)
  ... 4 more MBR checks ...

Checking VBR (boot sector)...
  [PASS] VBR jump ($EB or $E9)
  ... 17 more VBR checks ...

--- Pass 1: Structural Integrity ---
  [OK] Backup VBR matches
  [OK] FSInfo signatures
  [OK] Backup FSInfo matches
  [OK] FAT[0] media type
  [OK] FAT[1] EOC marker
  [OK] FAT[2] root cluster
  Pass 1: 0 repairs

--- Pass 2: Directory & Chain Validation ---
  Dirs: 1  Files: 0
  [OK] No lost clusters
  Pass 2/3: 0 repairs

--- Pass 4: FAT Sync & Free Count ---
  [OK] FAT1 and FAT2 in sync
  Free clusters: 1897593
  [OK] FSInfo free count correct
  Pass 4: 0 repairs


=== AUDIT COMPLETE ===
Errors: 0  Repairs needed: 0
Warnings: 0
Structural checks: 23 pass, 0 fail
Directories: 1  Files: 0
This filesystem is healthy.
STATUS: CLEAN

END_SESSION
```

An audit reports what it *would* fix — `Repairs needed:`, and `needs repair:` on each
finding — because it writes nothing. `SD_FAT32_fsck` reports the same findings as
`repaired:` and closes `=== FSCK COMPLETE ===` / `STATUS: REPAIRED`. Lost-cluster
recovery has no banner of its own: it runs inside pass 2 per bitmap window, so its
counts appear as `Pass 2/3`.

**Use Cases:**
- Verify filesystem after running tests
- Check card health before deployment
- Debug mount failures
- Validate format utility output

---

### 5. SD_FAT32_fsck.spin2

**Purpose:** Check and repair FAT32 filesystem corruption.

**Usage:**
```bash
pnut-ts -d -I .. SD_FAT32_fsck.spin2
pnut-term-ts -r SD_FAT32_fsck.bin
```

**WARNING:** This tool **modifies the card** to repair detected problems. Run the audit tool first if you want a read-only check.

**Four-Pass Architecture:**

| Pass | Name | Purpose |
|------|------|---------|
| **Pass 1** | Structural Integrity | Repair VBR backup, FSInfo signatures/backup, FAT[0]/[1]/[2] entries |
| **Pass 2** | Directory & Chain Validation | Walk directory tree, validate cluster chains, detect cross-links, recover entries stranded past a spurious end-of-directory marker (windowed) |
| **Pass 3** | Lost Cluster Recovery | Free allocated clusters not referenced by any file or directory (per window, interleaved with Pass 2) |
| **Pass 4** | FAT Sync & Free Count | Synchronize FAT1 -> FAT2, correct FSInfo free cluster count |

**Repairs Performed:**

| Category | Repairs |
|----------|---------|
| **VBR** | Restore backup VBR from primary |
| **FSInfo** | Fix lead/struct/trail signatures, restore backup |
| **FAT entries** | Fix media type (FAT[0]), EOC marker (FAT[1]), the root cluster's cell (the cluster the boot sector names, usually FAT[2]) |
| **Cluster chains** | Truncate chains with bad references |
| **Cross-links** | Detect clusters referenced by multiple chains |
| **Stranded entries** | Rewrite a spurious `$00` end-of-directory marker as `$E5` |
| **Lost clusters** | Free allocated but unreferenced clusters |
| **FAT sync** | Copy FAT1 to FAT2 where sectors differ |

### A Checker That Cannot Read the Media Never Reports CLEAN

Every sector read in the scan engine is checked. A failed read is reported as
`ERROR: Could not read sector N (status S) -- contents unknown`, where S is the error code
the driver returned, and counted, which is what keeps the run off the CLEAN verdict — that
verdict is computed from the error count.

This matters more here than anywhere else in the codebase. An unchecked read leaves the
*previous* sector's contents in the buffer, and the caller then validates those stale
bytes as directory entries or FAT data. The tool would either invent corruption that is
not on the card, or certify a sector it never actually saw. Callers therefore treat a
failed read as "contents unknown" and skip whatever they were about to conclude:

- MBR and VBR checks are skipped rather than run against stale bytes.
- The VBR-backup, FSInfo-backup and FAT1/FAT2 comparisons abort rather than report a
  mismatch that may not exist.
- A directory walk stops rather than parse stale bytes as entries.
- The stranded-entry look-ahead reports nothing, because repairing a directory terminator
  on the strength of bytes that could not be read would be the worse mistake.
- `writeFAT()` abandons its repair. It is a read-modify-write over a whole FAT sector, so
  flushing a cache that was never filled would overwrite 127 live entries and turn an
  unreadable sector into a destroyed one.

### Entries Stranded Past an End-of-Directory Marker

Stopping a directory scan at a `$00` first byte is correct FAT32 behavior — it is what
ends every healthy directory, and it is never treated as damage on its own. It *is*
damage when live entries survive **beyond** it: a conforming scan stops early, so those
files are unreachable, and their cluster chains look unreferenced to the lost-cluster
pass.

That combination is why this is repaired rather than merely reported. Left alone, Pass 3
frees the chains while the entries stay physically in place still pointing at them. The
filesystem is then internally inconsistent, and the stale entries resurrect as soon as the
directory refills and those clusters have been handed to something else.

The repair writes `$E5` — "deleted, keep scanning" — over the spurious `$00`. A conforming
scan then continues into the later sectors and the stranded entries become reachable
again. **No data is invented**: a terminator becomes a tombstone, and nothing else
changes. Because the detection runs inside the Pass 2 walk, the recovered chains are
marked live before Pass 3 looks at them, so they are never freed.

The look-ahead only fires when it actually finds a live entry past the marker, so the
trailing `$00` of a healthy directory is left untouched.
| **Free count** | Recalculate and update FSInfo free cluster count |

**Memory Requirements:**

The cluster bitmap uses 256 KB of P2 hub RAM (LONG[65536]), covering up to 2,097,152 clusters per window. For cards exceeding 2 million clusters (approximately 64 GB), the utility uses windowed bitmap scanning -- processing the cluster space in 2M-cluster passes. The directory tree is re-walked for each window, and lost cluster recovery runs after each window. This extends full 4-pass validation to cards of any size.

**Sample Output** — captured on Card 1 (SharedOEM SDHC 7 GB), v1.6.1, 2026-07-27.
Complete: every structural check line is shown as the utility prints it.

```
=== FAT32 Filesystem Check & Repair ===
Card: 15218688 sectors (7431 MB)

  Geometry:
    Partition start:  8192
    Sectors/cluster:  8
    Sectors/FAT:      14854
    Total clusters:   1897594
    Root cluster:     2
    Data start:       37932


Checking MBR (sector 0)...
  [PASS] MBR boot signature ($AA55)
  [PASS] Partition 1 boot flag ($00/$80)
  [PASS] Partition type FAT32 ($0B or $0C)
  [PASS] Partition start > 0
    Partition start: sector 8192
  [PASS] Partition size > 0
    Partition size: 15210496 sectors

Checking VBR (boot sector)...
  [PASS] VBR jump ($EB or $E9)
  [PASS] VBR boot signature ($AA55)
  [PASS] Bytes/sector = 512
  [PASS] Sectors/cluster power of 2
    Sectors/cluster: 8
  [PASS] Reserved sectors = 32
  [PASS] Number of FATs = 2
  [PASS] Root entry count = 0 (FAT32)
  [PASS] Total sectors 16-bit = 0
  [PASS] Media type valid ($F0/$F8)
    Media type: $F8
  [PASS] FAT size 16-bit = 0
  [PASS] Hidden sectors valid (0 or partition start)
    Hidden sectors: 8192
  [PASS] Total sectors 32-bit > 0
    Total sectors: 15210496
  [PASS] Sectors per FAT > 0
    Sectors/FAT: 14854
  [PASS] Root cluster = 2
  [PASS] FSInfo at sector 1
  [PASS] Backup boot at sector 6
  [PASS] Extended boot sig = $29
  [PASS] FS type = FAT32

--- Pass 1: Structural Integrity ---
  [OK] Backup VBR matches
  [OK] FSInfo signatures
  [OK] Backup FSInfo matches
  [OK] FAT[0] media type
  [OK] FAT[1] EOC marker
  [OK] FAT[2] root cluster
  Pass 1: 0 repairs

--- Pass 2: Directory & Chain Validation ---
  Dirs: 1  Files: 0
  [OK] No lost clusters
  Pass 2/3: 0 repairs

--- Pass 4: FAT Sync & Free Count ---
  [OK] FAT1 and FAT2 in sync
  Free clusters: 1897593
  [OK] FSInfo free count correct
  Pass 4: 0 repairs


=== FSCK COMPLETE ===
Errors: 0  Repairs: 0
Warnings: 0
Structural checks: 23 pass, 0 fail
Directories: 1  Files: 0
This filesystem is healthy.
STATUS: CLEAN

END_SESSION
```

Lost-cluster recovery has no pass banner of its own: it runs inside pass 2 per
bitmap window, so the counts report as `Pass 2/3`. A read-only `SD_FAT32_audit`
run prints the same passes but closes with `=== AUDIT COMPLETE ===`,
`Repairs needed:` in place of `Repairs:`, and — when there is anything to fix —
`STATUS: REPAIRS NEEDED` with a pointer to `SD_FAT32_fsck`.

**Status Messages:**
- **CLEAN** - No errors or repairs needed
- **REPAIRED** - Errors found and successfully repaired
- **ERRORS REMAIN** - Some errors could not be automatically repaired

**Use Cases:**
- Repair filesystem after unexpected power loss or reset
- Fix corruption after failed write operations
- Recover lost disk space from orphaned cluster chains
- Synchronize FAT1 and FAT2 after partial writes
- Verify and correct FSInfo free cluster count
- Run after audit reports failures to auto-repair them

---

## Directory Structure

```
src/UTILS/
├── SD_format_card.spin2            # FAT32 card formatter
├── SD_card_identify.spin2          # Two-line card identification
├── SD_card_characterize.spin2      # Card register reader
├── SD_performance_benchmark.spin2  # Throughput measurement
├── SD_FAT32_audit.spin2            # Filesystem validator
├── SD_FAT32_fsck.spin2             # Filesystem check & repair
├── isp_format_utility.spin2        # FAT32 format library (used by SD_format_card)
├── isp_fsck_utility.spin2          # Combined FSCK + Audit library (runs in temp cog)
└── isp_string_fifo.spin2           # Lock-free inter-cog string FIFO
```

---

## Recommended Workflow

### New Card Setup

1. **Identify** - Quick two-line card summary
   ```bash
   pnut-ts -d -I .. SD_card_identify.spin2 && pnut-term-ts -r SD_card_identify.bin
   ```

2. **Characterize** - Read card registers to identify the card
   ```bash
   pnut-ts -d -I .. SD_card_characterize.spin2 && pnut-term-ts -r SD_card_characterize.bin
   ```

3. **Format** - Create clean FAT32 filesystem
   ```bash
   pnut-ts -d -I .. SD_format_card.spin2 && pnut-term-ts -r SD_format_card.bin
   ```

4. **Audit** - Verify filesystem structure
   ```bash
   pnut-ts -d -I .. SD_FAT32_audit.spin2 && pnut-term-ts -r SD_FAT32_audit.bin
   ```

5. **Benchmark** - Measure performance baseline
   ```bash
   pnut-ts -d -I .. SD_performance_benchmark.spin2 && pnut-term-ts -r SD_performance_benchmark.bin
   ```

### After Testing

Run the audit tool to verify filesystem integrity:
```bash
pnut-ts -d -I .. SD_FAT32_audit.spin2 && pnut-term-ts -r SD_FAT32_audit.bin
```

If the audit reports failures, run FSCK to auto-repair:
```bash
pnut-ts -d -I .. SD_FAT32_fsck.spin2 && pnut-term-ts -r SD_FAT32_fsck.bin
```

---

## Hardware Configuration

All utilities use the P2 Edge default pin configuration:

```spin2
CON
    SD_CS   = 60    ' Chip Select
    SD_MOSI = 59    ' Master Out Slave In
    SD_MISO = 58    ' Master In Slave Out
    SD_SCK  = 61    ' Serial Clock
```

Modify the `CON` section in each utility if using different pins.

---

## License

MIT License - See LICENSE file for details.

Copyright (c) 2026 Iron Sheep Productions, LLC
