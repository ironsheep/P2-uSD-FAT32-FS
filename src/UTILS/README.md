# SD Card Driver Utilities

Standalone utility programs for card formatting, characterization, performance testing, and filesystem validation.

> **What belongs here:** standalone tools **the user** runs. A non-user-facing probe belongs in [`diagnostic-tests/`](../../diagnostic-tests/) (those are for us); an automated pass/fail suite belongs in [`src/regression-tests/`](../regression-tests/). The `isp_*` files here are **support libraries** these tools depend on, not standalone utilities.

## Overview

### Utility Summary

| Utility | Purpose | Destructive? |
|---------|---------|:------------:|
| **SD_format_card.spin2** | FAT32 card formatter (standalone) | Yes |
| **SD_card_identify.spin2** | Card identification summary and catalog lines | No |
| **SD_card_characterize.spin2** | Card register reader | No |
| **SD_performance_benchmark.spin2** | Throughput measurement | Yes* |
| **SD_FAT32_audit.spin2** | Deep filesystem scan, read-only (same engine as fsck) | No |
| **SD_FAT32_fsck.spin2** | Filesystem check & repair | Yes |

*Writes a 64-sector region of free clusters and restores it, and creates and deletes `PERFTEST.BIN`; with
`-D READ_ONLY` it writes nothing.

---

## Building and Running Utilities

See [Prerequisites](../../README.md#prerequisites) for toolchain and hardware requirements.

### Compile and Run

All utilities are run from the `tools/` directory using the test runner:

```bash
cd tools/
./run_test.sh ../src/UTILS/<utility>.spin2 [-t timeout]
```

The test runner compiles with `pnut-ts`, downloads to P2 hardware, captures debug output in headless mode, and saves logs to `tools/logs/`.

Alternatively, from this `UTILS/` directory:

```bash
# Compile a utility
pnut-ts -d -I .. <utility>.spin2

# Download and run on P2 (connects at 2 Mbit serial)
pnut-term-ts -r <utility>.bin
```

The `-I ..` flag tells the compiler to find the SD card driver in the parent directory.

---

## Utility Details

### 1. SD_format_card.spin2

**Purpose:** Format an SD card with a FAT32 filesystem.

Uses `isp_format_utility.spin2` (library) which provides the formatting logic.

**Compile and Run:**
```bash
pnut-ts -d -I .. SD_format_card.spin2
pnut-term-ts -r SD_format_card.bin
```

**WARNING:** The program **formats the seated card at once**, with no confirmation, and
destroys the filesystem on it. It is a **quick format**: the structures are rewritten and the old
data area becomes inaccessible through the new filesystem, but it is **not overwritten**. The
program does not check which card is seated. It prints the card's CID (a `REG-CID:` line) before
the first write, and says so, with a `WARNING:` line, when the CID cannot be read. The project's
own test runners build it with `-D FORMAT_EXPECT_CID`, which adds a refusal before the first
write; a build you make yourself has none (see "BENCH BUILD" in the leading comment of
`isp_format_utility.spin2`).

**Preconditions:** the driver is unmounted, and (if its worker already runs) on the same pins. A
program of your own that declares the driver itself (`micro_sd_fat32_fs`) as well as
`isp_format_utility.spin2` must export `SD_INCLUDE_RAW` and `SD_INCLUDE_HEALTH` from its
top-level file with `#pragma exportdef` (`DOCs/CONDITIONAL-COMPILATION-GUIDE.md` gives the form
each compiler needs). The driver image the two share is then built with the top-level set, and
without those two the program does not compile. A program that declares only the utility gets
them from the utility. Exporting `SD_INCLUDE_REGISTERS` from the top-level file the same way adds
the `REG-CID:` line. Under pnut-ts and FlexSpin a `#define` alone stays in the file that holds it
and reaches neither the utility nor the driver: the format then prints no `REG-CID:` line, and no
error says so.

**Writes, in this order (and no other sector):**
0. The capacity check, before any step below: sector 3, the sector 3 above each power of two from 8,192 that lies below the card's last sector, and the card's last sector are each saved, written with a test pattern, read back and compared, and then put back as they were. A mismatch refuses the format. It catches a card that wraps at a power-of-two size, so that a high sector reads and writes a low one; it proves only the sectors it uses, and only a test that writes and reads back the whole card (H2testw or F3, on a PC) proves a capacity completely. Sector 0 is not used. A sector that cannot be put back keeps the test pattern, the format is refused and says the card's state is unknown; a program that formats again without being reloaded (the demo shell) puts it back from the saved copy at its next format of the same card, while a program that ends after one format, a reload, a restart or a power cycle loses that copy.
1. Sector 0, zeroed - from here the card has no partition table until the last step
2. Sectors 1-33 zeroed (where a GPT header and entries live)
3. The card's last 33 sectors zeroed (where a GPT's backup lives)
4. FAT1 and FAT2 (every sector), then the root directory's cluster, with the volume label entry
5. FSInfo (sector 1 of the partition), the boot record's third sector (sector 2 of the partition: zeros and the boot signature), and the backup of the three boot record sectors at sectors 6, 7 (FSInfo) and 8 of the partition (absolute sectors 8193, 8194 and 8198-8200 when the partition starts at sector 8192)
6. VBR (Volume Boot Record) with standard BPB, at the partition start: sector 8192 (4 MB) on a card of up to 32 GB, sector 32,768 (16 MB) above that, or the card's allocation unit when that is larger (see below)
7. The real MBR: single FAT32 LBA partition (type $0C), CHS start `82 03 00`, and a non-zero disk signature (the volume serial) at bytes 440-443

The MBR is the commit point: a format that stops early (a failed write, a power loss) leaves a
card with **no volume**, never one that points at half-written structures. Format it again.

**Verified:** after the last write the utility reads back, testing every read's status and
comparing all 512 bytes; before each read it fills its compare buffer with the complement of the
expected bytes, so a read that reports success without delivering the sector fails. It reads: the MBR, the VBR and its backup, FSInfo and
its backup, the two third boot sectors, the first and last sector of each FAT, and the root
directory's first sector. A failed read or a difference makes the format fail and names the
sector. Failure lines carry the driver's status and name; `E_CARD_NEEDS_POWER_CYCLE` adds the remedy: remove
power from the card (reseating alone does not help), then format again. **FORMAT SUCCESSFUL requires the format, its verification and the driver's
`stop()` to succeed.**

**Allocation-unit alignment:** the partition start and the data area both start on one boundary
B, so a cluster does not straddle an allocation-unit boundary of the card and a write of whole
clusters lands on whole units. B is the card's allocation unit (AU_SIZE in its SD Status
register, read in a build with the driver's register tier, `SD_INCLUDE_REGISTERS`) when that unit
is a multiple of the boundary of the card's capacity class, and the class boundary otherwise: 4 MB
(sector 8192) for a card of up to 32 GB, 16 MB (sector 32,768) above that. The class boundary
also applies when the card reports no unit, when its SD Status cannot be read, when the unit is
smaller than the class boundary, and when a layout on the unit's boundary would need more than
65,535 reserved sectors (the BPB field is 16 bits). The reserved sectors take up the padding, so
up to a few boundaries' worth of sectors in front of the data area are reserved and unused. On a
64 GB card, for example, the data area starts on a multiple of 16 MB. The SD Association's
formatter, run on cards of 8, 16 and 32 GB, also starts the partition and the data area on the 4 MB
class boundary (it does not read the allocation unit). `DOCs/SD-CARD-UTILITIES.md` has the rule and a worked
layout; the leading comment of `format()` in `isp_format_utility.spin2` has it exactly.

**Cluster size:** by the volume's size: 4 KB clusters (8 sectors) up to 8 GB, 8 KB up to 16 GB,
16 KB up to 32 GB and 32 KB above. These are smaller than the 32 KB the SD Association formatter
used on the 8 and 32 GB cards it was run on, on purpose: an embedded logger tends to hold many small
files, and on an 8 GB card 4 KB clusters hold about 1.9 million one-cluster files (the clusters less
the root directory's one) against about 240,000 at 32 KB.
The price is a larger FAT (14,953 sectors against 1,873 on that card), so a scan of the whole FAT
(a free-space count, `SD_FAT32_fsck`) reads more, and a large file's chain takes more hops. To
choose, define one build symbol `FORMAT_SPC_<n>` (n = 1, 2, 4, 8, 16, 32 or 64 sectors per
cluster) when you build the format program: `FORMAT_SPC_64` gives 32 KB clusters on any card.
Defining more than one stops the build.

The volume label is stored as the driver's `setVolumeLabel()` stores one: upper case, cut or
space-padded to 11 characters. A label that starts with `$E5` is written to the root entry as
`$05`. A label holding a character a FAT name may not hold (anything below a space, or
`" * + , . / : ; < = > ? [ \ ] |`), or one that starts with a space and has more after it, is
refused with nothing written. The same 11 bytes go to the root entry and to both boot sectors,
except that a first byte of `$E5` is `$05` in the root entry, and a volume with no label has no
root entry. An empty label, or one of spaces only, means no label: the root gets no label entry and the boot
sectors hold `NO NAME`. The reserved area is at least 32 sectors, padded so that the data area
starts on the boundary above, and a volume needs at least 65,541 clusters (16 more than the 65,525 that
divides FAT16 from FAT32).

**Specification and other systems:** the layout follows the Microsoft FAT32 specification
(fatgen103). Mounting a card the utility formatted on Windows, macOS or Linux has not been verified.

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
  Card: 122_138_624 sectors (59_638 MB)
* Calculating filesystem parameters...
  Sectors/cluster: 64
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
The `REG-CID:` line carries the card's 16 CID bytes. When the CID cannot be read it is
`CID-READ: status=<n>` and a `WARNING:` line instead, and the format goes on.

---

### 2. SD_card_identify.spin2

**Purpose:** Quick card identification for catalog entries and benchmarking. It reads the card's registers and two sectors, and it never mounts. Every call it makes reads; the driver's own init can touch a card in a bad state (see the caveats below).

**Compile and Run:**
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
3. `stop()` sends CMD0 to a card that answered init, after waiting out the card's busy. CMD0 ends any programming, so a card still programming when that wait reaches the busy ceiling is sent nothing more and is left to its power cycle; `stop()` then returns `E_CARD_NEEDS_POWER_CYCLE`.

**Use Cases:**
- Generate card catalog entries
- Identify unknown cards before benchmarking
- Quick card verification during testing

---

### 3. SD_card_characterize.spin2

**Purpose:** Extract and display all card register information.

**Compile and Run:**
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

**Sample Output:** see
[`DOCs/SD-CARD-UTILITIES.md`](../../DOCs/SD-CARD-UTILITIES.md) — that document holds
the canonical, capture-stamped transcript for this utility.

**Use Cases:**
- Identify card manufacturer and model
- Verify card capacity matches specification
- Check supported features before use
- Debug card compatibility issues
- Build a card database/catalog

---

### 4. SD_performance_benchmark.spin2

**Purpose:** Measure read/write throughput for real-world performance data.

**Compile and Run:**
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

**Output Format** (the shape of the transcript; every number below is a placeholder):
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
A failure of any step prints at least one line beginning `ERROR:`, and the size it concerns
prints no `CATALOG-ROW`.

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

**Compile and Run:**
```bash
pnut-ts -d -I .. SD_FAT32_audit.spin2
pnut-term-ts -r SD_FAT32_audit.bin
```

**Read-Only:** This tool does NOT modify any data on the card.

**Checks Performed:**

| Structure | Validations |
|-----------|-------------|
| **MBR** | Boot signature, boot flag, partition type, partition boundaries |
| **VBR** | Jump instruction, BPB fields, extended signature; a boot sector the driver's `mount()` would refuse stops the run before any pass, in audit and fsck alike. A value the specification forbids (a sectors-per-cluster that is not a power of 2, no reserved sectors, a filesystem version other than 0:0, a FAT12/16 size field, a total beyond the partition) is damage: a failed check and an error. A legal value the driver does not support (1024, 2048 or 4096 bytes per sector, one FAT, FAT mirroring disabled) is `[UNSUPPORTED]`, not an error, and the run ends `STATUS: UNSUPPORTED`. A legal value that differs from the formatter's layout (root cluster other than 2, other hidden sectors, an absent extended boot signature while the serial number, label and type are zero) is a `[NOTE]` and changes nothing |
| **Card** | The volume fits the card (partition start plus total sectors is not past the card's last sector) |
| **Backup VBR** | Matches primary VBR, at the sector the boot sector's `BPB_BkBootSec` names (none when it is 0); an all-zero or signature-less backup is absent, and fsck writes it from a primary that passed |
| **FSInfo** | All three signatures valid, in the sector the boot sector's `BPB_FSInfo` names, which must hold one of them already or be all zero |
| **FAT Tables** | FAT[0], FAT[1] (its clean-shutdown and no-disk-error bits may be clear) and the root cluster's cell valid; FAT1 and FAT2 match in every sector, compared before anything is written. A volume with one FAT, or with FAT mirroring disabled, is legal but not supported: it is refused before any pass, nothing is changed, and the run ends `STATUS: UNSUPPORTED` |
| **Directories and chains** | Every cluster chain valid and free of bad clusters, no cross-links, no stranded entries; a chain too short for its file's size, and a size of 0 with a first cluster, are errors (not repaired), a chain longer than the size needs is a note; an entry whose own first cell is free is an error; each subdirectory begins with `.` and `..` naming the right clusters (reported, not repaired), and no directory but `..` lacks a first cluster. Long-name sets, short-name characters, reserved attribute bits and directory sizes are checked, report only; duplicate short names are not |
| **Lost clusters** | Allocated clusters that no file or directory references, counted as lost only after a walk of the whole tree |
| **Free count** | FSInfo free count matches the FAT (`$FFFFFFFF`, not known, is a note), and the next-free hint names a cluster of the volume or is `$FFFFFFFF` |

**Sample Output:** see
[`DOCs/SD-CARD-UTILITIES.md`](../../DOCs/SD-CARD-UTILITIES.md) — that document holds
the canonical, capture-stamped transcript for this utility.

> Transcripts are maintained in one place on purpose. They used to be duplicated
> here, in `.release/src/UTILS/README.md`, and in `DOCs/SD-CARD-UTILITIES.md`; the
> three copies drifted apart and two of them documented output the tool had stopped
> printing. `tools/check_doc_claims.sh` now fails the release checklist on a
> duplicated transcript.

**Use Cases:**
- Verify filesystem after running tests
- Check card health before deployment
- Debug mount failures
- Validate format utility output

---

### 6. SD_FAT32_fsck.spin2

**Purpose:** Check and repair FAT32 filesystem corruption.

**Compile and Run:**
```bash
pnut-ts -d -I .. SD_FAT32_fsck.spin2
pnut-term-ts -r SD_FAT32_fsck.bin
```

**WARNING:** This tool **modifies the card** to repair detected problems. Run the audit tool first if you want a read-only check. It never frees, cuts, adopts or rewrites what it cannot prove is damage, and it reads every repaired sector back.

fsck writes nothing when it cannot be sure a repair is right. These cases are reported, and the run ends `ERRORS REMAIN`:
- the boot sector fails a check, or disagrees with its backup in a geometry or FAT field;
- the boot sector describes more clusters than the FAT holds;
- the volume does not fit the card;
- FAT1 and FAT2 differ, or cannot both be read (the differing sectors are named; neither copy is chosen);
- the FSInfo sector the boot sector names is not one an FSInfo may be in.

When the directory walk cannot finish, the lost clusters are counted but not freed, and a directory's chain is never
cut. See *When fsck Writes Nothing* in [`DOCs/SD-CARD-UTILITIES.md`](../../DOCs/SD-CARD-UTILITIES.md).

A clean run can still write the card: a fully walked run with no error standing sets FAT[1]'s clean-shutdown and
no-disk-error bits in both FATs, and fills an FSInfo free count of `$FFFFFFFF` (not known) with the count it measured.
Neither is counted as a repair, so such a run can end `Repairs: 0` and `STATUS: CLEAN` over a card it wrote. Only the
audit never writes.

**Four-Pass Architecture:**

| Pass | Name | Purpose |
|------|------|---------|
| **Pass 1** | Structural Integrity | Compare FAT1 with FAT2; repair VBR backup, FSInfo signatures, FAT[0]/[1]/[2] entries |
| **Pass 2** | Directory & Chain Validation | Walk directory tree, validate cluster chains and entries, detect cross-links, recover entries stranded past a spurious end-of-directory marker |
| **Pass 3** | Lost Cluster Recovery | Free allocated clusters not referenced by any file or directory, after a walk of the whole tree |
| **Pass 4** | FAT Sync & Free Count | Rewrite from FAT1 a FAT2 sector this run's write did not reach; correct FSInfo free cluster count and next-free hint |

**Repairs Performed:**

| Category | Repairs |
|----------|---------|
| **VBR** | Restore backup VBR from primary, when the primary passes its checks and only fields other than the geometry and FAT fields differ, or the backup is absent |
| **FSInfo** | Fix lead/struct/trail signatures (the copy beside the backup boot sector is neither compared nor written) |
| **FAT entries** | Fix media type (FAT[0]), EOC marker (FAT[1]), the root cluster's cell (the cluster the boot sector names, usually FAT[2]) |
| **Cluster chains** | End a file's chain at a bad reference; a directory's chain is never cut |
| **Cross-links** | Detect clusters referenced by multiple chains |
| **Stranded entries** | Rewrite a spurious `$00` end-of-directory marker as `$E5` so live entries beyond it are reachable again, when only plausible entries lie past it |
| **Lost clusters** | Free allocated but unreferenced clusters, when the directory walk completed |
| **FAT sync** | Rewrite from FAT1 a FAT2 sector this run's write did not reach |
| **Free count** | Recalculate and update FSInfo free cluster count and next-free hint |

**Memory Requirements:**

The cluster bitmap uses 256KB (LONG[65536]) covering 2,097,152 clusters per window. For cards up to approximately 64GB, a single window suffices. Larger cards are processed using multiple bitmap windows — the directory tree is re-walked for each window, and lost cluster recovery runs per window. All four passes execute regardless of card size.

**Sample Output:** see
[`DOCs/SD-CARD-UTILITIES.md`](../../DOCs/SD-CARD-UTILITIES.md) — that document holds
the canonical, capture-stamped transcript for this utility.

**Status Messages:** every run ends with `=== FSCK COMPLETE ===` (`=== AUDIT COMPLETE ===` for the audit) and one of:
- **CLEAN** - No errors or repairs needed, and the whole tree was walked
- **REPAIRED** - No error remains and every repair found was made (fsck)
- **REPAIRS NEEDED** - No errors, but the repairs listed are needed (audit)
- **ERRORS REMAIN** - Some errors could not be automatically repaired, or the run wrote nothing over a cause above
- **UNSUPPORTED** - A legal volume this driver does not support; nothing was checked or changed
- **INCOMPLETE** - No errors, but part of the tree was not checked (nested past 16 levels, say), so nothing was freed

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
UTILS/
├── SD_format_card.spin2            # FAT32 card formatter
├── SD_card_identify.spin2          # Card identification summary and catalog lines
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

From the `tools/` directory:

1. **Identify** - Quick card summary (L1 to L4) and the catalog key lines
   ```bash
   ./run_test.sh ../src/UTILS/SD_card_identify.spin2
   ```

2. **Characterize** - Full register dump
   ```bash
   ./run_test.sh ../src/UTILS/SD_card_characterize.spin2 -t 60
   ```

3. **Format** - Create clean FAT32 filesystem
   ```bash
   ./run_test.sh ../src/UTILS/SD_format_card.spin2 -t 120
   ```

4. **Audit** - Verify filesystem structure
   ```bash
   ./run_test.sh ../src/UTILS/SD_FAT32_audit.spin2 -t 300
   ```

5. **Benchmark** - Measure performance baseline
   ```bash
   ./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -t 300
   ```

### After Testing

Run the audit tool to verify filesystem integrity:
```bash
./run_test.sh ../src/UTILS/SD_FAT32_audit.spin2 -t 300
```

If the audit reports failures, run FSCK to auto-repair:
```bash
./run_test.sh ../src/UTILS/SD_FAT32_fsck.spin2 -t 300
```

---

## Hardware Configuration

The microSD add-on board connects to any 8-pin header group on the P2. Pins are defined as offsets from the base pin of the group:

| Offset | Signal | Description |
|--------|--------|-------------|
| +5 | CLK (SCK) | Serial Clock |
| +4 | CS (DAT3) | Chip Select |
| +3 | MOSI (CMD) | Master Out, Slave In |
| +2 | MISO (DAT0) | Master In, Slave Out |
| +1 | Insert Detect | Active low when card inserted (not used by driver) |

Each utility names its four pins in its own `CON` section. The default is the P2 Edge Module's
microSD socket, base pin 56:

```spin2
CON
    SD_CS   = 60    ' Chip Select (base + 4)
    SD_MOSI = 59    ' Master Out Slave In (base + 3)
    SD_MISO = 58    ' Master In Slave Out (base + 2)
    SD_SCK  = 61    ' Serial Clock (base + 5)
```

Building with `-D SD_PINS_EXTERNAL` selects the external SD header at base pin 16 instead
(CS 20, MOSI 19, MISO 18, SCK 21). For any other 8-pin group, change the four constants in the
`CON` section of each utility.

---

## License

MIT License - See LICENSE file for details.

Copyright (c) 2026 Iron Sheep Productions, LLC
