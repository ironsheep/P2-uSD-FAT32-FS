# Card: Samsung EVO 64GB (FAULTY)

**Label:** `Samsung EVO 64GB` — held here, not in the public label master. Reported by Stephen, never confirmed by a live PSN read and now unconfirmable.
**Disposition:** `dead`
**Unique ID:** `$00__0.0_00000000_200000`
**Physical mark:** —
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
| Silicon key | `$00__0.0` |
| PSN | `$00000000` |
| Manufacture date | 2000/0 |
| Capacity (decoded from CSD) | 2 GB |

**MID is not brand.** `$00` is the manufacturer ID as read; a vendor name is an
interpretation of it. This drawer contains `$74` decoding to Transcend on a Gigastone
label, and a "PNY pair" that is `$27` Phison and `$01` Panasonic. **The record carries
both the label and the silicon key precisely because neither implies the other.**

## Capability — measured, not claimed

**High speed: **stage 1** — the negotiation did not get that far**

| Field | Value | Note |
|---|---|---|
| `hs_ok` / `hs_err` | 0 / -7 | |
| CSD `PERM_WRITE_PROTECT` | -1 | CSD[13:13] |
| CSD `TMP_WRITE_PROTECT` | -1 | CSD[12:12] |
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
| 512 B | 83 | 83 | 83 |
| 32768 B | 84 | 84 | 84 |

## Raw Registers

```
CID: $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00
CSD: $00 $0E $00 $32 $5B $5A $83 $BF $DD $FF $FF $9F $0A $80 $40 $00
SCR: $00 $00 $00 $00 $00 $00 $00 $00
```

## Still owed

- **Throughput.** Read-only census only; no write-tier figures exist for this unit.
- **A live label binding.** The printed text here was reported, not confirmed
  against a PSN read at binding time.

