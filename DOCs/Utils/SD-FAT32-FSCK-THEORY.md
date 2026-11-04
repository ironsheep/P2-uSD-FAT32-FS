# FAT32 Fsck — Theory of Operations

*SD_FAT32_fsck.spin2 · isp_fsck_utility.spin2*

## Overview

The FSCK (Filesystem Check) utility detects and repairs FAT32 filesystem corruption on SD cards. It operates in auto-repair mode using raw sector access (`initCardOnly` + `readSectorRaw` / `writeSectorRaw`), bypassing the filesystem driver entirely. This ensures it can repair corruption that would prevent normal mounting.

## Architecture: Four-Pass Design

The utility follows a strict four-pass architecture where each pass builds on the results of previous passes.

```
Pass 1: Structural Integrity
  |  Repairs boot sectors, FSInfo, FAT signatures
  v
Pass 2+3: Directory & Chain Validation + Lost Cluster Recovery (windowed)
  |  For each bitmap window (2M clusters):
  |    Pass 2: Clear bitmap, re-walk directory tree, validate chains, build bitmap
  |    Pass 3: Free allocated clusters not found in bitmap (windowStart..windowEnd-1)
  v
Pass 4: FAT Sync & Free Count
     Synchronizes FAT1->FAT2, corrects FSInfo
```

### Pass 1: Structural Integrity

Checks and repairs the foundational filesystem structures that must be correct before deeper analysis.

**Checks performed:**
- **Backup VBR**: The sector `BPB_BkBootSec` names (usually 6) must match the primary VBR. If mismatched, primary is copied to backup. `BPB_BkBootSec` of 0 means the volume has no backup, and nothing is compared; a value outside the reserved area, or equal to the FSInfo sector, is not written to.
- **FSInfo signatures**: In the sector `BPB_FSInfo` names (usually 1), three signatures must be correct:
  - Lead signature at offset 0: `$41615252` ("RRaA")
  - Structure signature at offset 484: `$61417272` ("rrAa")
  - Trail signature at offset $1FC: `$AA550000`
- **No backup FSInfo check**: only the FSInfo `BPB_FSInfo` names is kept up to date (FAT specification), so a copy beside the backup boot record is neither compared with it nor written.
- **FAT[0]**: Must contain `$0FFFFF00` plus the BPB media byte in its lower 28 bits — `$0FFFFFF8` for media `$F8`, `$0FFFFFF0` for `$F0`. Upper 4 bits are preserved.
- **FAT[1]**: Must contain end-of-chain marker `$0FFFFFFF` (lower 28 bits), except that bit 27 (clean shutdown) and bit 26 (no disk error) may be 0: a FAT32 driver clears them to record that a volume was not unmounted cleanly or met an I/O error, and that is state, not damage. A repair sets every bit but those two and keeps them and the upper 4 bits as found.

**Three kinds of finding, and what each does to the verdict.** Every itemized check has one class, decided by what the Microsoft FAT specification (2005) says of the field:

- **Damage** — a "must" of the specification is broken, or two structures disagree. It is a `[FAIL]` line (or an `ERROR:` line), counted as an error, and the run ends in `STATUS: ERRORS REMAIN` unless every one was repaired. A failed structural check can never stand beside `STATUS: CLEAN`: the summary counts one as an error if nothing else did.
- **Unsupported** — legal, but this driver and tool refuse it: one FAT (the specification recommends 2 and accepts 1), FAT mirroring disabled (`BPB_ExtFlags` bit 7), and 1024, 2048 or 4096 bytes per sector. The run refuses the volume before any pass and writes nothing, as for damage, but shows an `[UNSUPPORTED]` line, counts no error (`getUnsupportedCount()` counts it), and ends with `STATUS: UNSUPPORTED`. It is never `ERRORS REMAIN` and never `CLEAN`.
- **Advisory** — legal and differing from the layout this formatter writes, or informational: a `[NOTE]` line, never a `[FAIL]`, no effect on any count or on the verdict. A reserved sector count other than 32, a backup boot sector of 0 (none), a root cluster other than 2, hidden sectors other than 0 or the partition start, a media byte other than `$F8`, an extended boot signature that is absent while `BS_VolID`, `BS_VolLab` and `BS_FilSysType` are all zero, a file system type string other than `FAT32`, and a chain longer than its file's size needs (size above 0) belong here.

The `BS_BootSig` rule has both sides: absent while the three fields it announces are zero is advisory; absent while any is set is damage. The full list of checks and their classes is in `SD-FAT32-AUDIT-THEORY.md`.

**Refused before any pass:** a volume whose `BPB_NumFATs` is not 2. With one FAT the data region follows the first FAT, where the passes look for the second, so pass 4 would write the first FAT over the root directory; the run reports `Number of FATs is N; only 2 are supported -- nothing is checked or repaired` and writes nothing. A value of 1 is legal and is *unsupported* (no error counted, `STATUS: UNSUPPORTED`); 0, or more than 2, is damage and counts an error.

**Also refused before any pass, in repair and in audit:** a first MBR partition whose type byte (offset `$1C2`) is neither `$0B` nor `$0C`. The driver's `mount()` finds the volume only through such a partition (`do_mount()` refuses any other type with `E_NOT_FAT32`, a card with no MBR included, since its sector 0 is then a boot record whose byte at that offset is not a FAT32 type), so a volume under another type is not one the driver would mount, and a repair would write it. The run reports `Partition 1 type is $N; only $0B or $0C (FAT32) is checked -- nothing is checked or repaired`, shows `Partition type FAT32 ($0B or $0C)` as a failed structural check, counts an error, and writes nothing. The MBR signature is checked first, as before; the driver's mount does not check it.

**Also refused before any pass, in repair and in audit:** a boot sector the driver's `mount()` would refuse, field for field. The run reports each field that fails (`Bytes per sector is N`, `Sectors per cluster is N; it must be a power of 2`, a reserved sector count of 0, a filesystem version other than 0:0, a nonzero root entry count, 16-bit total sector count or 16-bit FAT size, `BPB_ExtFlags` bit 7 set, a total sector count beyond the partition, fewer data clusters than the 65,525 a FAT32 volume has: `VBR describes N data clusters; a FAT32 volume has at least 65525, below that other systems read it as FAT16`), ends with `nothing is checked or repaired`, and writes nothing. A field the specification forbids is damage: a failed structural check and an error. Bytes per sector of 1024, 2048 or 4096, and `BPB_ExtFlags` bit 7 set, are legal and *unsupported*: an `[UNSUPPORTED]` line, no error, and `STATUS: UNSUPPORTED`. Geometry derived from such a boot sector would name the wrong sectors, so no pass walks it. With `BPB_ExtFlags` bit 7 set FAT mirroring is disabled: one FAT is live and the other is not a copy of it, so a lost-cluster repair judged from FAT1 and written to both could replace the live FAT with a stale one.
- **The root cluster's FAT cell**: The root directory starts at the cluster the boot sector names (`BPB_RootClus` at offset `$2C`). The FAT32 specification makes that "usually 2 but not required to be 2", so fsck checks the cell of the cluster it names, never FAT[2] as such. If the cell is free (`$00000000`) it is set to EOC. A cell holding the bad-cluster mark, and a root cluster that is not a cluster of the volume, are reported as errors (the structural check before pass 1 counts them) and are not repaired. A cell that links outside the volume is left to pass 2's chain check.

### Pass 2: Directory & Chain Validation (Windowed)

Walks the entire directory tree starting from the root cluster, validating every cluster chain and building a bitmap of referenced clusters. Processing is done in windows of up to 2 million clusters (MAX_BITMAP_CLUSTERS) each.

**Windowed processing:**
- Variables: `windowStart`, `windowEnd`, `currentWindow`, `windowCount`
- Window size: MAX_BITMAP_CLUSTERS = 2,097,152 clusters per window
- For each window:
  1. Clear the cluster bitmap (256KB of LONGs zeroed)
  2. Mark clusters 0 and 1 as used (if within the current window)
  3. Validate and mark the root directory's own cluster chain
  4. Recursively scan the root directory (re-walking the entire directory tree)
  5. Run Pass 3 (lost cluster recovery) for this window's range
- On windows > 0, only bitmap marking occurs during the directory walk (counting and error messages are suppressed to avoid duplicates)

**For each directory entry found:**
- Skip deleted entries (`$E5`), long filename entries (attr `$0F`), volume labels (attr `$08`), and `.`/`..` entries (those two are checked on their own, below)
- For subdirectories: validate their cluster chain, then recurse into them. A subdirectory entry with first cluster 0 is reported as an error (`Directory NAME has no first cluster`): cluster 0 is held only by a `..` entry whose parent is the root
- For every directory other than the root, the first two entries are checked and never repaired: entry 0 must be `.` naming the directory's own first cluster, entry 1 must be `..` naming its parent's first cluster (0 when the parent is the root). A mismatch is reported as an error against the directory
- For files: validate their cluster chain, checking length against file size

**Chain validation** (`validateChain`):
- Follows the chain from start cluster, reading FAT entries
- Marks each cluster in the bitmap via `setBit()` (only if within the current window)
- Detects cross-links (cluster already in bitmap from another chain)
- Detects bad references (cluster number out of range)
- Truncates chains at bad references by writing EOC
- A cluster whose cell holds the bad-cluster mark (`$0FFFFFF7`) is never part of a valid chain: the file is named in an error, and the chain is ended at the cluster before it. The bad cluster's own cell is not written, so it stays marked bad and is never freed or handed out. When the chain's first cluster is the bad one, the error is reported and nothing is rewritten
- Safety limit of 2,000,000 clusters to detect infinite loops
- For files, the chain is judged against the size, with the expected length `ceil(size / cluster bytes)`:
  - a chain shorter than that is **damage** (`Chain of NAME is N clusters but its size needs M (chain too short)`): an error, not repaired, because making the two agree means cutting the size or inventing clusters. If the walk already counted an error for the chain (a cross-link, a bad cluster), that error stands and no second one is added
  - a size of 0 with a first cluster is **damage** (`File NAME has size 0 but first cluster N`): an error, not repaired, and the chain stays referenced so pass 3 does not free it. A file with no data has first cluster 0
  - a chain longer than that, with a size above 0, is legal (a chain may be longer than the size needs) and is only a `[NOTE]`, counted as neither error nor warning

**Directory scanning** (`scanDirectory`):
- Follows the directory's cluster chain to read entry sectors
- Processes 16 entries per sector (32 bytes each)
- Maximum recursion depth of 16 to prevent stack overflow
- After returning from subdirectory recursion, re-reads the parent sector (since the buffer was overwritten)

### Pass 3: Lost Cluster Recovery (Per Window)

Identifies "lost" clusters -- those marked as allocated in the FAT but not referenced by any file or directory in the bitmap. Pass 3 runs per window, called from within Pass 2's windowed loop after the directory tree walk for each window completes. It scans only the current window's range (from `windowStart` to `windowEnd-1`), not the entire cluster space.

**Process:**
- Iterates through clusters in the current window range (`windowStart` to `windowEnd-1`)
- For each cluster NOT in the bitmap, reads its FAT entry
- If the FAT entry is not free (`$00000000`) and not bad (`$0FFFFFF7`), the cluster is unreferenced
- Frees unreferenced clusters by writing `$00000000` to their FAT entry
- Flushes the FAT cache after processing the window's clusters

### Pass 4: FAT Sync & Free Count

Ensures FAT1 and FAT2 are identical and the FSInfo free cluster count is accurate.

**FAT synchronization:**
- Reads each FAT1 sector, then reads the corresponding FAT2 sector
- Compares byte-by-byte; if any difference, copies FAT1 sector to FAT2
- This is always FAT1 -> FAT2 (FAT1 is authoritative after passes 1-3)

**Free count:**
- While scanning FAT1 sectors, counts entries where lower 28 bits are `$00000000`
- After scanning all sectors, reads FSInfo and compares stored free count with calculated count
- Updates the FSInfo `BPB_FSInfo` names, and only that sector, if counts differ

**Mirroring disabled:** with `BPB_ExtFlags` bit 7 set only one FAT is live and the other is not a copy, so copying FAT1 over FAT2 could replace the live FAT with a stale one. Such a volume is refused before pass 1 (see above), so pass 4 never meets it. The driver's `mount()` refuses the same volume.

## Key Data Structures

### Cluster Bitmap

```
LONG bitmapData[65536]    ' 256KB = 65536 LONGs
```

Each bit represents one cluster. A set bit means the cluster is referenced by a file or directory found during pass 2.

- **Window size**: MAX_BITMAP_CLUSTERS = 65536 * 32 = 2,097,152 clusters per window
- **Coverage**: Cards of any size, via windowed bitmap scanning
- **Windowed processing**: For cards exceeding 2M clusters, the cluster space is divided into windows. Variables `windowStart`, `windowEnd`, `currentWindow`, and `windowCount` track the current window. Each window clears and re-populates the bitmap. The directory tree is re-walked for each window. On windows > 0, only bitmap marking occurs (counting and error messages are suppressed to avoid duplicates).

Bit operations use window-relative indexing:
- `setBit(cluster)`: Clusters outside the current window (`windowStart` to `windowEnd-1`) are silently ignored. For clusters within the window: `idx := cluster - windowStart`, then `bitmapData[idx >> 5] |= (1 << (idx & $1F))`
- `testBit(cluster)`: `idx := cluster - windowStart`, then `(bitmapData[idx >> 5] >> (idx & $1F)) & 1`

### FAT Entry Cache

```
BYTE fatBuf[512]          ' One FAT sector (128 entries)
LONG fatBufSector         ' Which FAT1 sector is cached (-1 = none)
LONG fatBufDirty          ' TRUE if cache needs writing
```

The FAT cache holds one sector at a time. When a different sector is needed, the current one is flushed if dirty.

**Reading**: `readFAT(cluster)` computes `sector = fat1Start + (cluster >> 7)` and `offset = (cluster & $7F) * 4`. If the required sector is already cached, returns immediately.

**Writing**: `writeFAT(cluster, value)` loads the sector if needed, then modifies the entry. The upper 4 reserved bits of existing FAT entries are always preserved: `(value & $0FFFFFFF) | (existing & $F0000000)`.

**Flushing**: `flushFAT()` writes the dirty sector to both FAT1 and FAT2 using the offset: `fat2sector = fatBufSector - fat1Start + fat2Start`.

## Geometry Extraction

The utility reads filesystem geometry from MBR and VBR:

```
MBR (sector 0):
  partitionStart = LONG[$1C6]

VBR (sector partitionStart):
  sectorsPerCluster = BYTE[$0D]
  reservedSectors   = WORD[$0E]
  numFats           = BYTE[$10]
  sectorsPerFat     = LONG[$24]
  totalSectors      = LONG[$20]
  rootCluster       = LONG[$2C]

Derived:
  fat1Start    = partitionStart + reservedSectors
  fat2Start    = fat1Start + sectorsPerFat
  dataStart    = fat1Start + (numFats * sectorsPerFat)
  totalClusters = (totalSectors - reservedSectors - numFats*sectorsPerFat) / sectorsPerCluster
```

All sector counts and the divide are unsigned, so a volume of 1 TB or more (2^31 sectors or more) is measured correctly.

Two checks keep a corrupt boot sector from sending the passes past the FAT. A `sectorsPerFat` above `FAT32_MAX_FAT_SECTORS` (`$0020_0000`, the most a 28-bit cell number can fill) is refused as unreadable geometry: the sums above would wrap on it, and pass 4 walks the FAT by this size. A `totalClusters` larger than the FAT has cells for (`sectorsPerFat * 128 - 2`, and never more than `FAT32_MAX_CLUSTERS`) is reported as an error and replaced by that capacity, so every pass stays inside the table.

The `clus2sec(cluster)` conversion: `dataStart + ((cluster - 2) * sectorsPerCluster)`

## Performance Characteristics

Tested on PNY 16GB card (1,948,045 clusters, 16 sectors/cluster, 15,234 sectors/FAT):

| Pass | Duration | Notes |
|------|----------|-------|
| Pass 1 | < 1 second | Reads/writes a few sectors |
| Pass 2 | < 1 second | Empty card with 1 directory |
| Pass 3 | ~26 seconds | Scans all 1.9M cluster FAT entries |
| Pass 4 | ~37 seconds | Reads all 15,234 FAT sectors twice (FAT1 + FAT2) |
| **Total** | **~63 seconds** | Dominated by FAT sector I/O |

Pass 3 and 4 timing scales linearly with the number of FAT sectors (i.e., card capacity).

## Status Reporting

The utility reports one of three final statuses:
- **CLEAN**: No errors found, no repairs made
- **REPAIRED**: Errors found and successfully corrected
- **ERRORS REMAIN**: Some errors could not be automatically fixed (e.g., cross-linked clusters are reported but not untangled)

A run that cannot read or accept the boot record (the MBR or the VBR could not be read, or a boot signature is wrong) reports the error, counts it, checks nothing, and ends with `STATUS: ERRORS REMAIN`.

## Critical Design Lesson

The root directory cluster chain MUST be added to the bitmap BEFORE scanning directory entries. Without this, pass 3 will identify the root directory cluster(s) as "unreferenced" and free them, corrupting the filesystem. This was discovered during initial hardware testing and fixed by adding `validateChain(rootCluster, 0, true)` before `scanDirectory(rootCluster)` in pass 2.
