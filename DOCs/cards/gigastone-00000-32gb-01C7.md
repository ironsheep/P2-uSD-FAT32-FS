# Card: Gigastone Camera Plus 32GB

**Label:** [`gigastone-microsd-hc-a1-u1-32gb`](CARD-LABELS.md#gigastone-microsd-hc-a1-u1-32gb) — printed text is mastered there, not here
**Disposition:** `retained`
**Unique ID:** `$74_00000_0.0_000001C7_202307`
**Physical mark:** unmarked (1st of pair)
**Test Date:** 2026-08-24 (capability census)

> **This record was bootstrapped from the whole-drawer capability census** —
> `tools/bootstrap_card_records.py` against `census_drawer35_260824.log`, driver `v1.8.0`.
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
| Silicon key | `$74_00000_0.0` |
| PSN | `$000001C7` |
| Manufacture date | 2023/7 |
| Capacity (decoded from CSD) | 29 GB |

**MID is not brand.** `$74` is the manufacturer ID as read; a vendor name is an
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
| `getLastInitProbe()` miso/resp/flush | 1 / 1 / 1195 | |

> **`hs_ok=1` does NOT mean the card is proven at 43.75 MHz.** It means CMD6 succeeded
> and a 32 KB **read-only** verify passed. Proof under write load is a separate
> measurement and this record does not claim it.

## Read timing — three cold ranges, A→B is the control

A→B has nothing between the two reads, so it is this card's own run-to-run floor.
B→C carries the high-speed attempt. **A B→C shift only means something if it exceeds
A→B.** Single-sector reads are extremely noisy — judge each size against its own control.

| Size | A (µs) | B (µs) | C (µs) |
|---|---|---|---|
| 512 B | 1017 | 26508 | 889 |
| 32768 B | 20075 | 16319 | 11753 |

## Raw Registers

```
CID: $74 $4A $60 $30 $30 $30 $30 $30 $00 $00 $00 $01 $C7 $01 $77 $0B
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $E8 $F5 $7F $80 $0A $40 $00 $D1
SCR: $02 $B5 $80 $83 $00 $00 $00 $00
```

## Still owed

- **Throughput.** Read-only census only; no write-tier figures exist for this unit.

