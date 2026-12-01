# FAT32 Fsck — Theory of Operations

*SD_FAT32_fsck.spin2 · isp_fsck_utility.spin2*

## Overview

The FSCK (Filesystem Check) utility detects and repairs FAT32 filesystem corruption on SD cards. It operates in auto-repair mode using raw sector access (`initCardOnly` + `readSectorRaw` / `writeSectorRaw`), bypassing the filesystem driver entirely. This ensures it can repair corruption that would prevent normal mounting.

**`SD_FAT32_fsck` writes the card.** Run `SD_FAT32_audit` first for a read-only check; it runs the same engine and writes nothing.

## The Rule: Nothing It Cannot Prove

**fsck never frees, truncates, adopts or rewrites what it cannot prove is damage. When it cannot follow something, it holds and says so.**

- **Lost clusters are freed only after a complete walk of the directory tree.** A cluster is "lost" only if no entry reaches it, and only a walk that read every directory can say that. Every place the walk leaves part of the tree unread marks the walk incomplete (see [What Makes a Walk Incomplete](#what-makes-a-walk-incomplete)); from then on nothing is freed, and the clusters that look lost are reported (`WARNING: N clusters look lost, but the directory walk was incomplete, so none is freed`) and kept.
- **Orphaned chains are not salvaged.** There is no `FILEnnnn.CHK` recovery: after a complete walk an orphaned chain is freed; otherwise it is kept.
- **A directory chain is never cut.** A break in it (a free or reserved link, a link past the volume, a bad cluster) is reported as an error and the cell is left as it is. Cutting it would free the directory's later clusters and every file they list.
- **An entry whose own first cell is free is an error, and nothing is written.** An empty file owns no chain, so adopting the cluster with an end-of-chain mark would leak it; and whatever chain the entry had may now lie in unreferenced clusters, so the walk is incomplete.
- **FAT1 and FAT2 are compared before anything is written.** When they differ, either may be the good copy: the differing sectors are named, the difference is an error, and the run writes nothing.
- **Every repair is proved.** Each repaired sector is read back and compared byte for byte; a FAT sector is written to FAT2 only after its FAT1 write read back equal. A repair is counted and said to be made (`repaired:`) only once it read back as written; one whose write failed reads `NOT repaired:` beside the failure. A repair that landed in FAT1 and not in FAT2 reads `FAT1 repaired; FAT2 retried later:`, is held as one error for its FAT sector, and is counted (the error taken back) when a later write or pass 4 gives FAT2 the sector; if the run ends first, or the sector found no place among the 32 a run holds, the error stays and the run ends `ERRORS REMAIN`.

## Architecture: Four-Pass Design

The utility follows a strict four-pass architecture where each pass builds on the results of previous passes.

```
Before the passes: boot records, card capacity, itemized MBR and VBR checks
  v
Pass 1: Structural Integrity
  |  Compares FAT1 with FAT2, then repairs the backup boot sector, FSInfo, FAT[0], FAT[1], the root cell
  v
Pass 2+3: Directory & Chain Validation + Lost Cluster Recovery (windowed)
  |  For each bitmap window (2M clusters):
  |    Pass 2: Clear bitmap, re-walk directory tree, validate chains, build bitmap
  |    Pass 3: Free allocated clusters not found in bitmap, only after a complete walk
  v
Pass 4: FAT Sync & Free Count
     Confirms FAT2 after this run's FAT writes, corrects the FSInfo free count and hint
```

### Before the passes

The boot records are read and judged first (see [Geometry Extraction](#geometry-extraction) and `SD-FAT32-AUDIT-THEORY.md` for the itemized checks). A volume the driver's mount would refuse is not walked; the run still ends with its completion marker and a verdict.

**Card capacity.** The volume must fit the card: partition start + total sectors may not be past the card's sector count, and the card's size must have been read (`cardSizeSectors()` not 0). Otherwise it is an error (`ERROR: the volume ends past the card ...`), and the run withholds every repair. A counterfeit card whose real capacity is smaller than its boot sector claims is caught here.

### Pass 1: Structural Integrity

Checks and repairs the foundational filesystem structures that must be correct before deeper analysis.

**FAT1 against FAT2, first.** Both FATs are read in full and compared sector by sector, before the run's first write. FAT[1]'s two state bits are left out of the comparison (a driver may record a session's state in one copy alone). A difference is an error: up to eight differing FAT sectors are named (`FAT1 and FAT2 differ in FAT sector N`), the rest counted, and the run prints `REPAIRS WITHHELD: FAT1 and FAT2 differ -- this run writes nothing`. No copy is chosen as the winner. A FAT sector that cannot be read leaves the comparison unfinished and withholds the repairs the same way. The free count of FAT1 is taken during this scan.

**Checks performed:**
- **Backup VBR**: The sector `BPB_BkBootSec` names (usually 6). `BPB_BkBootSec` of 0 means the volume has no backup, and nothing is compared; a value outside the reserved area, or equal to the FSInfo sector, is not written to.
  - A backup that is **absent** — every byte zero, or no `$AA55` signature — is written from the primary when the primary passed every check (`needs repair: the backup boot sector is empty or has no boot signature`). It is not a second opinion on the geometry.
  - A backup that differs in a field that locates the volume's structures or says how the FATs are kept — bytes per sector, sectors per cluster, reserved sectors, number of FATs, sectors per FAT, total sectors, root cluster, FSInfo sector, backup boot sector, hidden sectors, `BPB_ExtFlags`, the media byte, the filesystem version — is an error, neither copy is rewritten, and the run withholds every repair.
  - A backup that differs only in another field is rewritten from a primary that passed every check.
- **FSInfo signatures**: In the sector `BPB_FSInfo` names (usually 1), three signatures must be correct:
  - Lead signature at offset 0: `$41615252` ("RRaA")
  - Structure signature at offset 484: `$61417272` ("rrAa")
  - Trail signature at offset $1FC: `$AA550000`

  The sector is taken for an FSInfo only when at least one of the three is already right, or every byte is zero (an FSInfo never written). A sector with none of them and other bytes in it is something else — with `BPB_BkBootSec` 0, a damaged `BPB_FSInfo` can name the boot code — so it is an error, nothing is stamped into it, and pass 4 judges no free count.
- **No backup FSInfo check**: only the FSInfo `BPB_FSInfo` names is kept up to date (FAT specification), so a copy beside the backup boot record is neither compared with it nor written.
- **FAT[0]**: Must contain `$0FFFFF00` plus the BPB media byte in its lower 28 bits — `$0FFFFFF8` for media `$F8`, `$0FFFFFF0` for `$F0`. Upper 4 bits are preserved.
- **FAT[1]**: Must contain end-of-chain marker `$0FFFFFFF` (lower 28 bits), except that bit 27 (clean shutdown) and bit 26 (no disk error) may be 0: a FAT32 driver clears them to record that a volume was not unmounted cleanly or met an I/O error, and that is state, not damage. A repair sets every bit but those two and keeps them and the upper 4 bits as found.
- **The root cluster's FAT cell**: The root directory starts at the cluster the boot sector names (`BPB_RootClus` at offset `$2C`). The FAT32 specification makes that "usually 2 but not required to be 2", so fsck checks the cell of the cluster it names, never FAT[2] as such. If the cell is free (`$00000000`) it is set to EOC. A cell holding the bad-cluster mark, and a root cluster that is not a cluster of the volume, are reported as errors (the structural check before pass 1 counts them) and are not repaired. A cell that links outside the volume is left to pass 2's chain check.

Every FAT sector pass 1 repairs is written to FAT1 and then to FAT2.

**Three kinds of finding, and what each does to the verdict.** Every itemized check has one class, decided by what the Microsoft FAT specification (2005) says of the field:

- **Damage** — a "must" of the specification is broken, or two structures disagree. It is a `[FAIL]` line (or an `ERROR:` line), counted as an error, and the run ends in `STATUS: ERRORS REMAIN`. A failed structural check can never stand beside `STATUS: CLEAN`: the summary counts one as an error if nothing else did, unless pass 1 repaired its cause. The one such cause is a free root-cluster cell: its check fails, pass 1 writes the end-of-chain mark, and the run ends `STATUS: REPAIRED` (fsck) or `STATUS: REPAIRS NEEDED` (audit) with the failed check still shown and no error counted.
- **Unsupported** — legal, but this driver and tool refuse it: one FAT (the specification recommends 2 and accepts 1), FAT mirroring disabled (`BPB_ExtFlags` bit 7), and 1024, 2048 or 4096 bytes per sector. The run refuses the volume before any pass and writes nothing, as for damage, but shows an `[UNSUPPORTED]` line, counts no error (`getUnsupportedCount()` counts it), and ends with `STATUS: UNSUPPORTED`. It is never `ERRORS REMAIN` and never `CLEAN`.
- **Advisory** — legal and differing from the layout this formatter writes, or informational: a `[NOTE]` line, never a `[FAIL]`, no effect on any count or on the verdict. A reserved sector count other than 32, a backup boot sector of 0 (none), a root cluster other than 2, hidden sectors other than 0 or the partition start, a media byte other than `$F8`, an extended boot signature that is absent while `BS_VolID`, `BS_VolLab` and `BS_FilSysType` are all zero, a file system type string other than `FAT32`, a chain longer than its file's size needs (size above 0), and an FSInfo free count of `$FFFFFFFF` belong here.

The `BS_BootSig` rule has both sides: absent while the three fields it announces are zero is advisory; absent while any is set is damage. The full list of checks and their classes is in `SD-FAT32-AUDIT-THEORY.md`.

**Refused before any pass:** a volume whose `BPB_NumFATs` is not 2. With one FAT the data region follows the first FAT, where the passes look for the second, so pass 4 would write the first FAT over the root directory; the run reports `Number of FATs is N; only 2 are supported -- nothing is checked or repaired` and writes nothing. A value of 1 is legal and is *unsupported* (no error counted, `STATUS: UNSUPPORTED`); 0, or more than 2, is damage and counts an error.

**Also refused before any pass, in repair and in audit:** a first MBR partition whose type byte (offset `$1C2`) is neither `$0B` nor `$0C`. The driver's `mount()` finds the volume only through such a partition (`do_mount()` refuses any other type with `E_NOT_FAT32`, a card with no MBR included, since its sector 0 is then a boot record whose byte at that offset is not a FAT32 type), so a volume under another type is not one the driver would mount, and a repair would write it. The run reports `Partition 1 type is $N; only $0B or $0C (FAT32) is checked -- nothing is checked or repaired`, shows `Partition type FAT32 ($0B or $0C)` as a failed structural check, counts an error, and writes nothing. The MBR signature is checked first, as before; the driver's mount does not check it.

**Also refused before any pass, in repair and in audit:** a boot sector the driver's `mount()` would refuse, field for field. The run reports each field that fails (`Bytes per sector is N`, `Sectors per cluster is N; it must be a power of 2`, a reserved sector count of 0, a filesystem version other than 0:0, a nonzero root entry count, 16-bit total sector count or 16-bit FAT size, `BPB_ExtFlags` bit 7 set, a total sector count beyond the partition, fewer data clusters than the 65,525 a FAT32 volume has: `VBR describes N data clusters; a FAT32 volume has at least 65525, below that other systems read it as FAT16`), ends with `nothing is checked or repaired`, and writes nothing. A field the specification forbids is damage: a failed structural check and an error. Bytes per sector of 1024, 2048 or 4096, and `BPB_ExtFlags` bit 7 set, are legal and *unsupported*: an `[UNSUPPORTED]` line, no error, and `STATUS: UNSUPPORTED`. Geometry derived from such a boot sector would name the wrong sectors, so no pass walks it. With `BPB_ExtFlags` bit 7 set FAT mirroring is disabled: one FAT is live and the other is not a copy of it, so a lost-cluster repair judged from FAT1 and written to both could replace the live FAT with a stale one.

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
- One walk reports, counts and repairs: the first window's. Later windows mark the clusters their bitmap covers, and report only the cross-links that bitmap shows, which no earlier window could see; such a cross-link makes the walk incomplete.
- **On a volume of more than one window, nothing is freed until every window has been walked.** The windows are walked twice: the first round reports and repairs and frees nothing; the second marks again, silently, and runs pass 3 in each window, freeing only when the first round left the walk complete. With one window the first round is the only one.

**For each directory entry found** (each check below is report-only — an error, no repair):
- A deleted entry (`$E5`) is skipped.
- A **long-name entry** (`(attr & $3F) == $0F`) is checked against its set: the set begins (on the card) with the entry carrying the `$40` last-entry flag and the set's highest ordinal, each entry after it has the next lower ordinal down to 1, all carry the same `LDIR_Chksum`, and the short entry that follows ordinal 1 must have that checksum (fatgen103's `ChkSum()`). An ordinal of 0 or above 20, a set begun while another is open, an entry out of order, a checksum mismatch, and an orphan — an entry with no open set, or a set that a deleted entry, the end of the directory or a short entry interrupts before ordinal 1 — are errors. An entry whose `LDIR_FstClusLO` is not 0 is an error and makes the walk incomplete.
- A **volume label** is told apart exactly as the driver's mount does: `(attr & (DIRECTORY | VOLUME_ID)) == VOLUME_ID`. It is not followed, so one that names a cluster or a size — a file or directory whose attribute byte gained the label bit — is an error and makes the walk incomplete (its chain is unmarked). An entry with both the directory and the label bit is no entry the specification defines: an error, and the walk is incomplete if it names a cluster or a size.
- `.` and `..` are the driver's exact names (one or two dots, then spaces to the end of `DIR_Name`; a file named `..BAK` is a file). In a subdirectory's first two slots they are checked and never repaired: entry 0 must be `.` naming the directory's own first cluster, entry 1 must be `..` naming its parent's first cluster (0 when the parent is the root). Anywhere else a dot entry is an error.
- A short entry's name may hold no character below a space (a first byte of `$05`, standing for `$E5`, aside), none of `" * + , . / : ; < = > ? [ \ ] |`, and may not begin with a space; a character outside that is an error. Reserved attribute bits (`$40`, `$80`) set are an error. A directory entry with a size other than 0 is an error.
- For subdirectories: the chain is validated, then the subdirectory is entered only when its first sector begins with `.` and `..` directory entries; one that does not is not a directory, whatever its attribute says, and is an error (`Directory NAME does not begin with '.' and '..' entries -- it is not entered`). A first cluster of 0 (`Directory NAME has no first cluster`), one outside the volume (`Bad dir start cluster N`), one on the walk's current path, and one another chain already holds are errors, and the subdirectory is not entered.
- For files: validate their cluster chain, checking length against file size. A file with a size and no first cluster, and one whose first cluster is outside the volume, are errors.

**The scan reads as a directory's entries only the clusters its own validated chain owns.** The chain's validation returns how many clusters it accepted before a break, a cross-link or the directory size limit stopped it, and the scan reads exactly those. A cluster past that point belongs to another chain or to nothing known, and reading it as entries would judge — and rewrite — another file's data.

**Chain validation** (`fsckValidateChain`):
- Follows the chain from start cluster, reading FAT entries
- Marks each cluster in the bitmap via `setBit()` (only if within the current window)
- A cluster already in the bitmap is a **cross-link**: reported, and the walk of this chain stops there. A directory's walk then owns only the clusters before it, and the walk is incomplete.
- A **directory's** chain is never cut: a next link that is free or reserved (`directory NAME's chain breaks at cluster N`), past the volume, or a bad cluster is an error, the cell is left as it is, and the walk is incomplete.
- A **file's** chain whose next link is reserved, or free (a cluster after the first), or past the volume, is ended at that cluster with an end-of-chain mark. A file chain that reaches a cluster holding the bad-cluster mark (`$0FFFFFF7`) is ended at the cluster before it; the bad cluster's own cell is not written, so it stays marked bad and is never freed or handed out. When the chain's first cluster is the bad one, the error is reported and nothing is rewritten. Each such repair is written to both FATs at once and counted only once it read back as written.
- An entry whose **own first cell is free** (`NAME starts at cluster N, whose FAT cell is free -- nothing is written`) is an error, file or directory; nothing is written, and the walk is incomplete.
- A FAT sector that could not be read is never repaired from: the chain is reported as one that cannot be judged, and the walk is incomplete.
- Bounds: a directory's chain may hold at most the clusters 65,536 entries fill (the driver's `maxDirClusters()` rule: 512 clusters of 8 sectors, 32 of 128); a longer one is an error (a cycle the bitmap cannot see across windows), and the walk is incomplete. A file's chain may hold at most the volume's cluster count.
- For files, the chain is judged against the size, with the expected length `ceil(size / cluster bytes)`, when the walk counted no error of its own:
  - a chain shorter than that is **damage** (`Chain of NAME is N clusters but its size needs M (chain too short)`): an error, not repaired, because making the two agree means cutting the size or inventing clusters
  - a size of 0 with a first cluster is **damage** (`File NAME has size 0 but first cluster N`): an error, not repaired, and the chain stays referenced so pass 3 does not free it. A file with no data has first cluster 0
  - a chain longer than that, with a size above 0, is legal (a chain may be longer than the size needs) and is only a `[NOTE]`, counted as neither error nor warning

**Directory scanning** (`fsckScanDir`):
- Reads the clusters the directory's chain owns, 16 entries per sector (32 bytes each)
- Maximum recursion depth of 16 (`MAX_DIR_DEPTH`). A tree nested deeper is legal: the directories below are not checked, the run says so (`WARNING: Max dir depth exceeded`), frees nothing, and ends `STATUS: INCOMPLETE`
- After returning from subdirectory recursion, re-reads the parent sector (since the buffer was overwritten)

**Entries stranded past an end-of-directory marker.** A `$00` first byte ends every healthy directory and is never damage on its own. The rest of the directory's owned clusters is examined past it:
- nothing but free slots: the directory ends there;
- **plausible** entries and nothing else — a long-name entry with an ordinal of 1 to 20 and `LDIR_FstClusLO` 0, or a short entry with reserved attribute bits 0, not both the directory and label bit, a name of upper-case short-name characters, and a first cluster of 0 or a cluster of the volume: the entries are stranded, an error, and the marker is rewritten as `$E5` so every conforming scan reaches them;
- bytes that are not entries, alone: a warning, left as they are, and the walk is incomplete;
- plausible entries beside bytes that are not: an error, not rewritten, and the walk is incomplete.

A marker in a sector's last slot has nothing after it in that sector, and the next sector is examined from its first slot.

### What Makes a Walk Incomplete

Any of these leaves part of the tree unread, and pass 3 then frees nothing: the root not a cluster of the volume; a directory or FAT sector that cannot be read; a directory chain that breaks, leaves the volume, reaches a bad cluster, runs into another chain, or exceeds a directory's size; an entry whose own first cell is free; a file with a size and no first cluster; a file or directory whose first cluster is outside the volume; a subdirectory with no first cluster, on the current path, already held by another chain, or without `.` and `..`; a volume label, an invalid entry, a misplaced dot entry or a long-name entry that names a cluster or a size; bytes past an end-of-directory marker that are not entries; a cross-link only a later bitmap window can see; nesting past `MAX_DIR_DEPTH`; and a stop the caller asked for.

### Pass 3: Lost Cluster Recovery (Per Window)

Identifies "lost" clusters -- those marked as allocated in the FAT but not referenced by any file or directory in the bitmap. Pass 3 runs per window, called from within Pass 2's windowed loop after the directory tree walk for each window completes (in the last round, on a volume of more than one window). It scans only the current window's range (from `windowStart` to `windowEnd-1`), not the entire cluster space.

**Process:**
- Iterates through clusters in the current window range (`windowStart` to `windowEnd-1`)
- For each cluster NOT in the bitmap, reads its FAT entry
- If the FAT entry is not free (`$00000000`) and not bad (`$0FFFFFF7`), the cluster is unreferenced
- After a complete walk, frees unreferenced clusters by writing `$00000000` to their FAT entry; after an incomplete one, counts them as held and frees none
- A FAT sector it cannot read leaves its cells unknown: they are skipped, the walk becomes incomplete, and the run does not say `No lost clusters`
- Flushes the FAT cache after processing the window's clusters; the freed clusters are counted once their FAT sector reached both FATs. Clusters freed in a sector whose FAT2 write failed are held with that sector: pass 2 says `FAT1 repaired; FAT2 retried later: N lost clusters` for them, and they are counted as repairs when a later flush or pass 4 gives FAT2 the sector.

### Pass 4: FAT Sync & Free Count

Confirms FAT1 and FAT2 agree after this run's writes and that the FSInfo fields are right.

**FAT synchronization:**
- When the comparison before pass 1 found the FATs different, nothing was written, and nothing is synced here.
- When it found them equal and this run wrote no FAT sector, that comparison stands, with its free count.
- When this run wrote FAT sectors, both FATs are read again. FAT1 holds what the run wrote and read back, so a FAT2 sector that differs is one whose write did not land, and it is written from FAT1 — but only a sector the run held as owed: one whose FAT1 write landed and whose FAT2 write failed. A held sector whose FAT2 now reads equal to FAT1 needs no write. Either way its one counted error is taken back (`FAT sector N: FAT2 written, its error is cleared`, or `FAT sector N: FAT2 holds it, its error is cleared` when nothing was written) and the repairs made in it are counted, one per repair line printed as made. A differing sector the run did not hold (its FAT1 write failed, so what FAT1 holds is not known to be the good copy) is never written from FAT1: it stays an error and is counted in `FAT2 not synced from FAT1 in N sectors (FAT1 not proven, or not held)`. The same line and the same standing error cover a FAT1-landed sector the 32-place table could not hold. A held sector whose sync write is refused stays the one error it was.

**Free count and hint** (fatgen103, the `FSI_Free_Count` and `FSI_Nxt_Free` rows):
- The free count is FAT1's free cells for clusters 2 to total + 1.
- A stored count of `$FFFFFFFF` means "not known", which a driver writes by design: a `[NOTE]` in the audit; fsck writes the count it measured, and counts no repair.
- A stored count above the volume's clusters, or one other than the count measured, is a repair.
- A next-free hint that is neither `$FFFFFFFF` nor a cluster of the volume (2 to total + 1) is a repair, written as `$FFFFFFFF`, as the driver writes it.
- Only the sector `BPB_FSInfo` names is updated, and only when pass 1 found an FSInfo there.
- A FAT scan that could not read every sector judges and writes nothing: the free count is unmeasured.

**Mirroring disabled:** with `BPB_ExtFlags` bit 7 set only one FAT is live and the other is not a copy, so copying FAT1 over FAT2 could replace the live FAT with a stale one. Such a volume is refused before pass 1 (see above), so pass 4 never meets it. The driver's `mount()` refuses the same volume.

## Key Data Structures

### Cluster Bitmap

```
LONG bitmapData[65536]    ' 256KB = 65536 LONGs
```

Each bit represents one cluster. A set bit means the cluster is referenced by a file or directory found during pass 2.

- **Window size**: MAX_BITMAP_CLUSTERS = 65536 * 32 = 2,097,152 clusters per window
- **Coverage**: Cards of any size, via windowed bitmap scanning
- **Windowed processing**: For cards exceeding 2M clusters, the cluster space is divided into windows. Variables `windowStart`, `windowEnd`, `currentWindow`, and `windowCount` track the current window. Each window clears and re-populates the bitmap. The directory tree is re-walked for each window.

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

**Reading**: `readFAT(cluster)` computes `sector = fat1Start + (cluster >> 7)` and `offset = (cluster & $7F) * 4`. If the required sector is already cached, returns immediately. A sector that cannot be read is replaced by zeros and flagged, and nothing is repaired from it.

**Writing**: `writeFAT(cluster, value)` loads the sector if needed, then modifies the entry. The upper 4 reserved bits of existing FAT entries are always preserved: `(value & $0FFFFFFF) | (existing & $F0000000)`.

**Flushing**: `flushFAT()` writes the dirty sector to FAT1, and to FAT2 (`fat2sector = fatBufSector - fat1Start + fat2Start`) only once the FAT1 write read back equal. A sector whose write failed stays dirty and is tried again at the next flush; when the cache must hold another sector, its changes are given up, and what the card now holds in those cells is not known (a write that failed may have landed in part; a FAT1 write that landed beside a FAT2 write that did not is reported as `FAT sector N: FAT1 landed, FAT2 did not`, the repair line says `FAT1 repaired; FAT2 retried later`, and the sector is held as one error until a later write lands both FATs or pass 4 makes FAT2 equal to FAT1, when the error is taken back and the repairs held with the sector are counted; such a held sector is not given up when the cache moves on: the run says `FAT sector N is held: FAT2 is retried by pass 4`, and the repairs made in it and the clusters freed in it, one each, stay with the sector and are counted when it clears. Only a sector whose FAT1 write failed is given up (`The repairs held for FAT sector N are given up`), and its repairs are not counted even if a later write lands it, which leaves the error standing: a conservative undercount). Pass 2 does not say there are no lost clusters while freed clusters wait unconfirmed: it says `N freed clusters not yet confirmed written`, and a later flush that lands them counts them.

### Simulated FAT Changes (audit)

In a run that writes nothing — the audit, or fsck that withheld its repairs — the FAT cell changes a repair would make are held in a small table (64 cells), and `readFAT()` returns them, so the later passes see what fsck would have written: pass 1's root cell and pass 2's chain ends. Pass 3's freed clusters are counted, and pass 4 adds them, and the table's own changes, to the free count it predicts. So the audit's `Repairs needed` is fsck's `Repairs`. Past 64 cells the run says that its prediction from there is partial.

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

Tested on PNY 16GB card (1,948,045 clusters, 16 sectors/cluster, 15,234 sectors/FAT), before the FAT comparison moved ahead of pass 1:

| Pass | Duration | Notes |
|------|----------|-------|
| Pass 1 | < 1 second | Reads/writes a few sectors |
| Pass 2 | < 1 second | Empty card with 1 directory |
| Pass 3 | ~26 seconds | Scans all 1.9M cluster FAT entries |
| Pass 4 | ~37 seconds | Reads all 15,234 FAT sectors twice (FAT1 + FAT2) |
| **Total** | **~63 seconds** | Dominated by FAT sector I/O |

Both FATs are now read in pass 1 instead, and pass 4 reads them again only when the run wrote a FAT sector; so a run that repairs nothing in the FATs takes about as long as before, and one that does reads both FATs twice. Every repaired sector is also read back. Pass 3 and 4 timing scales linearly with the number of FAT sectors (i.e., card capacity).

## Status Reporting

Every run ends with its completion marker — `=== FSCK COMPLETE ===` (or `=== AUDIT COMPLETE ===` for the audit) — the counts, and one status line. That holds for a card that cannot be initialised, a boot record that cannot be read or is refused, and a run the caller stopped.

| Status | Condition |
|--------|-----------|
| `STATUS: CLEAN` | No errors, nothing repaired or needing repair, and the whole tree walked |
| `STATUS: REPAIRED` | (fsck) No error remains, the whole tree walked, and every repair found was made |
| `STATUS: REPAIRS NEEDED` | (audit) No error, the whole tree walked, and the repairs listed are needed |
| `STATUS: ERRORS REMAIN` | At least one error stands: damage fsck does not repair, a repair whose write failed, a run that withheld its repairs, a card that could not be initialised, boot records that could not be read or are damaged |
| `STATUS: UNSUPPORTED` | A legal volume this driver does not mount (one FAT, FAT mirroring disabled, other than 512 bytes per sector); nothing checked or changed |
| `STATUS: INCOMPLETE` | No error, but part of the tree was not checked — a tree nested past 16 levels, bytes past an end-of-directory marker that are not entries, a stop the caller asked for — so nothing was freed as lost. A warning says why |

**A clean run can still have written the card.** A fully walked fsck run with no error standing sets FAT[1]'s clean-shutdown and no-disk-error bits in both FATs, so the next mount finds the volume marked clean, and it fills an FSInfo free count of `$FFFFFFFF` (not known) with the count it measured. Neither is counted as a repair, so such a run can end `Repairs: 0` and `STATUS: CLEAN` over a card it wrote; the audit, which never writes, reports both as lines and `[NOTE]`s and counts nothing either. A run that stops, or leaves an error standing, or leaves part of the tree unchecked, does not set the two bits.

A run that overran its cog's stack reports it as an error before the status line, which is then `ERRORS REMAIN`. A failed structural check that nothing else counted is counted as an error by the summary, unless pass 1 repaired its cause (a free root-cluster cell).

## Stopping a Run

`progress()` counts the sectors the run has read or written. A caller that sees neither it nor the output move for a long time calls `requestStop()`: the run stops at its next safe point — between two sectors, and between 128 cluster hops of a chain walk (never inside a chain repair), and never between the FAT1 and FAT2 writes of one FAT sector — frees and writes nothing more, and ends with its marker and `STATUS: INCOMPLETE` (or `ERRORS REMAIN`). `stop()` asks the same and waits; a run that has not stopped after two seconds is halted, and a FAT sector pair being written is waited for, for at most 100 seconds, after which the cog is halted anyway. One pair is two writes and two read-backs, and a write that re-sends can take longer than the driver's own bound on each wait of a card call, so a pair still in flight at that point is cut: FAT1 and FAT2 can then differ, and the next run's FAT compare reports it and refuses to repair over it. A second `startFsck()` or `startAudit()` while a run is under way is refused. The utility stops the driver worker only when its own `initCardOnly()` started it: a refused init leaves a caller's running session alone, and a halt during the init stops the worker the init started. `SD_FAT32_fsck` and `SD_FAT32_audit` ask a run to stop after 120 seconds without progress (`NO_PROGRESS_MS`), which is far longer than the driver's own bound on each wait of a card call and the up to about 13 s of a card initialisation. A run that does not stop within five more seconds is halted; the wrapper prints its closing lines itself (`STATUS: ERRORS REMAIN`) and tells you to run `SD_FAT32_audit` again, since an fsck run halted this way may have written some sectors. The halted fsck line reads `Repairs: N (verified)`, the repairs that read back as written, because whether the run was writing or had withheld its repairs is not known from outside.

After a stop, pass 3 says `[--] Lost clusters not checked` instead of `[OK] No lost clusters`, and so does a pass 3 that met a FAT sector it could not read (which leaves the walk incomplete, as every unreadable FAT sector does). Pass 4 says `FAT scan stopped` for a scan a stop ended, and `ABORTED on an unreadable sector` only for a sector it could not read.

## What Is Not Checked

Duplicate short names in one directory; lower-case letters in a short name (they make an entry past an end-of-directory marker implausible, and are not otherwise reported); the MBR's CHS fields; the FSInfo copy beside the backup boot record; the backup boot record's second and third sectors; and anything only a mount would show.

## Critical Design Lesson

The root directory cluster chain MUST be added to the bitmap BEFORE scanning directory entries. Without this, pass 3 will identify the root directory cluster(s) as "unreferenced" and free them, corrupting the filesystem. `fsckPass2()` validates the root's chain (`fsckValidateChain(rootCluster, 0, true)`) before it scans the root (`fsckScanDir()`).
