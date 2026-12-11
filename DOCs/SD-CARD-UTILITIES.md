# SD Card Utilities

This document describes the standalone utility programs included with the P2 SD Card Driver. These utilities help with card formatting, characterization, performance testing, and filesystem validation.

## Overview

The utilities are located in `src/UTILS/`. Each is a standalone top-level program you compile and run on its own -- see Running Utilities below.

### Utility Summary

| Utility | Purpose | Destructive? |
|---------|---------|:------------:|
| **SD_format_card.spin2** | FAT32 card formatter (standalone) | Yes |
| **SD_card_identify.spin2** | Card identification: registers, read statuses and catalog key lines | No |
| **SD_card_characterize.spin2** | Card register reader | No |
| **SD_performance_benchmark.spin2** | Throughput measurement | Yes* |
| **SD_FAT32_audit.spin2** | Deep filesystem scan, read-only (same engine as fsck) | No |
| **SD_FAT32_fsck.spin2** | Filesystem check & repair | Yes |

*Writes a 64-sector region of free clusters and restores it, and creates and deletes `PERFTEST.BIN`; with
`-D READ_ONLY` it writes nothing.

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

**WARNING:** This formats the seated card **at once** and destroys its filesystem. It is a quick format: the
volume's structures are rewritten, and the old data area is made inaccessible but not overwritten. It also zeroes
sectors 1-33 and the card's last 33 sectors, so a stale GPT does not survive. The program formats whatever card is
seated; it prints the card's CID (a `REG-CID:` line) before the first write, and a `WARNING:` line when the CID cannot
be read. The project's own test runners build it with `-D FORMAT_EXPECT_CID`, which refuses, before anything is
written, a card whose CID it cannot read (or reads as a stuck line, bytes 0-14 all equal), a card their card table
refuses, or a card other than the one they identified; a build you make yourself has no such check. The bench build is described
under "BENCH BUILD" in the leading comment of `isp_format_utility.spin2`.

A program of your own that declares the driver itself (`micro_sd_fat32_fs`) as well as `isp_format_utility.spin2` must
export `SD_INCLUDE_RAW` and `SD_INCLUDE_HEALTH` from its top-level file with `#pragma exportdef`
([the conditional-compilation guide](CONDITIONAL-COMPILATION-GUIDE.md) gives the form each compiler needs). The driver
image the two share is then built with the top-level set, and without those two the program does not compile. A
program that declares only the utility gets them from the utility. Exporting `SD_INCLUDE_REGISTERS` from the top-level
file the same way adds the `REG-CID:` line. Under pnut-ts and FlexSpin a `#define` alone stays in the file that holds
it and reaches neither the utility nor the driver: the format then prints no `REG-CID:` line, and no error says so.

**Creates:**
- MBR with single FAT32 LBA partition (type $0C)
- A partition start on the alignment boundary: sector 8192 (4 MB) on a card of up to 32 GB, sector 32,768 (16 MB)
  above that, or the card's allocation unit when that is larger (below)
- VBR (Volume Boot Record) with standard BPB
- The boot record's third sector (sector 2 of the partition: zeros and the boot signature)
- Backup of the three boot record sectors at sectors 6, 7 (FSInfo) and 8 of the partition
- FSInfo sector with free cluster tracking
- Dual FAT tables (FAT1 and FAT2)
- Root directory with volume label entry

The volume label is stored as the driver's `setVolumeLabel()` stores one: upper case, cut or
space-padded to 11 characters. A label that starts with `$E5` is written to the root entry as
`$05`. A label holding a character a FAT name may not hold (anything below a space, or
`" * + , . / : ; < = > ? [ \ ] |`), or one that starts with a space and has more after it, is
refused with nothing written. The same 11 bytes go to the root entry and to both boot sectors,
except that a first byte of `$E5` is `$05` in the root entry, and a volume with no label has no
root entry. An empty label, or one of spaces only, means no label: the root gets no label entry and the boot
sectors hold `NO NAME`. The reserved area is at least 32 sectors, padded so that the data area starts on the
alignment boundary (below), and a volume needs at least 65,541 clusters (16 more than the 65,525 that
divides FAT16 from FAT32).

**Allocation-unit alignment.** The partition start and the data area both start on one boundary B, so a cluster does
not straddle an allocation-unit boundary of the card and a write of whole clusters lands on whole units. B is the
card's allocation unit (AU_SIZE in its SD Status register, which a build with the driver's register tier,
`SD_INCLUDE_REGISTERS`, reads) when that unit is a multiple of the boundary of the card's capacity class, and the class
boundary otherwise. The class boundary is 4 MB (8,192 sectors) for a card of up to 32 GB and 16 MB (32,768 sectors)
above that. B is the class boundary when the card reports no unit, when its SD Status cannot be read, when the unit is
smaller than the class boundary or not a multiple of it (the 12 MB and 24 MB units on a card above 32 GB), and when a
layout on the unit's boundary would need more than 65,535 reserved sectors (a 32 or 64 MB unit can); the BPB's
reserved-sector field is 16 bits. The reserved sectors take up the padding, so up to a few boundaries' worth of sectors
in front of the data area are reserved and unused. The SD Association's formatter, run on cards of 8, 16 and 32 GB,
also starts the partition and the data area on the 4 MB class boundary, and does not read the allocation unit. The
layout the sample below shows (a 7 GB card with a unit of 4 MB or less) has its data area at sector 40,960, a
multiple of 8,192.

**Cluster size.** The volume's size picks it: 4 KB clusters (8 sectors) up to 8 GB, 8 KB up to 16 GB, 16 KB up to 32 GB
and 32 KB above. The SD Association's formatter used 32 KB at 8 GB and 32 GB when measured, so these are smaller on purpose: an
embedded program tends to hold many small files, and on an 8 GB card (15,351,808 sectors) 4 KB clusters (1,913,856 of them)
hold 1,913,855 one-cluster files, the root directory using one, against 239,615 at 32 KB (239,616 clusters). The price is a larger FAT (14,953 sectors at 4 KB against 1,873 at 32 KB),
so a whole-FAT scan (a free-space count, the audit, fsck) reads more, and a large file's chain takes more hops, one
FAT cell per cluster. To choose the size, define one build symbol `FORMAT_SPC_<n>` (n = 1, 2, 4, 8, 16, 32 or 64
sectors per cluster) when you build the format program (`pnut-ts -d -D FORMAT_SPC_64 ...`); `FORMAT_SPC_64` gives 32 KB
clusters on any card. More than one symbol stops the build.

**Compatibility:** the volume follows the Microsoft FAT32 specification (fatgen103) with standard sector sizes.
Mounting it on Windows, macOS and Linux has not been verified.

**Capacity check:** before the layout is written, the utility saves sector 3, the sector 3 above each power of two from
8,192 that lies below the card's last sector, and the card's last sector, writes each a test pattern, reads each back and
compares all 512 bytes, and puts the saved contents back. A card that wraps at a power-of-two size (a high sector reads
and writes a low one) fails this and the format is refused. It proves only the sectors it uses: a card that wraps at
another size, or fails only between those sectors, is not caught; only a test that writes and reads back the whole card
(H2testw or F3, on a PC) proves a capacity completely. Sector 0 and the partition table are not used.

**Safety:** the MBR is written last, so a format that stops partway leaves the card with no partition, never with a
wrong one. After the last write, 12 structure sectors are read back and compared byte for byte, and a mismatch fails
the format. The compare buffer is filled with the complement of the expected bytes before each read, so a read that
reports success without delivering the sector fails too.

**Output** (abridged: `...` marks lines left out, and the numbers depend on the card):
```
CLOCK: 270_000_000

======================================================
  SD Card Format Utility
======================================================

WARNING: This formats the seated card AT ONCE and destroys its filesystem!
         (a quick format: the old data area is made inaccessible, not overwritten)

Formatting card with label 'P2-BENCH'...
==============================================
  SD Card FAT32 Formatter (quick format)
  Volume Label: [P2-BENCH   ]
==============================================

* Initializing SD card...
  REG-CID: $xx $xx $xx $xx $xx $xx $xx $xx $xx $xx $xx $xx $xx $xx $xx $xx
* Reading card size...
  Card: 15_218_688 sectors (7_431 MB)
* Calculating filesystem parameters...
  Sectors/cluster: 8
...
* Writing MBR (commit)...
* Verifying by read-back...
  12 sectors read back and matched

==============================================
  FORMAT WRITTEN AND VERIFIED
...

FORMAT SUCCESSFUL!

END_SESSION
```

---

### 2. SD_card_identify.spin2

**Purpose:** Quick card identification for catalog entries and benchmarking. It reads the card's registers and two sectors, and it never mounts. Every call it makes reads; the driver's own init can touch a card in a bad state (see the caveats below).

**Usage:**
```bash
pnut-ts -d -I .. SD_card_identify.spin2
pnut-term-ts -r SD_card_identify.bin
```

**Output Format:**
```
L1: MID $03 (vendor guess: SanDisk) SE16G SDHC claimed 14GB [FAT32] SD 3.x rev1.0 SN:$4E33_00C4 2018/07
L2: Class 6, U0, V0, SPI 25000 kHz  [MSWIN4.1]
L3: CSD claims TRAN_SPEED = 25 MHz (raw $32); cardWarnings() = $00
L4: command-CRC ENFORCES (probe=1); capabilities=$08, warnings=$00
```

Line 1 contains identity: the manufacturer ID with a vendor guess (several brands share an ID, so the name is never an identity), product name, card type, the capacity the card's CSD claims, filesystem, SD spec version, firmware revision, serial number, and manufacturing date. Line 2 contains performance class, the SPI clock and the OEM formatter name. Line 3 is the CSD's transfer-rate claim and the driver's warning flags, and line 4 the command-CRC scan. A register that could not be read is reported with its status and is never shown as a value. Below these the utility prints machine-readable lines (raw CID, SCR and CSD, the read statuses and a closing self-check) that the catalog tools read.

Where a register or a read is missing, a line takes another form: the size reads "claimed unknown, CSD unread" when the CSD was not read, the card type of a card with the OCR's CCS bit set reads `SDHC/SDXC` (the class not known) when the CSD was not read, claims no size the program decodes, or claims the 2^32 sectors of the out-of-spec C_SIZE `$3F_FFFF` (which the driver's `cardSizeSectors()` reads as 0, size not known, so every utility prints `SDHC/SDXC` for that card), L1 carries `crc7-BAD` or `date-INVALID` ahead of `SN:` when the CID's CRC7 does not match or its date is not a month of 1 to 12, L3 reads "CSD unread" in place of the claim, and L2 ends `(ACMD13 unavailable)` when SD Status was not read. When the CID could not be read, L1 and the catalog key lines are withheld. The product name and OEM id are sanitized: printable ASCII other than space, `_`, `=`, `:`, `$`, `[` and `]` passes; any other byte becomes `?` (an empty name is `-`). The header of `SD_card_identify.spin2` lists every line it prints, in order, and the forms that stand in for them.

**Machine lines** (read by the catalog tools):
- `CLOCK:`, `init replies:` and `init notes:` show the system clock and what the card said to init. A reply of `$FF` is no reply at all.
- `REG-CID:`, `REG-SCR:` and `REG-CSD:` are the raw register bytes, printed only when the read succeeded; `CID-READ: status=<n>` (likewise `SCR-READ:`, `CSD-READ:`) stands in for a register whose read failed.
- `REG-CRC7:` is 1 when a register's own CRC7 and end bit match the bytes read.
- `LAYOUT:` says what sector 0 is (`mbr`, `vbr`, `nosig` or `unread`) and, for an MBR, its first partition.
- `ID-READ:` gives the read status of each read (0 is success). `mid_match` is a one-byte comparison of the manufacturer ID with the one the driver holds from init: 0 when this program's CID read failed or the two differ. When init could not read the CID the driver holds 0, so `mid_match` is then 0 unless this read's manufacturer ID is itself `$00`.
- `CRC-SCAN:`, `SILICON-KEY:`, `CARD-ID:` and `CATALOG-CARD:` are the command-CRC verdict and the keys the catalog files the card under.
- `IDENTIFY-RESULT:` and `STOP:` close the run. `STOP:` gives what `stop()` returned and `crc_on_after_stop`, which is the driver's record, not a reading of the card. `stop()` sends CMD59(0) only when the driver records checking on and the card answered init. A card sent none keeps the record it had, which is 0 when checking was never recorded on. Of a CMD59(0) that was sent, only one the card takes with a clean reply (no CRC-error, illegal-command, address or parameter bit) is recorded as off. A card that refuses a command on its CRC-7 or as illegal does not execute it and keeps its state (Physical Layer 4.6.1), so either refusal leaves the record on. 4.6.1 does not cover a refusal with an address or parameter error (R1 bits 5 and 6, 7.3.2.1); the driver leaves the record on for that one too, as its own choice, because nothing shows the card took the command. One that draws no reply at all leaves the record as it was. So 0 means the card took the CMD59(0), or checking was already recorded off. 1 means the card may still be checking: the CMD59(0) was refused, or drew no reply, or, when checking was recorded on, `stop()` found the worker already stopped and so sent the card nothing. The `STOP:` status never carries the CMD59(0)'s result.
- `instrument ok` (or `instrument BROKEN: <reason>`) judges the instrument, never the card, then `END_SESSION`.

**Read-only, with three caveats.** Every call the program makes reads: registers, SD Status and two sectors. Inside `initCardOnly()` the driver does more, and a card in a bad state is touched by it.
1. The command-CRC probe sends CMD59 and one deliberately wrong command.
2. Init sends CMD12 first, then its CMD0s.
3. `stop()` sends CMD0 to a card that answered init, after waiting out the card's busy. CMD0 ends any programming, so a card still programming when that wait reaches the busy ceiling is sent nothing more and is left to its power cycle.

**Use Cases:**
- Generate card catalog entries
- Identify unknown cards before benchmarking
- Quick card verification during testing

---

### 3. SD_card_characterize.spin2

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
[USED] = Field used by the driver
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

### 4. SD_performance_benchmark.spin2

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

**Clock:** a build with no clock symbol runs at 320 MHz. Add one `-D SD_TEST_CLK_<MHz>`
symbol (200, 201, 250, 251, 300, 301 or 340) to run at another clock, for example
`-D SD_TEST_CLK_300` or `-D SD_TEST_CLK_250` (each gives an exact 25 MHz SCK); two clock
symbols together stop the compile.

**What it writes to the card, and what it puts back:**
- **Raw write tests** write one 64-sector region inside the mounted volume's data area, in
  clusters that are free in every FAT copy (the lowest such run, found by scanning the FAT
  upward). The region's original content is read first, and written back and read back after
  the raw tests. A region that cannot be restored prints `ERROR:` and names the sectors.
  If no free region is found, the raw write tests do not run and a `TIER SKIPPED: raw_write`
  line says why.
- **File tests** create `PERFTEST.BIN` in the root directory and delete it again. If a file
  of that name already exists, the file tests do not run (`TIER SKIPPED: file ...`) and the
  existing file is left alone.
- **`-D READ_ONLY`** makes no call that writes a sector or creates a file: the raw tests only
  read, the file tests and the free-space count are not run.
- With no mountable FAT32 volume the raw tests run reads only, from sector 0 onward.
- The free-space line calls `freeSpace()`, which counts the FAT when the driver holds no
  trusted count; on a large card that can take several seconds.

**Output Format** (the shape of the transcript; every number below is a placeholder, and
throughput varies substantially between cards, so run it on yours for figures you can rely on):
```
SD Card Performance Benchmark v2.0
Driver version: <version>
SysClk: <MHz> MHz
MOUNT:
  Mount time: <n>.<n> ms
  SPI Frequency: <n> kHz
  Volume: <label>
  Free: <n> MB (<n> sectors)
  Card: MID=$<hex> OID='<xx>' PNM='<name>' rev <n>.<n>
CATALOG-CARD: tool=performance_benchmark drv=<version> mid=$<hex> pnm=<name> ...
  Raw region: 64 sectors from sector <n> (from cluster <n>, free in all <n> FAT copies)
Single-Sector Read (10 iterations):
  1 sector(s) (512B): Min=<n> Avg=<n> Max=<n> us => <n> KB/s  [<n>% of bus, <limiter>]
CATALOG-ROW: instr=throughput run=1 op=raw_read bytes=512 avg_us=<n> ... arm=std
  ...raw write, multi-sector (8/32/64 sectors) and file write/read lines in the same shape...
File Open/Close:
  Open:  Min=<n> Avg=<n> Max=<n> us
  Close: Min=<n> Avg=<n> Max=<n> us
Unmount:
  Unmount time: <n> ms
  Driver stopped
  Benchmark Complete
```
A failure of any step prints a line beginning `ERROR:`, and the size it concerns prints no
`CATALOG-ROW`. A tier that did not run in a build that should have run it prints a
`TIER SKIPPED: <tier> <why>` line.

Every measurement reports `Min`/`Avg`/`Max` across its iterations, so a single slow
outlier is visible rather than averaged away.

**Machine-readable rows.** Each size also prints one `CATALOG-ROW:` line, the source of the
published performance figures. Its fields, in order, are `instr run op bytes avg_us min_us
max_us kbps pct_bus limiter spi_hz crc_val crc_retries crc_mismatch moved arm`. `moved` is the
bytes one iteration moved and always equals `bytes`, so a row can be checked from its own text.
A row is printed only for a transfer proven whole:

- **Raw read and raw write:** every iteration returned SUCCESS and the driver counted every
  sector. A raw write's row is printed after its read-back compared equal; a write that fails
  the read-back prints its `ERROR: VERIFY` lines and no row.
- **File write and file read:** every iteration moved exactly the requested bytes, every
  close returned SUCCESS, and the data compared equal to the pattern written. Otherwise the
  benchmark prints a line such as `ERROR: <what> moved <n> of <m> (status <s>)`, and no row for
  that size.

`tools/catalog_generate.py` refuses a transcript that carries a line beginning `ERROR:`.

**Statistics:**
- Each measurement repeated 10 times
- Reports min/avg/max values
- Calculates throughput in KB/s (1 KB = 1000 bytes)

**Use Cases:**
- Establish performance baselines
- Compare different SD cards
- Measure impact of driver optimizations
- Verify production card performance

---

### 5. SD_FAT32_audit.spin2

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
| **VBR** | Jump instruction, BPB fields, extended signature; a boot sector the driver's `mount()` would refuse stops the run before any pass, in audit and fsck alike. A value the specification forbids (a sectors-per-cluster that is not a power of 2, no reserved sectors, a filesystem version other than 0:0, a FAT12/16 size field, a total beyond the partition) is damage: a failed check and an error. A legal value the driver does not support (1024, 2048 or 4096 bytes per sector, one FAT, FAT mirroring disabled) is `[UNSUPPORTED]`, not an error, and the run ends `STATUS: UNSUPPORTED`. A legal value that differs from the formatter's layout (root cluster other than 2, other hidden sectors, an absent extended boot signature while the serial number, label and type are zero) is a `[NOTE]` and changes nothing; a sectors-per-FAT no FAT32 table can have stops the run, and a cluster count larger than the FAT holds is reported as an error (and fsck then writes nothing, see [When fsck Writes Nothing](#when-fsck-writes-nothing)) |
| **Card** | The volume fits the card: partition start plus total sectors is not past the card's sector count (a counterfeit card's real capacity, or damage), and the card's size could be read. Otherwise it is an error, and fsck writes nothing |
| **Backup VBR** | Matches primary VBR, at the sector the boot sector's `BPB_BkBootSec` names (none when it is 0). A backup that is all zero or has no boot signature is absent, and is a repair (written from the primary, when the primary passed every check). A difference in a field that locates the volume's structures or says how its FATs are kept -- bytes per sector, sectors per cluster, reserved sectors, number of FATs, sectors per FAT, total sectors, root cluster, FSInfo sector, backup boot sector, hidden sectors, `BPB_ExtFlags`, media byte, filesystem version -- is an error and is never repaired; any other difference is a repair (the primary is copied over the backup), unless the primary itself failed a check |
| **FSInfo** | All three signatures valid, in the sector the boot sector's `BPB_FSInfo` names. That sector must be inside the reserved area and must be neither sector 0 (the boot sector) nor one of the backup boot record's three sectors; otherwise it is a failed check and an error, and nothing is read or written there. It is taken for an FSInfo only when one of its signatures is already right or it is all zero; a sector with none and other bytes in it is an error and nothing is written to it. The copy beside the backup boot record is not kept up to date by the FAT specification, so it is not compared |
| **FAT Tables** | FAT[0] (not judged when the media byte is not a legal value), FAT[1] (its clean-shutdown and no-disk-error bits may be clear) and the root cluster's cell valid; FAT1 and FAT2 match in every sector, compared before anything is written (FAT[1]'s two state bits aside). When they differ, the sectors are named, it is an error, and fsck writes nothing: which copy is right is not known. A volume with one FAT, or with FAT mirroring disabled, is legal but not supported: it is refused before any pass, nothing is changed, and the run ends `STATUS: UNSUPPORTED` |
| **Directories and chains** | Every cluster chain valid and free of bad clusters, no cross-links, no stranded entries; a chain too short for its file's size, and a size of 0 with a first cluster, are errors (not repaired), a chain longer than the size needs is a note; an entry whose own first cell is free is an error (nothing written); a directory's chain that breaks is an error and is never cut; each subdirectory begins with `.` and `..` (it is not entered otherwise) naming the right clusters (reported, not repaired), and no directory but `..` lacks a first cluster. A subdirectory whose first cluster is already in use is an error and is not entered. Entries are validated, report only: long-name sets (order, the `$40` last-entry flag, checksum against the short name, orphans), short-name characters, reserved attribute bits, a directory with a size, and a volume label that names a cluster or a size. Duplicate short names are not checked |
| **Lost clusters** | Allocated clusters that no file or directory references. They are counted as lost only when the directory walk read the whole tree; otherwise they are a warning, and none is freed. Orphaned chains are freed, never salvaged into files |
| **Free count** | FSInfo free count matches the FAT (`$FFFFFFFF`, "not known", is a note, and fsck writes the count), and the next-free hint is `$FFFFFFFF` or a cluster of the volume |

**Sample Output** — what a healthy card prints, assembled from the utility's own output
lines for a card of 15,218,688 sectors (Card 1, the SharedOEM SDHC 7 GB) freshly formatted
by `SD_format_card`; the numbers are the ones the current formatter lays out on that card.
It is not a capture. The `Checking MBR` and `Checking VBR` blocks, which an audit prints
between the geometry and pass 1, are left out here; the fsck sample below shows them in full.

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
    Sectors/FAT:      14823
    Total clusters:   1897216
    Root cluster:     2
    Data start:       40960


--- Pass 1: Structural Integrity ---
  [OK] FAT1 and FAT2 match
  [OK] Backup VBR matches
  [OK] FSInfo signatures
  [OK] FAT[0] media type
  [OK] FAT[1] EOC marker
  [OK] FAT[1] clean-shutdown bit set: the volume was unmounted cleanly
  [OK] FAT[1] hard-error bit set: no disk I/O error recorded
  [OK] Root cluster FAT cell (cluster 2)
  Pass 1: 0 repairs

--- Pass 2: Directory & Chain Validation ---
  Dirs: 1  Files: 0
  [OK] No lost clusters
  Pass 2/3: 0 repairs

--- Pass 4: FAT Sync & Free Count ---
  [OK] FAT1 and FAT2 in sync
  Free clusters: 1897215
  [OK] FSInfo free count correct
  Pass 4: 0 repairs


=== AUDIT COMPLETE ===
Errors: 0  Repairs needed: 0
Warnings: 0
Structural checks: 22 pass, 0 fail
Directories: 1  Files: 0
This filesystem is healthy.
STATUS: CLEAN

END_SESSION
```

An audit reports what it *would* fix — `Repairs needed:`, and `needs repair:` on each
finding — because it writes nothing. `SD_FAT32_fsck` reports the same findings as
`repaired:` and closes `=== FSCK COMPLETE ===` / `STATUS: REPAIRED`, unless it withholds
its repairs (see [When fsck Writes Nothing](#when-fsck-writes-nothing)). Lost-cluster
recovery has no banner of its own: it runs inside pass 2 per bitmap window, so its
counts appear as `Pass 2/3`.

**Use Cases:**
- Verify filesystem after running tests
- Check card health before deployment
- Debug mount failures
- Validate format utility output

---

### 6. SD_FAT32_fsck.spin2

**Purpose:** Check and repair FAT32 filesystem corruption.

**Usage:**
```bash
pnut-ts -d -I .. SD_FAT32_fsck.spin2
pnut-term-ts -r SD_FAT32_fsck.bin
```

**WARNING:** This tool **modifies the card** to repair detected problems. Run the audit tool first if you want a read-only check. When it cannot be sure a repair is right, it writes nothing and says so (see [When fsck Writes Nothing](#when-fsck-writes-nothing)). It never frees, cuts, adopts or rewrites what it cannot prove is damage, and every sector it repairs is read back and compared; a repair whose write did not land is an error and reads `NOT repaired:`.

**Four-Pass Architecture:**

| Pass | Name | Purpose |
|------|------|---------|
| **Pass 1** | Structural Integrity | Compare FAT1 with FAT2, and decide whether the run may write at all (see [When fsck Writes Nothing](#when-fsck-writes-nothing)), then repair the backup VBR from the primary, the FSInfo signatures, FAT[0], FAT[1] and the root cluster's FAT cell |
| **Pass 2** | Directory & Chain Validation | Walk directory tree, validate cluster chains and entries, detect cross-links, recover entries stranded past a spurious end-of-directory marker (windowed) |
| **Pass 3** | Lost Cluster Recovery | Free allocated clusters not referenced by any file or directory (per window, interleaved with Pass 2); nothing is freed once the walk has left part of the tree unread |
| **Pass 4** | FAT Sync & Free Count | After this run's FAT writes, rewrite from FAT1 any FAT2 sector that did not take its write; correct the FSInfo free cluster count and next-free hint |

**Repairs Performed:**

| Category | Repairs |
|----------|---------|
| **VBR** | Rewrite the backup VBR from the primary, when the primary passed every check and the two agree on the geometry and FAT fields, or when the backup is absent (all zero, or no boot signature) |
| **FSInfo** | Fix lead/struct/trail signatures, in the sector `BPB_FSInfo` names, when one of them is already right or the sector is all zero (the copy beside the backup boot record is neither compared nor written) |
| **FAT entries** | Fix media type (FAT[0], when the media byte is a legal value), EOC marker (FAT[1]), the root cluster's cell (the cluster the boot sector names, usually 2) |
| **Cluster chains** | End a file's chain at a bad reference; a directory's chain is never cut, and an entry whose own first cell is free is reported, never adopted |
| **Cross-links** | Detect clusters referenced by multiple chains |
| **Stranded entries** | Rewrite a spurious `$00` end-of-directory marker as `$E5`, when only plausible entries lie past it |
| **Lost clusters** | Free allocated but unreferenced clusters, when the directory walk read the whole tree |
| **FAT sync** | Rewrite from FAT1 a FAT2 sector this run's write did not reach (FATs that differed before the run are not synced: the run writes nothing) |
| **Free count** | Recalculate and update FSInfo free cluster count; reset a next-free hint that names no cluster to `$FFFFFFFF` |

**A clean run can still write the card.** A fully walked fsck run with no error standing sets
FAT[1]'s clean-shutdown and no-disk-error bits in both FATs, so the next mount finds the volume
marked clean, and it fills an FSInfo free count of `$FFFFFFFF` (not known) with the count it
measured. Neither is counted as a repair, so such a run can end `Repairs: 0` and `STATUS: CLEAN`
over a card it wrote. Only `SD_FAT32_audit` never writes.

### When fsck Writes Nothing

A repair is only as right as the geometry it is computed from, and a cluster is only lost
if the whole directory tree was read. When `SD_FAT32_fsck` cannot be sure, it reports and
writes nothing.

- **The boot sector is in doubt.** When the primary boot sector fails a check that counts
  as an error (any `[FAIL]` of the VBR block, or a VBR block that could not be read), or
  when it and its backup disagree on bytes per sector, sectors per cluster, reserved
  sectors, the number of FATs, sectors per FAT, total sectors, the root cluster, the
  FSInfo sector, the backup boot sector or hidden sectors, pass 1 prints, before anything
  is written:

  `REPAIRS WITHHELD: the boot sector failed a check or disagrees with its backup -- this run writes nothing`

  A disagreement on the geometry is itself an error:
  `ERROR: the backup boot sector disagrees with the primary on the geometry -- neither is rewritten`.
  The backup is rewritten from the primary only when the primary passed and the two differ
  in some other field; a backup that differs from a damaged primary is left as it is
  (`[--] Backup VBR differs from the damaged primary -- not rewritten from it`).
- **The boot sector describes more clusters than its FAT has cells for.** The count is cut
  to the FAT's (`ERROR: VBR describes ... -- using the FAT's count`), and fsck prints
  `REPAIRS WITHHELD: the boot sector describes more clusters than its FAT has cells for -- this run writes nothing`.
- **The volume does not fit the card**, or the card's size could not be read
  (`ERROR: the volume ends past the card: ...`):
  `REPAIRS WITHHELD: the volume does not fit the card it is on -- this run writes nothing`.
- **FAT1 and FAT2 differ**, or could not both be read. Both are compared before the first
  write; when they differ either may be the good copy, and choosing one would overwrite the
  other. The differing sectors are named (`FAT1 and FAT2 differ in FAT sector N`), the
  difference is an error, and fsck prints
  `REPAIRS WITHHELD: FAT1 and FAT2 differ -- this run writes nothing`.
- **`BPB_FSInfo` names a sector an FSInfo may not be in** — sector 0, a sector outside the
  reserved area, or one of the backup boot record's three sectors (`BPB_BkBootSec` to
  `BPB_BkBootSec + 2`). Writing an FSInfo there would overwrite the boot sector or its
  backup. The check `FSInfo sector in the reserved area, not the boot sector or the backup
  boot record` fails, which withholds the run's repairs as above, and passes 1 and 4 never
  touch that sector in any case:
  `[--] BPB_FSInfo N names no sector an FSInfo may be in -- FSInfo not checked` and
  `... -- free count not written`.
- **The directory walk did not read the whole tree** — a directory or FAT sector could not be
  read; a directory's chain breaks, leaves the volume, reaches a bad cluster, runs into
  another chain or holds more clusters than any directory may; an entry's own first cell is
  free; a file has a size and no first cluster, or a file or directory names a first cluster
  outside the volume; a subdirectory has no first cluster, starts in a cluster another chain
  already holds (`ERROR: Cross-linked cluster N -- directory NAME starts in another chain; not entered`),
  names a directory it is inside, or does not begin with `.` and `..`; a volume label, an
  invalid entry, a misplaced dot entry or a long-name entry names a cluster or a size; bytes
  past an end-of-directory marker are not entries; a directory lies more than 16 deep, the
  root counted as the first (`WARNING: Max dir depth exceeded`); the root cluster is not a
  cluster of the volume; or the caller asked the run to stop. Every cluster below the unread
  point looks lost, so pass 3 frees none of them:
  `WARNING: N clusters look lost, but the directory walk was incomplete, so none is freed`.
  The other repairs of the run still happen.

When repairs are withheld (every case but the last) the rest of the run is the audit's:
every finding reads `needs repair:`, the summary reads `Repairs needed:`, and the run closes
with `Nothing was written -- the repairs were withheld (see REPAIRS WITHHELD above).` and
`STATUS: ERRORS REMAIN`. None of these runs ends `STATUS: CLEAN` or `STATUS: REPAIRED`.
When an incomplete walk is the only thing wrong — a tree nested too deep, which is legal,
bytes past a marker that are not entries, or a stop — no error is counted, and the run ends
`STATUS: INCOMPLETE`: part of the tree was not checked, and nothing was freed.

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

- MBR and VBR checks are skipped rather than run against stale bytes. A VBR that could not
  be read withholds every repair of an fsck run (see
  [When fsck Writes Nothing](#when-fsck-writes-nothing)).
- The VBR-backup and FAT1/FAT2 comparisons abort rather than report a mismatch that may
  not exist.
- A directory walk stops rather than parse stale bytes as entries, and the walk is then
  incomplete, so pass 3 frees no cluster as lost.
- The stranded-entry look-ahead reports nothing, because repairing a directory terminator
  on the strength of bytes that could not be read would be the worse mistake. The walk is
  then incomplete too: live entries may lie in what could not be read.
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

"Live" means a **plausible** entry — a long-name entry with an ordinal of 1 to 20 and no
first cluster, or a short entry with reserved attribute bits 0, a name of upper-case
short-name characters and a first cluster of 0 or a cluster of the volume — not merely a
byte that is not `$00` or `$E5`. Stale bytes past a terminator are legal, and rewriting the
marker would make them entries to every system that reads the directory. So bytes that are
not entries are reported and left as they are (a warning, or an error when plausible entries
lie beside them), the marker is not rewritten, and the walk is incomplete. Only the
directory's own clusters are examined: a cluster its chain runs into that another chain
holds is that chain's data, never read as entries.

The look-ahead only fires when it actually finds a live entry past the marker, so the
trailing `$00` of a healthy directory is left untouched, in any slot of its sector.

**Memory Requirements:**

The cluster bitmap uses 256 KB of P2 hub RAM (LONG[65536]), covering up to 2,097,152 clusters per window. For cards exceeding 2 million clusters (approximately 64 GB), the utility uses windowed bitmap scanning -- processing the cluster space in 2M-cluster passes. The directory tree is re-walked for each window, and lost cluster recovery runs after each window. This extends full 4-pass validation to cards of any size.

**Sample Output** — what the same healthy card prints under fsck, assembled from the
utility's own output lines as the audit sample above is (not a capture). Complete: every
structural check line is shown as the utility prints it.

```
==============================================
  FAT32 FSCK (via isp_fsck_utility)
==============================================

=== FAT32 Filesystem Check & Repair ===
Card: 15218688 sectors (7431 MB)

  Geometry:
    Partition start:  8192
    Sectors/cluster:  8
    Sectors/FAT:      14823
    Total clusters:   1897216
    Root cluster:     2
    Data start:       40960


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
  [PASS] Reserved sectors > 0
    Reserved sectors: 3122
  [PASS] Number of FATs = 2
  [PASS] Root entry count = 0 (FAT32)
  [PASS] Total sectors 16-bit = 0
  [PASS] Media type legal ($F0, $F8-$FF)
    Media type: $F8
  [PASS] FAT size 16-bit = 0
  [PASS] Hidden sectors valid (0 or partition start)
    Hidden sectors: 8192
  [PASS] Total sectors 32-bit > 0
    Total sectors: 15210496
  [PASS] Sectors per FAT > 0
    Sectors/FAT: 14823
  [PASS] Root cluster is a cluster of the volume with a link or end-of-chain
    Root cluster: 2
  [PASS] FSInfo sector in the reserved area, not the boot sector or the backup boot record
    FSInfo sector: 1
  [PASS] Backup boot sector inside the reserved area (0 = none)
    Backup boot sector: 6
    FAT mirroring flags: $0
  [PASS] Extended boot sig = $29

--- Pass 1: Structural Integrity ---
  [OK] FAT1 and FAT2 match
  [OK] Backup VBR matches
  [OK] FSInfo signatures
  [OK] FAT[0] media type
  [OK] FAT[1] EOC marker
  [OK] FAT[1] clean-shutdown bit set: the volume was unmounted cleanly
  [OK] FAT[1] hard-error bit set: no disk I/O error recorded
  [OK] Root cluster FAT cell (cluster 2)
  Pass 1: 0 repairs

--- Pass 2: Directory & Chain Validation ---
  Dirs: 1  Files: 0
  [OK] No lost clusters
  Pass 2/3: 0 repairs

--- Pass 4: FAT Sync & Free Count ---
  [OK] FAT1 and FAT2 in sync
  Free clusters: 1897215
  [OK] FSInfo free count correct
  Pass 4: 0 repairs

  [OK] FAT[1] already marks the volume clean

=== FSCK COMPLETE ===
Errors: 0  Repairs: 0
Warnings: 0
Structural checks: 22 pass, 0 fail
Directories: 1  Files: 0
This filesystem is healthy.
STATUS: CLEAN

END_SESSION
```

Lost-cluster recovery has no pass banner of its own: it runs inside pass 2 per
bitmap window, so the counts report as `Pass 2/3`. A read-only `SD_FAT32_audit`
run prints the same passes but closes with `=== AUDIT COMPLETE ===`,
`Repairs needed:` in place of `Repairs:`, and — when there is anything to fix —
`STATUS: REPAIRS NEEDED` with a pointer to `SD_FAT32_fsck`. It does not print the
`FAT[1] already marks the volume clean` line, which is fsck's: an audit never sets the
FAT[1] bits.

**Status Messages:** every run ends with `=== FSCK COMPLETE ===` (or `=== AUDIT COMPLETE ===`),
the counts and one of these, a card that could not be initialised and a refused boot record
included. `SD_FAT32_fsck` and `SD_FAT32_audit` ask a run that makes no progress for 120 s
(`NO_PROGRESS_MS`, far longer than the driver's own bound on each wait of a card call and the
up to about 13 s of a card initialisation) to stop, and print the banner and
`ERRORS REMAIN` themselves for one that does not stop within 5 s more. A run halted that way
may have left the card changed (fsck) or its findings incomplete (audit): run
`SD_FAT32_audit` again. The halted fsck summary reads `Repairs: N (verified)`, the repairs that
read back as written.
- **CLEAN** - No errors, nothing needed repair, and the whole tree was walked
- **REPAIRED** - (fsck) No error remains, the whole tree was walked, and every repair found was made
- **REPAIRS NEEDED** - (audit) No error, but the repairs listed are needed; run `SD_FAT32_fsck` to make them
- **ERRORS REMAIN** - At least one error stands. Every fsck run that withheld its repairs ends here, as does a run whose directory walk stopped at damage, a run with a repair whose write did not land, a card that could not be initialised, and a run that could not read or does not accept the boot records
- **UNSUPPORTED** - The volume is legal but uses a feature this driver does not support (bytes per sector other than 512, one FAT, FAT mirroring disabled); nothing was checked or changed
- **INCOMPLETE** - No error, but part of the directory tree was not checked (a tree nested past 16 levels, bytes past an end-of-directory marker that are not entries, a stop the caller asked for), so nothing was freed as lost

**Use Cases:**
- Repair filesystem after unexpected power loss or reset
- Fix corruption after failed write operations
- Recover lost disk space from orphaned cluster chains
- Find FAT1 and FAT2 sectors that disagree after partial writes (named, and left for you to judge)
- Verify and correct FSInfo free cluster count
- Run after audit reports failures to auto-repair them

---

## Directory Structure

```
src/UTILS/
├── SD_format_card.spin2            # FAT32 card formatter
├── SD_card_identify.spin2          # Card identification (registers, read statuses, catalog keys)
├── SD_card_characterize.spin2      # Card register reader
├── SD_performance_benchmark.spin2  # Throughput measurement
├── SD_FAT32_audit.spin2            # Filesystem validator
├── SD_FAT32_fsck.spin2             # Filesystem check & repair
├── isp_card_ids.spin2              # Register CRC-7 and vendor table (shared by the card utilities)
├── isp_machine_lines.spin2         # Machine-line printer and verdict (shared by the card instruments)
├── isp_boot_records.spin2          # Raw MBR and boot-sector reader (shared by the card instruments)
├── isp_format_utility.spin2        # FAT32 format library (used by SD_format_card)
├── isp_fsck_utility.spin2          # Combined FSCK + Audit library (runs in temp cog)
└── isp_string_fifo.spin2           # Lock-free inter-cog string FIFO
```

---

## Recommended Workflow

### New Card Setup

1. **Identify** - Card summary: L1-L4, the raw registers, every read's status, and a closing
   `instrument ok` line (the file header lists every line it prints, and the forms that stand in for them)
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

Building a utility with `-D SD_PINS_EXTERNAL` selects the external SD header at base pin 16 instead (CS 20, MOSI 19,
MISO 18, SCK 21). For any other pins, modify the `CON` section in each utility. No utility has an `SD_BASE` constant.

---

## License

MIT License - See LICENSE file for details.

Copyright (c) 2026 Iron Sheep Productions, LLC
