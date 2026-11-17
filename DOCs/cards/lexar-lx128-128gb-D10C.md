# Card: Lexar Silver Plus 128GB

**Label:** [`lexar-silver-plus-128gb`](CARD-LABELS.md#lexar-silver-plus-128gb) — printed text is mastered there, not here
**Disposition:** `retained`
**Unique ID:** `$AD_LX128_2.2_300ED10C_202602`
**Physical mark:** violet (2nd of this Lexar Silver Plus pair, PSN `$300E_D10C`; it marks the unit within the pair and is not the daily violet card, the Gigastone Camera Plus 64 GB `$0000_0F14`)
**Test Date:** 2026-08-24 (capability census)

> **This record was bootstrapped from the 2026-08-24 whole-drawer capability
> census**, run on driver `v1.8.0`.
> Every figure below is measured; nothing is inferred from a sibling card or a
> catalog row. **No throughput figures**, because the census is read-only and
> spends no rested write state — those belong to a later sweep.
>
> **Label binding: REPORTED.** The tester named the printed text during the run; it was
> *not* confirmed by a live PSN read at binding time. **Weaker evidence than the
> live-bound records, and deliberately not blended with them.**

## Identity

| Field | Value |
|---|---|
| Silicon key | `$AD_LX128_2.2` |
| PSN | `$300ED10C` |
| Manufacture date | 2026/2 |
| Capacity (decoded from CSD) | 118 GB |

**MID is not brand.** `$AD` is the manufacturer ID as read; a vendor name is an
interpretation of it. This drawer contains `$74` decoding to Transcend on a Gigastone
label, and a "PNY pair" that is `$27` Phison and `$01` Panasonic. **The record carries
both the label and the silicon key precisely because neither implies the other.**

## Capability — measured, not claimed

**High speed: **stage 4** — the card switched to high speed and *our* 50 MHz verify read failed. **This is a driver-side failure, not a card fault.****

| Field | Value | Note |
|---|---|---|
| `hs_ok` / `hs_err` | 0 / -7 | |
| CSD `PERM_WRITE_PROTECT` | 0 | CSD[13:13] |
| CSD `TMP_WRITE_PROTECT` | 0 | CSD[12:12] |
| `cardWarnings()` | `$00` | |
| `cardCapabilities()` | `$00` | `$02` = CMD23 confirmed working |
| CRC retries/mismatch, 25 MHz | 0/0 | ranges A+B |
| CRC retries/mismatch, HS attempt | 2/3 | the attempt itself |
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
| 512 B | 1139 | 485 | 642 |
| 32768 B | 13931 | 13820 | 13820 |

## Raw Registers

```
CID: $AD $4C $53 $4C $58 $31 $32 $38 $22 $30 $0E $D1 $0C $A1 $A2 $49
CSD: $40 $0E $00 $32 $DB $79 $00 $03 $AE $07 $7F $80 $0A $40 $00 $27
SCR: $02 $45 $84 $87 $00 $00 $00 $00
```

**SCR decode** (SD 9.10 Tables 5-17 and 5-19): SD_SPEC=2, SD_SPEC3=1, SD_SPEC4=1, SD_SPECX=2, so **SD 6.xx**; CMD_SUPPORT [36:32] = `$07` (CMD20, CMD23 and CMD48/49 advertised). **ACMD13 (SD status): no reading is recorded for this unit** (the capability census does not read it), so the label's speed and application classes are not checked against the card here.

## Still owed

- **Throughput.** Read-only census only; no write-tier figures exist for this unit.
- **A live label binding.** The printed text here was reported, not confirmed
  against a PSN read at binding time.

