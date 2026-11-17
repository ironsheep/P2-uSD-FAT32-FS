# Card: Samsung EVO Select 128GB

**Label:** [`samsung-evo-select-128gb`](CARD-LABELS.md#samsung-evo-select-128gb) — printed text is mastered there, not here
**Disposition:** `retained`
**Unique ID:** `$1B_GD4QT_3.0_4AC85F42_201805`
**Physical mark:** unmarked (1st of pair)
**Test Date:** 2026-08-24 (capability census)

> **This record was bootstrapped from the 2026-08-24 whole-drawer capability
> census**, run on driver `v1.8.0`.
> Every figure below is measured; nothing is inferred from a sibling card or a
> catalog row. **No throughput figures**, because the census is read-only and
> spends no rested write state — those belong to a later sweep.
>
> **Label binding: LIVE.** The bench confirmed this PSN with an `SD_card_identify`
> read before binding the printed text, so the label is matched to a card the
> driver actually read.

## Identity

| Field | Value |
|---|---|
| Silicon key | `$1B_GD4QT_3.0` |
| PSN | `$4AC85F42` |
| Manufacture date | 2018/5 |
| Capacity (decoded from CSD) | 119 GB |

**MID is not brand.** `$1B` is the manufacturer ID as read; a vendor name is an
interpretation of it. This drawer contains `$74` decoding to Transcend on a Gigastone
label, and a "PNY pair" that is `$27` Phison and `$01` Panasonic. **The record carries
both the label and the silicon key precisely because neither implies the other.**

## Capability — measured, not claimed

**High speed: **negotiates high speed** at 43750 kHz**

| Field | Value | Note |
|---|---|---|
| `hs_ok` / `hs_err` | 1 / 0 | |
| CSD `PERM_WRITE_PROTECT` | 0 | CSD[13:13] |
| CSD `TMP_WRITE_PROTECT` | 0 | CSD[12:12] |
| `cardWarnings()` | `$00` | |
| `cardCapabilities()` | `$00` | `$02` = CMD23 confirmed working |
| CRC retries/mismatch, 25 MHz | 0/0 | ranges A+B |
| CRC retries/mismatch, HS attempt | 0/0 | the attempt itself |
| `getLastInitProbe()` miso/resp/flush | 0 / 1 / 0 | |

> **`hs_ok=1` does NOT mean the card is proven at 43.75 MHz.** It means CMD6 succeeded
> and a 32 KB **read-only** verify passed. Proof under write load is a separate
> measurement and this record does not claim it.

## Read timing — three cold ranges, A→B is the control

A→B has nothing between the two reads, so it is this card's own run-to-run floor.
B→C carries the high-speed attempt. **A B→C shift only means something if it exceeds
A→B.** Single-sector reads are extremely noisy — judge each size against its own control.

| Size | A (µs) | B (µs) | C (µs) |
|---|---|---|---|
| 512 B | 923 | 1355 | 1272 |
| 32768 B | 14422 | 17231 | 11667 |

## Raw Registers

```
CID: $1B $53 $4D $47 $44 $34 $51 $54 $30 $4A $C8 $5F $42 $01 $25 $B9
CSD: $40 $0E $00 $32 $5B $59 $00 $03 $B9 $FF $7F $80 $0A $40 $40 $AB
SCR: $02 $C5 $80 $03 $00 $00 $00 $00
```

**SCR decode** (SD 9.10 Tables 5-17 and 5-19): SD_SPEC=2, SD_SPEC3=1, SD_SPEC4=0, SD_SPECX=0, so **SD 3.0x**; CMD_SUPPORT [36:32] = `$03` (CMD20 and CMD23 advertised). **ACMD13 (SD status): no reading is recorded for this unit** (the capability census does not read it); CARD-REFERENCE.md attributes the ACMD13 reading (Class 10, U3, V0) to this PSN `$4AC85F42`, while `samsung-gd4qt-128gb.md` carries the registers and unique ID of its twin `$C0305565` and its designator names `$4AC85F42`; which unit the reading came from is an open discrepancy (CARD-LABELS.md, `samsung-evo-select-128gb`).

## Still owed

- **Throughput.** Read-only census only; no write-tier figures exist for this unit.

