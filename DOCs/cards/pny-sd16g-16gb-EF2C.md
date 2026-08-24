# Card: PNY 16GB (Panasonic silicon)

**Label:** [`pny-microsd-hc-16gb`](CARD-LABELS.md#pny-microsd-hc-16gb) — printed text is mastered there, not here
**Disposition:** `retained`
**Unique ID:** `$01_SD16G_6.0_DADBEF2C_201808`
**Physical mark:** violet (2nd of pair)
**Test Date:** 2026-08-24 (capability census)

> **This record was bootstrapped from the whole-drawer capability census** —
> `tools/bootstrap_card_records.py` against `census_drawer35_260824.log`, driver `v1.8.0`.
> Every figure below is measured; nothing is inferred from a sibling card or a
> catalog row. **No throughput figures**, because the census is read-only and
> spends no rested write state — those belong to a later sweep.
>
> **Label binding: REPORTED.** Stephen named the printed text during the run; it was
> *not* confirmed by a live PSN read at binding time. **Weaker evidence than the
> live-bound records, and deliberately not blended with them.**

## Identity

| Field | Value |
|---|---|
| Silicon key | `$01_SD16G_6.0` |
| PSN | `$DADBEF2C` |
| Manufacture date | 2018/8 |
| Capacity (decoded from CSD) | 14 GB |

**MID is not brand.** `$01` is the manufacturer ID as read; a vendor name is an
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
| `getLastInitProbe()` miso/resp/flush | 1 / 1 / 5644 | |

> **`hs_ok=1` does NOT mean the card is proven at 43.75 MHz.** It means CMD6 succeeded
> and a 32 KB **read-only** verify passed. Proof under write load is a separate
> measurement and this record does not claim it.

## Read timing — three cold ranges, A→B is the control

A→B has nothing between the two reads, so it is this card's own run-to-run floor.
B→C carries the high-speed attempt. **A B→C shift only means something if it exceeds
A→B.** Single-sector reads are extremely noisy — judge each size against its own control.

| Size | A (µs) | B (µs) | C (µs) |
|---|---|---|---|
| 512 B | 1157 | 783 | 626 |
| 32768 B | 14077 | 14083 | 9481 |

## Raw Registers

```
CID: $01 $50 $41 $53 $44 $31 $36 $47 $60 $DA $DB $EF $2C $01 $28 $CB
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $73 $67 $7F $80 $0A $40 $00 $F1
SCR: $02 $05 $80 $80 $01 $00 $00 $00
```

## Still owed

- **Throughput.** Read-only census only; no write-tier figures exist for this unit.
- **A live label binding.** The printed text here was reported, not confirmed
  against a PSN read at binding time.

