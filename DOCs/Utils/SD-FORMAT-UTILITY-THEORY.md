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
whatever card is seated. It does not check the card's identity. The refusal to format the cards that must never be
formatted lives in the catalog runner and in `run_regression`'s card gate (`tools/card_gate.py`), not in the utility:
the utility is the user's own, and formats the card it is given.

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

## Layout

The layout is computed by `calculateParameters()`. All sector arithmetic is unsigned.

```
Sector 0:               MBR (zeroed first, the real MBR written last)
Sectors 1-8191:         Gap before the partition (1-33 zeroed, 34-8191 left as they were)
Sector 8192:            Boot sector (VBR / BPB)            = partition start P
Sector P+1:             FSInfo
Sector P+2:             Boot record third sector (zeros and the $55 $AA signature)
Sector P+6, P+7, P+8:   Backup of the three boot record sectors
Sector P+reserved:      FAT1 start
FAT1 + S:               FAT2 start        (S = sectors per FAT)
FAT2 + S:               Data region start (root directory cluster 2)
```

`reserved` is 32 plus a padding of 0 to `spc - 1` sectors, so that the first data sector is a multiple of the cluster
size counted from the partition start. Since P = 8192 is a multiple of every cluster size, the data area is also a
multiple of the cluster size as a card sector.

### Worked example

A card of 122,138,624 sectors (128 GB): volume = 122,138,624 − 8,192 sectors, which is more than 32 GB, so 64 sectors
per cluster. The FAT size is 14,909 sectors; reserved = 70; FAT1 starts at sector 8,262, FAT2 at 23,171, and the data
area at 38,080 with 1,907,821 clusters.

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
totalClusters = (V - 32) / spc
sectorsPerFat = (totalClusters * 4 + 511) / 512
```

Each cell is 4 bytes. The FAT is sized for the clusters that fit after the least reserved area (32 sectors), which is
at least one cell for every cluster the finished layout holds plus the two reserved cells. There are two FATs.

### Cluster count limits

After the layout is fixed the cluster count is `(card end − data start) / spc`. The utility accepts 65,541 to
`$0FFFFFE5` clusters: 16 clear of the FAT16/FAT32 boundary of 65,525 at one end, and 16 below the driver's limit of
`$0FFFFFF5` at the other. Outside that range the format is refused and nothing is written. The refusal names which
rule failed:

| Reason | Meaning |
|--------|---------|
| Card too small | The card ends inside the partition start plus the 32 reserved sectors (8,224 sectors) |
| Volume ends before its data area | The volume is too small to hold its own reserved area and FATs |
| Too few clusters | Fewer than 65,541 |
| Too many clusters | More than `$0FFFFFE5`, which a `FORMAT_SPC_` symbol that is too small can cause |

A card of exactly 2^32 sectors (2 TB) reads as a size of 0, because its count does not fit in 32 bits; the utility says
so and writes nothing.

## What the format writes, and the commit order

The order makes the MBR the commit point. A torn format (a failed write, a power loss, a reset) leaves a card with no
partition table, never one with a partition that points at half-written structures.

| Step | Sectors | Content |
|------|---------|---------|
| 1 | 0 | Zeros. The card now holds no partition table. |
| 2 | 1-33 | Zeros (where a GPT header and its entries live). |
| 3 | The card's last 33 | Zeros (where a GPT's backup entries and header live). On a volume that spans the card these are the last sectors of its data area, which the new filesystem holds free. |
| 4 | FAT1, FAT2, the root cluster | Every FAT sector; the root cluster's first sector (the label entry) and the rest of the cluster zeroed. |
| 5 | P+1, P+2, then P+6, P+7, P+8 | FSInfo and the third sector, then the backup boot sector, backup FSInfo and backup third sector. |
| 6 | P | The boot sector. |
| 7 | 0 | The real MBR. |

No other sector is written. Sectors 34-8191, and every data sector after the root cluster, keep their bytes. This is why
the format is quick, and why a tool that reads sectors directly can still find old file contents.

The FATs are written in 64-sector CMD25 batches from a 32 KB zero buffer, cleared at the start of each format. Progress
is reported every 16 batches (512 KB).

## Sector contents

### MBR (sector 0)

| Offset | Size | Value |
|--------|------|-------|
| 0-439 | 440 | 0 (no boot code) |
| $1B8 (440) | 4 | Disk signature = the volume serial, never 0 |
| 444-445 | 2 | 0 |
| $1BE | 1 | $00 (not bootable) |
| $1BF | 3 | CHS start `$82 $03 $00`: LBA 8192 under 255 heads and 63 sectors per track is head 130, sector 3, cylinder 0 |
| $1C2 | 1 | $0C (FAT32, LBA) |
| $1C3 | 3 | CHS end `$FE $FF $FF` (beyond CHS addressing) |
| $1C6 | 4 | Partition start, 8192 |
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
| $0E | Reserved sectors | 32 plus the padding |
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

Verification is part of the result. After the last write the utility clears its compare buffer and re-reads these
sectors. For each it tests the read's status and compares all 512 bytes with the content its own builder makes for that
sector:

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
them fails here. It checks only the sectors listed. A card whose capacity is overstated can still alias data onto the
FATs; the capacity check utility is the tool for that.

## Failure reports

Every failure line carries the driver's status code and name. A failed write adds the driver's write diagnostic
(`getWriteDiag()`), and a failed multi-sector write adds how many sectors the card took. `E_CARD_WEDGED` adds the
instruction to power cycle the card (not to reseat it). After a failure the utility says what the card is left holding:

- nothing written, if the format stopped before the first write;
- no volume (sector 0 holds no partition table), format again;
- an unknown state, if sector 0 itself could not be cleared, format again.

## Allocation-unit alignment

The partition starts on a 4 MB boundary, but the data area starts after the reserved sectors and both FATs, padded only
to a multiple of the cluster size. On the 128 GB example it starts at sector 38,080, which is not a multiple of 8,192.
The SD Physical Layer specification defines allocation units of up to 64 MB (4.13.3.1.2), and the utility reads and
honours none, so clusters can straddle a card's allocation-unit boundaries. That can cost write speed on some cards. It
does not affect correctness. The layout is unchanged; aligning it is recorded separately as a performance item.

## The runner

`SD_format_card.spin2` calls `formatWithLabel(..., "P2-BENCH")`, then `stop()`. It prints `FORMAT SUCCESSFUL!` only if the
format (including its verification) and the driver's `stop()` both succeeded; otherwise `FORMAT FAILED!`. It then prints
`END_SESSION`.

## Asynchronous API

`startFormat()` and `startFormatWithLabel()` run the same sequence in a new cog (`doFormat()` serves both paths; only the
destination of the lines differs). The lines go to a FIFO of 15 usable slots that the caller drains with `hasOutput()` and
`getOutput()` while polling `isDone()`.

- A second start while a format cog runs is refused (returns FALSE, nothing changes).
- A failed launch leaves `isDone()` TRUE and `getResult()` FALSE.
- If the FIFO is full and the reader takes no line for 4 seconds, the output is marked stalled, later lines are dropped,
  and the format stops before it writes the MBR (a stall after the MBR does not stop the verification).
- The cog calls the driver's `stop()` when it finishes. A `stop()` status other than `SUCCESS` makes the result FALSE.
- `stopCog()` stops a cog that has not finished (counted as finished with a FALSE result), and returns the driver's
  `stop()` status.

## Compatibility with other systems

The layout follows the Microsoft FAT32 specification (fatgen103): standard BPB fields, two FATs, FSInfo with its
signatures, the boot record's third sector, and the backup boot record at sector 6. Mounting a card this utility formatted
on Windows, macOS or Linux has not been verified.
