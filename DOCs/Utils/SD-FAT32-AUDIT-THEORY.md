# FAT32 Audit — Theory of Operations

*SD_FAT32_audit.spin2 · isp_fsck_utility.spin2*

## Overview

The audit utility is the **read-only mode of the fsck engine**. It runs the same four-pass scan as `SD_FAT32_fsck.spin2` — itemized boot-sector checks, structural integrity, directory and chain validation with lost-cluster detection, and FAT sync with free count — and reports every problem the repair run would fix, but writes nothing to the card. Use it to verify filesystem integrity after testing, before deployment, or to diagnose a card that will not mount.

`SD_FAT32_audit.spin2` is a thin wrapper. It calls `startAudit()` on `isp_fsck_utility`, pumps the utility's output strings to `debug()` until the utility cog reports it is done, stops the utility, waits 500 ms so the last line (`STATUS:`) is not cut off by the headless terminal's shutdown, and then emits `END_SESSION`. A run that shows no output line and reads no sector for 120 seconds (`NO_PROGRESS_MS`, longer than the driver's own bounds: about 45 s for one stalled card call, and up to about 13 s for a card initialisation, before that) is asked to stop (`requestStop()`), and its closing lines are still shown; one that does not stop within 5 more seconds is halted, and the wrapper prints `=== AUDIT COMPLETE ===` and `STATUS: ERRORS REMAIN` itself, before it calls `stop()`, and tells you to run the audit again. The audit writes nothing, so a halted run leaves the card as it was. All of the checking lives in `isp_fsck_utility.spin2`, which serves both modes.

This document covers what is specific to audit mode. **The mechanics of the passes — the cluster bitmap, windowing, chain validation, the FAT cache, geometry extraction and timing — are described once, in [SD-FAT32-FSCK-THEORY.md](SD-FAT32-FSCK-THEORY.md), and are not repeated here.**

## Design Philosophy

The audit is read-only by construction, not by convention. `startAudit()` selects `MODE_AUDIT`, which sets a `dryRun` flag, and every sector write in the engine goes through one routine, `doRepairWrite()`. In dry-run mode that routine returns "written" without touching the card, and the FAT writes (`writeFatPair()`) return before reaching it.

**The audit predicts the fsck run.** A FAT cell change a repair would make is held in a small table of simulated cells (64) instead of the FAT cache, and every FAT read of the later passes consults it, so they see what fsck would have written: pass 1's root cell, and pass 2's chain ends. Pass 3's freed clusters are counted, and pass 4 adds them, and the table's own changes, to the free count it predicts. A run whose simulated changes exceed the table says, in a `[NOTE]`, that what it predicts past that point is partial. The FAT cache itself is never altered by a simulated repair, so no later read loses one when the cache is refilled.

A second single choke point, `repairTag()`, keeps the wording honest. Each finding names the *problem*, and the tag in front of it is `repaired` in fsck mode and `needs repair` in audit mode, so the same finding reads `needs repair: 2 lost clusters` under audit and `repaired: 2 lost clusters` under fsck. A new repair site that formats its line with `repairTag()` gets the correct voice for free.

The utility never calls `mount()`. It uses `initCardOnly()` and `readSectorRaw()`, bypassing the filesystem layer entirely, so it can examine a card whose filesystem is too damaged to mount. A consequence is that the audit says nothing about whether the driver's `mount()` would succeed.

The utility runs in a temporary cog and owns the SPI pins while it runs, so a caller must `sd.stop()` the driver before `startAudit()` and re-mount after `stop()` on the utility. The utility stops the driver's worker at its end only when its own `initCardOnly()` started it; an init refused because a caller's session still runs (a volume mounted, a worker on other pins) leaves that session as it was. `SD_demo_shell`'s `audit` command unmounts a mounted volume first, and that unmount writes what the session left to write (open files' data and entries, FSInfo, FAT[1]'s state bits); the audit then reads the volume as the unmount left it.

## Run Sequence

For a card the utility can initialize, the run is:

```
=== FAT32 Filesystem Audit ===
Read-only -- nothing on this card is changed.
Card: <sectors> sectors (<MB> MB)

readGeometry()      MBR -> partition start, VBR -> geometry
checkCardCapacity() the volume fits the card
auditMBR()          5 itemized MBR checks
auditVBR()          up to 17 itemized VBR checks
Pass 1              FAT1 against FAT2, then structural integrity
Pass 2 (+ pass 3)   directory walk, chain validation, lost clusters (per bitmap window)
Pass 4              FAT1/FAT2 after writes, free count and next-free hint
summary             closing banner, totals and the status line
```

Every run ends with the summary, its banner and a status line, whatever stopped it. `initCardOnly()` failing is reported as `FATAL: Cannot initialize card` together with the returned status code, counted as an error, and followed by the summary. If the MBR or VBR cannot be read, carries a bad signature, has a zero partition start, has a zero in a critical BPB field, declares other than one or two FATs, declares a sectors-per-FAT larger than any FAT32 table can have, or leaves no data region, `readGeometry()` reports an `ERROR:` line, the run prints `FATAL: the boot records could not be read, or describe no volume this tool checks`, runs no pass, and ends with the summary and `STATUS: ERRORS REMAIN`: nothing after the geometry can be located without it. A legal volume the driver does not support gets no `FATAL` line: it ends with the summary and `STATUS: UNSUPPORTED`. A boot sector that describes more clusters than its FAT has cells for does not stop the run: `readGeometry()` reports it as an `ERROR:`, counts it, and measures the volume at the FAT's capacity so no pass reads past the table. A volume that does not fit the card (partition start plus total sectors past the card's sector count), or a card whose size could not be read, is an error too, and fsck then writes nothing.

### Itemized MBR and VBR checks

These up to 22 checks (5 MBR, up to 17 VBR) run in both modes. They are checks, not repairs: the MBR and VBR are never rewritten. Each prints `[PASS]` or `[FAIL]` with the test name, and the run summary carries the pass and fail totals.

**MBR (sector 0) — 5 checks:**

| Test | Expected Value |
|------|----------------|
| Boot signature | `$AA55` at offset `$1FE` |
| Partition 1 boot flag | `$00` or `$80` at offset `$1BE` |
| Partition type | `$0B` or `$0C` at offset `$1C2` |
| Partition start | > 0 at offset `$1C6` |
| Partition size | > 0 at offset `$1CA` |

**VBR (partition start sector) — the itemized checks, each with one class:**

D = damage (a `[FAIL]`, counted as an error), U = legal but unsupported (`[UNSUPPORTED]`, no error, `STATUS: UNSUPPORTED`), A = advisory (a `[NOTE]` or a reported value, never a `[FAIL]`, no effect on the verdict). The specification lines are those of the Microsoft FAT Specification (2005), by field row.

| Test | Expected value | Class and deciding rule |
|------|----------------|-------------------------|
| Jump instruction | `$EB` or `$E9` at offset 0 | D: BS_jmpBoot has two allowed forms |
| Boot signature | `$AA55` at offset `$1FE` | D: Signature_word is `$55`,`$AA` |
| Bytes/sector | 512 | U for 1024, 2048, 4096 (BPB_BytsPerSec allows exactly those four); D for any other value |
| Sectors/cluster | Power of 2, 1-128 | D: BPB_SecPerClus "must be a power of 2 that is greater than 0" |
| Reserved sectors | > 0; the count is reported | D for 0 ("must not be 0"); any other count is A, reported only, because BPB_RsvdSecCnt is how a formatter aligns the data area |
| Number of FATs | 2 | U for 1 ("2 is recommended although 1 is acceptable"); D for 0 or more than 2 |
| Root entry count | 0 (FAT32) | D: "must be set to 0" |
| Total sectors 16-bit | 0 (FAT32) | D: "must be 0" |
| Media type | `$F0` or `$F8` to `$FF` | D: BPB_Media's legal values; a legal value other than `$F8` also prints an A note |
| FAT size 16-bit | 0 (FAT32) | D: "must be 0" |
| Hidden sectors | any | A: BPB_HiddSec is the partitioning scheme's; a value other than 0 and the partition start is a `[NOTE]`, and it is never used to align the data area |
| Total sectors 32-bit | > 0, and not beyond the partition | D |
| Data clusters | at least 65,525 ("there is no such thing as a FAT32 volume that has less than 65,525 clusters") | D |
| Sectors/FAT | > 0 | D |
| Root cluster | A cluster of the volume (2 to total clusters + 1) whose FAT1 cell holds a link or an end-of-chain mark | D (a root outside the volume or marked bad is an error; a free cell is a pass 1 repair); a root cluster other than 2 is A, a `[NOTE]`: "usually 2 but not required to be 2" |
| FSInfo sector | Inside the reserved area (the number is reported) | D outside it; the number is A |
| Backup boot sector | Inside the reserved area, or 0 for none (the number is reported) | D outside it; 0 (none) is legal and A, pass 1 says there is nothing to compare |
| FAT mirroring flags | reported | U when BPB_ExtFlags bit 7 is set |
| Extended boot signature | `$29` | `$29`: pass. Not `$29` while BS_VolID, BS_VolLab and BS_FilSysType are all zero: A, a `[NOTE]` ("set to 0x29 if either of the following two fields are non-zero"). Not `$29` while any of the three is set: D |
| FS type string | `FAT32` plus three spaces | A: "informational only and does not determine the FAT type"; another string is a `[NOTE]` |
| Version (BPB_FSVer) | 0:0 | D (checked before the list, with the other refusals) |
| OEM name | any | A by definition ("any desired value"); not checked |

The reserved sector count, the FSInfo sector, the backup boot sector and the media byte are the boot sector's to choose: the FAT specification calls 32, 1 and 6 "usual" and allows media bytes `$F0` and `$F8` to `$FF`. They are reported, and only a value outside what the specification allows is a `[FAIL]`. A volume with a second FAT missing is not audited at all: `Number of FATs is N; only 2 are supported -- nothing is checked or repaired` ends the run before any pass (the engine takes the second FAT to be where, on such a volume, the data region is). With one FAT (legal) the run is `STATUS: UNSUPPORTED` and counts no error; with 0 or more than 2 it counts an error.

A first partition whose type byte is neither `$0B` nor `$0C` is refused first, the way the driver's `mount()` refuses it (`do_mount()` finds the volume only through such a partition): the audit prints `ERROR: Partition 1 type is $N; only $0B or $0C (FAT32) is checked -- nothing is checked or repaired`, shows `Partition type FAT32 ($0B or $0C)` as a `[FAIL]` structural check, counts an error, and runs no pass. `SD_FAT32_fsck` refuses the same volume and writes nothing.

A boot sector the driver's `mount()` would refuse is not audited further. Before the checks above, the audit applies the mount's own rules to the fields that say what kind of volume this is: bytes per sector other than 512, sectors per cluster 0 or not a power of 2, a reserved sector count of 0, a filesystem version other than 0:0, a nonzero root entry count, 16-bit total sector count or 16-bit FAT size, `BPB_ExtFlags` bit 7 set (FAT mirroring disabled), a total sector count beyond the MBR partition, and fewer data clusters than the 65,525 a FAT32 volume has (the cluster count alone decides the type, so other systems read such a volume as FAT16; damage, a `[FAIL]` structural check). The run ends with `nothing is checked or repaired` before any pass: the geometry derived from such a boot sector would name the wrong sectors, and no pass walks it. The same refusal applies to `SD_FAT32_fsck`, which writes nothing either. A value the specification forbids is damage: a `[FAIL]` structural check with an `ERROR:` line naming the value, counted as an error. A value the specification allows, which the driver does not support (1024, 2048 or 4096 bytes per sector, and mirroring disabled), is printed as `[UNSUPPORTED]`, counts no error, and ends the run with `STATUS: UNSUPPORTED`; `getUnsupportedCount()` reports how many.

The root cluster is not one of them. The FAT32 specification makes the boot sector's root-cluster field "usually 2 but not required to be 2", and a utility that moves the root off a bad cluster 2 names another cluster, so the check is the one the driver applies at mount: the field names a cluster of this volume and that cluster's FAT cell is in use. A root cluster outside the volume, or a root cell holding the bad-cluster mark, is also counted as an error, because neither can be repaired. A root cell that reads free is a pass 1 repair, and a root cell that links outside the volume is judged by pass 2's chain check.

### Passes 1 to 4 in audit mode

The passes are the ones in [SD-FAT32-FSCK-THEORY.md](SD-FAT32-FSCK-THEORY.md). In audit mode each repair site detects, prints the finding with the `needs repair` tag, and counts it, but the write is suppressed:

| Pass | Finding reported as `needs repair` |
|------|-------------------------------------|
| 1 | Backup VBR (the sector `BPB_BkBootSec` names; none when it is 0) differs from the primary in a field other than the geometry and FAT fields, or is absent (all zero, or no boot signature), and the primary passed every check |
| 1 | FSInfo (the sector `BPB_FSInfo` names, when at least one signature is right or the sector is all zero) lead, structure or trailing signature wrong |
| 1 | FAT[0] is not `$0FFFFF00` plus the BPB media byte; FAT[1] has a bit other than its clean-shutdown and no-disk-error bits clear (those two bits are volume state, not damage); the root cluster's FAT cell (the cluster the boot sector names, usually 2) is marked free |
| 2 | A file's chain with a reserved next reference, a free one after its first cluster, or one that leaves the volume |
| 2 | A file's chain that reaches a cluster marked bad: the chain would be ended at the cluster before it (also an error; the bad cluster stays marked bad) |
| 2 | An end-of-directory marker with plausible entries, and nothing else, stranded beyond it (also an error) |
| 2/3 | Lost clusters: allocated in the FAT, referenced by no directory entry, after a walk that read the whole tree |
| 4 | FAT2 sectors that differ from FAT1 after the run's own FAT writes (fsck only: the audit writes no FAT) |
| 4 | FSInfo free count that differs from the count taken from FAT1 (and the simulated repairs), or is above the volume's clusters; a next-free hint that names no cluster of the volume |

When `BPB_ExtFlags` bit 7 is set the FAT is not mirrored: one FAT is live and the other is not a copy. The specification allows it, so the audit refuses the volume before pass 1 (see above) as unsupported, not as damaged: `BPB_ExtFlags $N -- FAT mirroring is disabled, which is legal; only a mirrored volume is checked`, with `[UNSUPPORTED]` and `STATUS: UNSUPPORTED`, and no error counted; no pass compares the FATs or reads the free count.

FAT[0] is compared against the card's *actual* media byte from the BPB rather than a fixed `$F8`, because a volume formatted with media byte `$F0` carries `$0FFFFFF0` in FAT[0] legitimately.

Other findings are errors or warnings, because neither engine repairs them: FAT1 and FAT2 that differ before anything is written (the differing sectors are named, and fsck then writes nothing), cross-linked clusters, a directory chain that breaks, leaves the volume or reaches a bad cluster (a directory chain is never cut), an entry whose own first cell is free, a bad directory start cluster, a directory entry other than `..` with no first cluster, a subdirectory that does not begin with `.` and `..`, a subdirectory whose `.` does not name its own first cluster or whose `..` does not name its parent's first cluster (0 when the parent is the root), a file with a size but no cluster, a file of size 0 with a first cluster, a chain too short for its file's size, a chain longer than a directory or the volume can hold, a volume label (or an entry with both the directory and label bits, or a misplaced `.` or `..`) that names a cluster or a size, a short name with a character a short name may not hold, reserved attribute bits set, a directory entry with a size, long-name entries out of order, with a wrong checksum, orphaned, or naming a cluster, entries past an end-of-directory marker beside bytes that are not entries, an FSInfo sector that holds no FSInfo, and a volume that does not fit the card. Warnings: bytes past an end-of-directory marker that are not entries, and a directory nested deeper than 16 levels. A chain longer than its file's size needs, with a size above 0, is legal (a chain may be longer than the size needs) and is a `[NOTE]`, neither an error nor a warning; so is an FSInfo free count of `$FFFFFFFF` (not known), which fsck fills in. Fragmented files are counted and reported but are not a finding. The stranded-entry finding counts as both an error and a repair, so a run that reports it ends `ERRORS REMAIN`.

Many of these leave part of the tree unread, and then no lost cluster is freed, in either mode; the clusters that look lost are a warning. The full list is *What Makes a Walk Incomplete* in [SD-FAT32-FSCK-THEORY.md](SD-FAT32-FSCK-THEORY.md).

**Not checked:** duplicate short names in one directory, lower-case letters in a short name (they make an entry past an end-of-directory marker implausible, and are not otherwise reported), the MBR's CHS fields, the FSInfo copy beside the backup boot record, and the backup boot record's second and third sectors.

### Unreadable sectors

An unreadable sector is never certified clean. `readOrFail()` reports `ERROR: Could not read sector N -- contents unknown` and counts an error, and the caller skips whatever it was about to conclude from that sector. A FAT sector that cannot be read leaves the comparison of FAT1 and FAT2 unfinished, so fsck writes nothing; pass 4 withholds its sync verdict and does not report a free count, so the run cannot end `CLEAN`. A FAT sector that could not be read is substituted with zeroes for walking purposes and flagged, so no chain is judged from the substitute.

## Verdict and Summary

The run closes with a banner and a summary. From a run on a 64 GB card, 2026-11-10, whose FSInfo free count was one cluster high:

```
=== AUDIT COMPLETE ===
Errors: 0  Repairs needed: 1
Warnings: 0
Structural checks: 22 pass, 0 fail
Directories: 1  Files: 2
Nothing was repaired -- run SD_FAT32_fsck to fix what is listed above.
STATUS: REPAIRS NEEDED
```

A `Fragmented files:` line follows `Directories:` when any file is fragmented.

followed by one of five statuses, computed from the error count, the repair count and whether the walk read the whole tree:

| Status | Condition |
|--------|-----------|
| `STATUS: CLEAN` | No errors, no repairs needed, and the whole tree walked |
| `STATUS: REPAIRS NEEDED` | No errors and the whole tree walked, but at least one repair would be made. The text says nothing was repaired and points to `SD_FAT32_fsck` |
| `STATUS: ERRORS REMAIN` | At least one error |
| `STATUS: UNSUPPORTED` | The volume is legal but has a feature this driver does not support (one FAT, FAT mirroring disabled, other than 512 bytes per sector). Nothing was checked or changed; no error is counted |
| `STATUS: INCOMPLETE` | No error, but part of the tree was not checked (a tree nested past 16 levels, bytes past an end-of-directory marker that are not entries, a stop the caller asked for), so nothing would be freed as lost. A warning says why |

Every run prints the banner and the summary before its status line: a card that could not be initialised, a boot record that cannot be read or accepted (the MBR or the VBR could not be read, or a boot signature is wrong; the error is counted, nothing is checked, and the status is `ERRORS REMAIN`) and a refused volume included. The stack guard of the utility's cog is checked first: a run that overran its stack counts that as an error, and the status follows from it.

`Repairs needed` counts what fsck would repair; in fsck mode the same line reads `Repairs`, and counts only repairs whose write read back as written. A repair run that withheld its repairs and wrote nothing still reads `Repairs needed`, as the audit does, and a tool that reads the line accepts both forms. The `Structural checks` tally of the itemized MBR and VBR checks is reported on its own line. Every failed damage check counts its own error, and the summary counts one more if a check failed, no error was counted and pass 1 did not repair its cause. So a failed structural check never ends in `CLEAN`, and ends in `REPAIRS NEEDED` or `REPAIRED` only when it failed on a root cluster whose FAT cell is free, the one cause pass 1 repairs. That run shows the failed check in its `Structural checks` line (`1 fail`) and counts the root cell as a repair (needed, in the audit), but no error. Every other failed check ends the run `ERRORS REMAIN`. A `[NOTE]` is in no count.

## Which Inconsistencies Are Benign

A card formatted by Linux `mkfs.fat`, or shipped from the factory, routinely differs from
this driver's own formatter in three ways. All three are common on real media and every
mainstream OS mounts such volumes, so the audit does not treat a card as defective because
of them.

| Finding | Meaning | Risk in normal use | Risk in recovery |
|---|---|---|---|
| **Partition type `$0B` instead of `$0C`** | Both are FAT32; `$0B` is the CHS-addressing code and `$0C` the LBA one. The on-disk format is identical | None. The driver locates the volume from the partition's LBA start field, not from the type byte; `mount()` and the audit accept `$0B` and `$0C` and refuse any other type | None |
| **Backup FSInfo differs from the primary** | FSInfo holds only the free-cluster count and a next-free hint, both recalculable from the FAT. The specification keeps only the copy `BPB_FSInfo` names up to date, so the copy beside the backup boot record goes stale by design | None. Nothing reads the backup in normal operation, and neither the audit nor fsck compares or writes it | Negligible: a stale backup would give stale hints, and recovery rescans the FAT anyway |
| **Backup VBR differs from the primary** | The backup boot sector (the sector `BPB_BkBootSec` names, usually 6) is a complete copy of the BPB | None. Nothing reads the backup in normal operation | **Low but real.** If the primary boot sector became unreadable, the BPB geometry (sectors per cluster, FAT size, root cluster) cannot be recalculated from other on-disk data, so a stale backup would mislead recovery |

The audit's checks follow that ranking. It **accepts** `$0B` or `$0C`. It does not check
the MBR's CHS fields, which many tools leave unmaintained and the driver ignores.

A backup-VBR mismatch is judged by WHAT differs:
- **The backup is absent**: every byte zero, or no boot signature. A volume can name a backup that was never written.
  That is a repair ("needs repair: the backup boot sector is empty or has no boot signature"), made by copying the
  primary only when the primary passed every boot-sector check.
- **A geometry or FAT field differs** (bytes per sector, sectors per cluster, reserved sectors, number of FATs, sectors
  per FAT, total sectors, root cluster, FSInfo sector, backup-boot sector, hidden sectors, `BPB_ExtFlags`, the media
  byte, or the filesystem version). That is an error. Nothing shows which copy is right, so fsck withholds every
  repair that run and writes nothing.
- **Only another field differs.** That is a repair the fsck utility makes ("needs repair: backup VBR out of
  sync with the primary"), and the run finishes with `STATUS: REPAIRS NEEDED`. The fix copies the primary over the
  backup, and it is made only when the primary passed every boot-sector check.

## Relationship to FSCK

The audit and FSCK are two front-ends over one engine. Everything the audit reports, fsck would act on; what differs is whether the card is written.

| Feature | Audit | FSCK |
|---------|-------|------|
| Modifies card | No | Yes, except a run that withholds its repairs: a boot sector that failed a check or disagrees with its backup in geometry or FAT fields, a cluster count the FAT cannot hold, a volume that does not fit the card, FAT1 and FAT2 that differ or cannot both be read, or (for lost clusters only) a directory walk that could not finish |
| Itemized MBR and VBR checks | Yes | Yes |
| Passes 1 to 4 | Detect and report | Detect and repair; every repaired sector read back |
| FAT consistency | FAT1 against FAT2, every sector, before pass 1 | The same, and a difference withholds every repair; after the run's own FAT writes, a FAT2 sector that did not take its write is rewritten from FAT1 |
| Walks directory tree | Yes | Yes |
| Detects lost clusters and cross-links | Yes | Yes (lost clusters freed; cross-links reported, not untangled) |
| Free count against FSInfo | Reports | Corrects |
| Repair wording | `needs repair: …` | `repaired: …` |
| Closing banner | `=== AUDIT COMPLETE ===` | `=== FSCK COMPLETE ===` |
| Clean-with-repairs status | `STATUS: REPAIRS NEEDED` | `STATUS: REPAIRED` |
| Mount test | No | No |

**Recommended workflow**: Run the audit first (it cannot change the card). If it reports `REPAIRS NEEDED`, run FSCK to apply what it listed, then run the audit again to verify. The regression runner follows the same pattern: it runs fsck on the incoming card at the start of a hardware sweep, and the read-only audit as the closing check.

## Caller API

`isp_fsck_utility` exposes the same interface in both modes; `startAudit()` and `startFsck()` differ only in the mode they select.

| Method | Purpose |
|--------|---------|
| `startAudit(cs, mosi, miso, sck)` | Launch the read-only scan in a new cog; returns TRUE if the cog started |
| `hasOutput()` / `getOutput()` | Poll the FIFO for the next output string (pointer, or 0 when empty) |
| `isDone()` | TRUE when the cog has finished its work; drain remaining output before stopping |
| `progress()` | Sectors the run has read or written so far: a caller that sees neither this nor the output move for a long time may give the run up |
| `getResults(...)` | Copy pass, fail, repair, error, warning, directory and file counts to caller variables |
| `requestStop()` | Ask the run to stop at its next safe point (between sectors and between 128 cluster hops of a chain walk, never between the FAT1 and FAT2 writes of one FAT sector); it writes and frees nothing more, and ends with its banner and status line |
| `stop()` | Ask an unfinished run to stop and wait for it, discarding its lines; halt it after two seconds, waiting up to 100 seconds more for a FAT sector pair already in flight (one still in flight then is cut, and the FATs can differ), and stop the SD driver worker it started (also when the halt came during card initialisation). A finished run has stopped its own worker, and nothing is stopped |

A second `startAudit()` or `startFsck()` while a run is under way is refused (returns FALSE).
