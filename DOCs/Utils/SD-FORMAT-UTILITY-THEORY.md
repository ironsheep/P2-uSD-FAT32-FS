# Format Utility — Theory of Operations

*SD_format_card.spin2 · isp_format_utility.spin2*

This document describes the code. The header of `isp_format_utility.spin2` (the comment on `format()`) is the
source; where the two differ, the code and that header are right.

## Overview

The format utility creates a FAT32 filesystem on an SD card from scratch. `isp_format_utility.spin2` is a library
object, and `SD_format_card.spin2` is a small program that calls it.

It is a **quick format**. It rewrites the filesystem structures and makes the card's old data inaccessible through the
new filesystem. It does not overwrite the old data area.

**It formats at once.** The program asks for no confirmation, because a headless run has no one to ask, and it formats
whatever card is seated. The build a user makes does not check the card's identity: the utility is the user's own, and
formats the card it is given. It prints the card's CID before the first write (a `REG-CID:` line, in a build with
`SD_INCLUDE_REGISTERS`), and says so when the CID cannot be read. The project's own test runners build it with a define
that adds a refusal before the first write (see [The bench build](#the-bench-build)); the host's card gate
(`tools/card_gate.py`) judges the card before those runs as well.

The utility writes through the driver's raw sector calls (`initCardOnly` + `writeSectorRaw` / `writeSectorsRaw`),
and reads back through `readSectorRaw`.

### Public methods

| Method | What it does |
|--------|--------------|
| `format(cs, mosi, miso, sck)` | Whole card, label `P2-XFER` |
| `formatWithLabel(cs, mosi, miso, sck, pLabel)` | Whole card, a chosen label |
| `formatVolume(cs, mosi, miso, sck, pLabel, volumeSectors)` | A volume of a chosen size (0, or more than the card holds, means the whole card) |
| `stop()` | Stops the driver's worker cog; returns the driver's `stop()` status |
| `startFormat(...)`, `startFormatWithLabel(...)` | The same format in a new cog, for a caller that must keep running (the demo shell) |
| `hasOutput()`, `getOutput()`, `isDone()`, `getResult()`, `stopCog()` | The asynchronous API's FIFO, completion flag, result and cleanup |

### Preconditions

- The driver must be unmounted. While a filesystem is mounted, `initCardOnly()` returns `E_NOT_MOUNTED`.
- If the driver's worker is already running, the pins must be its pins. Any other pin set returns `E_BAD_PIN_CONFIG`;
  call `stop()` first to move to other pins.
- A program that declares the driver itself (`micro_sd_fat32_fs`) as well as this utility must export
  `SD_INCLUDE_RAW` and `SD_INCLUDE_HEALTH` from its top-level file with `#pragma exportdef`
  ([the conditional-compilation guide](../CONDITIONAL-COMPILATION-GUIDE.md) gives the form each compiler needs). The
  driver image the two share is then built with the top-level set, and without those two the program does not compile.
  A program that declares only this utility gets them from the utility.
- Exporting `SD_INCLUDE_REGISTERS` from the top-level file the same way makes the format read and print the card's CID
  before it writes; `SD_format_card.spin2` defines and exports all three. Under pnut-ts and FlexSpin a `#define` alone
  stays in the file that holds it and reaches neither this utility nor the driver: the format then prints no `REG-CID:`
  line, no error says so, and the transcript does not name the card.

## Layout

The layout is computed by `calculateParameters()`. All sector arithmetic is unsigned.

```
Sector 0:               MBR (zeroed first, the real MBR written last)
Sectors 1 to P-1:       Gap before the partition (1-33 zeroed, 34 up to P-1 left as they were)
Sector P:               Boot sector (VBR / BPB)            = partition start P = the alignment boundary B
Sector P+1:             FSInfo
Sector P+2:             Boot record third sector (zeros and the $55 $AA signature)
Sector P+6, P+7, P+8:   Backup of the three boot record sectors
Sector P+reserved:      FAT1 start
FAT1 + S:               FAT2 start        (S = sectors per FAT)
FAT2 + S:               Data region start (root directory cluster 2), a multiple of B
```

**The alignment boundary B** is the card's allocation unit (AU_SIZE of its SD Status register) when that is a multiple
of the boundary of the card's capacity class, and the class boundary otherwise: 4 MB (8,192 sectors) up to 32 GB
(67,108,864 sectors), 16 MB (32,768 sectors) above. The partition start is B. The data area starts a whole number of
boundaries after it, so its card sector is also a multiple of B and of every cluster size (B is a multiple of 8,192
sectors). `reserved` is the padding that makes that so: it is at least 32, and is the distance from P to the data area
less the two FATs. The distance D is found by trying B, 2 B, 3 B and so on: each D fixes the clusters, `(V − D) / spc`,
and so the FAT size, and the first D with 32 + 2 × (FAT size) no more than D is taken. Reserved = D − 2 × (FAT size).
Because `BPB_RsvdSecCnt` is 16 bits, a layout on a larger unit whose reserved count would pass 65,535 (possible with a
32 or 64 MB unit) is made again on the class boundary.

### Worked example

A card of 122,138,624 sectors (a 64 GB card: 62.5 GB, 58 GiB) whose allocation unit is no larger than 16 MB: B = 32,768, so
P = 32,768 and the volume is 122,138,624 − 32,768 = 122,105,856 sectors, which is more than 32 GB, so 64 sectors per
cluster. D = 32,768 is the first distance that holds the reserved area and the FATs: 1,907,392 clusters, a FAT of
14,902 sectors, reserved = 32,768 − 2 × 14,902 = 2,964. FAT1 starts at sector 35,732, FAT2 at 50,634, and the data area
at 65,536, a multiple of 32,768.

### Cluster size

By the volume's sector count V:

| V | Sectors/cluster | Cluster size |
|---|-----------------|--------------|
| up to 16,777,216 (8 GB) | 8 | 4 KB |
| up to 33,554,432 (16 GB) | 16 | 8 KB |
| up to 67,108,864 (32 GB) | 32 | 16 KB |
| more | 64 | 32 KB |

A build symbol `FORMAT_SPC_<n>` (n = 1, 2, 4, 8, 16, 32 or 64) replaces the table with n. At most one may be defined;
a second one stops the build with an error, as do a few likely misspellings (`FORMAT_SPC_0`, `_3`, `_5`, `_6`, `_7`,
`_128`). The preprocessor cannot list every name a build might define, so any other `FORMAT_SPC_` name is ignored.

### FAT size

```
totalClusters = (V - D) / spc            D = the distance from the partition start to the data area
sectorsPerFat = (totalClusters + 2 + 127) / 128
```

Each cell is 4 bytes, so 128 fit a sector, and the FAT holds a cell for each cluster and the two reserved cells in front
of them. The clusters depend on D and D depends on the FAT size, so D is tried from B upward (see Layout) until
32 sectors and both FATs fit inside it. There are two FATs.

**Cluster size, the trade.** The table above gives smaller clusters than the SD Association's formatter, which uses 32 KB
at 8 GB and at 32 GB. An embedded program tends to hold many small files: on an 8 GB card (15,351,808 sectors) 4 KB
clusters (1,913,856) hold 1,913,855 one-cluster files, the root using one, against 239,615 at 32 KB, and a small file wastes less of its last cluster.
The cost is a larger FAT (14,953 sectors at 4 KB against 1,873 at 32 KB on that card), so a scan of the whole FAT (a
free-space count, the audit, fsck) reads more, and a large file's chain is followed one cell per cluster, so it takes
more hops. A user who wants the SD Association's size defines `FORMAT_SPC_64` when building the format program, which
gives 32 KB clusters on any card.

### Cluster count limits

After the layout is fixed the cluster count is `(card end − data start) / spc`. The utility accepts 65,541 to
`$0FFFFFE5` clusters: 16 clear of the FAT16/FAT32 boundary of 65,525 at one end, and 16 below the driver's limit of
`$0FFFFFF5` at the other. Outside that range the format is refused and nothing is written. The refusal names which
rule failed:

| Reason | Meaning |
|--------|---------|
| Card too small | The card ends inside the partition start plus the 32 least reserved sectors (8,224 sectors with a 4 MB boundary) |
| Volume ends before its data area | The volume is too small to hold its own reserved area and FATs |
| Too few clusters | Fewer than 65,541. The size-based table never chooses fewer than 8 sectors per cluster, so a volume below about 525,400 sectors (about 256 MB) is refused at the default; the refusal says that a build with a smaller `FORMAT_SPC_` value gives more clusters |
| Too many clusters | More than `$0FFFFFE5`, which a `FORMAT_SPC_` symbol that is too small can cause |

A card of exactly 2^32 sectors (2 TB) reads as a size of 0, because its count does not fit in 32 bits; the utility says
so and writes nothing.

## What the format writes, and the commit order

The order makes the MBR the commit point. A torn format (a failed write, a power loss, a reset) leaves a card with no
partition table, never one with a partition that points at half-written structures.

| Step | Sectors | Content |
|------|---------|---------|
| 0 | Sector 3, the sector 3 above each power of two from 8,192 that lies below the card's last sector, and the card's last sector | The capacity check, before any step below: each sector is saved, written with a test pattern of its own, read back and compared, and then the saved contents are put back, last first. A mismatch refuses the format. Sector 0 is not used. |
| 1 | 0 | Zeros. The card now holds no partition table. |
| 2 | 1-33 | Zeros (where a GPT header and its entries live). |
| 3 | The card's last 33 | Zeros (where a GPT's backup entries and header live). On a volume that spans the card these are the last sectors of its data area, which the new filesystem holds free. |
| 4 | FAT1, FAT2, the root cluster | Every FAT sector; the root cluster's first sector (the label entry) and the rest of the cluster zeroed. |
| 5 | P+1, P+2, then P+6, P+7, P+8 | FSInfo and the third sector, then the backup boot sector, backup FSInfo and backup third sector. |
| 6 | P | The boot sector. |
| 7 | 0 | The real MBR. |

The capacity check proves the sectors it uses and no others: it catches a card that wraps at a power-of-two size, so that
a high sector reads and writes a low one, but not a card that wraps at another size or fails only between the sectors it
tries. The check puts every sector it used back before step 1, so apart from the check and steps 1-7 no sector is written.
Sectors 34-8191, and every data sector after the root cluster, keep their bytes. This is why the format is quick, and why
a tool that reads sectors directly can still find old file contents.

A put-back that fails leaves its sector holding the test pattern, refuses the format, and says the card's state is
unknown. The saved contents of the sectors not put back are still in the utility's RAM (the 32 KB zero buffer is also the
check's save area). In a build with the driver's register tier (`SD_INCLUDE_REGISTERS`), when that format read the card's
CID (and the CID is not a stuck line, bytes 0-14 all equal, which names no card), the utility keeps them, with the
card's sector count and CID, and does not zero the buffer. The next format, after it
has read the card's CID and size and before the capacity check or any write, compares them: for the same card it writes
each kept sector back (last probe first), prints one line per sector, zeroes the buffer and goes on; a sector it still
cannot write refuses that format as well, before anything else is written, and stays kept; for another card it drops the
kept contents, says so, and goes on; and if that format cannot read the CID it refuses before writing anything, keeping
them. Without the tier, or when the CID could not be read, the contents are zeroed and lost, and the failure line says
so. The kept contents are RAM only, and `stop()` and `stopCog()` leave them. Only a program that formats again without
being reloaded, such as the demo shell, can put them back; `SD_format_card` formats once and ends, so for it they are
lost with the program. A reload, a restart or a power cycle drops them, and those sectors keep the test pattern; that
is also the only way out when a sector cannot be put back on any try. The match is by CID and sector count alone, so
two cards that report the same CID and size, as cloned cards can, are taken for one card; and anything written to
those sectors between the refusal and the next format is overwritten by the put-back.

The FATs are written in 64-sector CMD25 batches from a 32 KB zero buffer, cleared at the start of each format (a hold's
saved sectors, above, are put back first). Progress
is reported every 16 batches (512 KB).

## Sector contents

### MBR (sector 0)

| Offset | Size | Value |
|--------|------|-------|
| 0-439 | 440 | 0 (no boot code) |
| $1B8 (440) | 4 | Disk signature = the volume serial, never 0 |
| 444-445 | 2 | 0 |
| $1BE | 1 | $00 (not bootable) |
| $1BF | 3 | CHS start of the partition start under 255 heads and 63 sectors per track: for a start of 8192, `$82 $03 $00` (head 130, sector 3, cylinder 0); `$FE $FF $FF` when the start is past cylinder 1023 |
| $1C2 | 1 | $0C (FAT32, LBA) |
| $1C3 | 3 | CHS end `$FE $FF $FF` (beyond CHS addressing) |
| $1C6 | 4 | Partition start, the boundary B (8192 on a card of up to 32 GB) |
| $1CA | 4 | Partition size, the volume's sectors |
| $1CE-$1FD | 48 | Entries 2-4, zero |
| $1FE | 2 | $55 $AA |

The disk signature gives each formatted card its own identity for the operating systems that name a disk by it.

### Boot sector (partition start)

Jump `$EB $58 $90`, OEM name `"P2FMTER "`, then:

| Offset | Field | Value |
|--------|-------|-------|
| $0B | Bytes/sector | 512 |
| $0D | Sectors/cluster | calculated |
| $0E | Reserved sectors | at least 32: the padding that puts the data area on the boundary (Layout) |
| $10 | Number of FATs | 2 |
| $11 | Root entries (16-bit) | 0 |
| $13 | Total sectors (16-bit) | 0 |
| $15 | Media type | $F8 |
| $16 | FAT size (16-bit) | 0 |
| $18 | Sectors per track | 63 |
| $1A | Heads | 255 |
| $1C | Hidden sectors | partition start |
| $20 | Total sectors (32-bit) | the volume's sectors |
| $24 | FAT size (32-bit) | sectorsPerFat |
| $28 | ExtFlags | 0 (FATs mirrored) |
| $2A | Version | 0:0 |
| $2C | Root cluster | 2 |
| $30 | FSInfo sector | 1 |
| $32 | Backup boot sector | 6 |
| $40 | Drive number | $80 |
| $42 | Extended boot signature | $29 |
| $43 | Volume serial | taken from the system counter (`getct()`), never 0 |
| $47 | Volume label | 11 bytes |
| $52 | File system type | `"FAT32   "` |
| $1FE | Boot signature | $55 $AA |

### FSInfo (partition start + 1)

| Offset | Field | Value |
|--------|-------|-------|
| $000 | Lead signature | $41615252 |
| $1E4 | Structure signature | $61417272 |
| $1E8 | Free cluster count | totalClusters − 1 (the root cluster is in use) |
| $1EC | Next free cluster hint | 3 |
| $1FC | Trail signature | $AA550000 |

### Boot record third sector, and the backups

The third sector (partition start + 2) holds zeros and `$55 $AA` at bytes 510-511. The backup boot record is a copy of
all three sectors at partition start + 6, + 7 and + 8.

### FATs

In each FAT, FAT[0] = `$0FFFFFF8`, FAT[1] = `$0FFFFFFF` (clean, no disk error), FAT[2] = `$0FFFFFFF` (the root's one
cluster, end of chain). Every other cell is 0, which marks the cluster free.

### Root directory

Cluster 2, one cluster. All of it is zero but the label entry at its start: the 11-byte label (a first byte of `$E5`
stored as `$05`), attribute `$08`, creation, access and write date 1980-01-01 (`$0021`), both times 0, first cluster
0, size 0. A volume with no label has no entry.

## Volume label

The label is normalized as the driver's `setVolumeLabel()` normalizes one (`normalizeVolumeLabel()`):

- Lower case becomes upper case.
- The text is cut at 11 characters, or padded to 11 with spaces.
- A first byte of `$E5` is kept in the boot sector and stored as `$05` in the root entry.
- An empty or all-space label means no label: the root gets no label entry and the boot sectors hold `"NO NAME    "`.
- A label with a character a FAT name may not hold (anything below a space, or `" * + , . / : ; < = > ? [ \ ] |`), or
  one that starts with a space and has more after it, is refused. Nothing is written.

The default label is `"P2-XFER    "`.

## Verification

Verification is part of the result. After the last write the utility re-reads these sectors. Before each read it fills
its compare buffer with the complement of every expected byte, so a read that reports success without delivering the
sector differs at the first byte and fails, even for a sector that is all zeros. For each sector it tests the read's
status and compares all 512 bytes with the content its own builder makes for that sector:

- the MBR;
- the boot sector and its backup;
- FSInfo and its backup;
- the two third boot-record sectors;
- the first and last sector of FAT1 and of FAT2;
- the root directory's first sector.

A read that fails, or a byte that differs, makes the format FALSE and names the sector (and, for a difference, the first
differing byte). The utility then clears sector 0 again, so that the card holds no partition table, and says whether that
worked.

The verification reads what the card returns after the writes were acknowledged, so a card that accepts writes and drops
them fails here. It checks only the sectors listed. A card whose capacity is overstated is caught earlier, by the capacity
check (step 0), when it wraps at a power-of-two size; one that wraps at another size can still alias data onto the FATs.

## Failure reports

Every failure line carries the driver's status code and name. A failed single-sector write adds the driver's
record of that write (`getWriteDiag()`): a `DIAG:` line with its result code, R1, data response and sector, followed by a line
saying where the result codes are listed. A failed
multi-sector write adds how many sectors the card took, then the driver's record of that write: `CMD25 fail path <n>:`
with the path's name, `sectors written: <n>`, and `failing sector: <lba>` (or `none recorded`). On the two paths where
the card accepted the block but the driver did not count it, the failing-sector line adds
`(accepted by the card, not counted)`, and on the path where the block's data burst expired and the card stored it, also
`; the sector holds unknown data`.
When the status is `E_CARD_NEEDS_POWER_CYCLE`, `E_NOT_MOUNTED` or `E_ASYNC_BUSY`, or the record does not match the sectors the
call took, the driver's record may be an earlier call's, so those three lines are replaced by
`no multi-block write record for this call: it may have been refused first, or the driver or card stopped`.
A status of `E_CARD_NEEDS_POWER_CYCLE` (the former `E_CARD_WEDGED`, the same value, -11) or `E_NOT_MOUNTED` does not by
itself prove a refusal: a write that ran can end that way when the card stopped answering or the driver stopped
mid-call. `E_CARD_NEEDS_POWER_CYCLE` adds the driver's remedy: the card could not be returned to a known state, so
remove its power (reseating alone does not help), then format again. A card still busy at the next format
can read as no card (`E_NO_CARD`) or as an answer the start cannot use (`E_BAD_RESPONSE`); the lines for those two
statuses at a format's own card start say that a power cycle may be needed. A stop that could not leave the card idle
returns the same code, and the utility prints that the card was not left idle and fails the format.

A bench build's refusal adds a `FORMAT-REFUSED reason=<word>` line ([The bench build](#the-bench-build)). After a
failure the utility says what the card is left holding:

- nothing written, or nothing changed, if the format stopped before the first write of its volume, and every sector the
  capacity check (or a put-back of kept sectors) wrote was put back;
- an unknown state, if a capacity-check sector could not be put back: that sector holds the test pattern, and the
  utility says whether it kept the sector's saved contents for the next format (see above);
- no volume (sector 0 holds no partition table), format again;
- an unknown state, if sector 0 itself could not be cleared, format again.

## Allocation-unit alignment

The partition and the data area both start on the boundary B (see Layout), so with a boundary that is a multiple of
the card's allocation unit no cluster straddles an allocation-unit boundary and a write of whole clusters lands on whole
units. The SD Physical Layer specification defines allocation units of up to 64 MB (4.13.3.1.2). The rule, exactly: B is
the card's allocation unit when that unit is a multiple of the class boundary (4 MB up to 32 GB, 16 MB above), and the
class boundary otherwise. A unit below the class boundary, a unit that is not a multiple of it (the 12 MB and 24 MB
units on a card above 32 GB), no reported unit, an unreadable SD Status (read twice) and a build without the driver's
register tier (`SD_INCLUDE_REGISTERS`) all give the class boundary, and in those cases a cluster may straddle a unit
boundary. The reserved sectors absorb the padding, so up to a few boundaries' worth of sectors in front of the data
area are reserved and unused. The SD Association's formatter, run on cards of 8, 16 and 32 GB (FAT32) and 128 GB (which
it formats exFAT), also starts the partition and the data area on the class boundary; it does not read the allocation unit, and our rule
is the larger of the two.

## The runner

`SD_format_card.spin2` defines and exports `SD_INCLUDE_RAW`, `SD_INCLUDE_HEALTH` and `SD_INCLUDE_REGISTERS`. It prints
`CLOCK: <Hz>` first, then its banner, then calls `formatWithLabel(..., "P2-BENCH")` and `stop()`. The library prints the
card's CID straight after the card initialises and before the first write, as `  REG-CID: $xx ...` (16 bytes); when the
read fails it prints `  CID-READ: status=<n>` and a `WARNING:` line instead, and goes on. The library's own summary ends
`FORMAT WRITTEN AND VERIFIED`. The runner then prints `FORMAT SUCCESSFUL!` only if the format (including its
verification) and the driver's `stop()` both succeeded; otherwise `FORMAT FAILED!`. It then prints `END_SESSION`.

The host reads these lines from the transcript: `tools/catalog_pass.sh` and `tools/catalog_generate.py` read the
`CLOCK:` line, `Sectors/cluster:`, and `FORMAT SUCCESSFUL` or `FORMAT FAILED`; `tools/card_gate.py` reads the `REG-CID:`
line (a `CID-READ:` line is no `REG-CID:` line, so the card is not named); `tools/run_regression.sh` reads `FORMAT
SUCCESSFUL`, `FORMAT FAILED` and `Sectors/cluster:`. `tools/catalog_pass.sh` (`format_refusal`) and
`tools/run_regression.sh` (`_reformat_card`) read the bench build's `FORMAT-REFUSED reason=<word>`. In
`catalog_pass.sh`, `reason=unread` blocks every later write; `bad-crc` and `degenerate` are a misread CID, recorded as a
canary and retried once behind a fresh write gate, as a format that failed on the card's side is; any other word ends
the visit. In `run_regression.sh` any refusal ends the sweep and is never retried. `tools/catalog_pass.sh` requires
the bench build's `FORMAT-PERMITTED expect=$XXXX_XXXX`, naming the PSN it passed, before it accepts `FORMAT SUCCESSFUL`;
`tools/run_regression.sh` does not read that line.

## The bench build

A build that defines `FORMAT_EXPECT_CID` refuses some cards before its first write. It is for the project's test
runners, which format a card they have identified; a user's build does not define it, and then nothing below is compiled.

**How the card is given.** pnut-ts takes a command-line symbol without a value, so the serial number (PSN, CID bytes
9-12) of the one card the build may format is given as eight symbols `FORMAT_PSN_<position>_<hex digit>`, position 0 the
most significant digit as the PSN is written. For `$0000_0F14`:

```
-D FORMAT_EXPECT_CID -D FORMAT_PSN_0_0 -D FORMAT_PSN_1_0 -D FORMAT_PSN_2_0 -D FORMAT_PSN_3_0
-D FORMAT_PSN_4_0 -D FORMAT_PSN_5_F -D FORMAT_PSN_6_1 -D FORMAT_PSN_7_4
```

`run_test.sh` passes each with `-D <symbol>`. A position with no symbol stops the build with an error that names the
position, and so do a position given two symbols and a build without `SD_INCLUDE_REGISTERS`. The digits are upper case. Each PSN gives its own binary,
so its md5 belongs to that card.

**The rule.** After the card initialises the library reads the CID into a zeroed buffer and prints it, then refuses,
in this order:

| Machine line | When |
|--------------|------|
| `FORMAT-REFUSED reason=unread` | The CID read failed, or CID bytes 0-14 are all one value (a zeroed buffer is a read that never happened; any other value is a floating or stuck line) |
| `FORMAT-REFUSED reason=<the table's word>` | The card table's write gate refuses the CID, and the line gives the word `refusalToken()` in `src/regression-tests/isp_rt_cards.spin2` names its rule by: `never-format-row` (the never-format card `$0000_0E2F` by its key), `never-format-psn` (by its PSN), `near-miss` (a misread of it within the table's `NEAR_MISS_BITS`, or another unit of its model), `bad-crc` (a failed CRC-7 or end bit), `degenerate` (a manufacturer ID of `$00` or `$FF`), or `bad-table` (a table that cannot be trusted) |
| `FORMAT-REFUSED reason=wrong-card` | The PSN is not the one the build was given |

The table refuses the never-format card's key, its PSN and a misread of it within `NEAR_MISS_BITS` whatever any row
says. A failed CRC-7, a manufacturer ID of `$00` or `$FF` and a near miss by model are cleared by a `MAY_FORMAT` row
that equals the CID in all 16 bytes, unless the CID is a near miss by model that also fails one of the other two (THE
WRITE GATE in `isp_rt_cards.spin2`). So the bench build lets through `$0000_03FB` (manufacturer ID `$00`), the three
counterfeits that store CID byte 15 as `$00` (`$0000_01F4`, `$0000_1680`, `$0001_9B39`), and the violet card
`$0000_0F14`, which shares the never-format card's model.

A card that no rule refuses is let through with the machine line `FORMAT-PERMITTED expect=$XXXX_XXXX`, the PSN the
build was given, printed after the `REG-CID:` line and before the first write. Only the bench build prints it, so a
transcript shows that the refusal was compiled in and which card it held. Which tools read these lines is in
[The runner](#the-runner).

The never-format rule is the card table's own write gate. The bench build declares the regression suites' card table
(`isp_rt_cards.spin2`) under `FORMAT_EXPECT_CID`. The project's tools that build it put `src/regression-tests` on the
include path: `tools/run_test.sh`, which makes the build that reaches a card; `tools/check_compiles.sh`, which builds it
for a sample PSN (`$0000_0F14`); and `tools/compile_one.sh`, which builds the same sample beside the user build
whenever a scoped compile builds `SD_format_card.spin2` (a change to it, to `isp_format_utility.spin2`, to
`isp_rt_cards.spin2` or to anything either reaches), and gives a build with `-D FORMAT_EXPECT_CID` that include path.
The utility holds no copy of the never-format card's key, PSN or `NEAR_MISS_BITS`: a row the table marks never-format is refused on the chip as soon as it is in the table. A user's
build never compiles that declaration, so it needs no file from `src/regression-tests`. The host's card gate
(`tools/card_gate.py`) applies the same table before the run.

A refusal prints an `ERROR:` line that says why, then `Nothing was written to the card.`, and the format returns FALSE,
so the runner prints `FORMAT FAILED!`. The `REG-CID:` line, when the read worked, comes before the refusal.

## Asynchronous API

`startFormat()` and `startFormatWithLabel()` run the same sequence in a new cog (`doFormat()` serves both paths; only the
destination of the lines differs). The lines go to a FIFO of 15 usable slots that the caller drains with `hasOutput()` and
`getOutput()` while polling `isDone()`.

- A second start while a format cog runs is refused (returns FALSE, nothing changes).
- A failed launch leaves `isDone()` TRUE and `getResult()` FALSE.
- If the FIFO is full and the reader takes no line for 4 seconds, the output is marked stalled, later lines are dropped,
  and the format stops before it writes the MBR (a stall after the MBR does not stop the verification). The wait is the
  FIFO's `putWithin()`; its plain `put()` waits for as long as the FIFO stays full.
- A line is at most 127 characters, what one FIFO slot holds, on both paths. A formatted line that would be longer is
  cut and ends in a tilde.
- The cog calls the driver's `stop()` when it finishes. A `stop()` status other than `SUCCESS` makes the result FALSE.
- `stopCog()` stops a cog that has not finished (counted as finished with a FALSE result), and returns the driver's
  `stop()` status. It reads the done flag once. A cog stopped while it waits on a driver call leaves that call to the
  driver's worker, which runs every command to its end, and the card is left as a format stopped part way leaves it:
  format it again.

## Compatibility with other systems

The layout follows the Microsoft FAT32 specification (fatgen103): standard BPB fields, two FATs, FSInfo with its
signatures, the boot record's third sector, and the backup boot record at sector 6. Mounting a card this utility formatted
on Windows, macOS or Linux has not been verified.
