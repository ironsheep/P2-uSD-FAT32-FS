# Specifications

External SD and FAT32 specifications (not project-authored). Only the MIT-licensed
Microsoft FAT32 document is kept in this repository; the others are not redistributable
by this project and are downloaded from their owners.

## In this folder

| Document | Description |
|----------|-------------|
| [MS-FAT32-Spec-MIT.pdf](MS-FAT32-Spec-MIT.pdf) | Microsoft FAT32 specification (MIT license) |

## Where to get the rest

| Document | Where from |
|----------|------------|
| **SD Physical Layer Simplified Specification** (Part 1; the project's documents cite **v9.10**) | The SD Association, [sdcard.org](https://www.sdcard.org). Its licence does not allow redistribution, so this repository carries no copy. Section numbers cited in the project's documents (for example §7.2.4 Data Write, §7.3.3.1 Data Response Token) refer to that document |
| **SDUC Host Implementation Guideline** (v1.00) | The SD Association, [sdcard.org](https://www.sdcard.org) |
| **Microsoft FAT32 File System Specification** (`fatgen103`, the original Microsoft document) | Microsoft |
| **ChaN, *How to Use MMC/SDC*** (not official; a practitioner's reference for SD over SPI, retrieved 2026-12-07) | [elm-chan.org/docs/mmc/mmc_e.html](https://elm-chan.org/docs/mmc/mmc_e.html). Used for the SPI byte timing the Simplified Specification removes: the gap byte before a data packet, and the dummy byte after a transaction. A maintainer's local copy goes in `elm-chan-mmc/` |
