# FAT32 Audit — Theory of Operations

*SD_FAT32_audit.spin2 · isp_fsck_utility.spin2*

## Overview

The audit utility is the **read-only mode of the fsck engine**. It runs the same four-pass scan as `SD_FAT32_fsck.spin2` — itemized boot-sector checks, structural integrity, directory and chain validation with lost-cluster detection, and FAT sync with free count — and reports every problem the repair run would fix, but writes nothing to the card. Use it to verify filesystem integrity after testing, before deployment, or to diagnose a card that will not mount.

`SD_FAT32_audit.spin2` is a thin wrapper. It calls `startAudit()` on `isp_fsck_utility`, pumps the utility's output strings to `debug()` until the utility cog reports it is done, stops the utility, waits 500 ms so the last line (`STATUS:`) is not cut off by the headless terminal's shutdown, and then emits `END_SESSION`. All of the checking lives in `isp_fsck_utility.spin2`, which serves both modes.

This document covers what is specific to audit mode. **The mechanics of the passes — the cluster bitmap, windowing, chain validation, the FAT cache, geometry extraction and timing — are described once, in [SD-FAT32-FSCK-THEORY.md](SD-FAT32-FSCK-THEORY.md), and are not repeated here.**

## Design Philosophy

The audit is read-only by construction, not by convention. `startAudit()` selects `MODE_AUDIT`, which sets a `dryRun` flag, and every sector write in the engine goes through one routine, `doRepairWrite()`. In dry-run mode that routine returns "written" without touching the card. The FAT cache flush (`flushFAT()`) goes through the same routine, so even the FAT-entry repairs of pass 2 and pass 3 cannot reach the card. Only the in-memory cache is altered in audit mode.

A second single choke point, `repairTag()`, keeps the wording honest. Each finding names the *problem*, and the tag in front of it is `repaired` in fsck mode and `needs repair` in audit mode, so the same finding reads `needs repair: 2 lost clusters` under audit and `repaired: 2 lost clusters` under fsck. A new repair site that formats its line with `repairTag()` gets the correct voice for free.

The utility never calls `mount()`. It uses `initCardOnly()` and `readSectorRaw()`, bypassing the filesystem layer entirely, so it can examine a card whose filesystem is too damaged to mount. A consequence is that the audit says nothing about whether the driver's `mount()` would succeed.

The utility runs in a temporary cog and owns the SPI pins while it runs, so a caller must `sd.stop()` the driver before `startAudit()` and re-mount after `stop()` on the utility.

## Run Sequence

For a card the utility can initialize (`initCardOnly()` failing is reported as `FATAL: Cannot initialize card` together with the returned status code), the run is:

```
=== FAT32 Filesystem Audit ===
Read-only -- nothing on this card is changed.
Card: <sectors> sectors (<MB> MB)

readGeometry()      MBR -> partition start, VBR -> geometry
auditMBR()          5 itemized MBR checks
auditVBR()          18 itemized VBR checks
Pass 1              structural integrity
Pass 2 (+ pass 3)   directory walk, chain validation, lost clusters (per bitmap window)
Pass 4              FAT1/FAT2 sync, free count
summary             closing banner, totals and the status line
```

If the MBR or VBR cannot be read, carries a bad signature, has a zero partition start, has a zero in a critical BPB field, or declares other than one or two FATs, `readGeometry()` reports an `ERROR:` or `FATAL: Cannot read filesystem geometry` line and the run ends there: nothing after the geometry can be located without it.

### Itemized MBR and VBR checks

These 23 checks run in both modes. They are checks, not repairs: the MBR and VBR are never rewritten. Each prints `[PASS]` or `[FAIL]` with the test name, and the run summary carries the pass and fail totals.

**MBR (sector 0) — 5 checks:**

| Test | Expected Value |
|------|----------------|
| Boot signature | `$AA55` at offset `$1FE` |
| Partition 1 boot flag | `$00` or `$80` at offset `$1BE` |
| Partition type | `$0B` or `$0C` at offset `$1C2` |
| Partition start | > 0 at offset `$1C6` |
| Partition size | > 0 at offset `$1CA` |

**VBR (partition start sector) — 18 checks:**

| Test | Expected Value |
|------|----------------|
| Jump instruction | `$EB` or `$E9` at offset 0 |
| Boot signature | `$AA55` at offset `$1FE` |
| Bytes/sector | 512 |
| Sectors/cluster | Power of 2, 1-128 |
| Reserved sectors | 32 |
| Number of FATs | 2 |
| Root entry count | 0 (FAT32) |
| Total sectors 16-bit | 0 (FAT32) |
| Media type | `$F0` or `$F8` |
| FAT size 16-bit | 0 (FAT32) |
| Hidden sectors | 0 or the partition start |
| Total sectors 32-bit | > 0 |
| Sectors/FAT | > 0 |
| Root cluster | 2 |
| FSInfo sector | 1 |
| Backup boot sector | 6 |
| Extended boot signature | `$29` |
| FS type string | `FAT32` |

Several of these compare against the layout this driver's formatter writes (32 reserved sectors, root cluster 2, FSInfo at sector 1, backup boot sector at 6, two FATs). A `[FAIL]` on one of them means the volume differs from that layout, not necessarily that it is damaged.

### Passes 1 to 4 in audit mode

The passes are the ones in [SD-FAT32-FSCK-THEORY.md](SD-FAT32-FSCK-THEORY.md). In audit mode each repair site detects, prints the finding with the `needs repair` tag, and counts it, but the write is suppressed:

| Pass | Finding reported as `needs repair` |
|------|-------------------------------------|
| 1 | Backup VBR (partition sector 6) differs from the primary |
| 1 | FSInfo lead, structure or trailing signature wrong |
| 1 | Backup FSInfo (partition sector 7) differs from the primary |
| 1 | FAT[0] is not `$0FFFFF00` plus the BPB media byte; FAT[1] is not an end-of-chain marker; FAT[2] (root cluster) is marked free |
| 2 | A chain with a free or reserved next reference, or one that leaves the volume |
| 2 | An end-of-directory marker with live entries stranded beyond it |
| 2/3 | Lost clusters: allocated in the FAT, referenced by no directory entry |
| 4 | FAT2 sectors that differ from FAT1 |
| 4 | FSInfo free count that differs from the count taken from FAT1 |

FAT[0] is compared against the card's *actual* media byte from the BPB rather than a fixed `$F8`, because a volume formatted with media byte `$F0` carries `$0FFFFFF0` in FAT[0] legitimately.

Other findings are errors or warnings, because neither engine repairs them: cross-linked clusters, a bad directory start cluster, a file with a size but no cluster, a chain longer than the safety limit, and a directory nested deeper than 16 levels (warning). A chain whose length does not match its file size is a warning. Fragmented files are counted and reported but are not a finding. The stranded-entry finding counts as both an error and a repair, so a run that reports it ends `ERRORS REMAIN`.

### Unreadable sectors

An unreadable sector is never certified clean. `readOrFail()` reports `ERROR: Could not read sector N -- contents unknown` and counts an error, and the caller skips whatever it was about to conclude from that sector. Pass 4 withholds its sync verdict and does not report a free count when its FAT scan is aborted, so the run cannot end `CLEAN`. A FAT sector that could not be read is substituted with zeroes for walking purposes and flagged, so no chain is judged from the substitute.

## Verdict and Summary

The run closes with a banner and a summary. From a run on a 64 GB card, 2026-10-06, whose FSInfo free count was six clusters high:

```
=== AUDIT COMPLETE ===
Errors: 0  Repairs needed: 1
Warnings: 0
Structural checks: 23 pass, 0 fail
Directories: 1  Files: 2
Nothing was repaired -- run SD_FAT32_fsck to fix what is listed above.
STATUS: REPAIRS NEEDED
```

A `Fragmented files:` line follows `Directories:` when any file is fragmented.

followed by one of three statuses, computed from the error count and the repair count:

| Status | Condition |
|--------|-----------|
| `STATUS: CLEAN` | No errors and no repairs needed |
| `STATUS: REPAIRS NEEDED` | No errors, but at least one repair would be made. The text says nothing was repaired and points to `SD_FAT32_fsck` |
| `STATUS: ERRORS REMAIN` | At least one error |

`Repairs needed` counts what fsck would repair; in fsck mode the same line reads `Repairs`. The `Structural checks` tally of the itemized MBR and VBR checks is reported on its own line; it is not an input to the status.

## Which Inconsistencies Are Benign

A card formatted by Linux `mkfs.fat`, or shipped from the factory, routinely differs from
this driver's own formatter in three ways. All three are common on real media and every
mainstream OS mounts such volumes, so the audit does not treat a card as defective because
of them.

| Finding | Meaning | Risk in normal use | Risk in recovery |
|---|---|---|---|
| **Partition type `$0B` instead of `$0C`** | Both are FAT32; `$0B` is the CHS-addressing code and `$0C` the LBA one. The on-disk format is identical | None. The driver locates the volume from the partition's LBA start field and never reads the type byte for addressing; `mount()` accepts both | None |
| **Backup FSInfo differs from the primary** | FSInfo holds only the free-cluster count and a next-free hint, both recalculable from the FAT. Operating systems routinely update the primary and not the backup | None. Nothing reads the backup in normal operation | Negligible: a stale backup would give stale hints, and recovery rescans the FAT anyway |
| **Backup VBR differs from the primary** | The backup boot sector (partition sector 6) is a complete copy of the BPB | None. Nothing reads the backup in normal operation | **Low but real.** If the primary boot sector became unreadable, the BPB geometry (sectors per cluster, FAT size, root cluster) cannot be recalculated from other on-disk data, so a stale backup would mislead recovery |

The audit's checks follow that ranking. It **accepts** `$0B` or `$0C`. It does not check
the MBR's CHS fields, which many tools leave unmaintained and the driver ignores. A
backup-VBR or backup-FSInfo mismatch is reported as a repair the fsck utility would make
("needs repair: backup VBR out of sync with the primary") and finishes the run with
`STATUS: REPAIRS NEEDED`, not as an error: the volume is usable, and the fix --
copying the primary over the backup -- is exactly what the fsck utility does.

## Relationship to FSCK

The audit and FSCK are two front-ends over one engine. Everything the audit reports, fsck would act on; what differs is whether the card is written.

| Feature | Audit | FSCK |
|---------|-------|------|
| Modifies card | No | Yes |
| Itemized MBR and VBR checks | Yes | Yes |
| Passes 1 to 4 | Detect and report | Detect and repair |
| FAT consistency | FAT1 against FAT2, every sector | FAT1 against FAT2, every sector; FAT2 rewritten from FAT1 |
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
| `getResults(...)` | Copy pass, fail, repair, error, warning, directory and file counts to caller variables |
| `stop()` | Stop the utility cog and the SD driver it started |
