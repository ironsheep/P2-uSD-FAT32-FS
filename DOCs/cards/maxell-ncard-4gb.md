# Card: Maxell NCard 4GB

**Label:** [`maxell-ncard-4gb`](CARD-LABELS.md#maxell-ncard-4gb) — printed text is mastered there, not here
**Disposition:** `retained`
**Unique ID:** `$89_NCard_1.0_0000058F_201008`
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
| Silicon key | `$89_NCard_1.0` |
| PSN | `$0000058F` |
| Manufacture date | 2010/8 |
| Capacity (decoded from CSD) | 4 GB |

**MID is not brand.** `$89` is the manufacturer ID as read; a vendor name is an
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
| `getLastInitProbe()` miso/resp/flush | 1 / 1 / **65536+** (censored — the recovery flush timed out, ~1.31 s) | |

> **`hs_ok=1` does NOT mean the card is proven at 43.75 MHz.** It means CMD6 succeeded
> and a 32 KB **read-only** verify passed. Proof under write load is a separate
> measurement and this record does not claim it.

## Read timing — three cold ranges, A→B is the control

A→B has nothing between the two reads, so it is this card's own run-to-run floor.
B→C carries the high-speed attempt. **A B→C shift only means something if it exceeds
A→B.** Single-sector reads are extremely noisy — judge each size against its own control.

| Size | A (µs) | B (µs) | C (µs) |
|---|---|---|---|
| 512 B | 1379 | 5753 | 5712 |
| 32768 B | 21523 | 19923 | 21529 |

## Raw Registers

```
CID: $89 $03 $02 $4E $43 $61 $72 $64 $10 $00 $00 $05 $8F $00 $A8 $39
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $1D $99 $7F $80 $0A $40 $00 $D3
SCR: $02 $35 $80 $00 $00 $00 $00 $00
```

**SCR decode** (SD 9.10 Tables 5-17 and 5-19): SD_SPEC=2, SD_SPEC3=1, SD_SPEC4=0, SD_SPECX=0, so **SD 3.0x**; CMD_SUPPORT [36:32] = `$00` (none advertised). **ACMD13 (SD status): no reading is recorded for this unit** (the capability census does not read it), so the label's speed class (C2) is not checked against the card here.

## Still owed

- **Throughput.** Read-only census only; no write-tier figures exist for this unit.

