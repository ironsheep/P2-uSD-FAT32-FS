# Card: Samsung EVO Select 32GB

**Verified:** 2026-12-03 against the catalog identity pass (driver v1.8.0 pre-release, source a94bec20, 2026-11-29), position 21: CID, CSD, SCR identical; classes as read from its SD status: Class 10, U1, V0 (none), no application class (A0).

**Label:** [`samsung-evo-select-32gb`](CARD-LABELS.md#samsung-evo-select-32gb) — printed text is mastered there, not here
**Disposition:** `retained`
**Unique ID:** `$1B_GB1QT_3.0_55976740_202003`
**Physical mark:** —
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
| Silicon key | `$1B_GB1QT_3.0` |
| PSN | `$55976740` |
| Manufacture date | 2020/3 |
| Capacity (decoded from CSD) | 30 GB |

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
| `cardCapabilities()` | `$00` | `$02` = CMD23 accepted at init |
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
| 512 B | 3931 | 1017 | 1061 |
| 32768 B | 18037 | 15082 | 9906 |

## Raw Registers

```
CID: $1B $53 $4D $47 $42 $31 $51 $54 $30 $55 $97 $67 $40 $01 $43 $9D
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $EE $7F $7F $80 $0A $40 $40 $55
SCR: $02 $85 $84 $82 $00 $00 $00 $00
```

**SCR decode** (SD 9.10 Tables 5-17 and 5-19): SD_SPEC=2, SD_SPEC3=1, SD_SPEC4=1, SD_SPECX=2, so **SD 6.xx**; CMD_SUPPORT [36:32] = `$02` (CMD23 advertised; CMD20 not). **ACMD13 (SD status), read at the catalog identity pass (position 21, source a94bec20, 2026-11-29): Class 10, UHS grade U1, Video Speed Class V0 (none), Application Performance Class 0 (none)** (SD-status bytes 8, 14, 15, 21 = `$04`, `$1C`, `$00`, `$00`; `tools/logs/catalog/_identity/pos-21/census.log` REG-SDSTAT-LO). **The label prints U3; the card reports U1** (UHS_SPEED_GRADE is the high nibble of byte 14, `$1`). Both are recorded; neither is picked. The August census did not read it.

## Still owed

- **Throughput.** Read-only census only; no write-tier figures exist for this unit.

